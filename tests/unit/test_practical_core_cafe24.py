"""Cafe24 (CF) Admin API v2 Adapter (Own Mall + MarketPlus Gmarket/Auction) Unit Test Suite.

Covers:
1. OAuth2 rotating refresh_token + atomic `cafe24_tokens.json` cache + HTTP 401 refresh retry + O03 secret masking.
2. Normalization of Cafe24 own mall (`self`) and MarketPlus (`gmarket`, `auction`) orders matching real probe schema:
   `market_id`, `market_order_no`, `shipping_code`, `order_item_code`, `virtual_phone_no` (C11 safe-number priority),
   and multi-`shipping_code` splitting.
3. Exact SKU extraction (M02/M03 without `.strip()`):
   - `self`: `custom_variant_code` -> `custom_product_code` -> `market_custom_variant_code`
   - `gmarket` / `auction`: `custom_variant_code` -> `market_custom_variant_code` -> `custom_product_code`
4. Status & claim fail-closed safety (`N00`/`paid=F`, `N10`/`N20`, `N21`/`N22`, `N30`/`N40`/`N50`, `C40`,
   `C00`/`R00`/`E00`, `market_cancel_request="T"`, `claim_quantity>0`, unknown `Z99`, `MIXED_STATUS_HOLD`).
5. O10 live-write guard (`allow_live_writes=False`), `PUT /api/v2/admin/orders` (`process_status="prepare"`),
   dynamic Hanjin carrier resolution via `GET /api/v2/admin/carriers` (`shipping_carrier`/`shipping_carrier_code`),
   `POST /api/v2/admin/orders/{order_id}/shipments`, and 3-state GET confirm/invoice reconciliation.
6. End-to-end StaffWorkflowController (Sync -> Packing -> Checklist `카페24(CF)` -> Close P -> Hanjin -> Invoice
   Register -> Reconcile -> Order list/search by `market_order_no` & `G마켓` -> Single-order detail lookup ->
   Multi-account `.env` loader `CAFE24_*` + `CF02_*`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from logistics_core.practical_core import (
    Cafe24ChannelAdapter,
    Cafe24Credentials,
    LiveWriteNotApprovedError,
    OperationsDB,
    WorkLogger,
    build_checklist,
    build_hanjin_rows,
    extract_exact_sku_code,
    plan_deliveries_for_orders,
    render_checklist_text,
)
from logistics_core.practical_core.channel_adapters import (
    RawHttpExchange,
    RawHttpResponse,
    _parse_cafe24_order_to_shipments,
)
from logistics_core.practical_core.cli import _load_adapters_and_accounts
from logistics_core.practical_core.staff_ui import (
    StaffWorkflowController,
    list_stored_orders_payload,
)
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)

KST = timezone(timedelta(hours=9))


class _ReadOnlyMasterStub:
    def __init__(
        self,
        contract: FreightContract,
        items: tuple[ItemPacking, ...],
        code_map: dict[str, CodeLookup],
    ) -> None:
        self._contract = contract
        self._items = items
        self._code_map = code_map

    def read_codes(self, codes: tuple[str, ...], *, contract_id: int | None = None) -> MasterSnapshot:
        results = tuple(
            self._code_map.get(
                c,
                CodeLookup(code=c, status="NOT_FOUND", sales_product_id=None, product_name=None, components=()),
            )
            for c in codes
        )
        return MasterSnapshot(
            identity="synthetic-cf-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


def _make_master_stub() -> _ReadOnlyMasterStub:
    contract = FreightContract(
        contract_id=1,
        carrier_code="HANJIN",
        deduction_mm=0,
        max_size_mm=1600,
        max_weight_g=20000,
        default_band_code="소",
        bands=(("극소", 800), ("소", 1000), ("중", 1200), ("대", 1600)),
    )
    items = (
        ItemPacking(
            item_id=101,
            manufacturer_box_qty=None,
            max_pack_qty=10,
            invoice_name="자사몰 테스트상품 A",
            checklist_name="테스트상품 A",
            specs=(
                PackSpec(
                    quantity=1,
                    is_packable=True,
                    dimensions_mm=(200, 150, 100),
                    weight_g=500,
                    invoice_name="자사몰 테스트상품 A",
                    checklist_name="테스트상품 A",
                    recommended_material_id=None,
                    recommended_material_name="A박스",
                ),
            ),
            freight_rules=(),
            packing_group_id=None,
            dimensions_mm=(200, 150, 100),
            weight_g=500,
            category=None,
            storage_location=None,
        ),
        ItemPacking(
            item_id=102,
            manufacturer_box_qty=None,
            max_pack_qty=10,
            invoice_name="마켓플러스 테스트상품 B",
            checklist_name="테스트상품 B",
            specs=(
                PackSpec(
                    quantity=1,
                    is_packable=True,
                    dimensions_mm=(200, 150, 100),
                    weight_g=600,
                    invoice_name="마켓플러스 테스트상품 B",
                    checklist_name="테스트상품 B",
                    recommended_material_id=None,
                    recommended_material_name="B박스",
                ),
            ),
            freight_rules=(),
            packing_group_id=None,
            dimensions_mm=(200, 150, 100),
            weight_g=600,
            category=None,
            storage_location=None,
        ),
    )
    code_map = {
        "A-9a": CodeLookup(
            code="A-9a",
            status="FOUND",
            sales_product_id=1,
            product_name="자사몰 테스트상품 A",
            components=(Component(item_id=101, item_name="테스트상품 A", base_unit="EA", quantity=1, display_order=1),),
        ),
        "A-9": CodeLookup(
            code="A-9",
            status="FOUND",
            sales_product_id=2,
            product_name="마켓플러스 테스트상품 B",
            components=(Component(item_id=102, item_name="테스트상품 B", base_unit="EA", quantity=1, display_order=1),),
        ),
    }
    return _ReadOnlyMasterStub(contract, items, code_map)


def _sample_cf_order(
    *,
    order_id: str = "20261224-0000001",
    shipping_code: str = "S-20261224-0000001-00",
    order_item_code: str = "20261224-0000001-01",
    market_id: str = "self",
    market_order_no: str | None = None,
    order_place_name: str = "쇼핑몰",
    order_status: str = "N10",
    paid: str = "T",
    canceled: str = "F",
    custom_product_code: str | None = "A-9a",
    custom_variant_code: str | None = None,
    market_custom_variant_code: str | None = None,
    quantity: int = 1,
    claim_quantity: int = 0,
    claim_code: str | None = None,
    market_cancel_request: str = "F",
    tracking_no: str | None = None,
    shipping_company_code: str | None = None,
    virtual_phone_no: str | None = None,
    cellphone: str = "010-1111-2222",
    phone: str = "02-111-2222",
    shipped_date: str | None = None,
    extra_items: list[dict] | None = None,
    extra_receivers: list[dict] | None = None,
) -> dict:
    item = {
        "shop_no": 1,
        "item_no": 1450,
        "order_item_code": order_item_code,
        "variant_code": "P00000AA000A",
        "product_no": 100,
        "product_code": "P00000AA",
        "custom_product_code": custom_product_code,
        "custom_variant_code": custom_variant_code,
        "market_custom_variant_code": market_custom_variant_code,
        "product_name": "테스트 상품명",
        "option_value": "",
        "additional_option_value": "",
        "quantity": quantity,
        "claim_quantity": claim_quantity,
        "claim_code": claim_code,
        "market_cancel_request": market_cancel_request,
        "order_status": order_status,
        "status_text": "상품준비중" if order_status == "N10" else order_status,
        "shipping_code": shipping_code,
        "tracking_no": tracking_no,
        "shipping_company_code": shipping_company_code,
        "shipping_company_name": "한진택배" if shipping_company_code else None,
        "ordered_date": "2026-12-24T08:00:00+09:00",
        "shipped_date": shipped_date,
    }
    items = [item] + list(extra_items or [])
    receivers = [
        {
            "shop_no": 1,
            "name": "홍길동",
            "phone": phone,
            "cellphone": cellphone,
            "virtual_phone_no": virtual_phone_no,
            "zipcode": "47015",
            "address1": "부산시 사상구 테스트로 123",
            "address2": "101호",
            "shipping_message": "문앞에 놓아주세요",
            "shipping_code": shipping_code,
        }
    ] + list(extra_receivers or [])
    return {
        "shop_no": 1,
        "currency": "KRW",
        "order_id": order_id,
        "market_id": market_id,
        "market_order_no": market_order_no,
        "order_place_name": order_place_name,
        "order_place_id": market_id,
        "billing_name": "구매자홍",
        "paid": paid,
        "canceled": canceled,
        "order_date": "2026-12-24T08:00:00+09:00",
        "payment_date": "2026-12-24T08:01:00+09:00",
        "shipping_status": "M" if order_status == "N30" else "X",
        "payment_amount": "34500.00",
        "items": items,
        "receivers": receivers,
        "buyer": {
            "shop_no": 1,
            "name": "구매자홍",
            "phone": "010-9999-8888",
            "cellphone": "010-9999-8888",
        },
    }


def _json_resp(status: int, obj: dict, headers: dict[str, str] | None = None) -> RawHttpResponse:
    hdrs = {"content-type": "application/json"}
    if headers:
        hdrs.update(headers)
    return RawHttpResponse(status=status, body=json.dumps(obj, ensure_ascii=False).encode("utf-8"), headers=hdrs)


class TestCafe24AdapterAndIntegration(unittest.TestCase):
    def test_credentials_secret_masking_and_oauth_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cache_path = Path(td) / "cafe24_tokens.json"
            creds = Cafe24Credentials(
                mall_id="mymall",
                client_id="cid_123",
                client_secret="SUPER_SECRET_VALUE",
                refresh_token="RT_INITIAL_1",
                token_cache_path=cache_path,
            )
            rep = repr(creds)
            self.assertNotIn("SUPER_SECRET_VALUE", rep)
            self.assertNotIn("RT_INITIAL_1", rep)

            calls: list[RawHttpExchange] = []
            exp_iso = (datetime.now(KST) + timedelta(hours=2)).isoformat()

            def _sender(ex: RawHttpExchange) -> RawHttpResponse:
                calls.append(ex)
                if ex.url.endswith("/api/v2/oauth/token"):
                    body_str = (ex.body_bytes or b"").decode("utf-8")
                    if "RT_INITIAL_1" in body_str:
                        return _json_resp(
                            200,
                            {
                                "access_token": "AT_FRESH_1",
                                "expires_at": exp_iso,
                                "refresh_token": "RT_ROTATED_2",
                                "refresh_token_expires_at": (datetime.now(KST) + timedelta(days=14)).isoformat(),
                            },
                        )
                    if "RT_ROTATED_2" in body_str:
                        return _json_resp(
                            200,
                            {
                                "access_token": "AT_FRESH_2",
                                "expires_at": exp_iso,
                                "refresh_token": "RT_ROTATED_3",
                            },
                        )
                    return _json_resp(400, {"error": "invalid_grant"})
                if "/api/v2/admin/orders/" in ex.url:
                    if ex.headers.get("Authorization") == "Bearer AT_FRESH_1":
                        # Force HTTP 401 once to verify single auto-refresh + retry
                        return _json_resp(401, {"error": {"message": "token expired"}})
                    self.assertEqual(ex.headers.get("Authorization"), "Bearer AT_FRESH_2")
                    return _json_resp(200, {"order": _sample_cf_order()})
                return _json_resp(404, {"error": "not_found"})

            adapter = Cafe24ChannelAdapter("CF01", creds, http_sender=_sender, sleep_fn=lambda _: None)
            rr = adapter.fetch_order_detail("20261224-0000001")
            self.assertEqual(rr.issues, ())
            self.assertEqual(len(rr.sources), 1)
            self.assertTrue(cache_path.exists())
            saved = json.loads(cache_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["CF01"]["access_token"], "AT_FRESH_2")
            self.assertEqual(saved["CF01"]["refresh_token"], "RT_ROTATED_3")

    def test_marketplus_and_own_mall_normalization_and_exact_sku(self) -> None:
        own = _sample_cf_order(
            order_id="20261224-0000001",
            shipping_code="S-20261224-0000001-00",
            market_id="self",
            market_order_no=None,
            order_place_name="쇼핑몰",
            custom_product_code="A-9a",
            market_custom_variant_code=None,
            virtual_phone_no="0504-1111-2222",
        )
        gm = _sample_cf_order(
            order_id="20261224-0000002",
            shipping_code="S-20261224-0000002-00",
            order_item_code="20261224-0000002-01",
            market_id="gmarket",
            market_order_no="4123456789",
            order_place_name="G마켓",
            custom_product_code=None,
            market_custom_variant_code="A-9",
            virtual_phone_no=None,
        )
        au = _sample_cf_order(
            order_id="20261224-0000003",
            shipping_code="S-20261224-0000003-00",
            order_item_code="20261224-0000003-01",
            market_id="auction",
            market_order_no="5123456789",
            order_place_name="옥션",
            custom_product_code="PARENT-SKU",
            market_custom_variant_code=" A-9 ",  # leading/trailing space preserved (M03)
        )

        s_own, iss_own = _parse_cafe24_order_to_shipments(own)
        s_gm, iss_gm = _parse_cafe24_order_to_shipments(gm)
        s_au, iss_au = _parse_cafe24_order_to_shipments(au)
        self.assertEqual((iss_own, iss_gm, iss_au), ([], [], []))

        self.assertEqual(s_own[0]["marketLabelKo"], "자사몰")
        self.assertEqual(s_own[0]["receiver"]["safeNumber"], "0504-1111-2222")
        self.assertEqual(extract_exact_sku_code("CF", s_own[0]["orderItems"][0]), ("A-9a", "custom_product_code"))

        self.assertEqual(s_gm[0]["marketLabelKo"], "G마켓")
        self.assertEqual(s_gm[0]["marketOrderNo"], "4123456789")
        self.assertEqual(extract_exact_sku_code("CF", s_gm[0]["orderItems"][0]), ("A-9", "market_custom_variant_code"))

        # External market prefers market_custom_variant_code over parent custom_product_code, WITHOUT stripping!
        self.assertEqual(s_au[0]["marketLabelKo"], "옥션")
        self.assertEqual(extract_exact_sku_code("CF", s_au[0]["orderItems"][0]), (" A-9 ", "market_custom_variant_code"))

    def test_status_and_claim_fail_closed_safety(self) -> None:
        master = _make_master_stub()
        cases = [
            ("unpaid", _sample_cf_order(order_id="O-UNPAID", shipping_code="S-UNPAID", paid="F", order_status="N10"), "EXCLUDED"),
            ("n00", _sample_cf_order(order_id="O-N00", shipping_code="S-N00", order_status="N00"), "EXCLUDED"),
            ("n10", _sample_cf_order(order_id="O-N10", shipping_code="S-N10", order_status="N10"), "PLANNED"),
            ("n20", _sample_cf_order(order_id="O-N20", shipping_code="S-N20", order_status="N20"), "PLANNED"),
            ("n21", _sample_cf_order(order_id="O-N21", shipping_code="S-N21", order_status="N21"), "HELD"),
            ("n22", _sample_cf_order(order_id="O-N22", shipping_code="S-N22", order_status="N22"), "HELD"),
            ("n30", _sample_cf_order(order_id="O-N30", shipping_code="S-N30", order_status="N30"), "EXCLUDED"),
            ("c40", _sample_cf_order(order_id="O-C40", shipping_code="S-C40", order_status="C40"), "EXCLUDED"),
            ("c00", _sample_cf_order(order_id="O-C00", shipping_code="S-C00", order_status="C00"), "HELD"),
            ("r00", _sample_cf_order(order_id="O-R00", shipping_code="S-R00", order_status="R00"), "HELD"),
            ("e00", _sample_cf_order(order_id="O-E00", shipping_code="S-E00", order_status="E00"), "HELD"),
            ("mk_cancel", _sample_cf_order(order_id="O-MKC", shipping_code="S-MKC", order_status="N10", market_cancel_request="T"), "HELD"),
            ("partial_clm", _sample_cf_order(order_id="O-PCLM", shipping_code="S-PCLM", order_status="N10", quantity=2, claim_quantity=1), "HELD"),
            ("unknown", _sample_cf_order(order_id="O-UNK", shipping_code="S-UNK", order_status="Z99"), "HELD"),
            ("missing_sku", _sample_cf_order(order_id="O-NOSKU", shipping_code="S-NOSKU", custom_product_code=None), "HELD"),
            (
                "mixed_n10_n30",
                _sample_cf_order(
                    order_id="O-MIX",
                    shipping_code="S-MIX",
                    order_status="N10",
                    extra_items=[
                        {
                            "order_item_code": "O-MIX-02",
                            "custom_product_code": "A-9a",
                            "quantity": 1,
                            "order_status": "N30",
                            "shipping_code": "S-MIX",
                        }
                    ],
                ),
                "HELD",
            ),
        ]

        order_rows = []
        for idx, (_name, raw_ord, _expected) in enumerate(cases, start=1):
            ships, issues = _parse_cafe24_order_to_shipments(raw_ord)
            self.assertEqual(issues, [])
            order_rows.append(
                {
                    "order_pk": idx,
                    "external_order_id": raw_ord["order_id"],
                    "doc": {"orderId": raw_ord["order_id"], "shipments": ships},
                }
            )

        planned = plan_deliveries_for_orders(
            account_code="CF01",
            channel_prefix="CF",
            orders=order_rows,
            master_repo=master,
            contract_id=1,
        )
        by_oid = {p.external_order_id: p for p in planned}
        for name, raw_ord, expected in cases:
            self.assertEqual(by_oid[raw_ord["order_id"]].status, expected, msg=f"case={name} got={by_oid[raw_ord['order_id']]}")

    def test_o10_guard_confirm_dispatch_carrier_lookup_and_reconcile(self) -> None:
        creds = Cafe24Credentials(
            mall_id="mymall",
            client_id="cid",
            client_secret="csec",
            access_token="STATIC_AT",
        )
        ro_adapter = Cafe24ChannelAdapter("CF01", creds, http_sender=lambda _: _json_resp(200, {}), allow_live_writes=False)
        with self.assertRaises(LiveWriteNotApprovedError):
            ro_adapter.make_confirm_fn()("S-1", {"orderId": "O-1", "orderItemCodes": ["O-1-01"]})
        with self.assertRaises(LiveWriteNotApprovedError):
            ro_adapter.make_invoice_register_fn()("S-1", "412345678901", {"orderId": "O-1", "orderItemCodes": ["O-1-01"]})

        # Live-write enabled adapter with mock Cafe24 server
        state = {
            "order_status": "N10",
            "tracking_no": None,
            "shipping_company_code": None,
            "put_bodies": [],
            "post_bodies": [],
            "carriers_calls": 0,
        }

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            parsed_url = urlparse(ex.url)
            if ex.method == "PUT" and parsed_url.path == "/api/v2/admin/orders":
                body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                state["put_bodies"].append(body)
                state["order_status"] = "N20"
                req0 = body["requests"][0]
                return _json_resp(
                    200,
                    {"orders": [{"order_id": req0["order_id"], "order_item_code": req0["order_item_code"]}]},
                )
            if ex.method == "GET" and parsed_url.path == "/api/v2/admin/carriers":
                state["carriers_calls"] += 1
                return _json_resp(
                    200,
                    {
                        "carriers": [
                            {"carrier_id": 1, "shipping_carrier_code": "0001", "shipping_carrier": "자체배송"},
                            {"carrier_id": 4, "shipping_carrier_code": "0018", "shipping_carrier": "한진택배"},
                        ]
                    },
                )
            if ex.method == "POST" and parsed_url.path == "/api/v2/admin/orders/20261224-0000001/shipments":
                body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                state["post_bodies"].append(body)
                state["order_status"] = "N30"
                state["tracking_no"] = body["request"]["tracking_no"]
                state["shipping_company_code"] = body["request"]["shipping_company_code"]
                return _json_resp(
                    201,
                    {
                        "shipment": {
                            "order_id": "20261224-0000001",
                            "shipping_code": "S-20261224-0000001-00",
                            "tracking_no": state["tracking_no"],
                            "shipping_company_code": state["shipping_company_code"],
                            "order_item_code": body["request"]["order_item_code"],
                        }
                    },
                )
            if ex.method == "GET" and parsed_url.path == "/api/v2/admin/orders/20261224-0000001":
                return _json_resp(
                    200,
                    {
                        "order": _sample_cf_order(
                            order_status=state["order_status"],
                            tracking_no=state["tracking_no"],
                            shipping_company_code=state["shipping_company_code"],
                        )
                    },
                )
            return _json_resp(404, {"error": "not_found"})

        adapter = Cafe24ChannelAdapter("CF01", creds, http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        ctx_payload = {
            "orderId": "20261224-0000001",
            "shopNo": 1,
            "orderItemCodes": ["20261224-0000001-01"],
            "orderItems": [{"orderItemCode": "20261224-0000001-01", "itemStatus": "PAYED", "rawOrderStatus": "N10"}],
            "frozenLineQtys": [("20261224-0000001-01", 1)],
        }
        lookup = lambda dk: ctx_payload if dk == "S-20261224-0000001-00" else None

        # Pre-confirm reconcile -> False
        self.assertIs(adapter.make_confirm_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00"), False)
        self.assertEqual(
            adapter.make_invoice_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00", "412345678901").status,
            "NOT_REGISTERED",
        )

        # Confirm -> PUT /api/v2/admin/orders with process_status="prepare"
        cf_res = adapter.make_confirm_fn(order_lookup_fn=lookup)("S-20261224-0000001-00", ctx_payload)
        self.assertEqual(cf_res.outcome, "CONFIRMED")
        self.assertEqual(state["put_bodies"][0]["requests"][0]["process_status"], "prepare")
        self.assertEqual(state["put_bodies"][0]["requests"][0]["order_item_code"], ["20261224-0000001-01"])
        self.assertIs(adapter.make_confirm_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00"), True)

        # Register invoice -> resolves Hanjin "0018" from /carriers -> POST /orders/{oid}/shipments
        inv_res = adapter.make_invoice_register_fn(order_lookup_fn=lookup)(
            "S-20261224-0000001-00", "412345678901", ctx_payload
        )
        self.assertEqual(inv_res.outcome, "REGISTERED")
        self.assertEqual(state["carriers_calls"], 1)
        self.assertEqual(state["post_bodies"][0]["request"]["shipping_company_code"], "0018")
        self.assertEqual(state["post_bodies"][0]["request"]["tracking_no"], "412345678901")
        self.assertEqual(state["post_bodies"][0]["request"]["status"], "shipping")

        # Reconcile our invoice vs external manual dispatch
        rec_our = adapter.make_invoice_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00", "412345678901")
        self.assertEqual(rec_our.status, "CONFIRMED_OUR_INVOICE")
        rec_ext = adapter.make_invoice_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00", "999999999999")
        self.assertEqual(rec_ext.status, "EXTERNAL_MANUAL_DISPATCH")

        # Fail-closed if N21 standby has tracking_no (undispatched)
        state["order_status"] = "N21"
        rec_n21 = adapter.make_invoice_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00", "412345678901")
        self.assertEqual(rec_n21.status, "UNVERIFIABLE")

    def test_end_to_end_workflow_and_marketplus_ui_search(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops.db")
            logger = WorkLogger()
            master = _make_master_stub()

            live_orders = {
                "20261224-0000001": _sample_cf_order(
                    order_id="20261224-0000001",
                    shipping_code="S-20261224-0000001-00",
                    order_item_code="20261224-0000001-01",
                    market_id="self",
                    order_place_name="쇼핑몰",
                    custom_product_code="A-9a",
                    virtual_phone_no="0504-7777-8888",
                ),
                "20261224-0000002": _sample_cf_order(
                    order_id="20261224-0000002",
                    shipping_code="S-20261224-0000002-00",
                    order_item_code="20261224-0000002-01",
                    market_id="gmarket",
                    market_order_no="4987654321",
                    order_place_name="G마켓",
                    custom_product_code=None,
                    market_custom_variant_code="A-9",
                ),
                "20261224-0000003": _sample_cf_order(
                    order_id="20261224-0000003",
                    shipping_code="S-20261224-0000003-00",
                    order_item_code="20261224-0000003-01",
                    market_id="auction",
                    market_order_no="5123456789",
                    order_place_name="옥션",
                    order_status="N30",
                    custom_product_code=None,
                    market_custom_variant_code="A-9",
                    tracking_no="412345678999",
                    shipping_company_code="0018",
                    shipped_date="2026-12-24T08:30:00+09:00",
                ),
            }

            def _sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": list(live_orders.values()), "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    oid = u.path.rsplit("/", 1)[-1]
                    if oid in live_orders:
                        return _json_resp(200, {"order": live_orders[oid]})
                    return _json_resp(404, {"error": "not_found"})
                if ex.method == "GET" and u.path == "/api/v2/admin/carriers":
                    return _json_resp(
                        200,
                        {"carriers": [{"carrier_id": 4, "shipping_carrier_code": "0018", "shipping_carrier": "한진택배"}]},
                    )
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    updated_ords = []
                    for r in body.get("requests", []):
                        oid = r["order_id"]
                        if oid in live_orders:
                            for it in live_orders[oid]["items"]:
                                it["order_status"] = "N20"
                            updated_ords.append({"order_id": oid, "order_item_code": r.get("order_item_code", [])})
                    return _json_resp(200, {"orders": updated_ords})
                if ex.method == "POST" and u.path.endswith("/shipments"):
                    oid = u.path.split("/")[5]
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    trk = body["request"]["tracking_no"]
                    car = body["request"]["shipping_company_code"]
                    sc_val = ""
                    if oid in live_orders:
                        for it in live_orders[oid]["items"]:
                            sc_val = str(it.get("shipping_code") or sc_val)
                            it["order_status"] = "N30"
                            it["tracking_no"] = trk
                            it["shipping_company_code"] = car
                            it["shipped_date"] = "2026-12-24T10:00:00+09:00"
                    return _json_resp(
                        201,
                        {
                            "shipment": {
                                "order_id": oid,
                                "shipping_code": sc_val,
                                "tracking_no": trk,
                                "shipping_company_code": car,
                                "order_item_code": body["request"].get("order_item_code", []),
                            }
                        },
                    )
                return _json_resp(404, {"error": "not_found"})

            # Load CF01 + CF02 via multi-account env loader
            adapters = _load_adapters_and_accounts(
                db,
                {},
                allow_live_writes=True,
                env_map={
                    "COMPANY_NAME": "테스트상사",
                    "CAFE24_MALL_ID": "mymall",
                    "CAFE24_CLIENT_ID": "cid_main",
                    "CAFE24_CLIENT_SECRET": "csec_main",
                    "CAFE24_ACCESS_TOKEN": "AT_MAIN",
                    "CF02_MALL_ID": "submall",
                    "CF02_ACCESS_TOKEN": "AT_SUB",
                },
                token_cache_dir=Path(td),
            )
            self.assertIn("CF01", adapters)
            self.assertIn("CF02", adapters)
            self.assertEqual(adapters["CF02"].credentials.client_id, "cid_main")
            self.assertEqual(adapters["CF01"].credentials.token_cache_path, Path(td) / "cafe24_tokens.json")

            # Attach mock transport to CF01
            cf01 = Cafe24ChannelAdapter(
                "CF01",
                adapters["CF01"].credentials,
                http_sender=_sender,
                allow_live_writes=True,
                sleep_fn=lambda _: None,
            )
            wf = StaffWorkflowController(db, logger, adapters={"CF01": cf01}, master_repo=master, contract_id=1)
            wd = date(2026, 12, 24)

            # 1) Day Start Sync
            sync_res = wf.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            self.assertEqual(sync_res["status"], "SUCCESS")

            # 2) Order list UI & search by MarketPlus label and market_order_no
            listed_all = list_stored_orders_payload(db, account_code="CF01")
            self.assertEqual(listed_all["total"], 3)
            by_oid_list = {o["external_order_id"]: o for o in listed_all["orders"]}
            self.assertEqual(by_oid_list["20261224-0000001"]["market_label_ko"], "자사몰")
            self.assertEqual(by_oid_list["20261224-0000002"]["market_label_ko"], "G마켓")
            self.assertEqual(by_oid_list["20261224-0000002"]["market_order_no"], "4987654321")
            self.assertEqual(by_oid_list["20261224-0000003"]["market_label_ko"], "옥션")

            search_gm = list_stored_orders_payload(db, account_code="CF01", q="G마켓")
            self.assertEqual([o["external_order_id"] for o in search_gm["orders"]], ["20261224-0000002"])
            search_mno = list_stored_orders_payload(db, account_code="CF01", q="4987654321")
            self.assertEqual([o["external_order_id"] for o in search_mno["orders"]], ["20261224-0000002"])

            # 3) Single-order detail lookup by MarketPlus market_order_no
            sd = wf.fetch_single_order_detail("CF01", "4987654321", wd)
            self.assertEqual(sd["status"], "SUCCESS")

            # 4) Checklist renders 카페24(CF) with 2 open orders (self + gmarket; auction N30 excluded)
            _aid, _ch, acc_orders = wf._load_account_orders("CF01")
            planned = plan_deliveries_for_orders(
                account_code="CF01", channel_prefix="CF", orders=acc_orders, master_repo=master, contract_id=1
            )
            ck = build_checklist(
                planned,
                title="CF 테스트",
                mode="UNCLOSED_REMAINING",
                failed_or_missing_accounts=(),
            )
            self.assertEqual(ck.planned_delivery_count, 2)
            self.assertIn("CF", ck.by_channel_rows)
            self.assertIn("카페24(CF)", render_checklist_text(ck))

            # 5) Close Run P (confirm N10 -> N20) + Hanjin rows (safe number priority!)
            close_res = wf.execute_close("CF01", wd, "P")
            self.assertEqual(close_res["status"], "SUCCESS")
            run_id = close_res["run_id"]
            _rev, hrows = build_hanjin_rows(db, run_id)
            self.assertEqual(len(hrows), 2)
            by_dkey_h = {r["delivery_key"]: r for r in hrows}
            self.assertEqual(by_dkey_h["S-20261224-0000001-00"]["receiver_tel"], "0504-7777-8888")
            self.assertEqual(by_dkey_h["S-20261224-0000002-00"]["receiver_tel"], "010-1111-2222")

            # 6) Import Hanjin tracking + Register invoices (POST /orders/{oid}/shipments)
            imp = wf.import_hanjin_rows(
                run_id,
                [
                    {
                        "run_id": run_id,
                        "revision_no": 1,
                        "external_order_id": "20261224-0000001",
                        "delivery_key": "S-20261224-0000001-00",
                        "box_seq": 1,
                        "tracking_no": "412345678901",
                    },
                    {
                        "run_id": run_id,
                        "revision_no": 1,
                        "external_order_id": "20261224-0000002",
                        "delivery_key": "S-20261224-0000002-00",
                        "box_seq": 1,
                        "tracking_no": "412345678902",
                    },
                ],
            )
            self.assertEqual(imp["matched_boxes"], 2)
            reg_res = wf.register_invoices("CF01", wd, run_id)
            self.assertEqual(reg_res["status"], "SUCCESS")
            self.assertEqual(reg_res["registered_count"], 2)

    def test_p0_01_02_03_04_write_body_reconcile_post_freeze_and_multiship(self) -> None:
        creds = Cafe24Credentials(
            mall_id="mymall",
            client_id="cid",
            client_secret="csec",
            access_token="STATIC_AT",
            carrier_code="0018",
        )
        ctx_payload = {
            "orderId": "20261224-0000001",
            "shopNo": 1,
            "orderItemCodes": ["20261224-0000001-01"],
            "orderItems": [
                {"orderItemCode": "20261224-0000001-01", "itemStatus": "PAYED", "rawOrderStatus": "N10", "quantity": 1}
            ],
            "frozenLineQtys": [("20261224-0000001-01", 1)],
        }
        lookup = lambda dk: ctx_payload if dk == "S-20261224-0000001-00" else None

        # P0-01: HTTP 200 with error envelope -> FAILED; HTTP 200 with empty orders/shipment -> UNKNOWN
        err_adapter = Cafe24ChannelAdapter(
            "CF01", creds, http_sender=lambda _: _json_resp(200, {"error": {"code": 422}}), allow_live_writes=True
        )
        self.assertEqual(
            err_adapter.make_confirm_fn(order_lookup_fn=lookup, require_remote_precheck=False)(
                "S-20261224-0000001-00", ctx_payload
            ).outcome,
            "FAILED",
        )
        self.assertEqual(
            err_adapter.make_invoice_register_fn(order_lookup_fn=lookup, require_remote_precheck=False)(
                "S-20261224-0000001-00", "412345678901", ctx_payload
            ).outcome,
            "FAILED",
        )

        empty_adapter = Cafe24ChannelAdapter(
            "CF01", creds, http_sender=lambda _: _json_resp(200, {"orders": []}), allow_live_writes=True
        )
        self.assertEqual(
            empty_adapter.make_confirm_fn(order_lookup_fn=lookup, require_remote_precheck=False)(
                "S-20261224-0000001-00", ctx_payload
            ).outcome,
            "UNKNOWN",
        )
        self.assertEqual(
            empty_adapter.make_invoice_register_fn(order_lookup_fn=lookup, require_remote_precheck=False)(
                "S-20261224-0000001-00", "412345678901", ctx_payload
            ).outcome,
            "UNKNOWN",
        )

        # P0-02: Invoice GET reconcile MUST return UNVERIFIABLE when market_cancel_request="T" or claim_quantity=1
        for label, extra_kw in (
            ("mk_cancel", {"order_status": "N20", "market_cancel_request": "T"}),
            ("claim_qty", {"order_status": "N20", "claim_quantity": 1}),
            ("qty_changed", {"order_status": "N20", "quantity": 2}),
        ):
            clm_adapter = Cafe24ChannelAdapter(
                "CF01",
                creds,
                http_sender=lambda _ex, kw=extra_kw: _json_resp(200, {"order": _sample_cf_order(**kw)}),
                allow_live_writes=True,
            )
            rec = clm_adapter.make_invoice_reconcile_fn(order_lookup_fn=lookup)("S-20261224-0000001-00", "412345678901")
            self.assertEqual(rec.status, "UNVERIFIABLE", msg=label)

        # P0-03: Post-freeze N21/N22/N30 MUST block invoice register in BOTH InvoiceService and adapter register_fn
        for bad_st in ("N21", "N22", "N30"):
            bad_ctx = {
                "orderId": "20261224-0000001",
                "shopNo": 1,
                "orderItemCodes": ["20261224-0000001-01"],
                "orderItems": [
                    {"orderItemCode": "20261224-0000001-01", "itemStatus": "SHIPPING_HOLD" if bad_st == "N22" else ("SHIPPING_STANDBY" if bad_st == "N21" else "DELIVERING"), "rawOrderStatus": bad_st}
                ],
            }
            post_calls: list[str] = []
            a_bad = Cafe24ChannelAdapter(
                "CF01",
                creds,
                http_sender=lambda ex: (post_calls.append(ex.url) or _json_resp(201, {"shipment": {"order_id": "20261224-0000001"}})),
                allow_live_writes=True,
            )
            r_bad = a_bad.make_invoice_register_fn(order_lookup_fn=lambda _dk, c=bad_ctx: c)(
                "S-20261224-0000001-00", "412345678901", bad_ctx
            )
            self.assertEqual(r_bad.outcome, "FAILED", msg=bad_st)
            self.assertEqual(post_calls, [], msg=bad_st)

        # P0-03 end-to-end InvoiceService block + P0-04 multi-shipping_code claim & item removal persistence
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops.db")
            logger = WorkLogger()
            master = _make_master_stub()
            _load_adapters_and_accounts(
                db,
                {},
                allow_live_writes=True,
                env_map={
                    "CAFE24_MALL_ID": "mymall",
                    "CAFE24_CLIENT_ID": "cid",
                    "CAFE24_CLIENT_SECRET": "csec",
                    "CAFE24_ACCESS_TOKEN": "STATIC_AT",
                    "CAFE24_CARRIER_CODE": "0018",
                },
                token_cache_dir=Path(td),
            )

            multi_v1 = _sample_cf_order(
                order_id="20261224-0000010",
                shipping_code="S-MULTI-1",
                order_item_code="20261224-0000010-01",
                order_status="N10",
                custom_product_code="A-9a",
                extra_items=[
                    {
                        "shop_no": 1,
                        "order_item_code": "20261224-0000010-02",
                        "custom_product_code": "A-9a",
                        "product_name": "품목 B",
                        "quantity": 1,
                        "claim_quantity": 0,
                        "order_status": "N10",
                        "shipping_code": "S-MULTI-1",
                        "ordered_date": "2026-12-01T10:00:00+09:00",
                    },
                    {
                        "shop_no": 1,
                        "order_item_code": "20261224-0000010-03",
                        "custom_product_code": "A-9a",
                        "product_name": "배송 T 품목",
                        "quantity": 1,
                        "claim_quantity": 0,
                        "order_status": "N30",
                        "shipping_code": "S-MULTI-2",
                        "shipped_date": "2026-12-02T12:00:00+09:00",
                    },
                ],
                extra_receivers=[
                    {
                        "shop_no": 1,
                        "name": "홍길동2",
                        "cellphone": "010-2222-3333",
                        "zipcode": "47015",
                        "address1": "부산시 테스트로 2",
                        "address2": "202호",
                        "shipping_code": "S-MULTI-2",
                    }
                ],
            )
            multi_v1["order_date"] = "2026-12-01T10:00:00+09:00"
            multi_v1["payment_date"] = "2026-12-01T10:01:00+09:00"

            multi_state = {"order": multi_v1}
            post_hits: list[str] = []

            def _multi_sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": [multi_state["order"]], "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    return _json_resp(200, {"order": multi_state["order"]})
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    for it in multi_state["order"]["items"]:
                        if it["shipping_code"] == "S-MULTI-1":
                            it["order_status"] = "N20"
                    return _json_resp(
                        200,
                        {"orders": [{"order_id": "20261224-0000010", "order_item_code": body["requests"][0]["order_item_code"]}]},
                    )
                if ex.method == "POST" and u.path.endswith("/shipments"):
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    post_hits.append(ex.url)
                    return _json_resp(
                        201,
                        {
                            "shipment": {
                                "order_id": "20261224-0000010",
                                "shipping_code": "S-MULTI-1",
                                "tracking_no": body["request"]["tracking_no"],
                                "shipping_company_code": body["request"]["shipping_company_code"],
                            }
                        },
                    )
                return _json_resp(404, {"error": "not_found"})

            cf = Cafe24ChannelAdapter("CF01", creds, http_sender=_multi_sender, allow_live_writes=True, sleep_fn=lambda _: None)
            wf = StaffWorkflowController(db, logger, adapters={"CF01": cf}, master_repo=master, contract_id=1)
            wd = date(2026, 12, 24)

            self.assertEqual(wf.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")["status"], "SUCCESS")
            # Re-ingest identical data -> 0 updates (D01/D07)
            s2 = wf.run_day_start_or_sync("CF01", wd, mode="SYNC", scope="INCREMENTAL")
            self.assertEqual(s2["orders_updated"], 0)

            # Freeze S-MULTI-1 before mutating it
            cl = wf.execute_close("CF01", wd, "P")
            self.assertEqual(cl["status"], "SUCCESS")
            rid = cl["run_id"]
            wf.import_hanjin_rows(
                rid,
                [
                    {
                        "run_id": rid,
                        "revision_no": 1,
                        "external_order_id": "20261224-0000010",
                        "delivery_key": "S-MULTI-1",
                        "box_seq": 1,
                        "tracking_no": "412345678901",
                    }
                ],
            )

            # Now mutate S-MULTI-1 to N22 (SHIPPING_HOLD) -> P0-03 must block POST!
            multi_n22 = json.loads(json.dumps(multi_state["order"]))
            for it in multi_n22["items"]:
                if it["shipping_code"] == "S-MULTI-1":
                    it["order_status"] = "N22"
            multi_state["order"] = multi_n22
            wf.run_day_start_or_sync("CF01", wd, mode="SYNC", scope="INCREMENTAL")
            reg_blocked = wf.register_invoices("CF01", wd, rid)
            self.assertEqual(reg_blocked["registered_count"], 0)
            self.assertEqual(post_hits, [])

            # P0-04: Now remove item -02 AND set market_cancel_request="T" on -01 (timestamps unchanged at Dec 1!)
            multi_v2 = json.loads(json.dumps(multi_v1))
            multi_v2["items"] = [it for it in multi_v2["items"] if it["order_item_code"] != "20261224-0000010-02"]
            multi_v2["items"][0]["market_cancel_request"] = "T"
            multi_state["order"] = multi_v2
            wf.run_day_start_or_sync("CF01", wd, mode="SYNC", scope="INCREMENTAL")
            _aid, _ch, stored = wf._load_account_orders("CF01")
            s1 = next(sh for sh in stored[0]["doc"]["shipments"] if sh["shipmentBoxId"] == "S-MULTI-1")
            self.assertEqual(s1["claimStatus"], "CANCEL_REQUEST")
            self.assertEqual([it["orderItemCode"] for it in s1["orderItems"]], ["20261224-0000010-01"])

    def test_p1_and_p2_concurrency_checkpoints_pagelimit_shopno_carrier_sku_and_detail(self) -> None:
        import concurrent.futures

        # P1-01 & P2-03: Concurrent multi-account refresh preserves BOTH accounts + mall_id mismatch ignored
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "cafe24_tokens.json"
            cpath.write_text(
                json.dumps({"CF01": {"mall_id": "WRONG_MALL", "access_token": "BAD_AT", "expires_at": "2099-01-01T00:00:00+09:00", "refresh_token": "BAD_RT"}}),
                encoding="utf-8",
            )
            exp_iso = (datetime.now(KST) + timedelta(hours=2)).isoformat()

            def _mk_oauth_sender(tag: str):
                def _s(ex: RawHttpExchange) -> RawHttpResponse:
                    if ex.url.endswith("/api/v2/oauth/token"):
                        body_s = (ex.body_bytes or b"").decode("utf-8")
                        self.assertNotIn("BAD_RT", body_s)
                        return _json_resp(200, {"access_token": f"AT_{tag}", "refresh_token": f"RT_{tag}_NEW", "expires_at": exp_iso})
                    return _json_resp(200, {"orders": []})
                return _s

            a1 = Cafe24ChannelAdapter(
                "CF01",
                Cafe24Credentials("mall1", "cid1", "sec1", refresh_token="RT_1", token_cache_path=cpath),
                http_sender=_mk_oauth_sender("1"),
                sleep_fn=lambda _: None,
            )
            a2 = Cafe24ChannelAdapter(
                "CF02",
                Cafe24Credentials("mall2", "cid2", "sec2", refresh_token="RT_2", token_cache_path=cpath),
                http_sender=_mk_oauth_sender("2"),
                sleep_fn=lambda _: None,
            )
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(a1._ensure_access_token)
                f2 = pool.submit(a2._ensure_access_token)
                self.assertEqual(f1.result(), "AT_1")
                self.assertEqual(f2.result(), "AT_2")
            saved = json.loads(cpath.read_text(encoding="utf-8"))
            self.assertIn("CF01", saved)
            self.assertIn("CF02", saved)
            self.assertEqual(saved["CF01"]["mall_id"], "mall1")
            self.assertEqual(saved["CF02"]["mall_id"], "mall2")

        # P1-03: max_pages reached with full page -> PAGE_LIMIT_EXCEEDED & terminal=False
        creds1 = Cafe24Credentials("mymall", "cid", "csec", access_token="AT", shop_no=2)
        full_page = [_sample_cf_order(order_id=f"O-{i}", shipping_code=f"S-{i}", order_item_code=f"O-{i}-01") for i in range(2)]
        for o in full_page:
            o["shop_no"] = 2
            o["items"][0]["shop_no"] = 2
        seen_urls: list[str] = []

        def _page_sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            return _json_resp(200, {"orders": full_page})

        a_pg = Cafe24ChannelAdapter("CF01", creds1, http_sender=_page_sender, sleep_fn=lambda _: None)
        rr_pg, _ = a_pg._fetch_orders_date_window(
            "CF_ORDERS_ORDER_DATE",
            date_type="order_date",
            start_d=date(2026, 12, 20),
            end_d=date(2026, 12, 24),
            page_limit=2,
            max_pages=2,
        )
        self.assertIn("PAGE_LIMIT_EXCEEDED", rr_pg.issues)
        self.assertFalse(rr_pg.terminal)
        self.assertFalse(rr_pg.collection_complete)
        # P1-05: shop_no=2 passed in query params
        self.assertTrue(all("shop_no=2" in u for u in seen_urls))

        # P1-05: shop_no=1 order rejected when expected_shop_no=2
        ships_wrong_shop, iss_wrong_shop = _parse_cafe24_order_to_shipments(_sample_cf_order(), expected_shop_no=2)
        self.assertEqual(ships_wrong_shop, [])
        self.assertIn("SHOP_NO_MISMATCH", iss_wrong_shop)

        # P1-06: receiver shipping_code mismatch & missing order_item_code fail closed
        bad_recv_ord = _sample_cf_order()
        bad_recv_ord["receivers"][0]["shipping_code"] = "S-OTHER-999"
        _, iss_recv = _parse_cafe24_order_to_shipments(bad_recv_ord)
        self.assertIn("RECEIVER_SHIPPING_CODE_MISMATCH", iss_recv)
        missing_oic_ord = _sample_cf_order(order_item_code="")
        _, iss_oic = _parse_cafe24_order_to_shipments(missing_oic_ord)
        self.assertIn("MISSING_LINE_ID", iss_oic)

        # P1-07: /carriers 503 during invoice reconcile -> UNVERIFIABLE (NEVER EXTERNAL_MANUAL_DISPATCH!)
        creds_no_car = Cafe24Credentials("mymall", "cid", "csec", access_token="AT")

        def _car503_sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/carriers" in ex.url:
                return _json_resp(503, {"error": "down"})
            return _json_resp(
                200,
                {
                    "order": _sample_cf_order(
                        order_status="N30", tracking_no="412345678901", shipping_company_code="0018"
                    )
                },
            )

        a_car = Cafe24ChannelAdapter("CF01", creds_no_car, http_sender=_car503_sender, sleep_fn=lambda _: None)
        rec_503 = a_car.make_invoice_reconcile_fn(
            order_lookup_fn=lambda _dk: {
                "orderId": "20261224-0000001",
                "orderItemCodes": ["20261224-0000001-01"],
                "frozenLineQtys": [("20261224-0000001-01", 1)],
            }
        )("S-20261224-0000001-00", "412345678901")
        self.assertEqual(rec_503.status, "UNVERIFIABLE")
        self.assertEqual(rec_503.detail, "CF_RECONCILE_CARRIER_CODE_UNAVAILABLE")

        # P2-01 & P2-02: 401 forced-refresh failure returns structured issue without crashing & strips raw OAuth error
        creds_401 = Cafe24Credentials("mymall", "cid", "csec", refresh_token="RT_EXPIRED", access_token="AT_OLD")

        def _401_sender(ex: RawHttpExchange) -> RawHttpResponse:
            if ex.url.endswith("/api/v2/oauth/token"):
                return _json_resp(400, {"error": "LEAKY_SECRET_TOKEN_XYZ"})
            return _json_resp(401, {"error": "expired"})

        a_401 = Cafe24ChannelAdapter("CF01", creds_401, http_sender=_401_sender, sleep_fn=lambda _: None)
        rr_401 = a_401.fetch_order_detail("20261224-0000001")
        self.assertFalse(rr_401.terminal)
        self.assertTrue(any("AUTH" in iss for iss in rr_401.issues))
        self.assertFalse(any("LEAKY_SECRET_TOKEN_XYZ" in iss for iss in rr_401.issues))

        # P2-05: Unrelated order_id returned on fetch_order_detail -> ORDER_ID_MISMATCH
        a_mismatch = Cafe24ChannelAdapter(
            "CF01",
            Cafe24Credentials("mymall", "cid", "csec", access_token="AT"),
            http_sender=lambda _: _json_resp(200, {"order": _sample_cf_order(order_id="UNRELATED-999")}),
            sleep_fn=lambda _: None,
        )
        rr_mis = a_mismatch.fetch_order_detail("REQUESTED-001")
        self.assertIn("ORDER_ID_MISMATCH", rr_mis.issues)
        self.assertFalse(rr_mis.terminal)
        self.assertEqual(rr_mis.sources, ())

        # P1-02 & P2-04: Date range checkpoint advancement + Staff UI exact whitespace SKU preservation
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops.db")
            logger = WorkLogger()
            master = _make_master_stub()
            _load_adapters_and_accounts(
                db,
                {},
                env_map={
                    "CAFE24_MALL_ID": "mymall",
                    "CAFE24_CLIENT_ID": "cid",
                    "CAFE24_CLIENT_SECRET": "csec",
                    "CAFE24_ACCESS_TOKEN": "AT",
                },
                token_cache_dir=Path(td),
            )
            ws_ord = _sample_cf_order(
                order_id="20261224-0000055",
                shipping_code="S-WS-1",
                order_item_code="20261224-0000055-01",
                market_id="gmarket",
                market_order_no="7777888899",
                custom_product_code=None,
                market_custom_variant_code=" A-9 ",
            )
            fail_pay = {"fail": True}

            def _cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                qs = parse_qs(urlparse(ex.url).query)
                if qs.get("date_type") == ["pay_date"] and fail_pay["fail"]:
                    return _json_resp(503, {"error": "down"})
                return _json_resp(200, {"orders": [ws_ord]})

            cf_cp = Cafe24ChannelAdapter(
                "CF01", Cafe24Credentials("mymall", "cid", "csec", access_token="AT"), http_sender=_cp_sender, sleep_fn=lambda _: None
            )
            wf = StaffWorkflowController(db, logger, adapters={"CF01": cf_cp}, master_repo=master, contract_id=1)
            wd = date(2026, 12, 24)
            wf.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            aid, _, _ = wf._load_account_orders("CF01")
            cp_details = wf.order_store.get_checkpoint_details(aid)
            # CF_ORDERS_ORDER_DATE succeeded -> cursor advanced; CF_ORDERS_PAY_DATE failed -> pending_failed_ranges recorded!
            self.assertEqual(cp_details["CF_ORDERS_ORDER_DATE"]["status"], "OK")
            self.assertTrue(bool(cp_details["CF_ORDERS_PAY_DATE"]["pending_failed_ranges"]))

            # P2-04: Staff UI preserves exact " A-9 " SKU without stripping
            from logistics_core.practical_core.staff_ui import _summarize_order_doc

            _, _, ords = wf._load_account_orders("CF01")
            summ = _summarize_order_doc(ords[0]["doc"])
            self.assertEqual(summ["items"][0]["sku"], " A-9 ")

    def test_r2_all_13_audit_findings_and_test_gaps(self) -> None:
        from logistics_core.practical_core.channel_adapters import (
            _build_cafe24_order_snapshot_doc,
            _validate_cf_confirm_response,
            _validate_cf_shipment_response,
        )
        from logistics_core.practical_core.order_store import OrderDocumentStore
        import probe_cafe24_readonly

        # R2-P0-01 / R3-P0-02: Nested error/errors + positive match -> UNKNOWN (partial/ambiguous),
        # error-only -> FAILED, insufficient fields -> UNKNOWN (never CONFIRMED/REGISTERED!)
        self.assertEqual(
            _validate_cf_confirm_response(_json_resp(200, {"error": {"code": 422}}), "O", ("O-01",))[0],
            "FAILED",
        )
        self.assertEqual(
            _validate_cf_confirm_response(_json_resp(200, {"order": {"order_id": "O", "error": {"code": 422}}}), "O", ("O-01",))[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_confirm_response(
                _json_resp(200, {"orders": [{"order_id": "O", "errors": [{"code": 422}]}]}), "O", ("O-01",)
            )[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_shipment_response(
                _json_resp(200, {"shipment": {"shipping_code": "OTHER"}}), "O", "S-EXPECTED", "412345678901", "0018"
            )[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_shipment_response(
                _json_resp(200, {"shipment": {"order_id": "O", "error": {"code": 422}}}),
                "O",
                "S-EXPECTED",
                "412345678901",
                "0018",
            )[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_shipment_response(
                _json_resp(200, {"error": {"code": 422}}),
                "O",
                "S-EXPECTED",
                "412345678901",
                "0018",
            )[0],
            "FAILED",
        )

        # R2-P0-02: paid="F" + N20 + claim_code MUST return UNVERIFIABLE on invoice GET reconcile (never NOT_REGISTERED)
        creds = Cafe24Credentials("mymall", "cid", "csec", access_token="AT", carrier_code="0018")
        unpaid_clm = _sample_cf_order(paid="F", order_status="N20", claim_code="CLM-1")
        a_unp = Cafe24ChannelAdapter("CF01", creds, http_sender=lambda _: _json_resp(200, {"order": unpaid_clm}), allow_live_writes=True)
        rec_unp = a_unp.make_invoice_reconcile_fn(
            order_lookup_fn=lambda _dk: {
                "orderId": "20261224-0000001",
                "orderItemCodes": ["20261224-0000001-01"],
                "frozenLineQtys": [("20261224-0000001-01", 1)],
            }
        )("S-20261224-0000001-00", "412345678901")
        self.assertEqual(rec_unp.status, "UNVERIFIABLE")

        # R2-P1-04: Duplicate order_item_code across two shipping_codes fails closed
        dup_oic_ord = _sample_cf_order(
            order_id="O-DUP",
            shipping_code="S-1",
            order_item_code="O-DUP-01",
            extra_items=[
                {
                    "shop_no": 1,
                    "order_item_code": "O-DUP-01",
                    "custom_product_code": "A-9a",
                    "quantity": 1,
                    "order_status": "N10",
                    "shipping_code": "S-2",
                }
            ],
            extra_receivers=[
                {"shop_no": 1, "name": "수취2", "cellphone": "010-2222-3333", "zipcode": "47015", "address1": "부산", "address2": "2호", "shipping_code": "S-2"}
            ],
        )
        _, iss_dup = _parse_cafe24_order_to_shipments(dup_oic_ord, expected_shop_no=1)
        self.assertIn("MISSING_LINE_ID", iss_dup)

        # R2-P1-05: Receiver/buyer shop_no mismatch rejected
        bad_rv_shop = _sample_cf_order()
        bad_rv_shop["receivers"][0]["shop_no"] = 2
        self.assertIn("SHOP_NO_MISMATCH", _parse_cafe24_order_to_shipments(bad_rv_shop, expected_shop_no=1)[1])
        bad_by_shop = _sample_cf_order()
        bad_by_shop["buyer"]["shop_no"] = 2
        self.assertIn("SHOP_NO_MISMATCH", _parse_cafe24_order_to_shipments(bad_by_shop, expected_shop_no=1)[1])

        # R2-P1-02: Stale complete CF snapshot MUST NOT restore deleted item B
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops.db")
            _load_adapters_and_accounts(
                db,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            store = OrderDocumentStore(db)
            with db.read_connection() as conn:
                aid = int(conn.execute("SELECT account_id FROM accounts WHERE account_code = 'CF01'").fetchone()["account_id"])
            ord_ab = _sample_cf_order(
                order_id="O-STALE",
                shipping_code="S-STALE",
                order_item_code="O-STALE-01",
                extra_items=[
                    {"shop_no": 1, "order_item_code": "O-STALE-02", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N10", "shipping_code": "S-STALE"}
                ],
            )
            ord_a = _sample_cf_order(order_id="O-STALE", shipping_code="S-STALE", order_item_code="O-STALE-01")
            s_a, _ = _parse_cafe24_order_to_shipments(ord_a, expected_shop_no=1)
            s_ab, _ = _parse_cafe24_order_to_shipments(ord_ab, expected_shop_no=1)
            store.upsert_order(aid, "O-STALE", _build_cafe24_order_snapshot_doc(s_a), source_op="CF", source_observed_at_utc="2026-12-24T12:00:00+09:00")
            out_stale = store.upsert_order(aid, "O-STALE", _build_cafe24_order_snapshot_doc(s_ab), source_op="CF", source_observed_at_utc="2026-12-24T11:00:00+09:00")
            self.assertFalse(out_stale.value.incoming_is_newer)
            with db.read_connection() as conn:
                saved_doc = json.loads(conn.execute("SELECT latest_doc_json FROM orders WHERE external_order_id='O-STALE'").fetchone()["latest_doc_json"])
            self.assertEqual([it["orderItemCode"] for it in saved_doc["shipments"][0]["orderItems"]], ["O-STALE-01"])

        # R2-P2-01 & R2-P2-02: Write 401 clears file-cached token + legacy cache without client_id forces 1-time refresh & migrates
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "cafe24_tokens.json"
            exp_iso = (datetime.now(KST) + timedelta(hours=2)).isoformat()
            # Legacy cache missing client_id
            cpath.write_text(
                json.dumps({"CF01": {"mall_id": "mymall", "access_token": "LEGACY_AT", "expires_at": exp_iso, "refresh_token": "RT_LEGACY"}}),
                encoding="utf-8",
            )
            seen_put_auths: list[str] = []
            oauth_calls = {"n": 0}

            def _tok_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if ex.url.endswith("/api/v2/oauth/token"):
                    oauth_calls["n"] += 1
                    n = oauth_calls["n"]
                    return _json_resp(200, {"access_token": f"AT_V{n}", "refresh_token": f"RT_V{n}", "expires_at": exp_iso})
                if ex.method == "PUT":
                    seen_put_auths.append(ex.headers.get("Authorization", ""))
                    if ex.headers.get("Authorization") == "Bearer AT_V1":
                        return _json_resp(401, {"error": "invalid_token"})
                    return _json_resp(
                        200,
                        {"orders": [{"order_id": "20261224-0000001", "order_item_code": ["20261224-0000001-01"]}]},
                    )
                return _json_resp(401, {"error": "expired"})

            a_tok = Cafe24ChannelAdapter(
                "CF01",
                Cafe24Credentials("mymall", "cid1", "sec1", refresh_token="RT_ENV", token_cache_path=cpath),
                http_sender=_tok_sender,
                allow_live_writes=True,
                sleep_fn=lambda _: None,
            )
            ctx1 = {
                "orderId": "20261224-0000001",
                "shopNo": 1,
                "orderItemCodes": ["20261224-0000001-01"],
                "orderItems": [{"orderItemCode": "20261224-0000001-01", "itemStatus": "PAYED", "rawOrderStatus": "N10"}],
                "frozenLineQtys": [("20261224-0000001-01", 1)],
            }
            # First PUT must NOT reuse LEGACY_AT (client_id missing) -> refreshes to AT_V1 -> gets 401 -> clears AT_V1 from file
            r1 = a_tok.make_confirm_fn(require_remote_precheck=False)("S-1", ctx1)
            self.assertEqual(r1.outcome, "FAILED")
            self.assertEqual(seen_put_auths, ["Bearer AT_V1"])
            disk_after_401 = json.loads(cpath.read_text(encoding="utf-8"))
            self.assertEqual(disk_after_401["CF01"]["client_id"], "cid1")
            self.assertEqual(disk_after_401["CF01"]["access_token"], "")
            # Second PUT must refresh to AT_V2 (never reusing rejected AT_V1!) and succeed
            r2 = a_tok.make_confirm_fn(require_remote_precheck=False)("S-1", ctx1)
            self.assertEqual(r2.outcome, "CONFIRMED")
            self.assertEqual(seen_put_auths, ["Bearer AT_V1", "Bearer AT_V2"])

            # GET 401 -> forced refresh failure preserves HTTP 401 attempt trace in consume_http_traces()
            # AND invalidates the rejected access_token on disk while preserving refresh_token.
            cpath2 = Path(td) / "tokens_get401.json"
            cpath2.write_text(
                json.dumps(
                    {
                        "CF01": {
                            "mall_id": "mymall",
                            "client_id": "cid1",
                            "access_token": "AT_REVOKED",
                            "expires_at": exp_iso,
                            "refresh_token": "RT_BAD",
                        }
                    }
                ),
                encoding="utf-8",
            )
            a_tr = Cafe24ChannelAdapter(
                "CF01",
                Cafe24Credentials("mymall", "cid1", "sec1", refresh_token="RT_BAD", token_cache_path=cpath2),
                http_sender=lambda ex: _json_resp(400, {"error": "invalid_grant"}) if "/oauth/token" in ex.url else _json_resp(401, {"error": "expired"}),
                sleep_fn=lambda _: None,
            )
            rr_tr = a_tr.fetch_order_detail("20261224-0000001")
            self.assertTrue(any(i.startswith("AUTH_REFRESH_FAILED:") for i in rr_tr.issues))
            traces = a_tr.consume_http_traces()
            self.assertTrue(bool(traces))
            all_records = [rec for batches in traces.values() for batch in batches for rec in batch]
            self.assertTrue(any(rec.status_code == 401 for rec in all_records))
            disk_after_get401 = json.loads(cpath2.read_text(encoding="utf-8"))
            self.assertEqual(disk_after_get401["CF01"]["access_token"], "")
            self.assertEqual(disk_after_get401["CF01"]["refresh_token"], "RT_BAD")

            # R2-P1-01: probe_cafe24_readonly shares lock & preserves sibling account entries on refresh
            p_cache = Path(td) / "probe_tokens.json"
            p_cache.write_text(json.dumps({"CF02": {"mall_id": "m2", "client_id": "c2", "access_token": "KEEP_2"}}), encoding="utf-8")
            orig_req = probe_cafe24_readonly.oauth_token_request
            try:
                probe_cafe24_readonly.oauth_token_request = lambda *_a, **_kw: (200, {"access_token": "P_AT", "refresh_token": "P_RT", "expires_at": exp_iso})
                tok_p = probe_cafe24_readonly.ensure_access_token(
                    {"account_code": "CF01", "mall_id": "m1", "client_id": "c1", "client_secret": "s1", "redirect_uri": "", "refresh_token": "R1", "access_token": ""},
                    p_cache,
                )
                self.assertEqual(tok_p, "P_AT")
                saved_p = json.loads(p_cache.read_text(encoding="utf-8"))
                self.assertIn("CF01", saved_p)
                self.assertIn("CF02", saved_p)
                self.assertEqual(saved_p["CF01"]["client_id"], "c1")
            finally:
                probe_cafe24_readonly.oauth_token_request = orig_req

        # R2-P0-03, R2-P0-04, R2-P1-03, R2-P1-06, R2-P2-03 end-to-end integration tests
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops.db")
            logger = WorkLogger()
            master = _make_master_stub()
            _load_adapters_and_accounts(
                db,
                {},
                allow_live_writes=True,
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT", "CAFE24_CARRIER_CODE": "0018"},
                token_cache_dir=Path(td),
            )
            # Order 1: sibling S normal N10 + sibling T has CANCEL_REQUEST + naive order_date (R2-P1-03, R2-P2-03)
            ord_sib_clm = _sample_cf_order(
                order_id="O-SIB-CLM",
                shipping_code="S-GOOD-1",
                order_item_code="O-SIB-CLM-01",
                order_status="N10",
                extra_items=[
                    {"shop_no": 1, "order_item_code": "O-SIB-CLM-02", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N10", "market_cancel_request": "T", "shipping_code": "S-CLM-2"}
                ],
                extra_receivers=[
                    {"shop_no": 1, "name": "형제2", "cellphone": "010-2222-3333", "zipcode": "47015", "address1": "부산", "address2": "2호", "shipping_code": "S-CLM-2"}
                ],
            )
            ord_sib_clm["order_date"] = "2026-12-24T08:00:00"  # naive datetime (R2-P2-03)
            ord_sib_clm["payment_date"] = "2026-12-24T08:01:00"

            # Order 2: sibling S normal N10 + sibling T unknown Z99 (R2-P1-06)
            ord_sib_unk = _sample_cf_order(
                order_id="O-SIB-UNK",
                shipping_code="S-GOOD-2",
                order_item_code="O-SIB-UNK-01",
                order_status="N10",
                extra_items=[
                    {"shop_no": 1, "order_item_code": "O-SIB-UNK-02", "custom_product_code": "A-9a", "quantity": 1, "order_status": "Z99", "shipping_code": "S-UNK-2"}
                ],
                extra_receivers=[
                    {"shop_no": 1, "name": "형제3", "cellphone": "010-3333-4444", "zipcode": "47015", "address1": "부산", "address2": "3호", "shipping_code": "S-UNK-2"}
                ],
            )

            # Order 3: starts N10 -> PUT 422 FAILED -> remote gets market_cancel_request="T" -> resume MUST NOT PUT (R2-P0-04)
            ord_fail_res = _sample_cf_order(
                order_id="O-FAIL-RES",
                shipping_code="S-FAIL-RES",
                order_item_code="O-FAIL-RES-01",
                order_status="N10",
            )

            live_map = {
                "O-SIB-CLM": ord_sib_clm,
                "O-SIB-UNK": ord_sib_unk,
                "O-FAIL-RES": ord_fail_res,
            }
            calls_log: dict[str, list[str]] = {"put": [], "post": []}
            fail_first_put = {"O-FAIL-RES": True}
            fail_first_post = {"O-SIB-CLM": True}

            def _e2e_sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": list(live_map.values()), "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    oid = u.path.rsplit("/", 1)[-1]
                    return _json_resp(200, {"order": live_map[oid]}) if oid in live_map else _json_resp(404, {"error": "nf"})
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    oid = body["requests"][0]["order_id"]
                    calls_log["put"].append(oid)
                    if fail_first_put.get(oid):
                        fail_first_put[oid] = False
                        return _json_resp(422, {"error": {"code": 422}})
                    for it in live_map[oid]["items"]:
                        if it["order_item_code"] in body["requests"][0]["order_item_code"]:
                            it["order_status"] = "N20"
                    return _json_resp(
                        200,
                        {"orders": [{"order_id": oid, "order_item_code": body["requests"][0]["order_item_code"]}]},
                    )
                if ex.method == "POST" and u.path.endswith("/shipments"):
                    oid = u.path.split("/")[5]
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    calls_log["post"].append(oid)
                    if fail_first_post.get(oid):
                        fail_first_post[oid] = False
                        return _json_resp(422, {"error": {"code": 422}})
                    return _json_resp(
                        201,
                        {
                            "shipment": {
                                "order_id": oid,
                                "shipping_code": live_map[oid]["items"][0]["shipping_code"],
                                "tracking_no": body["request"]["tracking_no"],
                                "shipping_company_code": body["request"]["shipping_company_code"],
                            }
                        },
                    )
                return _json_resp(404, {"error": "nf"})

            cf = Cafe24ChannelAdapter("CF01", creds, http_sender=_e2e_sender, allow_live_writes=True, sleep_fn=lambda _: None)
            wf = StaffWorkflowController(db, logger, adapters={"CF01": cf}, master_repo=master, contract_id=1)
            wd = date(2026, 12, 24)

            # Sync with naive datetime succeeds cleanly
            self.assertEqual(wf.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")["status"], "SUCCESS")

            # Close P: S-GOOD-1 and S-GOOD-2 MUST proceed & confirm despite sibling claim/Z99! O-FAIL-RES gets 422 FAILED.
            cl = wf.execute_close("CF01", wd, "P")
            rid = cl["run_id"]
            self.assertEqual(cl["confirmed_count"], 2)
            self.assertEqual(cl["failed_confirm_count"], 1)

            # R2-P0-04 (confirm FAILED resume): remote O-FAIL-RES gets cancel request -> resume MUST block PUT!
            live_map["O-FAIL-RES"]["items"][0]["market_cancel_request"] = "T"
            puts_before = list(calls_log["put"])
            res_cl = wf.reconcile_and_resume_close("CF01", wd, rid)
            self.assertEqual(calls_log["put"], puts_before)
            self.assertEqual(res_cl["confirmed_count"], 0)

            # R2-P0-03 & R2-P0-04 (invoice POST):
            # Import tracking for S-GOOD-1 and S-GOOD-2
            wf.import_hanjin_rows(
                rid,
                [
                    {"run_id": rid, "revision_no": 1, "external_order_id": "O-SIB-CLM", "delivery_key": "S-GOOD-1", "box_seq": 1, "tracking_no": "412345678901"},
                    {"run_id": rid, "revision_no": 1, "external_order_id": "O-SIB-UNK", "delivery_key": "S-GOOD-2", "box_seq": 1, "tracking_no": "412345678902"},
                ],
            )
            # Remote O-SIB-UNK already became N30 externally (R2-P0-03) -> register_invoices MUST NOT POST O-SIB-UNK!
            live_map["O-SIB-UNK"]["items"][0]["order_status"] = "N30"
            live_map["O-SIB-UNK"]["items"][0]["tracking_no"] = "999988887777"
            reg1 = wf.register_invoices("CF01", wd, rid)
            self.assertNotIn("O-SIB-UNK", calls_log["post"])
            # O-SIB-CLM hit 422 FAILED -> now remote O-SIB-CLM gets market_cancel_request="T" -> resume MUST NOT POST!
            live_map["O-SIB-CLM"]["items"][0]["market_cancel_request"] = "T"
            posts_before = list(calls_log["post"])
            wf.reconcile_and_resume_invoices("CF01", rid)
            self.assertEqual(calls_log["post"], posts_before)

    def test_r3_all_19_audit_findings(self) -> None:
        from logistics_core.practical_core.channel_adapters import (
            _build_cafe24_order_snapshot_doc,
            _cf_obj_has_error,
            _validate_cf_confirm_response,
            _validate_cf_shipment_response,
        )
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.staff_ui import _summarize_order_doc
        from logistics_core.practical_core.sync_service import (
            ChannelSyncService,
            _cf_verified_delivery_keys_for_doc,
        )
        from logistics_core.practical_core import IdentifierAllocator
        from logistics_core.channel_reads import Attempt, ReadResult, Request, Response
        import probe_cafe24_readonly

        creds = Cafe24Credentials("mymall", "cid", "csec", access_token="AT", carrier_code="0018")

        # R3-P0-02: Insufficient 2xx response -> UNKNOWN (never CONFIRMED/REGISTERED); depth>24 fail-closed
        self.assertEqual(
            _validate_cf_shipment_response(_json_resp(201, {"shipment": {"order_id": "O1"}}), "O1", "S1", "412345678901", "0018")[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_shipment_response(_json_resp(201, {"shipment": {"shipping_code": "S1"}}), "O1", "S1", "412345678901", "0018")[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_confirm_response(_json_resp(200, {"orders": [{"order_id": "O1"}]}), "O1", ("O1-01", "O1-02"))[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_confirm_response(
                _json_resp(200, {"orders": [{"order_id": "O1", "order_item_code": ["O1-01"]}]}), "O1", ("O1-01", "O1-02")
            )[0],
            "UNKNOWN",
        )
        deep_obj: dict = {}
        cur = deep_obj
        for _ in range(30):
            cur["a"] = {}
            cur = cur["a"]
        self.assertTrue(_cf_obj_has_error(deep_obj))

        # R3-P0-03: Missing frozenLineQtys MUST return UNVERIFIABLE on invoice GET reconcile (never NOT_REGISTERED)
        a_rec = Cafe24ChannelAdapter(
            "CF01", creds, http_sender=lambda _: _json_resp(200, {"order": _sample_cf_order(order_status="N20")}), allow_live_writes=True
        )
        rec_no_f = a_rec.make_invoice_reconcile_fn(
            order_lookup_fn=lambda _dk: {"orderId": "20261224-0000001", "orderItemCodes": ["20261224-0000001-01"]}
        )("S-20261224-0000001-00", "412345678901")
        self.assertEqual(rec_no_f.status, "UNVERIFIABLE")
        self.assertEqual(rec_no_f.detail, "CF_RECONCILE_MISSING_FROZEN_QTYS")

        # R3-P0-01 (local trackingNo block) & R3-P1-05 (frozen orderId mismatch)
        ctx_local_trk = {
            "orderId": "O1",
            "shopNo": 1,
            "orderItemCodes": ["O1-01"],
            "orderItems": [{"orderItemCode": "O1-01", "itemStatus": "PAYED", "rawOrderStatus": "N10", "trackingNo": "412345678901"}],
            "frozenLineQtys": [("O1-01", 1)],
        }
        put_called: list[str] = []
        a_trk = Cafe24ChannelAdapter("CF01", creds, http_sender=lambda ex: (put_called.append(ex.url) or _json_resp(200, {})), allow_live_writes=True)
        self.assertEqual(
            a_trk.make_confirm_fn(order_lookup_fn=lambda _dk: ctx_local_trk, require_remote_precheck=False)("S1", ctx_local_trk).detail,
            "CF_LOCAL_ALREADY_HAS_TRACKING",
        )
        self.assertEqual(put_called, [])
        self.assertEqual(
            a_trk.make_confirm_fn(
                order_lookup_fn=lambda _dk: {"orderId": "O2", "orderItemCodes": ["O2-01"], "frozenLineQtys": [("O2-01", 1)]},
                require_remote_precheck=False,
            )("S1", {"external_order_id": "O1", "frozen_line_qtys": [("O1-01", 1)]}).detail,
            "CF_SNAPSHOT_MISMATCH",
        )

        # R3-P1-03: S1(A) & S2(A) duplicate order_item_code holds S1 & S2, while independent S3(B) proceeds & verifies!
        ord_3ship = _sample_cf_order(
            order_id="O-3S",
            shipping_code="S1",
            order_item_code="DUP-A",
            extra_items=[
                {"shop_no": 1, "order_item_code": "DUP-A", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N10", "shipping_code": "S2"},
                {"shop_no": 1, "order_item_code": "OK-B", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N10", "shipping_code": "S3"},
            ],
            extra_receivers=[
                {"shop_no": 1, "name": "수취2", "cellphone": "010-2222-3333", "zipcode": "47015", "address1": "부산", "address2": "2호", "shipping_code": "S2"},
                {"shop_no": 1, "name": "수취3", "cellphone": "010-3333-4444", "zipcode": "47015", "address1": "대전", "address2": "3호", "shipping_code": "S3"},
            ],
        )
        ships_3, iss_3 = _parse_cafe24_order_to_shipments(ord_3ship, expected_shop_no=1)
        self.assertEqual(iss_3, [])
        doc_3 = _build_cafe24_order_snapshot_doc(ships_3)
        ver_3 = _cf_verified_delivery_keys_for_doc(doc_3, ReadResult(attempts=(), sources=(), issues=(), terminal=True))
        self.assertEqual(ver_3, ["S3"])

        # R3-P1-04: shop_no=0, conflicting duplicate receivers, missing receivers, missing shipping_code, active+terminated dup oic
        ord_s0 = _sample_cf_order()
        ord_s0["shop_no"] = 0
        self.assertIn("INVALID_SHOP_NO", _parse_cafe24_order_to_shipments(ord_s0, expected_shop_no=1)[1])

        ord_dup_rv = _sample_cf_order(
            extra_receivers=[
                {"shop_no": 1, "name": "다른사람", "cellphone": "010-9999-8888", "zipcode": "99999", "address1": "다른주소", "address2": "9호", "shipping_code": "S-20261224-0000001-00"}
            ]
        )
        self.assertIn("DUPLICATE_CONFLICTING_RECEIVER", _parse_cafe24_order_to_shipments(ord_dup_rv, expected_shop_no=1)[1])

        ord_no_rv = _sample_cf_order()
        ord_no_rv["receivers"] = []
        self.assertIn("MISSING_RECEIVERS", _parse_cafe24_order_to_shipments(ord_no_rv, expected_shop_no=1)[1])

        ord_no_sc = _sample_cf_order()
        ord_no_sc["items"][0]["shipping_code"] = ""
        ord_no_sc["receivers"][0]["shipping_code"] = ""
        self.assertIn("MISSING_SHIPPING_CODE", _parse_cafe24_order_to_shipments(ord_no_sc, expected_shop_no=1)[1])

        ord_term_dup = _sample_cf_order(
            extra_items=[
                {"shop_no": 1, "order_item_code": "20261224-0000001-01", "custom_product_code": "A-9a", "quantity": 1, "order_status": "C40", "shipping_code": "S-20261224-0000001-00"}
            ]
        )
        self.assertIn("MISSING_LINE_ID", _parse_cafe24_order_to_shipments(ord_term_dup, expected_shop_no=1)[1])

        # R3-P1-06: Partial-canceled shipment (active A + canceled B) reconciles cleanly without B polluting orderItemCodes
        ord_pc = _sample_cf_order(
            order_id="O-PC",
            shipping_code="S-PC",
            order_item_code="O-PC-A",
            order_status="N20",
            extra_items=[
                {"shop_no": 1, "order_item_code": "O-PC-B", "custom_product_code": "A-9a", "quantity": 1, "order_status": "C40", "shipping_code": "S-PC"}
            ],
        )
        a_pc = Cafe24ChannelAdapter("CF01", creds, http_sender=lambda _: _json_resp(200, {"order": ord_pc}), allow_live_writes=True)
        pc_ctx = {
            "orderId": "O-PC",
            "orderItemCodes": ["O-PC-A"],
            "orderItems": [
                {"orderItemCode": "O-PC-A", "itemStatus": "PREPARING", "rawOrderStatus": "N20", "quantity": 1},
                {"orderItemCode": "O-PC-B", "itemStatus": "CANCELED", "rawOrderStatus": "C40", "quantity": 1},
            ],
            "frozenLineQtys": [("O-PC-A", 1)],
        }
        self.assertEqual(
            a_pc.make_invoice_reconcile_fn(order_lookup_fn=lambda _dk: pc_ctx)("S-PC", "412345678901").status,
            "NOT_REGISTERED",
        )
        self.assertIs(a_pc.make_confirm_reconcile_fn(order_lookup_fn=lambda _dk: pc_ctx)("S-PC"), True)

        # R3-P1-07: Full raw order/buyer/receiver business fields preserved in snapshot doc
        ord_raw = _sample_cf_order()
        ord_raw["payment_method"] = ["card"]
        ord_raw["actual_order_amount"] = {"order_price_amount": "15000.00"}
        ord_raw["additional_shipping_fee"] = "3000.00"
        s_raw, _ = _parse_cafe24_order_to_shipments(ord_raw, expected_shop_no=1)
        snap_raw = _build_cafe24_order_snapshot_doc(s_raw)
        self.assertEqual(snap_raw["rawOrder"]["payment_method"], ["card"])
        self.assertEqual(snap_raw["rawOrder"]["additional_shipping_fee"], "3000.00")
        self.assertIn("rawReceiver", snap_raw["shipments"][0])
        self.assertIn("rawBuyer", snap_raw)

        # R3-P1-09 & R3-P2-01 & R3-P2-02 & R3-P2-03 & R3-P2-06
        with tempfile.TemporaryDirectory() as td:
            # R3-P1-09: Corrupt existing token cache fails closed instead of wiping sibling account tokens
            bad_cache = Path(td) / "bad_tokens.json"
            bad_cache.write_text("{CORRUPT JSON", encoding="utf-8")
            a_corrupt = Cafe24ChannelAdapter(
                "CF01",
                Cafe24Credentials("mymall", "cid1", "sec1", refresh_token="RT1", token_cache_path=bad_cache),
                http_sender=lambda _: _json_resp(200, {"access_token": "NEW_AT", "refresh_token": "NEW_RT", "expires_at": (datetime.now(KST) + timedelta(hours=2)).isoformat()}),
                sleep_fn=lambda _: None,
            )
            with self.assertRaises(RuntimeError) as ctx_err:
                a_corrupt._ensure_access_token(force_refresh=True)
            self.assertIn("CF_TOKEN_CACHE_READ_FAILED", str(ctx_err.exception))
            self.assertEqual(bad_cache.read_text(encoding="utf-8"), "{CORRUPT JSON")

            orig_req = probe_cafe24_readonly.oauth_token_request
            try:
                probe_cafe24_readonly.oauth_token_request = lambda *_a, **_kw: (
                    200,
                    {"access_token": "P_AT", "refresh_token": "P_RT", "expires_at": (datetime.now(KST) + timedelta(hours=2)).isoformat()},
                )
                with self.assertRaises(RuntimeError):
                    probe_cafe24_readonly.ensure_access_token(
                        {"account_code": "CF01", "mall_id": "m1", "client_id": "c1", "client_secret": "s1", "redirect_uri": "", "refresh_token": "R1", "access_token": ""},
                        bad_cache,
                    )
            finally:
                probe_cafe24_readonly.oauth_token_request = orig_req

            # R3-P2-01: 401-rejected static access_token without refresh_token MUST NOT be reused
            seen_static_calls: list[str] = []
            a_static = Cafe24ChannelAdapter(
                "CF01",
                Cafe24Credentials("mymall", "cid1", "sec1", access_token="BAD_STATIC_AT"),
                http_sender=lambda ex: (seen_static_calls.append(ex.headers.get("Authorization", "")) or _json_resp(401, {"error": "expired"})),
                sleep_fn=lambda _: None,
            )
            rr_s1 = a_static.fetch_order_detail("O-1")
            self.assertTrue(any("CF_NO_USABLE_TOKEN" in i for i in rr_s1.issues))
            self.assertEqual(len(seen_static_calls), 1)
            rr_s2 = a_static.fetch_order_detail("O-1")
            self.assertTrue(any("CF_NO_USABLE_TOKEN" in i for i in rr_s2.issues))
            self.assertEqual(len(seen_static_calls), 1)

            # R3-P2-02: Single-order detail sets Request.ids=(oid,) & write precheck uses CF_WRITE_PRECHECK stream
            a_tr2 = Cafe24ChannelAdapter(
                "CF01", creds, http_sender=lambda _: _json_resp(200, {"order": _sample_cf_order(order_id="O-TRACE")}), sleep_fn=lambda _: None
            )
            a_tr2._live_precheck_shipment("O-TRACE", "S-20261224-0000001-00", ["20261224-0000001-01"], [("20261224-0000001-01", 1)])
            tkeys = list(a_tr2.consume_http_traces().keys())
            self.assertEqual(len(tkeys), 1)
            self.assertEqual(tkeys[0][0], "CF_WRITE_PRECHECK")
            self.assertEqual(tkeys[0][3], ("O-TRACE",))

            # R3-P2-03: _dlv_meta_cache bounded to <= 2000 entries
            a_tr2._remember_shipment_meta(
                [{"shipmentBoxId": f"S-{i}", "orderId": f"O-{i}", "shopNo": 1, "orderItems": []} for i in range(2100)]
            )
            self.assertLessEqual(len(a_tr2._dlv_meta_cache), 2000)

            # R3-P2-06: probe_cafe24_readonly returns non-zero exit code on auth/API failure
            env_f = Path(td) / "allenv.env"
            env_f.write_text("CAFE24_MALL_ID=m1\nCAFE24_CLIENT_ID=c1\nCAFE24_CLIENT_SECRET=s1\n", encoding="utf-8")
            orig_argv = probe_cafe24_readonly.sys.argv
            try:
                probe_cafe24_readonly.sys.argv = ["probe_cafe24_readonly.py", "--env", str(env_f), "--out", td]
                self.assertEqual(probe_cafe24_readonly.main(), 1)
            finally:
                probe_cafe24_readonly.sys.argv = orig_argv

        # R3-P0-01, R3-P0-04, R3-P1-01, R3-P1-02, R3-P1-08, R3-P2-04, R3-P2-05 end-to-end DB/Workflow tests
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops_r3.db")
            _load_adapters_and_accounts(
                db,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            logger = WorkLogger()
            master = _make_master_stub()
            store = OrderDocumentStore(db)
            alloc = IdentifierAllocator(db)
            sync_svc = ChannelSyncService(db, alloc, store, logger)
            with db.read_connection() as conn:
                acc_id = int(conn.execute("SELECT account_id FROM accounts WHERE account_code = 'CF01'").fetchone()["account_id"])

            # R3-P1-01: Identical re-ingest at 12:00 advances source_observed_at_utc so out-of-order 11:00 CANNOT restore deleted item!
            doc_a = {"orderId": "O-ORD", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S-A", "orderItems": [{"orderItemCode": "A"}]}]}
            doc_ab = {"orderId": "O-ORD", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S-A", "orderItems": [{"orderItemCode": "A"}, {"orderItemCode": "B"}]}]}
            store.upsert_order(acc_id, "O-ORD", doc_a, source_op="T", source_observed_at_utc="2026-12-24T10:00:00+09:00")
            u2 = store.upsert_order(acc_id, "O-ORD", doc_a, source_op="T", source_observed_at_utc="2026-12-24T12:00:00+09:00").value
            self.assertEqual(u2.action, "UNCHANGED")
            self.assertEqual(u2.doc_version, 1)
            u3 = store.upsert_order(acc_id, "O-ORD", doc_ab, source_op="T", source_observed_at_utc="2026-12-24T11:00:00+09:00").value
            self.assertFalse(u3.incoming_is_newer)
            with db.read_connection() as conn:
                stored_doc = json.loads(
                    conn.execute("SELECT latest_doc_json FROM orders WHERE account_id = ? AND external_order_id = 'O-ORD'", (acc_id,)).fetchone()["latest_doc_json"]
                )
            self.assertEqual(len(stored_doc["shipments"][0]["orderItems"]), 1)

            # R3-P1-02: Later stream receiving newer incomplete observation revokes earlier verified_pairs!
            good_s = _sample_cf_order(order_id="O-REV", shipping_code="S-REV", order_item_code="O-REV-01", quantity=1)
            bad_s = _sample_cf_order(order_id="O-REV", shipping_code="S-REV", order_item_code="O-REV-01", quantity=0)
            g_doc = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(good_s, expected_shop_no=1)[0])
            b_doc = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(bad_s, expected_shop_no=1)[0])
            req1 = Request(account="CF01", stream="CF_ORDERS_ORDER_DATE", method="GET", url="https://x/1", params=())
            req2 = Request(account="CF01", stream="CF_ORDERS_PAY_DATE", method="GET", url="https://x/2", params=())
            rr1 = ReadResult(
                attempts=(Attempt(request=req1, response=Response(status=200, body=json.dumps({"data": [g_doc]}).encode("utf-8"), received_at=datetime(2026, 12, 24, 1, 0, tzinfo=timezone.utc)), error=None),),
                sources=(), issues=(), terminal=True,
            )
            rr2 = ReadResult(
                attempts=(Attempt(request=req2, response=Response(status=200, body=json.dumps({"data": [b_doc]}).encode("utf-8"), received_at=datetime(2026, 12, 24, 2, 0, tzinfo=timezone.utc)), error=None),),
                sources=(), issues=(), terminal=True,
            )
            ms = sync_svc.run_multi_stream_sync(
                "CF01", date(2026, 12, 24), streams=[("CF_ORDERS_ORDER_DATE", lambda: rr1), ("CF_ORDERS_PAY_DATE", lambda: rr2)]
            )
            self.assertNotIn(("O-REV", "S-REV"), ms.verified_order_delivery_pairs)
            self.assertNotIn("S-REV", ms.verified_delivery_keys)

            # R3-P0-01 (initial N10 PUT blocked on remote change), R3-P0-04 (FAILED -> corrected tracking B -> resume sends B!),
            # R3-P1-08 (PARTIAL checkpoint blocks WorkKind.F CLOSED), R3-P2-04 (real MasterSnapshot alias), R3-P2-05 (multi-receiver summary)
            db2 = OperationsDB(Path(td) / "ops_r3_wf.db")
            _load_adapters_and_accounts(
                db2,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            ord_p01 = _sample_cf_order(order_id="O-P01", shipping_code="S-P01", order_item_code="O-P01-01", custom_product_code="A-9a", order_status="N10")
            ord_p04 = _sample_cf_order(order_id="O-P04", shipping_code="S-P04", order_item_code="O-P04-01", custom_product_code="A-9a", order_status="N10")
            wf_live = {"O-P01": ord_p01, "O-P04": ord_p04}
            wf_log: dict[str, list] = {"put": [], "post_tracks": []}
            mutate_p01_before_confirm = {"armed": False}
            fail_first_p04_post = {"armed": True}

            def _wf_sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": list(wf_live.values()), "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    oid = u.path.rsplit("/", 1)[-1]
                    if oid == "O-P01" and mutate_p01_before_confirm["armed"]:
                        # Simulate remote cancellation occurring AFTER pre-close sync and BEFORE initial PUT!
                        wf_live["O-P01"]["items"][0]["market_cancel_request"] = "T"
                    return _json_resp(200, {"order": wf_live[oid]})
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    oid = body["requests"][0]["order_id"]
                    wf_log["put"].append(oid)
                    for it in wf_live[oid]["items"]:
                        it["order_status"] = "N20"
                    return _json_resp(200, {"orders": [{"order_id": oid, "order_item_code": body["requests"][0]["order_item_code"]}]})
                if ex.method == "POST" and u.path.endswith("/shipments"):
                    oid = u.path.split("/")[5]
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    trk = body["request"]["tracking_no"]
                    wf_log["post_tracks"].append((oid, trk))
                    if oid == "O-P04" and fail_first_p04_post["armed"]:
                        fail_first_p04_post["armed"] = False
                        return _json_resp(422, {"error": {"code": 422}})
                    for it in wf_live[oid]["items"]:
                        it["order_status"] = "N30"
                        it["tracking_no"] = trk
                        it["shipping_company_code"] = body["request"]["shipping_company_code"]
                    return _json_resp(
                        201,
                        {
                            "shipment": {
                                "order_id": oid,
                                "shipping_code": wf_live[oid]["items"][0]["shipping_code"],
                                "tracking_no": trk,
                                "shipping_company_code": body["request"]["shipping_company_code"],
                            }
                        },
                    )
                return _json_resp(404, {"error": "nf"})

            cf2 = Cafe24ChannelAdapter("CF01", creds, http_sender=_wf_sender, allow_live_writes=True, sleep_fn=lambda _: None)
            wf2 = StaffWorkflowController(db2, logger, adapters={"CF01": cf2}, master_repo=master, contract_id=1)
            wd = date(2026, 12, 24)
            self.assertEqual(wf2.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")["status"], "SUCCESS")

            # R3-P2-04: list_stored_orders_payload resolves real MasterSnapshot checklist_name alias ("테스트상품 A")
            listed_alias = list_stored_orders_payload(db2, account_code="CF01", master_repo=master, contract_id=1)
            self.assertEqual(listed_alias["orders"][0]["product_summary"], "테스트상품 A")

            # R3-P2-05: Multi-recipient order summary distinguishes multiple recipients & tags items
            multi_r_ord = _sample_cf_order(
                order_id="O-MR",
                shipping_code="S-MR1",
                order_item_code="O-MR-1",
                extra_items=[{"shop_no": 1, "order_item_code": "O-MR-2", "custom_product_code": "A-9a", "quantity": 2, "order_status": "N10", "shipping_code": "S-MR2"}],
                extra_receivers=[{"shop_no": 1, "name": "김둘째", "cellphone": "010-2222-3333", "zipcode": "47015", "address1": "부산시 해운대구", "address2": "202호", "shipping_code": "S-MR2"}],
            )
            mr_doc = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(multi_r_ord, expected_shop_no=1)[0])
            mr_sum = _summarize_order_doc(mr_doc)
            self.assertIn("외 1곳", mr_sum["receiver_name"])
            self.assertEqual(len(mr_sum["shipments_summary"]), 2)
            self.assertEqual(mr_sum["items"][1]["shipping_code"], "S-MR2")
            self.assertEqual(mr_sum["items"][1]["receiver_name"], "김둘째")

            # R3-P0-01: Arm remote cancel on O-P01 right before initial close confirm -> PUT MUST NOT fire for O-P01!
            mutate_p01_before_confirm["armed"] = True
            cl_p01 = wf2.execute_close("CF01", wd, "P", refresh_before_close=False)
            self.assertNotIn("O-P01", wf_log["put"])
            self.assertIn("O-P04", wf_log["put"])
            rid2 = cl_p01["run_id"]

            # R3-P0-04: Import tracking A for O-P04 -> register fails (422) -> re-import corrected tracking B -> resume MUST send B!
            wf2.import_hanjin_rows(
                rid2,
                [{"run_id": rid2, "revision_no": 1, "external_order_id": "O-P04", "delivery_key": "S-P04", "box_seq": 1, "tracking_no": "411111111111"}],
            )
            reg_fail = wf2.register_invoices("CF01", wd, rid2)
            self.assertEqual(reg_fail["failed_count"], 1)
            self.assertEqual(wf_log["post_tracks"], [("O-P04", "411111111111")])

            # Correct tracking to B via Hanjin re-import
            wf2.import_hanjin_rows(
                rid2,
                [{"run_id": rid2, "revision_no": 1, "external_order_id": "O-P04", "delivery_key": "S-P04", "box_seq": 1, "tracking_no": "422222222222"}],
            )
            res_b = wf2.reconcile_and_resume_invoices("CF01", rid2)
            self.assertEqual(res_b["registered_count"], 1)
            self.assertEqual(wf_log["post_tracks"][-1], ("O-P04", "422222222222"))
            with db2.read_connection() as conn:
                sh_row = conn.execute(
                    "SELECT representative_tracking_no FROM shipment_history WHERE run_id = ? AND delivery_key = 'S-P04'",
                    (rid2,),
                ).fetchone()
                self.assertEqual(str(sh_row["representative_tracking_no"]), "422222222222")

            # R3-P1-08: Unrecovered PARTIAL query_checkpoints MUST block final close (WorkKind.F) from closing session!
            db3 = OperationsDB(Path(td) / "ops_r3_f.db")
            _load_adapters_and_accounts(
                db3,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            store3 = OrderDocumentStore(db3)
            with db3.read_connection() as conn:
                acc3 = int(conn.execute("SELECT account_id FROM accounts WHERE account_code = 'CF01'").fetchone()["account_id"])
            store3.update_checkpoint(acc3, "CF_ORDERS_PAY_DATE", status="PARTIAL")
            wf3 = StaffWorkflowController(
                db3,
                logger,
                adapters={
                    "CF01": Cafe24ChannelAdapter(
                        "CF01", creds, http_sender=lambda _: _json_resp(200, {"orders": [], "links": []}), allow_live_writes=False
                    )
                },
                master_repo=master,
                contract_id=1,
            )
            res_f = wf3.execute_close("CF01", wd, "F", refresh_before_close=False)
            self.assertFalse(res_f["session_closed"])
            self.assertIn("UNRECOVERED_QUERY_CHECKPOINTS", str(res_f["session_close_blocked_reason"]))

    def test_r4_all_15_audit_fixes(self) -> None:
        from logistics_core.practical_core.channel_adapters import (
            _build_cafe24_order_snapshot_doc,
            _validate_cf_confirm_response,
            _validate_cf_shipment_response,
        )
        from logistics_core.practical_core.db import CommitOutcomeUnknownError, StorageRetryExhaustedError
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.staff_ui import _summarize_order_doc
        import probe_cafe24_readonly

        creds = Cafe24Credentials("mymall", "cid", "csec", access_token="AT", carrier_code="0018")

        # P0-01: Explicit empty order_item_code=[] or contradictory order_item_code vs items -> UNKNOWN (never REGISTERED/CONFIRMED!)
        self.assertEqual(
            _validate_cf_shipment_response(
                _json_resp(
                    201,
                    {
                        "shipment": {
                            "order_id": "O1",
                            "shipping_code": "S1",
                            "tracking_no": "412345678901",
                            "shipping_company_code": "0018",
                            "order_item_code": [],
                        }
                    },
                ),
                "O1",
                "S1",
                "412345678901",
                "0018",
                expected_item_codes=("O1-01",),
            )[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_shipment_response(
                _json_resp(
                    201,
                    {
                        "shipment": {
                            "order_id": "O1",
                            "shipping_code": "S1",
                            "tracking_no": "412345678901",
                            "shipping_company_code": "0018",
                            "order_item_code": ["O1-01"],
                            "items": [{"order_item_code": "O1-02"}],
                        }
                    },
                ),
                "O1",
                "S1",
                "412345678901",
                "0018",
                expected_item_codes=("O1-01",),
            )[0],
            "UNKNOWN",
        )
        self.assertEqual(
            _validate_cf_confirm_response(
                _json_resp(200, {"orders": [{"order_id": "O1", "order_item_code": ["O1-01"], "items": [{"order_item_code": "O1-02"}]}]}),
                "O1",
                expected_item_codes=("O1-01",),
            )[0],
            "UNKNOWN",
        )

        # P0-02: HTTP 200 GET containing BOTH valid `order` AND top-level `error` MUST fail-closed (UNVERIFIABLE, never NOT_REGISTERED!)
        a_err_get = Cafe24ChannelAdapter(
            "CF01",
            creds,
            http_sender=lambda _: _json_resp(200, {"order": _sample_cf_order(order_status="N20"), "error": {"code": 500, "message": "partial"}}),
            allow_live_writes=True,
        )
        rec_err = a_err_get.make_invoice_reconcile_fn(
            order_lookup_fn=lambda _dk: {
                "orderId": "20261224-0000001",
                "orderItemCodes": ["20261224-0000001-01"],
                "frozenLineQtys": [("20261224-0000001-01", 1)],
            }
        )("S-20261224-0000001-00", "412345678901")
        self.assertEqual(rec_err.status, "UNVERIFIABLE")

        # P1-04: receivers=[None] and receivers=[{}] MUST fail-closed with MISSING_RECEIVERS
        for bad_rvs in ([None], [{}]):
            ord_br = _sample_cf_order()
            ord_br["receivers"] = bad_rvs
            self.assertIn("MISSING_RECEIVERS", _parse_cafe24_order_to_shipments(ord_br, expected_shop_no=1)[1])

        # P1-05: Non-integral floats (1.9, 0.5) MUST NOT silently truncate to int
        ord_f_qty = _sample_cf_order()
        ord_f_qty["items"][0]["quantity"] = 1.9
        self.assertIn("INVALID_QUANTITY", _parse_cafe24_order_to_shipments(ord_f_qty, expected_shop_no=1)[1])

        ord_f_clm = _sample_cf_order()
        ord_f_clm["items"][0]["claim_quantity"] = 0.5
        s_fc, _ = _parse_cafe24_order_to_shipments(ord_f_clm, expected_shop_no=1)
        self.assertEqual(s_fc[0]["claimStatus"], "CLAIM_QTY_UNVERIFIED")

        ord_f_shop = _sample_cf_order()
        ord_f_shop["shop_no"] = 1.9
        self.assertIn("INVALID_SHOP_NO", _parse_cafe24_order_to_shipments(ord_f_shop, expected_shop_no=1)[1])

        # P1-09: Duplicate receivers differing only in shipping_message conflict AND rawReceivers preserves ALL raw receiver dicts
        ord_memo_dup = _sample_cf_order(
            extra_receivers=[
                {
                    "shop_no": 1,
                    "name": "홍길동",
                    "virtual_phone_no": "0504-1234-5678",
                    "cellphone": "010-1111-2222",
                    "phone": "02-111-2222",
                    "zipcode": "06236",
                    "address1": "서울시 강남구 테헤란로 1",
                    "address2": "101호",
                    "shipping_message": "다른 메모!",
                    "shipping_code": "S-20261224-0000001-00",
                }
            ]
        )
        s_md, iss_md = _parse_cafe24_order_to_shipments(ord_memo_dup, expected_shop_no=1)
        self.assertIn("DUPLICATE_CONFLICTING_RECEIVER", iss_md)
        snap_md = _build_cafe24_order_snapshot_doc(s_md)
        self.assertEqual(len(snap_md["rawReceivers"]), 2)

        # P2-01: Mixed N10+N20 confirm reconcile returns False (not None) so FAILED confirm can auto-resume
        ord_mix_c = _sample_cf_order(
            order_id="O-MIXC",
            shipping_code="S-MIXC",
            order_item_code="O-MIXC-1",
            order_status="N10",
            extra_items=[
                {"shop_no": 1, "order_item_code": "O-MIXC-2", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N20", "shipping_code": "S-MIXC"}
            ],
        )
        a_mixc = Cafe24ChannelAdapter("CF01", creds, http_sender=lambda _: _json_resp(200, {"order": ord_mix_c}), allow_live_writes=True)
        self.assertIs(
            a_mixc.make_confirm_reconcile_fn(
                order_lookup_fn=lambda _dk: {
                    "orderId": "O-MIXC",
                    "orderItemCodes": ["O-MIXC-1", "O-MIXC-2"],
                    "frozenLineQtys": [("O-MIXC-1", 1), ("O-MIXC-2", 1)],
                }
            )("S-MIXC"),
            False,
        )

        # P1-06 & P1-10 & P2-05: Corrupt cache fails BEFORE calling OAuth refresh (0 OAuth calls!); per-account cache path; HTTP 200 error exit=1
        with tempfile.TemporaryDirectory() as td:
            bad_c = Path(td) / "corrupt.json"
            bad_c.write_text("{BROKEN", encoding="utf-8")
            oauth_hits: list[str] = []
            a_pre = Cafe24ChannelAdapter(
                "CF01",
                Cafe24Credentials("m1", "c1", "s1", refresh_token="RT1", token_cache_path=bad_c),
                http_sender=lambda ex: (oauth_hits.append(ex.url) or _json_resp(200, {"access_token": "X"})),
                sleep_fn=lambda _: None,
            )
            with self.assertRaises(RuntimeError):
                a_pre._ensure_access_token(force_refresh=True)
            self.assertEqual(oauth_hits, [])

            probe_oauth_hits: list[int] = []
            orig_oauth = probe_cafe24_readonly.oauth_token_request
            try:
                probe_cafe24_readonly.oauth_token_request = lambda *_a, **_kw: (probe_oauth_hits.append(1) or (200, {"access_token": "X"}))
                with self.assertRaises(RuntimeError):
                    probe_cafe24_readonly.ensure_access_token(
                        {"account_code": "CF01", "mall_id": "m1", "client_id": "c1", "client_secret": "s1", "redirect_uri": "", "refresh_token": "R1", "access_token": ""},
                        bad_c,
                    )
                self.assertEqual(probe_oauth_hits, [])
            finally:
                probe_cafe24_readonly.oauth_token_request = orig_oauth

            # P1-10 & P2-05: Per-account cache path parsed + HTTP 200 business error returns exit code 1
            env_p = Path(td) / "allenv.env"
            env_p.write_text(
                f"CAFE24_MALL_ID=m1\nCAFE24_CLIENT_ID=c1\nCAFE24_CLIENT_SECRET=s1\nCAFE24_ACCESS_TOKEN=AT1\n"
                f"CF02_MALL_ID=m2\nCF02_TOKEN_CACHE_PATH={td}/cf02_custom.json\n",
                encoding="utf-8",
            )
            accs = probe_cafe24_readonly.load_cafe24_accounts(probe_cafe24_readonly.parse_env_file(env_p))
            cf02_acc = next(a for a in accs if a["account_code"] == "CF02")
            self.assertTrue(cf02_acc["token_cache_path"].endswith("cf02_custom.json"))

            orig_get = probe_cafe24_readonly.cafe24_get
            orig_argv = probe_cafe24_readonly.sys.argv
            try:
                probe_cafe24_readonly.cafe24_get = lambda *_a, **_kw: (200, {"error": {"code": 500}})
                probe_cafe24_readonly.sys.argv = ["probe_cafe24_readonly.py", "--env", str(env_p), "--account", "CF01", "--out", td]
                self.assertEqual(probe_cafe24_readonly.main(), 1)
            finally:
                probe_cafe24_readonly.cafe24_get = orig_get
                probe_cafe24_readonly.sys.argv = orig_argv

        # P1-01, P1-02, P1-03, P1-07, P1-08, P2-03, P2-04 DB/Workflow tests
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops_r4.db")
            _load_adapters_and_accounts(
                db,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            store = OrderDocumentStore(db)
            with db.read_connection() as conn:
                aid = int(conn.execute("SELECT account_id FROM accounts WHERE account_code = 'CF01'").fetchone()["account_id"])

            # P1-08: Strictly older business updatedAt (10:00) MUST NOT overwrite newer updatedAt (11:00) even with later received_at (12:01 vs 12:00)!
            doc_new = {"orderId": "O-BIZ", "updatedAt": "2026-12-24T11:00:00+09:00", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S1", "status": "DELIVERING"}]}
            doc_old = {"orderId": "O-BIZ", "updatedAt": "2026-12-24T10:00:00+09:00", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S1", "status": "PAYED"}]}
            store.upsert_order(aid, "O-BIZ", doc_new, source_op="CF", source_observed_at_utc="2026-12-24T12:00:00+09:00")
            u_stale_biz = store.upsert_order(aid, "O-BIZ", doc_old, source_op="CF", source_observed_at_utc="2026-12-24T12:01:00+09:00").value
            self.assertFalse(u_stale_biz.incoming_is_newer)
            with db.read_connection() as conn:
                saved_biz = json.loads(conn.execute("SELECT latest_doc_json FROM orders WHERE external_order_id='O-BIZ'").fetchone()["latest_doc_json"])
            self.assertEqual(saved_biz["shipments"][0]["status"], "DELIVERING")

            # P1-07: CommitOutcomeUnknownError on obs_ts bump MUST NOT falsely reconcile when obs_ts did NOT commit!
            def _fail_commit(_conn: object) -> None:
                raise CommitOutcomeUnknownError("INJECTED_COMMIT_UNKNOWN")

            with self.assertRaises(StorageRetryExhaustedError):
                store.upsert_order(
                    aid,
                    "O-BIZ",
                    doc_new,
                    source_op="CF",
                    source_observed_at_utc="2026-12-24T13:00:00+09:00",
                    inject_before_commit=_fail_commit,
                )

            # P1-03: Past FAILED `CF_PRE_CLOSE_DETAIL` checkpoint MUST NOT permanently block WorkKind.F when list checkpoints are OK!
            store.update_checkpoint(aid, "CF_ORDERS_ORDER_DATE", status="OK")
            store.update_checkpoint(aid, "CF_PRE_CLOSE_DETAIL", status="FAILED")
            logger = WorkLogger()
            master = _make_master_stub()
            wf_f = StaffWorkflowController(
                db,
                logger,
                adapters={
                    "CF01": Cafe24ChannelAdapter(
                        "CF01", creds, http_sender=lambda _: _json_resp(200, {"orders": [], "links": []}), allow_live_writes=False
                    )
                },
                master_repo=master,
                contract_id=1,
            )
            res_f_ok = wf_f.execute_close("CF01", date(2026, 12, 24), "F", refresh_before_close=False)
            self.assertTrue(res_f_ok["session_closed"])

            # P1-02: INTENT_SAVED delivery MUST be locked from Hanjin overwrite before reconciliation!
            db_i = OperationsDB(Path(td) / "ops_r4_intent.db")
            _load_adapters_and_accounts(
                db_i,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            ord_int = _sample_cf_order(order_id="O-INT", shipping_code="S-INT", order_item_code="O-INT-01", custom_product_code="A-9a", order_status="N10")
            wf_i = StaffWorkflowController(
                db_i,
                logger,
                adapters={
                    "CF01": Cafe24ChannelAdapter(
                        "CF01",
                        creds,
                        http_sender=lambda ex: (
                            _json_resp(200, {"orders": [ord_int], "links": []})
                            if ex.method == "GET" and ex.url.endswith("/orders") or "/orders?" in ex.url
                            else (
                                _json_resp(200, {"order": ord_int})
                                if ex.method == "GET"
                                else _json_resp(200, {"orders": [{"order_id": "O-INT", "order_item_code": ["O-INT-01"]}]})
                            )
                        ),
                        allow_live_writes=True,
                        sleep_fn=lambda _: None,
                    )
                },
                master_repo=master,
                contract_id=1,
            )
            wd = date(2026, 12, 24)
            self.assertEqual(wf_i.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")["status"], "SUCCESS")
            cl_i = wf_i.execute_close("CF01", wd, "P", refresh_before_close=False)
            rid_i = cl_i["run_id"]
            wf_i.import_hanjin_rows(
                rid_i,
                [{"run_id": rid_i, "revision_no": 1, "external_order_id": "O-INT", "delivery_key": "S-INT", "box_seq": 1, "tracking_no": "411111111111"}],
            )
            # Simulate crash leaving an INTENT_SAVED external_action before external write response persisted
            def _ins_intent(conn: object) -> None:
                acc_i = int(conn.execute("SELECT account_id FROM accounts WHERE account_code='CF01'").fetchone()["account_id"])  # type: ignore[union-attr]
                w_i = int(conn.execute("SELECT work_id FROM work_executions LIMIT 1").fetchone()["work_id"])  # type: ignore[union-attr]
                conn.execute(  # type: ignore[union-attr]
                    """
                    INSERT INTO external_actions (
                        account_id, work_id, run_id, delivery_key, action_type,
                        logical_key, intent_payload_json, status, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, 'S-INT', 'INVOICE_REGISTER', 'INVOICE:CF01:INT', '{"representative_tracking_no":"411111111111"}', 'INTENT_SAVED', '2026-12-24T00:00:00Z', '2026-12-24T00:00:00Z')
                    """,
                    (acc_i, w_i, rid_i),
                )

            db_i.execute_write_with_retry(_ins_intent)
            imp_blk = wf_i.import_hanjin_rows(
                rid_i,
                [{"run_id": rid_i, "revision_no": 1, "external_order_id": "O-INT", "delivery_key": "S-INT", "box_seq": 1, "tracking_no": "422222222222"}],
            )
            self.assertEqual(imp_blk["matched_boxes"], 0)
            self.assertEqual(imp_blk["locked_count"], 1)
            self.assertEqual(imp_blk["finalized_locked_count"], 0)
            self.assertEqual(imp_blk["pending_locked_count"], 1)

            # P2-03: MasterSnapshot alias lookup matches component item_id (NOT sales_product_id!)
            contract = FreightContract(
                contract_id=1, carrier_code="HANJIN", deduction_mm=0, max_size_mm=1600, max_weight_g=20000, default_band_code="소", bands=(("소", 1000),)
            )
            m_collision = _ReadOnlyMasterStub(
                contract=contract,
                items=(
                    ItemPacking(item_id=1, manufacturer_box_qty=None, max_pack_qty=10, invoice_name="잘못된상품1", checklist_name="잘못된별칭1", specs=(), freight_rules=(), packing_group_id=1, dimensions_mm=(100, 100, 100), weight_g=100, category="A", storage_location="A1"),
                    ItemPacking(item_id=2, manufacturer_box_qty=None, max_pack_qty=10, invoice_name="정확한상품2", checklist_name="정확한별칭2", specs=(), freight_rules=(), packing_group_id=1, dimensions_mm=(100, 100, 100), weight_g=100, category="A", storage_location="A1"),
                ),
                code_map={
                    "A-9a": CodeLookup(
                        code="A-9a",
                        status="FOUND",
                        sales_product_id=1,
                        product_name="판매상품1",
                        components=(Component(item_id=2, item_name="정확한별칭2", base_unit="PACK", quantity=1, display_order=1),),
                    )
                },
            )
            listed_c = list_stored_orders_payload(db_i, account_code="CF01", master_repo=m_collision, contract_id=1)
            self.assertEqual(listed_c["orders"][0]["product_summary"], "정확한별칭2")

            # P2-04: Multi-recipient search matches 2nd recipient name/phone AND missing 2nd receiver does NOT inherit receiver #1
            ord_m2 = _sample_cf_order(
                order_id="O-M2",
                shipping_code="S-M2-1",
                order_item_code="O-M2-1",
                extra_items=[{"shop_no": 1, "order_item_code": "O-M2-2", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N10", "shipping_code": "S-M2-2"}],
                extra_receivers=[{"shop_no": 1, "name": "박두번째", "cellphone": "010-7777-8888", "zipcode": "47015", "address1": "대구시", "address2": "5호", "shipping_code": "S-M2-2"}],
            )
            doc_m2 = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(ord_m2, expected_shop_no=1)[0])
            store_i = OrderDocumentStore(db_i)
            with db_i.read_connection() as conn:
                acc_i2 = int(conn.execute("SELECT account_id FROM accounts WHERE account_code='CF01'").fetchone()["account_id"])
            store_i.upsert_order(acc_i2, "O-M2", doc_m2, source_op="CF")
            srch_2 = list_stored_orders_payload(db_i, account_code="CF01", q="박두번째")
            self.assertEqual(srch_2["total"], 1)
            self.assertEqual(srch_2["orders"][0]["external_order_id"], "O-M2")

            doc_m2_missing = json.loads(json.dumps(doc_m2))
            doc_m2_missing["shipments"][1]["receiver"] = {}
            sum_miss = _summarize_order_doc(doc_m2_missing)
            self.assertEqual(sum_miss["shipments_summary"][1]["receiver_name"], "")
            self.assertEqual(sum_miss["items"][1].get("receiver_name", ""), "")

            # P1-01: Pre-close CF_PRE_CLOSE_DETAIL refresh revokes stale sibling verification when sibling becomes invalid!
            db_p1 = OperationsDB(Path(td) / "ops_r4_p101.db")
            _load_adapters_and_accounts(
                db_p1,
                {},
                env_map={"CAFE24_MALL_ID": "mymall", "CAFE24_CLIENT_ID": "cid", "CAFE24_CLIENT_SECRET": "csec", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            # List shows S-V1 valid (qty=1) and S-V2 unverified (Z99); follow-up detail fixes S-V2 (N10) but breaks S-V1 (qty=0)!
            ord_list_v = _sample_cf_order(
                order_id="O-P101",
                shipping_code="S-V1",
                order_item_code="O-P101-1",
                custom_product_code="A-9a",
                order_status="N10",
                extra_items=[
                    {"shop_no": 1, "order_item_code": "O-P101-2", "custom_product_code": "A-9a", "quantity": 1, "order_status": "Z99", "shipping_code": "S-V2"}
                ],
                extra_receivers=[
                    {"shop_no": 1, "name": "수취2", "cellphone": "010-3333-4444", "zipcode": "47015", "address1": "부산", "address2": "2호", "shipping_code": "S-V2"}
                ],
            )
            ord_det_v = json.loads(json.dumps(ord_list_v))
            ord_det_v["items"][0]["quantity"] = 0
            ord_det_v["items"][1]["order_status"] = "N10"
            ord_det_v["payment_date"] = "2026-12-24T11:30:00+09:00"
            p1_puts: list[dict] = []

            def _p101_sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": [ord_list_v], "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    return _json_resp(200, {"order": ord_det_v})
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    p1_puts.append(body)
                    return _json_resp(200, {"orders": [{"order_id": "O-P101", "order_item_code": body["requests"][0]["order_item_code"]}]})
                return _json_resp(404, {"error": "nf"})

            wf_p1 = StaffWorkflowController(
                db_p1,
                logger,
                adapters={"CF01": Cafe24ChannelAdapter("CF01", creds, http_sender=_p101_sender, allow_live_writes=True, sleep_fn=lambda _: None)},
                master_repo=master,
                contract_id=1,
            )
            wf_p1.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            cl_p1 = wf_p1.execute_close("CF01", wd, "P", refresh_before_close=True)
            # Only S-V2 (O-P101-2) should be frozen & confirmed; S-V1 (O-P101-1) MUST be revoked!
            self.assertEqual(cl_p1["frozen_count"], 1)
            self.assertEqual(len(p1_puts), 1)
            self.assertEqual(p1_puts[0]["requests"][0]["order_item_code"], ["O-P101-2"])

    def test_r5_all_9_final_fixes(self) -> None:
        from logistics_core.practical_core.channel_adapters import (
            _build_cafe24_order_snapshot_doc,
        )
        from logistics_core.practical_core.order_store import OrderDocumentStore
        import probe_cafe24_readonly

        creds = Cafe24Credentials("mymall", "cid", "csec", access_token="AT", carrier_code="0018")
        master = _make_master_stub()
        logger = WorkLogger()
        wd = date(2026, 12, 24)

        # P1-B: Carriers shop_no=1.9 rejected; frozenLineQtys float 1.9 & bool True rejected in adapter & UI
        a_car_bad = Cafe24ChannelAdapter(
            "CF01",
            Cafe24Credentials("mymall", "cid", "csec", access_token="AT", shop_no=1),
            http_sender=lambda _: _json_resp(
                200, {"carriers": [{"shop_no": 1.9, "shipping_carrier": "한진택배", "shipping_carrier_code": "0018"}]}
            ),
            sleep_fn=lambda _: None,
        )
        self.assertIsNone(a_car_bad._resolve_hanjin_carrier_code())

        for bad_q in (1.9, True):
            ctx_bad_q = {
                "orderId": "20261224-0000001",
                "shopNo": 1,
                "orderItemCodes": ["20261224-0000001-01"],
                "frozenLineQtys": [("20261224-0000001-01", bad_q)],
            }
            a_fq = Cafe24ChannelAdapter("CF01", creds, http_sender=lambda _: _json_resp(200, {"order": _sample_cf_order()}), allow_live_writes=True)
            res_fq = a_fq.make_confirm_fn(order_lookup_fn=lambda _dk, c=ctx_bad_q: c)("S-20261224-0000001-00", ctx_bad_q)
            self.assertEqual(res_fq.detail, "CF_SNAPSHOT_MISMATCH")

        with tempfile.TemporaryDirectory() as td:
            # P1-E: Exact token cache path alignment between CLI and probe for CF01 override & CAFE24_TOKEN_CACHE_DIR
            db_e = OperationsDB(Path(td) / "ops_e.db")
            env_dir = Path(td) / "envdir"
            env_dir.mkdir()
            cache_dir = Path(td) / "shared_cache"
            cf01_custom = Path(td) / "cf01_only.json"
            env_map_1 = {
                "CAFE24_MALL_ID": "m1",
                "CAFE24_CLIENT_ID": "c1",
                "CAFE24_CLIENT_SECRET": "s1",
                "CAFE24_TOKEN_CACHE_PATH": str(Path(td) / "common.json"),
                "CF01_TOKEN_CACHE_PATH": str(cf01_custom),
                "CF02_MALL_ID": "m2",
            }
            ad1 = _load_adapters_and_accounts(db_e, {}, env_map=env_map_1, token_cache_dir=env_dir)
            pr1 = probe_cafe24_readonly.load_cafe24_accounts(env_map_1)
            self.assertEqual(ad1["CF01"].credentials.token_cache_path, cf01_custom.resolve())
            self.assertEqual(Path(pr1[0]["token_cache_path"]).resolve(), cf01_custom.resolve())

            db_e2 = OperationsDB(Path(td) / "ops_e2.db")
            env_map_2 = {
                "CAFE24_MALL_ID": "m1",
                "CAFE24_CLIENT_ID": "c1",
                "CAFE24_CLIENT_SECRET": "s1",
                "CAFE24_TOKEN_CACHE_DIR": str(cache_dir),
            }
            ad2 = _load_adapters_and_accounts(db_e2, {}, env_map=env_map_2, token_cache_dir=env_dir)
            self.assertEqual(ad2["CF01"].credentials.token_cache_path, (cache_dir / "cafe24_tokens.json").resolve())

            # P1-C: Naive KST updatedAt vs +09:00 aware updatedAt (both directions!)
            db_c = OperationsDB(Path(td) / "ops_c.db")
            _load_adapters_and_accounts(
                db_c,
                {},
                env_map={"CAFE24_MALL_ID": "m1", "CAFE24_CLIENT_ID": "c1", "CAFE24_CLIENT_SECRET": "s1", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=env_dir,
            )
            store_c = OrderDocumentStore(db_c)
            with db_c.read_connection() as conn:
                aid_c = int(conn.execute("SELECT account_id FROM accounts WHERE account_code='CF01'").fetchone()["account_id"])

            doc_11_kst = {"orderId": "O-TZ1", "updatedAt": "2026-12-24T11:00:00+09:00", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S1", "status": "DELIVERING"}]}
            doc_10_naive = {"orderId": "O-TZ1", "updatedAt": "2026-12-24T10:00:00", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S1", "status": "PAYED"}]}
            store_c.upsert_order(aid_c, "O-TZ1", doc_11_kst, source_op="CF", source_observed_at_utc="2026-12-24T12:00:00+09:00")
            u_tz1 = store_c.upsert_order(aid_c, "O-TZ1", doc_10_naive, source_op="CF", source_observed_at_utc="2026-12-24T12:01:00+09:00").value
            self.assertFalse(u_tz1.incoming_is_newer)

            doc_10_naive2 = {"orderId": "O-TZ2", "updatedAt": "2026-12-24T10:00:00", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S1", "status": "PAYED"}]}
            doc_11_kst2 = {"orderId": "O-TZ2", "updatedAt": "2026-12-24T11:00:00+09:00", "_cf_complete_snapshot": True, "shipments": [{"shipmentBoxId": "S1", "status": "DELIVERING"}]}
            store_c.upsert_order(aid_c, "O-TZ2", doc_10_naive2, source_op="CF", source_observed_at_utc="2026-12-24T12:00:00+09:00")
            u_tz2 = store_c.upsert_order(aid_c, "O-TZ2", doc_11_kst2, source_op="CF", source_observed_at_utc="2026-12-24T12:01:00+09:00").value
            self.assertTrue(u_tz2.incoming_is_newer)

            # P1-D: Conflicting all-invalid order raw payload preserved in api_business_results on BOTH list & detail sync!
            ord_conflict = _sample_cf_order(
                order_id="O-CONF",
                extra_receivers=[
                    {
                        "shop_no": 1,
                        "name": "홍길동",
                        "virtual_phone_no": "0504-1234-5678",
                        "cellphone": "010-1111-2222",
                        "phone": "02-111-2222",
                        "zipcode": "06236",
                        "address1": "서울시 강남구 테헤란로 1",
                        "address2": "101호",
                        "shipping_message": "메모충돌2",
                        "shipping_code": "S-20261224-0000001-00",
                    }
                ],
            )
            wf_d = StaffWorkflowController(
                db_c,
                logger,
                adapters={
                    "CF01": Cafe24ChannelAdapter(
                        "CF01",
                        creds,
                        http_sender=lambda ex: (
                            _json_resp(200, {"orders": [ord_conflict], "links": []})
                            if "/orders?" in ex.url or ex.url.endswith("/orders")
                            else _json_resp(200, {"order": ord_conflict})
                        ),
                        sleep_fn=lambda _: None,
                    )
                },
                master_repo=master,
                contract_id=1,
            )
            wf_d.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            wf_d.fetch_single_order_detail("CF01", "O-CONF", work_date=wd)
            with db_c.read_connection() as conn:
                biz_rows = [r["payload_json"] for r in conn.execute("SELECT payload_json FROM api_business_results").fetchall()]
            self.assertTrue(any("메모충돌2" in b and "rejected_orders" in b for b in biz_rows))
            self.assertTrue(any("메모충돌2" in b and "raw_payload" in b for b in biz_rows))

            # P1-A: (1) All-invalid detail revokes prior verified sibling; (2) Stale detail does NOT revoke fresh sibling
            db_a1 = OperationsDB(Path(td) / "ops_a1.db")
            _load_adapters_and_accounts(
                db_a1,
                {},
                env_map={"CAFE24_MALL_ID": "m1", "CAFE24_CLIENT_ID": "c1", "CAFE24_CLIENT_SECRET": "s1", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=env_dir,
            )
            ord_a1_list = _sample_cf_order(
                order_id="O-A1",
                shipping_code="S-A1-1",
                order_item_code="O-A1-1",
                custom_product_code="A-9a",
                order_status="N10",
                extra_items=[{"shop_no": 1, "order_item_code": "O-A1-2", "custom_product_code": "A-9a", "quantity": 1, "order_status": "Z99", "shipping_code": "S-A1-2"}],
                extra_receivers=[{"shop_no": 1, "name": "수취2", "cellphone": "010-2222-3333", "zipcode": "47015", "address1": "부산", "address2": "2호", "shipping_code": "S-A1-2"}],
            )
            ord_a1_all_bad = json.loads(json.dumps(ord_a1_list))
            ord_a1_all_bad["receivers"] = []  # All shipments invalid -> healthy_count==0 -> Attempt.error!
            wf_a1 = StaffWorkflowController(
                db_a1,
                logger,
                adapters={
                    "CF01": Cafe24ChannelAdapter(
                        "CF01",
                        creds,
                        http_sender=lambda ex: (
                            _json_resp(200, {"orders": [ord_a1_list], "links": []})
                            if "/orders?" in ex.url or ex.url.endswith("/orders")
                            else _json_resp(200, {"order": ord_a1_all_bad})
                        ),
                        allow_live_writes=True,
                        sleep_fn=lambda _: None,
                    )
                },
                master_repo=master,
                contract_id=1,
            )
            wf_a1.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            cl_a1 = wf_a1.execute_close("CF01", wd, "P", refresh_before_close=True)
            self.assertEqual(cl_a1["frozen_count"], 0)
            self.assertEqual(cl_a1["status"], "HELD")

            # P1-F, P2-A, P2-B, P2-C:
            # - Write response business fields saved to api_business_results (ORDER_CONFIRM & INVOICE_REGISTER)
            # - Real logical key INTENT_SAVED skipped cleanly on normal register_invoices (sibling registers without UNIQUE error!)
            # - 2nd shipment landline tel2 searchable when safeNumber is empty
            db_f = OperationsDB(Path(td) / "ops_f.db")
            _load_adapters_and_accounts(
                db_f,
                {},
                env_map={"CAFE24_MALL_ID": "m1", "CAFE24_CLIENT_ID": "c1", "CAFE24_CLIENT_SECRET": "s1", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=env_dir,
            )
            ord_f1 = _sample_cf_order(order_id="O-F1", shipping_code="S-F1", order_item_code="O-F1-01", custom_product_code="A-9a", order_status="N10")
            ord_f2 = _sample_cf_order(order_id="O-F2", shipping_code="S-F2", order_item_code="O-F2-01", custom_product_code="A-9a", order_status="N10")
            f_live = {"O-F1": ord_f1, "O-F2": ord_f2}

            def _f_sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": list(f_live.values()), "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    return _json_resp(200, {"order": f_live[u.path.rsplit("/", 1)[-1]]})
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    oid = body["requests"][0]["order_id"]
                    for it in f_live[oid]["items"]:
                        it["order_status"] = "N20"
                    return _json_resp(
                        200,
                        {"orders": [{"order_id": oid, "order_item_code": body["requests"][0]["order_item_code"], "custom_audit_tag": "CONF_TAG_77"}]},
                    )
                if ex.method == "POST" and u.path.endswith("/shipments"):
                    oid = u.path.split("/")[5]
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    trk = body["request"]["tracking_no"]
                    car = body["request"]["shipping_company_code"]
                    for it in f_live[oid]["items"]:
                        it["order_status"] = "N30"
                        it["tracking_no"] = trk
                        it["shipping_company_code"] = car
                    return _json_resp(
                        201,
                        {
                            "shipment": {
                                "order_id": oid,
                                "shipping_code": f_live[oid]["items"][0]["shipping_code"],
                                "tracking_no": trk,
                                "shipping_company_code": car,
                                "shipment_server_id": "SHP_EXTRA_99",
                            }
                        },
                    )
                return _json_resp(404, {"error": "nf"})

            wf_f2 = StaffWorkflowController(
                db_f,
                logger,
                adapters={"CF01": Cafe24ChannelAdapter("CF01", creds, http_sender=_f_sender, allow_live_writes=True, sleep_fn=lambda _: None)},
                master_repo=master,
                contract_id=1,
            )
            wf_f2.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            cl_f = wf_f2.execute_close("CF01", wd, "P", refresh_before_close=False)
            rid_f = cl_f["run_id"]
            wf_f2.import_hanjin_rows(
                rid_f,
                [
                    {"run_id": rid_f, "revision_no": 1, "external_order_id": "O-F1", "delivery_key": "S-F1", "box_seq": 1, "tracking_no": "411111111111"},
                    {"run_id": rid_f, "revision_no": 1, "external_order_id": "O-F2", "delivery_key": "S-F2", "box_seq": 1, "tracking_no": "422222222222"},
                ],
            )
            # P2-C: Insert crash-remnant INTENT_SAVED with REAL logical key `INVOICE:CF01:{rid_f}:S-F1`
            def _ins_real_intent(conn: object) -> None:
                af = int(conn.execute("SELECT account_id FROM accounts WHERE account_code='CF01'").fetchone()["account_id"])  # type: ignore[union-attr]
                wf_id = int(conn.execute("SELECT work_id FROM work_executions LIMIT 1").fetchone()["work_id"])  # type: ignore[union-attr]
                conn.execute(  # type: ignore[union-attr]
                    """
                    INSERT INTO external_actions (
                        account_id, work_id, run_id, delivery_key, action_type,
                        logical_key, intent_payload_json, status, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, 'S-F1', 'INVOICE_REGISTER', ?, '{"representative_tracking_no":"411111111111"}', 'INTENT_SAVED', '2026-12-24T00:00:00Z', '2026-12-24T00:00:00Z')
                    """,
                    (af, wf_id, rid_f, f"INVOICE:CF01:{rid_f}:S-F1"),
                )

            db_f.execute_write_with_retry(_ins_real_intent)
            # Normal register_invoices MUST NOT crash with UNIQUE constraint; S-F1 skipped, S-F2 registered!
            reg_f = wf_f2.register_invoices("CF01", wd, rid_f)
            self.assertEqual(reg_f["registered_count"], 1)
            self.assertIn("S-F1", reg_f["skipped_incomplete"])

            # P1-F: Both ORDER_CONFIRM ("CONF_TAG_77") and INVOICE_REGISTER ("SHP_EXTRA_99") payloads preserved in DB!
            with db_f.read_connection() as conn:
                w_biz = [
                    (str(r["operation_name"]), str(r["payload_json"]))
                    for r in conn.execute("SELECT operation_name, payload_json FROM api_business_results").fetchall()
                ]
            self.assertTrue(any(op == "ORDER_CONFIRM" and "CONF_TAG_77" in pj for op, pj in w_biz))
            self.assertTrue(any(op == "INVOICE_REGISTER" and "SHP_EXTRA_99" in pj for op, pj in w_biz))

            # P2-A: 2nd shipment landline `tel2` searchable even when `safeNumber` is empty!
            ord_t2 = _sample_cf_order(
                order_id="O-TEL2",
                shipping_code="S-T2-1",
                order_item_code="O-T2-1",
                extra_items=[{"shop_no": 1, "order_item_code": "O-T2-2", "custom_product_code": "A-9a", "quantity": 1, "order_status": "N10", "shipping_code": "S-T2-2"}],
                extra_receivers=[
                    {
                        "shop_no": 1,
                        "name": "이보조",
                        "virtual_phone_no": "",
                        "cellphone": "010-5555-6666",
                        "phone": "051-777-8899",
                        "zipcode": "47015",
                        "address1": "부산",
                        "address2": "3호",
                        "shipping_code": "S-T2-2",
                    }
                ],
            )
            doc_t2 = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(ord_t2, expected_shop_no=1)[0])
            store_f = OrderDocumentStore(db_f)
            with db_f.read_connection() as conn:
                af2 = int(conn.execute("SELECT account_id FROM accounts WHERE account_code='CF01'").fetchone()["account_id"])
            store_f.upsert_order(af2, "O-TEL2", doc_t2, source_op="CF")
            srch_t2 = list_stored_orders_payload(db_f, account_code="CF01", q="0517778899")
            self.assertEqual(srch_t2["total"], 1)
            self.assertEqual(srch_t2["orders"][0]["external_order_id"], "O-TEL2")

    def test_r6_final_5_fixes(self) -> None:
        from logistics_core.practical_core import IdentifierAllocator
        from logistics_core.practical_core.channel_adapters import _build_cafe24_order_snapshot_doc
        from logistics_core.practical_core.hanjin_export import format_hanjin_outbound_key
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.sync_service import ChannelSyncService
        from logistics_core.channel_reads import Attempt, ReadResult, Request, Response

        creds = Cafe24Credentials("mymall", "cid", "csec", access_token="AT", carrier_code="0018")
        master = _make_master_stub()
        logger = WorkLogger()
        wd = date(2026, 12, 24)

        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "ops_r6.db")
            _load_adapters_and_accounts(
                db,
                {},
                env_map={"CAFE24_MALL_ID": "m1", "CAFE24_CLIENT_ID": "c1", "CAFE24_CLIENT_SECRET": "s1", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            store = OrderDocumentStore(db)
            alloc = IdentifierAllocator(db)
            sync_svc = ChannelSyncService(db, alloc, store, logger)

            # P1-01: Stream 1 (ORDER_DATE) verifies (O-R1, S-R1); Stream 2 (PAY_DATE) returns O-R1 in rejected_orders -> revoked!
            good_ord = _sample_cf_order(order_id="O-R1", shipping_code="S-R1", order_item_code="O-R1-01")
            bad_ord = json.loads(json.dumps(good_ord))
            bad_ord["receivers"] = []
            call_n = {"n": 0}

            def _list_sender(ex: RawHttpExchange) -> RawHttpResponse:
                call_n["n"] += 1
                if call_n["n"] == 1:
                    return _json_resp(200, {"orders": [good_ord], "links": []})
                return _json_resp(200, {"orders": [bad_ord], "links": []})

            ad_l = Cafe24ChannelAdapter("CF01", creds, http_sender=_list_sender, sleep_fn=lambda _: None)
            ms_r1 = sync_svc.run_multi_stream_sync(
                "CF01",
                wd,
                streams=[
                    ("CF_ORDERS_ORDER_DATE", lambda: ad_l._fetch_orders_date_window("CF_ORDERS_ORDER_DATE", date_type="order_date", start_d=wd, end_d=wd)[0]),
                    ("CF_ORDERS_PAY_DATE", lambda: ad_l._fetch_orders_date_window("CF_ORDERS_PAY_DATE", date_type="pay_date", start_d=wd, end_d=wd)[0]),
                ],
            )
            self.assertNotIn(("O-R1", "S-R1"), ms_r1.verified_order_delivery_pairs)
            self.assertNotIn("S-R1", ms_r1.verified_delivery_keys)
            self.assertIn("O-R1", ms_r1.failed_detail_order_ids)

            # P1-02: Naive updatedAt (11:00:01) ahead of received_at (11:00:00+09:00) promoted as KST-aware ISO,
            # so subsequent 11:05:00+09:00 update is NOT rejected as stale!
            o_n1 = _sample_cf_order(order_id="O-N1", shipping_code="S-N1", order_item_code="O-N1-01", order_status="N10")
            o_n1["order_date"] = "2026-12-24T11:00:01"
            o_n1["payment_date"] = "2026-12-24T11:00:01"
            d_n1 = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(o_n1, expected_shop_no=1)[0])

            o_n2 = _sample_cf_order(order_id="O-N1", shipping_code="S-N1", order_item_code="O-N1-01", order_status="N20")
            o_n2["order_date"] = "2026-12-24T11:05:00+09:00"
            o_n2["payment_date"] = "2026-12-24T11:05:00+09:00"
            d_n2 = _build_cafe24_order_snapshot_doc(_parse_cafe24_order_to_shipments(o_n2, expected_shop_no=1)[0])

            req_n1 = Request(account="CF01", stream="CF_ORDERS_ORDER_DATE", method="GET", url="https://x/n1", params=())
            req_n2 = Request(account="CF01", stream="CF_ORDERS_ORDER_DATE", method="GET", url="https://x/n2", params=())
            rr_n1 = ReadResult(
                attempts=(Attempt(request=req_n1, response=Response(status=200, body=json.dumps({"data": [d_n1]}).encode("utf-8"), received_at=datetime(2026, 12, 24, 11, 0, 0, tzinfo=KST)), error=None),),
                sources=(), issues=(), terminal=True,
            )
            rr_n2 = ReadResult(
                attempts=(Attempt(request=req_n2, response=Response(status=200, body=json.dumps({"data": [d_n2]}).encode("utf-8"), received_at=datetime(2026, 12, 24, 11, 5, 1, tzinfo=KST)), error=None),),
                sources=(), issues=(), terminal=True,
            )
            sync_svc.run_multi_stream_sync("CF01", wd, streams=[("CF_ORDERS_ORDER_DATE", lambda: rr_n1)])
            sync_svc.run_multi_stream_sync("CF01", wd, streams=[("CF_ORDERS_ORDER_DATE", lambda: rr_n2)])
            with db.read_connection() as conn:
                r_n = conn.execute("SELECT order_status, source_observed_at_utc FROM orders WHERE external_order_id='O-N1'").fetchone()
            self.assertEqual(str(r_n["order_status"]), "PREPARING")
            self.assertIn("+09:00", str(r_n["source_observed_at_utc"]))

            # P1-03 & P1-04 & P2-01:
            # - HTTP 422 error JSON on PUT & POST persisted into api_business_results
            # - Combined Hanjin import with 1 normal + 1 INTENT_SAVED pending-locked returns PARTIAL & pending_locked_count=1
            db2 = OperationsDB(Path(td) / "ops_r6_wf.db")
            _load_adapters_and_accounts(
                db2,
                {},
                env_map={"CAFE24_MALL_ID": "m1", "CAFE24_CLIENT_ID": "c1", "CAFE24_CLIENT_SECRET": "s1", "CAFE24_ACCESS_TOKEN": "AT"},
                token_cache_dir=Path(td),
            )
            o_e1 = _sample_cf_order(order_id="O-E1", shipping_code="S-E1", order_item_code="O-E1-01", custom_product_code="A-9a", order_status="N10")
            o_e2 = _sample_cf_order(order_id="O-E2", shipping_code="S-E2", order_item_code="O-E2-01", custom_product_code="A-9a", order_status="N10")
            e_live = {"O-E1": o_e1, "O-E2": o_e2}

            def _err_sender(ex: RawHttpExchange) -> RawHttpResponse:
                u = urlparse(ex.url)
                if ex.method == "GET" and u.path == "/api/v2/admin/orders":
                    return _json_resp(200, {"orders": list(e_live.values()), "links": []})
                if ex.method == "GET" and u.path.startswith("/api/v2/admin/orders/"):
                    return _json_resp(200, {"order": e_live[u.path.rsplit("/", 1)[-1]]})
                if ex.method == "PUT" and u.path == "/api/v2/admin/orders":
                    body = json.loads((ex.body_bytes or b"{}").decode("utf-8"))
                    oid = body["requests"][0]["order_id"]
                    if oid == "O-E1":
                        return _json_resp(422, {"error": {"code": 422, "message": "ERR_ITEM_422", "order_item_code": "O-E1-01"}})
                    for it in e_live[oid]["items"]:
                        it["order_status"] = "N20"
                    return _json_resp(200, {"orders": [{"order_id": oid, "order_item_code": ["O-E2-01"]}]})
                if ex.method == "POST" and u.path.endswith("/shipments"):
                    return _json_resp(422, {"error": {"code": 422, "message": "ERR_SHIP_422", "order_item_code": "O-E2-01"}})
                return _json_resp(404, {"error": "nf"})

            wf2 = StaffWorkflowController(
                db2,
                logger,
                adapters={"CF01": Cafe24ChannelAdapter("CF01", creds, http_sender=_err_sender, allow_live_writes=True, sleep_fn=lambda _: None)},
                master_repo=master,
                contract_id=1,
            )
            wf2.run_day_start_or_sync("CF01", wd, mode="DAY_START", scope="FULL")
            cl2 = wf2.execute_close("CF01", wd, "P", refresh_before_close=False)
            rid2 = cl2["run_id"]

            # Put INTENT_SAVED on S-E1 and import combined CSV containing S-E1 (pending locked) + S-E2 (normal match)
            with db2.read_connection() as conn:
                fb_e1 = int(
                    conn.execute(
                        "SELECT fb.frozen_box_id FROM frozen_boxes fb JOIN run_deliveries rd ON fb.run_delivery_id=rd.run_delivery_id WHERE rd.run_id=? AND rd.delivery_key='S-E1'",
                        (rid2,),
                    ).fetchone()["frozen_box_id"]
                )
                fb_e2 = int(
                    conn.execute(
                        "SELECT fb.frozen_box_id FROM frozen_boxes fb JOIN run_deliveries rd ON fb.run_delivery_id=rd.run_delivery_id WHERE rd.run_id=? AND rd.delivery_key='S-E2'",
                        (rid2,),
                    ).fetchone()["frozen_box_id"]
                )

            def _ins_pend(conn: object) -> None:
                ae = int(conn.execute("SELECT account_id FROM accounts WHERE account_code='CF01'").fetchone()["account_id"])  # type: ignore[union-attr]
                we = int(conn.execute("SELECT work_id FROM work_executions LIMIT 1").fetchone()["work_id"])  # type: ignore[union-attr]
                conn.execute(  # type: ignore[union-attr]
                    """
                    INSERT INTO external_actions (
                        account_id, work_id, run_id, delivery_key, action_type,
                        logical_key, intent_payload_json, status, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, 'S-E1', 'INVOICE_REGISTER', ?, '{"representative_tracking_no":"410000000001"}', 'INTENT_SAVED', '2026-12-24T00:00:00Z', '2026-12-24T00:00:00Z')
                    """,
                    (ae, we, rid2, f"INVOICE:CF01:{rid2}:S-E1"),
                )

            db2.execute_write_with_retry(_ins_pend)
            k1 = format_hanjin_outbound_key(rid2, 1, frozen_box_id=fb_e1)
            k2 = format_hanjin_outbound_key(rid2, 1, frozen_box_id=fb_e2)
            csv_bytes = f"출고번호,운송장번호\n{k1},410000000011\n{k2},410000000022\n".encode("utf-8-sig")
            comb = wf2.import_combined_hanjin_file_bytes("combined_result.csv", csv_bytes)
            self.assertEqual(comb["status"], "PARTIAL")
            self.assertEqual(comb["matched_boxes"], 1)
            self.assertEqual(comb["locked_count"], 1)
            self.assertEqual(comb["finalized_locked_count"], 0)
            self.assertEqual(comb["pending_locked_count"], 1)

            # Register S-E2 -> HTTP 422 -> both PUT 422 (ERR_ITEM_422) and POST 422 (ERR_SHIP_422) preserved in DB!
            wf2.register_invoices("CF01", wd, rid2)
            with db2.read_connection() as conn:
                err_rows = [
                    (str(r["operation_name"]), str(r["result_kind"]), str(r["payload_json"]))
                    for r in conn.execute("SELECT operation_name, result_kind, payload_json FROM api_business_results").fetchall()
                ]
            self.assertTrue(any(op == "ORDER_CONFIRM" and rk == "ERROR" and "ERR_ITEM_422" in pj for op, rk, pj in err_rows))
            self.assertTrue(any(op == "INVOICE_REGISTER" and rk == "ERROR" and "ERR_SHIP_422" in pj for op, rk, pj in err_rows))


if __name__ == "__main__":
    unittest.main()
