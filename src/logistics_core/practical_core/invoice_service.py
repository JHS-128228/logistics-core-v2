"""CP3 Invoice Import, All-Box Matching, Representative Tracking Selection, Batch Registration,
GET Reconciliation, Carrier Handover Separation, and Immutable Shipment History.

Implements docs/PROJECT_STATUS.md §4.6 (C08, C12~C15), §5, §7 (CP3):
- Preserves every physical box's tracking number internally; validates 10/12 ASCII digits and duplicates (C12).
- Selects representative tracking number as the raw string with maximum integer value (C12).
- Matches Hanjin result rows explicitly by (run_id, revision_no, delivery_key, box_seq), never row order (C13).
- Holds incomplete multi-box deliveries while letting independent complete deliveries proceed (§5, C13).
- Saves INVOICE_REGISTER intent in DB before calling external API outside DB write lock (C14, §6).
- Never blindly resends UNKNOWN invoice actions; GET reconciliation distinguishes our batch success
  from external manual dispatch (C14).
- Keeps external registration, carrier handover, and delivery completion distinct; NONE_TRACKING is
  never completion evidence (C13, C15).
- Records immutable shipment history & item-level quantities (independent of box count) and never
  retroactively deletes/deducts past shipped quantities on post-dispatch returns/cancellations (C08, §5).
"""
from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from dataclasses import dataclass
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
import json
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable, Optional, Sequence

from logistics_core.identifiers import WorkKind

from .allocator import IdentifierAllocator, WorkAllocation
from .db import OperationsDB
from .order_store import canonical_json, sha256_canonical
from .schema import utc_now_iso
from .work_log import WorkLogger, explain_error_ko, status_label_ko


def validate_tracking_number(raw: str) -> str:
    """C12: strictly 10 or 12 ASCII digits (0-9). Returns stripped raw string."""
    if not isinstance(raw, str):
        raise ValueError("INVALID_TRACKING_TYPE")
    cleaned = raw.strip()
    if len(cleaned) not in (10, 12):
        raise ValueError(f"INVALID_TRACKING_LENGTH:{cleaned}")
    if not all("0" <= ch <= "9" for ch in cleaned):
        raise ValueError(f"NON_ASCII_DIGIT_TRACKING:{cleaned}")
    return cleaned


def select_representative_tracking_number(tracking_numbers: Sequence[str]) -> str:
    """C12: choose the raw tracking number with the maximum numeric value."""
    if not tracking_numbers:
        raise ValueError("EMPTY_TRACKING_NUMBERS")
    validated = [validate_tracking_number(t) for t in tracking_numbers]
    return max(validated, key=lambda s: int(s))


def is_delivery_completed_evidence(
    carrier_status: Optional[str],
    tracking_no: Optional[str] = None,
) -> bool:
    """C15: Coupang NONE_TRACKING is NEVER delivery completion evidence."""
    if tracking_no is not None and tracking_no.strip().upper() == "NONE_TRACKING":
        return False
    if not carrier_status:
        return False
    st = carrier_status.strip().upper()
    if st == "NONE_TRACKING":
        return False
    return st in ("DELIVERED", "FINAL_DELIVERY", "DELIVERY_COMPLETED")


@dataclass(frozen=True)
class RejectedImportRow:
    row_index: int
    reason: str
    delivery_key: str
    box_seq: Optional[int]
    tracking_no: str


@dataclass(frozen=True)
class InvoiceImportResult:
    import_id: int
    run_id: int
    revision_no: int
    status: str  # 'IMPORTED' | 'PARTIAL' | 'REJECTED'
    matched_box_count: int
    rejected_rows: tuple[RejectedImportRow, ...]
    ready_delivery_keys: tuple[str, ...]
    incomplete_delivery_keys: tuple[str, ...]


@dataclass(frozen=True)
class InvoiceRegisterAttemptResult:
    outcome: str  # 'REGISTERED' | 'FAILED' | 'UNKNOWN'
    detail: str = ""
    actual_handover_at_utc: Optional[str] = None
    response_payload: Optional[dict[str, Any]] = None


@dataclass(frozen=True)
class InvoiceReconcileOutcome:
    status: str  # 'CONFIRMED_OUR_INVOICE' | 'EXTERNAL_MANUAL_DISPATCH' | 'NOT_REGISTERED'
    remote_tracking_no: Optional[str] = None
    actual_handover_at_utc: Optional[str] = None
    detail: str = ""


@dataclass(frozen=True)
class InvoiceBatchOutcome:
    account_code: str
    run_id: int
    work: Optional[WorkAllocation]
    status: str  # 'SUCCESS' | 'PARTIAL' | 'FAILED' | 'NOOP'
    registered_count: int
    failed_count: int
    unknown_count: int
    skipped_incomplete: tuple[str, ...] = ()


@dataclass(frozen=True)
class ShipmentSummary:
    account_code: str
    delivery_count: int
    total_box_count: int
    item_quantities: dict[int, int]
    post_dispatch_event_count: int


_HANJIN_HEADER_ALIASES: dict[str, str] = {
    "run_id": "run_id",
    "runid": "run_id",
    "실행번호": "run_id",
    "마감번호": "run_id",
    "revision_no": "revision_no",
    "revision": "revision_no",
    "rev": "revision_no",
    "수정차수": "revision_no",
    "리비전": "revision_no",
    "delivery_key": "delivery_key",
    "deliverykey": "delivery_key",
    "배송번호": "delivery_key",
    "배송키": "delivery_key",
    "묶음배송번호": "delivery_key",
    "상품주문번호": "delivery_key",
    "box_seq": "box_seq",
    "boxseq": "box_seq",
    "박스순번": "box_seq",
    "박스번호": "box_seq",
    "tracking_no": "tracking_no",
    "trackingno": "tracking_no",
    "invoice_no": "tracking_no",
    "운송장번호": "tracking_no",
    "송장번호": "tracking_no",
    "운송장": "tracking_no",
    "출고번호": "outbound_key",
    "outbound_key": "outbound_key",
    "outboundkey": "outbound_key",
}

_OUTBOUND_KEY_RE = re.compile(r"^R(\d+)-V(\d+)-(.+)-B(\d+)$")
_OUTBOUND_BOX_ID_RE = re.compile(r"^R(\d+)-V(\d+)-X(\d+)$")


def _normalize_hanjin_row(raw: dict[str, Any]) -> dict[str, Any]:
    norm: dict[str, Any] = {}
    for k, v in raw.items():
        if k is None:
            continue
        k_clean = str(k).strip()
        k_key = k_clean.lower().replace(" ", "")
        canon = _HANJIN_HEADER_ALIASES.get(k_key, _HANJIN_HEADER_ALIASES.get(k_clean, k_clean))
        val = "" if v is None else str(v).strip()
        if canon in ("run_id", "revision_no", "box_seq", "tracking_no"):
            if val.endswith(".0") and val[:-2].isdigit():
                val = val[:-2]
            elif ("e" in val.lower()) and canon == "tracking_no":
                try:
                    val = str(Decimal(val).quantize(Decimal("1")))
                except (InvalidOperation, ValueError):
                    pass
        if canon == "tracking_no":
            val = val.replace("-", "").replace(" ", "")
        if canon not in norm or not norm[canon]:
            norm[canon] = val

    # Parse structured `출고번호` (R{run_id}-V{revision_no}-{delivery_key}-B{box_seq}) from real Hanjin result Excel
    ob_key = str(norm.get("outbound_key") or "").strip()
    if ob_key:
        m_box = _OUTBOUND_BOX_ID_RE.match(ob_key)
        if m_box:
            if not norm.get("run_id"):
                norm["run_id"] = m_box.group(1)
            if not norm.get("revision_no"):
                norm["revision_no"] = m_box.group(2)
            if not norm.get("frozen_box_id"):
                norm["frozen_box_id"] = m_box.group(3)
        else:
            m = _OUTBOUND_KEY_RE.match(ob_key)
            if m:
                if not norm.get("run_id"):
                    norm["run_id"] = m.group(1)
                if not norm.get("revision_no"):
                    norm["revision_no"] = m.group(2)
                if not norm.get("delivery_key"):
                    norm["delivery_key"] = m.group(3)
                if not norm.get("box_seq"):
                    norm["box_seq"] = m.group(4)
    return norm


def _col_ref_to_idx(ref: str) -> int:
    m = re.match(r"([A-Za-z]+)", ref or "")
    if not m:
        return 0
    col = 0
    for ch in m.group(1).upper():
        col = col * 26 + (ord(ch) - ord("A") + 1)
    return col - 1


def _parse_xlsx_rows(raw_bytes: bytes) -> list[dict[str, Any]]:
    """Zero-dependency .xlsx first-sheet parser using stdlib zipfile + ElementTree."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts = [t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"]
                    shared_strings.append("".join(parts))

        sheet_name = None
        for cand in ("xl/worksheets/sheet1.xml",):
            if cand in zf.namelist():
                sheet_name = cand
                break
        if sheet_name is None:
            sheets = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            if not sheets:
                raise ValueError("INVALID_XLSX_NO_WORKSHEET")
            sheet_name = sheets[0]

        sh_root = ET.fromstring(zf.read(sheet_name))
        table_rows: list[list[str]] = []
        for row_el in sh_root.iter():
            if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                continue
            cells: dict[int, str] = {}
            seq_idx = 0
            for c_el in row_el:
                if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                    continue
                ref = c_el.attrib.get("r", "")
                c_idx = _col_ref_to_idx(ref) if ref else seq_idx
                seq_idx = c_idx + 1
                ctype = c_el.attrib.get("t", "")
                val = ""
                if ctype == "s":
                    v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if v_el is not None and v_el.text is not None:
                        try:
                            val = shared_strings[int(v_el.text)]
                        except (ValueError, IndexError):
                            val = v_el.text
                elif ctype == "inlineStr":
                    val = "".join(t.text or "" for t in c_el.iter() if t.tag.endswith("}t") or t.tag == "t")
                else:
                    v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if v_el is not None and v_el.text is not None:
                        val = v_el.text
                cells[c_idx] = val.strip()
            if cells:
                width = max(cells.keys()) + 1
                row_vals = [cells.get(i, "") for i in range(width)]
                if any(v for v in row_vals):
                    table_rows.append(row_vals)

    if not table_rows:
        return []
    headers = table_rows[0]
    out: list[dict[str, Any]] = []
    for r in table_rows[1:]:
        raw_dict = {headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers)) if headers[i]}
        if any(str(v).strip() for v in raw_dict.values()):
            out.append(_normalize_hanjin_row(raw_dict))
    return out


def parse_hanjin_result_file_bytes(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    """Parse uploaded Hanjin result file (.csv or .xlsx) into normalized row dicts."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".xlsx" or (raw_bytes[:2] == b"PK" and ext != ".csv"):
        return _parse_xlsx_rows(raw_bytes)
    text: Optional[str] = None
    for enc in ("utf-8-sig", "cp949", "euc-kr", "utf-8"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("UNSUPPORTED_HANJIN_FILE_ENCODING")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, Any]] = []
    for r in reader:
        if any(str(v or "").strip() for v in r.values()):
            rows.append(_normalize_hanjin_row(dict(r)))
    return rows


class InvoiceService:
    """CP3 invoice import, registration, reconciliation, and shipment history service."""

    def __init__(
        self,
        db: OperationsDB,
        allocator: IdentifierAllocator,
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.db = db
        self.allocator = allocator
        self.logger = logger or WorkLogger()

    def _assert_run_owner(
        self,
        conn: sqlite3.Connection,
        run_id: int,
        account_code: str,
        expected_account_id: int,
        expected_work_date: Optional[date] = None,
    ) -> None:
        """Verify that run_id belongs to account_code (and work_date is not earlier than Run date) (F01)."""
        row = conn.execute(
            """
            SELECT cr.run_id, s.account_id, a.account_code, b.work_date
            FROM close_runs cr
            JOIN sessions s ON cr.session_id = s.session_id
            JOIN accounts a ON s.account_id = a.account_id
            JOIN business_days b ON s.business_day_id = b.business_day_id
            WHERE cr.run_id = ?
            """,
            (run_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"UNKNOWN_RUN_ID:{run_id}")
        if int(row["account_id"]) != expected_account_id:
            raise ValueError(
                f"RUN_ACCOUNT_MISMATCH:run={run_id}:owner={row['account_code']}:requested={account_code}"
            )
        if expected_work_date is not None and str(row["work_date"]) > expected_work_date.isoformat():
            raise ValueError(
                f"RUN_WORK_DATE_MISMATCH:run={run_id}:run_date={row['work_date']}:requested={expected_work_date.isoformat()}"
            )

    def _get_account_id(self, account_code: str) -> int:
        with self.db.read_connection() as conn:
            row = conn.execute(
                "SELECT account_id FROM accounts WHERE account_code = ?",
                (account_code,),
            ).fetchone()
            if row is None:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            return int(row["account_id"])

    def _load_rows_from_csv(self, csv_path: str | Path) -> list[dict[str, Any]]:
        p = Path(csv_path)
        return parse_hanjin_result_file_bytes(p.name, p.read_bytes())

    def import_hanjin_results(
        self,
        run_id: int,
        rows_or_csv_path: Sequence[dict[str, Any]] | str | Path,
        *,
        expected_revision_no: Optional[int] = None,
    ) -> InvoiceImportResult:
        """Import Hanjin invoice results with strict (run_id, revision_no, delivery_key, box_seq) matching."""
        if isinstance(rows_or_csv_path, (str, Path)):
            source_path = str(rows_or_csv_path)
            raw_rows = self._load_rows_from_csv(rows_or_csv_path)
        else:
            source_path = None
            raw_rows = [_normalize_hanjin_row(dict(r)) for r in rows_or_csv_path]

        def _op(conn: sqlite3.Connection) -> InvoiceImportResult:
            now = utc_now_iso()
            max_rev_row = conn.execute(
                "SELECT COALESCE(MAX(revision_no), 1) AS max_rev FROM run_deliveries WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            current_rev = int(max_rev_row["max_rev"]) if max_rev_row is not None else 1
            target_rev = expected_revision_no if expected_revision_no is not None else current_rev

            # Load active frozen boxes in target Run
            box_rows = conn.execute(
                """
                SELECT fb.frozen_box_id, fb.run_delivery_id, rd.delivery_key, fb.box_seq
                FROM frozen_boxes fb
                JOIN run_deliveries rd ON fb.run_delivery_id = rd.run_delivery_id
                WHERE fb.run_id = ? AND fb.is_active = 1 AND rd.current_status != 'REVISED_CANCELLED'
                """,
                (run_id,),
            ).fetchall()
            active_boxes: dict[tuple[str, int], tuple[int, int]] = {
                (str(r["delivery_key"]), int(r["box_seq"])): (int(r["frozen_box_id"]), int(r["run_delivery_id"]))
                for r in box_rows
            }
            active_boxes_by_id: dict[int, tuple[str, int, int]] = {
                int(r["frozen_box_id"]): (str(r["delivery_key"]), int(r["box_seq"]), int(r["run_delivery_id"]))
                for r in box_rows
            }

            existing_tracking: dict[str, int] = {
                str(r["tracking_no"]): int(r["frozen_box_id"])
                for r in conn.execute("SELECT tracking_no, frozen_box_id FROM box_invoices WHERE is_active = 1").fetchall()
            }
            # Protect deliveries whose invoice registration is already finalized OR pending reconcile (P2-B)
            finalized_locked_ids: set[int] = {
                int(r["run_delivery_id"])
                for r in conn.execute(
                    """
                    SELECT run_delivery_id FROM run_deliveries
                    WHERE run_id = ? AND current_status IN ('INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH')
                    UNION
                    SELECT run_delivery_id FROM shipment_history
                    WHERE run_id = ? AND run_delivery_id IS NOT NULL
                    UNION
                    SELECT rd.run_delivery_id
                    FROM external_actions ea
                    JOIN run_deliveries rd
                      ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                    WHERE ea.run_id = ?
                      AND ea.action_type = 'INVOICE_REGISTER'
                      AND ea.status IN ('SENT_CONFIRMED', 'EXTERNAL_MANUAL_DISPATCH')
                    """,
                    (run_id, run_id, run_id),
                ).fetchall()
            }
            pending_reconcile_locked_ids: set[int] = {
                int(r["run_delivery_id"])
                for r in conn.execute(
                    """
                    SELECT run_delivery_id FROM run_deliveries
                    WHERE run_id = ? AND current_status = 'INVOICE_UNKNOWN'
                    UNION
                    SELECT rd.run_delivery_id
                    FROM external_actions ea
                    JOIN run_deliveries rd
                      ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                    WHERE ea.run_id = ?
                      AND ea.action_type = 'INVOICE_REGISTER'
                      AND ea.status IN ('INTENT_SAVED', 'UNKNOWN_PENDING_RECONCILE')
                    """,
                    (run_id, run_id),
                ).fetchall()
            }
            locked_delivery_ids: set[int] = finalized_locked_ids | pending_reconcile_locked_ids

            seen_box_ids: set[int] = set()
            seen_tracking: dict[str, int] = {}
            accepted: list[tuple[int, int, str]] = []  # (frozen_box_id, run_delivery_id, tracking_no)
            rejected: list[RejectedImportRow] = []

            for idx, row in enumerate(raw_rows, start=1):
                dkey = str(row.get("delivery_key") or "").strip()
                raw_track = str(row.get("tracking_no") or "").strip()
                try:
                    row_run_id = int(row.get("run_id"))  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    rejected.append(RejectedImportRow(idx, "MISSING_OR_INVALID_RUN_ID", dkey, None, raw_track))
                    continue

                if row_run_id != run_id:
                    rejected.append(RejectedImportRow(idx, f"WRONG_RUN_ID:{row_run_id}", dkey, None, raw_track))
                    continue

                try:
                    row_rev = int(row.get("revision_no"))  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    rejected.append(RejectedImportRow(idx, "MISSING_OR_INVALID_REVISION_NO", dkey, None, raw_track))
                    continue

                if row_rev != target_rev:
                    rejected.append(RejectedImportRow(idx, f"STALE_REVISION:{row_rev}!={target_rev}", dkey, None, raw_track))
                    continue

                if not dkey and row.get("frozen_box_id"):
                    try:
                        fb_lookup = active_boxes_by_id.get(int(row["frozen_box_id"]))
                    except (TypeError, ValueError):
                        fb_lookup = None
                    if fb_lookup is None:
                        rejected.append(RejectedImportRow(idx, "UNKNOWN_OR_INACTIVE_BOX", str(row.get("outbound_key") or ""), None, raw_track))
                        continue
                    dkey, box_seq, rd_id_resolved = fb_lookup
                    box_info = (int(row["frozen_box_id"]), rd_id_resolved)
                else:
                    try:
                        box_seq = int(row.get("box_seq"))  # type: ignore[arg-type]
                    except (TypeError, ValueError):
                        rejected.append(RejectedImportRow(idx, "MISSING_OR_INVALID_BOX_SEQ", dkey, None, raw_track))
                        continue

                    box_info = active_boxes.get((dkey, box_seq))
                    if box_info is None:
                        rejected.append(RejectedImportRow(idx, "UNKNOWN_OR_INACTIVE_BOX", dkey, box_seq, raw_track))
                        continue

                frozen_box_id, run_delivery_id = box_info
                if run_delivery_id in finalized_locked_ids:
                    rejected.append(RejectedImportRow(idx, "ALREADY_REGISTERED_LOCKED", dkey, box_seq, raw_track))
                    continue
                if run_delivery_id in pending_reconcile_locked_ids:
                    rejected.append(RejectedImportRow(idx, "PENDING_RECONCILE_LOCKED", dkey, box_seq, raw_track))
                    continue
                if frozen_box_id in seen_box_ids:
                    rejected.append(RejectedImportRow(idx, "DUPLICATE_BOX_ROW", dkey, box_seq, raw_track))
                    continue

                try:
                    valid_track = validate_tracking_number(raw_track)
                except ValueError as exc:
                    rejected.append(RejectedImportRow(idx, str(exc), dkey, box_seq, raw_track))
                    continue

                if valid_track in seen_tracking:
                    rejected.append(RejectedImportRow(idx, "DUPLICATE_TRACKING_IN_FILE", dkey, box_seq, valid_track))
                    continue
                if valid_track in existing_tracking and existing_tracking[valid_track] != frozen_box_id:
                    rejected.append(RejectedImportRow(idx, "DUPLICATE_TRACKING_IN_DB", dkey, box_seq, valid_track))
                    continue

                seen_box_ids.add(frozen_box_id)
                seen_tracking[valid_track] = frozen_box_id
                accepted.append((frozen_box_id, run_delivery_id, valid_track))

            if accepted and not rejected:
                imp_status = "IMPORTED"
            elif accepted and rejected:
                imp_status = "PARTIAL"
            else:
                imp_status = "REJECTED"

            summary = {
                "matched": len(accepted),
                "rejected": len(rejected),
                "rejected_reasons": [r.reason for r in rejected],
            }
            cur_imp = conn.execute(
                """
                INSERT INTO invoice_imports (
                    run_id, revision_no, source_path, matched_box_count,
                    rejected_row_count, status, summary_json, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, target_rev, source_path, len(accepted), len(rejected), imp_status, canonical_json(summary), now),
            )
            import_id = int(cur_imp.lastrowid)

            for frozen_box_id, run_delivery_id, valid_track in accepted:
                conn.execute(
                    """
                    INSERT INTO box_invoices (frozen_box_id, run_id, run_delivery_id, import_id, tracking_no, is_active, created_at_utc)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                    ON CONFLICT(frozen_box_id) DO UPDATE SET
                        import_id = excluded.import_id,
                        tracking_no = excluded.tracking_no,
                        is_active = 1,
                        created_at_utc = excluded.created_at_utc
                    """,
                    (frozen_box_id, run_id, run_delivery_id, import_id, valid_track, now),
                )

            # Determine which pending (unlocked) deliveries have ALL active physical boxes matched vs incomplete
            deliv_counts = conn.execute(
                """
                SELECT rd.run_delivery_id,
                       rd.delivery_key,
                       COUNT(fb.frozen_box_id) AS total_boxes,
                       COUNT(bi.box_invoice_id) AS matched_boxes
                FROM run_deliveries rd
                JOIN frozen_boxes fb ON fb.run_delivery_id = rd.run_delivery_id AND fb.is_active = 1
                LEFT JOIN box_invoices bi ON bi.frozen_box_id = fb.frozen_box_id AND bi.is_active = 1
                WHERE rd.run_id = ? AND rd.current_status != 'REVISED_CANCELLED'
                GROUP BY rd.run_delivery_id, rd.delivery_key
                ORDER BY rd.delivery_key
                """,
                (run_id,),
            ).fetchall()
            ready: list[str] = []
            incomplete: list[str] = []
            for dc in deliv_counts:
                if int(dc["run_delivery_id"]) in locked_delivery_ids:
                    continue
                if int(dc["matched_boxes"]) == int(dc["total_boxes"]) and int(dc["total_boxes"]) > 0:
                    ready.append(str(dc["delivery_key"]))
                else:
                    incomplete.append(str(dc["delivery_key"]))

            return InvoiceImportResult(
                import_id=import_id,
                run_id=run_id,
                revision_no=target_rev,
                status=imp_status,
                matched_box_count=len(accepted),
                rejected_rows=tuple(rejected),
                ready_delivery_keys=tuple(ready),
                incomplete_delivery_keys=tuple(incomplete),
            )

        return self.db.execute_write_with_retry(_op).value

    def _record_shipment_history_in_tx(
        self,
        conn: sqlite3.Connection,
        *,
        run_id: int,
        delivery_key: str,
        representative_tracking_no: str,
        dispatch_source: str,
        actual_handover_at_utc: Optional[str] = None,
    ) -> int:
        """Write immutable shipment_history + shipment_item_lines from frozen boxes (idempotent per run_delivery_id)."""
        now = utc_now_iso()
        rd = conn.execute(
            """
            SELECT run_delivery_id, account_id, external_order_id
            FROM run_deliveries
            WHERE run_id = ? AND delivery_key = ?
            """,
            (run_id, delivery_key),
        ).fetchone()
        if rd is None:
            raise ValueError(f"UNKNOWN_RUN_DELIVERY:{run_id}:{delivery_key}")
        rd_id = int(rd["run_delivery_id"])

        existing = conn.execute(
            "SELECT shipment_id FROM shipment_history WHERE run_delivery_id = ?",
            (rd_id,),
        ).fetchone()
        if existing is not None:
            return int(existing["shipment_id"])

        boxes = conn.execute(
            """
            SELECT item_id, pack_qty, invoice_name, checklist_name
            FROM frozen_boxes
            WHERE run_delivery_id = ? AND is_active = 1
            ORDER BY box_seq
            """,
            (rd_id,),
        ).fetchall()
        total_boxes = len(boxes)
        if total_boxes <= 0:
            raise ValueError(f"NO_ACTIVE_FROZEN_BOXES:{run_id}:{delivery_key}")

        cur_sh = conn.execute(
            """
            INSERT INTO shipment_history (
                account_id, run_id, run_delivery_id, external_order_id, delivery_key,
                representative_tracking_no, box_count, dispatch_source,
                registered_at_utc, actual_handover_at_utc, carrier_status, created_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                int(rd["account_id"]),
                run_id,
                rd_id,
                str(rd["external_order_id"]),
                delivery_key,
                representative_tracking_no,
                total_boxes,
                dispatch_source,
                now,
                actual_handover_at_utc,
                now,
            ),
        )
        shipment_id = int(cur_sh.lastrowid)

        # Aggregate actual item shipped quantities independent of physical box count (§5)
        by_item: dict[int, list[Any]] = {}
        for b in boxes:
            iid = int(b["item_id"])
            if iid not in by_item:
                by_item[iid] = [str(b["invoice_name"]), str(b["checklist_name"]), 0, 0]
            by_item[iid][2] += int(b["pack_qty"])
            by_item[iid][3] += 1

        for iid, (inv_name, chk_name, qty, b_cnt) in sorted(by_item.items()):
            conn.execute(
                """
                INSERT INTO shipment_item_lines (
                    shipment_id, item_id, invoice_name, checklist_name, shipped_qty, box_count_for_item
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (shipment_id, iid, inv_name, chk_name, qty, b_cnt),
            )
        return shipment_id

    def _get_account_info(self, conn: sqlite3.Connection, account_id: int) -> str:
        row = conn.execute(
            """
            SELECT c.channel_prefix
            FROM accounts a
            JOIN channels c ON a.channel_id = c.channel_id
            WHERE a.account_id = ?
            """,
            (account_id,),
        ).fetchone()
        return str(row["channel_prefix"]).upper() if row is not None else ""

    def _load_account_order_docs_batch(
        self,
        conn: sqlite3.Connection,
        account_id: int,
        target_oids: Sequence[str],
        target_dkeys: Sequence[str],
    ) -> tuple[bool, dict[str, str], dict[str, list[str]]]:
        """N-05 / R3-11: Load order docs ONCE per Run batch with O(M) structured delivery-key indexing."""
        has_any = conn.execute(
            "SELECT 1 FROM orders WHERE account_id = ? LIMIT 1",
            (account_id,),
        ).fetchone() is not None
        if not has_any:
            return False, {}, {}

        clean_oids = list(dict.fromkeys(str(o).strip() for o in target_oids if str(o).strip()))
        dkey_set = {str(d).strip() for d in target_dkeys if str(d).strip()}

        raw_by_oid: dict[str, str] = {}
        dkey_to_oids: dict[str, list[str]] = {}
        if clean_oids or dkey_set:
            rows = conn.execute(
                "SELECT external_order_id, latest_doc_json FROM orders WHERE account_id = ?",
                (account_id,),
            ).fetchall()
            oid_set = set(clean_oids)
            for r in rows:
                oid = str(r["external_order_id"])
                raw_json = str(r["latest_doc_json"] or "")
                matched = oid in oid_set
                if dkey_set:
                    try:
                        doc = json.loads(raw_json)
                    except Exception:
                        doc = None
                    if isinstance(doc, dict):
                        doc_dks: set[str] = set()
                        for k in ("shipmentBoxId", "dlvNo", "productOrderId"):
                            v = str(doc.get(k) or "").strip()
                            if v:
                                doc_dks.add(v)
                        ships = doc.get("shipments")
                        if isinstance(ships, list):
                            for sh in ships:
                                if isinstance(sh, dict):
                                    for k in ("shipmentBoxId", "dlvNo", "productOrderId"):
                                        v = str(sh.get(k) or "").strip()
                                        if v:
                                            doc_dks.add(v)
                        pos = doc.get("productOrders")
                        if isinstance(pos, list):
                            for po in pos:
                                if isinstance(po, dict):
                                    v = str(po.get("productOrderId") or "").strip()
                                    if v:
                                        doc_dks.add(v)
                        for dk in doc_dks & dkey_set:
                            matched = True
                            dkey_to_oids.setdefault(dk, [])
                            if oid not in dkey_to_oids[dk]:
                                dkey_to_oids[dk].append(oid)
                if matched:
                    raw_by_oid[oid] = raw_json
        return True, raw_by_oid, dkey_to_oids

    def _check_post_freeze_claim_block(
        self,
        *,
        channel_prefix: str,
        external_order_id: str,
        delivery_key: str,
        plan_snapshot_json: Optional[str],
        has_account_orders: bool,
        raw_by_oid: dict[str, str],
        dkey_to_oids: dict[str, list[str]],
    ) -> Optional[str]:
        """F-03 / N-02 / N-03 / R3-02 / R3-05 / C07: Delivery-scoped post-freeze claim & quantity verification."""
        from .packing_service import (
            ACTIVE_CLAIM_STATUSES,
            _extract_deliveries_from_order_doc,
            compute_effective_line_qtys,
        )

        ch_u = (channel_prefix or "").upper()
        bundled_oids: list[str] = []
        frozen_line_qtys: Optional[tuple[tuple[str, int], ...]] = None
        is_real_frozen_snapshot = False
        raw_snap = (plan_snapshot_json or "").strip()
        if raw_snap:
            try:
                snap = json.loads(raw_snap)
            except Exception:
                # R3-05: Corrupt freeze snapshot MUST fail closed rather than silently skipping qty checks!
                return "POST_FREEZE_SNAPSHOT_CORRUPT"
            if not isinstance(snap, dict):
                return "POST_FREEZE_SNAPSHOT_CORRUPT"
            if isinstance(snap.get("bundled_order_ids"), list) and snap["bundled_order_ids"]:
                bundled_oids = [str(x).strip() for x in snap["bundled_order_ids"] if str(x).strip()]
                is_real_frozen_snapshot = True
            if isinstance(snap.get("frozen_line_qtys"), list) and len(snap["frozen_line_qtys"]) > 0:
                frozen_line_qtys = tuple(
                    sorted(
                        (str(pair[0]), int(pair[1]))
                        for pair in snap["frozen_line_qtys"]
                        if isinstance(pair, (list, tuple)) and len(pair) == 2
                    )
                )
                is_real_frozen_snapshot = True
            if isinstance(snap.get("runs"), list) and len(snap["runs"]) > 0:
                is_real_frozen_snapshot = True

        if not bundled_oids and external_order_id:
            bundled_oids = [external_order_id]

        # R3-02: Never bypass safety checks when orders=0 for ST or any real frozen snapshot!
        # Only allow empty-orders passthrough for minimal non-ST synthetic fixtures without snapshot data.
        if not has_account_orders:
            if ch_u in ("ST", "CF") or is_real_frozen_snapshot:
                return f"POST_FREEZE_ORDER_DOC_MISSING:{bundled_oids[0] if bundled_oids else delivery_key}"
            return None

        # F-03: Fail closed if ANY frozen order doc is missing or unreadable!
        for oid in bundled_oids:
            if oid not in raw_by_oid:
                return f"POST_FREEZE_ORDER_DOC_MISSING:{oid}"

        target_oids = list(dict.fromkeys([*bundled_oids, *dkey_to_oids.get(delivery_key, ())]))
        cancel_blocking_statuses = frozenset(
            {
                "CANCELED",
                "CANCELLED",
                "CANCEL",
                "CANCEL_DONE",
                "RETURNED",
                "RETURN",
                "RETURN_DONE",
                "RETURNS_COMPLETED",
                "CLAIM_ONLY_EXCLUDED",
            }
        )

        matched_any_for_dkey = False
        all_current_items: list[dict[str, Any]] = []
        for ext_oid in target_oids:
            raw_txt = raw_by_oid.get(ext_oid)
            if raw_txt is None:
                return f"POST_FREEZE_ORDER_DOC_MISSING:{ext_oid}"
            try:
                doc = json.loads(raw_txt or "")
            except Exception:
                return f"POST_FREEZE_ORDER_DOC_CORRUPT:{ext_oid}"
            if not isinstance(doc, dict):
                return f"POST_FREEZE_ORDER_DOC_CORRUPT:{ext_oid}"

            for dk, st, clm, items in _extract_deliveries_from_order_doc(channel_prefix, ext_oid, doc):
                if dk != delivery_key:
                    continue
                matched_any_for_dkey = True
                if clm and clm in ACTIVE_CLAIM_STATUSES:
                    return f"POST_FREEZE_ACTIVE_CLAIM:{clm}"
                if st in ACTIVE_CLAIM_STATUSES or st in ("REAPPROVAL_WAITING", "MIXED_STATUS_HOLD") or st.startswith("UNKNOWN_STAT_"):
                    return f"POST_FREEZE_ACTIVE_CLAIM:{st}"
                if st in cancel_blocking_statuses:
                    return f"POST_FREEZE_CANCELLED:{st}"
                if ch_u == "CF" and st not in ("PAYED", "PREPARING", "N10", "N20"):
                    # P0-03: Block Cafe24 N21(SHIPPING_STANDBY), N22(SHIPPING_HOLD), N30+(DELIVERING/DELIVERED),
                    # and PAYMENT_WAITING from blind POST /shipments after freeze.
                    return f"POST_FREEZE_DISPATCH_BLOCKED_STATUS:{st or 'EMPTY'}"
                all_current_items.extend(items)

        if not matched_any_for_dkey:
            return "POST_FREEZE_DELIVERY_NOT_FOUND_IN_ORDERS"

        # N-02 / R3-05: Compare current delivery-scoped effective line quantities against freeze-time snapshot!
        if frozen_line_qtys is not None:
            current_line_qtys = compute_effective_line_qtys(all_current_items)
            if current_line_qtys != frozen_line_qtys:
                return "POST_FREEZE_QTY_CHANGED_REVISION_REQUIRED"
        elif ch_u in ("ST", "CF") or is_real_frozen_snapshot:
            # R3-05: Legacy snapshot lacking frozen_line_qtys cannot verify post-freeze partial cancel!
            return "POST_FREEZE_LEGACY_SNAPSHOT_QTY_UNVERIFIABLE"
        return None

    def register_invoices_for_run(
        self,
        account_code: str,
        work_date: date,
        run_id: int,
        *,
        register_fn: Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult],
        delivery_keys: Optional[Sequence[str]] = None,
    ) -> InvoiceBatchOutcome:
        """Select representative tracking per complete delivery, save intents atomically, and register outside DB lock."""
        account_id = self._get_account_id(account_code)
        filter_set = set(delivery_keys) if delivery_keys is not None else None

        claim_blocked_notices: list[tuple[str, str]] = []
        pending_intent_skipped: list[str] = []
        with self.db.read_connection() as conn:
            self._assert_run_owner(conn, run_id, account_code, account_id, expected_work_date=work_date)
            ch_prefix = self._get_account_info(conn, account_id)
            delivs = conn.execute(
                """
                SELECT run_delivery_id, external_order_id, delivery_key, current_status, plan_snapshot_json
                FROM run_deliveries
                WHERE run_id = ? AND account_id = ? AND current_status IN ('CONFIRMED', 'FROZEN')
                ORDER BY run_delivery_id
                """,
                (run_id, account_id),
            ).fetchall()
            # P2-C: Exclude deliveries that already have an INVOICE_REGISTER external_action (e.g. crash-remnant
            # INTENT_SAVED or UNKNOWN_PENDING_RECONCILE) so a single interrupted delivery NEVER causes a UNIQUE
            # constraint crash that blocks independent healthy deliveries in the same Run!
            existing_inv_action_dkeys: set[str] = {
                str(r["delivery_key"])
                for r in conn.execute(
                    """
                    SELECT DISTINCT delivery_key
                    FROM external_actions
                    WHERE run_id = ? AND account_id = ? AND action_type = 'INVOICE_REGISTER'
                    """,
                    (run_id, account_id),
                ).fetchall()
            }

            target_oids_batch: list[str] = []
            target_dkeys_batch: list[str] = []
            for d in delivs:
                dk = str(d["delivery_key"])
                if filter_set is not None and dk not in filter_set:
                    continue
                target_dkeys_batch.append(dk)
                target_oids_batch.append(str(d["external_order_id"]))
                try:
                    sn = json.loads(d["plan_snapshot_json"] or "{}")
                    if isinstance(sn, dict) and isinstance(sn.get("bundled_order_ids"), list):
                        target_oids_batch.extend(str(x) for x in sn["bundled_order_ids"])
                except Exception:
                    pass
            has_acc_orders, raw_by_oid, dkey_to_oids = self._load_account_order_docs_batch(
                conn, account_id, target_oids_batch, target_dkeys_batch
            )

            ready_targets: list[tuple[int, str, str, str, list[str]]] = []
            incomplete: list[str] = []
            for d in delivs:
                dkey = str(d["delivery_key"])
                if filter_set is not None and dkey not in filter_set:
                    continue
                if dkey in existing_inv_action_dkeys:
                    incomplete.append(dkey)
                    pending_intent_skipped.append(dkey)
                    continue
                claim_block = self._check_post_freeze_claim_block(
                    channel_prefix=ch_prefix,
                    external_order_id=str(d["external_order_id"]),
                    delivery_key=dkey,
                    plan_snapshot_json=str(d["plan_snapshot_json"] or ""),
                    has_account_orders=has_acc_orders,
                    raw_by_oid=raw_by_oid,
                    dkey_to_oids=dkey_to_oids,
                )
                if claim_block is not None:
                    incomplete.append(dkey)
                    claim_blocked_notices.append((dkey, claim_block))
                    continue
                rd_id = int(d["run_delivery_id"])
                brows = conn.execute(
                    """
                    SELECT fb.frozen_box_id, bi.tracking_no
                    FROM frozen_boxes fb
                    LEFT JOIN box_invoices bi ON bi.frozen_box_id = fb.frozen_box_id AND bi.is_active = 1
                    WHERE fb.run_delivery_id = ? AND fb.is_active = 1
                    ORDER BY fb.box_seq
                    """,
                    (rd_id,),
                ).fetchall()
                if not brows or any(r["tracking_no"] is None for r in brows):
                    incomplete.append(dkey)
                    continue
                all_tracks = [str(r["tracking_no"]) for r in brows]
                rep_track = select_representative_tracking_number(all_tracks)
                ready_targets.append((rd_id, str(d["external_order_id"]), dkey, rep_track, all_tracks))

        for pend_dk in pending_intent_skipped:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="INVOICE",
                account_code=account_code,
                message_ko=f"[{account_code}] 배송 {pend_dk} 일반 송장등록 건너뜀 — 기존 미확정 송장등록 이력이 남아 있습니다.",
                next_action_ko="중복 등록을 막기 위해 '송장 상태 재확인 및 재개' 기능으로 실제 등록 여부를 먼저 확인하세요.",
                details={"run_id": run_id, "delivery_key": pend_dk, "reason": "EXISTING_INVOICE_ACTION"},
            )

        for blk_dk, blk_reason in claim_blocked_notices:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="INVOICE",
                account_code=account_code,
                message_ko=f"[{account_code}] 배송 {blk_dk} 송장등록 차단 — 동결 이후 클레임·취소 변경이 감지되었습니다({blk_reason}).",
                next_action_ko="판매자센터에서 취소/클레임 상태를 확인하고 필요 시 해당 마감 건을 취소·재포장하세요.",
                details={"run_id": run_id, "delivery_key": blk_dk, "reason": blk_reason},
            )

        if not ready_targets:
            return InvoiceBatchOutcome(
                account_code=account_code,
                run_id=run_id,
                work=None,
                status="NOOP",
                registered_count=0,
                failed_count=0,
                unknown_count=0,
                skipped_incomplete=tuple(incomplete),
            )

        session = self.allocator.open_or_get_session(account_code, work_date)
        work = self.allocator.allocate_work(
            account_code, work_date, WorkKind.P, session_id=session.session_id
        )

        # Save INVOICE_REGISTER intents atomically before calling external API
        def _save_intents(conn: sqlite3.Connection) -> list[tuple[int, str, str, dict[str, Any]]]:
            now = utc_now_iso()
            out: list[tuple[int, str, str, dict[str, Any]]] = []
            for _rd_id, ext_oid, dkey, rep_track, all_tracks in ready_targets:
                lkey = f"INVOICE:{account_code}:{run_id}:{dkey}"
                payload = {
                    "account_code": account_code,
                    "external_order_id": ext_oid,
                    "delivery_key": dkey,
                    "run_id": run_id,
                    "representative_tracking_no": rep_track,
                    "all_box_tracking_nos": all_tracks,
                }
                cur = conn.execute(
                    """
                    INSERT INTO external_actions (
                        account_id, work_id, run_id, delivery_key, action_type,
                        logical_key, intent_payload_json, status, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, ?, 'INVOICE_REGISTER', ?, ?, 'INTENT_SAVED', ?, ?)
                    """,
                    (account_id, work.work_id, run_id, dkey, lkey, canonical_json(payload), now, now),
                )
                out.append((int(cur.lastrowid), dkey, rep_track, payload))
            return out

        intents = self.db.execute_write_with_retry(_save_intents).value
        return self._execute_invoice_intents(
            account_code=account_code,
            run_id=run_id,
            work=work,
            intents=intents,
            register_fn=register_fn,
            skipped_incomplete=tuple(incomplete),
        )

    def _execute_invoice_intents(
        self,
        *,
        account_code: str,
        run_id: int,
        work: WorkAllocation,
        intents: list[tuple[int, str, str, dict[str, Any]]],
        register_fn: Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult],
        skipped_incomplete: tuple[str, ...],
        is_resume: bool = False,
    ) -> InvoiceBatchOutcome:
        t0 = time.monotonic()
        total = len(intents)
        action_ko = "송장등록 재개" if is_resume else "송장등록"
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="INVOICE",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=f"[{account_code}] {work.work_code} {action_ko} 시작 (Run #{run_id}, 대상 {total}건)",
        )
        registered = 0
        failed = 0
        unknown = 0
        step = 1 if total <= 10 else 10

        for idx, (action_id, dkey, rep_track, payload) in enumerate(intents, 1):
            # F-04 / R3-06: Before ANY retry external call, atomically claim FAILED -> INTENT_SAVED
            # ONLY if rowcount == 1 AND delivery is NOT REVISED_CANCELLED (prevents concurrent double-send!).
            if is_resume:
                def _claim_inv_retry_inflight(conn: sqlite3.Connection, aid=action_id) -> bool:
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

                if not self.db.execute_write_with_retry(_claim_inv_retry_inflight).value:
                    continue

            # Execute external registration OUTSIDE DB write lock (§5, §6)
            res = register_fn(dkey, rep_track, payload)
            if res.outcome == "REGISTERED":
                registered += 1
                act_st, rd_st = "SENT_CONFIRMED", "INVOICE_REGISTERED"
            elif res.outcome == "UNKNOWN":
                unknown += 1
                act_st, rd_st = "UNKNOWN_PENDING_RECONCILE", "INVOICE_UNKNOWN"
            else:
                failed += 1
                act_st, rd_st = "FAILED", "INVOICE_FAILED"

            def _record(
                conn: sqlite3.Connection,
                aid=action_id,
                dk=dkey,
                rt=rep_track,
                ast=act_st,
                rst=rd_st,
                det=res.detail,
                ho=res.actual_handover_at_utc,
                rpl=res.response_payload,
                outcome_val=res.outcome,
            ) -> None:
                now = utc_now_iso()
                conn.execute(
                    "UPDATE external_actions SET status = ?, response_summary = ?, updated_at_utc = ? WHERE action_id = ?",
                    (ast, det, now, aid),
                )
                conn.execute(
                    "UPDATE run_deliveries SET current_status = ?, updated_at_utc = ? WHERE run_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'",
                    (rst, now, run_id, dk),
                )
                if ast == "SENT_CONFIRMED":
                    self._record_shipment_history_in_tx(
                        conn,
                        run_id=run_id,
                        delivery_key=dk,
                        representative_tracking_no=rt,
                        dispatch_source="BATCH_REGISTERED",
                        actual_handover_at_utc=ho,
                    )
                if rpl is not None:
                    # P1-F: Persist full write response business fields into api_business_results (D08)
                    biz_obj = {
                        "action_id": aid,
                        "run_id": run_id,
                        "delivery_key": dk,
                        "representative_tracking_no": rt,
                        "outcome": outcome_val,
                        "detail": det,
                        "response": rpl,
                    }
                    biz_json = canonical_json(biz_obj)
                    biz_sha = sha256_canonical(biz_obj)
                    r_kind = "BATCH_RESULT" if outcome_val == "REGISTERED" else "ERROR"
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO api_business_results (
                            account_id, work_id, attempt_exec_id, operation_name,
                            result_kind, scope_json, payload_json, payload_sha256, recorded_at_utc
                        ) VALUES (
                            (SELECT account_id FROM external_actions WHERE action_id = ?),
                            ?, ?, 'INVOICE_REGISTER', ?, ?, ?, ?, ?
                        )
                        """,
                        (
                            aid,
                            work.work_id,
                            work.attempt_exec_id,
                            r_kind,
                            canonical_json({"run_id": run_id, "delivery_key": dk}),
                            biz_json,
                            biz_sha,
                            now,
                        ),
                    )

            self.db.execute_write_with_retry(_record)
            if res.outcome != "REGISTERED":
                cause_ko, next_ko, auto_rec = explain_error_ko(f"{res.outcome}_{res.detail}")
                if res.outcome == "UNKNOWN":
                    msg_ko = f"[{account_code}] 송장등록 결과 미확인 — {cause_ko} 해당 배송의 송장등록을 보류했습니다."
                    next_ko = "임의로 재전송하지 말고 '송장 상태 재확인 및 재개' 기능을 실행하세요."
                else:
                    msg_ko = f"[{account_code}] 송장등록 실패 — {cause_ko}"
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="INVOICE",
                    account_code=account_code,
                    work_code=work.work_code,
                    execution_code=work.execution_code,
                    message_ko=msg_ko,
                    next_action_ko=next_ko,
                    details={
                        "outcome": res.outcome,
                        "delivery_key": dkey,
                        "technical_detail": res.detail,
                        "auto_recoverable": auto_rec,
                    },
                )
            if idx == 1 or idx % step == 0 or idx == total:
                self.logger.emit(
                    level="INFO",
                    category="GENERAL",
                    phase="INVOICE",
                    account_code=account_code,
                    work_code=work.work_code,
                    execution_code=work.execution_code,
                    message_ko=(
                        f"[{account_code}] {work.work_code} {action_ko} 진행 중 "
                        f"({idx}/{total}건 — 성공 {registered}, 실패 {failed}, 미확정 {unknown})"
                    ),
                )

        if failed == 0 and unknown == 0:
            overall = "SUCCESS"
        elif registered > 0:
            overall = "PARTIAL"
        else:
            overall = "FAILED"

        elapsed = time.monotonic() - t0
        self.allocator.finish_execution(work.execution_code, overall)
        self.logger.emit(
            level="INFO" if overall == "SUCCESS" else "WARNING",
            category="GENERAL" if overall == "SUCCESS" else "IMPORTANT_NOTICE",
            phase="SUMMARY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=(
                f"[{account_code}] {work.work_code} {action_ko} {status_label_ko(overall)} — "
                f"성공 {registered}건, 실패 {failed}건, 미확정 {unknown}건 (소요 {elapsed:.1f}초)"
            ),
            next_action_ko=(
                None
                if overall == "SUCCESS"
                else "미확정·실패 건은 '송장 상태 재확인 및 재개' 기능으로 확인 후 처리하세요."
            ),
            details={"status": overall, "run_id": run_id, "registered": registered, "failed": failed, "unknown": unknown},
        )
        return InvoiceBatchOutcome(
            account_code=account_code,
            run_id=run_id,
            work=work,
            status=overall,
            registered_count=registered,
            failed_count=failed,
            unknown_count=unknown,
            skipped_incomplete=skipped_incomplete,
        )

    def resume_invoice_registration(
        self,
        account_code: str,
        run_id: int,
        *,
        register_fn: Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult],
    ) -> InvoiceBatchOutcome:
        """Resume ONLY FAILED/INTENT_SAVED invoice registrations under the same work_code (E02+).

        Never resends SENT_CONFIRMED, UNKNOWN_PENDING_RECONCILE, or EXTERNAL_MANUAL_DISPATCH (C14).
        """
        account_id = self._get_account_id(account_code)
        claim_blocked: list[tuple[str, str]] = []
        intents: list[tuple[int, str, str, dict[str, Any]]] = []
        first_work_code: Optional[str] = None
        with self.db.read_connection() as conn:
            self._assert_run_owner(conn, run_id, account_code, account_id)
            ch_prefix = self._get_account_info(conn, account_id)
            # F-04 / N-04: Resume ONLY verified FAILED actions whose delivery is NOT REVISED_CANCELLED
            # and still has active frozen boxes.
            act_rows = conn.execute(
                """
                SELECT ea.action_id, ea.delivery_key, ea.intent_payload_json, we.work_code,
                       rd.run_delivery_id, rd.external_order_id, rd.plan_snapshot_json
                FROM external_actions ea
                JOIN work_executions we ON ea.work_id = we.work_id
                JOIN run_deliveries rd ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                WHERE ea.run_id = ?
                  AND ea.account_id = ?
                  AND ea.action_type = 'INVOICE_REGISTER'
                  AND ea.status = 'FAILED'
                  AND rd.current_status != 'REVISED_CANCELLED'
                  AND EXISTS (
                      SELECT 1 FROM frozen_boxes fb
                      WHERE fb.run_delivery_id = rd.run_delivery_id AND fb.is_active = 1
                  )
                ORDER BY ea.action_id
                """,
                (run_id, account_id),
            ).fetchall()
            res_oids: list[str] = []
            res_dkeys: list[str] = []
            for a in act_rows:
                pl = json.loads(a["intent_payload_json"])
                res_dkeys.append(str(a["delivery_key"]))
                res_oids.append(str(a["external_order_id"] or pl.get("external_order_id") or ""))
                try:
                    sn = json.loads(a["plan_snapshot_json"] or "{}")
                    if isinstance(sn, dict) and isinstance(sn.get("bundled_order_ids"), list):
                        res_oids.extend(str(x) for x in sn["bundled_order_ids"])
                except Exception:
                    pass
            has_acc_orders, raw_by_oid, dkey_to_oids = self._load_account_order_docs_batch(
                conn, account_id, res_oids, res_dkeys
            )
            incomplete_resume: list[str] = []
            corrected_intents: list[tuple[int, str, str, str, dict[str, Any]]] = []
            for a in act_rows:
                payload = json.loads(a["intent_payload_json"])
                dkey = str(a["delivery_key"])
                rd_id = int(a["run_delivery_id"])
                ext_oid = str(a["external_order_id"] or payload.get("external_order_id") or "")
                claim_block = self._check_post_freeze_claim_block(
                    channel_prefix=ch_prefix,
                    external_order_id=ext_oid,
                    delivery_key=dkey,
                    plan_snapshot_json=str(a["plan_snapshot_json"] or ""),
                    has_account_orders=has_acc_orders,
                    raw_by_oid=raw_by_oid,
                    dkey_to_oids=dkey_to_oids,
                )
                if claim_block is not None:
                    claim_blocked.append((dkey, claim_block))
                    continue

                # R3-P0-04: Verify current active box_invoices match stored intent before resuming.
                # If staff re-imported a corrected Hanjin tracking number after INVOICE_FAILED,
                # synchronize intent_payload_json atomically to the active box_invoices so the stale
                # tracking number is NEVER re-sent!
                box_rows = conn.execute(
                    """
                    SELECT fb.box_seq, bi.tracking_no
                    FROM frozen_boxes fb
                    LEFT JOIN box_invoices bi
                      ON bi.frozen_box_id = fb.frozen_box_id AND bi.is_active = 1
                    WHERE fb.run_delivery_id = ? AND fb.is_active = 1
                    ORDER BY fb.box_seq ASC
                    """,
                    (rd_id,),
                ).fetchall()
                if not box_rows or any(not str(br["tracking_no"] or "").strip() for br in box_rows):
                    incomplete_resume.append(dkey)
                    continue
                active_tracks = [str(br["tracking_no"]).strip() for br in box_rows]
                active_rep = select_representative_tracking_number(active_tracks)
                old_rep = str(payload.get("representative_tracking_no") or "").strip()
                old_all = [str(t).strip() for t in (payload.get("all_box_tracking_nos") or []) if str(t).strip()]
                if active_rep != old_rep or active_tracks != old_all:
                    updated_payload = dict(payload)
                    updated_payload["representative_tracking_no"] = active_rep
                    updated_payload["all_box_tracking_nos"] = active_tracks
                    if old_rep and old_rep != active_rep:
                        updated_payload["corrected_from_tracking_no"] = old_rep
                    payload = updated_payload
                    corrected_intents.append((int(a["action_id"]), dkey, old_rep, active_rep, payload))

                if first_work_code is None:
                    first_work_code = str(a["work_code"])
                intents.append(
                    (int(a["action_id"]), dkey, active_rep, payload)
                )

        if corrected_intents:
            def _sync_corrected_intents(conn: sqlite3.Connection) -> None:
                now = utc_now_iso()
                for act_id_c, _dk_c, _old_t, _new_t, pl_c in corrected_intents:
                    conn.execute(
                        """
                        UPDATE external_actions
                        SET intent_payload_json = ?, updated_at_utc = ?
                        WHERE action_id = ? AND status = 'FAILED'
                        """,
                        (canonical_json(pl_c), now, act_id_c),
                    )

            self.db.execute_write_with_retry(_sync_corrected_intents)
            for _act_id_c, dk_c, old_t, new_t, _pl_c in corrected_intents:
                self.logger.emit(
                    level="INFO",
                    category="IMPORTANT_NOTICE",
                    phase="INVOICE",
                    account_code=account_code,
                    message_ko=f"[{account_code}] 배송 {dk_c} 실패 후 정정된 최신 송장번호({new_t}, 기존 {old_t})로 재등록을 진행합니다.",
                    details={"run_id": run_id, "delivery_key": dk_c, "old_tracking_no": old_t, "new_tracking_no": new_t},
                )

        for inc_dk in incomplete_resume:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="INVOICE",
                account_code=account_code,
                message_ko=f"[{account_code}] 배송 {inc_dk} 송장등록 재개 보류 — 활성 박스 중 송장번호가 누락된 박스가 있습니다.",
                next_action_ko="한진 엑셀 결과를 다시 가져와 모든 활성 박스의 송장을 반영한 뒤 재개하세요.",
                details={"run_id": run_id, "delivery_key": inc_dk},
            )

        for blk_dk, blk_reason in claim_blocked:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="INVOICE",
                account_code=account_code,
                message_ko=f"[{account_code}] 배송 {blk_dk} 송장등록 재개 차단 — 동결 이후 클레임·취소 변경이 감지되었습니다({blk_reason}).",
                next_action_ko="판매자센터에서 취소/클레임 상태를 확인하고 필요 시 해당 마감 건을 취소·재포장하세요.",
                details={"run_id": run_id, "delivery_key": blk_dk, "reason": blk_reason},
            )

        skipped_all = tuple([dk for dk, _ in claim_blocked] + incomplete_resume)
        if not intents:
            return InvoiceBatchOutcome(
                account_code=account_code,
                run_id=run_id,
                work=None,
                status="NOOP",
                registered_count=0,
                failed_count=0,
                unknown_count=0,
                skipped_incomplete=skipped_all,
            )

        assert first_work_code is not None
        work = self.allocator.allocate_retry_execution(first_work_code)
        return self._execute_invoice_intents(
            account_code=account_code,
            run_id=run_id,
            work=work,
            intents=intents,
            register_fn=register_fn,
            skipped_incomplete=skipped_all,
            is_resume=True,
        )

    def reconcile_unknown_invoices(
        self,
        run_id: int,
        reconcile_fn: Callable[[str, str], InvoiceReconcileOutcome],
        *,
        expected_account_code: Optional[str] = None,
    ) -> dict[str, int]:
        """Reconcile UNKNOWN_PENDING_RECONCILE invoice actions via GET (C14, F10, F11).

        F11: Validates Run owner BEFORE any external reconcile call or DB change.
        F10: Distinguishes CONFIRMED_OUR_INVOICE / EXTERNAL_MANUAL_DISPATCH / NOT_REGISTERED /
             UNVERIFIABLE (keep UNKNOWN untouched; NEVER flip UNVERIFIABLE to FAILED!).
        """
        with self.db.read_connection() as conn:
            if expected_account_code is not None:
                account_id = self._get_account_id(expected_account_code)
                self._assert_run_owner(conn, run_id, expected_account_code, account_id)
            # F-04 / N-04: Reconcile BOTH UNKNOWN_PENDING_RECONCILE and crash-remnant INTENT_SAVED,
            # while protecting REVISED_CANCELLED deliveries from ever being reactivated.
            rows = conn.execute(
                """
                SELECT ea.action_id, ea.delivery_key, ea.intent_payload_json, ea.status,
                       rd.current_status AS rd_status
                FROM external_actions ea
                LEFT JOIN run_deliveries rd ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                WHERE ea.run_id = ?
                  AND ea.action_type = 'INVOICE_REGISTER'
                  AND ea.status IN ('UNKNOWN_PENDING_RECONCILE', 'INTENT_SAVED')
                ORDER BY ea.action_id
                """,
                (run_id,),
            ).fetchall()

        counts = {
            "confirmed_our_invoice": 0,
            "external_manual_dispatch": 0,
            "not_registered": 0,
            "unverifiable": 0,
        }
        if rows:
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="INVOICE",
                account_code=expected_account_code,
                message_ko=f"[{expected_account_code or 'RUN'}] 미확정 송장 상태 재확인 시작 (Run #{run_id}, 대상 {len(rows)}건)",
            )
        for r in rows:
            prev_status = str(r["status"])
            rd_cur_status = str(r["rd_status"] or "")
            if rd_cur_status == "REVISED_CANCELLED":
                # N-04: Never re-activate a REVISED_CANCELLED delivery via reconcile!
                continue
            payload = json.loads(r["intent_payload_json"])
            dkey = str(r["delivery_key"])
            expected_track = str(payload["representative_tracking_no"])
            try:
                outcome = reconcile_fn(dkey, expected_track)
            except Exception:
                outcome = InvoiceReconcileOutcome("UNVERIFIABLE", detail="RECONCILE_EXCEPTION")

            if outcome.status == "CONFIRMED_OUR_INVOICE":
                counts["confirmed_our_invoice"] += 1
                act_st, rd_st, src = "SENT_CONFIRMED", "INVOICE_REGISTERED", "BATCH_REGISTERED"
                final_track = outcome.remote_tracking_no or expected_track
            elif outcome.status == "EXTERNAL_MANUAL_DISPATCH":
                counts["external_manual_dispatch"] += 1
                act_st, rd_st, src = "EXTERNAL_MANUAL_DISPATCH", "EXTERNAL_MANUAL_DISPATCH", "EXTERNAL_MANUAL"
                final_track = outcome.remote_tracking_no or expected_track
            elif outcome.status == "NOT_REGISTERED":
                counts["not_registered"] += 1
                act_st, rd_st, src = "FAILED", "INVOICE_FAILED", None
                final_track = expected_track
            else:
                counts["unverifiable"] += 1
                if prev_status == "INTENT_SAVED":
                    def _mark_inv_unknown(conn: sqlite3.Connection, aid=int(r["action_id"]), dk=dkey, det=outcome.detail or "CRASH_INTENT_UNVERIFIABLE") -> None:
                        now = utc_now_iso()
                        conn.execute(
                            "UPDATE external_actions SET status = 'UNKNOWN_PENDING_RECONCILE', response_summary = ?, updated_at_utc = ? WHERE action_id = ?",
                            (det, now, aid),
                        )
                        conn.execute(
                            "UPDATE run_deliveries SET current_status = 'INVOICE_UNKNOWN', updated_at_utc = ? WHERE run_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'",
                            (now, run_id, dk),
                        )

                    self.db.execute_write_with_retry(_mark_inv_unknown)
                continue

            def _upd(
                conn: sqlite3.Connection,
                aid=int(r["action_id"]),
                dk=dkey,
                ast=act_st,
                rst=rd_st,
                dsrc=src,
                ft=final_track,
                ho=outcome.actual_handover_at_utc,
                det=outcome.detail or outcome.status,
            ) -> None:
                now = utc_now_iso()
                conn.execute(
                    "UPDATE external_actions SET status = ?, response_summary = ?, updated_at_utc = ? WHERE action_id = ?",
                    (ast, det, now, aid),
                )
                conn.execute(
                    "UPDATE run_deliveries SET current_status = ?, updated_at_utc = ? WHERE run_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'",
                    (rst, now, run_id, dk),
                )
                if dsrc is not None:
                    self._record_shipment_history_in_tx(
                        conn,
                        run_id=run_id,
                        delivery_key=dk,
                        representative_tracking_no=ft,
                        dispatch_source=dsrc,
                        actual_handover_at_utc=ho,
                    )

            self.db.execute_write_with_retry(_upd)
        if rows:
            self.logger.emit(
                level="INFO" if counts["unverifiable"] == 0 else "WARNING",
                category="GENERAL" if counts["unverifiable"] == 0 else "IMPORTANT_NOTICE",
                phase="INVOICE",
                account_code=expected_account_code,
                message_ko=(
                    f"[{expected_account_code or 'RUN'}] 미확정 송장 재확인 완료 (Run #{run_id} — "
                    f"당사송장확인 {counts['confirmed_our_invoice']}건, 수기출고 {counts['external_manual_dispatch']}건, "
                    f"미등록 {counts['not_registered']}건, 미확인유지 {counts['unverifiable']}건)"
                ),
                next_action_ko=(
                    "쇼핑몰 통신이 안정된 뒤 송장 상태 재확인을 다시 실행하세요."
                    if counts["unverifiable"] > 0
                    else None
                ),
                details={"run_id": run_id, **counts},
            )
        return counts

    def record_carrier_handover(
        self,
        run_id: int,
        delivery_key: str,
        *,
        carrier_status: str,
        actual_handover_at_utc: Optional[str] = None,
    ) -> bool:
        """Record carrier handover/status separately from invoice registration (C13, C15)."""
        def _op(conn: sqlite3.Connection) -> bool:
            row = conn.execute(
                "SELECT shipment_id, representative_tracking_no FROM shipment_history WHERE run_id = ? AND delivery_key = ?",
                (run_id, delivery_key),
            ).fetchone()
            if row is None:
                raise ValueError(f"UNKNOWN_SHIPMENT:{run_id}:{delivery_key}")
            conn.execute(
                """
                UPDATE shipment_history
                SET carrier_status = ?,
                    actual_handover_at_utc = COALESCE(?, actual_handover_at_utc)
                WHERE shipment_id = ?
                """,
                (carrier_status, actual_handover_at_utc, int(row["shipment_id"])),
            )
            return is_delivery_completed_evidence(carrier_status, str(row["representative_tracking_no"]))

        return self.db.execute_write_with_retry(_op).value

    def record_post_dispatch_event(
        self,
        account_code: str,
        delivery_key: str,
        *,
        event_type: str,
        detail: dict[str, Any],
        observed_at_utc: Optional[str] = None,
    ) -> int:
        """C08: record post-dispatch return/cancel event WITHOUT deleting or deducting shipment_history."""
        account_id = self._get_account_id(account_code)

        def _op(conn: sqlite3.Connection) -> int:
            sh = conn.execute(
                """
                SELECT shipment_id, external_order_id
                FROM shipment_history
                WHERE account_id = ? AND delivery_key = ?
                ORDER BY shipment_id DESC LIMIT 1
                """,
                (account_id, delivery_key),
            ).fetchone()
            if sh is None:
                raise ValueError(f"NO_SHIPMENT_HISTORY_FOR:{account_code}:{delivery_key}")
            cur = conn.execute(
                """
                INSERT INTO post_dispatch_events (
                    shipment_id, account_id, external_order_id, delivery_key,
                    event_type, detail_json, observed_at_utc, recorded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(sh["shipment_id"]),
                    account_id,
                    str(sh["external_order_id"]),
                    delivery_key,
                    event_type,
                    canonical_json(detail),
                    observed_at_utc,
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

        return self.db.execute_write_with_retry(_op).value

    def get_shipment_summary(
        self,
        account_code: str,
        *,
        run_id: Optional[int] = None,
    ) -> ShipmentSummary:
        """Return immutable shipped delivery count, box count, and item quantities (never reduced by post-dispatch events)."""
        account_id = self._get_account_id(account_code)
        with self.db.read_connection() as conn:
            if run_id is not None:
                sh_rows = conn.execute(
                    "SELECT shipment_id, box_count FROM shipment_history WHERE account_id = ? AND run_id = ?",
                    (account_id, run_id),
                ).fetchall()
            else:
                sh_rows = conn.execute(
                    "SELECT shipment_id, box_count FROM shipment_history WHERE account_id = ?",
                    (account_id,),
                ).fetchall()

            sh_ids = [int(r["shipment_id"]) for r in sh_rows]
            total_boxes = sum(int(r["box_count"]) for r in sh_rows)
            item_qtys: dict[int, int] = {}
            post_cnt = 0
            if sh_ids:
                ph = ",".join("?" for _ in sh_ids)
                for lr in conn.execute(
                    f"SELECT item_id, SUM(shipped_qty) AS qty FROM shipment_item_lines WHERE shipment_id IN ({ph}) GROUP BY item_id",
                    sh_ids,
                ).fetchall():
                    item_qtys[int(lr["item_id"])] = int(lr["qty"])
                post_cnt = int(
                    conn.execute(
                        f"SELECT COUNT(*) FROM post_dispatch_events WHERE shipment_id IN ({ph})",
                        sh_ids,
                    ).fetchone()[0]
                )

            return ShipmentSummary(
                account_code=account_code,
                delivery_count=len(sh_ids),
                total_box_count=total_boxes,
                item_quantities=item_qtys,
                post_dispatch_event_count=post_cnt,
            )
