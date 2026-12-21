"""Independent Review R5 Regression & Counterexample Suite (F08-residual, F09, F10, F11, F12).

Directly reproduces and verifies the fix for every R5 independent audit finding:
- F08 residual (HIGH): Requesting shipmentBoxId=888 and receiving succeed=True for 999 -> UNKNOWN
                       (never CONFIRMED); bare {"code": 200} without target result -> UNKNOWN.
- F09 (HIGH): Pre-close refresh failure holds unverified deliveries (0 confirm calls) instead of
              confirming stale DB orders.
- F10 (HIGH): Reconcile read failure (HTTP 503) returns UNVERIFIABLE (None / UNVERIFIABLE) and keeps
              UNKNOWN_PENDING_RECONCILE untouched so resume NEVER resends (call count stays 1, not 2!).
- F11 (HIGH): Cross-account reconcile (CP02 calling reconcile on CP01's Run) fails IMMEDIATELY with
              RUN_ACCOUNT_MISMATCH before ANY external reconcile call or DB status mutation!
- F12 (HIGH): Configuring CP02 on a fresh DB creates exact account_code='CP02' (not CP01!) and binds
              external_seller_id, rejecting mismatched seller_id on existing account_code.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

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
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger


class TestPracticalCoreR5Fixes(unittest.TestCase):
    def test_f08_residual_wrong_shipment_id_and_bare_code_200_are_unknown(self) -> None:
        """F08 residual: shipmentBoxId=888 receiving 999 succeed=True or bare code:200 MUST be UNKNOWN."""
        now = datetime.now(timezone.utc)

        def wrong_id_sender(ex: RawHttpExchange) -> RawHttpResponse:
            body = {
                "code": 200,
                "data": {"responseCode": 0, "responseList": [{"shipmentBoxId": 999, "succeed": True}]},
            }
            return RawHttpResponse(200, json.dumps(body).encode("utf-8"), {}, now)

        ad_wrong = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=wrong_id_sender)
        self.assertEqual(ad_wrong.make_confirm_fn()("888", {}).outcome, "UNKNOWN")
        self.assertEqual(ad_wrong.make_invoice_register_fn()("888", "123456789012", {"external_order_id": "1"}).outcome, "UNKNOWN")

        def bare_200_sender(ex: RawHttpExchange) -> RawHttpResponse:
            return RawHttpResponse(200, b'{"code": 200}', {}, now)

        ad_bare = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=bare_200_sender)
        self.assertEqual(ad_bare.make_confirm_fn()("888", {}).outcome, "UNKNOWN")
        self.assertEqual(ad_bare.make_invoice_register_fn()("888", "123456789012", {"external_order_id": "1"}).outcome, "UNKNOWN")

    def test_f09_pre_close_refresh_failure_holds_stale_orders_with_zero_confirms(self) -> None:
        """F09 (HIGH): If pre-close Q refresh FAILS, execute_close MUST hold and make 0 confirm calls."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")
            repo, cid = _build_default_master_repo(
                {"products": [{"code": "ITEM-9", "name": "상품9", "weight_g": 500, "max_per_box": 10, "channel_codes": {"CP01": "SKU-9"}}]}
            )

            fail_reads = False
            confirm_calls = 0

            def sender(ex: RawHttpExchange) -> RawHttpResponse:
                nonlocal confirm_calls
                now = datetime.now(timezone.utc)
                if ex.method == "GET":
                    if fail_reads:
                        return RawHttpResponse(503, b"{}", {}, now)
                    if "return" in ex.url.lower() or "cancel" in ex.url.lower() or ("status=" in ex.url and "status=ACCEPT" not in ex.url):
                        return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}', {}, now)
                    if fail_reads:
                        return RawHttpResponse(503, b"{}", {}, now)
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "9009001",
                                        "shipmentBoxId": "900901",
                                        "status": "ACCEPT",
                                        "orderedAt": "2026-12-16T09:00:00+09:00",
                                        "receiver": {"name": "홍길동", "safeNumber": "0502-9999-9999", "addr1": "서울시"},
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-9", "shippingCount": 1}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "PATCH":
                    confirm_calls += 1
                    return RawHttpResponse(
                        200,
                        json.dumps({"code": 200, "data": {"responseCode": 0, "responseList": [{"shipmentBoxId": 900901, "succeed": True}]}}).encode("utf-8"),
                        {},
                        now,
                    )
                return RawHttpResponse(404, b"{}", {}, now)

            ad = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=sender)
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": ad}, master_repo=repo, contract_id=cid)

            # Day Start succeeds and stores order in DB
            ds = wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START")
            self.assertEqual(ds["status"], "SUCCESS")

            # Now pre-close refresh FAILS (503) -> execute_close MUST hold with 0 confirm calls!
            fail_reads = True
            res = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=True)
            self.assertEqual(res["status"], "HELD")
            self.assertEqual(res["confirmed_count"], 0)
            self.assertEqual(confirm_calls, 0)
            self.assertEqual(res["session_close_blocked_reason"], "PRE_CLOSE_REFRESH_FAILED")

    def test_f10_unverifiable_reconcile_read_failure_never_resends_confirm_or_invoice(self) -> None:
        """F10 (HIGH): When confirm returns 503 (UNKNOWN) AND reconcile GET also fails (503),
        action stays UNKNOWN_PENDING_RECONCILE and resume NEVER resends (PATCH count stays 1!)."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")
            repo, cid = _build_default_master_repo(
                {"products": [{"code": "ITEM-10", "name": "상품10", "weight_g": 500, "max_per_box": 10, "channel_codes": {"CP01": "SKU-10"}}]}
            )

            patch_calls = 0

            def sender(ex: RawHttpExchange) -> RawHttpResponse:
                nonlocal patch_calls
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and "/ordersheets/" in ex.url:
                    # Reconcile GET fails with 503!
                    return RawHttpResponse(503, b"{}", {}, now)
                if ex.method == "GET" and "/ordersheets" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "9010001",
                                        "shipmentBoxId": "901001",
                                        "status": "ACCEPT",
                                        "orderedAt": "2026-12-16T09:00:00+09:00",
                                        "receiver": {"name": "김철수", "safeNumber": "0502-1010-1010", "addr1": "부산시"},
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-10", "shippingCount": 1}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                if ex.method == "PATCH" and "/acknowledgement" in ex.url:
                    patch_calls += 1
                    return RawHttpResponse(503, b"{}", {}, now)
                return RawHttpResponse(503, b"{}", {}, now)

            ad = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak", "sk"), http_sender=sender)
            wf = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": ad}, master_repo=repo, contract_id=cid)

            wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START")
            c_res = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=False)
            self.assertEqual(c_res["unknown_confirm_count"], 1)
            self.assertEqual(patch_calls, 1)

            # Reconcile + resume while GET reconcile returns 503 -> MUST NOT flip to FAILED or resend!
            rec_res = wf.reconcile_and_resume_close("CP01", date(2026, 12, 16), c_res["run_id"])
            self.assertEqual(rec_res["reconciled_unknown_count"], 0)
            self.assertEqual(patch_calls, 1)  # CRITICAL: NEVER 2!

            with db.read_connection() as conn:
                act = conn.execute(
                    "SELECT status FROM external_actions WHERE run_id = ? AND action_type = 'ORDER_CONFIRM'",
                    (c_res["run_id"],),
                ).fetchone()
            self.assertEqual(act["status"], "UNKNOWN_PENDING_RECONCILE")

            # Also verify invoice reconcile returns UNVERIFIABLE (not NOT_REGISTERED) on 503 for both CP & NV
            self.assertEqual(ad.make_invoice_reconcile_fn()("901001", "123456789012").status, "UNVERIFIABLE")
            nv_ad = NaverChannelAdapter(
                "NV01",
                NaverCredentials("cid", token_provider=lambda: "tok"),
                http_sender=lambda _ex: RawHttpResponse(503, b"{}"),
            )
            self.assertIsNone(nv_ad.make_confirm_reconcile_fn()("202612160001"))
            self.assertEqual(nv_ad.make_invoice_reconcile_fn()("202612160001", "123456789012").status, "UNVERIFIABLE")

    def test_f11_cross_account_reconcile_blocks_before_external_call_or_db_mutation(self) -> None:
        """F11 (HIGH): CP02 requesting reconcile on CP01's Run MUST raise BEFORE any GET or DB change."""
        with tempfile.TemporaryDirectory() as tmp:
            db = OperationsDB(Path(tmp) / "Ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")
            alloc.register_account("CP", "쿠팡2")
            repo, cid = _build_default_master_repo(
                {"products": [{"code": "ITEM-11", "name": "상품11", "weight_g": 500, "max_per_box": 10, "channel_codes": {"CP01": "SKU-11"}}]}
            )

            cp2_reconcile_calls = 0

            def cp1_sender(ex: RawHttpExchange) -> RawHttpResponse:
                now = datetime.now(timezone.utc)
                if ex.method == "GET" and "/ordersheets" in ex.url:
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "code": 200,
                                "nextToken": "",
                                "data": [
                                    {
                                        "orderId": "9011001",
                                        "shipmentBoxId": "901101",
                                        "status": "ACCEPT",
                                        "orderedAt": "2026-12-16T09:00:00+09:00",
                                        "receiver": {"name": "박영수", "safeNumber": "0502-1111-1111", "addr1": "대구시"},
                                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-11", "shippingCount": 1}],
                                    }
                                ],
                            }
                        ).encode("utf-8"),
                        {},
                        now,
                    )
                return RawHttpResponse(503, b"{}", {}, now)

            def cp2_sender(ex: RawHttpExchange) -> RawHttpResponse:
                nonlocal cp2_reconcile_calls
                cp2_reconcile_calls += 1
                return RawHttpResponse(
                    200,
                    json.dumps({"code": 200, "data": {"shipmentBoxId": 901101, "status": "INSTRUCT"}}).encode("utf-8"),
                )

            ad1 = CoupangChannelAdapter("CP01", CoupangCredentials("A0001", "ak1", "sk1"), http_sender=cp1_sender)
            ad2 = CoupangChannelAdapter("CP02", CoupangCredentials("A0002", "ak2", "sk2"), http_sender=cp2_sender)
            wf = StaffWorkflowController(
                db, WorkLogger(), adapters={"CP01": ad1, "CP02": ad2}, master_repo=repo, contract_id=cid
            )

            wf.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START")
            c_res = wf.execute_close("CP01", date(2026, 12, 16), "P", refresh_before_close=False)
            run_id = c_res["run_id"]

            # CP02 tries to reconcile CP01's Run -> MUST fail BEFORE calling cp2_sender or mutating DB!
            with self.assertRaisesRegex(ValueError, "RUN_ACCOUNT_MISMATCH"):
                wf.reconcile_and_resume_close("CP02", date(2026, 12, 16), run_id)

            self.assertEqual(cp2_reconcile_calls, 0)
            with db.read_connection() as conn:
                act = conn.execute(
                    "SELECT status FROM external_actions WHERE run_id = ? AND action_type = 'ORDER_CONFIRM'",
                    (run_id,),
                ).fetchone()
            self.assertEqual(act["status"], "UNKNOWN_PENDING_RECONCILE")

    def test_f12_cli_exact_account_code_cp02_and_seller_id_binding(self) -> None:
        """F12 (HIGH): Configuring CP02 on a fresh DB MUST create exact 'CP02' (not CP01) and bind vendor_id."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "FreshCP02.db"
            cfg_path = tmp_path / "cfg_cp02.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "channel": "CP",
                                "account_code": "CP02",
                                "display_name": "쿠팡 2호점",
                                "vendor_id": "A00099999",
                                "access_key": "ak2",
                                "secret_key": "sk2",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            srv = build_staff_server_from_cli(db_path, host="127.0.0.1", port=0, config_path=cfg_path)
            srv.stop()

            db = OperationsDB(db_path)
            with db.read_connection() as conn:
                rows = conn.execute("SELECT account_code, account_no, external_seller_id FROM accounts").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["account_code"], "CP02")
            self.assertEqual(rows[0]["account_no"], 2)
            self.assertEqual(rows[0]["external_seller_id"], "A00099999")

            # Re-initializing CP02 with a DIFFERENT vendor_id MUST be rejected!
            bad_cfg = tmp_path / "cfg_cp02_wrong_vendor.json"
            bad_cfg.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "channel": "CP",
                                "account_code": "CP02",
                                "display_name": "쿠팡 2호점",
                                "vendor_id": "A00077777",
                                "access_key": "ak2",
                                "secret_key": "sk2",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "ACCOUNT_SELLER_MISMATCH"):
                build_staff_server_from_cli(db_path, host="127.0.0.1", port=0, config_path=bad_cfg)


if __name__ == "__main__":
    unittest.main()
