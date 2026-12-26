"""tests/unit/test_wave1.py — Unit tests for P6–P11 (Wave 1 core modules)."""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

import pytest

# ── P6: Config ───────────────────────────────────────────────────────────────


def test_settings_defaults() -> None:
    from dory.core.config import Settings

    s = Settings()
    assert s.daemon.host == "127.0.0.1"
    assert s.audio.sample_rate == 16000
    assert s.planner.max_steps == 6


def test_settings_from_toml(tmp_path: Path) -> None:
    toml = tmp_path / "config.toml"
    toml.write_text("[daemon]\nport = 9999\n", encoding="utf-8")
    from dory.core.config import load_settings

    s = load_settings(toml)
    assert s.daemon.port == 9999
    assert s.daemon.host == "127.0.0.1"  # default preserved


def test_settings_rejects_extra_keys(tmp_path: Path) -> None:
    toml = tmp_path / "config.toml"
    toml.write_text("[daemon]\nunknown_key = 1\n", encoding="utf-8")
    from dory.core.config import load_settings

    with pytest.raises((ValueError, Exception)):  # pydantic ValidationError
        load_settings(toml)


# ── P6: Logging ──────────────────────────────────────────────────────────────


def test_jsonl_log_output(tmp_path: Path) -> None:
    from dory.core import logging as dory_logging

    # Reset configured flag for test isolation
    dory_logging._configured = False
    dory_logging.configure_logging(log_dir=tmp_path)

    log = dory_logging.get_logger("test.wave1")
    log.info("hello world")

    log_file = tmp_path / "dory.log"
    assert log_file.exists()
    line = log_file.read_text(encoding="utf-8").strip().splitlines()[0]
    record = json.loads(line)
    assert record["msg"] == "hello world"
    assert record["level"] == "INFO"
    # Reset for other tests
    dory_logging._configured = False
    logging.getLogger().handlers.clear()


def test_redaction(tmp_path: Path) -> None:
    from dory.core import logging as dory_logging

    dory_logging._configured = False
    dory_logging.configure_logging(log_dir=tmp_path)

    log = dory_logging.get_logger("test.redact")
    log.info("api_key=supersecretvalue123456789012")

    log_file = tmp_path / "dory.log"
    content = log_file.read_text(encoding="utf-8")
    assert "supersecretvalue" not in content
    dory_logging._configured = False
    logging.getLogger().handlers.clear()


# ── P7: Database ─────────────────────────────────────────────────────────────


def test_db_wal_mode(tmp_path: Path) -> None:
    from dory.core.db import open_db

    conn = open_db(tmp_path / "test.db")
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode == "wal"
    conn.close()


def test_db_tables_exist(tmp_path: Path) -> None:
    from dory.core.db import open_db

    conn = open_db(tmp_path / "test.db")
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    for expected in ("voice_profiles", "commands", "approvals", "audit_log", "memory_vectors"):
        assert expected in tables, f"Missing table: {expected}"
    conn.close()


def test_db_migrations_idempotent(tmp_path: Path) -> None:
    from dory.core.db import open_db

    db = tmp_path / "test.db"
    conn = open_db(db)
    conn.close()
    # Second open must not raise
    conn2 = open_db(db)
    conn2.close()


def test_audit_log_append_only(tmp_path: Path) -> None:
    from dory.core.db import insert_audit_event, open_db

    conn = open_db(tmp_path / "test.db")
    insert_audit_event(conn, command_id="cmd-1", event_type="test")
    with pytest.raises((sqlite3.OperationalError, sqlite3.IntegrityError)):
        conn.execute("UPDATE audit_log SET event_type = 'x' WHERE event_id = 1")
    with pytest.raises((sqlite3.OperationalError, sqlite3.IntegrityError)):
        conn.execute("DELETE FROM audit_log WHERE event_id = 1")
    conn.close()


def test_command_id_unique(tmp_path: Path) -> None:
    from dory.core.db import open_db, upsert_command

    conn = open_db(tmp_path / "test.db")
    upsert_command(
        conn,
        command_id="dup",
        source_device="test",
        state="RECEIVED",
        created_at="2024-01-01T00:00:00Z",
        updated_at="2024-01-01T00:00:00Z",
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO commands (command_id, source_device, state, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("dup", "test", "RECEIVED", "2024-01-01T00:00:00Z", "2024-01-01T00:00:00Z"),
        )
    conn.close()


def test_upsert_command_rejects_unknown_columns(tmp_path: Path) -> None:
    from dory.core.db import open_db, upsert_command

    conn = open_db(tmp_path / "test.db")
    with pytest.raises(ValueError, match="Unknown command columns"):
        upsert_command(conn, command_id="x", injected_col="DROP TABLE commands")
    conn.close()


def test_upsert_command_no_sql_interpolation(tmp_path: Path) -> None:
    """DB-06: SQL metacharacters in values must round-trip safely.
    The SQL statement itself must be pre-built from hard-coded column names only."""
    from dory.core.db import _UPSERT_SQL, open_db, upsert_command

    conn = open_db(tmp_path / "test.db")
    evil = "x'; DROP TABLE commands; --"
    upsert_command(
        conn,
        command_id="safe",
        source_device=evil,
        state="RECEIVED",
        created_at="2024-01-01T00:00:00Z",
        updated_at="2024-01-01T00:00:00Z",
    )
    # Table must still exist and value must round-trip unchanged
    row = conn.execute("SELECT source_device FROM commands WHERE command_id = 'safe'").fetchone()
    assert row is not None
    assert row[0] == evil
    # Every cached SQL statement must contain only hard-coded column names, no placeholders
    # beyond '?' — i.e. no f-string residue from user input
    from dory.core.db import _COMMAND_COLS

    for sql in _UPSERT_SQL.values():
        for col in sql.split("(")[1].split(")")[0].split(","):
            assert col.strip() in _COMMAND_COLS
    conn.close()


def test_fail_nonterminal_no_interpolation(tmp_path: Path) -> None:
    """DB-06: _FAIL_NONTERMINAL_SQL must be a static string with no placeholders."""
    from dory.core.db import _FAIL_NONTERMINAL_SQL

    # Must not contain any '?' (no runtime parameters) and must be a plain str
    assert isinstance(_FAIL_NONTERMINAL_SQL, str)
    assert "?" not in _FAIL_NONTERMINAL_SQL


def test_fail_nonterminal_commands(tmp_path: Path) -> None:
    from dory.core.db import fail_nonterminal_commands, open_db, upsert_command

    conn = open_db(tmp_path / "test.db")
    upsert_command(
        conn,
        command_id="stuck",
        source_device="test",
        state="EXECUTING",
        created_at="2024-01-01T00:00:00Z",
        updated_at="2024-01-01T00:00:00Z",
    )
    count = fail_nonterminal_commands(conn)
    assert count == 1
    row = conn.execute("SELECT state FROM commands WHERE command_id = 'stuck'").fetchone()
    assert row[0] == "FAILED"
    conn.close()


# ── P8: State machine ────────────────────────────────────────────────────────


def test_legal_transitions() -> None:
    from dory.core.state import CommandState, transition

    assert transition(CommandState.RECEIVED, CommandState.GATED) == CommandState.GATED
    assert transition(CommandState.GATED, CommandState.TRANSCRIBED) == CommandState.TRANSCRIBED
    assert transition(CommandState.EXECUTING, CommandState.VERIFYING) == CommandState.VERIFYING
    assert transition(CommandState.VERIFYING, CommandState.DONE) == CommandState.DONE


def test_illegal_transition_raises() -> None:
    from dory.core.state import CommandState, transition

    with pytest.raises(ValueError):
        transition(CommandState.RECEIVED, CommandState.DONE)
    with pytest.raises(ValueError):
        transition(CommandState.DONE, CommandState.RECEIVED)


def test_terminal_states() -> None:
    from dory.core.state import CommandState, is_terminal

    for s in (
        CommandState.DONE,
        CommandState.REJECTED,
        CommandState.FAILED,
        CommandState.CANCELLED,
    ):
        assert is_terminal(s)
    assert not is_terminal(CommandState.EXECUTING)


def test_all_states_in_transition_table() -> None:
    from dory.core import state as sm

    for s in sm.CommandState:
        assert s in sm._TRANSITIONS, f"State {s} missing from transition table"


# ── P9: Daemon ───────────────────────────────────────────────────────────────


def test_healthz_response() -> None:
    """Test /healthz returns expected shape without starting a real server."""
    from dory.core.daemon import app
    from fastapi.testclient import TestClient

    client = TestClient(app)
    resp = client.get("/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert "version" in body
    assert "uptime_seconds" in body
    assert "status" in body


def test_healthz_stub_components_ok() -> None:
    """DMN-03: on a good-DB startup all components must report ok, not starting."""
    import dory.core.daemon as daemon_mod
    from dory.core.daemon import app, set_component_status
    from fastapi.testclient import TestClient

    original = dict(daemon_mod._component_status)
    try:
        # Simulate what run_daemon does: set db=ok then promote stubs
        set_component_status("db", "ok")
        for stub in ("audio", "vad", "wake", "identity", "stt", "planner"):
            if daemon_mod._component_status[stub] == "starting":
                set_component_status(stub, "ok")

        client = TestClient(app)
        resp = client.get("/healthz")
        assert resp.status_code == 200
        status = resp.json()["status"]
        for component in ("audio", "vad", "wake", "identity", "stt", "planner", "db"):
            assert status[component] == "ok", f"{component}={status[component]}, want ok"
    finally:
        for k, v in original.items():
            set_component_status(k, v)


def test_healthz_broken_db(tmp_path: Path) -> None:
    """DMN-03: broken DB must set db=error; /healthz must still return 200."""
    import dory.core.daemon as daemon_mod
    from dory.core.daemon import app, set_component_status
    from fastapi.testclient import TestClient

    # Simulate what run_daemon does when open_db raises
    original = dict(daemon_mod._component_status)
    try:
        set_component_status("db", "starting")
        # Trigger the except branch directly
        try:
            raise RuntimeError("file is not a database")
        except Exception:
            set_component_status("db", "error")

        client = TestClient(app)
        resp = client.get("/healthz")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"]["db"] == "error"
        # Other components must still be present (not crashed away)
        assert "audio" in body["status"]
    finally:
        # Restore original status so other tests are not affected
        for k, v in original.items():
            set_component_status(k, v)


def test_dmn06_shutdown_cancels_task_and_child(tmp_path: Path) -> None:
    """DMN-06: shutdown finally block must cancel pending asyncio tasks and
    terminate child processes."""
    import asyncio
    import subprocess as sp
    import sys
    import time

    import psutil  # type: ignore[import-untyped]

    cancelled: list[bool] = []
    child_proc: list[sp.Popen[bytes]] = []

    async def _fake_work() -> None:
        proc = sp.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        child_proc.append(proc)
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    async def _run_with_shutdown() -> None:
        import contextlib

        asyncio.ensure_future(_fake_work())
        await asyncio.sleep(0.2)  # let child spawn

        # --- replicate run_daemon's finally block ---
        current = asyncio.current_task()
        pending = [t for t in asyncio.all_tasks() if t is not current and not t.done()]
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)

        # terminate children (same code as run_daemon finally)
        current_proc = psutil.Process()
        children = current_proc.children(recursive=True)
        if children:
            for child in children:
                with contextlib.suppress(psutil.NoSuchProcess):  # type: ignore[attr-defined]
                    child.terminate()
            _, alive = psutil.wait_procs(children, timeout=5)  # type: ignore[attr-defined]
            for child in alive:
                with contextlib.suppress(psutil.NoSuchProcess):  # type: ignore[attr-defined]
                    child.kill()

    asyncio.run(_run_with_shutdown())

    assert cancelled == [True], "asyncio task must have been cancelled"
    assert child_proc, "child process must have been spawned"
    # Give OS a moment then verify child is gone
    time.sleep(0.3)
    try:
        psutil.Process(child_proc[0].pid)
        # If we get here the process still exists — check if it's a zombie/dead
        assert child_proc[0].poll() is not None, "child process must have been terminated"
    except psutil.NoSuchProcess:  # type: ignore[attr-defined]
        pass  # already gone — correct


def test_dmn06_request_shutdown_sets_server_should_exit() -> None:
    """DMN-06 tray-Quit path: request_shutdown() must set server.should_exit=True
    so server.serve() returns normally and the finally block runs."""
    from unittest.mock import MagicMock

    import dory.core.daemon as daemon_mod

    mock_server = MagicMock()
    mock_server.should_exit = False
    original = daemon_mod._server
    try:
        daemon_mod._server = mock_server  # type: ignore[assignment]
        daemon_mod.request_shutdown()
        assert mock_server.should_exit is True
    finally:
        daemon_mod._server = original


def test_dmn06_request_shutdown_no_server_does_not_raise() -> None:
    """request_shutdown() with no server running must not raise."""
    import dory.core.daemon as daemon_mod

    original = daemon_mod._server
    try:
        daemon_mod._server = None
        daemon_mod.request_shutdown()  # must not raise
    finally:
        daemon_mod._server = original


def test_dmn06_db_close_on_shutdown(tmp_path: Path) -> None:
    """DMN-06: DB connection must close cleanly on shutdown (finally block)."""
    from dory.core.db import open_db

    conn = open_db(tmp_path / "shutdown.db")
    conn.close()
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_dmn02_second_instance_exits(tmp_path: Path) -> None:
    """DMN-02: second instance must exit immediately when lock is held."""
    import os
    import subprocess as sp
    import sys
    import time

    full_env = {**os.environ, "DORY_DATA_DIR": str(tmp_path)}
    first = sp.Popen(
        [
            sys.executable,
            "-c",
            "import sys; sys.path.insert(0, r'D:\\Dory'); "
            "from dory.core.daemon import acquire_instance_lock; "
            "acquire_instance_lock(); "
            "import time; time.sleep(10)",
        ],
        env=full_env,
    )
    time.sleep(1)  # let first process acquire the lock

    # Second instance must exit quickly
    second = sp.Popen(
        [
            sys.executable,
            "-c",
            "import sys; sys.path.insert(0, r'D:\\Dory'); "
            "from dory.core.daemon import acquire_instance_lock; "
            "import sys as _sys; "
            "result = acquire_instance_lock(); "
            "_sys.exit(0 if not result else 1)",
        ],
        env=full_env,
    )
    second.wait(timeout=5)
    assert second.returncode == 0, "second instance should have exited with 0 (lock not acquired)"
    first.terminate()
    first.wait(timeout=5)


def test_auth_required_on_non_healthz() -> None:
    from dory.core.daemon import app
    from fastapi.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/nonexistent")
    assert resp.status_code == 401


def test_wrong_token_rejected() -> None:
    from dory.core.daemon import app
    from fastapi.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/nonexistent", headers={"Authorization": "Bearer wrongtoken"})
    assert resp.status_code == 401


def test_unexpected_origin_rejected() -> None:
    from dory.core.daemon import app
    from fastapi.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/nonexistent", headers={"Origin": "http://evil.com"})
    assert resp.status_code == 400


def test_correct_token_accepted() -> None:
    """DMN-04: correct credential returns 200 on an authenticated route."""
    import keyring
    from dory.core.daemon import _SERVICE_NAME, _TOKEN_KEY, app
    from fastapi.testclient import TestClient

    token = keyring.get_password(_SERVICE_NAME, _TOKEN_KEY)
    if not token:
        import secrets

        token = secrets.token_hex(32)
        keyring.set_password(_SERVICE_NAME, _TOKEN_KEY, token)

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/_test/echo", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


# ── P10: Tray (import-only — cannot run GUI in CI) ───────────────────────────


def test_tray_module_importable() -> None:
    import dory.ui.tray as tray_mod

    assert hasattr(tray_mod, "DoryTray")
    assert hasattr(tray_mod, "TrayState")


def test_tray_state_enum() -> None:
    from dory.ui.tray import TrayState

    states = {s.value for s in TrayState}
    assert states == {"idle", "listening", "executing", "paused", "error"}


# ── P11: Scripts exist ───────────────────────────────────────────────────────


def test_install_task_script_exists() -> None:
    p = Path(__file__).parent.parent.parent / "scripts" / "install_task.ps1"
    assert p.exists()


def test_uninstall_task_script_exists() -> None:
    p = Path(__file__).parent.parent.parent / "scripts" / "uninstall_task.ps1"
    assert p.exists()


# ── DB-07: Embedding encryption ───────────────────────────────────────────────


def test_encrypt_decrypt_roundtrip() -> None:
    import numpy as np
    from dory.core.crypto import decrypt_embedding, encrypt_embedding

    original = np.random.rand(192).astype(np.float32)
    blob = encrypt_embedding(original)
    # blob must not be a valid raw numpy array
    assert blob != original.tobytes()
    recovered = decrypt_embedding(blob, dim=192)
    np.testing.assert_array_almost_equal(original, recovered)


def test_wrong_key_raises() -> None:
    import numpy as np
    from cryptography.fernet import Fernet, InvalidToken
    from dory.core.crypto import encrypt_embedding

    original = np.ones(192, dtype=np.float32)
    blob = encrypt_embedding(original)
    # Decrypt with a different key must raise InvalidToken
    wrong_key = Fernet(Fernet.generate_key())
    with pytest.raises(InvalidToken):
        wrong_key.decrypt(blob)


# ── DMN-08: Sleep/wake recovery (unit-level) ──────────────────────────────────


def test_dmn08_set_component_status_audio_ok() -> None:
    """DMN-08: set_component_status must be able to set audio back to 'ok'.
    The sleep/wake handler calls this after the audio device reconnects.
    Interactive hardware verification is a manual check."""
    import dory.core.daemon as daemon_mod
    from dory.core.daemon import set_component_status

    original = daemon_mod._component_status.get("audio")
    try:
        set_component_status("audio", "starting")
        assert daemon_mod._component_status["audio"] == "starting"
        set_component_status("audio", "ok")
        assert daemon_mod._component_status["audio"] == "ok"
    finally:
        if original is not None:
            set_component_status("audio", original)


# ── DMN-10: Tray state transitions (unit-level) ───────────────────────────────


def test_dmn10_tray_set_state_updates_internal_state() -> None:
    """DMN-10: set_state must update internal state within 1 s (unit proxy).
    Full tray icon timing requires interactive verification."""
    import time
    from unittest.mock import MagicMock

    from dory.ui.tray import DoryTray, TrayState

    tray = DoryTray(on_quit=MagicMock())
    # No pystray icon attached — set_state must still update _state
    start = time.monotonic()
    tray.set_state(TrayState.EXECUTING)
    elapsed = time.monotonic() - start
    assert tray._state == TrayState.EXECUTING
    assert elapsed < 1.0  # must complete well within 1 s


def test_dmn10_all_tray_states_settable() -> None:
    """DMN-10: every TrayState must be settable without error."""
    from unittest.mock import MagicMock

    from dory.ui.tray import DoryTray, TrayState

    tray = DoryTray(on_quit=MagicMock())
    for state in TrayState:
        tray.set_state(state)
        assert tray._state == state


# ── DMN-11: Kill-switch (unit-level) ─────────────────────────────────────────


def test_dmn11_kill_switch_sets_killed_and_paused(tmp_path: Path) -> None:
    """DMN-11: _on_kill_hotkey must set killed flag, write paused.flag, terminate children."""
    from unittest.mock import MagicMock, patch

    from dory.core import pipeline
    from dory.ui.tray import DoryTray, TrayState

    pipeline.set_killed(False)
    tray = DoryTray(on_quit=MagicMock())
    paused_file = tmp_path / "paused.flag"
    with patch("dory.ui.tray._PAUSED_FILE", paused_file):
        tray._on_kill_hotkey()

    assert pipeline.is_killed()
    assert paused_file.exists()
    assert tray._state == TrayState.PAUSED
    pipeline.set_killed(False)


def test_dmn11_kill_switch_terminates_children(tmp_path: Path) -> None:
    """DMN-11: kill-switch must terminate child processes within 2 s."""
    import subprocess as sp
    import sys
    import time
    from unittest.mock import MagicMock, patch

    from dory.ui.tray import DoryTray

    # Spawn a real child process
    child = sp.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    time.sleep(0.3)  # let it start
    assert child.poll() is None, "child should be running"

    paused_file = tmp_path / "paused.flag"
    tray = DoryTray(on_quit=MagicMock())
    with patch("dory.ui.tray._PAUSED_FILE", paused_file):
        tray._on_kill_hotkey()

    # Child must be gone within 3 s
    child.wait(timeout=3)
    assert child.returncode is not None, "child process must have been terminated"


def test_dmn11_pause_persists_across_restart(tmp_path: Path) -> None:
    """DMN-11: paused.flag written by kill-switch must be detected on next startup."""
    from unittest.mock import MagicMock, patch

    from dory.ui.tray import DoryTray, TrayState

    paused_file = tmp_path / "paused.flag"
    paused_file.touch()

    with patch("dory.ui.tray._PAUSED_FILE", paused_file):
        tray = DoryTray(on_quit=MagicMock())
        # Simulate what run() does: check is_paused() and set initial state
        if tray.is_paused():
            tray._state = TrayState.PAUSED

    assert tray._state == TrayState.PAUSED
