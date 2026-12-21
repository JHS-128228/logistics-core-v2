"""End-to-End Integration Tests for Remaining Operational Capabilities:

1. Naver Commerce OAuth2 Token Auto-Issuance, Caching & 401 Refresh (`NaverTokenManager`).
2. Full Coupang (6-state + CANCEL/RETURN claims) & Naver (CHANGED -> DETAILS -> CONDITIONAL)
   query contracts wired into `StaffWorkflowController` (`scope="FULL"`).
3. Central `ProductMaster.db` SQLite repository (`SqliteProductMasterRepo`) wired into CLI `serve`
   and full packing/checklist/close HTTP workflow.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs
from urllib.request import Request as UrlRequest, urlopen

from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpExchange,
    RawHttpResponse,
)
from logistics_core.practical_core.cli import build_staff_server_from_cli
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.master_db import SqliteProductMasterRepo
from logistics_core.practical_core.staff_ui import StaffAppServer, StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger
from logistics_core.product_packing import FreightContract, ItemPacking, PackSpec


def _http_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    if payload is None:
        req = UrlRequest(url, method="GET")
    else:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = UrlRequest(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class TestPracticalCoreFullIntegration(unittest.TestCase):
    def test_naver_oauth2_token_manager_auto_issue_cache_and_401_refresh(self) -> None:
        """NaverTokenManager issues OAuth2 token, caches it across reads, and refreshes on HTTP 401."""
        token_calls = 0
        auth_headers_seen: list[str] = []
        first_query = True

        def fake_nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
            nonlocal token_calls, first_query
            now = datetime.now(timezone.utc)
            if ex.url.endswith("/v1/oauth2/token"):
                token_calls += 1
                form = parse_qs(ex.body_bytes.decode("utf-8"))
                self.assertEqual(form["client_id"], ["nv-client-1"])
                self.assertEqual(form["grant_type"], ["client_credentials"])
                self.assertEqual(form["type"], ["SELF"])
                self.assertEqual(form["client_secret_sign"], ["SIGNED_TEST_SIG"])
                return RawHttpResponse(
                    200,
                    json.dumps({"access_token": f"tok-{token_calls}", "expires_in": 3600}).encode("utf-8"),
                    {},
                    now,
                )
            auth_headers_seen.append(ex.headers.get("Authorization", ""))
            if first_query:
                first_query = False
                return RawHttpResponse(401, b'{"message":"expired"}', {}, now)
            return RawHttpResponse(
                200,
                json.dumps(
                    {
                        "data": {
                            "contents": [],
                            "pagination": {"page": 1, "hasNext": False},
                        }
                    }
                ).encode("utf-8"),
                {},
                now,
            )

        creds = NaverCredentials(
            client_id="nv-client-1",
            client_secret="nv-secret-1",
            signer_fn=lambda _msg, _sec: "SIGNED_TEST_SIG",
        )
        ad = NaverChannelAdapter("NV01", creds, http_sender=fake_nv_sender)

        # First fetch hits 401 with tok-1 -> invalidates -> issues tok-2 -> succeeds!
        rr1 = ad.fetch_orders(date(2026, 12, 16))
        self.assertEqual(token_calls, 2)
        self.assertEqual(auth_headers_seen, ["Bearer tok-1", "Bearer tok-2"])
        self.assertTrue(rr1.terminal)

        # Second fetch reuses cached tok-2 without calling /oauth2/token again!
        rr2 = ad.fetch_orders(date(2026, 12, 16))
        self.assertEqual(token_calls, 2)
        self.assertEqual(auth_headers_seen[-1], "Bearer tok-2")
        self.assertTrue(rr2.terminal)

    def test_coupang_and_naver_full_query_contracts_via_staff_workstation_http(self) -> None:
        """scope='FULL' runs Coupang 6-state+claims and Naver CHANGED->DETAILS->CONDITIONAL over HTTP."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            alloc.register_account("CP", "쿠팡1")
            alloc.register_account("NV", "네이버1")

            master = SqliteProductMasterRepo(Path(tmp) / "ProductMaster.db")
            master.seed_from_config(
                {
                    "products": [
                        {
                            "code": "PROD-1",
                            "name": "원두",
                            "weight_g": 500,
                            "max_per_box": 5,
                            "channel_codes": {"CP01": "SKU-CP-1", "NV01": "SKU-NV-1"},
                        }
                    ]
                }
            )

            cp_urls: list[str] = []

            def fake_cp(ex: RawHttpExchange) -> RawHttpResponse:
                cp_urls.append(ex.url)
                now = datetime.now(timezone.utc)
                if "status=ACCEPT" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "1001001",
                                        "shipmentBoxId": "2001001",
                                        "status": "ACCEPT",
                                        "orderedAt": "2026-12-16T09:00:00+09:00",
                                        "receiver": {"name": "홍길동", "safeNumber": "0502-1111-2222", "addr1": "서울"},
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-CP-1", "shippingCount": 2}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if "cancelType=CANCEL" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "receiptId": "99001",
                                        "orderId": "1001999",
                                        "cancelType": "CANCEL",
                                        "returnItems": [{"shipmentBoxId": "2001999"}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                return RawHttpResponse(200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8"), {}, now)

            nv_urls: list[str] = []

            def fake_nv(ex: RawHttpExchange) -> RawHttpResponse:
                nv_urls.append(ex.url)
                now = datetime.now(timezone.utc)
                if "/last-changed-statuses" in ex.url:
                    if "2026-12-16" not in ex.url:
                        return RawHttpResponse(
                            200,
                            json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8"),
                            {},
                            now,
                        )
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "data": {
                                    "count": 1,
                                    "lastChangeStatuses": [
                                        {
                                            "orderId": "202612160001",
                                            "productOrderId": "202612160002",
                                            "lastChangedDate": "2026-12-16T09:05:00+09:00",
                                            "lastChangedType": "PAYED",
                                        }
                                    ],
                                }
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if "/product-orders/query" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "data": [
                                    {
                                        "order": {"orderId": "202612160001", "orderDate": "2026-12-16T09:00:00+09:00"},
                                        "productOrder": {
                                            "productOrderId": "202612160002",
                                            "sellerProductCode": "SKU-NV-1",
                                            "quantity": 1,
                                            "productOrderStatus": "PAYED",
                                        },
                                    }
                                ]
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                return RawHttpResponse(
                    200,
                    json.dumps({"data": {"contents": [], "pagination": {"page": 1, "hasNext": False}}}).encode("utf-8"),
                    {},
                    now,
                )

            cp_ad = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=fake_cp)
            nv_ad = NaverChannelAdapter("NV01", NaverCredentials("cid", token_provider=lambda: "tok"), http_sender=fake_nv)

            logger = WorkLogger()
            wf = StaffWorkflowController(
                db, logger, adapters={"CP01": cp_ad, "NV01": nv_ad}, master_repo=master, contract_id=1
            )
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                st_cp, res_cp = _http_json(
                    f"{url}/api/actions/day_start",
                    {"account_code": "CP01", "work_date": "2026-12-16", "mode": "DAY_START", "scope": "FULL"},
                )
                self.assertEqual(st_cp, 200)
                self.assertEqual(res_cp["status"], "SUCCESS")
                self.assertEqual(res_cp["scope"], "FULL")
                self.assertIn("CP_LIST_ACCEPT", res_cp["streams_executed"])
                self.assertIn("CP_CLAIM_CANCEL", res_cp["streams_executed"])
                self.assertIn("CP_CLAIM_RETURN_RU", res_cp["streams_executed"])
                self.assertGreaterEqual(len(res_cp["streams_executed"]), 11)

                st_nv, res_nv = _http_json(
                    f"{url}/api/actions/day_start",
                    {"account_code": "NV01", "work_date": "2026-12-16", "mode": "DAY_START", "scope": "FULL"},
                )
                self.assertEqual(st_nv, 200)
                self.assertEqual(res_nv["status"], "SUCCESS")
                self.assertEqual(list(dict.fromkeys(res_nv["streams_executed"])), ["NV_CHANGED", "NV_DETAILS", "NV_CONDITIONAL"])
                self.assertGreaterEqual(res_nv["orders_inserted"], 1)
            finally:
                srv.stop()

    def test_sqlite_product_master_db_cli_wiring_and_checklist(self) -> None:
        """Central ProductMaster.db is wired via CLI --master-db and drives packing & checklist."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ops_db_path = tdir / "Operations.db"
            master_db_path = tdir / "ProductMaster.db"

            # Pre-populate central ProductMaster.db directly (not via JSON config!)
            master = SqliteProductMasterRepo(master_db_path)
            master.upsert_freight_contract(
                FreightContract(
                    contract_id=1,
                    carrier_code="HANJIN",
                    deduction_mm=0,
                    max_size_mm=1600,
                    max_weight_g=20000,
                    default_band_code="소",
                    bands=(("극소", 800), ("소", 1000), ("중", 1200), ("대", 1600)),
                )
            )
            master.upsert_item(
                ItemPacking(
                    item_id=101,
                    manufacturer_box_qty=None,
                    max_pack_qty=4,
                    invoice_name="중앙DB원두",
                    checklist_name="중앙DB원두 500g",
                    specs=(
                        PackSpec(
                            quantity=1,
                            is_packable=True,
                            dimensions_mm=(200, 150, 100),
                            weight_g=500,
                            invoice_name="중앙DB원두",
                            checklist_name="중앙DB원두 500g",
                            recommended_material_id=None,
                            recommended_material_name="중박스",
                        ),
                    ),
                    freight_rules=(),
                    packing_group_id=None,
                    dimensions_mm=(200, 150, 100),
                    weight_g=500,
                    category="COFFEE",
                    storage_location="A-01",
                )
            )
            master.upsert_sales_product(
                sales_product_id=501,
                product_name="중앙DB원두 세트",
                components=[(101, "EA", 1, 1)],
                channel_codes=["SKU-CENTRAL-101"],
            )

            cfg_path = tdir / "cfg.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "channel": "CP",
                                "account_code": "CP01",
                                "display_name": "쿠팡본점",
                                "vendor_id": "A00012345",
                                "access_key": "ak",
                                "secret_key": "sk",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            # Seed one order into Operations.db, then start server via CLI with --master-db
            srv = build_staff_server_from_cli(
                ops_db_path, host="127.0.0.1", port=0, config_path=cfg_path, master_db_path=master_db_path
            )
            url = srv.start_background()
            try:
                assert srv.workflow is not None
                srv.workflow.order_store.upsert_order(
                    1,
                    "7770001",
                    {
                        "orderId": "7770001",
                        "shipmentBoxId": "8880001",
                        "status": "ACCEPT",
                        "receiverName": "김중앙",
                        "receiverSafeNumber": "0502-5555-6666",
                        "receiverAddress": "부산시",
                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-CENTRAL-101", "shippingCount": 6}],
                    },
                    source_op="Q",
                    source_observed_at_utc="2026-12-16T09:00:00Z",
                )
                st, chk = _http_json(f"{url}/api/actions/checklist", {"account_code": "CP01"})
                self.assertEqual(st, 200)
                self.assertEqual(chk["total_boxes"], 2)  # 6 units / max 4 per box = 2 boxes
                self.assertIn("중앙DB원두 500g", chk["checklist_text"])
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
