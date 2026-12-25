"""dory/__main__.py — Entry point for `python -m dory` and `pythonw -m dory`.

pystray requires the main thread on Windows. The asyncio daemon runs in a
background thread; the tray runs on the main thread and shuts the daemon down
when the user clicks Quit or the kill-switch fires.
"""

from __future__ import annotations

import asyncio
import sys
import threading


def main() -> None:
    from dory.core.logging import configure_logging

    configure_logging()

    from dory.core.logging import get_logger

    log = get_logger(__name__)
    log.info("Dory starting", extra={"python": sys.version})

    from dory.core.daemon import acquire_instance_lock, run_daemon
    from dory.ui.tray import DoryTray

    # DMN-02: check the lock before starting the tray so the second instance
    # exits immediately without showing a tray icon or keeping a process alive.
    if not acquire_instance_lock():
        log.error("another Dory instance is already running — exiting")
        sys.exit(0)

    loop = asyncio.new_event_loop()
    daemon_thread_done = threading.Event()

    def _run_daemon_thread() -> None:
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_daemon())
        except Exception as exc:
            log.error("daemon thread error", extra={"error": str(exc)})
        finally:
            daemon_thread_done.set()

    def _on_quit() -> None:
        """Called by tray Quit or kill-switch — stop the asyncio loop."""
        log.info("quit requested — stopping daemon loop")
        loop.call_soon_threadsafe(loop.stop)

    tray = DoryTray(on_quit=_on_quit)

    daemon_thread = threading.Thread(target=_run_daemon_thread, daemon=True, name="daemon")
    daemon_thread.start()
    log.info("daemon thread started")

    # pystray.Icon.run() must be called on the main thread on Windows
    try:
        tray.run()
    except Exception as exc:
        log.error("tray error", extra={"error": str(exc)})
    finally:
        # Tray exited (Quit clicked or exception) — ensure daemon stops too
        loop.call_soon_threadsafe(loop.stop)
        daemon_thread.join(timeout=10)
        log.info("Dory exited")


if __name__ == "__main__":
    main()
