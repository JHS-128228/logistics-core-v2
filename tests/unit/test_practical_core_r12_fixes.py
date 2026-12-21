"""Regression tests for R12 Independent Audit Findings (R12-F01~F03, M03 exact code match, keep_open sync)
and Checklist Algorithm Overhaul (Multi-Channel/Account Unification, 4 Modes, Pure DB-Backed Q-Round Delta,
Reprint/Restart/View-Order/Scope Stability, Frozen Run Snapshot Reprint, Failed/Unqueried Warnings, Status Allowlist).
"""
from __future__ import annotations

from datetime import date, datetime
import sqlite3
import json
import tempfile
import unittest
from pathlib import Path

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    KST,
    CoupangChannelAdapter,
    CoupangCredentials,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpResponse,
)
from logistics_core.practical_core.close_service import ConfirmAttemptResult
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.master_db import LegacyProductsDbRepo
from logistics_core.practical_core.order_store import OrderDocumentStore
from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger


def _create_legacy_products_db(path: Path, rows: list[tuple]) -> Path:
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            item_code TEXT NOT NULL,
            item_name TEXT NOT NULL,
            item_alias TEXT,
            category TEXT,
            manufacturer TEXT,
            shipping_type TEXT,
            full_box_packs INTEGER,
            product_packs INTEGER,
            sheets_per_pack INTEGER,
            is_active INTEGER NOT NULL DEFAULT 1,
            note TEXT,
            packing_group TEXT
        )
        """
    )
    conn.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()
    return path


class TestPracticalCoreR12Fixes(unittest.TestCase):
    def test_r12_f01_inactive_product_is_held_never_planned(self) -> None:
        """R12-F01 (HIGH / M07): Active product -> PLANNED; inactive product (is_active=0) -> HELD."""
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [
                    (1, "ACT-1", "활성 상품", "활성약칭", "생활", "M1", "C", 10, 2, 100, 1, None, "G1"),
                    (2, "OLD-1", "비활성 상품", "비활성약칭", "생활", "M1", "C", 10, 2, 100, 0, None, "G1"),
                ],
            )
            repo = LegacyProductsDbRepo(pdb)
            orders = [
                {
                    "external_order_id": "ORD-ACT",
                    "doc": {
                        "orderId": "ORD-ACT",
                        "shipmentBoxId": "SB-ACT",
                        "status": "ACCEPT",
                        "receiver": {"name": "김활성", "safeNumber": "0502-1111-1111", "postCode": "50612", "addr1": "경남 양산시"},
                        "orderItems": [{"externalVendorSkuCode": "ACT-1", "shippingCount": 1}],
                    },
                },
                {
                    "external_order_id": "ORD-OLD",
                    "doc": {
                        "orderId": "ORD-OLD",
                        "shipmentBoxId": "SB-OLD",
                        "status": "ACCEPT",
                        "receiver": {"name": "김비활", "safeNumber": "0502-2222-2222", "postCode": "50612", "addr1": "경남 양산시"},
                        "orderItems": [{"externalVendorSkuCode": "OLD-1", "shippingCount": 1}],
                    },
                },
            ]
            planned = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=orders,
                master_repo=repo,
                contract_id=1,
            )
            by_oid = {d.external_order_id: d for d in planned}
            self.assertEqual(by_oid["ORD-ACT"].status, "PLANNED")
            self.assertEqual(by_oid["ORD-OLD"].status, "HELD")
            self.assertIn("INACTIVE", by_oid["ORD-OLD"].hold_reason or "")

    def test_m03_legacy_products_db_exact_raw_sku_match_no_strip(self) -> None:
        """M03 (HIGH): DB item_code ' SKU ' MUST NOT match incoming 'SKU' (no strip normalization)."""
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [
                    (1, " SKU ", "공백포함상품", "공백상품", "생활", "M1", "C", 2, 1, 100, 1, None, None),
                ],
            )
            repo = LegacyProductsDbRepo(pdb)
            orders = [
                {
                    "external_order_id": "ORD-MISMATCH",
                    "doc": {
                        "orderId": "ORD-MISMATCH",
                        "shipmentBoxId": "SB-MIS",
                        "status": "ACCEPT",
                        "orderItems": [{"externalVendorSkuCode": "SKU", "shippingCount": 1}],
                    },
                },
                {
                    "external_order_id": "ORD-EXACT",
                    "doc": {
                        "orderId": "ORD-EXACT",
                        "shipmentBoxId": "SB-EX",
                        "status": "ACCEPT",
                        "orderItems": [{"externalVendorSkuCode": " SKU ", "shippingCount": 1}],
                    },
                },
            ]
            planned = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=orders,
                master_repo=repo,
                contract_id=1,
            )
            by_oid = {d.external_order_id: d for d in planned}
            self.assertEqual(by_oid["ORD-MISMATCH"].status, "HELD")
            self.assertEqual(by_oid["ORD-MISMATCH"].hold_reason, "NOT_FOUND")
            self.assertEqual(by_oid["ORD-EXACT"].status, "PLANNED")

    def test_r12_f02_no_fabricated_specs_m11_all_quantity_and_hanjin_1700_contract(self) -> None:
        """R12-F02 (HIGH / M11): Unregistered full_box_packs & specs packs 3-pack product into 1 box (not 3), preserving Hanjin 1700mm/100mm contract."""
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [
                    (1, "UNREG-3P", "미등록규격 3팩", "미등록3P", "생활", "M1", "C", None, 3, 100, 1, None, None),
                ],
            )
            repo = LegacyProductsDbRepo(pdb)
            snap = repo.read_codes(("UNREG-3P",), contract_id=1)

            c = snap.packing.contract
            self.assertEqual(c.max_size_mm, 1700)
            self.assertEqual(c.deduction_mm, 100)
            self.assertEqual(c.default_band_code, "C")
            self.assertEqual(c.bands, (("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600)))

            item = snap.packing.items[0]
            self.assertEqual(item.specs, ())
            self.assertEqual(item.dimensions_mm, (None, None, None))
            self.assertIsNone(item.weight_g)
            self.assertIsNone(item.manufacturer_box_qty)
            self.assertIsNone(item.max_pack_qty)

            orders = [
                {
                    "external_order_id": "ORD-3P",
                    "doc": {
                        "orderId": "ORD-3P",
                        "shipmentBoxId": "SB-3P",
                        "status": "ACCEPT",
                        "receiver": {"name": "박규격", "safeNumber": "0502-3333-3333", "postCode": "50612", "addr1": "경남 양산시"},
                        "orderItems": [{"externalVendorSkuCode": "UNREG-3P", "shippingCount": 1}],
                    },
                }
            ]
            planned = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=orders,
                master_repo=repo,
                contract_id=1,
            )
            self.assertEqual(len(planned), 1)
            d = planned[0]
            self.assertEqual(d.status, "PLANNED")
            self.assertIsNotNone(d.plan)
            assert d.plan is not None
            self.assertEqual(d.plan.box_count, 1)
            self.assertEqual(len(d.plan.runs), 1)
            self.assertEqual(d.plan.runs[0].pack_qty, 3)
            self.assertEqual(d.plan.runs[0].count, 1)
            self.assertEqual(d.plan.runs[0].freight.band_code, "C")

    def test_r12_f03_per_stream_trustworthy_recovery_and_10day_initial_contract(self) -> None:
        """R12-F03 (HIGH): Corrupt future checkpoint recovers strictly per-stream (NV_CHANGED vs NV_CONDITIONAL),
        and when no trustworthy per-stream evidence exists, recovers via confirmed 10-day FULL contract (never 1-day Q)."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "r12_f03.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("NV", "Naver")
            nv01 = alloc.register_account("NV", "네이버01 테스트")

            w = alloc.allocate_work("NV01", date(2026, 12, 17), WorkKind.Q)
            with db.write_transaction() as conn:
                conn.execute(
                    "UPDATE work_executions SET status = 'SUCCESS', created_at_utc = ?, updated_at_utc = ? WHERE work_id = ?",
                    ("2026-12-17T00:00:00Z", "2026-12-17T00:00:10Z", w.work_id),
                )

            # Seed per-stream trustworthy ENVELOPE for NV_CHANGED up to 09:00 KST (NOT for NV_CONDITIONAL!)
            store.record_api_business_result(
                nv01.account_id,
                "NV_CHANGED",
                "ENVELOPE",
                {"url": "https://api.commerce.naver.com/v1/pay-order/seller/product-orders/last-changed-statuses?lastChangedFrom=2026-12-17T08%3A00%3A00.000%2B09%3A00&lastChangedTo=2026-12-17T09%3A00%3A00.000%2B09%3A00"},
                work_id=w.work_id,
            )

            # Case 1: NV_CHANGED has corrupt 23:59:59 cursor, but HAS trustworthy NV_CHANGED evidence at 09:00
            store.update_checkpoint(
                nv01.account_id,
                "NV_CHANGED",
                status="OK",
                required_scope={"max_succeeded_end": "2026-12-17T23:59:59+09:00"},
                checkpoint_cursor="2026-12-17T23:59:59+09:00",
                work_id=w.work_id,
            )

            seen_urls: list[str] = []

            def _sender(ex):
                seen_urls.append(ex.url)
                if "last-changed-statuses" in ex.url:
                    return RawHttpResponse(status=200, body=b'{"data":{"count":0,"lastChangeStatuses":[]}}', headers={})
                return RawHttpResponse(status=200, body=b'{"data":{"contents":[],"pagination":{"page":1,"hasNext":false}}}', headers={})

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials(client_id="cid", token_provider=lambda: "tok"),
                http_sender=_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            res = wf.run_day_start_or_sync(
                "NV01",
                date(2026, 12, 17),
                mode="Q",
                cutoff_kst=datetime(2026, 12, 17, 12, 0, 0, tzinfo=KST),
            )
            self.assertEqual(res["status"], "SUCCESS")
            self.assertEqual(len(seen_urls), 1)
            self.assertIn("lastChangedFrom=2026-12-17T08%3A55%3A00", seen_urls[0])
            self.assertIn("lastChangedTo=2026-12-17T12%3A00%3A00", seen_urls[0])

            # Case 2: NV_CONDITIONAL has corrupt 23:59:59 cursor and ZERO NV_CONDITIONAL evidence
            # (even though NV_CHANGED has trustworthy evidence!).
            # Must run FULL 10-day recovery for NV_CONDITIONAL while NV_CHANGED stays at its own cursor!
            store.update_checkpoint(
                nv01.account_id,
                "NV_CONDITIONAL",
                status="OK",
                required_scope={"max_succeeded_end": "2026-12-17T23:59:59+09:00"},
                checkpoint_cursor="2026-12-17T23:59:59+09:00",
                work_id=w.work_id,
            )
            seen_urls.clear()
            res2 = wf.run_day_start_or_sync(
                "NV01",
                date(2026, 12, 17),
                mode="Q",
                cutoff_kst=datetime(2026, 12, 17, 12, 0, 0, tzinfo=KST),
            )
            self.assertEqual(res2["status"], "SUCCESS")
            self.assertEqual(res2["scope"], "FULL")
            changed_urls = [u for u in seen_urls if "last-changed-statuses" in u]
            cond_urls = [u for u in seen_urls if "last-changed-statuses" not in u]
            # NV_CHANGED already had valid 12:00 cursor -> only 1 overlap chunk
            self.assertEqual(len(changed_urls), 1)
            # NV_CONDITIONAL had NO trustworthy evidence -> full confirmed 10-day recovery (10 chunks, starting 12-07)!
            self.assertEqual(len(cond_urls), 10)
            self.assertTrue(any("2026-12-07" in u for u in cond_urls))

            # Case 3: Fresh account with corrupt NV_CHANGED 23:59:59 and ZERO trustworthy history -> full 10-day FULL (never 1 day!)
            nv02 = alloc.register_account("NV", "네이버02 무이력")
            store.update_checkpoint(
                nv02.account_id,
                "NV_CHANGED",
                status="OK",
                required_scope={"max_succeeded_end": "2026-12-17T23:59:59+09:00"},
                checkpoint_cursor="2026-12-17T23:59:59+09:00",
            )
            adapter2 = NaverChannelAdapter(
                "NV02",
                NaverCredentials(client_id="cid", token_provider=lambda: "tok"),
                http_sender=_sender,
            )
            wf2 = StaffWorkflowController(db, WorkLogger(), adapters={"NV02": adapter2})
            seen_urls.clear()
            res3 = wf2.run_day_start_or_sync(
                "NV02",
                date(2026, 12, 17),
                mode="Q",
                cutoff_kst=datetime(2026, 12, 17, 12, 0, 0, tzinfo=KST),
            )
            self.assertEqual(res3["status"], "SUCCESS")
            self.assertEqual(res3["scope"], "FULL")
            changed_urls3 = [u for u in seen_urls if "last-changed-statuses" in u]
            self.assertEqual(len(changed_urls3), 10)
            self.assertTrue(any("2026-12-07" in u for u in changed_urls3))

    def test_keep_open_reused_in_real_multi_stream_sync(self) -> None:
        """Performance: Real multi-stream order upsert loop reuses SQLite connection via db.keep_open()."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "keep_open_sync.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")

            keep_open_calls = 0
            orig_keep_open = db.keep_open

            def _wrapped_keep_open():
                nonlocal keep_open_calls
                keep_open_calls += 1
                return orig_keep_open()

            db.keep_open = _wrapped_keep_open  # type: ignore[method-assign]

            orders_json = ",".join(
                f'{{"orderId":"O-{i}","shipmentBoxId":"B-{i}","status":"ACCEPT","orderItems":[]}}'
                for i in range(1, 21)
            )
            body = f'{{"code":200,"data":[{orders_json}]}}'.encode("utf-8")

            def _cp_sender(ex):
                if "status=ACCEPT" in ex.url:
                    return RawHttpResponse(status=200, body=body, headers={})
                return RawHttpResponse(status=200, body=b'{"code":200,"data":[]}', headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=_cp_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": adapter})
            res = wf.run_day_start_or_sync(
                "CP01",
                date(2026, 12, 17),
                mode="Q",
                cutoff_kst=datetime(2026, 12, 17, 12, 0, 0, tzinfo=KST),
            )
            self.assertEqual(res["failed_attempts"], 0)
            self.assertEqual(res["orders_inserted"], 20)
            self.assertGreaterEqual(keep_open_calls, 1)

    def test_checklist_packable_status_allowlist_rejects_unknown_status(self) -> None:
        """Checklist Audit #9: Non-eligible / unknown statuses are HELD, never PLANNED."""
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [(1, "SKU-1", "표준상품", "표준1", "생활", "M1", "C", 2, 1, 100, 1, None, None)],
            )
            repo = LegacyProductsDbRepo(pdb)
            orders = [
                {
                    "external_order_id": "ORD-UNKNOWN",
                    "doc": {
                        "orderId": "ORD-UNKNOWN",
                        "shipmentBoxId": "SB-UNK",
                        "status": "HOLD_BY_CHANNEL",
                        "orderItems": [{"externalVendorSkuCode": "SKU-1", "shippingCount": 1}],
                    },
                },
                {
                    "external_order_id": "ORD-EMPTY",
                    "doc": {
                        "orderId": "ORD-EMPTY",
                        "shipmentBoxId": "SB-EMP",
                        "status": "",
                        "orderItems": [{"externalVendorSkuCode": "SKU-1", "shippingCount": 1}],
                    },
                },
            ]
            planned = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=orders,
                master_repo=repo,
                contract_id=1,
            )
            self.assertEqual([d.status for d in planned], ["HELD", "HELD"])
            self.assertEqual(planned[0].hold_reason, "UNELIGIBLE_STATUS_HOLD_BY_CHANNEL")
            self.assertEqual(planned[1].hold_reason, "UNELIGIBLE_STATUS_EMPTY")

    def test_checklist_db_backed_incremental_reprint_restart_view_order_and_scope_stability(self) -> None:
        """Auditor Counterexample (HIGH): Pure DB-backed Q-round incremental delta MUST NOT change across:
        - Repeated prints of the same Q round (1 -> 1, never 0)
        - Program restart (new StaffWorkflowController -> still 1, never 3)
        - Viewing DAILY_CUMULATIVE before INCREMENTAL (still 1, never 0)
        - Switching scope from CP01 to ALL (still 1, never 4)
        - Identical re-query in next Q round (0 boxes)
        - Partial close + frozen snapshot reprint + cancellation delta
        """
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [
                    (1, "SKU-A", "화장지 A", "화장지A", "생활", "M1", "C", 1, 1, 100, 1, None, None),
                ],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(tmp) / "checklist_e2e.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            cp01 = alloc.register_account("CP", "쿠팡01")
            cp02 = alloc.register_account("CP", "쿠팡02 미조회")
            nv01 = alloc.register_account("NV", "네이버01")

            work_day = date(2026, 12, 17)
            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1)

            def _mark_q_success(work_id: int, acc_id: int, acc_code: str, ch_prefix: str) -> None:
                with db.write_transaction() as conn:
                    conn.execute("UPDATE work_executions SET status = 'SUCCESS' WHERE work_id = ?", (work_id,))
                wf._capture_q_checklist_snapshot(
                    account_id=acc_id,
                    account_code=acc_code,
                    channel_prefix=ch_prefix,
                    work_date_iso=work_day.isoformat(),
                    work_id=work_id,
                )

            # --- Q01: CP01 has DEL-A (2 boxes); NV01 has DEL-A (identical delivery_key, 1 box) ---
            w_cp_q1 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "CP-ORD-A",
                {
                    "orderId": "CP-ORD-A",
                    "shipmentBoxId": "DEL-A",
                    "status": "ACCEPT",
                    "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}],
                },
                source_op="Q",
                work_id=w_cp_q1.work_id,
            )
            _mark_q_success(w_cp_q1.work_id, cp01.account_id, "CP01", "CP")

            w_nv_q1 = alloc.allocate_work("NV01", work_day, WorkKind.Q)
            store.upsert_order(
                nv01.account_id,
                "NV-ORD-A",
                {
                    "orderId": "NV-ORD-A",
                    "productOrderId": "DEL-A",
                    "productOrderStatus": "PAYED",
                    "orderItems": [{"optionManageCode": "SKU-A", "quantity": 1}],
                },
                source_op="Q",
                work_id=w_nv_q1.work_id,
            )
            _mark_q_success(w_nv_q1.work_id, nv01.account_id, "NV01", "NV")

            # NV01 Q02 with identical data (so NV01 latest Q delta is 0)
            w_nv_q2 = alloc.allocate_work("NV01", work_day, WorkKind.Q)
            store.upsert_order(
                nv01.account_id,
                "NV-ORD-A",
                {
                    "orderId": "NV-ORD-A",
                    "productOrderId": "DEL-A",
                    "productOrderStatus": "PAYED",
                    "orderItems": [{"optionManageCode": "SKU-A", "quantity": 1}],
                },
                source_op="Q",
                work_id=w_nv_q2.work_id,
            )
            _mark_q_success(w_nv_q2.work_id, nv01.account_id, "NV01", "NV")

            # --- Q02 on CP01: DEL-B (1 box) arrives -> total 3 boxes, Q02 delta MUST be 1 box ---
            w_cp_q2 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "CP-ORD-B",
                {
                    "orderId": "CP-ORD-B",
                    "shipmentBoxId": "DEL-B",
                    "status": "ACCEPT",
                    "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 1}],
                },
                source_op="Q",
                work_id=w_cp_q2.work_id,
            )
            _mark_q_success(w_cp_q2.work_id, cp01.account_id, "CP01", "CP")

            # 1) First print of Q02 INCREMENTAL -> 1 box
            q2_print1 = wf.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q2_print1["total_boxes"], 1)

            # 2) Second reprint of SAME Q02 -> STILL 1 box (NEVER 0!)
            q2_print2 = wf.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q2_print2["total_boxes"], 1)

            # 3) Simulate full program restart (brand-new controller) -> STILL 1 box (NEVER 3!)
            wf_restarted = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1)
            q2_after_restart = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q2_after_restart["total_boxes"], 1)

            # 4) Unified checklist across ALL active accounts (CP01=3, NV01=1, CP02=unqueried)
            uni = wf_restarted.generate_checklist("ALL", work_date=work_day, mode="DAILY_CUMULATIVE")
            self.assertEqual(uni["total_boxes"], 4)
            self.assertEqual(uni["by_channel_rows"]["CP"][0]["box_count"], 3)
            self.assertEqual(uni["by_channel_rows"]["NV"][0]["box_count"], 1)
            self.assertEqual(uni["failed_or_missing_accounts"], ["CP02 (당일 미조회)"])

            # 5) Q03 on CP01: existing DEL-B qty increases 1 -> 2 boxes (total 3 -> 4 boxes, delta = +1)
            w_cp_q3 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "CP-ORD-B",
                {
                    "orderId": "CP-ORD-B",
                    "shipmentBoxId": "DEL-B",
                    "status": "ACCEPT",
                    "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}],
                },
                source_op="Q",
                work_id=w_cp_q3.work_id,
            )
            _mark_q_success(w_cp_q3.work_id, cp01.account_id, "CP01", "CP")

            # Staff views DAILY_CUMULATIVE FIRST, then INCREMENTAL -> MUST STILL be +1 box (NEVER 0!)
            _ = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="DAILY_CUMULATIVE")
            q3_inc_cp = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q3_inc_cp["total_boxes"], 1)

            # Staff switches to Unified ALL INCREMENTAL -> MUST STILL be +1 box (NEVER 4!)
            q3_inc_all = wf_restarted.generate_checklist("ALL", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q3_inc_all["total_boxes"], 1)

            # 6) Partial Close (P) on CP01 freezing ONLY DEL-A (2 boxes) -> Run 1
            cp_planned = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=[
                    {
                        "external_order_id": "CP-ORD-A",
                        "doc": {
                            "orderId": "CP-ORD-A",
                            "shipmentBoxId": "DEL-A",
                            "status": "ACCEPT",
                            "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}],
                        },
                    }
                ],
                master_repo=repo,
                contract_id=1,
            )
            close_res = wf_restarted.close_service.execute_close(
                account_code="CP01",
                work_date=work_day,
                kind=WorkKind.P,
                planned_deliveries=cp_planned,
                confirm_fn=lambda dkey, payload: ConfirmAttemptResult(outcome="SUCCESS", detail="OK"),
            )
            run1_id = close_res.run.run_id

            # Post partial-close checks on CP01: DAILY_CUMULATIVE=4 (2+2), UNCLOSED=2, FROZEN(run1)=2
            self.assertEqual(wf_restarted.generate_checklist("CP01", work_date=work_day, mode="DAILY_CUMULATIVE")["total_boxes"], 4)
            self.assertEqual(wf_restarted.generate_checklist("CP01", work_date=work_day, mode="UNCLOSED_REMAINING")["total_boxes"], 2)
            self.assertEqual(wf_restarted.generate_checklist("CP01", work_date=work_day, mode="FROZEN_CLOSE", run_id=run1_id)["total_boxes"], 2)

            # 7) Q04 on CP01: identical re-query (0 changes) -> INCREMENTAL MUST be 0 boxes
            w_cp_q4 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "CP-ORD-B",
                {
                    "orderId": "CP-ORD-B",
                    "shipmentBoxId": "DEL-B",
                    "status": "ACCEPT",
                    "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}],
                },
                source_op="Q",
                work_id=w_cp_q4.work_id,
            )
            _mark_q_success(w_cp_q4.work_id, cp01.account_id, "CP01", "CP")
            q4_same = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q4_same["total_boxes"], 0)
            self.assertEqual(q4_same["delta_decreased_rows"], [])

            # 8) Q05 on CP01: DEL-B cancelled -> INCREMENTAL shows 0 added, -2 decreased
            w_cp_q5 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "CP-ORD-B",
                {
                    "orderId": "CP-ORD-B",
                    "shipmentBoxId": "DEL-B",
                    "status": "CANCELED",
                    "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}],
                },
                source_op="Q",
                work_id=w_cp_q5.work_id,
            )
            _mark_q_success(w_cp_q5.work_id, cp01.account_id, "CP01", "CP")
            q5_cancel = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q5_cancel["total_boxes"], 0)
            self.assertEqual(len(q5_cancel["delta_decreased_rows"]), 1)
            self.assertEqual(q5_cancel["delta_decreased_rows"][0]["box_count"], 2)

            # 9) Historical FROZEN_CLOSE reprint of Run 1 STILL returns exact 2 boxes
            self.assertEqual(
                wf_restarted.generate_checklist("CP01", work_date=work_day, mode="FROZEN_CLOSE", run_id=run1_id)["total_boxes"],
                2,
            )


    def test_r12_v2_p01_close_internal_mutation_does_not_contaminate_q02_incremental(self) -> None:
        """R12 v2 Auditor Counterexample #1 (HIGH):
        Q01=2 boxes, Q02=3 boxes (delta=1), then P01 internal refresh changes qty to 4 boxes.
        Reprinting Q02 INCREMENTAL after P01 MUST still return 1 box (never 2), while DAILY_CUMULATIVE returns 4.
        """
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [(1, "SKU-A", "화장지 A", "화장지A", "생활", "M1", "C", 1, 1, 100, 1, None, None)],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(tmp) / "p01_isolation.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")
            work_day = date(2026, 12, 17)
            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1)

            # Q01: 2 boxes
            w_q1 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "ORD-A",
                {"orderId": "ORD-A", "shipmentBoxId": "DEL-A", "status": "ACCEPT", "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}]},
                source_op="Q",
                work_id=w_q1.work_id,
            )
            with db.write_transaction() as conn:
                conn.execute("UPDATE work_executions SET status = 'SUCCESS' WHERE work_id = ?", (w_q1.work_id,))
            wf._capture_q_checklist_snapshot(account_id=cp01.account_id, account_code="CP01", channel_prefix="CP", work_date_iso=work_day.isoformat(), work_id=w_q1.work_id)
            # Q02: +1 box (total 3 boxes -> Q02 delta = 1)
            w_q2 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "ORD-B",
                {"orderId": "ORD-B", "shipmentBoxId": "DEL-B", "status": "ACCEPT", "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 1}]},
                source_op="Q",
                work_id=w_q2.work_id,
            )
            with db.write_transaction() as conn:
                conn.execute("UPDATE work_executions SET status = 'SUCCESS' WHERE work_id = ?", (w_q2.work_id,))
            wf._capture_q_checklist_snapshot(account_id=cp01.account_id, account_code="CP01", channel_prefix="CP", work_date_iso=work_day.isoformat(), work_id=w_q2.work_id)

            # First print of Q02 INCREMENTAL -> 1 box
            before_p01 = wf.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(before_p01["total_boxes"], 1)

            # P01 internal refresh updates ORD-B from 1 -> 2 boxes (total now 4 boxes)
            w_p1 = alloc.allocate_work("CP01", work_day, WorkKind.P)
            store.upsert_order(
                cp01.account_id,
                "ORD-B",
                {"orderId": "ORD-B", "shipmentBoxId": "DEL-B", "status": "ACCEPT", "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 2}]},
                source_op="PRE_CLOSE",
                work_id=w_p1.work_id,
            )

            # Reprint of SAME Q02 INCREMENTAL after P01 -> MUST STILL be 1 box (NEVER 2!)
            after_p01 = wf.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(after_p01["total_boxes"], 1)
            # Meanwhile DAILY_CUMULATIVE accurately reflects the current 4 boxes
            cum_after_p01 = wf.generate_checklist("CP01", work_date=work_day, mode="DAILY_CUMULATIVE")
            self.assertEqual(cum_after_p01["total_boxes"], 4)

    def test_r12_v2_delayed_envelope_recorded_at_utc_never_used_as_recovery_cursor(self) -> None:
        """R12 v2 Auditor Counterexample #2 (HIGH):
        When ENVELOPE has no explicit query end range and recorded_at_utc is delayed (11:00 vs real end 09:00),
        corrupt future checkpoint recovery at 12:00 MUST NOT start at 10:55 (skipping 09:00~10:55);
        it MUST fall back to the confirmed 10-day initial contract.
        """
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "delayed_save.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("NV", "Naver")
            nv01 = alloc.register_account("NV", "네이버01 지연저장")

            w = alloc.allocate_work("NV01", date(2026, 12, 17), WorkKind.Q)
            with db.write_transaction() as conn:
                conn.execute("UPDATE work_executions SET status = 'SUCCESS' WHERE work_id = ?", (w.work_id,))

            # Real sync_service-style ENVELOPE without URL, saved at 11:00 KST (= 02:00 UTC)
            store.record_api_business_result(
                nv01.account_id,
                "NV_CHANGED",
                "ENVELOPE",
                {"data": {"count": 0, "lastChangeStatuses": []}},
                work_id=w.work_id,
                scope={"stream": "NV_CHANGED"},
            )
            with db.write_transaction() as conn:
                conn.execute(
                    "UPDATE api_business_results SET recorded_at_utc = ? WHERE account_id = ?",
                    ("2026-12-17T02:00:00Z", nv01.account_id),  # 11:00 KST
                )

            # Corrupt future 23:59:59 checkpoint
            store.update_checkpoint(
                nv01.account_id,
                "NV_CHANGED",
                status="OK",
                required_scope={"stream": "NV_CHANGED", "max_succeeded_end": "2026-12-17T23:59:59+09:00"},
                checkpoint_cursor="2026-12-17T23:59:59+09:00",
                work_id=w.work_id,
            )

            seen_urls: list[str] = []

            def _sender(ex):
                seen_urls.append(ex.url)
                if "last-changed-statuses" in ex.url:
                    return RawHttpResponse(status=200, body=b'{"data":{"count":0,"lastChangeStatuses":[]}}', headers={})
                return RawHttpResponse(status=200, body=b'{"data":{"contents":[],"pagination":{"page":1,"hasNext":false}}}', headers={})

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials(client_id="cid", token_provider=lambda: "tok"),
                http_sender=_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            res = wf.run_day_start_or_sync(
                "NV01",
                date(2026, 12, 17),
                mode="Q",
                cutoff_kst=datetime(2026, 12, 17, 12, 0, 0, tzinfo=KST),
            )
            self.assertEqual(res["status"], "SUCCESS")
            self.assertEqual(res["scope"], "FULL")
            changed_urls = [u for u in seen_urls if "last-changed-statuses" in u]
            # Must NOT start at 10:55 (which would skip 09:00~10:55); must recover full 10-day contract!
            self.assertEqual(len(changed_urls), 10)
            self.assertFalse(any("10%3A55%3A00" in u for u in changed_urls))
            self.assertTrue(any("2026-12-07" in u for u in changed_urls))

    def test_r12_v3_product_master_edit_never_mutates_completed_q02_reprint(self) -> None:
        """R12 v3 Auditor Counterexample (HIGH):
        - Q01: 2 packs, Q02: 4 packs (with full_box_packs=1 -> Q02 delta = 1pack x 2 boxes = 2 boxes).
        - Separate product management changes full_box_packs from 1 -> 2 in ProductsDB.db.
        - Reprinting SAME Q02 INCREMENTAL (and after restart) MUST still return 2 boxes (1pack x 2),
          NOT 1 box (2pack x 1).
        - Meanwhile DAILY_CUMULATIVE recalculates current workload with the updated 2-pack spec (2 boxes of 2pack).
        """
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [(1, "SKU-P", "팩상품", "팩상품", "생활", "M1", "C", 1, 1, 100, 1, None, None)],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(tmp) / "master_edit_isolation.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")
            work_day = date(2026, 12, 17)
            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1)

            # Q01: 2 packs
            w_q1 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "ORD-P",
                {"orderId": "ORD-P", "shipmentBoxId": "DEL-P", "status": "ACCEPT", "orderItems": [{"externalVendorSkuCode": "SKU-P", "shippingCount": 2}]},
                source_op="Q",
                work_id=w_q1.work_id,
            )
            with db.write_transaction() as conn:
                conn.execute("UPDATE work_executions SET status = 'SUCCESS' WHERE work_id = ?", (w_q1.work_id,))
            wf._capture_q_checklist_snapshot(account_id=cp01.account_id, account_code="CP01", channel_prefix="CP", work_date_iso=work_day.isoformat(), work_id=w_q1.work_id)
            # Q02: 4 packs (+2 packs -> 1pack x 2 boxes)
            w_q2 = alloc.allocate_work("CP01", work_day, WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "ORD-P",
                {"orderId": "ORD-P", "shipmentBoxId": "DEL-P", "status": "ACCEPT", "orderItems": [{"externalVendorSkuCode": "SKU-P", "shippingCount": 4}]},
                source_op="Q",
                work_id=w_q2.work_id,
            )
            with db.write_transaction() as conn:
                conn.execute("UPDATE work_executions SET status = 'SUCCESS' WHERE work_id = ?", (w_q2.work_id,))
            wf._capture_q_checklist_snapshot(account_id=cp01.account_id, account_code="CP01", channel_prefix="CP", work_date_iso=work_day.isoformat(), work_id=w_q2.work_id)

            # 1) First Q02 print: 2 boxes (1pack x 2)
            q2_first = wf.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q2_first["total_boxes"], 2)
            self.assertEqual(q2_first["unified_rows"][0]["pack_qty"], 1)
            self.assertEqual(q2_first["unified_rows"][0]["box_count"], 2)

            # 2) External product master edit: full_box_packs 1 -> 2
            mconn = sqlite3.connect(str(pdb))
            mconn.execute("UPDATE products SET full_box_packs = 2 WHERE item_code = 'SKU-P'")
            mconn.commit()
            mconn.close()

            # 3) Reprint SAME Q02 after ProductMaster edit (and fresh restarted controller) -> STILL 2 boxes (1pack x 2)!
            wf_restarted = StaffWorkflowController(db, WorkLogger(), master_repo=LegacyProductsDbRepo(pdb), contract_id=1)
            q2_reprint = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(q2_reprint["total_boxes"], 2)
            self.assertEqual(q2_reprint["unified_rows"][0]["pack_qty"], 1)
            self.assertEqual(q2_reprint["unified_rows"][0]["box_count"], 2)

            # 4) Current workload (DAILY_CUMULATIVE) reflects updated 2-pack spec -> 2 boxes of 2pack (total 4 packs)
            cum_now = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="DAILY_CUMULATIVE")
            self.assertEqual(cum_now["total_boxes"], 2)
            self.assertEqual(cum_now["unified_rows"][0]["pack_qty"], 2)
            self.assertEqual(cum_now["unified_rows"][0]["box_count"], 2)

    def test_r12_v4_checklist_snapshot_save_failure_is_not_swallowed_or_silently_recomputed(self) -> None:
        """R12 v4 Auditor Counterexample (HIGH):
        - Q01 (2 packs) succeeds and saves snapshot.
        - Q02 (4 packs) order sync succeeds, but CHECKLIST_Q_SNAPSHOT save raises an error.
        - Q02 MUST NOT silently return SUCCESS (returns PARTIAL with checklist_snapshot_saved=False,
          keeps orders_sync_status=SUCCESS and DB orders intact, emits IMPORTANT_NOTICE).
        - After ProductMaster changes full_box_packs 1->2 and app restarts, Q02 INCREMENTAL MUST NOT
          silently recompute with the changed 2-pack master; it must warn clearly in failed_or_missing_accounts
          while DAILY_CUMULATIVE still reflects the saved orders accurately with 0 API re-calls.
        """
        with tempfile.TemporaryDirectory() as tmp:
            pdb = _create_legacy_products_db(
                Path(tmp) / "ProductsDB.db",
                [(1, "SKU-F", "실패시험팩", "실패팩", "생활", "M1", "C", 1, 1, 100, 1, None, None)],
            )
            db = OperationsDB(Path(tmp) / "snap_fail.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")
            work_day = date(2026, 12, 17)

            qty_holder = {"qty": 2}

            def _cp_sender(ex):
                if "status=ACCEPT" in ex.url:
                    q = qty_holder["qty"]
                    body = (
                        f'{{"code":200,"nextToken":"","data":[{{"orderId":"99001","shipmentBoxId":"89001",'
                        f'"status":"ACCEPT","orderedAt":"2026-12-17T09:00:00+09:00",'
                        f'"receiver":{{"name":"김철수","safeNumber":"0502-1111-2222","addr1":"서울"}},'
                        f'"orderItems":[{{"sequenceNo":1,"externalVendorSkuCode":"SKU-F","shippingCount":{q}}}]}}]}}'
                    ).encode("utf-8")
                    return RawHttpResponse(status=200, body=body, headers={})
                return RawHttpResponse(status=200, body=b'{"code":200,"nextToken":"","data":[]}', headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=_cp_sender,
            )
            logger = WorkLogger()
            wf = StaffWorkflowController(
                db, logger, adapters={"CP01": adapter}, master_repo=LegacyProductsDbRepo(pdb), contract_id=1
            )

            # 1) Q01 (2 packs): normal success & snapshot saved
            res1 = wf.run_day_start_or_sync(
                "CP01", work_day, mode="DAY_START", cutoff_kst=datetime(2026, 12, 17, 10, 0, 0, tzinfo=KST)
            )
            self.assertEqual(res1["status"], "SUCCESS")
            self.assertTrue(res1["checklist_snapshot_saved"])

            # 2) Q02 (4 packs): inject failure ONLY on CHECKLIST_Q_SNAPSHOT save
            qty_holder["qty"] = 4
            orig_record = wf.order_store.record_api_business_result

            def _failing_record(account_id, op_name, *args, **kwargs):
                if op_name == "CHECKLIST_Q_SNAPSHOT":
                    raise RuntimeError("SIMULATED_SNAPSHOT_WRITE_ERROR")
                return orig_record(account_id, op_name, *args, **kwargs)

            wf.order_store.record_api_business_result = _failing_record  # type: ignore[method-assign]
            res2 = wf.run_day_start_or_sync(
                "CP01", work_day, mode="Q", cutoff_kst=datetime(2026, 12, 17, 11, 0, 0, tzinfo=KST)
            )
            # Order sync itself succeeded & persisted, but Q02 must NOT mask snapshot save failure as SUCCESS
            self.assertEqual(res2["orders_sync_status"], "SUCCESS")
            self.assertEqual(res2["status"], "PARTIAL")
            self.assertFalse(res2["checklist_snapshot_saved"])
            self.assertIn("SIMULATED_SNAPSHOT_WRITE_ERROR", res2["checklist_snapshot_error"] or "")
            notices = logger.important_notices()
            self.assertTrue(any("체크리스트 계산 결과 저장에 실패" in n.message_ko for n in notices))

            # 3) ProductMaster changes full_box_packs 1 -> 2 and app restarts
            mconn = sqlite3.connect(str(pdb))
            mconn.execute("UPDATE products SET full_box_packs = 2 WHERE item_code = 'SKU-F'")
            mconn.commit()
            mconn.close()

            wf_restarted = StaffWorkflowController(
                db, WorkLogger(), master_repo=LegacyProductsDbRepo(pdb), contract_id=1
            )

            # 4) Q02 INCREMENTAL MUST NOT fabricate "+2 boxes (2pack) / -2 boxes (1pack)" from changed master!
            inc = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="INCREMENTAL")
            self.assertEqual(inc["total_boxes"], 0)
            self.assertEqual(inc["delta_decreased_rows"], [])
            self.assertTrue(
                any("회차 체크리스트 저장 결과 없음" in w for w in inc["failed_or_missing_accounts"])
            )
            self.assertIn("회차 체크리스트 저장 결과 없음", inc["checklist_text"])
            # Verify work_executions.error_summary is NOT required (even with NULL error_summary, never recomputes!)
            with db.read_connection() as conn:
                err_sum = conn.execute("SELECT error_summary FROM work_executions WHERE work_id = ?", (res2["work_id"],)).fetchone()["error_summary"]
            self.assertIsNone(err_sum)

            # 5) Saved orders are intact -> DAILY_CUMULATIVE reflects 4 packs at new 2-pack spec (2 boxes) with 0 API calls
            cum = wf_restarted.generate_checklist("CP01", work_date=work_day, mode="DAILY_CUMULATIVE")
            self.assertEqual(cum["total_boxes"], 2)
            self.assertEqual(cum["unified_rows"][0]["pack_qty"], 2)

    def test_coupang_cancel_return_claim_docs_excluded_not_held_and_live_claim_held(self) -> None:
        """Coupang cancel/return claim-only docs (legacy raw & new wrapped) MUST be EXCLUDED, never UNELIGIBLE_STATUS_EMPTY HELD."""
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.sync_service import _extract_orders_from_read_result
        from types import SimpleNamespace as _NS
        HttpAttempt = lambda **kw: _NS(error=None, **kw)
        HttpRequest = lambda **kw: _NS(**kw)
        HttpResponse = lambda **kw: _NS(**kw)
        ReadResult = lambda **kw: _NS(missing_ids=(), issues=(), **kw)
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")

            # 1) Legacy raw claim-only doc already sitting in DB before patch (no status, no shipmentBoxId)
            store.upsert_order(
                cp01.account_id,
                "18104964163721",
                {
                    "receiptId": 9001,
                    "orderId": 18104964163721,
                    "receiptType": "CANCEL",
                    "receiptStatus": "RETURNS_COMPLETED",
                    "returnItems": [{"vendorItemId": 111, "cancelCount": 1}],
                },
                source_op="CP_CLAIM_CANCEL",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )

            # 2) New sync_service extraction of Coupang return-completed claim
            now_utc = datetime(2026, 12, 17, 2, 0, tzinfo=timezone.utc)
            rr = ReadResult(
                attempts=(
                    HttpAttempt(
                        request=HttpRequest(method="GET", url="https://api.coupang.test/returnRequests", stream="CP_CLAIM_RETURN_CC"),
                        response=HttpResponse(
                            status=200,
                            body=json.dumps(
                                {
                                    "code": "200",
                                    "data": [
                                        {
                                            "receiptId": 9002,
                                            "orderId": 5104881070831,
                                            "receiptType": "RETURN",
                                            "receiptStatus": "RETURNS_COMPLETED",
                                            "modifiedAt": "2026-12-17T10:30:00",
                                        }
                                    ],
                                }
                            ).encode("utf-8"),
                            received_at=now_utc,
                        ),
                    ),
                ),
                collection_complete=True,
            )
            extracted, _ = _extract_orders_from_read_result(rr, channel_prefix="CP")
            self.assertEqual(len(extracted), 1)
            ext_id, doc, _, st_val, _ = extracted[0]
            self.assertEqual(ext_id, "5104881070831")
            self.assertEqual(st_val, "RETURNS_COMPLETED")
            self.assertIn("claims", doc)
            store.upsert_order(
                cp01.account_id,
                ext_id,
                doc,
                source_op="CP_CLAIM_RETURN_CC",
                source_observed_at_utc="2026-12-17T02:00:00Z",
                order_status=st_val,
            )

            # 3) Live ACCEPT shipment that ALSO received RELEASE_STOP_UNCHECKED claim MUST be HELD (safety!)
            store.upsert_order(
                cp01.account_id,
                "999000111",
                {
                    "orderId": "999000111",
                    "status": "ACCEPT",
                    "shipments": [
                        {
                            "shipmentBoxId": "SB-999",
                            "status": "ACCEPT",
                            "orderItems": [{"externalVendorSkuCode": "SKU-1", "shippingCount": 1}],
                        }
                    ],
                },
                source_op="CP_LIST_ACCEPT",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )
            store.upsert_order(
                cp01.account_id,
                "999000111",
                {
                    "orderId": "999000111",
                    "claimStatus": "RELEASE_STOP_UNCHECKED",
                    "claims": [{"receiptId": 9003, "receiptType": "CANCEL", "receiptStatus": "RELEASE_STOP_UNCHECKED"}],
                },
                source_op="CP_CLAIM_CANCEL",
                source_observed_at_utc="2026-12-17T02:00:00Z",
                order_status="RELEASE_STOP_UNCHECKED",
            )

            from logistics_core.practical_core.cli import _build_default_master_repo
            master_repo, contract_id = _build_default_master_repo({})
            all_orders = store.extract_orders_readonly(account_id=cp01.account_id)
            plans = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=all_orders,
                master_repo=master_repo,
                contract_id=contract_id,
            )
            by_oid = {pl.external_order_id: pl for pl in plans}
            self.assertEqual(by_oid["18104964163721"].status, "EXCLUDED")
            self.assertEqual(by_oid["5104881070831"].status, "EXCLUDED")
            self.assertEqual(by_oid["999000111"].status, "HELD")
            self.assertIn("ACTIVE_CLAIM", by_oid["999000111"].hold_reason or "")

    def test_staff_server_concurrent_action_guard_returns_409_busy(self) -> None:
        """Concurrent POST to locked action endpoints MUST return 409 BUSY and release lock after completion."""
        import threading
        import urllib.error
        import urllib.request
        from logistics_core.practical_core.staff_ui import StaffAppServer, StaffWorkflowController, WorkLogger

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")

            entered = threading.Event()
            release = threading.Event()

            wf = StaffWorkflowController(db, WorkLogger())
            orig_backup = wf.run_backup

            def _slow_backup():
                entered.set()
                release.wait(timeout=5.0)
                return {"status": "VALID_BACKUP", "backup_file": "dummy.db"}

            wf.run_backup = _slow_backup  # type: ignore[method-assign]
            srv = StaffAppServer(db, WorkLogger(), host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                first_res: dict[str, object] = {}

                def _call_first():
                    req = urllib.request.Request(
                        f"{url}/api/actions/backup",
                        data=b"{}",
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req) as resp:
                        first_res["status"] = resp.status
                        first_res["body"] = json.loads(resp.read().decode("utf-8"))

                t = threading.Thread(target=_call_first, daemon=True)
                t.start()
                self.assertTrue(entered.wait(timeout=3.0))

                # Overview reports active_action while running
                with urllib.request.urlopen(f"{url}/api/overview") as resp:
                    ov = json.loads(resp.read().decode("utf-8"))
                self.assertIsNotNone(ov.get("active_action"))
                self.assertEqual(ov["active_action"]["path"], "/api/actions/backup")

                # Second concurrent action MUST be blocked with 409 BUSY
                req2 = urllib.request.Request(
                    f"{url}/api/actions/day_start",
                    data=json.dumps({"account_code": "CP01", "work_date": "2026-12-17"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req2)
                self.assertEqual(ctx.exception.code, 409)
                err_body = json.loads(ctx.exception.read().decode("utf-8"))
                self.assertEqual(err_body["status"], "BUSY")
                self.assertEqual(err_body["error"], "ACTION_ALREADY_RUNNING")

                # Release first action -> lock released and overview clears active_action
                release.set()
                t.join(timeout=3.0)
                self.assertEqual(first_res.get("status"), 200)
                with urllib.request.urlopen(f"{url}/api/overview") as resp:
                    ov2 = json.loads(resp.read().decode("utf-8"))
                self.assertIsNone(ov2.get("active_action"))
            finally:
                release.set()
                wf.run_backup = orig_backup  # type: ignore[method-assign]
                srv.stop()

    def test_naver_conditional_content_unwrap_terminal_statuses_and_dedup(self) -> None:
        """Naver NV_CONDITIONAL `content` wrapper unwraps cleanly, terminal statuses are EXCLUDED, and legacy duplicate rows do not double-count."""
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.sync_service import _extract_orders_from_read_result
        from types import SimpleNamespace as _NS
        HttpAttempt = lambda **kw: _NS(error=None, **kw)
        HttpRequest = lambda **kw: _NS(**kw)
        HttpResponse = lambda **kw: _NS(**kw)
        ReadResult = lambda **kw: _NS(missing_ids=(), issues=(), **kw)
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("NV", "Naver")
            nv01 = alloc.register_account("NV", "네이버01")

            now_utc = datetime(2026, 12, 17, 2, 0, tzinfo=timezone.utc)
            rr = ReadResult(
                attempts=(
                    HttpAttempt(
                        request=HttpRequest(method="GET", url="https://api.naver.test/product-orders", stream="NV_CONDITIONAL"),
                        response=HttpResponse(
                            status=200,
                            body=json.dumps(
                                {
                                    "data": {
                                        "contents": [
                                            {
                                                "productOrderId": "2026121223524671",
                                                "content": {
                                                    "order": {"orderId": "2026121254387341"},
                                                    "productOrder": {
                                                        "productOrderId": "2026121223524671",
                                                        "productOrderStatus": "PURCHASE_DECIDED",
                                                        "optionManageCode": "SKU-1",
                                                        "quantity": 1,
                                                    },
                                                },
                                            },
                                            {
                                                "productOrderId": "2026121012312761",
                                                "content": {
                                                    "order": {"orderId": "2026121077278031"},
                                                    "productOrder": {
                                                        "productOrderId": "2026121012312761",
                                                        "productOrderStatus": "CANCELED_BY_NOPAYMENT",
                                                        "optionManageCode": "SKU-1",
                                                        "quantity": 1,
                                                    },
                                                },
                                            },
                                            {
                                                "productOrderId": "2026112795312041",
                                                "content": {
                                                    "order": {"orderId": "2026112742797391"},
                                                    "productOrder": {
                                                        "productOrderId": "2026112795312041",
                                                        "productOrderStatus": "RETURNED",
                                                        "optionManageCode": "SKU-1",
                                                        "quantity": 1,
                                                    },
                                                },
                                            },
                                            {
                                                "productOrderId": "2026121725689251",
                                                "content": {
                                                    "order": {"orderId": "2026121799999991"},
                                                    "productOrder": {
                                                        "productOrderId": "2026121725689251",
                                                        "productOrderStatus": "PAYED",
                                                        "optionManageCode": "SKU-1",
                                                        "quantity": 2,
                                                    },
                                                },
                                            },
                                        ]
                                    }
                                }
                            ).encode("utf-8"),
                            received_at=now_utc,
                        ),
                    ),
                ),
                collection_complete=True,
            )
            extracted, _ = _extract_orders_from_read_result(rr, channel_prefix="NV")
            self.assertEqual(len(extracted), 4)
            by_ext = {e[0]: e for e in extracted}
            self.assertIn("2026121254387341", by_ext)
            self.assertEqual(by_ext["2026121254387341"][3], "PURCHASE_DECIDED")
            self.assertEqual(by_ext["2026121799999991"][3], "PAYED")
            for ext_id, doc, obs_ts, st_val, _ in extracted:
                store.upsert_order(
                    nv01.account_id,
                    ext_id,
                    doc,
                    source_op="NV_CONDITIONAL",
                    source_observed_at_utc=obs_ts,
                    order_status=st_val,
                )

            # Also insert a pre-patch legacy duplicate row keyed by productOrderId with nested `content`
            store.upsert_order(
                nv01.account_id,
                "2026121725689251",
                {
                    "productOrderId": "2026121725689251",
                    "content": {
                        "order": {"orderId": "2026121799999991"},
                        "productOrder": {
                            "productOrderId": "2026121725689251",
                            "productOrderStatus": "PAYED",
                            "optionManageCode": "SKU-1",
                            "quantity": 2,
                        },
                    },
                },
                source_op="NV_CONDITIONAL",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )

            from logistics_core.practical_core.cli import _build_default_master_repo
            master_repo, contract_id = _build_default_master_repo(
                {
                    "products": [
                        {
                            "code": "SKU-1",
                            "item_id": 1,
                            "item_name": "테스트상품",
                            "width_mm": 100,
                            "depth_mm": 100,
                            "height_mm": 100,
                            "weight_g": 200,
                        }
                    ]
                }
            )
            plans = plan_deliveries_for_orders(
                account_code="NV01",
                channel_prefix="NV",
                orders=store.extract_orders_readonly(account_id=nv01.account_id),
                master_repo=master_repo,
                contract_id=contract_id,
            )
            planned = [pl for pl in plans if pl.status == "PLANNED"]
            held = [pl for pl in plans if pl.status == "HELD"]
            excluded = [pl for pl in plans if pl.status == "EXCLUDED"]
            # Exactly 1 planned delivery (not 2 from legacy duplicate!), 0 held, 3 excluded
            self.assertEqual(len(planned), 1)
            self.assertEqual(planned[0].delivery_key, "2026121725689251")
            self.assertEqual(len(held), 0)
            self.assertEqual(len(excluded), 3)

    def test_r12_f04_coupang_per_shipment_claim_and_effective_qty(self) -> None:
        """R12-F04: Coupang claims scope strictly per shipmentBoxId/vendorItemId, keep sibling shipments PLANNED, and deduct confirmed cancelCount."""
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.cli import _build_default_master_repo

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")

            master_repo, contract_id = _build_default_master_repo(
                {
                    "products": [
                        {"code": "SKU-A", "item_id": 1, "item_name": "상품A", "width_mm": 100, "depth_mm": 100, "height_mm": 100, "weight_g": 200},
                        {"code": "SKU-B", "item_id": 2, "item_name": "상품B", "width_mm": 100, "depth_mm": 100, "height_mm": 100, "weight_g": 200},
                    ]
                }
            )

            # One order with two independent shipments: SB-A (2 packs) and SB-B (1 pack)
            store.upsert_order(
                cp01.account_id,
                "CP-MULTI-1",
                {
                    "orderId": "CP-MULTI-1",
                    "status": "ACCEPT",
                    "shipments": [
                        {
                            "shipmentBoxId": "SB-A",
                            "status": "ACCEPT",
                            "orderItems": [{"vendorItemId": 1001, "externalVendorSkuCode": "SKU-A", "shippingCount": 2}],
                        },
                        {
                            "shipmentBoxId": "SB-B",
                            "status": "ACCEPT",
                            "orderItems": [{"vendorItemId": 1002, "externalVendorSkuCode": "SKU-B", "shippingCount": 1}],
                        },
                    ],
                },
                source_op="CP_LIST_ACCEPT",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )

            # 1) Cancel request ONLY on SB-A -> SB-A HELD, SB-B MUST stay PLANNED!
            store.upsert_order(
                cp01.account_id,
                "CP-MULTI-1",
                {
                    "orderId": "CP-MULTI-1",
                    "claims": [
                        {
                            "receiptId": 7001,
                            "receiptType": "CANCEL",
                            "receiptStatus": "RELEASE_STOP_UNCHECKED",
                            "returnItems": [{"shipmentBoxId": "SB-A", "vendorItemId": 1001, "cancelCount": 2}],
                        }
                    ],
                },
                source_op="CP_CLAIM_CANCEL",
                source_observed_at_utc="2026-12-17T01:10:00Z",
            )
            plans1 = {
                pl.delivery_key: pl
                for pl in plan_deliveries_for_orders(
                    account_code="CP01",
                    channel_prefix="CP",
                    orders=store.extract_orders_readonly(account_id=cp01.account_id),
                    master_repo=master_repo,
                    contract_id=contract_id,
                )
            }
            self.assertEqual(plans1["SB-A"].status, "HELD")
            self.assertEqual(plans1["SB-B"].status, "PLANNED")

            # 2) Full cancel confirmed on SB-A -> SB-A EXCLUDED (NOT PLANNED!), SB-B stays PLANNED!
            store.upsert_order(
                cp01.account_id,
                "CP-MULTI-1",
                {
                    "orderId": "CP-MULTI-1",
                    "claims": [
                        {
                            "receiptId": 7001,
                            "receiptType": "CANCEL",
                            "receiptStatus": "RETURNS_COMPLETED",
                            "returnItems": [{"shipmentBoxId": "SB-A", "vendorItemId": 1001, "cancelCount": 2}],
                        }
                    ],
                },
                source_op="CP_CLAIM_CANCEL",
                source_observed_at_utc="2026-12-17T01:20:00Z",
            )
            plans2 = {
                pl.delivery_key: pl
                for pl in plan_deliveries_for_orders(
                    account_code="CP01",
                    channel_prefix="CP",
                    orders=store.extract_orders_readonly(account_id=cp01.account_id),
                    master_repo=master_repo,
                    contract_id=contract_id,
                )
            }
            self.assertEqual(plans2["SB-A"].status, "EXCLUDED")
            self.assertEqual(plans2["SB-B"].status, "PLANNED")

            # 3) Partial cancel confirmed (3 -> cancel 1 -> effective qty 2) + unverified cancel qty -> HELD
            store.upsert_order(
                cp01.account_id,
                "CP-PARTIAL-1",
                {
                    "orderId": "CP-PARTIAL-1",
                    "status": "ACCEPT",
                    "shipments": [
                        {
                            "shipmentBoxId": "SB-P1",
                            "status": "ACCEPT",
                            "orderItems": [{"vendorItemId": 2001, "externalVendorSkuCode": "SKU-A", "shippingCount": 3}],
                        },
                        {
                            "shipmentBoxId": "SB-P2",
                            "status": "ACCEPT",
                            "orderItems": [{"vendorItemId": 2002, "externalVendorSkuCode": "SKU-B", "shippingCount": 2}],
                        },
                    ],
                    "claims": [
                        {
                            "receiptId": 8001,
                            "receiptType": "CANCEL",
                            "receiptStatus": "RETURNS_COMPLETED",
                            "returnItems": [{"shipmentBoxId": "SB-P1", "vendorItemId": 2001, "cancelCount": 1}],
                        },
                        {
                            "receiptId": 8002,
                            "receiptType": "CANCEL",
                            "receiptStatus": "RETURNS_COMPLETED",
                            "returnItems": [{"shipmentBoxId": "SB-P2", "vendorItemId": 2002}],  # missing cancelCount
                        },
                    ],
                },
                source_op="CP_LIST_ACCEPT",
                source_observed_at_utc="2026-12-17T01:30:00Z",
            )
            plans3 = {
                pl.delivery_key: pl
                for pl in plan_deliveries_for_orders(
                    account_code="CP01",
                    channel_prefix="CP",
                    orders=store.extract_orders_readonly(account_id=cp01.account_id),
                    master_repo=master_repo,
                    contract_id=contract_id,
                )
            }
            self.assertEqual(plans3["SB-P1"].status, "PLANNED")
            self.assertIsNotNone(plans3["SB-P1"].plan)
            total_qty_p1 = sum(
                r.pack_qty * r.count for r in plans3["SB-P1"].plan.runs
            )
            self.assertEqual(total_qty_p1, 2)
            self.assertEqual(plans3["SB-P2"].status, "HELD")
            self.assertIn("CLAIM_QTY_UNVERIFIED", plans3["SB-P2"].hold_reason or "")

            # 4) Subsequent order-detail sync brings shippingCount=3, cancelCount=1 alongside existing claim cancelCount=1
            # MUST still compute 2 packs (NEVER double-deduct to 1 pack!)
            store.upsert_order(
                cp01.account_id,
                "CP-PARTIAL-1",
                {
                    "orderId": "CP-PARTIAL-1",
                    "status": "ACCEPT",
                    "shipments": [
                        {
                            "shipmentBoxId": "SB-P1",
                            "status": "ACCEPT",
                            "orderItems": [
                                {
                                    "vendorItemId": 2001,
                                    "externalVendorSkuCode": "SKU-A",
                                    "shippingCount": 3,
                                    "cancelCount": 1,
                                }
                            ],
                        },
                    ],
                },
                source_op="CP_LIST_ACCEPT",
                source_observed_at_utc="2026-12-17T01:40:00Z",
            )
            plans4 = {
                pl.delivery_key: pl
                for pl in plan_deliveries_for_orders(
                    account_code="CP01",
                    channel_prefix="CP",
                    orders=store.extract_orders_readonly(account_id=cp01.account_id),
                    master_repo=master_repo,
                    contract_id=contract_id,
                )
            }
            self.assertEqual(plans4["SB-P1"].status, "PLANNED")
            total_qty_p1_after = sum(
                r.pack_qty * r.count for r in plans4["SB-P1"].plan.runs
            )
            self.assertEqual(total_qty_p1_after, 2)

    def test_r12_f05_naver_duplicate_latest_observed_status_wins(self) -> None:
        """R12-F05: When canonical row (01:00 PAYED) and legacy nested `content` row (02:00 CANCELED) share a productOrderId, the newer CANCELED status MUST win."""
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.cli import _build_default_master_repo

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("NV", "Naver")
            nv01 = alloc.register_account("NV", "네이버01")

            master_repo, contract_id = _build_default_master_repo(
                {
                    "products": [
                        {"code": "SKU-1", "item_id": 1, "item_name": "상품1", "width_mm": 100, "depth_mm": 100, "height_mm": 100, "weight_g": 200},
                    ]
                }
            )

            # Canonical row observed at 01:00 UTC -> PAYED
            store.upsert_order(
                nv01.account_id,
                "NV-ORD-100",
                {
                    "orderId": "NV-ORD-100",
                    "status": "PAYED",
                    "productOrders": [
                        {
                            "productOrderId": "NV-PO-100",
                            "productOrderStatus": "PAYED",
                            "optionManageCode": "SKU-1",
                            "quantity": 1,
                        }
                    ],
                },
                source_op="NV_CHANGED",
                source_observed_at_utc="2026-12-17T01:00:00Z",
                order_status="PAYED",
            )
            # Legacy nested `content` row observed LATER at 02:00 UTC -> CANCELED
            store.upsert_order(
                nv01.account_id,
                "NV-PO-100",
                {
                    "productOrderId": "NV-PO-100",
                    "content": {
                        "order": {"orderId": "NV-ORD-100"},
                        "productOrder": {
                            "productOrderId": "NV-PO-100",
                            "productOrderStatus": "CANCELED",
                            "optionManageCode": "SKU-1",
                            "quantity": 1,
                        },
                    },
                },
                source_op="NV_CONDITIONAL",
                source_observed_at_utc="2026-12-17T02:00:00Z",
                order_status="CANCELED",
            )

            plans = plan_deliveries_for_orders(
                account_code="NV01",
                channel_prefix="NV",
                orders=store.extract_orders_readonly(account_id=nv01.account_id),
                master_repo=master_repo,
                contract_id=contract_id,
            )
            self.assertEqual(len(plans), 1)
            self.assertEqual(plans[0].delivery_key, "NV-PO-100")
            self.assertEqual(plans[0].status, "EXCLUDED")

    def test_hanjin_export_nested_coupang_and_naver_receivers(self) -> None:
        """Hanjin export MUST extract nested Coupang `shipments[].receiver` and Naver `productOrders[].shippingAddress` with safe-number priority."""
        from datetime import date
        from logistics_core.practical_core.close_service import CloseService, ConfirmAttemptResult
        from logistics_core.identifiers import WorkKind
        from logistics_core.practical_core.hanjin_export import build_hanjin_rows
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.cli import _build_default_master_repo

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            cp01 = alloc.register_account("CP", "쿠팡01")
            nv01 = alloc.register_account("NV", "네이버01")

            master_repo, contract_id = _build_default_master_repo(
                {
                    "products": [
                        {"code": "SKU-1", "item_id": 1, "item_name": "상품1", "width_mm": 100, "depth_mm": 100, "height_mm": 100, "weight_g": 200},
                    ]
                }
            )

            # Nested Coupang shipment receiver (no top-level receiverName/receiverAddress!)
            store.upsert_order(
                cp01.account_id,
                "CP-NEST-1",
                {
                    "orderId": "CP-NEST-1",
                    "status": "ACCEPT",
                    "shipments": [
                        {
                            "shipmentBoxId": "SB-NEST-1",
                            "status": "ACCEPT",
                            "receiver": {
                                "name": "김쿠팡",
                                "safeNumber": "0502-1111-2222",
                                "receiverNumber": "010-9999-8888",
                                "postCode": "50612",
                                "addr1": "경남 양산시 동면",
                                "addr2": "101동 202호",
                            },
                            "orderItems": [{"externalVendorSkuCode": "SKU-1", "shippingCount": 1}],
                        }
                    ],
                },
                source_op="CP_LIST_ACCEPT",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )

            # Nested Naver productOrder shippingAddress (no top-level receiverName/receiverAddress!)
            store.upsert_order(
                nv01.account_id,
                "NV-NEST-1",
                {
                    "orderId": "NV-NEST-1",
                    "status": "PAYED",
                    "productOrders": [
                        {
                            "productOrderId": "PO-NEST-1",
                            "productOrderStatus": "PAYED",
                            "optionManageCode": "SKU-1",
                            "quantity": 1,
                            "shippingAddress": {
                                "name": "이네이버",
                                "tel1": "0507-3333-4444",
                                "tel2": "010-7777-6666",
                                "zipCode": "06236",
                                "baseAddress": "서울 강남구 테헤란로",
                                "detailedAddress": "505호",
                            },
                        }
                    ],
                },
                source_op="NV_CONDITIONAL",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )

            cs = CloseService(db, alloc)
            cp_plans = plan_deliveries_for_orders(
                account_code="CP01", channel_prefix="CP",
                orders=store.extract_orders_readonly(account_id=cp01.account_id),
                master_repo=master_repo, contract_id=contract_id,
            )
            cp_out = cs.execute_close(
                "CP01", date(2026, 12, 17), WorkKind.P, cp_plans,
                confirm_fn=lambda dk, oid: ConfirmAttemptResult(outcome="CONFIRMED"),
            )
            _, cp_rows = build_hanjin_rows(db, cp_out.run.run_id)
            self.assertEqual(len(cp_rows), 1)
            self.assertEqual(cp_rows[0]["receiver_name"], "김쿠팡")
            self.assertEqual(cp_rows[0]["receiver_tel"], "0502-1111-2222")
            self.assertEqual(cp_rows[0]["receiver_postcode"], "50612")
            self.assertEqual(cp_rows[0]["receiver_address"], "경남 양산시 동면 101동 202호")

            nv_plans = plan_deliveries_for_orders(
                account_code="NV01", channel_prefix="NV",
                orders=store.extract_orders_readonly(account_id=nv01.account_id),
                master_repo=master_repo, contract_id=contract_id,
            )
            nv_out = cs.execute_close(
                "NV01", date(2026, 12, 17), WorkKind.P, nv_plans,
                confirm_fn=lambda dk, oid: ConfirmAttemptResult(outcome="CONFIRMED"),
            )
            _, nv_rows = build_hanjin_rows(db, nv_out.run.run_id)
            self.assertEqual(len(nv_rows), 1)
            self.assertEqual(nv_rows[0]["receiver_name"], "이네이버")
            self.assertEqual(nv_rows[0]["receiver_tel"], "0507-3333-4444")
            self.assertEqual(nv_rows[0]["receiver_postcode"], "06236")
            self.assertEqual(nv_rows[0]["receiver_address"], "서울 강남구 테헤란로 505호")

    def test_hanjin_file_upload_xlsx_csv_and_registered_overwrite_guard(self) -> None:
        """Staff UI imports real .xlsx/.csv Hanjin files with pre-register counts and blocks overwriting already-registered tracking numbers."""
        import base64
        import io
        import urllib.request
        import zipfile
        from datetime import date
        from logistics_core.practical_core.close_service import CloseService, ConfirmAttemptResult
        from logistics_core.identifiers import WorkKind
        from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult, InvoiceService
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.staff_ui import DASHBOARD_HTML, StaffAppServer, StaffWorkflowController, WorkLogger
        from logistics_core.practical_core.cli import _build_default_master_repo

        self.assertIn("결과 파일 가져오기", DASHBOARD_HTML)
        self.assertIn("hanjinFileInput", DASHBOARD_HTML)

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")

            master_repo, contract_id = _build_default_master_repo(
                {"products": [{"code": "SKU-1", "item_id": 1, "item_name": "상품1", "width_mm": 100, "depth_mm": 100, "height_mm": 100, "weight_g": 200}]}
            )
            store.upsert_order(
                cp01.account_id,
                "CP-INV-1",
                {
                    "orderId": "CP-INV-1",
                    "status": "ACCEPT",
                    "shipments": [
                        {"shipmentBoxId": "SB-INV-1", "status": "ACCEPT", "orderItems": [{"externalVendorSkuCode": "SKU-1", "shippingCount": 1}]}
                    ],
                },
                source_op="CP_LIST_ACCEPT",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )
            cs = CloseService(db, alloc)
            plans = plan_deliveries_for_orders(
                account_code="CP01", channel_prefix="CP",
                orders=store.extract_orders_readonly(account_id=cp01.account_id),
                master_repo=master_repo, contract_id=contract_id,
            )
            close_out = cs.execute_close(
                "CP01", date(2026, 12, 17), WorkKind.P, plans,
                confirm_fn=lambda dk, oid: ConfirmAttemptResult(outcome="CONFIRMED"),
            )
            run_id = close_out.run.run_id

            # Build a minimal valid .xlsx Hanjin result file in memory
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr(
                    "xl/worksheets/sheet1.xml",
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                    '<row r="1"><c r="A1" t="inlineStr"><is><t>run_id</t></is></c>'
                    '<c r="B1" t="inlineStr"><is><t>revision_no</t></is></c>'
                    '<c r="C1" t="inlineStr"><is><t>배송번호</t></is></c>'
                    '<c r="D1" t="inlineStr"><is><t>박스순번</t></is></c>'
                    '<c r="E1" t="inlineStr"><is><t>운송장번호</t></is></c></row>'
                    f'<row r="2"><c r="A2"><v>{run_id}</v></c><c r="B2"><v>1</v></c>'
                    '<c r="C2" t="inlineStr"><is><t>SB-INV-1</t></is></c>'
                    '<c r="D2"><v>1</v></c><c r="E2" t="inlineStr"><is><t>450000000001</t></is></c></row>'
                    '</sheetData></worksheet>',
                )
            xlsx_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

            wf = StaffWorkflowController(db, WorkLogger())
            srv = StaffAppServer(db, WorkLogger(), host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                req = urllib.request.Request(
                    f"{url}/api/actions/import_hanjin",
                    data=json.dumps({"run_id": run_id, "filename": "hanjin_result.xlsx", "file_base64": xlsx_b64}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(res["status"], "IMPORTED")
                self.assertEqual(res["matched_boxes"], 1)
                self.assertEqual(res["ready_count"], 1)
                self.assertEqual(res["incomplete_count"], 0)
                self.assertEqual(res["duplicate_count"], 0)

                # Register invoice -> 450000000001 finalized
                inv_svc = InvoiceService(db, alloc)
                reg = inv_svc.register_invoices_for_run(
                    "CP01", date(2026, 12, 17), run_id,
                    register_fn=lambda dk, oid, trk: InvoiceRegisterAttemptResult(outcome="REGISTERED"),
                )
                self.assertEqual(reg.registered_count, 1)

                # Re-importing a CSV with a DIFFERENT tracking number 450000000002 MUST be rejected and NOT overwrite!
                bad_csv = f"run_id,revision_no,delivery_key,box_seq,tracking_no\n{run_id},1,SB-INV-1,1,450000000002\n".encode("utf-8-sig")
                req2 = urllib.request.Request(
                    f"{url}/api/actions/import_hanjin",
                    data=json.dumps(
                        {"run_id": run_id, "filename": "wrong_result.csv", "file_base64": base64.b64encode(bad_csv).decode("ascii")}
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req2) as resp2:
                    res2 = json.loads(resp2.read().decode("utf-8"))
                self.assertEqual(res2["status"], "REJECTED")
                self.assertEqual(res2["matched_boxes"], 0)
                self.assertEqual(res2["locked_count"], 1)
                self.assertEqual(res2["rejected_rows"][0]["reason"], "ALREADY_REGISTERED_LOCKED")

                # Verify DB box_invoices STILL holds 450000000001 (integrity preserved!)
                with db.read_connection() as conn:
                    trk_row = conn.execute("SELECT tracking_no FROM box_invoices WHERE run_id = ? AND is_active = 1", (run_id,)).fetchone()
                self.assertEqual(trk_row["tracking_no"], "450000000001")
            finally:
                srv.stop()


    def test_real_hanjin_xlsx_upload_and_26col_result_roundtrip_and_ready_count(self) -> None:
        """Real Hanjin `출력용` 16-col .xlsx export -> 26-col `출력자료등록` .xlsx import via `출고번호` + exact ready_count."""
        import base64
        import io
        import urllib.request
        from datetime import date
        from logistics_core.identifiers import WorkKind
        from logistics_core.practical_core.cli import _build_default_master_repo
        from logistics_core.practical_core.close_service import CloseService, ConfirmAttemptResult
        from logistics_core.practical_core.hanjin_export import (
            HANJIN_XLSX_COLUMNS,
            HANJIN_XLSX_SHEET_NAME,
            _build_xlsx_workbook_bytes,
            format_hanjin_outbound_key,
        )
        from logistics_core.practical_core.invoice_service import (
            InvoiceRegisterAttemptResult,
            InvoiceService,
            parse_hanjin_result_file_bytes,
        )
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.packing_service import plan_deliveries_for_orders
        from logistics_core.practical_core.staff_ui import DASHBOARD_HTML, StaffAppServer, StaffWorkflowController, WorkLogger

        self.assertIn("/api/actions/hanjin_xlsx", DASHBOARD_HTML)

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")

            master_repo, contract_id = _build_default_master_repo(
                {"products": [{"code": "SKU-1", "item_id": 1, "name": "테스트상품1", "weight_g": 200}]}
            )
            for suffix, name, memo in (("A", "김가나", "문 앞에 놓아주세요"), ("B", "이다라", "경비실"), ("C", "박마바", "부재시 연락")):
                store.upsert_order(
                    cp01.account_id,
                    f"CP-ORD-{suffix}",
                    {
                        "orderId": f"CP-ORD-{suffix}",
                        "status": "ACCEPT",
                        "shipments": [
                            {
                                "shipmentBoxId": f"SB-{suffix}",
                                "status": "ACCEPT",
                                "parcelPrintMessage": memo,
                                "receiver": {
                                    "name": name,
                                    "safeNumber": f"0502-0000-000{ord(suffix) - 64}",
                                    "receiverNumber": "010-9999-9999",
                                    "postCode": "50638",
                                    "addr1": "경남 양산시 동면",
                                    "addr2": f"10{ord(suffix) - 64}호",
                                },
                                "orderItems": [{"externalVendorSkuCode": "SKU-1", "shippingCount": 1}],
                            }
                        ],
                    },
                    source_op="CP_LIST_ACCEPT",
                    source_observed_at_utc="2026-12-18T01:00:00Z",
                )

            cs = CloseService(db, alloc)
            plans = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=store.extract_orders_readonly(account_id=cp01.account_id),
                master_repo=master_repo,
                contract_id=contract_id,
            )
            close_out = cs.execute_close(
                "CP01",
                date(2026, 12, 18),
                WorkKind.P,
                plans,
                confirm_fn=lambda dk, oid: ConfirmAttemptResult(outcome="CONFIRMED"),
            )
            run_id = close_out.run.run_id

            wf = StaffWorkflowController(db, WorkLogger())
            srv = StaffAppServer(db, WorkLogger(), host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                # 1. Download real Hanjin upload .xlsx
                with urllib.request.urlopen(f"{url}/api/actions/hanjin_xlsx?run_id={run_id}") as resp:
                    xlsx_bytes = resp.read()
                    self.assertIn("spreadsheetml", resp.headers.get("Content-Type", ""))

                # Verify with openpyxl if available AND with zero-dep parser
                parsed_upload = parse_hanjin_result_file_bytes("hanjin.xlsx", xlsx_bytes)
                self.assertEqual(len(parsed_upload), 3)
                row_a = next(r for r in parsed_upload if r.get("수취인") == "김가나")
                self.assertEqual(row_a["받는사람 전화번호"], "0502-0000-0001")
                self.assertEqual(row_a["수량"], "1")
                self.assertEqual(row_a["신용구분"], "신용")
                self.assertIn(row_a["운임"], {"S", "A", "B", "C", "D", "E"})
                self.assertEqual(row_a["특기사항"], "문 앞에 놓아주세요")
                self.assertEqual(row_a["메모1"], "문 앞에 놓아주세요")
                self.assertRegex(row_a["outbound_key"], rf"^R{run_id}-V1-X\d+$")
                self.assertLessEqual(len(row_a["outbound_key"]), 15)
                ob_by_name = {r["수취인"]: r["outbound_key"] for r in parsed_upload}

                try:
                    import openpyxl  # optional in test env
                    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
                    self.assertEqual(wb.sheetnames, [HANJIN_XLSX_SHEET_NAME])
                    ws = wb[HANJIN_XLSX_SHEET_NAME]
                    hdrs = tuple(ws.cell(1, c).value for c in range(1, len(HANJIN_XLSX_COLUMNS) + 1))
                    self.assertEqual(hdrs, HANJIN_XLSX_COLUMNS)
                    self.assertEqual(ws.cell(1, 1).fill.fgColor.rgb, "FFFFFFCC")
                    self.assertEqual(ws.cell(2, 7).value, 1)
                except ImportError:
                    pass

                # 2. Import initial result for A & B via 26-column real Hanjin result Excel (`출고번호` + `운송장번호`)
                result_headers = (
                    "순번", "도서", "운송장번호", "보내시는 분", "보내시는 분 전화",
                    "보내는분담당자", "보내는분담당자HP", "보내는분우편번호", "보내는분총주소",
                    "받으시는 분", "받으시는 분 전화", "받는분담당자", "받는분핸드폰",
                    "받는분우편번호", "받는분총주소", "수량", "품목명", "운임Type", "지불조건",
                    "출고번호", "특기사항", "메모1", "메모2", "메모3", "메모4", "lbl.HUB코드",
                )
                first_result_xlsx = _build_xlsx_workbook_bytes(
                    "sheet1",
                    result_headers,
                    [
                        {
                            "순번": 1, "운송장번호": "450000000001", "받으시는 분": "김가나",
                            "수량": 1, "운임Type": "A", "지불조건": "신용",
                            "출고번호": ob_by_name["김가나"],
                        },
                        {
                            "순번": 2, "운송장번호": "450000000002", "받으시는 분": "이다라",
                            "수량": 1, "운임Type": "A", "지불조건": "신용",
                            "출고번호": ob_by_name["이다라"],
                        },
                    ],
                )
                req1 = urllib.request.Request(
                    f"{url}/api/actions/import_hanjin",
                    data=json.dumps({
                        "run_id": run_id,
                        "filename": "출력자료등록_20261218_100000.xlsx",
                        "file_base64": base64.b64encode(first_result_xlsx).decode("ascii"),
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req1) as r1:
                    d1 = json.loads(r1.read().decode("utf-8"))
                self.assertEqual(d1["status"], "IMPORTED")
                self.assertEqual(d1["matched_boxes"], 2)
                self.assertEqual(d1["ready_count"], 2)
                self.assertEqual(d1["incomplete_count"], 1)  # C missing

                # Register A -> REGISTERED, B -> UNKNOWN
                inv_svc = InvoiceService(db, alloc)
                inv_svc.register_invoices_for_run(
                    "CP01",
                    date(2026, 12, 18),
                    run_id,
                    register_fn=lambda dk, oid, trk: InvoiceRegisterAttemptResult(
                        outcome="REGISTERED" if dk == "SB-A" else "UNKNOWN"
                    ),
                )

                # 3. Re-import 26-col result with A (different), B (different), C (new)
                second_result_xlsx = _build_xlsx_workbook_bytes(
                    "sheet1",
                    result_headers,
                    [
                        {"순번": 1, "운송장번호": "450000000011", "출고번호": format_hanjin_outbound_key(run_id, 1, "SB-A", 1)},
                        {"순번": 2, "운송장번호": "450000000012", "출고번호": format_hanjin_outbound_key(run_id, 1, "SB-B", 1)},
                        {"순번": 3, "운송장번호": "450000000003", "출고번호": format_hanjin_outbound_key(run_id, 1, "SB-C", 1)},
                    ],
                )
                req2 = urllib.request.Request(
                    f"{url}/api/actions/import_hanjin",
                    data=json.dumps({
                        "run_id": run_id,
                        "filename": "출력자료등록_20261218_100500.xlsx",
                        "file_base64": base64.b64encode(second_result_xlsx).decode("ascii"),
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req2) as r2:
                    d2 = json.loads(r2.read().decode("utf-8"))
                self.assertEqual(d2["status"], "PARTIAL")
                self.assertEqual(d2["matched_boxes"], 1)
                self.assertEqual(d2["locked_count"], 2)
                # CRITICAL: ready_count must be 1 (ONLY C), excluding already-registered A and pending-reconcile B!
                self.assertEqual(d2["ready_count"], 1)
                self.assertEqual(d2["ready_delivery_keys"], ["SB-C"])
                self.assertEqual(d2["incomplete_count"], 0)
            finally:
                srv.stop()



    def test_coupang_created_at_lookback_floor_prevents_stale_accept_orders(self) -> None:
        """Coupang _resolve_cp_date_from must keep at least lookback_days so earlier-created orders shipped later are refreshed."""
        from datetime import date
        from logistics_core.practical_core.channel_adapters import CoupangChannelAdapter, CoupangCredentials

        adapter = CoupangChannelAdapter("CP01", CoupangCredentials("V1", "AK", "SK"))
        # Checkpoint is yesterday (2026-12-17), work_date is 2026-12-18, lookback_days=3 -> must still cover 2026-12-15 (incl. 12-16)
        d_from = adapter._resolve_cp_date_from(
            date(2026, 12, 18),
            checkpoint_iso="2026-12-17T16:00:00+09:00",
            default_lookback_days=3,
        )
        self.assertEqual(d_from, date(2026, 12, 15))
        # Older checkpoint (e.g. 5 days ago) must still be respected (not truncated forward)
        d_from_old = adapter._resolve_cp_date_from(
            date(2026, 12, 18),
            checkpoint_iso="2026-12-13T10:00:00+09:00",
            default_lookback_days=3,
        )
        self.assertEqual(d_from_old, date(2026, 12, 13))
        # 150-day idle checkpoint MUST be capped at MAX_LOOKBACK_DAYS (10 days) for both Coupang and Naver
        d_from_150 = adapter._resolve_cp_date_from(
            date(2026, 12, 18),
            checkpoint_iso="2026-07-21T10:00:00+09:00",
            default_lookback_days=3,
        )
        self.assertEqual(d_from_150, date(2026, 12, 8))
        from datetime import datetime
        from logistics_core.practical_core.channel_adapters import KST, NaverChannelAdapter, NaverCredentials
        nv = NaverChannelAdapter("NV01", NaverCredentials("CID", "CSEC"))
        nv_s, nv_e = nv._resolve_nv_window(
            date(2026, 12, 18),
            checkpoint_iso="2026-07-21T10:00:00+09:00",
            cutoff_kst=datetime(2026, 12, 18, 11, 0, 0, tzinfo=KST),
            default_lookback_days=10,
        )
        self.assertEqual((nv_e - nv_s).days, 10)


    def test_r12_v15_pinned_natural_sort_2sheet_checklist_xlsx_and_today_dashboard(self) -> None:
        """v15: 2-sheet (포장작업/완박스) pinned-row natural-sort .xlsx checklist (NO close deduction) + Today dashboard."""
        import io
        import urllib.request
        import warnings
        from logistics_core.practical_core.checklist import (
            ChecklistRoundDelta,
            build_checklist_xlsx_bytes,
            build_pinned_checklist_matrices,
            natural_sort_key,
        )
        from logistics_core.practical_core.cli import ConfigProductMasterRepo
        from logistics_core.practical_core.close_service import ConfirmAttemptResult
        from logistics_core.practical_core.staff_ui import (
            DASHBOARD_HTML,
            StaffAppServer,
            StaffWorkflowController,
            WorkLogger,
        )
        from logistics_core.product_master import CodeLookup, Component
        from logistics_core.product_packing import FreightContract, ItemPacking, PackSpec

        # 1) Natural sort ascending: A-1 < A-2 < A-10 < B-1
        codes = ["A-10", "B-1", "A-2", "A-1"]
        self.assertEqual(sorted(codes, key=natural_sort_key), ["A-1", "A-2", "A-10", "B-1"])

        # 2) Pinned-row ordering across Q1 -> Q2 (no re-sorting of Q1 rows; Q2 new items appended below in natural order)
        item_codes = {
            1: "A-1",
            2: "A-2",
            3: "A-3",
            10: "A-10",
            11: "A-11",
            21: "B-1",
            22: "B-2",
        }
        q1 = ChecklistRoundDelta(
            label="최초 09:49",
            deltas={
                (10, 4, "상품A10", False): 2,
                (2, 4, "상품A2", False): 1,
                (1, 8, "상품A1", False): 1,
                (1, 4, "상품A1", False): 3,
                (22, 12, "완박스B2", True): 2,
            },
        )
        q2 = ChecklistRoundDelta(
            label="수동 13:41",
            deltas={
                (10, 4, "상품A10", False): 1,   # existing Q1 row -> must stay pinned at index 3
                (11, 4, "상품A11", False): 2,   # new in Q2 -> appended after Q1 rows
                (3, 4, "상품A3", False): 1,     # new in Q2 -> natural-sorted before A-11, AFTER A-10!
                (21, 12, "완박스B1", True): 3,  # new in Q2 -> appended below B-2 in 완박스 sheet!
            },
        )
        packing_m, fullbox_m = build_pinned_checklist_matrices([q1, q2], item_code_map=item_codes)
        self.assertEqual(packing_m.sheet_name, "포장작업")
        self.assertEqual(fullbox_m.sheet_name, "완박스")
        # Q1 pinned: A-1(4팩), A-1(8팩), A-2(4팩), A-10(4팩); Q2 appended: A-3(4팩), A-11(4팩)
        self.assertEqual(
            [(r.item_code, r.pack_qty, r.round_deltas, r.final_total) for r in packing_m.rows],
            [
                ("A-1", 4, (3, 0), 3),
                ("A-1", 8, (1, 0), 1),
                ("A-2", 4, (1, 0), 1),
                ("A-10", 4, (2, 1), 3),
                ("A-3", 4, (0, 1), 1),
                ("A-11", 4, (0, 2), 2),
            ],
        )
        self.assertEqual(packing_m.round_totals, (7, 4))
        self.assertEqual(packing_m.grand_total, 11)
        # 완박스 sheet: FULL natural sort (NOT pinned) -> B-1 before B-2!
        self.assertEqual(
            [(r.item_code, r.round_deltas, r.final_total) for r in fullbox_m.rows],
            [
                ("B-1", (0, 3), 3),
                ("B-2", (2, 0), 2),
            ],
        )
        # Clean display name normalization (strip 1묶음 + N PACK -> '폴리글러브 N팩')
        from logistics_core.practical_core.checklist import format_checklist_display_name
        self.assertEqual(format_checklist_display_name("폴리글러브 1묶음 1PACK", 1, False), "폴리글러브 1팩")
        self.assertEqual(format_checklist_display_name("폴리글러브 1묶음 4PACK", 4, False), "폴리글러브 4팩")
        self.assertEqual(format_checklist_display_name("종이컵1", 12, True), "종이컵1박스")
        self.assertEqual(format_checklist_display_name("종이컵 1 12PACK", 12, True), "종이컵1박스")
        self.assertEqual(format_checklist_display_name("종이컵 1박스", 12, True), "종이컵1박스")
        self.assertEqual(format_checklist_display_name("위생백 101", 12, True), "위생백 1011박스")
        # Duplicate display_name merge on 완박스 (e.g. A-1 4팩x2=8팩 + A-2 8팩x1=8팩 -> single '상품a 1박스' row)
        dup_q1 = ChecklistRoundDelta(
            label="최초 09:00",
            deltas={
                (101, 8, "상품a 4팩 8PACK", True): 2,
                (102, 8, "상품a 8팩 8PACK", True): 3,
            },
        )
        _, dup_fb = build_pinned_checklist_matrices([dup_q1], item_code_map={101: "A-1", 102: "A-2"})
        self.assertEqual(len(dup_fb.rows), 1)
        self.assertEqual(dup_fb.rows[0].display_name, "상품a1박스")
        self.assertEqual(dup_fb.rows[0].final_total, 5)
        self.assertEqual(fullbox_m.grand_total, 5)

        xlsx_bytes, _, _ = build_checklist_xlsx_bytes(
            "2026-12-18", "CP01", [q1, q2], item_code_map=item_codes
        )
        self.assertTrue(xlsx_bytes.startswith(b"PK\x03\x04"))
        try:
            import openpyxl
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
            self.assertEqual(len(caught), 0, f"Unexpected openpyxl warnings: {[str(w.message) for w in caught]}")
            self.assertEqual(wb.sheetnames, ["포장작업", "완박스"])
            ws1 = wb["포장작업"]
            self.assertEqual(ws1["A1"].value, "택배 발송 품목 리스트")
            self.assertIn("업무일 2026-12-18", ws1["A2"].value)
            self.assertEqual([ws1.cell(4, c).value for c in range(1, 5)], ["품목명", "최초 09:49", "수동 13:41", "최종"])
            self.assertEqual(ws1["A5"].value, "상품A1 4팩")
            self.assertEqual(ws1["A6"].value, "상품A1 8팩")
            self.assertEqual(ws1["A8"].value, "상품A10 4팩")
            self.assertEqual(ws1["A9"].value, "상품A3 4팩")
            self.assertEqual(ws1["A10"].value, "상품A11 4팩")
            self.assertEqual(ws1["D5"].value, "=SUM(B5:C5)")
            self.assertEqual(ws1["A11"].value, "합계")
            # Ink-saving B&W: no background fills and 14pt base font
            self.assertEqual(ws1["A5"].font.size, 14)
            self.assertIsNone(ws1["A4"].fill.fill_type)
            self.assertIsNone(ws1["D5"].fill.fill_type)
            self.assertIsNone(ws1["A11"].fill.fill_type)
            self.assertEqual(wb["완박스"]["A5"].value, "완박스B11박스")
            self.assertEqual(ws1["B11"].value, "=SUM(B5:B10)")
            self.assertEqual(ws1["C11"].value, "=SUM(C5:C10)")
            self.assertEqual(ws1["D11"].value, "=SUM(D5:D10)")
            # Cached values check (data_only=True)
            wb_val = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
            self.assertEqual(wb_val["포장작업"]["D11"].value, 11)
            self.assertEqual(wb_val["완박스"]["D7"].value, 5)
        except ImportError:
            pass

        # 3) Live StaffAppServer HTTP check: /api/actions/checklist_xlsx & /api/overview today_summary & DASHBOARD_HTML
        self.assertIn("/api/actions/checklist_xlsx", DASHBOARD_HTML)
        self.assertIn("체크리스트 엑셀(.xlsx)", DASHBOARD_HTML)
        self.assertIn("오늘 출고 대기", DASHBOARD_HTML)
        self.assertIn("오늘 마감 완료", DASHBOARD_HTML)
        self.assertIn("송장 등록 대기", DASHBOARD_HTML)
        self.assertIn("확인 필요 (보류 · 미확정)", DASHBOARD_HTML)

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")
            contract = FreightContract(
                contract_id=1, carrier_code="HANJIN", deduction_mm=0,
                max_size_mm=1600, max_weight_g=20000, default_band_code="A",
                bands=(("A", 1000),),
            )
            spec1 = PackSpec(1, True, (200, 150, 100), 500, "상품A1", "상품A1", None, "표준박스")
            master_repo = ConfigProductMasterRepo(
                contract,
                (ItemPacking(1, None, 10, "상품A1", "상품A1", (spec1,), (), None, (200, 150, 100), 500, None, None),),
                {
                    "A-1": CodeLookup(
                        "A-1", "FOUND", 1, "상품A1",
                        (Component(1, "상품A1", "EA", 1, 1),),
                    )
                },
                item_codes={1: "A-1"},
            )
            w1 = alloc.allocate_work("CP01", date(2026, 12, 18), WorkKind.Q)
            store.upsert_order(
                cp01.account_id,
                "ORD-1",
                {
                    "orderId": "ORD-1",
                    "shipments": [{
                        "shipmentBoxId": "SB-1",
                        "status": "ACCEPT",
                        "receiver": {"name": "홍길동", "safeNumber": "0502-1111-2222", "addr1": "서울", "postCode": "01234"},
                        "orderItems": [{"externalVendorSkuCode": "A-1", "shippingCount": 2}],
                    }],
                },
                source_op="Q",
                work_id=w1.work_id,
            )
            with db.write_transaction() as conn:
                conn.execute("UPDATE work_executions SET status='SUCCESS' WHERE work_id=?", (w1.work_id,))

            wf = StaffWorkflowController(db, WorkLogger(), master_repo=master_repo, contract_id=1)
            srv = StaffAppServer(db, WorkLogger(), host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                with urllib.request.urlopen(f"{url}/api/overview?work_date=2026-12-18") as resp:
                    ov = json.loads(resp.read().decode("utf-8"))
                ts = ov["today_summary"]
                self.assertEqual(ts["work_date"], "2026-12-18")
                self.assertEqual(ts["open_deliveries"], 1)
                self.assertEqual(ts["open_boxes"], 1)
                self.assertEqual(ts["open_by_channel"]["CP"]["deliveries"], 1)
                self.assertEqual(ts["closed_deliveries"], 0)
                self.assertEqual(ts["held_deliveries"], 0)

                with urllib.request.urlopen(f"{url}/api/actions/checklist_xlsx?account_code=CP01&work_date=2026-12-18") as resp:
                    dl_bytes = resp.read()
                    self.assertIn("spreadsheetml", resp.headers.get("Content-Type", ""))
                    self.assertIn("checklist_2026-12-18_CP01.xlsx", resp.headers.get("Content-Disposition", ""))
                self.assertTrue(dl_bytes.startswith(b"PK\x03\x04"))

                # 4) Recovery Q collapse: Q_PARTIAL -> Q_SUCCESS must merge into 1 checklist column (not 2!)
                w_p = alloc.allocate_work("CP01", date(2026, 12, 18), WorkKind.Q)
                with db.write_transaction() as conn:
                    conn.execute("UPDATE work_executions SET status='PARTIAL' WHERE work_id=?", (w_p.work_id,))
                wf._capture_q_checklist_snapshot(
                    account_id=cp01.account_id, account_code="CP01", channel_prefix="CP",
                    work_date_iso="2026-12-18", work_id=w_p.work_id,
                )
                w_ok = alloc.allocate_work("CP01", date(2026, 12, 18), WorkKind.Q)
                store.upsert_order(
                    cp01.account_id, "ORD-2",
                    {
                        "orderId": "ORD-2",
                        "shipments": [{
                            "shipmentBoxId": "SB-2",
                            "status": "ACCEPT",
                            "receiver": {"name": "김철수", "safeNumber": "0502-3333-4444", "addr1": "부산", "postCode": "48000"},
                            "orderItems": [{"externalVendorSkuCode": "A-1", "shippingCount": 1}],
                        }],
                    },
                    source_op="Q",
                    work_id=w_ok.work_id,
                )
                with db.write_transaction() as conn:
                    conn.execute("UPDATE work_executions SET status='SUCCESS' WHERE work_id=?", (w_ok.work_id,))
                wf._capture_q_checklist_snapshot(
                    account_id=cp01.account_id, account_code="CP01", channel_prefix="CP",
                    work_date_iso="2026-12-18", work_id=w_ok.work_id,
                )
                _fn, _xb, summ = wf.export_checklist_xlsx_bytes("CP01", work_date="2026-12-18")
                self.assertEqual(summ["round_count"], 1)
                self.assertEqual(summ["total_boxes"], 2)

                # 5) Naver /confirm response uses data.successProductOrderInfos (list of dicts)
                from logistics_core.practical_core.channel_adapters import RawHttpResponse, _parse_naver_mutation_response
                nv_confirm_raw = RawHttpResponse(
                    status=200,
                    headers={},
                    body=json.dumps({
                        "timestamp": "2026-12-18T12:59:21+09:00",
                        "data": {
                            "successProductOrderInfos": [{"productOrderId": "2026121869847301", "isReceiverAddressChanged": False}],
                            "failProductOrderInfos": [],
                        },
                    }).encode("utf-8"),
                )
                out_st, out_det = _parse_naver_mutation_response(
                    nv_confirm_raw, "2026121869847301", success_outcome="CONFIRMED", ok_detail="NV_CONFIRM_OK"
                )
                self.assertEqual(out_st, "CONFIRMED")
                self.assertEqual(out_det, "NV_CONFIRM_OK")
            finally:
                srv.stop()


    def test_combined_hanjin_export_and_import_routes_by_run_id(self) -> None:
        """Combined Hanjin .xlsx exports multiple Runs and combined result import routes each row to its Run."""
        import csv
        import io
        from logistics_core.practical_core.invoice_service import parse_hanjin_result_file_bytes

        with tempfile.TemporaryDirectory() as td:
            pdb = _create_legacy_products_db(
                Path(td) / "ProductsDB.db",
                [
                    (1, "SKU-A", "테스트상품A 풀네임", "약어A", "생활", "M1", "C", 10, 1, 100, 1, None, None),
                    (2, "SKU-B", "테스트상품B 풀네임", "약어B", "생활", "M2", "C", 1, 1, 1, 1, None, None),
                ],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(td) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            cp01 = alloc.register_account("CP", "쿠팡01")
            nv01 = alloc.register_account("NV", "네이버01")

            wd = date(2026, 12, 18)
            cp_doc = {
                "shipmentBoxId": 9001,
                "orderId": "CP-ORD-1",
                "status": "ACCEPT",
                "receiver": {"name": "홍길동", "safeNumber": "050-1111-2222", "addr1": "서울시 강남구", "addr2": "101호", "postCode": "06000"},
                "orderItems": [{"externalVendorSkuCode": "SKU-A", "sellerProductItemName": "테스트상품A", "shippingCount": 1}],
            }
            nv_doc = {
                "orderId": "NV-ORD-1",
                "productOrderId": "NV-DEL-1",
                "productOrderStatus": "PAYED",
                "productName": "테스트상품B",
                "quantity": 1,
                "sellerProductCode": "SKU-B",
                "shippingAddress": {"name": "김철수", "tel1": "010-3333-4444", "baseAddress": "부산시 해운대구", "detailedAddress": "202호", "zipCode": "48000"},
            }
            store.upsert_order(cp01.account_id, "CP-ORD-1", cp_doc, source_op="TEST", order_status="ACCEPT")
            store.upsert_order(nv01.account_id, "NV-ORD-1", nv_doc, source_op="TEST", order_status="PAYED")

            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1, export_dir=Path(td) / "exports")
            cp_planned = plan_deliveries_for_orders(
                account_code="CP01",
                channel_prefix="CP",
                orders=[{"external_order_id": "CP-ORD-1", "doc": cp_doc}],
                master_repo=repo,
                contract_id=1,
            )
            nv_planned = plan_deliveries_for_orders(
                account_code="NV01",
                channel_prefix="NV",
                orders=[{"external_order_id": "NV-ORD-1", "doc": nv_doc}],
                master_repo=repo,
                contract_id=1,
            )

            ok_confirm = lambda dkey, payload: ConfirmAttemptResult(outcome="CONFIRMED", detail="OK")
            out1 = wf.close_service.execute_close("CP01", wd, WorkKind.P, cp_planned, confirm_fn=ok_confirm)
            out2 = wf.close_service.execute_close("NV01", wd, WorkKind.P, nv_planned, confirm_fn=ok_confirm)
            self.assertIsNotNone(out1.run)
            self.assertIsNotNone(out2.run)
            rid1, rid2 = out1.run.run_id, out2.run.run_id

            # Auto-discovery (run_ids=None -> finds all unshipped Runs for wd)
            fname, xlsx_bytes, row_cnt, inc_ids = wf.export_combined_hanjin_xlsx_bytes(None, work_date=wd)
            self.assertEqual(row_cnt, 2)
            self.assertEqual(inc_ids, [rid1, rid2])
            self.assertIn(f"R{rid1}_R{rid2}", fname)

            parsed = parse_hanjin_result_file_bytes(fname, xlsx_bytes)
            self.assertEqual(len(parsed), 2)
            prod_names = [r.get("상품명") for r in parsed]
            self.assertIn("약어A 1팩", prod_names)
            self.assertIn("약어B1박스", prod_names)
            ob_keys = [r["outbound_key"] for r in parsed]
            self.assertTrue(any(k.startswith(f"R{rid1}-") for k in ob_keys))
            self.assertTrue(any(k.startswith(f"R{rid2}-") for k in ob_keys))

            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=["출고번호", "운송장번호"])
            w.writeheader()
            w.writerow({"출고번호": ob_keys[0], "운송장번호": "410011112222"})
            w.writerow({"출고번호": ob_keys[1], "운송장번호": "410033334444"})
            imp = wf.import_combined_hanjin_file_bytes("hanjin_combined_result.csv", buf.getvalue().encode("utf-8-sig"))
            self.assertEqual(imp["status"], "IMPORTED")
            self.assertEqual(imp["matched_boxes"], 2)
            self.assertEqual(imp["ready_count"], 2)
            self.assertEqual(imp["run_ids"], [rid1, rid2])

            # Test combined invoice registration across both CP01 & NV01 Runs
            from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult

            class _FakeAdapter:
                def make_invoice_register_fn(self):
                    return lambda dkey, invs, payload: InvoiceRegisterAttemptResult(outcome="REGISTERED", detail="OK")

            wf.adapters["CP01"] = _FakeAdapter()
            wf.adapters["NV01"] = _FakeAdapter()
            reg = wf.register_invoices_combined(None, work_date=wd)
            self.assertEqual(reg["status"], "SUCCESS", msg=repr(reg))
            self.assertEqual(reg["registered_count"], 2)
            self.assertEqual(reg["failed_count"], 0)
            self.assertEqual(reg["run_ids"], [rid1, rid2])

    def test_v15_f01_combined_hanjin_excludes_already_registered_deliveries(self) -> None:
        """V15-F01: Combined new-issue Hanjin export excludes INVOICE_REGISTERED deliveries; single-Run reprint keeps all."""
        import csv
        import io
        from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult, parse_hanjin_result_file_bytes

        with tempfile.TemporaryDirectory() as td:
            pdb = _create_legacy_products_db(
                Path(td) / "ProductsDB.db",
                [(1, "SKU-A", "상품A 풀네임", "약어A", "생활", "M1", "C", 10, 1, 100, 1, None, None)],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(td) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01")
            wd = date(2026, 12, 18)

            doc_a = {
                "shipmentBoxId": 10001, "orderId": "ORD-A", "status": "ACCEPT",
                "receiver": {"name": "배송A", "safeNumber": "050-1111-1111", "addr1": "서울", "addr2": "1", "postCode": "06000"},
                "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 1}],
            }
            doc_b = {
                "shipmentBoxId": 10002, "orderId": "ORD-B", "status": "ACCEPT",
                "receiver": {"name": "배송B", "safeNumber": "050-2222-2222", "addr1": "부산", "addr2": "2", "postCode": "48000"},
                "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": 1}],
            }
            store.upsert_order(cp01.account_id, "ORD-A", doc_a, source_op="TEST", order_status="ACCEPT")
            store.upsert_order(cp01.account_id, "ORD-B", doc_b, source_op="TEST", order_status="ACCEPT")

            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1, export_dir=Path(td) / "exports")
            planned = plan_deliveries_for_orders(
                account_code="CP01", channel_prefix="CP",
                orders=[{"external_order_id": "ORD-A", "doc": doc_a}, {"external_order_id": "ORD-B", "doc": doc_b}],
                master_repo=repo, contract_id=1,
            )
            out = wf.close_service.execute_close(
                "CP01", wd, WorkKind.P, planned,
                confirm_fn=lambda dkey, payload: ConfirmAttemptResult(outcome="CONFIRMED", detail="OK"),
            )
            rid = out.run.run_id
            fname, init_bytes, init_cnt, _ = wf.export_combined_hanjin_xlsx_bytes([rid], work_date=wd)
            self.assertEqual(init_cnt, 2)
            rows = parse_hanjin_result_file_bytes(fname, init_bytes)
            row_a = next(r for r in rows if r.get("수취인") == "배송A")

            # Import & register ONLY Delivery A
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=["출고번호", "운송장번호"])
            w.writeheader()
            w.writerow({"출고번호": row_a["outbound_key"], "운송장번호": "410099990001"})
            wf.import_combined_hanjin_file_bytes("only_a.csv", buf.getvalue().encode("utf-8-sig"))

            class _FakeAdapter:
                def make_invoice_register_fn(self):
                    return lambda dkey, invs, payload: InvoiceRegisterAttemptResult(outcome="REGISTERED", detail="OK")

            wf.adapters["CP01"] = _FakeAdapter()
            reg = wf.register_invoices("CP01", wd, rid)
            self.assertEqual(reg["registered_count"], 1)

            # Combined re-download MUST contain ONLY Delivery B (1 box), never already-registered Delivery A
            fname2, comb_bytes, comb_cnt, _ = wf.export_combined_hanjin_xlsx_bytes(None, work_date=wd)
            self.assertEqual(comb_cnt, 1)
            rows2 = parse_hanjin_result_file_bytes(fname2, comb_bytes)
            self.assertEqual([r.get("수취인") for r in rows2], ["배송B"])

            # Single-Run reprint still exports both boxes (2 rows)
            _fn_s, _bytes_s, single_cnt = wf.export_hanjin_xlsx_bytes(rid)
            self.assertEqual(single_cnt, 2)

    def test_v15_f02_checklist_xlsx_includes_missing_account_warning(self) -> None:
        """V15-F02: Checklist XLSX embeds incomplete-query warning for unqueried/failed accounts on both sheets."""
        import io
        import zipfile

        with tempfile.TemporaryDirectory() as td:
            pdb = _create_legacy_products_db(
                Path(td) / "ProductsDB.db",
                [(1, "SKU-A", "상품A", "약어A", "생활", "M1", "C", 10, 1, 100, 1, None, None)],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(td) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            alloc.register_account("CP", "쿠팡01")
            alloc.register_account("NV", "네이버01")

            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1)
            _fname, xlsx_bytes, summary = wf.export_checklist_xlsx_bytes("ALL", work_date=date(2026, 12, 18))
            self.assertTrue(summary["is_incomplete"])
            self.assertIn("CP01 (당일 미조회)", summary["failed_or_missing_accounts"])
            self.assertIn("NV01 (당일 미조회)", summary["failed_or_missing_accounts"])

            with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
                s1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
                s2 = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
            for sheet_xml in (s1, s2):
                self.assertIn("조회 불완전 경고", sheet_xml)
                self.assertIn("CP01 (당일 미조회)", sheet_xml)
                self.assertIn("NV01 (당일 미조회)", sheet_xml)


    def test_v15_15_preclose_snapshot_and_time_gap_preserve_distinct_checklist_rounds(self) -> None:
        """v15.15:
        1) Orders pulled during PRE_CLOSE (P/F) are saved as CHECKLIST_PRECLOSE_SNAPSHOT (마감 HH:MM)
           and never merged into a subsequent manual Q round (수동 HH:MM).
        2) Separate single-account Q rounds spaced >10 min apart are never forcibly merged into one column.
        """
        import io
        import zipfile
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as td:
            pdb = _create_legacy_products_db(
                Path(td) / "ProductsDB.db",
                [(1, "SKU-A", "상품A", "약어A", "생활", "M1", "C", 10, 1, 100, 1, None, None)],
            )
            repo = LegacyProductsDbRepo(pdb)
            db = OperationsDB(Path(td) / "ops.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            cp01 = alloc.register_account("CP", "쿠팡01")
            nv01 = alloc.register_account("NV", "네이버01")
            wd = date(2026, 12, 18)

            wf = StaffWorkflowController(db, WorkLogger(), master_repo=repo, contract_id=1)

            def _make_cp_order(oid: str, box_id: int, qty: int) -> dict:
                return {
                    "shipmentBoxId": box_id, "orderId": oid, "status": "ACCEPT",
                    "receiver": {"name": "고객", "safeNumber": "050-0000-0000", "addr1": "서울", "addr2": "1", "postCode": "06000"},
                    "orderItems": [{"externalVendorSkuCode": "SKU-A", "shippingCount": qty}],
                }

            def _set_work_ts(work_id: int, iso_utc: str, status: str = "SUCCESS") -> None:
                with db.write_transaction() as conn:
                    conn.execute(
                        "UPDATE work_executions SET status = ?, created_at_utc = ?, updated_at_utc = ? WHERE work_id = ?",
                        (status, iso_utc, iso_utc, work_id),
                    )

            # 1) Initial Q01 on CP01 & NV01 (within 1 min -> merged into single '최초' column: 2 boxes)
            w_cp_q1 = alloc.allocate_work("CP01", wd, WorkKind.Q)
            store.upsert_order(cp01.account_id, "CP-1", _make_cp_order("CP-1", 101, 1), source_op="Q", work_id=w_cp_q1.work_id)
            _set_work_ts(w_cp_q1.work_id, "2026-12-18T00:00:00Z")
            wf._capture_q_checklist_snapshot(
                account_id=cp01.account_id, account_code="CP01", channel_prefix="CP",
                work_date_iso=wd.isoformat(), work_id=w_cp_q1.work_id,
            )

            w_nv_q1 = alloc.allocate_work("NV01", wd, WorkKind.Q)
            store.upsert_order(nv01.account_id, "NV-1", {
                "orderId": "NV-1", "productOrderId": "PO-1", "productOrderStatus": "PAYED",
                "sellerProductCode": "SKU-A", "quantity": 1,
                "shippingAddress": {"name": "네이버고객", "tel1": "010-1111-1111", "baseAddress": "서울"},
            }, source_op="Q", work_id=w_nv_q1.work_id)
            _set_work_ts(w_nv_q1.work_id, "2026-12-18T00:01:00Z")
            wf._capture_q_checklist_snapshot(
                account_id=nv01.account_id, account_code="NV01", channel_prefix="NV",
                work_date_iso=wd.isoformat(), work_id=w_nv_q1.work_id,
            )

            # 2) Partial close P01 on CP01 pulls +1 box via PRE_CLOSE (+1h later)
            w_cp_p1 = alloc.allocate_work("CP01", wd, WorkKind.P)
            store.upsert_order(cp01.account_id, "CP-2", _make_cp_order("CP-2", 102, 1), source_op="PRE_CLOSE", work_id=w_cp_p1.work_id)
            _set_work_ts(w_cp_p1.work_id, "2026-12-18T01:00:00Z")
            wf._capture_preclose_checklist_snapshot(
                account_id=cp01.account_id, account_code="CP01", channel_prefix="CP",
                work_date_iso=wd.isoformat(), work_id=w_cp_p1.work_id,
            )

            # 3) Manual Q02 on CP01 (+2h later, +1 box) and NV01 (+3h later, +1 box -> >10 min gap, MUST NOT merge!)
            w_cp_q2 = alloc.allocate_work("CP01", wd, WorkKind.Q)
            store.upsert_order(cp01.account_id, "CP-3", _make_cp_order("CP-3", 103, 1), source_op="Q", work_id=w_cp_q2.work_id)
            _set_work_ts(w_cp_q2.work_id, "2026-12-18T02:00:00Z")
            wf._capture_q_checklist_snapshot(
                account_id=cp01.account_id, account_code="CP01", channel_prefix="CP",
                work_date_iso=wd.isoformat(), work_id=w_cp_q2.work_id,
            )

            w_nv_q2 = alloc.allocate_work("NV01", wd, WorkKind.Q)
            store.upsert_order(nv01.account_id, "NV-2", {
                "orderId": "NV-2", "productOrderId": "PO-2", "productOrderStatus": "PAYED",
                "sellerProductCode": "SKU-A", "quantity": 1,
                "shippingAddress": {"name": "네이버고객2", "tel1": "010-2222-2222", "baseAddress": "부산"},
            }, source_op="Q", work_id=w_nv_q2.work_id)
            _set_work_ts(w_nv_q2.work_id, "2026-12-18T03:00:00Z")
            wf._capture_q_checklist_snapshot(
                account_id=nv01.account_id, account_code="NV01", channel_prefix="NV",
                work_date_iso=wd.isoformat(), work_id=w_nv_q2.work_id,
            )

            _fname, xlsx_bytes, summary = wf.export_checklist_xlsx_bytes("ALL", work_date=wd)
            # Expect 4 distinct rounds: 최초 09:01 (2), 마감 10:00 (+1), 수동 11:00 (+1), 수동 12:00 (+1)
            self.assertEqual(summary["round_count"], 4)
            self.assertEqual(summary["total_boxes"], 5)
            with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
                s1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("최초 09:01", s1)
            self.assertIn("마감 10:00", s1)
            self.assertIn("수동 11:00", s1)
            self.assertIn("수동 12:00", s1)


    def test_v15_f04_preclose_detail_sync_qty_change_recorded_in_close_round(self) -> None:
        """V15-F04: Quantity change discovered during PRE_CLOSE detail refresh MUST be captured
        in the close round (마감 HH:MM), never leaking into the subsequent manual Q round.
        """
        import io
        import zipfile

        with tempfile.TemporaryDirectory() as td:
            pdb = _create_legacy_products_db(
                Path(td) / "ProductsDB.db",
                [(1, "SKU-D", "상세팩", "상세팩", "생활", "M1", "C", 1, 1, 100, 1, None, None)],
            )
            db = OperationsDB(Path(td) / "f04.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")
            wd = date(2026, 12, 18)

            phase = {"step": "Q1"}

            def _cp_sender(ex):
                if ex.method == "PATCH" and "acknowledgement" in ex.url:
                    return RawHttpResponse(status=200, body=b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":88001,"succeed":true},{"shipmentBoxId":88002,"succeed":true}]}}', headers={})
                if "/ordersheets/88001" in ex.url:
                    # Detail refresh during PRE_CLOSE reveals qty changed 2 -> 3
                    body = (
                        '{"code":200,"data":{"orderId":"98001","shipmentBoxId":88001,'
                        '"status":"ACCEPT","orderedAt":"2026-12-18T09:00:00+09:00",'
                        '"receiver":{"name":"김상세","safeNumber":"0502-1111-2222","addr1":"서울"},'
                        '"orderItems":[{"sequenceNo":1,"externalVendorSkuCode":"SKU-D","shippingCount":3}]}}'
                    ).encode("utf-8")
                    return RawHttpResponse(status=200, body=body, headers={})
                if "status=ACCEPT" in ex.url:
                    if phase["step"] == "Q1":
                        body = (
                            '{"code":200,"nextToken":"","data":[{"orderId":"98001","shipmentBoxId":88001,'
                            '"status":"ACCEPT","orderedAt":"2026-12-18T09:00:00+09:00",'
                            '"receiver":{"name":"김상세","safeNumber":"0502-1111-2222","addr1":"서울"},'
                            '"orderItems":[{"sequenceNo":1,"externalVendorSkuCode":"SKU-D","shippingCount":2}]}]}'
                        ).encode("utf-8")
                        return RawHttpResponse(status=200, body=body, headers={})
                    # During PRE_CLOSE list and subsequent Q2: list returns empty so PRE_CLOSE triggers detail fetch
                    return RawHttpResponse(status=200, body=b'{"code":200,"nextToken":"","data":[]}', headers={})
                return RawHttpResponse(status=200, body=b'{"code":200,"nextToken":"","data":[]}', headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=_cp_sender,
            )
            wf = StaffWorkflowController(
                db, WorkLogger(), adapters={"CP01": adapter}, master_repo=LegacyProductsDbRepo(pdb), contract_id=1
            )

            # 1) Q1: 2 packs
            r1 = wf.run_day_start_or_sync("CP01", wd, mode="DAY_START", cutoff_kst=datetime(2026, 12, 18, 9, 0, 0, tzinfo=KST))
            self.assertEqual(r1["status"], "SUCCESS")

            # 2) Partial close P1: list returns empty -> detail fetch runs and sees 3 packs (+1)
            phase["step"] = "P1"
            rp = wf.execute_close("CP01", wd, "P", cutoff_kst=datetime(2026, 12, 18, 10, 0, 0, tzinfo=KST))
            self.assertEqual(rp["confirmed_count"], 1)
            self.assertTrue(rp["checklist_snapshot_saved"])

            # 3) Subsequent manual Q2: no further changes
            phase["step"] = "Q2"
            r2 = wf.run_day_start_or_sync("CP01", wd, mode="Q", cutoff_kst=datetime(2026, 12, 18, 11, 0, 0, tzinfo=KST))
            self.assertEqual(r2["status"], "SUCCESS")

            # Checklist XLSX MUST have 2 rounds: 최초 (2) and 마감 (+1), total 3, and NO 수동 column!
            _fn, xlsx_bytes, summary = wf.export_checklist_xlsx_bytes("ALL", work_date=wd)
            self.assertEqual(summary["total_boxes"], 3)
            self.assertEqual(summary["round_count"], 2)
            with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
                s1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("최초 ", s1)
            self.assertIn("마감 ", s1)
            self.assertNotIn("수동 ", s1)
            self.assertNotIn("현재 ", s1)

    def test_v15_f05_preclose_snapshot_save_failure_emits_notice_and_reports_false(self) -> None:
        """V15-F05: Failure saving CHECKLIST_PRECLOSE_SNAPSHOT MUST NOT be silently swallowed.
        Close confirmation stays intact, checklist_snapshot_saved=False is reported, and IMPORTANT_NOTICE is emitted.
        """
        with tempfile.TemporaryDirectory() as td:
            pdb = _create_legacy_products_db(
                Path(td) / "ProductsDB.db",
                [(1, "SKU-E", "경고팩", "경고팩", "생활", "M1", "C", 1, 1, 100, 1, None, None)],
            )
            db = OperationsDB(Path(td) / "f05.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")
            wd = date(2026, 12, 18)

            def _cp_sender(ex):
                if ex.method == "PATCH" and "acknowledgement" in ex.url:
                    return RawHttpResponse(status=200, body=b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":88001,"succeed":true},{"shipmentBoxId":88002,"succeed":true}]}}', headers={})
                if "status=ACCEPT" in ex.url:
                    body = (
                        '{"code":200,"nextToken":"","data":[{"orderId":"98002","shipmentBoxId":88002,'
                        '"status":"ACCEPT","orderedAt":"2026-12-18T09:00:00+09:00",'
                        '"receiver":{"name":"김경고","safeNumber":"0502-3333-4444","addr1":"서울"},'
                        '"orderItems":[{"sequenceNo":1,"externalVendorSkuCode":"SKU-E","shippingCount":2}]}]}'
                    ).encode("utf-8")
                    return RawHttpResponse(status=200, body=body, headers={})
                return RawHttpResponse(status=200, body=b'{"code":200,"nextToken":"","data":[]}', headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=_cp_sender,
            )
            logger = WorkLogger()
            wf = StaffWorkflowController(
                db, logger, adapters={"CP01": adapter}, master_repo=LegacyProductsDbRepo(pdb), contract_id=1
            )
            orig_rec = wf.order_store.record_api_business_result

            def _fail_preclose_snap(account_id, op_name, *args, **kwargs):
                if op_name == "CHECKLIST_PRECLOSE_SNAPSHOT":
                    raise RuntimeError("SIMULATED_PRECLOSE_SNAP_FAIL")
                return orig_rec(account_id, op_name, *args, **kwargs)

            wf.order_store.record_api_business_result = _fail_preclose_snap  # type: ignore[method-assign]
            rp = wf.execute_close("CP01", wd, "P", cutoff_kst=datetime(2026, 12, 18, 10, 0, 0, tzinfo=KST))
            self.assertEqual(rp["confirmed_count"], 1)
            self.assertFalse(rp["checklist_snapshot_saved"])
            self.assertIn("SIMULATED_PRECLOSE_SNAP_FAIL", rp["checklist_snapshot_error"] or "")
            self.assertFalse(rp["pre_close_refresh"]["checklist_snapshot_saved"])
            notices = logger.important_notices()
            self.assertTrue(any("마감 회차 체크리스트 계산 결과 저장에 실패" in n.message_ko for n in notices))

if __name__ == "__main__":
    unittest.main()
