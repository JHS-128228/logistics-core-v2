"""R10 Independent Audit Regression Tests — Complete F13 Recovery Contract.

Verifies all remaining F13 requirements from the R9 independent audit:
1. Valid prior checkpoint older than default_lookback_days (e.g., 3 days ago) MUST NOT be
   truncated to 1 day during normal Q (zero silent gap).
2. Unrecovered failed ranges on secondary streams (e.g., NV_CONDITIONAL failing 1 chunk during
   Day Start) MUST be recovered on subsequent normal Q (recovering ONLY the failed chunk, never
   re-querying already-succeeded chunks, and never returning SUCCESS while pending ranges remain).
3. Previously discovered orders whose detail fetch failed (`pending_discoveries`) MUST be
   automatically recovered on subsequent Q via `NV_DETAILS`, cleared ONLY after verified detail
   retrieval, and never redundantly re-queried once resolved.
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
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpExchange,
    RawHttpResponse,
)
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger


class TestPracticalCoreR10Fixes(unittest.TestCase):
    def test_f13_old_checkpoint_never_truncated_on_normal_q(self) -> None:
        """F13-1: A valid checkpoint 3 days old MUST NOT be clamped to 1 day on normal Q (no 48h gap)."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            seen_changed: list[tuple[str, str]] = []

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                qs = parse_qs(urlparse(ex.url).query)
                if "last-changed-statuses" in ex.url:
                    seen_changed.append((qs["lastChangedFrom"][0], qs["lastChangedTo"][0]))
                    return RawHttpResponse(
                        200, json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8")
                    )
                return RawHttpResponse(
                    200,
                    json.dumps(
                        {"data": {"contents": [], "pagination": {"page": 1, "hasNext": False}}}
                    ).encode("utf-8"),
                )

            adapter = NaverChannelAdapter(
                "NV01", NaverCredentials("CID", token_provider=lambda: "TOK"), http_sender=_nv_sender
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})

            # 1) Day Start completes cleanly on Dec 16 10:00 KST
            cutoff1 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)
            ds = ctrl.run_day_start_or_sync("NV01", date(2026, 12, 16), mode="DAY_START", cutoff_kst=cutoff1)
            self.assertEqual(ds["status"], "SUCCESS")

            # 2) 3 days later (Dec 19 10:00 KST), normal Q runs -> MUST start at Dec 16 09:55 KST, NO 48h gap!
            seen_changed.clear()
            cutoff2 = datetime(2026, 12, 19, 10, 0, 0, tzinfo=KST)
            q_res = ctrl.run_day_start_or_sync("NV01", date(2026, 12, 19), mode="Q", cutoff_kst=cutoff2)
            self.assertEqual(q_res["status"], "SUCCESS")
            self.assertTrue(q_res["scope_complete"])

            first_from = datetime.fromisoformat(seen_changed[0][0])
            last_to = datetime.fromisoformat(seen_changed[-1][1])
            self.assertEqual(first_from, cutoff1 - timedelta(minutes=5))
            self.assertEqual(last_to, cutoff2)
            self.assertGreaterEqual(len(seen_changed), 4)  # 72h 5m -> 4 <=24h chunks

    def test_f13_other_stream_conditional_failed_chunk_recovered_on_normal_q(self) -> None:
        """F13-2: When NV_CONDITIONAL fails 1 chunk during Day Start (while NV_CHANGED succeeds),
        subsequent normal Q MUST recover ONLY that failed NV_CONDITIONAL chunk, stay PARTIAL until
        it succeeds, then advance to SUCCESS and stop re-querying NV_CONDITIONAL on later Qs."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            cond_chunk1_prefix = "2026-12-06T10:00:00"
            cond_fail = {"fail": True}
            cond_ranges_in_q: list[tuple[str, str]] = []
            phase = {"mode": "DAY_START"}

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                qs = parse_qs(urlparse(ex.url).query)
                if "last-changed-statuses" in ex.url:
                    return RawHttpResponse(
                        200, json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8")
                    )
                if "/product-orders" in ex.url and ex.method == "GET":
                    from_iso = qs["from"][0]
                    to_iso = qs["to"][0]
                    if phase["mode"] != "DAY_START":
                        cond_ranges_in_q.append((from_iso, to_iso))
                    if cond_fail["fail"] and from_iso.startswith(cond_chunk1_prefix):
                        return RawHttpResponse(503, b'{"message":"cond_chunk1_down"}')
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
            wdate = date(2026, 12, 16)
            cutoff1 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)

            # 1) Day Start: NV_CHANGED OK, NV_CONDITIONAL chunk 1 fails -> PARTIAL
            ds = ctrl.run_day_start_or_sync("NV01", wdate, mode="DAY_START", cutoff_kst=cutoff1)
            self.assertEqual(ds["status"], "PARTIAL")
            self.assertFalse(ds["scope_complete"])

            # 2) Q1 while NV_CONDITIONAL chunk 1 STILL fails -> recovers ONLY that 1 chunk, stays PARTIAL
            phase["mode"] = "Q1"
            cond_ranges_in_q.clear()
            cutoff2 = datetime(2026, 12, 16, 11, 0, 0, tzinfo=KST)
            q1 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff2)
            self.assertEqual(q1["status"], "PARTIAL")
            self.assertFalse(q1["scope_complete"])
            self.assertEqual(len(set(cond_ranges_in_q)), 1)
            self.assertTrue(cond_ranges_in_q[0][0].startswith(cond_chunk1_prefix))

            # 3) Q2 after NV_CONDITIONAL chunk 1 recovers -> recovers ONLY that 1 chunk -> SUCCESS!
            phase["mode"] = "Q2"
            cond_fail["fail"] = False
            cond_ranges_in_q.clear()
            cutoff3 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=KST)
            q2 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff3)
            self.assertEqual(q2["status"], "SUCCESS")
            self.assertTrue(q2["scope_complete"])
            self.assertEqual(len(set(cond_ranges_in_q)), 1)
            self.assertTrue(cond_ranges_in_q[0][0].startswith(cond_chunk1_prefix))

            # 4) Q3 after everything is clean -> 0 NV_CONDITIONAL calls (no wasteful re-query)!
            phase["mode"] = "Q3"
            cond_ranges_in_q.clear()
            cutoff4 = datetime(2026, 12, 16, 13, 0, 0, tzinfo=KST)
            q3 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff4)
            self.assertEqual(q3["status"], "SUCCESS")
            self.assertEqual(len(cond_ranges_in_q), 0)

    def test_f13_pending_discoveries_recovered_on_normal_q_details(self) -> None:
        """F13-3: When NV_CHANGED discovers 2026121600000501 and NV_DETAILS fails (503), subsequent normal Q
        MUST recover 2026121600000501 via NV_DETAILS from pending_discoveries, stay PARTIAL if still failing,
        resolve it on success, and not re-query it once resolved."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db = OperationsDB(tmp / "ops.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("NV", "Naver")
            alloc.register_account("NV", "네이버1")

            state = {"phase": "DAY_START", "details_ok": False}
            details_requested: list[list[str]] = []

            def _nv_sender(ex: RawHttpExchange) -> RawHttpResponse:
                if "last-changed-statuses" in ex.url:
                    # Only Day Start chunk emits 2026121600000501; subsequent Qs have 0 new changed IDs
                    if state["phase"] == "DAY_START" and "2026-12-15" in ex.url:
                        return RawHttpResponse(
                            200,
                            json.dumps(
                                {
                                    "data": {
                                        "count": 1,
                                        "lastChangeStatuses": [
                                            {
                                                "orderId": "2026121600000500",
                                                "productOrderId": "2026121600000501",
                                                "lastChangedType": "PAYED",
                                                "lastChangedDate": "2026-12-16T09:00:00+09:00",
                                            }
                                        ],
                                    }
                                }
                            ).encode("utf-8"),
                        )
                    return RawHttpResponse(
                        200, json.dumps({"data": {"count": 0, "lastChangeStatuses": []}}).encode("utf-8")
                    )

                if "/product-orders/query" in ex.url and ex.method == "POST":
                    body = json.loads(ex.body_bytes.decode("utf-8"))
                    ids = list(body.get("productOrderIds") or [])
                    details_requested.append(ids)
                    if not state["details_ok"]:
                        return RawHttpResponse(503, b'{"message":"details_down"}')
                    return RawHttpResponse(
                        200,
                        json.dumps(
                            {
                                "data": [
                                    {
                                        "order": {"orderId": "2026121600000500", "orderDate": "2026-12-16T09:00:00+09:00"},
                                        "productOrder": {
                                            "productOrderId": "2026121600000501",
                                            "productOrderStatus": "PAYED",
                                            "sellerProductCode": "SKU-501",
                                            "quantity": 1,
                                        },
                                    }
                                ]
                            }
                        ).encode("utf-8"),
                    )

                return RawHttpResponse(
                    200,
                    json.dumps(
                        {"data": {"contents": [], "pagination": {"page": 1, "hasNext": False}}}
                    ).encode("utf-8"),
                )

            adapter = NaverChannelAdapter(
                "NV01", NaverCredentials("CID", token_provider=lambda: "TOK"), http_sender=_nv_sender
            )
            ctrl = StaffWorkflowController(db, WorkLogger(), adapters={"NV01": adapter})
            wdate = date(2026, 12, 16)
            cutoff1 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=KST)

            # 1) Day Start: 2026121600000501 discovered, NV_DETAILS 503 -> pending_discoveries has 2026121600000501
            ds = ctrl.run_day_start_or_sync("NV01", wdate, mode="DAY_START", cutoff_kst=cutoff1)
            self.assertEqual(ds["status"], "PARTIAL")
            self.assertEqual(ds["remaining_pending_discoveries"], 1)
            self.assertFalse(ds["scope_complete"])

            # 2) Q1 (0 new changed IDs, NV_DETAILS still 503) -> MUST still try NV_DETAILS(["2026121600000501"]) & stay PARTIAL
            state["phase"] = "Q1"
            details_requested.clear()
            cutoff2 = datetime(2026, 12, 16, 11, 0, 0, tzinfo=KST)
            q1 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff2)
            self.assertTrue(any("2026121600000501" in ids for ids in details_requested))
            self.assertEqual(q1["status"], "PARTIAL")
            self.assertEqual(q1["remaining_pending_discoveries"], 1)
            self.assertFalse(q1["scope_complete"])

            # 3) Q2 (NV_DETAILS now 200) -> recovers 2026121600000501, clears pending_discoveries -> SUCCESS!
            state["phase"] = "Q2"
            state["details_ok"] = True
            details_requested.clear()
            cutoff3 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=KST)
            q2 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff3)
            self.assertEqual(details_requested, [["2026121600000501"]])
            self.assertEqual(q2["status"], "SUCCESS")
            self.assertEqual(q2["remaining_pending_discoveries"], 0)
            self.assertTrue(q2["scope_complete"])

            # 4) Q3 -> pending_discoveries is empty, so 0 redundant NV_DETAILS calls!
            state["phase"] = "Q3"
            details_requested.clear()
            cutoff4 = datetime(2026, 12, 16, 13, 0, 0, tzinfo=KST)
            q3 = ctrl.run_day_start_or_sync("NV01", wdate, mode="Q", cutoff_kst=cutoff4)
            self.assertEqual(details_requested, [])
            self.assertEqual(q3["status"], "SUCCESS")


if __name__ == "__main__":
    unittest.main()
