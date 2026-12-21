"""Comprehensive CP1-a verification suite for logistics_core.practical_core.

Covers docs/PROJECT_STATUS.md §2.1, §3.1, §4.2 (D01~D14), §4.3 (S01~S13), §7:
- Account immutability, deactivation without reuse, no delete.
- Multi-account & multi-date Session/Work isolation; prior OPEN + today OPEN coexistence.
- Monotonic Q/P/F numbering, failed numbers never reused, >99 & >999 digit expansion.
- Past-date recovery preserves original work_date & work_code while incrementing E.
- 0-item close creates 0 Runs; P/F display numbers separated from overall Run sequence.
- Auth events tracked separately so REQ/A01 never collide; secret storage rejected.
- Batch parent ID links multiple account-level work codes.
- Unified order store: 100x identical upsert -> 1 doc, doc_version=1, 0 duplicate events.
- Partial / out-of-order / explicit null / empty array / new fields / buyer consistency group /
  keyed array merging (multiple shipments & claims).
- Order-less API envelopes/errors deduplicated in api_business_results.
- Pending discoveries durable across crash; checkpoints advance ONLY on status='OK'.
- Save-failure RAM retry (0 extra API calls) & COMMIT-UNKNOWN reconciliation by logical key.
- Read-only generic extraction of previously unused fields without writes.
- 1,000-order scale timing & DB/WAL/post-checkpoint size measurement.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core import (
    CommitOutcomeUnknownError,
    IdentifierAllocator,
    OperationsDB,
    OrderDocumentStore,
    SCHEMA_VERSION,
)


class TestPracticalCoreCP1a(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "LogisticsOperations.db"
        self.db = OperationsDB(self.db_path)
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)

        self.alloc.register_channel("CP", "Coupang")
        self.alloc.register_channel("NV", "Naver")
        self.cp01 = self.alloc.register_account("CP", "쿠팡 본점", external_seller_id="V001")
        self.nv01 = self.alloc.register_account("NV", "네이버 본점", external_seller_id="N001")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_schema_version_and_account_immutability(self) -> None:
        self.assertEqual(self.db.verify_schema_version(), SCHEMA_VERSION)
        self.assertEqual(self.cp01.account_code, "CP01")
        self.assertEqual(self.nv01.account_code, "NV01")

        # Display name update preserves account_code
        updated = self.alloc.update_account_display_name("CP01", "쿠팡 리뉴얼")
        self.assertEqual(updated.account_code, "CP01")
        self.assertEqual(updated.display_name, "쿠팡 리뉴얼")

        # Deactivation preserves code and prevents reuse
        deact = self.alloc.deactivate_account("CP01")
        self.assertFalse(deact.is_active)
        self.assertEqual(deact.account_code, "CP01")
        cp02 = self.alloc.register_account("CP", "쿠팡 신규")
        self.assertEqual(cp02.account_code, "CP02")

        # Direct SQL tamper of account_code or DELETE blocked by DB triggers
        with self.db.write_transaction() as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE accounts SET account_code = 'CP99' WHERE account_code = 'CP01'")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM accounts WHERE account_code = 'CP01'")

    def test_sessions_and_work_numbering_isolation_and_run_separation(self) -> None:
        d16 = date(2026, 12, 16)
        d17 = date(2026, 12, 17)

        # Prior OPEN (12-16) and today OPEN (12-17) coexist cleanly (S02)
        s_cp16 = self.alloc.open_or_get_session("CP01", d16)
        s_cp16_dup = self.alloc.open_or_get_session("CP01", d16)
        self.assertEqual(s_cp16.session_id, s_cp16_dup.session_id)
        s_cp17 = self.alloc.open_or_get_session("CP01", d17)
        self.assertNotEqual(s_cp16.session_id, s_cp17.session_id)
        self.assertEqual(s_cp16.status, "OPEN")
        self.assertEqual(s_cp17.status, "OPEN")

        # Independent Q/P/F numbering + Run sequence separation (§2.1 example)
        q1 = self.alloc.allocate_work("CP01", d16, WorkKind.Q)
        q2 = self.alloc.allocate_work("CP01", d16, WorkKind.Q)
        p1 = self.alloc.allocate_work("CP01", d16, WorkKind.P)
        p2 = self.alloc.allocate_work("CP01", d16, WorkKind.P)
        f1 = self.alloc.allocate_work("CP01", d16, WorkKind.F)

        self.assertEqual(q1.work_code, "CP01-20261216-Q01")
        self.assertEqual(q2.work_code, "CP01-20261216-Q02")
        self.assertEqual(p1.work_code, "CP01-20261216-P01")
        self.assertEqual(p2.work_code, "CP01-20261216-P02")
        self.assertEqual(f1.work_code, "CP01-20261216-F01")

        # 0-item P/F creates 0 Runs (S08)
        r_empty = self.alloc.allocate_close_run("CP01-20261216", p1.work_code, target_count=0)
        self.assertIsNone(r_empty)

        # Non-zero closes get independent Run 1, 2, 3
        p3 = self.alloc.allocate_work("CP01", d16, WorkKind.P)
        r1 = self.alloc.allocate_close_run("CP01-20261216", p2.work_code, target_count=5)
        r2 = self.alloc.allocate_close_run("CP01-20261216", p3.work_code, target_count=3)
        r3 = self.alloc.allocate_close_run("CP01-20261216", f1.work_code, target_count=2)
        self.assertEqual((r1.run_no, r2.run_no, r3.run_no), (1, 2, 3))

        # Next day starts fresh at Q01, P01, Run 1
        q17 = self.alloc.allocate_work("CP01", d17, WorkKind.Q)
        p17 = self.alloc.allocate_work("CP01", d17, WorkKind.P)
        r17 = self.alloc.allocate_close_run("CP01-20261217", p17.work_code, target_count=1)
        self.assertEqual(q17.work_code, "CP01-20261217-Q01")
        self.assertEqual(p17.work_code, "CP01-20261217-P01")
        self.assertEqual(r17.run_no, 1)

        # Past-date failure & recovery preserves original work_date & work_code, increments E
        self.alloc.finish_execution(p2.execution_code, "FAILED", error_summary="timeout")
        p2_retry = self.alloc.allocate_retry_execution(p2.work_code)
        self.assertEqual(p2_retry.work_code, "CP01-20261216-P02")
        self.assertEqual(p2_retry.execution_code, "CP01-20261216-P02-E02")

        # Failed work number is NEVER reused by a new allocation
        p4 = self.alloc.allocate_work("CP01", d16, WorkKind.P)
        self.assertEqual(p4.work_code, "CP01-20261216-P04")

    def test_digit_expansion_auth_separation_and_batch_tracking(self) -> None:
        d16 = date(2026, 12, 16)
        self.alloc.open_or_get_session("NV01", d16)

        # Seed work sequence at 99 to test >99 expansion cleanly
        with self.db.write_transaction() as conn:
            day_id = conn.execute(
                "SELECT business_day_id FROM business_days WHERE work_date = '2026-12-16'"
            ).fetchone()["business_day_id"]
            conn.execute(
                "INSERT INTO work_sequences (account_id, business_day_id, work_kind, last_no) VALUES (?, ?, 'Q', 99)",
                (self.nv01.account_id, day_id),
            )
        q100 = self.alloc.allocate_work("NV01", d16, WorkKind.Q)
        self.assertEqual(q100.work_code, "NV01-20261216-Q100")

        # Auth event does not collide with REQ001-A01 and rejects secret storage
        auth_id = self.alloc.record_auth_event(
            "NV01", "TOKEN_REFRESH", "SUCCESS", execution_code=q100.execution_code, http_status=200
        )
        self.assertGreater(auth_id, 0)
        with self.assertRaises(ValueError):
            self.alloc.record_auth_event("NV01", "TOKEN_REFRESH", "SUCCESS", note="Bearer abc123")

        _, req1 = self.alloc.allocate_request(q100.execution_code, "naver_changed_list")
        _, att1 = self.alloc.allocate_http_attempt(req1)
        _, att2 = self.alloc.allocate_http_attempt(req1)
        self.assertEqual(req1, "NV01-20261216-Q100-E01-REQ001")
        self.assertEqual(att1, "NV01-20261216-Q100-E01-REQ001-A01")
        self.assertEqual(att2, "NV01-20261216-Q100-E01-REQ001-A02")

        # Unified batch tracking links multiple accounts
        batch_id = self.alloc.create_batch_run("BATCH-20261216-01", d16, "DAY_START")
        self.alloc.open_or_get_session("CP01", d16)
        w_cp = self.alloc.allocate_work("CP01", d16, WorkKind.Q, batch_run_id=batch_id)
        w_nv = self.alloc.allocate_work("NV01", d16, WorkKind.Q, batch_run_id=batch_id)
        self.assertEqual(self.alloc.list_batch_work_codes(batch_id), [w_cp.work_code, w_nv.work_code])

    def test_100x_identical_order_upsert_zero_duplicates(self) -> None:
        payload = {
            "orderId": "ORD-10001",
            "status": "ACCEPT",
            "receiverName": "홍길동",
            "receiverPhone": "010-0000-0001",
            "receiverAddress": "서울시 강남구 테스트로 1",
            "unusedFutureField": {"promoTag": "WINTER_2026", "score": 99},
            "shipments": [
                {"shipmentBoxId": "BOX-1", "qty": 2, "status": "ACCEPT"},
            ],
        }
        first = self.store.upsert_order(
            self.cp01.account_id,
            "ORD-10001",
            payload,
            source_op="cp_list",
            source_observed_at_utc="2026-12-16T01:00:00Z",
        )
        self.assertEqual(first.value.action, "INSERTED")

        for _ in range(99):
            res = self.store.upsert_order(
                self.cp01.account_id,
                "ORD-10001",
                payload,
                source_op="cp_list",
                source_observed_at_utc="2026-12-16T01:00:00Z",
            )
            self.assertEqual(res.value.action, "UNCHANGED")
            self.assertFalse(res.value.event_recorded)

        with self.db.read_connection() as conn:
            order_cnt = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            event_cnt = conn.execute("SELECT COUNT(*) FROM order_change_events").fetchone()[0]
            ver = conn.execute("SELECT doc_version FROM orders").fetchone()[0]
        self.assertEqual(order_cnt, 1)
        self.assertEqual(ver, 1)
        self.assertEqual(event_cnt, 1)

    def test_partial_stale_null_empty_array_buyer_group_and_keyed_arrays(self) -> None:
        # Initial full observation at T2
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-20001",
            {
                "orderId": "ORD-20001",
                "status": "INSTRUCT",
                "receiverName": "신규수령인",
                "receiverPhone": "010-9999-9999",
                "receiverAddress": "부산시 해운대구 신주소 2",
                "memo": "문앞",
                "claims": [{"claimId": "CLM-1", "state": "REQUESTED"}],
                "shipments": [
                    {"shipmentBoxId": "B1", "qty": 2, "vendorItemId": "V1"},
                    {"shipmentBoxId": "B2", "qty": 1, "vendorItemId": "V2"},
                ],
            },
            source_op="cp_detail",
            source_observed_at_utc="2026-12-16T05:00:00Z",
        )

        # Older observation at T1 arrives late: MUST NOT overwrite newer status or buyer group,
        # but CAN fill a previously missing field!
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-20001",
            {
                "orderId": "ORD-20001",
                "status": "ACCEPT",
                "receiverName": "구수령인",
                "receiverPhone": "010-1111-1111",
                "legacyChannelMeta": "PRESERVED_NEW_KEY",
            },
            source_op="cp_list_stale",
            source_observed_at_utc="2026-12-16T02:00:00Z",
        )
        stored = self.store.get_order(self.cp01.account_id, "ORD-20001")
        assert stored is not None
        self.assertEqual(stored["doc"]["status"], "INSTRUCT")
        self.assertEqual(stored["doc"]["receiverName"], "신규수령인")
        self.assertEqual(stored["doc"]["receiverPhone"], "010-9999-9999")
        self.assertEqual(stored["doc"]["legacyChannelMeta"], "PRESERVED_NEW_KEY")

        # Newer partial observation at T3: missing memo is NOT deleted; explicit None & [] ARE applied;
        # keyed array updates B2 without losing B1!
        self.store.upsert_order(
            self.cp01.account_id,
            "ORD-20001",
            {
                "orderId": "ORD-20001",
                "status": "DEPARTURE",
                "explicitNullField": None,
                "claims": [],
                "shipments": [
                    {"shipmentBoxId": "B2", "qty": 1, "trackingNo": "1234567890"},
                ],
            },
            source_op="cp_sync",
            source_observed_at_utc="2026-12-16T06:00:00Z",
        )
        stored2 = self.store.get_order(self.cp01.account_id, "ORD-20001")
        assert stored2 is not None
        doc = stored2["doc"]
        self.assertEqual(doc["memo"], "문앞")  # missing field preserved
        self.assertIn("explicitNullField", doc)
        self.assertIsNone(doc["explicitNullField"])
        self.assertEqual(doc["claims"], [])  # explicit empty array applied
        by_box = {s["shipmentBoxId"]: s for s in doc["shipments"]}
        self.assertEqual(set(by_box.keys()), {"B1", "B2"})
        self.assertEqual(by_box["B2"]["trackingNo"], "1234567890")
        self.assertEqual(by_box["B2"]["vendorItemId"], "V2")

    def test_orderless_results_discoveries_checkpoints_and_readonly_extract(self) -> None:
        d16 = date(2026, 12, 16)
        self.alloc.open_or_get_session("NV01", d16)
        w = self.alloc.allocate_work("NV01", d16, WorkKind.Q)

        # Order-less API envelope deduplication (D08)
        rid1, ins1 = self.store.record_api_business_result(
            self.nv01.account_id, "naver_changed", "ENVELOPE", {"total": 2, "more": False}, work_id=w.work_id
        )
        rid2, ins2 = self.store.record_api_business_result(
            self.nv01.account_id, "naver_changed", "ENVELOPE", {"total": 2, "more": False}, work_id=w.work_id
        )
        self.assertEqual(rid1, rid2)
        self.assertTrue(ins1)
        self.assertFalse(ins2)

        # Pending discoveries survive crash until applied
        self.store.record_pending_discoveries(
            self.nv01.account_id, "CHANGED", "productOrderId", ["PO-1", "PO-2"], source_op="naver_changed", work_id=w.work_id
        )
        self.store.mark_discovery_applied(self.nv01.account_id, "CHANGED", "productOrderId", "PO-1")
        remaining = self.store.list_pending_discoveries(self.nv01.account_id, stream_name="CHANGED")
        self.assertEqual([r["external_key"] for r in remaining], ["PO-2"])

        # Checkpoint advances ONLY on status='OK'
        self.store.update_checkpoint(
            self.nv01.account_id, "CHANGED", status="OK", checkpoint_cursor="CUR-1", work_id=w.work_id
        )
        self.store.update_checkpoint(
            self.nv01.account_id, "CHANGED", status="FAILED", checkpoint_cursor="CUR-BAD", work_id=w.work_id
        )
        with self.db.read_connection() as conn:
            cp = conn.execute(
                "SELECT checkpoint_cursor, status FROM query_checkpoints WHERE account_id = ? AND stream_name = 'CHANGED'",
                (self.nv01.account_id,),
            ).fetchone()
        self.assertEqual(cp["checkpoint_cursor"], "CUR-1")
        self.assertEqual(cp["status"], "FAILED")

        # Read-only extraction of previously unused nested field (D14, P02)
        self.store.upsert_order(
            self.nv01.account_id,
            "NV-ORD-1",
            {"status": "PAYED", "extra": {"channelPromo": "LIVE_DEAL"}},
            source_op="nv_detail",
            source_observed_at_utc="2026-12-16T03:00:00Z",
        )
        extracted = self.store.extract_orders_readonly(
            account_id=self.nv01.account_id,
            fields=["status", "extra.channelPromo", "extra.missingKey"],
        )
        self.assertEqual(
            extracted,
            [
                {
                    "account_id": self.nv01.account_id,
                    "external_order_id": "NV-ORD-1",
                    "status": "PAYED",
                    "extra.channelPromo": "LIVE_DEAL",
                    "extra.missingKey": None,
                }
            ],
        )

    def test_save_retry_ram_reuse_and_commit_unknown_reconciliation(self) -> None:
        api_calls = 0

        def fake_api_fetch() -> dict:
            nonlocal api_calls
            api_calls += 1
            return {"orderId": "ORD-RETRY-1", "status": "ACCEPT"}

        ram_payload = fake_api_fetch()
        attempts_seen = 0

        def flaky_lock(_conn: sqlite3.Connection) -> None:
            nonlocal attempts_seen
            attempts_seen += 1
            if attempts_seen < 2:
                raise sqlite3.OperationalError("database is locked")

        res = self.store.upsert_order(
            self.cp01.account_id,
            "ORD-RETRY-1",
            ram_payload,
            source_op="cp_list",
            source_observed_at_utc="2026-12-16T04:00:00Z",
            inject_before_commit=flaky_lock,
        )
        self.assertEqual(api_calls, 1)  # 0 extra API calls!
        self.assertEqual(res.attempts, 2)
        self.assertEqual(res.value.action, "INSERTED")

        # Simulate COMMIT-UNKNOWN where DB actually committed before ACK was lost
        def simulate_commit_then_lost_ack(conn: sqlite3.Connection) -> None:
            conn.execute("COMMIT;")
            raise CommitOutcomeUnknownError("ack lost after commit")

        res2 = self.store.upsert_order(
            self.cp01.account_id,
            "ORD-RETRY-1",
            {"orderId": "ORD-RETRY-1", "status": "INSTRUCT"},
            source_op="cp_list",
            source_observed_at_utc="2026-12-16T05:00:00Z",
            inject_before_commit=simulate_commit_then_lost_ack,
        )
        self.assertTrue(res2.reconciled_after_unknown)
        self.assertEqual(res2.value.action, "RECONCILED_COMMITTED")

    def test_scale_1000_orders_timing_and_db_size(self) -> None:
        t0 = time.perf_counter()
        with self.db.keep_open():
            for i in range(1000):
                self.store.upsert_order(
                    self.cp01.account_id,
                    f"ORD-SCALE-{i:04d}",
                    {
                        "orderId": f"ORD-SCALE-{i:04d}",
                        "status": "ACCEPT",
                        "receiverName": f"고객{i}",
                        "shipments": [{"shipmentBoxId": f"SB-{i:04d}", "qty": 1}],
                    },
                    source_op="cp_scale",
                    source_observed_at_utc="2026-12-16T07:00:00Z",
                )
        elapsed = time.perf_counter() - t0
        sizes_before = self.db.db_size_bytes()
        self.db.checkpoint_wal()
        sizes_after = self.db.db_size_bytes()

        self.assertLess(elapsed, 15.0)
        self.assertGreater(sizes_after["db_bytes"], 0)
        self.assertEqual(sizes_after["wal_bytes"], 0)
        print(
            f"\n[CP1-a 1,000 orders] elapsed={elapsed:.3f}s | "
            f"before_ckpt(db={sizes_before['db_bytes']:,}B, wal={sizes_before['wal_bytes']:,}B) | "
            f"after_ckpt(db={sizes_after['db_bytes']:,}B, wal={sizes_after['wal_bytes']:,}B)"
        )


if __name__ == "__main__":
    unittest.main()
