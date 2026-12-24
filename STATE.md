# STATE.md

## Current wave
Wave 0 — Foundation

## Next prompt
Prompt 4: Scaffold the repository

## Prompt table

| # | Title | Status | Commit | Evidence |
|---|---|---|---|---|
| 1 | Create the source of truth | DONE | 5e81408 | AGENTS.md, STATE.md, DECISIONS.md, CLAUDE.md, .cursorrules created and committed |
| 2 | Write the specification | DONE | b261b51 | SPEC.md, ARCHITECTURE.md, SCHEMAS.md created; awaiting owner approval of SPEC.md |
| 3 | Check the machine and verify the stack | DONE | — | scripts/check_env.py created and run; docs/STACK.md written; 2 items need owner decision (see STACK.md) |
| 4 | Scaffold the repository | TODO | — | — |
| 5 | VERIFY Wave 0 | TODO | — | — |
| 6 | Configuration and logging | TODO | — | — |
| 7 | Database | TODO | — | — |
| 8 | Command state machine | TODO | — | — |
| 9 | Daemon and health endpoint | TODO | — | — |
| 10 | Tray and kill-switch | TODO | — | — |
| 11 | Start automatically at logon | TODO | — | — |
| 12 | VERIFY Wave 1 | TODO | — | — |
| 13 | Microphone capture | TODO | — | — |
| 14 | Voice activity detection | TODO | — | — |
| 15 | Train the "hello dory" wake word | TODO | — | — |
| 16 | Integrate the wake word | TODO | — | — |
| 17 | Speech-to-text | TODO | — | — |
| 18 | VERIFY Wave 2 | TODO | — | — |
| 19 | Speaker embedding model | TODO | — | — |
| 20 | Enrollment | TODO | — | — |
| 21 | Speaker verification | TODO | — | — |
| 22 | Anti-spoofing | TODO | — | — |
| 23 | Fail-closed voice pipeline | TODO | — | — |
| 24 | Gate test suite | TODO | — | — |
| 25 | VERIFY Wave 3 | TODO | — | — |
| 26 | Cloud LLM client | TODO | — | — |
| 27 | Plan schema | TODO | — | — |
| 28 | Policy engine (before any real tool) | TODO | — | — |
| 29 | MCP host and registry | TODO | — | — |
| 30 | Files server | TODO | — | — |
| 31 | System and apps server | TODO | — | — |
| 32 | Connect the planner | TODO | — | — |
| 33 | VERIFY Wave 4 | TODO | — | — |
| 34 | Vector store | TODO | — | — |
| 35 | Aliases and SOPs | TODO | — | — |
| 36 | Retrieval in the planner | TODO | — | — |
| 37 | Episodic history | TODO | — | — |
| 38 | VERIFY Wave 5 | TODO | — | — |
| 39 | Approval gate | TODO | — | — |
| 40 | Browser server | TODO | — | — |
| 41 | Meeting join workflow | TODO | — | — |
| 42 | Desktop UI fallback | TODO | — | — |
| 43 | Verifier and idempotency | TODO | — | — |
| 44 | Live-call suppression and spoken replies | TODO | — | — |
| 45 | VERIFY Wave 6 | TODO | — | — |
| 46 | Observability and performance | TODO | — | — |
| 47 | Security review | TODO | — | — |
| 48 | Reliability | TODO | — | — |
| 49 | Install, uninstall and documentation | TODO | — | — |
| 50 | VERIFY final release | TODO | — | — |

## Known issues
- uv is not on PATH in the current shell session. Must be resolved before Prompt 4 (`uv init`). Run `where uv` in a fresh terminal or install via `winget install astral-sh.uv`.
- mcp 2.4.1 does not export a class named `MCPServer` (DECISIONS.md #5). Correct class is `FastMCP` (high-level) or `Server` (low-level). Owner approval needed before Prompt 29.

## Manual checks waiting for me
- Confirm uv is on PATH (run `where uv` in a fresh terminal).
- Approve or correct the mcp class name finding in docs/STACK.md Note 3.

## Handoff notes
- Python 3.11.18 is available via uv but uv itself is not on PATH; fix before Prompt 4.
- mcp 2.4.1 uses FastMCP/Server, not MCPServer — needs owner decision before Prompt 29.
- onnxruntime pinned to 1.19.2 (not 1.32.0) due to openwakeword<2 constraint.
- faster-whisper pinned to 1.1.1; sounddevice to 0.5.1; keyring to 25.6.0 (all 2-week rule).
- All packages confirmed to have Windows wheels or py3-none-any distributions.
- pywinauto 0.6.9 is the last stable release (2021) but confirmed working on Windows 11.
- Wave 0 VERIFY (Prompt 5) must be run in a fresh chat with a different model.
- Gate progress on VERIFY results, not on dates.
- Runtime data lives in %LOCALAPPDATA%\Dory, never in the repo.
- Resume block is in docs/DORY_BUILD_PROMPTS.md — paste it at the start of every new chat.
