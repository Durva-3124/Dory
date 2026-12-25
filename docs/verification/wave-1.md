# Wave 1 Verification

| Requirement ID | PASS/FAIL | Evidence |
|---|---|---|
| DMN-01 | FAIL | User reports `/healthz` returned HTTP 200 within 60 seconds after reboot, but confirmed Dory was not started automatically. No Dory scheduled task was registered. |
| DMN-02 | PASS | In an isolated test, the first daemon held the instance lock and served `/healthz`; a second ordinary `python -m dory` exited 0 and the first still returned 200. The first test process had `BaseEventLoop.add_signal_handler` patched to bypass the Windows startup failure recorded below; the lock result does not establish that the unmodified daemon starts successfully. |
| DMN-03 | FAIL | `/healthz` returned 200 under Uvicorn, but every component (`audio`, `vad`, `wake`, `identity`, `stt`, `planner`, `db`) reported `starting`, not `ok`. The normal daemon entry point failed before serving; the broken-DB health behavior was not runnable. |
| DMN-04 | FAIL | The test suite passed missing-token, wrong-token, and unexpected-origin rejection checks. The app exposes no authenticated route other than the public `/healthz`, so a correct-credential request returning 200 could not be exercised. |
| DMN-05 | PASS | Uvicorn served `http://127.0.0.1:8765/healthz` with HTTP 200. A TCP connection to the host LAN address `192.168.1.2:8765` was refused. The server was explicitly launched on `127.0.0.1`; the normal daemon entry point fails at startup. |
| DMN-06 | FAIL | The isolated server was force-killed, but no running fake command, managed child process, or daemon-held DB connection was available to verify graceful cancellation and cleanup. The normal daemon entry point fails before serving. |
| DMN-07 | FAIL | Seeded an `EXECUTING` command in an isolated DB, killed the running test server, then attempted `python -m dory`. Restart exited 1 with `NotImplementedError` at `loop.add_signal_handler`; the command remained `EXECUTING`, not `FAILED`. No tool execution was observed, but the required recovery outcome was not met. |
| DMN-08 | FAIL | User-provided post-wake response was HTTP 200 with `uptime_seconds: 23.7`, but `audio` (and all other components) reported `starting`, not `ok`. |
| DMN-09 | FAIL | Ran `powershell -ExecutionPolicy Bypass -File .\scripts\install_task.ps1`. It failed before registration: `New-ScheduledTaskSettingsSet : A parameter cannot be found that matches parameter name 'DisallowStartIfOnBatteries'.` The task remained absent, so a second install run and settings verification could not proceed. |
| DMN-10 | FAIL | The quality gate only verified tray importability and enum values. No interactive tray-state timing or menu-action acceptance was exercised. |
| DMN-11 | FAIL | No end-to-end hotkey press during a running fake task was performed. The required cancellation latency, child termination, and persisted pause behavior were not verified. |
| DB-01 | PASS | `PRAGMA journal_mode` returned `wal` for a freshly opened isolated DB under `%TEMP%`, outside the repository; `test_db_wal_mode` also passed. |
| DB-02 | PASS | Numbered migration `001_initial_schema.sql` applied to the isolated DB; reopening it succeeded without duplicate tables. `test_db_migrations_idempotent` passed. |
| DB-03 | PASS | Ran `PRAGMA table_info` for all five tables. `DB_SCHEMA_EXACT=True`: column names and SQLite types matched `SCHEMAS.md`. |
| DB-04 | PASS | `test_command_id_unique` passed: inserting a duplicate command ID raised `sqlite3.IntegrityError`. |
| DB-05 | PASS | `test_audit_log_append_only` passed: insert succeeded and trigger-protected UPDATE and DELETE raised SQLite errors. |
| DB-06 | FAIL | SQL-metacharacter payload round-tripped unchanged and the `commands` table remained present. However, the acceptance grep found an interpolated SQL f-string in `dory/core/db.py` in `upsert_command` for column identifiers; the criterion requires zero SQL interpolation violations. |
| DB-07 | FAIL | No embedding encrypt/decrypt implementation or Fernet callsite was found. The schema names a blob encrypted, but the required correct-key round trip and wrong-key rejection could not be run. |

## Additional requested checks

- **Daemon startup:** `python -m dory` exited 1 on this Windows host. The traceback ends in `NotImplementedError` from `asyncio.events.BaseEventLoop.add_signal_handler`, called by `dory/core/daemon.py` in `run_daemon`.
- **Idle CPU/RAM:** Measured the isolated Uvicorn app process for 300.8 seconds with no requests during sampling: average CPU 0.003%, average RAM 51.60 MiB, maximum RAM 51.67 MiB. This is not a measurement of the normal Dory daemon, which failed to start.
- **Shell/eval/exec search:** No `shell=True`, `eval(`, or `exec(` matches in executable source. Matches were documentation text only. Existing `subprocess` callsites use argument lists.
- **Hardcoded-secret search:** No matches in repository source, scripts, or tests for the searched credential/private-key patterns.
- **Quality gate:** Ran `powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1`. Ruff check and format passed; mypy reported `Success: no issues found in 20 source files`; pytest reported `27 passed in 5.33s`; final output was `=== ALL CHECKS PASSED ===`.

**Verdict: FAIL** — Wave 1 has runtime and acceptance failures, including daemon startup, component health, task registration, crash recovery, sleep/wake health, SQL interpolation, and missing embedding encryption. Do not gate into Wave 2 until these findings are resolved and re-verified.
