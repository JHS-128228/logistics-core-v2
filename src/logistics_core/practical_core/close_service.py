"""CP2 Common P/F Close, Target Freeze, Order Confirmation Intent, Revision & Resume Service.

Implements docs/PROJECT_STATUS.md §2, §4.3 (S03, S06~S09), §4.6 (C05, C14), §5, §7 (CP2):
- P and F share the exact same freeze/confirm algorithm; P keeps Session OPEN, F closes
  Session ONLY when close-eligible (no unresolved/failed/held/unconfirmed items).
- 0-item close records work execution ONLY and creates 0 Runs & 0 external writes (S08).
- Prevents double-freezing any delivery already active in another Run (S03).
- Saves freeze + Run + ORDER_CONFIRM intent in ONE atomic SQLite transaction; executes
  external confirmation OUTSIDE the DB write lock (§5, §6).
- Unknown confirmation outcome is NEVER blindly resent; supports GET reconciliation (C14).
- Pre-dispatch cancellation revises current_status='REVISED_CANCELLED' and deactivates
  frozen_boxes while preserving original frozen records (C05).
- Partial confirmation failure resumes under the SAME Run & SAME work_code (E02) without
  re-sending already confirmed deliveries (S09).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
import sqlite3
from typing import Any, Callable, Optional, Sequence

from logistics_core.identifiers import WorkKind

from .allocator import CloseRunRecord, IdentifierAllocator, SessionRecord, WorkAllocation
from .db import OperationsDB
from .order_store import canonical_json, sha256_canonical
from .packing_service import EXCLUDED_STATUSES, PlannedDelivery, _extract_deliveries_from_order_doc
from .schema import utc_now_iso
from .work_log import WorkLogger


@dataclass(frozen=True)
class ConfirmAttemptResult:
    outcome: str  # 'CONFIRMED' | 'FAILED' | 'UNKNOWN'
    detail: str = ""
    response_payload: Optional[dict[str, Any]] = None


@dataclass(frozen=True)
class CloseOutcome:
    account_code: str
    session: SessionRecord
    work: WorkAllocation
    run: Optional[CloseRunRecord]
    status: str  # 'SUCCESS' | 'PARTIAL' | 'FAILED'
    frozen_count: int
    confirmed_count: int
    failed_confirm_count: int
    unknown_confirm_count: int
    skipped_already_frozen: tuple[str, ...] = ()
    session_closed: bool = False
    session_close_blocked_reason: Optional[str] = None


class CloseService:
    """CP2 P/F close orchestration service."""

    def __init__(
        self,
        db: OperationsDB,
        allocator: IdentifierAllocator,
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.db = db
        self.allocator = allocator
        self.logger = logger or WorkLogger()

    def _get_account_id(self, account_code: str) -> int:
        with self.db.read_connection() as conn:
            row = conn.execute(
                "SELECT account_id FROM accounts WHERE account_code = ?",
                (account_code,),
            ).fetchone()
            if row is None:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            return int(row["account_id"])

    def active_frozen_delivery_keys(self, account_id: int) -> frozenset[str]:
        """Return delivery_keys currently frozen/confirmed/pending in any non-cancelled Run (S03)."""
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT delivery_key FROM run_deliveries
                WHERE account_id = ?
                  AND current_status != 'REVISED_CANCELLED'
                """,
                (account_id,),
            ).fetchall()
            return frozenset(str(r["delivery_key"]) for r in rows)

    def _compute_run_status_in_tx(self, conn: sqlite3.Connection, run_id: int) -> str:
        """Compute aggregate close_runs.status from ALL run_deliveries in the Run."""
        rows = conn.execute(
            "SELECT current_status FROM run_deliveries WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        statuses = [str(r["current_status"]) for r in rows]
        active = [s for s in statuses if s != "REVISED_CANCELLED"]
        if not active:
            return "COMPLETED"
        unresolved = [s for s in active if s in ("FROZEN", "CONFIRM_FAILED", "CONFIRM_UNKNOWN", "HOLD")]
        confirmed = [s for s in active if s == "CONFIRMED"]
        if not unresolved:
            return "COMPLETED"
        if confirmed:
            return "HOLD"
        if any(s == "CONFIRM_UNKNOWN" for s in unresolved):
            return "HOLD"
        return "FAILED"

    def _evaluate_and_close_session_if_eligible(
        self,
        session_id: int,
        account_id: int,
        *,
        has_held_candidates: bool,
    ) -> tuple[bool, Optional[str]]:
        """Evaluate F session-close eligibility (S07, S08)."""
        if has_held_candidates:
            return False, "HELD_DELIVERIES_REMAIN"

        def _op(conn: sqlite3.Connection) -> tuple[bool, Optional[str]]:
            open_disc = conn.execute(
                "SELECT COUNT(*) FROM pending_discoveries WHERE account_id = ? AND status IN ('PENDING', 'FAILED')",
                (account_id,),
            ).fetchone()[0]
            if open_disc > 0:
                return False, f"PENDING_DISCOVERIES_{open_disc}"

            # R3-P1-08 / P1-03: Block final close when any required list/window sync checkpoint remains
            # PARTIAL or FAILED, while excluding ad-hoc single-order detail/open-refresh streams that
            # do not carry date windows and are superseded once subsequent list sync verifies all orders.
            unrecovered_cp = conn.execute(
                """
                SELECT COUNT(*) FROM query_checkpoints
                WHERE account_id = ?
                  AND status IN ('PARTIAL', 'FAILED')
                  AND stream_name NOT LIKE '%_DETAIL'
                  AND stream_name NOT LIKE '%_OPEN_REFRESH'
                """,
                (account_id,),
            ).fetchone()[0]
            if unrecovered_cp > 0:
                return False, f"UNRECOVERED_QUERY_CHECKPOINTS_{unrecovered_cp}"

            unconfirmed = conn.execute(
                """
                SELECT COUNT(*)
                FROM run_deliveries rd
                JOIN close_runs cr ON rd.run_id = cr.run_id
                WHERE cr.session_id = ?
                  AND rd.current_status IN ('FROZEN', 'CONFIRM_FAILED', 'CONFIRM_UNKNOWN', 'HOLD')
                """,
                (session_id,),
            ).fetchone()[0]
            if unconfirmed > 0:
                return False, f"UNRESOLVED_RUN_DELIVERIES_{unconfirmed}"

            # F03: Check actual DB orders for any remaining active/unclosed deliveries
            acc_row = conn.execute(
                """
                SELECT c.channel_prefix
                FROM accounts a JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_id = ?
                """,
                (account_id,),
            ).fetchone()
            ch_prefix = str(acc_row["channel_prefix"]) if acc_row is not None else ""
            frozen_keys = {
                str(r["delivery_key"])
                for r in conn.execute(
                    """
                    SELECT delivery_key FROM run_deliveries
                    WHERE account_id = ? AND current_status != 'REVISED_CANCELLED'
                    """,
                    (account_id,),
                ).fetchall()
            }
            unclosed_db_count = 0
            for orow in conn.execute(
                "SELECT external_order_id, latest_doc_json FROM orders WHERE account_id = ?",
                (account_id,),
            ).fetchall():
                try:
                    doc = json.loads(orow["latest_doc_json"])
                except Exception:
                    unclosed_db_count += 1
                    continue
                if not isinstance(doc, dict):
                    continue
                for dkey, st, _clm, _items in _extract_deliveries_from_order_doc(
                    ch_prefix, str(orow["external_order_id"]), doc
                ):
                    if dkey in frozen_keys:
                        continue
                    if st in EXCLUDED_STATUSES:
                        continue
                    unclosed_db_count += 1
            if unclosed_db_count > 0:
                return False, f"UNCLOSED_DB_DELIVERIES_{unclosed_db_count}"

            now = utc_now_iso()
            conn.execute(
                """
                UPDATE sessions
                SET status = 'CLOSED', closed_at_utc = ?, close_reason = 'FINAL_CLOSE_ELIGIBLE', updated_at_utc = ?
                WHERE session_id = ?
                """,
                (now, now, session_id),
            )
            return True, None

        return self.db.execute_write_with_retry(_op).value

    def execute_close(
        self,
        account_code: str,
        work_date: date,
        kind: WorkKind,
        planned_deliveries: Sequence[PlannedDelivery],
        *,
        confirm_fn: Optional[Callable[[str, dict[str, Any]], ConfirmAttemptResult]] = None,
        batch_run_id: Optional[int] = None,
        existing_work: Optional[WorkAllocation] = None,
    ) -> CloseOutcome:
        """Execute common P or F close: freeze targets -> create Run -> confirm outside DB lock."""
        if kind not in (WorkKind.P, WorkKind.F):
            raise ValueError("CLOSE_REQUIRES_P_OR_F")

        account_id = self._get_account_id(account_code)
        session = self.allocator.open_or_get_session(account_code, work_date)
        if existing_work is not None:
            work = existing_work
        else:
            work = self.allocator.allocate_work(
                account_code, work_date, kind, session_id=session.session_id, batch_run_id=batch_run_id
            )

        self.logger.emit(
            level="INFO",
            phase="SUMMARY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=f"[{account_code}] {work.work_code} 마감 시작",
        )

        already_frozen = self.active_frozen_delivery_keys(account_id)
        skipped_dup: list[str] = []
        eligible: list[PlannedDelivery] = []
        has_held = False
        for d in planned_deliveries:
            if d.status == "HELD":
                has_held = True
                continue
            if d.status != "PLANNED" or d.plan is None:
                continue
            if d.delivery_key in already_frozen:
                skipped_dup.append(d.delivery_key)
                continue
            eligible.append(d)

        # S08: 0-item close creates 0 Runs and performs 0 external writes
        if not eligible:
            self.allocator.finish_execution(work.execution_code, "SUCCESS")
            closed = False
            blocked_reason = None
            if kind is WorkKind.F:
                closed, blocked_reason = self._evaluate_and_close_session_if_eligible(
                    session.session_id, account_id, has_held_candidates=has_held
                )
            self.logger.emit(
                level="INFO",
                phase="SUMMARY",
                account_code=account_code,
                work_code=work.work_code,
                execution_code=work.execution_code,
                message_ko=f"[{account_code}] {work.work_code} 대상 0건 — 빈 Run 미생성"
                + (" (세션 종료)" if closed else ""),
            )
            return CloseOutcome(
                account_code=account_code,
                session=session,
                work=work,
                run=None,
                status="SUCCESS",
                frozen_count=0,
                confirmed_count=0,
                failed_confirm_count=0,
                unknown_confirm_count=0,
                skipped_already_frozen=tuple(skipped_dup),
                session_closed=closed,
                session_close_blocked_reason=blocked_reason,
            )

        # F02: Never fabricate external confirmation success without an explicit confirm_fn
        if confirm_fn is None:
            self.allocator.finish_execution(work.execution_code, "FAILED")
            raise ValueError("CONFIRM_CALLER_REQUIRED: external confirm_fn must be provided for non-empty close")

        # Atomic transaction: create Run + freeze deliveries + freeze boxes + save ORDER_CONFIRM intents
        def _freeze_tx(conn: sqlite3.Connection) -> tuple[CloseRunRecord, list[tuple[int, str, str, dict[str, Any]]]]:
            now = utc_now_iso()
            conn.execute(
                "INSERT OR IGNORE INTO run_sequences (session_id, last_run_no) VALUES (?, 0)",
                (session.session_id,),
            )
            conn.execute(
                "UPDATE run_sequences SET last_run_no = last_run_no + 1 WHERE session_id = ?",
                (session.session_id,),
            )
            run_no = int(
                conn.execute(
                    "SELECT last_run_no FROM run_sequences WHERE session_id = ?",
                    (session.session_id,),
                ).fetchone()["last_run_no"]
            )
            cur_run = conn.execute(
                """
                INSERT INTO close_runs (session_id, run_no, work_id, work_kind, status, created_at_utc, updated_at_utc)
                VALUES (?, ?, ?, ?, 'OPEN', ?, ?)
                """,
                (session.session_id, run_no, work.work_id, kind.value, now, now),
            )
            run_id = int(cur_run.lastrowid)
            run_rec = CloseRunRecord(
                run_id=run_id,
                session_id=session.session_id,
                run_no=run_no,
                work_id=work.work_id,
                work_kind=kind,
                status="OPEN",
            )

            intents: list[tuple[int, str, str, dict[str, Any]]] = []
            for d in eligible:
                assert d.plan is not None
                snap = {
                    "master_identity": d.plan.master_identity,
                    "revision_id": d.plan.revision_id,
                    "contract_id": d.plan.contract_id,
                    "box_count": d.plan.box_count,
                    "bundled_order_ids": list(d.bundled_order_ids) if d.bundled_order_ids else [d.external_order_id],
                    "frozen_line_qtys": [[k, int(v)] for k, v in d.frozen_line_qtys],
                    "runs": [
                        {
                            "item_id": r.item_id,
                            "pack_qty": r.pack_qty,
                            "count": r.count,
                            "invoice_name": r.invoice_name,
                            "checklist_name": r.checklist_name,
                            "manufacturer_box": r.manufacturer_box,
                            "freight_band": r.freight.band_code,
                            "recommended_material": r.recommended_material_name,
                        }
                        for r in d.plan.runs
                    ],
                }
                cur_rd = conn.execute(
                    """
                    INSERT INTO run_deliveries (
                        run_id, account_id, external_order_id, delivery_key,
                        original_status, current_status, box_count, plan_snapshot_json,
                        revision_no, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, ?, 'FROZEN', 'FROZEN', ?, ?, 1, ?, ?)
                    """,
                    (
                        run_id,
                        account_id,
                        d.external_order_id,
                        d.delivery_key,
                        d.plan.box_count,
                        canonical_json(snap),
                        now,
                        now,
                    ),
                )
                rd_id = int(cur_rd.lastrowid)

                box_seq = 0
                for r in d.plan.runs:
                    for _ in range(r.count):
                        box_seq += 1
                        conn.execute(
                            """
                            INSERT INTO frozen_boxes (
                                run_delivery_id, run_id, box_seq, item_id, pack_qty,
                                invoice_name, checklist_name, freight_band, is_active
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                            """,
                            (
                                rd_id,
                                run_id,
                                box_seq,
                                r.item_id,
                                r.pack_qty,
                                r.invoice_name,
                                r.checklist_name,
                                r.freight.band_code,
                            ),
                        )

                logical_key = f"CONFIRM:{account_code}:{run_id}:{d.delivery_key}"
                intent_payload = {
                    "account_code": account_code,
                    "external_order_id": d.external_order_id,
                    "bundled_order_ids": list(d.bundled_order_ids) if d.bundled_order_ids else [d.external_order_id],
                    "delivery_key": d.delivery_key,
                    "run_id": run_id,
                    "frozen_line_qtys": [[k, int(q)] for k, q in d.frozen_line_qtys],
                }
                cur_act = conn.execute(
                    """
                    INSERT INTO external_actions (
                        account_id, work_id, run_id, delivery_key, action_type,
                        logical_key, intent_payload_json, status, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, ?, 'ORDER_CONFIRM', ?, ?, 'INTENT_SAVED', ?, ?)
                    """,
                    (
                        account_id,
                        work.work_id,
                        run_id,
                        d.delivery_key,
                        logical_key,
                        canonical_json(intent_payload),
                        now,
                        now,
                    ),
                )
                intents.append((int(cur_act.lastrowid), d.delivery_key, logical_key, intent_payload))
            return run_rec, intents

        run_rec, intents = self.db.execute_write_with_retry(_freeze_tx).value

        # Execute external confirmations OUTSIDE DB write lock (§5, §6)
        return self._run_confirmations(
            account_id=account_id,
            account_code=account_code,
            session=session,
            work=work,
            run_rec=run_rec,
            kind=kind,
            intents=intents,
            confirm_fn=confirm_fn,
            skipped_dup=tuple(skipped_dup),
            has_held=has_held,
        )

    def _run_confirmations(
        self,
        *,
        account_id: int,
        account_code: str,
        session: SessionRecord,
        work: WorkAllocation,
        run_rec: CloseRunRecord,
        kind: WorkKind,
        intents: list[tuple[int, str, str, dict[str, Any]]],
        confirm_fn: Optional[Callable[[str, dict[str, Any]], ConfirmAttemptResult]],
        skipped_dup: tuple[str, ...],
        has_held: bool,
        is_resume: bool = False,
    ) -> CloseOutcome:
        confirmed = 0
        failed = 0
        unknown = 0

        if confirm_fn is None:
            raise ValueError("CONFIRM_CALLER_REQUIRED: external confirm_fn must be provided")

        for action_id, dkey, _lkey, payload in intents:
            # F-04 / R3-03 / R3-06: Before ANY retry external call, atomically claim FAILED -> INTENT_SAVED
            # ONLY if rowcount == 1 AND delivery is NOT REVISED_CANCELLED (prevents concurrent double-send!).
            if is_resume:
                def _claim_retry_inflight(conn: sqlite3.Connection, aid=action_id) -> bool:
                    cur = conn.execute(
                        """
                        UPDATE external_actions
                        SET status = 'INTENT_SAVED', response_summary = 'RETRY_IN_FLIGHT', updated_at_utc = ?
                        WHERE action_id = ?
                          AND status = 'FAILED'
                          AND EXISTS (
                              SELECT 1 FROM run_deliveries rd
                              WHERE rd.run_id = external_actions.run_id
                                AND rd.delivery_key = external_actions.delivery_key
                                AND rd.current_status != 'REVISED_CANCELLED'
                          )
                        """,
                        (utc_now_iso(), aid),
                    )
                    return cur.rowcount == 1

                if not self.db.execute_write_with_retry(_claim_retry_inflight).value:
                    continue

            res = confirm_fn(dkey, payload)

            if res.outcome == "CONFIRMED":
                confirmed += 1
                act_st, rd_st = "SENT_CONFIRMED", "CONFIRMED"
            elif res.outcome == "UNKNOWN":
                unknown += 1
                act_st, rd_st = "UNKNOWN_PENDING_RECONCILE", "CONFIRM_UNKNOWN"
            else:
                failed += 1
                act_st, rd_st = "FAILED", "CONFIRM_FAILED"

            def _record_result(
                conn: sqlite3.Connection,
                aid=action_id,
                dk=dkey,
                ast=act_st,
                rst=rd_st,
                det=res.detail,
                rpl=res.response_payload,
                outcome_val=res.outcome,
            ) -> None:
                now = utc_now_iso()
                conn.execute(
                    "UPDATE external_actions SET status = ?, response_summary = ?, updated_at_utc = ? WHERE action_id = ?",
                    (ast, det, now, aid),
                )
                conn.execute(
                    """
                    UPDATE run_deliveries SET current_status = ?, updated_at_utc = ?
                    WHERE run_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'
                    """,
                    (rst, now, run_rec.run_id, dk),
                )
                if rpl is not None:
                    # P1-F: Persist full write response business fields into api_business_results (D08)
                    biz_obj = {
                        "action_id": aid,
                        "run_id": run_rec.run_id,
                        "delivery_key": dk,
                        "outcome": outcome_val,
                        "detail": det,
                        "response": rpl,
                    }
                    biz_json = canonical_json(biz_obj)
                    biz_sha = sha256_canonical(biz_obj)
                    r_kind = "BATCH_RESULT" if outcome_val == "CONFIRMED" else "ERROR"
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO api_business_results (
                            account_id, work_id, attempt_exec_id, operation_name,
                            result_kind, scope_json, payload_json, payload_sha256, recorded_at_utc
                        ) VALUES (?, ?, ?, 'ORDER_CONFIRM', ?, ?, ?, ?, ?)
                        """,
                        (
                            account_id,
                            work.work_id,
                            work.attempt_exec_id,
                            r_kind,
                            canonical_json({"run_id": run_rec.run_id, "delivery_key": dk}),
                            biz_json,
                            biz_sha,
                            now,
                        ),
                    )

            self.db.execute_write_with_retry(_record_result)

        # Compute Run status across ALL deliveries in the Run (handles partial resume cleanly)
        def _finish_run(conn: sqlite3.Connection) -> str:
            r_status = self._compute_run_status_in_tx(conn, run_rec.run_id)
            conn.execute(
                "UPDATE close_runs SET status = ?, updated_at_utc = ? WHERE run_id = ?",
                (r_status, utc_now_iso(), run_rec.run_id),
            )
            return r_status

        run_status = self.db.execute_write_with_retry(_finish_run).value

        if run_status == "COMPLETED" and failed == 0 and unknown == 0:
            overall = "SUCCESS"
        elif run_status == "HOLD" or confirmed > 0:
            overall = "PARTIAL"
        else:
            overall = "FAILED"

        self.allocator.finish_execution(work.execution_code, overall)

        closed = False
        blocked_reason = None
        if kind is WorkKind.F and overall == "SUCCESS":
            closed, blocked_reason = self._evaluate_and_close_session_if_eligible(
                session.session_id, account_id, has_held_candidates=has_held
            )
        elif kind is WorkKind.F:
            blocked_reason = f"RUN_{overall}"

        self.logger.emit(
            level="INFO" if overall == "SUCCESS" else "WARNING",
            category="GENERAL" if overall == "SUCCESS" else "IMPORTANT_NOTICE",
            phase="SUMMARY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=(
                f"[{account_code}] {work.work_code} (Run {run_rec.run_no}) {overall} — "
                f"발주확인 성공 {confirmed}건, 실패 {failed}건, 미확정 {unknown}건"
                + (" | 세션 종료 완료" if closed else "")
            ),
        )

        return CloseOutcome(
            account_code=account_code,
            session=session,
            work=work,
            run=CloseRunRecord(
                run_id=run_rec.run_id,
                session_id=run_rec.session_id,
                run_no=run_rec.run_no,
                work_id=run_rec.work_id,
                work_kind=run_rec.work_kind,
                status=run_status,
            ),
            status=overall,
            frozen_count=len(intents),
            confirmed_count=confirmed,
            failed_confirm_count=failed,
            unknown_confirm_count=unknown,
            skipped_already_frozen=skipped_dup,
            session_closed=closed,
            session_close_blocked_reason=blocked_reason,
        )

    def resume_close_run(
        self,
        account_code: str,
        work_date: date,
        run_id: int,
        *,
        confirm_fn: Callable[[str, dict[str, Any]], ConfirmAttemptResult],
    ) -> CloseOutcome:
        """Resume ONLY FAILED confirmations under the same Run & same work_code (E02+).

        Never resends SENT_CONFIRMED or UNKNOWN_PENDING_RECONCILE actions (C14)!
        """
        account_id = self._get_account_id(account_code)
        session = self.allocator.open_or_get_session(account_code, work_date)
        with self.db.read_connection() as conn:
            rrow = conn.execute(
                """
                SELECT cr.run_id, cr.session_id, cr.run_no, cr.work_id, cr.work_kind, cr.status,
                       we.work_code, s.account_id AS owner_account_id
                FROM close_runs cr
                JOIN work_executions we ON cr.work_id = we.work_id
                JOIN sessions s ON cr.session_id = s.session_id
                WHERE cr.run_id = ?
                """,
                (run_id,),
            ).fetchone()
            if rrow is None:
                raise ValueError(f"UNKNOWN_RUN_ID:{run_id}")
            if int(rrow["owner_account_id"]) != account_id:
                raise ValueError(f"RUN_ACCOUNT_MISMATCH:run={run_id}:requested={account_code}")
            # R3-03: Exclude REVISED_CANCELLED deliveries (and deliveries without active frozen boxes)
            # from confirmation retry so operator-cancelled deliveries NEVER re-trigger external confirm!
            act_rows = conn.execute(
                """
                SELECT ea.action_id, ea.delivery_key, ea.logical_key, ea.intent_payload_json
                FROM external_actions ea
                JOIN run_deliveries rd ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                WHERE ea.run_id = ?
                  AND ea.action_type = 'ORDER_CONFIRM'
                  AND ea.status = 'FAILED'
                  AND rd.current_status != 'REVISED_CANCELLED'
                  AND EXISTS (
                      SELECT 1 FROM frozen_boxes fb
                      WHERE fb.run_delivery_id = rd.run_delivery_id AND fb.is_active = 1
                  )
                ORDER BY ea.action_id
                """,
                (run_id,),
            ).fetchall()

        work = self.allocator.allocate_retry_execution(str(rrow["work_code"]))
        run_rec = CloseRunRecord(
            run_id=int(rrow["run_id"]),
            session_id=int(rrow["session_id"]),
            run_no=int(rrow["run_no"]),
            work_id=int(rrow["work_id"]),
            work_kind=WorkKind(rrow["work_kind"]),
            status=str(rrow["status"]),
        )
        intents = [
            (int(a["action_id"]), str(a["delivery_key"]), str(a["logical_key"]), json.loads(a["intent_payload_json"]))
            for a in act_rows
        ]
        return self._run_confirmations(
            account_id=account_id,
            account_code=account_code,
            session=session,
            work=work,
            run_rec=run_rec,
            kind=run_rec.work_kind,
            intents=intents,
            confirm_fn=confirm_fn,
            skipped_dup=(),
            has_held=False,
            is_resume=True,
        )

    def reconcile_unknown_confirmations(
        self,
        run_id: int,
        reconcile_fn: Callable[[str], Optional[bool]],
        *,
        expected_account_code: Optional[str] = None,
        expected_work_date: Optional[date] = None,
    ) -> int:
        """Reconcile UNKNOWN_PENDING_RECONCILE actions via GET without blindly resending (C14, F10, F11).

        F11: Validates Run owner (account_code & work_date) BEFORE any external reconcile call or DB change.
        F10: Distinguishes True (applied) / False (verified NOT applied) / None or error (UNVERIFIABLE ->
             keep UNKNOWN_PENDING_RECONCILE untouched so resume NEVER resends).
        """
        with self.db.read_connection() as conn:
            if expected_account_code is not None or expected_work_date is not None:
                orow = conn.execute(
                    """
                    SELECT a.account_code, bd.work_date
                    FROM close_runs cr
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN accounts a ON s.account_id = a.account_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    WHERE cr.run_id = ?
                    """,
                    (run_id,),
                ).fetchone()
                if orow is None:
                    raise ValueError(f"UNKNOWN_RUN_ID:{run_id}")
                if expected_account_code is not None and str(orow["account_code"]) != expected_account_code:
                    raise ValueError(f"RUN_ACCOUNT_MISMATCH:run={run_id}:requested={expected_account_code}")
                if expected_work_date is not None and str(orow["work_date"]) != expected_work_date.isoformat():
                    raise ValueError(f"RUN_WORK_DATE_MISMATCH:run={run_id}:requested={expected_work_date.isoformat()}")

            # F-04 / R3-03: Reconcile BOTH UNKNOWN_PENDING_RECONCILE and crash-remnant INTENT_SAVED
            # via GET before resume is ever allowed to resend, while skipping REVISED_CANCELLED deliveries.
            rows = conn.execute(
                """
                SELECT ea.action_id, ea.delivery_key, ea.status, rd.current_status AS rd_status
                FROM external_actions ea
                LEFT JOIN run_deliveries rd ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                WHERE ea.run_id = ?
                  AND ea.action_type = 'ORDER_CONFIRM'
                  AND ea.status IN ('UNKNOWN_PENDING_RECONCILE', 'INTENT_SAVED')
                """,
                (run_id,),
            ).fetchall()

        resolved = 0
        for r in rows:
            if str(r["rd_status"] or "") == "REVISED_CANCELLED":
                continue
            prev_status = str(r["status"])
            try:
                verdict = reconcile_fn(str(r["delivery_key"]))
            except Exception:
                verdict = None
            # F10 / F-04: UNVERIFIABLE (None) MUST remain UNKNOWN_PENDING_RECONCILE — never flip to FAILED!
            # Promote crash-remnant INTENT_SAVED -> UNKNOWN_PENDING_RECONCILE so resume never blindly resends.
            if verdict is None:
                if prev_status == "INTENT_SAVED":
                    def _mark_unknown(conn: sqlite3.Connection, aid=int(r["action_id"]), dk=str(r["delivery_key"])) -> None:
                        now = utc_now_iso()
                        conn.execute(
                            "UPDATE external_actions SET status = 'UNKNOWN_PENDING_RECONCILE', response_summary = 'CRASH_INTENT_UNVERIFIABLE', updated_at_utc = ? WHERE action_id = ?",
                            (now, aid),
                        )
                        conn.execute(
                            "UPDATE run_deliveries SET current_status = 'CONFIRM_UNKNOWN', updated_at_utc = ? WHERE run_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'",
                            (now, run_id, dk),
                        )
                        r_status = self._compute_run_status_in_tx(conn, run_id)
                        conn.execute(
                            "UPDATE close_runs SET status = ?, updated_at_utc = ? WHERE run_id = ?",
                            (r_status, now, run_id),
                        )

                    self.db.execute_write_with_retry(_mark_unknown)
                continue
            is_confirmed = bool(verdict)
            new_act = "SENT_CONFIRMED" if is_confirmed else "FAILED"
            new_rd = "CONFIRMED" if is_confirmed else "CONFIRM_FAILED"
            if is_confirmed:
                resolved += 1

            def _upd(conn: sqlite3.Connection, aid=int(r["action_id"]), dk=str(r["delivery_key"]), ast=new_act, rst=new_rd) -> None:
                now = utc_now_iso()
                conn.execute(
                    "UPDATE external_actions SET status = ?, response_summary = 'RECONCILED_BY_GET', updated_at_utc = ? WHERE action_id = ?",
                    (ast, now, aid),
                )
                conn.execute(
                    "UPDATE run_deliveries SET current_status = ?, updated_at_utc = ? WHERE run_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'",
                    (rst, now, run_id, dk),
                )
                r_status = self._compute_run_status_in_tx(conn, run_id)
                conn.execute(
                    "UPDATE close_runs SET status = ?, updated_at_utc = ? WHERE run_id = ?",
                    (r_status, now, run_id),
                )

            self.db.execute_write_with_retry(_upd)
        return resolved

    def revise_run_for_cancellation(self, run_id: int, delivery_key: str) -> int:
        """Mark pre-dispatch cancelled delivery in the same Run while preserving original freeze record (C05)."""
        def _op(conn: sqlite3.Connection) -> int:
            now = utc_now_iso()
            row = conn.execute(
                "SELECT run_delivery_id, revision_no FROM run_deliveries WHERE run_id = ? AND delivery_key = ?",
                (run_id, delivery_key),
            ).fetchone()
            if row is None:
                raise ValueError(f"UNKNOWN_RUN_DELIVERY:{run_id}:{delivery_key}")
            new_rev = int(row["revision_no"]) + 1
            conn.execute(
                """
                UPDATE run_deliveries
                SET current_status = 'REVISED_CANCELLED', revision_no = ?, updated_at_utc = ?
                WHERE run_delivery_id = ?
                """,
                (new_rev, now, int(row["run_delivery_id"])),
            )
            conn.execute(
                "UPDATE frozen_boxes SET is_active = 0 WHERE run_delivery_id = ?",
                (int(row["run_delivery_id"]),),
            )
            return new_rev

        return self.db.execute_write_with_retry(_op).value
