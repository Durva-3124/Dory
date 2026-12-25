"""dory/core/logging.py — Structured JSONL rotating logger with redaction.

Usage:
    from dory.core.logging import get_logger
    log = get_logger(__name__)
    log.info("stage complete", command_id="abc", stage="vad")
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import re
import time
from pathlib import Path
from typing import Any

from dory.core.config import settings

# Patterns that must never appear in logs
_REDACT_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)(api[_-]?key|token|bearer|password|secret)\s*[=:]\s*\S+"),
    re.compile(r"[A-Za-z0-9+/]{32,}={0,2}"),  # base64-ish long strings
    re.compile(re.escape(str(Path.home())), re.IGNORECASE),  # home dir path
]

_REDACTED = "[REDACTED]"


def _redact(value: str) -> str:
    for pattern in _REDACT_PATTERNS:
        value = pattern.sub(_REDACTED, value)
    return value


class _JsonlFormatter(logging.Formatter):
    """Formats each log record as a single JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": _redact(record.getMessage()),
        }
        # Extra fields attached via log.info("msg", extra={...}) or structlog-style kwargs
        for key, val in record.__dict__.items():
            if key not in (
                "name",
                "msg",
                "args",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "exc_info",
                "exc_text",
                "stack_info",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
                "message",
                "taskName",
            ):
                payload[key] = _redact(str(val)) if isinstance(val, str) else val

        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def _build_handler(log_dir: Path) -> logging.Handler:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "dory.log"
    cfg = settings.logging
    handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=cfg.max_bytes,
        backupCount=cfg.backup_count,
        encoding="utf-8",
    )
    handler.setFormatter(_JsonlFormatter())
    return handler


def _build_console_handler() -> logging.Handler:
    handler = logging.StreamHandler()
    handler.setFormatter(_JsonlFormatter())
    return handler


_configured = False


def configure_logging(log_dir: Path | None = None) -> None:
    """Call once at daemon startup to attach file + console handlers."""
    global _configured
    if _configured:
        return
    _configured = True

    if log_dir is None:
        log_dir = settings.data_dir / "logs"

    level = getattr(logging, settings.logging.level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(_build_handler(log_dir))
    root.addHandler(_build_console_handler())


def get_logger(name: str) -> logging.Logger:
    """Return a named logger. configure_logging() must be called first."""
    return logging.getLogger(name)
