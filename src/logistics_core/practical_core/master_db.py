"""Central SQLite ProductMaster Repository (Zero Third-Party Dependencies).

Implements the central ProductMaster DB contract for `practical_core` without coupling to
legacy boundary/disposable-master wrappers:
- Stores freight contracts, physical items, pack specs, sales products, BOM components,
  and channel SKU mappings in a standalone `ProductMaster.db` SQLite database.
- Exposes `read_codes(codes, contract_id=...) -> MasterSnapshot` directly compatible with
  `packing_service.plan_deliveries_for_orders`.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Optional, Sequence

from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)

MASTER_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS pm_meta (
    meta_key TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pm_freight_contracts (
    contract_id INTEGER PRIMARY KEY,
    carrier_code TEXT NOT NULL,
    deduction_mm INTEGER NOT NULL DEFAULT 0,
    max_size_mm INTEGER NOT NULL DEFAULT 1600,
    max_weight_g INTEGER,
    default_band_code TEXT NOT NULL,
    bands_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pm_items (
    item_id INTEGER PRIMARY KEY,
    manufacturer_box_qty INTEGER,
    max_pack_qty INTEGER,
    invoice_name TEXT,
    checklist_name TEXT,
    packing_group_id INTEGER,
    dimensions_json TEXT NOT NULL,
    weight_g INTEGER,
    category TEXT,
    storage_location TEXT
);

CREATE TABLE IF NOT EXISTS pm_pack_specs (
    spec_id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES pm_items(item_id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 1,
    is_packable INTEGER NOT NULL DEFAULT 1,
    dimensions_json TEXT NOT NULL,
    weight_g INTEGER,
    invoice_name TEXT,
    checklist_name TEXT,
    recommended_material_id INTEGER,
    recommended_material_name TEXT
);

CREATE TABLE IF NOT EXISTS pm_sales_products (
    sales_product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pm_sales_components (
    sales_product_id INTEGER NOT NULL REFERENCES pm_sales_products(sales_product_id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES pm_items(item_id),
    base_unit TEXT NOT NULL DEFAULT 'EA',
    quantity INTEGER NOT NULL DEFAULT 1,
    display_order INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (sales_product_id, item_id, display_order)
);

CREATE TABLE IF NOT EXISTS pm_channel_sku_mappings (
    channel_code TEXT PRIMARY KEY,
    sales_product_id INTEGER NOT NULL REFERENCES pm_sales_products(sales_product_id) ON DELETE CASCADE
);
"""


class SqliteProductMasterRepo:
    """Central SQLite-backed ProductMaster repository for practical_core."""

    def __init__(self, db_path: str | Path, *, read_only: bool = False) -> None:
        self.db_path = Path(db_path)
        self.read_only = bool(read_only)
        if self.read_only:
            if not self.db_path.exists():
                raise FileNotFoundError(f"PRODUCT_MASTER_DB_NOT_FOUND:{self.db_path}")
        else:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as conn:
                conn.executescript(MASTER_SCHEMA_SQL)
                conn.execute(
                    "INSERT OR IGNORE INTO pm_meta (meta_key, meta_value) VALUES ('schema_version', '1')"
                )
                conn.commit()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self.read_only:
            uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA busy_timeout=5000")
        else:
            conn = sqlite3.connect(str(self.db_path), timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=5000")
        try:
            yield conn
        finally:
            conn.close()

    def _require_writable(self) -> None:
        if self.read_only:
            raise PermissionError("PRODUCT_MASTER_READ_ONLY")

    def upsert_freight_contract(self, contract: FreightContract) -> None:
        self._require_writable()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pm_freight_contracts (
                    contract_id, carrier_code, deduction_mm, max_size_mm,
                    max_weight_g, default_band_code, bands_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(contract_id) DO UPDATE SET
                    carrier_code = excluded.carrier_code,
                    deduction_mm = excluded.deduction_mm,
                    max_size_mm = excluded.max_size_mm,
                    max_weight_g = excluded.max_weight_g,
                    default_band_code = excluded.default_band_code,
                    bands_json = excluded.bands_json
                """,
                (
                    contract.contract_id,
                    contract.carrier_code,
                    contract.deduction_mm,
                    contract.max_size_mm,
                    contract.max_weight_g,
                    contract.default_band_code,
                    json.dumps(list(contract.bands), ensure_ascii=False),
                ),
            )
            conn.commit()

    def upsert_item(self, item: ItemPacking) -> None:
        self._require_writable()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pm_items (
                    item_id, manufacturer_box_qty, max_pack_qty, invoice_name,
                    checklist_name, packing_group_id, dimensions_json, weight_g,
                    category, storage_location
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    manufacturer_box_qty = excluded.manufacturer_box_qty,
                    max_pack_qty = excluded.max_pack_qty,
                    invoice_name = excluded.invoice_name,
                    checklist_name = excluded.checklist_name,
                    packing_group_id = excluded.packing_group_id,
                    dimensions_json = excluded.dimensions_json,
                    weight_g = excluded.weight_g,
                    category = excluded.category,
                    storage_location = excluded.storage_location
                """,
                (
                    item.item_id,
                    item.manufacturer_box_qty,
                    item.max_pack_qty,
                    item.invoice_name,
                    item.checklist_name,
                    item.packing_group_id,
                    json.dumps(list(item.dimensions_mm)),
                    item.weight_g,
                    item.category,
                    item.storage_location,
                ),
            )
            conn.execute("DELETE FROM pm_pack_specs WHERE item_id = ?", (item.item_id,))
            for sp in item.specs:
                conn.execute(
                    """
                    INSERT INTO pm_pack_specs (
                        item_id, quantity, is_packable, dimensions_json, weight_g,
                        invoice_name, checklist_name, recommended_material_id, recommended_material_name
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.item_id,
                        sp.quantity,
                        1 if sp.is_packable else 0,
                        json.dumps(list(sp.dimensions_mm)),
                        sp.weight_g,
                        sp.invoice_name,
                        sp.checklist_name,
                        sp.recommended_material_id,
                        sp.recommended_material_name,
                    ),
                )
            conn.commit()

    def upsert_sales_product(
        self,
        sales_product_id: int,
        product_name: str,
        components: Sequence[tuple[int, str, int, int]],
        channel_codes: Sequence[str],
    ) -> None:
        """Upsert a sales product, its (item_id, base_unit, qty, display_order) BOM, and channel SKUs."""
        self._require_writable()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pm_sales_products (sales_product_id, product_name)
                VALUES (?, ?)
                ON CONFLICT(sales_product_id) DO UPDATE SET product_name = excluded.product_name
                """,
                (sales_product_id, product_name),
            )
            conn.execute(
                "DELETE FROM pm_sales_components WHERE sales_product_id = ?",
                (sales_product_id,),
            )
            for item_id, base_unit, qty, disp_order in components:
                conn.execute(
                    """
                    INSERT INTO pm_sales_components (
                        sales_product_id, item_id, base_unit, quantity, display_order
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (sales_product_id, int(item_id), str(base_unit), int(qty), int(disp_order)),
                )
            for ch_code in channel_codes:
                conn.execute(
                    """
                    INSERT INTO pm_channel_sku_mappings (channel_code, sales_product_id)
                    VALUES (?, ?)
                    ON CONFLICT(channel_code) DO UPDATE SET sales_product_id = excluded.sales_product_id
                    """,
                    (str(ch_code), sales_product_id),
                )
            conn.commit()

    def seed_from_config(self, config: dict[str, Any]) -> int:
        """Seed or update central ProductMaster.db from a workstation JSON config dict."""
        self._require_writable()
        contract_cfg = config.get("freight_contract") or {}
        contract_id = int(contract_cfg.get("contract_id", 1))
        bands_cfg = contract_cfg.get("bands") or [["극소", 800], ["소", 1000], ["중", 1200], ["대", 1600]]
        self.upsert_freight_contract(
            FreightContract(
                contract_id=contract_id,
                carrier_code=str(contract_cfg.get("carrier_code", "HANJIN")),
                deduction_mm=int(contract_cfg.get("deduction_mm", 0)),
                max_size_mm=int(contract_cfg.get("max_size_mm", 1600)),
                max_weight_g=int(contract_cfg.get("max_weight_g", 20000)),
                default_band_code=str(contract_cfg.get("default_band_code", "소")),
                bands=tuple((str(b[0]), int(b[1])) for b in bands_cfg),
            )
        )
        for idx, prod in enumerate(config.get("products") or [], start=1):
            item_id = int(prod.get("item_id", idx))
            name = str(prod.get("name", prod.get("code", f"ITEM-{idx}")))
            weight_g = int(prod.get("weight_g", 500))
            max_per_box = int(prod.get("max_per_box", 10))
            dims = tuple(prod.get("dimensions_mm", [200, 150, 100]))
            dim_tuple = (int(dims[0]), int(dims[1]), int(dims[2]))
            spec = PackSpec(
                quantity=1,
                is_packable=True,
                dimensions_mm=dim_tuple,
                weight_g=weight_g,
                invoice_name=name,
                checklist_name=name,
                recommended_material_id=None,
                recommended_material_name=str(prod.get("material_name", "표준박스")),
            )
            self.upsert_item(
                ItemPacking(
                    item_id=item_id,
                    manufacturer_box_qty=None,
                    max_pack_qty=max_per_box,
                    invoice_name=name,
                    checklist_name=name,
                    specs=(spec,),
                    freight_rules=(),
                    packing_group_id=prod.get("packing_group_id"),
                    dimensions_mm=dim_tuple,
                    weight_g=weight_g,
                    category=prod.get("category"),
                    storage_location=prod.get("storage_location"),
                )
            )
            all_codes: list[str] = []
            if prod.get("code"):
                all_codes.append(str(prod["code"]))
            for _acc, sku in (prod.get("channel_codes") or {}).items():
                all_codes.append(str(sku))
            self.upsert_sales_product(
                sales_product_id=idx,
                product_name=name,
                components=[(item_id, str(prod.get("base_unit", "EA")), 1, 1)],
                channel_codes=all_codes,
            )
        return contract_id

    def read_codes(self, codes: tuple[str, ...], *, contract_id: Optional[int] = None) -> MasterSnapshot:
        """Read SKU codes & packing contract directly from ProductMaster.db."""
        cid = contract_id if contract_id is not None else 1
        with self._connect() as conn:
            crow = conn.execute(
                "SELECT * FROM pm_freight_contracts WHERE contract_id = ?",
                (cid,),
            ).fetchone()
            if crow is None:
                crow = conn.execute("SELECT * FROM pm_freight_contracts ORDER BY contract_id LIMIT 1").fetchone()
            if crow is None:
                contract = FreightContract(
                    contract_id=cid,
                    carrier_code="HANJIN",
                    deduction_mm=0,
                    max_size_mm=1600,
                    max_weight_g=20000,
                    default_band_code="소",
                    bands=(("극소", 800), ("소", 1000), ("중", 1200), ("대", 1600)),
                )
            else:
                bands_raw = json.loads(crow["bands_json"])
                contract = FreightContract(
                    contract_id=int(crow["contract_id"]),
                    carrier_code=str(crow["carrier_code"]),
                    deduction_mm=int(crow["deduction_mm"]),
                    max_size_mm=int(crow["max_size_mm"]),
                    max_weight_g=int(crow["max_weight_g"]) if crow["max_weight_g"] is not None else None,
                    default_band_code=str(crow["default_band_code"]),
                    bands=tuple((str(b[0]), int(b[1])) for b in bands_raw),
                )

            item_rows = conn.execute("SELECT * FROM pm_items ORDER BY item_id").fetchall()
            specs_by_item: dict[int, list[PackSpec]] = {}
            for srow in conn.execute("SELECT * FROM pm_pack_specs ORDER BY item_id, spec_id").fetchall():
                d = tuple(srow["dimensions_json"] and json.loads(srow["dimensions_json"]) or [None, None, None])
                specs_by_item.setdefault(int(srow["item_id"]), []).append(
                    PackSpec(
                        quantity=int(srow["quantity"]),
                        is_packable=bool(srow["is_packable"]),
                        dimensions_mm=(d[0], d[1], d[2]),
                        weight_g=int(srow["weight_g"]) if srow["weight_g"] is not None else None,
                        invoice_name=srow["invoice_name"],
                        checklist_name=srow["checklist_name"],
                        recommended_material_id=(
                            int(srow["recommended_material_id"])
                            if srow["recommended_material_id"] is not None
                            else None
                        ),
                        recommended_material_name=srow["recommended_material_name"],
                    )
                )

            items: list[ItemPacking] = []
            item_name_by_id: dict[int, str] = {}
            for ir in item_rows:
                iid = int(ir["item_id"])
                d = tuple(json.loads(ir["dimensions_json"]))
                iname = ir["checklist_name"] or ir["invoice_name"] or f"ITEM-{iid}"
                item_name_by_id[iid] = str(iname)
                items.append(
                    ItemPacking(
                        item_id=iid,
                        manufacturer_box_qty=(
                            int(ir["manufacturer_box_qty"]) if ir["manufacturer_box_qty"] is not None else None
                        ),
                        max_pack_qty=int(ir["max_pack_qty"]) if ir["max_pack_qty"] is not None else None,
                        invoice_name=ir["invoice_name"],
                        checklist_name=ir["checklist_name"],
                        specs=tuple(specs_by_item.get(iid, [])),
                        freight_rules=(),
                        packing_group_id=(
                            int(ir["packing_group_id"]) if ir["packing_group_id"] is not None else None
                        ),
                        dimensions_mm=(d[0], d[1], d[2]),
                        weight_g=int(ir["weight_g"]) if ir["weight_g"] is not None else None,
                        category=ir["category"],
                        storage_location=ir["storage_location"],
                    )
                )

            results: list[CodeLookup] = []
            for code in codes:
                mrow = conn.execute(
                    """
                    SELECT m.sales_product_id, sp.product_name
                    FROM pm_channel_sku_mappings m
                    JOIN pm_sales_products sp ON m.sales_product_id = sp.sales_product_id
                    WHERE m.channel_code = ?
                    """,
                    (code,),
                ).fetchone()
                if mrow is None:
                    results.append(
                        CodeLookup(
                            code=code,
                            status="NOT_FOUND",
                            sales_product_id=None,
                            product_name=None,
                            components=(),
                        )
                    )
                    continue
                sp_id = int(mrow["sales_product_id"])
                crows = conn.execute(
                    """
                    SELECT item_id, base_unit, quantity, display_order
                    FROM pm_sales_components
                    WHERE sales_product_id = ?
                    ORDER BY display_order, item_id
                    """,
                    (sp_id,),
                ).fetchall()
                comps = tuple(
                    Component(
                        item_id=int(cr["item_id"]),
                        item_name=item_name_by_id.get(int(cr["item_id"]), f"ITEM-{cr['item_id']}"),
                        base_unit=str(cr["base_unit"]),
                        quantity=int(cr["quantity"]),
                        display_order=int(cr["display_order"]),
                    )
                    for cr in crows
                )
                results.append(
                    CodeLookup(
                        code=code,
                        status="FOUND",
                        sales_product_id=sp_id,
                        product_name=str(mrow["product_name"]),
                        components=comps,
                    )
                )

        return MasterSnapshot(
            identity=f"sqlite-product-master:{self.db_path.name}",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=tuple(results),
            packing=PackingSnapshot(contract=contract, items=tuple(items)),
        )

    def item_code_map(self) -> dict[int, str]:
        """Return read-only {item_id: primary_channel_code} for natural-sort checklist ordering."""
        mapping: dict[int, str] = {}
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT sc.item_id, MIN(cc.channel_code) AS code
                FROM pm_sales_components sc
                JOIN pm_channel_codes cc ON sc.sales_product_id = cc.sales_product_id
                WHERE cc.channel_code IS NOT NULL AND cc.channel_code != ''
                GROUP BY sc.item_id
                """
            ).fetchall()
            for r in rows:
                mapping[int(r["item_id"])] = str(r["code"]).strip()
        return mapping


_LEGACY_VALID_BANDS = ("S", "A", "B", "C", "D", "E")
_LEGACY_FREIGHT_BANDS = (("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600))


def detect_master_db_schema(db_path: str | Path) -> str:
    """Detect whether an existing SQLite DB uses practical_core (`pm_items`) or legacy (`products`) schema."""
    p = Path(db_path)
    if not p.exists():
        return "new"
    uri = f"{p.resolve().as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10.0)
    try:
        tables = {
            str(r[0])
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
    finally:
        conn.close()
    if "pm_items" in tables:
        return "practical_master"
    if "products" in tables:
        return "legacy_products"
    return "unknown"


class LegacyProductsDbRepo:
    """Strictly read-only adapter for legacy CompanyData ProductsDB.db (`products` table).

    Maps:
    - `item_code` -> channel SKU lookup key (1:1 seller code, e.g. 'A-1')
    - `item_name` / `item_alias` -> invoice_name / checklist_name
    - `product_packs` -> BOM component quantity per ordered unit (in PACKs)
    - `full_box_packs` -> manufacturer_box_qty & max_pack_qty (1 full box capacity in PACKs)
    - `shipping_type` ('S'..'E', default 'C') -> manual freight band rule
    - `packing_group` -> shared integer packing_group_id for combinable items
    """

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.read_only = True
        if not self.db_path.exists():
            raise FileNotFoundError(f"PRODUCTS_DB_NOT_FOUND:{self.db_path}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        try:
            yield conn
        finally:
            conn.close()

    def read_codes(self, codes: tuple[str, ...], *, contract_id: Optional[int] = None) -> MasterSnapshot:
        cid = contract_id if contract_id is not None else 1
        contract = FreightContract(
            contract_id=cid,
            carrier_code="HANJIN",
            deduction_mm=100,
            max_size_mm=1700,
            max_weight_g=None,
            default_band_code="C",
            bands=_LEGACY_FREIGHT_BANDS,
        )
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, item_code, item_name, item_alias, category, manufacturer,
                       shipping_type, full_box_packs, product_packs, sheets_per_pack,
                       is_active, note, packing_group
                FROM products
                ORDER BY is_active DESC, id ASC
                """
            ).fetchall()

        group_ids: dict[str, int] = {}
        items: list[ItemPacking] = []
        code_to_lookup: dict[str, CodeLookup] = {}
        item_name_by_id: dict[int, str] = {}

        for seq_no, r in enumerate(rows, start=1):
            raw_id = int(r["id"]) if r["id"] is not None else seq_no
            # Ensure strictly positive unique item_id even if legacy table has id=0
            item_id = raw_id + 1 if raw_id >= 0 else seq_no + 100000
            while item_id in item_name_by_id:
                item_id += 1

            code = "" if r["item_code"] is None else str(r["item_code"])
            if not code:
                continue
            item_name = str(r["item_name"] or code).strip()
            item_alias = str(r["item_alias"] or "").strip() or item_name
            full_box = int(r["full_box_packs"] or 0)
            prod_packs = int(r["product_packs"] or 1)
            if prod_packs <= 0:
                prod_packs = 1

            band_raw = str(r["shipping_type"] or "").strip().upper()
            band = band_raw if band_raw in _LEGACY_VALID_BANDS else "C"
            pg_raw = str(r["packing_group"] or "").strip()
            pg_id: Optional[int] = None
            if pg_raw:
                if pg_raw not in group_ids:
                    group_ids[pg_raw] = len(group_ids) + 1
                pg_id = group_ids[pg_raw]

            is_active_row = int(r["is_active"]) == 1 if r["is_active"] is not None else False
            # R12-F01 (M07): Inactive products MUST NOT be accepted as FOUND/packable.
            if not is_active_row:
                if code not in code_to_lookup:
                    code_to_lookup[code] = CodeLookup(
                        code=code,
                        status="INACTIVE",
                        sales_product_id=item_id,
                        product_name=item_name,
                        components=(),
                    )
                continue

            # R12-F02 (M11): Never fabricate unregistered dimensions, weight, or PackSpec(quantity=1).
            # When full_box_packs is unregistered (None/0), specs=() lets product_packing apply M11 ALL_QUANTITY (1 box).
            if band != "C":
                max_rule_q = max(full_box, prod_packs, 50)
                freight_rules = tuple(
                    FreightRule(quantity=q, mode="MANUAL", manual_band_code=band)
                    for q in range(1, max_rule_q + 1)
                )
            else:
                freight_rules = ()

            item_name_by_id[item_id] = item_alias
            items.append(
                ItemPacking(
                    item_id=item_id,
                    manufacturer_box_qty=full_box if full_box > 0 else None,
                    max_pack_qty=None,
                    invoice_name=item_name,
                    checklist_name=item_alias,
                    specs=(),
                    freight_rules=freight_rules,
                    packing_group_id=pg_id,
                    dimensions_mm=(None, None, None),
                    weight_g=None,
                    category=str(r["category"] or "") or None,
                    storage_location=None,
                )
            )

            # Active rows appear first due to ORDER BY is_active DESC
            if code not in code_to_lookup:
                code_to_lookup[code] = CodeLookup(
                    code=code,
                    status="FOUND",
                    sales_product_id=item_id,
                    product_name=item_name,
                    components=(
                        Component(
                            item_id=item_id,
                            item_name=item_alias,
                            base_unit="PACK",
                            quantity=prod_packs,
                            display_order=1,
                        ),
                    ),
                )

        results: list[CodeLookup] = []
        for c in codes:
            c_clean = "" if c is None else str(c)
            hit = code_to_lookup.get(c_clean)
            if hit is not None:
                results.append(hit)
            else:
                results.append(
                    CodeLookup(
                        code=c,
                        status="NOT_FOUND",
                        sales_product_id=None,
                        product_name=None,
                        components=(),
                    )
                )

        packing = PackingSnapshot(contract=contract, items=tuple(items))
        return MasterSnapshot(
            identity=f"legacy-products-db:{self.db_path.name}",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=tuple(results),
            packing=packing,
        )

    def item_code_map(self) -> dict[int, str]:
        """Return read-only {item_id: item_code} matching read_codes() item_id assignment."""
        mapping: dict[int, str] = {}
        seen_ids: set[int] = set()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, item_code, is_active
                FROM products
                ORDER BY is_active DESC, id ASC
                """
            ).fetchall()
        for seq_no, r in enumerate(rows, start=1):
            raw_id = int(r["id"]) if r["id"] is not None else seq_no
            item_id = raw_id + 1 if raw_id >= 0 else seq_no + 100000
            while item_id in seen_ids:
                item_id += 1
            code = "" if r["item_code"] is None else str(r["item_code"]).strip()
            if not code:
                continue
            is_active_row = int(r["is_active"]) == 1 if r["is_active"] is not None else False
            if not is_active_row:
                continue
            seen_ids.add(item_id)
            mapping[item_id] = code
        return mapping
