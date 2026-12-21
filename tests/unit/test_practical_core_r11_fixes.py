"""R11 Independent Audit Regression Tests — F13 Exact Checkpoint Advancement Bound.

Verifies the final F13 residual finding from the R10 independent audit:
- When a stream recovers ONLY a past failed chunk at a later cutoff (e.g., Day Start ended at
  Dec 16 10:00 with NV_CONDITIONAL chunk 1 failed, and normal Q at Dec 16 12:00 recovers chunk 1),
  NV_CONDITIONAL's checkpoint MUST advance ONLY to Dec 16 10:00 (actual continuously succeeded end),
  NEVER to Dec 16 12:00.
- Consequently, the next Day Start queries NV_CONDITIONAL starting at Dec 16 09:55 (10:00 - 5m),
  covering the entire 10:00~12:00 window with zero gap.
- Same rule applies to Coupang secondary streams recovering an earlier date range on a later day.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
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
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger


class TestPracticalCoreR11Fixes(unittest.TestCase):
    def test_f13_naver_conditional_recovery_does_not_over_advance_checkpoint(self) -> None:
        """F13 residual (HIGH): Recovering past NV_CONDITIONAL chunk 1 at 12:00 MUST advance
        NV_CONDITIONAL checkpoint only to 10:00 (not 12:00), so next Day Start starts at 09:55."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            cond_chunk1_prefix = "2026-12-06T10:00:00"
            state = {"fail_chunk1": True, "phase": "DS1"}
            ds2_cond_ranges: list[tuple[str, str]] = []

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                qs = parse_qs(urlparse(ex.url).query)
                if "last-changed-statuses" in ex.url:
                    return RawHttpResponse(
                        200, json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8")
                    )
                if "/product-orders" in ex.url and ex.method == "GET":
                    from_iso = qs["from"][0]
                    to_iso = qs["to"][0]
                    if state["phase"] == "DS2":
                        ds2_cond_ranges.append((from_iso, to_iso))
                    if state["fail_chunk1"] and from_iso.startswith(cond_chunk1_prefix):
                        return RawHttpResponse(503, b'{"message":"cond_chunk1_fail"}')
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {"data": {"contents": [], "pagination": {"page": 1, "hasNext": False}}}
                        ).encode("utf-8"),
                    )
                return RawHttpResponse(200, json.dumps({"data": []}).encode("utf-8"))

            adapter = NaverChannelAdapter(
                "NV01", NaverCredentials("CID", token_provider=lambda: "TOK"), http_sender=_nv_sender
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})

            # 1) Day Start 1 at Dec 16 10:00 KST: NV_CHANGED OK, NV_CONDITIONAL chunk 1 fails, chunks 2..10 OK (up to 10:00)
            cutoff_10 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)
            ds1 = ctrl.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="DAY_START", cutoff_kst=cutoff_10)
            self.assertEqual(ds1["status"], "PARTIAL")

            # 2) Normal Q at Dec 16 12:00 KST recovers ONLY past NV_CONDITIONAL chunk 1 (Dec 6~7)
            state["fail_chunk1"] = False
            state["phase"] = "Q_RECOVER"
            cutoff_12 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=KST)
            q_rec = ctrl.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="Q", cutoff_kst=cutoff_12)
            self.assertEqual(q_rec["status"], "SUCCESS")
            self.assertTrue(q_rec["scope_complete"])

            account_id = ctrl._load_account_orders("NV01")[0]
            cp_changed = ctrl.order_store.get_checkpoint(account_id, "NV_CHANGED")
            cp_cond = ctrl.order_store.get_checkpoint(account_id, "NV_CONDITIONAL")

            # NV_CHANGED actually queried up to 12:00 -> cursor is 12:00
            self.assertEqual(datetime.fromisoformat(cp_changed["checkpoint_cursor"]), cutoff_12)
            # NV_CONDITIONAL ONLY queried up to 10:00 (chunk 1 recovery did NOT query 10:00~12:00!) -> cursor MUST be 10:00!
            self.assertEqual(cp_cond["status"], "OK")
            self.assertEqual(datetime.fromisoformat(cp_cond["checkpoint_cursor"]), cutoff_10)

            # 3) Next Day Start (Dec 17 10:00 KST) MUST start NV_CONDITIONAL at Dec 16 09:55 KST (zero 1h55m gap!)
            state["phase"] = "DS2"
            ds2_cond_ranges.clear()
            cutoff_next = datetime(2026, 12, 17, 10, 0, 0, tzinfo=KST)
            ds2 = ctrl.run_day_start_or_sync("NV01", date(2026, 12, 17), mode="DAY_START", cutoff_kst=cutoff_next)
            self.assertEqual(ds2["status"], "SUCCESS")
            self.assertGreaterEqual(len(ds2_cond_ranges), 1)
            self.assertEqual(datetime.fromisoformat(ds2_cond_ranges[0][0]), cutoff_10 - timedelta(minutes=5))
            self.assertEqual(datetime.fromisoformat(ds2_cond_ranges[-1][1]), cutoff_next)

    def test_f13_coupang_secondary_stream_recovery_does_not_over_advance_checkpoint(self) -> None:
        """F13 residual (HIGH): Recovering a past Coupang CP_LIST_FINAL_DELIVERY range (Dec 13~16)
        on Dec 17 MUST advance CP_LIST_FINAL_DELIVERY checkpoint only to Dec 16 (not Dec 17)."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            alloc.register_account("CP", "쿠팡1")

            state = {"fail_final": True}

            def _cp_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "status=FINAL_DELIVERY" in ex.url and state["fail_final"]:
                    return RawHttpResponse(503, b'{"message":"final_delivery_down"}')
                return RawHttpResponse(
                    200, json.dumps({"code": 200, "nextToken": "", "data": []}).encode("utf-8")
                )

            adapter = CoupangChannelAdapter(
                "CP01", CoupangCredentials("VEND1", "AK", "SK"), http_sender=_cp_sender
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"CP01": adapter})

            # 1) Day Start on Dec 16: CP_LIST_FINAL_DELIVERY fails (Dec 13~16)
            cutoff_16 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)
            ds1 = ctrl.run_day_start_or_sync("CP01", date(2026, 12, 16), mode="DAY_START", cutoff_kst=cutoff_16)
            self.assertEqual(ds1["status"], "PARTIAL")

            # 2) Normal Q on Dec 17 recovers CP_LIST_FINAL_DELIVERY for Dec 13~16 ONLY
            state["fail_final"] = False
            cutoff_17 = datetime(2026, 12, 17, 10, 0, 0, tzinfo=KST)
            q_rec = ctrl.run_day_start_or_sync("CP01", date(2026, 12, 17), mode="Q", cutoff_kst=cutoff_17)
            self.assertEqual(q_rec["status"], "SUCCESS")

            account_id = ctrl._load_account_orders("CP01")[0]
            cp_final = ctrl.order_store.get_checkpoint(account_id, "CP_LIST_FINAL_DELIVERY")
            cp_accept = ctrl.order_store.get_checkpoint(account_id, "CP_LIST_ACCEPT")

            # CP_LIST_ACCEPT queried up to Dec 17 10:00 -> cursor is Dec 17 10:00
            self.assertEqual(cp_accept["checkpoint_cursor"], cutoff_17.isoformat())
            # CP_LIST_FINAL_DELIVERY only recovered up to Dec 16 -> cursor MUST stay on 2026-12-16 (NOT 2026-12-17)!
            self.assertEqual(cp_final["status"], "OK")
            self.assertTrue(str(cp_final["checkpoint_cursor"]).startswith("2026-12-16"))


if __name__ == "__main__":
    unittest.main()
