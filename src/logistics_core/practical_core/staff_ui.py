"""CP5/CP6 Local-Only Actionable Staff Operations Web UI (Zero Third-Party Dependencies).

Implements docs/PROJECT_STATUS.md §4.7 (O01, O03, O04, O09, O10), §6, §7 (CP5/CP6):
- Binds strictly to 127.0.0.1 (local only; customer/order data never leaves local machine).
- Displays real-time Korean progress logs (GENERAL) separately from IMPORTANT_NOTICE alerts
  (failures, holds, pre-dispatch claims, unknown external mutations) with secret scrubbing.
- Actionable staff workstation (when `workflow` controller is attached):
  1) Day Start / Q Sync via CoupangChannelAdapter / NaverChannelAdapter
  2) Exact ProductMaster packing & unified/per-account printable checklist
  3) Common P/F close (with F02 real-caller guard & F03 DB-backed eligibility)
  4) Hanjin CSV download, Hanjin result import, and owner-checked representative invoice register (F01)
  5) Verified SQLite online backup + operational report + universal CSV/JSON extraction
- Zero unnecessary approval/re-entry/packing-done buttons (§6).
"""
from __future__ import annotations

import base64
import copy
import csv
from dataclasses import asdict
from datetime import date, datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import threading
import time
from typing import Any, Callable, Optional, Union
from urllib.parse import parse_qs, urlparse

from logistics_core.identifiers import WorkKind

from .allocator import IdentifierAllocator, WorkAllocation
from .channel_adapters import (
    KST,
    Cafe24ChannelAdapter,
    CoupangChannelAdapter,
    ElevenStChannelAdapter,
    NaverChannelAdapter,
    _parse_strict_int,
    compute_kst_cutoff,
)
from .checklist import (
    ChecklistDocument,
    ChecklistRoundDelta,
    DeliveryDemandSnapshot,
    PinnedRowKey,
    _aggregate_account_buckets,
    _buckets_to_rows,
    build_checklist,
    build_checklist_xlsx_bytes,
    demand_items_from_frozen_rows,
    render_checklist_text,
    snapshot_from_deliveries,
)
from .close_service import CloseService
from .db import OperationsDB
from .hanjin_export import export_combined_hanjin_xlsx, export_hanjin_csv, export_hanjin_xlsx
from .invoice_service import InvoiceService, parse_hanjin_result_file_bytes
from .ops_safety import RuntimeOwnerLock, backup_operations_db
from .order_store import OrderDocumentStore
from .packing_service import (
    EXCLUDED_STATUSES,
    _extract_deliveries_from_order_doc,
    compute_effective_line_qtys,
    extract_exact_sku_code,
    plan_deliveries_for_orders,
)
from .reporting import build_operational_report, extract_orders_rows
from .sync_service import (
    ChannelSyncService,
    _extract_delivery_keys_from_doc,
    _extract_orders_from_read_result,
)
from .work_log import WorkLogger, explain_error_ko, status_label_ko

ChannelAdapter = Union[CoupangChannelAdapter, NaverChannelAdapter, ElevenStChannelAdapter, Cafe24ChannelAdapter]


class StaffWorkflowController:
    """Connects StaffAppServer HTTP actions directly to practical_core services & channel adapters."""

    def __init__(
        self,
        db: OperationsDB,
        logger: WorkLogger,
        *,
        adapters: Optional[dict[str, ChannelAdapter]] = None,
        master_repo: Any = None,
        contract_id: int = 1,
        export_dir: Optional[Path] = None,
        backup_dir: Optional[Path] = None,
    ) -> None:
        self.db = db
        self.logger = logger
        self.adapters: dict[str, ChannelAdapter] = dict(adapters or {})
        for _adp in self.adapters.values():
            if getattr(_adp, "logger", None) is None:
                _adp.logger = logger
        self.master_repo = master_repo
        self.contract_id = contract_id
        self.export_dir = Path(export_dir) if export_dir else db.db_path.parent / "exports"
        self.backup_dir = Path(backup_dir) if backup_dir else db.db_path.parent / "backups"

        self.allocator = IdentifierAllocator(db)
        self.order_store = OrderDocumentStore(db)
        self.sync_service = ChannelSyncService(db, self.allocator, self.order_store, logger=logger)
        self.close_service = CloseService(db, self.allocator, logger=logger)
        self.invoice_service = InvoiceService(db, self.allocator, logger=logger)

    def _lookup_st_delivery_context(
        self,
        account_code: str,
        delivery_key: str,
        *,
        run_id: Optional[int] = None,
    ) -> Optional[dict[str, Any]]:
        """Resolve 11st orderIds + orderItems for a `dlvNo`, enforcing freeze snapshot completeness (F-01 / R3-01)."""
        dk = str(delivery_key or "").strip()
        if not dk:
            return None
        snap_row = None
        with self.db.read_connection() as conn:
            arow = conn.execute(
                "SELECT account_id FROM accounts WHERE account_code = ?",
                (account_code,),
            ).fetchone()
            if arow is None:
                return None
            aid = int(arow["account_id"])
            if run_id is not None:
                snap_row = conn.execute(
                    """
                    SELECT external_order_id, plan_snapshot_json
                    FROM run_deliveries
                    WHERE run_id = ? AND account_id = ? AND delivery_key = ?
                    ORDER BY run_delivery_id DESC LIMIT 1
                    """,
                    (run_id, aid, dk),
                ).fetchone()
            else:
                snap_row = conn.execute(
                    """
                    SELECT external_order_id, plan_snapshot_json
                    FROM run_deliveries
                    WHERE account_id = ? AND delivery_key = ? AND current_status != 'REVISED_CANCELLED'
                    ORDER BY run_delivery_id DESC LIMIT 1
                    """,
                    (aid, dk),
                ).fetchone()

            # F-01: Collect ALL orders sharing this dlvNo (11st allows multiple ordNos in one bundle dlvNo)
            candidate_rows = conn.execute(
                """
                SELECT external_order_id, latest_doc_json
                FROM orders
                WHERE account_id = ? AND latest_doc_json LIKE ?
                ORDER BY order_pk ASC
                """,
                (aid, f"%{dk}%"),
            ).fetchall()
            if not candidate_rows:
                rd_rows = conn.execute(
                    """
                    SELECT DISTINCT external_order_id FROM run_deliveries
                    WHERE account_id = ? AND delivery_key = ?
                    """,
                    (aid, dk),
                ).fetchall()
                if rd_rows:
                    ph = ",".join("?" for _ in rd_rows)
                    candidate_rows = conn.execute(
                        f"SELECT external_order_id, latest_doc_json FROM orders WHERE account_id = ? AND external_order_id IN ({ph}) ORDER BY order_pk ASC",
                        (aid, *[str(r["external_order_id"]) for r in rd_rows]),
                    ).fetchall()
        order_ids: list[str] = []
        all_items: list[dict[str, Any]] = []
        corrupt_oids: set[str] = set()
        for orow in candidate_rows:
            ext_oid = str(orow["external_order_id"])
            try:
                doc = json.loads(orow["latest_doc_json"] or "{}")
            except Exception:
                corrupt_oids.add(ext_oid)
                continue
            if not isinstance(doc, dict):
                corrupt_oids.add(ext_oid)
                continue
            matched_oid: Optional[str] = None
            matched_items: list[dict[str, Any]] = []
            ships = doc.get("shipments")
            if isinstance(ships, list):
                for sh in ships:
                    if isinstance(sh, dict) and str(sh.get("shipmentBoxId") or sh.get("dlvNo") or "").strip() == dk:
                        matched_oid = str(sh.get("orderId") or ext_oid).strip()
                        matched_items = [dict(it) for it in (sh.get("orderItems") or []) if isinstance(it, dict)]
                        break
            if matched_oid is None and str(doc.get("shipmentBoxId") or doc.get("dlvNo") or "").strip() == dk:
                matched_oid = str(doc.get("orderId") or ext_oid).strip()
                matched_items = [dict(it) for it in (doc.get("orderItems") or []) if isinstance(it, dict)]
            if matched_oid:
                if matched_oid not in order_ids:
                    order_ids.append(matched_oid)
                for it in matched_items:
                    it.setdefault("ordNo", matched_oid)
                    all_items.append(it)

        # R3-01: Cross-check DB-recovered context against frozen Run snapshot (bundled_order_ids & frozen_line_qtys).
        # If ANY frozen order doc is missing or corrupt after restart, fail closed with bundle_mismatch=True!
        if snap_row is not None:
            raw_snap = str(snap_row["plan_snapshot_json"] or "").strip()
            expected_frozen_oids: list[str] = []
            expected_frozen_lines: set[tuple[str, str]] = set()
            if raw_snap:
                try:
                    snap_obj = json.loads(raw_snap)
                except Exception:
                    return {"bundle_mismatch": True, "dlvNo": dk}
                if not isinstance(snap_obj, dict):
                    return {"bundle_mismatch": True, "dlvNo": dk}
                if isinstance(snap_obj.get("bundled_order_ids"), list):
                    expected_frozen_oids = [str(x).strip() for x in snap_obj["bundled_order_ids"] if str(x).strip()]
                if isinstance(snap_obj.get("frozen_line_qtys"), list):
                    for pair in snap_obj["frozen_line_qtys"]:
                        if isinstance(pair, (list, tuple)) and len(pair) == 2:
                            parts = str(pair[0]).split(":")
                            if len(parts) >= 2 and parts[0].strip() and parts[1].strip():
                                expected_frozen_lines.add((parts[0].strip(), parts[1].strip()))
            if not expected_frozen_oids and snap_row["external_order_id"]:
                expected_frozen_oids = [str(snap_row["external_order_id"]).strip()]
            if expected_frozen_oids:
                if any(foid in corrupt_oids or foid not in order_ids for foid in expected_frozen_oids):
                    return {"bundle_mismatch": True, "dlvNo": dk}
            if expected_frozen_lines:
                present_lines = {
                    (str(it.get("ordNo") or (order_ids[0] if order_ids else "")).strip(), str(it.get("ordPrdSeq") or "").strip())
                    for it in all_items
                }
                if not expected_frozen_lines.issubset(present_lines):
                    return {"bundle_mismatch": True, "dlvNo": dk}

        if not order_ids:
            return None
        return {
            "orderId": order_ids[0],
            "orderIds": order_ids,
            "dlvNo": dk,
            "orderItems": all_items,
        }

    def _lookup_cf_delivery_context(
        self, account_code: str, delivery_key: str, *, run_id: Optional[int] = None
    ) -> Optional[dict[str, Any]]:
        """Resolve Cafe24 `{orderId, shippingCode, shopNo, orderItemCodes, orderItems}` from SQLite."""
        dk = str(delivery_key or "").strip()
        if not dk:
            return None
        with self.db.read_connection() as conn:
            arow = conn.execute(
                "SELECT account_id FROM accounts WHERE account_code = ?",
                (account_code,),
            ).fetchone()
            if arow is None:
                return None
            account_id = int(arow["account_id"])
            snap_row = None
            if run_id is not None:
                snap_row = conn.execute(
                    """
                    SELECT external_order_id, plan_snapshot_json
                    FROM run_deliveries
                    WHERE run_id = ? AND account_id = ? AND delivery_key = ?
                    LIMIT 1
                    """,
                    (run_id, account_id, dk),
                ).fetchone()
                if snap_row is None:
                    # R3-P0-03: Fail-closed if frozen run_deliveries row is missing when run_id is given
                    return {"bundle_mismatch": True, "shippingCode": dk}
            expected_oid_filter = str(snap_row["external_order_id"] or "").strip() if snap_row is not None else ""
            if expected_oid_filter:
                # R3-P2-03: Fetch ONLY the frozen order row instead of scanning all account orders
                rows = conn.execute(
                    "SELECT external_order_id, latest_doc_json FROM orders WHERE account_id = ? AND external_order_id = ? LIMIT 1",
                    (account_id, expected_oid_filter),
                ).fetchall()
            else:
                # R3-P1-05 / R3-P2-03: Prefilter by delivery_key & order by latest observation matching packing_service
                dk_esc = dk.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                rows = conn.execute(
                    """
                    SELECT external_order_id, latest_doc_json
                    FROM orders
                    WHERE account_id = ? AND latest_doc_json LIKE ? ESCAPE '\\'
                    ORDER BY COALESCE(source_observed_at_utc, '') DESC, order_pk DESC
                    """,
                    (account_id, f"%{dk_esc}%"),
                ).fetchall()

        matched_oid: Optional[str] = None
        matched_shop_no: int = 1
        matched_items: list[dict[str, Any]] = []
        corrupt_oids: set[str] = set()

        for r in rows:
            ext_oid = str(r["external_order_id"] or "").strip()
            try:
                doc = json.loads(r["latest_doc_json"] or "{}")
            except Exception:
                if ext_oid:
                    corrupt_oids.add(ext_oid)
                continue
            if not isinstance(doc, dict):
                if ext_oid:
                    corrupt_oids.add(ext_oid)
                continue
            ships = doc.get("shipments")
            if isinstance(ships, list):
                for sh in ships:
                    if isinstance(sh, dict) and str(sh.get("shipmentBoxId") or sh.get("shippingCode") or "").strip() == dk:
                        matched_oid = str(sh.get("orderId") or ext_oid).strip()
                        try:
                            matched_shop_no = int(sh.get("shopNo") or doc.get("shopNo") or 1)
                        except (TypeError, ValueError):
                            matched_shop_no = 1
                        matched_items = [dict(it) for it in (sh.get("orderItems") or []) if isinstance(it, dict)]
                        break
            if matched_oid:
                break

        frozen_line_qtys_tuple: Optional[tuple[tuple[str, int], ...]] = None
        if snap_row is not None:
            expected_oid = str(snap_row["external_order_id"] or "").strip()
            if not expected_oid or expected_oid in corrupt_oids or matched_oid != expected_oid:
                return {"bundle_mismatch": True, "shippingCode": dk}
            raw_snap = str(snap_row["plan_snapshot_json"] or "").strip()
            if not raw_snap:
                return {"bundle_mismatch": True, "shippingCode": dk}
            try:
                snap_obj = json.loads(raw_snap)
            except Exception:
                return {"bundle_mismatch": True, "shippingCode": dk}
            if not isinstance(snap_obj, dict) or not isinstance(snap_obj.get("frozen_line_qtys"), list):
                return {"bundle_mismatch": True, "shippingCode": dk}
            frozen_pairs: list[tuple[str, int]] = []
            for pair in snap_obj["frozen_line_qtys"]:
                if isinstance(pair, (list, tuple)) and len(pair) == 2 and str(pair[0]).strip():
                    q_int = _parse_strict_int(pair[1])
                    if q_int is None or q_int <= 0:
                        return {"bundle_mismatch": True, "shippingCode": dk}
                    frozen_pairs.append((str(pair[0]).strip(), q_int))
                else:
                    return {"bundle_mismatch": True, "shippingCode": dk}
            if not frozen_pairs:
                # R3-P0-03: Empty frozen_line_qtys MUST be rejected explicitly
                return {"bundle_mismatch": True, "shippingCode": dk}
            frozen_line_qtys_tuple = tuple(sorted(frozen_pairs))
            # P1-04: Verify exact active item composition & quantities (not subset) and no active claim
            active_matched: list[dict[str, Any]] = []
            for it in matched_items:
                ist = str(it.get("itemStatus") or "").strip().upper()
                if ist in ("CANCELED", "RETURNED", "EXCHANGED"):
                    continue
                if it.get("claimStatus") or str(it.get("marketCancelRequest") or "").strip().upper() in ("T", "Y", "TRUE", "1"):
                    return {"bundle_mismatch": True, "shippingCode": dk}
                raw_cq = it.get("claimQuantity")
                if raw_cq not in (None, "", 0, "0"):
                    return {"bundle_mismatch": True, "shippingCode": dk}
                if ist.startswith("UNKNOWN_STAT_") or ist in ("MIXED_STATUS_HOLD", "SHIPPING_HOLD"):
                    return {"bundle_mismatch": True, "shippingCode": dk}
                active_matched.append(it)
            current_qtys = compute_effective_line_qtys(active_matched)
            if current_qtys != frozen_line_qtys_tuple:
                return {"bundle_mismatch": True, "shippingCode": dk}

        if not matched_oid:
            return None
        codes = [
            str(it.get("orderItemCode") or it.get("order_item_code") or "").strip()
            for it in matched_items
            if str(it.get("itemStatus") or "").strip().upper() not in ("CANCELED", "RETURNED", "EXCHANGED")
            and str(it.get("orderItemCode") or it.get("order_item_code") or "").strip()
        ]
        return {
            "orderId": matched_oid,
            "shippingCode": dk,
            "shopNo": matched_shop_no,
            "orderItemCodes": codes,
            "orderItems": matched_items,
            "frozenLineQtys": frozen_line_qtys_tuple,
        }

    def _make_confirm_fn_for(
        self,
        account_code: str,
        adapter: ChannelAdapter,
        *,
        run_id: Optional[int] = None,
        require_remote_precheck: bool = True,
    ) -> Any:
        if isinstance(adapter, ElevenStChannelAdapter):
            return adapter.make_confirm_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_st_delivery_context(ac, dk, run_id=rid)
            )
        if isinstance(adapter, Cafe24ChannelAdapter):
            return adapter.make_confirm_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_cf_delivery_context(ac, dk, run_id=rid),
                require_remote_precheck=require_remote_precheck,
            )
        return adapter.make_confirm_fn()

    def _make_confirm_reconcile_fn_for(
        self, account_code: str, adapter: ChannelAdapter, *, run_id: Optional[int] = None
    ) -> Any:
        if isinstance(adapter, ElevenStChannelAdapter):
            return adapter.make_confirm_reconcile_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_st_delivery_context(ac, dk, run_id=rid)
            )
        if isinstance(adapter, Cafe24ChannelAdapter):
            return adapter.make_confirm_reconcile_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_cf_delivery_context(ac, dk, run_id=rid)
            )
        return adapter.make_confirm_reconcile_fn()

    def _make_invoice_register_fn_for(
        self,
        account_code: str,
        adapter: ChannelAdapter,
        *,
        run_id: Optional[int] = None,
        require_remote_precheck: bool = True,
    ) -> Any:
        if isinstance(adapter, Cafe24ChannelAdapter):
            return adapter.make_invoice_register_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_cf_delivery_context(ac, dk, run_id=rid),
                require_remote_precheck=require_remote_precheck,
            )
        return adapter.make_invoice_register_fn()

    def _make_invoice_reconcile_fn_for(
        self, account_code: str, adapter: ChannelAdapter, *, run_id: Optional[int] = None
    ) -> Any:
        if isinstance(adapter, ElevenStChannelAdapter):
            return adapter.make_invoice_reconcile_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_st_delivery_context(ac, dk, run_id=rid)
            )
        if isinstance(adapter, Cafe24ChannelAdapter):
            return adapter.make_invoice_reconcile_fn(
                order_lookup_fn=lambda dk, ac=account_code, rid=run_id: self._lookup_cf_delivery_context(ac, dk, run_id=rid)
            )
        return adapter.make_invoice_reconcile_fn()

    def _require_adapter(self, account_code: str) -> ChannelAdapter:
        adapter = self.adapters.get(account_code)
        if adapter is None:
            raise ValueError(f"NO_ADAPTER_CONFIGURED:{account_code}")
        return adapter

    def _load_account_orders(self, account_code: str) -> tuple[int, str, list[dict[str, Any]]]:
        with self.db.read_connection() as conn:
            arow = conn.execute(
                """
                SELECT a.account_id, c.channel_prefix
                FROM accounts a JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_code = ?
                """,
                (account_code,),
            ).fetchone()
            if arow is None:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            account_id = int(arow["account_id"])
            ch_prefix = str(arow["channel_prefix"])
            rows = [
                {
                    "order_pk": int(r["order_pk"]),
                    "external_order_id": str(r["external_order_id"]),
                    "doc": json.loads(r["latest_doc_json"]),
                    "last_work_id": r["last_work_id"],
                    "source_observed_at_utc": r["source_observed_at_utc"],
                    "updated_at_utc": r["updated_at_utc"],
                }
                for r in conn.execute(
                    "SELECT order_pk, external_order_id, latest_doc_json, last_work_id, source_observed_at_utc, updated_at_utc FROM orders WHERE account_id = ? ORDER BY order_pk",
                    (account_id,),
                ).fetchall()
            ]
        return account_id, ch_prefix, rows

    def _recover_trustworthy_stream_cursor(
        self,
        account_id: int,
        stream_name: str,
        cp_info: dict[str, Any],
        cutoff: datetime,
    ) -> Optional[str]:
        """R12-F03: Recover a corrupt future cursor strictly from THIS stream's own trustworthy evidence <= cutoff."""
        best_dt: Optional[datetime] = None

        def _consider(ts_raw: Optional[str]) -> None:
            nonlocal best_dt
            if not ts_raw:
                return
            try:
                dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
                dt_kst = dt.astimezone(KST) if dt.tzinfo else dt.replace(tzinfo=KST)
                if dt_kst <= cutoff and (best_dt is None or dt_kst > best_dt):
                    best_dt = dt_kst
            except Exception:
                return

        # 1) Stream's own recorded max_succeeded_end (if <= cutoff)
        req_scope = cp_info.get("required_scope") or {}
        if isinstance(req_scope, dict):
            _consider(req_scope.get("max_succeeded_end"))

        # 2) Stream's own committed ENVELOPE records in api_business_results (for THIS operation_name only)
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT abr.scope_json, abr.payload_json
                FROM api_business_results abr
                JOIN work_executions we ON abr.work_id = we.work_id
                WHERE abr.account_id = ?
                  AND abr.operation_name = ?
                  AND abr.result_kind = 'ENVELOPE'
                  AND we.status IN ('SUCCESS', 'PARTIAL')
                ORDER BY abr.result_id DESC
                LIMIT 50
                """,
                (account_id, stream_name),
            ).fetchall()
        for r in rows:
            try:
                scope_obj = json.loads(r["scope_json"]) if r["scope_json"] else {}
            except Exception:
                scope_obj = {}
            if isinstance(scope_obj, dict) and scope_obj.get("max_succeeded_end"):
                _consider(str(scope_obj["max_succeeded_end"]))
            try:
                payload = json.loads(r["payload_json"])
            except Exception:
                payload = {}
            found_param = False
            if isinstance(payload, dict):
                url_str = str(payload.get("url") or "")
                if url_str:
                    qs = parse_qs(urlparse(url_str).query)
                    for key in ("lastChangedTo", "to", "endDateTime"):
                        vals = qs.get(key)
                        if vals:
                            _consider(vals[0])
                            found_param = True
                if not found_param:
                    for key in ("lastChangedTo", "to", "end_iso", "checkpoint_cursor"):
                        if payload.get(key):
                            _consider(str(payload[key]))
                            found_param = True
            # R12-F03: Never use recorded_at_utc (DB save time) as query completion range.

        return best_dt.replace(microsecond=0).isoformat() if best_dt is not None else None

    def _primary_checkpoint_stream(self, channel_prefix: str) -> str:
        if channel_prefix == "CP":
            return "CP_LIST_ACCEPT"
        if channel_prefix == "ST":
            return "ST_COMPLETE"
        if channel_prefix == "CF":
            return "CF_ORDERS_ORDER_DATE"
        return "NV_CHANGED"

    def run_day_start_or_sync(
        self,
        account_code: str,
        work_date: date,
        *,
        mode: str = "DAY_START",
        scope: str = "AUTO",
        cutoff_kst: Optional[datetime] = None,
        existing_work: Optional[WorkAllocation] = None,
        finish_work: bool = True,
    ) -> dict[str, Any]:
        adapter = self._require_adapter(account_code)
        mode_u = mode.upper()
        scope_u = scope.upper()
        if scope_u == "AUTO":
            if mode_u == "DAY_START":
                resolved_scope = "FULL"
            elif mode_u == "PRE_CLOSE":
                resolved_scope = "PRE_CLOSE"
            else:
                resolved_scope = "INCREMENTAL"
        else:
            resolved_scope = scope_u

        # F13: Resolve KST fixed cutoff, independent per-stream checkpoints, and unrecovered failed ranges
        cutoff = cutoff_kst or compute_kst_cutoff(work_date, now_kst=datetime.now(KST))
        account_id, ch_prefix, existing_orders = self._load_account_orders(account_code)
        open_refresh_ord_nos: list[str] = []
        if isinstance(adapter, (ElevenStChannelAdapter, Cafe24ChannelAdapter)) and resolved_scope in ("FULL", "INCREMENTAL"):
            for eo in existing_orders:
                e_oid = str(eo.get("external_order_id") or "").strip()
                if not e_oid:
                    continue
                doc = eo.get("doc")
                if not isinstance(doc, dict):
                    continue
                e_st = str(doc.get("status") or "").strip().upper()
                ships = doc.get("shipments")
                has_open = e_st in ("", "PAYED", "PREPARING", "ACCEPT")
                if isinstance(ships, list) and ships:
                    has_open = any(
                        isinstance(sh, dict)
                        and str(sh.get("status") or "").strip().upper() in ("", "PAYED", "PREPARING", "ACCEPT")
                        for sh in ships
                    )
                if has_open and e_oid not in open_refresh_ord_nos:
                    open_refresh_ord_nos.append(e_oid)
        cp_details = self.order_store.get_checkpoint_details(account_id)
        stream_checkpoints: dict[str, Optional[str]] = {}
        corrupt_unrecoverable_streams: set[str] = set()
        for s_name, d_info in cp_details.items():
            raw_cur = d_info.get("checkpoint_cursor")
            cur_dt: Optional[datetime] = None
            if raw_cur:
                try:
                    parsed_dt = datetime.fromisoformat(str(raw_cur).replace("Z", "+00:00"))
                    cur_dt = parsed_dt.astimezone(KST) if parsed_dt.tzinfo else parsed_dt.replace(tzinfo=KST)
                except Exception:
                    cur_dt = None
            if cur_dt is not None and cur_dt > cutoff:
                # R12-F03: Corrupt future checkpoint detected for THIS specific stream.
                # Recover strictly from THIS stream's own trustworthy completed range <= cutoff
                # (never from account-wide work_executions); if none exists, mark unrecoverable
                # so the confirmed initial lookback contract (e.g. Naver 10-day FULL) is executed.
                recovered_cur = self._recover_trustworthy_stream_cursor(
                    account_id, s_name, d_info, cutoff
                )
                stream_checkpoints[s_name] = recovered_cur
                if recovered_cur is None:
                    corrupt_unrecoverable_streams.add(s_name)
            else:
                stream_checkpoints[s_name] = raw_cur

        if corrupt_unrecoverable_streams and scope_u != "PRE_CLOSE":
            # Confirmed initial contract recovery (e.g. Naver 10-day FULL for unrecoverable streams)
            resolved_scope = "FULL"

        pending_failed_ranges = {
            s: d["pending_failed_ranges"]
            for s, d in cp_details.items()
            if d.get("pending_failed_ranges")
        }
        checkpoint_iso = stream_checkpoints.get(self._primary_checkpoint_stream(ch_prefix))
        pending_discovery_ids = [
            str(d["external_key"]) for d in self.order_store.list_pending_discoveries(account_id)
        ]

        _scope_ko_map = {
            "FULL": "전체 조회",
            "PRE_CLOSE": "마감 전 최신화",
            "INCREMENTAL": "증분 조회",
        }
        _scope_ko = _scope_ko_map.get(resolved_scope, "표준 조회")
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="QUERY",
            account_code=account_code,
            work_code=existing_work.work_code if existing_work else None,
            execution_code=existing_work.execution_code if existing_work else None,
            message_ko=f"[{account_code}] 주문조회 시작 ({_scope_ko}, 기준시각 {cutoff.strftime('%H:%M:%S')})",
        )
        _failed_range_cnt = sum(len(v) for v in pending_failed_ranges.values())
        if _failed_range_cnt > 0 or pending_discovery_ids:
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code=account_code,
                work_code=existing_work.work_code if existing_work else None,
                execution_code=existing_work.execution_code if existing_work else None,
                message_ko=(
                    f"[{account_code}] 이전 미완료 구간/발견 자동 복구 포함 "
                    f"(실패구간 {_failed_range_cnt}건, 미반영발견 {len(pending_discovery_ids)}건)"
                ),
            )

        if resolved_scope in ("FULL", "INCREMENTAL", "PRE_CLOSE"):
            if resolved_scope == "FULL":
                if isinstance(adapter, (ElevenStChannelAdapter, Cafe24ChannelAdapter)):
                    streams = adapter.fetch_full_orders(
                        work_date,
                        checkpoint_iso=checkpoint_iso,
                        stream_checkpoints=stream_checkpoints,
                        pending_failed_ranges=pending_failed_ranges,
                        pending_discovery_ids=pending_discovery_ids,
                        cutoff_kst=cutoff,
                        open_order_ids=open_refresh_ord_nos,
                    )
                else:
                    streams = adapter.fetch_full_orders(
                        work_date,
                        checkpoint_iso=checkpoint_iso,
                        stream_checkpoints=stream_checkpoints,
                        pending_failed_ranges=pending_failed_ranges,
                        pending_discovery_ids=pending_discovery_ids,
                        cutoff_kst=cutoff,
                    )
            elif resolved_scope == "PRE_CLOSE":
                streams = adapter.fetch_pre_close_orders(
                    work_date,
                    checkpoint_iso=checkpoint_iso,
                    stream_checkpoints=stream_checkpoints,
                    pending_failed_ranges=pending_failed_ranges,
                    pending_discovery_ids=pending_discovery_ids,
                    cutoff_kst=cutoff,
                )
            else:
                if isinstance(adapter, (ElevenStChannelAdapter, Cafe24ChannelAdapter)):
                    streams = adapter.fetch_incremental_q_orders(
                        work_date,
                        checkpoint_iso=checkpoint_iso,
                        stream_checkpoints=stream_checkpoints,
                        pending_failed_ranges=pending_failed_ranges,
                        pending_discovery_ids=pending_discovery_ids,
                        cutoff_kst=cutoff,
                        open_order_ids=open_refresh_ord_nos,
                    )
                else:
                    streams = adapter.fetch_incremental_q_orders(
                        work_date,
                        checkpoint_iso=checkpoint_iso,
                        stream_checkpoints=stream_checkpoints,
                        pending_failed_ranges=pending_failed_ranges,
                        pending_discovery_ids=pending_discovery_ids,
                        cutoff_kst=cutoff,
                    )
            out = self.sync_service.run_multi_stream_sync(
                account_code,
                work_date,
                streams=[(st_name, (lambda r=rr: r)) for st_name, rr in streams],
                mark_day_start_sync=(mode_u == "DAY_START"),
                existing_work=existing_work,
                finish_work=finish_work,
                checkpoint_cursor=cutoff.isoformat(),
                trace_consumer=adapter.consume_http_traces,
            )
            checklist_snapshot_saved = True
            checklist_snapshot_error: Optional[str] = None
            if self.master_repo is not None and out.work.work_kind == WorkKind.Q:
                try:
                    self._capture_q_checklist_snapshot(
                        account_id=account_id,
                        account_code=account_code,
                        channel_prefix=ch_prefix,
                        work_date_iso=work_date.isoformat(),
                        work_id=out.work.work_id,
                    )
                except Exception as exc:
                    checklist_snapshot_saved = False
                    checklist_snapshot_error = f"{type(exc).__name__}: {exc}"
                    self.logger.emit(
                        level="WARNING",
                        category="IMPORTANT_NOTICE",
                        phase="PACKING",
                        account_code=account_code,
                        work_code=out.work.work_code,
                        message_ko=(
                            f"[{account_code}] 주문조회 및 DB 반영은 완료되었으나 "
                            f"{out.work.work_code} 회차 체크리스트 계산 결과 저장에 실패했습니다 ({checklist_snapshot_error})."
                        ),
                        next_action_ko=(
                            "외부 API를 다시 호출할 필요는 없습니다. "
                            "해당 회차 증감 체크리스트 대신 '당일 누적' 또는 '미마감 잔여' 체크리스트로 현재 작업량을 확인하세요."
                        ),
                        details={"work_id": out.work.work_id, "error": checklist_snapshot_error},
                    )
            final_status = (
                "PARTIAL"
                if (not checklist_snapshot_saved and out.status == "SUCCESS")
                else out.status
            )
            return {
                "status": final_status,
                "orders_sync_status": out.status,
                "checklist_snapshot_saved": checklist_snapshot_saved,
                "checklist_snapshot_error": checklist_snapshot_error,
                "account_code": account_code,
                "scope": resolved_scope,
                "work_id": out.work.work_id,
                "work_code": out.work.work_code,
                "streams_executed": [st for st, _ in streams],
                "orders_inserted": out.orders_inserted,
                "orders_updated": out.orders_updated,
                "orders_unchanged": out.orders_unchanged,
                "failed_attempts": out.failed_attempts,
                "prior_open_sessions": list(out.prior_open_sessions),
                "prior_pending_discoveries": out.prior_pending_count,
                "remaining_pending_discoveries": out.remaining_pending_discoveries,
                "scope_complete": out.scope_complete,
                "observed_order_ids": list(out.observed_order_ids),
                "observed_delivery_keys": list(out.observed_delivery_keys),
                "verified_delivery_keys": list(out.verified_delivery_keys),
                "verified_order_delivery_pairs": [list(p) for p in out.verified_order_delivery_pairs],
                "cutoff_kst": cutoff.isoformat(),
            }

        stream = f"{adapter.channel_prefix}_ORDERS"
        if mode_u in ("Q", "PRE_CLOSE"):
            out = self.sync_service.run_query_q(
                account_code,
                work_date,
                stream_name=stream,
                reader_fn=lambda: adapter.fetch_orders(work_date),
                checkpoint_cursor=cutoff.isoformat(),
            )
        else:
            out = self.sync_service.day_start(
                account_code,
                work_date,
                stream_name=stream,
                reader_fn=lambda: adapter.fetch_orders(work_date),
                checkpoint_cursor=cutoff.isoformat(),
            )
        return {
            "status": out.status,
            "account_code": out.account_code,
            "scope": "STANDARD",
            "work_id": out.work.work_id,
            "work_code": out.work.work_code,
            "orders_inserted": out.orders_inserted,
            "orders_updated": out.orders_updated,
            "orders_unchanged": out.orders_unchanged,
            "failed_attempts": out.failed_attempts,
            "prior_open_sessions": list(out.prior_open_sessions),
            "prior_pending_discoveries": out.prior_pending_count,
            "observed_order_ids": list(out.observed_order_ids),
            "observed_delivery_keys": list(out.observed_delivery_keys),
            "verified_delivery_keys": list(out.verified_delivery_keys),
            "verified_order_delivery_pairs": [list(p) for p in out.verified_order_delivery_pairs],
            "cutoff_kst": cutoff.isoformat(),
        }

    def run_pending_recovery(
        self,
        account_code: str,
        work_date: date,
        *,
        cutoff_kst: Optional[datetime] = None,
        existing_work: Optional[WorkAllocation] = None,
        finish_work: bool = True,
    ) -> dict[str, Any]:
        """Execute recovery-only sync for unrecovered failed ranges and pending discoveries (no regular polling)."""
        adapter = self._require_adapter(account_code)
        cutoff = cutoff_kst or compute_kst_cutoff(work_date, now_kst=datetime.now(KST))
        account_id, ch_prefix, _ = self._load_account_orders(account_code)
        cp_details = self.order_store.get_checkpoint_details(account_id)
        pending_failed_ranges = {
            s: d["pending_failed_ranges"]
            for s, d in cp_details.items()
            if d.get("pending_failed_ranges")
        }
        pending_discovery_ids = [
            str(d["external_key"]) for d in self.order_store.list_pending_discoveries(account_id)
        ]
        failed_range_cnt = sum(len(v) for v in pending_failed_ranges.values())
        disc_cnt = len(pending_discovery_ids)

        if failed_range_cnt == 0 and disc_cnt == 0:
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code=account_code,
                work_code=existing_work.work_code if existing_work else None,
                execution_code=existing_work.execution_code if existing_work else None,
                message_ko=f"[{account_code}] 자동 복구 대상 없음 (미완료 실패 구간 0건, 미반영 발견 0건)",
            )
            return {
                "status": "NOOP",
                "account_code": account_code,
                "scope": "RECOVERY_ONLY",
                "streams_executed": [],
                "pending_failed_ranges_before": 0,
                "remaining_failed_ranges": 0,
                "prior_pending_discoveries": 0,
                "remaining_pending_discoveries": 0,
                "scope_complete": True,
                "cutoff_kst": cutoff.isoformat(),
                "summary_ko": "복구할 미완료 실패 구간이나 미반영 발견 건이 없습니다.",
            }

        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="QUERY",
            account_code=account_code,
            work_code=existing_work.work_code if existing_work else None,
            execution_code=existing_work.execution_code if existing_work else None,
            message_ko=(
                f"[{account_code}] 자동 복구 전용 실행 시작 "
                f"(실패구간 {failed_range_cnt}건, 미반영발견 {disc_cnt}건, 기준시각 {cutoff.strftime('%H:%M:%S')})"
            ),
        )

        fetch_fn = getattr(adapter, "fetch_pending_recovery_orders", None)
        if fetch_fn is None:
            raise RuntimeError(f"Adapter for {account_code} does not support recovery-only sync")

        streams = fetch_fn(
            work_date,
            pending_failed_ranges=pending_failed_ranges,
            pending_discovery_ids=pending_discovery_ids,
            cutoff_kst=cutoff,
        )
        if not streams:
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code=account_code,
                work_code=existing_work.work_code if existing_work else None,
                execution_code=existing_work.execution_code if existing_work else None,
                message_ko=f"[{account_code}] 실행 가능한 자동 복구 대상 구간이 없습니다.",
            )
            return {
                "status": "NOOP",
                "account_code": account_code,
                "scope": "RECOVERY_ONLY",
                "streams_executed": [],
                "pending_failed_ranges_before": failed_range_cnt,
                "remaining_failed_ranges": failed_range_cnt,
                "prior_pending_discoveries": disc_cnt,
                "remaining_pending_discoveries": disc_cnt,
                "scope_complete": False,
                "cutoff_kst": cutoff.isoformat(),
                "summary_ko": "실행 가능한 자동 복구 대상 구간이 없습니다.",
            }

        out = self.sync_service.run_multi_stream_sync(
            account_code,
            work_date,
            streams=[(st_name, (lambda r=rr: r)) for st_name, rr in streams],
            mark_day_start_sync=False,
            existing_work=existing_work,
            finish_work=finish_work,
            checkpoint_cursor=cutoff.isoformat(),
            trace_consumer=adapter.consume_http_traces,
        )
        checklist_snapshot_saved = True
        checklist_snapshot_error: Optional[str] = None
        if self.master_repo is not None and out.work.work_kind == WorkKind.Q:
            try:
                self._capture_q_checklist_snapshot(
                    account_id=account_id,
                    account_code=account_code,
                    channel_prefix=ch_prefix,
                    work_date_iso=work_date.isoformat(),
                    work_id=out.work.work_id,
                )
            except Exception as exc:
                checklist_snapshot_saved = False
                checklist_snapshot_error = f"{type(exc).__name__}: {exc}"
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="PACKING",
                    account_code=account_code,
                    work_code=out.work.work_code,
                    message_ko=(
                        f"[{account_code}] 자동 복구 및 DB 반영은 완료되었으나 "
                        f"{out.work.work_code} 회차 체크리스트 계산 결과 저장에 실패했습니다 ({checklist_snapshot_error})."
                    ),
                    next_action_ko=(
                        "외부 API를 다시 호출할 필요는 없습니다. "
                        "해당 회차 증감 체크리스트 대신 '당일 누적' 또는 '미마감 잔여' 체크리스트로 현재 작업량을 확인하세요."
                    ),
                    details={"work_id": out.work.work_id, "error": checklist_snapshot_error},
                )
        after_cp_details = self.order_store.get_checkpoint_details(account_id)
        remaining_failed_ranges = sum(
            len(d.get("pending_failed_ranges") or []) for d in after_cp_details.values()
        )
        final_status = (
            "PARTIAL"
            if (not checklist_snapshot_saved and out.status == "SUCCESS")
            else out.status
        )
        return {
            "status": final_status,
            "orders_sync_status": out.status,
            "checklist_snapshot_saved": checklist_snapshot_saved,
            "checklist_snapshot_error": checklist_snapshot_error,
            "account_code": account_code,
            "scope": "RECOVERY_ONLY",
            "work_id": out.work.work_id,
            "work_code": out.work.work_code,
            "streams_executed": [st for st, _ in streams],
            "orders_inserted": out.orders_inserted,
            "orders_updated": out.orders_updated,
            "orders_unchanged": out.orders_unchanged,
            "failed_attempts": out.failed_attempts,
            "pending_failed_ranges_before": failed_range_cnt,
            "remaining_failed_ranges": remaining_failed_ranges,
            "prior_pending_discoveries": out.prior_pending_count,
            "remaining_pending_discoveries": out.remaining_pending_discoveries,
            "scope_complete": out.scope_complete,
            "observed_order_ids": list(out.observed_order_ids),
            "observed_delivery_keys": list(out.observed_delivery_keys),
            "verified_delivery_keys": list(out.verified_delivery_keys),
            "verified_order_delivery_pairs": [list(p) for p in out.verified_order_delivery_pairs],
            "cutoff_kst": cutoff.isoformat(),
        }

    def _load_target_accounts(
        self, account_code: Optional[str]
    ) -> list[tuple[int, str, str]]:
        scope = (account_code or "").strip()
        with self.db.read_connection() as conn:
            if not scope or scope.upper() == "ALL":
                rows = conn.execute(
                    """
                    SELECT a.account_id, a.account_code, c.channel_prefix
                    FROM accounts a
                    JOIN channels c ON a.channel_id = c.channel_id
                    WHERE a.is_active = 1
                    ORDER BY a.account_code
                    """
                ).fetchall()
                return [
                    (int(r["account_id"]), str(r["account_code"]), str(r["channel_prefix"]))
                    for r in rows
                ]
            arow = conn.execute(
                """
                SELECT a.account_id, a.account_code, c.channel_prefix
                FROM accounts a
                JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_code = ?
                """,
                (scope,),
            ).fetchone()
            if arow is None:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{scope}")
            return [(int(arow["account_id"]), str(arow["account_code"]), str(arow["channel_prefix"]))]

    def _load_account_orders_for_work_date(
        self, account_id: int, work_date_iso: str
    ) -> list[dict[str, Any]]:
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT o.order_pk, o.external_order_id, o.latest_doc_json, o.last_work_id,
                       o.source_observed_at_utc, o.updated_at_utc
                FROM orders o
                LEFT JOIN work_executions we ON o.last_work_id = we.work_id
                LEFT JOIN business_days bd ON we.business_day_id = bd.business_day_id
                WHERE o.account_id = ?
                  AND (bd.work_date IS NULL OR bd.work_date <= ?)
                ORDER BY o.order_pk
                """,
                (account_id, work_date_iso),
            ).fetchall()
        return [
            {
                "order_pk": int(r["order_pk"]),
                "external_order_id": str(r["external_order_id"]),
                "doc": json.loads(r["latest_doc_json"]),
                "last_work_id": r["last_work_id"],
                "source_observed_at_utc": r["source_observed_at_utc"],
                "updated_at_utc": r["updated_at_utc"],
            }
            for r in rows
        ]

    def _load_frozen_demand_items(
        self,
        *,
        account_ids: list[int],
        work_date_iso: str,
        run_id: Optional[int] = None,
        latest_run_only: bool = False,
    ) -> tuple[list[Any], Optional[int]]:
        if not account_ids:
            return [], run_id
        placeholders = ",".join("?" for _ in account_ids)
        with self.db.read_connection() as conn:
            resolved_run_id = run_id
            if resolved_run_id is None and latest_run_only:
                rrow = conn.execute(
                    f"""
                    SELECT cr.run_id
                    FROM close_runs cr
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    WHERE bd.work_date = ? AND s.account_id IN ({placeholders})
                    ORDER BY cr.run_id DESC LIMIT 1
                    """,
                    (work_date_iso, *account_ids),
                ).fetchone()
                if rrow is None:
                    return [], None
                resolved_run_id = int(rrow["run_id"])

            if resolved_run_id is not None:
                rows = conn.execute(
                    f"""
                    SELECT rd.account_id, a.account_code, c.channel_prefix,
                           rd.external_order_id, rd.delivery_key,
                           rd.current_status, rd.plan_snapshot_json
                    FROM run_deliveries rd
                    JOIN accounts a ON rd.account_id = a.account_id
                    JOIN channels c ON a.channel_id = c.channel_id
                    WHERE rd.run_id = ?
                      AND rd.account_id IN ({placeholders})
                      AND rd.current_status != 'REVISED_CANCELLED'
                    ORDER BY rd.run_delivery_id
                    """,
                    (resolved_run_id, *account_ids),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""
                    SELECT rd.account_id, a.account_code, c.channel_prefix,
                           rd.external_order_id, rd.delivery_key,
                           rd.current_status, rd.plan_snapshot_json
                    FROM run_deliveries rd
                    JOIN close_runs cr ON rd.run_id = cr.run_id
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    JOIN accounts a ON rd.account_id = a.account_id
                    JOIN channels c ON a.channel_id = c.channel_id
                    WHERE bd.work_date = ?
                      AND rd.account_id IN ({placeholders})
                      AND rd.current_status != 'REVISED_CANCELLED'
                    ORDER BY rd.run_delivery_id
                    """,
                    (work_date_iso, *account_ids),
                ).fetchall()
        dict_rows = [dict(r) for r in rows]
        return demand_items_from_frozen_rows(dict_rows), resolved_run_id

    def _find_failed_or_missing_accounts(
        self,
        target_accounts: list[tuple[int, str, str]],
        work_date_iso: str,
    ) -> list[str]:
        issues: list[str] = []
        with self.db.read_connection() as conn:
            for account_id, acc_code, _ch_prefix in target_accounts:
                qrow = conn.execute(
                    """
                    SELECT we.status
                    FROM work_executions we
                    JOIN business_days bd ON we.business_day_id = bd.business_day_id
                    WHERE we.account_id = ?
                      AND bd.work_date = ?
                      AND we.work_kind = 'Q'
                    ORDER BY we.work_id DESC LIMIT 1
                    """,
                    (account_id, work_date_iso),
                ).fetchone()
                if qrow is None:
                    issues.append(f"{acc_code} (당일 미조회)")
                    continue
                q_status = str(qrow["status"])
                if q_status != "SUCCESS":
                    issues.append(f"{acc_code} (조회 {status_label_ko(q_status)})")
                    continue
                pending_disc = self.order_store.list_pending_discoveries(account_id)
                cp_details = self.order_store.get_checkpoint_details(account_id)
                has_failed_ranges = any(
                    bool(d.get("pending_failed_ranges")) for d in cp_details.values()
                )
                if pending_disc or has_failed_ranges:
                    issues.append(f"{acc_code} (미반영/실패구간 잔존)")
        return issues

    @staticmethod
    def _apply_inverse_diff(doc: dict[str, Any], diff: dict[str, Any]) -> None:
        """Apply inverse of merge_order_documents diff in-place to reconstruct prior order document."""
        for k, v in diff.items():
            if k == "__buyer_group__" and isinstance(v, dict):
                StaffWorkflowController._apply_inverse_diff(doc, v)
            elif isinstance(v, dict) and "old" in v:
                if v["old"] == "__MISSING__":
                    doc.pop(k, None)
                else:
                    doc[k] = copy.deepcopy(v["old"])
            elif isinstance(v, dict) and isinstance(doc.get(k), dict):
                StaffWorkflowController._apply_inverse_diff(doc[k], v)

    def _build_q_cutoff_state(
        self,
        *,
        target_accounts: list[tuple[int, str, str]],
        work_date_iso: str,
        include_latest_q: bool,
    ) -> tuple[list[Any], list[Any]]:
        """Pure read-only DB reconstruction of (planned_deliveries, frozen_items) at each account's latest Q boundary.

        - include_latest_q=True  : exact state AT latest Q completion (rolls back events with work_id > latest_q_work_id,
                                   so later P/F close-refresh mutations NEVER leak into the Q round's delta).
        - include_latest_q=False : exact state immediately BEFORE latest Q (rolls back events with work_id >= latest_q_work_id).
        """
        planned_all: list[Any] = []
        frozen_all: list[Any] = []
        with self.db.read_connection() as conn:
            for account_id, acc_code, ch_prefix in target_accounts:
                qrow = conn.execute(
                    """
                    SELECT we.work_id
                    FROM work_executions we
                    JOIN business_days bd ON we.business_day_id = bd.business_day_id
                    WHERE we.account_id = ?
                      AND bd.work_date = ?
                      AND we.work_kind = 'Q'
                    ORDER BY we.work_id DESC LIMIT 1
                    """,
                    (account_id, work_date_iso),
                ).fetchone()
                latest_q_work_id = int(qrow["work_id"]) if qrow is not None else None

                orders = self._load_account_orders_for_work_date(account_id, work_date_iso)

                if latest_q_work_id is None:
                    # No Q work executed today for this account -> at_q == before_q (0 delta)
                    frozen_keys = self.close_service.active_frozen_delivery_keys(account_id)
                    planned_all.extend(
                        plan_deliveries_for_orders(
                            account_code=acc_code,
                            channel_prefix=ch_prefix,
                            orders=orders,
                            master_repo=self.master_repo,
                            contract_id=self.contract_id,
                            already_frozen_delivery_keys=frozen_keys,
                        )
                    )
                    f_items, _ = self._load_frozen_demand_items(
                        account_ids=[account_id],
                        work_date_iso=work_date_iso,
                    )
                    frozen_all.extend(f_items)
                    continue

                ev_op = ">" if include_latest_q else ">="
                frz_op = "<=" if include_latest_q else "<"

                ev_rows = conn.execute(
                    f"""
                    SELECT order_pk, event_type, changed_fields_json
                    FROM order_change_events
                    WHERE account_id = ?
                      AND work_id IS NOT NULL
                      AND work_id {ev_op} ?
                    ORDER BY event_id DESC
                    """,
                    (account_id, latest_q_work_id),
                ).fetchall()
                events_by_pk: dict[int, list[dict[str, Any]]] = {}
                for er in ev_rows:
                    events_by_pk.setdefault(int(er["order_pk"]), []).append(dict(er))

                cutoff_orders: list[dict[str, Any]] = []
                for o in orders:
                    evs = events_by_pk.get(int(o["order_pk"]))
                    if not evs:
                        cutoff_orders.append(o)
                        continue
                    if any(str(e["event_type"]).upper() == "CREATED" for e in evs):
                        continue
                    reverted_doc = copy.deepcopy(o["doc"])
                    for e in evs:
                        try:
                            diff = json.loads(e["changed_fields_json"])
                        except Exception:
                            diff = {}
                        if isinstance(diff, dict):
                            self._apply_inverse_diff(reverted_doc, diff)
                    cutoff_orders.append(
                        {
                            "order_pk": o["order_pk"],
                            "external_order_id": o["external_order_id"],
                            "doc": reverted_doc,
                            "last_work_id": o["last_work_id"],
                        }
                    )

                cutoff_frozen_rows = conn.execute(
                    f"""
                    SELECT rd.account_id, a.account_code, c.channel_prefix,
                           rd.external_order_id, rd.delivery_key,
                           rd.current_status, rd.plan_snapshot_json
                    FROM run_deliveries rd
                    JOIN close_runs cr ON rd.run_id = cr.run_id
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    JOIN accounts a ON rd.account_id = a.account_id
                    JOIN channels c ON a.channel_id = c.channel_id
                    WHERE bd.work_date = ?
                      AND rd.account_id = ?
                      AND cr.work_id {frz_op} ?
                      AND rd.current_status != 'REVISED_CANCELLED'
                    ORDER BY rd.run_delivery_id
                    """,
                    (work_date_iso, account_id, latest_q_work_id),
                ).fetchall()
                cutoff_frozen_items = demand_items_from_frozen_rows([dict(r) for r in cutoff_frozen_rows])
                frozen_all.extend(cutoff_frozen_items)

                all_cutoff_frozen_keys_rows = conn.execute(
                    f"""
                    SELECT DISTINCT rd.delivery_key
                    FROM run_deliveries rd
                    JOIN close_runs cr ON rd.run_id = cr.run_id
                    WHERE rd.account_id = ?
                      AND cr.work_id {frz_op} ?
                      AND rd.current_status != 'REVISED_CANCELLED'
                    """,
                    (account_id, latest_q_work_id),
                ).fetchall()
                cutoff_frozen_keys = frozenset(str(r["delivery_key"]) for r in all_cutoff_frozen_keys_rows)

                planned_all.extend(
                    plan_deliveries_for_orders(
                        account_code=acc_code,
                        channel_prefix=ch_prefix,
                        orders=cutoff_orders,
                        master_repo=self.master_repo,
                        contract_id=self.contract_id,
                        already_frozen_delivery_keys=cutoff_frozen_keys,
                    )
                )

        return planned_all, frozen_all

    @staticmethod
    def _serialize_demand_snapshot(snap: DeliveryDemandSnapshot) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for (acc_code, dkey), bmap in sorted(snap.items()):
            buckets_list = [
                [bk[0], bk[1], bk[2], bk[3], bk[4], bk[5], cnt]
                for bk, cnt in sorted(bmap.items(), key=lambda kv: (kv[0][0], -kv[0][1], kv[0][2]))
                if cnt > 0
            ]
            out.append({"account_code": acc_code, "delivery_key": dkey, "buckets": buckets_list})
        return out

    @staticmethod
    def _deserialize_demand_snapshot(raw_list: list[dict[str, Any]]) -> DeliveryDemandSnapshot:
        snap: DeliveryDemandSnapshot = {}
        for entry in raw_list or []:
            acc = str(entry["account_code"])
            dkey = str(entry["delivery_key"])
            bmap: dict[tuple[int, int, str, bool, str, Optional[str]], int] = {}
            for b in entry.get("buckets") or []:
                bk = (int(b[0]), int(b[1]), str(b[2]), bool(b[3]), str(b[4]), b[5])
                bmap[bk] = bmap.get(bk, 0) + int(b[6])
            snap[(acc, dkey)] = bmap
        return snap

    @staticmethod
    def _compute_delta_from_snapshots(
        curr_snap: DeliveryDemandSnapshot,
        prior_snap: DeliveryDemandSnapshot,
    ) -> tuple[dict[tuple[int, int, str, bool, str, Optional[str]], int], dict[tuple[int, int, str, bool, str, Optional[str]], int], int]:
        added: dict[tuple[int, int, str, bool, str, Optional[str]], int] = {}
        decreased: dict[tuple[int, int, str, bool, str, Optional[str]], int] = {}
        added_deliveries = 0
        for key_pair in sorted(set(curr_snap.keys()) | set(prior_snap.keys())):
            cb = curr_snap.get(key_pair, {})
            pb = prior_snap.get(key_pair, {})
            has_add = False
            for bk in set(cb.keys()) | set(pb.keys()):
                diff = cb.get(bk, 0) - pb.get(bk, 0)
                if diff > 0:
                    has_add = True
                    added[bk] = added.get(bk, 0) + diff
                elif diff < 0:
                    decreased[bk] = decreased.get(bk, 0) + (-diff)
            if has_add:
                added_deliveries += 1
        return added, decreased, added_deliveries

    def _load_saved_q_checklist_record(
        self, account_id: int, work_id: int
    ) -> Optional[dict[str, Any]]:
        with self.db.read_connection() as conn:
            row = conn.execute(
                """
                SELECT payload_json
                FROM api_business_results
                WHERE account_id = ?
                  AND work_id = ?
                  AND operation_name = 'CHECKLIST_Q_SNAPSHOT'
                  AND result_kind = 'BATCH_RESULT'
                ORDER BY result_id ASC LIMIT 1
                """,
                (account_id, work_id),
            ).fetchone()
        if row is None:
            return None
        try:
            obj = json.loads(row["payload_json"])
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None

    def _load_prev_q_demand_snapshot(
        self, account_id: int, work_date_iso: str, before_work_id: int
    ) -> Optional[DeliveryDemandSnapshot]:
        with self.db.read_connection() as conn:
            row = conn.execute(
                """
                SELECT abr.payload_json
                FROM api_business_results abr
                JOIN work_executions we ON abr.work_id = we.work_id
                JOIN business_days bd ON we.business_day_id = bd.business_day_id
                WHERE abr.account_id = ?
                  AND bd.work_date = ?
                  AND we.work_kind = 'Q'
                  AND we.work_id < ?
                  AND abr.operation_name = 'CHECKLIST_Q_SNAPSHOT'
                  AND abr.result_kind = 'BATCH_RESULT'
                ORDER BY we.work_id DESC, abr.result_id ASC LIMIT 1
                """,
                (account_id, work_date_iso, before_work_id),
            ).fetchone()
        if row is None:
            return None
        try:
            obj = json.loads(row["payload_json"])
            return self._deserialize_demand_snapshot(obj.get("demand_snapshot") or [])
        except Exception:
            return None

    def _capture_q_checklist_snapshot(
        self,
        *,
        account_id: int,
        account_code: str,
        channel_prefix: str,
        work_date_iso: str,
        work_id: int,
    ) -> dict[str, Any]:
        """Compute and persist immutable Q-round packing demand & incremental delta under existing work_id.

        If a snapshot for (account_id, work_id) already exists, returns it without recomputing so
        later ProductMaster edits or P/F close-refresh mutations NEVER alter a completed Q round.
        """
        existing = self._load_saved_q_checklist_record(account_id, work_id)
        if existing is not None:
            return existing

        target_one = [(account_id, account_code, channel_prefix)]
        at_q_planned, at_q_frozen = self._build_q_cutoff_state(
            target_accounts=target_one,
            work_date_iso=work_date_iso,
            include_latest_q=True,
        )
        curr_snap = snapshot_from_deliveries(at_q_planned, frozen_items=at_q_frozen)

        prior_snap = self._load_prev_q_demand_snapshot(account_id, work_date_iso, work_id)
        if prior_snap is None:
            before_q_planned, before_q_frozen = self._build_q_cutoff_state(
                target_accounts=target_one,
                work_date_iso=work_date_iso,
                include_latest_q=False,
            )
            prior_snap = snapshot_from_deliveries(before_q_planned, frozen_items=before_q_frozen)

        added, decreased, added_deliveries = self._compute_delta_from_snapshots(curr_snap, prior_snap)
        payload = {
            "work_date": work_date_iso,
            "work_id": work_id,
            "account_code": account_code,
            "demand_snapshot": self._serialize_demand_snapshot(curr_snap),
            "added_buckets": [
                [bk[0], bk[1], bk[2], bk[3], bk[4], bk[5], cnt]
                for bk, cnt in sorted(added.items(), key=lambda kv: (kv[0][0], -kv[0][1], kv[0][2]))
                if cnt > 0
            ],
            "decreased_buckets": [
                [bk[0], bk[1], bk[2], bk[3], bk[4], bk[5], cnt]
                for bk, cnt in sorted(decreased.items(), key=lambda kv: (kv[0][0], -kv[0][1], kv[0][2]))
                if cnt > 0
            ],
            "planned_delivery_count": added_deliveries,
        }
        self.order_store.record_api_business_result(
            account_id,
            "CHECKLIST_Q_SNAPSHOT",
            "BATCH_RESULT",
            payload,
            work_id=work_id,
            scope={"work_date": work_date_iso, "work_id": work_id},
        )
        return payload

    def _capture_preclose_checklist_snapshot(
        self,
        *,
        account_id: int,
        account_code: str,
        channel_prefix: str,
        work_date_iso: str,
        work_id: int,
    ) -> dict[str, Any]:
        """Capture immutable demand snapshot after PRE_CLOSE (P/F) refresh so checklist XLSX
        preserves orders pulled in during close as a distinct round instead of merging them
        into the next manual Q round.
        """
        frozen_items, _ = self._load_frozen_demand_items(
            account_ids=[account_id],
            work_date_iso=work_date_iso,
            run_id=None,
            latest_run_only=False,
        )
        orders = self._load_account_orders_for_work_date(account_id, work_date_iso)
        frozen_keys = self.close_service.active_frozen_delivery_keys(account_id)
        planned = plan_deliveries_for_orders(
            account_code=account_code,
            channel_prefix=channel_prefix,
            orders=orders,
            master_repo=self.master_repo,
            contract_id=self.contract_id,
            already_frozen_delivery_keys=frozen_keys,
        )
        curr_snap = snapshot_from_deliveries(planned, frozen_items=frozen_items)
        payload = {
            "work_date": work_date_iso,
            "work_id": work_id,
            "account_code": account_code,
            "demand_snapshot": self._serialize_demand_snapshot(curr_snap),
        }
        self.order_store.record_api_business_result(
            account_id,
            "CHECKLIST_PRECLOSE_SNAPSHOT",
            "BATCH_RESULT",
            payload,
            work_id=work_id,
            scope={"work_date": work_date_iso, "work_id": work_id},
        )
        return payload

    def _build_saved_incremental_checklist(
        self,
        *,
        target_accounts: list[tuple[int, str, str]],
        work_date_iso: str,
        title: str,
        held_deliveries: tuple[Any, ...],
        failed_or_missing_accounts: list[str],
    ) -> ChecklistDocument:
        """Build INCREMENTAL checklist strictly from each account's saved immutable Q-round snapshot."""
        per_account_buckets: dict[str, dict[tuple[int, int, str, bool, str, Optional[str]], int]] = {}
        decreased_buckets: dict[tuple[int, int, str, bool, str, Optional[str]], int] = {}
        total_planned_deliveries = 0

        effective_warnings = list(failed_or_missing_accounts)
        with self.db.read_connection() as conn:
            latest_q_map: dict[int, Optional[tuple[int, str]]] = {}
            for account_id, _acc_code, _ch_prefix in target_accounts:
                qrow = conn.execute(
                    """
                    SELECT we.work_id, we.work_code
                    FROM work_executions we
                    JOIN business_days bd ON we.business_day_id = bd.business_day_id
                    WHERE we.account_id = ?
                      AND bd.work_date = ?
                      AND we.work_kind = 'Q'
                    ORDER BY we.work_id DESC LIMIT 1
                    """,
                    (account_id, work_date_iso),
                ).fetchone()
                latest_q_map[account_id] = (
                    (int(qrow["work_id"]), str(qrow["work_code"]))
                    if qrow is not None
                    else None
                )

        for account_id, acc_code, _ch_prefix in target_accounts:
            q_info = latest_q_map.get(account_id)
            if q_info is None:
                continue
            q_wid, q_wcode = q_info
            rec = self._load_saved_q_checklist_record(account_id, q_wid)
            if rec is None:
                warn_msg = f"{acc_code} ({q_wcode} 회차 체크리스트 저장 결과 없음 — 당일 누적 확인 필요)"
                if warn_msg not in effective_warnings:
                    effective_warnings.append(warn_msg)
                continue
            total_planned_deliveries += int(rec.get("planned_delivery_count") or 0)
            for b in rec.get("added_buckets") or []:
                bk = (int(b[0]), int(b[1]), str(b[2]), bool(b[3]), str(b[4]), b[5])
                acc_map = per_account_buckets.setdefault(acc_code, {})
                acc_map[bk] = acc_map.get(bk, 0) + int(b[6])
            for b in rec.get("decreased_buckets") or []:
                bk = (int(b[0]), int(b[1]), str(b[2]), bool(b[3]), str(b[4]), b[5])
                decreased_buckets[bk] = decreased_buckets.get(bk, 0) + int(b[6])

        unified, by_channel, by_account = _aggregate_account_buckets(per_account_buckets)
        decreased_rows = _buckets_to_rows(decreased_buckets)
        return ChecklistDocument(
            title=title,
            mode="INCREMENTAL",
            unified_rows=unified,
            by_account_rows=by_account,
            total_boxes=sum(r.box_count for r in unified),
            planned_delivery_count=total_planned_deliveries,
            held_deliveries=held_deliveries,
            failed_or_missing_accounts=tuple(effective_warnings),
            by_channel_rows=by_channel,
            delta_decreased_rows=decreased_rows,
            work_date=work_date_iso,
            run_id=None,
        )

    def generate_checklist(
        self,
        account_code: Optional[str] = None,
        *,
        work_date: Optional[Union[date, str]] = None,
        mode: str = "DAILY_CUMULATIVE",
        run_id: Optional[int] = None,
        reset_incremental_baseline: bool = False,
    ) -> dict[str, Any]:
        if self.master_repo is None and mode != "FROZEN_CLOSE":
            raise ValueError("PRODUCT_MASTER_NOT_CONFIGURED")
        t0 = time.monotonic()
        if isinstance(work_date, date):
            work_date_iso = work_date.isoformat()
        elif isinstance(work_date, str) and work_date.strip():
            work_date_iso = work_date.strip()
        else:
            work_date_iso = datetime.now(KST).date().isoformat()

        scope_key = (
            "ALL"
            if not account_code or str(account_code).strip().upper() == "ALL"
            else str(account_code).strip()
        )
        target_accounts = self._load_target_accounts(None if scope_key == "ALL" else scope_key)
        account_ids = [a[0] for a in target_accounts]
        scope_label = "전체 계정 통합" if scope_key == "ALL" else scope_key

        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="PACKING",
            account_code=None if scope_key == "ALL" else scope_key,
            message_ko=f"[{scope_label}] 포장 체크리스트 생성 시작 (유형:{mode}, 업무일:{work_date_iso}, 계정 {len(target_accounts)}개)",
        )

        if mode == "FROZEN_CLOSE":
            frozen_items, resolved_run_id = self._load_frozen_demand_items(
                account_ids=account_ids,
                work_date_iso=work_date_iso,
                run_id=run_id,
                latest_run_only=(run_id is None),
            )
            doc = build_checklist(
                (),
                title=f"{scope_label} 포장 체크리스트",
                mode="FROZEN_CLOSE",
                work_date=work_date_iso,
                run_id=resolved_run_id,
                frozen_items=frozen_items,
            )
            held_issues: list[dict[str, Any]] = []
            failed_missing: list[str] = []
        else:
            frozen_items, _ = self._load_frozen_demand_items(
                account_ids=account_ids,
                work_date_iso=work_date_iso,
                run_id=None,
                latest_run_only=False,
            )
            all_planned = []
            for account_id, acc_code, ch_prefix in target_accounts:
                orders = self._load_account_orders_for_work_date(account_id, work_date_iso)
                frozen_keys = self.close_service.active_frozen_delivery_keys(account_id)
                planned = plan_deliveries_for_orders(
                    account_code=acc_code,
                    channel_prefix=ch_prefix,
                    orders=orders,
                    master_repo=self.master_repo,
                    contract_id=self.contract_id,
                    already_frozen_delivery_keys=frozen_keys,
                )
                all_planned.extend(planned)

            failed_missing = self._find_failed_or_missing_accounts(target_accounts, work_date_iso)
            if mode == "INCREMENTAL":
                doc = self._build_saved_incremental_checklist(
                    target_accounts=target_accounts,
                    work_date_iso=work_date_iso,
                    title=f"{scope_label} 포장 체크리스트",
                    held_deliveries=tuple(d for d in all_planned if d.status == "HELD"),
                    failed_or_missing_accounts=failed_missing,
                )
            else:
                doc = build_checklist(
                    all_planned,
                    title=f"{scope_label} 포장 체크리스트",
                    mode=mode,
                    work_date=work_date_iso,
                    frozen_items=frozen_items if mode == "DAILY_CUMULATIVE" else (),
                    failed_or_missing_accounts=failed_missing,
                )

            held_issues = [
                {
                    "account_code": d.account_code,
                    "delivery_key": d.delivery_key,
                    "hold_reason": d.hold_reason,
                    "guidance_ko": [i.guidance_ko for i in d.issues],
                }
                for d in doc.held_deliveries
            ]

        text = render_checklist_text(doc)
        elapsed = time.monotonic() - t0
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="PACKING",
            account_code=None if scope_key == "ALL" else scope_key,
            message_ko=(
                f"[{scope_label}] 포장 체크리스트 생성 완료 ({mode}) — "
                f"출고대상 {doc.planned_delivery_count}건 / {doc.total_boxes}박스, "
                f"보류 {len(held_issues)}건, 미조회/실패계정 {len(failed_missing)}개 ({elapsed:.1f}초)"
            ),
        )
        if held_issues:
            guides = list(dict.fromkeys(g for h in held_issues for g in h["guidance_ko"] if g))
            next_guide = (
                " / ".join(guides[:3])
                if guides
                else "상품 마스터에서 미등록 상품코드와 포장 규격을 확인한 뒤 체크리스트를 다시 생성하세요."
            )
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="PACKING",
                account_code=None if scope_key == "ALL" else scope_key,
                message_ko=f"[{scope_label}] 포장 보류 배송 {len(held_issues)}건 발생 — 상품 미등록·비활성 또는 상태 불일치로 출고 대상에서 보류했습니다.",
                next_action_ko=next_guide,
                details={
                    "held_count": len(held_issues),
                    "held_delivery_keys": [h["delivery_key"] for h in held_issues[:10]],
                    "hold_reasons": list(dict.fromkeys(str(h["hold_reason"]) for h in held_issues if h["hold_reason"])),
                },
            )
        if failed_missing:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="PACKING",
                account_code=None if scope_key == "ALL" else scope_key,
                message_ko=f"[{scope_label}] 미조회·실패·미반영 계정 {len(failed_missing)}개: {', '.join(failed_missing)}",
                next_action_ko="해당 계정의 당일 주문조회(Q)를 완료한 뒤 체크리스트를 다시 확인하세요.",
                details={"failed_or_missing_accounts": failed_missing},
            )
        return {
            "account_code": scope_key,
            "work_date": work_date_iso,
            "mode": mode,
            "run_id": doc.run_id,
            "total_boxes": doc.total_boxes,
            "planned_deliveries": doc.planned_delivery_count,
            "held_deliveries": len(held_issues),
            "held_details": held_issues,
            "failed_or_missing_accounts": list(doc.failed_or_missing_accounts),
            "unified_rows": [asdict(r) for r in doc.unified_rows],
            "by_channel_rows": {ch: [asdict(r) for r in rows] for ch, rows in doc.by_channel_rows.items()},
            "by_account_rows": {acc: [asdict(r) for r in rows] for acc, rows in doc.by_account_rows.items()},
            "delta_decreased_rows": [asdict(r) for r in doc.delta_decreased_rows],
            "checklist_text": text,
        }

    def _get_item_code_map(self) -> dict[int, str]:
        if self.master_repo is None:
            return {}
        fn = getattr(self.master_repo, "item_code_map", None)
        if callable(fn):
            try:
                res = fn()
                if isinstance(res, dict):
                    return {int(k): str(v) for k, v in res.items() if v is not None}
            except Exception:
                return {}
        return {}

    @staticmethod
    def _snap_to_row_totals(snap: DeliveryDemandSnapshot) -> dict[PinnedRowKey, int]:
        totals: dict[PinnedRowKey, int] = {}
        for _pair, bmap in snap.items():
            for bk, cnt in bmap.items():
                if cnt > 0:
                    rk: PinnedRowKey = (int(bk[0]), int(bk[1]), str(bk[2]), bool(bk[3]))
                    totals[rk] = totals.get(rk, 0) + int(cnt)
        return totals

    @staticmethod
    def _format_kst_hhmm(iso_ts: Optional[str]) -> str:
        if not iso_ts:
            return datetime.now(KST).strftime("%H:%M")
        try:
            dt = datetime.fromisoformat(str(iso_ts).replace("Z", "+00:00"))
            dt_kst = dt.astimezone(KST) if dt.tzinfo else dt.replace(tzinfo=KST)
            return dt_kst.strftime("%H:%M")
        except Exception:
            return str(iso_ts)[11:16] or datetime.now(KST).strftime("%H:%M")

    def export_checklist_xlsx_bytes(
        self,
        account_code: Optional[str] = None,
        *,
        work_date: Optional[Union[date, str]] = None,
    ) -> tuple[str, bytes, dict[str, Any]]:
        """Build 2-sheet (포장작업, 완박스) multi-round pinned-row Excel checklist (.xlsx).

        - Pure read-only DB computation (0 external API calls, 0 DB writes).
        - Uses natural ascending item_code + ascending pack_qty pinned-row order across Q rounds.
        - NO close-deduction column: only chronological query-round deltas + rightmost 최종 SUM.
        """
        if self.master_repo is None:
            raise ValueError("PRODUCT_MASTER_NOT_CONFIGURED")
        if isinstance(work_date, date):
            work_date_iso = work_date.isoformat()
        elif isinstance(work_date, str) and work_date.strip():
            work_date_iso = work_date.strip()
        else:
            work_date_iso = datetime.now(KST).date().isoformat()

        scope_key = (
            "ALL"
            if not account_code or str(account_code).strip().upper() == "ALL"
            else str(account_code).strip()
        )
        target_accounts = self._load_target_accounts(None if scope_key == "ALL" else scope_key)
        account_ids = [a[0] for a in target_accounts]
        scope_label = "전체 계정 통합" if scope_key == "ALL" else scope_key
        multi_acc = len(target_accounts) > 1

        # 1) Load Q & PRE_CLOSE (P/F) snapshots grouped into chronological waves across accounts
        rounds: list[ChecklistRoundDelta] = []
        per_acc_cum: dict[int, dict[PinnedRowKey, int]] = {aid: {} for aid in account_ids}
        if account_ids:
            ph = ",".join("?" for _ in account_ids)
            with self.db.read_connection() as conn:
                q_rows = conn.execute(
                    f"""
                    SELECT we.work_id, we.work_code, we.work_kind, we.status, we.created_at_utc, we.updated_at_utc,
                           abr.account_id, a.account_code, abr.payload_json
                    FROM api_business_results abr
                    JOIN work_executions we ON abr.work_id = we.work_id
                    JOIN business_days bd ON we.business_day_id = bd.business_day_id
                    JOIN accounts a ON abr.account_id = a.account_id
                    WHERE abr.account_id IN ({ph})
                      AND bd.work_date = ?
                      AND we.work_kind IN ('Q', 'P', 'F')
                      AND abr.operation_name IN ('CHECKLIST_Q_SNAPSHOT', 'CHECKLIST_PRECLOSE_SNAPSHOT')
                      AND abr.result_kind = 'BATCH_RESULT'
                    ORDER BY we.work_id ASC, abr.result_id ASC
                    """,
                    (*account_ids, work_date_iso),
                ).fetchall()

            seen_work_ids: set[int] = set()
            by_acc_rounds: dict[int, list[tuple[str, int, str, dict[PinnedRowKey, int]]]] = {}
            pending_recovery_by_acc: dict[int, bool] = {}
            for r in q_rows:
                wid = int(r["work_id"])
                if wid in seen_work_ids:
                    continue
                seen_work_ids.add(wid)
                aid = int(r["account_id"])
                try:
                    payload = json.loads(r["payload_json"])
                except Exception:
                    continue
                snap = self._deserialize_demand_snapshot(payload.get("demand_snapshot") or [])
                ts_iso = str(r["updated_at_utc"] or r["created_at_utc"] or "")
                totals = self._snap_to_row_totals(snap)
                wk_u = str(r["work_kind"] or "Q").upper()
                st_u = str(r["status"] or "").upper()
                kind_group = "CLOSE" if wk_u in ("P", "F") else "Q"
                acc_list = by_acc_rounds.setdefault(aid, [])
                if pending_recovery_by_acc.get(aid, False) and wk_u == "Q" and acc_list:
                    # Previous Q was PARTIAL/FAILED -> collapse recovery continuation into the same column
                    acc_list[-1] = (ts_iso, wid, kind_group, totals)
                else:
                    acc_list.append((ts_iso, wid, kind_group, totals))
                pending_recovery_by_acc[aid] = (wk_u == "Q" and st_u != "SUCCESS")

            flat_entries: list[tuple[str, int, int, str, dict[PinnedRowKey, int]]] = []
            for aid, rlist in by_acc_rounds.items():
                for ts_iso, wid, kind_group, totals in rlist:
                    flat_entries.append((ts_iso, wid, aid, kind_group, totals))
            flat_entries.sort(key=lambda x: (x[0], x[1]))

            def _ts_epoch(iso_s: str) -> Optional[float]:
                try:
                    return datetime.fromisoformat(iso_s.replace("Z", "+00:00")).timestamp()
                except Exception:
                    return None

            WAVE_MERGE_MAX_GAP_SEC = 600.0  # Only merge cross-account rounds run within 10 minutes
            waves: list[tuple[str, str, dict[int, dict[PinnedRowKey, int]]]] = []
            for ts_iso, _wid, aid, kind_group, totals in flat_entries:
                can_merge = False
                if waves and waves[-1][0] == kind_group and aid not in waves[-1][2]:
                    t_prev = _ts_epoch(waves[-1][1])
                    t_curr = _ts_epoch(ts_iso)
                    if t_prev is not None and t_curr is not None:
                        can_merge = abs(t_curr - t_prev) <= WAVE_MERGE_MAX_GAP_SEC
                    else:
                        can_merge = True
                if can_merge:
                    prev_kind, prev_ts, acc_map = waves[-1]
                    acc_map[aid] = totals
                    waves[-1] = (prev_kind, max(prev_ts, ts_iso), acc_map)
                else:
                    waves.append((kind_group, ts_iso, {aid: totals}))

            prev_combined: dict[PinnedRowKey, int] = {}
            for w_idx, (kind_group, wave_ts, acc_updates) in enumerate(waves):
                for aid, totals in acc_updates.items():
                    per_acc_cum[aid] = totals
                curr_combined: dict[PinnedRowKey, int] = {}
                for acc_map in per_acc_cum.values():
                    for rk, cnt in acc_map.items():
                        curr_combined[rk] = curr_combined.get(rk, 0) + cnt
                deltas: dict[PinnedRowKey, int] = {}
                for rk in set(curr_combined.keys()) | set(prev_combined.keys()):
                    diff = curr_combined.get(rk, 0) - prev_combined.get(rk, 0)
                    if diff != 0:
                        deltas[rk] = diff
                prev_combined = curr_combined
                if w_idx == 0 or deltas:
                    hhmm = self._format_kst_hhmm(wave_ts)
                    if len(rounds) == 0:
                        prefix = "최초"
                    elif kind_group == "CLOSE":
                        prefix = "마감"
                    else:
                        prefix = "수동"
                    rounds.append(ChecklistRoundDelta(label=f"{prefix} {hhmm}", deltas=deltas))

        # 2) Compute live DAILY_CUMULATIVE (active frozen + unclosed open) so 최종 always matches live state
        frozen_items, _ = self._load_frozen_demand_items(
            account_ids=account_ids,
            work_date_iso=work_date_iso,
            run_id=None,
            latest_run_only=False,
        )
        all_planned = []
        for aid, acode, ch_prefix in target_accounts:
            orders = self._load_account_orders_for_work_date(aid, work_date_iso)
            frozen_keys = self.close_service.active_frozen_delivery_keys(aid)
            all_planned.extend(
                plan_deliveries_for_orders(
                    account_code=acode,
                    channel_prefix=ch_prefix,
                    orders=orders,
                    master_repo=self.master_repo,
                    contract_id=self.contract_id,
                    already_frozen_delivery_keys=frozen_keys,
                )
            )
        live_snap = snapshot_from_deliveries(all_planned, frozen_items=frozen_items)
        live_totals = self._snap_to_row_totals(live_snap)

        last_cum: dict[PinnedRowKey, int] = {}
        for acc_map in per_acc_cum.values():
            for rk, cnt in acc_map.items():
                last_cum[rk] = last_cum.get(rk, 0) + cnt

        live_deltas: dict[PinnedRowKey, int] = {}
        for rk in set(live_totals.keys()) | set(last_cum.keys()):
            diff = live_totals.get(rk, 0) - last_cum.get(rk, 0)
            if diff != 0:
                live_deltas[rk] = diff

        now_hhmm = datetime.now(KST).strftime("%H:%M")
        if not rounds:
            rounds.append(ChecklistRoundDelta(label=f"최초 {now_hhmm}", deltas=live_totals))
        elif live_deltas:
            rounds.append(ChecklistRoundDelta(label=f"현재 {now_hhmm}", deltas=live_deltas))

        failed_or_missing = self._find_failed_or_missing_accounts(target_accounts, work_date_iso)
        item_code_map = self._get_item_code_map()
        xlsx_bytes, packing_m, fullbox_m = build_checklist_xlsx_bytes(
            work_date_iso,
            scope_label,
            rounds,
            item_code_map=item_code_map,
            failed_or_missing_accounts=failed_or_missing,
        )
        fname = f"checklist_{work_date_iso}_{scope_key}.xlsx"
        summary = {
            "work_date": work_date_iso,
            "scope": scope_key,
            "round_count": len(rounds),
            "packing_rows": len(packing_m.rows),
            "packing_total_boxes": packing_m.grand_total,
            "fullbox_rows": len(fullbox_m.rows),
            "fullbox_total_boxes": fullbox_m.grand_total,
            "total_boxes": packing_m.grand_total + fullbox_m.grand_total,
            "failed_or_missing_accounts": failed_or_missing,
            "is_incomplete": bool(failed_or_missing),
        }
        if failed_or_missing:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="PACKING",
                account_code=None if scope_key == "ALL" else scope_key,
                message_ko=(
                    f"[{scope_label}] 체크리스트 엑셀(.xlsx) 조회 불완전 경고 — "
                    f"미조회·실패 계정 포함: {', '.join(failed_or_missing)}"
                ),
                next_action_ko="누락된 계정의 조회(Q)를 완료한 뒤 체크리스트 엑셀을 다시 생성하세요.",
                details={"failed_or_missing_accounts": failed_or_missing},
            )
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="PACKING",
            account_code=None if scope_key == "ALL" else scope_key,
            message_ko=(
                f"[{scope_label}] 체크리스트 엑셀(.xlsx) 생성 완료 — "
                f"포장작업 {packing_m.grand_total}박스({len(packing_m.rows)}품목), "
                f"완박스 {fullbox_m.grand_total}박스({len(fullbox_m.rows)}품목), {len(rounds)}회차"
            ),
        )
        return fname, xlsx_bytes, summary

    def execute_close(
        self,
        account_code: str,
        work_date: date,
        kind_str: str,
        *,
        refresh_before_close: bool = True,
        cutoff_kst: Optional[datetime] = None,
    ) -> dict[str, Any]:
        if self.master_repo is None:
            raise ValueError("PRODUCT_MASTER_NOT_CONFIGURED")
        adapter = self._require_adapter(account_code)
        kind = WorkKind.F if kind_str.upper() == "F" else WorkKind.P

        # F15: Allocate ONE P/F work_code up front so internal pre-close refresh & detail reads
        # run as REQxxx/Axx under this P/F work (never issuing a separate Q number).
        session = self.allocator.open_or_get_session(account_code, work_date)
        close_work = self.allocator.allocate_work(
            account_code, work_date, kind, session_id=session.session_id
        )
        _kind_ko = "최종마감(F)" if kind == WorkKind.F else "부분마감(P)"
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="CLOSE",
            account_code=account_code,
            work_code=close_work.work_code,
            execution_code=close_work.execution_code,
            message_ko=f"[{account_code}] {_kind_ko} 시작 ({close_work.work_code})",
        )

        pre_refresh: Optional[dict[str, Any]] = None
        if refresh_before_close:
            pre_refresh = self.run_day_start_or_sync(
                account_code,
                work_date,
                mode="PRE_CLOSE",
                scope="AUTO",
                cutoff_kst=cutoff_kst,
                existing_work=close_work,
                finish_work=False,
            )

        account_id, ch_prefix, orders = self._load_account_orders(account_code)
        frozen_keys = self.close_service.active_frozen_delivery_keys(account_id)

        # F09: Never blindly confirm stale or unobserved orders!
        held_unverified_orders = 0
        checklist_snapshot_saved = True
        checklist_snapshot_error: Optional[str] = None
        if pre_refresh is not None:
            ref_status = str(pre_refresh.get("status"))
            if ref_status == "FAILED":
                self.allocator.finish_execution(
                    close_work.execution_code, "FAILED", error_summary="PRE_CLOSE_REFRESH_FAILED"
                )
                self.logger.emit(
                    level="ERROR",
                    category="IMPORTANT_NOTICE",
                    phase="CLOSE",
                    account_code=account_code,
                    work_code=close_work.work_code,
                    execution_code=close_work.execution_code,
                    message_ko=f"[{account_code}] 마감 전 최신 주문 상태 확인 실패 — 안전을 위해 발주확인을 보류했습니다.",
                    next_action_ko="주문조회(Q)를 실행해 최신 상태를 확인한 뒤 마감을 다시 시도하세요.",
                    details={"error_code": f"PRE_CLOSE_REFRESH_{ref_status}", "auto_recoverable": True},
                )
                return {
                    "status": "HELD",
                    "account_code": account_code,
                    "work_code": close_work.work_code,
                    "run_id": None,
                    "run_no": None,
                    "frozen_count": 0,
                    "confirmed_count": 0,
                    "failed_confirm_count": 0,
                    "unknown_confirm_count": 0,
                    "session_closed": False,
                    "session_close_blocked_reason": f"PRE_CLOSE_REFRESH_{ref_status}",
                    "pre_close_refresh": pre_refresh,
                    "held_unverified_orders": len(orders),
                }

            # F09 / F-01: Require close-sufficient fresh delivery details per `(ordNo, dlvNo)` pair
            # so a multi-ordNo ST bundle NEVER passes when only one constituent order was freshly verified.
            verified_dkeys = set(pre_refresh.get("verified_delivery_keys") or ())
            raw_pairs = pre_refresh.get("verified_order_delivery_pairs")
            verified_pairs: set[tuple[str, str]] = (
                {(str(p[0]), str(p[1])) for p in raw_pairs if isinstance(p, (list, tuple)) and len(p) == 2}
                if raw_pairs is not None
                else set()
            )
            use_pair_verification = raw_pairs is not None

            unverified_dkeys: list[str] = []
            unverified_pairs: list[tuple[str, str]] = []
            for o in orders:
                ext_oid = str(o["external_order_id"])
                doc = o.get("doc")
                if not isinstance(doc, dict):
                    continue
                for dkey, st, _clm, _items in _extract_deliveries_from_order_doc(ch_prefix, ext_oid, doc):
                    if dkey in frozen_keys or st in EXCLUDED_STATUSES:
                        continue
                    is_ver = ((ext_oid, dkey) in verified_pairs) if use_pair_verification else (dkey in verified_dkeys)
                    if not is_ver:
                        unverified_dkeys.append(dkey)
                        unverified_pairs.append((ext_oid, dkey))

            if unverified_dkeys:
                detail_streams: list[tuple[str, Callable[[], Any]]] = []
                if isinstance(adapter, CoupangChannelAdapter):
                    for dkey in dict.fromkeys(unverified_dkeys):
                        detail_streams.append(
                            ("CP_PRE_CLOSE_DETAIL", (lambda dk=dkey: adapter.fetch_shipment_detail(dk)))
                        )
                elif isinstance(adapter, NaverChannelAdapter):
                    dkeys_unique = list(dict.fromkeys(unverified_dkeys))
                    detail_streams.append(
                        ("NV_PRE_CLOSE_DETAIL", (lambda dks=dkeys_unique: adapter.fetch_details(dks)))
                    )
                elif isinstance(adapter, ElevenStChannelAdapter):
                    dkey_to_oids: dict[str, list[str]] = {}
                    for o in orders:
                        ext_oid = str(o["external_order_id"])
                        doc = o.get("doc")
                        if not isinstance(doc, dict):
                            continue
                        for dk, _st, _clm, _its in _extract_deliveries_from_order_doc(ch_prefix, ext_oid, doc):
                            dkey_to_oids.setdefault(dk, [])
                            if ext_oid not in dkey_to_oids[dk]:
                                dkey_to_oids[dk].append(ext_oid)
                    target_oids = list(
                        dict.fromkeys(
                            [
                                *(oid for oid, _dk in unverified_pairs),
                                *(oid for dk in unverified_dkeys for oid in dkey_to_oids.get(dk, ())),
                            ]
                        )
                    )
                    for oid in target_oids:
                        detail_streams.append(
                            (
                                "ST_PRE_CLOSE_DETAIL",
                                (lambda _oid=oid: adapter.fetch_order_complete_by_ord_no(_oid, stream_name="ST_PRE_CLOSE_DETAIL")),
                            )
                        )
                    if target_oids:
                        for i in range(0, len(target_oids), 100):
                            chunk_oids = target_oids[i : i + 100]
                            detail_streams.append(
                                (
                                    "ST_ORDER_STATUS",
                                    (lambda _c=chunk_oids: adapter.fetch_order_status_by_ord_nos(_c, stream_name="ST_ORDER_STATUS")),
                                )
                            )
                elif isinstance(adapter, Cafe24ChannelAdapter):
                    target_oids = list(dict.fromkeys(oid for oid, _dk in unverified_pairs if oid))
                    for oid in target_oids:
                        detail_streams.append(
                            (
                                "CF_PRE_CLOSE_DETAIL",
                                (lambda _oid=oid: adapter.fetch_order_detail(_oid, stream_name="CF_PRE_CLOSE_DETAIL")),
                            )
                        )
                if detail_streams:
                    self.logger.emit(
                        level="INFO",
                        category="GENERAL",
                        phase="CLOSE",
                        account_code=account_code,
                        work_code=close_work.work_code,
                        execution_code=close_work.execution_code,
                        message_ko=f"[{account_code}] 마감 전 미확인 배송 {len(dict.fromkeys(unverified_dkeys))}건 상세조회 진행",
                    )
                    detail_out = self.sync_service.run_multi_stream_sync(
                        account_code,
                        work_date,
                        streams=detail_streams,
                        mark_day_start_sync=False,
                        existing_work=close_work,
                        finish_work=False,
                        trace_consumer=adapter.consume_http_traces,
                    )
                    # P1-01 / P1-A: For any Cafe24 order whose detail read succeeded with a NEWER
                    # snapshot OR failed structurally (`failed_detail_order_ids`), REPLACE its prior
                    # verification entries with the fresh detail result; stale detail reads never revoke
                    # fresher list verifications!
                    if isinstance(adapter, Cafe24ChannelAdapter):
                        replaced_oids = set(detail_out.newer_observed_order_ids or ()) | set(
                            detail_out.failed_detail_order_ids or ()
                        )
                        if replaced_oids:
                            fresh_ver_pairs = set(detail_out.verified_order_delivery_pairs or ())
                            revoked_pairs = [
                                (oid, dk)
                                for (oid, dk) in verified_pairs
                                if oid in replaced_oids and (oid, dk) not in fresh_ver_pairs
                            ]
                            for rp in revoked_pairs:
                                if rp not in unverified_pairs:
                                    unverified_pairs.append(rp)
                                if rp[1] not in unverified_dkeys:
                                    unverified_dkeys.append(rp[1])
                            verified_pairs = {
                                (oid, dk) for (oid, dk) in verified_pairs if oid not in replaced_oids
                            }
                            verified_pairs.update(fresh_ver_pairs)
                            verified_dkeys = {dk for _oid, dk in verified_pairs}
                        else:
                            verified_dkeys.update(detail_out.verified_delivery_keys)
                            verified_pairs.update(detail_out.verified_order_delivery_pairs)
                    else:
                        verified_dkeys.update(detail_out.verified_delivery_keys)
                        verified_pairs.update(detail_out.verified_order_delivery_pairs)
                    account_id, ch_prefix, orders = self._load_account_orders(account_code)

            if use_pair_verification:
                still_unverified_dkeys = list(
                    dict.fromkeys(dk for oid, dk in unverified_pairs if (oid, dk) not in verified_pairs)
                )
            else:
                still_unverified_dkeys = [
                    dk for dk in dict.fromkeys(unverified_dkeys) if dk not in verified_dkeys
                ]
            still_unverified_set = set(still_unverified_dkeys)
            held_unverified_orders = len(still_unverified_dkeys)

            # V15-F04 & V15-F05: Capture PRE_CLOSE checklist snapshot ONLY after all pre-close
            # list + detail refreshes finish, and report any save failure clearly without
            # rolling back or blocking already-verified order sync / close confirmation.
            if self.master_repo is not None:
                try:
                    self._capture_preclose_checklist_snapshot(
                        account_id=account_id,
                        account_code=account_code,
                        channel_prefix=ch_prefix,
                        work_date_iso=work_date.isoformat(),
                        work_id=close_work.work_id,
                    )
                except Exception as exc:
                    checklist_snapshot_saved = False
                    checklist_snapshot_error = f"{type(exc).__name__}: {exc}"
                    pre_refresh["checklist_snapshot_saved"] = False
                    pre_refresh["checklist_snapshot_error"] = checklist_snapshot_error
                    self.logger.emit(
                        level="WARNING",
                        category="IMPORTANT_NOTICE",
                        phase="PACKING",
                        account_code=account_code,
                        work_code=close_work.work_code,
                        execution_code=close_work.execution_code,
                        message_ko=(
                            f"[{account_code}] 마감 전 주문조회 및 DB 반영은 완료되었으나 "
                            f"{close_work.work_code} 마감 회차 체크리스트 계산 결과 저장에 실패했습니다 ({checklist_snapshot_error})."
                        ),
                        next_action_ko=(
                            "이미 처리된 주문조회와 발주확인 결과는 그대로 유지됩니다. "
                            "마감을 다시 실행할 필요는 없으며, 체크리스트 엑셀의 '최종' 열 또는 '당일 누적' 체크리스트로 전체 작업량을 확인하세요."
                        ),
                        details={"work_id": close_work.work_id, "error": checklist_snapshot_error},
                    )

        planned = plan_deliveries_for_orders(
            account_code=account_code,
            channel_prefix=ch_prefix,
            orders=orders,
            master_repo=self.master_repo,
            contract_id=self.contract_id,
            already_frozen_delivery_keys=frozen_keys,
        )
        if pre_refresh is not None:
            if use_pair_verification:
                planned = [
                    d
                    for d in planned
                    if d.delivery_key not in still_unverified_set
                    and all((oid, d.delivery_key) in verified_pairs for oid in (d.bundled_order_ids or (d.external_order_id,)))
                ]
            else:
                planned = [d for d in planned if d.delivery_key in verified_dkeys]
            if held_unverified_orders > 0:
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="CLOSE",
                    account_code=account_code,
                    work_code=close_work.work_code,
                    execution_code=close_work.execution_code,
                    message_ko=f"[{account_code}] 마감 전 최신 상태 미확인 배송 {held_unverified_orders}건 보류 — 확인된 {len(planned)}건만 진행합니다.",
                    next_action_ko="주문조회(Q)로 최신 상태를 확인한 뒤 보류된 배송을 다음 마감에 포함하세요.",
                    details={"held_unverified_orders": held_unverified_orders, "proceeded_count": len(planned)},
                )
            if not planned and held_unverified_orders > 0:
                self.allocator.finish_execution(
                    close_work.execution_code, "FAILED", error_summary="PRE_CLOSE_UNVERIFIED_ORDERS"
                )
                return {
                    "status": "HELD",
                    "account_code": account_code,
                    "work_code": close_work.work_code,
                    "run_id": None,
                    "run_no": None,
                    "frozen_count": 0,
                    "confirmed_count": 0,
                    "failed_confirm_count": 0,
                    "unknown_confirm_count": 0,
                    "session_closed": False,
                    "session_close_blocked_reason": "PRE_CLOSE_UNVERIFIED_ORDERS",
                    "pre_close_refresh": pre_refresh,
                    "held_unverified_orders": held_unverified_orders,
                    "checklist_snapshot_saved": checklist_snapshot_saved,
                    "checklist_snapshot_error": checklist_snapshot_error,
                }
        res = self.close_service.execute_close(
            account_code,
            work_date,
            kind,
            planned,
            confirm_fn=self._make_confirm_fn_for(account_code, adapter),
            existing_work=close_work,
        )
        return {
            "status": res.status,
            "account_code": res.account_code,
            "work_code": res.work.work_code,
            "run_id": res.run.run_id if res.run else None,
            "run_no": res.run.run_no if res.run else None,
            "frozen_count": res.frozen_count,
            "confirmed_count": res.confirmed_count,
            "failed_confirm_count": res.failed_confirm_count,
            "unknown_confirm_count": res.unknown_confirm_count,
            "session_closed": res.session_closed,
            "session_close_blocked_reason": res.session_close_blocked_reason,
            "pre_close_refresh": pre_refresh,
            "held_unverified_orders": held_unverified_orders,
            "checklist_snapshot_saved": checklist_snapshot_saved,
            "checklist_snapshot_error": checklist_snapshot_error,
        }

    def export_hanjin_csv_bytes(self, run_id: int) -> tuple[str, bytes, int]:
        t0 = time.monotonic()
        self.export_dir.mkdir(parents=True, exist_ok=True)
        fname = f"hanjin_run_{run_id}.csv"
        out_path = self.export_dir / fname
        res = export_hanjin_csv(self.db, run_id, out_path)
        if res.status != "PUBLISHED":
            self.logger.emit(
                level="ERROR",
                category="IMPORTANT_NOTICE",
                phase="HANJIN",
                message_ko=f"한진 CSV 생성 실패 (Run #{run_id}) — 출고 확정된 박스 정보를 생성할 수 없습니다.",
                next_action_ko="마감 상태와 출고 대상 박스를 확인한 뒤 한진 CSV를 다시 생성하세요.",
                details={"run_id": run_id, "error_code": f"HANJIN_EXPORT_FAILED:{res.status}"},
            )
            raise ValueError(f"HANJIN_EXPORT_FAILED:{res.status}")
        elapsed = time.monotonic() - t0
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="HANJIN",
            message_ko=f"한진 CSV 생성 완료 (Run #{run_id}, {res.row_count}행, {fname}, {elapsed:.1f}초)",
        )
        return fname, out_path.read_bytes(), res.row_count

    def export_hanjin_xlsx_bytes(self, run_id: int) -> tuple[str, bytes, int]:
        t0 = time.monotonic()
        self.export_dir.mkdir(parents=True, exist_ok=True)
        fname = f"hanjin_run_{run_id}.xlsx"
        out_path = self.export_dir / fname
        res = export_hanjin_xlsx(self.db, run_id, out_path)
        if res.status != "PUBLISHED":
            self.logger.emit(
                level="ERROR",
                category="IMPORTANT_NOTICE",
                phase="HANJIN",
                message_ko=f"한진 엑셀 생성 실패 (Run #{run_id}) — 출고 확정된 박스 정보를 생성할 수 없습니다.",
                next_action_ko="마감 상태와 출고 대상 박스를 확인한 뒤 한진 엑셀을 다시 생성하세요.",
                details={"run_id": run_id, "error_code": f"HANJIN_EXPORT_FAILED:{res.status}"},
            )
            raise ValueError(f"HANJIN_EXPORT_FAILED:{res.status}")
        elapsed = time.monotonic() - t0
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="HANJIN",
            message_ko=f"한진 엑셀(.xlsx) 생성 완료 (Run #{run_id}, {res.row_count}행, {fname}, {elapsed:.1f}초)",
        )
        return fname, out_path.read_bytes(), res.row_count

    def export_combined_hanjin_xlsx_bytes(
        self,
        run_ids: Sequence[int] | None = None,
        *,
        work_date: Optional[date] = None,
    ) -> tuple[str, bytes, int, list[int]]:
        t0 = time.monotonic()
        wd = (work_date or datetime.now(KST).date()).isoformat()
        target_ids: list[int] = []
        if run_ids:
            seen: set[int] = set()
            for rid in run_ids:
                irid = int(rid)
                if irid > 0 and irid not in seen:
                    seen.add(irid)
                    target_ids.append(irid)
        else:
            with self.db.read_connection() as conn:
                rows = conn.execute(
                    """
                    SELECT DISTINCT cr.run_id
                    FROM close_runs cr
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    JOIN run_deliveries rd ON rd.run_id = cr.run_id
                    WHERE bd.work_date = ?
                      AND rd.current_status NOT IN ('REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH')
                    ORDER BY cr.run_id ASC
                    """,
                    (wd,),
                ).fetchall()
            target_ids = [int(r["run_id"]) for r in rows]

        if not target_ids:
            raise ValueError("NO_ELIGIBLE_RUNS_FOR_HANJIN_EXPORT")

        self.export_dir.mkdir(parents=True, exist_ok=True)
        wd_compact = wd.replace("-", "")
        if len(target_ids) <= 5:
            suffix = "_".join(f"R{r}" for r in target_ids)
        else:
            suffix = f"{len(target_ids)}runs"
        fname = f"hanjin_combined_{wd_compact}_{suffix}.xlsx"
        out_path = self.export_dir / fname
        row_count, included_ids = export_combined_hanjin_xlsx(self.db, target_ids, out_path)
        elapsed = time.monotonic() - t0
        run_label = ", ".join(f"#{r}" for r in included_ids)
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="HANJIN",
            message_ko=f"한진 통합 엑셀(.xlsx) 생성 완료 (Run {run_label}, {row_count}행, {fname}, {elapsed:.1f}초)",
        )
        return fname, out_path.read_bytes(), row_count, included_ids

    def import_hanjin_rows(self, run_id: int, rows: list[dict[str, Any]]) -> dict[str, Any]:
        t0 = time.monotonic()
        imp = self.invoice_service.import_hanjin_results(run_id, rows)
        elapsed = time.monotonic() - t0
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="HANJIN",
            message_ko=(
                f"한진 송장결과 반영 완료 (Run #{run_id} rev.{imp.revision_no}, "
                f"매칭 {imp.matched_box_count}박스, 등록가능 {len(imp.ready_delivery_keys)}건, "
                f"미완 {len(imp.incomplete_delivery_keys)}건, 반려 {len(imp.rejected_rows)}건, {elapsed:.1f}초)"
            ),
        )
        if imp.rejected_rows:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="HANJIN",
                message_ko=f"한진 송장결과 반려 {len(imp.rejected_rows)}건 발생 (Run #{run_id}) — 일치하지 않는 행을 제외하고 반영했습니다.",
                next_action_ko="한진 파일의 Run 번호·배송번호·박스 순번이 현재 마감 건과 일치하는지 확인한 뒤 다시 반영하세요.",
                details={"run_id": run_id, "rejected_count": len(imp.rejected_rows)},
            )
        dup_cnt = sum(1 for r in imp.rejected_rows if r.reason.startswith("DUPLICATE_"))
        finalized_locked_cnt = sum(1 for r in imp.rejected_rows if r.reason == "ALREADY_REGISTERED_LOCKED")
        pending_locked_cnt = sum(1 for r in imp.rejected_rows if r.reason == "PENDING_RECONCILE_LOCKED")
        # P2-01: Keep `locked_count` as total protected count (finalized + pending) for backward compatibility
        # with existing callers/tests while exposing explicit breakdown fields.
        locked_cnt = finalized_locked_cnt + pending_locked_cnt
        mismatch_cnt = len(imp.rejected_rows) - dup_cnt - locked_cnt
        if pending_locked_cnt > 0:
            self.logger.emit(
                level="WARNING",
                category="IMPORTANT_NOTICE",
                phase="HANJIN",
                message_ko=f"미확정 송장등록 보호 {pending_locked_cnt}건 (Run #{run_id}) — 이전 송장등록 결과가 미확정 상태라 덮어쓰기를 차단했습니다.",
                next_action_ko="'송장 상태 재확인 및 재개'를 먼저 실행해 실제 등록 여부를 확인하세요.",
                details={"run_id": run_id, "pending_locked_count": pending_locked_cnt},
            )
        return {
            "status": imp.status,
            "run_id": imp.run_id,
            "revision_no": imp.revision_no,
            "matched_boxes": imp.matched_box_count,
            "ready_count": len(imp.ready_delivery_keys),
            "incomplete_count": len(imp.incomplete_delivery_keys),
            "duplicate_count": dup_cnt,
            "locked_count": locked_cnt,
            "finalized_locked_count": finalized_locked_cnt,
            "pending_locked_count": pending_locked_cnt,
            "mismatch_count": mismatch_cnt,
            "rejected_rows": [asdict(r) for r in imp.rejected_rows],
            "ready_delivery_keys": list(imp.ready_delivery_keys),
            "incomplete_delivery_keys": list(imp.incomplete_delivery_keys),
        }

    def import_hanjin_file_bytes(self, run_id: int, filename: str, raw_bytes: bytes) -> dict[str, Any]:
        rows = parse_hanjin_result_file_bytes(filename, raw_bytes)
        res = self.import_hanjin_rows(run_id, rows)
        res["filename"] = filename
        res["parsed_rows"] = len(rows)
        return res

    def import_combined_hanjin_file_bytes(self, filename: str, raw_bytes: bytes) -> dict[str, Any]:
        t0 = time.monotonic()
        rows = parse_hanjin_result_file_bytes(filename, raw_bytes)
        grouped: dict[int, list[dict[str, Any]]] = {}
        unassigned: list[dict[str, Any]] = []
        for idx, row in enumerate(rows, start=1):
            raw_rid = str(row.get("run_id") or "").strip()
            if raw_rid.isdigit() and int(raw_rid) > 0:
                grouped.setdefault(int(raw_rid), []).append(row)
            else:
                unassigned.append({"row_index": idx, "reason": "MISSING_OR_INVALID_RUN_ID", "outbound_key": row.get("outbound_key", "")})

        per_run: list[dict[str, Any]] = []
        total_matched = 0
        total_ready = 0
        total_incomplete = 0
        total_dup = 0
        total_locked = 0
        total_finalized_locked = 0
        total_pending_locked = 0
        total_mismatch = len(unassigned)

        for rid in sorted(grouped.keys()):
            sub = self.import_hanjin_rows(rid, grouped[rid])
            per_run.append(sub)
            total_matched += int(sub.get("matched_boxes") or 0)
            total_ready += int(sub.get("ready_count") or 0)
            total_incomplete += int(sub.get("incomplete_count") or 0)
            total_dup += int(sub.get("duplicate_count") or 0)
            sub_fin = int(sub.get("finalized_locked_count") or 0)
            sub_pend = int(sub.get("pending_locked_count") or 0)
            sub_lck = int(sub.get("locked_count") or (sub_fin + sub_pend))
            total_finalized_locked += sub_fin
            total_pending_locked += sub_pend
            total_locked += max(sub_lck, sub_fin + sub_pend)
            total_mismatch += int(sub.get("mismatch_count") or 0)

        # P1-04: Account for ALL locked rows (including pending_locked_count) in combined status & summary
        has_rejected = (total_dup + total_locked + total_mismatch) > 0
        if total_matched > 0 and not has_rejected:
            status = "IMPORTED"
        elif total_matched > 0:
            status = "PARTIAL"
        else:
            status = "REJECTED"

        elapsed = time.monotonic() - t0
        run_label = ", ".join(f"#{rid}" for rid in sorted(grouped.keys())) or "없음"
        self.logger.emit(
            level="INFO" if status == "IMPORTED" else "WARNING",
            category="GENERAL" if status == "IMPORTED" else "IMPORTANT_NOTICE",
            phase="HANJIN",
            message_ko=(
                f"한진 통합 송장결과 반영 {('완료' if status == 'IMPORTED' else '부분완료' if status == 'PARTIAL' else '반려')} "
                f"(대상 Run {run_label}, 매칭 {total_matched}박스, 등록가능 {total_ready}건, "
                f"반려/미식별 {total_dup + total_locked + total_mismatch}건, {elapsed:.1f}초)"
            ),
            next_action_ko=None if status == "IMPORTED" else (
                "'송장 상태 재확인 및 재개'로 미확정 배송 상태를 먼저 확인하세요."
                if total_pending_locked > 0 and total_mismatch == 0 and total_dup == 0
                else "출고번호(R{Run}-V{버전}-X{박스ID})가 누락되거나 불일치한 행 및 미확정 보호 건을 확인하세요."
            ),
            details={
                "filename": filename,
                "run_ids": sorted(grouped.keys()),
                "unassigned_count": len(unassigned),
                "pending_locked_count": total_pending_locked,
            },
        )
        return {
            "status": status,
            "filename": filename,
            "parsed_rows": len(rows),
            "run_ids": sorted(grouped.keys()),
            "matched_boxes": total_matched,
            "ready_count": total_ready,
            "incomplete_count": total_incomplete,
            "duplicate_count": total_dup,
            "locked_count": total_locked,
            "finalized_locked_count": total_finalized_locked,
            "pending_locked_count": total_pending_locked,
            "mismatch_count": total_mismatch,
            "unassigned_rows": unassigned,
            "runs": per_run,
        }

    def register_invoices(self, account_code: str, work_date: date, run_id: int) -> dict[str, Any]:
        adapter = self._require_adapter(account_code)
        reg = self.invoice_service.register_invoices_for_run(
            account_code,
            work_date,
            run_id,
            register_fn=self._make_invoice_register_fn_for(account_code, adapter, run_id=run_id),
        )
        return {
            "status": reg.status,
            "account_code": reg.account_code,
            "run_id": reg.run_id,
            "work_code": reg.work.work_code if reg.work else None,
            "registered_count": reg.registered_count,
            "failed_count": reg.failed_count,
            "unknown_count": reg.unknown_count,
            "skipped_incomplete": list(reg.skipped_incomplete),
        }

    def register_invoices_combined(
        self,
        run_ids: Sequence[int] | None = None,
        *,
        work_date: Optional[date] = None,
    ) -> dict[str, Any]:
        t0 = time.monotonic()
        wd = (work_date or datetime.now(KST).date()).isoformat()
        targets: list[tuple[int, str, str]] = []
        with self.db.read_connection() as conn:
            if run_ids:
                ordered_ids: list[int] = []
                seen: set[int] = set()
                for rid in run_ids:
                    irid = int(rid)
                    if irid > 0 and irid not in seen:
                        seen.add(irid)
                        ordered_ids.append(irid)
                if ordered_ids:
                    ph = ",".join("?" for _ in ordered_ids)
                    rows = conn.execute(
                        f"""
                        SELECT cr.run_id, a.account_code, bd.work_date
                        FROM close_runs cr
                        JOIN sessions s ON cr.session_id = s.session_id
                        JOIN accounts a ON s.account_id = a.account_id
                        JOIN business_days bd ON s.business_day_id = bd.business_day_id
                        WHERE cr.run_id IN ({ph})
                        ORDER BY cr.run_id ASC
                        """,
                        tuple(ordered_ids),
                    ).fetchall()
                    targets = [(int(r["run_id"]), str(r["account_code"]), str(r["work_date"])) for r in rows]
            else:
                rows = conn.execute(
                    """
                    SELECT DISTINCT cr.run_id, a.account_code, bd.work_date
                    FROM close_runs cr
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN accounts a ON s.account_id = a.account_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    JOIN run_deliveries rd ON rd.run_id = cr.run_id
                    JOIN frozen_boxes fb ON fb.run_delivery_id = rd.run_delivery_id AND fb.is_active = 1
                    JOIN box_invoices bi ON bi.frozen_box_id = fb.frozen_box_id AND bi.is_active = 1
                    WHERE bd.work_date = ?
                      AND rd.current_status NOT IN ('REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH')
                    ORDER BY cr.run_id ASC
                    """,
                    (wd,),
                ).fetchall()
                targets = [(int(r["run_id"]), str(r["account_code"]), str(r["work_date"])) for r in rows]

        if not targets:
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="INVOICE",
                message_ko="통합 송장등록 대상 없음 — 한진 결과 파일이 반영된 미등록 Run이 없습니다.",
            )
            return {
                "status": "NOOP",
                "run_ids": [],
                "registered_count": 0,
                "failed_count": 0,
                "unknown_count": 0,
                "skipped_incomplete_count": 0,
                "runs": [],
            }

        per_run: list[dict[str, Any]] = []
        total_reg = 0
        total_fail = 0
        total_unk = 0
        total_skip = 0
        run_errors = 0

        for rid, acode, wd_str in targets:
            try:
                sub = self.register_invoices(acode, date.fromisoformat(wd_str), rid)
                per_run.append(sub)
                total_reg += int(sub.get("registered_count") or 0)
                total_fail += int(sub.get("failed_count") or 0)
                total_unk += int(sub.get("unknown_count") or 0)
                total_skip += len(sub.get("skipped_incomplete") or [])
            except Exception as exc:
                run_errors += 1
                per_run.append({
                    "status": "FAILED",
                    "account_code": acode,
                    "run_id": rid,
                    "error": str(exc),
                    "registered_count": 0,
                    "failed_count": 0,
                    "unknown_count": 0,
                    "skipped_incomplete": [],
                })

        if total_fail == 0 and total_unk == 0 and run_errors == 0:
            overall = "SUCCESS" if total_reg > 0 else "NOOP"
        elif total_reg > 0:
            overall = "PARTIAL"
        else:
            overall = "FAILED" if (total_fail > 0 or run_errors > 0) else "PARTIAL"

        elapsed = time.monotonic() - t0
        run_label = ", ".join(f"#{rid}({acode})" for rid, acode, _ in targets)
        self.logger.emit(
            level="INFO" if overall in ("SUCCESS", "NOOP") else "WARNING",
            category="GENERAL" if overall in ("SUCCESS", "NOOP") else "IMPORTANT_NOTICE",
            phase="INVOICE",
            message_ko=(
                f"통합 송장등록 {('완료' if overall == 'SUCCESS' else '처리 대상 없음' if overall == 'NOOP' else '부분완료' if overall == 'PARTIAL' else '실패')} "
                f"(대상 {run_label}, 성공 {total_reg}건, 실패 {total_fail}건, 미확정 {total_unk}건, {elapsed:.1f}초)"
            ),
            next_action_ko=None if overall in ("SUCCESS", "NOOP") else "실패·미확정 Run의 '송장 재확인·재개' 또는 '마감 재확인·재개'를 실행하세요.",
            details={"run_ids": [rid for rid, _, _ in targets], "registered_count": total_reg, "failed_count": total_fail, "unknown_count": total_unk},
        )
        return {
            "status": overall,
            "run_ids": [rid for rid, _, _ in targets],
            "registered_count": total_reg,
            "failed_count": total_fail,
            "unknown_count": total_unk,
            "skipped_incomplete_count": total_skip,
            "runs": per_run,
        }

    def reconcile_and_resume_close(self, account_code: str, work_date: date, run_id: int) -> dict[str, Any]:
        adapter = self._require_adapter(account_code)
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="CLOSE",
            account_code=account_code,
            message_ko=f"[{account_code}] 마감 미확정 건 재확인 및 재개 시작 (Run #{run_id})",
        )
        reconciled = self.close_service.reconcile_unknown_confirmations(
            run_id,
            self._make_confirm_reconcile_fn_for(account_code, adapter, run_id=run_id),
            expected_account_code=account_code,
            expected_work_date=work_date,
        )
        resumed = self.close_service.resume_close_run(
            account_code,
            work_date,
            run_id,
            confirm_fn=self._make_confirm_fn_for(
                account_code, adapter, run_id=run_id, require_remote_precheck=True
            ),
        )
        # F-17: Report true Run-wide remaining failed/unknown counts from DB so UI & logs stay consistent
        with self.db.read_connection() as conn:
            rem_row = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN ea.status = 'FAILED' THEN 1 ELSE 0 END) AS rem_failed,
                    SUM(CASE WHEN ea.status IN ('UNKNOWN_PENDING_RECONCILE', 'INTENT_SAVED') THEN 1 ELSE 0 END) AS rem_unknown
                FROM external_actions ea
                LEFT JOIN run_deliveries rd ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                WHERE ea.run_id = ? AND ea.action_type = 'ORDER_CONFIRM'
                  AND COALESCE(rd.current_status, '') != 'REVISED_CANCELLED'
                """,
                (run_id,),
            ).fetchone()
        rem_failed = int((rem_row["rem_failed"] if rem_row else 0) or 0)
        rem_unknown = int((rem_row["rem_unknown"] if rem_row else 0) or 0)
        eff_failed = max(resumed.failed_confirm_count, rem_failed)
        eff_unknown = max(resumed.unknown_confirm_count, rem_unknown)
        eff_status = "PARTIAL" if (eff_unknown > 0 or eff_failed > 0) and resumed.status in ("NOOP", "SUCCESS", "COMPLETED") else resumed.status
        has_issue = eff_failed > 0 or eff_unknown > 0
        self.logger.emit(
            level="WARNING" if has_issue else "INFO",
            category="IMPORTANT_NOTICE" if has_issue else "GENERAL",
            phase="CLOSE",
            account_code=account_code,
            message_ko=(
                f"[{account_code}] 마감 복구·재개 완료 (Run #{run_id} — "
                f"재확인 {reconciled}건, 확정 {resumed.confirmed_count}건, "
                f"실패 {eff_failed}건, 미확정 {eff_unknown}건)"
            ),
            next_action_ko=(
                "남은 실패·미확정 건은 쇼핑몰 통신 상태를 확인한 뒤 마감 복구·재개를 다시 실행하세요."
                if has_issue
                else None
            ),
            details={"run_id": run_id, "failed": eff_failed, "unknown": eff_unknown},
        )
        return {
            "status": eff_status,
            "account_code": resumed.account_code,
            "run_id": run_id,
            "reconciled_unknown_count": reconciled,
            "confirmed_count": resumed.confirmed_count,
            "failed_confirm_count": eff_failed,
            "unknown_confirm_count": eff_unknown,
        }

    def reconcile_and_resume_invoices(self, account_code: str, run_id: int) -> dict[str, Any]:
        adapter = self._require_adapter(account_code)
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="INVOICE",
            account_code=account_code,
            message_ko=f"[{account_code}] 송장 미확정 건 재확인 및 재개 시작 (Run #{run_id})",
        )
        reconciled = self.invoice_service.reconcile_unknown_invoices(
            run_id,
            self._make_invoice_reconcile_fn_for(account_code, adapter, run_id=run_id),
            expected_account_code=account_code,
        )
        resumed = self.invoice_service.resume_invoice_registration(
            account_code,
            run_id,
            register_fn=self._make_invoice_register_fn_for(account_code, adapter, run_id=run_id),
        )
        # F-17: Report true Run-wide remaining failed/unknown counts from DB alongside reconciled summary
        with self.db.read_connection() as conn:
            rem_row = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN ea.status = 'FAILED' THEN 1 ELSE 0 END) AS rem_failed,
                    SUM(CASE WHEN ea.status IN ('UNKNOWN_PENDING_RECONCILE', 'INTENT_SAVED') THEN 1 ELSE 0 END) AS rem_unknown
                FROM external_actions ea
                LEFT JOIN run_deliveries rd ON rd.run_id = ea.run_id AND rd.delivery_key = ea.delivery_key
                WHERE ea.run_id = ? AND ea.action_type = 'INVOICE_REGISTER'
                  AND COALESCE(rd.current_status, '') != 'REVISED_CANCELLED'
                """,
                (run_id,),
            ).fetchone()
        rem_failed = int((rem_row["rem_failed"] if rem_row else 0) or 0)
        rem_unknown = int((rem_row["rem_unknown"] if rem_row else 0) or 0)
        eff_failed = max(resumed.failed_count, rem_failed)
        eff_unknown = max(resumed.unknown_count, rem_unknown, int(reconciled.get("unverifiable", 0)))
        eff_status = (
            "PARTIAL"
            if (eff_unknown > 0 or eff_failed > 0) and resumed.status in ("NOOP", "SUCCESS", "COMPLETED")
            else resumed.status
        )
        return {
            "status": eff_status,
            "account_code": resumed.account_code,
            "run_id": run_id,
            "reconciled": reconciled,
            "registered_count": resumed.registered_count,
            "failed_count": eff_failed,
            "unknown_count": eff_unknown,
            "skipped_incomplete": list(resumed.skipped_incomplete),
        }

    def run_backup(self) -> dict[str, Any]:
        bkp = backup_operations_db(self.db.db_path, self.backup_dir)
        self.logger.emit(
            level="INFO" if bkp.status == "VALID_BACKUP" else "ERROR",
            category="GENERAL" if bkp.status == "VALID_BACKUP" else "IMPORTANT_NOTICE",
            phase="BACKUP",
            message_ko=(
                f"온라인 백업 {status_label_ko(bkp.status)} "
                f"({bkp.backup_path.name if bkp.backup_path else '파일 없음'})"
            ),
            next_action_ko=(
                None
                if bkp.status == "VALID_BACKUP"
                else "백업 폴더 쓰기 권한과 디스크 여유 공간을 확인한 뒤 온라인 백업을 다시 실행하세요."
            ),
            details={"status": bkp.status, "backup_file": bkp.backup_path.name if bkp.backup_path else None},
        )
        return {
            "status": bkp.status,
            "backup_file": bkp.backup_path.name if bkp.backup_path else None,
            "sha256": bkp.sha256,
        }

    def fetch_single_order_detail(
        self,
        account_code: str,
        query_id: str,
        work_date: Optional[date] = None,
    ) -> dict[str, Any]:
        """Fetch live single-order detail from Coupang/Naver API and persist updated doc to SQLite.

        V15-F09: Intentionally does NOT create a QUERY work_unit (Q01) or alter day-start/full-sync
        completion status or per-round checklist snapshots. Updates only the target order document(s)
        in SQLite via OrderDocumentStore.upsert_order(..., work_id=None).
        """
        acc = str(account_code or "").strip()
        qid = str(query_id or "").strip()
        if not acc:
            raise ValueError("MISSING_ACCOUNT_CODE")
        if not qid:
            raise ValueError("MISSING_ORDER_OR_DELIVERY_ID")
        adapter = self._require_adapter(acc)
        wd = work_date or datetime.now(KST).date()

        # Resolve account_id, channel_prefix, and optional local_doc
        local_doc: Optional[dict[str, Any]] = None
        resolved_oid: Optional[str] = None
        account_id: Optional[int] = None
        channel_prefix: str = acc[:2].upper()
        with self.db.read_connection() as conn:
            acc_row = conn.execute(
                """
                SELECT a.account_id, c.channel_prefix
                FROM accounts a
                JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_code = ?
                """,
                (acc,),
            ).fetchone()
            if acc_row is None:
                raise ValueError(f"UNKNOWN_ACCOUNT:{acc}")
            account_id = int(acc_row["account_id"])
            channel_prefix = str(acc_row["channel_prefix"]).upper()

            row = conn.execute(
                """
                SELECT o.external_order_id, o.latest_doc_json
                FROM orders o
                WHERE o.account_id = ? AND o.external_order_id = ?
                """,
                (account_id, qid),
            ).fetchone()
            if row is not None:
                resolved_oid = str(row["external_order_id"])
                try:
                    parsed = json.loads(row["latest_doc_json"] or "{}")
                    if isinstance(parsed, dict):
                        local_doc = parsed
                except Exception:
                    local_doc = None

        streams: list[tuple[str, Callable[[], Any]]] = []
        target_keys: list[str] = []
        if isinstance(adapter, CoupangChannelAdapter):
            if local_doc:
                raw_ships = local_doc.get("shipments")
                if isinstance(raw_ships, dict):
                    ship_iter = raw_ships.values()
                elif isinstance(raw_ships, list):
                    ship_iter = raw_ships
                else:
                    ship_iter = ()
                for sh in ship_iter:
                    if isinstance(sh, dict) and sh.get("shipmentBoxId") not in (None, ""):
                        target_keys.append(str(sh["shipmentBoxId"]))
                if not target_keys and local_doc.get("shipmentBoxId") not in (None, ""):
                    target_keys.append(str(local_doc["shipmentBoxId"]))
            if not target_keys:
                target_keys = [qid]
            target_keys = list(dict.fromkeys(target_keys))
            for dk in target_keys:
                streams.append(("CP_SINGLE_DETAIL", (lambda _dk=dk: adapter.fetch_shipment_detail(_dk))))
        elif isinstance(adapter, NaverChannelAdapter):
            if local_doc:
                po_list = local_doc.get("productOrders")
                if isinstance(po_list, list):
                    for po in po_list:
                        if isinstance(po, dict) and po.get("productOrderId") not in (None, ""):
                            target_keys.append(str(po["productOrderId"]))
                if not target_keys and local_doc.get("productOrderId") not in (None, ""):
                    target_keys.append(str(local_doc["productOrderId"]))
            if not target_keys:
                target_keys = [qid]
            target_keys = list(dict.fromkeys(target_keys))
            streams.append(("NV_SINGLE_DETAIL", (lambda _dks=list(target_keys): adapter.fetch_details(_dks))))
        elif isinstance(adapter, ElevenStChannelAdapter):
            ord_targets: list[str] = []
            if resolved_oid:
                ord_targets.append(resolved_oid)
            elif qid:
                dlv_ctx = self._lookup_st_delivery_context(acc, qid)
                if dlv_ctx and dlv_ctx.get("orderIds"):
                    ord_targets.extend(str(oid) for oid in dlv_ctx["orderIds"] if str(oid).strip())
                elif dlv_ctx and dlv_ctx.get("orderId"):
                    ord_targets.append(str(dlv_ctx["orderId"]))
                else:
                    ord_targets.append(qid)
            target_keys = list(dict.fromkeys(ord_targets))
            if target_keys:
                for oid in target_keys:
                    streams.append(
                        ("ST_SINGLE_DETAIL", (lambda _oid=oid: adapter.fetch_order_complete_by_ord_no(_oid, stream_name="ST_SINGLE_DETAIL")))
                    )
                streams.append(
                    ("ST_ORDER_STATUS", (lambda _oids=list(target_keys): adapter.fetch_order_status_by_ord_nos(_oids, stream_name="ST_ORDER_STATUS")))
                )
            else:
                for st_sname, st_rr in adapter.fetch_recent_orders_for_single_detail(wd):
                    streams.append((st_sname, (lambda _rr=st_rr: _rr)))
        elif isinstance(adapter, Cafe24ChannelAdapter):
            cf_oids: list[str] = []
            if resolved_oid:
                cf_oids.append(resolved_oid)
            elif qid:
                cf_ctx = self._lookup_cf_delivery_context(acc, qid)
                if cf_ctx and cf_ctx.get("orderId"):
                    cf_oids.append(str(cf_ctx["orderId"]))
                else:
                    # P2-05: Exact account-wide match on MarketPlus marketOrderNo (no 20-row truncation)
                    with self.db.read_connection() as conn:
                        cur = conn.execute(
                            "SELECT external_order_id, latest_doc_json FROM orders WHERE account_id = ? AND latest_doc_json LIKE ? ORDER BY order_pk DESC",
                            (account_id, f"%{qid}%"),
                        )
                        for cr in cur:
                            try:
                                cdoc = json.loads(cr["latest_doc_json"] or "{}")
                            except Exception:
                                continue
                            if not isinstance(cdoc, dict):
                                continue
                            cships = cdoc.get("shipments") if isinstance(cdoc.get("shipments"), list) else []
                            if str(cdoc.get("marketOrderNo") or "").strip() == qid or any(
                                isinstance(sh, dict) and str(sh.get("marketOrderNo") or "").strip() == qid
                                for sh in cships
                            ):
                                oid_m = str(cr["external_order_id"])
                                if oid_m not in cf_oids:
                                    cf_oids.append(oid_m)
                    if len(cf_oids) > 1:
                        raise ValueError(f"AMBIGUOUS_MARKET_ORDER_NO:{qid}:{','.join(cf_oids)}")
                    if not cf_oids:
                        cf_oids.append(qid)
            target_keys = list(dict.fromkeys(cf_oids))
            for oid in target_keys:
                streams.append(
                    ("CF_SINGLE_DETAIL", (lambda _oid=oid: adapter.fetch_order_detail(_oid, stream_name="CF_SINGLE_DETAIL")))
                )
        else:
            raise ValueError(f"UNSUPPORTED_ADAPTER_FOR_SINGLE_DETAIL:{acc}")

        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="SYNC",
            account_code=acc,
            message_ko=f"[{acc}] 단일 주문 API 상세조회 시작 (입력: {qid}, 대상키 {len(target_keys)}건 · 전체조회 회차 미변경)",
        )

        total_inserted = 0
        total_updated = 0
        total_unchanged = 0
        any_failed = False
        extracted_total = 0
        updated_oids: list[str] = []

        pending_traces: dict[tuple[Any, ...], list[Any]] = {}

        def _drain_single_traces() -> None:
            try:
                drained = adapter.consume_http_traces() or {}
            except Exception:
                return
            if isinstance(drained, dict):
                for sig, q_items in drained.items():
                    pending_traces.setdefault(sig, []).extend(q_items)

        _drain_single_traces()

        for stream_name, call_fn in streams:
            read_result = call_fn()
            _drain_single_traces()
            stream_failed = False
            trace_requests: list[dict[str, Any]] = []
            for att in getattr(read_result, "attempts", ()) or ():
                http_st = getattr(att.response, "status", None) if att.response is not None else None
                is_att_fail = att.error is not None or att.response is None or int(http_st or 0) >= 400
                if is_att_fail:
                    any_failed = True
                    stream_failed = True
                req_obj = getattr(att, "request", None)
                sig = (
                    getattr(req_obj, "stream", stream_name),
                    getattr(req_obj, "method", "GET"),
                    tuple(getattr(req_obj, "params", ()) or ()),
                    tuple(getattr(req_obj, "ids", ()) or ()),
                )
                tq = pending_traces.get(sig)
                attempt_logs = tq.pop(0) if tq else ()
                if attempt_logs:
                    att_entries = [
                        {
                            "outcome": getattr(rec, "outcome", None),
                            "http_status": getattr(rec, "status_code", None),
                            "error_code": getattr(rec, "error_code", None),
                        }
                        for rec in attempt_logs
                    ]
                else:
                    att_entries = [
                        {
                            "outcome": (
                                ("RETRYABLE_ERROR" if (http_st is None or int(http_st) >= 500 or int(http_st) == 429) else "FATAL_ERROR")
                                if is_att_fail
                                else "SUCCESS"
                            ),
                            "http_status": http_st,
                            "error_code": att.error,
                        }
                    ]
                trace_requests.append(
                    {
                        "stream": getattr(req_obj, "stream", stream_name),
                        "method": getattr(req_obj, "method", "GET"),
                        "params": list(getattr(req_obj, "params", ()) or ()),
                        "ids_count": len(getattr(req_obj, "ids", ()) or ()),
                        "status": "FAILED" if is_att_fail else "SUCCESS",
                        "attempts": att_entries,
                    }
                )
            if getattr(read_result, "issues", None):
                any_failed = True
                stream_failed = True
            if hasattr(read_result, "collection_complete") and not read_result.collection_complete:
                any_failed = True
                stream_failed = True

            extracted_orders, envelopes = _extract_orders_from_read_result(
                read_result,
                channel_prefix=channel_prefix,
            )
            extracted_total += len(extracted_orders)

            # D08 / F16: Preserve non-order API envelopes & errors without creating Q work_executions
            for env in envelopes:
                kind = "ERROR" if "error" in env else "ENVELOPE"
                self.sync_service.order_store.record_api_business_result(
                    account_id,
                    stream_name,
                    kind,
                    env,
                    work_id=None,
                    attempt_exec_id=None,
                    scope={"stream": stream_name, "query_id": qid},
                )
            # D08 / F15: Preserve single-detail HTTP request & retry attempt evidence without Q numbering
            if trace_requests:
                self.sync_service.order_store.record_api_business_result(
                    account_id,
                    stream_name,
                    "ERROR" if stream_failed else "BATCH_RESULT",
                    {
                        "trace_kind": "SINGLE_DETAIL_HTTP_TRACE",
                        "query_id": qid,
                        "target_keys": list(target_keys),
                        "requests": trace_requests,
                    },
                    work_id=None,
                    attempt_exec_id=None,
                    scope={"stream": stream_name, "query_id": qid, "trace_kind": "SINGLE_DETAIL_HTTP_TRACE"},
                )
            # Do NOT pollute pending_discoveries with user-typed non-existent IDs;
            # preserve missing_ids only in api_business_results as an ERROR audit record.
            missing_ids_list = list(getattr(read_result, "missing_ids", ()) or ())
            if missing_ids_list:
                self.sync_service.order_store.record_api_business_result(
                    account_id,
                    stream_name,
                    "ERROR",
                    {
                        "trace_kind": "SINGLE_DETAIL_MISSING_IDS",
                        "query_id": qid,
                        "missing_ids": missing_ids_list,
                    },
                    work_id=None,
                    attempt_exec_id=None,
                    scope={"stream": stream_name, "query_id": qid, "trace_kind": "SINGLE_DETAIL_MISSING_IDS"},
                )
            with self.db.keep_open():
                for ext_id, doc, obs_ts, status_val, _is_sufficient in extracted_orders:
                    res = self.sync_service.order_store.upsert_order(
                        account_id,
                        ext_id,
                        doc,
                        source_op=stream_name,
                        source_observed_at_utc=obs_ts,
                        work_id=None,
                        order_status=status_val,
                    )
                    updated_oids.append(ext_id)
                    if res.value.action == "INSERTED":
                        total_inserted += 1
                    elif res.value.action == "UPDATED":
                        total_updated += 1
                    else:
                        total_unchanged += 1

        if extracted_total > 0 and not any_failed:
            overall_status = "SUCCESS"
        elif extracted_total > 0 and any_failed:
            overall_status = "PARTIAL"
        elif extracted_total == 0 and not any_failed:
            overall_status = "NOOP"
        else:
            overall_status = "FAILED"

        if not resolved_oid and updated_oids:
            resolved_oid = updated_oids[0]
        if not resolved_oid and not isinstance(adapter, Cafe24ChannelAdapter):
            with self.db.read_connection() as conn:
                r3 = conn.execute(
                    """
                    SELECT o.external_order_id
                    FROM orders o
                    WHERE o.account_id = ? AND (o.external_order_id = ? OR o.latest_doc_json LIKE ?)
                    ORDER BY o.updated_at_utc DESC, o.order_pk DESC
                    LIMIT 1
                    """,
                    (account_id, qid, f"%{qid}%"),
                ).fetchone()
                if r3 is not None:
                    resolved_oid = str(r3["external_order_id"])

        detail = get_stored_order_detail_payload(self.db, acc, resolved_oid) if resolved_oid else None
        self.logger.emit(
            level="INFO" if overall_status in ("SUCCESS", "NOOP") else "WARNING",
            category="GENERAL" if overall_status in ("SUCCESS", "NOOP") else "IMPORTANT_NOTICE",
            phase="SYNC",
            account_code=acc,
            message_ko=(
                f"[{acc}] 단일 주문 API 상세조회 {status_label_ko(overall_status)} "
                f"(입력: {qid}"
                + (f", 주문번호: {resolved_oid}" if resolved_oid else "")
                + f", 신규 {total_inserted} · 갱신 {total_updated} · 변동없음 {total_unchanged} · 전체조회 회차 미변경)"
            ),
        )
        return {
            "status": overall_status,
            "account_code": acc,
            "query_id": qid,
            "target_keys": target_keys,
            "external_order_id": resolved_oid,
            "work_code": None,
            "orders_inserted": total_inserted,
            "orders_updated": total_updated,
            "orders_unchanged": total_unchanged,
            "detail": detail,
        }

def _summarize_order_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Extract staff-friendly summary fields from stored Coupang or Naver order JSON (read-only)."""
    raw_ships = doc.get("shipments")
    if isinstance(raw_ships, dict):
        ship_list = [v for v in raw_ships.values() if isinstance(v, dict)]
    elif isinstance(raw_ships, list):
        ship_list = [v for v in raw_ships if isinstance(v, dict)]
    else:
        ship_list = []
    first_ship = ship_list[0] if ship_list else {}

    nv_order = doc.get("order") if isinstance(doc.get("order"), dict) else {}
    recv_obj = doc.get("receiver") if isinstance(doc.get("receiver"), dict) else {}
    if not recv_obj and isinstance(first_ship.get("receiver"), dict):
        recv_obj = first_ship["receiver"]
    ord_obj = doc.get("orderer") if isinstance(doc.get("orderer"), dict) else {}
    if not ord_obj and isinstance(first_ship.get("orderer"), dict):
        ord_obj = first_ship["orderer"]
    ship_obj = doc.get("shippingAddress") if isinstance(doc.get("shippingAddress"), dict) else {}
    po_list = doc.get("productOrders") if isinstance(doc.get("productOrders"), list) else []
    first_po = po_list[0] if po_list and isinstance(po_list[0], dict) else {}
    if not ship_obj and isinstance(first_po.get("shippingAddress"), dict):
        ship_obj = first_po["shippingAddress"]
    first_deliv = first_po.get("delivery") if isinstance(first_po.get("delivery"), dict) else {}

    receiver_name = str(
        recv_obj.get("name")
        or doc.get("receiverName")
        or first_ship.get("receiverName")
        or ship_obj.get("name")
        or nv_order.get("ordererName")
        or doc.get("ordererName")
        or ""
    ).strip()
    orderer_name = str(
        ord_obj.get("name")
        or nv_order.get("ordererName")
        or doc.get("ordererName")
        or first_po.get("ordererName")
        or ""
    ).strip()
    phone = str(
        recv_obj.get("safeNumber")
        or recv_obj.get("receiverNumber")
        or doc.get("receiverSafeNumber")
        or first_ship.get("receiverSafeNumber")
        or ship_obj.get("tel1")
        or ship_obj.get("tel2")
        or ""
    ).strip()
    raw_phone2 = str(
        recv_obj.get("receiverNumber")
        or recv_obj.get("tel2")
        or doc.get("receiverNumber")
        or first_ship.get("receiverPhone")
        or ship_obj.get("tel2")
        or ""
    ).strip()
    phone2 = raw_phone2 if (raw_phone2 and raw_phone2 != phone) else ""
    raw_ord_phone = str(
        ord_obj.get("safeNumber")
        or ord_obj.get("ordererNumber")
        or ord_obj.get("tel")
        or ord_obj.get("phone")
        or nv_order.get("ordererTel")
        or doc.get("ordererTel")
        or first_po.get("ordererTel")
        or ""
    ).strip()
    orderer_phone = raw_ord_phone if (raw_ord_phone and raw_ord_phone not in (phone, phone2)) else ""
    delivery_memo = str(
        doc.get("parcelPrintMessage")
        or first_ship.get("parcelPrintMessage")
        or doc.get("shippingMemo")
        or first_po.get("shippingMemo")
        or doc.get("deliveryMemo")
        or first_ship.get("deliveryMemo")
        or doc.get("deliveryMessage")
        or first_ship.get("deliveryMessage")
        or ""
    ).strip()
    doc_tracking_no = str(
        doc.get("invoiceNumber")
        or first_ship.get("invoiceNumber")
        or first_deliv.get("trackingNumber")
        or ""
    ).strip()
    addr_parts = [
        str(recv_obj.get("addr1") or doc.get("receiverAddress") or first_ship.get("receiverAddress") or ship_obj.get("baseAddress") or "").strip(),
        str(recv_obj.get("addr2") or doc.get("receiverAddressDetail") or ship_obj.get("detailedAddress") or "").strip(),
    ]
    address = " ".join(p for p in addr_parts if p).strip()
    zipcode = str(
        recv_obj.get("postCode")
        or doc.get("receiverPostCode")
        or first_ship.get("receiverPostCode")
        or ship_obj.get("zipCode")
        or ""
    ).strip()

    items: list[dict[str, Any]] = []
    cp_items_with_ship: list[tuple[dict[str, Any], str, str]] = []
    shipments_summary: list[dict[str, Any]] = []
    if isinstance(doc.get("orderItems"), list) and doc.get("orderItems"):
        for it in doc["orderItems"]:
            if isinstance(it, dict):
                cp_items_with_ship.append((it, "", receiver_name))
    elif ship_list:
        for sh in ship_list:
            sh_sc = str(sh.get("shipmentBoxId") or sh.get("shippingCode") or "").strip()
            sh_recv = sh.get("receiver") if isinstance(sh.get("receiver"), dict) else {}
            # P2-04: Never silently attribute a shipment with missing/conflicting receiver to receiver #1
            sh_rname = str(sh_recv.get("name") or sh.get("receiverName") or "").strip()
            sh_rphone = str(sh_recv.get("safeNumber") or sh_recv.get("receiverNumber") or sh.get("receiverSafeNumber") or "").strip()
            # P2-A: Preserve ALL distinct phone numbers (receiverNumber & tel2) so secondary landline is never dropped!
            sh_extra_phones = [
                p
                for p in (
                    str(sh_recv.get("receiverNumber") or "").strip(),
                    str(sh_recv.get("tel2") or "").strip(),
                )
                if p and p != sh_rphone
            ]
            sh_rphone2 = sh_extra_phones[0] if sh_extra_phones else ""
            sh_rphone3 = sh_extra_phones[1] if len(sh_extra_phones) > 1 and sh_extra_phones[1] != sh_rphone2 else ""
            sh_raddr = " ".join(
                p
                for p in (
                    str(sh_recv.get("addr1") or sh.get("receiverAddress") or "").strip(),
                    str(sh_recv.get("addr2") or "").strip(),
                )
                if p
            ).strip()
            sh_items_list = [it for it in (sh.get("orderItems") or ()) if isinstance(it, dict)]
            for it in sh_items_list:
                cp_items_with_ship.append((it, sh_sc, sh_rname))
            shipments_summary.append(
                {
                    "shipping_code": sh_sc,
                    "receiver_name": sh_rname,
                    "phone": sh_rphone,
                    "phone2": sh_rphone2,
                    "phone3": sh_rphone3,
                    "address": sh_raddr,
                    "item_count": len(sh_items_list),
                    "total_qty": sum(int(it.get("shippingCount") or it.get("quantity") or 0) for it in sh_items_list),
                }
            )
    if len(shipments_summary) > 1:
        # R3-P2-05: Distinguish multi-recipient shipments clearly instead of attributing all items to receiver #1
        distinct_recvs = list(
            dict.fromkeys((s["receiver_name"], s["address"]) for s in shipments_summary if s["receiver_name"] or s["address"])
        )
        if len(distinct_recvs) > 1 and receiver_name:
            receiver_name = f"{receiver_name} 외 {len(distinct_recvs) - 1}곳"

    if cp_items_with_ship:
        for it, sh_sc, sh_rname in cp_items_with_ship:
            name = str(it.get("sellerProductName") or it.get("vendorItemName") or it.get("productName") or "").strip()
            opt = str(it.get("sellerProductItemName") or it.get("vendorItemName") or "").strip()
            if opt == name:
                opt = ""
            # P2-04: Preserve exact raw SKU without .strip() for Cafe24 (M03) so whitespace-distinct SKUs
            # look up the exact ProductMaster alias instead of colliding with stripped codes.
            is_cf_item = any(
                k in it for k in ("custom_variant_code", "custom_product_code", "market_custom_variant_code", "orderItemCode")
            )
            if is_cf_item:
                cf_raw_sku, _ = extract_exact_sku_code("CF", it)
                sku = cf_raw_sku if cf_raw_sku is not None else ""
            else:
                raw_sku = (
                    it.get("externalVendorSkuCode")
                    if it.get("externalVendorSkuCode") not in (None, "")
                    else (
                        it.get("sellerStockCd")
                        if it.get("sellerStockCd") not in (None, "")
                        else (
                            it.get("sellerPrdCd")
                            if it.get("sellerPrdCd") not in (None, "")
                            else it.get("vendorItemId")
                        )
                    )
                )
                sku = str(raw_sku) if raw_sku is not None else ""
            qty = int(it.get("shippingCount") or it.get("quantity") or 0)
            entry_it: dict[str, Any] = {"name": name, "option": opt, "sku": sku, "qty": qty}
            if len(shipments_summary) > 1 and sh_sc:
                entry_it["shipping_code"] = sh_sc
                if sh_rname:
                    entry_it["receiver_name"] = sh_rname
            items.append(entry_it)
    elif po_list:
        for po in po_list:
            if not isinstance(po, dict):
                continue
            name = str(po.get("productName") or "").strip()
            opt = str(po.get("productOption") or "").strip()
            sku = str(po.get("sellerProductCode") or po.get("optionManageCode") or po.get("productOrderId") or "").strip()
            qty = int(po.get("quantity") or 0)
            items.append({"name": name, "option": opt, "sku": sku, "qty": qty})
    elif doc.get("productName"):
        items.append(
            {
                "name": str(doc.get("productName") or "").strip(),
                "option": str(doc.get("productOption") or "").strip(),
                "sku": str(doc.get("sellerProductCode") or doc.get("optionManageCode") or "").strip(),
                "qty": int(doc.get("quantity") or 0),
            }
        )

    total_qty = sum(int(i.get("qty") or 0) for i in items)
    if items:
        first_name = items[0]["name"] or items[0]["sku"] or "(상품명 없음)"
        product_summary = f"{first_name} 외 {len(items) - 1}건" if len(items) > 1 else first_name
    else:
        product_summary = "(상세 항목 없음)"

    ordered_at = str(
        doc.get("orderedAt")
        or first_ship.get("orderedAt")
        or nv_order.get("orderDate")
        or nv_order.get("paymentDate")
        or doc.get("orderDate")
        or doc.get("paymentDate")
        or first_po.get("placeOrderDate")
        or first_po.get("paymentDate")
        or ""
    ).strip()
    option_summary = str(items[0].get("option") or "").strip() if items else ""
    market_id = str(doc.get("marketId") or first_ship.get("marketId") or "").strip()
    market_label_ko = str(doc.get("marketLabelKo") or first_ship.get("marketLabelKo") or "").strip()
    market_order_no = str(doc.get("marketOrderNo") or first_ship.get("marketOrderNo") or "").strip()
    return {
        "receiver_name": receiver_name,
        "orderer_name": orderer_name,
        "phone": phone,
        "phone2": phone2,
        "orderer_phone": orderer_phone,
        "zipcode": zipcode,
        "address": address,
        "delivery_memo": delivery_memo,
        "doc_tracking_no": doc_tracking_no,
        "ordered_at": ordered_at,
        "option_summary": option_summary,
        "market_id": market_id,
        "market_label_ko": market_label_ko,
        "market_order_no": market_order_no,
        "items": items,
        "shipments_summary": shipments_summary,
        "item_count": len(items),
        "total_qty": total_qty,
        "product_summary": product_summary,
    }


_ORDER_STATUS_GROUPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("PAYED", "결제완료", ("ACCEPT", "PAYED")),
    ("CONFIRMED", "발주확정", ("CONFIRMED", "INSTRUCT", "PREPARING")),
    ("SHIPPING_STANDBY", "배송대기", ("SHIPPING_STANDBY",)),
    ("SHIPPING_HOLD", "배송보류", ("SHIPPING_HOLD",)),
    ("PARTIAL_SHIPPED", "부분 등록 완료", ("PARTIAL_SHIPPED",)),
    ("SHIPPED", "송장등록 완료", ("INVOICE_REGISTERED", "EXTERNAL_MANUAL_DISPATCH", "DISPATCHED", "DEPARTURE", "NONE_TRACKING")),
    ("DELIVERING", "배송중", ("DELIVERING",)),
    ("DELIVERED", "배송완료", ("FINAL_DELIVERY", "DELIVERED")),
    ("PURCHASE_DECIDED", "구매확정", ("PURCHASE_DECIDED",)),
    ("CANCELED", "주문취소", ("CANCELED", "CANCELLED", "CANCELED_BY_NOPAYMENT", "CANCEL_REQUEST", "CANCEL", "CANCEL_DONE")),
    ("RETURN_REQUEST", "반품접수", ("RETURNS_UNCHECKED", "RETURN_REQUEST", "RELEASE_STOP_UNCHECKED")),
    ("RETURN_COMPLETED", "반품완료", ("RETURNED", "RETURNS_COMPLETED")),
    ("EXCHANGE", "교환", ("EXCHANGED", "EXCHANGE_REQUEST")),
)
_RAW_TO_STATUS_GROUP: dict[str, str] = {}
_STATUS_GROUP_ORDER: dict[str, int] = {}
for _idx, (_gkey, _gko, _raws) in enumerate(_ORDER_STATUS_GROUPS):
    _STATUS_GROUP_ORDER[_gkey] = _idx
    _RAW_TO_STATUS_GROUP[_gkey] = _gkey
    for _r in _raws:
        _RAW_TO_STATUS_GROUP[_r] = _gkey


def _canonical_status_group(st: str) -> str:
    u = str(st or "").strip().upper()
    if not u:
        return ""
    return _RAW_TO_STATUS_GROUP.get(u, u)


def list_stored_orders_payload(
    db: OperationsDB,
    *,
    account_code: Optional[str] = None,
    status: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    master_repo: Optional[ProductMasterRepository] = None,
    contract_id: str = "PROD_MASTER_V1",
) -> dict[str, Any]:
    """Read-only paginated list of stored orders from SQLite (0 external API calls).

    Uses canonical Korean status grouping (deduplicating Coupang/Naver raw codes and syncing
    already-confirmed/shipped run_deliveries) and optionally resolves ProductsDB item_alias
    for the displayed page in a single read-only batch lookup.
    """
    lim = max(1, min(int(limit), 200))
    off = max(0, int(offset))
    q_norm = (q or "").strip().lower()
    target_group = _canonical_status_group(status) if status else ""

    tracking_map: dict[tuple[str, str], list[str]] = {}
    delivery_status_by_key: dict[tuple[str, str], dict[str, str]] = {}
    doc_delivery_keys_map: dict[tuple[str, str], list[str]] = {}
    _GROUP_KO_MAP = {gkey: gko for gkey, gko, _ in _ORDER_STATUS_GROUPS}

    def _extract_doc_keys(acc_code: str, ext_oid: str, doc: dict[str, Any]) -> list[str]:
        ch_pref = acc_code[:2].upper()
        # Handle dict-shaped shipments defensively before delegating to _extract_delivery_keys_from_doc
        if ch_pref == "CP" and isinstance(doc.get("shipments"), dict):
            keys = [
                str(s["shipmentBoxId"]).strip()
                for s in doc["shipments"].values()
                if isinstance(s, dict) and s.get("shipmentBoxId") not in (None, "") and str(s["shipmentBoxId"]).strip()
            ]
            if keys:
                return list(dict.fromkeys(keys))
        return list(dict.fromkeys(_extract_delivery_keys_from_doc(ch_pref, ext_oid, doc)))

    def _get_tracking_str(acc_code: str, ext_oid: str, summ: dict[str, Any]) -> str:
        tracks = list(tracking_map.get((acc_code, ext_oid), ()))
        if not tracks and summ.get("doc_tracking_no"):
            tracks.append(summ["doc_tracking_no"])
        return ", ".join(dict.fromkeys(t for t in tracks if t))

    def _resolve_order_status_info(acc_code: str, ext_oid: str, raw_st: str) -> tuple[str, str, int, int]:
        ru = (raw_st or "").upper()
        rd_map = delivery_status_by_key.get((acc_code, ext_oid)) or {}
        if rd_map:
            doc_keys = doc_delivery_keys_map.get((acc_code, ext_oid)) or []
            all_keys = list(dict.fromkeys([*doc_keys, *rd_map.keys()]))
            total_cnt = len(all_keys)
            shipped_cnt = sum(
                1 for k in all_keys if rd_map.get(k) in ("INVOICE_REGISTERED", "EXTERNAL_MANUAL_DISPATCH")
            )
            confirmed_cnt = sum(1 for k in all_keys if rd_map.get(k) == "CONFIRMED")
            if total_cnt > 0 and ru in ("", "ACCEPT", "PAYED", "INSTRUCT", "CONFIRMED", "PREPARING"):
                if shipped_cnt == total_cnt:
                    return ("INVOICE_REGISTERED", "송장등록 완료", shipped_cnt, total_cnt)
                if shipped_cnt > 0:
                    return ("PARTIAL_SHIPPED", f"부분 등록 완료 ({shipped_cnt}/{total_cnt}건)", shipped_cnt, total_cnt)
                if confirmed_cnt > 0 and ru in ("", "ACCEPT", "PAYED"):
                    return ("CONFIRMED", "발주확정", 0, total_cnt)
            eff = raw_st or list(rd_map.values())[-1]
            grp = _canonical_status_group(eff)
            return (eff, _GROUP_KO_MAP.get(grp, ""), shipped_cnt, total_cnt)
        eff = raw_st
        grp = _canonical_status_group(eff)
        return (eff, _GROUP_KO_MAP.get(grp, ""), 0, 0)

    def _effective_order_status(acc_code: str, ext_oid: str, raw_st: str) -> str:
        return _resolve_order_status_info(acc_code, ext_oid, raw_st)[0]

    def _row_to_item(r: Any, summ: dict[str, Any]) -> dict[str, Any]:
        acc_code = str(r["account_code"])
        ext_oid = str(r["external_order_id"])
        raw_st = str(r["order_status"] or "")
        eff_st, st_label_ko, shipped_cnt, total_cnt = _resolve_order_status_info(acc_code, ext_oid, raw_st)
        return {
            "account_code": acc_code,
            "display_name": r["display_name"],
            "external_order_id": ext_oid,
            "order_status": raw_st,
            "effective_status": eff_st,
            "status_group": _canonical_status_group(eff_st),
            "status_label_ko": st_label_ko,
            "delivery_shipped_count": shipped_cnt,
            "delivery_total_count": total_cnt,
            "doc_version": int(r["doc_version"] or 1),
            "updated_at_utc": r["updated_at_utc"] or "",
            "last_work_id": r["last_work_id"] or "",
            "receiver_name": summ["receiver_name"],
            "orderer_name": summ["orderer_name"],
            "phone": summ["phone"],
            "phone2": summ["phone2"],
            "orderer_phone": summ["orderer_phone"],
            "zipcode": summ["zipcode"],
            "address": summ["address"],
            "delivery_memo": summ["delivery_memo"],
            "tracking_no": _get_tracking_str(acc_code, ext_oid, summ),
            "ordered_at": summ["ordered_at"],
            "option_summary": summ["option_summary"],
            "market_id": summ.get("market_id", ""),
            "market_label_ko": summ.get("market_label_ko", ""),
            "market_order_no": summ.get("market_order_no", ""),
            "product_summary": summ["product_summary"],
            "total_qty": summ["total_qty"],
            "_items": summ["items"],
        }

    def _apply_product_aliases(items_page: list[dict[str, Any]]) -> None:
        alias_map: dict[str, str] = {}
        if master_repo is not None and items_page:
            skus: list[str] = []
            for row_item in items_page:
                for it in row_item.get("_items") or ():
                    raw_sku = it.get("sku")
                    sku = raw_sku if isinstance(raw_sku, str) else (str(raw_sku) if raw_sku is not None else "")
                    if sku != "":
                        skus.append(sku)
            unique_skus = list(dict.fromkeys(skus))
            if unique_skus:
                try:
                    snap = master_repo.read_codes(tuple(unique_skus), contract_id=contract_id)
                    # R3-P2-04: Read aliases from real MasterSnapshot.results / packing.items
                    packing_name_by_id: dict[int, str] = {}
                    packing_obj = getattr(snap, "packing", None)
                    if packing_obj is not None:
                        for ip in getattr(packing_obj, "items", ()) or ():
                            iid = getattr(ip, "item_id", None)
                            cname = str(getattr(ip, "checklist_name", "") or "").strip()
                            if iid is not None and cname:
                                packing_name_by_id[int(iid)] = cname
                    for lu in getattr(snap, "results", ()) or ():
                        if getattr(lu, "status", None) != "FOUND":
                            continue
                        code = getattr(lu, "code", None)
                        if not isinstance(code, str) or code == "":
                            continue
                        al = ""
                        # P2-03: Match component item_id (NOT sales_product_id) against packing_name_by_id!
                        comps = getattr(lu, "components", ()) or ()
                        if comps:
                            c0 = comps[0]
                            cid = getattr(c0, "item_id", None)
                            if cid is not None and int(cid) in packing_name_by_id:
                                al = packing_name_by_id[int(cid)]
                            if not al:
                                al = str(getattr(c0, "item_name", "") or "").strip()
                        if not al:
                            al = str(getattr(lu, "product_name", "") or "").strip()
                        if al:
                            alias_map[code] = al
                    if hasattr(snap, "products") and isinstance(snap.products, dict):
                        for code, prod in snap.products.items():
                            al = str(getattr(prod, "item_alias", "") or "").strip()
                            if al and code not in alias_map:
                                alias_map[code] = al
                except Exception:
                    alias_map = {}
        for row_item in items_page:
            raw_items = row_item.pop("_items", None) or []
            if alias_map and raw_items:
                r0 = raw_items[0].get("sku")
                first_sku = r0 if isinstance(r0, str) else (str(r0) if r0 is not None else "")
                first_alias = alias_map.get(first_sku)
                if first_alias:
                    row_item["product_summary"] = (
                        f"{first_alias} 외 {len(raw_items) - 1}건" if len(raw_items) > 1 else first_alias
                    )

    with db.read_connection() as conn:
        for rd_r in conn.execute(
            """
            SELECT a.account_code, rd.external_order_id, rd.delivery_key, rd.current_status
            FROM run_deliveries rd
            JOIN accounts a ON rd.account_id = a.account_id
            WHERE rd.current_status != 'REVISED_CANCELLED'
            ORDER BY rd.run_delivery_id ASC
            """
        ).fetchall():
            dkey = str(rd_r["delivery_key"] or "")
            delivery_status_by_key.setdefault(
                (str(rd_r["account_code"]), str(rd_r["external_order_id"])), {}
            )[dkey] = str(rd_r["current_status"])
        if delivery_status_by_key:
            for doc_r in conn.execute(
                """
                SELECT DISTINCT a.account_code, o.external_order_id, o.latest_doc_json
                FROM orders o
                JOIN accounts a ON o.account_id = a.account_id
                JOIN run_deliveries rd
                  ON rd.account_id = o.account_id
                 AND rd.external_order_id = o.external_order_id
                 AND rd.current_status != 'REVISED_CANCELLED'
                """
            ).fetchall():
                acc_c = str(doc_r["account_code"])
                ext_id = str(doc_r["external_order_id"])
                try:
                    parsed_doc = json.loads(doc_r["latest_doc_json"] or "{}")
                    if isinstance(parsed_doc, dict):
                        doc_delivery_keys_map[(acc_c, ext_id)] = _extract_doc_keys(acc_c, ext_id, parsed_doc)
                except Exception:
                    pass
        for tr in conn.execute(
            """
            SELECT a.account_code, rd.external_order_id, bi.tracking_no
            FROM run_deliveries rd
            JOIN accounts a ON rd.account_id = a.account_id
            JOIN frozen_boxes fb ON fb.run_delivery_id = rd.run_delivery_id AND fb.is_active = 1
            JOIN box_invoices bi ON bi.frozen_box_id = fb.frozen_box_id AND bi.is_active = 1
            WHERE rd.current_status != 'REVISED_CANCELLED'
            ORDER BY bi.box_invoice_id ASC
            """
        ).fetchall():
            tracking_map.setdefault((str(tr["account_code"]), str(tr["external_order_id"])), []).append(str(tr["tracking_no"]))

        # Compute canonical deduplicated status list in business-flow order (lightweight, no JSON blob read)
        present_groups: set[str] = set()
        for sr in conn.execute(
            """
            SELECT a.account_code, o.external_order_id, o.order_status
            FROM orders o
            JOIN accounts a ON o.account_id = a.account_id
            """
        ).fetchall():
            eff = _effective_order_status(str(sr["account_code"]), str(sr["external_order_id"]), str(sr["order_status"] or ""))
            grp = _canonical_status_group(eff)
            if grp:
                present_groups.add(grp)
        statuses = sorted(
            present_groups,
            key=lambda g: (_STATUS_GROUP_ORDER.get(g, 999), g),
        )

        clauses: list[str] = []
        params: list[Any] = []
        if account_code:
            clauses.append("a.account_code = ?")
            params.append(account_code)
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""

        if not q_norm:
            if not target_group:
                total = int(
                    conn.execute(
                        f"""
                        SELECT COUNT(*)
                        FROM orders o
                        JOIN accounts a ON o.account_id = a.account_id
                        {where_sql}
                        """,
                        params,
                    ).fetchone()[0]
                )
                pk_rows = conn.execute(
                    f"""
                    SELECT o.order_pk
                    FROM orders o
                    JOIN accounts a ON o.account_id = a.account_id
                    {where_sql}
                    ORDER BY o.updated_at_utc DESC, o.order_pk DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*params, lim, off],
                ).fetchall()
                page_pks = [int(r["order_pk"]) for r in pk_rows]
            else:
                # Filter lightweight metadata rows by canonical effective status group
                meta_rows = conn.execute(
                    f"""
                    SELECT o.order_pk, a.account_code, o.external_order_id, o.order_status
                    FROM orders o
                    JOIN accounts a ON o.account_id = a.account_id
                    {where_sql}
                    ORDER BY o.updated_at_utc DESC, o.order_pk DESC
                    """,
                    params,
                ).fetchall()
                matched_pks: list[int] = []
                for mr in meta_rows:
                    eff = _effective_order_status(
                        str(mr["account_code"]), str(mr["external_order_id"]), str(mr["order_status"] or "")
                    )
                    if _canonical_status_group(eff) == target_group:
                        matched_pks.append(int(mr["order_pk"]))
                total = len(matched_pks)
                page_pks = matched_pks[off : off + lim]

            page: list[dict[str, Any]] = []
            if page_pks:
                ph = ",".join("?" for _ in page_pks)
                detail_rows = conn.execute(
                    f"""
                    SELECT o.order_pk, a.account_code, a.display_name, o.external_order_id, o.order_status,
                           o.doc_version, o.updated_at_utc, o.last_work_id, o.latest_doc_json
                    FROM orders o
                    JOIN accounts a ON o.account_id = a.account_id
                    WHERE o.order_pk IN ({ph})
                    """,
                    page_pks,
                ).fetchall()
                by_pk = {int(r["order_pk"]): r for r in detail_rows}
                for pk in page_pks:
                    r = by_pk.get(pk)
                    if r is None:
                        continue
                    try:
                        doc = json.loads(r["latest_doc_json"] or "{}")
                        if not isinstance(doc, dict):
                            doc = {}
                    except Exception:
                        doc = {}
                    page.append(_row_to_item(r, _summarize_order_doc(doc)))
            _apply_product_aliases(page)
            return {
                "total": total,
                "limit": lim,
                "offset": off,
                "statuses": statuses,
                "orders": page,
            }

        # Streaming search path (never fetchall() all latest_doc_json; PK-indexed reverse scan)
        like_pat = f"%{q_norm}%"
        q_digits = "".join(ch for ch in q_norm if ch.isdigit())
        digits_pat = f"%{q_digits}%" if len(q_digits) >= 4 else like_pat
        search_clauses = list(clauses)
        search_clauses.append(
            "(LOWER(o.external_order_id) LIKE ? OR LOWER(a.account_code) LIKE ? "
            "OR LOWER(COALESCE(a.display_name, '')) LIKE ? OR LOWER(COALESCE(o.order_status, '')) LIKE ? "
            "OR LOWER(COALESCE(o.latest_doc_json, '')) LIKE ? "
            "OR LOWER(REPLACE(COALESCE(o.latest_doc_json, ''), '-', '')) LIKE ? "
            "OR EXISTS (SELECT 1 FROM run_deliveries rd "
            "JOIN frozen_boxes fb ON fb.run_delivery_id = rd.run_delivery_id AND fb.is_active = 1 "
            "JOIN box_invoices bi ON bi.frozen_box_id = fb.frozen_box_id AND bi.is_active = 1 "
            "WHERE rd.account_id = o.account_id AND rd.external_order_id = o.external_order_id "
            "AND rd.current_status != 'REVISED_CANCELLED' AND LOWER(bi.tracking_no) LIKE ?))"
        )
        search_params = [*params, like_pat, like_pat, like_pat, like_pat, like_pat, digits_pat, like_pat]
        search_where = "WHERE " + " AND ".join(search_clauses)
        cur = conn.execute(
            f"""
            SELECT a.account_code, a.display_name, o.external_order_id, o.order_status,
                   o.doc_version, o.updated_at_utc, o.last_work_id, o.latest_doc_json
            FROM orders o
            JOIN accounts a ON o.account_id = a.account_id
            {search_where}
            ORDER BY o.order_pk DESC
            """,
            search_params,
        )
        total = 0
        page = []
        for r in cur:
            acc_c = str(r["account_code"])
            ext_id = str(r["external_order_id"])
            raw_st = str(r["order_status"] or "")
            eff_st, st_label_ko, _, _ = _resolve_order_status_info(acc_c, ext_id, raw_st)
            if target_group and _canonical_status_group(eff_st) != target_group:
                continue
            try:
                doc = json.loads(r["latest_doc_json"] or "{}")
                if not isinstance(doc, dict):
                    doc = {}
            except Exception:
                doc = {}
            summ = _summarize_order_doc(doc)
            trk_str = _get_tracking_str(acc_c, ext_id, summ)
            phone_digits = " ".join(
                "".join(ch for ch in ph if ch.isdigit())
                for ph in (summ["phone"], summ["phone2"], summ["orderer_phone"])
                if ph
            )
            ship_recvs_text = " ".join(
                f"{sh.get('shipping_code', '')} {sh.get('receiver_name', '')} {sh.get('phone', '')} "
                f"{''.join(ch for ch in str(sh.get('phone', '')) if ch.isdigit())} "
                f"{sh.get('phone2', '')} {''.join(ch for ch in str(sh.get('phone2', '')) if ch.isdigit())} "
                f"{sh.get('phone3', '')} {''.join(ch for ch in str(sh.get('phone3', '')) if ch.isdigit())} "
                f"{sh.get('address', '')}"
                for sh in (summ.get("shipments_summary") or ())
            )
            haystack = " ".join(
                [
                    ext_id,
                    acc_c,
                    str(r["display_name"] or ""),
                    raw_st,
                    eff_st,
                    st_label_ko,
                    summ["receiver_name"],
                    summ["orderer_name"],
                    summ["phone"],
                    summ["phone2"],
                    summ["orderer_phone"],
                    phone_digits,
                    trk_str,
                    summ["delivery_memo"],
                    summ["address"],
                    ship_recvs_text,
                    summ.get("market_id", ""),
                    summ.get("market_label_ko", ""),
                    summ.get("market_order_no", ""),
                    " ".join(f"{it['name']} {it['option']} {it['sku']}" for it in summ["items"]),
                ]
            ).lower()
            if q_norm not in haystack:
                continue
            if total >= off and len(page) < lim:
                page.append(_row_to_item(r, summ))
            total += 1
        _apply_product_aliases(page)

    return {
        "total": total,
        "limit": lim,
        "offset": off,
        "statuses": statuses,
        "orders": page,
    }


def get_stored_order_detail_payload(
    db: OperationsDB,
    account_code: str,
    external_order_id: str,
) -> Optional[dict[str, Any]]:
    """Read-only full detail of one stored order from SQLite (0 external API calls)."""
    with db.read_connection() as conn:
        row = conn.execute(
            """
            SELECT a.account_code, a.display_name, o.external_order_id, o.order_status,
                   o.doc_version, o.source_observed_at_utc, o.updated_at_utc,
                   o.last_source_op, o.last_work_id, o.latest_doc_json
            FROM orders o
            JOIN accounts a ON o.account_id = a.account_id
            WHERE a.account_code = ? AND o.external_order_id = ?
            """,
            (account_code, external_order_id),
        ).fetchone()
    if row is None:
        return None
    try:
        doc = json.loads(row["latest_doc_json"] or "{}")
        if not isinstance(doc, dict):
            doc = {"raw": doc}
    except Exception:
        doc = {}
    summ = _summarize_order_doc(doc)
    return {
        "account_code": row["account_code"],
        "display_name": row["display_name"],
        "external_order_id": row["external_order_id"],
        "order_status": row["order_status"] or "",
        "doc_version": int(row["doc_version"] or 1),
        "source_observed_at_utc": row["source_observed_at_utc"] or "",
        "updated_at_utc": row["updated_at_utc"] or "",
        "last_source_op": row["last_source_op"] or "",
        "last_work_id": row["last_work_id"] or "",
        "summary": summ,
        "doc": doc,
    }


_TODAY_SUMMARY_CACHE: dict[str, tuple[tuple[Any, ...], dict[str, Any]]] = {}
_TODAY_SUMMARY_LOCK = threading.Lock()


def _master_repo_fingerprint(workflow: Optional[StaffWorkflowController]) -> tuple[Any, ...]:
    if workflow is None or workflow.master_repo is None:
        return (False, None, None, None, None, None)
    cid = getattr(workflow, "contract_id", None)
    mpath = getattr(workflow.master_repo, "db_path", None)
    if mpath is not None:
        base = Path(mpath)
        parts: list[Any] = [True, str(base.resolve()) if base.exists() else str(base), cid]
        # F-15: Track main DB + SQLite WAL/SHM siblings so uncommitted/uncheckpointed WAL writes invalidate cache
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{base}{suffix}")
            try:
                st = p.stat()
                parts.append((int(st.st_mtime_ns), int(st.st_size)))
            except OSError:
                parts.append(None)
        return tuple(parts)
    return (True, id(workflow.master_repo), cid, None, None, None)


def _compute_today_summary(
    db: OperationsDB,
    *,
    work_date_iso: Optional[str] = None,
    workflow: Optional[StaffWorkflowController] = None,
) -> dict[str, Any]:
    """Fast, read-only today operational summary with DB-fingerprint RAM cache."""
    wd = (work_date_iso or "").strip() or datetime.now(KST).date().isoformat()
    master_fp = _master_repo_fingerprint(workflow)
    with db.read_connection() as conn:
        fp_row = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM orders) AS o_cnt,
                (SELECT COALESCE(MAX(updated_at_utc), '') FROM orders) AS o_max_ts,
                (SELECT COALESCE(MAX(run_id), 0) FROM close_runs) AS max_run,
                (SELECT COALESCE(MAX(run_delivery_id), 0) FROM run_deliveries) AS max_rd,
                (SELECT COALESCE(MAX(updated_at_utc), '') FROM run_deliveries) AS rd_max_ts,
                (SELECT COUNT(*) FROM run_deliveries WHERE current_status IN ('CONFIRMED', 'INVOICE_IMPORTED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH', 'REVISED_CANCELLED')) AS done_rd,
                (SELECT COUNT(*) FROM run_deliveries WHERE current_status IN ('INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH')) AS shipped_rd
            """
        ).fetchone()
        fingerprint = (
            wd,
            int(fp_row["o_cnt"]),
            str(fp_row["o_max_ts"]),
            int(fp_row["max_run"]),
            int(fp_row["max_rd"]),
            str(fp_row["rd_max_ts"]),
            int(fp_row["done_rd"]),
            int(fp_row["shipped_rd"]),
            master_fp,
        )

    cache_key = str(db.db_path.resolve())
    with _TODAY_SUMMARY_LOCK:
        cached = _TODAY_SUMMARY_CACHE.get(cache_key)
        if cached is not None and cached[0] == fingerprint:
            return copy.deepcopy(cached[1])

    with db.read_connection() as conn:
        closed_row = conn.execute(
            """
            SELECT COUNT(DISTINCT rd.run_delivery_id) AS d_cnt,
                   COUNT(DISTINCT cr.run_id) AS r_cnt,
                   SUM(CASE WHEN rd.current_status IN ('CONFIRMED', 'INVOICE_IMPORTED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN 1 ELSE 0 END) AS conf_cnt,
                   SUM(CASE WHEN rd.current_status IN ('FROZEN', 'CONFIRM_UNKNOWN', 'CONFIRM_FAILED', 'INVOICE_UNKNOWN', 'INVOICE_FAILED') THEN 1 ELSE 0 END) AS unconf_cnt,
                   SUM(CASE WHEN rd.current_status IN ('INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN 1 ELSE 0 END) AS shipped_cnt,
                   SUM(CASE WHEN rd.current_status NOT IN ('REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN 1 ELSE 0 END) AS unshipped_cnt
            FROM run_deliveries rd
            JOIN close_runs cr ON rd.run_id = cr.run_id
            JOIN sessions s ON cr.session_id = s.session_id
            JOIN business_days bd ON s.business_day_id = bd.business_day_id
            WHERE bd.work_date = ?
              AND rd.current_status != 'REVISED_CANCELLED'
            """,
            (wd,),
        ).fetchone()
        closed_boxes_row = conn.execute(
            """
            SELECT COUNT(*) AS b_cnt,
                   SUM(CASE WHEN rd.current_status IN ('INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN 1 ELSE 0 END) AS shipped_b_cnt,
                   SUM(CASE WHEN rd.current_status NOT IN ('REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN 1 ELSE 0 END) AS unshipped_b_cnt,
                   COALESCE(SUM(CASE WHEN rd.current_status IN ('INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN fb.pack_qty ELSE 0 END), 0) AS shipped_u_cnt,
                   COALESCE(SUM(CASE WHEN rd.current_status NOT IN ('REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH') THEN fb.pack_qty ELSE 0 END), 0) AS unshipped_u_cnt
            FROM frozen_boxes fb
            JOIN run_deliveries rd ON fb.run_delivery_id = rd.run_delivery_id
            JOIN close_runs cr ON rd.run_id = cr.run_id
            JOIN sessions s ON cr.session_id = s.session_id
            JOIN business_days bd ON s.business_day_id = bd.business_day_id
            WHERE bd.work_date = ?
              AND fb.is_active = 1
              AND rd.current_status != 'REVISED_CANCELLED'
            """,
            (wd,),
        ).fetchone()
        unshipped_ch_rows = conn.execute(
            """
            SELECT UPPER(c.channel_prefix) AS ch_prefix,
                   COUNT(DISTINCT rd.run_delivery_id) AS d_cnt
            FROM run_deliveries rd
            JOIN close_runs cr ON rd.run_id = cr.run_id
            JOIN sessions s ON cr.session_id = s.session_id
            JOIN business_days bd ON s.business_day_id = bd.business_day_id
            JOIN accounts a ON rd.account_id = a.account_id
            JOIN channels c ON a.channel_id = c.channel_id
            WHERE bd.work_date = ?
              AND rd.current_status NOT IN ('REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH')
            GROUP BY UPPER(c.channel_prefix)
            """,
            (wd,),
        ).fetchall()
        pending_inv_row = conn.execute(
            """
            SELECT COUNT(*) AS p_cnt
            FROM run_deliveries rd
            WHERE rd.current_status NOT IN (
                'REVISED_CANCELLED', 'INVOICE_REGISTERED', 'EXTERNAL_MANUAL_DISPATCH'
            )
            """
        ).fetchone()

    open_deliveries = 0
    open_boxes = 0
    open_units = 0
    held_deliveries = 0
    summary_incomplete = False
    summary_error: Optional[str] = None
    open_by_channel: dict[str, dict[str, int]] = {
        "CP": {"deliveries": 0, "boxes": 0},
        "NV": {"deliveries": 0, "boxes": 0},
    }

    if workflow is not None and workflow.master_repo is not None:
        try:
            target_accounts = workflow._load_target_accounts(None)
            for aid, acode, ch_prefix in target_accounts:
                orders = workflow._load_account_orders_for_work_date(aid, wd)
                frozen_keys = workflow.close_service.active_frozen_delivery_keys(aid)
                planned = plan_deliveries_for_orders(
                    account_code=acode,
                    channel_prefix=ch_prefix,
                    orders=orders,
                    master_repo=workflow.master_repo,
                    contract_id=workflow.contract_id,
                    already_frozen_delivery_keys=frozen_keys,
                )
                ch_key = ch_prefix.upper() if ch_prefix else "OTHER"
                ch_bucket = open_by_channel.setdefault(ch_key, {"deliveries": 0, "boxes": 0})
                for pd in planned:
                    if pd.status == "PLANNED" and pd.plan is not None:
                        b_cnt = sum(int(r.count) for r in pd.plan.runs if r.count > 0)
                        u_cnt = sum(int(r.count) * int(r.pack_qty) for r in pd.plan.runs if r.count > 0)
                        open_deliveries += 1
                        open_boxes += b_cnt
                        open_units += u_cnt
                        ch_bucket["deliveries"] += 1
                        ch_bucket["boxes"] += b_cnt
                    elif pd.status == "HELD":
                        held_deliveries += 1
        except Exception as exc:
            summary_incomplete = True
            summary_error = f"{type(exc).__name__}: {exc}"

    unshipped_run_deliveries = int(closed_row["unshipped_cnt"] or 0) if closed_row else 0
    unshipped_run_boxes = int(closed_boxes_row["unshipped_b_cnt"] or 0) if closed_boxes_row else 0
    unshipped_run_units = int(closed_boxes_row["unshipped_u_cnt"] or 0) if closed_boxes_row else 0
    shipped_deliveries = int(closed_row["shipped_cnt"] or 0) if closed_row else 0
    shipped_boxes = int(closed_boxes_row["shipped_b_cnt"] or 0) if closed_boxes_row else 0
    shipped_units = int(closed_boxes_row["shipped_u_cnt"] or 0) if closed_boxes_row else 0
    waiting_by_channel: dict[str, dict[str, int]] = {
        k: {"deliveries": v["deliveries"], "boxes": v["boxes"]}
        for k, v in open_by_channel.items()
    }
    for ur in unshipped_ch_rows:
        ch_k = str(ur["ch_prefix"] or "OTHER").upper()
        wb = waiting_by_channel.setdefault(ch_k, {"deliveries": 0, "boxes": 0})
        wb["deliveries"] += int(ur["d_cnt"] or 0)

    summary = {
        "work_date": wd,
        "open_deliveries": open_deliveries,
        "open_boxes": open_boxes,
        "open_units": open_units,
        "open_by_channel": open_by_channel,
        "waiting_deliveries": open_deliveries + unshipped_run_deliveries,
        "waiting_boxes": open_boxes + unshipped_run_boxes,
        "waiting_units": open_units + unshipped_run_units,
        "waiting_by_channel": waiting_by_channel,
        "shipped_deliveries": shipped_deliveries,
        "shipped_boxes": shipped_boxes,
        "shipped_units": shipped_units,
        "closed_deliveries": int(closed_row["d_cnt"]) if closed_row else 0,
        "confirmed_deliveries": int(closed_row["conf_cnt"] or 0) if closed_row else 0,
        "unconfirmed_deliveries": int(closed_row["unconf_cnt"] or 0) if closed_row else 0,
        "closed_boxes": int(closed_boxes_row["b_cnt"]) if closed_boxes_row else 0,
        "closed_runs_count": int(closed_row["r_cnt"]) if closed_row else 0,
        "pending_invoice_deliveries": int(pending_inv_row["p_cnt"]) if pending_inv_row else 0,
        "held_deliveries": held_deliveries,
        "summary_incomplete": summary_incomplete,
        "summary_error": summary_error,
    }
    if not summary_incomplete:
        with _TODAY_SUMMARY_LOCK:
            _TODAY_SUMMARY_CACHE[cache_key] = (fingerprint, copy.deepcopy(summary))
    return summary


def _norm_iso_date_str(val: Optional[str]) -> Optional[str]:
    s = (val or "").strip()
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        try:
            date.fromisoformat(s)
            return s
        except ValueError:
            return None
    return None


def _iso_utc_to_kst_date_str(ts_iso: Optional[str]) -> Optional[str]:
    s = (ts_iso or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        dt_kst = dt.astimezone(KST) if dt.tzinfo else dt.replace(tzinfo=KST)
        return dt_kst.date().isoformat()
    except Exception:
        return None


def build_overview_payload(
    db: OperationsDB,
    logger: WorkLogger,
    *,
    account_code: Optional[str] = None,
    work_date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    workflow: Optional[StaffWorkflowController] = None,
) -> dict[str, Any]:
    """Assemble JSON payload for the staff workstation."""
    report = build_operational_report(db, account_code=account_code)
    norm_wd = _norm_iso_date_str(work_date)
    norm_from = _norm_iso_date_str(date_from)
    norm_to = _norm_iso_date_str(date_to)
    if norm_from or norm_to:
        range_from = norm_from or norm_to
        range_to = norm_to or norm_from
        if range_from and range_to and range_from > range_to:
            range_from, range_to = range_to, range_from
    elif norm_wd:
        range_from = norm_wd
        range_to = norm_wd
    else:
        range_from = None
        range_to = None

    with db.read_connection() as conn:
        accounts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.account_code, a.display_name, a.is_active, c.channel_prefix
                FROM accounts a JOIN channels c ON a.channel_id = c.channel_id
                ORDER BY a.account_id
                """
            ).fetchall()
        ]
        if range_from and range_to:
            recent_runs = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT cr.run_id, cr.run_no, cr.work_kind, cr.status,
                           s.session_code, bd.work_date, s.status AS session_status,
                           a.account_code
                    FROM close_runs cr
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    JOIN accounts a ON s.account_id = a.account_id
                    WHERE bd.work_date BETWEEN ? AND ?
                    ORDER BY cr.run_id DESC LIMIT 100
                    """,
                    (range_from, range_to),
                ).fetchall()
            ]
            work_rows = conn.execute(
                """
                SELECT we.work_id, we.work_code, we.work_kind, we.status, we.error_summary,
                       we.created_at_utc, we.updated_at_utc, a.account_code, bd.work_date,
                       (SELECT ea.execution_code FROM execution_attempts ea
                        WHERE ea.work_id = we.work_id ORDER BY ea.execution_no DESC LIMIT 1) AS latest_execution_code,
                       (SELECT ea.error_summary FROM execution_attempts ea
                        WHERE ea.work_id = we.work_id ORDER BY ea.execution_no DESC LIMIT 1) AS latest_attempt_error
                FROM work_executions we
                JOIN accounts a ON we.account_id = a.account_id
                JOIN business_days bd ON we.business_day_id = bd.business_day_id
                WHERE bd.work_date BETWEEN ? AND ?
                ORDER BY we.work_id DESC LIMIT 100
                """,
                (range_from, range_to),
            ).fetchall()
        else:
            recent_runs = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT cr.run_id, cr.run_no, cr.work_kind, cr.status,
                           s.session_code, bd.work_date, s.status AS session_status,
                           a.account_code
                    FROM close_runs cr
                    JOIN sessions s ON cr.session_id = s.session_id
                    JOIN business_days bd ON s.business_day_id = bd.business_day_id
                    JOIN accounts a ON s.account_id = a.account_id
                    ORDER BY cr.run_id DESC LIMIT 20
                    """
                ).fetchall()
            ]
            work_rows = conn.execute(
                """
                SELECT we.work_id, we.work_code, we.work_kind, we.status, we.error_summary,
                       we.created_at_utc, we.updated_at_utc, a.account_code,
                       (SELECT ea.execution_code FROM execution_attempts ea
                        WHERE ea.work_id = we.work_id ORDER BY ea.execution_no DESC LIMIT 1) AS latest_execution_code,
                       (SELECT ea.error_summary FROM execution_attempts ea
                        WHERE ea.work_id = we.work_id ORDER BY ea.execution_no DESC LIMIT 1) AS latest_attempt_error
                FROM work_executions we
                JOIN accounts a ON we.account_id = a.account_id
                ORDER BY we.work_id DESC LIMIT 30
                """
            ).fetchall()

    _kind_ko_map = {"Q": "주문조회", "P": "부분마감", "F": "최종마감"}
    _status_ko_map = {
        "RUNNING": "진행중",
        "SUCCESS": "완료",
        "PARTIAL": "부분완료",
        "FAILED": "실패",
        "BLOCKED": "보류",
    }
    latest_q_success_id_by_acc: dict[str, int] = {}
    for wr in work_rows:
        if str(wr["work_kind"]) == "Q" and str(wr["status"]) == "SUCCESS":
            acc = str(wr["account_code"])
            wid = int(wr["work_id"])
            if wid > latest_q_success_id_by_acc.get(acc, -1):
                latest_q_success_id_by_acc[acc] = wid

    persisted_history: list[dict[str, Any]] = []
    for wr in reversed(work_rows):
        st = str(wr["status"])
        wk = str(wr["work_kind"])
        acc = str(wr["account_code"])
        wid = int(wr["work_id"])
        err = wr["error_summary"] or wr["latest_attempt_error"]
        q_already_recovered = (
            wk == "Q"
            and st in ("FAILED", "PARTIAL")
            and wid < latest_q_success_id_by_acc.get(acc, -1)
        )
        is_alert = st in ("FAILED", "PARTIAL", "BLOCKED") and not q_already_recovered
        msg = f"[{wr['account_code']}] {_kind_ko_map.get(wk, wk)} {wr['work_code']} — {_status_ko_map.get(st, st)}"
        if err:
            msg += f" ({err})"
        cause_ko, next_ko, auto_rec = explain_error_ko(err) if is_alert else ("", None, False)
        persisted_history.append(
            {
                "timestamp_utc": str(wr["updated_at_utc"] or wr["created_at_utc"]),
                "level": "ERROR" if st == "FAILED" else ("WARNING" if is_alert else "INFO"),
                "category": "IMPORTANT_NOTICE" if is_alert else "GENERAL",
                "phase": "HISTORY",
                "account_code": str(wr["account_code"]),
                "work_code": str(wr["work_code"]),
                "execution_code": wr["latest_execution_code"],
                "work_kind": wk,
                "status": st,
                "status_ko": _status_ko_map.get(st, st),
                "message_ko": f"{msg} — {cause_ko}" if (is_alert and cause_ko) else msg,
                "next_action_ko": next_ko,
                "details": {"error_summary": err, "auto_recoverable": auto_rec} if err else {},
            }
        )

    snap = logger.snapshot()
    if range_from and range_to:
        def _in_range(entry: Any) -> bool:
            kst_d = _iso_utc_to_kst_date_str(getattr(entry, "timestamp_utc", None))
            return True if kst_d is None else (range_from <= kst_d <= range_to)
        general_logs = [asdict(e) for e in snap if e.category == "GENERAL" and _in_range(e)]
        important_notices = [asdict(e) for e in snap if e.category == "IMPORTANT_NOTICE" and _in_range(e)]
    else:
        general_logs = [asdict(e) for e in snap if e.category == "GENERAL"]
        important_notices = [asdict(e) for e in snap if e.category == "IMPORTANT_NOTICE"]

    today_summary = _compute_today_summary(db, work_date_iso=work_date, workflow=workflow)

    order_store_ro = OrderDocumentStore(db)
    pending_by_acc: dict[str, dict[str, int]] = {}
    total_failed_ranges = 0
    total_pending_discoveries = 0
    with db.read_connection() as conn:
        acc_id_rows = conn.execute("SELECT account_id, account_code FROM accounts ORDER BY account_id").fetchall()
    for ar in acc_id_rows:
        aid = int(ar["account_id"])
        acode = str(ar["account_code"])
        cp_det = order_store_ro.get_checkpoint_details(aid)
        fr_cnt = sum(len(d.get("pending_failed_ranges") or []) for d in cp_det.values())
        pd_cnt = len(order_store_ro.list_pending_discoveries(aid))
        pending_by_acc[acode] = {
            "failed_ranges": fr_cnt,
            "pending_discoveries": pd_cnt,
            "total": fr_cnt + pd_cnt,
        }
        total_failed_ranges += fr_cnt
        total_pending_discoveries += pd_cnt
    pending_recovery = {
        "total_failed_ranges": total_failed_ranges,
        "total_pending_discoveries": total_pending_discoveries,
        "total_count": total_failed_ranges + total_pending_discoveries,
        "by_account": pending_by_acc,
    }

    live_write_accounts = (
        sorted(
            code
            for code, adp in workflow.adapters.items()
            if bool(getattr(adp, "allow_live_writes", False))
        )
        if workflow is not None
        else []
    )
    return {
        "report": asdict(report),
        "today_summary": today_summary,
        "pending_recovery": pending_recovery,
        "view_range": {"date_from": range_from, "date_to": range_to},
        "accounts": accounts,
        "recent_runs": recent_runs,
        "workflow_enabled": workflow is not None,
        "configured_adapters": sorted(workflow.adapters.keys()) if workflow is not None else [],
        "live_writes_enabled": bool(live_write_accounts),
        "live_write_accounts": live_write_accounts,
        "logs": {
            "general": general_logs[-100:],
            "important_notices": important_notices[-50:],
            "persisted_history": persisted_history,
        },
    }


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>Logistics Core — 직원 운영 대시보드 · 워크스테이션 (로컬 전용)</title>
<style>
  body { font-family: 'Malgun Gothic', -apple-system, sans-serif; margin: 0; background: #f4f6f9; color: #1f2937; }
  header { background: #111827; color: #fff; padding: 12px 24px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
  header h1 { margin: 0; font-size: 17px; }
  .badge { background: #10b981; color: #052e16; font-weight: 700; padding: 3px 10px; border-radius: 999px; font-size: 12px; }
  .badge-live { background: #dc2626; color: #fff; font-weight: 700; padding: 3px 10px; border-radius: 999px; font-size: 12px; }
  .badge-ro { background: #0ea5e9; color: #082f49; font-weight: 700; padding: 3px 10px; border-radius: 999px; font-size: 12px; }
  main { max-width: 1480px; width: 100%; box-sizing: border-box; margin: 16px auto; padding: 0 16px 32px; display: grid; gap: 14px; }
  main > * { min-width: 0; }
  .grid4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
  .card { background: #fff; border-radius: 10px; padding: 14px 16px; box-shadow: 0 1px 3px rgba(0,0,0,.08); min-width: 0; overflow: hidden; }
  .kpi-card { border-top: 3px solid #2563eb; }
  .kpi-card.kpi-ok { border-top-color: #059669; }
  .kpi-card.kpi-warn { border-top-color: #d97706; }
  .kpi-card.kpi-alert { border-top-color: #dc2626; background: #fef2f2; }
  .kpi-label { font-size: 12px; color: #4b5563; font-weight: 600; }
  .kpi-val { font-size: 24px; font-weight: 800; margin-top: 4px; color: #111827; }
  .kpi-sub { font-size: 12px; color: #6b7280; margin-top: 4px; }
  .drawer > summary { cursor: pointer; font-size: 14px; font-weight: 700; list-style: none; display: flex; align-items: center; gap: 8px; }
  .drawer > summary::-webkit-details-marker { display: none; }
  .drawer > summary::before { content: '▶'; font-size: 11px; color: #6b7280; flex: 0 0 auto; }
  .drawer[open] > summary::before { content: '▼'; }
  .drawer > summary > span:first-child { margin-right: auto; }
  .notice { border-left: 4px solid #ef4444; background: #fef2f2; }
  .notice-item { background: #fff; border: 1px solid #fecaca; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; font-family: 'Malgun Gothic', -apple-system, sans-serif; white-space: normal; }
  .notice-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-weight: 700; color: #991b1b; }
  .pill { font-size: 11px; padding: 2px 8px; border-radius: 999px; font-weight: 700; }
  .pill-act { background: #fee2e2; color: #991b1b; }
  .pill-auto { background: #fef3c7; color: #92400e; }
  .pill-muted { background: #e5e7eb; color: #374151; }
  .pill-pay { background: #dbeafe; color: #1d4ed8; }
  .pill-prep { background: #fef3c7; color: #b45309; }
  .pill-ship { background: #dcfce7; color: #15803d; }
  .pill-deliv { background: #cffafe; color: #0e7490; }
  .pill-done { background: #f1f5f9; color: #475569; }
  .pill-cancel { background: #fee2e2; color: #b91c1c; }
  #ordersTable th { white-space: nowrap; background: #f8fafc; position: sticky; top: 0; z-index: 1; }
  .notice-meta { font-size: 12px; color: #4b5563; margin-top: 4px; }
  .notice-action { margin-top: 6px; padding: 6px 8px; background: #fffbeb; border-left: 3px solid #d97706; font-size: 13px; color: #78350f; }
  .tech-det { margin-top: 6px; font-size: 12px; color: #6b7280; }
  .tech-det pre { margin: 4px 0 0; font-family: Consolas, monospace; font-size: 11px; background: #f9fafb; padding: 6px; border-radius: 4px; overflow-x: auto; }
  .status-banner { padding: 10px 12px; border-radius: 8px; font-size: 13px; margin-top: 6px; }
  .st-ok { background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }
  .st-warn { background: #fffbeb; border: 1px solid #fde68a; color: #92400e; }
  .st-err { background: #fef2f2; border: 1px solid #fecaca; color: #991b1b; }
  .log-box { max-height: 260px; overflow-y: auto; font-size: 13px; line-height: 1.6; font-family: Consolas, monospace; white-space: pre-wrap; }
  .toolbar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { border-bottom: 1px solid #e5e7eb; padding: 8px; text-align: left; }
  input, select, button { padding: 8px 12px; border-radius: 6px; border: 1px solid #d1d5db; font-size: 13px; }
  button { background: #2563eb; color: #fff; border: none; cursor: pointer; font-weight: 600; }
  button.sec { background: #4b5563; }
  button.warn { background: #d97706; }
  button.ok { background: #059669; }
  button:disabled, select:disabled, input:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
</head>
<body>
<header>
  <h1>Logistics Core Practical — 직원 운영 대시보드 · 워크스테이션</h1>
  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
    <button class="sec" id="manualRefreshBtn" onclick="manualRefresh()" title="KPI 카드 · 마감 Run 표 수동 새로고침 (브라우저 리로드 없음)" style="padding:5px 10px;font-size:12px;">↻ 새로고침</button>
    <span class="badge-ro" id="writeModeBadge" title="외부 쇼핑몰 쓰기(발주확인·송장등록) 허용 여부">모드 확인 중...</span>
    <span class="badge">LOCAL ONLY (127.0.0.1)</span>
  </div>
</header>
<main>
  <section class="grid4" id="kpis"></section>

  <section class="card">
    <h2 style="margin-top:0;font-size:15px;">오늘의 업무 실행 (조회 → 체크리스트 · 엑셀 → 마감 → 한진/송장)</h2>
    <div id="actionToolbar" style="display:flex;flex-direction:column;gap:8px;margin-bottom:8px;">
      <div class="toolbar" style="margin:0;">
        <select id="accountSelect" onchange="updateRecoverPendingBtn()"></select>
        <span style="font-size:12px;color:#475569;font-weight:600;">작업일</span>
        <input id="workDate" type="date" onchange="onWorkDateChange()" title="업무 실행(조회·마감·체크리스트) 기준 작업일">
        <span style="font-size:12px;color:#475569;font-weight:600;margin-left:4px;">조회기간</span>
        <input id="viewDateFrom" type="date" onchange="onViewRangeChange('from')" title="최근 마감 Run · 실시간 로그 · DB 작업 이력 조회 시작일">
        <span style="font-size:12px;color:#64748b;">~</span>
        <input id="viewDateTo" type="date" onchange="onViewRangeChange('to')" title="최근 마감 Run · 실시간 로그 · DB 작업 이력 조회 종료일">
        <button class="sec" onclick="resetViewRangeToday()" style="padding:5px 8px;font-size:12px;" title="조회기간을 오늘 하루로 되돌리기">오늘</button>
        <button onclick="runAction('/api/actions/day_start', {mode:'DAY_START', scope:'AUTO'})">① 당일 첫 조회</button>
        <button class="sec" onclick="runAction('/api/actions/day_start', {mode:'Q', scope:'AUTO'})">추가 조회(Q)</button>
        <button class="sec" id="recoverPendingBtn" onclick="runAction('/api/actions/recover_pending', {})" title="신규 주문 조회 없이 미완료 실패 구간 및 미반영 발견 건만 자동 복구 실행">자동 복구만 실행</button>
        <select id="checklistScope" title="체크리스트 범위">
          <option value="ALL">전체 계정 통합</option>
          <option value="SELECTED">선택 계정만</option>
        </select>
        <select id="checklistMode" title="체크리스트 유형">
          <option value="DAILY_CUMULATIVE">당일 누적</option>
          <option value="INCREMENTAL">회차별 증감</option>
          <option value="UNCLOSED_REMAINING">미마감 잔여</option>
          <option value="FROZEN_CLOSE">마감 확정(최신Run)</option>
        </select>
        <button class="sec" onclick="runChecklist()">② 체크리스트 보기</button>
        <button class="ok" onclick="downloadChecklistXlsx()">체크리스트 엑셀(.xlsx)</button>
      </div>
      <div class="toolbar" style="margin:0;">
        <button class="warn" onclick="runCloseAction('P')">③ 부분마감(P)</button>
        <button class="warn" onclick="runCloseAction('F')">최종마감(F)</button>
        <button class="ok" onclick="downloadCombinedHanjinXlsx()">④ 통합 한진 업로드 엑셀 다운</button>
        <button class="sec" onclick="pickCombinedHanjinFile()">송장 결과 엑셀 불러오기</button>
        <button class="ok" onclick="registerCombinedInvoices()">통합 송장등록</button>
        <button class="sec" onclick="runAction('/api/actions/backup', {})">⑤ 온라인 백업</button>
      </div>
    </div>
    <div id="actionStatus" style="font-size:13px;color:#1d4ed8;"></div>
  </section>

  <section class="card" id="checklistCard" style="display:none;">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
      <h2 style="margin:0;font-size:15px;">포장 체크리스트 미리보기</h2>
      <div style="display:flex;gap:6px;">
        <button class="ok" onclick="downloadChecklistXlsx()">체크리스트 엑셀(.xlsx)</button>
        <button class="sec" onclick="window.print()">인쇄</button>
      </div>
    </div>
    <pre class="log-box" id="checklistBox" style="margin-top:8px;"></pre>
  </section>

  <section class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
      <div style="display:flex;align-items:center;gap:8px;">
        <h2 style="margin:0;font-size:15px;">최근 마감 Run 및 한진 · 송장 처리</h2>
        <button class="sec" onclick="manualRefresh()" title="현황 · 마감 표 새로고침" style="padding:3px 8px;font-size:12px;">↻</button>
      </div>
      <div id="runsCombinedBar" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
        <span id="selectedRunsBadge" style="font-size:12px;color:#475569;">체크한 Run만 통합 적용 · 미선택 시 오늘 미등록 전체</span>
      </div>
    </div>
    <input type="file" id="hanjinFileInput" accept=".csv,.xlsx" style="display:none;">
    <table id="runsTable"><thead><tr><th style="width:28px;text-align:center;"><input type="checkbox" id="runsSelectAll" title="표시된 Run 전체 선택" onchange="toggleAllRuns(this.checked)"></th><th>Run ID</th><th>세션</th><th>유형</th><th>상태</th><th>한진 엑셀 / 체크리스트</th><th>송장등록</th><th>복구·재개</th></tr></thead><tbody></tbody></table>
  </section>

  <section class="card">
    <details class="drawer" id="ordersDrawer" open>
      <summary>
        <span>주문 내역 · 상세 보기 (쇼핑몰별 주문 확인 · 로컬 DB)</span>
        <div style="display:flex;gap:8px;align-items:center;">
          <span id="ordersCountBadge" style="font-size:12px;color:#475569;font-weight:400;"></span>
          <button class="sec" style="padding:3px 8px;font-size:12px;" title="주문 내역 새로고침" onclick="event.stopPropagation(); loadOrders(ordersOffset)">↻</button>
        </div>
      </summary>
      <div style="margin-top:10px;">
        <div id="orderAccountTabs" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:8px;"></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px;">
          <select id="orderFilterAccount" onchange="syncOrderTabs(); loadOrders(0)"><option value="">전체 쇼핑몰</option></select>
          <select id="orderFilterStatus" onchange="loadOrders(0)"><option value="">전체 상태</option></select>
          <input id="orderSearchQ" style="flex:1;min-width:220px;" placeholder="주문번호 · 수취인/구매자 · 휴대폰/연락처 · 운송장번호 · 주소 · 배송메모 · 상품명 · SKU 검색" onkeydown="if(event.key==='Enter')loadOrders(0)">
          <button class="sec" onclick="loadOrders(0)">검색</button>
        </div>
        <div style="max-height:420px;overflow:auto;border:1px solid #e2e8f0;border-radius:8px;">
          <table id="ordersTable">
            <thead><tr><th>쇼핑몰 (상호)</th><th>주문일시</th><th>주문번호</th><th>상태</th><th>수취인 / 구매자</th><th>연락처 (휴대폰)</th><th>상품명 / 옵션</th><th>수량</th><th>운송장번호</th><th>배송지 주소 / 메모</th></tr></thead>
            <tbody><tr><td colspan="10" style="color:#64748b;">불러오는 중...</td></tr></tbody>
          </table>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;">
          <span id="ordersPageInfo" style="font-size:12px;color:#475569;"></span>
          <div style="display:flex;gap:6px;">
            <button class="sec" id="ordersPrevBtn" style="padding:4px 10px;font-size:12px;" onclick="loadOrders(Math.max(0, ordersOffset - ordersLimit))">이전</button>
            <button class="sec" id="ordersNextBtn" style="padding:4px 10px;font-size:12px;" onclick="loadOrders(ordersOffset + ordersLimit)">다음</button>
          </div>
        </div>
        <div id="orderDetailPanel" style="display:none;margin-top:12px;padding:12px;border:1px solid #cbd5e1;border-radius:10px;background:#f8fafc;"></div>
      </div>
    </details>
  </section>

  <section class="card notice" id="noticesCard">
    <details class="drawer" id="noticesDrawer" open>
      <summary>
        <span style="color:#b91c1c;">중요 통지 (실패 · 보류 · 미확정) <span id="noticesBadge" class="pill pill-muted">0건</span></span>
        <button class="sec" style="padding:4px 10px;font-size:12px;" onclick="event.stopPropagation(); clearNotices()">통지 비우기</button>
      </summary>
      <div class="log-box" id="notices" style="margin-top:8px;">불러오는 중...</div>
    </details>
  </section>

  <section class="card">
    <details class="drawer" id="logsDrawer" open>
      <summary>
        <span>실시간 한국어 진행 로그</span>
        <button class="sec" style="padding:4px 10px;font-size:12px;" onclick="event.stopPropagation(); copyBox('logs', this)">로그 복사</button>
      </summary>
      <div class="log-box" id="logs" style="margin-top:8px;">불러오는 중...</div>
    </details>
  </section>

  <section class="card">
    <details class="drawer" id="historyDrawer" open>
      <summary><span>최근 DB 작업 이력 (프로그램 재실행 전후 유지)</span></summary>
      <div class="log-box" id="historyLogs" style="margin-top:8px;">불러오는 중...</div>
    </details>
  </section>

  <section class="card">
    <details class="drawer" id="singleOrderDrawer" open>
      <summary><span>단일 주문 API 상세조회 · 최신 갱신 (쇼핑몰 실시간 조회)</span></summary>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px;">
        <select id="singleDetailAccount" style="min-width:200px;"></select>
        <input id="singleDetailId" style="flex:1;min-width:260px;" placeholder="주문번호(orderId) · 배송번호(shipmentBoxId) · 상품주문번호(productOrderId) 입력" onkeydown="if(event.key==='Enter')runSingleOrderDetail()">
        <button id="singleDetailBtn" onclick="runSingleOrderDetail()">API 상세조회 · 갱신</button>
      </div>
      <div id="singleDetailStatus" style="margin-top:8px;font-size:13px;"></div>
    </details>
  </section>

  <section class="card">
    <details class="drawer" id="extractDrawer">
      <summary><span>범용 주문 데이터 추출 (추가 API 호출 0회)</span></summary>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
        <input id="fields" style="flex:1;min-width:260px;" value="receiverName,receiverSafeNumber,status" placeholder="추출할 필드 (쉼표 구분, 점 경로 지원)">
        <button onclick="downloadCsv()">CSV 다운로드</button>
      </div>
    </details>
  </section>
</main>
<script>
function escHtml(s) {
  return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}
function todayKstIso() {
  try {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul' }).format(new Date());
  } catch (_) {
    return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
  }
}
const _initTodayKst = todayKstIso();
document.getElementById('workDate').value = _initTodayKst;
document.getElementById('viewDateFrom').value = _initTodayKst;
document.getElementById('viewDateTo').value = _initTodayKst;
let _prevWorkDateVal = _initTodayKst;
function onWorkDateChange() {
  const wdEl = document.getElementById('workDate');
  const fromEl = document.getElementById('viewDateFrom');
  const toEl = document.getElementById('viewDateTo');
  const nextWd = wdEl ? wdEl.value : '';
  if (nextWd && fromEl && toEl && fromEl.value === _prevWorkDateVal && toEl.value === _prevWorkDateVal) {
    fromEl.value = nextWd;
    toEl.value = nextWd;
  }
  _prevWorkDateVal = nextWd;
  refresh();
}
function onViewRangeChange(which) {
  const fromEl = document.getElementById('viewDateFrom');
  const toEl = document.getElementById('viewDateTo');
  if (fromEl && toEl && fromEl.value && toEl.value && fromEl.value > toEl.value) {
    if (which === 'from') toEl.value = fromEl.value;
    else fromEl.value = toEl.value;
  }
  refresh();
}
function resetViewRangeToday() {
  const t = todayKstIso();
  const fromEl = document.getElementById('viewDateFrom');
  const toEl = document.getElementById('viewDateTo');
  if (fromEl) fromEl.value = t;
  if (toEl) toEl.value = t;
  refresh();
}
function downloadChecklistXlsx() {
  const scopeSel = document.getElementById('checklistScope').value;
  const accountCode = scopeSel === 'ALL' ? 'ALL' : document.getElementById('accountSelect').value;
  const workDate = document.getElementById('workDate').value;
  const qs = new URLSearchParams({account_code: accountCode, work_date: workDate});
  window.location.href = '/api/actions/checklist_xlsx?' + qs.toString();
}
async function manualRefresh() {
  const btn = document.getElementById('manualRefreshBtn');
  if (btn) { btn.disabled = true; btn.textContent = '↻ 갱신 중...'; }
  try { await refresh('full'); } finally {
    if (btn) { btn.disabled = false; btn.textContent = '↻ 새로고침'; }
  }
}
async function refresh(mode) {
  const isFull = mode !== 'logs';
  let res, data;
  const wdVal = document.getElementById('workDate')?.value || '';
  const vfVal = document.getElementById('viewDateFrom')?.value || wdVal;
  const vtVal = document.getElementById('viewDateTo')?.value || wdVal;
  const ovQs = new URLSearchParams();
  if (wdVal) ovQs.set('work_date', wdVal);
  if (vfVal) ovQs.set('date_from', vfVal);
  if (vtVal) ovQs.set('date_to', vtVal);
  try {
    res = await fetch('/api/overview' + (ovQs.toString() ? ('?' + ovQs.toString()) : ''));
    if (!res.ok) return;
    data = await res.json();
  } catch (_) {
    return;
  }
  const r = data.report || {};
  if (data.pending_recovery) {
    lastPendingRecovery = data.pending_recovery;
  }
  const ts = data.today_summary || {};
  const ch = ts.open_by_channel || {};
  const wch = ts.waiting_by_channel || ch;
  const cpWait = (wch.CP && wch.CP.deliveries) || 0;
  const nvWait = (wch.NV && wch.NV.deliveries) || 0;
  const stWait = (wch.ST && wch.ST.deliveries) || 0;
  const cfWait = (wch.CF && wch.CF.deliveries) || 0;
  const hasStAccount = (data.accounts || []).some(a => String(a.account_code || '').toUpperCase().startsWith('ST'));
  const hasCfAccount = (data.accounts || []).some(a => String(a.account_code || '').toUpperCase().startsWith('CF'));
  const waitDel = ts.waiting_deliveries != null ? ts.waiting_deliveries : (ts.open_deliveries || 0);
  const waitBox = ts.waiting_boxes != null ? ts.waiting_boxes : (ts.open_boxes || 0);
  const waitUnits = ts.waiting_units != null ? ts.waiting_units : (ts.open_units || 0);
  const openDel = ts.open_deliveries || 0;
  const shippedDel = ts.shipped_deliveries || 0;
  const shippedBox = ts.shipped_boxes || 0;
  const heldCnt = ts.held_deliveries || 0;
  const unconfCnt = ts.unconfirmed_deliveries || 0;
  const confCnt = ts.confirmed_deliveries != null ? ts.confirmed_deliveries : (ts.closed_deliveries || 0);
  const issueCnt = heldCnt + unconfCnt;
  const pendInv = ts.pending_invoice_deliveries || 0;
  if (isFull) {
  const sel = document.getElementById('accountSelect');
  const prev = sel.value;
  if (data.accounts.length) {
    knownAccounts = data.accounts.slice();
    const allOpt = data.accounts.length > 1 ? '<option value="ALL">전체 쇼핑몰 (통합)</option>' : '';
    const nextSelHtml = allOpt + data.accounts.map(a => `<option value="${a.account_code}">${a.display_name} [${a.account_code}]</option>`).join('');
    if (sel.dataset.lastOpts !== nextSelHtml) {
      sel.innerHTML = nextSelHtml;
      sel.dataset.lastOpts = nextSelHtml;
      if (prev) sel.value = prev;
    }
    const ofAcc = document.getElementById('orderFilterAccount');
    if (ofAcc) {
      const prevAcc = ofAcc.value;
      const opts = '<option value="">전체 쇼핑몰</option>' + data.accounts.map(a => `<option value="${a.account_code}">${a.display_name} [${a.account_code}]</option>`).join('');
      if (ofAcc.dataset.lastOpts !== opts) {
        ofAcc.innerHTML = opts;
        ofAcc.dataset.lastOpts = opts;
        if (prevAcc) ofAcc.value = prevAcc;
      }
    }
    const sdAcc = document.getElementById('singleDetailAccount');
    if (sdAcc) {
      const prevSd = sdAcc.value;
      const sdOpts = data.accounts.map(a => `<option value="${a.account_code}">${a.display_name} [${a.account_code}]</option>`).join('');
      if (sdAcc.dataset.lastOpts !== sdOpts) {
        sdAcc.innerHTML = sdOpts;
        sdAcc.dataset.lastOpts = sdOpts;
        if (prevSd) sdAcc.value = prevSd;
      }
    }
    renderOrderAccountTabs();
  }
  updateRecoverPendingBtn();
  const modeBadge = document.getElementById('writeModeBadge');
  if (modeBadge) {
    if (data.live_writes_enabled) {
      const liveAccs = (data.live_write_accounts || []).join(', ');
      modeBadge.className = 'badge-live';
      modeBadge.textContent = '실운영 모드 (외부 쓰기 허용)';
      modeBadge.title = liveAccs ? `실제 쇼핑몰 발주확인·송장등록 허용 계정: ${liveAccs}` : '실제 쇼핑몰 발주확인·송장등록 허용';
    } else {
      modeBadge.className = 'badge-ro';
      modeBadge.textContent = '읽기 전용 모드 (외부 쓰기 차단)';
      modeBadge.title = '조회·체크리스트·한진 엑셀 출력 가능 / 실제 쇼핑몰 쓰기 차단';
    }
  }
  const summaryInc = Boolean(ts.summary_incomplete);
  document.getElementById('kpis').innerHTML = [
    {
      cls: summaryInc ? 'kpi-card kpi-alert' : 'kpi-card',
      label: '오늘 출고 대기',
      val: summaryInc ? '계산 오류 (확인 필요)' : `${waitDel}건 / ${waitBox}박스`,
      sub: summaryInc
        ? `상품마스터/DB 계산 중 오류 발생 (${escHtml(ts.summary_error || '상세 미상')}) — 상품마스터 연결을 확인하세요.`
        : `쿠팡 ${cpWait}건 · 네이버 ${nvWait}건${(hasStAccount || stWait > 0) ? ` · 11번가 ${stWait}건` : ''}${(hasCfAccount || cfWait > 0) ? ` · 카페24 ${cfWait}건` : ''} (마감 전 ${openDel}건)<div style="margin-top:3px;font-weight:700;color:#1e3a8a;">총 포장 수량: ${Number(waitUnits || 0).toLocaleString()}개</div>`
    },
    {
      cls: shippedDel > 0 ? 'kpi-card kpi-ok' : 'kpi-card',
      label: '오늘 마감 완료 (송장등록)',
      val: `${shippedDel}건 / ${shippedBox}박스`,
      sub: unconfCnt > 0
        ? `발주확정 ${confCnt}건 · 미확정 ${unconfCnt}건 (재확인 필요)`
        : `발주확정 ${confCnt}건 · 마감 Run ${ts.closed_runs_count || 0}건`
    },
    {
      cls: pendInv > 0 ? 'kpi-card kpi-warn' : 'kpi-card',
      label: '송장 등록 대기',
      val: `${pendInv}건`,
      sub: pendInv > 0
        ? (unconfCnt > 0 ? '발주 미확정 재확인 후 한진 송장등록' : '한진 결과 파일 가져오기 후 송장등록')
        : '송장 등록 대기 없음'
    },
    {
      cls: issueCnt > 0 ? 'kpi-card kpi-alert' : 'kpi-card',
      label: '확인 필요 (보류 · 미확정)',
      val: `${issueCnt}건`,
      sub: issueCnt > 0
        ? `보류 ${heldCnt}건 · 발주/송장 미확정 ${unconfCnt}건`
        : '보류 · 미확정 건 없음'
    }
  ].map(c => `<div class="card ${c.cls}"><div class="kpi-label">${c.label}</div><div class="kpi-val">${c.val}</div><div class="kpi-sub">${c.sub}</div></div>`).join('');
  }
  function fmtKst(iso) {
    if (!iso) return '--:--:--';
    try {
      return new Intl.DateTimeFormat('ko-KR', {
        timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
      }).format(new Date(iso));
    } catch (_) {
      return String(iso).slice(11, 19);
    }
  }
  function escHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  const STATUS_KO = {
    SUCCESS: '완료', COMPLETED: '완료', OPEN: '진행 중', HOLD: '보류', PARTIAL: '부분 완료', FAILED: '실패', REJECTED: '반려', HELD: '보류',
    BLOCKED: '보류', UNKNOWN: '미확인', NOOP: '처리 대상 없음', IMPORTED: '가져오기 완료', VALID_BACKUP: '정상 완료'
  };
  function statusKo(st) { return STATUS_KO[String(st || '').toUpperCase()] || String(st || ''); }
  function renderNoticeCard(e) {
    const det = e.details || {};
    const autoRec = Boolean(det.auto_recoverable);
    const badge = autoRec
      ? '<span class="pill pill-auto">자동 복구 대상</span>'
      : '<span class="pill pill-act">직원 조치 필요</span>';
    const metaParts = [];
    if (e.account_code) metaParts.push('계정: ' + escHtml(e.account_code));
    if (e.work_code) metaParts.push('업무: ' + escHtml(e.work_code));
    metaParts.push('시각: ' + escHtml(fmtKst(e.timestamp_utc)));
    const nextHtml = e.next_action_ko
      ? `<div class="notice-action"><strong>권장 조치:</strong> ${escHtml(e.next_action_ko)}</div>`
      : '';
    const techObj = Object.assign({level: e.level, phase: e.phase}, e.execution_code ? {execution_code: e.execution_code} : {}, det);
    const techHtml = `<details class="tech-det"><summary>기술 정보 보기</summary><pre>${escHtml(JSON.stringify(techObj, null, 2))}</pre></details>`;
    return `<div class="notice-item"><div class="notice-head"><span>${escHtml(e.message_ko)}</span>${badge}</div><div class="notice-meta">${metaParts.join(' · ')}</div>${nextHtml}${techHtml}</div>`;
  }
  const hist = data.logs.persisted_history || [];
  const noticesEl = document.getElementById('notices');
  const noticesDrawer = document.getElementById('noticesDrawer');
  const noticesBadge = document.getElementById('noticesBadge');
  let nextNoticesHtml;
  const liveNotices = data.logs.important_notices || [];
  let clearedTs = '';
  try { clearedTs = localStorage.getItem('lcp_notices_cleared_ts') || ''; } catch (_) {}
  const allHistAlerts = hist.filter(e => e.category === 'IMPORTANT_NOTICE');
  latestHistAlertTs = allHistAlerts.length ? String(allHistAlerts[allHistAlerts.length - 1].timestamp_utc || '') : '';
  const histAlerts = clearedTs ? allHistAlerts.filter(e => String(e.timestamp_utc || '') > clearedTs) : allHistAlerts;
  if (liveNotices.length) {
    noticesClearedByUser = false;
    nextNoticesHtml = liveNotices.map(renderNoticeCard).join('');
    if (noticesDrawer && !noticesDrawer.open) noticesDrawer.open = true;
    if (noticesBadge) { noticesBadge.textContent = `${liveNotices.length}건`; noticesBadge.className = 'pill pill-act'; }
  } else if (noticesClearedByUser || !histAlerts.length) {
    nextNoticesHtml = '현재 중요 통지가 없습니다.';
    if (noticesBadge) { noticesBadge.textContent = '0건'; noticesBadge.className = 'pill pill-muted'; }
  } else {
    nextNoticesHtml = '<div style="font-size:12px;color:#6b7280;margin-bottom:6px;">— 프로그램 재실행 이전 중요 작업 이력 —</div>' + histAlerts.map(renderNoticeCard).join('');
    if (noticesBadge) {
      noticesBadge.textContent = `이전 이력 ${histAlerts.length}건`;
      noticesBadge.className = 'pill pill-muted';
    }
  }
  if (noticesEl.dataset.lastVal !== nextNoticesHtml) {
    const atBottom = (noticesEl.scrollHeight - noticesEl.scrollTop - noticesEl.clientHeight) < 40;
    noticesEl.innerHTML = nextNoticesHtml;
    noticesEl.dataset.lastVal = nextNoticesHtml;
    if (atBottom) noticesEl.scrollTop = noticesEl.scrollHeight;
  }

  const logsEl = document.getElementById('logs');
  const nextLogsText = data.logs.general.length
    ? data.logs.general.map(e => `[${fmtKst(e.timestamp_utc)}] [${e.phase}] ${e.message_ko}`).join('\\n')
    : '선택한 기간의 진행 로그가 없습니다.';
  if (logsEl.dataset.lastVal !== nextLogsText) {
    const atBottom = (logsEl.scrollHeight - logsEl.scrollTop - logsEl.clientHeight) < 40;
    logsEl.textContent = nextLogsText;
    logsEl.dataset.lastVal = nextLogsText;
    if (atBottom) logsEl.scrollTop = logsEl.scrollHeight;
  }

  const histEl = document.getElementById('historyLogs');
  const nextHistText = hist.length
    ? hist.map(e => `[${fmtKst(e.timestamp_utc)}] [${e.status_ko || statusKo(e.status)}] ${e.message_ko}`).join('\\n')
    : '선택한 기간의 DB 작업 이력이 없습니다.';
  if (histEl.dataset.lastVal !== nextHistText) {
    const atBottom = (histEl.scrollHeight - histEl.scrollTop - histEl.clientHeight) < 40;
    histEl.textContent = nextHistText;
    histEl.dataset.lastVal = nextHistText;
    if (atBottom) histEl.scrollTop = histEl.scrollHeight;
  }

  if (!isFull) {
    updateRecoverPendingBtn();
  }
  if (isFull) {
  const tb = document.querySelector('#runsTable tbody');
  if (!data.recent_runs || !data.recent_runs.length) {
    tb.innerHTML = '<tr><td colspan="8" style="color:#64748b;">선택한 기간에 마감된 Run이 없습니다. 조회(Q) → 체크리스트 확인 후 부분마감(P) 또는 최종마감(F)을 실행하세요.</td></tr>';
  } else {
    const visibleIds = new Set(data.recent_runs.map(r => Number(r.run_id)));
    for (const id of Array.from(selectedRunIds)) {
      if (!visibleIds.has(id)) selectedRunIds.delete(id);
    }
    tb.innerHTML = data.recent_runs.map(run => {
      const checked = selectedRunIds.has(Number(run.run_id)) ? ' checked' : '';
      return `<tr><td style="text-align:center;"><input type="checkbox" class="run-select-cb" value="${run.run_id}"${checked} onchange="toggleRunSelect(${run.run_id}, this.checked)"></td><td>${run.run_id}</td><td>${escHtml(run.session_code)}</td><td>${escHtml(run.work_kind)}</td><td>${escHtml(statusKo(run.status))}</td>` +
      `<td><div style="display:flex;gap:4px;flex-wrap:wrap;"><button class="ok" onclick="window.location.href='/api/actions/hanjin_xlsx?run_id=${run.run_id}'">한진 업로드 엑셀</button><button class="sec" onclick="window.location.href='/api/actions/hanjin_csv?run_id=${run.run_id}'">CSV</button><button class="sec" onclick="runChecklist('FROZEN_CLOSE', ${run.run_id}, '${escHtml(run.account_code)}', '${escHtml(run.work_date)}')">확정 체크리스트</button></div></td>` +
      `<td><div style="display:flex;gap:4px;flex-wrap:wrap;">` +
        `<button class="sec" onclick="pickHanjinFile(${run.run_id}, '${escHtml(run.account_code)}', '${escHtml(run.work_date)}')">결과 엑셀 불러오기</button>` +
        `<button class="ok" onclick="runSingleInvoiceRegister(${run.run_id}, '${escHtml(run.account_code)}', '${escHtml(run.work_date)}')">송장등록</button>` +
      `</div></td>` +
      `<td><div style="display:flex;gap:4px;flex-wrap:wrap;">` +
        `<button class="warn" onclick="runReconcileAction('close', ${run.run_id}, '${escHtml(run.account_code)}', '${escHtml(run.work_date)}')">마감 재확인·재개</button>` +
        `<button class="sec" onclick="runReconcileAction('invoices', ${run.run_id}, '${escHtml(run.account_code)}', '${escHtml(run.work_date)}')">송장 재확인·재개</button>` +
      `</div></td></tr>`;
    }).join('');
  }
  syncSelectedRunsUi();
  }
  syncActionBusyUi(data.active_action || null);
}
let knownAccounts = [];
let lastPendingRecovery = null;
let activeActions = 0;
function updateRecoverPendingBtn() {
  const btn = document.getElementById('recoverPendingBtn');
  if (!btn) return;
  const pr = lastPendingRecovery;
  if (!pr) {
    btn.textContent = '자동 복구만 실행';
    btn.className = 'sec';
    return;
  }
  const selAcc = document.getElementById('accountSelect')?.value || 'ALL';
  let fr = 0, pd = 0;
  if (selAcc === 'ALL' || !selAcc) {
    fr = Number(pr.total_failed_ranges || 0);
    pd = Number(pr.total_pending_discoveries || 0);
  } else {
    const info = (pr.by_account && pr.by_account[selAcc]) || {};
    fr = Number(info.failed_ranges || 0);
    pd = Number(info.pending_discoveries || 0);
  }
  const tot = fr + pd;
  if (tot > 0) {
    btn.textContent = `자동 복구만 실행 (${tot})`;
    btn.className = 'warn';
    btn.title = `미완료 실패 구간 ${fr}건 · 미반영 발견 ${pd}건만 자동 복구 (신규 주문 조회 없음)`;
  } else {
    btn.textContent = '자동 복구만 실행';
    btn.className = 'sec';
    btn.title = '신규 주문 조회 없이 미완료 실패 구간 및 미반영 발견 건만 자동 복구 실행';
  }
}
let serverActiveAction = null;
let noticesClearedByUser = false;
let latestHistAlertTs = '';
function runCloseAction(kind) {
  if (activeActions > 0 || serverActiveAction) return;
  const accEl = document.getElementById('accountSelect');
  const accText = accEl && accEl.selectedIndex >= 0 ? accEl.options[accEl.selectedIndex].text : (accEl ? accEl.value : '');
  const wd = document.getElementById('workDate')?.value || '';
  const kindKo = kind === 'F' ? '최종마감(F)' : '부분마감(P)';
  if (!window.confirm(`[${accText} / ${wd}] ${kindKo}을 실행할까요?\n미마감 주문에 대해 실제 쇼핑몰 발주확인이 진행됩니다.`)) {
    return;
  }
  runAction('/api/actions/close', {kind});
}
function runReconcileAction(kind, runId, accCode, workDate) {
  if (activeActions > 0 || serverActiveAction) return;
  const label = kind === 'close' ? '마감 재확인·재개' : '송장 재확인·재개';
  const extraWarn = kind === 'close'
    ? '원격 상태를 먼저 GET 조회로 확인한 뒤, 미적용이 확인된 실패 건에 한해 실제 쇼핑몰 발주확인을 재개할 수 있습니다.'
    : '원격 상태를 먼저 GET 조회로 확인한 뒤, 미등록이 확인된 실패 건에 한해 실제 쇼핑몰 송장등록을 재개할 수 있습니다.';
  if (!window.confirm(`[${accCode} / Run #${runId}] ${label}를 실행할까요?\n${extraWarn}`)) {
    return;
  }
  const url = kind === 'close' ? '/api/actions/reconcile_close' : '/api/actions/reconcile_invoices';
  runAction(url, {run_id: runId, account_code: accCode, work_date: workDate});
}
function syncActionBusyUi(srvAct) {
  if (srvAct !== undefined) serverActiveAction = srvAct;
  const isBusy = activeActions > 0 || Boolean(serverActiveAction);
  document.querySelectorAll('#actionToolbar button, #actionToolbar select, #actionToolbar input, #runsTable button, #runsCombinedBar button').forEach(el => {
    el.disabled = isBusy;
  });
}
let pollTimer = null;
function schedulePoll() {
  if (pollTimer) clearTimeout(pollTimer);
  pollTimer = setTimeout(async () => {
    await refresh('logs');
    schedulePoll();
  }, activeActions > 0 ? 1000 : 3000);
}
async function runAction(url, extra) {
  if (activeActions > 0 || serverActiveAction) {
    return;
  }
  const selAcc = document.getElementById('accountSelect').value;
  const wdVal = document.getElementById('workDate').value;
  const multiAccUrls = ['/api/actions/day_start', '/api/actions/query', '/api/actions/close', '/api/actions/recover_pending'];
  if (selAcc === 'ALL' && multiAccUrls.includes(url) && !(extra && extra.account_code)) {
    const targets = knownAccounts.map(a => a.account_code);
    if (!targets.length) return;
    activeActions++;
    syncActionBusyUi();
    schedulePoll();
    const esc = s => String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    const lines = [];
    let anyErr = false, anyWarn = false;
    let currentIdx = -1;
    let interrupted = false;
    try {
      for (let i = 0; i < targets.length; i++) {
        currentIdx = i;
        const ac = targets[i];
        document.getElementById('actionStatus').innerHTML = `<div class="status-banner st-warn"><strong>전체 쇼핑몰 순차 실행 중 (${i + 1}/${targets.length}: ${esc(ac)})...</strong> 실시간 진행 로그를 확인하세요.</div>`;
        const body = Object.assign({account_code: ac, work_date: wdVal}, extra);
        const res = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json', 'X-LCP-Local':'1'}, body: JSON.stringify(body)});
        const data = await res.json();
        const st = String(data.status || (res.ok ? 'SUCCESS' : 'FAILED')).toUpperCase();
        const stLabel = ({SUCCESS:'완료', PARTIAL:'부분 완료', FAILED:'실패', REJECTED:'반려', HELD:'보류', BLOCKED:'보류', UNKNOWN:'미확인', BUSY:'실행 중 차단', NOOP:'처리 대상 없음'})[st] || st;
        if (!res.ok || st === 'FAILED' || st === 'REJECTED' || st === 'ERROR' || Boolean(data.error)) anyErr = true;
        else if (st === 'PARTIAL' || st === 'HELD' || st === 'BLOCKED' || st === 'UNKNOWN') anyWarn = true;
        const parts = [`[${ac}] ${stLabel}`];
        if (data.work_code) parts.push(data.work_code);
        if (data.orders_inserted != null) parts.push(`신규 ${data.orders_inserted} · 갱신 ${data.orders_updated} · 변동없음 ${data.orders_unchanged}`);
        if (data.confirmed_count != null) parts.push(`발주확인 ${data.confirmed_count} · 실패 ${data.failed_confirm_count || 0}`);
        if (data.scope === 'RECOVERY_ONLY' && data.remaining_failed_ranges != null) parts.push(`잔여 실패구간 ${data.remaining_failed_ranges} · 미반영 ${data.remaining_pending_discoveries || 0}`);
        if (data.summary_ko) parts.push(data.summary_ko);
        if (data.error_ko) parts.push(data.error_ko);
        lines.push(parts.join(' — '));
      }
      const cls = anyErr ? 'st-err' : (anyWarn ? 'st-warn' : 'st-ok');
      document.getElementById('actionStatus').innerHTML = `<div class="status-banner ${cls}"><strong>전체 쇼핑몰 실행 결과</strong><div style="margin-top:4px;">${lines.map(l => esc(l)).join('<br>')}</div></div>`;
    } catch (e) {
      interrupted = true;
      const failedAcc = (currentIdx >= 0 && currentIdx < targets.length) ? targets[currentIdx] : '';
      if (failedAcc) {
        lines.push(`[${failedAcc}] 결과 미확인 — 통신 단절로 처리 결과를 확인하지 못했습니다.`);
        for (let j = currentIdx + 1; j < targets.length; j++) {
          lines.push(`[${targets[j]}] 미실행`);
        }
      }
      const isClose = url === '/api/actions/close';
      const title = isClose ? '전체 쇼핑몰 마감 중단' : '전체 쇼핑몰 실행 중단';
      const targetTxt = failedAcc ? `${esc(failedAcc)}의 ${isClose ? '마감' : '처리'} 상태를 재확인한 후` : '중단된 계정의 상태를 재확인한 후';
      const advice = `<div style="margin-top:6px;"><strong>권장 조치:</strong> 외부 처리 결과가 불명확하므로 임의로 재전송하지 말고, ${targetTxt} 위 최근 마감 Run의 <strong>재확인·재개</strong> 버튼으로 상태를 확인한 뒤 남은 업무를 진행하세요.</div>`;
      document.getElementById('actionStatus').innerHTML =
        `<div class="status-banner st-err"><div><strong>${title}</strong></div>` +
        `<div style="margin-top:4px;">${lines.map(l => esc(l)).join('<br>')}</div>` +
        advice +
        `<details class="tech-det"><summary>기술 오류 보기</summary><pre>${esc(String(e))}</pre></details></div>`;
    } finally {
      activeActions = Math.max(0, activeActions - 1);
      syncActionBusyUi();
      schedulePoll();
    }
    if (!interrupted) {
      await refresh('full');
      await loadOrders(ordersOffset);
    } else {
      try { await refresh('full'); } catch (_) {}
      try { await loadOrders(ordersOffset); } catch (_) {}
    }
    return;
  }
  const body = Object.assign({
    account_code: selAcc,
    work_date: wdVal
  }, extra);
  activeActions++;
  syncActionBusyUi();
  schedulePoll();
  document.getElementById('actionStatus').innerHTML = '<div class="status-banner st-warn"><strong>작업 실행 중...</strong> 완료될 때까지 다른 실행 버튼이 잠시 잠깁니다. 실시간 진행 로그를 확인하세요.</div>';
  const esc = s => String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  try {
    const res = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json', 'X-LCP-Local':'1'}, body: JSON.stringify(body)});
    const data = await res.json();
    const st = String(data.status || (res.ok ? 'SUCCESS' : 'FAILED')).toUpperCase();
    const recUnverifiable = Number((data.reconciled && data.reconciled.unverifiable) || 0);
    const isBusyResp = res.status === 409 || st === 'BUSY';
    const isErr = !isBusyResp && (!res.ok || st === 'FAILED' || st === 'REJECTED' || st === 'ERROR' || Boolean(data.error));
    const isWarn = isBusyResp || (!isErr && (st === 'PARTIAL' || st === 'HELD' || st === 'BLOCKED' || st === 'UNKNOWN' || recUnverifiable > 0));
    const cls = isErr ? 'st-err' : (isWarn ? 'st-warn' : 'st-ok');
    const stLabel = (recUnverifiable > 0 && st === 'NOOP')
      ? '미확인 잔존'
      : (({SUCCESS:'완료', PARTIAL:'부분 완료', FAILED:'실패', REJECTED:'반려', HELD:'보류', BLOCKED:'보류', UNKNOWN:'미확인', BUSY:'실행 중 차단', NOOP:'처리 대상 없음', IMPORTED:'가져오기 완료', VALID_BACKUP:'정상 완료'})[st] || st);
    const summaryParts = [];
    if (data.account_code) summaryParts.push('계정 ' + data.account_code);
    if (data.work_code) summaryParts.push('업무 ' + data.work_code);
    if (data.orders_inserted != null) summaryParts.push(`신규 ${data.orders_inserted}건 · 갱신 ${data.orders_updated}건 · 변동없음 ${data.orders_unchanged}건`);
    if (data.reconciled_unknown_count != null) summaryParts.push(`재확인 확정 ${data.reconciled_unknown_count}건`);
    if (data.reconciled && typeof data.reconciled === 'object') {
      const rc = data.reconciled;
      summaryParts.push(`재확인 당사송장 ${rc.confirmed_our_invoice || 0}건 · 수기출고 ${rc.external_manual_dispatch || 0}건 · 미등록 ${rc.not_registered || 0}건 · 미확인유지 ${rc.unverifiable || 0}건`);
    }
    if (data.confirmed_count != null) summaryParts.push(`발주확인 ${data.confirmed_count}건 · 실패 ${data.failed_confirm_count || 0}건 · 미확정 ${data.unknown_confirm_count || 0}건`);
    if (data.registered_count != null) summaryParts.push(`송장등록 ${data.registered_count}건 · 실패 ${data.failed_count || 0}건 · 미확정 ${data.unknown_count || 0}건`);
    if (data.matched_boxes != null) {
      const rdy = data.ready_count != null ? data.ready_count : (data.ready_delivery_keys || []).length;
      const inc = data.incomplete_count != null ? data.incomplete_count : (data.incomplete_delivery_keys || []).length;
      const dup = data.duplicate_count || 0;
      const lck = data.locked_count || 0;
      const plck = data.pending_locked_count || 0;
      const flck = data.finalized_locked_count != null ? data.finalized_locked_count : Math.max(0, lck - plck);
      const mis = data.mismatch_count != null ? data.mismatch_count : Math.max(0, (data.rejected_rows || []).length - dup - lck);
      summaryParts.push(`매칭 ${data.matched_boxes}박스 · 등록가능 ${rdy}건 · 누락/미완료 ${inc}건 · 매칭실패 ${mis}건 · 중복 ${dup}건` + (flck > 0 ? ` · 기등록보호 ${flck}건` : '') + (plck > 0 ? ` · 미확정보호 ${plck}건` : ''));
    }
    if (data.backup_file) summaryParts.push('파일 ' + data.backup_file);
    if (data.held_unverified_orders > 0) summaryParts.push(`최신 상태 미확인 보류 ${data.held_unverified_orders}건`);
    if (data.scope === 'RECOVERY_ONLY' && data.remaining_failed_ranges != null) summaryParts.push(`잔여 실패구간 ${data.remaining_failed_ranges}건 · 미반영 ${data.remaining_pending_discoveries || 0}건`);
    if (data.summary_ko) summaryParts.push(data.summary_ko);
    if (data.error_ko) summaryParts.push(data.error_ko);
    const headline = `${stLabel}` + (summaryParts.length ? ' — ' + summaryParts.join(' · ') : '');
    const hint = data.next_action_ko
      ? `<div style="margin-top:4px;"><strong>권장 조치:</strong> ${esc(data.next_action_ko)}</div>`
      : ((isErr || isWarn) ? '<div style="margin-top:4px;">아래 <strong>중요 통지</strong>에서 상세 원인과 권장 조치를 확인하세요.</div>' : '');
    document.getElementById('actionStatus').innerHTML =
      `<div class="status-banner ${cls}"><div><strong>${esc(headline)}</strong></div>${hint}<details class="tech-det"><summary>기술 응답 보기</summary><pre>${esc(JSON.stringify(data, null, 2))}</pre></details></div>`;
  } catch (err) {
    document.getElementById('actionStatus').innerHTML =
      `<div class="status-banner st-err"><div><strong>통신 단절 — 로컬 서버와 연결이 끊겼습니다.</strong></div>` +
      `<div style="margin-top:4px;"><strong>권장 조치:</strong> 외부 처리 결과가 불명확하므로 임의로 재전송하지 말고, 프로그램 실행 상태를 확인한 뒤 위 최근 마감 Run의 <strong>재확인·재개</strong> 버튼으로 상태를 확인하세요.</div>` +
      `<details class="tech-det"><summary>기술 오류 보기</summary><pre>${esc(String(err))}</pre></details></div>`;
  } finally {
    activeActions = Math.max(0, activeActions - 1);
    syncActionBusyUi(null);
    await refresh();
    await loadOrders(ordersOffset);
    schedulePoll();
  }
}
async function runChecklist(overrideMode, overrideRunId, overrideAccount, overrideDate) {
  if (activeActions > 0 || serverActiveAction) {
    return;
  }
  const scopeSel = document.getElementById('checklistScope').value;
  const accountCode = overrideAccount || (scopeSel === 'ALL' ? 'ALL' : document.getElementById('accountSelect').value);
  const mode = overrideMode || document.getElementById('checklistMode').value || 'DAILY_CUMULATIVE';
  const workDate = overrideDate || document.getElementById('workDate').value;
  const body = {account_code: accountCode, mode: mode, work_date: workDate};
  if (overrideRunId != null) body.run_id = overrideRunId;
  activeActions++;
  syncActionBusyUi();
  schedulePoll();
  document.getElementById('actionStatus').innerHTML = '<div class="status-banner st-warn"><strong>체크리스트 생성 중...</strong></div>';
  try {
    const res = await fetch('/api/actions/checklist', {method:'POST', headers:{'Content-Type':'application/json', 'X-LCP-Local':'1'}, body: JSON.stringify(body)});
    const data = await res.json();
    document.getElementById('checklistCard').style.display = 'block';
    document.getElementById('checklistBox').textContent = data.checklist_text || '';
    const esc = s => String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    const heldCnt = data.held_deliveries || 0;
    const cls = !res.ok ? 'st-err' : (heldCnt > 0 ? 'st-warn' : 'st-ok');
    const guides = (data.held_details || []).flatMap(h => h.guidance_ko || []).filter(Boolean);
    const guideHtml = guides.length ? `<div style="margin-top:4px;"><strong>조치 안내:</strong> ${esc([...new Set(guides)].slice(0,3).join(' / '))}</div>` : '';
    const errLine = data.error_ko ? ` — ${esc(data.error_ko)}` : '';
    const nextLine = data.next_action_ko ? `<div style="margin-top:4px;"><strong>권장 조치:</strong> ${esc(data.next_action_ko)}</div>` : '';
    document.getElementById('actionStatus').innerHTML =
      `<div class="status-banner ${cls}"><strong>체크리스트 생성 ${res.ok ? (heldCnt > 0 ? '부분 완료' : '완료') : '실패'}</strong>` +
      (res.ok ? ` — 출고대상 ${data.planned_deliveries || 0}건 (${data.total_boxes || 0}박스), 보류 ${heldCnt}건` : errLine) +
      `${guideHtml}${nextLine}</div>`;
  } catch (err) {
    document.getElementById('actionStatus').innerHTML =
      `<div class="status-banner st-err"><strong>통신 단절 — 로컬 서버와 연결이 끊겼습니다.</strong>` +
      `<div style="margin-top:4px;"><strong>권장 조치:</strong> 프로그램 실행 상태를 확인한 뒤 다시 시도하세요.</div></div>`;
  } finally {
    activeActions = Math.max(0, activeActions - 1);
    syncActionBusyUi(null);
    await refresh();
    schedulePoll();
  }
}
const selectedRunIds = new Set();
function syncSelectedRunsUi() {
  const badge = document.getElementById('selectedRunsBadge');
  const allCb = document.getElementById('runsSelectAll');
  const cbs = Array.from(document.querySelectorAll('#runsTable .run-select-cb'));
  if (badge) {
    badge.textContent = selectedRunIds.size > 0
      ? `${selectedRunIds.size}개 Run 선택됨 (상단 통합 버튼에 적용)`
      : '체크한 Run만 통합 적용 · 미선택 시 오늘 미등록 전체';
  }
  if (allCb) {
    allCb.checked = cbs.length > 0 && cbs.every(cb => cb.checked);
  }
}
function toggleRunSelect(runId, checked) {
  const id = Number(runId);
  if (checked) selectedRunIds.add(id);
  else selectedRunIds.delete(id);
  syncSelectedRunsUi();
}
function toggleAllRuns(checked) {
  document.querySelectorAll('#runsTable .run-select-cb').forEach(cb => {
    cb.checked = checked;
    const id = Number(cb.value);
    if (checked) selectedRunIds.add(id);
    else selectedRunIds.delete(id);
  });
  syncSelectedRunsUi();
}
function downloadCombinedHanjinXlsx() {
  const wdEl = document.getElementById('workDate');
  const wd = wdEl ? (wdEl.value || '') : '';
  const ids = Array.from(selectedRunIds).sort((a, b) => a - b);
  const qs = [];
  if (ids.length) qs.push('run_ids=' + encodeURIComponent(ids.join(',')));
  if (wd) qs.push('work_date=' + encodeURIComponent(wd));
  window.location.href = '/api/actions/hanjin_xlsx_combined' + (qs.length ? ('?' + qs.join('&')) : '');
}
function pickCombinedHanjinFile() {
  if (activeActions > 0 || serverActiveAction) return;
  pendingHanjinImport = {combined: true};
  const inp = document.getElementById('hanjinFileInput');
  inp.value = '';
  inp.onchange = () => {
    const file = inp.files && inp.files[0];
    if (!file || !pendingHanjinImport) return;
    pendingHanjinImport = null;
    const reader = new FileReader();
    reader.onload = () => {
      const resStr = String(reader.result || '');
      const b64 = resStr.includes(',') ? resStr.split(',')[1] : resStr;
      runAction('/api/actions/import_hanjin_combined', {
        filename: file.name,
        file_base64: b64
      });
    };
    reader.readAsDataURL(file);
  };
  inp.click();
}
function runSingleInvoiceRegister(runId, accountCode, workDate) {
  if (activeActions > 0 || serverActiveAction) return;
  if (!window.confirm(`[${accountCode} / Run #${runId} / ${workDate}] 송장등록을 실행할까요?\n한진 결과 파일과 매칭된 대표 송장번호가 실제 쇼핑몰에 발송처리됩니다.`)) {
    return;
  }
  runAction('/api/actions/register_invoices', {
    run_id: runId,
    account_code: accountCode,
    work_date: workDate
  });
}
function registerCombinedInvoices() {
  if (activeActions > 0 || serverActiveAction) return;
  const wdEl = document.getElementById('workDate');
  const wd = wdEl ? (wdEl.value || '') : '';
  const ids = Array.from(selectedRunIds).sort((a, b) => a - b);
  const scopeLabel = ids.length ? `선택한 ${ids.length}개 Run (${ids.join(', ')})` : `${wd || '오늘'} 미등록 전체 Run`;
  if (!window.confirm(`[${scopeLabel}] 통합 송장등록을 실행할까요?\n매칭 완료된 대표 송장번호가 실제 쇼핑몰에 일괄 발송처리됩니다.`)) {
    return;
  }
  runAction('/api/actions/register_invoices_combined', {
    run_ids: ids,
    work_date: wd || null
  });
}
let pendingHanjinImport = null;
function pickHanjinFile(runId, accountCode, workDate) {
  if (activeActions > 0 || serverActiveAction) return;
  pendingHanjinImport = {run_id: runId, account_code: accountCode, work_date: workDate};
  const inp = document.getElementById('hanjinFileInput');
  inp.value = '';
  inp.onchange = () => {
    const file = inp.files && inp.files[0];
    if (!file || !pendingHanjinImport) return;
    const meta = pendingHanjinImport;
    pendingHanjinImport = null;
    const reader = new FileReader();
    reader.onload = () => {
      const resStr = String(reader.result || '');
      const b64 = resStr.includes(',') ? resStr.split(',')[1] : resStr;
      runAction('/api/actions/import_hanjin', {
        run_id: meta.run_id,
        account_code: meta.account_code,
        work_date: meta.work_date,
        filename: file.name,
        file_base64: b64
      });
    };
    reader.readAsDataURL(file);
  };
  inp.click();
}
async function clearNotices() {
  noticesClearedByUser = true;
  try {
    const ts = latestHistAlertTs || new Date().toISOString();
    localStorage.setItem('lcp_notices_cleared_ts', ts);
  } catch (_) {}
  try {
    await fetch('/api/notices/clear', {method:'POST', headers:{'Content-Type':'application/json', 'X-LCP-Local':'1'}, body:'{}'});
    await refresh('logs');
  } catch (_) {}
}
async function copyBox(id, btn) {
  const txt = document.getElementById(id).textContent || '';
  try {
    await navigator.clipboard.writeText(txt);
    const old = btn.textContent;
    btn.textContent = '복사됨!';
    setTimeout(() => { btn.textContent = old; }, 1200);
  } catch (_) {}
}
function downloadCsv() {
  const f = encodeURIComponent(document.getElementById('fields').value);
  window.location.href = '/api/extract?format=csv&fields=' + f;
}

let ordersOffset = 0;
const ordersLimit = 50;
function orderStatusKo(st) {
  const m = {
    PAYED: '결제완료', ACCEPT: '결제완료',
    CONFIRMED: '발주확정', INSTRUCT: '발주확정', PREPARING: '발주확정',
    SHIPPING_STANDBY: '배송대기', SHIPPING_HOLD: '배송보류',
    PARTIAL_SHIPPED: '부분 등록 완료',
    SHIPPED: '송장등록 완료', INVOICE_REGISTERED: '송장등록 완료', EXTERNAL_MANUAL_DISPATCH: '송장등록 완료',
    DISPATCHED: '송장등록 완료', DEPARTURE: '송장등록 완료', NONE_TRACKING: '송장등록 완료',
    DELIVERING: '배송중',
    DELIVERED: '배송완료', FINAL_DELIVERY: '배송완료',
    PURCHASE_DECIDED: '구매확정',
    CANCELED: '주문취소', CANCELLED: '주문취소', CANCELED_BY_NOPAYMENT: '주문취소',
    CANCEL_REQUEST: '주문취소', CANCEL: '주문취소', CANCEL_DONE: '주문취소',
    RETURN_REQUEST: '반품접수', RETURNS_UNCHECKED: '반품접수', RELEASE_STOP_UNCHECKED: '반품접수',
    RETURN_COMPLETED: '반품완료', RETURNED: '반품완료', RETURNS_COMPLETED: '반품완료',
    EXCHANGE: '교환', EXCHANGED: '교환', EXCHANGE_REQUEST: '교환'
  };
  const u = String(st || '').toUpperCase();
  return m[u] || st || '-';
}
function orderStatusClass(st) {
  const u = String(st || '').toUpperCase();
  if (u === 'ACCEPT' || u === 'PAYED') return 'pill pill-pay';
  if (u === 'CONFIRMED' || u === 'INSTRUCT' || u === 'PREPARING' || u === 'PARTIAL_SHIPPED' || u === 'SHIPPING_STANDBY') return 'pill pill-prep';
  if (u === 'SHIPPING_HOLD') return 'pill pill-cancel';
  if (u === 'SHIPPED' || u === 'INVOICE_REGISTERED' || u === 'EXTERNAL_MANUAL_DISPATCH' || u === 'DISPATCHED' || u === 'DEPARTURE' || u === 'NONE_TRACKING') return 'pill pill-ship';
  if (u === 'DELIVERING') return 'pill pill-deliv';
  if (u === 'FINAL_DELIVERY' || u === 'DELIVERED' || u === 'PURCHASE_DECIDED') return 'pill pill-done';
  if (u.includes('CANCEL') || u.includes('RETURN') || u.includes('EXCHANGE') || u.includes('RELEASE_STOP')) return 'pill pill-cancel';
  return 'pill pill-muted';
}
function fmtOrderDateKst(rawIso) {
  if (!rawIso) return '-';
  try {
    const d = new Date(rawIso);
    if (isNaN(d.getTime())) return String(rawIso).replace('T', ' ').slice(0, 16);
    const parts = new Intl.DateTimeFormat('ko-KR', {
      timeZone: 'Asia/Seoul', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false
    }).formatToParts(d);
    const g = t => (parts.find(x => x.type === t) || {}).value || '';
    return `${g('month')}-${g('day')} ${g('hour')}:${g('minute')}`;
  } catch (_) {
    return String(rawIso).replace('T', ' ').slice(0, 16);
  }
}
function renderOrderAccountTabs() {
  const box = document.getElementById('orderAccountTabs');
  if (!box) return;
  const cur = document.getElementById('orderFilterAccount')?.value || '';
  const items = [{code: '', label: '전체 쇼핑몰'}].concat(
    knownAccounts.map(a => ({code: a.account_code, label: `${a.display_name} [${a.account_code}]`}))
  );
  box.innerHTML = items.map(it => {
    const active = cur === it.code;
    const style = active
      ? 'padding:5px 12px;font-size:12px;background:#2563eb;color:#fff;'
      : 'padding:5px 12px;font-size:12px;background:#e2e8f0;color:#1e293b;';
    return `<button type="button" style="${style}" onclick="selectOrderAccountTab('${escHtml(it.code)}')">${escHtml(it.label)}</button>`;
  }).join('');
}
function syncOrderTabs() {
  renderOrderAccountTabs();
}
function selectOrderAccountTab(code) {
  const sel = document.getElementById('orderFilterAccount');
  if (sel) sel.value = code;
  renderOrderAccountTabs();
  loadOrders(0);
}
async function loadOrders(offset = 0) {
  ordersOffset = offset;
  const acc = document.getElementById('orderFilterAccount')?.value || '';
  const st = document.getElementById('orderFilterStatus')?.value || '';
  const q = document.getElementById('orderSearchQ')?.value || '';
  const params = new URLSearchParams({limit: String(ordersLimit), offset: String(ordersOffset)});
  if (acc) params.set('account_code', acc);
  if (st) params.set('status', st);
  if (q.trim()) params.set('q', q.trim());
  try {
    const res = await fetch('/api/orders?' + params.toString());
    const data = await res.json();
    const stSel = document.getElementById('orderFilterStatus');
    if (stSel && Array.isArray(data.statuses)) {
      const prevSt = stSel.value;
      const stOpts = '<option value="">전체 상태</option>' + data.statuses.map(s => `<option value="${escHtml(s)}">${escHtml(orderStatusKo(s))}</option>`).join('');
      if (stSel.dataset.lastOpts !== stOpts) {
        stSel.innerHTML = stOpts;
        stSel.dataset.lastOpts = stOpts;
        if (prevSt) stSel.value = prevSt;
      }
    }
    document.getElementById('ordersCountBadge').textContent = `총 ${data.total}건 (행 클릭 시 상세 보기)`;
    const tbody = document.querySelector('#ordersTable tbody');
    if (!data.orders || !data.orders.length) {
      tbody.innerHTML = '<tr><td colspan="10" style="color:#64748b;">조건에 맞는 저장 주문이 없습니다.</td></tr>';
    } else {
      tbody.innerHTML = data.orders.map(o => {
        const dtStr = fmtOrderDateKst(o.ordered_at || o.updated_at_utc);
        const mallLabel = o.display_name || o.account_code;
        const marketBadgeHtml = o.market_label_ko
          ? `<div style="margin-top:2px;"><span style="display:inline-block;padding:1px 6px;border-radius:10px;font-size:11px;font-weight:600;background:${o.market_id === 'gmarket' ? '#dcfce7;color:#166534' : (o.market_id === 'auction' ? '#fee2e2;color:#991b1b' : '#e0f2fe;color:#075985')};">${escHtml(o.market_label_ko)}</span></div>`
          : '';
        const marketOrdHtml = o.market_order_no
          ? `<div style="font-size:11px;color:#64748b;margin-top:2px;">마켓: <code>${escHtml(o.market_order_no)}</code></div>`
          : '';
        const buyerHtml = (o.orderer_name && o.orderer_name !== o.receiver_name)
          ? `<div style="font-size:11px;color:#64748b;margin-top:2px;">구매자: ${escHtml(o.orderer_name)}</div>` : '';
        const phoneLines = [];
        if (o.phone) phoneLines.push(escHtml(o.phone));
        if (o.phone2) phoneLines.push(`<span style="color:#475569;">${escHtml(o.phone2)}</span>`);
        if (o.orderer_phone) phoneLines.push(`<span style="color:#64748b;">구매자: ${escHtml(o.orderer_phone)}</span>`);
        const phoneHtml = phoneLines.length ? phoneLines.join('<br>') : '-';
        const optHtml = o.option_summary ? `<div style="font-size:11px;color:#475569;margin-top:2px;">옵션: ${escHtml(o.option_summary)}</div>` : '';
        const addrFull = [o.zipcode ? `[${o.zipcode}]` : '', o.address || ''].filter(Boolean).join(' ');
        const memoHtml = o.delivery_memo ? `<div style="font-size:11px;color:#b45309;margin-top:2px;">메모: ${escHtml(o.delivery_memo)}</div>` : '';
        const trackHtml = o.tracking_no ? `<code>${escHtml(o.tracking_no)}</code>` : '<span style="color:#94a3b8;">-</span>';
        return (
          `<tr style="cursor:pointer;" onclick="openOrderDetail('${escHtml(o.account_code)}','${escHtml(o.external_order_id)}')">` +
          `<td style="white-space:nowrap;"><strong>${escHtml(mallLabel)}</strong>${marketBadgeHtml}</td>` +
          `<td style="white-space:nowrap;font-size:12px;color:#475569;">${escHtml(dtStr)}</td>` +
          `<td style="white-space:nowrap;"><code>${escHtml(o.external_order_id)}</code>${marketOrdHtml}</td>` +
          `<td style="white-space:nowrap;"><span class="${orderStatusClass(o.effective_status || o.order_status)}">${escHtml(o.status_label_ko || orderStatusKo(o.effective_status || o.order_status))}</span></td>` +
          `<td style="white-space:nowrap;"><strong>${escHtml(o.receiver_name || '-')}</strong>${buyerHtml}</td>` +
          `<td style="white-space:nowrap;font-size:12px;">${phoneHtml}</td>` +
          `<td style="min-width:190px;"><div>${escHtml(o.product_summary)}</div>${optHtml}</td>` +
          `<td style="text-align:center;font-weight:700;">${o.total_qty}</td>` +
          `<td style="white-space:nowrap;font-size:12px;">${trackHtml}</td>` +
          `<td style="font-size:12px;min-width:220px;color:#334155;"><div>${escHtml(addrFull || '-')}</div>${memoHtml}</td>` +
          `</tr>`
        );
      }).join('');
    }
    const startNo = data.total === 0 ? 0 : ordersOffset + 1;
    const endNo = Math.min(data.total, ordersOffset + (data.orders ? data.orders.length : 0));
    document.getElementById('ordersPageInfo').textContent = `${startNo}~${endNo} / 총 ${data.total}건`;
    document.getElementById('ordersPrevBtn').disabled = ordersOffset <= 0;
    document.getElementById('ordersNextBtn').disabled = endNo >= data.total;
  } catch (e) {
    document.querySelector('#ordersTable tbody').innerHTML = '<tr><td colspan="10" style="color:#b91c1c;">주문 목록을 불러오지 못했습니다.</td></tr>';
  }
}
async function openOrderDetail(accountCode, orderId) {
  const panel = document.getElementById('orderDetailPanel');
  panel.style.display = 'block';
  panel.innerHTML = '주문 상세 불러오는 중...';
  try {
    const res = await fetch('/api/orders/detail?' + new URLSearchParams({account_code: accountCode, order_id: orderId}).toString());
    const d = await res.json();
    if (!res.ok) {
      panel.innerHTML = '<div style="color:#b91c1c;">주문 상세를 찾지 못했습니다.</div>';
      return;
    }
    const s = d.summary || {};
    const hasMultiShip = Array.isArray(s.shipments_summary) && s.shipments_summary.length > 1;
    const shipsHtml = hasMultiShip
      ? '<div style="margin-bottom:8px;"><b>배송별 수취인 (' + s.shipments_summary.length + '건):</b>' +
        '<table><thead><tr><th>배송코드</th><th>수취인</th><th>연락처</th><th>주소</th><th>수량</th></tr></thead><tbody>' +
        s.shipments_summary.map(sh => `<tr><td><code>${escHtml(sh.shipping_code || '-')}</code></td><td>${escHtml(sh.receiver_name || '-')}</td><td>${escHtml(sh.phone || '-')}</td><td>${escHtml(sh.address || '-')}</td><td>${sh.total_qty ?? 0}</td></tr>`).join('') +
        '</tbody></table></div>'
      : '';
    const itemsHtml = (s.items && s.items.length)
      ? '<table><thead><tr>' + (hasMultiShip ? '<th>배송코드 / 수취인</th>' : '') + '<th>상품명</th><th>옵션</th><th>SKU/코드</th><th>수량</th></tr></thead><tbody>' +
        s.items.map(it => '<tr>' + (hasMultiShip ? `<td><code>${escHtml(it.shipping_code || '-')}</code>${it.receiver_name ? ' · ' + escHtml(it.receiver_name) : ''}</td>` : '') + `<td>${escHtml(it.name)}</td><td>${escHtml(it.option || '-')}</td><td><code>${escHtml(it.sku || '-')}</code></td><td>${it.qty}</td></tr>`).join('') +
        '</tbody></table>'
      : '<div style="font-size:12px;color:#64748b;">파싱된 상품 항목 없음 (아래 원본 JSON 확인)</div>';
    const marketDetailLine = s.market_label_ko
      ? `<b>판매처(마켓):</b> ${escHtml(s.market_label_ko)}${s.market_order_no ? ` &nbsp;|&nbsp; <b>마켓주문번호:</b> <code>${escHtml(s.market_order_no)}</code>` : ''}<br>`
      : '';
    panel.innerHTML =
      `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">` +
      `<strong>${escHtml(d.display_name || d.account_code)} [${escHtml(d.account_code)}] · 주문번호 ${escHtml(d.external_order_id)} · ${escHtml(orderStatusKo(d.order_status))} (${escHtml(d.order_status)})</strong>` +
      `<button class="sec" style="padding:3px 9px;font-size:12px;" onclick="document.getElementById('orderDetailPanel').style.display='none'">닫기</button></div>` +
      `<div style="font-size:13px;line-height:1.6;margin-bottom:8px;">` +
      marketDetailLine +
      `<b>수취인:</b> ${escHtml(s.receiver_name || '-')} &nbsp;|&nbsp; <b>연락처:</b> ${escHtml(s.phone || '-')} &nbsp;|&nbsp; <b>우편번호:</b> ${escHtml(s.zipcode || '-')}<br>` +
      `<b>주소:</b> ${escHtml(s.address || '-')}<br>` +
      `<span style="font-size:12px;color:#64748b;">문서버전 v${d.doc_version} · 최근작업 ${escHtml(d.last_work_id || '-')} · 갱신(UTC) ${escHtml(d.updated_at_utc || '-')}</span></div>` +
      shipsHtml +
      itemsHtml +
      `<details style="margin-top:8px;"><summary style="cursor:pointer;font-size:12px;color:#334155;">원본 API JSON 전체 보기</summary>` +
      `<pre class="log-box" style="margin-top:6px;max-height:280px;">${escHtml(JSON.stringify(d.doc, null, 2))}</pre></details>`;
  } catch (e) {
    panel.innerHTML = '<div style="color:#b91c1c;">주문 상세 조회 중 오류가 발생했습니다.</div>';
  }
}

async function runSingleOrderDetail() {
  if (activeActions > 0 || serverActiveAction) return;
  const acc = document.getElementById('singleDetailAccount')?.value || '';
  const qid = (document.getElementById('singleDetailId')?.value || '').trim();
  const wd = document.getElementById('workDate')?.value || '';
  const statusEl = document.getElementById('singleDetailStatus');
  if (!acc || !qid) {
    if (statusEl) statusEl.innerHTML = '<div class="status-banner st-warn">쇼핑몰 계정과 주문번호(또는 배송번호/상품주문번호)를 입력하세요.</div>';
    return;
  }
  const btn = document.getElementById('singleDetailBtn');
  if (btn) btn.disabled = true;
  activeActions++;
  syncActionBusyUi();
  if (statusEl) statusEl.innerHTML = `<div class="status-banner st-warn"><strong>[${escHtml(acc)}] ${escHtml(qid)} API 상세조회 및 DB 갱신 중...</strong></div>`;
  try {
    const res = await fetch('/api/actions/single_order_detail', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-LCP-Local': '1'},
      body: JSON.stringify({account_code: acc, query_id: qid, work_date: wd || null})
    });
    const data = await res.json();
    const st = String(data.status || (res.ok ? 'SUCCESS' : 'FAILED')).toUpperCase();
    const isErr = !res.ok || st === 'FAILED' || Boolean(data.error);
    const cls = isErr ? 'st-err' : (st === 'PARTIAL' ? 'st-warn' : 'st-ok');
    if (isErr) {
      if (statusEl) statusEl.innerHTML = `<div class="status-banner st-err"><strong>상세조회 실패</strong> — ${escHtml(data.error_ko || data.error || '오류 발생')}</div>`;
    } else {
      const oidText = data.external_order_id ? ` · 주문번호 ${escHtml(data.external_order_id)}` : '';
      if (statusEl) {
        statusEl.innerHTML = `<div class="status-banner ${cls}"><strong>[${escHtml(data.account_code)}] API 상세조회 · DB 갱신 완료</strong> (${escHtml(data.work_code || '')}${oidText} · 신규 ${data.orders_inserted || 0} · 갱신 ${data.orders_updated || 0} · 변동없음 ${data.orders_unchanged || 0})</div>`;
      }
      await refresh('full');
      await loadOrders(ordersOffset);
      if (data.external_order_id) {
        await openOrderDetail(data.account_code, data.external_order_id);
        const panel = document.getElementById('orderDetailPanel');
        if (panel && panel.scrollIntoView) panel.scrollIntoView({behavior: 'smooth', block: 'nearest'});
      }
    }
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<div class="status-banner st-err"><strong>통신 오류</strong> — ${escHtml(String(err))}</div>`;
  } finally {
    activeActions = Math.max(0, activeActions - 1);
    if (btn) btn.disabled = false;
    syncActionBusyUi(null);
  }
}

refresh().then(schedulePoll);
loadOrders(0);
</script>
</body>
</html>
"""

MAX_POST_BODY_BYTES = 25 * 1024 * 1024  # 25 MB safety cap for local POST JSON/base64 uploads


class _HttpRequestRejectedError(Exception):
    """Structured HTTP rejection raised before action execution (e.g. 403/413/415)."""

    def __init__(self, status: int, error_code: str, error_ko: str) -> None:
        super().__init__(error_code)
        self.status = status
        self.error_code = error_code
        self.error_ko = error_ko


class StaffAppServer:
    """Local-only (127.0.0.1) threaded HTTP server for staff operations workstation."""

    def __init__(
        self,
        db: OperationsDB,
        logger: WorkLogger,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        workflow: Optional[StaffWorkflowController] = None,
        owner_lock: Optional[RuntimeOwnerLock] = None,
    ) -> None:
        if host not in ("127.0.0.1", "localhost"):
            raise ValueError("STAFF_UI_MUST_BIND_LOCALHOST_ONLY")
        self.db = db
        self.logger = logger
        self.workflow = workflow
        self._owner_lock = owner_lock
        self.loaded_env_path: Optional[Path] = None
        self._action_lock = threading.Lock()
        self._active_action: Optional[dict[str, Any]] = None
        self._req_cond = threading.Condition()
        self._active_requests = 0
        self._shutting_down = False
        self._server = ThreadingHTTPServer((host, port), self._make_handler())
        self._thread: Optional[threading.Thread] = None

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        db = self.db
        logger = self.logger
        workflow = self.workflow
        server_self = self
        _LOCKED_ACTION_LABELS: dict[str, str] = {
            "/api/actions/day_start": "주문조회 / Day Start",
            "/api/actions/recover_pending": "자동 복구 전용 실행",
            "/api/actions/close": "마감 처리",
            "/api/actions/reconcile_close": "마감 재확인·재개",
            "/api/actions/reconcile_invoices": "송장 재확인·재개",
            "/api/actions/import_hanjin": "한진 송장 반영",
            "/api/actions/import_hanjin_combined": "한진 통합 송장 반영",
            "/api/actions/register_invoices_combined": "통합 송장등록",
            "/api/actions/register_invoices": "송장 등록",
            "/api/actions/backup": "온라인 백업",
            "/api/actions/single_order_detail": "단일 주문 API 상세조회",
        }

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_bytes(
                self, status: int, content_type: str, body: bytes, extra_headers: Optional[dict[str, str]] = None
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                if extra_headers:
                    for k, v in extra_headers.items():
                        self.send_header(k, v)
                try:
                    self.end_headers()
                    self.wfile.write(body)
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    return

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self._send_bytes(status, "application/json; charset=utf-8", body)

            def _enter_request(self) -> bool:
                with server_self._req_cond:
                    if server_self._shutting_down:
                        self._send_json(
                            HTTPStatus.SERVICE_UNAVAILABLE,
                            {
                                "status": "SHUTTING_DOWN",
                                "error": "SERVER_SHUTTING_DOWN",
                                "error_ko": "서버가 종료 중이므로 새 요청을 처리할 수 없습니다.",
                            },
                        )
                        return False
                    server_self._active_requests += 1
                    return True

            def _leave_request(self) -> None:
                with server_self._req_cond:
                    server_self._active_requests = max(0, server_self._active_requests - 1)
                    if server_self._active_requests == 0:
                        server_self._req_cond.notify_all()

            def _validate_local_host_header(self) -> None:
                """F-10: Enforce strict local Host + exact bound port on BOTH GET and POST."""
                bound_port = int(server_self._server.server_address[1])
                host_hdr = (self.headers.get("Host") or "").strip()
                if not host_hdr:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.FORBIDDEN,
                        "MISSING_HOST_HEADER",
                        "Host 헤더가 없는 요청이 차단되었습니다.",
                    )
                try:
                    parsed_host = urlparse(f"http://{host_hdr}")
                    h_name = (parsed_host.hostname or "").lower()
                    h_port = parsed_host.port or 80
                except ValueError as exc:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.FORBIDDEN,
                        "INVALID_HOST_HEADER",
                        "올바르지 않은 Host 헤더 요청이 차단되었습니다.",
                    ) from exc
                if h_name not in ("127.0.0.1", "localhost") or h_port != bound_port:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.FORBIDDEN,
                        "INVALID_HOST_HEADER",
                        "로컬 호스트(127.0.0.1 / localhost) 및 바인딩 포트 외의 요청이 차단되었습니다.",
                    )

            def _validate_local_post_security(self) -> None:
                """Block cross-origin browser CSRF and DNS rebinding on local POST actions."""
                bound_port = int(server_self._server.server_address[1])
                self._validate_local_host_header()

                sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
                if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
                    raise _HttpRequestRejectedError(
                        HTTPStatus.FORBIDDEN,
                        "CSRF_FETCH_SITE_BLOCKED",
                        "외부 웹페이지에서 발생한 교차 출처(CSRF) 요청이 차단되었습니다.",
                    )

                origin = (self.headers.get("Origin") or "").strip()
                if origin:
                    if origin.lower() == "null":
                        raise _HttpRequestRejectedError(
                            HTTPStatus.FORBIDDEN,
                            "CSRF_ORIGIN_BLOCKED",
                            "허용되지 않은 Origin 요청이 차단되었습니다.",
                        )
                    po = urlparse(origin)
                    o_host = (po.hostname or "").lower()
                    o_port = po.port or (80 if po.scheme == "http" else 443)
                    if po.scheme != "http" or o_host not in ("127.0.0.1", "localhost") or o_port != bound_port:
                        raise _HttpRequestRejectedError(
                            HTTPStatus.FORBIDDEN,
                            "CSRF_ORIGIN_BLOCKED",
                            "외부 Origin에서 발생한 요청이 차단되었습니다.",
                        )

                ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                if ctype != "application/json":
                    raise _HttpRequestRejectedError(
                        HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                        "CONTENT_TYPE_MUST_BE_JSON",
                        "JSON 요청(Content-Type: application/json)만 허용됩니다.",
                    )

            def _read_json_body(self) -> dict[str, Any]:
                raw_len = (self.headers.get("Content-Length") or "0").strip()
                try:
                    length = int(raw_len)
                except ValueError as exc:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.BAD_REQUEST,
                        "INVALID_CONTENT_LENGTH",
                        "요청 크기(Content-Length) 헤더가 올바르지 않습니다.",
                    ) from exc
                if length < 0:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.BAD_REQUEST,
                        "INVALID_CONTENT_LENGTH",
                        "요청 크기(Content-Length)는 0 이상이어야 합니다.",
                    )
                if length > MAX_POST_BODY_BYTES:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        "PAYLOAD_TOO_LARGE",
                        f"요청 크기가 허용 한도({MAX_POST_BODY_BYTES // (1024 * 1024)}MB)를 초과했습니다.",
                    )
                if length == 0:
                    return {}
                raw = self.rfile.read(length)
                if len(raw) < length:
                    raise _HttpRequestRejectedError(
                        HTTPStatus.BAD_REQUEST,
                        "INCOMPLETE_REQUEST_BODY",
                        "요청 본문이 불완전하게 수신되었습니다.",
                    )
                return json.loads(raw.decode("utf-8") or "{}")

            def do_GET(self) -> None:  # noqa: N802
                if not self._enter_request():
                    return
                try:
                    self._validate_local_host_header()
                    self._handle_get()
                except _HttpRequestRejectedError as rej:
                    self._send_json(
                        rej.status,
                        {
                            "status": "REJECTED",
                            "error": rej.error_code,
                            "error_ko": rej.error_ko,
                        },
                    )
                finally:
                    self._leave_request()

            def _handle_get(self) -> None:
                parsed = urlparse(self.path)
                qs = parse_qs(parsed.query)

                if parsed.path == "/":
                    self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", DASHBOARD_HTML.encode("utf-8"))
                    return

                if parsed.path == "/api/overview":
                    acc = qs.get("account_code", [None])[0]
                    wd = qs.get("work_date", [None])[0]
                    d_from = qs.get("date_from", [None])[0]
                    d_to = qs.get("date_to", [None])[0]
                    payload = build_overview_payload(
                        db, logger, account_code=acc, work_date=wd, date_from=d_from, date_to=d_to, workflow=workflow
                    )
                    payload["active_action"] = dict(server_self._active_action) if server_self._active_action else None
                    self._send_json(HTTPStatus.OK, payload)
                    return

                if parsed.path == "/api/orders":
                    acc = qs.get("account_code", [None])[0] or None
                    st = qs.get("status", [None])[0] or None
                    q_txt = qs.get("q", [None])[0] or None
                    lim = int(qs.get("limit", ["50"])[0] or "50")
                    off = int(qs.get("offset", ["0"])[0] or "0")
                    payload = list_stored_orders_payload(
                        db,
                        account_code=acc,
                        status=st,
                        q=q_txt,
                        limit=lim,
                        offset=off,
                        master_repo=(workflow.master_repo if workflow is not None else None),
                        contract_id=(workflow.contract_id if workflow is not None else "PROD_MASTER_V1"),
                    )
                    self._send_json(HTTPStatus.OK, payload)
                    return

                if parsed.path == "/api/orders/detail":
                    acc = (qs.get("account_code", [""])[0] or "").strip()
                    oid = (qs.get("order_id", [""])[0] or "").strip()
                    detail = get_stored_order_detail_payload(db, acc, oid)
                    if detail is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "ORDER_NOT_FOUND"})
                        return
                    self._send_json(HTTPStatus.OK, detail)
                    return

                if parsed.path == "/api/extract":
                    raw_fields = qs.get("fields", [""])[0]
                    fields = [f.strip() for f in raw_fields.split(",") if f.strip()]
                    acc = qs.get("account_code", [None])[0]
                    fmt = (qs.get("format", ["json"])[0] or "json").lower()
                    rows, uncollected = extract_orders_rows(db, fields, account_code=acc)
                    if fmt == "csv":
                        buf = io.StringIO()
                        cols = ["account_code", "external_order_id", "order_status", "doc_version", *fields]
                        w = csv.DictWriter(buf, fieldnames=cols)
                        w.writeheader()
                        w.writerows(rows)
                        self._send_bytes(
                            HTTPStatus.OK,
                            "text/csv; charset=utf-8",
                            buf.getvalue().encode("utf-8-sig"),
                            {"Content-Disposition": 'attachment; filename="orders_extract.csv"'},
                        )
                        return
                    self._send_json(
                        HTTPStatus.OK,
                        {"row_count": len(rows), "uncollected_cell_count": uncollected, "rows": rows},
                    )
                    return

                if parsed.path == "/api/actions/checklist_xlsx":
                    if workflow is None:
                        self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "WORKFLOW_NOT_ATTACHED"})
                        return
                    try:
                        acc = qs.get("account_code", [None])[0]
                        wd = qs.get("work_date", [None])[0]
                        fname, content, _summ = workflow.export_checklist_xlsx_bytes(acc, work_date=wd)
                        self._send_bytes(
                            HTTPStatus.OK,
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            content,
                            {"Content-Disposition": f'attachment; filename="{fname}"'},
                        )
                    except Exception as exc:
                        cause_ko, next_ko, auto_rec = explain_error_ko(str(exc))
                        logger.emit(
                            level="ERROR",
                            category="IMPORTANT_NOTICE",
                            phase="PACKING",
                            message_ko=f"체크리스트 엑셀 다운로드 실패 — {cause_ko}",
                            next_action_ko=next_ko,
                            details={"error_code": str(exc), "path": parsed.path, "auto_recoverable": auto_rec},
                        )
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": str(exc), "error_ko": cause_ko, "next_action_ko": next_ko, "auto_recoverable": auto_rec},
                        )
                    return

                if parsed.path == "/api/actions/hanjin_xlsx":
                    if workflow is None:
                        self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "WORKFLOW_NOT_ATTACHED"})
                        return
                    try:
                        run_id = int(qs.get("run_id", ["0"])[0])
                        fname, content, _cnt = workflow.export_hanjin_xlsx_bytes(run_id)
                        self._send_bytes(
                            HTTPStatus.OK,
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            content,
                            {"Content-Disposition": f'attachment; filename="{fname}"'},
                        )
                    except Exception as exc:
                        cause_ko, next_ko, auto_rec = explain_error_ko(str(exc))
                        logger.emit(
                            level="ERROR",
                            category="IMPORTANT_NOTICE",
                            phase="HANJIN",
                            message_ko=f"한진 엑셀 다운로드 실패 — {cause_ko}",
                            next_action_ko=next_ko,
                            details={"error_code": str(exc), "path": parsed.path, "auto_recoverable": auto_rec},
                        )
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": str(exc), "error_ko": cause_ko, "next_action_ko": next_ko, "auto_recoverable": auto_rec},
                        )
                    return

                if parsed.path == "/api/actions/hanjin_xlsx_combined":
                    if workflow is None:
                        self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "WORKFLOW_NOT_ATTACHED"})
                        return
                    try:
                        raw_ids = (qs.get("run_ids", [""])[0] or "").strip()
                        run_ids = [int(tok.strip()) for tok in raw_ids.split(",") if tok.strip().isdigit()] if raw_ids else []
                        wd_raw = (qs.get("work_date", [""])[0] or "").strip()
                        wd = date.fromisoformat(wd_raw) if wd_raw else None
                        fname, content, _cnt, _inc = workflow.export_combined_hanjin_xlsx_bytes(run_ids or None, work_date=wd)
                        self._send_bytes(
                            HTTPStatus.OK,
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            content,
                            {"Content-Disposition": f'attachment; filename="{fname}"'},
                        )
                    except Exception as exc:
                        cause_ko, next_ko, auto_rec = explain_error_ko(str(exc))
                        logger.emit(
                            level="ERROR",
                            category="IMPORTANT_NOTICE",
                            phase="HANJIN",
                            message_ko=f"한진 통합 엑셀 다운로드 실패 — {cause_ko}",
                            next_action_ko=next_ko,
                            details={"error_code": str(exc), "path": parsed.path, "auto_recoverable": auto_rec},
                        )
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": str(exc), "error_ko": cause_ko, "next_action_ko": next_ko, "auto_recoverable": auto_rec},
                        )
                    return

                if parsed.path == "/api/actions/hanjin_csv":
                    if workflow is None:
                        self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "WORKFLOW_NOT_ATTACHED"})
                        return
                    try:
                        run_id = int(qs.get("run_id", ["0"])[0])
                        fname, content, _cnt = workflow.export_hanjin_csv_bytes(run_id)
                        self._send_bytes(
                            HTTPStatus.OK,
                            "text/csv; charset=utf-8",
                            content,
                            {"Content-Disposition": f'attachment; filename="{fname}"'},
                        )
                    except Exception as exc:
                        cause_ko, next_ko, auto_rec = explain_error_ko(str(exc))
                        logger.emit(
                            level="ERROR",
                            category="IMPORTANT_NOTICE",
                            phase="HANJIN",
                            message_ko=f"한진 CSV 다운로드 실패 — {cause_ko}",
                            next_action_ko=next_ko,
                            details={"error_code": str(exc), "path": parsed.path, "auto_recoverable": auto_rec},
                        )
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {
                                "status": "FAILED",
                                "error": str(exc),
                                "error_ko": cause_ko,
                                "next_action_ko": next_ko,
                                "auto_recoverable": auto_rec,
                            },
                        )
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})

            def do_POST(self) -> None:  # noqa: N802
                if not self._enter_request():
                    return
                try:
                    self._handle_post()
                finally:
                    self._leave_request()

            def _handle_post(self) -> None:
                parsed = urlparse(self.path)
                if workflow is None:
                    self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "WORKFLOW_NOT_ATTACHED"})
                    return
                data: dict[str, Any] = {}
                lock_acquired = False
                try:
                    self._validate_local_post_security()
                    data = self._read_json_body()
                    if parsed.path == "/api/notices/clear":
                        cleared = logger.clear_notices()
                        self._send_json(HTTPStatus.OK, {"status": "OK", "cleared": cleared})
                        return

                    if parsed.path in _LOCKED_ACTION_LABELS:
                        if not server_self._action_lock.acquire(blocking=False):
                            cur = dict(server_self._active_action) if server_self._active_action else {}
                            cur_acc = cur.get("account_code") or ""
                            cur_lbl = cur.get("label_ko") or "이전 작업"
                            cur_desc = f"[{cur_acc}] {cur_lbl}" if cur_acc else cur_lbl
                            self._send_json(
                                HTTPStatus.CONFLICT,
                                {
                                    "status": "BUSY",
                                    "error": "ACTION_ALREADY_RUNNING",
                                    "error_ko": f"다른 작업({cur_desc})이 이미 실행 중입니다. 완료된 뒤 다시 실행하세요.",
                                    "next_action_ko": "실시간 진행 로그에서 현재 작업 완료를 확인한 뒤 다시 눌러주세요.",
                                    "active_action": cur,
                                },
                            )
                            return
                        lock_acquired = True
                        server_self._active_action = {
                            "path": parsed.path,
                            "label_ko": _LOCKED_ACTION_LABELS[parsed.path],
                            "account_code": str(data.get("account_code") or "") if isinstance(data, dict) else "",
                            "started_at_utc": datetime.now(timezone.utc).isoformat(),
                        }

                    if parsed.path == "/api/actions/day_start":
                        res = workflow.run_day_start_or_sync(
                            str(data["account_code"]),
                            date.fromisoformat(str(data["work_date"])),
                            mode=str(data.get("mode", "DAY_START")),
                            scope=str(data.get("scope", "AUTO")),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/recover_pending":
                        res = workflow.run_pending_recovery(
                            str(data["account_code"]),
                            date.fromisoformat(str(data["work_date"])),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/checklist":
                        raw_run_id = data.get("run_id")
                        res = workflow.generate_checklist(
                            data.get("account_code"),
                            work_date=data.get("work_date"),
                            mode=str(data.get("mode", "DAILY_CUMULATIVE")),
                            run_id=int(raw_run_id) if raw_run_id not in (None, "") else None,
                            reset_incremental_baseline=bool(data.get("reset_incremental_baseline", False)),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/close":
                        res = workflow.execute_close(
                            str(data["account_code"]),
                            date.fromisoformat(str(data["work_date"])),
                            str(data.get("kind", "P")),
                            refresh_before_close=bool(data.get("refresh_before_close", True)),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/reconcile_close":
                        res = workflow.reconcile_and_resume_close(
                            str(data["account_code"]),
                            date.fromisoformat(str(data["work_date"])),
                            int(data["run_id"]),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/reconcile_invoices":
                        res = workflow.reconcile_and_resume_invoices(
                            str(data["account_code"]),
                            int(data["run_id"]),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/import_hanjin":
                        if data.get("file_base64") is not None:
                            raw_bytes = base64.b64decode(str(data["file_base64"]))
                            res = workflow.import_hanjin_file_bytes(
                                int(data["run_id"]),
                                str(data.get("filename") or "hanjin_result.csv"),
                                raw_bytes,
                            )
                        else:
                            res = workflow.import_hanjin_rows(
                                int(data["run_id"]),
                                list(data["rows"]),
                            )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/import_hanjin_combined":
                        raw_bytes = base64.b64decode(str(data["file_base64"]))
                        res = workflow.import_combined_hanjin_file_bytes(
                            str(data.get("filename") or "hanjin_result.xlsx"),
                            raw_bytes,
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/register_invoices_combined":
                        raw_ids = data.get("run_ids") or []
                        run_ids = [int(x) for x in raw_ids if str(x).isdigit()] if isinstance(raw_ids, list) else []
                        wd_raw = str(data.get("work_date") or "").strip()
                        wd = date.fromisoformat(wd_raw) if wd_raw else None
                        res = workflow.register_invoices_combined(run_ids or None, work_date=wd)
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/register_invoices":
                        res = workflow.register_invoices(
                            str(data["account_code"]),
                            date.fromisoformat(str(data["work_date"])),
                            int(data["run_id"]),
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/backup":
                        res = workflow.run_backup()
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == "/api/actions/single_order_detail":
                        wd_raw = str(data.get("work_date") or "").strip()
                        wd = date.fromisoformat(wd_raw) if wd_raw else None
                        res = workflow.fetch_single_order_detail(
                            str(data.get("account_code") or ""),
                            str(data.get("query_id") or data.get("order_id") or ""),
                            work_date=wd,
                        )
                        self._send_json(HTTPStatus.OK, res)
                        return
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})
                except _HttpRequestRejectedError as rej:
                    # Drain small unread POST bodies with a bounded timeout so Windows TCP does not
                    # RST before client reads 403/415, without ever blocking indefinitely on slow bodies.
                    try:
                        rem_len = int((self.headers.get("Content-Length") or "0").strip())
                    except ValueError:
                        rem_len = 0
                    if 0 < rem_len <= 65536 and rej.status not in (
                        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        HTTPStatus.BAD_REQUEST,
                    ):
                        prev_to = None
                        try:
                            prev_to = self.connection.gettimeout()
                            self.connection.settimeout(1.0)
                            left = rem_len
                            while left > 0:
                                chunk = self.rfile.read(min(left, 8192))
                                if not chunk:
                                    break
                                left -= len(chunk)
                        except Exception:
                            pass
                        finally:
                            try:
                                self.connection.settimeout(prev_to)
                            except Exception:
                                pass
                    self._send_json(
                        rej.status,
                        {
                            "status": "REJECTED",
                            "error": rej.error_code,
                            "error_ko": rej.error_ko,
                        },
                    )
                except Exception as exc:
                    cause_ko, next_ko, auto_rec = explain_error_ko(str(exc))
                    acc_code = str(data["account_code"]) if isinstance(data, dict) and data.get("account_code") else None
                    logger.emit(
                        level="ERROR",
                        category="IMPORTANT_NOTICE",
                        phase="ACTION",
                        account_code=acc_code,
                        message_ko=(f"[{acc_code}] " if acc_code else "") + f"요청 처리 실패 — {cause_ko}",
                        next_action_ko=next_ko,
                        details={"error_code": str(exc), "path": parsed.path, "auto_recoverable": auto_rec},
                    )
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {
                            "status": "FAILED",
                            "account_code": acc_code,
                            "error": str(exc),
                            "error_ko": cause_ko,
                            "next_action_ko": next_ko,
                            "auto_recoverable": auto_rec,
                        },
                    )
                finally:
                    if lock_acquired:
                        server_self._active_action = None
                        server_self._action_lock.release()

        return _Handler

    def start_background(self) -> str:
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self, *, drain_timeout_s: float = 15.0) -> None:
        """F-09: Block new requests, wait for in-flight handlers to finish, then release DB owner lock."""
        with self._req_cond:
            self._shutting_down = True
        drained = False
        try:
            if self._thread is not None:
                self._server.shutdown()
                self._thread.join(timeout=3.0)
                self._thread = None
            deadline = time.monotonic() + max(0.0, float(drain_timeout_s))
            with self._req_cond:
                while self._active_requests > 0:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        break
                    self._req_cond.wait(timeout=rem)
                drained = self._active_requests == 0
            self._server.server_close()
        finally:
            if self._owner_lock is not None:
                if drained:
                    self._owner_lock.release()
                    self._owner_lock = None
                else:
                    self.logger.emit(
                        level="WARNING",
                        category="IMPORTANT_NOTICE",
                        phase="SYSTEM",
                        message_ko="서버 종료 대기 시간 초과 — 진행 중인 요청이 남아 DB 소유권 잠금을 유지했습니다.",
                    )
