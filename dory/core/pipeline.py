"""dory/core/pipeline.py — Pipeline orchestrator stub.

Orchestrates the 8 pipeline stages in order. Any stage may reject the command;
rejection is always logged. Kill-switch is checked between stages.
Full stage implementations are added in later waves.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from dory.core.logging import get_logger
from dory.core.state import CommandState, transition

log = get_logger(__name__)

# Set to True by the kill-switch; checked between every stage.
_killed = False


def set_killed(value: bool) -> None:
    global _killed
    _killed = value


def is_killed() -> bool:
    return _killed


class PipelineError(Exception):
    """Raised when a stage rejects the command."""


async def run_pipeline(audio_bytes: bytes) -> str:
    """Run a voice command through all 8 stages. Returns command_id.

    Stages 1–8 are stubs; each will be filled in by its respective wave prompt.
    The state machine and kill-switch checks are wired now.
    """
    command_id = str(uuid.uuid4())
    state = CommandState.RECEIVED
    log.info("pipeline started", extra={"command_id": command_id})

    stages = [
        ("vad_wake", _stage_vad_wake),
        ("identity", _stage_identity),
        ("stt", _stage_stt),
        ("memory", _stage_memory),
        ("planner", _stage_planner),
        ("policy", _stage_policy),
        ("execution", _stage_execution),
        ("verify_audit", _stage_verify_audit),
    ]

    context: dict[str, object] = {
        "command_id": command_id,
        "audio_bytes": audio_bytes,
        "created_at": datetime.now(UTC).isoformat(),
    }

    for stage_name, stage_fn in stages:
        if _killed:
            log.warning(
                "pipeline cancelled by kill-switch",
                extra={"command_id": command_id, "stage": stage_name},
            )
            state = transition(state, CommandState.CANCELLED)
            return command_id

        try:
            context = await stage_fn(context)
        except PipelineError as exc:
            log.warning(
                "pipeline rejected",
                extra={"command_id": command_id, "stage": stage_name, "reason": str(exc)},
            )
            state = transition(state, CommandState.FAILED)
            return command_id
        except Exception as exc:
            log.error(
                "pipeline error",
                extra={"command_id": command_id, "stage": stage_name, "error": str(exc)},
            )
            state = transition(state, CommandState.FAILED)
            return command_id

    state = transition(state, CommandState.DONE)
    log.info("pipeline done", extra={"command_id": command_id})
    return command_id


# ── Stage stubs (filled in by wave prompts P13–P43) ─────────────────────────


async def _stage_vad_wake(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("vad_wake not yet implemented")


async def _stage_identity(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("identity not yet implemented")


async def _stage_stt(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("stt not yet implemented")


async def _stage_memory(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("memory not yet implemented")


async def _stage_planner(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("planner not yet implemented")


async def _stage_policy(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("policy not yet implemented")


async def _stage_execution(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("execution not yet implemented")


async def _stage_verify_audit(ctx: dict[str, object]) -> dict[str, object]:
    raise PipelineError("verify_audit not yet implemented")
