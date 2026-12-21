"""CP2 Hanjin Invoice Form Export (Safe-number priority & Atomic Temp->Publish).

Implements docs/PROJECT_STATUS.md §4.6 (C11) & §5:
- Uses receiverSafeNumber first; falls back to receiverPhone ONLY when safe number is absent.
- Exports every active frozen_box in a Run with explicit (run_id, revision_no, delivery_key, box_seq)
  matching keys so CP3 invoice import never relies solely on row order.
- Writes to a temp file first and atomically publishes via os.replace; failed exports never
  leave a partial output file or mark status='PUBLISHED'.
- Exporting the form is NOT physical dispatch / invoice issue.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
import io
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Callable, Optional, Sequence
from xml.sax.saxutils import escape as xml_escape
import zipfile

from .checklist import format_checklist_display_name
from .db import OperationsDB
from .schema import utc_now_iso

HANJIN_COLUMNS: tuple[str, ...] = (
    "run_id",
    "revision_no",
    "external_order_id",
    "delivery_key",
    "box_seq",
    "receiver_name",
    "receiver_tel",
    "receiver_postcode",
    "receiver_address",
    "invoice_name",
    "freight_band",
)


@dataclass(frozen=True)
class HanjinExportResult:
    export_id: int
    run_id: int
    revision_no: int
    file_path: Path
    row_count: int
    status: str  # 'PUBLISHED' | 'FAILED'


def _first_nonempty(*vals: Any) -> str:
    for v in vals:
        if isinstance(v, str) and v.strip():
            return v.strip()
        if v is not None and not isinstance(v, (dict, list, bool)):
            s = str(v).strip()
            if s:
                return s
    return ""


def _find_delivery_node(order_doc: dict[str, Any], delivery_key: Optional[str]) -> dict[str, Any]:
    """Locate the matching shipment/productOrder sub-document for `delivery_key` when nested."""
    dkey = str(delivery_key or "").strip()
    shipments = order_doc.get("shipments")
    if isinstance(shipments, list) and shipments:
        valid = [s for s in shipments if isinstance(s, dict)]
        if dkey:
            for s in valid:
                for k in ("shipmentBoxId", "productOrderId", "shipment_id"):
                    if str(s.get(k) or "").strip() == dkey:
                        return s
        if len(valid) == 1:
            return valid[0]

    product_orders = order_doc.get("productOrders")
    if isinstance(product_orders, list) and product_orders:
        valid = [p for p in product_orders if isinstance(p, dict)]
        if dkey:
            for p in valid:
                for k in ("productOrderId", "product_order_id", "shipmentBoxId"):
                    if str(p.get(k) or "").strip() == dkey:
                        return p
        if len(valid) == 1:
            return valid[0]

    if isinstance(order_doc.get("content"), dict) and isinstance(order_doc["content"].get("productOrder"), dict):
        return order_doc["content"]["productOrder"]
    if isinstance(order_doc.get("productOrder"), dict):
        return order_doc["productOrder"]
    return {}


def extract_delivery_receiver(
    order_doc: dict[str, Any],
    delivery_key: Optional[str] = None,
) -> dict[str, str]:
    """Extract per-delivery receiver name, phone (safe-number priority, C11), postcode, and address.

    Supports Coupang nested `shipments[].receiver`, Naver nested `productOrders[].shippingAddress`,
    legacy `content.productOrder.shippingAddress`, and flat top-level fields.
    """
    node = _find_delivery_node(order_doc, delivery_key)
    recv_node = node.get("receiver") if isinstance(node.get("receiver"), dict) else {}
    ship_node = node.get("shippingAddress") if isinstance(node.get("shippingAddress"), dict) else {}
    top_recv = order_doc.get("receiver") if isinstance(order_doc.get("receiver"), dict) else {}
    top_ship = order_doc.get("shippingAddress") if isinstance(order_doc.get("shippingAddress"), dict) else {}

    name = _first_nonempty(
        recv_node.get("name"),
        ship_node.get("name"),
        node.get("receiverName"),
        top_recv.get("name"),
        top_ship.get("name"),
        order_doc.get("receiverName"),
    )

    # C11: prefer safe number first across delivery node & top-level; fallback to normal phone
    tel = _first_nonempty(
        recv_node.get("safeNumber"),
        node.get("receiverSafeNumber"),
        ship_node.get("safeNumber"),
        top_recv.get("safeNumber"),
        top_ship.get("safeNumber"),
        order_doc.get("receiverSafeNumber"),
        recv_node.get("receiverNumber"),
        recv_node.get("phone"),
        ship_node.get("tel1"),
        ship_node.get("tel2"),
        node.get("receiverPhone"),
        top_recv.get("receiverNumber"),
        top_recv.get("phone"),
        top_ship.get("tel1"),
        top_ship.get("tel2"),
        order_doc.get("receiverPhone"),
    )

    postcode = _first_nonempty(
        recv_node.get("postCode"),
        ship_node.get("zipCode"),
        ship_node.get("postCode"),
        node.get("receiverPostCode"),
        top_recv.get("postCode"),
        top_ship.get("zipCode"),
        top_ship.get("postCode"),
        order_doc.get("receiverPostCode"),
    )

    addr1 = _first_nonempty(
        recv_node.get("addr1"),
        ship_node.get("baseAddress"),
        ship_node.get("addr1"),
        node.get("receiverAddress"),
        top_recv.get("addr1"),
        top_ship.get("baseAddress"),
        top_ship.get("addr1"),
        order_doc.get("receiverAddress"),
    )
    addr2 = _first_nonempty(
        recv_node.get("addr2"),
        ship_node.get("detailedAddress"),
        ship_node.get("addr2"),
        node.get("receiverAddressDetail"),
        top_recv.get("addr2"),
        top_ship.get("detailedAddress"),
        top_ship.get("addr2"),
        order_doc.get("receiverAddressDetail"),
    )
    address = " ".join(p for p in (addr1, addr2) if p)

    return {
        "receiver_name": name,
        "receiver_tel": tel,
        "receiver_postcode": postcode,
        "receiver_address": address,
    }


def select_hanjin_phone(order_doc: dict[str, Any], delivery_key: Optional[str] = None) -> str:
    """C11: prefer receiverSafeNumber; fallback to receiverPhone only if absent."""
    return extract_delivery_receiver(order_doc, delivery_key)["receiver_tel"]


def build_hanjin_rows(db: OperationsDB, run_id: int) -> tuple[int, list[dict[str, Any]]]:
    """Build export rows for all active frozen boxes in a Run (read-only)."""
    with db.read_connection() as conn:
        max_rev_row = conn.execute(
            "SELECT COALESCE(MAX(revision_no), 1) AS max_rev FROM run_deliveries WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        run_rev = int(max_rev_row["max_rev"]) if max_rev_row is not None else 1

        rows = conn.execute(
            """
            SELECT rd.run_id, rd.revision_no, rd.external_order_id, rd.delivery_key,
                   fb.box_seq, fb.invoice_name, fb.freight_band,
                   o.latest_doc_json
            FROM frozen_boxes fb
            JOIN run_deliveries rd ON fb.run_delivery_id = rd.run_delivery_id
            LEFT JOIN orders o
              ON o.account_id = rd.account_id AND o.external_order_id = rd.external_order_id
            WHERE fb.run_id = ? AND fb.is_active = 1 AND rd.current_status != 'REVISED_CANCELLED'
            ORDER BY rd.run_delivery_id, fb.box_seq
            """,
            (run_id,),
        ).fetchall()

    out: list[dict[str, Any]] = []
    for r in rows:
        doc = json.loads(r["latest_doc_json"]) if r["latest_doc_json"] else {}
        dkey = str(r["delivery_key"])
        recv = extract_delivery_receiver(doc, dkey)
        out.append(
            {
                "run_id": int(r["run_id"]),
                "revision_no": run_rev,
                "external_order_id": str(r["external_order_id"]),
                "delivery_key": dkey,
                "box_seq": int(r["box_seq"]),
                "receiver_name": recv["receiver_name"],
                "receiver_tel": recv["receiver_tel"],
                "receiver_postcode": recv["receiver_postcode"],
                "receiver_address": recv["receiver_address"],
                "invoice_name": str(r["invoice_name"]),
                "freight_band": str(r["freight_band"]),
            }
        )
    return run_rev, out


def export_hanjin_csv(
    db: OperationsDB,
    run_id: int,
    output_path: str | Path,
    *,
    inject_write_error: Optional[Callable[[], None]] = None,
) -> HanjinExportResult:
    """Atomically write Hanjin CSV form (temp file -> os.replace) and record export boundary."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(target.name + ".tmp")

    run_rev, rows = build_hanjin_rows(db, run_id)

    try:
        with tmp_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(HANJIN_COLUMNS))
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
            if inject_write_error is not None:
                inject_write_error()
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target)
    except Exception as exc:
        if tmp_path.exists():
            tmp_path.unlink()

        def _rec_fail(conn: sqlite3.Connection) -> int:
            cur = conn.execute(
                """
                INSERT INTO hanjin_exports (run_id, revision_no, file_path, row_count, status, error_summary, created_at_utc)
                VALUES (?, ?, ?, 0, 'FAILED', ?, ?)
                """,
                (run_id, run_rev, str(target), str(exc), utc_now_iso()),
            )
            return int(cur.lastrowid)

        eid = db.execute_write_with_retry(_rec_fail).value
        return HanjinExportResult(
            export_id=eid,
            run_id=run_id,
            revision_no=run_rev,
            file_path=target,
            row_count=0,
            status="FAILED",
        )

    def _rec_ok(conn: sqlite3.Connection) -> int:
        cur = conn.execute(
            """
            INSERT INTO hanjin_exports (run_id, revision_no, file_path, row_count, status, created_at_utc)
            VALUES (?, ?, ?, ?, 'PUBLISHED', ?)
            """,
            (run_id, run_rev, str(target), len(rows), utc_now_iso()),
        )
        return int(cur.lastrowid)

    eid = db.execute_write_with_retry(_rec_ok).value
    return HanjinExportResult(
        export_id=eid,
        run_id=run_id,
        revision_no=run_rev,
        file_path=target,
        row_count=len(rows),
        status="PUBLISHED",
    )


HANJIN_XLSX_SHEET_NAME = "출력용"
HANJIN_XLSX_COLUMNS: tuple[str, ...] = (
    "수취인",
    "받는사람 전화번호",
    "담당자",
    "휴대폰번호",
    "우편번호",
    "받는사람 주소",
    "수량",
    "상품명",
    "운임",
    "신용구분",
    "출고번호",
    "특기사항",
    "메모1",
    "메모2",
    "메모3",
    "메모4",
)
# Colored header columns in the real Hanjin upload template (FFFFFFCC)
HANJIN_XLSX_HIGHLIGHT_INDEXES: frozenset[int] = frozenset({0, 1, 5, 6, 7, 8, 9, 11, 12})

_HANJIN_FREIGHT_VALID: frozenset[str] = frozenset({"S", "A", "B", "C", "D", "E"})
_HANJIN_FREIGHT_KO_MAP: dict[str, str] = {
    "극소": "S",
    "소": "A",
    "중": "B",
    "대": "C",
    "특대": "D",
    "이형": "E",
}


def normalize_hanjin_freight_type(freight_band: Any) -> str:
    """Normalize freight band to Hanjin 1-char code (S/A/B/C/D/E) when applicable."""
    raw = str(freight_band or "").strip()
    if not raw:
        return ""
    up = raw.upper()
    if up in _HANJIN_FREIGHT_VALID:
        return up
    if raw in _HANJIN_FREIGHT_KO_MAP:
        return _HANJIN_FREIGHT_KO_MAP[raw]
    return raw


def format_hanjin_outbound_key(
    run_id: int,
    revision_no: int,
    delivery_key: str = "",
    box_seq: int = 1,
    *,
    frozen_box_id: Optional[int] = None,
) -> str:
    """Compact deterministic outbound key stored in Hanjin `출고번호` and echoed back in result Excel.

    Uses short `R{run_id}-V{revision_no}-X{frozen_box_id}` (<=15 chars) when frozen_box_id is given
    to stay safely within Hanjin N-Focus field length limits, or falls back to explicit delivery_key/box_seq.
    """
    if frozen_box_id is not None:
        return f"R{int(run_id)}-V{int(revision_no)}-X{int(frozen_box_id)}"
    return f"R{int(run_id)}-V{int(revision_no)}-{str(delivery_key).strip()}-B{int(box_seq)}"


def extract_delivery_memo(order_doc: dict[str, Any], delivery_key: Optional[str] = None) -> str:
    """Extract customer delivery message/memo for Hanjin `특기사항` / `메모1`."""
    node = _find_delivery_node(order_doc, delivery_key)
    recv_node = node.get("receiver") if isinstance(node.get("receiver"), dict) else {}
    ship_node = node.get("shippingAddress") if isinstance(node.get("shippingAddress"), dict) else {}
    return _first_nonempty(
        node.get("parcelPrintMessage"),
        node.get("shippingMemo"),
        node.get("deliveryMemo"),
        node.get("deliveryMessage"),
        recv_node.get("parcelPrintMessage"),
        ship_node.get("shippingMemo"),
        order_doc.get("parcelPrintMessage"),
        order_doc.get("shippingMemo"),
        order_doc.get("deliveryMemo"),
        order_doc.get("deliveryMessage"),
    )


def build_hanjin_xlsx_rows(
    db: OperationsDB,
    run_id: int,
    *,
    payment_terms: str = "신용",
    only_unshipped: bool = False,
) -> tuple[int, list[dict[str, Any]]]:
    """Build rows matching the real Hanjin N-Focus upload template (`출력용` 16 columns)."""
    with db.read_connection() as conn:
        max_rev_row = conn.execute(
            "SELECT COALESCE(MAX(revision_no), 1) AS max_rev FROM run_deliveries WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        run_rev = int(max_rev_row["max_rev"]) if max_rev_row is not None else 1

        rows = conn.execute(
            """
            SELECT rd.run_id, rd.revision_no, rd.external_order_id, rd.delivery_key,
                   rd.plan_snapshot_json,
                   fb.frozen_box_id, fb.box_seq, fb.item_id, fb.pack_qty,
                   fb.invoice_name, fb.checklist_name, fb.freight_band,
                   o.latest_doc_json
            FROM frozen_boxes fb
            JOIN run_deliveries rd ON fb.run_delivery_id = rd.run_delivery_id
            LEFT JOIN orders o
              ON o.account_id = rd.account_id AND o.external_order_id = rd.external_order_id
            WHERE fb.run_id = ? AND fb.is_active = 1
              AND rd.current_status != 'REVISED_CANCELLED'
              AND (? = 0 OR rd.current_status NOT IN ('INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH'))
            ORDER BY rd.run_delivery_id, fb.box_seq
            """,
            (run_id, 1 if only_unshipped else 0),
        ).fetchall()

    out: list[dict[str, Any]] = []
    for r in rows:
        doc = json.loads(r["latest_doc_json"]) if r["latest_doc_json"] else {}
        dkey = str(r["delivery_key"])
        box_seq = int(r["box_seq"])
        recv = extract_delivery_receiver(doc, dkey)
        memo = extract_delivery_memo(doc, dkey)
        outbound_key = format_hanjin_outbound_key(int(r["run_id"]), run_rev, dkey, box_seq, frozen_box_id=int(r["frozen_box_id"]))
        is_mbox = False
        try:
            snap = json.loads(r["plan_snapshot_json"]) if r["plan_snapshot_json"] else {}
            for sr in (snap.get("runs") or []):
                if int(sr.get("item_id", -1)) == int(r["item_id"]) and int(sr.get("pack_qty", -1)) == int(r["pack_qty"]):
                    is_mbox = bool(sr.get("manufacturer_box", False))
                    break
        except Exception:
            is_mbox = False
        raw_alias_or_name = str(r["checklist_name"] or "").strip() or str(r["invoice_name"] or "").strip()
        inv_display = format_checklist_display_name(raw_alias_or_name, int(r["pack_qty"]), is_mbox)
        out.append(
            {
                "수취인": recv["receiver_name"],
                "받는사람 전화번호": recv["receiver_tel"],
                "담당자": "",
                "휴대폰번호": "",
                "우편번호": recv["receiver_postcode"],
                "받는사람 주소": recv["receiver_address"],
                "수량": 1,
                "상품명": inv_display,
                "운임": normalize_hanjin_freight_type(r["freight_band"]),
                "신용구분": str(payment_terms or "신용"),
                "출고번호": outbound_key,
                "특기사항": memo,
                "메모1": memo,
                "메모2": "",
                "메모3": "",
                "메모4": "",
            }
        )
    return run_rev, out


def _col_idx_to_letter(idx: int) -> str:
    n = idx + 1
    chars: list[str] = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(ord("A") + rem))
    return "".join(reversed(chars))


def _build_xlsx_workbook_bytes(
    sheet_name: str,
    headers: tuple[str, ...],
    rows: list[dict[str, Any]],
    *,
    highlight_indexes: frozenset[int] = frozenset(),
) -> bytes:
    """Zero-dependency OOXML .xlsx generator using stdlib zipfile."""
    row_xml_parts: list[str] = []

    # Header row (row 1)
    hdr_cells: list[str] = []
    for ci, h in enumerate(headers):
        ref = f"{_col_idx_to_letter(ci)}1"
        style_attr = ' s="1"' if ci in highlight_indexes else ""
        hdr_cells.append(
            f'<c r="{ref}" t="inlineStr"{style_attr}><is><t xml:space="preserve">{xml_escape(h)}</t></is></c>'
        )
    row_xml_parts.append(f'<row r="1">{"".join(hdr_cells)}</row>')

    # Data rows (row 2+)
    for r_idx, row in enumerate(rows, start=2):
        cells: list[str] = []
        for ci, h in enumerate(headers):
            ref = f"{_col_idx_to_letter(ci)}{r_idx}"
            val = row.get(h, "")
            if isinstance(val, int) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                sval = "" if val is None else str(val)
                if sval:
                    cells.append(
                        f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(sval)}</t></is></c>'
                    )
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t/></is></c>')
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        '</worksheet>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="1"><font><sz val="11"/><name val="맑은 고딕"/></font></fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFFFCC"/><bgColor indexed="64"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="0" fillId="2" borderId="0" xfId="0" applyFill="1"/>'
        '</cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        '</styleSheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{xml_escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()


def export_hanjin_xlsx(
    db: OperationsDB,
    run_id: int,
    output_path: str | Path,
    *,
    payment_terms: str = "신용",
    inject_write_error: Optional[Callable[[], None]] = None,
) -> HanjinExportResult:
    """Atomically write real Hanjin N-Focus upload .xlsx (`출력용` 16 columns) and record export boundary."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(target.name + ".tmp")

    run_rev, rows = build_hanjin_xlsx_rows(db, run_id, payment_terms=payment_terms)

    try:
        xlsx_bytes = _build_xlsx_workbook_bytes(
            HANJIN_XLSX_SHEET_NAME,
            HANJIN_XLSX_COLUMNS,
            rows,
            highlight_indexes=HANJIN_XLSX_HIGHLIGHT_INDEXES,
        )
        with tmp_path.open("wb") as f:
            f.write(xlsx_bytes)
            if inject_write_error is not None:
                inject_write_error()
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target)
    except Exception as exc:
        if tmp_path.exists():
            tmp_path.unlink()

        def _rec_fail(conn: sqlite3.Connection) -> int:
            cur = conn.execute(
                """
                INSERT INTO hanjin_exports (run_id, revision_no, file_path, row_count, status, error_summary, created_at_utc)
                VALUES (?, ?, ?, 0, 'FAILED', ?, ?)
                """,
                (run_id, run_rev, str(target), str(exc), utc_now_iso()),
            )
            return int(cur.lastrowid)

        eid = db.execute_write_with_retry(_rec_fail).value
        return HanjinExportResult(
            export_id=eid,
            run_id=run_id,
            revision_no=run_rev,
            file_path=target,
            row_count=0,
            status="FAILED",
        )

    def _rec_ok(conn: sqlite3.Connection) -> int:
        cur = conn.execute(
            """
            INSERT INTO hanjin_exports (run_id, revision_no, file_path, row_count, status, created_at_utc)
            VALUES (?, ?, ?, ?, 'PUBLISHED', ?)
            """,
            (run_id, run_rev, str(target), len(rows), utc_now_iso()),
        )
        return int(cur.lastrowid)

    eid = db.execute_write_with_retry(_rec_ok).value
    return HanjinExportResult(
        export_id=eid,
        run_id=run_id,
        revision_no=run_rev,
        file_path=target,
        row_count=len(rows),
        status="PUBLISHED",
    )
def export_combined_hanjin_xlsx(
    db: OperationsDB,
    run_ids: Sequence[int],
    output_path: str | Path,
    *,
    payment_terms: str = "신용",
    only_unshipped: bool = True,
) -> tuple[int, list[int]]:
    """Atomically write a combined Hanjin N-Focus upload .xlsx across multiple Runs."""
    ordered_ids: list[int] = []
    seen: set[int] = set()
    for rid in run_ids:
        irid = int(rid)
        if irid > 0 and irid not in seen:
            seen.add(irid)
            ordered_ids.append(irid)
    if not ordered_ids:
        raise ValueError("NO_RUN_IDS_FOR_COMBINED_EXPORT")

    all_rows: list[dict[str, Any]] = []
    per_run_meta: list[tuple[int, int, int]] = []
    for rid in ordered_ids:
        run_rev, rows = build_hanjin_xlsx_rows(db, rid, payment_terms=payment_terms, only_unshipped=only_unshipped)
        if rows:
            all_rows.extend(rows)
            per_run_meta.append((rid, run_rev, len(rows)))

    if not all_rows:
        raise ValueError("NO_ACTIVE_BOXES_FOR_COMBINED_EXPORT")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(target.name + ".tmp")
    try:
        xlsx_bytes = _build_xlsx_workbook_bytes(
            HANJIN_XLSX_SHEET_NAME,
            HANJIN_XLSX_COLUMNS,
            all_rows,
            highlight_indexes=HANJIN_XLSX_HIGHLIGHT_INDEXES,
        )
        with tmp_path.open("wb") as f:
            f.write(xlsx_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    now = utc_now_iso()

    def _rec_ok(conn: sqlite3.Connection) -> None:
        for rid, run_rev, cnt in per_run_meta:
            conn.execute(
                """
                INSERT INTO hanjin_exports (run_id, revision_no, file_path, row_count, status, created_at_utc)
                VALUES (?, ?, ?, ?, 'PUBLISHED', ?)
                """,
                (rid, run_rev, str(target), cnt, now),
            )

    db.execute_write_with_retry(_rec_ok)
    return len(all_rows), [rid for rid, _, _ in per_run_meta]
