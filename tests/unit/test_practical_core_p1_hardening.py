"""Regression tests for P1 Hardening & 11st Logging Fixes (v15.32+ hardening).

Covers:
1. 11st (ST) transport/HTTP/XML-parse failure logs emit IMPORTANT_NOTICE + WARNING with unpacked
   Korean cause/next_action_ko (never raw tuple repr) and appear in /api/overview notices;
   invoice reconcile returns UNVERIFIABLE.
2. CLI path isolation: isolated temp DBs never climb to ../CompanyData, while a DB inside
   CompanyData/database/ properly auto-discovers CompanyData/env/allenv.env & sibling ProductsDB.db.
3. CLI serve RuntimeOwnerLock: blocks duplicate live process on same DB (ActiveOwnerLockError)
   and releases cleanly on server.stop().
4. Local HTTP POST security: blocks cross-site Origin / Sec-Fetch-Site / invalid Host (403),
   non-JSON Content-Type (415), and oversized Content-Length (413), while allowing same-origin JSON.
5. _compute_today_summary(): never caches broken 0-count on master_repo error (summary_incomplete=True),
   and invalidates cache when ProductsDB.db file changes on disk.
6. reporting.py JOIN aggregation: handles account-scoped & global shipment_item_lines / post_dispatch_events.
7. UI safety markers: live_writes_enabled/live_write_accounts in overview, writeModeBadge, and
   confirmation dialogs on single & combined invoice registration.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import http.client
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
import urllib.error
import urllib.request

from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    ElevenStChannelAdapter,
    ElevenStCredentials,
    RawHttpResponse,
)
from logistics_core.practical_core.cli import build_staff_server_from_cli
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.ops_safety import ActiveOwnerLockError
from logistics_core.practical_core.order_store import OrderDocumentStore
from logistics_core.practical_core.reporting import build_operational_report
from logistics_core.practical_core.staff_ui import (
    DASHBOARD_HTML,
    MAX_POST_BODY_BYTES,
    StaffAppServer,
    StaffWorkflowController,
    _compute_today_summary,
    build_overview_payload,
)
from logistics_core.practical_core.work_log import WorkLogger

KST = timezone(timedelta(hours=9))


def _no_proxy_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


class TestPracticalCoreP1Hardening(unittest.TestCase):
    def test_elevenst_error_logs_appear_in_important_notices_without_tuple_repr(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "st_err.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("ST", "11st")
            alloc.register_account("ST", "11번가01")
            logger = WorkLogger()

            # 1) Transport error
            def _boom(_ex):
                raise RuntimeError("connection reset")

            adp_net = ElevenStChannelAdapter(
                "ST01", ElevenStCredentials(api_key="k"), http_sender=_boom, logger=logger
            )
            adp_net.fetch_full_orders(
                date(2026, 12, 22),
                lookback_days=1,
                cutoff_kst=datetime(2026, 12, 22, 12, 0, tzinfo=KST),
            )

            # 2) HTTP 500 error
            adp_http = ElevenStChannelAdapter(
                "ST01",
                ElevenStCredentials(api_key="k"),
                http_sender=lambda _ex: RawHttpResponse(status=500, body=b"err", headers={}),
                logger=logger,
            )
            adp_http.fetch_full_orders(
                date(2026, 12, 22),
                lookback_days=1,
                cutoff_kst=datetime(2026, 12, 22, 12, 0, tzinfo=KST),
            )

            # 3) XML parse error
            adp_xml = ElevenStChannelAdapter(
                "ST01",
                ElevenStCredentials(api_key="k"),
                http_sender=lambda _ex: RawHttpResponse(status=200, body=b"<broken", headers={}),
                logger=logger,
            )
            adp_xml.fetch_full_orders(
                date(2026, 12, 22),
                lookback_days=1,
                cutoff_kst=datetime(2026, 12, 22, 12, 0, tzinfo=KST),
            )

            ov = build_overview_payload(db, logger)
            notices = ov["logs"]["important_notices"]
            self.assertGreaterEqual(len(notices), 3)
            for n in notices:
                self.assertEqual(n["category"], "IMPORTANT_NOTICE")
                self.assertEqual(n["level"], "WARNING")
                self.assertNotIn("('", n["message_ko"])
                self.assertTrue(bool(n.get("next_action_ko")))

            # Invoice reconcile contract returns UNVERIFIABLE (not UNKNOWN)
            rec_out = adp_net.make_invoice_reconcile_fn()("DLV-1", "1234567890")
            self.assertEqual(rec_out.status, "UNVERIFIABLE")

    def test_cli_path_isolation_and_company_data_tree_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Isolated temp DB must NOT pull external env or master DB
            iso_db = root / "isolated" / "ops.db"
            srv_iso = build_staff_server_from_cli(iso_db, port=0)
            try:
                self.assertIsNone(srv_iso.loaded_env_path)
                self.assertFalse(hasattr(srv_iso.workflow.master_repo, "db_path"))
            finally:
                srv_iso.stop()

            # DB inside a CompanyData/database/ tree SHOULD auto-discover CompanyData/env/allenv.env & ProductsDB.db
            cd_root = root / "CompanyData"
            cd_db_dir = cd_root / "database"
            cd_env_dir = cd_root / "env"
            cd_db_dir.mkdir(parents=True)
            cd_env_dir.mkdir(parents=True)

            (cd_env_dir / "allenv.env").write_text(
                "COMPANY_NAME=컴퍼니테스트\n"
                "ELEVENST_API_KEY=st-test-key\n",
                encoding="utf-8",
            )
            pdb = cd_db_dir / "ProductsDB.db"
            conn = sqlite3.connect(str(pdb))
            conn.execute(
                """
                CREATE TABLE products (
                    id INTEGER PRIMARY KEY, item_code TEXT NOT NULL, item_name TEXT NOT NULL,
                    item_alias TEXT, category TEXT, manufacturer TEXT, shipping_type TEXT,
                    full_box_packs INTEGER, product_packs INTEGER, sheets_per_pack INTEGER,
                    is_active INTEGER NOT NULL DEFAULT 1, note TEXT, packing_group TEXT
                )
                """
            )
            conn.commit()
            conn.close()

            prod_db = cd_db_dir / "LogisticsOperations.db"
            srv_cd = build_staff_server_from_cli(prod_db, port=0)
            try:
                self.assertEqual(srv_cd.loaded_env_path, cd_env_dir / "allenv.env")
                self.assertIn("ST01", srv_cd.workflow.adapters)
                self.assertEqual(Path(srv_cd.workflow.master_repo.db_path).resolve(), pdb.resolve())
            finally:
                srv_cd.stop()

    def test_cli_serve_owner_lock_prevents_duplicate_live_owner_and_releases_on_stop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "locked_ops.db"
            srv1 = build_staff_server_from_cli(db_path, port=0, acquire_owner_lock=True)
            try:
                with self.assertRaises(ActiveOwnerLockError):
                    build_staff_server_from_cli(db_path, port=0, acquire_owner_lock=True)
            finally:
                srv1.stop()

            # After stop(), lock must be cleanly released so a new server can acquire it
            srv2 = build_staff_server_from_cli(db_path, port=0, acquire_owner_lock=True)
            srv2.stop()

    def test_local_post_csrf_host_content_type_and_size_guards(self) -> None:
        opener = _no_proxy_opener()
        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "sec.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")
            adapter = CoupangChannelAdapter(
                "CP01",
                CoupangCredentials(vendor_id="A001", access_key="ak", secret_key="sk"),
                http_sender=lambda _ex: RawHttpResponse(status=200, body=b'{"code":200,"data":[]}', headers={}),
                allow_live_writes=False,
            )
            logger = WorkLogger()
            wf = StaffWorkflowController(db, logger, adapters={"CP01": adapter})
            srv = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=wf)
            url = srv.start_background()
            bound_port = srv._server.server_address[1]
            try:
                # 1) Cross-origin Origin -> 403
                req_origin = urllib.request.Request(
                    f"{url}/api/notices/clear",
                    data=b"{}",
                    headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    opener.open(req_origin, timeout=5)
                self.assertEqual(ctx.exception.code, 403)

                # 2) Sec-Fetch-Site: cross-site -> 403
                req_sfs = urllib.request.Request(
                    f"{url}/api/notices/clear",
                    data=b"{}",
                    headers={"Content-Type": "application/json", "Sec-Fetch-Site": "cross-site"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    opener.open(req_sfs, timeout=5)
                self.assertEqual(ctx.exception.code, 403)

                # 3) DNS rebinding Host header -> 403
                conn = http.client.HTTPConnection("127.0.0.1", bound_port, timeout=5)
                conn.request(
                    "POST",
                    "/api/notices/clear",
                    body=b"{}",
                    headers={"Host": f"evil.example:{bound_port}", "Content-Type": "application/json"},
                )
                resp = conn.getresponse()
                self.assertEqual(resp.status, 403)
                conn.close()

                # 4) Non-JSON Content-Type (simple POST CSRF vector) -> 415
                req_ct = urllib.request.Request(
                    f"{url}/api/notices/clear",
                    data=b"{}",
                    headers={"Content-Type": "text/plain"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    opener.open(req_ct, timeout=5)
                self.assertEqual(ctx.exception.code, 415)

                # 5) Oversized Content-Length -> 413
                conn2 = http.client.HTTPConnection("127.0.0.1", bound_port, timeout=5)
                conn2.putrequest("POST", "/api/notices/clear")
                conn2.putheader("Host", f"127.0.0.1:{bound_port}")
                conn2.putheader("Content-Type", "application/json")
                conn2.putheader("Content-Length", str(MAX_POST_BODY_BYTES + 1))
                conn2.endheaders()
                resp2 = conn2.getresponse()
                self.assertEqual(resp2.status, 413)
                conn2.close()

                # 6) Valid same-origin local POST -> 200 OK
                req_ok = urllib.request.Request(
                    f"{url}/api/notices/clear",
                    data=b"{}",
                    headers={
                        "Content-Type": "application/json",
                        "Origin": f"http://127.0.0.1:{bound_port}",
                        "Sec-Fetch-Site": "same-origin",
                        "X-LCP-Local": "1",
                    },
                    method="POST",
                )
                with opener.open(req_ok, timeout=5) as ok_resp:
                    self.assertEqual(ok_resp.status, 200)
                    self.assertEqual(json.loads(ok_resp.read().decode("utf-8"))["status"], "OK")
            finally:
                srv.stop()

    def test_today_summary_does_not_cache_errors_and_invalidates_on_master_change(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "kpi.db")
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            alloc.register_channel("CP", "Coupang")
            acc = alloc.register_account("CP", "쿠팡01")
            store.upsert_order(
                acc.account_id,
                "ORD-KPI-1",
                {
                    "orderId": "ORD-KPI-1",
                    "shipmentBoxId": "SB-KPI-1",
                    "status": "ACCEPT",
                    "orderItems": [{"externalVendorSkuCode": "SKU-KPI", "shippingCount": 2}],
                },
                source_op="DAY_START",
                source_observed_at_utc="2026-12-22T01:00:00Z",
            )

            class _FlakyMaster:
                fail = True

                def read_codes(self, codes, *, contract_id=None):
                    if self.fail:
                        raise RuntimeError("MASTER_DB_TEMPORARILY_UNAVAILABLE")
                    from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
                    from logistics_core.product_packing import FreightContract, ItemPacking, PackSpec, PackingSnapshot

                    return MasterSnapshot(
                        identity="ok",
                        generation=1,
                        schema_version=3,
                        revision_id=1,
                        results=(
                            CodeLookup(
                                code="SKU-KPI",
                                status="FOUND",
                                sales_product_id=1,
                                product_name="테스트",
                                components=(Component(item_id=1, item_name="테스트", base_unit="EA", quantity=1, display_order=1),),
                            ),
                        ),
                        packing=PackingSnapshot(
                            contract=FreightContract(1, "HANJIN", 100, 1700, 20000, "C", (("C", 1200),)),
                            items=(
                                ItemPacking(
                                    1, None, 10, "테스트", "테스트",
                                    (PackSpec(1, True, (100, 100, 100), 500, "테스트", "테스트", None, None),),
                                    (), None, (100, 100, 100), 500, None, None,
                                ),
                            ),
                        ),
                    )

            flaky = _FlakyMaster()
            wf = StaffWorkflowController(db, WorkLogger(), master_repo=flaky)

            s_err = _compute_today_summary(db, work_date_iso="2026-12-22", workflow=wf)
            self.assertTrue(s_err["summary_incomplete"])
            self.assertIn("MASTER_DB_TEMPORARILY_UNAVAILABLE", s_err["summary_error"])

            # Recovery without DB writes must NOT return stale cached 0/error
            flaky.fail = False
            s_ok = _compute_today_summary(db, work_date_iso="2026-12-22", workflow=wf)
            self.assertFalse(s_ok["summary_incomplete"])
            self.assertIsNone(s_ok["summary_error"])
            self.assertEqual(s_ok["open_deliveries"], 1)
            self.assertEqual(s_ok["open_boxes"], 1)

            # Verify live_writes_enabled + UI badges & invoice confirmation hooks
            wf_ro = StaffWorkflowController(
                db,
                WorkLogger(),
                adapters={
                    "CP01": CoupangChannelAdapter(
                        "CP01",
                        CoupangCredentials("V", "A", "S"),
                        http_sender=lambda _ex: RawHttpResponse(200, b"{}", {}),
                        allow_live_writes=False,
                    )
                },
            )
            ov_ro = build_overview_payload(db, WorkLogger(), workflow=wf_ro)
            self.assertFalse(ov_ro["live_writes_enabled"])
            self.assertEqual(ov_ro["live_write_accounts"], [])

            wf_live = StaffWorkflowController(
                db,
                WorkLogger(),
                adapters={
                    "CP01": CoupangChannelAdapter(
                        "CP01",
                        CoupangCredentials("V", "A", "S"),
                        http_sender=lambda _ex: RawHttpResponse(200, b"{}", {}),
                        allow_live_writes=True,
                    )
                },
            )
            ov_live = build_overview_payload(db, WorkLogger(), workflow=wf_live)
            self.assertTrue(ov_live["live_writes_enabled"])
            self.assertEqual(ov_live["live_write_accounts"], ["CP01"])

            self.assertIn('id="writeModeBadge"', DASHBOARD_HTML)
            self.assertIn("실운영 모드 (외부 쓰기 허용)", DASHBOARD_HTML)
            self.assertIn("읽기 전용 모드 (외부 쓰기 차단)", DASHBOARD_HTML)
            self.assertIn("function runSingleInvoiceRegister(", DASHBOARD_HTML)
            self.assertIn("통합 송장등록을 실행할까요?", DASHBOARD_HTML)

    def test_reporting_join_aggregation_account_and_global(self) -> None:
        from logistics_core.identifiers import WorkKind

        with tempfile.TemporaryDirectory() as td:
            db = OperationsDB(Path(td) / "rep.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_channel("NV", "Naver")
            cp01 = alloc.register_account("CP", "쿠팡01")
            nv01 = alloc.register_account("NV", "네이버01")

            wd = date(2026, 12, 22)
            s_cp = alloc.open_or_get_session("CP01", wd)
            w_cp = alloc.allocate_work("CP01", wd, WorkKind.P, session_id=s_cp.session_id)
            r_cp = alloc.allocate_close_run(s_cp.session_code, w_cp.work_code, target_count=1)
            assert r_cp is not None

            s_nv = alloc.open_or_get_session("NV01", wd)
            w_nv = alloc.allocate_work("NV01", wd, WorkKind.P, session_id=s_nv.session_id)
            r_nv = alloc.allocate_close_run(s_nv.session_code, w_nv.work_code, target_count=1)
            assert r_nv is not None

            with db.write_transaction() as conn:
                now = "2026-12-22T01:00:00Z"
                conn.execute(
                    """
                    INSERT INTO run_deliveries (
                        run_id, account_id, external_order_id, delivery_key, box_count,
                        plan_snapshot_json, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, 'O1', 'D1', 2, '{}', ?, ?)
                    """,
                    (r_cp.run_id, cp01.account_id, now, now),
                )
                rd1 = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO shipment_history (
                        account_id, run_id, run_delivery_id, external_order_id, delivery_key,
                        representative_tracking_no, box_count, dispatch_source,
                        registered_at_utc, actual_handover_at_utc, created_at_utc
                    ) VALUES (?, ?, ?, 'O1', 'D1', '1234567890', 2, 'BATCH_REGISTERED', ?, NULL, ?)
                    """,
                    (cp01.account_id, r_cp.run_id, rd1, now, now),
                )
                sh1 = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO shipment_item_lines (
                        shipment_id, item_id, invoice_name, checklist_name, shipped_qty, box_count_for_item
                    ) VALUES (?, 101, 'A', 'A', 6, 2)
                    """,
                    (sh1,),
                )
                conn.execute(
                    """
                    INSERT INTO post_dispatch_events (
                        shipment_id, account_id, external_order_id, delivery_key,
                        event_type, detail_json, recorded_at_utc
                    ) VALUES (?, ?, 'O1', 'D1', 'RETURN', '{}', ?)
                    """,
                    (sh1, cp01.account_id, now),
                )

                conn.execute(
                    """
                    INSERT INTO run_deliveries (
                        run_id, account_id, external_order_id, delivery_key, box_count,
                        plan_snapshot_json, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, 'O2', 'D2', 1, '{}', ?, ?)
                    """,
                    (r_nv.run_id, nv01.account_id, now, now),
                )
                rd2 = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO shipment_history (
                        account_id, run_id, run_delivery_id, external_order_id, delivery_key,
                        representative_tracking_no, box_count, dispatch_source,
                        registered_at_utc, actual_handover_at_utc, created_at_utc
                    ) VALUES (?, ?, ?, 'O2', 'D2', '2234567890', 1, 'BATCH_REGISTERED', ?, ?, ?)
                    """,
                    (nv01.account_id, r_nv.run_id, rd2, now, now, now),
                )
                sh2 = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO shipment_item_lines (
                        shipment_id, item_id, invoice_name, checklist_name, shipped_qty, box_count_for_item
                    ) VALUES (?, 101, 'A', 'A', 4, 1)
                    """,
                    (sh2,),
                )

            rep_cp = build_operational_report(db, account_code="CP01")
            self.assertEqual(rep_cp.shipped_deliveries, 1)
            self.assertEqual(rep_cp.shipped_box_count, 2)
            self.assertEqual(rep_cp.unknown_handover_date_count, 1)
            self.assertEqual(rep_cp.shipped_item_quantities, {101: 6})
            self.assertEqual(rep_cp.post_dispatch_return_events, 1)

            rep_all = build_operational_report(db)
            self.assertEqual(rep_all.shipped_deliveries, 2)
            self.assertEqual(rep_all.shipped_box_count, 3)
            self.assertEqual(rep_all.unknown_handover_date_count, 1)
            self.assertEqual(rep_all.shipped_item_quantities, {101: 10})
            self.assertEqual(rep_all.post_dispatch_return_events, 1)

    def test_f09_f10_f15_f17_stop_drain_get_host_wal_cache_and_launcher(self) -> None:
        """F-08, F-09, F-10, F-15, F-17 hardening counterexamples."""
        import socket
        import threading
        import time
        from logistics_core.practical_core.ops_safety import ActiveOwnerLockError, RuntimeOwnerLock
        from logistics_core.practical_core.staff_ui import _master_repo_fingerprint

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db = OperationsDB(root / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡01")
            logger = WorkLogger()

            # F-09: stop() MUST wait for in-flight request before releasing RuntimeOwnerLock
            req_started = threading.Event()
            release_req = threading.Event()
            lock = RuntimeOwnerLock(root / "ops.db.owner.lock")
            lock.acquire()

            class _SlowWorkflow(StaffWorkflowController):
                def run_backup(self):
                    req_started.set()
                    release_req.wait(timeout=5.0)
                    return {"status": "VALID_BACKUP", "backup_file": "b.db", "sha256": "0"}

            wf = _SlowWorkflow(db, logger, adapters={})
            srv = StaffAppServer(db, logger, port=0, workflow=wf, owner_lock=lock)
            base_url = srv.start_background()
            host_port = base_url.replace("http://", "")
            port = int(host_port.split(":")[1])

            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            # F-10: GET endpoints MUST reject evil Host, wrong port, and missing Host (HTTP 403)
            for bad_host in (f"evil.example:{port}", f"127.0.0.1:{port + 1}"):
                req_bad_get = urllib.request.Request(
                    f"{base_url}/api/overview",
                    method="GET",
                    headers={"Host": bad_host},
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_g:
                    opener.open(req_bad_get, timeout=5)
                self.assertEqual(ctx_g.exception.code, 403)

            # Raw socket GET without Host header -> HTTP 403
            with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
                sock.sendall(b"GET /api/overview HTTP/1.0\r\n\r\n")
                raw_resp = sock.recv(4096).decode("utf-8", errors="replace")
            self.assertIn("403", raw_resp.splitlines()[0])

            # Raw socket POST with truncated body -> HTTP 400 INCOMPLETE_REQUEST_BODY
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
                    raw_payload = (
                        f"POST /api/notices/clear HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
                        f"Content-Type: application/json\r\nContent-Length: 20\r\nConnection: close\r\n\r\n"
                        '{"a":1}'
                    ).encode("utf-8")
                    sock.sendall(raw_payload)
                    sock.shutdown(socket.SHUT_WR)
                    chunks: list[bytes] = []
                    while True:
                        c = sock.recv(4096)
                        if not c:
                            break
                        chunks.append(c)
                    raw_post_resp = b"".join(chunks).decode("utf-8", errors="replace")
                self.assertIn("400", raw_post_resp.splitlines()[0])
                self.assertIn("INCOMPLETE_REQUEST_BODY", raw_post_resp)

                # F-09: Start slow POST, call stop() on another thread -> lock MUST remain held until request finishes!
                post_done = threading.Event()

                def _call_slow():
                    req = urllib.request.Request(
                        f"{base_url}/api/actions/backup",
                        data=b"{}",
                        method="POST",
                        headers={"Content-Type": "application/json"},
                    )
                    try:
                        opener.open(req, timeout=5)
                    finally:
                        post_done.set()

                t_req = threading.Thread(target=_call_slow, daemon=True)
                t_req.start()
                self.assertTrue(req_started.wait(timeout=3.0))

                stop_done = threading.Event()
                t_stop = threading.Thread(target=lambda: (srv.stop(drain_timeout_s=5.0), stop_done.set()), daemon=True)
                t_stop.start()
                time.sleep(0.25)
                # While slow request is still in-flight, stop() must NOT have released the owner lock!
                self.assertFalse(stop_done.is_set())
                self.assertTrue(lock.is_held)
                with self.assertRaises(ActiveOwnerLockError):
                    RuntimeOwnerLock(lock.lock_path).acquire()

                release_req.set()
                self.assertTrue(post_done.wait(timeout=3.0))
                self.assertTrue(stop_done.wait(timeout=3.0))
                self.assertFalse(lock.is_held)
                lock2 = RuntimeOwnerLock(lock.lock_path)
                lock2.acquire()
                lock2.release()
            finally:
                release_req.set()
                if srv._thread is not None:
                    srv.stop(drain_timeout_s=2.0)

            # F-15: _master_repo_fingerprint tracks -wal changes AND contract_id changes
            m_db = root / "ProductsDB.db"
            m_db.write_bytes(b"sqlite-dummy")
            m_wal = root / "ProductsDB.db-wal"

            class _DummyRepo:
                db_path = m_db

            wf1 = StaffWorkflowController(db, logger, master_repo=_DummyRepo(), contract_id=1)  # type: ignore[arg-type]
            fp1 = _master_repo_fingerprint(wf1)
            m_wal.write_bytes(b"wal-change-1")
            fp2 = _master_repo_fingerprint(wf1)
            self.assertNotEqual(fp1, fp2)

            wf2 = StaffWorkflowController(db, logger, master_repo=_DummyRepo(), contract_id=2)  # type: ignore[arg-type]
            fp3 = _master_repo_fingerprint(wf2)
            self.assertNotEqual(fp2, fp3)

            # F-08 & F-17: Launcher defaults to ALLOW_LIVE_WRITES=0 with strict probe abort; UI has reconcile confirm & unverifiable banner
            bat_txt = (Path(__file__).resolve().parents[2] / "run_logistics_core.bat").read_text(encoding="utf-8")
            self.assertIn('set "ALLOW_LIVE_WRITES=0"', bat_txt)
            self.assertIn("--live", bat_txt)
            self.assertIn("'live_writes_enabled' not in obj", bat_txt)
            self.assertIn("sys.exit(30)", bat_txt)
            self.assertIn('if not "%PROBE_RC%"=="10"', bat_txt)
            self.assertIn("exit /b 3", bat_txt)
            self.assertIn("function runReconcileAction(", DASHBOARD_HTML)
            self.assertIn("rc.unverifiable", DASHBOARD_HTML)


if __name__ == "__main__":
    unittest.main()
