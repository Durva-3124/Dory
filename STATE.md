# STATE.md

## Current wave
Wave 0 — Foundation

## Next prompt
Prompt 5: VERIFY Wave 0

## Prompt table

| # | Title | Status | Commit | Evidence |
|---|---|---|---|---|
| 1 | Create the source of truth | DONE | e503005 | AGENTS.md, STATE.md, DECISIONS.md, CLAUDE.md, .cursorrules created and committed |
| 2 | Write the specification | DONE | 55f3d64 | SPEC.md, ARCHITECTURE.md, SCHEMAS.md created |
| 3 | Check the machine and verify the stack | DONE | 554b04e | scripts/check_env.py run; docs/STACK.md written; decisions resolved |
| 4 | Scaffold the repository | DONE | — | dirs, pyproject.toml, .gitignore, smoke test, check.ps1; check.ps1 passes 4/4 |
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
- uv venv (.venv) is empty — network timeouts prevented `uv sync` from completing. System Python 3.13 used instead (DECISIONS.md #11). Re-run `uv sync` when network allows; then update check.ps1 to use `uv run`.
- pytest-asyncio deprecation warning about `asyncio_default_fixture_loop_scope` — harmless, will be addressed when async tests are added.

## Manual checks waiting for me
- None.

## Handoff notes
- check.ps1 uses system Python 3.13 at C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe.
- uv venv is empty due to network timeouts; re-run `uv sync` when network allows.
- All Wave 1 packages installed in system Python via pip (see DECISIONS.md #11).
- onnxruntime 1.29.0 installed (system); pyproject.toml reflects actual installed versions.
- Wave 0 VERIFY (Prompt 5) must be run in a fresh chat with a different model.
- Gate progress on VERIFY results, not on dates.
- Runtime data lives in %LOCALAPPDATA%\Dory, never in the repo.
- Secrets stored only in Windows Credential Manager (keyring).
- Resume block is in docs/DORY_BUILD_PROMPTS.md — paste it at the start of every new chat.
- check.ps1 exit code 0 = all pass; non-zero = step name and exit code printed.
