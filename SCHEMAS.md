# SCHEMAS.md — Dory Phase 1 Data Schemas

All database tables use SQLite WAL mode. All Pydantic models use `extra="forbid"`.
Column types follow SQLite affinity rules; Python types are noted where they differ.

---

## 1. Database tables

### 1.1 voice_profiles

Stores the owner's encrypted speaker embedding. No raw audio is ever stored.

| Column | SQLite type | Constraints | Notes |
|---|---|---|---|
| profile_id | INTEGER | PRIMARY KEY AUTOINCREMENT | |
| encrypted_embedding_blob | BLOB | NOT NULL | Fernet-encrypted numpy float32 array |
| model_version | TEXT | NOT NULL | e.g. "ecapa-tdnn-v1" |
| created_at | TEXT | NOT NULL | ISO-8601 UTC timestamp |

Constraints: at most one active profile per model_version (enforced in application logic).

---

### 1.2 commands

One row per voice command. command_id is the idempotency key supplied by the pipeline.

| Column | SQLite type | Constraints | Notes |
|---|---|---|---|
| command_id | TEXT | PRIMARY KEY | UUID or hash, unique |
| source_device | TEXT | NOT NULL | e.g. "local-mic" |
| transcript | TEXT | | NULL until Stage 3 completes |
| speaker_score | REAL | | NULL until Stage 2 completes |
| spoof_score | REAL | | NULL until Stage 2 completes |
| state | TEXT | NOT NULL | One of the 11 state machine values |
| created_at | TEXT | NOT NULL | ISO-8601 UTC timestamp |
| updated_at | TEXT | NOT NULL | Updated on every state transition |

---

### 1.3 approvals

One row per approval request. Single-use; bound to a hash of the plan arguments.

| Column | SQLite type | Constraints | Notes |
|---|---|---|---|
| approval_id | INTEGER | PRIMARY KEY AUTOINCREMENT | |
| command_id | TEXT | NOT NULL, REFERENCES commands(command_id) | |
| risk_tier | INTEGER | NOT NULL | 0, 1 or 2 |
| prompt_summary | TEXT | NOT NULL | Human-readable action description |
| args_hash | TEXT | NOT NULL | SHA-256 of canonical plan args JSON |
| decision | TEXT | | "approved" / "denied" / "expired" / NULL |
| decided_at | TEXT | | ISO-8601 UTC timestamp or NULL |

---

### 1.4 audit_log

Append-only. UPDATE and DELETE are blocked by database triggers.

| Column | SQLite type | Constraints | Notes |
|---|---|---|---|
| event_id | INTEGER | PRIMARY KEY AUTOINCREMENT | |
| command_id | TEXT | NOT NULL | May reference a command or be "system" |
| event_type | TEXT | NOT NULL | e.g. "tool_call", "rejection", "state_change" |
| tool_name | TEXT | | NULL for non-tool events |
| args_redacted_json | TEXT | | Pydantic model serialised, secrets redacted |
| speaker_score | REAL | | Recorded for every gate event |
| spoof_score | REAL | | Recorded for every gate event |
| exit_status | TEXT | | "ok" / "error" / "rejected" / NULL |
| latency_ms | INTEGER | | NULL if not applicable |
| timestamp | TEXT | NOT NULL | ISO-8601 UTC timestamp |

Trigger (pseudo-SQL):
```sql
CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;

CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
```

---

### 1.5 memory_vectors

Managed by sqlite-vec. One row per memory item.

| Column | SQLite type | Constraints | Notes |
|---|---|---|---|
| doc_id | INTEGER | PRIMARY KEY AUTOINCREMENT | |
| category | TEXT | NOT NULL | "alias" / "sop" / "history" |
| text | TEXT | NOT NULL | Original text (redacted for history) |
| embedding | BLOB | NOT NULL | float32 vector, dimension from model |
| metadata_json | TEXT | NOT NULL | JSON object with source, created_at, etc. |
| created_at | TEXT | NOT NULL | ISO-8601 UTC timestamp |

---

## 2. Pydantic models

All models: `model_config = ConfigDict(extra="forbid")`.

---

### 2.1 Command

Represents a voice command as it moves through the state machine.

```python
class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command_id: str                  # UUID4 string
    source_device: str               # e.g. "local-mic"
    transcript: str | None = None
    speaker_score: float | None = None
    spoof_score: float | None = None
    state: CommandState              # enum of 11 states
    created_at: datetime
    updated_at: datetime
```

---

### 2.2 Plan

The validated output of the planner. The planner may not set risk_tier.

```python
class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command_id: str
    steps: list[PlanStep]            # 1 to 6 items
    needs_clarification: bool = False
    clarification_question: str | None = None
    # risk_tier is NOT a field here; assigned by policy engine only
```

Constraint: `len(steps) >= 1` and `len(steps) <= 6`.
Constraint: if `needs_clarification` is True, `steps` may be empty and
`clarification_question` must be non-empty.

---

### 2.3 PlanStep

One tool invocation within a Plan.

```python
class PlanStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_number: int                 # 1-based, sequential
    tool_name: str                   # must exist in the tool registry
    args: dict[str, Any]             # validated against the tool's own Pydantic model
    description: str                 # human-readable summary for approval dialog
    postcondition: str | None = None # description of expected state after execution
```

Constraint: `tool_name` is validated against the live tool registry at plan-validation
time; unknown name → ValidationError.

---

### 2.4 ToolResult

The result returned by a tool server after execution.

```python
class ToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_number: int
    tool_name: str
    success: bool
    output: str                      # truncated to max_output_bytes from config
    error_message: str | None = None
    latency_ms: int
```

---

### 2.5 Approval

Represents one approval request and its outcome.

```python
class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_id: int | None = None   # set after DB insert
    command_id: str
    risk_tier: int                   # 0, 1 or 2
    prompt_summary: str
    args_hash: str                   # SHA-256 hex of canonical args JSON
    decision: Literal["approved", "denied", "expired"] | None = None
    decided_at: datetime | None = None
```

---

## 3. State machine values (CommandState enum)

```python
class CommandState(str, Enum):
    RECEIVED          = "RECEIVED"
    GATED             = "GATED"
    TRANSCRIBED       = "TRANSCRIBED"
    PLANNED           = "PLANNED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING         = "EXECUTING"
    VERIFYING         = "VERIFYING"
    DONE              = "DONE"
    REJECTED          = "REJECTED"
    FAILED            = "FAILED"
    CANCELLED         = "CANCELLED"
```

Terminal states: DONE, REJECTED, FAILED, CANCELLED.
