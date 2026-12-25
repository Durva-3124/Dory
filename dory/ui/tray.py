"""dory/ui/tray.py — System tray icon with 5 states and global kill-switch hotkey.

States: idle, listening, executing, paused, error.
Menu: Pause, Resume, Stop current action, Open logs, Quit.
Kill-switch: Ctrl+Alt+Shift+D — cancels all work, pauses listening.
"""

from __future__ import annotations

import contextlib
import subprocess
import threading
from collections.abc import Callable
from enum import Enum

import keyboard
import pystray
from PIL import Image, ImageDraw

from dory.core.config import settings
from dory.core.logging import get_logger
from dory.core.pipeline import set_killed

log = get_logger(__name__)

_KILL_HOTKEY = "ctrl+alt+shift+d"
_PAUSED_FILE = settings.data_dir / "paused.flag"


class TrayState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    EXECUTING = "executing"
    PAUSED = "paused"
    ERROR = "error"


# Colour per state (RGB)
_STATE_COLOURS: dict[TrayState, tuple[int, int, int]] = {
    TrayState.IDLE: (100, 149, 237),  # cornflower blue
    TrayState.LISTENING: (50, 205, 50),  # lime green
    TrayState.EXECUTING: (255, 165, 0),  # orange
    TrayState.PAUSED: (169, 169, 169),  # grey
    TrayState.ERROR: (220, 20, 60),  # crimson
}


def _make_icon(state: TrayState) -> Image.Image:
    """Generate a 64×64 solid-colour circle icon for the given state."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    colour = _STATE_COLOURS[state]
    draw.ellipse((4, 4, 60, 60), fill=colour)
    return img


class DoryTray:
    def __init__(self, on_quit: Callable[[], None]) -> None:
        self._on_quit = on_quit
        self._state = TrayState.IDLE
        self._icon: pystray.Icon | None = None
        self._stop_event = threading.Event()

    # ── Public API ───────────────────────────────────────────────────────────

    def set_state(self, state: TrayState) -> None:
        self._state = state
        if self._icon:
            self._icon.icon = _make_icon(state)
            self._icon.title = f"Dory — {state.value}"
        log.info("tray state changed", extra={"state": state.value})

    def is_paused(self) -> bool:
        return _PAUSED_FILE.exists()

    # ── Menu actions ─────────────────────────────────────────────────────────

    def _pause(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        _PAUSED_FILE.parent.mkdir(parents=True, exist_ok=True)
        _PAUSED_FILE.touch()
        self.set_state(TrayState.PAUSED)
        log.info("listening paused via tray")

    def _resume(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        _PAUSED_FILE.unlink(missing_ok=True)
        self.set_state(TrayState.IDLE)
        log.info("listening resumed via tray")

    def _stop_action(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        log.info("stop current action requested via tray")
        set_killed(True)
        self.set_state(TrayState.IDLE)

    def _open_logs(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        log_dir = settings.data_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["explorer", str(log_dir)])  # noqa: S603, S607

    def _quit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        log.info("quit requested via tray")
        icon.stop()
        self._stop_event.set()
        self._on_quit()

    # ── Kill-switch ──────────────────────────────────────────────────────────

    def _on_kill_hotkey(self) -> None:
        log.warning("kill-switch activated", extra={"hotkey": _KILL_HOTKEY})
        set_killed(True)
        # DMN-11: terminate all child processes of this process
        try:
            import os

            import psutil

            current = psutil.Process(os.getpid())
            children = current.children(recursive=True)
            for child in children:
                with contextlib.suppress(psutil.NoSuchProcess):
                    child.terminate()
            # Give them a moment then kill any survivors
            _, alive = psutil.wait_procs(children, timeout=2)
            for child in alive:
                with contextlib.suppress(psutil.NoSuchProcess):
                    child.kill()
            if children:
                log.info("kill-switch terminated child processes", extra={"count": len(children)})
        except Exception as exc:
            log.error("kill-switch child termination error", extra={"error": str(exc)})
        _PAUSED_FILE.parent.mkdir(parents=True, exist_ok=True)
        _PAUSED_FILE.touch()
        self.set_state(TrayState.PAUSED)

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self) -> None:
        """Start the tray icon and hotkey listener. Blocks until quit.

        The keyboard hotkey is registered in a background thread so it does
        not interfere with pystray's Windows message pump on the main thread.
        """

        # Register the kill-switch hotkey in a daemon thread so pystray owns
        # the main-thread message pump without interference.
        def _register_hotkey() -> None:
            keyboard.add_hotkey(_KILL_HOTKEY, self._on_kill_hotkey)
            log.info("kill-switch registered", extra={"hotkey": _KILL_HOTKEY})
            keyboard.wait()  # block this thread so the hook stays alive

        hotkey_thread = threading.Thread(target=_register_hotkey, daemon=True, name="hotkey")
        hotkey_thread.start()

        if self.is_paused():
            self._state = TrayState.PAUSED
            log.info("tray starting in paused state")

        log.info("tray starting", extra={"state": self._state.value})

        menu = pystray.Menu(
            pystray.MenuItem("Pause", self._pause),
            pystray.MenuItem("Resume", self._resume),
            pystray.MenuItem("Stop current action", self._stop_action),
            pystray.MenuItem("Open logs", self._open_logs),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._quit),
        )

        self._icon = pystray.Icon(
            "Dory",
            icon=_make_icon(self._state),
            title=f"Dory — {self._state.value}",
            menu=menu,
        )
        self._icon.run()
