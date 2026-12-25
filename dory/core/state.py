"""dory/core/state.py — Command state machine.

Defines the 11 CommandState values and the legal transition table.
Raises ValueError on any illegal transition attempt.
"""

from __future__ import annotations

from enum import Enum


class CommandState(str, Enum):
    RECEIVED = "RECEIVED"
    GATED = "GATED"
    TRANSCRIBED = "TRANSCRIBED"
    PLANNED = "PLANNED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    DONE = "DONE"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


TERMINAL_STATES: frozenset[CommandState] = frozenset(
    {
        CommandState.DONE,
        CommandState.REJECTED,
        CommandState.FAILED,
        CommandState.CANCELLED,
    }
)

# Maps each state to the set of states it may legally transition to.
_TRANSITIONS: dict[CommandState, frozenset[CommandState]] = {
    CommandState.RECEIVED: frozenset(
        {
            CommandState.GATED,
            CommandState.REJECTED,
            CommandState.FAILED,
        }
    ),
    CommandState.GATED: frozenset(
        {
            CommandState.TRANSCRIBED,
            CommandState.REJECTED,
            CommandState.FAILED,
        }
    ),
    CommandState.TRANSCRIBED: frozenset(
        {
            CommandState.PLANNED,
            CommandState.FAILED,
            CommandState.CANCELLED,
        }
    ),
    CommandState.PLANNED: frozenset(
        {
            CommandState.AWAITING_APPROVAL,
            CommandState.EXECUTING,
            CommandState.FAILED,
            CommandState.CANCELLED,
        }
    ),
    CommandState.AWAITING_APPROVAL: frozenset(
        {
            CommandState.EXECUTING,
            CommandState.REJECTED,
            CommandState.CANCELLED,
        }
    ),
    CommandState.EXECUTING: frozenset(
        {
            CommandState.VERIFYING,
            CommandState.FAILED,
            CommandState.CANCELLED,
        }
    ),
    CommandState.VERIFYING: frozenset(
        {
            CommandState.DONE,
            CommandState.FAILED,
        }
    ),
    # Terminal states have no outgoing transitions.
    CommandState.DONE: frozenset(),
    CommandState.REJECTED: frozenset(),
    CommandState.FAILED: frozenset(),
    CommandState.CANCELLED: frozenset(),
}


def transition(current: CommandState, next_state: CommandState) -> CommandState:
    """Return next_state if the transition is legal; raise ValueError otherwise."""
    allowed = _TRANSITIONS.get(current, frozenset())
    if next_state not in allowed:
        raise ValueError(
            f"Illegal state transition: {current.value} → {next_state.value}. "
            f"Allowed: {[s.value for s in allowed]}"
        )
    return next_state


def is_terminal(state: CommandState) -> bool:
    return state in TERMINAL_STATES
