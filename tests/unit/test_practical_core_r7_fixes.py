"""R7 counterexample regression tests for F09 residual, F10 residual, F13 residual, F15 residual, and F16."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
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


class TestPracticalCoreR7Fixes(unittest.TestCase):
    def test_f09_residual_unobserved_order_in_success_refresh_never_blindly_confirmed(self) -> None:
        """F09 residual (HIGH): Even when pre-close refresh is SUCCESS, an unobserved order must be
        detail-verified; if detail check fails it is HELD (0 confirms) while observed normal orders proceed."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db = OperationsDB(tdir / "ops.db")
            master = SqliteProductMasterRepo(tdir / "ProductMaster.db")
            cid = master.seed_from_config(
                {"products": [{"code": "SKU-F09R", "name": "테스트상품", "weight_g": 400, "dimensions_mm": [200, 150, 100]}]}
            )
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡본점")

            phase = {"step": "DAY_START"}
            confirm_calls: list[str] = []
            detail_calls: list[str] = []

            order_1 = {
                "orderId": "91001",
                "shipmentBoxId": "81001",
                "status": "ACCEPT",
                "orderedAt": "2026-12-16T09:00:00+09:00",
                "receiver": {"name": "김철수", "safeNumber": "0502-1111-1111", "addr1": "서울"},
                "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-F09R", "shippingCount": 1}],
            }
            order_2 = {
                "orderId": "91002",
                "shipmentBoxId": "81002",
                "status": "ACCEPT",
                "orderedAt": "2026-12-16T09:05:00+09:00",
                "receiver": {"name": "이영희", "safeNumber": "0502-2222-2222", "addr1": "부산"},
                "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-F09R", "shippingCount": 1}],
            }

            def fake_cp(ex: RawHttpExchange) -> RawHttpResponse:
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and "/ordersheets/81001" in ex.url:
                    detail_calls.append("81001")
                    # Simulate unverifiable detail check (503)
                    return RawHttpResponse(503, b"{}", {}, now)
                if ex.method == "GET" and "status=ACCEPT" in ex.url:
                    if phase["step"] == "DAY_START":
                        data = [order_1, order_2]
                    elif phase["step"] == "CLOSE_EMPTY":
                        data = []
                    else:
                        # Only order_2 is observed; order_1 is missing from list!
                        data = [order_2]
                    return RawHttpResponse(
                        200,
                        json.dumps({"code": 200, "nextToken": "", "data": data}).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "GET":
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}', {}, now)
                if ex.method == "PATCH":
                    body = json.loads(ex.body_bytes.decode("utf-8"))
                    box_id = str(body["shipmentBoxIds"][0])
                    confirm_calls.append(box_id)
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {"code": 200, "data": {"responseCode": 0, "responseList": [{"shipmentBoxId": int(box_id), "succeed": True}]}}
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                return RawHttpResponse(404, b"{}", {}, now)

            ad = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=fake_cp)
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": ad}, master_repo=master, contract_id=cid)

            # 1. Day Start ingests order_1 and order_2
            ds = wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START")
            self.assertEqual(ds["status"], "SUCCESS")

            # 2. Pre-close refresh returns SUCCESS with ONLY order_2; order_1 detail read returns 503
            # -> order_2 proceeds normally (1 confirm), order_1 is HELD (0 confirms for 81001)!
            phase["step"] = "CLOSE_PARTIAL_OBS"
            res = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=True)
            self.assertIn("81001", detail_calls)
            self.assertEqual(confirm_calls, ["81002"])
            self.assertEqual(res["confirmed_count"], 1)
            self.assertEqual(res["held_unverified_orders"], 1)

            # 3. Now only order_1 remains un-frozen; pre-close refresh returns SUCCESS with []
            # -> detail check fails -> HELD with 0 additional confirms!
            phase["step"] = "CLOSE_EMPTY"
            res2 = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=True)
            self.assertEqual(res2["status"], "HELD")
            self.assertEqual(res2["confirmed_count"], 0)
            self.assertEqual(confirm_calls, ["81002"])

    def test_f10_residual_missing_invoice_or_dispatched_without_tracking_is_unverifiable(self) -> None:
        """F10 residual (HIGH): Missing invoiceNumber field or DEPARTURE/DELIVERING without tracking MUST be UNVERIFIABLE."""
        creds = CoupangCredentials("A0001", "ak", "sk")

        def make_ad(data_obj: dict) -> CoupangChannelAdapter:
            def _sender(ex: RawHttpExchange) -> RawHttpResponse:
                return RawHttpResponse(
                    200,
                    json.dumps({"code": 200, "data": data_obj}).encode("utf-8"),
                    {},
                    datetime.now(timezone.utc),
                )

            return CoupangChannelAdapter("CP01", creds, http_sender=_sender)

        # 1. Dispatched status (DEPARTURE) but invoiceNumber field omitted -> UNVERIFIABLE
        ad1 = make_ad({"orderId": 100, "shipmentBoxId": 888, "status": "DEPARTURE"})
        self.assertEqual(ad1.make_invoice_reconcile_fn()("888", "450000001234").status, "UNVERIFIABLE")

        # 2. Dispatched status (DELIVERING) with empty invoiceNumber -> UNVERIFIABLE
        ad2 = make_ad({"orderId": 100, "shipmentBoxId": 888, "status": "DELIVERING", "invoiceNumber": ""})
        self.assertEqual(ad2.make_invoice_reconcile_fn()("888", "450000001234").status, "UNVERIFIABLE")

        # 3. INSTRUCT status but invoiceNumber field completely omitted -> UNVERIFIABLE
        ad3 = make_ad({"orderId": 100, "shipmentBoxId": 888, "status": "INSTRUCT"})
        self.assertEqual(ad3.make_invoice_reconcile_fn()("888", "450000001234").status, "UNVERIFIABLE")

        # 4. INSTRUCT status with explicit empty invoiceNumber="" -> NOT_REGISTERED
        ad4 = make_ad({"orderId": 100, "shipmentBoxId": 888, "status": "INSTRUCT", "invoiceNumber": ""})
        self.assertEqual(ad4.make_invoice_reconcile_fn()("888", "450000001234").status, "NOT_REGISTERED")

    def test_f13_residual_naver_10day_initial_checkpoint_5min_overlap_and_kst_cutoff(self) -> None:
        """F13 residual (HIGH): Naver Day Start uses KST 10-day initial window + saves checkpoint;
        next Q sync reads checkpoint with 5-minute overlap up to new KST cutoff."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db = OperationsDB(tdir / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버본점")

            seen_changed_ranges: list[tuple[str, str]] = []

            def fake_nv(ex: RawHttpExchange) -> RawHttpResponse:
                now = datetime.now(timezone.utc)
                qs = parse_qs(urlparse(ex.url).query)
                if "last-changed-statuses" in ex.url:
                    seen_changed_ranges.append((qs["lastChangedFrom"][0], qs["lastChangedTo"][0]))
                    return RawHttpResponse(200, b'{"data":{"count":0,"lastChangeStatuses":[]}}', {}, now)
                return RawHttpResponse(
                    200,
                    b'{"data":{"contents":[],"pagination":{"page":1,"hasNext":false}}}',
                    {},
                    now,
                )

            ad = NaverChannelAdapter("NV01", NaverCredentials("cid", token_provider=lambda: "tok"), http_sender=fake_nv)
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": ad})

            cutoff1 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)
            ds = wf.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="DAY_START", cutoff_kst=cutoff1)
            self.assertEqual(ds["status"], "SUCCESS")
            # 10-day initial window -> 10 consecutive 24h chunks ending at cutoff1 (+09:00)
            self.assertEqual(len(seen_changed_ranges), 10)
            first_from = datetime.fromisoformat(seen_changed_ranges[0][0])
            last_to = datetime.fromisoformat(seen_changed_ranges[-1][1])
            self.assertEqual(last_to - first_from, timedelta(days=10))
            self.assertEqual(last_to, cutoff1)

            # Next Q sync at 11:00 KST MUST start from cutoff1 - 5 minutes (09:55 KST) up to 11:00 KST!
            seen_changed_ranges.clear()
            cutoff2 = datetime(2026, 12, 16, 11, 0, 0, tzinfo=KST)
            q_res = wf.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="Q", cutoff_kst=cutoff2)
            self.assertEqual(q_res["status"], "SUCCESS")
            self.assertEqual(len(seen_changed_ranges), 1)
            q_from = datetime.fromisoformat(seen_changed_ranges[0][0])
            q_to = datetime.fromisoformat(seen_changed_ranges[0][1])
            self.assertEqual(q_from, cutoff1 - timedelta(minutes=5))
            self.assertEqual(q_to, cutoff2)

    def test_f15_residual_and_f16_close_internal_read_under_p_work_with_http_attempts_and_envelopes_saved(self) -> None:
        """F15 residual (MEDIUM) & F16 (HIGH): Close internal refresh uses P01 (no separate Q02),
        records http_requests + http_attempts per HTTP call, and preserves all API envelopes in api_business_results."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db = OperationsDB(tdir / "ops.db")
            master = SqliteProductMasterRepo(tdir / "ProductMaster.db")
            cid = master.seed_from_config(
                {"products": [{"code": "SKU-F16", "name": "F16상품", "weight_g": 300, "dimensions_mm": [150, 150, 100]}]}
            )
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡본점")

            def fake_cp(ex: RawHttpExchange) -> RawHttpResponse:
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and "status=ACCEPT" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "message": "OK_ACCEPT_META",
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "96101",
                                        "shipmentBoxId": "86101",
                                        "status": "ACCEPT",
                                        "orderedAt": "2026-12-16T09:00:00+09:00",
                                        "receiver": {"name": "박영수", "safeNumber": "0502-3333-4444", "addr1": "대구"},
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-F16", "shippingCount": 1}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "GET":
                    return RawHttpResponse(
                        200,
                        json.dumps({"code": 200, "message": "OK_EMPTY_META", "nextToken": "", "data": []}).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "PATCH":
                    return RawHttpResponse(
                        200,
                        b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":86101,"succeed":true}]}}',
                        {},
                        now,
                    )
                return RawHttpResponse(404, b"{}", {}, now)

            ad = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=fake_cp)
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": ad}, master_repo=master, contract_id=cid)

            # 1. Day Start -> Q01
            ds = wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START")
            self.assertEqual(ds["status"], "SUCCESS")

            # 2. Partial Close P01 (with pre-close refresh) -> MUST NOT allocate Q02!
            cl = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=True)
            self.assertEqual(cl["confirmed_count"], 1)
            self.assertTrue(cl["work_code"].endswith("P01"))
            self.assertEqual(cl["pre_close_refresh"]["work_code"], cl["work_code"])

            with db.read_connection() as conn:
                # F15: Exactly ONE Q work (Q01) and ONE P work (P01)
                q_works = conn.execute("SELECT work_code FROM work_executions WHERE work_kind = 'Q'").fetchall()
                p_works = conn.execute("SELECT work_code FROM work_executions WHERE work_kind = 'P'").fetchall()
                self.assertEqual(len(q_works), 1)
                self.assertEqual(len(p_works), 1)

                # F15: Pre-close HTTP requests & attempts exist under P01-E01-REQxxx-Axx
                p_reqs = conn.execute(
                    "SELECT request_code FROM http_requests WHERE request_code LIKE '%-P01-E01-REQ%'"
                ).fetchall()
                p_atts = conn.execute(
                    "SELECT attempt_code, outcome, http_status FROM http_attempts WHERE attempt_code LIKE '%-P01-E01-REQ%'"
                ).fetchall()
                self.assertEqual(len(p_reqs), 3)
                self.assertEqual(len(p_atts), 3)
                self.assertTrue(all(a["outcome"] == "SUCCESS" and a["http_status"] == 200 for a in p_atts))

                # F16: All 14 stream envelopes (11 Day Start + 3 Pre-Close) preserved in api_business_results!
                env_count = conn.execute("SELECT COUNT(*) FROM api_business_results").fetchone()[0]
                self.assertGreaterEqual(env_count, 14)


if __name__ == "__main__":
    unittest.main()
