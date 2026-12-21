"""R6 counterexample regression tests for F10 residual, F13, F14, and F15."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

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
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger
from logistics_core.product_packing import FreightContract, ItemPacking


class TestPracticalCoreR6Fixes(unittest.TestCase):
    def test_f10_residual_wrong_shipment_id_and_empty_or_failed_reconcile_are_unverifiable(self) -> None:
        """F10 residual (HIGH): mismatched shipmentBoxId, empty data, or business failure MUST be unverifiable."""
        creds = CoupangCredentials("A0001", "ak", "sk")

        def make_adapter(resp_obj: dict) -> CoupangChannelAdapter:
            def _sender(ex: RawHttpExchange) -> RawHttpResponse:
                return RawHttpResponse(
                    200,
                    json.dumps(resp_obj, ensure_ascii=False).encode("utf-8"),
                    {},
                    datetime.now(timezone.utc),
                )

            return CoupangChannelAdapter("CP01", creds, http_sender=_sender)

        # 1. Wrong shipmentBoxId=999 with INSTRUCT when querying 888
        ad_wrong_box_confirm = make_adapter(
            {"code": 200, "data": {"orderId": 1001, "shipmentBoxId": 999, "status": "INSTRUCT"}}
        )
        self.assertIsNone(ad_wrong_box_confirm.make_confirm_reconcile_fn()("888"))

        # 2. Wrong shipmentBoxId=999 with invoiceNumber when querying 888
        ad_wrong_box_inv = make_adapter(
            {
                "code": 200,
                "data": {"orderId": 1001, "shipmentBoxId": 999, "status": "DEPARTURE", "invoiceNumber": "450000001234"},
            }
        )
        self.assertEqual(
            ad_wrong_box_inv.make_invoice_reconcile_fn()("888", "450000001234").status,
            "UNVERIFIABLE",
        )

        # 3. HTTP 200, empty business data {}
        ad_empty = make_adapter({"code": 200, "data": {}})
        self.assertIsNone(ad_empty.make_confirm_reconcile_fn()("888"))
        self.assertEqual(ad_empty.make_invoice_reconcile_fn()("888", "450000001234").status, "UNVERIFIABLE")

        # 4. HTTP 200, business failure response inside data
        ad_biz_fail = make_adapter(
            {
                "code": 200,
                "data": {"orderId": 1001, "shipmentBoxId": 888, "succeed": False, "responseCode": 1, "status": "ACCEPT"},
            }
        )
        self.assertIsNone(ad_biz_fail.make_confirm_reconcile_fn()("888"))
        self.assertEqual(ad_biz_fail.make_invoice_reconcile_fn()("888", "450000001234").status, "UNVERIFIABLE")

    def test_f13_and_f15_purpose_specific_contracts_and_single_q_work_code(self) -> None:
        """F13 (HIGH) & F15 (MEDIUM): Day Start=FULL, Q=INCREMENTAL, Close=PRE_CLOSE, and ONE Q work_code per sync."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db = OperationsDB(tdir / "ops.db")
            master = SqliteProductMasterRepo(tdir / "ProductMaster.db")
            cid = master.seed_from_config(
                {"products": [{"code": "SKU-R6", "name": "R6상품", "weight_g": 400, "dimensions_mm": [200, 150, 100]}]}
            )

            cp_urls: list[str] = []

            def fake_cp(ex: RawHttpExchange) -> RawHttpResponse:
                cp_urls.append(ex.url)
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and "status=ACCEPT" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "96001",
                                        "shipmentBoxId": "86001",
                                        "status": "ACCEPT",
                                        "orderedAt": "2026-12-16T09:00:00+09:00",
                                        "receiver": {"name": "김철수", "safeNumber": "0502-1111-2222", "addr1": "서울"},
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-R6", "shippingCount": 1}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "GET":
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}', {}, now)
                if ex.method == "PATCH":
                    return RawHttpResponse(
                        200,
                        b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":86001,"succeed":true}]}}',
                        {},
                        now,
                    )
                return RawHttpResponse(404, b"{}", {}, now)

            cp_ad = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=fake_cp)
            nv_urls: list[str] = []

            def fake_nv(ex: RawHttpExchange) -> RawHttpResponse:
                nv_urls.append(ex.url)
                now = datetime.now(timezone.utc)
                if "last-changed-statuses" in ex.url:
                    return RawHttpResponse(200, b'{"data":{"count":0,"lastChangeStatuses":[]}}', {}, now)
                return RawHttpResponse(
                    200,
                    b'{"data":{"contents":[],"pagination":{"page":1,"hasNext":false}}}',
                    {},
                    now,
                )

            nv_ad = NaverChannelAdapter("NV01", NaverCredentials("cid", token_provider=lambda: "tok"), http_sender=fake_nv)

            from logistics_core.practical_core.allocator import IdentifierAllocator

            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡본점")
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버본점")

            wf = StaffWorkflowController(
                db, WorkLogger(), adapters={"CP01": cp_ad, "NV01": nv_ad}, master_repo=master, contract_id=cid
            )

            # 1. Default Day Start -> FULL (11 Coupang streams), ONE logical Q work_code + 11 REQ rows
            ds = wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START")
            self.assertEqual(ds["status"], "SUCCESS")
            self.assertEqual(ds["scope"], "FULL")
            self.assertEqual(len(ds["streams_executed"]), 11)
            self.assertTrue(ds["work_code"].endswith("Q01"))

            with db.read_connection() as conn:
                q_count = conn.execute("SELECT COUNT(*) FROM work_executions WHERE work_kind = 'Q'").fetchone()[0]
                req_count = conn.execute("SELECT COUNT(*) FROM http_requests WHERE attempt_exec_id IN (SELECT attempt_exec_id FROM execution_attempts)").fetchone()[0]
            self.assertEqual(q_count, 1)
            self.assertEqual(req_count, 11)

            # 2. Default Q -> INCREMENTAL (4 Coupang streams, avoids FINAL_DELIVERY etc.) -> Q02
            cp_urls.clear()
            q_res = wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="Q")
            self.assertEqual(q_res["scope"], "INCREMENTAL")
            self.assertEqual(len(q_res["streams_executed"]), 4)
            self.assertTrue(q_res["work_code"].endswith("Q02"))

            # 3. Pre-close refresh -> PRE_CLOSE (3 Coupang streams) -> Q03
            c_res = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=True)
            self.assertEqual(c_res["pre_close_refresh"]["scope"], "PRE_CLOSE")
            self.assertEqual(len(c_res["pre_close_refresh"]["streams_executed"]), 3)
            self.assertEqual(c_res["confirmed_count"], 1)

            # 4. Naver: Day Start=FULL (CHANGED+CONDITIONAL), Q=INCREMENTAL (CHANGED only when no changed IDs)
            nv_ds = wf.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="DAY_START")
            self.assertEqual(nv_ds["scope"], "FULL")
            self.assertEqual(list(dict.fromkeys(nv_ds["streams_executed"])), ["NV_CHANGED", "NV_CONDITIONAL"])
            self.assertEqual(nv_ds["streams_executed"].count("NV_CHANGED"), 10)

            nv_q = wf.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="Q")
            self.assertEqual(nv_q["scope"], "INCREMENTAL")
            self.assertEqual(nv_q["streams_executed"], ["NV_CHANGED"])

    def test_f14_central_product_master_is_strictly_read_only_on_startup(self) -> None:
        """F14 (HIGH): Startup with existing ProductMaster.db MUST NOT mutate product data and MUST be read-only."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ops_db = tdir / "Operations.db"
            master_db = tdir / "ProductMaster.db"
            cfg_path = tdir / "config.json"

            # Pre-populate central ProductMaster.db with authoritative Original data (max_pack_qty=4)
            seed_repo = SqliteProductMasterRepo(master_db, read_only=False)
            seed_repo.upsert_freight_contract(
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
            seed_repo.upsert_item(
                ItemPacking(
                    item_id=101,
                    manufacturer_box_qty=None,
                    max_pack_qty=4,
                    invoice_name="Original",
                    checklist_name="Original",
                    packing_group_id=1,
                    dimensions_mm=(200, 150, 100),
                    weight_g=500,
                    category=None,
                    storage_location=None,
                    specs=(),
                    freight_rules=(),
                )
            )
            seed_repo.upsert_sales_product(101, "Original", [(101, "EA", 1, 1)], ["SKU-ORIG"])

            # Workstation config has conflicting Changed / max_pack_qty=99
            cfg_path.write_text(
                json.dumps(
                    {
                        "products": [
                            {"item_id": 101, "sku": "SKU-ORIG", "name": "Changed", "max_pack_qty": 99, "weight_g": 999}
                        ]
                    }
                ),
                encoding="utf-8",
            )

            srv = build_staff_server_from_cli(ops_db, port=0, config_path=cfg_path, master_db_path=master_db)
            try:
                wf = srv.workflow
                self.assertIsNotNone(wf)
                self.assertTrue(wf.master_repo.read_only)

                # Verify central ProductMaster.db was NOT modified
                snap = wf.master_repo.read_codes(["SKU-ORIG"], contract_id=1)
                item = snap.packing.items[0]
                self.assertEqual(item.invoice_name, "Original")
                self.assertEqual(item.max_pack_qty, 4)

                # Direct write attempts on runtime repo MUST fail
                with self.assertRaises(PermissionError):
                    wf.master_repo.seed_from_config({"products": [{"sku": "X", "name": "Bad"}]})
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
