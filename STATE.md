# STATE.md

## Current wave
Wave 1 — Daemon spine

## Next prompt
Resolve DMN-06 clean-shutdown verification before proceeding to Wave 2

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
| 12 | VERIFY Wave 1 | FAIL | 307ed2f / current re-verification | docs/verification/wave-1.md; 17 PASS, DMN-06 FAIL |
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
- pystray, keyboard, pillow installed in both system Python 3.13 and uv venv 3.11 via ensurepip.
- Wave 1 re-verification: DMN-06 remains FAIL; shutdown did not cancel a fake task or stop its child process.

## Manual check results
- DMN-01 PASS: user confirmed after commit 307ed2f that Dory started automatically after reboot and `/healthz` returned HTTP 200; exact elapsed time not recorded.
- DMN-06 FAIL: instrumented runtime shutdown closed the DB, but left a fake asyncio task pending and a child process running.
- DMN-08 PASS: user confirmed after commit 307ed2f that `/healthz` returned HTTP 200 and audio=`ok` within 30 seconds after wake.
- DMN-10 PASS: user confirmed after commit 307ed2f that all menu items and state updates within 1 s worked.
- DMN-11 PASS: user confirmed after commit 307ed2f that the hotkey stopped a fake task within 1 second, stopped its child within 2 seconds, and pause persisted across restart.

## Handoff notes
- Wave 1 remains FAIL only on DMN-06 after re-verification; see docs/verification/wave-1.md.
- 44/44 pytest tests pass. `scripts/check.ps1` currently fails its ruff format step for `tests/unit/test_wave1.py`; mypy separately reports missing `psutil` stubs.
- Five-minute idle sample of current Task Scheduler process PID 4260: 0.004% average CPU, 18.15 MiB average RAM, 21.95 MiB max RAM (300.8 seconds).
- pystray, keyboard, pillow installed in both system Python 3.13 and uv venv 3.11.
- Tray runs on main thread; asyncio daemon runs in background thread (`__main__.py`).
- Keyboard hotkey runs in daemon thread to avoid conflicting with pystray message pump.
- Runtime data lives in %LOCALAPPDATA%\Dory, never in the repo.
- Secrets stored only in Windows Credential Manager (keyring).
- Gate progress on VERIFY results, not on dates.
- Resume block is in docs/DORY_BUILD_PROMPTS.md — paste it at the start of every new chat.
