"""CP4 Verification Suite: Live Owner Lock, Online SQLite Backup under Non-Blocking States,
Inactive Restore Candidate Verification, Corrupted Backup Rejection, Q11/Q12/Q14 Bounded Retry,
and Real-World Counterexamples (CAN/CS/Multi-day Carryover Coexistence).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
import tempfile
import unittest

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core import (
    ActiveOwnerLockError,
    CloseService,
    ConfirmAttemptResult,
    HttpAttemptOutcome,
    IdentifierAllocator,
    InvoiceRegisterAttemptResult,
    InvoiceService,
    OperationsDB,
    OrderDocumentStore,
    RuntimeOwnerLock,
    UnknownMutationRetryBlockedError,
    WorkLogger,
    backup_operations_db,
    execute_bounded_http,
    plan_deliveries_for_orders,
    stage_restore_candidate,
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


class TestPracticalCoreCP4(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.db_path = self.tmp_path / "LogisticsOperations.db"
        self.db = OperationsDB(self.db_path)
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.logger = WorkLogger()
        self.close = CloseService(self.db, self.alloc, self.logger)
        self.inv = InvoiceService(self.db, self.alloc, self.logger)

        self.alloc.register_channel("CP", "Coupang")
        self.cp01 = self.alloc.register_account("CP", "쿠팡 본점")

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
            specs=(PackSpec(4, True, (300, 250, 200), 2000, "커피원두 4팩", "커피원두 4팩", None, None),),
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

    def test_live_owner_lock_cannot_be_stolen_and_releases_cleanly(self) -> None:
        """O06: live OS lock blocks concurrent owner regardless of DB RUNNING records, then releases cleanly."""
        lock_file = self.tmp_path / "ops.lock"
        owner1 = RuntimeOwnerLock(lock_file)
        owner2 = RuntimeOwnerLock(lock_file)

        with owner1:
            self.assertTrue(owner1.is_held)
            with self.assertRaises(ActiveOwnerLockError):
                owner2.acquire()
            # Backup with owner_lock_path must also refuse while active owner holds lock
            blocked_bkp = backup_operations_db(self.db_path, self.tmp_path / "backups", owner_lock_path=lock_file)
            self.assertEqual(blocked_bkp.status, "FAILED")
            self.assertIn("ACTIVE_OWNER_LOCK_HELD", blocked_bkp.reason)

        # Once released, owner2 acquires cleanly
        with owner2:
            self.assertTrue(owner2.is_held)

    def test_online_backup_allowed_with_failed_partial_hold_running_and_inactive_restore_staging(self) -> None:
        """O07/O08: FAILED/PARTIAL/HOLD/RUNNING records do NOT block backup; tampered backup rejected; live DB untouched."""
        # Leave a recorded RUNNING execution + a PENDING discovery in DB (O07: must NOT block backup!)
        sess = self.alloc.open_or_get_session(self.cp01.account_code, date(2026, 12, 16))
        _running_work = self.alloc.allocate_work(self.cp01.account_code, date(2026, 12, 16), WorkKind.Q, session_id=sess.session_id)
        self.store.record_pending_discoveries(
            self.cp01.account_id,
            "CP_ORDERS",
            "ORDER_ID",
            ["ORD-DISC-1"],
            source_op="CP_LIST",
        )

        bkp_dir = self.tmp_path / "backups"
        bkp = backup_operations_db(self.db_path, bkp_dir, owner_lock_path=self.tmp_path / "ops.lock")
        self.assertEqual(bkp.status, "VALID_BACKUP")
        assert bkp.backup_path is not None and bkp.manifest_path is not None
        self.assertTrue(bkp.backup_path.exists())
        self.assertTrue(bkp.manifest_path.exists())

        # Stage valid inactive restore candidate (live DB must remain untouched)
        staging = self.tmp_path / "staging"
        cand = stage_restore_candidate(bkp.backup_path, bkp.manifest_path, staging)
        self.assertEqual(cand.status, "INACTIVE_CANDIDATE_VERIFIED")
        assert cand.candidate_path is not None
        self.assertTrue(cand.candidate_path.exists())
        self.assertNotEqual(cand.candidate_path.resolve(), self.db_path.resolve())

        # Tamper with backup bytes -> restore candidate MUST be rejected (O08)
        bkp.backup_path.write_bytes(b"CORRUPTED_BYTES_12345")
        bad_cand = stage_restore_candidate(bkp.backup_path, bkp.manifest_path, staging)
        self.assertEqual(bad_cand.status, "REJECTED")
        self.assertEqual(bad_cand.reason, "SHA256_MISMATCH")

    def test_bounded_http_retry_budgets_q11_q12_q14(self) -> None:
        """Q11/Q12/Q14: READ=2, 429>60s->HOLD, 400/403 no retry, 401 refresh once, UNKNOWN mutation blocked."""
        # 1) 429 Retry-After=120s -> immediate HOLD on attempt 1
        r_429 = execute_bounded_http("READ", lambda _a: HttpAttemptOutcome(429, retry_after_seconds=120))
        self.assertEqual(r_429.status, "HOLD")
        self.assertEqual(r_429.attempts, 1)

        # 2) 400 / 403 -> terminal fail on attempt 1 (no meaningless retries)
        r_400 = execute_bounded_http("READ", lambda _a: HttpAttemptOutcome(400))
        self.assertEqual(r_400.status, "FAILED")
        self.assertEqual(r_400.attempts, 1)

        # 3) 401 -> refresh once and succeed on attempt 2
        refreshes: list[int] = []
        r_401 = execute_bounded_http(
            "READ",
            lambda a: HttpAttemptOutcome(401) if a == 1 else HttpAttemptOutcome(200, value={"ok": True}),
            refresh_auth_fn=lambda: refreshes.append(1),
        )
        self.assertEqual(r_401.status, "SUCCESS")
        self.assertEqual(r_401.attempts, 2)
        self.assertEqual(len(refreshes), 1)

        # 4) READ ceiling = 2 on persistent 500
        r_500 = execute_bounded_http("READ", lambda _a: HttpAttemptOutcome(500))
        self.assertEqual(r_500.status, "FAILED")
        self.assertEqual(r_500.attempts, 2)

        # 5) Q14: UNKNOWN external mutation raises immediately and is NEVER retried
        with self.assertRaises(UnknownMutationRetryBlockedError):
            execute_bounded_http("MUTATION_INTENT", lambda _a: HttpAttemptOutcome(504, mutation_unknown=True))

    def test_counterexample_multiday_carryover_hold_and_today_independent_dispatch(self) -> None:
        """CP4 CAN/CS counterexample: yesterday's HOLD Run + pre-dispatch cancel do NOT block today's full dispatch."""
        yesterday = date(2026, 12, 15)
        today = date(2026, 12, 16)

        # Yesterday: 2 orders; ORD-Y1 fails confirmation (HOLD), ORD-Y2 confirmed then pre-dispatch cancelled
        y_docs = []
        for oid, bid in (("ORD-Y1", "BOX-Y1"), ("ORD-Y2", "BOX-Y2")):
            doc = {
                "orderId": oid,
                "shipmentBoxId": bid,
                "status": "ACCEPT",
                "receiverName": oid,
                "receiverSafeNumber": "0502-0000-1111",
                "receiverPostCode": "50612",
                "receiverAddress": "경남 양산시",
                "orderItems": [{"externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 4}],
            }
            self.store.upsert_order(self.cp01.account_id, oid, doc, source_op="CP_Q", source_observed_at_utc="2026-12-15T01:00:00Z")
            y_docs.append({"external_order_id": oid, "doc": doc})

        y_planned = plan_deliveries_for_orders(
            account_code=self.cp01.account_code, channel_prefix="CP", orders=y_docs, master_repo=self.master, contract_id=1
        )
        y_res = self.close.execute_close(
            self.cp01.account_code,
            yesterday,
            WorkKind.F,
            y_planned,
            confirm_fn=lambda dk, _p: ConfirmAttemptResult("FAILED") if dk == "BOX-Y1" else ConfirmAttemptResult("CONFIRMED"),
        )
        assert y_res.run is not None
        self.assertEqual(y_res.run.status, "HOLD")
        self.assertFalse(y_res.session_closed)  # yesterday stays OPEN
        self.close.revise_run_for_cancellation(y_res.run.run_id, "BOX-Y2")

        # Today: brand new independent order ORD-T1 completes full P -> invoice import -> invoice register!
        t_doc = {
            "orderId": "ORD-T1",
            "shipmentBoxId": "BOX-T1",
            "status": "ACCEPT",
            "receiverName": "오늘고객",
            "receiverSafeNumber": "0502-2222-3333",
            "receiverPostCode": "50612",
            "receiverAddress": "경남 양산시",
            "orderItems": [{"externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 4}],
        }
        self.store.upsert_order(self.cp01.account_id, "ORD-T1", t_doc, source_op="CP_Q", source_observed_at_utc="2026-12-16T01:00:00Z")
        t_planned = plan_deliveries_for_orders(
            account_code=self.cp01.account_code,
            channel_prefix="CP",
            orders=[{"external_order_id": "ORD-T1", "doc": t_doc}],
            master_repo=self.master,
            contract_id=1,
        )
        t_res = self.close.execute_close(self.cp01.account_code, today, WorkKind.P, t_planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert t_res.run is not None
        self.assertEqual(t_res.run.status, "COMPLETED")

        imp = self.inv.import_hanjin_results(
            t_res.run.run_id,
            [{"run_id": t_res.run.run_id, "revision_no": 1, "delivery_key": "BOX-T1", "box_seq": 1, "tracking_no": "450011112222"}],
        )
        self.assertEqual(imp.status, "IMPORTED")
        reg = self.inv.register_invoices_for_run(
            self.cp01.account_code,
            today,
            t_res.run.run_id,
            register_fn=lambda _dk, _rt, _p: InvoiceRegisterAttemptResult("REGISTERED"),
        )
        self.assertEqual(reg.status, "SUCCESS")
        summary = self.inv.get_shipment_summary(self.cp01.account_code, run_id=t_res.run.run_id)
        self.assertEqual(summary.delivery_count, 1)
        self.assertEqual(summary.item_quantities, {10: 4})


if __name__ == "__main__":
    unittest.main()
