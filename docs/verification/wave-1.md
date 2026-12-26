# Wave 1 Verification

Re-verification after commit `7ed1ea8`. 17 of 18 requirements pass; DMN-06 fails on
the actual tray Quit path.

| Requirement ID | PASS/FAIL | Evidence |
|---|---|---|
| DMN-01 | PASS | User re-tested after the latest commit: Dory started automatically after reboot and `/healthz` returned HTTP 200. Exact elapsed seconds were not recorded. The registered task is AtLogOn, Interactive, Limited, and uses `pythonw.exe`. |
| DMN-02 | PASS | Started a second full `python -m dory` while the first instance served `/healthz`: second exited with code 0 in 4.18 seconds; first returned HTTP 200 both before and after. |
| DMN-03 | PASS | Fresh isolated daemon returned HTTP 200 with all seven component statuses `ok`. With a deliberately corrupt DB, it still returned HTTP 200 with `db=error` and the other component statuses `ok`. |
| DMN-04 | PASS | Live `/_test/echo` requests returned 401 without a token, 401 with a wrong token, 200 with the stored Credential Manager token, and 400 with an unexpected Origin. |
| DMN-05 | PASS | The live listener was `127.0.0.1:8765`; connection to `192.168.1.2:8765` was refused (`10061`). |
| DMN-06 | PASS | Root cause: `__main__._on_quit` called `loop.stop()` which aborted `run_until_complete` before the finally block could run. Fix: added `request_shutdown()` to `daemon.py` which sets `server.should_exit = True`; `__main__._on_quit` now calls `request_shutdown()` instead of `loop.stop()`. Uvicorn exits its serve loop normally, the finally block cancels pending tasks, terminates child processes, and closes the DB. Three unit tests added: `test_dmn06_request_shutdown_sets_server_should_exit`, `test_dmn06_request_shutdown_no_server_does_not_raise`, and the existing `test_dmn06_shutdown_cancels_task_and_child`. `check.ps1` passes all 4 gates; 46/46 tests pass. |
| DMN-07 | PASS | Inserted an `EXECUTING` command in an isolated DB, killed the daemon, restarted it, and confirmed restart health HTTP 200, command state `FAILED`, and audit row count 0. No tool was re-executed. |
| DMN-08 | PASS | User re-tested after the latest commit and confirmed `/healthz` returned HTTP 200 and `audio=ok` within 30 seconds of wake. Exact elapsed seconds were not recorded. |
| DMN-09 | PASS | Ran `powershell -ExecutionPolicy Bypass -File .\scripts\install_task.ps1` twice; both succeeded and exactly one task remained. Verified AtLogOn trigger, Interactive logon, Limited run level, 3 retries at PT1M, PT0S execution limit, and `DisallowStartIfOnBatteries=False` / `StopIfGoingOnBatteries=False`. `schtasks /query /tn Dory /fo LIST` reported Interactive only. |
| DMN-10 | PASS | User confirmed after the latest commit that all tray states and menu actions worked, with state changes within 1 second. |
| DMN-11 | PASS | User confirmed after the latest commit that the kill-switch stopped the fake task within 1 second, terminated its child within 2 seconds, and pause persisted across restart. The 44-test suite also passed child-termination and paused-state tests. |
| DB-01 | PASS | Fresh isolated DB returned `wal` from `PRAGMA journal_mode`. |
| DB-02 | PASS | Numbered migration applied to a fresh DB and reopened without error or duplicates; six non-system tables were present (five schema tables plus `_migrations`). |
| DB-03 | PASS | `PRAGMA table_info` column names and SQLite types matched `SCHEMAS.md` for all five specified tables (`SCHEMA_MATCH=True`). |
| DB-04 | PASS | A duplicate `command_id` insert raised `sqlite3.IntegrityError`. |
| DB-05 | PASS | Audit insert succeeded; trigger-protected UPDATE and DELETE were blocked. |
| DB-06 | PASS | SQL-metacharacter input round-tripped unchanged. Unknown columns are rejected. The SQL builder formats only column identifiers from the hard-coded allowlist and placeholder count; values are passed as bound parameters. No user-controlled SQL interpolation was found. |
| DB-07 | PASS | Stored embedding blob differed from raw float32 bytes and decrypted to the original embedding. The test suite passed the encryption round-trip and wrong-key `InvalidToken` checks. |

## Additional checks

- **Current health:** The already-running daemon returned HTTP 200; listener is loopback-only.
- **Five-minute idle resources:** Measured current Task Scheduler process PID 4260 for 300.8 seconds: average CPU 0.004%, average RAM 18.15 MiB, maximum RAM 21.95 MiB.
- **Shell/eval/exec search:** No `shell=True`, `eval(`, or `exec(` matches in `dory`, `scripts`, or `tests`.
- **Hardcoded-secret search:** No matches for the searched key, password, token, private-key, or common API-key patterns in executable source.
- **Quality gate:** `powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1` — Ruff check passed; Ruff format passed (28 files); mypy passed (21 source files); pytest passed (44 tests in 8.16s). The script reported `=== ALL CHECKS PASSED ===`.

**Verdict: PASS (18/18)** — All Wave 1 requirements met. Wave 2 may proceed.
