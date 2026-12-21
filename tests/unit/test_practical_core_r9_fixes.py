"""R9 Independent Audit Counterexample Regression Tests (F09, F13, F16).

Verifies all 3 remaining root principles from the R8 independent audit:
- F13 (HIGH): Unrecovered failed query ranges from an earlier Day Start (e.g., Naver 10-day chunk 1
  failure) are durably preserved in `query_checkpoints.required_scope_json` (`pending_failed_ranges`)
  and recovered on subsequent normal `Q` (and `PRE_CLOSE`) syncs without wastefully re-querying
  already-succeeded days, and without marking the stream OK/SUCCESS until the failed range succeeds.
- F09 (HIGH): Mere delivery-ID presence in an incomplete/PARTIAL pre-close response (e.g., missing
  `orderItems`) MUST NOT count as close-sufficient verification; `execute_close()` triggers targeted
  detail read and holds the delivery if detail verification fails (never confirming from stale DB items).
- F16 (HIGH): Array items inside `data` that lack an order/delivery key (e.g., unattributed Coupang
  claim notices) are preserved in `api_business_results` (`unattributed_rows`) instead of being dropped.
"""
from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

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


class TestPracticalCoreR9Fixes(unittest.TestCase):
    def test_f13_normal_q_recovers_exact_failed_day_start_chunk_without_skipping(self) -> None:
        """F13 (HIGH): After Day Start 10-day chunk 1 fails, normal Q MUST recover chunk 1
        (not silently shrink to 1 day and return SUCCESS), keep PARTIAL while chunk 1 fails,
        and advance checkpoint to OK only after chunk 1 succeeds."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            chunk1_prefix = "2026-12-06T10:00:00"
            chunk1_fail_enabled = {"fail": True}
            q_seen_ranges: list[tuple[str, str]] = []
            phase = {"mode": "DAY_START"}

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                qs = parse_qs(urlparse(ex.url).query)
                if "last-changed-statuses" in ex.url:
                    from_iso = qs["lastChangedFrom"][0]
                    to_iso = qs["lastChangedTo"][0]
                    if phase["mode"] != "DAY_START":
                        q_seen_ranges.append((from_iso, to_iso))
                    if chunk1_fail_enabled["fail"] and from_iso.startswith(chunk1_prefix):
                        return RawHttpResponse(503, b'{"message":"chunk1_unavailable"}')
                    return RawHttpResponse(
                        200,
                        json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8"),
                    )
                if "/product-orders" in ex.url and ex.method == "GET":
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {"data": {"contents": [], "pagination": {"page": 1, "hasNext": False}}}
                        ).encode("utf-8"),
                    )
                return RawHttpResponse(200, json.dumps({"data": []}).encode("utf-8"))

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials("CID", token_provider=lambda: "TOK"),
                http_sender=_nv_sender,
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            wdate = date(2026, 12, 16)
            cutoff1 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)

            # 1) Day Start (Dec 6 ~ Dec 16): chunk 1 fails, chunks 2..10 succeed
            ds = ctrl.run_day_start_or_sync("NV01", wdate, mode="DAY_START", cutoff_kst=cutoff1)
            self.assertEqual(ds["status"], "PARTIAL")

            account_id = ctrl._load_account_orders("NV01")[0]
            det1 = ctrl.order_store.get_checkpoint_details(account_id)["NV_CHANGED"]
            self.assertEqual(det1["status"], "PARTIAL")
            self.assertIsNone(det1["checkpoint_cursor"])
            self.assertEqual(len(det1["pending_failed_ranges"]), 1)
            self.assertTrue(det1["pending_failed_ranges"][0]["start"].startswith(chunk1_prefix))

            # 2) Normal Q while chunk 1 STILL fails -> MUST query chunk 1 + recent 1-day (2 chunks, NOT 10 and NOT 1)
            phase["mode"] = "Q1"
            q_seen_ranges.clear()
            cutoff2 = datetime(2026, 12, 16, 11, 0, 0, tzinfo=KST)
            q1 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff2)
            self.assertEqual(q1["status"], "PARTIAL")
            self.assertEqual(len(set(q_seen_ranges)), 2)
            self.assertTrue(q_seen_ranges[0][0].startswith(chunk1_prefix))

            det2 = ctrl.order_store.get_checkpoint_details(account_id)["NV_CHANGED"]
            self.assertEqual(det2["status"], "PARTIAL")
            self.assertIsNone(det2["checkpoint_cursor"])
            self.assertEqual(len(det2["pending_failed_ranges"]), 1)

            # 3) Normal Q after chunk 1 recovers -> queries chunk 1 + recent 1-day (2 chunks) -> SUCCESS & cursor advances!
            phase["mode"] = "Q2"
            chunk1_fail_enabled["fail"] = False
            q_seen_ranges.clear()
            cutoff3 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=KST)
            q2 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff3)
            self.assertEqual(q2["status"], "SUCCESS")
            self.assertEqual(len(set(q_seen_ranges)), 2)
            self.assertTrue(q_seen_ranges[0][0].startswith(chunk1_prefix))

            det3 = ctrl.order_store.get_checkpoint_details(account_id)["NV_CHANGED"]
            self.assertEqual(det3["status"], "OK")
            self.assertEqual(det3["checkpoint_cursor"], cutoff3.isoformat())
            self.assertEqual(det3["pending_failed_ranges"], [])

    def test_f09_incomplete_pre_close_delivery_missing_order_items_triggers_detail_and_never_confirms_stale(self) -> None:
        """F09 (HIGH): Pre-close list returning shipmentBoxId WITHOUT orderItems MUST trigger
        targeted detail read; if detail read fails, delivery is HELD (0 confirms); once detail
        returns full orderItems, delivery is confirmed."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            master = SqliteProductMasterRepo(tmp / "ProductMaster.db")
            cid = master.seed_from_config(
                {"products": [{"code": "SKU-R9", "name": "R9상품", "weight_g": 400, "dimensions_mm": [200, 150, 100]}]}
            )
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            phase = {"step": "DAY_START", "detail_ok": False}
            detail_calls: list[str] = []
            confirm_calls: list[str] = []

            full_box = {
                "orderId": "92001",
                "shipmentBoxId": "920011",
                "status": "ACCEPT",
                "orderedAt": "2026-12-16T09:00:00+09:00",
                "receiver": {"name": "김영희", "safeNumber": "0502-9999-8888", "addr1": "부산시"},
                "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-R9", "shippingCount": 1}],
            }
            incomplete_box = {
                "orderId": "92001",
                "shipmentBoxId": "920011",
                "status": "ACCEPT",
                "orderedAt": "2026-12-16T09:00:00+09:00",
                "receiver": {"name": "김영희", "safeNumber": "0502-9999-8888", "addr1": "부산시"},
                # orderItems deliberately missing!
            }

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
                    if not phase["detail_ok"]:
                        return RawHttpResponse(503, b'{"message":"detail_failed"}')
                    return RawHttpResponse(
                        200, json.dumps({"code": 200, "data": full_box}).encode("utf-8")
                    )
                if "/ordersheets" in ex.url and "status=ACCEPT" in ex.url:
                    row = full_box if phase["step"] == "DAY_START" else incomplete_box
                    return RawHttpResponse(
                        200, json.dumps({"code": 200, "nextToken": "", "data": [row]}).encode("utf-8")
                    )
                return RawHttpResponse(
                    200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8")
                )

            adapter = CoupangChannelAdapter(
                "CP01", CoupangCredentials("VEND1", "AK", "SK"), http_sender=_cp_sender
            )
            ctrl = StaffWorkflowController(
                db, WorkLogger(), adapters={"CP01": adapter}, master_repo=master, contract_id=cid
            )
            wdate = date(2026, 12, 16)
            cutoff = datetime(2026, 12, 16, 14, 0, 0, tzinfo=KST)

            # 1) Day Start loads complete order into DB
            ds = ctrl.run_day_start_or_sync("CP01", wdate, mode="DAY_START", cutoff_kst=cutoff)
            self.assertEqual(ds["status"], "SUCCESS")

            # 2) Pre-close returns incomplete row (no orderItems) + detail read fails -> HELD, 0 confirms!
            phase["step"] = "PRE_CLOSE"
            phase["detail_ok"] = False
            res1 = ctrl.execute_close("CP01", wdate, "P", refresh_before_close=True, cutoff_kst=cutoff)
            self.assertIn("920011", detail_calls)
            self.assertEqual(confirm_calls, [])
            self.assertEqual(res1["status"], "HELD")
            self.assertEqual(res1["confirmed_count"], 0)
            self.assertEqual(res1["held_unverified_orders"], 1)

            # 3) Detail read now returns complete orderItems -> confirmed!
            detail_calls.clear()
            phase["detail_ok"] = True
            res2 = ctrl.execute_close("CP01", wdate, "P", refresh_before_close=True, cutoff_kst=cutoff)
            self.assertIn("920011", detail_calls)
            self.assertEqual(confirm_calls, ["920011"])
            self.assertEqual(res2["confirmed_count"], 1)
            self.assertEqual(res2["held_unverified_orders"], 0)

    def test_f16_unattributed_rows_inside_data_array_are_preserved(self) -> None:
        """F16 (HIGH): Array rows inside `data` lacking an order/delivery key MUST be saved in
        `api_business_results` (`unattributed_rows`) rather than silently dropped."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            unattributed_item = {"claimNotice": "정산보류안내", "feeAmount": 15000, "reason": "ADMIN_HOLD"}

            def _cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "cancelType=CANCEL" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "93001",
                                        "shipmentBoxId": "930011",
                                        "status": "CANCEL",
                                        "orderItems": [],
                                    },
                                    unattributed_item,
                                ],
                            },
                            ensure_ascii=False,
                        ).encode("utf-8"),
                    )
                return RawHttpResponse(
                    200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8")
                )

            adapter = CoupangChannelAdapter(
                "CP01", CoupangCredentials("VEND1", "AK", "SK"), http_sender=_cp_sender
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": adapter})
            ctrl.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="Q")

            with db.read_connection() as conn:
                order_ids = [
                    r["external_order_id"]
                    for r in conn.execute("SELECT external_order_id FROM orders").fetchall()
                ]
                cancel_results = [
                    json.loads(r["payload_json"])
                    for r in conn.execute(
                        "SELECT payload_json FROM api_business_results WHERE operation_name = 'CP_CLAIM_CANCEL'"
                    ).fetchall()
                ]

            self.assertIn("93001", order_ids)
            self.assertEqual(len(cancel_results), 1)
            self.assertEqual(cancel_results[0].get("unattributed_rows"), [unattributed_item])


if __name__ == "__main__":
    unittest.main()
