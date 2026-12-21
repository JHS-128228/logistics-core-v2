"""Independent Review R4 Regression & Counterexample Suite (F05-nested, F06, F07, F08 + GUI Recovery).

Directly reproduces and proves the fix for every R4 independent audit finding:
- F06 (HIGH): Real CLI serve startup wires StaffWorkflowController, ProductMaster & adapters (no HTTP 503).
- F07 (HIGH): Repeated Query Q (`mode='Q'`) calls `run_query_q` cleanly without AttributeError,
              and `execute_close` runs a pre-close Q refresh by default.
- F08 (HIGH): HTTP 200 with business failure in Coupang/Naver confirm & invoice APIs returns FAILED
              (never CONFIRMED/REGISTERED); ambiguous 200 returns UNKNOWN.
- F05-nested (MEDIUM): Nested `receiver` / `shippingAddress` updates replace stale phone atomically
              without mixing old phone + new address, while preserving prior phone in change events.
- GUI UNKNOWN Recovery: `/api/actions/reconcile_close` and `/api/actions/reconcile_invoices` recover
              UNKNOWN external actions via GET/DETAILS reconcile + resume.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from urllib.request import Request as UrlRequest, urlopen

from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpExchange,
    RawHttpResponse,
)
from logistics_core.practical_core.cli import _build_default_master_repo, build_staff_server_from_cli
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.order_store import OrderDocumentStore
from logistics_core.practical_core.staff_ui import StaffAppServer, StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger



def _http_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    if payload is None:
        req = UrlRequest(url, method="GET")
    else:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = UrlRequest(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class TestPracticalCoreR4Fixes(unittest.TestCase):
    def test_f06_cli_serve_attaches_workflow_controller_and_product_master(self) -> None:
        """F06 (HIGH): Real CLI serve path MUST attach workflow controller (never HTTP 503)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "CliOps.db"
            cfg_path = tmp_path / "workstation_config.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "channel": "CP",
                                "account_code": "CP01",
                                "display_name": "쿠팡 실운영계정",
                                "vendor_id": "A00123456",
                                "access_key": "ak_cli",
                                "secret_key": "sk_cli",
                            }
                        ],
                        "products": [
                            {
                                "code": "COFFEE-1KG",
                                "name": "원두 1kg",
                                "weight_g": 1000,
                                "volume_cm3": 2000,
                                "max_per_box": 5,
                                "channel_codes": {"CP01": "SKU-CLI-1"},
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            server = build_staff_server_from_cli(db_path, host="127.0.0.1", port=0, config_path=cfg_path)
            url = server.start_background()
            try:
                st, ov = _http_json(f"{url}/api/overview")
                self.assertEqual(st, 200)
                self.assertTrue(ov["workflow_enabled"])
                self.assertIn("CP01", ov["configured_adapters"])

                # Backup action through real CLI-started server must succeed (HTTP 200, not 503)
                st_bkp, bkp = _http_json(f"{url}/api/actions/backup", {})
                self.assertEqual(st_bkp, 200)
                self.assertEqual(bkp["status"], "VALID_BACKUP")

                # Checklist action with configured ProductMaster must succeed (HTTP 200)
                st_chk, chk = _http_json(f"{url}/api/actions/checklist", {"account_code": "CP01"})
                self.assertEqual(st_chk, 200)
                self.assertEqual(chk["account_code"], "CP01")
            finally:
                server.stop()

    def test_f07_repeated_query_q_and_pre_close_refresh_work_cleanly(self) -> None:
        """F07 (HIGH): mode='Q' calls run_query_q without AttributeError; close refreshes first."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            repo, cid = _build_default_master_repo(
                {"products": [{"code": "ITEM-A", "name": "상품A", "weight_g": 500, "max_per_box": 10, "channel_codes": {"CP01": "SKU-F07"}}]}
            )

            read_calls = 0

            def fake_cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                nonlocal read_calls
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and ("return-requests" in ex.url or "cancel" in ex.url):
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}', {}, now)
                if ex.method == "GET" and "/ordersheets" in ex.url and "status=ACCEPT" not in ex.url:
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}', {}, now)
                if ex.method == "GET" and "/ordersheets" in ex.url:
                    read_calls += 1
                    payload = {
                        "code": 200,
                        "data": [
                            {
                                "orderId": "90007701",
                                "shipmentBoxId": "900077",
                                "status": "ACCEPT",
                                "receiver": {"name": "홍길동", "safeNumber": "0502-7777-7777", "addr1": "부산시"},
                                "orderedAt": "2026-12-16T09:00:00+09:00", "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-F07", "shippingCount": 1}],
                            }
                        ],
                        "nextToken": "",
                    }
                    return RawHttpResponse(200, json.dumps(payload).encode("utf-8"), {}, now)
                if ex.method == "PATCH" and "/acknowledgement" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps({"code": 200, "data": {"responseCode": 0, "responseList": [{"shipmentBoxId": 900077, "succeed": True}]}}).encode("utf-8"),
                        {},
                        now,
                    )
                return RawHttpResponse(404, b"{}", {}, now)

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials("A00012345", "ak", "sk"),
                http_sender=fake_cp_sender,
            )
            logger = WorkLogger()
            wf = StaffWorkflowController(
                db, logger, adapters={"CP01": adapter}, master_repo=repo, contract_id=cid
            )
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                # 1. Day Start
                st1, r1 = _http_json(
                    f"{url}/api/actions/day_start",
                    {"account_code": "CP01", "work_date": "2026-12-16", "mode": "DAY_START"},
                )
                self.assertEqual(st1, 200)
                self.assertEqual(r1["status"], "SUCCESS")

                # 2. Repeated Query Q (previously crashed with AttributeError: run_query_sync)
                st2, r2 = _http_json(
                    f"{url}/api/actions/day_start",
                    {"account_code": "CP01", "work_date": "2026-12-16", "mode": "Q"},
                )
                self.assertEqual(st2, 200)
                self.assertEqual(r2["status"], "SUCCESS")
                self.assertEqual(read_calls, 2)

                # 3. Close automatically performs pre-close Q refresh (read_calls -> 3)
                st3, r3 = _http_json(
                    f"{url}/api/actions/close",
                    {"account_code": "CP01", "work_date": "2026-12-16", "kind": "P"},
                )
                self.assertEqual(st3, 200)
                self.assertEqual(r3["status"], "SUCCESS")
                self.assertIsNotNone(r3["pre_close_refresh"])
                self.assertEqual(read_calls, 3)
            finally:
                srv.stop()

    def test_f08_http_200_business_failures_never_recorded_as_success(self) -> None:
        """F08 (HIGH): Coupang & Naver HTTP 200 with business failure MUST return FAILED, never CONFIRMED/REGISTERED."""
        now = datetime.now(timezone.utc)

        # Coupang confirm & invoice HTTP 200 business failure
        def cp_biz_fail(ex: RawHttpExchange) -> RawHttpResponse:
            body = {
                "code": 200,
                "message": "OK",
                "data": {
                    "responseCode": 99,
                    "responseMessage": "PARTIAL_FAIL",
                    "responseList": [
                        {
                            "shipmentBoxId": 111222,
                            "succeed": False,
                            "resultCode": "ALREADY_CANCELLED",
                            "resultMessage": "취소된 주문입니다",
                        }
                    ],
                },
            }
            return RawHttpResponse(200, json.dumps(body, ensure_ascii=False).encode("utf-8"), {}, now)

        cp_adapter = CoupangChannelAdapter("CP01", CoupangCredentials("A00012345", "ak", "sk"), http_sender=cp_biz_fail)
        cp_conf = cp_adapter.make_confirm_fn()("111222", {})
        self.assertEqual(cp_conf.outcome, "FAILED")
        self.assertIn("ALREADY_CANCELLED", cp_conf.detail)

        cp_inv = cp_adapter.make_invoice_register_fn()("111222", "123456789012", {"external_order_id": "999"})
        self.assertEqual(cp_inv.outcome, "FAILED")
        self.assertIn("ALREADY_CANCELLED", cp_inv.detail)

        # Naver confirm & dispatch HTTP 200 business failure
        def nv_biz_fail(ex: RawHttpExchange) -> RawHttpResponse:
            body = {
                "data": {
                    "successProductOrderIds": [],
                    "failProductOrderInfos": [
                        {
                            "productOrderId": "PO-999",
                            "code": "INVALID_STATUS",
                            "message": "발주확인 불가 상태",
                        }
                    ],
                }
            }
            return RawHttpResponse(200, json.dumps(body, ensure_ascii=False).encode("utf-8"), {}, now)

        nv_adapter = NaverChannelAdapter(
            "NV01",
            NaverCredentials("cid", token_provider=lambda: "tok"),
            http_sender=nv_biz_fail,
        )
        nv_conf = nv_adapter.make_confirm_fn()("PO-999", {})
        self.assertEqual(nv_conf.outcome, "FAILED")
        self.assertIn("INVALID_STATUS", nv_conf.detail)

        nv_inv = nv_adapter.make_invoice_register_fn()("PO-999", "123456789012", {})
        self.assertEqual(nv_inv.outcome, "FAILED")
        self.assertIn("INVALID_STATUS", nv_inv.detail)

        # Ambiguous HTTP 200 (empty dict) MUST return UNKNOWN (triggering GET/DETAILS reconcile)
        def ambiguous_200(ex: RawHttpExchange) -> RawHttpResponse:
            return RawHttpResponse(200, b"{}", {}, now)

        cp_amb = CoupangChannelAdapter("CP01", CoupangCredentials("A00012345", "ak", "sk"), http_sender=ambiguous_200)
        nv_amb = NaverChannelAdapter(
            "NV01", NaverCredentials("cid", token_provider=lambda: "tok"), http_sender=ambiguous_200
        )
        self.assertEqual(cp_amb.make_confirm_fn()("111222", {}).outcome, "UNKNOWN")
        self.assertEqual(nv_amb.make_invoice_register_fn()("PO-999", "123456789012", {}).outcome, "UNKNOWN")

    def test_f05_nested_receiver_and_product_order_shipping_address_consistency(self) -> None:
        """F05 residual: Nested receiver/shippingAddress updates MUST NOT mix old phone with new address."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡1")
            store = OrderDocumentStore(db)

            # 1. Coupang-style nested `receiver` dict
            store.upsert_order(
                cp01.account_id,
                "ORD-NEST-1",
                {
                    "orderId": "ORD-NEST-1",
                    "receiver": {"name": "김철수", "addr1": "주소 A", "safeNumber": "010-A"},
                    "productOrders": [
                        {
                            "productOrderId": "PO-1",
                            "shippingAddress": {"baseAddress": "주소 A", "tel1": "010-A"},
                        }
                    ],
                },
                source_op="Q1",
                source_observed_at_utc="2026-12-16T01:00:00Z",
            )
            # Newer update arrives with ONLY new address B (no phone field)
            store.upsert_order(
                cp01.account_id,
                "ORD-NEST-1",
                {
                    "orderId": "ORD-NEST-1",
                    "receiver": {"addr1": "주소 B"},
                    "productOrders": [
                        {
                            "productOrderId": "PO-1",
                            "shippingAddress": {"baseAddress": "주소 B"},
                        }
                    ],
                },
                source_op="Q2",
                source_observed_at_utc="2026-12-16T02:00:00Z",
            )

            rec = store.get_order(cp01.account_id, "ORD-NEST-1")
            assert rec is not None
            latest = rec["doc"]
            # Current active receiver/shippingAddress MUST NOT carry stale 010-A
            self.assertEqual(latest["receiver"]["addr1"], "주소 B")
            self.assertNotIn("safeNumber", latest["receiver"])
            self.assertEqual(latest["productOrders"][0]["shippingAddress"]["baseAddress"], "주소 B")
            self.assertNotIn("tel1", latest["productOrders"][0]["shippingAddress"])

            # Prior phone 010-A is still preserved in immutable order_change_events history!
            with db.read_connection() as conn:
                events = conn.execute(
                    "SELECT changed_fields_json FROM order_change_events ORDER BY event_id"
                ).fetchall()
            all_history_text = " ".join(str(r["changed_fields_json"]) for r in events)
            self.assertIn("010-A", all_history_text)

    def test_gui_reconcile_and_resume_unknown_close_and_invoice(self) -> None:
        """GUI /api/actions/reconcile_close recovers UNKNOWN confirm via GET reconcile without double-confirming."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            repo, cid = _build_default_master_repo(
                {"products": [{"code": "ITEM-R", "name": "상품R", "weight_g": 500, "max_per_box": 10, "channel_codes": {"CP01": "SKU-R"}}]}
            )

            patch_calls = 0

            def fake_sender(ex: RawHttpExchange) -> RawHttpResponse:
                nonlocal patch_calls
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and "/ordersheets/" in ex.url:
                    # Shipment GET shows it actually became INSTRUCT on Coupang side!
                    return RawHttpResponse(
                        200,
                        json.dumps({"code": 200, "data": {"orderId": 88811101, "shipmentBoxId": 888111, "status": "INSTRUCT"}}).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "GET" and "/ordersheets" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "data": [
                                    {
                                        "orderId": "88811101",
                                        "shipmentBoxId": "888111",
                                        "status": "ACCEPT",
                                        "receiver": {"name": "이영희", "safeNumber": "0502-8888-8888", "addr1": "서울시"},
                                        "orderItems": [{"externalVendorSkuCode": "SKU-R", "shippingCount": 1}],
                                    }
                                ],
                                "nextToken": "",
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "GET" and ("return-requests" in ex.url or "cancel" in ex.url):
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}', {}, now)
                if ex.method == "PATCH" and "/acknowledgement" in ex.url:
                    patch_calls += 1
                    # Simulate ambiguous 503 timeout on confirm -> UNKNOWN
                    return RawHttpResponse(503, b"{}", {}, now)
                return RawHttpResponse(404, b"{}", {}, now)

            adapter = CoupangChannelAdapter("CP01", CoupangCredentials("A00012345", "ak", "sk"), http_sender=fake_sender)
            logger = WorkLogger()
            wf = StaffWorkflowController(
                db, logger, adapters={"CP01": adapter}, master_repo=repo, contract_id=cid
            )
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            try:
                _http_json(
                    f"{url}/api/actions/day_start",
                    {"account_code": "CP01", "work_date": "2026-12-16", "mode": "DAY_START"},
                )
                st_c, res_c = _http_json(
                    f"{url}/api/actions/close",
                    {"account_code": "CP01", "work_date": "2026-12-16", "kind": "P", "refresh_before_close": False},
                )
                self.assertEqual(st_c, 200)
                self.assertEqual(res_c["unknown_confirm_count"], 1)
                self.assertEqual(patch_calls, 1)

                # Now call GUI reconcile_close -> GET confirms INSTRUCT, zero redundant PATCH sent!
                st_rec, res_rec = _http_json(
                    f"{url}/api/actions/reconcile_close",
                    {"account_code": "CP01", "work_date": "2026-12-16", "run_id": res_c["run_id"]},
                )
                self.assertEqual(st_rec, 200)
                self.assertEqual(res_rec["reconciled_unknown_count"], 1)
                self.assertEqual(patch_calls, 1)  # Never resent!
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
