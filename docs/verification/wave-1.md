# Wave 1 Verification

| Requirement ID | PASS/FAIL | Evidence |
|---|---|---|
| DMN-01 | PASS | After the user rebooted without manually starting Dory, `/healthz` returned HTTP 200 and reported daemon uptime `8.6` seconds. The registered task has an AtLogOn trigger, Interactive logon, Limited run level, and runs `pythonw.exe`. |
| DMN-02 | PASS | Ran the fixed daemon from an isolated data directory. It served `/healthz`; a second ordinary `python -m dory` exited 0 and the first continued returning HTTP 200. |
| DMN-03 | FAIL | On a fresh good-DB startup `/healthz` returned 200 with `db=ok`, but `audio`, `vad`, `wake`, `identity`, `stt`, and `planner` remained `starting`, not `ok`. With a deliberately broken DB, startup exited instead of serving `/healthz` with `db=error` and the other component statuses. |
| DMN-04 | PASS | Against the running isolated daemon, `/_test/echo` returned 401 without a token, 401 with a wrong token, 200 with the Credential Manager token, and 400 with an unexpected Origin. |
| DMN-05 | PASS | The isolated daemon served on loopback; connection to host LAN address `192.168.1.2` on the test port was refused. The existing listener inspection also showed `127.0.0.1:8765`. |
| DMN-06 | FAIL | No end-to-end fake running asyncio task, child process, and open daemon DB connection were available to verify cancellation, child-process grace period, and clean DB close on shutdown. The resource probe used forced process termination, not graceful shutdown. |
| DMN-07 | PASS | Seeded an `EXECUTING` command in the isolated DB, force-killed the daemon process, restarted it, and queried the row: `KILL_PROBE_STATE=FAILED`. Audit rows were `0` before and after; no command/tool re-execution was observed. Restart health returned 200. |
| DMN-08 | FAIL | After sleep/wake the user's `/healthz` returned HTTP 200 at uptime `323.4` seconds, but `audio` remained `starting`, not `ok`. |
| DMN-09 | PASS | Ran `powershell -ExecutionPolicy Bypass -File .\scripts\install_task.ps1` twice. Both succeeded; `Get-ScheduledTask` returned exactly one Dory task. Verified AtLogOn trigger, Interactive logon, Limited run level, restart count 3 / interval PT1M, execution limit PT0S, `DisallowStartIfOnBatteries=False`, and `StopIfGoingOnBatteries=False`; `schtasks /query /tn Dory /fo LIST` reported Interactive only. |
| DMN-10 | FAIL | The quality gate only verified tray importability and enum values. No interactive tray-state timing or menu-action acceptance was exercised. |
| DMN-11 | FAIL | No end-to-end hotkey press during a running fake task was performed. The required cancellation latency, child termination, and persisted pause behavior were not verified. |
| DB-01 | PASS | `PRAGMA journal_mode` returned `wal` for a freshly opened isolated DB under `%TEMP%`, outside the repository; `test_db_wal_mode` also passed. |
| DB-02 | PASS | Numbered migration `001_initial_schema.sql` applied to the isolated DB; reopening it succeeded without duplicate tables. `test_db_migrations_idempotent` passed. |
| DB-03 | PASS | Ran `PRAGMA table_info` for all five tables. `DB_SCHEMA_EXACT=True`: column names and SQLite types matched `SCHEMAS.md`. |
| DB-04 | PASS | `test_command_id_unique` passed: inserting a duplicate command ID raised `sqlite3.IntegrityError`. |
| DB-05 | PASS | `test_audit_log_append_only` passed: insert succeeded and trigger-protected UPDATE and DELETE raised SQLite errors. |
| DB-06 | FAIL | SQL-metacharacter payload round-tripped unchanged, the `commands` table remained present, and unknown column names raise `ValueError` due to the `_COMMAND_COLS` whitelist. However, `upsert_command` still interpolates the validated identifiers into an SQL f-string; the SPEC acceptance explicitly requires zero SQL string interpolation violations. |
| DB-07 | PASS | Encrypted a float32 embedding, inserted the ciphertext into `voice_profiles`, read the blob back, and verified it differed from raw embedding bytes and decrypted to the original values. Unit tests passed the encryption round-trip and wrong-key `InvalidToken` checks. |

## Additional requested checks

- **Daemon startup:** The fixed daemon started and served `/healthz` from an isolated runtime. A deliberately corrupt DB (`not a sqlite database`) caused startup to exit with `sqlite3.DatabaseError: file is not a database`, rather than producing the required health status.
- **Idle CPU/RAM:** Measured the fixed daemon for 300.9 seconds: average CPU 0%, average RAM 4.12 MiB, maximum RAM 4.16 MiB.
- **Shell/eval/exec search:** No `shell=True`, `eval(`, or `exec(` matches in executable source. Matches were documentation text only. Existing `subprocess` callsites use argument lists.
- **Hardcoded-secret search:** No matches in repository source, scripts, or tests for the searched credential/private-key patterns.
- **Quality gate:** Ran `powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1`. Ruff check and format passed; mypy reported `Success: no issues found in 21 source files`; pytest reported `31 passed in 8.30s`; final output was `=== ALL CHECKS PASSED ===`.

**Verdict: FAIL (12 PASS, 6 FAIL)** — Re-verified fixes resolve DMN-01, DMN-02, DMN-04, DMN-05, DMN-07, DMN-09, and DB-07. Remaining failures include the component/broken-DB health behavior (DMN-03), audio after sleep/wake (DMN-08), clean shutdown (DMN-06), tray and kill-switch interactive acceptance (DMN-10/11), and the literal no-interpolation DB-06 acceptance criterion. Do not gate into Wave 2 until required failures are resolved and re-verified.
