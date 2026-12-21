"""O01 Real-Time Korean Progress Logs & Post-Restart DB History Verification.

Verifies:
1. Real-time streaming during execution (on_log callback receives start, per-page counts,
   retry notice on 503->200, DB reflection summary with elapsed time, packing/checklist,
   close, Hanjin CSV export/import, and invoice registration logs in order).
2. Strict separation of GENERAL progress logs vs IMPORTANT_NOTICE alerts (plus secret scrubbing).
3. Post-restart history retrieval using existing OperationsDB work_executions/execution_attempts
   tables with a brand-new empty WorkLogger (zero new DB tables or log files).
4. Live localhost StaffAppServer /api/overview and dashboard HTML polling/KST/fallback hooks.
"""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import urlopen

from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    RawHttpExchange,
    RawHttpResponse,
)
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.staff_ui import (
    DASHBOARD_HTML,
    StaffAppServer,
    StaffWorkflowController,
    build_overview_payload,
)
from logistics_core.practical_core.work_log import WorkLogEntry, WorkLogger
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)


class _MasterStub:
    def __init__(self, code_map: dict[str, CodeLookup]) -> None:
        contract = FreightContract(
            contract_id=1,
            carrier_code="HANJIN",
            deduction_mm=100,
            max_size_mm=1700,
            max_weight_g=20000,
            default_band_code="C",
            bands=(("S", 600), ("A", 800), ("B", 1000), ("C", 1200)),
        )
        item = ItemPacking(
            item_id=10,
            manufacturer_box_qty=4,
            max_pack_qty=None,
            invoice_name="커피원두",
            checklist_name="커피원두",
            specs=(PackSpec(2, True, (250, 200, 150), 1000, "커피원두 2팩", "커피원두 2팩", None, None),),
            freight_rules=(FreightRule(2, "AUTO", None),),
            packing_group_id=None,
            dimensions_mm=(None, None, None),
            weight_g=None,
            category="음료",
            storage_location="A-01",
        )
        self._contract = contract
        self._items = (item,)
        self._code_map = code_map

    def read_codes(self, codes: tuple[str, ...], *, contract_id: int | None = None) -> MasterSnapshot:
        results = tuple(
            self._code_map.get(c, CodeLookup(code=c, status="NOT_FOUND", sales_product_id=None, product_name=None, components=()))
            for c in codes
        )
        return MasterSnapshot(
            identity="o01-test-master",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


def _make_cp_order(order_id: int, box_id: int, sku: str = "SKU-COFFEE", qty: int = 2) -> dict:
    return {
        "orderId": order_id,
        "shipmentBoxId": box_id,
        "status": "ACCEPT",
        "orderedAt": "2026-04-01T09:00:00",
        "receiver": {"name": "홍길동", "safeNumber": "0502-1111-2222", "addr1": "서울시 강남구", "postCode": "06000"},
        "orderItems": [
            {
                "vendorItemId": 999001,
                "externalVendorSkuCode": sku,
                "shippingCount": qty,
                "sellerProductName": "커피원두",
            }
        ],
    }


class TestO01LiveProgressLogs(unittest.TestCase):
    def test_realtime_streaming_pages_retry_packing_close_hanjin_and_restart_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            streamed: list[WorkLogEntry] = []
            logger = WorkLogger(on_log=streamed.append)

            # Transport: ACCEPT page 1 fails once with 503 then succeeds (nextToken='P2'),
            # page 2 succeeds (no nextToken); other streams return empty; confirm succeeds.
            accept_p1_calls = {"n": 0}
            order_before_transport: list[int] = []

            def transport(ex: RawHttpExchange) -> RawHttpResponse:
                method, url = ex.method, ex.url
                order_before_transport.append(len(streamed))
                if method == "GET" and "status=ACCEPT" in url and "nextToken=P2" not in url:
                    accept_p1_calls["n"] += 1
                    if accept_p1_calls["n"] == 1:
                        return RawHttpResponse(status=503, body=b'{"message":"temporary overload"}', headers={})
                    payload = {
                        "code": 200,
                        "data": [_make_cp_order(1001, 5001, "SKU-COFFEE", 2)],
                        "nextToken": "P2",
                    }
                    return RawHttpResponse(status=200, body=json.dumps(payload).encode("utf-8"), headers={})
                if method == "GET" and "status=ACCEPT" in url and "nextToken=P2" in url:
                    payload = {
                        "code": 200,
                        "data": [_make_cp_order(1002, 5002, "SKU-UNMAPPED", 2)],
                        "nextToken": "",
                    }
                    return RawHttpResponse(status=200, body=json.dumps(payload).encode("utf-8"), headers={})
                if method == "GET":
                    return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": [], "nextToken": ""}).encode("utf-8"), headers={})
                if method == "PATCH":
                    return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": {"responseCode": 0}}).encode("utf-8"), headers={})
                return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": {}}).encode("utf-8"), headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(
                    vendor_id="A001",
                    access_key="ak_secret_value",
                    secret_key="sk_secret_value",
                ),
                http_sender=transport,
                allow_live_writes=True,
            )
            master = _MasterStub(
                {
                    "SKU-COFFEE": CodeLookup(
                        code="SKU-COFFEE",
                        status="FOUND",
                        sales_product_id=100,
                        product_name="커피원두",
                        components=(Component(item_id=10, item_name="커피원두", quantity=1, base_unit="팩", display_order=1),),
                    )
                }
            )
            ctrl = StaffWorkflowController(db, logger, adapters={"CP01": adapter}, master_repo=master)
            # Auto-bound logger on adapter
            self.assertIs(adapter.logger, logger)

            work_date = date(2026, 4, 1)
            sync_res = ctrl.run_day_start_or_sync("CP01", work_date, mode="DAY_START", scope="AUTO")
            self.assertIn(sync_res["status"], ("SUCCESS", "PARTIAL"))

            # Start log was emitted BEFORE the very first HTTP transport call
            self.assertGreaterEqual(order_before_transport[0], 1)
            msgs = [e.message_ko for e in streamed]
            self.assertTrue(any("주문조회 시작" in m for m in msgs), msgs)
            self.assertTrue(any("재시도 중" in m for m in msgs), msgs)
            self.assertTrue(any("쿠팡 결제완료(ACCEPT) 페이지 수신 완료 (1건)" in m for m in msgs), msgs)
            self.assertGreaterEqual(sum(1 for m in msgs if "쿠팡 결제완료(ACCEPT) 페이지 수신 완료 (1건)" in m), 2, msgs)
            self.assertTrue(any("소요 " in m and "초)" in m for m in msgs), msgs)

            # Packing & checklist logs (1 planned + 1 held -> IMPORTANT_NOTICE)
            chk = ctrl.generate_checklist("CP01")
            self.assertEqual(chk["planned_deliveries"], 1)
            self.assertEqual(chk["held_deliveries"], 1)
            self.assertTrue(any(e.phase == "PACKING" and "체크리스트 생성 완료" in e.message_ko for e in streamed))
            self.assertTrue(
                any(
                    e.category == "IMPORTANT_NOTICE" and e.phase == "PACKING" and "포장 보류" in e.message_ko
                    for e in streamed
                )
            )

            # Close (P) + Hanjin CSV export + Hanjin result import (with 1 rejected row)
            close_res = ctrl.execute_close("CP01", work_date, "P", refresh_before_close=True)
            self.assertEqual(close_res["status"], "SUCCESS")
            run_id = int(close_res["run_id"])
            self.assertTrue(any(e.phase == "CLOSE" and "부분마감(P) 시작" in e.message_ko for e in streamed))

            fname, csv_bytes, row_cnt = ctrl.export_hanjin_csv_bytes(run_id)
            self.assertEqual(row_cnt, 1)
            self.assertTrue(csv_bytes)
            self.assertTrue(any(e.phase == "HANJIN" and "한진 CSV 생성 완료" in e.message_ko for e in streamed))

            imp_res = ctrl.import_hanjin_rows(
                run_id,
                [{"box_uid": "UNKNOWN_BOX_UID", "tracking_no": "1234567890"}],
            )
            self.assertEqual(len(imp_res["rejected_rows"]), 1)
            self.assertTrue(any(e.phase == "HANJIN" and "한진 송장결과 반영 완료" in e.message_ko for e in streamed))
            self.assertTrue(
                any(e.category == "IMPORTANT_NOTICE" and e.phase == "HANJIN" and "반려 1건" in e.message_ko for e in streamed)
            )

            # Secret scrubbing check across all logged messages
            for e in streamed:
                self.assertNotIn("ak_secret_value", e.message_ko)
                self.assertNotIn("sk_secret_value", e.message_ko)

            # Post-restart simulation: brand-new empty WorkLogger, same OperationsDB
            fresh_logger = WorkLogger()
            overview_after_restart = build_overview_payload(db, fresh_logger, workflow=ctrl)
            self.assertEqual(overview_after_restart["logs"]["general"], [])
            self.assertEqual(overview_after_restart["logs"]["important_notices"], [])
            hist = overview_after_restart["logs"]["persisted_history"]
            self.assertGreaterEqual(len(hist), 2)
            self.assertTrue(any(h["work_kind"] == "Q" and h["status"] in ("SUCCESS", "PARTIAL") for h in hist))
            self.assertTrue(any(h["work_kind"] == "P" and h["status"] == "SUCCESS" for h in hist))

            # Verify zero new tables were added for logging
            with db.read_connection() as conn:
                tables = {
                    str(r["name"])
                    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                }
            self.assertNotIn("work_logs", tables)
            self.assertNotIn("ui_logs", tables)

    def test_http_overview_and_dashboard_html_live_polling_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")
            logger = WorkLogger()
            logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code="NV01",
                message_ko="[NV01] 주문조회 시작 (전체 조회, 기준시각 09:00:00)",
            )
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0)
            srv.start_background()
            try:
                with urlopen(f"{srv.base_url}/", timeout=5) as resp:
                    html = resp.read().decode("utf-8")
                self.assertIn("fmtKst", html)
                self.assertIn("persisted_history", html)
                self.assertIn("activeActions > 0 ? 1000 : 3000", html)

                with urlopen(f"{srv.base_url}/api/overview", timeout=5) as resp:
                    ov = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(ov["logs"]["general"]), 1)
                self.assertIn("persisted_history", ov["logs"])
            finally:
                srv.stop()


    def test_o01_01_inflight_invoice_logs_and_o01_02_persistent_history_panel(self) -> None:
        """O01-01: Verify invoice start/progress/resume logs stream IN-FLIGHT before completion.
        O01-02: Verify persisted DB history stays visible in dedicated #historyLogs even after new live logs arrive.
        """
        from logistics_core.practical_core.invoice_service import (
            InvoiceRegisterAttemptResult,
            InvoiceService,
        )

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            logger = WorkLogger()

            def transport(ex: RawHttpExchange) -> RawHttpResponse:
                if ex.method == "GET" and "status=ACCEPT" in ex.url:
                    return RawHttpResponse(
                        status=200,
                        body=json.dumps({"code": 200, "data": [_make_cp_order(2001, 6001, "SKU-COFFEE", 2)], "nextToken": ""}).encode(),
                        headers={},
                    )
                if ex.method == "PATCH":
                    return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": {"responseCode": 0}}).encode(), headers={})
                return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": [], "nextToken": ""}).encode(), headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=transport,
                allow_live_writes=True,
            )
            master = _MasterStub(
                {
                    "SKU-COFFEE": CodeLookup(
                        code="SKU-COFFEE",
                        status="FOUND",
                        sales_product_id=100,
                        product_name="커피원두",
                        components=(Component(item_id=10, item_name="커피원두", quantity=1, base_unit="팩", display_order=1),),
                    )
                }
            )
            ctrl = StaffWorkflowController(db, logger, adapters={"CP01": adapter}, master_repo=master)
            work_date = date(2026, 4, 2)
            ctrl.run_day_start_or_sync("CP01", work_date, mode="DAY_START", scope="AUTO")
            close_res = ctrl.execute_close("CP01", work_date, "P", refresh_before_close=True)
            run_id = int(close_res["run_id"])

            imp = ctrl.import_hanjin_rows(
                run_id,
                [{"run_id": run_id, "revision_no": 1, "delivery_key": "6001", "box_seq": 1, "tracking_no": "412345678901"}],
            )
            self.assertEqual(len(imp["ready_delivery_keys"]), 1)

            # Simulate restart with fresh logger + live StaffAppServer
            fresh_logger = WorkLogger()
            inv_svc = InvoiceService(db, alloc, logger=fresh_logger)
            srv = StaffAppServer(db, fresh_logger, host="127.0.0.1", port=0)
            srv.start_background()
            try:
                # Gate external invoice call so we can inspect /api/overview WHILE IT IS IN FLIGHT
                entered = threading.Event()
                release = threading.Event()
                outcome_holder: list[object] = []

                def slow_register_fail(dkey: str, track: str, payload: dict) -> InvoiceRegisterAttemptResult:
                    entered.set()
                    release.wait(timeout=5)
                    return InvoiceRegisterAttemptResult(outcome="FAILED", detail="TEMP_ERR")

                th = threading.Thread(
                    target=lambda: outcome_holder.append(
                        inv_svc.register_invoices_for_run("CP01", work_date, run_id, register_fn=slow_register_fail)
                    )
                )
                th.start()
                self.assertTrue(entered.wait(timeout=5))

                # O01-01: While external register_fn is still blocked, /api/overview MUST already have the start log!
                with urlopen(f"{srv.base_url}/api/overview", timeout=5) as resp:
                    ov_inflight = json.loads(resp.read().decode("utf-8"))
                inflight_msgs = [e["message_ko"] for e in ov_inflight["logs"]["general"]]
                self.assertTrue(any("송장등록 시작" in m for m in inflight_msgs), inflight_msgs)

                # O01-02: Even though new live logs exist in this restarted session, persisted_history is ALSO returned
                self.assertGreaterEqual(len(ov_inflight["logs"]["persisted_history"]), 2)

                release.set()
                th.join(timeout=5)

                # Resume the failed invoice and verify resume progress logs
                resumed = inv_svc.resume_invoice_registration(
                    "CP01",
                    run_id,
                    register_fn=lambda dk, tr, pl: InvoiceRegisterAttemptResult(outcome="REGISTERED", detail="OK"),
                )
                self.assertEqual(resumed.status, "SUCCESS")
                all_msgs = [e.message_ko for e in fresh_logger.snapshot()]
                self.assertTrue(any("송장등록 진행 중 (1/1건" in m for m in all_msgs), all_msgs)
                self.assertTrue(any("송장등록 재개 시작" in m for m in all_msgs), all_msgs)
                self.assertTrue(any("송장등록 재개 진행 중 (1/1건" in m for m in all_msgs), all_msgs)
                self.assertTrue(any("송장등록 재개 완료" in m and "소요 " in m for m in all_msgs), all_msgs)

                # Verify HTML has dedicated #historyLogs section independent of live logs
                with urlopen(f"{srv.base_url}/", timeout=5) as resp:
                    html = resp.read().decode("utf-8")
                self.assertIn('id="historyLogs"', html)
                self.assertIn("최근 DB 작업 이력 (프로그램 재실행 전후 유지)", html)
            finally:
                srv.stop()

    def test_o04_staff_friendly_error_explanations_next_actions_and_dashboard_rendering(self) -> None:
        """O04: Verify Korean error causes, next_action_ko, guidance_ko surfacing, auto-recoverable vs action-needed,
        separation of technical details, and dashboard HTML hooks (no raw JSON default banner).
        """
        from logistics_core.practical_core.invoice_service import (
            InvoiceRegisterAttemptResult,
            InvoiceService,
        )
        from logistics_core.practical_core.work_log import explain_error_ko, status_label_ko

        # 1) Core error categories & auto-recoverable distinction
        cause_auth, act_auth, auto_auth = explain_error_ko("HTTP_401_UNAUTHORIZED")
        self.assertIn("인증", cause_auth)
        self.assertIn("API 키", act_auth)
        self.assertFalse(auto_auth)

        cause_503, act_503, auto_503 = explain_error_ko("HTTP_503")
        self.assertIn("응답하지 않거나", cause_503)
        self.assertTrue(auto_503)

        cause_sku, act_sku, auto_sku = explain_error_ko("UNMAPPED_SKU")
        self.assertIn("상품 마스터", cause_sku)
        self.assertIn("체크리스트", act_sku)
        self.assertFalse(auto_sku)

        self.assertEqual(status_label_ko("SUCCESS"), "완료")
        self.assertEqual(status_label_ko("PARTIAL"), "부분 완료")
        self.assertEqual(status_label_ko("FAILED"), "실패")
        self.assertEqual(status_label_ko("UNKNOWN"), "미확인")

        # 2) Invoice UNKNOWN notice separates staff explanation/next_action_ko from technical details
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")
            logger = WorkLogger()

            def transport(ex: RawHttpExchange) -> RawHttpResponse:
                if ex.method == "GET" and "status=ACCEPT" in ex.url:
                    return RawHttpResponse(
                        status=200,
                        body=json.dumps({"code": 200, "data": [_make_cp_order(3001, 7001, "SKU-COFFEE", 2)], "nextToken": ""}).encode(),
                        headers={},
                    )
                if ex.method == "PATCH":
                    return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": {"responseCode": 0}}).encode(), headers={})
                return RawHttpResponse(status=200, body=json.dumps({"code": 200, "data": [], "nextToken": ""}).encode(), headers={})

            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=transport,
                allow_live_writes=True,
            )
            master = _MasterStub(
                {
                    "SKU-COFFEE": CodeLookup(
                        code="SKU-COFFEE",
                        status="FOUND",
                        sales_product_id=100,
                        product_name="커피원두",
                        components=(Component(item_id=10, item_name="커피원두", quantity=1, base_unit="팩", display_order=1),),
                    )
                }
            )
            ctrl = StaffWorkflowController(db, logger, adapters={"CP01": adapter}, master_repo=master)
            work_date = date(2026, 4, 3)
            ctrl.run_day_start_or_sync("CP01", work_date, mode="DAY_START", scope="AUTO")
            close_res = ctrl.execute_close("CP01", work_date, "P", refresh_before_close=True)
            run_id = int(close_res["run_id"])
            ctrl.import_hanjin_rows(
                run_id,
                [{"run_id": run_id, "revision_no": 1, "delivery_key": "7001", "box_seq": 1, "tracking_no": "412345678999"}],
            )
            inv_svc = InvoiceService(db, alloc, logger=logger)
            inv_svc.register_invoices_for_run(
                "CP01",
                work_date,
                run_id,
                register_fn=lambda dk, tr, pl: InvoiceRegisterAttemptResult(outcome="UNKNOWN", detail="HTTP_503"),
            )
            unk_notices = [
                e for e in logger.important_notices()
                if e.phase == "INVOICE" and "송장등록 결과 미확인" in e.message_ko
            ]
            self.assertEqual(len(unk_notices), 1)
            n = unk_notices[0]
            self.assertIn("보류했습니다", n.message_ko)
            self.assertIsNotNone(n.next_action_ko)
            self.assertIn("송장 상태 재확인 및 재개", n.next_action_ko or "")
            self.assertEqual(n.details.get("delivery_key"), "7001")
            self.assertEqual(n.details.get("technical_detail"), "HTTP_503")

        # 3) Dashboard HTML renders next_action_ko, badges, collapsed tech info, and business-status banner
        self.assertIn("권장 조치:", DASHBOARD_HTML)
        self.assertIn("자동 복구 대상", DASHBOARD_HTML)
        self.assertIn("직원 조치 필요", DASHBOARD_HTML)
        self.assertIn("기술 정보 보기", DASHBOARD_HTML)
        self.assertIn("기술 응답 보기", DASHBOARD_HTML)
        self.assertNotIn("(res.ok ? '완료: ' : '오류: ') + JSON.stringify(data)", DASHBOARD_HTML)

    def test_o04_01_02_03_server_exception_rejected_disconnect_and_recovery_buttons(self) -> None:
        """O04-01: Unconfigured adapter exception returns Korean error_ko/next_action_ko and emits IMPORTANT_NOTICE.
        O04-02: REJECTED maps to error class (st-err) & Korean '반려'; disconnect catch warns against blind resend.
        O04-03: Recent runs expose account_code and dashboard wires reconcile_close & reconcile_invoices buttons.
        """
        from urllib.error import HTTPError
        from urllib.request import Request as UrlRequest

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")
            logger = WorkLogger()
            # Intentionally attach controller WITHOUT any adapter for CP01
            ctrl = StaffWorkflowController(db, logger, adapters={})
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=ctrl)
            srv.start_background()
            try:
                req = UrlRequest(
                    f"{srv.base_url}/api/actions/day_start",
                    data=json.dumps({"account_code": "CP01", "work_date": "2026-04-04", "mode": "DAY_START"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(req, timeout=5)
                self.assertEqual(ctx.exception.code, 400)
                err_body = json.loads(ctx.exception.read().decode("utf-8"))
                self.assertEqual(err_body["status"], "FAILED")
                self.assertIn("어댑터", err_body["error_ko"])
                self.assertIn("API 키", err_body["next_action_ko"])

                # IMPORTANT_NOTICE must also be recorded in WorkLogger
                notices = logger.important_notices()
                self.assertEqual(len(notices), 1)
                self.assertEqual(notices[0].account_code, "CP01")
                self.assertIn("어댑터", notices[0].message_ko)
                self.assertIsNotNone(notices[0].next_action_ko)
                self.assertIn("NO_ADAPTER_CONFIGURED:CP01", str(notices[0].details.get("error_code")))
            finally:
                srv.stop()

        # O04-02: REJECTED error handling & local server disconnect guidance
        self.assertIn("REJECTED: '반려'", DASHBOARD_HTML)
        self.assertIn("st === 'REJECTED'", DASHBOARD_HTML)
        self.assertIn("로컬 서버와 연결이 끊겼습니다", DASHBOARD_HTML)
        self.assertIn("임의로 재전송하지 말고", DASHBOARD_HTML)

        # O04-03: Reconcile & resume buttons wired directly to existing endpoints
        self.assertIn("/api/actions/reconcile_close", DASHBOARD_HTML)
        self.assertIn("마감 재확인·재개", DASHBOARD_HTML)
        self.assertIn("/api/actions/reconcile_invoices", DASHBOARD_HTML)
        self.assertIn("송장 재확인·재개", DASHBOARD_HTML)


    def test_single_env_file_autoload_and_company_display_name(self) -> None:
        """Single .env auto-loads keys, formats '쿠팡01/네이버01 회사상호명', and updates existing DB display_name."""
        from logistics_core.practical_core.cli import build_staff_server_from_cli

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            db_path = tmp_dir / "ops_env.db"
            env_path = tmp_dir / ".env"
            env_path.write_text(
                "\ufeff# 단일 env 테스트\n"
                "COMPANY_NAME=\"테스트상호\"\n"
                "COUPANG_VENDOR_ID=A00123456\n"
                "COUPANG_ACCESS_KEY=ak-test\n"
                "COUPANG_SECRET_KEY=sk-test\n"
                "NAVER_CLIENT_ID=nv-cid-1\n"
                "NAVER_CLIENT_SECRET=nv-csec-1\n"
                "CP02_VENDOR_ID=A00999999\n"
                "CP02_ACCESS_KEY=ak-2\n"
                "CP02_SECRET_KEY=sk-2\n"
                "CP02_COMPANY_NAME=세컨드상호\n",
                encoding="utf-8",
            )

            # Auto-detects sibling .env next to db_path without passing --env-file
            server = build_staff_server_from_cli(db_path, port=0)
            self.assertIn("CP01", server.workflow.adapters)
            self.assertIn("NV01", server.workflow.adapters)
            self.assertIn("CP02", server.workflow.adapters)

            with server.db.read_connection() as conn:
                rows = {
                    r["account_code"]: r["display_name"]
                    for r in conn.execute("SELECT account_code, display_name FROM accounts").fetchall()
                }
            self.assertEqual(rows["CP01"], "쿠팡01 테스트상호")
            self.assertEqual(rows["NV01"], "네이버01 테스트상호")
            self.assertEqual(rows["CP02"], "쿠팡02 세컨드상호")

            # Editing display_name in .env refreshes existing DB row while keeping CP01 code intact
            env_path.write_text(
                "COMPANY_NAME=테스트상호\n"
                "COUPANG_VENDOR_ID=A00123456\n"
                "COUPANG_ACCESS_KEY=ak-test\n"
                "COUPANG_SECRET_KEY=sk-test\n"
                "COUPANG_DISPLAY_NAME=쿠팡01 변경상호\n",
                encoding="utf-8",
            )
            server.stop()
            server2 = build_staff_server_from_cli(db_path, port=0, env_file=env_path)
            try:
                with server2.db.read_connection() as conn:
                    cp01_name = conn.execute(
                        "SELECT display_name FROM accounts WHERE account_code = 'CP01'"
                    ).fetchone()["display_name"]
                self.assertEqual(cp01_name, "쿠팡01 변경상호")
                from logistics_core.practical_core.staff_ui import DASHBOARD_HTML
                self.assertIn("${a.display_name} [${a.account_code}]", DASHBOARD_HTML)
            finally:
                server2.stop()



    def test_stored_orders_list_and_detail_endpoints(self) -> None:
        """GET /api/orders & /api/orders/detail serve Coupang/Naver stored orders from local DB (0 API calls)."""
        import urllib.request
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.staff_ui import StaffAppServer

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "orders_ui.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            cp01 = alloc.register_account("CP", "쿠팡01 우리상사")
            nv01 = alloc.register_account("NV", "네이버01 우리상사")

            store.upsert_order(
                cp01.account_id,
                "CP-ORD-1001",
                {
                    "orderId": "CP-ORD-1001",
                    "status": "ACCEPT",
                    "receiver": {"name": "김철수", "safeNumber": "0502-1111-2222", "postCode": "50612", "addr1": "경남 양산시", "addr2": "101호"},
                    "orderItems": [{"sellerProductName": "원두커피 1kg", "externalVendorSkuCode": "SKU-CF1", "shippingCount": 2}],
                },
                source_op="DAY_START",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )
            store.upsert_order(
                nv01.account_id,
                "NV-ORD-2001",
                {
                    "orderId": "NV-ORD-2001",
                    "orderStatus": "PAYED",
                    "productOrders": [
                        {
                            "productOrderId": "PO-1",
                            "productName": "드립백 세트",
                            "productOption": "블랙 30입",
                            "sellerProductCode": "SKU-DB30",
                            "quantity": 3,
                            "shippingAddress": {"name": "이영희", "tel1": "010-3333-4444", "zipCode": "06000", "baseAddress": "서울 강남구"},
                        }
                    ],
                },
                source_op="DAY_START",
                source_observed_at_utc="2026-12-17T01:05:00Z",
            )

            srv = StaffAppServer(db, WorkLogger(), host="127.0.0.1", port=0)
            url = srv.start_background()
            try:
                import urllib.parse
                with urllib.request.urlopen(f"{url}/api/orders?q=" + urllib.parse.quote("드립백")) as resp:
                    lst = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(lst["total"], 1)
                self.assertEqual(lst["orders"][0]["external_order_id"], "NV-ORD-2001")
                self.assertEqual(lst["orders"][0]["receiver_name"], "이영희")
                self.assertEqual(lst["orders"][0]["total_qty"], 3)

                with urllib.request.urlopen(f"{url}/api/orders/detail?account_code=CP01&order_id=CP-ORD-1001") as resp:
                    det = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(det["display_name"], "쿠팡01 우리상사")
                self.assertEqual(det["summary"]["receiver_name"], "김철수")
                self.assertEqual(det["summary"]["items"][0]["sku"], "SKU-CF1")
                self.assertEqual(det["doc"]["orderId"], "CP-ORD-1001")
            finally:
                srv.stop()



    def test_naver_future_checkpoint_and_failed_range_self_heal(self) -> None:
        """Live KST cutoff never exceeds now; stale future 23:59:59 checkpoint/failed-range self-heals."""
        from datetime import date, datetime
        from logistics_core.practical_core.channel_adapters import KST, NaverChannelAdapter, NaverCredentials, RawHttpResponse
        from logistics_core.practical_core.order_store import OrderDocumentStore
        from logistics_core.practical_core.staff_ui import StaffWorkflowController

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "nv_heal.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("NV", "Naver")
            nv01 = alloc.register_account("NV", "네이버01 테스트")

            # Seed stale future 23:59:59 checkpoint + future pending_failed_range (exact live bug state)
            store.update_checkpoint(
                nv01.account_id,
                "NV_CHANGED",
                status="FAILED",
                required_scope={
                    "max_succeeded_end": "2026-12-17T23:59:59+09:00",
                    "pending_failed_ranges": [
                        {"start": "2026-12-17T23:54:59+09:00", "end": "2026-12-17T23:59:59+09:00"}
                    ],
                },
                checkpoint_cursor="2026-12-17T23:59:59+09:00",
                work_id=None,
            )

            seen_urls: list[str] = []
            def _sender(ex):
                seen_urls.append(ex.url)
                return RawHttpResponse(status=200, body=b'{"data":{"count":0,"lastChangeStatuses":[]}}', headers={})

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials(client_id="cid", token_provider=lambda: "tok"),
                http_sender=_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            now_kst = datetime(2026, 12, 17, 11, 20, 0, 654321, tzinfo=KST)
            res = wf.run_day_start_or_sync("NV01", date(2026, 12, 17), mode="Q", cutoff_kst=now_kst)
            self.assertEqual(res["status"], "SUCCESS")
            self.assertEqual(len(seen_urls), 1)
            self.assertNotIn("23%3A54%3A59", seen_urls[0])
            self.assertIn("11%3A20%3A00", seen_urls[0])

            # Confirm stale future pending_failed_range and cursor were healed in DB
            cp = store.get_checkpoint_details(nv01.account_id)["NV_CHANGED"]
            self.assertEqual(cp["pending_failed_ranges"], [])
            self.assertTrue(str(cp["checkpoint_cursor"]).startswith("2026-12-17T11:20:00"))



    def test_naver_empty_200_without_data_key_succeeds_zero_rows(self) -> None:
        """Naver Commerce API returns HTTP 200 {timestamp, traceId} with no `data` when 0 orders changed."""
        from datetime import date, datetime
        from logistics_core.practical_core.channel_adapters import KST, NaverChannelAdapter, NaverCredentials, RawHttpResponse
        from logistics_core.practical_core.staff_ui import StaffWorkflowController

        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "nv_empty200.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버01 테스트")

            def _sender(ex):
                return RawHttpResponse(
                    status=200,
                    body=b'{"timestamp":"2026-12-17T11:29:20.000+09:00","traceId":"abc123"}',
                    headers={},
                )

            adapter = NaverChannelAdapter(
                "NV01",
                NaverCredentials(client_id="cid", token_provider=lambda: "tok"),
                http_sender=_sender,
            )
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            res = wf.run_day_start_or_sync(
                "NV01", date(2026, 12, 17), mode="Q", cutoff_kst=datetime(2026, 12, 17, 11, 29, 20, tzinfo=KST)
            )
            self.assertEqual(res["status"], "SUCCESS")
            self.assertEqual(res["failed_attempts"], 0)
            self.assertEqual(res["orders_inserted"], 0)



    def test_legacy_products_db_repo_checklist_and_clear_notices(self) -> None:
        """Legacy ProductsDB.db (`products` table) connects read-only, calculates full-box/packs/freight S~E, and /api/notices/clear dismisses UI notices."""
        import sqlite3
        import urllib.request
        from logistics_core.practical_core.cli import build_staff_server_from_cli
        from logistics_core.practical_core.order_store import OrderDocumentStore

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            pdb = tmp_dir / "ProductsDB.db"
            conn = sqlite3.connect(str(pdb))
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
            conn.execute(
                "INSERT INTO products VALUES (0, 'A-1', '테스트 티슈 4팩', '티슈4P', '생활', '제조사A', 'B', 10, 4, 100, 1, NULL, 'G-1')"
            )
            conn.execute(
                "INSERT INTO products VALUES (1, 'B-2', '테스트 키친타올', '키친2P', '생활', '제조사A', '', 6, 2, 120, 1, NULL, 'G-1')"
            )
            conn.commit()
            conn.close()

            ops_db = tmp_dir / "ops.db"
            srv = build_staff_server_from_cli(ops_db, port=0, master_db_path=pdb)
            self.assertTrue(getattr(srv.workflow.master_repo, "read_only", False))

            alloc = IdentifierAllocator(srv.db)
            store = OrderDocumentStore(srv.db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡01 테스트")
            store.upsert_order(
                cp01.account_id,
                "CP-ORD-A1",
                {
                    "orderId": "CP-ORD-A1",
                    "shipmentBoxId": "SB-A1",
                    "status": "ACCEPT",
                    "receiver": {"name": "홍길동", "safeNumber": "0502-0000-1111", "postCode": "50612", "addr1": "경남 양산시"},
                    "orderItems": [{"externalVendorSkuCode": "A-1", "shippingCount": 3}],
                },
                source_op="DAY_START",
                source_observed_at_utc="2026-12-17T01:00:00Z",
            )

            chk = srv.workflow.generate_checklist("CP01")
            self.assertEqual(chk["held_deliveries"], 0)
            self.assertEqual(chk["total_boxes"], 2)
            self.assertIn("티슈4P 10PACK [완박스]", chk["checklist_text"])
            self.assertIn("티슈4P 2PACK", chk["checklist_text"])
            self.assertIn("운임:B", chk["checklist_text"])

            # Verify /api/notices/clear clears in-memory IMPORTANT_NOTICE entries
            srv.logger.emit(level="WARNING", category="IMPORTANT_NOTICE", phase="QUERY", account_code="CP01", message_ko="테스트 통지")
            self.assertGreaterEqual(len(srv.logger.important_notices()), 1)
            url = srv.start_background()
            try:
                req = urllib.request.Request(f"{url}/api/notices/clear", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(res["status"], "OK")
                self.assertGreaterEqual(res["cleared"], 1)
                self.assertEqual(len(srv.logger.important_notices()), 0)
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
