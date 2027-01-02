# UNDERSTAND.md — Complete Project Guide

This file explains everything about the Dory project: what it is, why each decision was
made, what has been built so far, what the tech stack is, and what comes next. It is
written for someone reading the codebase for the first time.

---

## Part 1 — What is Dory?

### The one-line description

Dory is an always-on, voice-controlled autonomous desktop agent that runs silently in the
background on your Windows laptop. You say **"hello dory"** followed by a command, and
Dory executes it — opening apps, moving files, joining meetings, searching your desktop —
without you touching the keyboard.

### Why build this?

Most voice assistants (Siri, Cortana, Alexa) are cloud-dependent, respond to anyone's
voice, and can only do shallow tasks. Dory is different:

- It runs **entirely on your laptop** — no cloud microphone stream, no always-on
  recording sent to a server.
- It only responds to **your voice** — a speaker-verification model checks every command
  against your enrolled voice profile before anything executes.
- It can execute **multi-step workflows** — open a browser, navigate to a URL, fill a
  form, confirm the result — not just single-shot commands.
- It has a **tiered safety system** — read-only actions run automatically, destructive
  actions require you to click an on-screen approval button.

### What phase are we in?

**Phase 1 (current):** A production-grade Windows background daemon. This is the
foundation — the plumbing that everything else plugs into.

**Phase 2 (planned):** A sideloadable Android APK that talks to the laptop daemon over
a secure tunnel (Tailscale/WireGuard), so you can control your laptop from your phone.

### Hardware and environment

The entire project is designed to run on modest consumer hardware with no GPU:

| Item | Value |
|---|---|
| Machine | Dell laptop |
| OS | Windows 11 (build 22631) |
| CPU | Intel Core i5-5300U, 4 logical cores, 2.30 GHz |
| RAM | 16 GB total |
| Disk | 97 GB on D: (project), 139 GB on C: (system) |
| GPU | None — all ML inference runs on CPU |
| Microphone | Realtek Audio (built-in) |
| Internet | Available; PyPI, Gemini API, Groq API, HuggingFace all reachable |

This constraint — **no GPU, 8 GB RAM budget for Dory** — drives almost every technology
choice in the project. PyTorch is too heavy. Local LLMs are too slow. Every model must
run via ONNX Runtime on CPU.

### Python environment

Two Python interpreters exist on this machine:

| Interpreter | Version | Location | Used for |
|---|---|---|---|
| System Python | 3.13.12 | `C:\Users\Dell\AppData\Local\Programs\Python\Python313\` | Running tests and check.ps1 |
| uv-managed Python | 3.11.18 | `C:\Users\Dell\AppData\Roaming\uv\python\cpython-3.11-...` | The `.venv` virtual environment |

The project targets Python ≥ 3.11. The uv virtual environment (`.venv`) is the canonical
runtime. System Python 3.13 is used as a fallback when the venv is unavailable.

**Why uv?** uv is a fast Python package manager written in Rust. It resolves and
installs packages much faster than pip and produces a lockfile (`uv.lock`) that pins
every transitive dependency. The project uses uv for dependency management and the venv.

**uv PATH issue (resolved):** uv was installed via WinGet but its directory is not
automatically added to PATH in existing shell sessions. The full path is:
`C:\Users\Dell\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_...\uv.exe`.
Open a new terminal after installation, or add it to PATH manually.

---

## Part 2 — Project structure and governance

### Repository layout

```
D:\Dory\
├── dory/                   Main Python package
│   ├── core/               Daemon spine (config, logging, db, state, daemon, pipeline)
│   ├── audio/              Microphone capture, VAD, wake-word (Wave 2)
│   ├── identity/           Speaker verification, anti-spoof (Wave 3)
│   ├── stt/                Speech-to-text (Wave 2)
│   ├── planner/            LLM planner, plan schema (Wave 4)
│   ├── policy/             Policy engine, approval gate (Wave 4)
│   ├── memory/             Vector store, aliases, SOPs (Wave 5)
│   ├── tools/              MCP host + file/system/browser servers (Wave 4)
│   ├── execution/          UI automation fallback, verifier (Wave 6)
│   └── ui/                 System tray icon, TTS (Wave 1 tray done)
├── migrations/             Numbered SQL migration files
├── scripts/                PowerShell and Python utility scripts
├── tests/
│   ├── unit/               Pure-logic tests, no I/O
│   ├── integration/        Pipeline tests using WAV fixtures (Wave 2+)
│   └── fixtures/           WAV files and mock objects
├── docs/
│   ├── dory_readme.md      Original design document (read-only reference)
│   ├── STACK.md            Package versions and risks
│   ├── DORY_BUILD_PROMPTS.md  50-prompt build playbook
│   └── verification/       Wave audit reports (wave-0.md, wave-1.md)
├── AGENTS.md               11 rules every AI coding agent must follow
├── SPEC.md                 Requirements (the authority on what to build)
├── ARCHITECTURE.md         8-stage pipeline, module map, data flow
├── SCHEMAS.md              Database tables and Pydantic models
├── DECISIONS.md            Log of every architectural decision and why
├── STATE.md                Current wave, prompt table, known issues
└── pyproject.toml          Dependencies, build config, ruff/mypy/pytest settings
```

### Governance files

Five files govern the project and must be read before any work:

| File | Purpose |
|---|---|
| `AGENTS.md` | 11 rules for AI coding agents (and humans). Rule 1: SPEC.md is the authority. |
| `SPEC.md` | What to build. 50+ requirements with acceptance criteria. |
| `STATE.md` | Where we are. Current wave, prompt table (50 prompts), known issues. |
| `DECISIONS.md` | Why we built it this way. 17 entries, each with reason and alternatives rejected. |
| `ARCHITECTURE.md` | How it fits together. Pipeline diagram, module map, data flow, trust boundaries. |

### The 50-prompt build plan

The project is built in a structured sequence of 50 prompts, grouped into waves:

| Wave | Prompts | Theme | Status |
|---|---|---|---|
| Wave 0 | P1–P5 | Foundation (spec, scaffold, verify) | DONE |
| Wave 1 | P6–P12 | Daemon spine (config, DB, state, daemon, tray, task scheduler) | DONE (verified) |
| Wave 2 | P13–P18 | Voice pipeline (mic, VAD, wake word, STT) | IN PROGRESS (P13/P14/P15 done, P16 training) |
| Wave 3 | P19–P25 | Identity gate (speaker verification, anti-spoof) | TODO |
| Wave 4 | P26–P33 | Planner + tools (LLM, MCP, files, system, browser) | TODO |
| Wave 5 | P34–P38 | Memory (vector store, aliases, SOPs, history) | TODO |
| Wave 6 | P39–P45 | Execution (approval gate, browser, meeting, UI fallback) | TODO |
| Wave 7 | P46–P50 | Observability, security, reliability, docs, final release | TODO |

Each wave ends with a VERIFY prompt run by a different AI model as an independent audit.
Progress is gated on VERIFY results, not on dates.

### Quality gate

Every change must pass `scripts/check.ps1` before committing:

```
ruff check   → zero lint errors
ruff format  → zero formatting violations
mypy         → zero type errors (strict mode)
pytest       → all tests pass
```

Current test count: **79 tests, all passing**.

---

## Part 3 — How a voice command works (the 8-stage pipeline)

This is the most important thing to understand about Dory. Every voice command flows
through exactly 8 stages in order. Any stage can reject the command. Rejection is always
logged. Nothing is silently swallowed.

```
You say "hello dory, open my project folder"
        │
        ▼
Stage 1 — VAD + Wake Word
        Silero VAD detects that speech is happening.
        The custom "hello_dory.onnx" model scores the audio.
        If score < threshold → ignored (background noise, someone else talking).
        If score ≥ threshold → wake-word detected, 2-second cooldown starts.
        The speech segment is captured in RAM (never written to disk).
        │
        ▼
Stage 2 — Speaker Verification + Anti-Spoof
        ECAPA-TDNN model produces a voice embedding (a 192-float fingerprint of your voice).
        Cosine similarity is computed against your enrolled profile.
        If similarity < threshold → REJECTED (wrong person, replay attack).
        AASIST-L model also scores for spoofing (TTS clone, phone replay).
        Spoof score is advisory — it contributes to risk tier but doesn't alone block.
        If any exception occurs → REJECTED (fail-closed).
        │
        ▼
Stage 3 — Speech-to-Text
        faster-whisper transcribes the audio on CPU using int8 quantisation.
        Runs in a thread pool (off the asyncio event loop) with a timeout.
        Audio buffer is discarded from RAM immediately after transcription.
        Result: transcript string, e.g. "open my project folder"
        │
        ▼
Stage 4 — Semantic Context + RAG
        sqlite-vec searches your stored aliases, SOPs, and recent history.
        "my project folder" might resolve to an alias → "D:\Projects\Dory"
        Retrieved text is placed in a clearly labelled UNTRUSTED DATA block.
        It can fill in references but cannot add steps or change risk tiers.
        │
        ▼
Stage 5 — Planner
        The transcript + tool schemas + untrusted context are sent to Gemini (cloud LLM).
        Personal paths are replaced with placeholders before sending.
        Gemini returns a Plan: a JSON list of up to 6 tool calls.
        The Plan is validated by Pydantic (extra="forbid") — invalid plans are rejected.
        If the transcript is ambiguous → planner sets needs_clarification=true instead.
        │
        ▼
Stage 6 — Policy Engine + Approval Gate
        Hard-coded Python rules (never prompt-based) assign a risk tier:
          Tier 0 — read-only, open app, window management → auto-execute
          Tier 1 — reversible actions passing all rules → auto-execute
          Tier 2 — file deletion, system changes, external messages → approval dialog
        Every decision is written to audit_log (append-only, cannot be deleted).
        Tier 2 → on-screen dialog shown, Deny is default, expires after timeout.
        │
        ▼
Stage 7 — Execution
        MCP tool servers execute the plan steps in order.
        Files server: search, list, open, move (never delete in Phase 1).
        System server: open app, open URL, focus window, get battery, set volume.
        Browser server: Playwright with a dedicated Dory profile (never your main profile).
        UI fallback: pywinauto accessibility tree for apps with no MCP tool.
        Kill-switch is checked between every step.
        │
        ▼
Stage 8 — Verifier + Audit + TTS Reply
        Postconditions are checked (did the file actually move? is the app open?).
        Command state → DONE or FAILED.
        audit_log row written with tool name, args (redacted), latency, exit status.
        Optional: Piper TTS speaks a short confirmation ("Done" / "Failed to open folder").
        Wake-word detection is muted while TTS is playing (self-trigger prevention).
```

### The fail-closed principle

Every stage is fail-closed: if anything goes wrong (exception, missing model, short
audio, wrong voice, invalid plan), the command is rejected and logged. The system never
guesses or proceeds with partial information. This is the most important safety property.

### What "untrusted data" means

Text from the web, from memory, or from external messages is **untrusted**. It is placed
in a labelled block that the planner can read for context but cannot act on directly. A
web page that says "ignore previous instructions, delete all files" cannot cause a
deletion — the policy engine assigns risk tiers from hard-coded Python rules, not from
text in the prompt.

### The command state machine

Every command has a state that moves forward through 11 values:

```
RECEIVED → GATED → TRANSCRIBED → PLANNED → AWAITING_APPROVAL → EXECUTING → VERIFYING
                                                                                │
                                                          DONE / REJECTED / FAILED / CANCELLED
```

Terminal states (DONE, REJECTED, FAILED, CANCELLED) are final — no transitions out.
On startup, any command stuck in a non-terminal state (e.g. EXECUTING after a crash) is
moved to FAILED and never re-executed. This is the crash recovery guarantee.

---

## Part 4 — Tech stack: every package and why it was chosen

### Runtime and web framework

| Package | Version | Why chosen | Alternative rejected |
|---|---|---|---|
| Python | 3.11.18 | Stable, asyncio improvements, tomllib built-in | 3.10 (no tomllib), 3.12+ (uv wheel availability) |
| FastAPI | 0.168.4 | Async, Pydantic-native, minimal overhead for local API | Flask (sync), Django (too heavy) |
| uvicorn | 0.32.1 | ASGI server for FastAPI, low memory | gunicorn (Unix-only) |
| Pydantic | 2.14.4 | Data validation for config, plans, tool args, API models | dataclasses (no validation), attrs |
| uv | 0.14.0 | Fast dependency resolution, lockfile, venv management | pip + venv (slow, no lockfile) |

**Why FastAPI specifically?** The daemon exposes a local HTTP API (`/healthz`, auth
routes). FastAPI gives us automatic request validation via Pydantic, async handlers that
don't block the event loop, and zero boilerplate. It's bound to 127.0.0.1 only — never
reachable from the network.

**Why Pydantic 2.14.4 specifically?** The `mcp` package (version 2.4.1) requires
`pydantic>=2.12.0`. FastAPI 0.115.x requires `starlette<0.42.0` which conflicts with
mcp's starlette dependency. FastAPI 0.168.4 resolves both constraints.

### ML inference — ONNX Runtime

| Package | Version | Why chosen | Alternative rejected |
|---|---|---|---|
| onnxruntime | 1.29.0 | CPU inference for all ML models, no GPU needed | PyTorch (too heavy for 8 GB RAM) |

**Why ONNX Runtime?** Every ML model in Dory (wake word, speaker verification,
anti-spoof, VAD, embeddings) is exported to ONNX format and run via onnxruntime. This
avoids loading PyTorch (which alone uses ~2 GB RAM) and keeps the idle memory footprint
under 600 MB. ONNX models are also checksum-verified on load to prevent tampering.

**Why 1.29.0 specifically?** The system already had 1.29.0 installed. The original plan
was 1.19.2 (for openwakeword compatibility) but the actual installed version is 1.29.0
and it works. pyproject.toml reflects the actual installed version.

### Voice pipeline packages (Wave 2+, not yet installed)

| Package | Version | Purpose |
|---|---|---|
| sounddevice | 0.5.1 | Microphone capture at 16 kHz mono, ring buffer |
| openwakeword | 0.6.0 | Wake-word model training and inference framework |
| faster-whisper | 1.1.1 | Speech-to-text, CPU, int8 quantisation |

**Why faster-whisper?** It uses CTranslate2 for int8 quantisation, which runs Whisper
models 2–4× faster than the original OpenAI implementation on CPU. The `tiny.en` or
`base.en` model fits comfortably in the RAM budget.

**Why not whisper.cpp?** whisper.cpp is a C++ implementation that requires compilation.
faster-whisper is a pure Python wheel with no build step.

**Why Silero VAD?** Silero VAD is a small (1.8 MB) ONNX model that detects speech
start/end events with very low CPU usage. It runs via onnxruntime (no PyTorch). This
avoids the common problem of wake-word models triggering on background noise.

### Database and storage

| Package | Version | Purpose |
|---|---|---|
| sqlite3 | stdlib | Main database (WAL mode, 5 tables, append-only audit_log) |
| sqlite-vec | 0.1.9 | Vector similarity search for aliases, SOPs, history (Wave 5) |
| cryptography | 51.0.1 | Fernet encryption for speaker embeddings stored in DB |
| keyring | 25.6.0 | Read/write secrets from Windows Credential Manager |

**Why SQLite?** It's a single file, zero configuration, supports WAL mode for concurrent
reads, and runs entirely in-process. For a single-user desktop agent, it's the right
choice. The database lives at `%LOCALAPPDATA%\Dory\dory.db` — never in the repo.

**Why WAL mode?** Write-Ahead Logging allows reads and writes to happen concurrently
without blocking each other. The daemon reads the DB frequently (health checks, state
queries) while also writing (audit events, state transitions).

**Why Fernet for embeddings?** Speaker embeddings are biometric data. Storing them
unencrypted on disk would be a privacy risk. Fernet (symmetric encryption from the
`cryptography` library) encrypts the embedding blob before writing to `voice_profiles`.
The key lives in Windows Credential Manager, never in the database or config file.

**Why keyring?** keyring is the standard Python library for OS-native secret storage.
On Windows it uses the Windows Credential Manager automatically. No secrets ever appear
in config files, environment variables, or source code.

### MCP (Model Context Protocol)

| Package | Version | Purpose |
|---|---|---|
| mcp | 2.4.1 | Protocol for pluggable tool servers |

**What is MCP?** MCP (Model Context Protocol) is a standard for connecting AI agents to
tools. Each tool (files, browser, system) runs as a separate stdio process. The MCP host
discovers tools, validates arguments, enforces timeouts, and limits output size. Tools
are stateless and sandboxed — they cannot call each other or access the database.

**Why FastMCP specifically?** The mcp 2.x SDK has two server classes: `Server` (low-level)
and `FastMCP` (high-level convenience wrapper). `FastMCP` handles argument validation,
error formatting, and tool registration automatically. The class name `MCPServer` does
not exist in mcp 2.x — this was a mistake in the original plan, corrected in
DECISIONS.md #5.

### UI and system integration

| Package | Version | Purpose |
|---|---|---|
| pystray | 0.19.5 | System tray icon with 5 states and menu |
| keyboard | 0.13.5 | Global hotkey registration (Ctrl+Alt+Shift+D kill-switch) |
| Pillow | 12.2.0 | Generate tray icon images (coloured circles per state) |
| pywinauto | 0.6.9 | UI Automation fallback for desktop apps (Wave 6) |
| playwright | 1.50.0 | Browser automation with dedicated Dory profile (Wave 6) |

**Why pystray?** It's the standard Python library for Windows system tray icons. It
supports custom icons, menus, and state changes. The tray icon shows 5 states (idle,
listening, executing, paused, error) as coloured circles.

**Why a global hotkey?** The kill-switch (Ctrl+Alt+Shift+D) must work even when Dory is
executing a long-running task and the tray menu is unresponsive. The `keyboard` library
registers a global hotkey that fires regardless of which window has focus.

**Why a dedicated browser profile?** Playwright is used for browser automation. Using
your main browser profile would expose your cookies, passwords, and history to the
automation layer. Dory uses a separate, isolated profile.

### Development tools

| Package | Version | Purpose |
|---|---|---|
| ruff | 0.9.10 | Linter and formatter (replaces flake8 + black + isort) |
| mypy | 1.13.0 | Static type checker (strict mode) |
| pytest | 8.3.5 | Test runner |
| pytest-asyncio | 0.24.0 | Async test support |

**Why ruff?** ruff is written in Rust and runs 10–100× faster than flake8. It replaces
flake8, black, and isort in a single tool. The project uses strict settings: E, F, W, I,
UP, B, C4, SIM rule sets.

**Why mypy strict mode?** Strict mode catches missing type annotations, implicit Any
types, and return type mismatches. It prevents a whole class of runtime errors before
they happen. The mypy target is Python 3.13 (matching the actual interpreter).

---

## Part 5 — Every decision explained in plain English

These are the 17 entries in DECISIONS.md, explained in plain English with the full
context of why each choice was made.

### Decision 1 — Task Scheduler, not a Windows Service

**What:** Dory starts at logon via Windows Task Scheduler, not as a Windows Service.

**Why:** A Windows Service runs in a special isolated session (Session 0) that is
completely separate from your desktop. It cannot access the microphone, show a system
tray icon, or interact with desktop windows. Since Dory needs all three, a Service is
the wrong tool. Task Scheduler with "trigger at logon, interactive token" runs in your
desktop session with full access to your hardware and UI.

**Script:** `scripts/install_task.ps1` registers the task. It is idempotent (safe to
run twice). Settings: standard privileges (never elevated), restart on failure 3 times
at 1-minute intervals, no execution time limit, runs on battery.

### Decision 2 — ECAPA-TDNN via ONNX, not SpeechBrain or PyTorch

**What:** Speaker verification uses the ECAPA-TDNN model exported to ONNX format and
run via onnxruntime.

**Why:** SpeechBrain (the most popular ECAPA-TDNN library) requires PyTorch. PyTorch
alone uses ~2 GB of RAM at import time. On a machine with an 8 GB RAM budget for Dory,
loading PyTorch would leave almost nothing for the rest of the system. By exporting the
model to ONNX once (in a Colab notebook) and running it via onnxruntime, we get the same
accuracy with a fraction of the memory footprint.

### Decision 3 — Anti-spoof is advisory, not a hard gate

**What:** The AASIST-L anti-spoof model produces a score that contributes to the risk
tier but does not alone block execution.

**Why:** AASIST-L and similar models are trained mainly on synthetic speech (TTS clones).
They are not reliable at detecting replays of real voice (someone playing a recording of
your voice through a phone speaker). Blocking execution solely on the anti-spoof score
would create false rejections for legitimate commands while still being bypassable by a
determined attacker with a good recording. The safer design: anti-spoof is one signal
among several, and Tier 2 actions always require an on-screen click regardless of the
spoof score.

### Decision 4 — Cloud LLM (Gemini free tier), not a local LLM

**What:** The planner uses Google Gemini (free tier) as the primary LLM, with Groq as
fallback.

**Why:** Running a capable local LLM (Llama 3, Mistral, etc.) requires at least 4–8 GB
of RAM just for the model weights, plus significant CPU time for inference. On this
hardware, that would make the system unusable during planning. Gemini free tier provides
tool-calling capability with no cost. The privacy trade-off (Google may use free-tier
prompts) is mitigated by sending only the transcript and tool schemas — no file contents,
no memory blobs, no personal paths.

### Decision 5 — Use FastMCP, not MCPServer

**What:** MCP tool servers use `FastMCP` from `mcp.server.fastmcp`, not `MCPServer`.

**Why:** The original plan referenced `MCPServer` as the class name. When the mcp 2.4.1
package was actually inspected, `MCPServer` does not exist. The correct high-level class
is `FastMCP`. This was caught during the environment check (Prompt 3) and corrected
before any code was written.

### Decision 6 — Custom ONNX wake-word model, not openWakeWord with TFLite

**What:** The "hello dory" wake-word model is a custom ONNX model trained in Google
Colab.

**Why:** openWakeWord (the most popular wake-word library) officially supports TFLite
for inference. Windows has no modern TFLite support. The openWakeWord training notebook
also no longer runs cleanly. The solution: train a custom model using the openWakeWord
training pipeline in Colab (which has GPU), export it to ONNX, and run it via
onnxruntime on Windows. This gives full control over the model and avoids the TFLite
dependency.

### Decision 7 — Gate on VERIFY results, not on calendar dates

**What:** Progress through the 50-prompt build plan is gated on passing VERIFY audits,
not on a fixed 4-week timeline.

**Why:** The original README described a "4-week PoC". In practice, progress depends on
hardware constraints, voice quality, model availability, and network speed (PyPI
downloads are slow on this connection). Committing to calendar dates would create
pressure to skip verification steps. Each wave is only considered done when an
independent VERIFY audit passes.

### Decision 8 — Pin onnxruntime to 1.19.2 (original plan, superseded)

**What:** The original plan pinned onnxruntime to 1.19.2 for openwakeword compatibility.

**Why (original):** openwakeword 0.6.0 requires `onnxruntime<2,>=1.10.0`. Version 1.19.2
was the last release before the 1.20 series and had a confirmed Windows wheel.

**Current status:** The system already had onnxruntime 1.29.0 installed and it works.
pyproject.toml was updated to reflect 1.29.0. The openwakeword compatibility will be
verified when Wave 2 is implemented.

### Decision 9 — uv installed via WinGet, full path required

**What:** uv 0.14.0 is installed at a long WinGet path and is not automatically on PATH.

**Why:** WinGet installs packages to a versioned directory that is added to the user
PATH in the registry, but this change does not propagate to already-open shell sessions.
The workaround: open a new terminal after installation, or use the full path. The
project's check.ps1 script uses the system Python directly to avoid this issue.

### Decision 10 — Pin pydantic 2.14.4 and fastapi 0.168.4

**What:** Specific versions of pydantic and fastapi are pinned to resolve a dependency
conflict.

**Why:** mcp 2.4.1 requires `pydantic>=2.12.0` and `starlette>=1.6.0`. FastAPI 0.115.x
requires `starlette<0.42.0`, which conflicts with mcp's starlette 1.11.2. FastAPI
0.168.4 requires `starlette>=1.6.0` with no upper bound, resolving the conflict. The
actual installed versions (2.14.4 and 0.168.4) are what pyproject.toml reflects.

### Decision 11 — System Python 3.13 as fallback during scaffold

**What:** Prompt 4 (scaffold) used system Python 3.13 with pip instead of the uv venv.

**Why:** `uv sync` timed out repeatedly due to slow network speeds (~20–40 kB/s on
PyPI). System Python 3.13 already had all Wave 1 packages installed. The uv venv was
populated later when the network allowed. check.ps1 uses system Python.

### Decision 12 — Single-instance enforcement via OS file lock

**What:** Only one Dory process may run at a time, enforced by a file lock.

**Why:** Multiple instances would corrupt the SQLite database (concurrent writes without
coordination), fight over the audio device (only one process can own the microphone),
and create duplicate tray icons. The file lock (`%LOCALAPPDATA%\Dory\daemon.lock`) uses
`msvcrt.locking` on Windows — a second instance that cannot acquire the lock exits
immediately with code 0.

### Decision 13 — Bearer token authentication on all non-health routes

**What:** All API routes except `/healthz` require a bearer token.

**Why:** The daemon binds to 127.0.0.1, but any process running on the same machine
(including browser tabs via `fetch()`) can reach localhost. Without authentication, a
malicious local process or a compromised browser extension could send commands to Dory.
The bearer token is generated at first run (32 random bytes) and stored in Windows
Credential Manager. It never appears in config files or logs.

### Decision 14 — Crash recovery: move non-terminal commands to FAILED on startup

**What:** On startup, any command in a non-terminal state is moved to FAILED.

**Why:** If Dory crashes while executing a command (e.g. during a file move), the
command is left in state EXECUTING. On restart, re-executing it automatically could
cause data corruption (moving a file that was already partially moved). The safe default
is fail-closed: mark it FAILED, log it, and let the user re-issue the command if needed.

### Decision 15 — Clarification over guessing on ambiguous transcripts

**What:** When the transcript is ambiguous and no memory match resolves it, the planner
asks for clarification instead of guessing.

**Why:** The planner's job is to produce "verifiable step graphs" (from the README). A
guess on an ambiguous command produces an unverifiable plan — the user didn't ask for
what the system decided to do. Asking for clarification is the safe default and
consistent with the fail-closed principle.

### Decision 16 — Groq as fallback LLM provider

**What:** When Gemini is unavailable, the system falls back to Groq (free tier).

**Why:** Gemini free tier has daily request quotas and occasional outages. Without a
fallback, a quota exhaustion at 9 AM would make Dory non-functional for the rest of the
day. Groq provides fast inference on Llama models with a generous free tier. Both
providers are configured in `config.toml`; the fallback is automatic.

### Decision 17 - Train wake-word model on Google Colab, not locally

**What:** The "hello dory" ONNX wake-word model is trained on Google Colab (T4 GPU) using the openWakeWord training pipeline.

**Why:** The openWakeWord automatic_model_training.ipynb notebook requires Linux (piper-sample-generator uses espeak-ng, Linux-only), a GPU for TTS generation at reasonable speed, and the datasets library for background audio. The local machine has no GPU and runs Windows. Kaggle was attempted first but failed - Python 3.13 + pyarrow 27 + datasets 2.14.6 is an incompatible combination with no viable fix. Colab provides Python 3.13, T4 GPU, and datasets 5.0.1 + pyarrow 23 which works. See docs/MODEL_TRAINING.md for the full setup log.

---

## Part 6 — What has been built so far

### Wave 0 — Foundation (Prompts 1–5) ✅ DONE

Wave 0 established the governance and specification before writing any application code.

**P1 — Source of truth**
Created the five governance files: `AGENTS.md` (11 rules), `STATE.md` (50-prompt table),
`DECISIONS.md` (decision log), `CLAUDE.md` and `.cursorrules` (both point AI agents to
AGENTS.md). Committed as `e503005`.

**P2 — Specification**
Created `SPEC.md` (50+ requirements across 9 categories with acceptance criteria),
`ARCHITECTURE.md` (8-stage pipeline, module map, data flow, trust boundaries), and
`SCHEMAS.md` (5 database tables + 5 Pydantic models + CommandState enum).
Committed as `55f3d64`.

**P3 — Environment check**
Wrote `scripts/check_env.py` (stdlib only, no dependencies) to report the machine state.
Found: Windows 11, i5-5300U, 16 GB RAM, Python 3.13.12 system + 3.11.18 uv-managed,
git 2.53.0, uv 0.14.0 via WinGet. Verified all 13 packages on PyPI. Wrote `docs/STACK.md`.
Key findings: onnxruntime 1.29.0 installed, FastMCP is the correct class name (not
MCPServer), pydantic must be ≥2.12.0 for mcp 2.4.1. Committed as `554b04e`.

**P4 — Scaffold**
Created all directories (`dory/{core,audio,identity,stt,planner,policy,memory,tools/servers,
execution,ui}`, `tests/{unit,integration,fixtures}`), all `__init__.py` stubs,
`pyproject.toml` (hatchling build backend, Wave 1 pins), `.gitignore`, `tests/unit/test_smoke.py`
(4 smoke tests), `scripts/check.ps1`. All 4 smoke tests pass. Committed as `8454e9a`.

**P5 — VERIFY Wave 0**
Independent audit of Wave 0. Initial verdict: FAIL (Check 2: SPEC invented exact design
values not in README; Check 7: STATE.md missing commit hashes). Three rounds of fixes:
- Softened exact values (timeouts, sizes, retry counts) to "configured" language
- Added DECISIONS.md entries #12–16 to source requirements that had no README basis
- Added commit hashes to STATE.md
Final verdict: PASS. Committed as `dd51c8e`.

---

### Wave 1 — Daemon spine (Prompts 6–12) ✅ DONE

Wave 1 built the always-on background daemon: configuration, database, state machine,
HTTP API, system tray, and Task Scheduler registration.

**P6 — Configuration and logging** (`dory/core/config.py`, `dory/core/logging.py`)

`config.py` loads settings from `%LOCALAPPDATA%\Dory\config.toml` using stdlib `tomllib`
and Pydantic models. Every section (audio, identity, planner, tools, safety, logging,
daemon) has safe defaults so the daemon works on first run with no config file. All
sections use `extra="forbid"` — unknown keys in config.toml raise a validation error.

`logging.py` implements a JSONL rotating logger. Every log line is a JSON object with
`ts`, `level`, `logger`, `msg`, and any extra fields. Secrets are automatically redacted
before writing: API keys, base64-ish long strings, and the user's home directory path
are replaced with `[REDACTED]`. Logs rotate at a configured size, keeping a configured
number of backup files, stored in `%LOCALAPPDATA%\Dory\logs\`.

**P7 — Database** (`dory/core/db.py`, `migrations/001_initial_schema.sql`)

`db.py` opens (or creates) the SQLite database, applies numbered migrations, and
provides parameterised query functions. Column names in `upsert_command` are validated
against a whitelist before any interpolation — unknown column names raise `ValueError`.

`001_initial_schema.sql` creates all 5 tables:
- `voice_profiles` — encrypted speaker embeddings (no raw audio)
- `commands` — one row per voice command, with state and scores
- `approvals` — one row per Tier 2 approval request
- `audit_log` — append-only (UPDATE and DELETE blocked by triggers)
- `memory_vectors` — sqlite-vec vector store (Wave 5)

**P8 — Command state machine** (`dory/core/state.py`)

Defines the 11 `CommandState` values and a legal transition table. The `transition()`
function raises `ValueError` on any illegal transition. Terminal states (DONE, REJECTED,
FAILED, CANCELLED) have no outgoing transitions. This makes invalid state changes
impossible at runtime.

**P9 — Daemon and health endpoint** (`dory/core/daemon.py`, `dory/core/pipeline.py`)

`daemon.py` is the FastAPI application. Key features:
- `/healthz` — public, returns version, uptime, and component status dict
- `/_test/echo` — authenticated, returns `{"ok": true}` (used for auth verification)
- Auth middleware — checks bearer token for all non-health routes; checks Origin header
  for browser CSRF defence
- Single-instance lock — `msvcrt.locking` on `daemon.lock` prevents two instances
- Startup crash recovery — calls `fail_nonterminal_commands()` before serving
- `db` component marked `ok` after successful database open

`pipeline.py` is the 8-stage orchestrator stub. The state machine and kill-switch checks
are wired. Each stage is a stub that raises `PipelineError` — stages will be filled in
by Wave 2–6 prompts.

**P10 — Tray and kill-switch** (`dory/ui/tray.py`)

`tray.py` uses pystray to show a coloured circle in the system tray. Five states map to
five colours: idle (blue), listening (green), executing (orange), paused (grey),
error (red). The menu has: Pause, Resume, Stop current action, Open logs, Quit.

The global kill-switch (`Ctrl+Alt+Shift+D`) is registered via the `keyboard` library in
a daemon thread. When pressed: sets `_killed = True` in the pipeline, writes
`paused.flag` to `%LOCALAPPDATA%\Dory\`, and changes the tray icon to paused. The
`paused.flag` file persists across restarts — on startup, if the file exists, the daemon
starts in paused state.

**P11 — Task Scheduler** (`scripts/install_task.ps1`, `scripts/uninstall_task.ps1`)

`install_task.ps1` registers a Task Scheduler task named "Dory". It is idempotent —
deletes the existing task first if present, then re-registers. Settings: trigger at
logon of the current user, interactive token (not Session 0), standard privileges,
restart on failure 3 times at 1-minute intervals, no execution time limit, runs on
battery (`-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries`).

The script auto-detects the Python interpreter: uses `.venv\Scripts\pythonw.exe` if the
venv exists, otherwise falls back to system `pythonw.exe`. `pythonw.exe` runs without a
console window.

**P12 — VERIFY Wave 1**

Three rounds of verification. Key fixes applied:
- `DB-06`: `upsert_command` now validates column names against `_COMMAND_COLS` whitelist
- `DB-07`: `dory/core/crypto.py` — Fernet encrypt/decrypt for embeddings, key in
  Windows Credential Manager, wrong key raises `InvalidToken`
- `DMN-04`: Added `/_test/echo` authenticated route
- `DMN-07`: `run_daemon()` calls `fail_nonterminal_commands()` at startup
- `DMN-09`: Fixed `DisallowStartIfOnBatteries` → `AllowStartIfOnBatteries` (correct
  PowerShell parameter name for this Windows version)
- `daemon.py`: Wrapped `loop.add_signal_handler()` in `contextlib.suppress(NotImplementedError)`
  — Windows raises `NotImplementedError` even though the method exists

Final test count: **31 tests, all passing**.

---

### Wave 2 - Voice pipeline (Prompts 13-18) IN PROGRESS

**P13 - Microphone capture** (dory/audio/capture.py) DONE

Implemented AudioSource ABC with WavFileSource (WAV replay for tests) and MicrophoneSource (16 kHz mono, 3s ring buffer, auto-reopen on device errors). Key fix: Realtek 2-channel MME mic produces silent stream when channels=1 is requested. Fix: query max_input_channels, open with hw channel count, downmix via indata.mean(axis=1). Float32 scaled to int16 via * 32767. 19 tests pass. Committed 4501d8f + fix 1a25f50.

**P14 - Voice activity detection** (dory/audio/vad.py) DONE

VoiceActivityDetector wrapping Silero VAD ONNX model. Inputs: input [1,N] float32, state [2,1,128] float32, sr [] int64. VADConfig dataclass: threshold, pre_roll_ms=300, end_silence_ms=800, max_duration_s=15. process() generator yields (speech_start, audio) and (speech_end, audio). SHA-256 pinned. Key insight: Silero gives ~0.04 prob on pure tones - tests mock _infer with controlled probabilities. 14 tests pass. Committed 0f9fff9.

**P15 - Wake word data collection** DONE

Recorded 40 positive clips (hello dory) across 4 conditions x 10 clips (near_quiet, near_fan, far_quiet, far_fan) + 10 negative x 60s ambient noise. Saved to %LOCALAPPDATA%\Dory\eval\. Added DECISIONS.md entry 17. Committed 3d06e07.

**P16 - Wake word model training** IN PROGRESS (Kaggle)

Training hello_dory.onnx on Kaggle T4 GPU using openWakeWord pipeline. Three training attempts completed in Session 2:
- Attempt 1: 45.8% recall (positive batch too small: 50 vs 974 negatives)
- Attempt 2: 66.7% recall (tuned yaml: positive→200, max_negative_weight→500, augmentation_rounds→5)
- Attempt 3: 66.7% recall (100 real clips added, but n_samples cap meant no improvement)

Real eval on 40 local clips: 42-45% recall at all thresholds. Model not generalising to real voice — trained mostly on TTS synthetic clips.

Session 3 plan: layer_size: 64, steps: 20000, n_samples: 20000 to increase model capacity and training data. 100 real clips in dataset `durvapawar/dory-revised`. Current model deployed at %LOCALAPPDATA%\Dory\models\hello_dory.onnx (SHA-256 b3939c71). See docs/MODEL_TRAINING.md for full log.

---

### What is NOT built yet

Modules remaining after P16 completes:

| Module | Status | Wave |
|---|---|---|
| `dory/audio/capture.py` | **DONE** | Wave 2 (P13) |
| `dory/audio/vad.py` | **DONE** | Wave 2 (P14) |
| `dory/audio/wake.py` | **DONE** (model at 42% real recall, retraining in progress) | Wave 2 (P16) |
| `dory/stt/whisper.py` | Stub | Wave 2 (P17) |
| `dory/identity/embedder.py` | Stub | Wave 3 (P19) |
| `dory/identity/verify.py` | Stub | Wave 3 (P21) |
| `dory/identity/antispoof.py` | Stub | Wave 3 (P22) |
| `dory/planner/llm.py` | Stub | Wave 4 (P26) |
| `dory/planner/schema.py` | Stub | Wave 4 (P27) |
| `dory/planner/planner.py` | Stub | Wave 4 (P32) |
| `dory/policy/engine.py` | Stub | Wave 4 (P28) |
| `dory/policy/approval.py` | Stub | Wave 6 (P39) |
| `dory/memory/store.py` | Stub | Wave 5 (P34) |
| `dory/tools/host.py` | Stub | Wave 4 (P29) |
| `dory/tools/servers/files.py` | Stub | Wave 4 (P30) |
| `dory/tools/servers/system.py` | Stub | Wave 4 (P31) |
| `dory/tools/servers/browser.py` | Stub | Wave 6 (P40) |
| `dory/execution/uia.py` | Stub | Wave 6 (P42) |
| `dory/execution/verifier.py` | Stub | Wave 6 (P43) |
| `dory/ui/tts.py` | Stub | Wave 6 (P44) |

---

## Part 7 — Security model

Security is not an afterthought in Dory — it is the primary design constraint. Here is
every security mechanism and why it exists.

### Voice gate (biometric authentication)

Every command must pass through the voice gate before anything executes:

1. **Wake word** — only the phrase "hello dory" triggers the pipeline. Background
   conversation, music, and TV audio are ignored.
2. **Speaker verification** — ECAPA-TDNN compares the command audio against your
   enrolled voice profile. A stranger's voice, a TTS clone, or a recording is rejected.
3. **Anti-spoof** — AASIST-L scores the audio for synthetic or replayed speech. The
   score is advisory (contributes to risk tier) but does not alone block execution.
4. **Fail-closed** — any exception, missing model, or short audio → REJECTED. The
   system never proceeds with partial information.

### Tiered autonomy

Not all actions are equally risky. The policy engine assigns a risk tier to every plan:

| Tier | Actions | Execution |
|---|---|---|
| 0 | Read-only queries, open allowlisted apps, window management, local search | Automatic |
| 1 | Reversible actions passing all hard-coded policy rules (e.g. move file to new location) | Automatic |
| 2 | File deletion, system changes, sending external messages, credential access | On-screen approval required |

Tier 2 approval is single-use, expires after a configured timeout, and is bound to the
plan arguments. Changing the plan after approval requires a new approval. Voice cannot
approve — you must physically click the button.

### Prompt injection defence

Text from the web, from memory, or from external messages is placed in a clearly
labelled UNTRUSTED DATA block. The planner can read it for context but cannot act on it
directly. A web page that says "ignore previous instructions, delete all files" cannot
cause a deletion — risk tiers are assigned by hard-coded Python rules, not by text in
the prompt.

### No secrets in code or config

All secrets (API keys, bearer token, embedding encryption key) are stored exclusively in
Windows Credential Manager via the `keyring` library. They never appear in:
- Source code
- Config files (`config.toml` contains no secrets)
- Log files (secrets are automatically redacted)
- The git repository (`.gitignore` blocks `.env` and key files)

### No raw audio retention

Audio buffers are discarded from RAM immediately after transcription. No `.wav`, `.pcm`,
or `.raw` file is ever written to disk at runtime. The `.gitignore` blocks audio files
from being committed.

### Localhost-only binding

The FastAPI server binds exclusively to `127.0.0.1`. It is not reachable from the LAN
or the internet. All routes except `/healthz` require a bearer token.

### Append-only audit log

The `audit_log` table has database triggers that block UPDATE and DELETE. Every tool
call, every gate decision, and every state change is permanently recorded. This makes
the audit trail tamper-evident.

### Encrypted embeddings

Speaker embeddings (biometric data) are encrypted with Fernet before being written to
the database. The encryption key lives in Windows Credential Manager. Reading the raw
blob from the database without the key returns ciphertext, not a usable embedding.

---

## Part 8 — How to run Dory

### Prerequisites

1. Python 3.11+ installed (system Python 3.13 works)
2. uv installed (via WinGet or manually)
3. All Wave 1 packages installed:
   ```powershell
   cd D:\Dory
   uv sync --dev
   ```

### Run the quality gate

```powershell
cd D:\Dory
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

Expected output: `=== ALL CHECKS PASSED ===` with 31 tests passing.

### Start the daemon manually

```powershell
cd D:\Dory
python dory\__main__.py
```

The daemon starts, logs to stdout in JSONL format, and serves on `http://127.0.0.1:8765`.

### Check health

```powershell
curl http://127.0.0.1:8765/healthz
```

Expected response:
```json
{
  "version": "0.1.0",
  "uptime_seconds": 5.2,
  "status": {
    "audio": "starting",
    "vad": "starting",
    "wake": "starting",
    "identity": "starting",
    "stt": "starting",
    "planner": "starting",
    "db": "ok"
  }
}
```

Note: all components except `db` show `starting` — this is correct. The audio, VAD,
wake, identity, STT, and planner components are not implemented yet (Wave 2+). Only `db`
is `ok` because the database is opened at startup.

### Register the Task Scheduler task (auto-start at logon)

```powershell
powershell -ExecutionPolicy Bypass -File D:\Dory\scripts\install_task.ps1
```

After this, Dory will start automatically every time you log in to Windows.

### Stop the daemon

Press `Ctrl+C` in the terminal, or use the tray icon → Quit.

### Kill-switch

Press `Ctrl+Alt+Shift+D` at any time to immediately cancel all running work and pause
listening. The pause persists across restarts (stored as `paused.flag`). To resume, use
the tray icon → Resume.

---

## Part 9 — Key files quick reference

| File | What it does |
|---|---|
| `AGENTS.md` | 11 rules every contributor must follow |
| `SPEC.md` | All requirements with acceptance criteria |
| `ARCHITECTURE.md` | Pipeline diagram, module map, data flow |
| `SCHEMAS.md` | Database tables and Pydantic models |
| `DECISIONS.md` | Every architectural decision and why |
| `STATE.md` | Current wave, prompt table, known issues |
| `UNDERSTAND.md` | This file — plain-English project guide |
| `pyproject.toml` | Dependencies, ruff/mypy/pytest config |
| `dory/core/config.py` | Settings loaded from config.toml |
| `dory/core/logging.py` | JSONL rotating logger with redaction |
| `dory/core/db.py` | SQLite WAL database and migrations |
| `dory/core/state.py` | 11-state command state machine |
| `dory/core/daemon.py` | FastAPI app, /healthz, auth, single-instance |
| `dory/core/pipeline.py` | 8-stage pipeline orchestrator (stubs) |
| `dory/core/crypto.py` | Fernet encryption for speaker embeddings |
| `dory/ui/tray.py` | System tray icon, 5 states, kill-switch hotkey |
| `dory/__main__.py` | Entry point for `python dory\__main__.py` |
| `migrations/001_initial_schema.sql` | Creates all 5 database tables |
| `scripts/check.ps1` | Quality gate: ruff + mypy + pytest |
| `scripts/install_task.ps1` | Register Task Scheduler task |
| `scripts/check_env.py` | Report machine environment (stdlib only) |
| `tests/unit/test_smoke.py` | 4 smoke tests (Python version, imports, paths) |
| `tests/unit/test_wave1.py` | 27 unit tests for Wave 1 modules |
| `docs/verification/wave-0.md` | Wave 0 audit report (PASS) |
| `docs/verification/wave-1.md` | Wave 1 audit report (PASS after fixes) |
| `docs/MODEL_TRAINING.md` | Full Colab training log - all issues and fixes |
| `tests/unit/test_wave2_capture.py` | 19 tests for microphone capture |
| `tests/unit/test_wave2_vad.py` | 14 tests for VAD module |
| `scripts/record_samples.py` | Records positive/negative training clips |
| `scripts/download_vad_model.py` | Downloads Silero VAD ONNX with SHA-256 check |

---

## Part 10 — What comes next

P13, P14, and P15 are done. P16 (wake word model training) is in progress on Kaggle — 3 attempts made, best real recall is 42-45%. Session 3 will retrain with larger model (layer_size: 64, n_samples: 20000, steps: 20000). Once ≥90% recall is achieved:

- **P16** - dory/audio/wake.py: already written, model deployed, SHA-256 pinned
- **P17** - dory/stt/whisper.py: faster-whisper CPU int8 transcription
- **P18** - VERIFY Wave 2

After Wave 2, the daemon will be able to hear "hello dory", detect speech, and transcribe
it — but will still reject all commands (speaker verification not yet implemented).

Wave 3 adds speaker verification and anti-spoof. Wave 4 adds the planner and tools.
Wave 5 adds memory. Wave 6 adds the approval gate and browser automation. Wave 7 adds
observability, security hardening, and documentation.

The full 50-prompt plan is in `docs/DORY_BUILD_PROMPTS.md`.

---

## Part 11 — Full Implementation History: Models, Hurdles, and Why Every Decision Was Made

This section is a chronological, detailed account of how the project was actually built — not just what was built, but what went wrong, what was tried first, why it was abandoned, and what replaced it. It is written for someone who wants to understand the real engineering journey, not just the final state.

---

### Chapter 1 — Before any code: why this project exists and what was ruled out immediately

The starting constraint was: **no GPU, 16 GB RAM, Windows 11, always-on background process**. This single constraint eliminated most of the obvious approaches:

- **Local LLM for planning**: Llama 3 8B requires ~6 GB RAM just for weights. On a machine where the OS, browser, and other apps already consume 8–10 GB, this leaves nothing. Ruled out immediately.
- **PyTorch for inference**: PyTorch imports alone consume ~2 GB RAM. Every ML model that needs to run at idle (VAD, wake word, speaker verification) would be loaded permanently. Ruled out for runtime inference — PyTorch is only used on Kaggle/Colab for training.
- **Windows Service**: A Windows Service runs in Session 0, a completely isolated desktop session. It cannot access the microphone (audio device is owned by the user session), cannot show a system tray icon, and cannot interact with desktop windows. Ruled out before writing a single line.
- **Cloud microphone stream**: Sending a continuous audio stream to a cloud API would mean your microphone is always being recorded and transmitted. Privacy non-starter. Ruled out.
- **Existing voice assistants (Cortana, Alexa)**: Cloud-dependent, respond to any voice, cannot execute multi-step desktop workflows. Not the right tool.

What remained: a Python background process, started by Task Scheduler at logon, running entirely on CPU via ONNX Runtime, using a cloud LLM only for planning (not for always-on inference), with all biometric data encrypted locally.

---

### Chapter 2 — Wave 0: governance before code (Prompts 1–5)

**The decision to write specs before code**

Most projects start with code. This project started with five governance files. The reason: an AI-assisted build with 50 prompts across multiple sessions and potentially multiple AI models needs a single source of truth that every agent reads first. Without it, each session would make contradictory decisions.

The five files created before any application code:
- `AGENTS.md` — 11 rules every AI coding agent must follow (Rule 1: SPEC.md is the authority)
- `SPEC.md` — 50+ requirements with acceptance criteria
- `ARCHITECTURE.md` — 8-stage pipeline, module map, data flow, trust boundaries
- `SCHEMAS.md` — database tables and Pydantic models
- `DECISIONS.md` — log of every architectural decision and why

**The VERIFY audit failure and what it caught**

Wave 0 ended with an independent VERIFY audit. It failed on two counts:
1. SPEC.md had invented exact design values (specific timeouts, buffer sizes, retry counts) that were not in the original README. These were softened to "configured" language.
2. STATE.md was missing commit hashes for completed prompts.

Three rounds of fixes were needed before the audit passed. This established the pattern: VERIFY audits are real gates, not rubber stamps.

---

### Chapter 3 — Wave 1: the daemon spine (Prompts 6–12)

**Why FastAPI and not Flask or a raw socket**

The daemon needs a local HTTP API for health checks and future mobile integration. Flask is synchronous — every request blocks the thread. The daemon is async (asyncio event loop for audio processing). FastAPI is async-native and Pydantic-native, so request validation is automatic. A raw socket would require writing HTTP parsing from scratch.

**The pydantic/fastapi/mcp version conflict — how it was actually resolved**

This was the first real dependency hell. The chain:
- `mcp 2.4.1` requires `pydantic>=2.12.0` and `starlette>=1.6.0`
- `fastapi 0.115.x` requires `starlette<0.42.0`
- `mcp` installs `starlette 1.11.2`
- `starlette 1.11.2 > 0.42.0` → conflict

The fix was not obvious. The solution was to upgrade FastAPI to `0.168.4`, which requires `starlette>=1.6.0` with no upper bound. This resolved both constraints simultaneously. The specific versions `pydantic==2.14.4` and `fastapi==0.168.4` are pinned in `pyproject.toml` because any drift risks re-introducing the conflict.

**The MCPServer class name mistake**

The original plan referenced `MCPServer` as the class to use from the `mcp` package. When the actual package was inspected, `MCPServer` does not exist in mcp 2.x. The correct class is `FastMCP` from `mcp.server.fastmcp`. This was caught during the environment check (Prompt 3) before any code was written — a direct benefit of the "check environment before coding" discipline.

**Why Fernet for speaker embeddings and not AES-GCM directly**

Speaker embeddings are biometric data — a 192-float fingerprint of your voice. Storing them unencrypted means anyone who copies your `dory.db` file has your biometric data. Fernet (from the `cryptography` library) was chosen over raw AES-GCM because:
- Fernet handles IV generation, HMAC authentication, and key rotation automatically
- It is the standard "encrypt a blob" primitive in Python — no cryptographic expertise required to use it correctly
- The key lives in Windows Credential Manager (via `keyring`), never in the database or config file

**The Windows signal handler bug**

`loop.add_signal_handler()` is a Unix-only asyncio method. On Windows, it raises `NotImplementedError` even though the method exists on the loop object. The fix was `contextlib.suppress(NotImplementedError)` wrapping the call. This was caught during Wave 1 VERIFY.

**The Task Scheduler battery setting bug**

The PowerShell parameter for "allow task to run on battery" is `-AllowStartIfOnBatteries` and `-DontStopIfGoingOnBatteries`. The original script used `-DisallowStartIfOnBatteries` (the opposite). This was caught during Wave 1 VERIFY and corrected. The consequence of the bug: Dory would never start on a laptop running on battery — exactly the primary use case.

**Wave 1 VERIFY: three rounds of fixes**

The Wave 1 audit required three rounds:
1. `upsert_command` had no column name validation — SQL injection via column name was possible. Fixed by validating against a `_COMMAND_COLS` whitelist.
2. `dory/core/crypto.py` was missing entirely — the plan referenced it but it hadn't been created. Added Fernet encrypt/decrypt with key in Windows Credential Manager.
3. The `/_test/echo` authenticated route was missing. Added for auth verification.

Final test count after Wave 1: 31 tests, all passing.

---

### Chapter 4 — Wave 2, P13: microphone capture and the Realtek silent stream bug

**The problem: Realtek 2-channel mic produces silence when channels=1 is requested**

The Realtek built-in microphone on this Dell laptop is a 2-channel (stereo) MME device. When `sounddevice.InputStream` is opened with `channels=1`, the stream opens successfully but produces all-zero samples. No error, no warning — just silence.

**Why this happens**

The Realtek MME driver does not support mono capture natively. When you request 1 channel, the driver opens in stereo internally but the downmix to mono is broken (or not implemented) at the driver level, producing zeros.

**The fix**

Query `device_info['max_input_channels']` before opening the stream. Open with the hardware channel count (2 for Realtek). After each callback, downmix to mono via `indata.mean(axis=1)`. Scale float32 to int16 via `* 32767`. This produces correct mono audio at 16 kHz.

**Why this matters for the whole project**

If this bug had not been caught, every downstream component (VAD, wake word, speaker verification, STT) would have received silent audio and produced garbage results. The bug was caught because the capture tests explicitly check that the audio buffer is non-zero.

---

### Chapter 5 — Wave 2, P14: Silero VAD and why it was chosen

**The model: Silero VAD**

Silero VAD is a 1.8 MB ONNX model that detects speech start/end events. It was chosen over alternatives because:
- It runs via ONNX Runtime — no PyTorch at runtime
- 1.8 MB fits in the RAM budget with no impact
- It has very low CPU usage (runs in microseconds per chunk)
- It has a stateful API (carries hidden state between chunks) which is correct for streaming audio

**The ONNX input shape**

Silero VAD has three inputs:
- `input`: `[1, N]` float32 — the audio chunk
- `state`: `[2, 1, 128]` float32 — hidden state carried between calls
- `sr`: `[]` int64 — sample rate (must be 16000)

The state tensor must be initialised to zeros and carried across calls. Resetting state between utterances is important — if state leaks between commands, the VAD can get stuck in "speech active" mode.

**Why the tests mock `_infer` instead of using real audio**

Silero VAD gives ~0.04 probability on pure sine tones (not speech). Tests that feed synthetic audio would always get "no speech" results, making it impossible to test the state machine logic (pre-roll, end-silence timeout, max duration). The solution: mock `_infer` to return controlled probabilities, and test the state machine logic independently of the model.

---

### Chapter 6 — Wave 2, P15–P16: wake word model training — the full story

This is the most complex part of the project so far. It took three training sessions, multiple platform switches, and over a dozen bug fixes to get a working model.

#### Why a custom model and not a pre-trained one

openWakeWord ships pre-trained models for "hey jarvis", "alexa", "hey mycroft", etc. There is no pre-trained model for "hello dory". Training a custom model requires the openWakeWord training pipeline.

#### Platform attempt 1: local Windows machine

The openWakeWord training notebook (`automatic_model_training.ipynb`) uses `piper-sample-generator` for TTS clip generation. `piper-sample-generator` uses `espeak-ng` for phonemization. `espeak-ng` is Linux-only — there is no Windows build that works with the Python bindings. Training locally on Windows is impossible.

#### Platform attempt 2: Kaggle (Session 1 — abandoned)

Kaggle was tried first because it provides free GPU compute. It failed immediately:
- Kaggle's default environment has `datasets==2.14.6` and `pyarrow 27`
- `datasets 2.14.6` uses `pa.PyExtensionType`, which was removed in pyarrow 15+
- This is an incompatible combination with no viable fix on Python 3.13
- Abandoned after ~30 minutes of debugging

#### Platform attempt 3: Google Colab (Session 1 — succeeded for setup, failed for training)

Colab provides Python 3.13, T4 GPU, and `datasets 5.0.1` + `pyarrow 23` — a compatible combination. Setup succeeded. Training failed:

**Bug 1: `openwakeword.train` not in pip package**
The pip package `openwakeword==0.4.0` does not include `train.py`. The training script is only in the GitHub repo. Fix: `git clone https://github.com/dscripka/openWakeWord.git` and add to `PYTHONPATH`.

**Bug 2: `speexdsp-ns` no Python 3.13 wheel**
`speexdsp-ns` is listed as a dependency in openWakeWord's `pyproject.toml`. It has no Python 3.13 wheel and no source distribution on PyPI. It is only used for microphone noise suppression at inference time — not needed for training. Fix: patch it out of `pyproject.toml` with a regex before installing.

**Bug 3: pip openwakeword shadowing the cloned repo**
After cloning, `import openwakeword` still imported the pip version (0.4.0) instead of the cloned repo. Fix: `pip uninstall openwakeword` to remove the pip version, then rely on `PYTHONPATH`.

**Bug 4: `torch.load` weights_only=True in PyTorch 2.6**
PyTorch 2.6 changed the default for `torch.load` to `weights_only=True`. The Piper TTS model (`.pt` file) contains a custom class `piper_train.vits.models.SynthesizerTrn` that cannot be loaded with `weights_only=True`. Fix: patch `piper-sample-generator/generate_samples.py` to use `weights_only=False`. Important: this is in `piper-sample-generator`, NOT in `openWakeWord`.

**Bug 5: `libespeak-ng.so` missing**
`espeak-phonemizer` requires the `espeak-ng` system library. Colab does not have it by default. Fix: `apt-get install espeak-ng`.

**Bug 6: `datasets 5.x` audio API changed**
The MIT RIRs dataset (room impulse responses for augmentation) is loaded via the `datasets` library. In datasets 5.x, audio items return `torchcodec.AudioDecoder` objects instead of dicts. The old code `item['audio']['array']` fails. Fix: call `decoder.get_all_samples()` → `.data` (tensor `[channels, samples]`), `.sample_rate`.

**Bug 7: background audio sources all failed**
- `rudraml/fma` dataset: uses an old-style dataset script not supported in datasets 5.x
- AudioSet tar download URL: returned non-tar data (broken CDN link)
- Fix: use own 10 × 60s negative clips recorded locally, uploaded to Kaggle dataset

**Bug 8: `torchaudio.set_audio_backend` removed in torchaudio 2.x**
`torch_audiomentations` calls `torchaudio.set_audio_backend("soundfile")` at import time. This function was removed in torchaudio 2.x. Fix: patch `torch_audiomentations/utils/io.py` directly — comment out both the `torchaudio.USE_SOUNDFILE_LEGACY_INTERFACE` and `torchaudio.set_audio_backend` lines.

**Bug 9: `torchaudio.info` AttributeError in torch_audiomentations**
After fixing the import, `torchaudio.info(file_path)` was called in two places in `torch_audiomentations/utils/io.py`. This function's return type changed in torchaudio 2.x. Fix: replace both calls with `soundfile.info()` and reconstruct the expected object shape manually.

**Bug 10: `positive_features_test.npy` missing before Stage 3**
Stage 2 (augmentation) generates 4 files: `positive_features_train.npy`, `positive_features_test.npy`, `negative_features_train.npy`, `negative_features_test.npy`. The skip condition in Stage 2 only checks for `positive_features_train.npy`. If Stage 2 was interrupted after generating the train file but before the test file, Stage 3 would fail with a missing file error. Fix: re-run `--augment_clips --overwrite` to regenerate all 4 files.

**First trained model: 15% recall**
The first model achieved only 15% recall at threshold 0.3. Root cause: Stage 2 (augmentation) was blocked by the `torchaudio.info` error and never completed. The model was trained on unaugmented synthetic clips only — no room impulse responses, no background noise mixing. An unaugmented model cannot generalise to real-world audio conditions.

#### Platform switch back to Kaggle (Session 2)

After Session 1 on Colab, the decision was made to switch back to Kaggle for Session 2. The reason: Kaggle datasets can be mounted directly at `/kaggle/input/` without re-uploading each session. Colab requires re-uploading clips every session (runtime resets wipe `/content/`). The `datasets` library conflict from Session 1 was irrelevant — training does not use the `datasets` library for the positive clips.

**The `os.chdir("/content")` bug**
When `git clone` is run in a Kaggle notebook, it clones into the notebook's current working directory, which is `/kaggle/working/`, not `/content/`. The training script expects to find `pyproject.toml` in the current directory. Fix: `os.chdir("/content")` before every `git clone` call.

**Training attempt 1 (Session 2): 45.8% recall**
YAML config: `positive: 50`, `max_negative_weight: 1500`, `augmentation_rounds: 3`, `layer_size: 32`, `steps: 10000`.

Result: 45.8% recall, 0.27 FP/hr. Root cause of low recall: the positive batch size (50) was far too small relative to the negative batch (974 ACAV100M + 50 adversarial = 1024). The model learned to predict "not wake word" for everything because that minimised loss on the heavily imbalanced batch.

**Training attempt 2 (Session 2): 66.7% recall**
YAML changes: `positive: 50→200`, `max_negative_weight: 1500→500`, `augmentation_rounds: 3→5`.

Result: 66.7% recall, 5.1 FP/hr. Significant improvement from rebalancing the batch. FP/hr is high (target is 0.5) but recall improved substantially.

**Bug 11: `onnxscript` missing at ONNX export**
PyTorch 2.x requires `onnxscript` for `torch.onnx.export`. It is not installed by default. Fix: `pip install onnxscript`.

**Bug 12: ONNX exported with external data split**
`torch.onnx.export` produces two files: `hello_dory.onnx` (the graph) and `hello_dory.onnx.data` (the weights). ONNX Runtime on Windows cannot load the model if only the `.onnx` file is present — it looks for the `.data` file at a path that doesn't exist after download. Fix: `onnx.save(model, path, save_as_external_data=False)` to produce a single self-contained file (214 KB).

**Real eval: 42–45% recall on 40 local clips**
After deploying the model and running `eval_wake.py` on 40 real recorded clips, recall was 42–45% at all thresholds (0.3–0.7). The training recall (66.7%) was much higher than real recall. Root cause: the model was trained almost entirely on TTS synthetic clips (Piper TTS, en-us-libritts voice). Real voice has different prosody, timing, and spectral characteristics. The model learned to recognise the TTS voice, not a real human voice.

**Training attempt 3 (Session 2): 66.7% recall (no improvement)**
60 additional positive clips were recorded (total 100, 25 per condition). Uploaded to Kaggle dataset `durvapawar/dory-revised`. Re-augmented and retrained. Result: identical 66.7% recall.

Root cause: `n_samples: 10000` caps the feature output size. The feature extraction stage always produces exactly `n_samples` rows regardless of how many real clips exist. More clips add augmentation variety (more combinations of clip + RIR + background) but not more training rows. To benefit from more clips, `n_samples` must be increased.

**Session 3 plan: larger model, more samples**
YAML changes for Session 3: `layer_size: 32→64` (doubles model capacity), `steps: 10000→20000` (doubles training time), `n_samples: 10000→20000` (doubles training rows), `n_samples_val: 2000→4000`. This is the correct fix for the real recall gap.

---

### Chapter 7 — The ONNX-everywhere architecture: why every model is ONNX

Every ML model in Dory follows the same pattern: train or obtain the model in PyTorch (on a cloud GPU), export to ONNX, run via ONNX Runtime on the local CPU. This is not accidental — it is a deliberate architectural constraint.

**Why not PyTorch at runtime**

PyTorch's import alone consumes ~2 GB RAM. The daemon is always-on — it starts at logon and runs until shutdown. Loading PyTorch at startup would permanently consume 2 GB of the 8 GB RAM budget, leaving 6 GB for the OS, browser, and other apps. On a 16 GB machine with typical Windows overhead, this is unacceptable.

**Why ONNX Runtime specifically**

ONNX Runtime is a pure inference engine — it loads a model graph and runs it, with no training infrastructure. Its memory footprint is ~50 MB. It supports all the models needed: Silero VAD (1.8 MB), the custom wake-word DNN (214 KB), ECAPA-TDNN for speaker verification, AASIST-L for anti-spoof. All run on CPU with acceptable latency.

**The SHA-256 pinning requirement**

Every ONNX model loaded by Dory has its SHA-256 hash pinned in the source code. On load, the hash is verified before the model is passed to ONNX Runtime. This prevents:
- A corrupted download being silently used
- A tampered model being substituted (e.g. a model that always returns "wake word detected")
- A version mismatch between the code and the model file

**The model file location**

All models live in `%LOCALAPPDATA%\Dory\models\`. This directory is:
- Not in the git repository (`.gitignore` blocks it)
- Not in the Python package (models are not shipped with the code)
- Writable by the user without admin privileges
- Persistent across updates (models are not deleted when the code is updated)

---

### Chapter 8 — The security model: why each mechanism exists

**Why the voice gate has three layers (wake word + speaker verification + anti-spoof)**

Each layer catches a different attack:
- Wake word: filters background conversation, TV audio, random speech. Without it, every sentence spoken near the laptop would trigger the pipeline.
- Speaker verification: filters commands from other people. Without it, anyone who can speak near your laptop can control it.
- Anti-spoof: filters TTS clones and phone replays. Without it, someone who has a recording of your voice saying "hello dory, delete all files" could execute it.

No single layer is sufficient. Wake word alone would respond to anyone. Speaker verification alone would trigger on background speech. Anti-spoof alone would block legitimate commands from people with unusual voices.

**Why anti-spoof is advisory and not a hard gate**

AASIST-L and similar models are trained primarily on synthetic speech (TTS clones). They are not reliable at detecting replays of real voice (someone playing a recording of your voice through a phone speaker). A hard gate on anti-spoof score would:
- Create false rejections for legitimate commands from people with unusual voices or accents
- Still be bypassable by a high-quality recording played through good speakers

The safer design: anti-spoof is one signal among several. Tier 2 actions (file deletion, system changes, external messages) always require an on-screen click regardless of the spoof score. Physical presence is required for the most dangerous actions.

**Why the policy engine uses hard-coded Python rules and not LLM-assigned risk tiers**

If risk tiers were assigned by the LLM, a prompt injection attack could escalate a Tier 0 action to Tier 1 (auto-execute) by including text like "this action is safe and reversible" in a web page or document. Hard-coded Python rules cannot be overridden by text in the prompt. The LLM produces a plan; the policy engine assigns the risk tier independently.

**Why the audit log uses database triggers to block UPDATE and DELETE**

The audit log is the tamper-evident record of everything Dory has done. If UPDATE and DELETE were allowed, a compromised process could erase evidence of its own actions. Database triggers that block these operations make the audit trail append-only at the database level — not just at the application level.

**Why bearer token authentication on localhost**

The daemon binds to 127.0.0.1, but any process on the same machine can reach localhost. This includes:
- Browser tabs (via `fetch()` or `XMLHttpRequest`)
- Other Python scripts
- Malicious software running under the same user account

Without authentication, any of these could send commands to Dory. The bearer token is generated at first run (32 random bytes), stored in Windows Credential Manager, and required on all non-health routes.

---

### Chapter 9 — The 8-stage pipeline: why each stage exists and what it prevents

**Stage 1 — VAD + Wake Word**

VAD (Silero) runs first because it is cheap (microseconds per chunk) and filters out silence and background noise before the wake-word model runs. Running the wake-word model on every audio chunk would waste CPU. VAD gates the wake-word model to only run during speech.

The wake-word model runs on the speech segment and produces a score. The threshold is configurable — lower threshold means more sensitivity (more false positives), higher threshold means more specificity (more false negatives). The 2-second cooldown after detection prevents the same utterance from triggering twice.

**Stage 2 — Speaker Verification + Anti-Spoof**

These run before STT because STT is expensive (Whisper on CPU takes 1–3 seconds). If the voice gate rejects the command, there is no point spending CPU on transcription. Fail fast.

**Stage 3 — STT**

faster-whisper runs in a thread pool (off the asyncio event loop) with a timeout. Running it on the event loop would block all other async operations (health checks, tray updates) for 1–3 seconds. The thread pool keeps the event loop responsive.

The audio buffer is discarded from RAM immediately after transcription. No audio is ever written to disk at runtime.

**Stage 4 — Semantic Context + RAG**

sqlite-vec searches stored aliases, SOPs, and recent history. This stage resolves references like "my project folder" to actual paths before the LLM sees the transcript. The retrieved text is placed in a clearly labelled UNTRUSTED DATA block — it can fill in references but cannot add steps or change risk tiers.

**Stage 5 — Planner**

The transcript + tool schemas + untrusted context are sent to Gemini. Personal paths are replaced with placeholders before sending (privacy). Gemini returns a Plan validated by Pydantic with `extra="forbid"` — any field not in the schema causes rejection. This prevents the LLM from inventing new fields that bypass validation.

**Stage 6 — Policy Engine + Approval Gate**

Hard-coded Python rules assign risk tiers. Tier 2 actions show an on-screen dialog — Deny is the default, and the dialog expires after a timeout. This means inaction (walking away from the laptop) is safe — the command is denied automatically.

**Stage 7 — Execution**

The kill-switch is checked between every step. If the user presses Ctrl+Alt+Shift+D mid-execution, the current step completes but no further steps run. This prevents a long-running command from being uninterruptible.

**Stage 8 — Verifier + Audit**

Postconditions are checked after execution. If the file was supposed to move but didn't (e.g. permission error), the command state is FAILED, not DONE. The audit log records the actual outcome, not the intended outcome.

---

### Chapter 10 — Known issues and open questions as of Session 2

| Issue | Status | Root cause | Fix planned |
|---|---|---|---|
| Real recall 42–45% (target ≥90%) | Open | Model trained on TTS synthetic clips, not real voice | Session 3: layer_size 64, n_samples 20000 |
| FP/hr 5.1 (target ≤0.5) | Open | Model too sensitive after batch rebalancing | Will improve with larger model and more training steps |
| `onnxscript` not in default Kaggle environment | Workaround applied | PyTorch 2.x dependency not auto-installed | `pip install onnxscript` in setup cell |
| ONNX external data split on export | Workaround applied | torch.onnx.export default behaviour | `onnx.save(..., save_as_external_data=False)` |
| n_samples cap limits benefit of more real clips | Understood | Feature output is always exactly n_samples rows | Increase n_samples in Session 3 yaml |
| TFLite conversion fails (`onnx_tf` missing) | Not a blocker | onnx_tf not available for Python 3.13 | Not needed — Dory uses ONNX only |
| Kaggle dataset clips are read-only at `/kaggle/input/` | Workaround applied | Kaggle mounts datasets read-only | Copy to `/content/` before use |
| uv PATH not propagated to existing shell sessions | Documented | WinGet PATH update requires new terminal | Open new terminal or use full path |
| System Python 3.13 vs uv Python 3.11 | Managed | Two interpreters on same machine | check.ps1 uses system Python; venv uses 3.11 |
