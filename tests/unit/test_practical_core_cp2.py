"""CP2 Verification Suite: Common P/F Close, Target Freeze, Confirmation Intent/Resume/GET Reconcile,
Pre-Dispatch Cancellation Revision, Hanjin Safe-Number Export & Atomic Publish, and F Session Close.
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
import tempfile
import unittest

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core import (
    CloseService,
    ConfirmAttemptResult,
    HANJIN_COLUMNS,
    IdentifierAllocator,
    OperationsDB,
    OrderDocumentStore,
    WorkLogger,
    export_hanjin_csv,
    plan_deliveries_for_orders,
    select_hanjin_phone,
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


class TestPracticalCoreCP2(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.db = OperationsDB(self.tmp_path / "LogisticsOperations.db")
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.logger = WorkLogger()
        self.close = CloseService(self.db, self.alloc, self.logger)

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

    def _seed_order(
        self,
        order_id: str,
        box_id: str,
        qty: int,
        sku: str = "SKU-COFFEE",
        *,
        safe_number: str | None = "0502-1234-5678",
        phone: str = "010-9999-8888",
        receiver_name: str = "홍길동",
    ) -> dict:
        doc = {
            "orderId": order_id,
            "shipmentBoxId": box_id,
            "status": "ACCEPT",
            "receiverName": receiver_name,
            "receiverSafeNumber": safe_number,
            "receiverPhone": phone,
            "receiverPostCode": "50612",
            "receiverAddress": "경남 양산시 강서동",
            "receiverAddressDetail": "101호",
            "orderItems": [{"externalVendorSkuCode": sku, "shippingCount": qty}],
        }
        self.store.upsert_order(
            self.cp01.account_id,
            order_id,
            doc,
            source_op="CP_Q",
            source_observed_at_utc="2026-12-16T01:00:00Z",
        )
        return doc

    def _plan(self, pairs: list[tuple[str, dict]]):
        return plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": oid, "doc": doc} for oid, doc in pairs],
            master_repo=self.master,
            contract_id=1,
        )

    def test_zero_item_close_creates_no_run_and_f_closes_only_when_eligible(self) -> None:
        """S08: 0-item P/F creates 0 Runs & 0 external writes; F closes session only when eligible."""
        called: list[str] = []

        def _confirm(dk: str, _payload: dict) -> ConfirmAttemptResult:
            called.append(dk)
            return ConfirmAttemptResult("CONFIRMED")

        # 0-item P close
        res_p = self.close.execute_close(
            self.cp01.account_code, self.work_date, WorkKind.P, [], confirm_fn=_confirm
        )
        self.assertIsNone(res_p.run)
        self.assertEqual(res_p.status, "SUCCESS")
        self.assertEqual(res_p.frozen_count, 0)
        self.assertFalse(res_p.session_closed)
        self.assertEqual(called, [])

        # 0-item F close with HELD candidate -> session must remain OPEN
        doc_held = self._seed_order("ORD-HELD", "BOX-HELD", 2, sku="SKU-UNKNOWN")
        planned_held = self._plan([("ORD-HELD", doc_held)])
        res_f_blocked = self.close.execute_close(
            self.cp01.account_code, self.work_date, WorkKind.F, planned_held, confirm_fn=_confirm
        )
        self.assertIsNone(res_f_blocked.run)
        self.assertFalse(res_f_blocked.session_closed)
        self.assertEqual(res_f_blocked.session_close_blocked_reason, "HELD_DELIVERIES_REMAIN")

        # F03: While ORD-HELD is still active in DB, empty list [] MUST NOT close session
        res_f_still_blocked = self.close.execute_close(
            self.cp01.account_code, self.work_date, WorkKind.F, [], confirm_fn=_confirm
        )
        self.assertFalse(res_f_still_blocked.session_closed)
        self.assertEqual(res_f_still_blocked.session_close_blocked_reason, "UNCLOSED_DB_DELIVERIES_1")

        # Once ORD-HELD is cancelled in DB, 0-item F close closes session cleanly
        doc_cancelled = dict(doc_held)
        doc_cancelled["status"] = "CANCELED"
        doc_cancelled["shipments"] = [
            {
                "shipmentBoxId": "BOX-HELD",
                "status": "CANCELED",
                "orderItems": [{"externalVendorSkuCode": "SKU-UNKNOWN", "shippingCount": 2}],
            }
        ]
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-HELD",
            doc_cancelled,
            source_op="seed_cancel",
            source_observed_at_utc="2026-12-16T02:00:00Z",
        )
        res_f_ok = self.close.execute_close(
            self.cp01.account_code, self.work_date, WorkKind.F, [], confirm_fn=_confirm
        )
        self.assertIsNone(res_f_ok.run)
        self.assertTrue(res_f_ok.session_closed)
        with self.db.read_connection() as conn:
            run_cnt = conn.execute("SELECT COUNT(*) FROM close_runs").fetchone()[0]
            sess_st = conn.execute(
                "SELECT status FROM sessions WHERE session_id = ?", (res_f_ok.session.session_id,)
            ).fetchone()["status"]
        self.assertEqual(run_cnt, 0)
        self.assertEqual(sess_st, "CLOSED")

    def test_p_close_freezes_keeps_session_open_and_blocks_double_freeze(self) -> None:
        """S03/S06: P freezes deliveries & boxes, keeps Session OPEN, and prevents double-freezing."""
        doc1 = self._seed_order("ORD-1", "BOX-1", 6)  # 4+2 = 2 boxes
        doc2 = self._seed_order("ORD-2", "BOX-2", 4)  # 4 = 1 box
        planned = self._plan([("ORD-1", doc1), ("ORD-2", doc2)])

        confirmed_keys: list[str] = []
        res_p1 = self.close.execute_close(
            self.cp01.account_code,
            self.work_date,
            WorkKind.P,
            planned,
            confirm_fn=lambda dk, _p: (confirmed_keys.append(dk) or ConfirmAttemptResult("CONFIRMED")),
        )
        self.assertIsNotNone(res_p1.run)
        assert res_p1.run is not None
        self.assertEqual(res_p1.run.run_no, 1)
        self.assertEqual(res_p1.run.status, "COMPLETED")
        self.assertEqual(res_p1.frozen_count, 2)
        self.assertEqual(res_p1.confirmed_count, 2)
        self.assertFalse(res_p1.session_closed)
        self.assertEqual(confirmed_keys, ["BOX-1", "BOX-2"])

        # Re-running P with the same planned deliveries must skip both and create no new Run
        res_p2 = self.close.execute_close(
            self.cp01.account_code,
            self.work_date,
            WorkKind.P,
            planned,
            confirm_fn=lambda dk, _p: (confirmed_keys.append(dk) or ConfirmAttemptResult("CONFIRMED")),
        )
        self.assertIsNone(res_p2.run)
        self.assertEqual(res_p2.skipped_already_frozen, ("BOX-1", "BOX-2"))
        self.assertEqual(confirmed_keys, ["BOX-1", "BOX-2"])

        with self.db.read_connection() as conn:
            box_cnt = conn.execute("SELECT COUNT(*) FROM frozen_boxes WHERE run_id = ?", (res_p1.run.run_id,)).fetchone()[0]
            sess_st = conn.execute("SELECT status FROM sessions WHERE session_id = ?", (res_p1.session.session_id,)).fetchone()["status"]
        self.assertEqual(box_cnt, 3)  # 2 boxes for ORD-1 + 1 box for ORD-2
        self.assertEqual(sess_st, "OPEN")

    def test_partial_failure_unknown_reconcile_and_same_work_code_resume(self) -> None:
        """C14/S09: CONFIRMED + FAILED + UNKNOWN -> GET reconcile -> E02 resume retries ONLY FAILED."""
        d1 = self._seed_order("ORD-10", "BOX-10", 4)
        d2 = self._seed_order("ORD-20", "BOX-20", 4)
        d3 = self._seed_order("ORD-30", "BOX-30", 4)
        planned = self._plan([("ORD-10", d1), ("ORD-20", d2), ("ORD-30", d3)])

        sent_calls: list[str] = []

        def _first_confirm(dk: str, _p: dict) -> ConfirmAttemptResult:
            sent_calls.append(dk)
            if dk == "BOX-10":
                return ConfirmAttemptResult("CONFIRMED", "HTTP 200")
            if dk == "BOX-20":
                return ConfirmAttemptResult("FAILED", "HTTP 500")
            return ConfirmAttemptResult("UNKNOWN", "TIMEOUT_AFTER_SEND")

        res_f = self.close.execute_close(
            self.cp01.account_code, self.work_date, WorkKind.F, planned, confirm_fn=_first_confirm
        )
        self.assertIsNotNone(res_f.run)
        assert res_f.run is not None
        self.assertEqual(res_f.status, "PARTIAL")
        self.assertEqual(res_f.run.status, "HOLD")
        self.assertEqual(res_f.confirmed_count, 1)
        self.assertEqual(res_f.failed_confirm_count, 1)
        self.assertEqual(res_f.unknown_confirm_count, 1)
        self.assertFalse(res_f.session_closed)
        self.assertEqual(res_f.work.execution_code, f"{res_f.work.work_code}-E01")

        # 1) Resume BEFORE reconciling UNKNOWN -> retries ONLY BOX-20 (FAILED), NEVER BOX-10 or BOX-30 (UNKNOWN)!
        resume_calls: list[str] = []
        res_e02 = self.close.resume_close_run(
            self.cp01.account_code,
            self.work_date,
            res_f.run.run_id,
            confirm_fn=lambda dk, _p: (resume_calls.append(dk) or ConfirmAttemptResult("CONFIRMED", "RETRY_OK")),
        )
        self.assertEqual(resume_calls, ["BOX-20"])
        self.assertEqual(res_e02.work.work_code, res_f.work.work_code)
        self.assertEqual(res_e02.work.execution_code, f"{res_f.work.work_code}-E02")
        # BOX-30 is still UNKNOWN -> Run must remain HOLD and session still OPEN!
        assert res_e02.run is not None
        self.assertEqual(res_e02.run.status, "HOLD")
        self.assertFalse(res_e02.session_closed)

        # 2) Reconcile UNKNOWN via GET (no resend!) -> BOX-30 confirmed on remote -> Run becomes COMPLETED
        get_checked: list[str] = []
        resolved = self.close.reconcile_unknown_confirmations(
            res_f.run.run_id,
            reconcile_fn=lambda dk: (get_checked.append(dk) or True),
        )
        self.assertEqual(get_checked, ["BOX-30"])
        self.assertEqual(resolved, 1)

        with self.db.read_connection() as conn:
            run_st = conn.execute("SELECT status FROM close_runs WHERE run_id = ?", (res_f.run.run_id,)).fetchone()["status"]
        self.assertEqual(run_st, "COMPLETED")

        # 3) Follow-up F close with 0 new items now closes the Session!
        res_f2 = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.F, [])
        self.assertTrue(res_f2.session_closed)

    def test_pre_dispatch_cancellation_revision_and_hanjin_export_safe_number_and_atomic_publish(self) -> None:
        """C05/C11/§5: cancellation revises same Run, preserves original record, safe-number priority, atomic publish."""
        d1 = self._seed_order(
            "ORD-100", "BOX-100", 6, safe_number="0502-7777-8888", phone="010-1111-2222", receiver_name="김안심"
        )
        d2 = self._seed_order(
            "ORD-200", "BOX-200", 4, safe_number="", phone="010-3333-4444", receiver_name="이일반"
        )
        planned = self._plan([("ORD-100", d1), ("ORD-200", d2)])
        self.assertEqual(select_hanjin_phone(d1), "0502-7777-8888")
        self.assertEqual(select_hanjin_phone(d2), "010-3333-4444")

        res_p = self.close.execute_close(self.cp01.account_code, self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert res_p.run is not None
        run_id = res_p.run.run_id

        # 1) Atomic failure test: injected error leaves NO target file and NO .tmp file, records FAILED
        fail_csv = self.tmp_path / "exports" / "hanjin_fail.csv"
        fail_res = export_hanjin_csv(
            self.db,
            run_id,
            fail_csv,
            inject_write_error=lambda: (_ for _ in ()).throw(OSError("DISK_FULL_SIMULATED")),
        )
        self.assertEqual(fail_res.status, "FAILED")
        self.assertFalse(fail_csv.exists())
        self.assertFalse(fail_csv.with_name(fail_csv.name + ".tmp").exists())

        # 2) Normal Hanjin CSV export (3 active boxes: 2 for BOX-100 + 1 for BOX-200)
        ok_csv = self.tmp_path / "exports" / "hanjin_rev1.csv"
        ok_res = export_hanjin_csv(self.db, run_id, ok_csv)
        self.assertEqual(ok_res.status, "PUBLISHED")
        self.assertEqual(ok_res.revision_no, 1)
        self.assertEqual(ok_res.row_count, 3)
        self.assertTrue(ok_csv.exists())

        with ok_csv.open("r", encoding="utf-8-sig", newline="") as f:
            reader = list(csv.DictReader(f))
        self.assertEqual(tuple(reader[0].keys()), HANJIN_COLUMNS)
        self.assertEqual(len(reader), 3)
        self.assertEqual(reader[0]["receiver_tel"], "0502-7777-8888")
        self.assertEqual(reader[2]["receiver_tel"], "010-3333-4444")

        # 3) Pre-dispatch cancellation of BOX-100 -> same Run revised (rev 2), original_status preserved, excluded from export
        new_rev = self.close.revise_run_for_cancellation(run_id, "BOX-100")
        self.assertEqual(new_rev, 2)

        with self.db.read_connection() as conn:
            rd_row = conn.execute(
                "SELECT original_status, current_status, revision_no FROM run_deliveries WHERE run_id = ? AND delivery_key = ?",
                (run_id, "BOX-100"),
            ).fetchone()
            inactive_cnt = conn.execute(
                "SELECT COUNT(*) FROM frozen_boxes fb JOIN run_deliveries rd ON fb.run_delivery_id = rd.run_delivery_id WHERE rd.delivery_key = ? AND fb.is_active = 0",
                ("BOX-100",),
            ).fetchone()[0]
        self.assertEqual(rd_row["original_status"], "FROZEN")
        self.assertEqual(rd_row["current_status"], "REVISED_CANCELLED")
        self.assertEqual(rd_row["revision_no"], 2)
        self.assertEqual(inactive_cnt, 2)

        rev2_csv = self.tmp_path / "exports" / "hanjin_rev2.csv"
        rev2_res = export_hanjin_csv(self.db, run_id, rev2_csv)
        self.assertEqual(rev2_res.status, "PUBLISHED")
        self.assertEqual(rev2_res.revision_no, 2)
        self.assertEqual(rev2_res.row_count, 1)
        with rev2_csv.open("r", encoding="utf-8-sig", newline="") as f:
            rev2_rows = list(csv.DictReader(f))
        self.assertEqual([r["delivery_key"] for r in rev2_rows], ["BOX-200"])
        self.assertEqual(rev2_rows[0]["revision_no"], "2")


if __name__ == "__main__":
    unittest.main()
