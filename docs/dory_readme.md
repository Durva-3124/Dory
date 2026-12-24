# Dory — Autonomous Voice-Biometric Laptop Agent

**Dory** is an always-on, voice-controlled autonomous desktop agent triggered exclusively by the custom wake phrase **`"hello dory"`** and restricted to the owner's verified voice. Instead of hardcoding narrow macros, Dory combines **owner-only speaker verification**, **local RAG semantic memory**, and a **pluggable MCP (Model Context Protocol) tool layer** to interpret brief or ambiguous voice commands and execute multi-step workflows across your laptop.

> **Phase 1 (Current):** Production-grade laptop background daemon (OS service + system-tray kill-switch).  
> **Phase 2 (Planned):** Sideloadable Android APK thin client communicating with the laptop daemon over Tailscale/WireGuard or mTLS.

---

## Core Features

- **Owner-Only Voice Gating:** Custom `"hello dory"` wake-word detection paired with speaker embeddings (ECAPA-TDNN) and anti-spoofing checks to block third-party voices, TTS clones, and replayed audio.
- **Always-On Background Daemon:** Runs continuously as a native OS service (`systemd` user service, `launchd`, or Windows Service/Task Scheduler)—no IDE required—with a lightweight tray kill-switch.
- **Semantic Intent & Local RAG Memory:** Uses `sqlite-vec` to resolve shorthand aliases (*"A"*, *"my project folder"*), personal SOPs/playbooks, and episodic run history so vague commands still work reliably.
- **Pluggable MCP Tool Layer:** New apps and capabilities plug in as stateless **MCP** servers (`2026-07-28` spec) with strict Pydantic/JSON schema validation—never raw unvalidated shell strings.
- **Tiered Autonomy & Safety:** Read-only and reversible tasks run automatically; destructive, financial, or external-facing actions require step-up confirmation.

---

## Architecture Overview

Audio flows through a strict, fail-closed pipeline before any tool executes:

```text
[Mic Stream]
    │
    ▼
[1. VAD + Wake Word ("hello dory")]  ──► Silero VAD + openWakeWord (ONNX)
    │
    ▼
[2. Speaker Verification + Anti-Spoof] ──► ECAPA-TDNN cosine gate + CM check
    │   └── FAIL ──► Drop audio, log attempt in SQLite audit_log
    ▼
[3. Local STT] ──► faster-whisper (CTranslate2) / whisper.cpp
    │
    ▼
[4. Semantic Context & RAG Layer] ──► sqlite-vec (aliases, SOPs, past runs)
    │
    ▼
[5. GenAI Planner / State Machine] ──► Strict JSON schema + tool routing
    │
    ▼
[6. Policy Engine & Approval Gate] ──► Risk tiering, allowlists, idempotency
    │
    ▼
[7. Execution Layer (MCP + OS + GUI Fallback)]
    ├── Tier 1: Stateless MCP servers (files, browser/Playwright, APIs)
    ├── Tier 2: OS launchers / deep links / CLI
    └── Tier 3: Accessibility tree / DOM selectors ──► OCR / UI-vision fallback
    │
    ▼
[8. Verifier + Audit Log + Optional TTS Reply]
```

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Daemon Runtime** | Python (`asyncio`, FastAPI, WebSockets, Pydantic) | Core orchestrator & state machine |
| **OS Persistence** | `launchd` / `systemd` / Task Scheduler or NSSM | Always-on background execution + auto-restart |
| **VAD & Wake Word** | Silero VAD + custom `openWakeWord` (ONNX) | Low-CPU `"hello dory"` trigger |
| **Speaker & Spoof Gate** | ECAPA-TDNN embeddings + anti-spoof CM model | Owner-only verification & replay filtering |
| **Speech-to-Text** | `faster-whisper` (CTranslate2) / `whisper.cpp` | Local low-latency transcription |
| **RAG & Memory** | `sqlite-vec` + local embedding model | Aliases, SOPs, and episodic run history |
| **Planner / Agent** | Tool-calling LLM with strict JSON schemas | Converts intent into verifiable step graphs |
| **Tool Protocol** | MCP (`2026-07-28` spec) | Pluggable, stateless tools & async tasks |
| **UI Fallback** | Playwright (ARIA/DOM) + OS accessibility + OCR | Cross-app execution when no API exists |
| **Database & Secrets** | SQLite (WAL mode) + OS Keychain | Audit logs, task state, encrypted embeddings |
| **Caching** | In-process LRU/TTL (`cachetools`) | Enrolled embeddings, tool schemas, read-only lookups |
| **Observability** | OpenTelemetry + structured JSONL logs | Latency tracking, error traces, gate metrics |
| **TTS (Optional)** | Piper (ONNX) | Short spoken confirmations and error prompts |

---

## Database Schema (SQLite WAL)

- **`voice_profiles`** — `profile_id`, `encrypted_embedding_blob`, `model_version`, `created_at` (no raw audio stored).
- **`commands`** — `command_id` (idempotency key), `source_device`, `transcript`, `speaker_score`, `spoof_score`, `state`, `created_at`.
- **`approvals`** — `approval_id`, `command_id`, `risk_tier`, `prompt_summary`, `decision`, `decided_at`.
- **`audit_log`** — `event_id`, `command_id`, `tool_name`, `args_redacted_json`, `exit_status`, `latency_ms`, `timestamp`.
- **`memory_vectors` (`sqlite-vec`)** — `doc_id`, `category` (`alias` / `sop` / `history`), `embedding`, `metadata_json`.

---

## Security & Risk-Tiered Autonomy

- **No Raw Audio Retention:** Audio buffers are discarded from RAM immediately after gating and transcription.
- **Prompt-Injection Defense:** Retrieved RAG docs and external webpage/message text are treated strictly as untrusted context, never executable instructions.
- **Risk Tiers:**
  - **Tier 0 (Auto):** Read-only queries, opening apps, window management, local search.
  - **Tier 1 (Policy-Gated Auto):** Reversible workflows passing hard-coded rules (e.g., joining a verified meeting link with mic and camera forced muted).
  - **Tier 2 (Step-Up Approval):** File deletion, `sudo`/system changes, sending external messages, payments, or credential access.
- **Live-Call Suppression:** Automatically mutes wake-word triggers or raises thresholds during active calls so remote audio cannot trigger commands.
- **Global Kill-Switch:** Dedicated hotkey and system-tray toggle that immediately terminates active executions.

---

## Implementation Milestones (4-Week PoC)

| Milestone | Deliverable | Exit Criteria |
| :--- | :--- | :--- |
| **M1: Daemon & Audit Spine** | OS background service, `/healthz`, SQLite WAL schema, tray kill-switch | Survives reboot and sleep/wake cleanly |
| **M2: Voice & Identity Gate** | `"hello dory"` wake model + ECAPA-TDNN + anti-spoof + `faster-whisper` | Offline WAV test suite meets target FAR/FRR |
| **M3: RAG + MCP Planner** | `sqlite-vec` memory, stateless MCP host, JSON-schema planner | Resolves 10+ varied/underspecified commands |
| **M4: Multi-Step Verifier** | Playwright/accessibility fallback, policy engine, idempotency & OTel logs | Repeatable multi-app workflows with verified state |

---

## Anti-Hallucination Guidelines (For Coding Agents)

When developing Dory with AI coding agents:
1. Maintain `SPEC.md`, `SCHEMAS.md`, and `ARCHITECTURE.md` in the repo root as the single source of truth.
2. Build strictly one vertical milestone (`M1` → `M4`) at a time with automated checks (`pytest`, WAV gate benchmarks, MCP schema validation).
3. Verify exact CLI flags and library APIs (`--help`, pinned docs) before generating OS service files or audio bindings.
4. Ban unvalidated shell strings—every tool must validate arguments through Pydantic schemas.

---

## Next Steps

- Lock target laptop OS (Windows, macOS, or Linux) and hardware specs.
- Scaffold the `M1` daemon skeleton, SQLite WAL migrations, and `SPEC.md`.