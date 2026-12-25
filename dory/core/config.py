"""dory/core/config.py — Load and validate configuration from config.toml.

Config file lives at %LOCALAPPDATA%\\Dory\\config.toml (never in the repo).
Falls back to safe defaults when the file is absent (first run).
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA", "")
    if not base:
        raise RuntimeError("LOCALAPPDATA environment variable is not set")
    return Path(base) / "Dory"


class AudioConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample_rate: int = 16000
    vad_pre_roll_ms: int = 300
    vad_end_silence_ms: int = 800
    vad_max_utterance_s: int = 15
    wake_cooldown_s: float = 2.0
    wake_threshold: float = 0.5
    min_utterance_s: float = 1.0


class IdentityConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speaker_threshold: float = 0.75
    alias_margin: float = 0.05


class PlannerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_provider: str = "gemini"
    fallback_provider: str = "groq"
    timeout_s: int = 10
    max_retries: int = 2
    max_steps: int = 6
    daily_request_limit: int = 500


class ToolsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_output_bytes: int = 65536
    call_timeout_s: int = 30
    path_allowlist: list[str] = Field(default_factory=list)
    url_allowlist: list[str] = Field(default_factory=list)
    app_allowlist: list[str] = Field(default_factory=list)


class SafetyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_timeout_s: int = 30


class LoggingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_bytes: int = 5_242_880  # 5 MB
    backup_count: int = 5
    level: str = "INFO"


class DaemonConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host: str = "127.0.0.1"
    port: int = 8765
    shutdown_grace_s: int = 5


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_dir: Path = Field(default_factory=_data_dir)
    audio: AudioConfig = Field(default_factory=AudioConfig)
    identity: IdentityConfig = Field(default_factory=IdentityConfig)
    planner: PlannerConfig = Field(default_factory=PlannerConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    daemon: DaemonConfig = Field(default_factory=DaemonConfig)

    @model_validator(mode="before")
    @classmethod
    def _coerce_data_dir(cls, values: Any) -> Any:
        if isinstance(values, dict) and "data_dir" in values:
            values["data_dir"] = Path(values["data_dir"])
        return values


def load_settings(config_path: Path | None = None) -> Settings:
    """Load settings from config.toml; return defaults if file is absent."""
    if config_path is None:
        config_path = _data_dir() / "config.toml"

    if not config_path.exists():
        return Settings()

    with config_path.open("rb") as fh:
        raw: dict[str, Any] = tomllib.load(fh)

    return Settings.model_validate(raw)


# Module-level singleton — imported by other modules as `from dory.core.config import settings`
settings: Settings = load_settings()
