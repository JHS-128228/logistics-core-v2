"""CP1-c/d Paper Packing Checklist Aggregator & Renderer (Unified, By-Channel & Per-Account).

Implements docs/PROJECT_STATUS.md §2, §4.6 (C10), §4.5 (M18, M19), §4.2 (D14):
- Unifies common packing workload across all sales channels (CP/NV) and accounts from one basis.
- Produces Unified, By-Channel, and By-Account checklists from identical aggregated buckets.
- Strictly distinguishes 4 modes per business date:
  * DAILY_CUMULATIVE   : Today's active frozen runs + currently unclosed open demand (no drop, no double-count).
  * UNCLOSED_REMAINING : Currently unclosed open demand only.
  * INCREMENTAL        : Exact (account_code, delivery_key) & pack-bucket delta vs prior snapshot
                         (0 boxes on identical re-query; reflects qty increases, pack changes, and cancellations).
  * FROZEN_CLOSE       : Exact saved frozen Run data from run_deliveries.plan_snapshot_json
                         (excluding REVISED_CANCELLED; never reads live unclosed orders).
- Explicitly displays failed/unqueried/incomplete accounts and held deliveries with A08 Korean guidance.
- Pure read-only computation & rendering (repeatable re-export with zero API calls or DB writes).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import io
import json
import re
from typing import Any, Iterable, Mapping, Optional, Sequence
from xml.sax.saxutils import escape as xml_escape
import zipfile

from .packing_service import PlannedDelivery

BucketKey = tuple[int, int, str, bool, str, Optional[str]]
# (item_id, pack_qty, checklist_name, manufacturer_box, freight_band, recommended_material)

DeliveryDemandSnapshot = dict[tuple[str, str], dict[BucketKey, int]]
# {(account_code, delivery_key): {BucketKey: box_count}}

VALID_CHECKLIST_MODES = frozenset(
    {"DAILY_CUMULATIVE", "UNCLOSED_REMAINING", "INCREMENTAL", "FROZEN_CLOSE"}
)

CHANNEL_LABEL_KO: dict[str, str] = {
    "CP": "쿠팡(CP)",
    "NV": "네이버(NV)",
    "ST": "11번가(ST)",
    "CF": "카페24(CF)",
}


@dataclass(frozen=True)
class ChecklistRow:
    item_id: int
    checklist_name: str
    pack_qty: int
    box_count: int
    total_units: int
    manufacturer_box: bool
    freight_band: str
    recommended_material: Optional[str]


@dataclass(frozen=True)
class ChecklistDemandItem:
    """Normalized packing demand for one delivery (either live planned or frozen snapshot)."""

    account_code: str
    channel_prefix: str
    external_order_id: str
    delivery_key: str
    buckets: dict[BucketKey, int]


@dataclass(frozen=True)
class ChecklistDocument:
    title: str
    mode: str  # 'DAILY_CUMULATIVE' | 'UNCLOSED_REMAINING' | 'INCREMENTAL' | 'FROZEN_CLOSE'
    unified_rows: tuple[ChecklistRow, ...]
    by_account_rows: dict[str, tuple[ChecklistRow, ...]]
    total_boxes: int
    planned_delivery_count: int
    held_deliveries: tuple[PlannedDelivery, ...]
    failed_or_missing_accounts: tuple[str, ...]
    by_channel_rows: dict[str, tuple[ChecklistRow, ...]] = field(default_factory=dict)
    delta_decreased_rows: tuple[ChecklistRow, ...] = ()
    work_date: Optional[str] = None
    run_id: Optional[int] = None


def _channel_from_account(account_code: str) -> str:
    prefix = (account_code or "")[:2].upper()
    return prefix if prefix in ("CP", "NV", "ST", "CF") else (prefix or "OTHER")


def _planned_delivery_to_demand_item(d: PlannedDelivery) -> Optional[ChecklistDemandItem]:
    if d.status != "PLANNED" or d.plan is None:
        return None
    buckets: dict[BucketKey, int] = {}
    for run in d.plan.runs:
        if run.count <= 0:
            continue
        key: BucketKey = (
            int(run.item_id),
            int(run.pack_qty),
            str(run.checklist_name),
            bool(run.manufacturer_box),
            str(run.freight.band_code),
            run.recommended_material_name,
        )
        buckets[key] = buckets.get(key, 0) + int(run.count)
    return ChecklistDemandItem(
        account_code=d.account_code,
        channel_prefix=_channel_from_account(d.account_code),
        external_order_id=d.external_order_id,
        delivery_key=d.delivery_key,
        buckets=buckets,
    )


def demand_items_from_frozen_rows(rows: Sequence[Mapping[str, Any]]) -> list[ChecklistDemandItem]:
    """Reconstruct ChecklistDemandItems strictly from saved run_deliveries rows.

    Rows with current_status == 'REVISED_CANCELLED' are excluded.
    """
    items: list[ChecklistDemandItem] = []
    for row in rows:
        if str(row.get("current_status") or "").upper() == "REVISED_CANCELLED":
            continue
        acc_code = str(row["account_code"])
        ch_prefix = str(row.get("channel_prefix") or _channel_from_account(acc_code)).upper()
        ext_oid = str(row.get("external_order_id") or "")
        dkey = str(row["delivery_key"])
        snap_raw = row.get("plan_snapshot_json")
        if isinstance(snap_raw, str):
            snap = json.loads(snap_raw)
        elif isinstance(snap_raw, dict):
            snap = snap_raw
        else:
            continue
        buckets: dict[BucketKey, int] = {}
        for r in snap.get("runs") or []:
            cnt = int(r.get("count") or 0)
            if cnt <= 0:
                continue
            key: BucketKey = (
                int(r["item_id"]),
                int(r["pack_qty"]),
                str(r.get("checklist_name") or ""),
                bool(r.get("manufacturer_box", False)),
                str(r.get("freight_band") or ""),
                r.get("recommended_material"),
            )
            buckets[key] = buckets.get(key, 0) + cnt
        items.append(
            ChecklistDemandItem(
                account_code=acc_code,
                channel_prefix=ch_prefix,
                external_order_id=ext_oid,
                delivery_key=dkey,
                buckets=buckets,
            )
        )
    return items


def snapshot_from_demand_items(items: Iterable[ChecklistDemandItem]) -> DeliveryDemandSnapshot:
    """Create an exact (account_code, delivery_key) -> {BucketKey: box_count} snapshot."""
    snap: DeliveryDemandSnapshot = {}
    for item in items:
        dkey_pair = (item.account_code, item.delivery_key)
        dest = snap.setdefault(dkey_pair, {})
        for bk, cnt in item.buckets.items():
            if cnt > 0:
                dest[bk] = dest.get(bk, 0) + cnt
    return snap


def snapshot_from_deliveries(
    deliveries: Sequence[PlannedDelivery],
    *,
    frozen_items: Sequence[ChecklistDemandItem] = (),
) -> DeliveryDemandSnapshot:
    """Build combined effective demand snapshot from active frozen items + unclosed planned deliveries."""
    combined = _merge_frozen_and_open_items(deliveries, frozen_items)
    return snapshot_from_demand_items(combined)


def _merge_frozen_and_open_items(
    deliveries: Sequence[PlannedDelivery],
    frozen_items: Sequence[ChecklistDemandItem],
) -> list[ChecklistDemandItem]:
    """Merge active frozen items with open planned deliveries without double-counting."""
    merged: list[ChecklistDemandItem] = list(frozen_items)
    seen_keys: set[tuple[str, str]] = {
        (fi.account_code, fi.delivery_key) for fi in frozen_items
    }
    for d in deliveries:
        item = _planned_delivery_to_demand_item(d)
        if item is None:
            continue
        pair = (item.account_code, item.delivery_key)
        if pair in seen_keys:
            continue
        seen_keys.add(pair)
        merged.append(item)
    return merged


def _buckets_to_rows(buckets: Mapping[BucketKey, int]) -> tuple[ChecklistRow, ...]:
    rows = [
        ChecklistRow(
            item_id=k[0],
            checklist_name=k[2],
            pack_qty=k[1],
            box_count=cnt,
            total_units=k[1] * cnt,
            manufacturer_box=k[3],
            freight_band=k[4],
            recommended_material=k[5],
        )
        for k, cnt in sorted(buckets.items(), key=lambda kv: (kv[0][0], -kv[0][1], kv[0][2]))
        if cnt > 0
    ]
    return tuple(rows)


def _aggregate_account_buckets(
    per_account_buckets: Mapping[str, Mapping[BucketKey, int]],
) -> tuple[
    tuple[ChecklistRow, ...],
    dict[str, tuple[ChecklistRow, ...]],
    dict[str, tuple[ChecklistRow, ...]],
]:
    unified_map: dict[BucketKey, int] = {}
    channel_maps: dict[str, dict[BucketKey, int]] = {}
    account_rows: dict[str, tuple[ChecklistRow, ...]] = {}

    for acc in sorted(per_account_buckets.keys()):
        acc_map = per_account_buckets[acc]
        rows = _buckets_to_rows(acc_map)
        if rows:
            account_rows[acc] = rows
        ch = _channel_from_account(acc)
        ch_map = channel_maps.setdefault(ch, {})
        for bk, cnt in acc_map.items():
            if cnt > 0:
                unified_map[bk] = unified_map.get(bk, 0) + cnt
                ch_map[bk] = ch_map.get(bk, 0) + cnt

    channel_rows = {
        ch: _buckets_to_rows(cmap)
        for ch, cmap in sorted(channel_maps.items())
        if _buckets_to_rows(cmap)
    }
    return _buckets_to_rows(unified_map), channel_rows, account_rows


def build_checklist(
    deliveries: Sequence[PlannedDelivery],
    *,
    title: str,
    mode: str = "DAILY_CUMULATIVE",
    work_date: Optional[str] = None,
    run_id: Optional[int] = None,
    frozen_items: Sequence[ChecklistDemandItem] = (),
    prior_deliveries: Optional[Sequence[PlannedDelivery]] = None,
    prior_snapshot: Optional[DeliveryDemandSnapshot] = None,
    prior_delivery_keys: frozenset[str] = frozenset(),
    failed_or_missing_accounts: Sequence[str] = (),
) -> ChecklistDocument:
    """Build Unified, By-Channel, and Per-Account packing checklists from one basis.

    Modes:
    - DAILY_CUMULATIVE   : Today's active frozen runs (`frozen_items`) + open planned `deliveries`.
    - UNCLOSED_REMAINING : Open planned `deliveries` only.
    - FROZEN_CLOSE       : Strictly `frozen_items` (falls back to `deliveries` only if caller
                           omitted `frozen_items` in legacy standalone calls).
    - INCREMENTAL        : Exact per-(account_code, delivery_key) & pack-bucket delta vs
                           `prior_snapshot` (or `prior_deliveries`). Falls back to
                           `prior_delivery_keys` only when neither prior snapshot is provided.
    """
    if mode not in VALID_CHECKLIST_MODES:
        raise ValueError("INVALID_CHECKLIST_MODE")

    held: tuple[PlannedDelivery, ...] = ()
    decreased_buckets: dict[BucketKey, int] = {}
    per_account_buckets: dict[str, dict[BucketKey, int]] = {}
    planned_delivery_count = 0

    if mode == "FROZEN_CLOSE":
        source_items = (
            list(frozen_items)
            if frozen_items
            else [
                it
                for d in deliveries
                if (it := _planned_delivery_to_demand_item(d)) is not None
            ]
        )
        planned_delivery_count = len(source_items)
        for item in source_items:
            acc_map = per_account_buckets.setdefault(item.account_code, {})
            for bk, cnt in item.buckets.items():
                acc_map[bk] = acc_map.get(bk, 0) + cnt
        held = ()
    elif mode == "UNCLOSED_REMAINING":
        open_items = [
            it
            for d in deliveries
            if (it := _planned_delivery_to_demand_item(d)) is not None
        ]
        planned_delivery_count = len(open_items)
        for item in open_items:
            acc_map = per_account_buckets.setdefault(item.account_code, {})
            for bk, cnt in item.buckets.items():
                acc_map[bk] = acc_map.get(bk, 0) + cnt
        held = tuple(d for d in deliveries if d.status == "HELD")
    elif mode == "DAILY_CUMULATIVE":
        combined = _merge_frozen_and_open_items(deliveries, frozen_items)
        planned_delivery_count = len(combined)
        for item in combined:
            acc_map = per_account_buckets.setdefault(item.account_code, {})
            for bk, cnt in item.buckets.items():
                acc_map[bk] = acc_map.get(bk, 0) + cnt
        held = tuple(d for d in deliveries if d.status == "HELD")
    else:  # INCREMENTAL
        combined = _merge_frozen_and_open_items(deliveries, frozen_items)
        curr_snap = snapshot_from_demand_items(combined)

        effective_prior: Optional[DeliveryDemandSnapshot] = None
        if prior_snapshot is not None:
            effective_prior = prior_snapshot
        elif prior_deliveries is not None:
            effective_prior = snapshot_from_deliveries(prior_deliveries)

        if effective_prior is not None:
            all_keys = sorted(set(curr_snap.keys()) | set(effective_prior.keys()))
            for acc_code, dkey in all_keys:
                curr_b = curr_snap.get((acc_code, dkey), {})
                prev_b = effective_prior.get((acc_code, dkey), {})
                all_bk = set(curr_b.keys()) | set(prev_b.keys())
                delivery_has_addition = False
                for bk in all_bk:
                    diff = curr_b.get(bk, 0) - prev_b.get(bk, 0)
                    if diff > 0:
                        delivery_has_addition = True
                        acc_map = per_account_buckets.setdefault(acc_code, {})
                        acc_map[bk] = acc_map.get(bk, 0) + diff
                    elif diff < 0:
                        decreased_buckets[bk] = decreased_buckets.get(bk, 0) + (-diff)
                if delivery_has_addition:
                    planned_delivery_count += 1
            held = tuple(d for d in deliveries if d.status == "HELD")
        else:
            # Legacy compatibility path when only prior_delivery_keys is provided
            def _is_prior(acc: str, dkey: str) -> bool:
                return (dkey in prior_delivery_keys) or (f"{acc}:{dkey}" in prior_delivery_keys)

            for item in combined:
                if _is_prior(item.account_code, item.delivery_key):
                    continue
                planned_delivery_count += 1
                acc_map = per_account_buckets.setdefault(item.account_code, {})
                for bk, cnt in item.buckets.items():
                    acc_map[bk] = acc_map.get(bk, 0) + cnt
            held = tuple(
                d
                for d in deliveries
                if d.status == "HELD" and not _is_prior(d.account_code, d.delivery_key)
            )

    unified, by_channel, by_account = _aggregate_account_buckets(per_account_buckets)
    decreased_rows = _buckets_to_rows(decreased_buckets)
    total_boxes = sum(r.box_count for r in unified)

    return ChecklistDocument(
        title=title,
        mode=mode,
        unified_rows=unified,
        by_account_rows=by_account,
        total_boxes=total_boxes,
        planned_delivery_count=planned_delivery_count,
        held_deliveries=held,
        failed_or_missing_accounts=tuple(failed_or_missing_accounts),
        by_channel_rows=by_channel,
        delta_decreased_rows=decreased_rows,
        work_date=work_date,
        run_id=run_id,
    )


def render_checklist_text(doc: ChecklistDocument) -> str:
    """Render printable Korean paper packing checklist text (no digital 'packed' input required)."""
    mode_label = {
        "DAILY_CUMULATIVE": "당일 누적",
        "UNCLOSED_REMAINING": "미마감 잔여",
        "INCREMENTAL": "회차별 증감",
        "FROZEN_CLOSE": "마감 확정",
    }[doc.mode]
    meta_parts: list[str] = []
    if doc.work_date:
        meta_parts.append(f"업무일: {doc.work_date}")
    if doc.run_id is not None:
        meta_parts.append(f"마감Run: #{doc.run_id}")
    meta_line = f"{' | '.join(meta_parts)} | " if meta_parts else ""

    lines: list[str] = [
        f"=== {doc.title} [{mode_label}] ===",
        f"{meta_line}정상 배송: {doc.planned_delivery_count}건 | 총 박스: {doc.total_boxes}박스 | 보류 배송: {len(doc.held_deliveries)}건",
    ]
    if doc.failed_or_missing_accounts:
        lines.append(
            f"[주의] 미조회/실패 계정: {', '.join(doc.failed_or_missing_accounts)}"
        )

    lines.append("\n[통합 포장 체크리스트]")
    if not doc.unified_rows:
        lines.append("  (대상 없음)")
    for r in doc.unified_rows:
        box_tag = " [완박스]" if r.manufacturer_box else ""
        mat = f" | 추천:{r.recommended_material}" if r.recommended_material else ""
        lines.append(
            f"  [ ] {r.checklist_name}{box_tag} — {r.box_count}박스 (총 {r.total_units}) | 운임:{r.freight_band}{mat}"
        )

    if doc.delta_decreased_rows:
        lines.append("\n[감소/취소 반영 (이전 회차 대비)]")
        for r in doc.delta_decreased_rows:
            box_tag = " [완박스]" if r.manufacturer_box else ""
            lines.append(
                f"  [-] {r.checklist_name}{box_tag} — -{r.box_count}박스 (총 -{r.total_units}) | 운임:{r.freight_band}"
            )

    if doc.by_channel_rows:
        lines.append("\n[채널별 집계]")
        for ch, rows in doc.by_channel_rows.items():
            ch_label = CHANNEL_LABEL_KO.get(ch, ch)
            ch_total = sum(r.box_count for r in rows)
            lines.append(f"  ● {ch_label} (소계 {ch_total}박스)")
            for r in rows:
                box_tag = " [완박스]" if r.manufacturer_box else ""
                lines.append(
                    f"    [ ] {r.checklist_name}{box_tag} — {r.box_count}박스 (총 {r.total_units}) | 운임:{r.freight_band}"
                )

    for acc, rows in doc.by_account_rows.items():
        acc_total = sum(r.box_count for r in rows)
        lines.append(f"\n[계정별: {acc}] (소계 {acc_total}박스)")
        for r in rows:
            box_tag = " [완박스]" if r.manufacturer_box else ""
            lines.append(
                f"  [ ] {r.checklist_name}{box_tag} — {r.box_count}박스 (총 {r.total_units}) | 운임:{r.freight_band}"
            )

    if doc.held_deliveries:
        lines.append("\n[보류 배송 및 확인 안내]")
        for hd in doc.held_deliveries:
            lines.append(
                f"  - [{hd.account_code}] 주문 {hd.external_order_id} / 배송 {hd.delivery_key} ({hd.hold_reason})"
            )
            for iss in hd.issues:
                lines.append(f"      안내: {iss.guidance_ko}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Multi-Round Pinned-Row 2-Sheet Printable Excel Checklist (.xlsx, zero-dep)
# ---------------------------------------------------------------------------

PinnedRowKey = tuple[int, int, str, bool]
# (item_id, pack_qty, checklist_name, manufacturer_box)

_NAT_SPLIT_RE = re.compile(r"(\d+)")


def natural_sort_key(text: str) -> tuple[tuple[int, Any], ...]:
    """Ascending natural sort key so 'A-1' < 'A-2' < 'A-10' < 'B-1'."""
    parts = _NAT_SPLIT_RE.split(str(text or "").strip())
    key: list[tuple[int, Any]] = []
    for part in parts:
        if not part:
            continue
        if part.isdigit():
            key.append((0, int(part)))
        else:
            key.append((1, part.casefold()))
    return tuple(key)


@dataclass(frozen=True)
class ChecklistRoundDelta:
    """One chronological query-round column (delta quantities, NO close-deduction column)."""

    label: str
    deltas: Mapping[PinnedRowKey, int]


@dataclass(frozen=True)
class ChecklistMatrixRow:
    item_id: int
    item_code: str
    display_name: str
    pack_qty: int
    manufacturer_box: bool
    round_deltas: tuple[int, ...]
    final_total: int


@dataclass(frozen=True)
class ChecklistSheetMatrix:
    sheet_name: str
    round_labels: tuple[str, ...]
    rows: tuple[ChecklistMatrixRow, ...]
    round_totals: tuple[int, ...]
    grand_total: int


def _pinned_row_sort_key(
    rk: PinnedRowKey,
    item_code_map: Mapping[int, str],
) -> tuple[Any, ...]:
    item_id, pack_qty, checklist_name, _mbox = rk
    code = str(item_code_map.get(item_id) or "").strip()
    if code:
        return (0, natural_sort_key(code), int(pack_qty), natural_sort_key(checklist_name), int(item_id))
    return (1, natural_sort_key(checklist_name), int(pack_qty), int(item_id))


_TRAILING_PACK_RE = re.compile(r"\s*\d+\s*PACK\s*$", re.IGNORECASE)
_TRAILING_PACK_KO_RE = re.compile(r"\s*\(?\d+\s*팩\)?\s*$")
_REDUNDANT_BUNDLE_RE = re.compile(r"\s+1묶음\s*$")
_TRAILING_BARE_ONE_RE = re.compile(r"(?<=[^\d])1\s*$")


def format_checklist_display_name(
    raw_name: str,
    pack_qty: int,
    manufacturer_box: bool,
    *,
    has_multiple_pack_qtys: bool = False,
) -> str:
    """Clean checklist item name:
    - 포장작업: '폴리글러브 1묶음 4PACK' -> '폴리글러브 4팩'
    - 완박스: '상품명1' / '상품명 12PACK' -> '상품명 1박스'
    """
    base = str(raw_name or "").strip()
    base = _TRAILING_PACK_RE.sub("", base).strip()
    base = _TRAILING_PACK_KO_RE.sub("", base).strip()
    base = _REDUNDANT_BUNDLE_RE.sub("", base).strip()
    if not base:
        base = str(raw_name or "").strip()
    if manufacturer_box:
        if base.endswith("박스"):
            # Normalize '상품명 1박스' -> '상품명1박스' (no space before 1박스)
            return re.sub(r"\s+1박스$", "1박스", base)
        # Strip trailing bare '1' (e.g. '상품명1' or '상품명 1') before appending '1박스' without space
        cleaned = _TRAILING_BARE_ONE_RE.sub("", base).strip() or base
        return f"{cleaned}1박스"
    if pack_qty > 0:
        return f"{base} {pack_qty}팩"
    return base


def build_pinned_checklist_matrices(
    rounds: Sequence[ChecklistRoundDelta],
    *,
    item_code_map: Optional[Mapping[int, str]] = None,
) -> tuple[ChecklistSheetMatrix, ChecklistSheetMatrix]:
    """Build 2-sheet matrices: 포장작업 (pinned-row natural sort) & 완박스 (full natural sort).

    Ordering contract:
    - 포장작업 (manufacturer_box=False):
      * Q1: sort by natural item_code ascending, then pack_qty ascending, and pin row order.
      * Q2+: existing rows keep their pinned row position; newly appearing items are
        sorted among themselves by natural item_code ascending + pack_qty ascending and appended below.
    - 완박스 (manufacturer_box=True):
      * Full natural sort across ALL rows by natural item_code ascending + pack_qty ascending (NOT pinned).
    """
    code_map: Mapping[int, str] = item_code_map or {}
    round_labels = tuple(r.label for r in rounds)

    def _build_one_sheet(sheet_name: str, is_full_box: bool, *, pinned: bool) -> ChecklistSheetMatrix:
        # Merge different SKU rows (e.g. 4팩x2 vs 8팩x1) that resolve to the exact same physical display_name
        # while preserving the earliest/smallest natural item_code as the group's sort key.
        raw_keys_for_sheet: set[PinnedRowKey] = set()
        for rnd in rounds:
            for rk, delta in rnd.deltas.items():
                if bool(rk[3]) is is_full_box and int(delta) != 0:
                    raw_keys_for_sheet.add(rk)

        pack_qtys_by_item: dict[int, set[int]] = {}
        for rk in raw_keys_for_sheet:
            pack_qtys_by_item.setdefault(rk[0], set()).add(rk[1])

        rk_to_disp: dict[PinnedRowKey, str] = {}
        disp_best_sort: dict[str, tuple[Any, ...]] = {}
        disp_rep_rk: dict[str, PinnedRowKey] = {}
        for rk in raw_keys_for_sheet:
            iid, pq, cname, mbox = rk
            disp = format_checklist_display_name(
                cname,
                pq,
                mbox,
                has_multiple_pack_qtys=(len(pack_qtys_by_item.get(iid, set())) > 1),
            )
            rk_to_disp[rk] = disp
            sk = _pinned_row_sort_key(rk, code_map)
            if disp not in disp_best_sort or sk < disp_best_sort[disp]:
                disp_best_sort[disp] = sk
                disp_rep_rk[disp] = rk

        # Aggregate per-round deltas by merged display_name
        merged_round_deltas: list[dict[str, int]] = []
        for rnd in rounds:
            dmap: dict[str, int] = {}
            for rk, delta in rnd.deltas.items():
                if bool(rk[3]) is is_full_box and int(delta) != 0:
                    disp = rk_to_disp[rk]
                    dmap[disp] = dmap.get(disp, 0) + int(delta)
            merged_round_deltas.append(dmap)

        if pinned:
            ordered_disps: list[str] = []
            seen_disps: set[str] = set()
            for dmap in merged_round_deltas:
                new_disps = [d for d, dv in dmap.items() if dv != 0 and d not in seen_disps]
                new_disps.sort(key=lambda d: disp_best_sort[d])
                for d in new_disps:
                    ordered_disps.append(d)
                    seen_disps.add(d)
        else:
            all_disps = [d for d in disp_best_sort.keys()]
            ordered_disps = sorted(all_disps, key=lambda d: disp_best_sort[d])

        rows: list[ChecklistMatrixRow] = []
        round_totals = [0] * len(rounds)
        for disp in ordered_disps:
            rep_rk = disp_rep_rk[disp]
            iid, pq, _cname, mbox = rep_rk
            code = str(code_map.get(iid) or "").strip()
            r_deltas = tuple(int(dmap.get(disp, 0)) for dmap in merged_round_deltas)
            final_total = sum(r_deltas)
            for idx, dval in enumerate(r_deltas):
                round_totals[idx] += dval

            rows.append(
                ChecklistMatrixRow(
                    item_id=iid,
                    item_code=code,
                    display_name=disp,
                    pack_qty=pq,
                    manufacturer_box=mbox,
                    round_deltas=r_deltas,
                    final_total=final_total,
                )
            )

        return ChecklistSheetMatrix(
            sheet_name=sheet_name,
            round_labels=round_labels,
            rows=tuple(rows),
            round_totals=tuple(round_totals),
            grand_total=sum(round_totals),
        )

    return (
        _build_one_sheet("포장작업", False, pinned=True),
        _build_one_sheet("완박스", True, pinned=False),
    )


def _xlsx_col_letter(idx: int) -> str:
    n = idx + 1
    chars: list[str] = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(ord("A") + rem))
    return "".join(reversed(chars))


def _render_checklist_sheet_xml(
    matrix: ChecklistSheetMatrix,
    *,
    work_date: str,
    scope_label: str,
    failed_or_missing_accounts: Sequence[str] = (),
) -> str:
    n_rounds = len(matrix.round_labels)
    # Columns: A=품목명, B..(B+n_rounds-1)=rounds, last=최종
    total_cols = max(3, n_rounds + 2)
    last_col_letter = _xlsx_col_letter(total_cols - 1)
    effective_round_labels = matrix.round_labels if n_rounds > 0 else ("조회 없음",)
    eff_n_rounds = len(effective_round_labels)
    final_col_idx = eff_n_rounds + 1
    final_col_letter = _xlsx_col_letter(final_col_idx)
    last_round_letter = _xlsx_col_letter(eff_n_rounds)

    # Column widths sized for 14pt crisp B&W printing
    max_name_w = max((sum(2 if ord(ch) > 127 else 1 for ch in r.display_name) for r in matrix.rows), default=16)
    col_a_width = max(22, min(32, int(max_name_w * 1.25) + 4))
    cols_xml = [f'<col min="1" max="1" width="{col_a_width}" customWidth="1"/>']
    for ci in range(2, eff_n_rounds + 2):
        cols_xml.append(f'<col min="{ci}" max="{ci}" width="13" customWidth="1"/>')
    cols_xml.append(f'<col min="{final_col_idx + 1}" max="{final_col_idx + 1}" width="10" customWidth="1"/>')

    rows_xml: list[str] = []

    # Row 1: Title
    rows_xml.append(
        f'<row r="1" ht="30" customHeight="1">'
        f'<c r="A1" t="inlineStr" s="1"><is><t xml:space="preserve">택배 발송 품목 리스트</t></is></c>'
        f'</row>'
    )
    # Row 2: Subtitle
    subtitle = f"업무일 {work_date}   조회회차별 포장 증감 / {scope_label} / 포장완료 판정 아님   {matrix.sheet_name}"
    rows_xml.append(
        f'<row r="2" ht="22" customHeight="1">'
        f'<c r="A2" t="inlineStr" s="2"><is><t xml:space="preserve">{xml_escape(subtitle)}</t></is></c>'
        f'</row>'
    )
    # Row 3: Incomplete-query warning (C10 / V15-F02) or blank spacer
    if failed_or_missing_accounts:
        warn_text = (
            "⚠ 조회 불완전 경고(미조회·실패 계정 포함 — 전체 작업량 아님): "
            + ", ".join(str(x) for x in failed_or_missing_accounts)
        )
        rows_xml.append(
            f'<row r="3" ht="22" customHeight="1">'
            f'<c r="A3" t="inlineStr" s="2"><is><t xml:space="preserve">{xml_escape(warn_text)}</t></is></c>'
            f'</row>'
        )
    else:
        rows_xml.append('<row r="3" ht="8" customHeight="1"/>')

    # Row 4: Table headers
    hdr_cells = [
        '<c r="A4" t="inlineStr" s="3"><is><t xml:space="preserve">품목명</t></is></c>'
    ]
    for i, lbl in enumerate(effective_round_labels, start=1):
        col_l = _xlsx_col_letter(i)
        hdr_cells.append(
            f'<c r="{col_l}4" t="inlineStr" s="3"><is><t xml:space="preserve">{xml_escape(lbl)}</t></is></c>'
        )
    hdr_cells.append(
        f'<c r="{final_col_letter}4" t="inlineStr" s="3"><is><t xml:space="preserve">최종</t></is></c>'
    )
    rows_xml.append(f'<row r="4" ht="28" customHeight="1">{"".join(hdr_cells)}</row>')

    # Data rows (row 5+)
    data_start_row = 5
    for idx, row in enumerate(matrix.rows):
        r_num = data_start_row + idx
        cells = [
            f'<c r="A{r_num}" t="inlineStr" s="4"><is><t xml:space="preserve">{xml_escape(row.display_name)}</t></is></c>'
        ]
        for ci in range(eff_n_rounds):
            col_l = _xlsx_col_letter(ci + 1)
            dval = row.round_deltas[ci] if ci < len(row.round_deltas) else 0
            if dval != 0:
                cells.append(f'<c r="{col_l}{r_num}" s="5"><v>{dval}</v></c>')
            else:
                cells.append(f'<c r="{col_l}{r_num}" s="5"/>')
        cells.append(
            f'<c r="{final_col_letter}{r_num}" s="6">'
            f'<f>SUM(B{r_num}:{last_round_letter}{r_num})</f>'
            f'<v>{row.final_total}</v></c>'
        )
        rows_xml.append(f'<row r="{r_num}" ht="26" customHeight="1">{"".join(cells)}</row>')

    # Summary row (합계)
    sum_row = data_start_row + len(matrix.rows)
    sum_cells = [
        f'<c r="A{sum_row}" t="inlineStr" s="7"><is><t xml:space="preserve">합계</t></is></c>'
    ]
    if matrix.rows:
        last_data_row = sum_row - 1
        for ci in range(eff_n_rounds):
            col_l = _xlsx_col_letter(ci + 1)
            col_tot = matrix.round_totals[ci] if ci < len(matrix.round_totals) else 0
            sum_cells.append(
                f'<c r="{col_l}{sum_row}" s="8">'
                f'<f>SUM({col_l}{data_start_row}:{col_l}{last_data_row})</f>'
                f'<v>{col_tot}</v></c>'
            )
        sum_cells.append(
            f'<c r="{final_col_letter}{sum_row}" s="8">'
            f'<f>SUM({final_col_letter}{data_start_row}:{final_col_letter}{last_data_row})</f>'
            f'<v>{matrix.grand_total}</v></c>'
        )
    else:
        for ci in range(eff_n_rounds):
            col_l = _xlsx_col_letter(ci + 1)
            sum_cells.append(f'<c r="{col_l}{sum_row}" s="8"><v>0</v></c>')
        sum_cells.append(f'<c r="{final_col_letter}{sum_row}" s="8"><v>0</v></c>')
    rows_xml.append(f'<row r="{sum_row}" ht="28" customHeight="1">{"".join(sum_cells)}</row>')

    if failed_or_missing_accounts:
        merge_xml = (
            '<mergeCells count="3">'
            f'<mergeCell ref="A1:{final_col_letter}1"/>'
            f'<mergeCell ref="A2:{final_col_letter}2"/>'
            f'<mergeCell ref="A3:{final_col_letter}3"/>'
            '</mergeCells>'
        )
    else:
        merge_xml = (
            '<mergeCells count="2">'
            f'<mergeCell ref="A1:{final_col_letter}1"/>'
            f'<mergeCell ref="A2:{final_col_letter}2"/>'
            '</mergeCells>'
        )

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="4" topLeftCell="A5" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        f'<cols>{"".join(cols_xml)}</cols>'
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f'{merge_xml}'
        '<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/>'
        '<pageSetup paperSize="9" orientation="portrait" fitToWidth="1" fitToHeight="0"/>'
        '</worksheet>'
    )


def build_checklist_xlsx_bytes(
    work_date: str,
    scope_label: str,
    rounds: Sequence[ChecklistRoundDelta],
    *,
    item_code_map: Optional[Mapping[int, str]] = None,
    failed_or_missing_accounts: Sequence[str] = (),
) -> tuple[bytes, ChecklistSheetMatrix, ChecklistSheetMatrix]:
    """Generate a 2-sheet (포장작업, 완박스) printable Excel checklist (.xlsx) with zero third-party deps."""
    packing_m, fullbox_m = build_pinned_checklist_matrices(rounds, item_code_map=item_code_map)
    sheet1_xml = _render_checklist_sheet_xml(
        packing_m,
        work_date=work_date,
        scope_label=scope_label,
        failed_or_missing_accounts=failed_or_missing_accounts,
    )
    sheet2_xml = _render_checklist_sheet_xml(
        fullbox_m,
        work_date=work_date,
        scope_label=scope_label,
        failed_or_missing_accounts=failed_or_missing_accounts,
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="2">'
        '<numFmt numFmtId="164" formatCode="#,##0;-#,##0;&quot;&quot;"/>'
        '<numFmt numFmtId="165" formatCode="#,##0;-#,##0;0"/>'
        '</numFmts>'
        '<fonts count="4">'
        '<font><sz val="14"/><name val="맑은 고딕"/></font>'
        '<font><b/><sz val="18"/><name val="맑은 고딕"/></font>'
        '<font><b/><sz val="14"/><name val="맑은 고딕"/></font>'
        '<font><sz val="11"/><name val="맑은 고딕"/></font>'
        '</fonts>'
        '<fills count="2">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '</fills>'
        '<borders count="4">'
        '<border><left/><right/><top/><bottom/><diagonal/></border>'
        '<border>'
        '<left style="thin"><color rgb="FF000000"/></left>'
        '<right style="thin"><color rgb="FF000000"/></right>'
        '<top style="medium"><color rgb="FF000000"/></top>'
        '<bottom style="medium"><color rgb="FF000000"/></bottom>'
        '<diagonal/>'
        '</border>'
        '<border>'
        '<left style="thin"><color rgb="FF000000"/></left>'
        '<right style="thin"><color rgb="FF000000"/></right>'
        '<top style="thin"><color rgb="FF000000"/></top>'
        '<bottom style="thin"><color rgb="FF000000"/></bottom>'
        '<diagonal/>'
        '</border>'
        '<border>'
        '<left style="thin"><color rgb="FF000000"/></left>'
        '<right style="thin"><color rgb="FF000000"/></right>'
        '<top style="medium"><color rgb="FF000000"/></top>'
        '<bottom style="medium"><color rgb="FF000000"/></bottom>'
        '<diagonal/>'
        '</border>'
        '</borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="9">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="2" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '<xf numFmtId="165" fontId="2" fillId="0" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="0" borderId="3" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '<xf numFmtId="165" fontId="2" fillId="0" borderId="3" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        '</cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        '</styleSheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>'
        '<sheet name="포장작업" sheetId="1" r:id="rId1"/>'
        '<sheet name="완박스" sheetId="2" r:id="rId2"/>'
        '</sheets>'
        '<definedNames>'
        '<definedName name="_xlnm.Print_Titles" localSheetId="0">\'포장작업\'!$1:$4</definedName>'
        '<definedName name="_xlnm.Print_Titles" localSheetId="1">\'완박스\'!$1:$4</definedName>'
        '</definedNames>'
        '</workbook>'
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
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
        '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml.encode("utf-8"))
        zf.writestr("xl/worksheets/sheet2.xml", sheet2_xml.encode("utf-8"))
    return buf.getvalue(), packing_m, fullbox_m
