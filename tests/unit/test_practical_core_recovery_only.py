from __future__ import annotations

import json
import tempfile
import unittest
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpResponse,
)
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.order_store import OrderDocumentStore
from logistics_core.practical_core.staff_ui import (
    DASHBOARD_HTML,
    StaffAppServer,
    StaffWorkflowController,
    build_overview_payload,
)
from logistics_core.practical_core.work_log import WorkLogger

KST = timezone(timedelta(hours=9))


class TestPracticalCoreRecoveryOnly(unittest.TestCase):
    def test_recovery_only_noop_makes_zero_external_calls(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "noop.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")

            called_urls: list[str] = []

            def _cp_sender(ex):
                called_urls.append(ex.url)
                return RawHttpResponse(status=200, body=b'{"code":200,"nextToken":"","data":[]}', headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=_cp_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": adapter})
            res = wf.run_pending_recovery(
                "CP01",
                date(2026, 12, 21),
                cutoff_kst=datetime(2026, 12, 21, 13, 0, 0, tzinfo=KST),
            )
            self.assertEqual(res["status"], "NOOP")
            self.assertEqual(res["scope"], "RECOVERY_ONLY")
            self.assertEqual(res["streams_executed"], [])
            self.assertEqual(res["remaining_failed_ranges"], 0)
            self.assertEqual(res["remaining_pending_discoveries"], 0)
            self.assertEqual(called_urls, [])

    def test_coupang_recovery_only_replays_only_failed_ranges_and_discoveries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "cp_rec.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            acc = alloc.register_account("CP", "쿠팡01")
            store = OrderDocumentStore(db)

            # Existing normal checkpoint at 10:00 (should NOT be queried or advanced to 13:00)
            store.update_checkpoint(
                acc.account_id,
                "CP_LIST_ACCEPT",
                status="OK",
                required_scope={"stream": "CP_LIST_ACCEPT", "pending_failed_ranges": []},
                checkpoint_cursor="2026-12-21T10:00:00+09:00",
            )
            # Failed range ONLY on CP_CLAIM_CANCEL for 2026-12-19
            store.update_checkpoint(
                acc.account_id,
                "CP_CLAIM_CANCEL",
                status="FAILED",
                required_scope={
                    "stream": "CP_CLAIM_CANCEL",
                    "pending_failed_ranges": [{"start": "2026-12-19", "end": "2026-12-19"}],
                },
                checkpoint_cursor="2026-12-18T23:59:59+09:00",
            )
            # Pending discovery shipmentBoxId
            store.record_pending_discoveries(
                acc.account_id,
                "CP_RECOVERY_DETAIL",
                "external_id",
                ["777001"],
                source_op="CP_LIST_ACCEPT",
            )

            ov_before = build_overview_payload(db, WorkLogger())
            self.assertEqual(ov_before["pending_recovery"]["total_failed_ranges"], 1)
            self.assertEqual(ov_before["pending_recovery"]["total_pending_discoveries"], 1)
            self.assertEqual(ov_before["pending_recovery"]["total_count"], 2)
            self.assertEqual(ov_before["pending_recovery"]["by_account"]["CP01"]["total"], 2)

            called_urls: list[str] = []

            def _cp_sender(ex):
                called_urls.append(ex.url)
                if "returnRequests" in ex.url and "cancelType=CANCEL" in ex.url:
                    return RawHttpResponse(status=200, body=b'{"code":200,"nextToken":"","data":[]}', headers={})
                if "ordersheets/777001" in ex.url:
                    body = (
                        '{"code":200,"data":{"orderId":"977001","shipmentBoxId":777001,'
                        '"status":"ACCEPT","orderedAt":"2026-12-21T09:30:00+09:00",'
                        '"receiver":{"name":"홍복구","safeNumber":"0501-0000-0000","addr1":"서울"},'
                        '"orderItems":[{"sequenceNo":1,"externalVendorSkuCode":"SKU-1","shippingCount":1}]}}'
                    ).encode("utf-8")
                    return RawHttpResponse(status=200, body=body, headers={})
                raise AssertionError(f"Unexpected non-recovery Coupang URL called: {ex.url}")

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=_cp_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": adapter})
            res = wf.run_pending_recovery(
                "CP01",
                date(2026, 12, 21),
                cutoff_kst=datetime(2026, 12, 21, 13, 0, 0, tzinfo=KST),
            )

            self.assertEqual(res["status"], "SUCCESS")
            self.assertEqual(res["scope"], "RECOVERY_ONLY")
            self.assertEqual(res["streams_executed"], ["CP_CLAIM_CANCEL", "CP_RECOVERY_DETAIL"])
            self.assertEqual(res["orders_inserted"], 1)
            self.assertEqual(res["remaining_failed_ranges"], 0)
            self.assertEqual(res["remaining_pending_discoveries"], 0)
            self.assertEqual(len(called_urls), 2)
            # Regular CP_LIST_ACCEPT checkpoint must remain untouched at 10:00
            cp_after = store.get_checkpoint_details(acc.account_id)
            self.assertEqual(cp_after["CP_LIST_ACCEPT"]["checkpoint_cursor"], "2026-12-21T10:00:00+09:00")
            self.assertEqual(cp_after["CP_CLAIM_CANCEL"]["pending_failed_ranges"], [])

            ov_after = build_overview_payload(db, WorkLogger())
            self.assertEqual(ov_after["pending_recovery"]["total_count"], 0)

    def test_naver_recovery_only_replays_only_failed_windows_and_preserves_cursor(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "nv_rec.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            acc = alloc.register_account("NV", "네이버01")
            store = OrderDocumentStore(db)

            store.update_checkpoint(
                acc.account_id,
                "NV_CHANGED",
                status="PARTIAL",
                required_scope={
                    "stream": "NV_CHANGED",
                    "pending_failed_ranges": [
                        {"start": "2026-12-21T08:00:00+09:00", "end": "2026-12-21T09:00:00+09:00"}
                    ],
                    "max_succeeded_end": "2026-12-21T10:00:00+09:00",
                },
                checkpoint_cursor="2026-12-21T10:00:00+09:00",
            )
            store.update_checkpoint(
                acc.account_id,
                "NV_CONDITIONAL",
                status="FAILED",
                required_scope={
                    "stream": "NV_CONDITIONAL",
                    "pending_failed_ranges": [
                        {"start": "2026-12-21T07:00:00+09:00", "end": "2026-12-21T08:00:00+09:00"}
                    ],
                },
                checkpoint_cursor="2026-12-21T07:00:00+09:00",
            )
            store.record_pending_discoveries(
                acc.account_id,
                "NV_DETAILS",
                "external_id",
                ["20261221000999"],
                source_op="NV_CHANGED",
            )

            called_urls: list[str] = []

            def _nv_sender(ex):
                called_urls.append(ex.url)
                if "oauth2/token" in ex.url:
                    return RawHttpResponse(
                        status=200,
                        body=b'{"access_token":"tok123","expires_in":3600,"token_type":"Bearer"}',
                        headers={},
                    )
                if "last-changed-statuses" in ex.url:
                    # Must ONLY query 08:00~09:00, never 10:00~13:00
                    self.assertIn("08%3A00%3A00", ex.url)
                    self.assertIn("09%3A00%3A00", ex.url)
                    body = b'{"data":{"count":1,"lastChangeStatuses":[{"productOrderId":"20261221000888","orderId":"20261221999888","lastChangedType":"PAYED","lastChangedDate":"2026-12-21T08:30:00+09:00"}]}}'
                    return RawHttpResponse(status=200, body=body, headers={})
                if "product-orders/query" in ex.url:
                    req_obj = json.loads(ex.body_bytes.decode("utf-8"))
                    self.assertEqual(req_obj["productOrderIds"], ["20261221000888", "20261221000999"])
                    body = json.dumps(
                        {
                            "data": [
                                {
                                    "order": {"orderId": "20261221999888", "orderDate": "2026-12-21T08:30:00+09:00"},
                                    "productOrder": {
                                        "productOrderId": "20261221000888",
                                        "productOrderStatus": "PAYED",
                                        "quantity": 1,
                                        "sellerProductCode": "SKU-888",
                                    },
                                },
                                {
                                    "order": {"orderId": "20261221999999", "orderDate": "2026-12-21T08:40:00+09:00"},
                                    "productOrder": {
                                        "productOrderId": "20261221000999",
                                        "productOrderStatus": "PAYED",
                                        "quantity": 1,
                                        "sellerProductCode": "SKU-999",
                                    },
                                },
                            ]
                        }
                    ).encode("utf-8")
                    return RawHttpResponse(status=200, body=body, headers={})
                if "product-orders" in ex.url and ex.method == "GET":
                    self.assertIn("07%3A00%3A00", ex.url)
                    self.assertIn("08%3A00%3A00", ex.url)
                    return RawHttpResponse(status=200, body=b'{"data":{"contents":[],"pagination":{"page":1,"hasNext":false}}}', headers={})
                raise AssertionError(f"Unexpected Naver URL called: {ex.url}")

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials(client_id="cid", token_provider=lambda: "tok"),
                http_sender=_nv_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            res = wf.run_pending_recovery(
                "NV01",
                date(2026, 12, 21),
                cutoff_kst=datetime(2026, 12, 21, 13, 0, 0, tzinfo=KST),
            )

            self.assertEqual(res["status"], "SUCCESS")
            self.assertEqual(res["scope"], "RECOVERY_ONLY")
            self.assertEqual(res["streams_executed"], ["NV_CHANGED", "NV_DETAILS", "NV_CONDITIONAL"])
            self.assertEqual(res["orders_inserted"], 2)
            self.assertEqual(res["remaining_failed_ranges"], 0)
            self.assertEqual(res["remaining_pending_discoveries"], 0)

            cp_after = store.get_checkpoint_details(acc.account_id)
            # NV_CHANGED checkpoint MUST stay at 10:00 (not jump to 13:00)
            self.assertEqual(cp_after["NV_CHANGED"]["checkpoint_cursor"], "2026-12-21T10:00:00+09:00")
            self.assertEqual(cp_after["NV_CHANGED"]["pending_failed_ranges"], [])
            # NV_CONDITIONAL recovered 07:00~08:00 -> advances to 08:00 (not 13:00)
            self.assertEqual(cp_after["NV_CONDITIONAL"]["checkpoint_cursor"], "2026-12-21T08:00:00+09:00")
            self.assertEqual(cp_after["NV_CONDITIONAL"]["pending_failed_ranges"], [])

    def test_http_endpoint_and_ui_button_present(self) -> None:
        self.assertIn('id="recoverPendingBtn"', DASHBOARD_HTML)
        self.assertIn("/api/actions/recover_pending", DASHBOARD_HTML)
        self.assertIn("자동 복구만 실행", DASHBOARD_HTML)

        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "srv.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=lambda ex: RawHttpResponse(status=200, body=b'{"code":200,"data":[]}', headers={}),
            )
            logger = WorkLogger()
            wf = StaffWorkflowController(db, logger, adapters={"CP01": adapter})
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                req = urllib.request.Request(
                    f"{url}/api/actions/recover_pending",
                    data=json.dumps({"account_code": "CP01", "work_date": "2026-12-21"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["status"], "NOOP")
                self.assertEqual(body["scope"], "RECOVERY_ONLY")
            finally:
                srv.stop()


    def test_full_box_display_name_strips_trailing_one_after_english_or_symbol(self) -> None:
        from logistics_core.practical_core.checklist import format_checklist_display_name

        # Uppercase English / symbol / Hangul / space followed by trailing '1' -> '...1박스' (never '...11박스')
        self.assertEqual(format_checklist_display_name("ABC1", 1, True), "ABC1박스")
        self.assertEqual(format_checklist_display_name("상품명X1", 12, True), "상품명X1박스")
        self.assertEqual(format_checklist_display_name("상품명(대)1", 10, True), "상품명(대)1박스")
        self.assertEqual(format_checklist_display_name("ABC1 12PACK", 12, True), "ABC1박스")
        self.assertEqual(format_checklist_display_name("상품명1", 1, True), "상품명1박스")
        self.assertEqual(format_checklist_display_name("상품명 1", 1, True), "상품명1박스")
        self.assertEqual(format_checklist_display_name("ABC 1박스", 1, True), "ABC1박스")
        # Multi-digit number ending in '1' must NOT lose its last digit
        self.assertEqual(format_checklist_display_name("상품명101", 1, True), "상품명1011박스")


if __name__ == "__main__":
    unittest.main()
