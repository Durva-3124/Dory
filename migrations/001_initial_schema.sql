-- migrations/001_initial_schema.sql
-- Idempotent: safe to run on an already-migrated database.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS voice_profiles (
    profile_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    encrypted_embedding_blob BLOB    NOT NULL,
    model_version            TEXT    NOT NULL,
    created_at               TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS commands (
    command_id    TEXT PRIMARY KEY,
    source_device TEXT NOT NULL,
    transcript    TEXT,
    speaker_score REAL,
    spoof_score   REAL,
    state         TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    approval_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    command_id     TEXT    NOT NULL REFERENCES commands(command_id),
    risk_tier      INTEGER NOT NULL,
    prompt_summary TEXT    NOT NULL,
    args_hash      TEXT    NOT NULL,
    decision       TEXT,
    decided_at     TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    event_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    command_id         TEXT    NOT NULL,
    event_type         TEXT    NOT NULL,
    tool_name          TEXT,
    args_redacted_json TEXT,
    speaker_score      REAL,
    spoof_score        REAL,
    exit_status        TEXT,
    latency_ms         INTEGER,
    timestamp          TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS memory_vectors (
    doc_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    category      TEXT    NOT NULL,
    text          TEXT    NOT NULL,
    embedding     BLOB    NOT NULL,
    metadata_json TEXT    NOT NULL,
    created_at    TEXT    NOT NULL
);

-- Append-only triggers for audit_log
CREATE TRIGGER IF NOT EXISTS audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;
