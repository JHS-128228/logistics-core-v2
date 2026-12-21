"""CP5 Verification Suite: Multi-Metric Operational Reporting, Generic Nested-Field Extraction & CSV Export,
and Local-Only (127.0.0.1) Staff Operations Web UI (Real-Time Korean Logs + Important Notices + API).
"""
from __future__ import annotations

import csv
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from urllib.request import urlopen

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core.close_service import ConfirmAttemptResult
from logistics_core.practical_core import (
    CloseService,
    IdentifierAllocator,
    InvoiceRegisterAttemptResult,
    InvoiceService,
    OperationsDB,
    OrderDocumentStore,
    StaffAppServer,
    WorkLogger,
    build_operational_report,
    export_extracted_orders_csv,
    plan_deliveries_for_orders,
)
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)


class _ReadOnlyMasterStub:
    def __init__(self, contract: FreightContract, items: tuple[ItemPacking, ...], code_map: dict[str, CodeLookup]) -> None:
        self._contract = contract
        self._items = items
        self._code_map = code_map

    def read_codes(self, codes: tuple[str, ...], *, contract_id: int | None = None) -> MasterSnapshot:
        results = tuple(
            self._code_map.get(c, CodeLookup(code=c, status="NOT_FOUND", sales_product_id=None, product_name=None, components=()))
            for c in codes
        )
        return MasterSnapshot(
            identity="synthetic-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


class TestPracticalCoreCP5(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.db = OperationsDB(self.tmp_path / "LogisticsOperations.db")
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.logger = WorkLogger()
        self.close = CloseService(self.db, self.alloc, self.logger)
        self.inv = InvoiceService(self.db, self.alloc, self.logger)

        self.alloc.register_channel("CP", "Coupang")
        self.cp01 = self.alloc.register_account("CP", "쿠팡 본점")
        self.work_date = date(2026, 12, 16)

        self.contract = FreightContract(
            contract_id=1,
            carrier_code="HANJIN",
            deduction_mm=100,
            max_size_mm=1700,
            max_weight_g=20000,
            default_band_code="C",
            bands=(("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600)),
        )
        item_a = ItemPacking(
            item_id=10,
            manufacturer_box_qty=4,
            max_pack_qty=None,
            invoice_name="커피원두",
            checklist_name="커피원두",
            specs=(
                PackSpec(4, True, (300, 250, 200), 2000, "커피원두 4팩", "커피원두 4팩", None, None),
                PackSpec(2, True, (250, 200, 150), 1000, "커피원두 2팩", "커피원두 2팩", None, None),
            ),
            freight_rules=(FreightRule(4, "AUTO", None),),
            packing_group_id=None,
            dimensions_mm=(None, None, None),
            weight_g=None,
            category="음료",
            storage_location="A-01",
        )
        self.master = _ReadOnlyMasterStub(
            contract=self.contract,
            items=(item_a,),
            code_map={
                "SKU-COFFEE": CodeLookup(
                    code="SKU-COFFEE",
                    status="FOUND",
                    sales_product_id=100,
                    product_name="커피원두",
                    components=(Component(item_id=10, item_name="커피원두", quantity=1, base_unit="팩", display_order=1),),
                ),
            },
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_operational_report_and_universal_field_csv_extraction(self) -> None:
        """§5: report separates orders/pre-cancel/shipped/boxes/items/post-returns/unknown-handover; generic CSV extracts nested fields."""
        doc1 = {
            "orderId": "ORD-R1",
            "shipmentBoxId": "BOX-R1",
            "status": "ACCEPT",
            "receiverName": "김출고",
            "receiverSafeNumber": "0502-1111-2222",
            "customAnalytics": {"channelCampaign": "WINTER-2026"},
            "orderItems": [{"externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 6}],
        }
        doc2 = {
            "orderId": "ORD-R2",
            "shipmentBoxId": "BOX-R2",
            "status": "ACCEPT",
            "receiverName": "이취소",
            "receiverSafeNumber": "0502-3333-4444",
            # customAnalytics intentionally absent -> must be marked [UNCOLLECTED]
            "orderItems": [{"externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 4}],
        }
        self.store.upsert_order(self.cp01.account_id, "ORD-R1", doc1, source_op="CP_Q")
        self.store.upsert_order(self.cp01.account_id, "ORD-R2", doc2, source_op="CP_Q")

        planned = plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": "ORD-R1", "doc": doc1}, {"external_order_id": "ORD-R2", "doc": doc2}],
            master_repo=self.master,
            contract_id=1,
        )
        res = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert res.run is not None
        run_id = res.run.run_id

        # Pre-dispatch cancel ORD-R2; ship ORD-R1 (2 boxes, 6 packs, handover date unknown -> NULL)
        self.close.revise_run_for_cancellation(run_id, "BOX-R2")
        self.inv.import_hanjin_results(
            run_id,
            [
                {"run_id": run_id, "revision_no": 2, "delivery_key": "BOX-R1", "box_seq": 1, "tracking_no": "450000001111"},
                {"run_id": run_id, "revision_no": 2, "delivery_key": "BOX-R1", "box_seq": 2, "tracking_no": "450000002222"},
            ],
        )
        self.inv.register_invoices_for_run(
            self.cp01.account_code,
            self.work_date,
            run_id,
            register_fn=lambda _dk, _rt, _p: InvoiceRegisterAttemptResult("REGISTERED"),
        )
        # Post-dispatch return event on ORD-R1 -> must NOT deduct from shipped_item_quantities
        self.inv.record_post_dispatch_event(
            self.cp01.account_code, "BOX-R1", event_type="RETURN_REQUESTED", detail={"qty": 6}
        )

        rep = build_operational_report(self.db, account_code=self.cp01.account_code)
        self.assertEqual(rep.total_orders_stored, 2)
        self.assertEqual(rep.pre_dispatch_cancelled_deliveries, 1)
        self.assertEqual(rep.shipped_deliveries, 1)
        self.assertEqual(rep.shipped_box_count, 2)
        self.assertEqual(rep.shipped_item_quantities, {10: 6})
        self.assertEqual(rep.post_dispatch_return_events, 1)
        self.assertEqual(rep.unknown_handover_date_count, 1)

        # Generic nested field extraction to CSV (UTF-8-SIG) without any extra API calls
        out_csv = self.tmp_path / "extract.csv"
        ext = export_extracted_orders_csv(
            self.db,
            ["receiverName", "customAnalytics.channelCampaign", "orderItems.0.shippingCount"],
            out_csv,
            account_code=self.cp01.account_code,
        )
        self.assertEqual(ext.row_count, 2)
        self.assertEqual(ext.uncollected_cell_count, 1)
        with out_csv.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["customAnalytics.channelCampaign"], "WINTER-2026")
        self.assertEqual(rows[1]["customAnalytics.channelCampaign"], "[UNCOLLECTED]")

    def test_local_staff_ui_server_live_logs_notices_and_localhost_guard(self) -> None:
        """O01/O03/O04/O09: localhost-only binding, live Korean logs & important notices separated, CSV/JSON extract works."""
        # Non-localhost bind must be rejected (O03/O09)
        with self.assertRaises(ValueError):
            StaffAppServer(self.db, self.logger, host="0.0.0.0", port=0)

        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-UI-1",
            {"orderId": "ORD-UI-1", "receiverName": "박직원", "status": "ACCEPT"},
            source_op="CP_Q",
        )
        self.logger.emit(level="INFO", category="GENERAL", phase="SUMMARY", message_ko="[CP01] 오늘 조회 완료")
        self.logger.emit(
            level="WARNING",
            category="IMPORTANT_NOTICE",
            phase="ALERT",
            message_ko="[CP01] 미등록 코드 1건 보류 — secret_token=TOP_SECRET_999",
        )

        server = StaffAppServer(self.db, self.logger, host="127.0.0.1", port=0)
        base = server.start_background()
        try:
            # 1) HTML dashboard loads
            html_body = urlopen(f"{base}/").read().decode("utf-8")
            self.assertIn("직원 운영 대시보드", html_body)
            self.assertIn("LOCAL ONLY", html_body)

            # 2) /api/overview separates GENERAL vs IMPORTANT_NOTICE and scrubs secrets
            ov = json.loads(urlopen(f"{base}/api/overview").read().decode("utf-8"))
            self.assertEqual(ov["report"]["total_orders_stored"], 1)
            self.assertEqual(len(ov["logs"]["general"]), 1)
            self.assertEqual(len(ov["logs"]["important_notices"]), 1)
            self.assertNotIn("TOP_SECRET_999", ov["logs"]["important_notices"][0]["message_ko"])

            # 3) /api/extract returns JSON and CSV cleanly
            ex_json = json.loads(urlopen(f"{base}/api/extract?fields=receiverName,missingField").read().decode("utf-8"))
            self.assertEqual(ex_json["row_count"], 1)
            self.assertEqual(ex_json["rows"][0]["receiverName"], "박직원")
            self.assertEqual(ex_json["rows"][0]["missingField"], "[UNCOLLECTED]")

            ex_csv = urlopen(f"{base}/api/extract?format=csv&fields=receiverName").read().decode("utf-8-sig")
            self.assertIn("박직원", ex_csv)
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
