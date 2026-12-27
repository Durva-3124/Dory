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
| `DECISIONS.md` | Why we built it this way. 16 entries, each with reason and alternatives rejected. |
| `ARCHITECTURE.md` | How it fits together. Pipeline diagram, module map, data flow, trust boundaries. |

### The 50-prompt build plan

The project is built in a structured sequence of 50 prompts, grouped into waves:

| Wave | Prompts | Theme | Status |
|---|---|---|---|
| Wave 0 | P1–P5 | Foundation (spec, scaffold, verify) | DONE |
| Wave 1 | P6–P12 | Daemon spine (config, DB, state, daemon, tray, task scheduler) | DONE (verified) |
| Wave 2 | P13–P18 | Voice pipeline (mic, VAD, wake word, STT) | TODO |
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

Current test count: **31 tests, all passing**.
