"""Independent Review R3 Counterexample Regression Tests (F01~F05).

Directly reproduces and guards against every finding from the independent review:
- F01 (HIGH): Cross-account invoice registration & close resume MUST be rejected with 0 external calls.
- F02 (HIGH): CloseService MUST NOT fabricate SENT_CONFIRMED / COMPLETED when confirm_fn is None.
- F03 (HIGH): Final close (F) MUST inspect DB for remaining unclosed deliveries even when caller passes [].
- F04 (HIGH): Naver multiple productOrderIds under the same orderId (via real NaverReads) MUST all be
              preserved in latest_doc_json and planned independently without silent loss.
- F05 (MEDIUM): Timezone-normalized UTC freshness comparison + atomic receiver address/phone group update.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from logistics_core.channel_reads import Response, NaverReads, Request
from logistics_core.identifiers import WorkKind
from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.close_service import CloseService, ConfirmAttemptResult
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult, InvoiceService
from logistics_core.practical_core.order_store import OrderDocumentStore
from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
from logistics_core.practical_core.sync_service import ChannelSyncService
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
            identity="r3-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


def _make_master() -> _ReadOnlyMasterStub:
    contract = FreightContract(
        contract_id=1,
        carrier_code="HANJIN",
        deduction_mm=100,
        max_size_mm=1700,
        max_weight_g=20000,
        default_band_code="C",
        bands=(("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600)),
    )
    item = ItemPacking(
        item_id=10,
        manufacturer_box_qty=4,
        max_pack_qty=None,
        invoice_name="테스트상품",
        checklist_name="테스트상품",
        specs=(
            PackSpec(4, True, (300, 250, 200), 2000, "테스트상품 4개", "테스트상품 4개", None, None),
            PackSpec(2, True, (250, 200, 150), 1000, "테스트상품 2개", "테스트상품 2개", None, None),
        ),
        freight_rules=(FreightRule(4, "AUTO", None),),
        packing_group_id=None,
        dimensions_mm=(None, None, None),
        weight_g=None,
        category="일반",
        storage_location="A-01",
    )
    return _ReadOnlyMasterStub(
        contract=contract,
        items=(item,),
        code_map={
            "SKU-VALID": CodeLookup(
                code="SKU-VALID",
                status="FOUND",
                sales_product_id=100,
                product_name="테스트상품",
                components=(Component(item_id=10, item_name="테스트상품", quantity=1, base_unit="개", display_order=1),),
            )
        },
    )


class TestPracticalCoreR3Fixes(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = OperationsDB(self.root / "r3_ops.db")
        pass
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.sync = ChannelSyncService(self.db, self.alloc, self.store)
        self.close = CloseService(self.db, self.alloc)
        self.inv = InvoiceService(self.db, self.alloc)
        self.master = _make_master()
        self.alloc.register_channel("CP", "Coupang")
        self.alloc.register_channel("NV", "Naver")
        self.cp01 = self.alloc.register_account("CP", "쿠팡1")
        self.cp02 = self.alloc.register_account("CP", "쿠팡2")
        self.nv01 = self.alloc.register_account("NV", "네이버1")
        self.work_date = date(2026, 12, 16)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _seed_cp_order(self, account_id: int, order_id: str, box_id: str, qty: int, sku: str = "SKU-VALID") -> dict:
        doc = {
            "orderId": order_id,
            "status": "ACCEPT",
            "shipments": [
                {
                    "shipmentBoxId": box_id,
                    "status": "ACCEPT",
                    "orderItems": [{"externalVendorSkuCode": sku, "shippingCount": qty}],
                }
            ],
        }
        self.store.upsert_order(
            account_id, order_id, doc, source_op="seed", source_observed_at_utc="2026-12-16T01:00:00Z"
        )
        return doc

    def test_f01_cross_account_invoice_registration_and_resume_blocked(self) -> None:
        """F01 (HIGH): CP02 MUST NOT register invoices or resume actions on CP01's Run."""
        doc = self._seed_cp_order(self.cp01.account_id, "ORD-F01", "BOX-F01", 4)
        planned = plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": "ORD-F01", "doc": doc}],
            master_repo=self.master,
            contract_id=1,
        )
        close_res = self.close.execute_close(
            self.cp01.account_code,
            self.work_date,
            WorkKind.P,
            planned,
            confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"),
        )
        assert close_res.run is not None
        run_id = close_res.run.run_id

        imp = self.inv.import_hanjin_results(
            run_id,
            [{"run_id": run_id, "revision_no": 1, "delivery_key": "BOX-F01", "box_seq": 1, "tracking_no": "450000001001"}],
        )
        self.assertEqual(imp.status, "IMPORTED")

        external_calls: list[tuple[str, str]] = []

        def _reg(dk: str, rt: str, _p: dict) -> InvoiceRegisterAttemptResult:
            external_calls.append((dk, rt))
            return InvoiceRegisterAttemptResult("REGISTERED")

        with self.assertRaisesRegex(ValueError, "RUN_ACCOUNT_MISMATCH"):
            self.inv.register_invoices_for_run(
                self.cp02.account_code, self.work_date, run_id, register_fn=_reg
            )
        self.assertEqual(external_calls, [], "Cross-account call MUST trigger 0 external writes")

        with self.assertRaisesRegex(ValueError, "RUN_ACCOUNT_MISMATCH"):
            self.inv.resume_invoice_registration(self.cp02.account_code, run_id, register_fn=_reg)

        with self.assertRaisesRegex(ValueError, "RUN_ACCOUNT_MISMATCH"):
            self.close.resume_close_run(
                self.cp02.account_code,
                self.work_date,
                run_id,
                confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"),
            )

        # Owner account CP01 still succeeds cleanly
        ok_res = self.inv.register_invoices_for_run(
            self.cp01.account_code, self.work_date, run_id, register_fn=_reg
        )
        self.assertEqual(ok_res.status, "SUCCESS")
        self.assertEqual(len(external_calls), 1)

    def test_f02_confirm_fn_none_never_records_fake_success(self) -> None:
        """F02 (HIGH): Calling execute_close with confirm_fn=None on non-empty targets MUST raise and create 0 Runs."""
        doc = self._seed_cp_order(self.cp01.account_id, "ORD-F02", "BOX-F02", 4)
        planned = plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": "ORD-F02", "doc": doc}],
            master_repo=self.master,
            contract_id=1,
        )
        with self.assertRaisesRegex(ValueError, "CONFIRM_CALLER_REQUIRED"):
            self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.P, planned)

        with self.db.read_connection() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM close_runs").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM external_actions").fetchone()[0], 0)

    def test_f03_final_close_rejects_empty_list_when_unclosed_delivery_remains_in_db(self) -> None:
        """F03 (HIGH): Empty target list [] MUST NOT close Session while an unresolved order remains in DB."""
        doc_held = self._seed_cp_order(self.cp01.account_id, "ORD-F03", "BOX-F03", 2, sku="SKU-UNREGISTERED")
        planned_held = plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": "ORD-F03", "doc": doc_held}],
            master_repo=self.master,
            contract_id=1,
        )
        # First F close with held candidate -> blocked
        res1 = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.F, planned_held)
        self.assertFalse(res1.session_closed)
        self.assertEqual(res1.session_close_blocked_reason, "HELD_DELIVERIES_REMAIN")

        # Second F close with EMPTY list [] while ORD-F03 is still active in DB -> MUST STILL BE BLOCKED!
        res2 = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.F, [])
        self.assertFalse(res2.session_closed)
        self.assertEqual(res2.session_close_blocked_reason, "UNCLOSED_DB_DELIVERIES_1")

        # Once ORD-F03 is cancelled/excluded in DB, 0-item F closes the Session cleanly
        doc_cancelled = dict(doc_held)
        doc_cancelled["status"] = "CANCELED"
        doc_cancelled["shipments"] = [
            {
                "shipmentBoxId": "BOX-F03",
                "status": "CANCELED",
                "orderItems": [{"externalVendorSkuCode": "SKU-UNREGISTERED", "shippingCount": 2}],
            }
        ]
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-F03",
            doc_cancelled,
            source_op="sync",
            source_observed_at_utc="2026-12-16T02:00:00Z",
        )
        res3 = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.F, [])
        self.assertTrue(res3.session_closed)
        self.assertIsNone(res3.session_close_blocked_reason)

    def test_f04_naver_reads_multi_product_order_under_same_order_id_preserved(self) -> None:
        """F04 (HIGH): Real NaverReads with orderId=123 & productOrderIds 456(qty 2), 789(qty 3) preserves BOTH."""
        payload = {
            "data": [
                {
                    "order": {"orderId": "123", "orderDate": "2026-12-16T09:00:00+09:00"},
                    "productOrder": {
                        "productOrderId": "456",
                        "productOrderStatus": "PAYED",
                        "optionManageCode": "SKU-VALID",
                        "quantity": 2,
                    },
                },
                {
                    "order": {"orderId": "123", "orderDate": "2026-12-16T09:00:00+09:00"},
                    "productOrder": {
                        "productOrderId": "789",
                        "productOrderStatus": "PAYED",
                        "optionManageCode": "SKU-VALID",
                        "quantity": 3,
                    },
                },
            ]
        }

        def _fake_naver_send(req: Request) -> Response:
            return Response(
                status=200,
                body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                received_at=datetime(2026, 12, 16, 1, 0, 0, tzinfo=timezone.utc),
            )

        nv_reads = NaverReads(self.nv01.account_code, _fake_naver_send)
        read_res = nv_reads.details(["456", "789"])

        sync_out = self.sync.day_start(
            self.nv01.account_code,
            self.work_date,
            stream_name="naver_details",
            reader_fn=lambda: read_res,
        )
        self.assertEqual(sync_out.status, "SUCCESS")

        stored = self.store.get_order(self.nv01.account_id, "123")
        assert stored is not None
        pos = stored["doc"].get("productOrders", [])
        self.assertEqual(len(pos), 2, "Both productOrderIds under orderId=123 MUST be preserved")
        by_po = {str(p["productOrderId"]): p for p in pos}
        self.assertEqual(set(by_po.keys()), {"456", "789"})
        self.assertEqual(by_po["456"]["quantity"], 2)
        self.assertEqual(by_po["789"]["quantity"], 3)

        # Packing planner also plans both deliveries independently
        planned = plan_deliveries_for_orders(
            account_code=self.nv01.account_code,
            channel_prefix="NV",
            orders=[{"external_order_id": "123", "doc": stored["doc"]}],
            master_repo=self.master,
            contract_id=1,
        )
        self.assertEqual(len(planned), 2)
        self.assertEqual({p.delivery_key for p in planned}, {"456", "789"})
        self.assertTrue(all(p.status == "PLANNED" for p in planned))

    def test_f05_timezone_normalized_freshness_and_atomic_receiver_address_update(self) -> None:
        """F05 (MEDIUM): Timezone-different ISO timestamps compare in UTC; new address never keeps stale phone."""
        # T_new = 2026-12-16T01:00:00Z (= 10:00 KST)
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-F05",
            {
                "orderId": "ORD-F05",
                "status": "INSTRUCT",
                "receiverName": "김철수",
                "receiverAddress": "서울시 강남구 구주소 1",
                "receiverPhone": "010-1111-1111",
            },
            source_op="sync",
            source_observed_at_utc="2026-12-16T01:00:00Z",
        )

        # T_old = 2026-12-16T08:00:00+09:00 (= 2026-12-15T23:00:00Z, 2 hours OLDER than 01:00Z!)
        # Raw string comparison wrongly saw "08:00" > "01:00"; UTC comparison MUST reject overwrite!
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-F05",
            {
                "orderId": "ORD-F05",
                "status": "ACCEPT",
                "receiverAddress": "오래된 주소",
            },
            source_op="sync_stale_kst",
            source_observed_at_utc="2026-12-16T08:00:00+09:00",
        )
        mid = self.store.get_order(self.cp01.account_id, "ORD-F05")
        assert mid is not None
        self.assertEqual(mid["doc"]["status"], "INSTRUCT")
        self.assertEqual(mid["doc"]["receiverAddress"], "서울시 강남구 구주소 1")
        self.assertEqual(mid["doc"]["receiverPhone"], "010-1111-1111")

        # T_newer = 2026-12-16T11:30:00+09:00 (= 02:30Z, NEWER!) with ONLY a new address (no phone)
        # MUST NOT glue the old phone 010-1111-1111 onto the new address!
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-F05",
            {
                "orderId": "ORD-F05",
                "receiverAddress": "부산시 해운대구 신주소 99",
            },
            source_op="sync_new_addr",
            source_observed_at_utc="2026-12-16T11:30:00+09:00",
        )
        after = self.store.get_order(self.cp01.account_id, "ORD-F05")
        assert after is not None
        self.assertEqual(after["doc"]["receiverAddress"], "부산시 해운대구 신주소 99")
        self.assertNotIn("receiverPhone", after["doc"])
        self.assertNotIn("receiverName", after["doc"])


if __name__ == "__main__":
    unittest.main()
