"""R8 Independent Audit Counterexample Regression Tests (F09, F13, F15, F16).

Verifies all 4 remaining findings from the R7 independent audit:
- F09 (HIGH): Delivery-level freshness verification on multi-delivery orders (same parent orderId,
  multiple shipmentBoxIds / productOrderIds) so an unobserved sibling delivery is detail-read
  and never blindly confirmed.
- F13 (HIGH): Multi-chunk stream checkpoint advances ONLY when EVERY chunk of that stream is OK
  (chunk 1 fail + chunks 2..10 OK -> PARTIAL, cursor unadvanced), and per-stream checkpoints
  (NV_CHANGED vs NV_CONDITIONAL) are tracked & applied independently.
- F15 (MEDIUM): Actual HTTP retry attempts (e.g., 503 then 200) are recorded as A01 (RETRYABLE_ERROR,
  503) and A02 (SUCCESS, 200) under a single REQxxx in http_requests/http_attempts.
- F16 (HIGH): Top-level unused array fields (and nested non-order arrays) in API responses are
  preserved in api_business_results while extracted order rows are not duplicated.
"""
from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import tempfile
import unittest

from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    KST,
    CoupangChannelAdapter,
    CoupangCredentials,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpExchange,
    RawHttpResponse,
)
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.master_db import SqliteProductMasterRepo
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger


class TestPracticalCoreR8Fixes(unittest.TestCase):
    def test_f09_multi_delivery_same_order_id_verifies_per_delivery(self) -> None:
        """F09 (HIGH): Same orderId with deliveries A & B where pre-close list observes only B
        MUST detail-read A and confirm ONLY B when A detail read fails."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            master = SqliteProductMasterRepo(tmp / "ProductMaster.db")
            cid = master.seed_from_config(
                {"products": [{"code": "SKU-R8", "name": "테스트상품A", "weight_g": 500, "dimensions_mm": [200, 150, 100]}]}
            )
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            phase = {"step": "DAY_START"}
            detail_calls: list[str] = []
            confirm_calls: list[str] = []

            def _cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if ex.method == "PATCH" and "/acknowledgement" in ex.url:
                    payload = json.loads(ex.body_bytes.decode("utf-8"))
                    box_id = str(payload["shipmentBoxIds"][0])
                    confirm_calls.append(box_id)
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "data": {
                                    "responseCode": 0,
                                    "responseList": [{"shipmentBoxId": int(box_id), "succeed": True}],
                                },
                            }
                        ).encode("utf-8"),
                    )

                if "/ordersheets/" in ex.url and ex.method == "GET":
                    box_id = ex.url.rsplit("/", 1)[-1].split("?")[0]
                    detail_calls.append(box_id)
                    # Simulate unobserved delivery A (900101) detail read failing with 503
                    return RawHttpResponse(503, b'{"message":"temporary_unavailable"}')

                if "/ordersheets" in ex.url and "status=ACCEPT" in ex.url:
                    box_a = {
                        "orderId": "9001",
                        "shipmentBoxId": "900101",
                        "status": "ACCEPT",
                        "orderedAt": "2026-04-10T09:00:00+09:00",
                        "receiver": {"name": "홍길동", "safeNumber": "0502-1111-2222", "addr1": "서울시 강남구"},
                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-R8", "shippingCount": 1}],
                    }
                    box_b = {
                        "orderId": "9001",
                        "shipmentBoxId": "900102",
                        "status": "ACCEPT",
                        "orderedAt": "2026-04-10T09:00:00+09:00",
                        "receiver": {"name": "홍길동", "safeNumber": "0502-1111-2222", "addr1": "서울시 강남구"},
                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-R8", "shippingCount": 1}],
                    }
                    data_rows = [box_a, box_b] if phase["step"] == "DAY_START" else [box_b]
                    return RawHttpResponse(
                        200, json.dumps({"code": 200, "nextToken": "", "data": data_rows}).encode("utf-8")
                    )

                return RawHttpResponse(200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8"))

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials("VEND1", "AK", "SK"),
                http_sender=_cp_sender,
            )
            ctrl = StaffWorkflowController(
                db, WorkLogger(), adapters={"CP01": adapter}, master_repo=master, contract_id=cid
            )
            wdate = date(2026, 4, 10)
            cutoff = datetime(2026, 4, 10, 14, 0, 0, tzinfo=KST)

            # 1) Day Start loads BOTH 900101 (A) and 900102 (B) under orderId=9001
            ds = ctrl.run_day_start_or_sync("CP01", wdate, mode="DAY_START", cutoff_kst=cutoff)
            self.assertEqual(ds["status"], "SUCCESS")
            self.assertIn("900101", ds["observed_delivery_keys"])
            self.assertIn("900102", ds["observed_delivery_keys"])

            # 2) Pre-close refresh sees ONLY 900102 (B) under orderId=9001
            phase["step"] = "PRE_CLOSE"
            res = ctrl.execute_close("CP01", wdate, "P", refresh_before_close=True, cutoff_kst=cutoff)

            # Detail read MUST have been attempted for 900101 (A) and NOT 900102 (B)
            self.assertIn("900101", detail_calls)
            self.assertNotIn("900102", detail_calls)

            # Confirm MUST have been called ONLY for verified 900102 (B), NEVER for unobserved 900101 (A)
            self.assertEqual(confirm_calls, ["900102"])
            self.assertEqual(res["confirmed_count"], 1)
            self.assertEqual(res["held_unverified_orders"], 1)

    def test_f13_partial_chunk_failure_does_not_advance_checkpoint_and_streams_are_independent(self) -> None:
        """F13 (HIGH): When chunk 1 of NV_CHANGED fails (503) and chunks 2..10 succeed (200),
        NV_CHANGED checkpoint MUST stay PARTIAL with cursor unadvanced (None), while
        NV_CONDITIONAL (all 10 chunks OK) advances independently."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            changed_call_idx = {"n": 0}
            changed_urls_run2: list[str] = []
            cond_urls_run2: list[str] = []
            run_no = {"n": 1}

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "last-changed-statuses" in ex.url:
                    if run_no["n"] == 1:
                        changed_call_idx["n"] += 1
                        # Fail ONLY the first 24h chunk (both bounded-retry attempts 1 & 2 -> 503)
                        if changed_call_idx["n"] <= 2:
                            return RawHttpResponse(503, b'{"message":"chunk1_down"}')
                    else:
                        changed_urls_run2.append(ex.url)
                    return RawHttpResponse(
                        200,
                        json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8"),
                    )
                if "/product-orders" in ex.url and ex.method == "GET":
                    if run_no["n"] == 2:
                        cond_urls_run2.append(ex.url)
                    return RawHttpResponse(
                        200,
                        json.dumps({"data": {"contents": [], "pagination": {"page": 1, "hasNext": False}}}).encode("utf-8"),
                    )
                return RawHttpResponse(200, json.dumps({"data": []}).encode("utf-8"))

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials("CID", token_provider=lambda: "TOK"),
                http_sender=_nv_sender,
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            wdate = date(2026, 4, 10)
            cutoff1 = datetime(2026, 4, 10, 10, 0, 0, tzinfo=KST)

            out1 = ctrl.run_day_start_or_sync("NV01", wdate, mode="DAY_START", cutoff_kst=cutoff1)
            self.assertEqual(out1["status"], "PARTIAL")

            account_id = ctrl._load_account_orders("NV01")[0]
            cp_changed = ctrl.order_store.get_checkpoint(account_id, "NV_CHANGED")
            cp_cond = ctrl.order_store.get_checkpoint(account_id, "NV_CONDITIONAL")

            # NV_CHANGED had 1 failed chunk out of 10 -> MUST be PARTIAL and cursor MUST remain None!
            self.assertIsNotNone(cp_changed)
            self.assertEqual(cp_changed["status"], "PARTIAL")
            self.assertIsNone(cp_changed["checkpoint_cursor"])

            # NV_CONDITIONAL had 10/10 OK chunks -> MUST independently advance to cutoff1!
            self.assertIsNotNone(cp_cond)
            self.assertEqual(cp_cond["status"], "OK")
            self.assertEqual(cp_cond["checkpoint_cursor"], cutoff1.isoformat())

            # Run 2 (FULL): NV_CHANGED has no cursor -> re-queries full 10-day (10 chunks),
            # while NV_CONDITIONAL has cursor=cutoff1 -> queries only 1 overlap chunk!
            run_no["n"] = 2
            cutoff2 = datetime(2026, 4, 10, 12, 0, 0, tzinfo=KST)
            out2 = ctrl.run_day_start_or_sync("NV01", wdate, mode="DAY_START", cutoff_kst=cutoff2)
            self.assertEqual(out2["status"], "SUCCESS")
            self.assertGreaterEqual(len(changed_urls_run2), 10)
            self.assertEqual(len(cond_urls_run2), 1)

            cp_changed_after = ctrl.order_store.get_checkpoint(account_id, "NV_CHANGED")
            self.assertEqual(cp_changed_after["status"], "OK")
            self.assertEqual(cp_changed_after["checkpoint_cursor"], cutoff2.isoformat())

    def test_f15_http_retry_records_both_a01_failure_and_a02_success(self) -> None:
        """F15 (MEDIUM): When an HTTP read returns 503 then retries and gets 200,
        http_attempts MUST record both A01 (503, RETRYABLE_ERROR) and A02 (200, SUCCESS)
        under the single REQxxx."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            accept_hits = {"n": 0}

            def _cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "status=ACCEPT" in ex.url:
                    accept_hits["n"] += 1
                    if accept_hits["n"] == 1:
                        return RawHttpResponse(503, b'{"message":"retry_me"}')
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "7771",
                                        "shipmentBoxId": "777101",
                                        "status": "ACCEPT",
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-R8", "shippingCount": 1}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                    )
                return RawHttpResponse(200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8"))

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials("VEND1", "AK", "SK"),
                http_sender=_cp_sender,
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": adapter})
            out = ctrl.run_day_start_or_sync("CP01", date(2026, 4, 10), mode="Q")
            self.assertEqual(out["status"], "SUCCESS")
            self.assertEqual(accept_hits["n"], 2)

            with db.read_connection() as conn:
                req_row = conn.execute(
                    """
                    SELECT request_id, request_code, status
                    FROM http_requests
                    WHERE request_scope_json LIKE '%CP_LIST_ACCEPT%'
                    """
                ).fetchone()
                self.assertIsNotNone(req_row)
                self.assertEqual(req_row["status"], "SUCCESS")

                atts = conn.execute(
                    """
                    SELECT attempt_no, attempt_code, http_status, outcome, error_code
                    FROM http_attempts
                    WHERE request_id = ?
                    ORDER BY attempt_no
                    """,
                    (req_row["request_id"],),
                ).fetchall()

            self.assertEqual(len(atts), 2)
            self.assertEqual(atts[0]["attempt_no"], 1)
            self.assertTrue(str(atts[0]["attempt_code"]).endswith("A01"))
            self.assertEqual(atts[0]["http_status"], 503)
            self.assertEqual(atts[0]["outcome"], "RETRYABLE_ERROR")

            self.assertEqual(atts[1]["attempt_no"], 2)
            self.assertTrue(str(atts[1]["attempt_code"]).endswith("A02"))
            self.assertEqual(atts[1]["http_status"], 200)
            self.assertEqual(atts[1]["outcome"], "SUCCESS")

    def test_f16_preserves_top_level_and_nested_unused_array_fields(self) -> None:
        """F16 (HIGH): Top-level unused array fields and nested non-order arrays in API
        responses MUST be preserved in api_business_results without duplicating order rows."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            def _cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "status=ACCEPT" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "extraNotices": [{"id": "N1", "text": "공지"}],
                                "warnings": ["W_DELAY"],
                                "data": [
                                    {
                                        "orderId": "8801",
                                        "shipmentBoxId": "880101",
                                        "status": "ACCEPT",
                                        "orderItems": [],
                                    }
                                ],
                            },
                            ensure_ascii=False,
                        ).encode("utf-8"),
                    )
                return RawHttpResponse(200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8"))

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "last-changed-statuses" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "timestamp": "2026-04-10T10:00:00+09:00",
                                "topWarnings": ["NV_WARN_1"],
                                "data": {
                                    "count": 0,
                                    "lastChangeStatuses": [],
                                    "more": {"moreSequence": "M99"},
                                    "extraFlags": ["F1", "F2"],
                                },
                            }
                        ).encode("utf-8"),
                    )
                return RawHttpResponse(200, json.dumps({"data": []}).encode("utf-8"))

            cp_adapter = CoupangChannelAdapter(
                "CP01", CoupangCredentials("VEND1", "AK", "SK"), http_sender=_cp_sender
            )
            nv_adapter = NaverChannelAdapter(
                "NV01", NaverCredentials("CID", token_provider=lambda: "TOK"), http_sender=_nv_sender
            )
            ctrl = StaffWorkflowController(
                db, WorkLogger(), adapters={"CP01": cp_adapter, "NV01": nv_adapter}
            )
            ctrl.run_day_start_or_sync("CP01", date(2026, 4, 10), mode="Q")
            ctrl.run_day_start_or_sync("NV01", date(2026, 4, 10), mode="Q")

            with db.read_connection() as conn:
                cp_rows = [
                    json.loads(r["payload_json"])
                    for r in conn.execute(
                        "SELECT payload_json FROM api_business_results WHERE operation_name = 'CP_LIST_ACCEPT'"
                    ).fetchall()
                ]
                nv_rows = [
                    json.loads(r["payload_json"])
                    for r in conn.execute(
                        "SELECT payload_json FROM api_business_results WHERE operation_name = 'NV_CHANGED'"
                    ).fetchall()
                ]

            self.assertEqual(len(cp_rows), 1)
            cp_meta = cp_rows[0]["meta"]
            self.assertEqual(cp_meta["extraNotices"], [{"id": "N1", "text": "공지"}])
            self.assertEqual(cp_meta["warnings"], ["W_DELAY"])
            self.assertNotIn("data", cp_meta)  # Extracted order list is NOT duplicated

            self.assertGreaterEqual(len(nv_rows), 1)
            nv_meta = nv_rows[0]["meta"]
            self.assertEqual(nv_meta["topWarnings"], ["NV_WARN_1"])
            self.assertEqual(nv_meta["data"]["more"], {"moreSequence": "M99"})
            self.assertEqual(nv_meta["data"]["extraFlags"], ["F1", "F2"])
            self.assertNotIn("lastChangeStatuses", nv_meta["data"])  # Extracted list NOT duplicated


if __name__ == "__main__":
    unittest.main()
