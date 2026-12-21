"""Common compressed packing calculation; synthetic snapshot input only.
No external I/O, measurement conversion, contract date selection or dispatch.
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PackSpec:
    quantity: int
    is_packable: bool
    dimensions_mm: tuple[int | None, int | None, int | None]
    weight_g: int | None
    invoice_name: str | None
    checklist_name: str | None
    recommended_material_id: int | None
    recommended_material_name: str | None


@dataclass(frozen=True, slots=True)
class FreightRule:
    quantity: int
    mode: str
    manual_band_code: str | None


@dataclass(frozen=True, slots=True)
class FreightContract:
    contract_id: int
    carrier_code: str
    deduction_mm: int
    max_size_mm: int
    max_weight_g: int | None
    default_band_code: str
    bands: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class ItemPacking:
    item_id: int
    manufacturer_box_qty: int | None
    max_pack_qty: int | None
    invoice_name: str | None
    checklist_name: str | None
    specs: tuple[PackSpec, ...]
    freight_rules: tuple[FreightRule, ...]
    packing_group_id: int | None
    dimensions_mm: tuple[int | None, int | None, int | None]
    weight_g: int | None
    category: str | None
    storage_location: str | None


@dataclass(frozen=True, slots=True)
class PackingSnapshot:
    contract: FreightContract
    items: tuple[ItemPacking, ...]


@dataclass(frozen=True, slots=True)
class FreightDecision:
    band_code: str
    source: str
    reference_qty: int | None
    reason: str | None
    automatic_band: str | None


@dataclass(frozen=True, slots=True)
class PackRun:
    item_id: int
    pack_qty: int
    count: int
    manufacturer_box: bool
    capacity_source: str
    capacity_qty: int
    invoice_name: str
    checklist_name: str
    recommended_material_id: int | None
    recommended_material_name: str | None
    freight: FreightDecision
    dimensions_mm: tuple[int | None, int | None, int | None] | None
    weight_g: int | None


@dataclass(frozen=True, slots=True)
class DeliveryPlan:
    status: str
    reason: str | None
    box_count: int
    runs: tuple[PackRun, ...]
    master_identity: str
    revision_id: int
    contract_id: int


def _auto(spec, contract):
    if spec is None or any(d is None for d in spec.dimensions_mm):
        return None
    adjusted = sum(spec.dimensions_mm) - contract.deduction_mm
    return next((code for code, upper in contract.bands if adjusted <= upper), None)


def _freight(qty, specs, rules, contract):
    rule = next((r for r in rules if r.quantity >= qty), None)
    if rule is None:
        return FreightDecision(contract.default_band_code, 'DEFAULT', None, 'NO_RULE', None)
    auto = _auto(specs.get(rule.quantity), contract)
    source = 'EXACT' if qty == rule.quantity else 'CEILING'
    selected = rule.manual_band_code if rule.mode == 'MANUAL' else auto
    if selected is None:
        return FreightDecision(contract.default_band_code, 'DEFAULT', rule.quantity, 'AUTO_UNAVAILABLE', auto)
    mismatch = 'MANUAL_AUTO_MISMATCH' if rule.manual_band_code is not None and auto is not None and rule.manual_band_code != auto else None
    return FreightDecision(selected, source + '_' + rule.mode, rule.quantity, mismatch, auto)


def _limit_exceeded(spec, contract):
    if spec is None:
        return None
    # Synthetic dimensions are positive integer mm (product_master._dimensions).
    # Each unknown side contributes at least 1 mm to the lower bound, not an
    # imputed measurement. Never use a ceiling reference here.
    minimum_size = sum(1 if d is None else d for d in spec.dimensions_mm)
    if minimum_size > contract.max_size_mm:
        return 'SIZE_LIMIT_EXCEEDED'
    if contract.max_weight_g is not None and spec.weight_g is not None and spec.weight_g > contract.max_weight_g:
        return 'WEIGHT_LIMIT_EXCEEDED'
    return None


def plan_delivery(snapshot, lines, *, max_boxes):
    """One caller-supplied synthetic delivery. None removes the test count cap.

    Pass a successful read_codes(..., contract_id=...) snapshot. Only compressed
    runs are returned (at most two per item). Never an eligibility or output API.
    """
    from .product_master import MasterSnapshot, _TEST_BATCH, _int

    def _positive(value):
        try:
            _int(value)
        except ValueError:
            return False
        return True
    if type(snapshot) is not MasterSnapshot or snapshot.packing is None:
        raise ValueError('PACKING_SNAPSHOT_REQUIRED')
    if (type(lines) is not tuple or not lines or
            (max_boxes is not None and (not _positive(max_boxes) or len(lines)>_TEST_BATCH))):
        raise ValueError('INVALID_SYNTHETIC_PLAN_INPUT')
    contract = snapshot.packing.contract
    def result(reason=None, count=0, runs=()):
        return DeliveryPlan('HELD' if reason else 'PLANNED', reason, count, runs,
                            snapshot.identity, snapshot.revision_id, contract.contract_id)
    lookup = {r.code: r for r in snapshot.results if r.code is not None}
    items = {i.item_id: i for i in snapshot.packing.items}
    totals, components = {}, {}
    for line in lines:
        if type(line) is not tuple or len(line) != 2 or type(line[0]) is not str or not _positive(line[1]):
            return result('INVALID_ORDER_LINE')
        code, qty = line
        found = lookup.get(code)
        if found is None or found.status != 'FOUND':
            return result(found.status if found else 'CODE_NOT_IN_SNAPSHOT')
        for component in found.components:
            amount = component.quantity * qty
            total = totals.get(component.item_id, 0) + amount
            if not _positive(amount) or not _positive(total):
                return result('QUANTITY_OVERFLOW')
            totals[component.item_id] = total
            components[component.item_id] = component
    compressed = []
    boxes = 0
    for item_id, total in sorted(totals.items(), key=lambda x: (components[x[0]].display_order, x[0])):
        item = items[item_id]
        specs = {s.quantity: s for s in item.specs}
        if item.manufacturer_box_qty is not None:
            cap, source = item.manufacturer_box_qty, 'MANUFACTURER'
        elif item.max_pack_qty is not None:
            cap, source = item.max_pack_qty, 'MANAGED'
        else:
            cap = max((s.quantity for s in item.specs if s.is_packable), default=0)
            if cap:
                source = 'PACKABLE_SPEC'
            else:
                cap, source = total, 'ALL_QUANTITY'
        full, remainder = divmod(total, cap)
        boxes += full + bool(remainder)
        if max_boxes is not None and boxes > max_boxes:
            return result('SYNTHETIC_BOX_LIMIT')
        if not _positive(boxes):
            return result('QUANTITY_OVERFLOW')
        for qty, count in ((cap, full), (remainder, int(bool(remainder)))):
            if not count:
                continue
            spec = specs.get(qty)
            reason = _limit_exceeded(spec, contract)
            if reason:
                return result(reason)
            c = components[item_id]
            def name(override, base):
                return override or f'{base or c.item_name} {qty}{c.base_unit}'
            compressed.append(PackRun(item_id, qty, count, source == 'MANUFACTURER' and qty == cap,
                source, cap, name(spec.invoice_name if spec else None, item.invoice_name),
                name(spec.checklist_name if spec else None, item.checklist_name),
                spec.recommended_material_id if spec else None, spec.recommended_material_name if spec else None,
                _freight(qty, specs, item.freight_rules, contract),
                spec.dimensions_mm if spec else None, spec.weight_g if spec else None))
    return result(count=boxes, runs=tuple(compressed))
