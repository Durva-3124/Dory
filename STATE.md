# STATE.md

## Current wave
Wave 1 — Daemon spine

## Next prompt
Prompt 12: VERIFY Wave 1 (re-verify after fixes)

## Prompt table

| # | Title | Status | Commit | Evidence |
|---|---|---|---|---|
| 1 | Create the source of truth | DONE | e503005 | AGENTS.md, STATE.md, DECISIONS.md, CLAUDE.md, .cursorrules created and committed |
| 2 | Write the specification | DONE | 55f3d64 | SPEC.md, ARCHITECTURE.md, SCHEMAS.md created |
| 3 | Check the machine and verify the stack | DONE | 554b04e | scripts/check_env.py run; docs/STACK.md written; decisions resolved |
| 4 | Scaffold the repository | DONE | 8454e9a | dirs, pyproject.toml, .gitignore, smoke test, check.ps1; check.ps1 passes 4/4 |
| 5 | VERIFY Wave 0 | DONE | 22d23b0 | wave-0.md committed; verdict FAIL (Check 2 + Check 7); fixes applied in follow-up |
| 6 | Configuration and logging | DONE | 70f6bbf | dory/core/config.py, dory/core/logging.py; settings defaults + TOML load + redaction tests pass |
| 7 | Database | DONE | 70f6bbf | dory/core/db.py, migrations/001_initial_schema.sql; WAL, migrations, append-only triggers, crash recovery |
| 8 | Command state machine | DONE | 70f6bbf | dory/core/state.py; 11 states, legal transition table, terminal states |
| 9 | Daemon and health endpoint | DONE | 70f6bbf | dory/core/daemon.py, dory/core/pipeline.py; /healthz, bearer auth, origin check, single-instance lock |
| 10 | Tray and kill-switch | DONE | 70f6bbf | dory/ui/tray.py; 5 states, pystray menu, Ctrl+Alt+Shift+D hotkey, paused.flag persistence |
| 11 | Start automatically at logon | DONE | 70f6bbf | scripts/install_task.ps1, scripts/uninstall_task.ps1; idempotent Task Scheduler registration |
| 12 | VERIFY Wave 1 | FAIL→FIX | 73455e0 / cde6c60 | wave-1.md FAIL; fixes applied in cde6c60: DB-06 whitelist, DB-07 Fernet, DMN-04 echo route, DMN-07 startup recovery, DMN-09 battery params |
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
- pytest-asyncio deprecation warning about `asyncio_default_fixture_loop_scope` — harmless.
- mypy python_version set to 3.13; numpy/pystray/keyboard stubs suppressed via overrides.
- pystray==0.19.5 and keyboard==0.13.5 installed in system Python; not yet in uv venv.
- DMN-03/DMN-08: components report `starting` not `ok` — expected until Wave 2 audio/model stages are implemented.
- DMN-06/DMN-10/DMN-11: graceful shutdown, tray state timing, and hotkey cancellation require interactive/integration tests not yet written.

## Manual checks waiting for me
- Reboot check returned HTTP 200 within 60 seconds, but Dory was not started automatically (DMN-01 FAIL).
- Sleep/wake check returned HTTP 200 at uptime 23.7 seconds, but audio remained `starting` (DMN-08 FAIL).

## Handoff notes
- uv venv fully populated; `uv run pytest` passes.
- check.ps1 uses system Python 3.13; passes ruff + mypy + pytest (27/27).
- onnxruntime 1.29.0, pystray 0.19.5, keyboard 0.13.5 installed in system Python.
- Runtime data lives in %LOCALAPPDATA%\Dory, never in the repo.
- Secrets stored only in Windows Credential Manager (keyring).
- Wave 1 VERIFY (Prompt 12) must be run in a fresh chat with a different model.
- Gate progress on VERIFY results, not on dates.
