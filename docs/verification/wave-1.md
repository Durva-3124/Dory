# Wave 1 Verification

Re-verification of the current checkout after the P12 fixes. 13 of 18 requirements pass; 5 fail.

| Requirement ID | PASS/FAIL | Evidence |
|---|---|---|
| DMN-01 | PASS | The latest recorded reboot check returned HTTP 200 with daemon uptime `8.6` seconds; the user did not manually start Dory. The current Task Scheduler task has an AtLogOn trigger, Interactive logon, Limited run level, and launches `pythonw.exe`. |
| DMN-02 | FAIL | In an isolated runtime, a first daemon served `/healthz` with HTTP 200. A second full `python -m dory` process remained running after 3 seconds even though its daemon thread could not acquire the existing lock; the first daemon continued serving 200. The full second instance therefore did not exit immediately as required. |
| DMN-03 | FAIL | Current `/healthz` returned 200 with `db=ok`, but `audio`, `vad`, `wake`, `identity`, `stt`, and `planner` were `starting`, not `ok`. Separately, a runtime launch with a deliberately corrupt DB still served 200 and reported `db=error`, with the other component fields present. The fresh-start acceptance is not met. |
| DMN-04 | PASS | Live requests to `/_test/echo` returned 401 without credentials, 401 with a wrong token, 200 with the stored Credential Manager token, and 400 for an unexpected Origin. |
| DMN-05 | PASS | The live daemon listener was `127.0.0.1:8765`; TCP connection to LAN address `192.168.1.2:8765` was refused. |
| DMN-06 | FAIL | Unit tests cancel a synthetic asyncio task and close an independently opened DB connection, but do not exercise daemon shutdown with a running fake task and child process. The current `run_daemon` shutdown path does not explicitly close the DB connection or wait for child processes. The recorded clean-shutdown log alone does not satisfy the acceptance test. |
| DMN-07 | PASS | In an isolated runtime, inserted a command in `EXECUTING`, killed the daemon process, and restarted it. Restart health returned 200, the command became `FAILED`, and `audit_log` remained empty (`RECOVERED_COMMAND_STATE=FAILED`, `AUDIT_ROW_COUNT=0`). |
| DMN-08 | FAIL | The latest direct health check reports `audio=starting`. The user's earlier post-sleep/wake output also showed `audio=starting`; the later recorded uptime did not include an audio status. The acceptance requires audio=`ok` within 30 seconds of wake. |
| DMN-09 | PASS | Ran `powershell -ExecutionPolicy Bypass -File .\scripts\install_task.ps1` twice. Both succeeded and exactly one task remained. Verified AtLogOn, Interactive, Limited, 3 retries at PT1M, PT0S execution limit, and both battery settings false; `schtasks /query /tn Dory /fo LIST` reported Interactive only. |
| DMN-10 | PASS | Current tray implementation exposes the five specified states and all five menu actions. The latest recorded interactive check confirmed state/menu behavior within 1 second. The 41-test suite also passed the tray state tests. |
| DMN-11 | FAIL | The latest recorded interactive check confirmed the hotkey greys the icon and persists `paused.flag` across restart. However, no acceptance run pressed the hotkey during a long-running fake task and verified cancellation within 1 second and child-process termination. Current kill-switch code sets a flag; there is no child-process termination path. |
| DB-01 | PASS | On a fresh isolated DB, `PRAGMA journal_mode` returned `wal`; DB path was outside the repository. |
| DB-02 | PASS | Opened a fresh isolated DB, applied the numbered migration, then reopened it successfully. Reopen showed six non-system tables (the five specified tables plus `_migrations`), with no duplicates. |
| DB-03 | PASS | `PRAGMA table_info` matched the expected column names and SQLite types for all five tables (`DB_SCHEMA_EXACT=True`). |
| DB-04 | PASS | Duplicate `command_id` insert raised `sqlite3.IntegrityError`. |
| DB-05 | PASS | Audit insert succeeded; trigger-protected UPDATE and DELETE were blocked. |
| DB-06 | PASS | A SQL-metacharacter value round-tripped unchanged; an unknown column is rejected. The SQL builder's f-string formats only column names from `_COMMAND_COLS` and placeholder count, while all values are bound parameters; no user-controlled SQL interpolation was found. |
| DB-07 | PASS | Encrypted an embedding, inserted and read its ciphertext from `voice_profiles`, verified it differed from raw bytes, and decrypted it to the original values. The 41-test suite passed encryption round-trip and wrong-key `InvalidToken` tests. |

## Additional checks

- **Current health:** `GET http://127.0.0.1:8765/healthz` returned HTTP 200 with `uptime_seconds=161.2`, `db=ok`, and all other component statuses `starting`.
- **Broken DB health:** Runtime test returned HTTP 200 with `db=error` and the other component statuses still represented.
- **Five-minute idle resources:** Measured the current daemon for `302.2` seconds: average CPU `0.03%`, average RAM `58.65 MiB`, maximum RAM `60.28 MiB`.
- **Shell/eval/exec search:** No `shell=True`, `eval(`, or `exec(` matches in executable source under `dory`, `scripts`, and `tests`.
- **Hardcoded-secret search:** No matches for the searched key, password, token, private-key, or common API-key patterns in executable source.
- **SQL interpolation search:** One SQL f-string builder remains in `dory/core/db.py`; inspection shows only the hard-coded command-column allowlist and placeholder count are formatted. SQL values use `?` parameters, and the metacharacter runtime test passed.
- **Quality gate:** Ran `powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1`. Ruff check and format passed; mypy reported `Success: no issues found in 21 source files`; pytest reported `41 passed in 5.49s`; final output was `=== ALL CHECKS PASSED ===`.

**Verdict: FAIL (13 PASS, 5 FAIL)** — DMN-02, DMN-03, DMN-06, DMN-08, and DMN-11 remain unmet. Do not proceed to Wave 2 until they pass re-verification.
