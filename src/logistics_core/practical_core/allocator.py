"""Transactional persistent allocator for channels, accounts, sessions, works, runs, and HTTP attempts.

Directly reuses logistics_core.identifiers for canonical code formatting and validation.
Follows docs/PROJECT_STATUS.md §2.1 & §4.3 (S01~S13).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
import sqlite3
from typing import Any, Optional

from logistics_core.identifiers import (
    IdentifierKind,
    WorkKind,
    make_account_code,
    make_attempt_code,
    make_execution_code,
    make_request_code,
    make_session_code,
    make_work_code,
    parse_identifier,
)

from .db import OperationsDB
from .schema import utc_now_iso


@dataclass(frozen=True)
class AccountRecord:
    account_id: int
    channel_prefix: str
    account_no: int
    account_code: str
    display_name: str
    is_active: bool


@dataclass(frozen=True)
class SessionRecord:
    session_id: int
    account_id: int
    work_date: date
    session_code: str
    status: str


@dataclass(frozen=True)
class WorkAllocation:
    work_id: int
    attempt_exec_id: int
    work_code: str
    execution_code: str
    work_kind: WorkKind
    work_no: int
    execution_no: int


@dataclass(frozen=True)
class CloseRunRecord:
    run_id: int
    session_id: int
    run_no: int
    work_id: int
    work_kind: WorkKind
    status: str


def _validate_work_date(work_date: date) -> str:
    if type(work_date) is not date:
        raise ValueError("INVALID_WORK_DATE")
    return work_date.isoformat()


class IdentifierAllocator:
    """DB-backed transactional allocator for CP1-a identifiers and execution hierarchy."""

    def __init__(self, db: OperationsDB) -> None:
        self.db = db

    def register_channel(self, prefix: str, display_name: str) -> int:
        # Validate 2-letter ASCII uppercase prefix via identifiers contract
        make_account_code(prefix, 1)
        if not display_name or not display_name.strip():
            raise ValueError("INVALID_DISPLAY_NAME")

        def _op(conn: sqlite3.Connection) -> int:
            now = utc_now_iso()
            conn.execute(
                """
                INSERT OR IGNORE INTO channels (channel_prefix, display_name, created_at_utc)
                VALUES (?, ?, ?)
                """,
                (prefix, display_name.strip(), now),
            )
            row = conn.execute(
                "SELECT channel_id FROM channels WHERE channel_prefix = ?",
                (prefix,),
            ).fetchone()
            return int(row["channel_id"])

        return self.db.execute_write_with_retry(_op).value

    def register_account(
        self,
        channel_prefix: str,
        display_name: str,
        *,
        account_no: Optional[int] = None,
        external_seller_id: Optional[str] = None,
        auth_ref: Optional[str] = None,
    ) -> AccountRecord:
        make_account_code(channel_prefix, 1)
        if not display_name or not display_name.strip():
            raise ValueError("INVALID_DISPLAY_NAME")
        if account_no is not None and (type(account_no) is not int or account_no <= 0):
            raise ValueError("INVALID_SEQUENCE_NUMBER")

        def _op(conn: sqlite3.Connection) -> AccountRecord:
            ch = conn.execute(
                "SELECT channel_id FROM channels WHERE channel_prefix = ?",
                (channel_prefix,),
            ).fetchone()
            if ch is None:
                raise ValueError(f"UNKNOWN_CHANNEL_PREFIX:{channel_prefix}")
            channel_id = int(ch["channel_id"])

            if account_no is None:
                row = conn.execute(
                    "SELECT COALESCE(MAX(account_no), 0) AS max_no FROM accounts WHERE channel_id = ?",
                    (channel_id,),
                ).fetchone()
                next_no = int(row["max_no"]) + 1
            else:
                next_no = account_no

            code = make_account_code(channel_prefix, next_no)
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO accounts (
                    channel_id, account_no, account_code, display_name,
                    external_seller_id, auth_ref, is_active, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    channel_id,
                    next_no,
                    code,
                    display_name.strip(),
                    external_seller_id,
                    auth_ref,
                    now,
                    now,
                ),
            )
            return AccountRecord(
                account_id=int(cur.lastrowid),
                channel_prefix=channel_prefix,
                account_no=next_no,
                account_code=code,
                display_name=display_name.strip(),
                is_active=True,
            )

        return self.db.execute_write_with_retry(_op).value

    def update_account_display_name(self, account_code: str, new_display_name: str) -> AccountRecord:
        if parse_identifier(account_code).kind is not IdentifierKind.ACCOUNT:
            raise ValueError("INVALID_ACCOUNT_CODE")
        if not new_display_name or not new_display_name.strip():
            raise ValueError("INVALID_DISPLAY_NAME")

        def _op(conn: sqlite3.Connection) -> AccountRecord:
            now = utc_now_iso()
            cur = conn.execute(
                """
                UPDATE accounts SET display_name = ?, updated_at_utc = ?
                WHERE account_code = ?
                """,
                (new_display_name.strip(), now, account_code),
            )
            if cur.rowcount == 0:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            row = conn.execute(
                """
                SELECT a.account_id, c.channel_prefix, a.account_no, a.account_code,
                       a.display_name, a.is_active
                FROM accounts a JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_code = ?
                """,
                (account_code,),
            ).fetchone()
            return AccountRecord(
                account_id=int(row["account_id"]),
                channel_prefix=row["channel_prefix"],
                account_no=int(row["account_no"]),
                account_code=row["account_code"],
                display_name=row["display_name"],
                is_active=bool(row["is_active"]),
            )

        return self.db.execute_write_with_retry(_op).value

    def deactivate_account(self, account_code: str) -> AccountRecord:
        if parse_identifier(account_code).kind is not IdentifierKind.ACCOUNT:
            raise ValueError("INVALID_ACCOUNT_CODE")

        def _op(conn: sqlite3.Connection) -> AccountRecord:
            now = utc_now_iso()
            cur = conn.execute(
                """
                UPDATE accounts SET is_active = 0, updated_at_utc = ?
                WHERE account_code = ?
                """,
                (now, account_code),
            )
            if cur.rowcount == 0:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            row = conn.execute(
                """
                SELECT a.account_id, c.channel_prefix, a.account_no, a.account_code,
                       a.display_name, a.is_active
                FROM accounts a JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_code = ?
                """,
                (account_code,),
            ).fetchone()
            return AccountRecord(
                account_id=int(row["account_id"]),
                channel_prefix=row["channel_prefix"],
                account_no=int(row["account_no"]),
                account_code=row["account_code"],
                display_name=row["display_name"],
                is_active=bool(row["is_active"]),
            )

        return self.db.execute_write_with_retry(_op).value

    def _get_or_create_business_day(self, conn: sqlite3.Connection, work_date: date) -> int:
        day_str = _validate_work_date(work_date)
        now = utc_now_iso()
        conn.execute(
            "INSERT OR IGNORE INTO business_days (work_date, created_at_utc) VALUES (?, ?)",
            (day_str, now),
        )
        row = conn.execute(
            "SELECT business_day_id FROM business_days WHERE work_date = ?",
            (day_str,),
        ).fetchone()
        return int(row["business_day_id"])

    def _get_account(self, conn: sqlite3.Connection, account_code: str, *, require_active: bool = False) -> sqlite3.Row:
        if parse_identifier(account_code).kind is not IdentifierKind.ACCOUNT:
            raise ValueError("INVALID_ACCOUNT_CODE")
        row = conn.execute(
            "SELECT * FROM accounts WHERE account_code = ?",
            (account_code,),
        ).fetchone()
        if row is None:
            raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
        if require_active and not row["is_active"]:
            raise ValueError(f"INACTIVE_ACCOUNT:{account_code}")
        return row

    def open_or_get_session(self, account_code: str, work_date: date) -> SessionRecord:
        """Open a new OPEN session for (account, work_date) or return existing one.

        Enforces one session per (account, work_date). Does NOT auto-reopen CLOSED sessions.
        Allows prior OPEN sessions and today's OPEN session to coexist (S02).
        """
        session_code = make_session_code(account_code, work_date)

        def _op(conn: sqlite3.Connection) -> SessionRecord:
            acc = self._get_account(conn, account_code, require_active=True)
            day_id = self._get_or_create_business_day(conn, work_date)
            existing = conn.execute(
                """
                SELECT session_id, account_id, session_code, status
                FROM sessions
                WHERE account_id = ? AND business_day_id = ?
                """,
                (acc["account_id"], day_id),
            ).fetchone()
            if existing is not None:
                return SessionRecord(
                    session_id=int(existing["session_id"]),
                    account_id=int(existing["account_id"]),
                    work_date=work_date,
                    session_code=existing["session_code"],
                    status=existing["status"],
                )
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO sessions (
                    account_id, business_day_id, session_code, status,
                    created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, 'OPEN', ?, ?)
                """,
                (acc["account_id"], day_id, session_code, now, now),
            )
            return SessionRecord(
                session_id=int(cur.lastrowid),
                account_id=int(acc["account_id"]),
                work_date=work_date,
                session_code=session_code,
                status="OPEN",
            )

        return self.db.execute_write_with_retry(_op).value

    def create_batch_run(self, batch_code: str, work_date: date, batch_kind: str) -> int:
        day_str = _validate_work_date(work_date)
        if not batch_code or not batch_code.strip():
            raise ValueError("INVALID_BATCH_CODE")

        def _op(conn: sqlite3.Connection) -> int:
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO batch_runs (batch_code, work_date, batch_kind, created_at_utc)
                VALUES (?, ?, ?, ?)
                """,
                (batch_code.strip(), day_str, batch_kind, now),
            )
            return int(cur.lastrowid)

        return self.db.execute_write_with_retry(_op).value

    def allocate_work(
        self,
        account_code: str,
        work_date: date,
        kind: WorkKind,
        *,
        session_id: Optional[int] = None,
        batch_run_id: Optional[int] = None,
    ) -> WorkAllocation:
        """Allocate next monotonic Q/P/F work code and its initial E01 attempt."""
        if not isinstance(kind, WorkKind):
            raise ValueError("INVALID_WORK_KIND")
        session_code = make_session_code(account_code, work_date)

        def _op(conn: sqlite3.Connection) -> WorkAllocation:
            acc = self._get_account(conn, account_code, require_active=True)
            day_id = self._get_or_create_business_day(conn, work_date)
            resolved_session_id = session_id
            if resolved_session_id is None:
                srow = conn.execute(
                    "SELECT session_id FROM sessions WHERE account_id = ? AND business_day_id = ?",
                    (acc["account_id"], day_id),
                ).fetchone()
                if srow is not None:
                    resolved_session_id = int(srow["session_id"])

            conn.execute(
                """
                INSERT OR IGNORE INTO work_sequences (account_id, business_day_id, work_kind, last_no)
                VALUES (?, ?, ?, 0)
                """,
                (acc["account_id"], day_id, kind.value),
            )
            conn.execute(
                """
                UPDATE work_sequences
                SET last_no = last_no + 1
                WHERE account_id = ? AND business_day_id = ? AND work_kind = ?
                """,
                (acc["account_id"], day_id, kind.value),
            )
            seq_row = conn.execute(
                """
                SELECT last_no FROM work_sequences
                WHERE account_id = ? AND business_day_id = ? AND work_kind = ?
                """,
                (acc["account_id"], day_id, kind.value),
            ).fetchone()
            work_no = int(seq_row["last_no"])
            work_code = make_work_code(session_code, kind, work_no)
            exec_code = make_execution_code(work_code, 1)
            now = utc_now_iso()

            cur_w = conn.execute(
                """
                INSERT INTO work_executions (
                    account_id, business_day_id, session_id, batch_run_id,
                    work_kind, work_no, work_code, status, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'RUNNING', ?, ?)
                """,
                (
                    acc["account_id"],
                    day_id,
                    resolved_session_id,
                    batch_run_id,
                    kind.value,
                    work_no,
                    work_code,
                    now,
                    now,
                ),
            )
            work_id = int(cur_w.lastrowid)
            cur_e = conn.execute(
                """
                INSERT INTO execution_attempts (
                    work_id, execution_no, execution_code, status, started_at_utc
                ) VALUES (?, 1, ?, 'RUNNING', ?)
                """,
                (work_id, exec_code, now),
            )
            return WorkAllocation(
                work_id=work_id,
                attempt_exec_id=int(cur_e.lastrowid),
                work_code=work_code,
                execution_code=exec_code,
                work_kind=kind,
                work_no=work_no,
                execution_no=1,
            )

        return self.db.execute_write_with_retry(_op).value

    def allocate_retry_execution(self, work_code: str) -> WorkAllocation:
        """Resume an existing logical work (preserving original work_date & work_code) with next E number."""
        parts = parse_identifier(work_code)
        if parts.kind is not IdentifierKind.WORK:
            raise ValueError("INVALID_WORK_CODE")

        def _op(conn: sqlite3.Connection) -> WorkAllocation:
            wrow = conn.execute(
                "SELECT work_id, work_kind, work_no FROM work_executions WHERE work_code = ?",
                (work_code,),
            ).fetchone()
            if wrow is None:
                raise ValueError(f"UNKNOWN_WORK_CODE:{work_code}")
            work_id = int(wrow["work_id"])
            erow = conn.execute(
                "SELECT COALESCE(MAX(execution_no), 0) AS max_no FROM execution_attempts WHERE work_id = ?",
                (work_id,),
            ).fetchone()
            next_e = int(erow["max_no"]) + 1
            exec_code = make_execution_code(work_code, next_e)
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO execution_attempts (
                    work_id, execution_no, execution_code, status, started_at_utc
                ) VALUES (?, ?, ?, 'RUNNING', ?)
                """,
                (work_id, next_e, exec_code, now),
            )
            conn.execute(
                "UPDATE work_executions SET status = 'RUNNING', updated_at_utc = ? WHERE work_id = ?",
                (now, work_id),
            )
            return WorkAllocation(
                work_id=work_id,
                attempt_exec_id=int(cur.lastrowid),
                work_code=work_code,
                execution_code=exec_code,
                work_kind=WorkKind(wrow["work_kind"]),
                work_no=int(wrow["work_no"]),
                execution_no=next_e,
            )

        return self.db.execute_write_with_retry(_op).value

    def finish_execution(
        self,
        execution_code: str,
        status: str,
        *,
        error_summary: Optional[str] = None,
    ) -> None:
        if parse_identifier(execution_code).kind is not IdentifierKind.EXECUTION:
            raise ValueError("INVALID_EXECUTION_CODE")

        def _op(conn: sqlite3.Connection) -> None:
            now = utc_now_iso()
            row = conn.execute(
                "SELECT attempt_exec_id, work_id FROM execution_attempts WHERE execution_code = ?",
                (execution_code,),
            ).fetchone()
            if row is None:
                raise ValueError(f"UNKNOWN_EXECUTION_CODE:{execution_code}")
            conn.execute(
                """
                UPDATE execution_attempts
                SET status = ?, error_summary = ?, finished_at_utc = ?
                WHERE attempt_exec_id = ?
                """,
                (status, error_summary, now, row["attempt_exec_id"]),
            )
            conn.execute(
                """
                UPDATE work_executions
                SET status = ?, error_summary = ?, updated_at_utc = ?
                WHERE work_id = ?
                """,
                (status, error_summary, now, row["work_id"]),
            )

        self.db.execute_write_with_retry(_op)

    def allocate_request(
        self,
        execution_code: str,
        operation_name: str,
        *,
        request_scope: Optional[dict[str, Any]] = None,
    ) -> tuple[int, str]:
        """Allocate next REQxxx under an execution attempt."""
        if parse_identifier(execution_code).kind is not IdentifierKind.EXECUTION:
            raise ValueError("INVALID_EXECUTION_CODE")

        def _op(conn: sqlite3.Connection) -> tuple[int, str]:
            erow = conn.execute(
                "SELECT attempt_exec_id FROM execution_attempts WHERE execution_code = ?",
                (execution_code,),
            ).fetchone()
            if erow is None:
                raise ValueError(f"UNKNOWN_EXECUTION_CODE:{execution_code}")
            attempt_exec_id = int(erow["attempt_exec_id"])
            rrow = conn.execute(
                "SELECT COALESCE(MAX(request_no), 0) AS max_no FROM http_requests WHERE attempt_exec_id = ?",
                (attempt_exec_id,),
            ).fetchone()
            next_req = int(rrow["max_no"]) + 1
            req_code = make_request_code(execution_code, next_req)
            now = utc_now_iso()
            scope_json = (
                json.dumps(request_scope, ensure_ascii=False, sort_keys=True)
                if request_scope is not None
                else None
            )
            cur = conn.execute(
                """
                INSERT INTO http_requests (
                    attempt_exec_id, request_no, request_code, operation_name,
                    request_scope_json, status, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, 'PENDING', ?, ?)
                """,
                (attempt_exec_id, next_req, req_code, operation_name, scope_json, now, now),
            )
            return int(cur.lastrowid), req_code

        return self.db.execute_write_with_retry(_op).value

    def allocate_http_attempt(self, request_code: str) -> tuple[int, str]:
        """Allocate next Axx under an HTTP request."""
        if parse_identifier(request_code).kind is not IdentifierKind.REQUEST:
            raise ValueError("INVALID_REQUEST_CODE")

        def _op(conn: sqlite3.Connection) -> tuple[int, str]:
            rrow = conn.execute(
                "SELECT request_id FROM http_requests WHERE request_code = ?",
                (request_code,),
            ).fetchone()
            if rrow is None:
                raise ValueError(f"UNKNOWN_REQUEST_CODE:{request_code}")
            request_id = int(rrow["request_id"])
            arow = conn.execute(
                "SELECT COALESCE(MAX(attempt_no), 0) AS max_no FROM http_attempts WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            next_att = int(arow["max_no"]) + 1
            att_code = make_attempt_code(request_code, next_att)
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO http_attempts (
                    request_id, attempt_no, attempt_code, outcome, started_at_utc
                ) VALUES (?, ?, ?, 'PENDING', ?)
                """,
                (request_id, next_att, att_code, now),
            )
            return int(cur.lastrowid), att_code

        return self.db.execute_write_with_retry(_op).value

    def record_auth_event(
        self,
        account_code: str,
        event_type: str,
        outcome: str,
        *,
        execution_code: Optional[str] = None,
        http_status: Optional[int] = None,
        note: Optional[str] = None,
    ) -> int:
        """Record auth refresh/check separately from REQ/A01 so HTTP attempt numbers never collide.

        Secrets/tokens must never be stored in note.
        """
        if note and any(k in note.lower() for k in ("bearer ", "secret", "password", "access_token")):
            raise ValueError("SECRET_STORAGE_FORBIDDEN")

        def _op(conn: sqlite3.Connection) -> int:
            acc = self._get_account(conn, account_code, require_active=False)
            attempt_exec_id = None
            if execution_code is not None:
                erow = conn.execute(
                    "SELECT attempt_exec_id FROM execution_attempts WHERE execution_code = ?",
                    (execution_code,),
                ).fetchone()
                if erow is None:
                    raise ValueError(f"UNKNOWN_EXECUTION_CODE:{execution_code}")
                attempt_exec_id = int(erow["attempt_exec_id"])
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO auth_events (
                    account_id, attempt_exec_id, event_type, outcome, http_status, note, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (acc["account_id"], attempt_exec_id, event_type, outcome, http_status, note, now),
            )
            return int(cur.lastrowid)

        return self.db.execute_write_with_retry(_op).value

    def allocate_close_run(
        self,
        session_code: str,
        work_code: str,
        target_count: int,
    ) -> Optional[CloseRunRecord]:
        """Link a P/F work execution to an independent Session Run number.

        Per §2.1 & S08:
        - target_count == 0 does NOT create an empty Run or increment run_no (returns None).
        - target_count > 0 allocates the next monotonic run_no for that session,
          independent of P/F display numbers (e.g. P01->Run1, P02->Run2, F01->Run3).
        """
        if type(target_count) is not int or target_count < 0:
            raise ValueError("INVALID_TARGET_COUNT")
        if parse_identifier(session_code).kind is not IdentifierKind.SESSION:
            raise ValueError("INVALID_SESSION_CODE")
        wparts = parse_identifier(work_code)
        if wparts.kind is not IdentifierKind.WORK or wparts.work_kind not in (WorkKind.P, WorkKind.F):
            raise ValueError("CLOSE_RUN_REQUIRES_P_OR_F_WORK")
        if target_count == 0:
            return None

        def _op(conn: sqlite3.Connection) -> CloseRunRecord:
            srow = conn.execute(
                "SELECT session_id FROM sessions WHERE session_code = ?",
                (session_code,),
            ).fetchone()
            if srow is None:
                raise ValueError(f"UNKNOWN_SESSION_CODE:{session_code}")
            wrow = conn.execute(
                "SELECT work_id, session_id, work_kind FROM work_executions WHERE work_code = ?",
                (work_code,),
            ).fetchone()
            if wrow is None:
                raise ValueError(f"UNKNOWN_WORK_CODE:{work_code}")
            session_id = int(srow["session_id"])
            if wrow["session_id"] is not None and int(wrow["session_id"]) != session_id:
                raise ValueError("WORK_SESSION_MISMATCH")

            conn.execute(
                "INSERT OR IGNORE INTO run_sequences (session_id, last_run_no) VALUES (?, 0)",
                (session_id,),
            )
            conn.execute(
                "UPDATE run_sequences SET last_run_no = last_run_no + 1 WHERE session_id = ?",
                (session_id,),
            )
            rno = int(
                conn.execute(
                    "SELECT last_run_no FROM run_sequences WHERE session_id = ?",
                    (session_id,),
                ).fetchone()["last_run_no"]
            )
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO close_runs (
                    session_id, run_no, work_id, work_kind, status, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, 'OPEN', ?, ?)
                """,
                (session_id, rno, int(wrow["work_id"]), wrow["work_kind"], now, now),
            )
            return CloseRunRecord(
                run_id=int(cur.lastrowid),
                session_id=session_id,
                run_no=rno,
                work_id=int(wrow["work_id"]),
                work_kind=WorkKind(wrow["work_kind"]),
                status="OPEN",
            )

        return self.db.execute_write_with_retry(_op).value

    def list_batch_work_codes(self, batch_run_id: int) -> list[str]:
        with self.db.read_connection() as conn:
            rows = conn.execute(
                "SELECT work_code FROM work_executions WHERE batch_run_id = ? ORDER BY work_id",
                (batch_run_id,),
            ).fetchall()
            return [r["work_code"] for r in rows]
