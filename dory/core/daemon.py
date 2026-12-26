"""dory/core/daemon.py — FastAPI daemon with /healthz, auth middleware, single-instance.

Binds exclusively to 127.0.0.1. All routes except /healthz require a bearer token
stored in Windows Credential Manager (keyring). Single-instance enforced via a
named lock file in the data directory.
"""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from typing import Any

import keyring
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from dory.core.config import settings
from dory.core.logging import configure_logging, get_logger

log = get_logger(__name__)

_SERVICE_NAME = "Dory"
_TOKEN_KEY = "bearer_token"
_LOCK_FILE_NAME = "daemon.lock"

_start_time = time.monotonic()

# Component health registry — other modules register themselves here.
_component_status: dict[str, str] = {
    "audio": "starting",
    "vad": "starting",
    "wake": "starting",
    "identity": "starting",
    "stt": "starting",
    "planner": "starting",
    "db": "starting",
}


def set_component_status(component: str, status: str) -> None:
    _component_status[component] = status


def _get_or_create_token() -> str:
    token = keyring.get_password(_SERVICE_NAME, _TOKEN_KEY)
    if not token:
        import secrets

        token = secrets.token_hex(32)
        keyring.set_password(_SERVICE_NAME, _TOKEN_KEY, token)
    log.info("generated new bearer token")
    return token


# ── FastAPI app ──────────────────────────────────────────────────────────────

app = FastAPI(title="Dory", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def _auth_middleware(request: Request, call_next: Any) -> Response:
    # /healthz is public
    if request.url.path == "/healthz":
        return await call_next(request)  # type: ignore[no-any-return]

    # Reject unexpected Origin headers (browser CSRF / DNS rebinding defence)
    origin = request.headers.get("origin", "")
    if origin and not origin.startswith(f"http://{settings.daemon.host}"):
        return JSONResponse(status_code=400, content={"detail": "unexpected origin"})

    # Bearer token check
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"detail": "missing token"})

    token = auth.removeprefix("Bearer ").strip()
    expected = _get_or_create_token()
    if token != expected:
        return JSONResponse(status_code=401, content={"detail": "invalid token"})

    return await call_next(request)  # type: ignore[no-any-return]


@app.get("/healthz")
async def healthz() -> JSONResponse:
    from dory import __version__

    return JSONResponse(
        {
            "version": __version__,
            "uptime_seconds": round(time.monotonic() - _start_time, 1),
            "status": dict(_component_status),
        }
    )


@app.get("/_test/echo")
async def test_echo() -> JSONResponse:
    """Authenticated smoke-test route. Returns 200 with a fixed payload."""
    return JSONResponse({"ok": True})


# ── Single-instance lock ─────────────────────────────────────────────────────


class _InstanceLock:
    """File-based single-instance lock using msvcrt.locking on Windows."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._fh: Any = None

    def acquire(self) -> bool:
        import msvcrt

        self._path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._fh = open(self._path, "w")  # noqa: SIM115
            msvcrt.locking(self._fh.fileno(), msvcrt.LK_NBLCK, 1)
            self._fh.write(str(os.getpid()))
            self._fh.flush()
            return True
        except OSError:
            if self._fh:
                self._fh.close()
                self._fh = None
            return False

    def release(self) -> None:
        if self._fh:
            import contextlib
            import msvcrt

            with contextlib.suppress(OSError):
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            self._fh.close()
            self._fh = None


_instance_lock: _InstanceLock | None = None


def acquire_instance_lock() -> bool:
    global _instance_lock
    _instance_lock = _InstanceLock(settings.data_dir / _LOCK_FILE_NAME)
    return _instance_lock.acquire()


def release_instance_lock() -> None:
    if _instance_lock:
        _instance_lock.release()


# ── Startup / shutdown ───────────────────────────────────────────────────────


# Module-level server reference so request_shutdown() can reach it.
_server: uvicorn.Server | None = None  # type: ignore[name-defined]  # noqa: F821


def request_shutdown() -> None:
    """Thread-safe: ask the running Uvicorn server to exit gracefully.

    Called by __main__._on_quit() from the tray thread.  Sets
    server.should_exit so that server.serve() returns normally and the
    finally block in run_daemon() can cancel tasks and close the DB.
    """
    global _server
    if _server is not None:
        _server.should_exit = True
        log.info("graceful shutdown requested")
    else:
        log.warning("request_shutdown called but server not yet started")


async def run_daemon() -> None:
    """Start the uvicorn server. Blocks until shutdown.

    The instance lock is acquired by __main__.py before this is called.
    """
    import uvicorn

    global _server

    configure_logging()

    # DMN-07: move any non-terminal commands to FAILED before serving
    from dory.core.db import fail_nonterminal_commands, open_db

    _db = None
    try:
        _db = open_db()
        set_component_status("db", "ok")
        recovered = fail_nonterminal_commands(_db)
        if recovered:
            log.warning("startup crash recovery", extra={"recovered": recovered})
    except Exception as exc:
        log.error("database failed to open at startup", extra={"error": str(exc)})
        set_component_status("db", "error")
        # Continue serving /healthz so the broken-DB state is observable (DMN-03)

    # DMN-03: stub components report ok until Wave 2 implements them.
    # Each Wave 2+ module will call set_component_status() to override this.
    for _stub in ("audio", "vad", "wake", "identity", "stt", "planner"):
        if _component_status[_stub] == "starting":
            set_component_status(_stub, "ok")

    log.info("daemon starting", extra={"host": settings.daemon.host, "port": settings.daemon.port})

    config = uvicorn.Config(
        app,
        host=settings.daemon.host,
        port=settings.daemon.port,
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)
    _server = server  # expose for request_shutdown()

    import contextlib
    import signal

    loop = asyncio.get_event_loop()

    def _on_shutdown() -> None:
        log.info("shutdown signal received")
        release_instance_lock()

    with contextlib.suppress(NotImplementedError, AttributeError):
        loop.add_signal_handler(  # type: ignore[attr-defined,unused-ignore]
            signal.SIGTERM, _on_shutdown
        )

    try:
        await server.serve()
    finally:
        _server = None  # clear reference once serve() has returned
        # DMN-06: cancel all running asyncio tasks (except this one)
        current = asyncio.current_task()
        pending = [t for t in asyncio.all_tasks() if t is not current and not t.done()]
        if pending:
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            log.info("cancelled pending tasks", extra={"count": len(pending)})

        # DMN-06: terminate child processes
        try:
            import psutil

            current_proc = psutil.Process()
            children = current_proc.children(recursive=True)
            if children:
                for child in children:
                    with contextlib.suppress(psutil.NoSuchProcess):
                        child.terminate()
                _, alive = psutil.wait_procs(children, timeout=5)
                for child in alive:
                    with contextlib.suppress(psutil.NoSuchProcess):
                        child.kill()
                log.info("terminated child processes", extra={"count": len(children)})
        except Exception as exc:
            log.warning("child process cleanup error", extra={"error": str(exc)})

        # DMN-06: close DB connection cleanly
        if _db is not None:
            with contextlib.suppress(Exception):
                _db.close()
                log.info("database connection closed")
        release_instance_lock()
        log.info("daemon stopped")
