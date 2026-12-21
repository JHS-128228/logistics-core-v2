"""CP1-b verification suite for Day Start, Carryover, Q Sync, Korean Logs, and DummiFyle integration."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from logistics_core.channel_reads import (
    Attempt,
    CoupangReads,
    ReadResult,
    Request,
    Response,
    TransportError,
)
from logistics_core.practical_core import (
    ChannelSyncService,
    IdentifierAllocator,
    OperationsDB,
    OrderDocumentStore,
    WorkLogEntry,
    WorkLogger,
)


def _json_response(payload: dict, status: int = 200) -> Response:
    return Response(
        status=status,
        body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        received_at=datetime(2026, 12, 16, 1, 0, 0, tzinfo=timezone.utc),
    )


def _cp_sheet(order_id: int, box_id: int, status: str, ordered_at: str = "2026-12-16T00:10:00Z") -> dict:
    return {
        "orderId": order_id,
        "shipmentBoxId": box_id,
        "status": status,
        "orderedAt": ordered_at,
        "orderItems": [{"sequenceNo": 1, "shippingCount": 1, "externalVendorSkuCode": "SKU-001"}],
    }


class TestPracticalCoreCP1b(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "LogisticsOperations.db"
        self.db = OperationsDB(self.db_path)
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.live_logs: list[WorkLogEntry] = []
        self.logger = WorkLogger(on_log=self.live_logs.append)
        self.sync = ChannelSyncService(self.db, self.alloc, self.store, self.logger)

        self.alloc.register_channel("CP", "Coupang")
        self.alloc.register_channel("NV", "Naver")
        self.cp01 = self.alloc.register_account("CP", "쿠팡 본점", external_seller_id="V001")
        self.nv01 = self.alloc.register_account("NV", "네이버 본점", external_seller_id="N001")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_coupang_day_start_live_korean_logs_and_duplicate_day_start(self) -> None:
        pages_called = 0

        def fake_cp_transport(req: Request) -> Response:
            nonlocal pages_called
            pages_called += 1
            # Verify live logs already streamed BEFORE transport finishes (O01)
            self.assertGreaterEqual(len(self.live_logs), 2)
            params = dict(req.params)
            if "nextToken" not in params:
                return _json_response(
                    {
                        "code": 200,
                        "data": [
                            _cp_sheet(10001, 5001, "ACCEPT"),
                            _cp_sheet(10001, 5002, "ACCEPT"),
                        ],
                        "nextToken": "TOK2",
                    }
                )
            return _json_response(
                {
                    "code": 200,
                    "data": [_cp_sheet(10002, 5003, "ACCEPT", "2026-12-16T00:20:00Z")],
                    "nextToken": "",
                }
            )

        reader = CoupangReads("CP01", "A00012345", fake_cp_transport)
        d16 = date(2026, 12, 16)
        out1 = self.sync.day_start(
            "CP01",
            d16,
            stream_name="CP_ACCEPT",
            reader_fn=lambda: reader.orders(d16, d16, "ACCEPT"),
            checkpoint_cursor="END_TOK",
        )
        self.assertEqual(out1.status, "SUCCESS")
        self.assertTrue(out1.first_normal_sync_recorded)
        self.assertEqual(out1.work.work_code, "CP01-20261216-Q01")
        self.assertEqual(pages_called, 2)

        # Multi-box order 10001 preserves BOTH shipmentBoxId 5001 and 5002 (D06/C01)
        ord1 = self.store.get_order(self.cp01.account_id, "10001")
        assert ord1 is not None
        box_ids = {s["shipmentBoxId"] for s in ord1["doc"]["shipments"]}
        self.assertEqual(box_ids, {5001, 5002})

        # Duplicate Day Start on same day reuses session and creates 0 duplicate order docs
        out2 = self.sync.day_start(
            "CP01",
            d16,
            stream_name="CP_ACCEPT",
            reader_fn=lambda: reader.orders(d16, d16, "ACCEPT"),
            checkpoint_cursor="END_TOK",
        )
        self.assertEqual(out2.session.session_id, out1.session.session_id)
        self.assertEqual(out2.work.work_code, "CP01-20261216-Q02")
        self.assertFalse(out2.first_normal_sync_recorded)
        self.assertEqual(out2.orders_inserted, 0)

    def test_prior_open_session_and_discovery_reconciliation_without_blocking_today(self) -> None:
        d15 = date(2026, 12, 15)
        d16 = date(2026, 12, 16)
        self.alloc.open_or_get_session("CP01", d15)
        self.store.record_pending_discoveries(
            self.cp01.account_id, "CP_ACCEPT", "external_id", ["10002"], source_op="cp_prev"
        )

        def fake_cp_transport(req: Request) -> Response:
            return _json_response(
                {
                    "code": 200,
                    "data": [
                        _cp_sheet(10002, 5002, "INSTRUCT"),
                        _cp_sheet(10003, 5003, "ACCEPT"),
                    ],
                    "nextToken": "",
                }
            )

        reader = CoupangReads("CP01", "A00012345", fake_cp_transport)
        out = self.sync.day_start(
            "CP01",
            d16,
            stream_name="CP_ACCEPT",
            reader_fn=lambda: reader.orders(d16, d16, "ACCEPT"),
        )
        self.assertEqual(out.status, "SUCCESS")
        self.assertEqual(out.prior_open_sessions, ("CP01-20261215",))
        self.assertEqual(out.prior_pending_count, 1)
        self.assertEqual(out.resolved_prior_discoveries, 1)
        self.assertEqual(out.remaining_pending_discoveries, 0)
        self.assertGreaterEqual(len(self.logger.important_notices()), 1)

    def test_partial_failure_does_not_advance_checkpoint_and_resumes_same_work_code(self) -> None:
        d16 = date(2026, 12, 16)
        call_no = 0

        def flaky_cp_transport(req: Request) -> Response:
            nonlocal call_no
            call_no += 1
            if call_no == 1:
                return _json_response(
                    {
                        "code": 200,
                        "data": [_cp_sheet(20001, 6001, "ACCEPT")],
                        "nextToken": "PAGE2",
                    }
                )
            raise TransportError("NETWORK_TIMEOUT")

        reader = CoupangReads("CP01", "A00012345", flaky_cp_transport)
        out_partial = self.sync.day_start(
            "CP01",
            d16,
            stream_name="CP_ACCEPT",
            reader_fn=lambda: reader.orders(d16, d16, "ACCEPT"),
            checkpoint_cursor="CUR_SHOULD_NOT_ADVANCE",
        )
        self.assertEqual(out_partial.status, "PARTIAL")
        self.assertFalse(out_partial.first_normal_sync_recorded)
        self.assertEqual(out_partial.orders_inserted, 1)
        self.assertEqual(out_partial.failed_attempts, 1)

        with self.db.read_connection() as conn:
            cp = conn.execute(
                "SELECT checkpoint_cursor, status FROM query_checkpoints WHERE account_id = ? AND stream_name = 'CP_ACCEPT'",
                (self.cp01.account_id,),
            ).fetchone()
        self.assertIsNone(cp["checkpoint_cursor"])
        self.assertEqual(cp["status"], "PARTIAL")

        def healthy_cp_transport(req: Request) -> Response:
            return _json_response(
                {
                    "code": 200,
                    "data": [
                        _cp_sheet(20001, 6001, "ACCEPT"),
                        _cp_sheet(20002, 6002, "ACCEPT"),
                    ],
                    "nextToken": "",
                }
            )

        reader2 = CoupangReads("CP01", "A00012345", healthy_cp_transport)
        out_resumed = self.sync.resume_work_q(
            "CP01",
            d16,
            out_partial.work.work_code,
            stream_name="CP_ACCEPT",
            reader_fn=lambda: reader2.orders(d16, d16, "ACCEPT"),
            checkpoint_cursor="CUR_OK",
            mark_day_start_sync=True,
        )
        self.assertEqual(out_resumed.work.work_code, "CP01-20261216-Q01")
        self.assertEqual(out_resumed.work.execution_code, "CP01-20261216-Q01-E02")
        self.assertEqual(out_resumed.status, "SUCCESS")
        self.assertTrue(out_resumed.first_normal_sync_recorded)

    def test_logger_scrubs_secrets(self) -> None:
        entry = self.logger.emit(
            level="INFO",
            phase="QUERY",
            message_ko="테스트 로그",
            details={"access_token": "secret-val", "safe_key": "ok"},
        )
        self.assertEqual(entry.details["access_token"], "[REDACTED]")
        self.assertEqual(entry.details["safe_key"], "ok")

    def test_dummifyle_generated_observation_ingests_cleanly(self) -> None:
        """Feed a realistic DummiFyle v2 observation envelope through ChannelSyncService (O13)."""
        dummifyle_obs_body = {
            "code": 200,
            "data": [
                {
                    "orderId": 801,
                    "shipmentBoxId": 701,
                    "status": "ACCEPT",
                    "orderedAt": "2026-05-01T10:10:00.000+09:00",
                    "orderItems": [
                        {"productOrderId": 901, "shippingCount": 2, "orderPrice": "18000"},
                        {"productOrderId": 902, "shippingCount": 1, "orderPrice": "9500"},
                    ],
                },
                {
                    "orderId": 801,
                    "shipmentBoxId": 702,
                    "status": "ACCEPT",
                    "orderedAt": "2026-05-01T10:10:00.000+09:00",
                    "orderItems": [
                        {"productOrderId": 903, "shippingCount": 1, "orderPrice": "12000"},
                    ],
                },
            ],
        }
        req = Request("CP01", "DUMMIFYLE_V2", "GET", "https://synthetic.local/orders")
        rr = ReadResult(
            attempts=(Attempt(req, _json_response(dummifyle_obs_body)),),
            sources=(),
            issues=(),
            terminal=True,
        )
        out = self.sync.run_query_q(
            "CP01",
            date(2026, 12, 16),
            stream_name="DUMMIFYLE_V2",
            reader_fn=lambda: rr,
        )
        self.assertEqual(out.status, "SUCCESS")
        stored = self.store.get_order(self.cp01.account_id, "801")
        assert stored is not None
        self.assertEqual({s["shipmentBoxId"] for s in stored["doc"]["shipments"]}, {701, 702})


if __name__ == "__main__":
    unittest.main()
