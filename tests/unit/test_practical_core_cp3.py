"""CP3 Verification Suite: Hanjin Invoice Import, All-Box Matching, Representative Tracking Selection,
Batch Invoice Registration, Partial Failure Resume, GET Reconciliation (Our Batch vs Manual Dispatch),
NONE_TRACKING Protection, and Immutable Shipment History under Post-Dispatch Returns.
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
import tempfile
import unittest

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core.close_service import ConfirmAttemptResult
from logistics_core.practical_core import (
    CloseService,
    IdentifierAllocator,
    InvoiceReconcileOutcome,
    InvoiceRegisterAttemptResult,
    InvoiceService,
    OperationsDB,
    OrderDocumentStore,
    WorkLogger,
    export_hanjin_csv,
    is_delivery_completed_evidence,
    plan_deliveries_for_orders,
    select_representative_tracking_number,
    validate_tracking_number,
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


class TestPracticalCoreCP3(unittest.TestCase):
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
                PackSpec(4, True, (300, 250, 200), 2000, "커피원두 4팩", "커피원두 4팩 완박스", None, None),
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

    def _seed_and_freeze_run(self, orders: list[tuple[str, str, int]]) -> int:
        pairs: list[tuple[str, dict]] = []
        for oid, box_id, qty in orders:
            doc = {
                "orderId": oid,
                "shipmentBoxId": box_id,
                "status": "ACCEPT",
                "receiverName": f"수령인-{oid}",
                "receiverSafeNumber": "0502-1111-2222",
                "receiverPhone": "010-9999-8888",
                "receiverPostCode": "50612",
                "receiverAddress": "경남 양산시 강서동",
                "receiverAddressDetail": "101호",
                "orderItems": [{"externalVendorSkuCode": "SKU-COFFEE", "shippingCount": qty}],
            }
            self.store.upsert_order(
                self.cp01.account_id, oid, doc, source_op="CP_Q", source_observed_at_utc="2026-12-16T01:00:00Z"
            )
            pairs.append((oid, doc))

        planned = plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": oid, "doc": doc} for oid, doc in pairs],
            master_repo=self.master,
            contract_id=1,
        )
        res = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert res.run is not None
        return res.run.run_id

    def test_tracking_validation_representative_selection_and_none_tracking_guard(self) -> None:
        """C12/C15: 10/12 ASCII digits only, max numeric raw string, NONE_TRACKING never completed."""
        self.assertEqual(validate_tracking_number(" 1234567890 "), "1234567890")
        self.assertEqual(validate_tracking_number("450012345678"), "450012345678")
        for bad in ("123456789", "12345678901", "1234567890123", "1234-5678-90", "１２３４５６７８９０", "ABCDEFGHIJ"):
            with self.assertRaises(ValueError):
                validate_tracking_number(bad)

        # Max numeric raw string preserved (including leading zeros if 10-digit vs 12-digit)
        self.assertEqual(
            select_representative_tracking_number(["0000000099", "0000000100", "450000000001"]),
            "450000000001",
        )
        self.assertEqual(
            select_representative_tracking_number(["0000000099", "0000000100"]),
            "0000000100",
        )

        # C15: NONE_TRACKING is NEVER delivery completion evidence
        self.assertFalse(is_delivery_completed_evidence("NONE_TRACKING", "450000000001"))
        self.assertFalse(is_delivery_completed_evidence("DELIVERED", "NONE_TRACKING"))
        self.assertTrue(is_delivery_completed_evidence("DELIVERED", "450000000001"))

    def test_hanjin_import_strict_matching_rejections_and_independent_delivery_progress(self) -> None:
        """C12/C13: wrong run, stale revision, duplicate tracking, incomplete multi-box held while complete proceeds."""
        # ORD-1 (qty 6 -> 2 boxes: 4+2), ORD-2 (qty 4 -> 1 box: 4)
        run_id = self._seed_and_freeze_run([("ORD-1", "BOX-1", 6), ("ORD-2", "BOX-2", 4)])

        # Export Hanjin CSV and build a result CSV in REVERSED order + bad rows to prove row order is never assumed
        export_path = self.tmp_path / "hanjin_export.csv"
        export_hanjin_csv(self.db, run_id, export_path)
        with export_path.open("r", encoding="utf-8-sig", newline="") as f:
            exported = list(csv.DictReader(f))
        self.assertEqual(len(exported), 3)

        # Give BOX-2 (1 box) a valid invoice, give BOX-1 ONLY box_seq=1 (missing box_seq=2!),
        # plus add bad rows: wrong run, stale revision, duplicate tracking, non-ASCII tracking
        result_rows = [
            {**exported[2], "tracking_no": "450000000010"},  # BOX-2 box 1 (valid!)
            {**exported[0], "tracking_no": "450000000020"},  # BOX-1 box 1 (valid, but box 2 missing!)
            {**exported[1], "run_id": str(run_id + 99), "tracking_no": "450000000030"},  # WRONG RUN
            {**exported[1], "revision_no": "99", "tracking_no": "450000000031"},  # STALE REVISION
            {**exported[1], "tracking_no": "450000000010"},  # DUPLICATE TRACKING
            {**exported[1], "tracking_no": "BAD-TRACK"},  # INVALID FORMAT
        ]
        result_csv = self.tmp_path / "hanjin_result.csv"
        with result_csv.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(exported[0].keys()) + ["tracking_no"])
            w.writeheader()
            w.writerows(result_rows)

        imp = self.inv.import_hanjin_results(run_id, result_csv)
        self.assertEqual(imp.status, "PARTIAL")
        self.assertEqual(imp.matched_box_count, 2)
        self.assertEqual(len(imp.rejected_rows), 4)
        self.assertEqual(imp.ready_delivery_keys, ("BOX-2",))
        self.assertEqual(imp.incomplete_delivery_keys, ("BOX-1",))

        # Batch registration proceeds for BOX-2 (complete) while skipping BOX-1 (incomplete)!
        reg_calls: list[tuple[str, str]] = []
        batch1 = self.inv.register_invoices_for_run(
            self.cp01.account_code,
            self.work_date,
            run_id,
            register_fn=lambda dk, rt, _p: (reg_calls.append((dk, rt)) or InvoiceRegisterAttemptResult("REGISTERED")),
        )
        self.assertEqual(batch1.status, "SUCCESS")
        self.assertEqual(batch1.registered_count, 1)
        self.assertEqual(batch1.skipped_incomplete, ("BOX-1",))
        self.assertEqual(reg_calls, [("BOX-2", "450000000010")])

        # Now import the missing box_seq=2 for BOX-1 with a HIGHER tracking number -> representative picks max!
        imp2 = self.inv.import_hanjin_results(
            run_id, [{**exported[1], "tracking_no": "450000000099"}]
        )
        self.assertEqual(imp2.status, "IMPORTED")
        self.assertEqual(imp2.incomplete_delivery_keys, ())

        batch2 = self.inv.register_invoices_for_run(
            self.cp01.account_code,
            self.work_date,
            run_id,
            register_fn=lambda dk, rt, _p: (reg_calls.append((dk, rt)) or InvoiceRegisterAttemptResult("REGISTERED")),
        )
        self.assertEqual(batch2.registered_count, 1)
        self.assertEqual(reg_calls[-1], ("BOX-1", "450000000099"))  # max(450000000020, 450000000099)

        # Verify ALL physical box invoices are preserved internally (3 total)
        with self.db.read_connection() as conn:
            all_box_inv = conn.execute("SELECT tracking_no FROM box_invoices WHERE run_id = ? ORDER BY tracking_no", (run_id,)).fetchall()
        self.assertEqual([r["tracking_no"] for r in all_box_inv], ["450000000010", "450000000020", "450000000099"])

    def test_invoice_partial_failure_resume_get_reconcile_and_immutable_shipment_history(self) -> None:
        """C08/C14/§5: FAILED resume (E02), UNKNOWN GET reconcile (our batch vs manual dispatch), immutable post-dispatch returns."""
        # 3 deliveries: ORD-A (qty 6 -> 2 boxes), ORD-B (qty 4 -> 1 box), ORD-C (qty 4 -> 1 box)
        run_id = self._seed_and_freeze_run([("ORD-A", "BOX-A", 6), ("ORD-B", "BOX-B", 4), ("ORD-C", "BOX-C", 4)])

        imp = self.inv.import_hanjin_results(
            run_id,
            [
                {"run_id": run_id, "revision_no": 1, "delivery_key": "BOX-A", "box_seq": 1, "tracking_no": "450000001001"},
                {"run_id": run_id, "revision_no": 1, "delivery_key": "BOX-A", "box_seq": 2, "tracking_no": "450000001002"},
                {"run_id": run_id, "revision_no": 1, "delivery_key": "BOX-B", "box_seq": 1, "tracking_no": "450000002001"},
                {"run_id": run_id, "revision_no": 1, "delivery_key": "BOX-C", "box_seq": 1, "tracking_no": "450000003001"},
            ],
        )
        self.assertEqual(imp.status, "IMPORTED")

        # 1) Initial batch: BOX-A FAILED, BOX-B UNKNOWN (will be our invoice), BOX-C UNKNOWN (will be external manual dispatch)
        def _reg1(dk: str, _rt: str, _p: dict) -> InvoiceRegisterAttemptResult:
            if dk == "BOX-A":
                return InvoiceRegisterAttemptResult("FAILED", "HTTP_503")
            return InvoiceRegisterAttemptResult("UNKNOWN", "TIMEOUT_AFTER_POST")

        b1 = self.inv.register_invoices_for_run(self.cp01.account_code, self.work_date, run_id, register_fn=_reg1)
        assert b1.work is not None
        self.assertEqual(b1.failed_count, 1)
        self.assertEqual(b1.unknown_count, 2)
        self.assertEqual(b1.work.execution_code, f"{b1.work.work_code}-E01")

        # 2) Resume BEFORE reconcile -> retries ONLY BOX-A under same work_code (E02), NEVER BOX-B or BOX-C!
        retried: list[tuple[str, str]] = []
        b2 = self.inv.resume_invoice_registration(
            self.cp01.account_code,
            run_id,
            register_fn=lambda dk, rt, _p: (retried.append((dk, rt)) or InvoiceRegisterAttemptResult("REGISTERED", "OK")),
        )
        assert b2.work is not None
        self.assertEqual(b2.work.work_code, b1.work.work_code)
        self.assertEqual(b2.work.execution_code, f"{b1.work.work_code}-E02")
        self.assertEqual(retried, [("BOX-A", "450000001002")])  # max of 1001 & 1002

        # 3) Reconcile UNKNOWN via GET: BOX-B confirmed our invoice, BOX-C was manually dispatched with another tracking no!
        def _reconcile(dk: str, expected_track: str) -> InvoiceReconcileOutcome:
            if dk == "BOX-B":
                return InvoiceReconcileOutcome("CONFIRMED_OUR_INVOICE", remote_tracking_no=expected_track)
            return InvoiceReconcileOutcome(
                "EXTERNAL_MANUAL_DISPATCH",
                remote_tracking_no="999988887777",
                actual_handover_at_utc="2026-12-16T05:00:00Z",
            )

        rec = self.inv.reconcile_unknown_invoices(run_id, _reconcile)
        self.assertEqual(rec, {"confirmed_our_invoice": 1, "external_manual_dispatch": 1, "not_registered": 0, "unverifiable": 0})

        # Verify actual_handover_at_utc is NULL for BOX-A/BOX-B (not fabricated from observed_at!) and set for BOX-C
        with self.db.read_connection() as conn:
            sh_rows = {
                str(r["delivery_key"]): dict(r)
                for r in conn.execute("SELECT * FROM shipment_history WHERE run_id = ?", (run_id,)).fetchall()
            }
        self.assertEqual(sh_rows["BOX-A"]["dispatch_source"], "BATCH_REGISTERED")
        self.assertIsNone(sh_rows["BOX-A"]["actual_handover_at_utc"])
        self.assertEqual(sh_rows["BOX-C"]["dispatch_source"], "EXTERNAL_MANUAL")
        self.assertEqual(sh_rows["BOX-C"]["representative_tracking_no"], "999988887777")
        self.assertEqual(sh_rows["BOX-C"]["actual_handover_at_utc"], "2026-12-16T05:00:00Z")

        # 4) Carrier handover check: NONE_TRACKING returns False; DELIVERED returns True
        self.assertFalse(self.inv.record_carrier_handover(run_id, "BOX-A", carrier_status="NONE_TRACKING"))
        self.assertTrue(
            self.inv.record_carrier_handover(
                run_id, "BOX-A", carrier_status="DELIVERED", actual_handover_at_utc="2026-12-16T06:00:00Z"
            )
        )

        # 5) C08: Post-dispatch return observed on BOX-A -> NEVER deletes/deducts past shipped qty (6+4+4 = 14 packs, 4 boxes)
        before_sum = self.inv.get_shipment_summary(self.cp01.account_code, run_id=run_id)
        self.assertEqual(before_sum.delivery_count, 3)
        self.assertEqual(before_sum.total_box_count, 4)
        self.assertEqual(before_sum.item_quantities, {10: 14})
        self.assertEqual(before_sum.post_dispatch_event_count, 0)

        self.inv.record_post_dispatch_event(
            self.cp01.account_code,
            "BOX-A",
            event_type="RETURN_COMPLETED",
            detail={"returnReason": "단순변심", "qty": 6},
            observed_at_utc="2026-12-17T02:00:00Z",
        )
        after_sum = self.inv.get_shipment_summary(self.cp01.account_code, run_id=run_id)
        self.assertEqual(after_sum.delivery_count, 3)
        self.assertEqual(after_sum.total_box_count, 4)
        self.assertEqual(after_sum.item_quantities, {10: 14})  # immutable!
        self.assertEqual(after_sum.post_dispatch_event_count, 1)


if __name__ == "__main__":
    unittest.main()
