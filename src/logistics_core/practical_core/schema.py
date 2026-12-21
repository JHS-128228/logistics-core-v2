"""Minimal SQLite schema for CP1 + CP2 (rebuild/practical-core, Option C).

Scope strictly follows docs/PROJECT_STATUS.md §3 & §7 (CP1 + CP2):
- Standard SQLite tables, constraints, and indexes.
- No custom ledger/replay engines or multi-authority wrappers.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

SCHEMA_VERSION = 3

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    schema_version INTEGER NOT NULL,
    db_role TEXT NOT NULL CHECK (db_role = 'logistics_operations'),
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS channels (
    channel_id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_prefix TEXT NOT NULL UNIQUE
        CHECK (length(channel_prefix) = 2 AND channel_prefix GLOB '[A-Z][A-Z]'),
    display_name TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    account_id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL REFERENCES channels(channel_id),
    account_no INTEGER NOT NULL CHECK (account_no > 0),
    account_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    external_seller_id TEXT,
    auth_ref TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (channel_id, account_no)
);

CREATE TRIGGER IF NOT EXISTS trg_accounts_immutable_code
BEFORE UPDATE OF account_code, channel_id, account_no ON accounts
BEGIN
    SELECT RAISE(ABORT, 'ACCOUNT_CODE_IMMUTABLE');
END;

CREATE TRIGGER IF NOT EXISTS trg_accounts_no_delete
BEFORE DELETE ON accounts
BEGIN
    SELECT RAISE(ABORT, 'ACCOUNT_DELETE_FORBIDDEN');
END;

CREATE TABLE IF NOT EXISTS business_days (
    business_day_id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_date TEXT NOT NULL UNIQUE
        CHECK (length(work_date) = 10 AND work_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    business_day_id INTEGER NOT NULL REFERENCES business_days(business_day_id),
    session_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'CLOSED')),
    first_normal_sync_at_utc TEXT,
    first_normal_sync_work_id INTEGER,
    closed_at_utc TEXT,
    close_reason TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (account_id, business_day_id)
);

CREATE TABLE IF NOT EXISTS batch_runs (
    batch_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_code TEXT NOT NULL UNIQUE,
    work_date TEXT NOT NULL,
    batch_kind TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS work_sequences (
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    business_day_id INTEGER NOT NULL REFERENCES business_days(business_day_id),
    work_kind TEXT NOT NULL CHECK (work_kind IN ('Q', 'P', 'F')),
    last_no INTEGER NOT NULL DEFAULT 0 CHECK (last_no >= 0),
    PRIMARY KEY (account_id, business_day_id, work_kind)
);

CREATE TABLE IF NOT EXISTS run_sequences (
    session_id INTEGER PRIMARY KEY REFERENCES sessions(session_id),
    last_run_no INTEGER NOT NULL DEFAULT 0 CHECK (last_run_no >= 0)
);

CREATE TABLE IF NOT EXISTS work_executions (
    work_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    business_day_id INTEGER NOT NULL REFERENCES business_days(business_day_id),
    session_id INTEGER REFERENCES sessions(session_id),
    batch_run_id INTEGER REFERENCES batch_runs(batch_run_id),
    work_kind TEXT NOT NULL CHECK (work_kind IN ('Q', 'P', 'F')),
    work_no INTEGER NOT NULL CHECK (work_no > 0),
    work_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'RUNNING'
        CHECK (status IN ('RUNNING', 'SUCCESS', 'PARTIAL', 'FAILED', 'BLOCKED')),
    error_summary TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (account_id, business_day_id, work_kind, work_no)
);

CREATE TABLE IF NOT EXISTS close_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(session_id),
    run_no INTEGER NOT NULL CHECK (run_no > 0),
    work_id INTEGER NOT NULL UNIQUE REFERENCES work_executions(work_id),
    work_kind TEXT NOT NULL CHECK (work_kind IN ('P', 'F')),
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'COMPLETED', 'FAILED', 'HOLD')),
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (session_id, run_no)
);

CREATE TABLE IF NOT EXISTS execution_attempts (
    attempt_exec_id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_id INTEGER NOT NULL REFERENCES work_executions(work_id),
    execution_no INTEGER NOT NULL CHECK (execution_no > 0),
    execution_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'RUNNING'
        CHECK (status IN ('RUNNING', 'SUCCESS', 'PARTIAL', 'FAILED', 'BLOCKED')),
    error_summary TEXT,
    started_at_utc TEXT NOT NULL,
    finished_at_utc TEXT,
    UNIQUE (work_id, execution_no)
);

CREATE TABLE IF NOT EXISTS http_requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_exec_id INTEGER NOT NULL REFERENCES execution_attempts(attempt_exec_id),
    request_no INTEGER NOT NULL CHECK (request_no > 0),
    request_code TEXT NOT NULL UNIQUE,
    operation_name TEXT NOT NULL,
    request_scope_json TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'SUCCESS', 'FAILED', 'UNKNOWN')),
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (attempt_exec_id, request_no)
);

CREATE TABLE IF NOT EXISTS http_attempts (
    http_attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL REFERENCES http_requests(request_id),
    attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
    attempt_code TEXT NOT NULL UNIQUE,
    http_status INTEGER,
    outcome TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (outcome IN ('PENDING', 'SUCCESS', 'RETRYABLE_ERROR', 'FATAL_ERROR', 'UNKNOWN')),
    error_code TEXT,
    started_at_utc TEXT NOT NULL,
    finished_at_utc TEXT,
    UNIQUE (request_id, attempt_no)
);

CREATE TABLE IF NOT EXISTS auth_events (
    auth_event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    attempt_exec_id INTEGER REFERENCES execution_attempts(attempt_exec_id),
    event_type TEXT NOT NULL CHECK (event_type IN ('TOKEN_REFRESH', 'AUTH_CHECK')),
    outcome TEXT NOT NULL CHECK (outcome IN ('SUCCESS', 'FAILED')),
    http_status INTEGER,
    note TEXT,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_pk INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    external_order_id TEXT NOT NULL CHECK (length(trim(external_order_id)) > 0),
    latest_doc_json TEXT NOT NULL,
    doc_sha256 TEXT NOT NULL,
    doc_version INTEGER NOT NULL DEFAULT 1 CHECK (doc_version >= 1),
    source_observed_at_utc TEXT,
    last_received_at_utc TEXT NOT NULL,
    last_source_op TEXT NOT NULL,
    last_work_id INTEGER REFERENCES work_executions(work_id),
    order_status TEXT,
    buyer_group_json TEXT,
    buyer_group_observed_at_utc TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (account_id, external_order_id)
);

CREATE TABLE IF NOT EXISTS order_change_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_pk INTEGER NOT NULL REFERENCES orders(order_pk),
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    work_id INTEGER REFERENCES work_executions(work_id),
    event_type TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    event_sha256 TEXT NOT NULL,
    observed_at_utc TEXT,
    recorded_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_business_results (
    result_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    work_id INTEGER REFERENCES work_executions(work_id),
    attempt_exec_id INTEGER REFERENCES execution_attempts(attempt_exec_id),
    operation_name TEXT NOT NULL,
    result_kind TEXT NOT NULL CHECK (result_kind IN ('ENVELOPE', 'BATCH_RESULT', 'ERROR', 'DISCOVERY')),
    scope_json TEXT,
    payload_json TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    recorded_at_utc TEXT NOT NULL,
    UNIQUE (account_id, work_id, operation_name, result_kind, payload_sha256)
);

CREATE TABLE IF NOT EXISTS pending_discoveries (
    discovery_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    work_id INTEGER REFERENCES work_executions(work_id),
    stream_name TEXT NOT NULL,
    external_key_type TEXT NOT NULL,
    external_key TEXT NOT NULL,
    source_op TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPLIED', 'FAILED')),
    last_error TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (account_id, stream_name, external_key_type, external_key)
);

CREATE TABLE IF NOT EXISTS query_checkpoints (
    checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    stream_name TEXT NOT NULL,
    required_scope_json TEXT,
    checkpoint_cursor TEXT,
    checkpoint_at_utc TEXT,
    last_work_id INTEGER REFERENCES work_executions(work_id),
    status TEXT NOT NULL CHECK (status IN ('OK', 'PARTIAL', 'FAILED')),
    updated_at_utc TEXT NOT NULL,
    UNIQUE (account_id, stream_name)
);

-- CP2 tables: Run freeze, frozen boxes, external action intents, Hanjin exports
CREATE TABLE IF NOT EXISTS run_deliveries (
    run_delivery_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES close_runs(run_id),
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    external_order_id TEXT NOT NULL,
    delivery_key TEXT NOT NULL,
    original_status TEXT NOT NULL DEFAULT 'FROZEN',
    current_status TEXT NOT NULL DEFAULT 'FROZEN'
        CHECK (current_status IN ('FROZEN', 'CONFIRMED', 'CONFIRM_FAILED', 'CONFIRM_UNKNOWN', 'REVISED_CANCELLED', 'HOLD', 'INVOICE_REGISTERED', 'INVOICE_FAILED', 'INVOICE_UNKNOWN', 'EXTERNAL_MANUAL_DISPATCH')),
    box_count INTEGER NOT NULL CHECK (box_count >= 0),
    plan_snapshot_json TEXT NOT NULL,
    revision_no INTEGER NOT NULL DEFAULT 1 CHECK (revision_no >= 1),
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE (run_id, delivery_key)
);

CREATE TABLE IF NOT EXISTS frozen_boxes (
    frozen_box_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_delivery_id INTEGER NOT NULL REFERENCES run_deliveries(run_delivery_id),
    run_id INTEGER NOT NULL REFERENCES close_runs(run_id),
    box_seq INTEGER NOT NULL CHECK (box_seq > 0),
    item_id INTEGER NOT NULL,
    pack_qty INTEGER NOT NULL CHECK (pack_qty > 0),
    invoice_name TEXT NOT NULL,
    checklist_name TEXT NOT NULL,
    freight_band TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    UNIQUE (run_delivery_id, box_seq)
);

CREATE TABLE IF NOT EXISTS external_actions (
    action_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    work_id INTEGER REFERENCES work_executions(work_id),
    run_id INTEGER REFERENCES close_runs(run_id),
    delivery_key TEXT NOT NULL,
    action_type TEXT NOT NULL CHECK (action_type IN ('ORDER_CONFIRM', 'INVOICE_REGISTER')),
    logical_key TEXT NOT NULL UNIQUE,
    intent_payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'INTENT_SAVED'
        CHECK (status IN ('INTENT_SAVED', 'SENT_CONFIRMED', 'FAILED', 'UNKNOWN_PENDING_RECONCILE', 'EXTERNAL_MANUAL_DISPATCH')),
    response_summary TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hanjin_exports (
    export_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES close_runs(run_id),
    revision_no INTEGER NOT NULL CHECK (revision_no >= 1),
    file_path TEXT NOT NULL,
    row_count INTEGER NOT NULL CHECK (row_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('STAGED', 'PUBLISHED', 'FAILED')),
    error_summary TEXT,
    created_at_utc TEXT NOT NULL
);


-- CP3 tables: Hanjin invoice imports, per-box invoices, immutable shipment history & post-dispatch events
CREATE TABLE IF NOT EXISTS invoice_imports (
    import_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES close_runs(run_id),
    revision_no INTEGER NOT NULL CHECK (revision_no >= 1),
    source_path TEXT,
    matched_box_count INTEGER NOT NULL CHECK (matched_box_count >= 0),
    rejected_row_count INTEGER NOT NULL CHECK (rejected_row_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('IMPORTED', 'PARTIAL', 'REJECTED')),
    summary_json TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS box_invoices (
    box_invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
    frozen_box_id INTEGER NOT NULL UNIQUE REFERENCES frozen_boxes(frozen_box_id),
    run_id INTEGER NOT NULL REFERENCES close_runs(run_id),
    run_delivery_id INTEGER NOT NULL REFERENCES run_deliveries(run_delivery_id),
    import_id INTEGER NOT NULL REFERENCES invoice_imports(import_id),
    tracking_no TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shipment_history (
    shipment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    run_id INTEGER NOT NULL REFERENCES close_runs(run_id),
    run_delivery_id INTEGER NOT NULL UNIQUE REFERENCES run_deliveries(run_delivery_id),
    external_order_id TEXT NOT NULL,
    delivery_key TEXT NOT NULL,
    representative_tracking_no TEXT NOT NULL,
    box_count INTEGER NOT NULL CHECK (box_count > 0),
    dispatch_source TEXT NOT NULL CHECK (dispatch_source IN ('BATCH_REGISTERED', 'EXTERNAL_MANUAL')),
    registered_at_utc TEXT NOT NULL,
    actual_handover_at_utc TEXT,
    carrier_status TEXT,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shipment_item_lines (
    line_id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipment_history(shipment_id),
    item_id INTEGER NOT NULL,
    invoice_name TEXT NOT NULL,
    checklist_name TEXT NOT NULL,
    shipped_qty INTEGER NOT NULL CHECK (shipped_qty > 0),
    box_count_for_item INTEGER NOT NULL CHECK (box_count_for_item > 0)
);

CREATE TABLE IF NOT EXISTS post_dispatch_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipment_history(shipment_id),
    account_id INTEGER NOT NULL REFERENCES accounts(account_id),
    external_order_id TEXT NOT NULL,
    delivery_key TEXT NOT NULL,
    event_type TEXT NOT NULL,
    detail_json TEXT NOT NULL,
    observed_at_utc TEXT,
    recorded_at_utc TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_box_invoices_active_tracking
    ON box_invoices(tracking_no) WHERE is_active = 1;
CREATE INDEX IF NOT EXISTS idx_shipment_history_account_run
    ON shipment_history(account_id, run_id);
CREATE INDEX IF NOT EXISTS idx_post_dispatch_shipment
    ON post_dispatch_events(shipment_id);

CREATE INDEX IF NOT EXISTS idx_sessions_account_status
    ON sessions(account_id, status);
CREATE INDEX IF NOT EXISTS idx_work_exec_session
    ON work_executions(session_id, work_kind, work_no);
CREATE INDEX IF NOT EXISTS idx_work_exec_batch
    ON work_executions(batch_run_id);
CREATE INDEX IF NOT EXISTS idx_orders_account_status
    ON orders(account_id, order_status);
CREATE INDEX IF NOT EXISTS idx_order_events_order
    ON order_change_events(order_pk, event_id);
CREATE INDEX IF NOT EXISTS idx_pending_discoveries_open
    ON pending_discoveries(account_id, stream_name, status);
CREATE INDEX IF NOT EXISTS idx_run_deliveries_active
    ON run_deliveries(account_id, delivery_key, current_status);
CREATE INDEX IF NOT EXISTS idx_external_actions_run
    ON external_actions(run_id, action_type, status);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def initialize_schema(conn: sqlite3.Connection) -> None:
    """Apply CP1+CP2 schema idempotently on an open SQLite connection."""
    conn.executescript(SCHEMA_SQL)
    now = utc_now_iso()
    conn.execute(
        """
        INSERT OR IGNORE INTO schema_meta (id, schema_version, db_role, created_at_utc)
        VALUES (1, ?, 'logistics_operations', ?)
        """,
        (SCHEMA_VERSION, now),
    )
    conn.execute(
        "UPDATE schema_meta SET schema_version = ? WHERE id = 1 AND schema_version < ?",
        (SCHEMA_VERSION, SCHEMA_VERSION),
    )
    conn.commit()
