"""CP1-c/d Exact Product Mapping & Packing Planner.

Directly reuses logistics_core.product_packing.plan_delivery and read-only
ProductMasterRepository.read_codes (M01~M20, C06, C10).

- Zero writes to ProductMaster (read-only).
- Exact raw code matching (no strip/case-fold/leading-zero normalization, M03).
- CP uses externalVendorSkuCode; NV uses optionManageCode, falling back to
  sellerProductCode ONLY when optionManageCode is actually missing (None or "") (M02).
- Emits A08 Korean guidance (raw value, field, cause, correction location) on errors (M04).
- Delivery-scoped hold: one broken/held delivery never blocks other valid deliveries (M20).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from logistics_core.product_master import MasterSnapshot, ProductMasterRepository
from logistics_core.product_packing import DeliveryPlan, plan_delivery

ELIGIBLE_CP_STATUSES = frozenset({"ACCEPT", "INSTRUCT"})
ELIGIBLE_NV_STATUSES = frozenset({"PAYED", "PAID", "PREPARING", "PRODUCT_PREPARE"})
ELIGIBLE_ST_STATUSES = frozenset({"PAYED", "PREPARING", "202", "301"})
ELIGIBLE_CF_STATUSES = frozenset({"PAYED", "PREPARING", "N10", "N20"})
EXCLUDED_STATUSES = frozenset(
    {
        "PAYMENT_WAITING",
        "UNPAID",
        "CANCEL",
        "CANCELED",
        "CANCELLED",
        "CANCELED_BY_NOPAYMENT",
        "CANCEL_DONE",
        "RETURN",
        "RETURNED",
        "RETURN_DONE",
        "RETURNS_COMPLETED",
        "EXCHANGED",
        "EXCHANGE_DONE",
        "PURCHASE_DECIDED",
        "CLAIM_ONLY_EXCLUDED",
        "DEPARTURE",
        "DELIVERING",
        "FINAL_DELIVERY",
        "SHIPPED",
        "DELIVERED",
    }
)
ACTIVE_CLAIM_STATUSES = frozenset(
    {
        "CLAIM_REQUEST",
        "CANCEL_REQUEST",
        "CANCELING",
        "REQUESTED",
        "RETURN_REQUEST",
        "EXCHANGE_REQUEST",
        "RELEASE_STOP_UNCHECKED",
        "RETURNS_UNCHECKED",
        "VENDOR_WAREHOUSE_CONFIRM",
        "REQUEST_COUPANG_CHECK",
        "CLAIM_TARGET_AMBIGUOUS",
        "CLAIM_QTY_UNVERIFIED",
    }
)
COMPLETED_CLAIM_STATUSES = frozenset(
    {
        "RETURNS_COMPLETED",
        "CANCEL",
        "CANCELED",
        "CANCELLED",
        "RETURN",
        "RETURNED",
        "CANCEL_DONE",
        "RETURN_DONE",
        "EXCHANGE_DONE",
    }
)


@dataclass(frozen=True)
class MappingIssue:
    account_code: str
    external_order_id: str
    delivery_key: str
    field_name: str
    raw_value: Optional[str]
    reason_code: str
    guidance_ko: str


@dataclass(frozen=True)
class PlannedDelivery:
    account_code: str
    external_order_id: str
    delivery_key: str
    status: str  # 'PLANNED' | 'HELD' | 'EXCLUDED'
    plan: Optional[DeliveryPlan] = None
    issues: tuple[MappingIssue, ...] = ()
    hold_reason: Optional[str] = None
    bundled_order_ids: tuple[str, ...] = ()
    frozen_line_qtys: tuple[tuple[str, int], ...] = ()


def extract_exact_sku_code(
    channel_prefix: str,
    item: dict[str, Any],
) -> tuple[Optional[str], str]:
    """Extract raw exact SKU code without ANY normalization (M02, M03).

    Returns (raw_code_or_none, source_field_name).
    """
    if channel_prefix == "CP":
        val = item.get("externalVendorSkuCode")
        if val is None or val == "":
            return None, "externalVendorSkuCode"
        return (val if isinstance(val, str) else str(val)), "externalVendorSkuCode"

    if channel_prefix == "NV":
        opt = item.get("optionManageCode")
        # Fallback to sellerProductCode ONLY when optionManageCode is actually missing (None or "")
        if opt is not None and opt != "":
            return (opt if isinstance(opt, str) else str(opt)), "optionManageCode"
        seller = item.get("sellerProductCode")
        if seller is None or seller == "":
            return None, "optionManageCode/sellerProductCode"
        return (seller if isinstance(seller, str) else str(seller)), "sellerProductCode"

    if channel_prefix == "CF":
        mk = str(item.get("marketId") or item.get("market_id") or "").strip().lower()
        is_external_market = bool(mk and mk not in ("self", "cafe24_own"))
        field_order = (
            ("custom_variant_code", "market_custom_variant_code", "custom_product_code")
            if is_external_market
            else ("custom_variant_code", "custom_product_code", "market_custom_variant_code")
        )
        for fname in field_order:
            val = item.get(fname)
            if val is not None and val != "":
                return (val if isinstance(val, str) else str(val)), fname
        return None, "custom_variant_code/custom_product_code/market_custom_variant_code"

    if channel_prefix == "ST":
        stock = item.get("sellerStockCd")
        # Fallback to sellerPrdCd ONLY when sellerStockCd is actually missing (None or "")
        if stock is not None and stock != "":
            return (stock if isinstance(stock, str) else str(stock)), "sellerStockCd"
        prd = item.get("sellerPrdCd")
        if prd is None or prd == "":
            return None, "sellerStockCd/sellerPrdCd"
        return (prd if isinstance(prd, str) else str(prd)), "sellerPrdCd"

    # Generic future channel fallback
    for fname in ("externalVendorSkuCode", "optionManageCode", "sellerProductCode", "skuCode"):
        val = item.get(fname)
        if val is not None and val != "":
            return (val if isinstance(val, str) else str(val)), fname
    return None, "skuCode"


def _a08_guidance(field_name: str, raw_value: Optional[str], reason_code: str) -> str:
    shown = repr(raw_value) if raw_value is not None else "없음(결측)"
    if reason_code == "MISSING_SKU_CODE":
        return (
            f"필드 `{field_name}` 값이 비어 있습니다(원문: {shown}). "
            "쇼핑몰 상품 설정에서 판매자 상품코드/옵션관리코드를 입력한 뒤 다시 조회하세요."
        )
    if reason_code in ("NOT_FOUND", "CODE_NOT_IN_SNAPSHOT"):
        return (
            f"필드 `{field_name}` 원문 {shown} 이(가) ProductMaster에 등록되어 있지 않습니다 "
            "(공백·대소문자·기호·선행 0까지 정확 일치 필요). 상품관리에서 코드를 등록하거나 확인하세요."
        )
    if reason_code == "INACTIVE":
        return (
            f"필드 `{field_name}` 원문 {shown} 은(는) 비활성 코드입니다. "
            "상품관리에서 현재 활성 코드 또는 동일 구성 별칭 여부를 확인하세요."
        )
    if reason_code in ("SIZE_LIMIT_EXCEEDED", "WEIGHT_LIMIT_EXCEEDED"):
        return (
            f"배송 포장 규격이 운송사 한도를 초과했습니다({reason_code}). "
            "상품관리의 수량별 포장 규격/중량 또는 분리 출고 여부를 확인하세요."
        )
    return (
        f"필드 `{field_name}` 원문 {shown} 처리 중 보류({reason_code}). "
        "상품관리 기준정보 및 주문 상세를 확인하세요."
    )


def _parse_obs_ts_utc(raw: Any) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_item_qty(item: dict[str, Any]) -> int:
    for k in ("shippingCount", "quantity", "qty", "orderCount"):
        v = item.get(k)
        if v is not None:
            try:
                return int(v)
            except (TypeError, ValueError):
                pass
    return 0


def _reconcile_coupang_shipment_claims(
    dkey: str,
    shp: dict[str, Any],
    all_shipments: list[dict[str, Any]],
    claims: list[dict[str, Any]],
    base_items: list[dict[str, Any]],
) -> tuple[Optional[str], list[dict[str, Any]], Optional[str]]:
    """R12-F04: Shipment-scoped Coupang claim reconciliation & effective remaining quantity.

    Returns (override_status_or_None, adjusted_items, hold_claim_code_or_None).
    - Independent sibling shipments NOT referenced by a claim stay completely unaffected.
    - In-progress / unconfirmed claims hold ONLY the affected shipment.
    - Completed cancel/return claims deduct verified `cancelCount` per item; if remaining qty == 0
      the shipment becomes EXCLUDED ('CANCELED'); if remaining qty cannot be verified, ONLY that
      shipment is held ('CLAIM_QTY_UNVERIFIED').
    """
    shp_vids = {
        str(it.get("vendorItemId")).strip()
        for it in base_items
        if isinstance(it, dict) and it.get("vendorItemId") not in (None, "")
    }
    # Map vendorItemId -> set of shipmentBoxIds across all shipments in this order
    vid_to_shipments: dict[str, set[str]] = {}
    for other in all_shipments:
        odk = str(
            other.get("shipmentBoxId")
            or other.get("productOrderId")
            or other.get("shipment_id")
            or ""
        )
        for it in (other.get("orderItems") or other.get("items") or []):
            if isinstance(it, dict) and it.get("vendorItemId") not in (None, ""):
                vid_to_shipments.setdefault(str(it["vendorItemId"]).strip(), set()).add(odk)

    seen_receipt_ids: set[str] = set()
    cancelled_by_vid: dict[str, int] = {}
    cancelled_by_sku: dict[str, int] = {}
    cancelled_unkeyed_total = 0
    has_completed_claim_for_shp = False

    for c in claims:
        rid = c.get("receiptId")
        if rid is not None:
            rid_s = str(rid)
            if rid_s in seen_receipt_ids:
                continue
            seen_receipt_ids.add(rid_s)

        c_st = str(c.get("receiptStatus") or c.get("receiptType") or c.get("status") or "").strip().upper()
        r_items = [ri for ri in (c.get("returnItems") or []) if isinstance(ri, dict)]

        # Determine whether this claim targets THIS shipment (`dkey`)
        matched_ris: list[dict[str, Any]] = []
        if r_items:
            any_has_box = any(ri.get("shipmentBoxId") not in (None, "") for ri in r_items)
            if any_has_box:
                matched_ris = [ri for ri in r_items if str(ri.get("shipmentBoxId") or "").strip() == dkey]
                if not matched_ris:
                    # Explicitly belongs to another sibling shipment -> untouched
                    continue
            else:
                # Match by vendorItemId
                for ri in r_items:
                    vid = str(ri.get("vendorItemId") or "").strip()
                    if vid and vid in shp_vids:
                        if len(vid_to_shipments.get(vid, set())) > 1:
                            return None, base_items, "CLAIM_TARGET_AMBIGUOUS"
                        matched_ris.append(ri)
                if not matched_ris:
                    # Does not match any item in this shipment
                    if any(str(ri.get("vendorItemId") or "").strip() for ri in r_items):
                        continue
                    if len(all_shipments) > 1:
                        return None, base_items, "CLAIM_TARGET_AMBIGUOUS"
                    matched_ris = list(r_items)
        else:
            # No returnItems: only unambiguous if order has a single shipment
            if len(all_shipments) > 1:
                return None, base_items, "CLAIM_TARGET_AMBIGUOUS"

        # Claim applies to THIS shipment
        if c_st not in COMPLETED_CLAIM_STATUSES:
            return None, base_items, (c_st or "CANCEL_REQUEST")

        # Completed cancel/return claim -> verify & accumulate cancelled quantities
        has_completed_claim_for_shp = True
        if not matched_ris:
            return None, base_items, "CLAIM_QTY_UNVERIFIED"
        for ri in matched_ris:
            raw_cq = ri.get("cancelCount")
            if raw_cq is None:
                raw_cq = ri.get("returnCount")
            if raw_cq is None:
                raw_cq = ri.get("quantity")
            try:
                cq = int(raw_cq) if raw_cq is not None else 0
            except (TypeError, ValueError):
                cq = 0
            if cq <= 0:
                return None, base_items, "CLAIM_QTY_UNVERIFIED"
            vid = str(ri.get("vendorItemId") or "").strip()
            sku = str(ri.get("externalVendorSkuCode") or "").strip()
            if vid:
                cancelled_by_vid[vid] = cancelled_by_vid.get(vid, 0) + cq
            elif sku:
                cancelled_by_sku[sku] = cancelled_by_sku.get(sku, 0) + cq
            elif len(base_items) == 1:
                cancelled_unkeyed_total += cq
            else:
                return None, base_items, "CLAIM_QTY_UNVERIFIED"

    if not has_completed_claim_for_shp:
        return None, base_items, None

    # Compute effective remaining quantities for each orderItem
    adjusted: list[dict[str, Any]] = []
    matched_any_deduction = False
    for it in base_items:
        if not isinstance(it, dict):
            continue
        orig_qty = _extract_item_qty(it)
        vid = str(it.get("vendorItemId") or "").strip()
        sku = str(it.get("externalVendorSkuCode") or "").strip()
        deduct = 0
        if vid and vid in cancelled_by_vid:
            deduct = cancelled_by_vid.pop(vid)
            matched_any_deduction = True
        elif sku and sku in cancelled_by_sku:
            deduct = cancelled_by_sku.pop(sku)
            matched_any_deduction = True
        elif cancelled_unkeyed_total > 0 and len(base_items) == 1:
            deduct = cancelled_unkeyed_total
            cancelled_unkeyed_total = 0
            matched_any_deduction = True
        try:
            item_cancel = int(it.get("cancelCount", it.get("canceledQty", 0)) or 0)
        except (TypeError, ValueError):
            item_cancel = 0
        # R12-F04: Reconcile order-detail cancelCount and claim cancelCount without double-deducting
        effective_cancel = max(max(0, item_cancel), deduct)
        rem = orig_qty - effective_cancel
        if rem > 0:
            new_it = dict(it)
            if "shippingCount" in new_it:
                new_it["shippingCount"] = rem
            if "quantity" in new_it:
                new_it["quantity"] = rem
            if "shippingCount" not in new_it and "quantity" not in new_it:
                new_it["shippingCount"] = rem
            if "cancelCount" in new_it:
                new_it["cancelCount"] = 0
            if "canceledQty" in new_it:
                new_it["canceledQty"] = 0
            adjusted.append(new_it)

    # If any cancelled item could not be matched to an orderItem, hold rather than guess
    if not matched_any_deduction or cancelled_by_vid or cancelled_by_sku:
        return None, base_items, "CLAIM_QTY_UNVERIFIED"

    if not adjusted:
        return "CANCELED", [], None
    return None, adjusted, None


def _reconcile_st_shipment_claims(
    dkey: str,
    all_shipments: list[dict[str, Any]],
    claims: list[dict[str, Any]],
    base_items: list[dict[str, Any]],
) -> tuple[Optional[str], list[dict[str, Any]], Optional[str]]:
    """Shipment-scoped 11st (ST) claim reconciliation with withdrawal precedence (C06/C07).

    - Resolves `(claimFamily, claimSeq)` precedence: WITHDRAW > DONE > REQ regardless of arrival order.
    - Matches claims to THIS shipment strictly by `dlvNo` (`shipmentBoxId`) or `ordPrdSeq`.
    - Independent sibling shipments are never blocked.
    - Active claims hold ONLY the affected shipment; completed cancels deduct verified `cancelCount`
      per `ordPrdSeq` (0 remaining -> EXCLUDED `CANCELED`).
    """
    shp_seqs = {
        str(it.get("ordPrdSeq")).strip()
        for it in base_items
        if isinstance(it, dict) and str(it.get("ordPrdSeq") or "").strip()
    }
    seq_to_shipments: dict[str, set[str]] = {}
    for other in all_shipments:
        odk = str(other.get("shipmentBoxId") or other.get("dlvNo") or "").strip()
        for it in (other.get("orderItems") or other.get("items") or []):
            if isinstance(it, dict):
                s_val = str(it.get("ordPrdSeq") or "").strip()
                if s_val:
                    seq_to_shipments.setdefault(s_val, set()).add(odk)

    # Collapse per (claimFamily, claimSeq) using stage precedence: WITHDRAW(3) > DONE(2) > REQ(1)
    stage_rank = {"REQ": 1, "DONE": 2, "WITHDRAW": 3}
    effective_by_seq: dict[tuple[str, str], dict[str, Any]] = {}
    passthrough: list[dict[str, Any]] = []
    for c in claims:
        fam = str(c.get("claimFamily") or c.get("receiptType") or "").strip().upper()
        cseq = str(c.get("claimSeq") or "").strip()
        stage = str(c.get("claimStage") or "").strip().upper()
        if fam and cseq and stage in stage_rank:
            key = (fam, cseq)
            prev = effective_by_seq.get(key)
            if prev is None or stage_rank[stage] >= stage_rank[str(prev.get("claimStage") or "").upper()]:
                effective_by_seq[key] = c
        else:
            passthrough.append(c)

    resolved_claims = [*effective_by_seq.values(), *passthrough]
    cancelled_by_seq: dict[str, int] = {}
    cancelled_unkeyed_total = 0
    has_completed_claim = False

    for c in resolved_claims:
        stage = str(c.get("claimStage") or "").strip().upper()
        c_st = str(c.get("receiptStatus") or c.get("claimStatus") or "").strip().upper()
        if stage == "WITHDRAW" or c_st.endswith("_WITHDRAWN"):
            continue

        r_items = [ri for ri in (c.get("returnItems") or []) if isinstance(ri, dict)]
        matched_ris: list[dict[str, Any]] = []
        if r_items:
            any_has_dlv = any(str(ri.get("shipmentBoxId") or "").strip() for ri in r_items)
            if any_has_dlv:
                matched_ris = [ri for ri in r_items if str(ri.get("shipmentBoxId") or "").strip() == dkey]
                if not matched_ris:
                    continue
            else:
                for ri in r_items:
                    oseq = str(ri.get("ordPrdSeq") or "").strip()
                    if oseq and oseq in shp_seqs:
                        if len(seq_to_shipments.get(oseq, set())) > 1:
                            return None, base_items, "CLAIM_TARGET_AMBIGUOUS"
                        matched_ris.append(ri)
                if not matched_ris:
                    if any(str(ri.get("ordPrdSeq") or "").strip() for ri in r_items):
                        continue
                    if len(all_shipments) > 1:
                        return None, base_items, "CLAIM_TARGET_AMBIGUOUS"
                    matched_ris = list(r_items)
        else:
            cdlv = str(c.get("claimDlvNo") or "").strip()
            if cdlv:
                if cdlv != dkey:
                    continue
            elif len(all_shipments) > 1:
                return None, base_items, "CLAIM_TARGET_AMBIGUOUS"

        if c_st not in COMPLETED_CLAIM_STATUSES:
            return None, base_items, (c_st or "CANCEL_REQUEST")

        has_completed_claim = True
        if not matched_ris:
            return None, base_items, "CLAIM_QTY_UNVERIFIED"
        for ri in matched_ris:
            try:
                cq = int(ri.get("cancelCount") or 0)
            except (TypeError, ValueError):
                cq = 0
            if cq <= 0:
                return None, base_items, "CLAIM_QTY_UNVERIFIED"
            oseq = str(ri.get("ordPrdSeq") or "").strip()
            if oseq:
                cancelled_by_seq[oseq] = cancelled_by_seq.get(oseq, 0) + cq
            elif len(base_items) == 1:
                cancelled_unkeyed_total += cq
            else:
                return None, base_items, "CLAIM_QTY_UNVERIFIED"

    if not has_completed_claim:
        return None, base_items, None

    adjusted: list[dict[str, Any]] = []
    matched_any = False
    for it in base_items:
        if not isinstance(it, dict):
            continue
        orig_qty = _extract_item_qty(it)
        oseq = str(it.get("ordPrdSeq") or "").strip()
        deduct = 0
        if oseq and oseq in cancelled_by_seq:
            deduct = cancelled_by_seq.pop(oseq)
            matched_any = True
        elif cancelled_unkeyed_total > 0 and len(base_items) == 1:
            deduct = cancelled_unkeyed_total
            cancelled_unkeyed_total = 0
            matched_any = True
        rem = orig_qty - deduct
        if rem > 0:
            new_it = dict(it)
            if "shippingCount" in new_it:
                new_it["shippingCount"] = rem
            if "quantity" in new_it:
                new_it["quantity"] = rem
            if "shippingCount" not in new_it and "quantity" not in new_it:
                new_it["shippingCount"] = rem
            # Track reconciled cancelled qty so F-07 ordCnQty check knows this deduction is verified
            new_it["_st_reconciled_cancel_qty"] = int(new_it.get("_st_reconciled_cancel_qty") or 0) + deduct
            adjusted.append(new_it)

    if not matched_any or cancelled_by_seq:
        return None, base_items, "CLAIM_QTY_UNVERIFIED"
    if not adjusted:
        return "CANCELED", [], None
    return None, adjusted, None


def _apply_st_item_safety_checks(
    external_order_id: str,
    st: str,
    clm: Optional[str],
    items: list[dict[str, Any]],
) -> tuple[str, Optional[str], list[dict[str, Any]]]:
    """F-07: Enforce per-item status aggregation (including incompatible/unknown statuses) and unexplained `ordCnQty > 0` hold."""
    eff_st = st
    eff_clm = clm
    active_items: list[dict[str, Any]] = []
    saw_canceled_line = False
    saw_open_line = False
    saw_incompat_line = False
    for raw_it in items:
        if not isinstance(raw_it, dict):
            continue
        it = dict(raw_it)
        it.setdefault("ordNo", external_order_id)
        item_st = str(it.get("status") or "").strip().upper()
        if item_st.startswith("UNKNOWN_STAT_"):
            eff_st = item_st
            active_items.append(it)
            continue
        if item_st in ACTIVE_CLAIM_STATUSES or item_st == "REAPPROVAL_WAITING":
            eff_clm = eff_clm or item_st
            active_items.append(it)
            continue
        if item_st in ("CANCELED", "RETURNED"):
            saw_canceled_line = True
            continue
        if item_st in ("PAYED", "PREPARING"):
            saw_open_line = True
        elif item_st in ("PAYMENT_WAITING", "DELIVERING", "DELIVERED", "PURCHASE_DECIDED"):
            saw_incompat_line = True
        try:
            ord_cn_qty = int(it.get("ordCnQty") or 0)
        except (TypeError, ValueError):
            ord_cn_qty = 0
        reconciled_cn = int(it.get("_st_reconciled_cancel_qty") or 0)
        if ord_cn_qty > reconciled_cn:
            # Official ST-02-26 docs note ordCnQty includes pending cancel requests:
            # NEVER blindly deduct or ship; HOLD until confirmed claim stream reconciles it.
            eff_clm = eff_clm or "CLAIM_QTY_UNVERIFIED"
        active_items.append(it)

    if saw_open_line and saw_incompat_line and not eff_st.startswith("UNKNOWN_STAT_"):
        eff_st = "MIXED_STATUS_HOLD"
    elif saw_canceled_line and not active_items and eff_st not in EXCLUDED_STATUSES:
        eff_st = "CANCELED"
    return eff_st, eff_clm, active_items


def _apply_cf_item_safety_checks(
    external_order_id: str,
    st: str,
    clm_u: Optional[str],
    items: list[dict[str, Any]],
) -> tuple[str, Optional[str], list[dict[str, Any]]]:
    """Fail-closed per-item safety checks for Cafe24 (own mall + MarketPlus Gmarket/Auction)."""
    eff_st = st
    eff_clm = clm_u
    active_items: list[dict[str, Any]] = []
    saw_open_line = False
    saw_incompat_line = False
    saw_canceled_line = False

    for it in items:
        if not isinstance(it, dict):
            continue
        item_st = str(it.get("itemStatus") or "").strip().upper()
        item_clm = str(it.get("claimStatus") or "").strip().upper()
        if item_st.startswith("UNKNOWN_STAT_"):
            eff_st = item_st
            active_items.append(it)
            continue
        if item_st in ("CANCELED", "RETURNED", "EXCHANGED"):
            saw_canceled_line = True
            continue
        if item_clm and item_clm in ACTIVE_CLAIM_STATUSES:
            eff_clm = eff_clm or item_clm
            active_items.append(it)
            continue
        if str(it.get("marketCancelRequest") or "").strip().upper() in ("T", "Y", "TRUE", "1"):
            eff_clm = eff_clm or "CANCEL_REQUEST"
            active_items.append(it)
            continue
        raw_cq = it.get("claimQuantity")
        if raw_cq not in (None, "", 0, "0"):
            try:
                clm_qty = int(raw_cq)
            except (TypeError, ValueError):
                clm_qty = -1
            if clm_qty != 0:
                eff_clm = eff_clm or "CLAIM_QTY_UNVERIFIED"
                active_items.append(it)
                continue
        if item_st in ("PAYED", "PREPARING"):
            saw_open_line = True
        elif item_st in ("SHIPPING_STANDBY", "SHIPPING_HOLD", "PAYMENT_WAITING", "DELIVERING", "DELIVERED", "PURCHASE_DECIDED"):
            saw_incompat_line = True
        active_items.append(it)

    if saw_open_line and saw_incompat_line and not eff_st.startswith("UNKNOWN_STAT_"):
        eff_st = "MIXED_STATUS_HOLD"
    elif saw_canceled_line and not active_items and eff_st not in EXCLUDED_STATUSES:
        eff_st = "CANCELED"
    return eff_st, eff_clm, active_items


def compute_effective_line_qtys(items: Sequence[dict[str, Any]]) -> tuple[tuple[str, int], ...]:
    """N-02: Compute deterministic sorted `(line_key, effective_qty)` snapshot for post-freeze change detection."""
    totals: dict[str, int] = {}
    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        qty_raw = it.get("shippingCount")
        if qty_raw is None:
            qty_raw = it.get("quantity", it.get("qty", 0))
        cancel_raw = it.get("cancelCount", it.get("canceledQty", 0)) or 0
        try:
            eff_qty = int(qty_raw) - int(cancel_raw)
        except (TypeError, ValueError):
            eff_qty = 0
        if eff_qty <= 0:
            continue
        ord_no = str(it.get("ordNo") or "").strip()
        oseq = str(it.get("ordPrdSeq") or "").strip()
        prd_no = str(it.get("prdNo") or "").strip()
        if oseq:
            lkey = f"{ord_no}:{oseq}:{prd_no}" if ord_no else f"{oseq}:{prd_no}"
        else:
            lkey = str(
                it.get("orderItemCode")
                or it.get("productOrderId")
                or it.get("vendorItemId")
                or it.get("sequenceNo")
                or f"idx:{idx}"
            )
        totals[lkey] = totals.get(lkey, 0) + eff_qty
    return tuple(sorted(totals.items()))


def _extract_deliveries_from_order_doc(
    channel_prefix: str,
    external_order_id: str,
    doc: dict[str, Any],
) -> list[tuple[str, str, Optional[str], list[dict[str, Any]]]]:
    """Return list of (delivery_key, status, claim_status, items) from a unified order document."""
    out: list[tuple[str, str, Optional[str], list[dict[str, Any]]]] = []
    # Backward compatibility for pre-patch Naver NV_CONDITIONAL docs stored with nested `content.productOrder`
    if isinstance(doc.get("content"), dict) and isinstance(doc["content"].get("productOrder"), dict):
        po = doc["content"]["productOrder"]
        dkey = str(po.get("productOrderId") or doc.get("productOrderId") or external_order_id)
        st = str(po.get("productOrderStatus") or po.get("status") or "").strip().upper()
        clm = po.get("claimStatus") or po.get("claim_status") or doc["content"].get("claimStatus")
        out.append((dkey, st, str(clm).upper() if clm else None, [po]))
        return out
    shipments = doc.get("shipments")
    if isinstance(shipments, list) and shipments:
        valid_shipments = [s for s in shipments if isinstance(s, dict)]
        claims_raw = doc.get("claims")
        claims_list = [c for c in claims_raw if isinstance(c, dict)] if isinstance(claims_raw, list) else []
        for shp in valid_shipments:
            dkey = str(
                shp.get("shipmentBoxId")
                or shp.get("productOrderId")
                or shp.get("shipment_id")
                or external_order_id
            )
            st = str(shp.get("status") or doc.get("status") or "").upper()
            base_items = list(shp.get("orderItems") or shp.get("items") or [])
            shp_clm = shp.get("claimStatus") or shp.get("claim_status")
            if claims_list:
                if channel_prefix.upper() == "ST":
                    st_ov, adj_items, claim_hold = _reconcile_st_shipment_claims(
                        dkey, valid_shipments, claims_list, base_items
                    )
                else:
                    # R12-F04: Reconcile Coupang claims strictly per-shipment using returnItems
                    st_ov, adj_items, claim_hold = _reconcile_coupang_shipment_claims(
                        dkey, shp, valid_shipments, claims_list, base_items
                    )
                if st_ov is not None:
                    st = st_ov
                items = adj_items
                clm = shp_clm or claim_hold
            else:
                items = base_items
                # R2-P1-03: Cafe24 complete order snapshots track claims strictly per-shipment so a claim on
                # sibling shipment T never holds an independent normal sibling shipment S.
                clm = shp_clm if channel_prefix.upper() == "CF" else (shp_clm or doc.get("claimStatus"))
            clm_u = str(clm).upper() if clm else None
            if channel_prefix.upper() == "ST":
                st, clm_u, items = _apply_st_item_safety_checks(external_order_id, st, clm_u, items)
            elif channel_prefix.upper() == "CF":
                st, clm_u, items = _apply_cf_item_safety_checks(external_order_id, st, clm_u, items)
            out.append((dkey, st, clm_u, items))
        return out

    product_orders = doc.get("productOrders")
    if isinstance(product_orders, list) and product_orders:
        for po in product_orders:
            if not isinstance(po, dict):
                continue
            dkey = str(
                po.get("productOrderId")
                or po.get("product_order_id")
                or po.get("shipmentBoxId")
                or external_order_id
            )
            st = str(po.get("productOrderStatus") or po.get("status") or doc.get("status") or "").upper()
            clm = po.get("claimStatus") or po.get("claim_status") or doc.get("claimStatus")
            items = po.get("orderItems") or po.get("items") or [po]
            out.append((dkey, st, str(clm).upper() if clm else None, list(items)))
        return out

    # Coupang claim-only document (no shipments / no ordersheet status; e.g. CP_CLAIM_CANCEL / CP_CLAIM_RETURN)
    raw_st = str(doc.get("status") or doc.get("productOrderStatus") or "").strip().upper()
    if not raw_st and (
        doc.get("receiptType")
        or doc.get("receiptStatus")
        or (isinstance(doc.get("claims"), list) and len(doc.get("claims")) > 0)
    ):
        dkey = str(doc.get("productOrderId") or doc.get("shipmentBoxId") or external_order_id)
        claim_st = str(
            doc.get("receiptStatus")
            or doc.get("receiptType")
            or doc.get("claimStatus")
            or "CLAIM_ONLY_EXCLUDED"
        ).strip().upper()
        # Any claim-only doc without an active shipment is excluded from packing (not a held shipment)
        out.append((dkey, "CLAIM_ONLY_EXCLUDED", claim_st or None, []))
        return out

    # Single-delivery order shape (e.g. Naver productOrder)
    dkey = str(doc.get("productOrderId") or doc.get("shipmentBoxId") or external_order_id)
    st = raw_st
    clm = doc.get("claimStatus") or doc.get("claim_status")
    items = doc.get("orderItems") or doc.get("items") or [doc]
    out.append((dkey, st, str(clm).upper() if clm else None, list(items)))
    return out


def plan_deliveries_for_orders(
    *,
    account_code: str,
    channel_prefix: str,
    orders: Sequence[dict[str, Any]],
    master_repo: ProductMasterRepository,
    contract_id: int,
    already_frozen_delivery_keys: frozenset[str] = frozenset(),
) -> list[PlannedDelivery]:
    """Map exact SKUs via read-only ProductMaster and compute packing/freight plans per delivery.

    - Skips deliveries in `already_frozen_delivery_keys` to avoid double-counting frozen demand (C10).
    - Excludes unpaid/cancelled/shipped deliveries (C06, C08).
    - Holds deliveries with active pre-dispatch claims, missing/unregistered SKUs, or carrier limit
      overflows without blocking independent valid deliveries (C06, M17, M20).
    """
    candidates: list[tuple[str, str, list[dict[str, Any]]]] = []
    planned: list[PlannedDelivery] = []
    codes_to_lookup: list[str] = []

    # R12-F05: Deduplicate duplicate delivery_keys by trustworthy latest observed timestamp
    # (never let storage format override a newer terminal/cancelled observation).
    def _candidate_rank(
        row: dict[str, Any], doc: dict[str, Any], st: str, clm: Optional[str], items: list[dict[str, Any]]
    ) -> tuple[float, int, int, int]:
        obs_dt: Optional[datetime] = None
        for it in items:
            if isinstance(it, dict):
                for k in ("lastChangedDate", "updatedAt", "modifiedAt", "claimDate"):
                    dt_cand = _parse_obs_ts_utc(it.get(k))
                    if dt_cand is not None and (obs_dt is None or dt_cand > obs_dt):
                        obs_dt = dt_cand
        if obs_dt is None:
            for raw_ts in (
                row.get("source_observed_at_utc"),
                row.get("updated_at_utc"),
                doc.get("lastChangedDate"),
                doc.get("updatedAt"),
                doc.get("modifiedAt"),
            ):
                dt_cand = _parse_obs_ts_utc(raw_ts)
                if dt_cand is not None:
                    obs_dt = dt_cand
                    break
        ts_val = obs_dt.timestamp() if obs_dt is not None else float("-inf")
        # Tie-breakers ONLY when timestamps are equal or absent:
        # 1) safety-first: terminal/excluded or active claim wins over plain open status
        safety_prio = 1 if (st in EXCLUDED_STATUSES or (clm and clm in ACTIVE_CLAIM_STATUSES)) else 0
        # 2) canonical storage shape over legacy nested `content`
        is_canonical = 0 if (isinstance(doc, dict) and isinstance(doc.get("content"), dict)) else 1
        # 3) higher order_pk
        pk_val = int(row.get("order_pk") or 0)
        return (ts_val, safety_prio, is_canonical, pk_val)

    ch_u = channel_prefix.upper()
    if ch_u == "ST":
        # F-01: 11st allows multiple distinct `ordNo`s to share one physical `dlvNo` (bundle delivery).
        # Deduplicate per `(dlvNo, ordNo)` by rank, then merge ALL constituent orders for each `dlvNo`
        # so sibling order items and claims are NEVER silently dropped.
        best_by_dkey_ord: dict[tuple[str, str], tuple[tuple[float, int, int, int], str, str, Optional[str], list[dict[str, Any]]]] = {}
        dkey_to_oids: dict[str, list[str]] = {}
        dkey_order: list[str] = []
        for row in orders:
            ext_order_id = str(row["external_order_id"])
            doc = row["doc"]
            for dkey, st, clm, items in _extract_deliveries_from_order_doc(channel_prefix, ext_order_id, doc):
                rank = _candidate_rank(row, doc, st, clm, items)
                key2 = (dkey, ext_order_id)
                if dkey not in dkey_to_oids:
                    dkey_order.append(dkey)
                    dkey_to_oids[dkey] = []
                if ext_order_id not in dkey_to_oids[dkey]:
                    dkey_to_oids[dkey].append(ext_order_id)
                prev = best_by_dkey_ord.get(key2)
                if prev is None or rank > prev[0]:
                    best_by_dkey_ord[key2] = (rank, ext_order_id, st, clm, items)

        merged_entries: list[tuple[str, str, tuple[str, ...], str, Optional[str], list[dict[str, Any]]]] = []
        for dkey in dkey_order:
            oids = tuple(dkey_to_oids[dkey])
            parts = [best_by_dkey_ord[(dkey, oid)] for oid in oids]
            primary_oid = oids[0]
            if len(parts) == 1:
                _r, _oid, st, clm, items = parts[0]
                merged_entries.append((dkey, primary_oid, oids, st, clm, items))
            else:
                merged_items: list[dict[str, Any]] = []
                hold_clm: Optional[str] = None
                uneligible_st: Optional[str] = None
                open_statuses: list[str] = []
                excluded_statuses: list[str] = []
                for _r, _oid, p_st, p_clm, p_items in parts:
                    if p_clm and p_clm in ACTIVE_CLAIM_STATUSES:
                        hold_clm = hold_clm or p_clm
                    if p_st in EXCLUDED_STATUSES:
                        excluded_statuses.append(p_st)
                        continue
                    if p_st not in ELIGIBLE_ST_STATUSES:
                        uneligible_st = uneligible_st or p_st
                        continue
                    open_statuses.append(p_st)
                    if not p_items:
                        hold_clm = hold_clm or "CLAIM_QTY_UNVERIFIED"
                    merged_items.extend(p_items)
                if hold_clm is not None:
                    eff_st = open_statuses[0] if open_statuses else (uneligible_st or "PAYED")
                    merged_entries.append((dkey, primary_oid, oids, eff_st, hold_clm, merged_items))
                elif uneligible_st is not None:
                    merged_entries.append((dkey, primary_oid, oids, uneligible_st, None, merged_items))
                elif open_statuses and excluded_statuses:
                    # R3-04: Never let an open ordNo pass packing/confirm while a sibling ordNo sharing
                    # the same dlvNo is DELIVERED/DELIVERING/PAYMENT_WAITING/CANCELED!
                    merged_entries.append((dkey, primary_oid, oids, "MIXED_STATUS_HOLD", None, merged_items))
                elif not open_statuses:
                    merged_entries.append((dkey, primary_oid, oids, excluded_statuses[0] if excluded_statuses else "CANCELED", None, []))
                else:
                    merged_entries.append((dkey, primary_oid, oids, open_statuses[0], None, merged_items))
    else:
        best_by_dkey: dict[str, tuple[tuple[float, int, int, int], str, str, Optional[str], list[dict[str, Any]]]] = {}
        dkey_order = []
        for row in orders:
            ext_order_id = str(row["external_order_id"])
            doc = row["doc"]
            for dkey, st, clm, items in _extract_deliveries_from_order_doc(channel_prefix, ext_order_id, doc):
                rank = _candidate_rank(row, doc, st, clm, items)
                prev = best_by_dkey.get(dkey)
                if prev is None:
                    dkey_order.append(dkey)
                    best_by_dkey[dkey] = (rank, ext_order_id, st, clm, items)
                elif rank > prev[0]:
                    best_by_dkey[dkey] = (rank, ext_order_id, st, clm, items)
        merged_entries = [
            (dkey, best_by_dkey[dkey][1], (best_by_dkey[dkey][1],), best_by_dkey[dkey][2], best_by_dkey[dkey][3], best_by_dkey[dkey][4])
            for dkey in dkey_order
        ]

    bundled_by_dkey: dict[str, tuple[str, ...]] = {}
    for dkey, ext_order_id, bundled_oids, st, clm, items in merged_entries:
        bundled_by_dkey[dkey] = bundled_oids
        if dkey in already_frozen_delivery_keys:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="EXCLUDED",
                    hold_reason="ALREADY_FROZEN",
                    bundled_order_ids=bundled_oids,
                )
            )
            continue
        if st in EXCLUDED_STATUSES:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="EXCLUDED",
                    hold_reason=f"STATUS_{st}",
                    bundled_order_ids=bundled_oids,
                )
            )
            continue
        if ch_u == "CP":
            eligible_statuses = ELIGIBLE_CP_STATUSES
        elif ch_u == "ST":
            eligible_statuses = ELIGIBLE_ST_STATUSES
        elif ch_u == "CF":
            eligible_statuses = ELIGIBLE_CF_STATUSES
        else:
            eligible_statuses = ELIGIBLE_NV_STATUSES
        if st not in eligible_statuses:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="HELD",
                    hold_reason=f"UNELIGIBLE_STATUS_{st or 'EMPTY'}",
                    issues=(
                        MappingIssue(
                            account_code=account_code,
                            external_order_id=ext_order_id,
                            delivery_key=dkey,
                            field_name="status",
                            raw_value=st or None,
                            reason_code="UNELIGIBLE_STATUS",
                            guidance_ko=(
                                f"배송 {dkey}의 주문 상태('{st or '없음'}')가 포장 대상 허용 상태"
                                f"({', '.join(sorted(eligible_statuses))})가 아니므로 보류되었습니다. "
                                "판매자센터에서 실제 주문 상태를 확인하세요."
                            ),
                        ),
                    ),
                    bundled_order_ids=bundled_oids,
                )
            )
            continue
        if clm and clm in ACTIVE_CLAIM_STATUSES:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="HELD",
                    hold_reason=f"ACTIVE_CLAIM_{clm}",
                    bundled_order_ids=bundled_oids,
                )
            )
            continue

        candidates.append((ext_order_id, dkey, items))
        for item in items:
            if isinstance(item, dict):
                raw_code, _ = extract_exact_sku_code(channel_prefix, item)
                if raw_code is not None:
                    codes_to_lookup.append(raw_code)

    snapshot: Optional[MasterSnapshot] = None
    if codes_to_lookup:
        unique_codes = tuple(dict.fromkeys(codes_to_lookup))
        snapshot = master_repo.read_codes(unique_codes, contract_id=contract_id)

    lookup_map = (
        {r.code: r for r in snapshot.results if r.code is not None}
        if snapshot is not None
        else {}
    )

    for ext_order_id, dkey, items in candidates:
        issues: list[MappingIssue] = []
        plan_lines: list[tuple[str, int]] = []

        for item in items:
            if not isinstance(item, dict):
                continue
            qty_raw = item.get("shippingCount")
            if qty_raw is None:
                qty_raw = item.get("quantity", item.get("qty", 0))
            cancel_raw = item.get("cancelCount", item.get("canceledQty", 0)) or 0
            try:
                eff_qty = int(qty_raw) - int(cancel_raw)
            except (TypeError, ValueError):
                eff_qty = 0
            if eff_qty <= 0:
                continue  # 0-qty cancelled line excluded from packing (C06/Q10)

            raw_code, field_name = extract_exact_sku_code(channel_prefix, item)
            if raw_code is None:
                issues.append(
                    MappingIssue(
                        account_code=account_code,
                        external_order_id=ext_order_id,
                        delivery_key=dkey,
                        field_name=field_name,
                        raw_value=None,
                        reason_code="MISSING_SKU_CODE",
                        guidance_ko=_a08_guidance(field_name, None, "MISSING_SKU_CODE"),
                    )
                )
                continue

            found = lookup_map.get(raw_code)
            if found is None or found.status != "FOUND":
                rcode = found.status if found is not None else "CODE_NOT_IN_SNAPSHOT"
                issues.append(
                    MappingIssue(
                        account_code=account_code,
                        external_order_id=ext_order_id,
                        delivery_key=dkey,
                        field_name=field_name,
                        raw_value=raw_code,
                        reason_code=rcode,
                        guidance_ko=_a08_guidance(field_name, raw_code, rcode),
                    )
                )
                continue
            plan_lines.append((raw_code, eff_qty))

        if issues:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="HELD",
                    issues=tuple(issues),
                    hold_reason=issues[0].reason_code,
                    bundled_order_ids=bundled_by_dkey.get(dkey, (ext_order_id,)),
                )
            )
            continue

        if not plan_lines:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="EXCLUDED",
                    hold_reason="ZERO_EFFECTIVE_QTY",
                    bundled_order_ids=bundled_by_dkey.get(dkey, (ext_order_id,)),
                )
            )
            continue

        assert snapshot is not None
        dplan = plan_delivery(snapshot, tuple(plan_lines), max_boxes=None)
        if dplan.status != "PLANNED":
            reason = dplan.reason or "PACKING_HELD"
            issues.append(
                MappingIssue(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    field_name="packing_spec",
                    raw_value=None,
                    reason_code=reason,
                    guidance_ko=_a08_guidance("packing_spec", None, reason),
                )
            )
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="HELD",
                    plan=dplan,
                    issues=tuple(issues),
                    hold_reason=reason,
                    bundled_order_ids=bundled_by_dkey.get(dkey, (ext_order_id,)),
                )
            )
        else:
            planned.append(
                PlannedDelivery(
                    account_code=account_code,
                    external_order_id=ext_order_id,
                    delivery_key=dkey,
                    status="PLANNED",
                    plan=dplan,
                    bundled_order_ids=bundled_by_dkey.get(dkey, (ext_order_id,)),
                    frozen_line_qtys=compute_effective_line_qtys(items),
                )
            )

    return planned
