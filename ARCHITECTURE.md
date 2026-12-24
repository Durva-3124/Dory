# ARCHITECTURE.md — Dory Phase 1

**Platform:** Windows 11, 8 GB RAM, no GPU.
**Runtime:** Python 3.11, asyncio, FastAPI bound to 127.0.0.1.

---

## 1. Eight-stage pipeline

Every voice command flows through all eight stages in order. Any stage may reject the
command; rejection is always logged and never silently swallowed.

```
[Mic Stream — sounddevice, 16 kHz mono, in-memory ring buffer]
        │
        ▼
Stage 1 ── VAD + Wake Word
        │   dory/audio/capture.py  →  dory/audio/vad.py  →  dory/audio/wake.py
        │   Silero VAD (ONNX) + custom hello_dory.onnx
        │   Emits: speech segment (in-memory bytes, never written to disk)
        │   Rejects: background audio, cooldown window
        │
        ▼
Stage 2 ── Speaker Verification + Anti-Spoof
        │   dory/identity/embedder.py  →  dory/identity/verify.py
        │   dory/identity/antispoof.py
        │   ECAPA-TDNN (ONNX) cosine gate + AASIST-L (ONNX)
        │   Emits: (transcript_audio, speaker_score, spoof_score)
        │   Rejects: unknown voice, missing profile, short audio, any exception
        │
        ▼
Stage 3 ── Speech-to-Text
        │   dory/stt/whisper.py
        │   faster-whisper, CPU, int8, runs in thread pool (off event loop)
        │   Emits: transcript string
        │   Audio buffer discarded immediately after this stage
        │
        ▼
Stage 4 ── Semantic Context + RAG
        │   dory/memory/store.py
        │   sqlite-vec, local ONNX embedding model (bge-small-en-v1.5)
        │   Retrieves: aliases, SOPs, recent history (≤ 5 items)
        │   Emits: (transcript, untrusted_context_block)
        │
        ▼
Stage 5 ── Planner
        │   dory/planner/planner.py  →  dory/planner/llm.py
        │   dory/planner/schema.py
        │   Cloud LLM (Gemini primary, Groq fallback)
        │   Sends: transcript + tool schemas + untrusted_context_block (paths redacted)
        │   Emits: Plan (validated Pydantic model, ≤ 6 steps)
        │   Rejects: invalid JSON, unknown tool, extra fields, > 6 steps
        │
        ▼
Stage 6 ── Policy Engine + Approval Gate
        │   dory/policy/engine.py  →  dory/policy/approval.py
        │   Hard-coded Python rules (never prompt-based)
        │   Assigns risk tier (0 / 1 / 2); Tier 2 → on-screen approval dialog
        │   Every decision written to audit_log
        │   Rejects: policy violation, approval denied/expired, unknown action
        │
        ▼
Stage 7 ── Execution
        │   dory/tools/host.py  (MCP stdio host, mcp>=2,<3, MCPServer)
        │   dory/tools/servers/files.py
        │   dory/tools/servers/system.py
        │   dory/tools/servers/browser.py  (Playwright, dedicated profile)
        │   dory/execution/uia.py  (pywinauto fallback)
        │   dory/execution/verifier.py  (postcondition checks)
        │   Executes steps in order; stops at first failure
        │   Kill-switch checked between and during steps
        │
        ▼
Stage 8 ── Verifier + Audit + TTS Reply
            dory/execution/verifier.py
            dory/core/db.py  (audit_log append-only)
            dory/ui/tts.py   (Piper ONNX, optional)
            Postcondition verified; state → DONE or FAILED
            Short spoken confirmation or error (mutes wake detection while speaking)
```

---

## 2. Module map

```
dory/
├── core/
│   ├── config.py        Pydantic settings from %LOCALAPPDATA%\Dory\config.toml
│   ├── logging.py       JSONL rotating logger, redaction, command_id field
│   ├── db.py            SQLite WAL, numbered migrations, parameterised queries
│   ├── state.py         Command state machine (11 states, legal-transition table)
│   ├── daemon.py        asyncio + FastAPI, /healthz, auth middleware, mutex
│   └── pipeline.py      Orchestrates stages 1–8, fail-closed, kill-switch aware
│
├── audio/
│   ├── capture.py       sounddevice 16 kHz mono, ring buffer, AudioSource interface
│   ├── vad.py           Silero VAD via onnxruntime, speech_start/speech_end events
│   └── wake.py          hello_dory.onnx, threshold + cooldown from config
│
├── identity/
│   ├── embedder.py      ECAPA-TDNN ONNX, produces normalised embedding
│   ├── verify.py        Cosine similarity gate, threshold from config
│   └── antispoof.py     AASIST-L ONNX, advisory score
│
├── stt/
│   └── whisper.py       faster-whisper CPU int8, thread-pool, timeout, buffer discard
│
├── planner/
│   ├── llm.py           LLMProvider interface, Gemini + Groq, retry, daily counter
│   ├── schema.py        Plan, PlanStep Pydantic models (extra="forbid")
│   └── planner.py       Transcript → Plan, dry-run mode, clarification logic
│
├── policy/
│   ├── engine.py        Hard-coded tier rules, path/URL allowlists, audit write
│   └── approval.py      Topmost Windows dialog, 30 s expiry, arg hash, single-use
│
├── memory/
│   └── store.py         sqlite-vec add/search/update/delete, lazy model load
│
├── tools/
│   ├── host.py          MCP stdio host (MCPServer), discovery, timeout, size limit
│   └── servers/
│       ├── files.py     search_files, list_folder, open_file, open_folder,
│       │                create_folder, move_file
│       ├── system.py    open_app, open_url, focus_window, minimise_window,
│       │                get_time, get_battery, set_volume
│       └── browser.py   Playwright dedicated profile, open_page, read_page_text,
│                        click_by_role, fill_by_label
│
├── execution/
│   ├── uia.py           pywinauto UI Automation fallback
│   └── verifier.py      Postcondition checks, retry logic, idempotency
│
└── ui/
    ├── tray.py          pystray icon, 5 states, menu, kill-switch hotkey
    └── tts.py           Piper ONNX, mutes wake detection during playback

scripts/
├── check_env.py         stdlib-only environment report
├── check.ps1            ruff + mypy + pytest, stops at first failure
├── set_secret.py        keyring write via getpass
├── install_task.ps1     Task Scheduler registration
├── uninstall_task.ps1   Task Scheduler removal
├── record_samples.py    Wake-word sample recorder
├── enroll.py            Speaker enrollment (20+ utterances, encrypted storage)
├── eval_wake.py         Wake-word evaluation across thresholds
├── eval_speaker.py      FAR/FRR/EER table
├── discover_apps.py     Proposes apps.toml from Start menu
└── mic_test.py          Live level meter

tests/
├── unit/                Pure-logic tests, no I/O
├── integration/         Pipeline tests using WAV fixtures
└── fixtures/            WAV files and mock objects (no personal audio)

docs/
├── dory_readme.md       Original design document (read-only reference)
├── DORY_BUILD_PROMPTS.md  50-prompt playbook
├── STACK.md             Package versions, sources, risks (Prompt 3)
└── verification/        Wave audit reports
```

---

## 3. Data flow

```
Microphone
  → [in-memory ring buffer, 3 s, never written to disk]
  → VAD segment (bytes, in-memory)
  → Wake-word score (float)
  → Speaker embedding (float[], in-memory, never written unencrypted)
  → Spoof score (float)
  → Transcript (string)          ← audio buffer discarded here
  → RAG context (untrusted block, strings only)
  → Plan (Pydantic object)
  → Policy decision (tier int, audit row)
  → Tool arguments (Pydantic models)
  → Tool results (strings, size-limited)
  → Postcondition result (bool)
  → audit_log row (redacted)
  → TTS text (short string)      → speaker (never recorded)
```

Persistent state written to disk:
- `%LOCALAPPDATA%\Dory\dory.db` — SQLite WAL database
- `%LOCALAPPDATA%\Dory\logs\` — JSONL rotating logs
- `%LOCALAPPDATA%\Dory\traces\` — OpenTelemetry local spans
- `%LOCALAPPDATA%\Dory\config.toml` — configuration (no secrets)
- Windows Credential Manager — bearer token, API keys, embedding encryption key

Nothing else is written to disk at runtime.

---

## 4. Trust boundaries

```
┌─────────────────────────────────────────────────────────────┐
│  TRUSTED (owner-controlled, local)                          │
│                                                             │
│  Microphone input (after speaker gate passes)               │
│  SQLite database (WAL, append-only audit_log)               │
│  Windows Credential Manager                                 │
│  Local ONNX models (checksum-verified)                      │
│  Hard-coded policy rules (Python source)                    │
│  MCP tool servers (local stdio, registered in config)       │
│                                                             │
└──────────────────────┬──────────────────────────────────────┘
                       │ UNTRUSTED DATA boundary
                       │ (labelled block, cannot add steps or change tier)
┌──────────────────────▼──────────────────────────────────────┐
│  UNTRUSTED (external, read-only context)                    │
│                                                             │
│  Cloud LLM response (validated against Pydantic schema)     │
│  Web page text (read_page_text output)                      │
│  Retrieved memory / RAG context                             │
│  External message text                                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘

Network boundary:
  - Outbound only: HTTPS to Gemini API, Groq API (allowlisted)
  - Inbound: 127.0.0.1 only (FastAPI), bearer token required
  - No inbound from LAN or internet
```

---

## 5. Command state machine (summary — full detail in dory/core/state.py)

```
RECEIVED → GATED → TRANSCRIBED → PLANNED → AWAITING_APPROVAL → EXECUTING
                                                                    │
                                                              VERIFYING
                                                                    │
                                              ┌─────────────────────┤
                                           DONE   REJECTED   FAILED   CANCELLED
```

Terminal states: DONE, REJECTED, FAILED, CANCELLED.
Any non-terminal state found on startup → moved to FAILED, never re-executed.
