"""CP5 Universal Read-Only Data Extraction & Multi-Metric Operational Reporting Engine.

Implements docs/PROJECT_STATUS.md §4.6 (C08), §5 (Reporting), §7 (CP5):
- Extracts any existing or newly introduced fields from stored orders.latest_doc_json
  with ZERO extra API calls and ZERO DB writes.
- Explicitly distinguishes: order count, pre-dispatch cancellations, shipped deliveries,
  physical box count, actual item-level shipped quantities (independent of box count),
  and post-dispatch return/cancel events (never retroactively deducting past shipments).
- Never fabricates unknown actual handover dates from observation timestamps; reports
  unknown handover counts and uncollected fields explicitly.
- Exports UTF-8-SIG CSV atomically (temp -> os.replace) for clean Excel compatibility on Windows.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any, Optional, Sequence

from .db import OperationsDB
from .order_store import OrderDocumentStore


@dataclass(frozen=True)
class OperationalReport:
    account_code: Optional[str]
    total_orders_stored: int
    open_sessions: int
    closed_sessions: int
    total_runs: int
    pre_dispatch_cancelled_deliveries: int
    shipped_deliveries: int
    shipped_box_count: int
    shipped_item_quantities: dict[int, int]
    post_dispatch_return_events: int
    unknown_handover_date_count: int
    open_pending_discoveries: int


@dataclass(frozen=True)
class CsvExtractionResult:
    file_path: Path
    row_count: int
    fields: tuple[str, ...]
    uncollected_cell_count: int


def build_operational_report(
    db: OperationsDB,
    *,
    account_code: Optional[str] = None,
) -> OperationalReport:
    """Build a read-only multi-metric operational report from LogisticsOperations.db (§5)."""
    with db.read_connection() as conn:
        account_id: Optional[int] = None
        if account_code is not None:
            arow = conn.execute(
                "SELECT account_id FROM accounts WHERE account_code = ?",
                (account_code,),
            ).fetchone()
            if arow is None:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            account_id = int(arow["account_id"])

        where_acc = "WHERE account_id = ?" if account_id is not None else ""
        params = (account_id,) if account_id is not None else ()

        total_orders = int(conn.execute(f"SELECT COUNT(*) FROM orders {where_acc}", params).fetchone()[0])
        open_sess = int(
            conn.execute(
                f"SELECT COUNT(*) FROM sessions {'WHERE account_id = ? AND' if account_id is not None else 'WHERE'} status = 'OPEN'",
                params,
            ).fetchone()[0]
        )
        closed_sess = int(
            conn.execute(
                f"SELECT COUNT(*) FROM sessions {'WHERE account_id = ? AND' if account_id is not None else 'WHERE'} status = 'CLOSED'",
                params,
            ).fetchone()[0]
        )
        if account_id is not None:
            total_runs = int(
                conn.execute(
                    "SELECT COUNT(*) FROM close_runs cr JOIN sessions s ON cr.session_id = s.session_id WHERE s.account_id = ?",
                    (account_id,),
                ).fetchone()[0]
            )
        else:
            total_runs = int(conn.execute("SELECT COUNT(*) FROM close_runs").fetchone()[0])

        pre_cancel = int(
            conn.execute(
                f"SELECT COUNT(*) FROM run_deliveries {'WHERE account_id = ? AND' if account_id is not None else 'WHERE'} current_status = 'REVISED_CANCELLED'",
                params,
            ).fetchone()[0]
        )

        sh_summary = conn.execute(
            f"""
            SELECT COUNT(*) AS sh_cnt,
                   COALESCE(SUM(box_count), 0) AS box_cnt,
                   SUM(CASE WHEN actual_handover_at_utc IS NULL OR actual_handover_at_utc = '' THEN 1 ELSE 0 END) AS unknown_ho
            FROM shipment_history
            {where_acc}
            """,
            params,
        ).fetchone()
        shipped_deliveries = int(sh_summary["sh_cnt"] or 0) if sh_summary else 0
        shipped_boxes = int(sh_summary["box_cnt"] or 0) if sh_summary else 0
        unknown_handover = int(sh_summary["unknown_ho"] or 0) if sh_summary else 0

        item_qtys: dict[int, int] = {}
        post_events = 0
        if shipped_deliveries > 0:
            sh_join_where = "WHERE sh.account_id = ?" if account_id is not None else ""
            for lr in conn.execute(
                f"""
                SELECT sil.item_id, SUM(sil.shipped_qty) AS qty
                FROM shipment_item_lines sil
                JOIN shipment_history sh ON sil.shipment_id = sh.shipment_id
                {sh_join_where}
                GROUP BY sil.item_id
                """,
                params,
            ).fetchall():
                item_qtys[int(lr["item_id"])] = int(lr["qty"])
            post_events = int(
                conn.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM post_dispatch_events pde
                    JOIN shipment_history sh ON pde.shipment_id = sh.shipment_id
                    {sh_join_where}
                    """,
                    params,
                ).fetchone()[0]
            )

        open_disc = int(
            conn.execute(
                f"SELECT COUNT(*) FROM pending_discoveries {'WHERE account_id = ? AND' if account_id is not None else 'WHERE'} status IN ('PENDING', 'FAILED')",
                params,
            ).fetchone()[0]
        )

        return OperationalReport(
            account_code=account_code,
            total_orders_stored=total_orders,
            open_sessions=open_sess,
            closed_sessions=closed_sess,
            total_runs=total_runs,
            pre_dispatch_cancelled_deliveries=pre_cancel,
            shipped_deliveries=shipped_deliveries,
            shipped_box_count=shipped_boxes,
            shipped_item_quantities=item_qtys,
            post_dispatch_return_events=post_events,
            unknown_handover_date_count=unknown_handover,
            open_pending_discoveries=open_disc,
        )


def _resolve_dot_path(doc: Any, path: str) -> tuple[bool, Any]:
    """Resolve dot-separated path (supporting dict keys & list integer indices) without mutating doc."""
    cur = doc
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                idx = int(part)
                if 0 <= idx < len(cur):
                    cur = cur[idx]
                else:
                    return False, None
            except ValueError:
                return False, None
        else:
            return False, None
    return True, cur


def extract_orders_rows(
    db: OperationsDB,
    fields: Sequence[str],
    *,
    account_code: Optional[str] = None,
    order_status: Optional[str] = None,
    missing_sentinel: str = "[UNCOLLECTED]",
) -> tuple[list[dict[str, Any]], int]:
    """Read-only generic field extraction from orders.latest_doc_json (0 API calls, 0 DB writes)."""
    clean_fields = [f.strip() for f in fields if f and f.strip()]
    with db.read_connection() as conn:
        clauses: list[str] = []
        params: list[Any] = []
        if account_code is not None:
            clauses.append("a.account_code = ?")
            params.append(account_code)
        if order_status is not None:
            clauses.append("o.order_status = ?")
            params.append(order_status)
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT a.account_code, o.external_order_id, o.order_status,
                   o.doc_version, o.latest_doc_json
            FROM orders o
            JOIN accounts a ON o.account_id = a.account_id
            {where_sql}
            ORDER BY o.order_pk
            """,
            params,
        ).fetchall()

    out: list[dict[str, Any]] = []
    uncollected_count = 0
    for r in rows:
        doc = json.loads(r["latest_doc_json"])
        item: dict[str, Any] = {
            "account_code": str(r["account_code"]),
            "external_order_id": str(r["external_order_id"]),
            "order_status": str(r["order_status"] or ""),
            "doc_version": int(r["doc_version"]),
        }
        for fpath in clean_fields:
            found, val = _resolve_dot_path(doc, fpath)
            if not found or val is None:
                uncollected_count += 1
                item[fpath] = missing_sentinel
            elif isinstance(val, (dict, list)):
                item[fpath] = json.dumps(val, ensure_ascii=False, sort_keys=True)
            else:
                item[fpath] = val
        out.append(item)
    return out, uncollected_count


def export_extracted_orders_csv(
    db: OperationsDB,
    fields: Sequence[str],
    output_path: str | Path,
    *,
    account_code: Optional[str] = None,
    order_status: Optional[str] = None,
    missing_sentinel: str = "[UNCOLLECTED]",
) -> CsvExtractionResult:
    """Atomically export generic extracted order fields to UTF-8-SIG CSV for Excel."""
    clean_fields = tuple(f.strip() for f in fields if f and f.strip())
    rows, uncollected = extract_orders_rows(
        db,
        clean_fields,
        account_code=account_code,
        order_status=order_status,
        missing_sentinel=missing_sentinel,
    )
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")

    cols = ["account_code", "external_order_id", "order_status", "doc_version", *clean_fields]
    try:
        with tmp.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=cols)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except Exception:
        if tmp.exists():
            tmp.unlink()
        raise

    return CsvExtractionResult(
        file_path=target,
        row_count=len(rows),
        fields=clean_fields,
        uncollected_cell_count=uncollected,
    )
