"""CP1-b Day Start, Prior Carryover Reconciliation, and Q Sync Service.

Reuses existing logistics_core.channel_reads (CoupangReads / NaverReads / ReadResult)
directly without coupling to legacy _ledger_* or _persistent_* modules.

Implements docs/PROJECT_STATUS.md §2, §4.3 (S02~S10), §4.4 (Q01~Q10), §5, §7 (CP1-b):
- Day Start: checks prior OPEN sessions & unresolved discoveries, safely carries over
  without blocking today's independent normal orders, opens today's session, runs initial Q.
- Normal Day Start completion is recorded ONLY when required scope commits cleanly (no fake success).
- Repeatable Q uses the same read/RAM-merge/checkpoint contract.
- Multi-shipment rows sharing the same orderId (e.g. Coupang shipmentBoxId sheets) are grouped
  into the unified order document's `shipments` array keyed by `shipmentBoxId` so no box is lost (D06/C01).
- Failed/partial pages never advance checkpoint and never look like 0 orders; succeeded pages
  still save normal orders while failed targets remain durably tracked in pending_discoveries.
- Streams Korean progress logs in real time via WorkLogger.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import time
from typing import Any, Callable, Optional, Sequence

from logistics_core.channel_reads import ReadResult
from logistics_core.identifiers import WorkKind

from .allocator import IdentifierAllocator, SessionRecord, WorkAllocation
from .db import OperationsDB
from .order_store import OrderDocumentStore
from .schema import utc_now_iso
from .work_log import WorkLogger, status_label_ko


@dataclass(frozen=True)
class SyncOutcome:
    account_code: str
    session: SessionRecord
    work: WorkAllocation
    status: str  # 'SUCCESS' | 'PARTIAL' | 'FAILED'
    stream_name: str
    orders_inserted: int
    orders_updated: int
    orders_unchanged: int
    failed_attempts: int
    issues: tuple[str, ...] = ()
    prior_open_sessions: tuple[str, ...] = ()
    prior_pending_count: int = 0
    resolved_prior_discoveries: int = 0
    remaining_pending_discoveries: int = 0
    first_normal_sync_recorded: bool = False
    observed_order_ids: tuple[str, ...] = ()
    newer_observed_order_ids: tuple[str, ...] = ()
    failed_detail_order_ids: tuple[str, ...] = ()
    observed_delivery_keys: tuple[str, ...] = ()
    verified_delivery_keys: tuple[str, ...] = ()
    verified_order_delivery_pairs: tuple[tuple[str, str], ...] = ()
    scope_complete: bool = True


def _extract_delivery_keys_from_doc(channel_prefix: str, ext_id: str, doc: dict[str, Any]) -> list[str]:
    """F09: Extract actual delivery identifiers (shipmentBoxId / productOrderId) from a normalized order doc."""
    keys: list[str] = []
    if channel_prefix in ("CP", "ST", "CF"):
        ships = doc.get("shipments")
        if isinstance(ships, list) and ships:
            for s in ships:
                if isinstance(s, dict) and s.get("shipmentBoxId") is not None:
                    val = str(s["shipmentBoxId"]).strip()
                    if val:
                        keys.append(val)
        elif doc.get("shipmentBoxId") is not None:
            val = str(doc["shipmentBoxId"]).strip()
            if val:
                keys.append(val)
    elif channel_prefix == "NV":
        pos = doc.get("productOrders")
        if isinstance(pos, list) and pos:
            for p in pos:
                if isinstance(p, dict) and p.get("productOrderId") is not None:
                    val = str(p["productOrderId"]).strip()
                    if val:
                        keys.append(val)
        elif isinstance(doc.get("productOrder"), dict) and doc["productOrder"].get("productOrderId") is not None:
            val = str(doc["productOrder"]["productOrderId"]).strip()
            if val:
                keys.append(val)
        elif doc.get("productOrderId") is not None:
            val = str(doc["productOrderId"]).strip()
            if val:
                keys.append(val)
    if not keys and ext_id:
        keys.append(ext_id)
    return keys


def _cf_verified_delivery_keys_for_doc(
    doc: dict[str, Any],
    read_result: ReadResult,
) -> list[str]:
    """R2-P1-04 / R2-P1-06: Per-shipment close-sufficiency check for Cafe24 complete order snapshots.

    A sibling shipment with UNKNOWN_STAT_* or missing line ID is held/unverified without blocking
    independently valid sibling shipments; duplicate `orderItemCode` across shipments disqualifies
    every shipment carrying that duplicated code.
    """
    if any(
        iss in (
            "MISSING_LINE_ID",
            "MISSING_ITEMS",
            "INVALID_RESPONSE_SHAPE",
            "EMPTY_ORDER_DETAIL",
            "RECEIVER_SHIPPING_CODE_MISMATCH",
            "SHOP_NO_MISMATCH",
            "ORDER_ID_MISMATCH",
            "PAGE_LIMIT_EXCEEDED",
        )
        or iss.startswith(("API_", "HTTP_", "JSON_", "TRANSPORT_", "AUTH_"))
        for iss in read_result.issues
    ):
        return []
    ships_raw = doc.get("shipments")
    if isinstance(ships_raw, list) and ships_raw:
        ships = [s for s in ships_raw if isinstance(s, dict)]
    else:
        ships = [doc]

    # R2-P1-04 / R3-P1-04: Detect orderItemCode duplicated across shipments (incl. terminated items!)
    code_to_dkeys: dict[str, set[str]] = {}
    code_counts_all: dict[str, int] = {}
    for shp in ships:
        dkey = str(shp.get("shipmentBoxId") or shp.get("shippingCode") or "").strip()
        for it in (shp.get("orderItems") or ()):
            if not isinstance(it, dict):
                continue
            oic = str(it.get("orderItemCode") or "").strip()
            if oic:
                code_to_dkeys.setdefault(oic, set()).add(dkey)
                code_counts_all[oic] = code_counts_all.get(oic, 0) + 1
    dup_cross_oics = {c for c, dks in code_to_dkeys.items() if len(dks) > 1} | {
        c for c, cnt in code_counts_all.items() if cnt > 1
    }

    verified: list[str] = []
    for shp in ships:
        if shp.get("_cf_shipment_issues"):
            continue
        dkey = str(shp.get("shipmentBoxId") or shp.get("shippingCode") or "").strip()
        if not dkey:
            continue
        st = str(shp.get("status") or "").strip().upper()
        if not st or st.startswith("UNKNOWN_STAT_") or st == "MIXED_STATUS_HOLD":
            continue
        items = shp.get("orderItems")
        if not isinstance(items, list) or len(items) == 0:
            continue
        seen_local: set[str] = set()
        shp_ok = True
        for it in items:
            if not isinstance(it, dict):
                shp_ok = False
                break
            ist = str(it.get("itemStatus") or "").strip().upper()
            oic = str(it.get("orderItemCode") or "").strip()
            if oic and oic in dup_cross_oics:
                shp_ok = False
                break
            if ist in ("CANCELED", "RETURNED", "EXCHANGED"):
                continue
            qty_raw = it.get("shippingCount", it.get("quantity", 0))
            try:
                qty = int(qty_raw)
            except Exception:
                qty = 0
            if not oic or oic in seen_local or qty <= 0:
                shp_ok = False
                break
            seen_local.add(oic)
        if shp_ok:
            verified.append(dkey)
    return verified


def _is_close_sufficient_delivery(
    channel_prefix: str,
    raw_row: dict[str, Any],
    read_result: ReadResult,
) -> bool:
    """F09: Distinguish mere delivery-ID observation from close-sufficient fresh delivery details.

    A fresh read is close-sufficient ONLY when it contains a valid status AND complete
    item composition (SKU/item identifier + positive quantity), with no item-completeness issues.
    """
    if any(
        iss in (
            "MISSING_LINE_ID",
            "MISSING_ITEMS",
            "INVALID_RESPONSE_SHAPE",
            "EMPTY_ORDER_DETAIL",
            "RECEIVER_SHIPPING_CODE_MISMATCH",
            "SHOP_NO_MISMATCH",
            "ORDER_ID_MISMATCH",
            "PAGE_LIMIT_EXCEEDED",
        )
        or iss.startswith(("API_", "HTTP_", "JSON_", "TRANSPORT_", "AUTH_"))
        for iss in read_result.issues
    ):
        return False

    if channel_prefix == "CF":
        return bool(_cf_verified_delivery_keys_for_doc(raw_row, read_result))

    if channel_prefix == "ST":
        st = str(raw_row.get("status") or "").strip().upper()
        if not st or st.startswith("UNKNOWN_STAT_") or st == "MIXED_STATUS_HOLD":
            return False
        items = raw_row.get("orderItems")
        if not isinstance(items, list) or len(items) == 0:
            return False
        req_stream = ""
        if read_result.attempts:
            req_stream = str(getattr(read_result.attempts[0].request, "stream", "") or "")
        is_status_only_stream = req_stream == "ST_ORDER_STATUS"
        for it in items:
            if not isinstance(it, dict):
                return False
            if is_status_only_stream:
                has_sku = bool(str(it.get("prdNo") or "").strip() and str(it.get("ordPrdSeq") or "").strip())
            else:
                has_sku = any(
                    str(it.get(k) or "").strip()
                    for k in ("sellerStockCd", "sellerPrdCd")
                )
            qty_raw = it.get("shippingCount", it.get("quantity", 0))
            try:
                qty = int(qty_raw)
            except Exception:
                qty = 0
            if not has_sku or qty <= 0:
                return False
        return True

    if channel_prefix == "CP":
        st = str(raw_row.get("status") or "").strip()
        if not st:
            return False
        items = raw_row.get("orderItems")
        if not isinstance(items, list) or len(items) == 0:
            return False
        for it in items:
            if not isinstance(it, dict):
                return False
            has_sku = any(
                str(it.get(k) or "").strip()
                for k in ("externalVendorSkuCode", "vendorItemId", "sellerProductItemId", "sellerProductItemName", "vendorItemName")
            )
            qty_raw = it.get("shippingCount", it.get("orderCount", it.get("quantity", 0)))
            try:
                qty = int(qty_raw)
            except Exception:
                qty = 0
            if not has_sku or qty <= 0:
                return False
        return True

    if channel_prefix == "NV":
        po = raw_row.get("productOrder") if isinstance(raw_row.get("productOrder"), dict) else raw_row
        st = str(po.get("productOrderStatus") or "").strip()
        if not st:
            # NV_CHANGED only carries lastChangedType without full productOrderStatus/items
            return False
        has_sku = any(
            str(po.get(k) or "").strip()
            for k in ("sellerProductCode", "productId", "itemNo", "productName", "optionManageCode")
        )
        qty_raw = po.get("quantity", po.get("shippingCount", 0))
        try:
            qty = int(qty_raw)
        except Exception:
            qty = 0
        return has_sku and qty > 0

    return True


def _extract_request_range(read_result: ReadResult) -> Optional[dict[str, str]]:
    """F13: Extract the queried time/date range from ReadResult's request params."""
    for att in read_result.attempts:
        p = dict(att.request.params)
        if "lastChangedFrom" in p and "lastChangedTo" in p:
            return {"start": str(p["lastChangedFrom"]), "end": str(p["lastChangedTo"])}
        if "from" in p and "to" in p:
            return {"start": str(p["from"]), "end": str(p["to"])}
        if "createdAtFrom" in p and "createdAtTo" in p:
            return {"start": str(p["createdAtFrom"])[:10], "end": str(p["createdAtTo"])[:10]}
        if "start_date" in p and "end_date" in p:
            return {"start": str(p["start_date"])[:10], "end": str(p["end_date"])[:10]}
    return None


def _range_covered_by(target: dict[str, str], cover: dict[str, str]) -> bool:
    """F13: Return True iff `cover` completely spans `target` (supports ISO datetime or YYYY-MM-DD)."""
    ts, te = str(target.get("start") or ""), str(target.get("end") or "")
    cs, ce = str(cover.get("start") or ""), str(cover.get("end") or "")
    if not (ts and te and cs and ce):
        return False
    if ts == cs and te == ce:
        return True
    try:
        if len(ts) == 10 and len(cs) == 10:
            return date.fromisoformat(cs) <= date.fromisoformat(ts) and date.fromisoformat(te) <= date.fromisoformat(ce)
        dt_ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        dt_te = datetime.fromisoformat(te.replace("Z", "+00:00"))
        dt_cs = datetime.fromisoformat(cs.replace("Z", "+00:00"))
        dt_ce = datetime.fromisoformat(ce.replace("Z", "+00:00"))
        return dt_cs <= dt_ts and dt_te <= dt_ce
    except Exception:
        return False


def _reconcile_pending_ranges(
    prior_pending: Sequence[dict[str, str]],
    failed_ranges: Sequence[dict[str, str]],
    succeeded_ranges: Sequence[dict[str, str]],
    *,
    max_cutoff_iso: Optional[str] = None,
) -> list[dict[str, str]]:
    """F13: Keep all unrecovered prior/new failed ranges until explicitly covered by a succeeded read."""
    failed_keys = {(str(r.get("start")), str(r.get("end"))) for r in failed_ranges}
    candidates: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for r in list(prior_pending) + list(failed_ranges):
        k = (str(r.get("start") or ""), str(r.get("end") or ""))
        if not (k[0] and k[1]) or k in seen:
            continue
        seen.add(k)
        candidates.append({"start": k[0], "end": k[1]})

    cutoff_dt = _parse_cursor_ts(max_cutoff_iso) if max_cutoff_iso else None
    remaining: list[dict[str, str]] = []
    for cand in candidates:
        ck = (cand["start"], cand["end"])
        if ck in failed_keys:
            remaining.append(cand)
            continue
        if cutoff_dt is not None:
            cs_dt = _parse_cursor_ts(cand["start"])
            if cs_dt is not None and cs_dt >= cutoff_dt:
                continue
        if any(_range_covered_by(cand, succ) for succ in succeeded_ranges):
            continue
        remaining.append(cand)
    return remaining


def _parse_cursor_ts(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        if len(s) == 10:
            # Date-only Coupang/Cafe24 range end -> end of that KST day
            return datetime.fromisoformat(f"{s}T23:59:59+09:00")
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        # R2-P2-03: Normalize naive timestamps to KST so aware/naive comparisons never raise TypeError
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone(timedelta(hours=9)))
        return dt
    except Exception:
        return None


def _resolve_stream_checkpoint_cursor(
    *,
    prior_cursor: Optional[str],
    prior_max_end: Optional[str],
    succeeded_ranges: Sequence[dict[str, str]],
    fallback_cutoff: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    """F13: Compute (stream_checkpoint_cursor, updated_max_succeeded_end) bounded by actual succeeded reads.

    Never advances a stream's checkpoint past what that stream actually queried and succeeded on
    (e.g., recovering a past failed chunk at 12:00 when latest succeeded end was 10:00 MUST advance
    only to 10:00, never 12:00).
    """
    fallback_dt = _parse_cursor_ts(fallback_cutoff)
    candidates: list[tuple[datetime, str]] = []
    for raw in (prior_cursor, prior_max_end):
        dt = _parse_cursor_ts(raw)
        if dt is not None and raw:
            if fallback_dt is not None and dt > fallback_dt:
                continue
            candidates.append((dt, str(raw)))
    for rng in succeeded_ranges:
        end_raw = str(rng.get("end") or "").strip()
        if not end_raw:
            continue
        if len(end_raw) == 10:
            # Coupang date-only range: if end matches fallback_cutoff's date, use exact fallback_cutoff
            if fallback_cutoff and fallback_cutoff[:10] == end_raw and fallback_dt is not None:
                candidates.append((fallback_dt, str(fallback_cutoff)))
            else:
                dt = _parse_cursor_ts(end_raw)
                if dt is not None:
                    candidates.append((dt, f"{end_raw}T23:59:59+09:00"))
        else:
            dt = _parse_cursor_ts(end_raw)
            if dt is not None:
                candidates.append((dt, end_raw))

    if not candidates:
        return fallback_cutoff, prior_max_end

    # Pick the true chronological maximum among actually succeeded reads (never exceeding fallback_cutoff if given)
    best_dt, _best_str = max(candidates, key=lambda item: item[0])
    if fallback_dt is not None and best_dt >= fallback_dt and fallback_cutoff is not None:
        return fallback_cutoff, fallback_cutoff
    best_iso = best_dt.isoformat()
    return best_iso, best_iso


def _extract_orders_from_read_result(
    read_result: ReadResult,
    *,
    channel_prefix: str,
) -> tuple[list[tuple[str, dict[str, Any], Optional[str], Optional[str], bool]], list[dict[str, Any]]]:
    """Extract normalized (external_order_id, order_doc, observed_at_utc, status) from ReadResult RAM bodies.

    Returns (extracted_orders, orderless_envelopes_or_errors).
    Works with CoupangReads, NaverReads, and DummiFyle synthetic API responses.
    Preserves multiple shipmentBoxId entries under the same orderId in `shipments` (D06/C01).
    """
    orders: list[tuple[str, dict[str, Any], Optional[str], Optional[str], bool]] = []
    envelopes: list[dict[str, Any]] = []

    for idx, att in enumerate(read_result.attempts):
        if att.error is not None or att.response is None:
            err_env: dict[str, Any] = {
                "attempt_index": idx,
                "stream": att.request.stream,
                "error": att.error or "NO_RESPONSE",
                "status": att.response.status if att.response else None,
            }
            # P1-D: Preserve full raw JSON business payload on failed/rejected parse attempts (D01/D08)
            if att.response is not None and att.response.body:
                try:
                    raw_err_body = json.loads(att.response.body.decode("utf-8"))
                    if isinstance(raw_err_body, (dict, list)):
                        err_env["raw_payload"] = raw_err_body
                except Exception:
                    pass
            envelopes.append(err_env)
            continue

        obs_ts = att.response.received_at.isoformat()
        try:
            body = json.loads(att.response.body.decode("utf-8"))
        except Exception as exc:
            envelopes.append(
                {
                    "attempt_index": idx,
                    "stream": att.request.stream,
                    "error": f"JSON_DECODE_ERROR:{exc}",
                    "status": att.response.status,
                }
            )
            continue

        if not isinstance(body, dict):
            envelopes.append(
                {
                    "attempt_index": idx,
                    "stream": att.request.stream,
                    "raw_type": type(body).__name__,
                }
            )
            continue

        rows: list[Any] = []
        excluded_top_keys: set[str] = set()
        excluded_data_keys: set[str] = set()
        data = body.get("data")
        if isinstance(data, list):
            rows = data
            excluded_top_keys.add("data")
        elif isinstance(data, dict):
            for list_key in ("contents", "lastChangeStatuses", "orders", "items"):
                if isinstance(data.get(list_key), list):
                    rows = data[list_key]
                    excluded_data_keys.add(list_key)
                    break
            if not rows and ("orderId" in data or "shipmentBoxId" in data or "productOrderId" in data):
                rows = [data]
                excluded_top_keys.add("data")
        elif isinstance(body.get("items"), list):
            rows = body["items"]
            excluded_top_keys.add("items")
        elif isinstance(body.get("orders"), list):
            rows = body["orders"]
            excluded_top_keys.add("orders")

        # F16: Exclude ONLY extracted order-row key(s) and preserve all other fields (including arrays)
        meta_keys: dict[str, Any] = {}
        for k, v in body.items():
            if k in excluded_top_keys:
                continue
            if k == "data" and isinstance(v, dict) and excluded_data_keys:
                rem_data = {dk: dv for dk, dv in v.items() if dk not in excluded_data_keys}
                if rem_data:
                    meta_keys["data"] = rem_data
            else:
                meta_keys[k] = v

        unattributed_rows: list[Any] = []
        for row in rows:
            if not isinstance(row, dict):
                unattributed_rows.append(row)
                continue
            # Naver NV_CONDITIONAL (/pay-order/seller/product-orders) wraps order/productOrder inside `content`
            if isinstance(row.get("content"), dict) and (
                "productOrder" in row["content"] or "order" in row["content"]
            ):
                unwrapped = dict(row["content"])
                for top_k, top_v in row.items():
                    if top_k != "content" and top_k not in unwrapped:
                        unwrapped[top_k] = top_v
                row = unwrapped
            ext_id = (
                row.get("orderId")
                or row.get("order_id")
                or (row.get("order", {}) or {}).get("orderId")
                or row.get("productOrderId")
                or row.get("product_order_id")
                or row.get("shipmentBoxId")
            )
            if ext_id is None:
                unattributed_rows.append(row)
                continue
            ext_id_str = str(ext_id).strip()
            if not ext_id_str:
                unattributed_rows.append(row)
                continue

            if channel_prefix == "CF" and row.get("_cf_complete_snapshot") is True:
                # P0-04: Cafe24 does not bump payment_date/order_date when market_cancel_request or item
                # composition changes; use max(updatedAt, response.received_at) as source_observed_at_utc
                # while keeping doc["updatedAt"] deterministic so identical re-ingests remain UNCHANGED.
                cand_ts = (
                    row.get("updated_at")
                    or row.get("updatedAt")
                    or row.get("paidAt")
                    or row.get("orderedAt")
                )
                row_obs_ts = obs_ts
                if cand_ts and obs_ts:
                    dt_c = _parse_cursor_ts(str(cand_ts))
                    dt_o = _parse_cursor_ts(str(obs_ts))
                    if dt_c is not None and dt_o is not None and dt_c > dt_o:
                        # P1-02: Always persist timezone-aware ISO timestamp (KST) so order_store never treats naive KST as UTC
                        row_obs_ts = dt_c.isoformat()
                elif cand_ts and not obs_ts:
                    dt_c = _parse_cursor_ts(str(cand_ts))
                    row_obs_ts = dt_c.isoformat() if dt_c is not None else str(cand_ts)
            else:
                row_obs_ts = (
                    row.get("updated_at")
                    or row.get("updatedAt")
                    or row.get("modifiedAt")
                    or row.get("lastChangedDate")
                    or row.get("paidAt")
                    or row.get("orderedAt")
                    or row.get("createdAt")
                    or obs_ts
                )
            status_val = (
                row.get("status")
                or row.get("productOrderStatus")
                or row.get("lastChangedType")
                or (row.get("productOrder", {}) or {}).get("productOrderStatus")
                or row.get("receiptStatus")
                or row.get("receiptType")
            )

            # If a row represents one shipmentBoxId under an orderId (Coupang), wrap it into `shipments`
            # so multiple shipmentBoxIds under the same orderId merge cleanly without overwriting.
            po_nested = row.get("productOrder") if isinstance(row.get("productOrder"), dict) else None
            po_id = (
                row.get("productOrderId")
                or row.get("product_order_id")
                or (po_nested.get("productOrderId") if po_nested is not None else None)
            )
            parent_order_id = (
                row.get("orderId")
                or row.get("order_id")
                or (row.get("order", {}) or {}).get("orderId")
            )

            if "shipmentBoxId" in row and ("orderId" in row or "order_id" in row) and "shipments" not in row:
                doc: dict[str, Any] = {
                    "orderId": row.get("orderId", row.get("order_id")),
                    "status": status_val,
                    "shipments": [dict(row)],
                }
                for top_k in ("orderedAt", "paidAt", "receiverName", "receiverPhone", "receiverSafeNumber", "receiverAddress", "receiverPostCode"):
                    if top_k in row:
                        doc[top_k] = row[top_k]
            elif po_id is not None and parent_order_id is not None and "productOrders" not in row:
                # F04: Naver multiple productOrderIds sharing the same parent orderId MUST be merged
                # into `productOrders` keyed by `productOrderId` so no product order is lost!
                if po_nested is not None:
                    po_entry = dict(po_nested)
                    po_entry.setdefault("productOrderId", po_id)
                    for sib_k, sib_v in row.items():
                        if sib_k not in ("order", "productOrder"):
                            po_entry[sib_k] = sib_v
                    doc = {
                        "orderId": parent_order_id,
                        "status": status_val,
                        "productOrders": [po_entry],
                    }
                    if isinstance(row.get("order"), dict):
                        doc["order"] = dict(row["order"])
                else:
                    po_entry = dict(row)
                    po_entry.setdefault("productOrderId", po_id)
                    doc = {
                        "orderId": parent_order_id,
                        "status": status_val,
                        "productOrders": [po_entry],
                    }
                    for top_k in ("orderedAt", "paidAt", "paymentDate", "buyerName", "buyerPhone"):
                        if top_k in row:
                            doc[top_k] = row[top_k]
            elif (
                ("receiptId" in row or "receiptType" in row or "receiptStatus" in row)
                and "shipmentBoxId" not in row
                and "shipments" not in row
            ):
                doc = {
                    "orderId": parent_order_id or ext_id,
                    "claims": [dict(row)],
                }
            else:
                doc = row

            is_sufficient = _is_close_sufficient_delivery(channel_prefix, row, read_result)
            orders.append(
                (
                    ext_id_str,
                    doc,
                    str(row_obs_ts) if row_obs_ts is not None else obs_ts,
                    str(status_val) if status_val is not None else None,
                    is_sufficient,
                )
            )

        # F16: Save all non-order metadata AND any unattributed rows from the array into api_business_results
        if meta_keys or unattributed_rows:
            env_entry: dict[str, Any] = {
                "attempt_index": idx,
                "stream": att.request.stream,
                "http_status": att.response.status,
            }
            if meta_keys:
                env_entry["meta"] = meta_keys
            if unattributed_rows:
                env_entry["unattributed_rows"] = unattributed_rows
            envelopes.append(env_entry)

    return orders, envelopes


class ChannelSyncService:
    """CP1-b Day Start & Q query orchestration service."""

    def __init__(
        self,
        db: OperationsDB,
        allocator: IdentifierAllocator,
        order_store: OrderDocumentStore,
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.db = db
        self.allocator = allocator
        self.order_store = order_store
        self.logger = logger or WorkLogger()

    def _get_account_info(self, account_code: str) -> tuple[int, str]:
        with self.db.read_connection() as conn:
            row = conn.execute(
                """
                SELECT a.account_id, c.channel_prefix
                FROM accounts a JOIN channels c ON a.channel_id = c.channel_id
                WHERE a.account_code = ?
                """,
                (account_code,),
            ).fetchone()
            if row is None:
                raise ValueError(f"UNKNOWN_ACCOUNT_CODE:{account_code}")
            return int(row["account_id"]), str(row["channel_prefix"])

    def _find_prior_open_sessions(self, account_id: int, work_date: date) -> list[str]:
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT s.session_code
                FROM sessions s
                JOIN business_days b ON s.business_day_id = b.business_day_id
                WHERE s.account_id = ? AND s.status = 'OPEN' AND b.work_date < ?
                ORDER BY b.work_date
                """,
                (account_id, work_date.isoformat()),
            ).fetchall()
            return [str(r["session_code"]) for r in rows]

    def _mark_first_normal_sync_if_unset(self, session_id: int, work_id: int) -> bool:
        def _op(conn) -> bool:
            row = conn.execute(
                "SELECT first_normal_sync_at_utc FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is not None and row["first_normal_sync_at_utc"] is not None:
                return False
            now = utc_now_iso()
            conn.execute(
                """
                UPDATE sessions
                SET first_normal_sync_at_utc = ?, first_normal_sync_work_id = ?, updated_at_utc = ?
                WHERE session_id = ?
                """,
                (now, work_id, now, session_id),
            )
            return True

        return self.db.execute_write_with_retry(_op).value

    def _apply_read_result(
        self,
        *,
        account_id: int,
        account_code: str,
        channel_prefix: str,
        session: SessionRecord,
        work: WorkAllocation,
        stream_name: str,
        read_result: ReadResult,
        required_scope: Optional[dict[str, Any]],
        checkpoint_cursor: Optional[str],
        mark_day_start_sync: bool,
        prior_open_sessions: tuple[str, ...] = (),
        prior_pending_count: int = 0,
    ) -> SyncOutcome:
        failed_attempts = 0
        for att in read_result.attempts:
            _, req_code = self.allocator.allocate_request(
                work.execution_code,
                att.request.stream,
                request_scope={
                    "method": att.request.method,
                    "params": list(att.request.params),
                    "ids_count": len(att.request.ids),
                },
            )
            _, att_code = self.allocator.allocate_http_attempt(req_code)
            if att.error is not None:
                failed_attempts += 1
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=account_code,
                    work_code=work.work_code,
                    execution_code=work.execution_code,
                    request_code=req_code,
                    message_ko=f"[{account_code}] 조회 요청 실패 ({att.request.stream}: {att.error})",
                    next_action_ko="동일 업무 재개로 실패 범위만 다시 조회하세요.",
                    details={"attempt_code": att_code, "error": att.error},
                )

        extracted_orders, envelopes = _extract_orders_from_read_result(
            read_result, channel_prefix=channel_prefix
        )

        for env in envelopes:
            kind = "ERROR" if "error" in env else "ENVELOPE"
            self.order_store.record_api_business_result(
                account_id,
                stream_name,
                kind,
                env,
                work_id=work.work_id,
                attempt_exec_id=work.attempt_exec_id,
                scope=required_scope,
            )

        if read_result.missing_ids:
            self.order_store.record_pending_discoveries(
                account_id,
                stream_name,
                "external_id",
                read_result.missing_ids,
                source_op=stream_name,
                work_id=work.work_id,
            )

        inserted = 0
        updated = 0
        unchanged = 0
        observed_keys: set[str] = set()
        newer_observed_keys: set[str] = set()
        failed_detail_oids: set[str] = set()
        observed_dkeys: set[str] = set()
        verified_dkeys: set[str] = set()
        verified_pairs: set[tuple[str, str]] = set()
        for att in read_result.attempts:
            if att.error is not None or att.response is None or att.response.status >= 400:
                for rid_id in att.request.ids:
                    if str(rid_id).strip():
                        failed_detail_oids.add(str(rid_id).strip())
        with self.db.keep_open():
            for ext_id, doc, obs_ts, status_val, is_sufficient in extracted_orders:
                res = self.order_store.upsert_order(
                    account_id,
                    ext_id,
                    doc,
                    source_op=stream_name,
                    source_observed_at_utc=obs_ts,
                    work_id=work.work_id,
                    order_status=status_val,
                )
                observed_keys.add(ext_id)
                if res.value.incoming_is_newer:
                    newer_observed_keys.add(ext_id)
                dks = _extract_delivery_keys_from_doc(channel_prefix, ext_id, doc)
                observed_dkeys.update(dks)
                if res.value.incoming_is_newer:
                    ver_dks_set = (
                        set(_cf_verified_delivery_keys_for_doc(doc, read_result))
                        if (is_sufficient and channel_prefix == "CF")
                        else (set(dks) if is_sufficient else set())
                    )
                    # R3-P1-02: Revoke earlier verification if a newer observation for this order/delivery is NOT sufficient!
                    for dk in dks:
                        if dk in ver_dks_set:
                            verified_pairs.add((ext_id, dk))
                        else:
                            verified_pairs.discard((ext_id, dk))
                    if channel_prefix == "CF" and doc.get("_cf_complete_snapshot") is True:
                        dks_set = set(dks)
                        for pair_oid, pair_dk in list(verified_pairs):
                            if pair_oid == ext_id and pair_dk not in dks_set:
                                verified_pairs.discard((pair_oid, pair_dk))
                    verified_dkeys = {dk for _oid, dk in verified_pairs}
                if res.value.action == "INSERTED":
                    inserted += 1
                elif res.value.action == "UPDATED":
                    updated += 1
                else:
                    unchanged += 1

        resolved_prior = 0
        open_discoveries = self.order_store.list_pending_discoveries(account_id)
        for disc in open_discoveries:
            if disc["external_key"] in observed_keys:
                self.order_store.mark_discovery_applied(
                    account_id,
                    disc["stream_name"],
                    disc["external_key_type"],
                    disc["external_key"],
                )
                resolved_prior += 1

        remaining_pending = len(self.order_store.list_pending_discoveries(account_id))

        if read_result.collection_complete:
            status = "SUCCESS"
            cp_status = "OK"
        elif extracted_orders and (failed_attempts > 0 or read_result.issues or read_result.missing_ids):
            status = "PARTIAL"
            cp_status = "PARTIAL"
        else:
            status = "FAILED"
            cp_status = "FAILED"

        self.order_store.update_checkpoint(
            account_id,
            stream_name,
            status=cp_status,
            required_scope=required_scope,
            checkpoint_cursor=checkpoint_cursor,
            work_id=work.work_id,
        )

        first_sync_recorded = False
        if mark_day_start_sync and status == "SUCCESS":
            first_sync_recorded = self._mark_first_normal_sync_if_unset(
                session.session_id, work.work_id
            )

        err_summary = "; ".join(read_result.issues) if read_result.issues else (
            f"failed_attempts={failed_attempts}" if failed_attempts else None
        )
        self.allocator.finish_execution(work.execution_code, status, error_summary=err_summary)

        if status == "SUCCESS":
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="SUMMARY",
                account_code=account_code,
                work_code=work.work_code,
                execution_code=work.execution_code,
                message_ko=(
                    f"[{account_code}] {work.work_code} 완료 — "
                    f"신규 {inserted}건, 갱신 {updated}건, 변동없음 {unchanged}건"
                    + (f" (이전 미반영 {resolved_prior}건 해소)" if resolved_prior else "")
                ),
            )
        else:
            self.logger.emit(
                level="ERROR" if status == "FAILED" else "WARNING",
                category="IMPORTANT_NOTICE",
                phase="SUMMARY",
                account_code=account_code,
                work_code=work.work_code,
                execution_code=work.execution_code,
                message_ko=(
                    f"[{account_code}] {work.work_code} 주문조회 {status_label_ko(status)} — "
                    f"정상 반영 {inserted + updated + unchanged}건, 실패 요청 {failed_attempts}건, "
                    f"남은 미반영 발견 {remaining_pending}건 (체크포인트 미전진)"
                ),
                next_action_ko="네트워크·권한 확인 후 동일 업무 코드로 재개해 주세요.",
            )

        return SyncOutcome(
            account_code=account_code,
            session=session,
            work=work,
            status=status,
            stream_name=stream_name,
            orders_inserted=inserted,
            orders_updated=updated,
            orders_unchanged=unchanged,
            failed_attempts=failed_attempts,
            issues=read_result.issues,
            prior_open_sessions=prior_open_sessions,
            prior_pending_count=prior_pending_count,
            resolved_prior_discoveries=resolved_prior,
            remaining_pending_discoveries=remaining_pending,
            first_normal_sync_recorded=first_sync_recorded,
            observed_order_ids=tuple(sorted(observed_keys)),
            newer_observed_order_ids=tuple(sorted(newer_observed_keys)),
            failed_detail_order_ids=tuple(sorted(failed_detail_oids)),
            observed_delivery_keys=tuple(sorted(observed_dkeys)),
            verified_delivery_keys=tuple(sorted(verified_dkeys)),
            verified_order_delivery_pairs=tuple(sorted(verified_pairs)),
        )

    def day_start(
        self,
        account_code: str,
        work_date: date,
        *,
        stream_name: str,
        reader_fn: Callable[[], ReadResult],
        required_scope: Optional[dict[str, Any]] = None,
        checkpoint_cursor: Optional[str] = None,
        batch_run_id: Optional[int] = None,
    ) -> SyncOutcome:
        """Run Day Start for an account on work_date (S02, S04, S05)."""
        account_id, channel_prefix = self._get_account_info(account_code)
        prior_open = tuple(self._find_prior_open_sessions(account_id, work_date))
        prior_pending = self.order_store.list_pending_discoveries(account_id)

        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="DAY_START",
            account_code=account_code,
            message_ko=f"[{account_code}] {work_date.isoformat()} Day Start 시작",
        )
        if prior_open or prior_pending:
            self.logger.emit(
                level="INFO",
                category="IMPORTANT_NOTICE",
                phase="CARRYOVER",
                account_code=account_code,
                message_ko=(
                    f"[{account_code}] 이전 미종료 세션 {len(prior_open)}건 / 미반영 발견 {len(prior_pending)}건 확인 — "
                    "오늘 정상 주문과 분리하여 대사 진행"
                ),
                details={"prior_open_sessions": list(prior_open), "prior_pending": len(prior_pending)},
            )

        session = self.allocator.open_or_get_session(account_code, work_date)
        work = self.allocator.allocate_work(
            account_code, work_date, WorkKind.Q, session_id=session.session_id, batch_run_id=batch_run_id
        )

        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="QUERY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=f"[{account_code}] {work.work_code} 최초 주문 조회 실행 중 ({stream_name})",
        )
        read_result = reader_fn()
        return self._apply_read_result(
            account_id=account_id,
            account_code=account_code,
            channel_prefix=channel_prefix,
            session=session,
            work=work,
            stream_name=stream_name,
            read_result=read_result,
            required_scope=required_scope,
            checkpoint_cursor=checkpoint_cursor,
            mark_day_start_sync=True,
            prior_open_sessions=prior_open,
            prior_pending_count=len(prior_pending),
        )

    def run_query_q(
        self,
        account_code: str,
        work_date: date,
        *,
        stream_name: str,
        reader_fn: Callable[[], ReadResult],
        required_scope: Optional[dict[str, Any]] = None,
        checkpoint_cursor: Optional[str] = None,
        batch_run_id: Optional[int] = None,
    ) -> SyncOutcome:
        """Run an additional repeatable Q query on an existing/open session (Q01, S06)."""
        account_id, channel_prefix = self._get_account_info(account_code)
        session = self.allocator.open_or_get_session(account_code, work_date)
        work = self.allocator.allocate_work(
            account_code, work_date, WorkKind.Q, session_id=session.session_id, batch_run_id=batch_run_id
        )
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="QUERY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=f"[{account_code}] {work.work_code} 추가 조회 실행 중 ({stream_name})",
        )
        read_result = reader_fn()
        return self._apply_read_result(
            account_id=account_id,
            account_code=account_code,
            channel_prefix=channel_prefix,
            session=session,
            work=work,
            stream_name=stream_name,
            read_result=read_result,
            required_scope=required_scope,
            checkpoint_cursor=checkpoint_cursor,
            mark_day_start_sync=False,
        )

    def resume_work_q(
        self,
        account_code: str,
        work_date: date,
        work_code: str,
        *,
        stream_name: str,
        reader_fn: Callable[[], ReadResult],
        required_scope: Optional[dict[str, Any]] = None,
        checkpoint_cursor: Optional[str] = None,
        mark_day_start_sync: bool = False,
    ) -> SyncOutcome:
        """Resume a failed/partial Q under the SAME work_code with incremented E attempt (S09)."""
        account_id, channel_prefix = self._get_account_info(account_code)
        session = self.allocator.open_or_get_session(account_code, work_date)
        work = self.allocator.allocate_retry_execution(work_code)
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="QUERY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=f"[{account_code}] {work.execution_code} 실패 업무 재개 중 ({stream_name})",
        )
        read_result = reader_fn()
        return self._apply_read_result(
            account_id=account_id,
            account_code=account_code,
            channel_prefix=channel_prefix,
            session=session,
            work=work,
            stream_name=stream_name,
            read_result=read_result,
            required_scope=required_scope,
            checkpoint_cursor=checkpoint_cursor,
            mark_day_start_sync=mark_day_start_sync,
        )

    def run_multi_stream_sync(
        self,
        account_code: str,
        work_date: date,
        *,
        streams: Sequence[tuple[str, Callable[[], ReadResult]]],
        mark_day_start_sync: bool = False,
        batch_run_id: Optional[int] = None,
        existing_work: Optional[WorkAllocation] = None,
        finish_work: bool = True,
        checkpoint_cursor: Optional[str] = None,
        trace_consumer: Optional[Callable[[], dict[tuple[Any, ...], list[Any]]]] = None,
    ) -> SyncOutcome:
        """F15/F16/F13/F09: Execute a multi-stream sync under ONE work_code (or existing P/F work),
        recording every actual HTTP request/retry attempt (REQ/A01/A02...), preserving all non-order
        API envelopes/arrays, tracking delivery-level keys, and advancing each stream's checkpoint
        ONLY when every chunk of that stream succeeds."""
        if not streams:
            raise ValueError(f"EMPTY_SYNC_STREAMS:{account_code}")
        account_id, channel_prefix = self._get_account_info(account_code)
        prior_open = tuple(self._find_prior_open_sessions(account_id, work_date)) if mark_day_start_sync else ()
        prior_pending = self.order_store.list_pending_discoveries(account_id) if mark_day_start_sync else []

        session = self.allocator.open_or_get_session(account_code, work_date)
        if existing_work is not None:
            work = existing_work
        else:
            work = self.allocator.allocate_work(
                account_code, work_date, WorkKind.Q, session_id=session.session_id, batch_run_id=batch_run_id
            )

        started_mono = time.monotonic()
        self.logger.emit(
            level="INFO",
            category="GENERAL",
            phase="DAY_START" if mark_day_start_sync else "QUERY",
            account_code=account_code,
            work_code=work.work_code,
            execution_code=work.execution_code,
            message_ko=f"[{account_code}] {work.work_code} 조회 결과 DB 반영 시작 ({len(streams)}개 스트림)",
        )

        total_inserted = 0
        total_updated = 0
        total_unchanged = 0
        total_failed_attempts = 0
        all_issues: list[str] = []
        observed_keys: set[str] = set()
        newer_observed_keys: set[str] = set()
        failed_detail_oids: set[str] = set()
        observed_dkeys: set[str] = set()
        verified_dkeys: set[str] = set()
        verified_pairs: set[tuple[str, str]] = set()
        stream_statuses: list[str] = []
        stream_names: list[str] = []
        per_stream_chunk_statuses: dict[str, list[str]] = {}
        per_stream_failed_ranges: dict[str, list[dict[str, str]]] = {}
        per_stream_succeeded_ranges: dict[str, list[dict[str, str]]] = {}
        prior_cp_details = self.order_store.get_checkpoint_details(account_id)
        pending_traces: dict[tuple[Any, ...], list[Any]] = {}

        def _drain_traces() -> None:
            if trace_consumer is None:
                return
            drained = trace_consumer()
            for sig, q in drained.items():
                pending_traces.setdefault(sig, []).extend(q)

        _drain_traces()

        for stream_name, reader_fn in streams:
            stream_names.append(stream_name)
            read_result = reader_fn()
            _drain_traces()

            # F15: Record each actual HTTP request and ALL retry attempts (A01, A02, ...) under REQxxx
            failed_attempts = 0
            for att in read_result.attempts:
                req_id, req_code = self.allocator.allocate_request(
                    work.execution_code,
                    att.request.stream,
                    request_scope={
                        "stream": stream_name,
                        "method": att.request.method,
                        "params": list(att.request.params),
                        "ids_count": len(att.request.ids),
                    },
                )
                is_failed = att.error is not None or att.response is None or att.response.status >= 400
                if is_failed:
                    failed_attempts += 1
                    req_status = "FAILED"
                    for rid_id in att.request.ids:
                        if str(rid_id).strip():
                            failed_detail_oids.add(str(rid_id).strip())
                else:
                    req_status = "SUCCESS"

                sig = (att.request.stream, att.request.method, tuple(att.request.params), tuple(att.request.ids))
                trace_queue = pending_traces.get(sig)
                attempt_logs = trace_queue.pop(0) if trace_queue else ()

                if attempt_logs:
                    att_rows: list[tuple[int, str, Optional[int], Optional[str]]] = []
                    for rec in attempt_logs:
                        aid, _acode = self.allocator.allocate_http_attempt(req_code)
                        att_rows.append((aid, rec.outcome, rec.status_code, rec.error_code))
                else:
                    aid, _acode = self.allocator.allocate_http_attempt(req_code)
                    if is_failed:
                        http_st = att.response.status if att.response is not None else None
                        att_outcome = "RETRYABLE_ERROR" if (http_st is None or http_st >= 500 or http_st == 429) else "FATAL_ERROR"
                        att_rows = [(aid, att_outcome, http_st, att.error)]
                    else:
                        att_rows = [(aid, "SUCCESS", att.response.status, None)]

                def _mark_req_and_atts(
                    conn: Any,
                    rid: int = req_id,
                    rst: str = req_status,
                    rows_to_mark: list[tuple[int, str, Optional[int], Optional[str]]] = att_rows,
                ) -> None:
                    now = utc_now_iso()
                    conn.execute(
                        "UPDATE http_requests SET status = ?, updated_at_utc = ? WHERE request_id = ?",
                        (rst, now, rid),
                    )
                    for aid_i, aout_i, hst_i, aerr_i in rows_to_mark:
                        conn.execute(
                            """
                            UPDATE http_attempts
                            SET outcome = ?, http_status = ?, error_code = ?, finished_at_utc = ?
                            WHERE http_attempt_id = ?
                            """,
                            (aout_i, hst_i, aerr_i, now, aid_i),
                        )

                self.db.execute_write_with_retry(_mark_req_and_atts)

            total_failed_attempts += failed_attempts
            all_issues.extend(read_result.issues)

            extracted_orders, envelopes = _extract_orders_from_read_result(
                read_result, channel_prefix=channel_prefix
            )

            # F16: Preserve all non-order API envelopes & business results
            stream_rejected_oids: set[str] = set()
            for env in envelopes:
                kind = "ERROR" if "error" in env else "ENVELOPE"
                self.order_store.record_api_business_result(
                    account_id,
                    stream_name,
                    kind,
                    env,
                    work_id=work.work_id,
                    attempt_exec_id=work.attempt_exec_id,
                    scope={"stream": stream_name},
                )
                # P1-01: Track any order rejected structurally in list response envelopes (`rejected_orders`)
                meta_obj = env.get("meta") if isinstance(env, dict) else None
                rej_list = meta_obj.get("rejected_orders") if isinstance(meta_obj, dict) else None
                if isinstance(rej_list, list):
                    for rej in rej_list:
                        if isinstance(rej, dict) and isinstance(rej.get("rawOrder"), dict):
                            r_oid = str(rej["rawOrder"].get("order_id") or "").strip()
                            if r_oid:
                                stream_rejected_oids.add(r_oid)
            if stream_rejected_oids:
                failed_detail_oids.update(stream_rejected_oids)
                verified_pairs = {
                    (pair_oid, pair_dk)
                    for (pair_oid, pair_dk) in verified_pairs
                    if pair_oid not in stream_rejected_oids
                }
                verified_dkeys = {dk for _oid, dk in verified_pairs}

            if read_result.missing_ids:
                self.order_store.record_pending_discoveries(
                    account_id,
                    stream_name,
                    "external_id",
                    read_result.missing_ids,
                    source_op=stream_name,
                    work_id=work.work_id,
                )

            with self.db.keep_open():
                for ext_id, doc, obs_ts, status_val, is_sufficient in extracted_orders:
                    res = self.order_store.upsert_order(
                        account_id,
                        ext_id,
                        doc,
                        source_op=stream_name,
                        source_observed_at_utc=obs_ts,
                        work_id=work.work_id,
                        order_status=status_val,
                    )
                    observed_keys.add(ext_id)
                    if res.value.incoming_is_newer:
                        newer_observed_keys.add(ext_id)
                    dks = _extract_delivery_keys_from_doc(channel_prefix, ext_id, doc)
                    observed_dkeys.update(dks)
                    if res.value.incoming_is_newer:
                        ver_dks_set = (
                            set(_cf_verified_delivery_keys_for_doc(doc, read_result))
                            if (is_sufficient and channel_prefix == "CF")
                            else (set(dks) if is_sufficient else set())
                        )
                        # R3-P1-02: Never let an earlier stream's verification survive a newer incomplete observation!
                        for _dk in dks:
                            if _dk in ver_dks_set:
                                verified_pairs.add((ext_id, _dk))
                            else:
                                verified_pairs.discard((ext_id, _dk))
                        if channel_prefix == "CF" and doc.get("_cf_complete_snapshot") is True:
                            dks_set = set(dks)
                            for pair_oid, pair_dk in list(verified_pairs):
                                if pair_oid == ext_id and pair_dk not in dks_set:
                                    verified_pairs.discard((pair_oid, pair_dk))
                        verified_dkeys = {dk for _oid, dk in verified_pairs}
                    if res.value.action == "INSERTED":
                        total_inserted += 1
                    elif res.value.action == "UPDATED":
                        total_updated += 1
                    else:
                        total_unchanged += 1

            if read_result.collection_complete:
                st_status, cp_status = "SUCCESS", "OK"
            elif extracted_orders and (failed_attempts > 0 or read_result.issues or read_result.missing_ids):
                st_status, cp_status = "PARTIAL", "PARTIAL"
            else:
                st_status, cp_status = "FAILED", "FAILED"
            stream_statuses.append(st_status)
            per_stream_chunk_statuses.setdefault(stream_name, []).append(cp_status)
            chunk_rng = _extract_request_range(read_result)
            if chunk_rng is not None:
                if cp_status == "OK":
                    per_stream_succeeded_ranges.setdefault(stream_name, []).append(chunk_rng)
                else:
                    per_stream_failed_ranges.setdefault(stream_name, []).append(chunk_rng)

        # F13: Reconcile per-stream pending_failed_ranges; advance checkpoint ONLY when all chunks AND
        # all previously unrecovered failed ranges for that stream are resolved.
        has_unrecovered_pending = False
        for s_name, chunk_statuses in per_stream_chunk_statuses.items():
            prior_info = prior_cp_details.get(s_name) or {}
            prior_pending_rngs = prior_info.get("pending_failed_ranges") or []
            prior_scope = prior_info.get("required_scope") or {}
            succ_rngs = per_stream_succeeded_ranges.get(s_name, ())
            remaining_pending_rngs = _reconcile_pending_ranges(
                prior_pending_rngs,
                per_stream_failed_ranges.get(s_name, ()),
                succ_rngs,
                max_cutoff_iso=checkpoint_cursor,
            )
            stream_cursor, max_succeeded_end = _resolve_stream_checkpoint_cursor(
                prior_cursor=prior_info.get("checkpoint_cursor"),
                prior_max_end=prior_scope.get("max_succeeded_end"),
                succeeded_ranges=succ_rngs,
                fallback_cutoff=checkpoint_cursor,
            )
            uniq = set(chunk_statuses)
            if remaining_pending_rngs:
                has_unrecovered_pending = True
                final_cp_status = "FAILED" if uniq == {"FAILED"} else "PARTIAL"
            elif uniq == {"OK"}:
                final_cp_status = "OK"
            elif uniq == {"FAILED"}:
                final_cp_status = "FAILED"
            else:
                final_cp_status = "PARTIAL"
            self.order_store.update_checkpoint(
                account_id,
                s_name,
                status=final_cp_status,
                required_scope={
                    "stream": s_name,
                    "chunks": len(chunk_statuses),
                    "pending_failed_ranges": remaining_pending_rngs,
                    "max_succeeded_end": max_succeeded_end,
                },
                checkpoint_cursor=stream_cursor,
                work_id=work.work_id,
            )

        resolved_prior = 0
        for disc in self.order_store.list_pending_discoveries(account_id):
            ext_k = str(disc["external_key"])
            is_detail_disc = "DETAIL" in str(disc["stream_name"]).upper()
            if (is_detail_disc and ext_k in verified_dkeys) or (
                not is_detail_disc and (ext_k in verified_dkeys or ext_k in observed_keys)
            ):
                self.order_store.mark_discovery_applied(
                    account_id,
                    disc["stream_name"],
                    disc["external_key_type"],
                    disc["external_key"],
                )
                resolved_prior += 1
        remaining_pending = len(self.order_store.list_pending_discoveries(account_id))

        # F13: Distinguish executed stream success from full account required-scope completion
        after_cp_details = self.order_store.get_checkpoint_details(account_id)
        any_account_pending_ranges = any(
            bool(d.get("pending_failed_ranges")) for d in after_cp_details.values()
        )
        scope_complete = (
            set(stream_statuses) == {"SUCCESS"}
            and not has_unrecovered_pending
            and not any_account_pending_ranges
            and remaining_pending == 0
        )

        if set(stream_statuses) == {"FAILED"}:
            agg_status = "FAILED"
        elif scope_complete:
            agg_status = "SUCCESS"
        else:
            agg_status = "PARTIAL"

        first_sync_recorded = False
        if mark_day_start_sync and agg_status == "SUCCESS":
            first_sync_recorded = self._mark_first_normal_sync_if_unset(session.session_id, work.work_id)

        elapsed_s = time.monotonic() - started_mono
        total_reflected = total_inserted + total_updated + total_unchanged
        if finish_work:
            err_summary = "; ".join(all_issues) if all_issues else (
                f"failed_attempts={total_failed_attempts}" if total_failed_attempts else None
            )
            self.allocator.finish_execution(work.execution_code, agg_status, error_summary=err_summary)
            if agg_status == "SUCCESS":
                self.logger.emit(
                    level="INFO",
                    category="GENERAL",
                    phase="SUMMARY",
                    account_code=account_code,
                    work_code=work.work_code,
                    execution_code=work.execution_code,
                    message_ko=(
                        f"[{account_code}] {work.work_code} DB 반영 완료 — "
                        f"신규 {total_inserted}건, 갱신 {total_updated}건, 변동없음 {total_unchanged}건 "
                        f"(소요 {elapsed_s:.1f}초)"
                        + (f" · 미반영 {resolved_prior}건 해소" if resolved_prior else "")
                    ),
                )
            else:
                self.logger.emit(
                    level="ERROR" if agg_status == "FAILED" else "WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="SUMMARY",
                    account_code=account_code,
                    work_code=work.work_code,
                    execution_code=work.execution_code,
                    message_ko=(
                        f"[{account_code}] {work.work_code} 주문조회 {status_label_ko(agg_status)} — "
                        f"정상 반영 {total_reflected}건, 실패 요청 {total_failed_attempts}건, "
                        f"미반영 발견 {remaining_pending}건 (소요 {elapsed_s:.1f}초)"
                    ),
                    next_action_ko="후속 조회(Q)를 실행하면 미완료 실패 구간 및 미반영 주문을 자동 복구합니다.",
                    details={
                        "status": agg_status,
                        "failed_attempts": total_failed_attempts,
                        "remaining_pending": remaining_pending,
                        "auto_recoverable": True,
                    },
                )
        else:
            self.logger.emit(
                level="INFO" if agg_status == "SUCCESS" else "WARNING",
                category="GENERAL" if agg_status == "SUCCESS" else "IMPORTANT_NOTICE",
                phase="STORAGE",
                account_code=account_code,
                work_code=work.work_code,
                execution_code=work.execution_code,
                message_ko=f"[{account_code}] {work.work_code} 최신 상태 DB 반영 완료 ({total_reflected}건, 소요 {elapsed_s:.1f}초)",
            )

        return SyncOutcome(
            account_code=account_code,
            session=session,
            work=work,
            status=agg_status,
            stream_name=",".join(stream_names),
            orders_inserted=total_inserted,
            orders_updated=total_updated,
            orders_unchanged=total_unchanged,
            failed_attempts=total_failed_attempts,
            issues=tuple(all_issues),
            prior_open_sessions=prior_open,
            prior_pending_count=len(prior_pending),
            resolved_prior_discoveries=resolved_prior,
            remaining_pending_discoveries=remaining_pending,
            first_normal_sync_recorded=first_sync_recorded,
            observed_order_ids=tuple(sorted(observed_keys)),
            newer_observed_order_ids=tuple(sorted(newer_observed_keys)),
            failed_detail_order_ids=tuple(sorted(failed_detail_oids)),
            observed_delivery_keys=tuple(sorted(observed_dkeys)),
            verified_delivery_keys=tuple(sorted(verified_dkeys)),
            verified_order_delivery_pairs=tuple(sorted(verified_pairs)),
            scope_complete=scope_complete,
        )
