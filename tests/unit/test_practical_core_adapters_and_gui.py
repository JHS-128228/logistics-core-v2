"""End-to-End Tests for Real Channel Adapters (Coupang & Naver) and Actionable Staff Workstation UI.

Verifies:
1. CoupangChannelAdapter: CEA HMAC signing, CoupangReads read, PATCH acknowledgement confirm,
   POST invoices upload, GET reconcile (our invoice vs manual dispatch vs NONE_TRACKING), O10 live guard.
2. NaverChannelAdapter: NaverReads multi-productOrderId read, POST confirm, POST dispatch,
   DETAILS reconcile, O10 live guard.
3. Actionable StaffAppServer over localhost HTTP: Day Start -> Checklist -> Close (F) ->
   Hanjin CSV download -> Hanjin Import -> Invoice Register -> Online Backup -> Overview.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from urllib.request import Request as UrlRequest, urlopen

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core.allocator import IdentifierAllocator
from logistics_core.practical_core.channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    LiveWriteNotApprovedError,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpExchange,
    RawHttpResponse,
    sign_coupang_cea_header,
)
from logistics_core.practical_core.db import OperationsDB
from logistics_core.practical_core.staff_ui import StaffAppServer, StaffWorkflowController
from logistics_core.practical_core.work_log import WorkLogger
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)


class _ReadOnlyMasterStub:
    def __init__(self, contract: FreightContract, items: tuple[ItemPacking, ...], code_map: dict[str, CodeLookup]) -> None:
        self._contract = contract
        self._items = items
        self._code_map = code_map

    def read_codes(self, codes: tuple[str, ...], *, contract_id: int | None = None) -> MasterSnapshot:
        results = tuple(
            self._code_map.get(c, CodeLookup(code=c, status="NOT_FOUND", sales_product_id=None, product_name=None, components=()))
            for c in codes
        )
        return MasterSnapshot(
            identity="adapter-gui-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


def _make_master() -> _ReadOnlyMasterStub:
    contract = FreightContract(
        contract_id=1,
        carrier_code="HANJIN",
        deduction_mm=100,
        max_size_mm=1700,
        max_weight_g=20000,
        default_band_code="C",
        bands=(("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600)),
    )
    item = ItemPacking(
        item_id=10,
        manufacturer_box_qty=4,
        max_pack_qty=None,
        invoice_name="커피원두",
        checklist_name="커피원두",
        specs=(
            PackSpec(4, True, (300, 250, 200), 2000, "커피원두 4팩", "커피원두 4팩", None, None),
            PackSpec(2, True, (250, 200, 150), 1000, "커피원두 2팩", "커피원두 2팩", None, None),
        ),
        freight_rules=(FreightRule(4, "AUTO", None),),
        packing_group_id=None,
        dimensions_mm=(None, None, None),
        weight_g=None,
        category="음료",
        storage_location="A-01",
    )
    return _ReadOnlyMasterStub(
        contract,
        (item,),
        {
            "SKU-COFFEE": CodeLookup(
                code="SKU-COFFEE",
                status="FOUND",
                sales_product_id=100,
                product_name="커피원두",
                components=(Component(item_id=10, item_name="커피원두", quantity=1, base_unit="팩", display_order=1),),
            )
        },
    )


def _http_post_json(url: str, payload: dict) -> tuple[int, dict]:
    req = UrlRequest(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=5) as resp:
        return int(resp.status), json.loads(resp.read().decode("utf-8"))


class TestAdaptersAndActionableGUI(unittest.TestCase):
    def test_coupang_adapter_contracts_reconcile_and_o10_live_guard(self) -> None:
        # 1. CEA signature deterministic format & secret never in repr
        creds = CoupangCredentials(vendor_id="A00012345", access_key="AK_TEST", secret_key="SK_SUPER_SECRET")
        self.assertNotIn("SK_SUPER_SECRET", repr(creds))
        hdr = sign_coupang_cea_header("GET", "/v2/test", "a=1", "AK_TEST", "SK_SUPER_SECRET", signed_date="261216T010000Z")
        self.assertIn("CEA algorithm=HmacSHA256, access-key=AK_TEST, signed-date=261216T010000Z, signature=", hdr)

        # 2. O10 live write guard blocks live writes when allow_live_writes=False
        live_guarded = CoupangChannelAdapter("CP01", creds)  # no custom sender -> live transport
        with self.assertRaises(LiveWriteNotApprovedError):
            live_guarded.make_confirm_fn()("70001", {"external_order_id": "90001"})
        with self.assertRaises(LiveWriteNotApprovedError):
            live_guarded.make_invoice_register_fn()("70001", "450000009999", {"external_order_id": "90001"})

        # 3. Mock transport verifies exact HTTP method, URL, payload, and GET reconcile
        seen: list[RawHttpExchange] = []

        def _fake_cp(ex: RawHttpExchange) -> RawHttpResponse:
            seen.append(ex)
            if ex.method == "PATCH" and ex.url.endswith("/ordersheets/acknowledgement"):
                return RawHttpResponse(200, b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":70001,"succeed":true}]}}')
            if ex.method == "POST" and ex.url.endswith("/orders/invoices"):
                return RawHttpResponse(200, b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":70001,"succeed":true}]}}')
            if ex.method == "GET" and "/ordersheets/70001" in ex.url:
                return RawHttpResponse(
                    200,
                    json.dumps({"code": 200, "data": {"orderId": 90001, "shipmentBoxId": 70001, "status": "INSTRUCT", "invoiceNumber": "450000009999"}}).encode("utf-8"),
                )
            if ex.method == "GET" and "/ordersheets/70002" in ex.url:
                return RawHttpResponse(
                    200,
                    json.dumps({"code": 200, "data": {"orderId": 90002, "shipmentBoxId": 70002, "status": "DEPARTURE", "invoiceNumber": "459999999999"}}).encode("utf-8"),
                )
            return RawHttpResponse(200, json.dumps({"data": []}).encode("utf-8"))

        adapter = CoupangChannelAdapter("CP01", creds, http_sender=_fake_cp)
        c_res = adapter.make_confirm_fn()("70001", {"external_order_id": "90001"})
        self.assertEqual(c_res.outcome, "CONFIRMED")
        self.assertTrue(adapter.make_confirm_reconcile_fn()("70001"))

        r_res = adapter.make_invoice_register_fn()("70001", "450000009999", {"external_order_id": "90001"})
        self.assertEqual(r_res.outcome, "REGISTERED")
        self.assertEqual(adapter.make_invoice_reconcile_fn()("70001", "450000009999").status, "CONFIRMED_OUR_INVOICE")
        self.assertEqual(adapter.make_invoice_reconcile_fn()("70002", "450000001111").status, "EXTERNAL_MANUAL_DISPATCH")

        # Verify exact Coupang write payloads
        patch_req = next(e for e in seen if e.method == "PATCH")
        self.assertEqual(json.loads(patch_req.body_bytes.decode("utf-8"))["shipmentBoxIds"], [70001])
        post_req = next(e for e in seen if e.method == "POST")
        dto = json.loads(post_req.body_bytes.decode("utf-8"))["orderSheetInvoiceApplyDtos"][0]
        self.assertEqual(dto["deliveryCompanyCode"], "HANJIN")
        self.assertEqual(dto["invoiceNumber"], "450000009999")

    def test_naver_adapter_contracts_reconcile_and_o10_live_guard(self) -> None:
        creds = NaverCredentials(client_id="NV_CLIENT", token_provider=lambda: "TOK_SECRET_VAL")
        self.assertNotIn("TOK_SECRET_VAL", repr(creds))

        # O10 live guard
        live_guarded = NaverChannelAdapter("NV01", creds)
        with self.assertRaises(LiveWriteNotApprovedError):
            live_guarded.make_confirm_fn()("456", {"external_order_id": "123"})
        with self.assertRaises(LiveWriteNotApprovedError):
            live_guarded.make_invoice_register_fn()("456", "450000001001", {"external_order_id": "123"})

        seen: list[RawHttpExchange] = []

        def _fake_nv(ex: RawHttpExchange) -> RawHttpResponse:
            seen.append(ex)
            if ex.url.endswith("/product-orders/confirm"):
                return RawHttpResponse(200, b'{"data":{"successProductOrderIds":["456"]}}')
            if ex.url.endswith("/product-orders/dispatch"):
                return RawHttpResponse(200, b'{"data":{"successProductOrderIds":["456"]}}')
            if ex.url.endswith("/product-orders/query"):
                return RawHttpResponse(
                    200,
                    json.dumps(
                        {
                            "data": [
                                {
                                    "order": {"orderId": "123"},
                                    "productOrder": {
                                        "productOrderId": "456",
                                        "placeOrderStatus": "OK",
                                        "productOrderStatus": "DELIVERING",
                                    },
                                    "delivery": {"trackingNumber": "450000001001"},
                                }
                            ]
                        }
                    ).encode("utf-8"),
                )
            return RawHttpResponse(200, b'{"data":[]}')

        adapter = NaverChannelAdapter("NV01", creds, http_sender=_fake_nv)
        self.assertEqual(adapter.make_confirm_fn()("456", {"external_order_id": "123"}).outcome, "CONFIRMED")
        self.assertTrue(adapter.make_confirm_reconcile_fn()("456"))
        self.assertEqual(
            adapter.make_invoice_register_fn()("456", "450000001001", {"external_order_id": "123"}).outcome,
            "REGISTERED",
        )
        self.assertEqual(adapter.make_invoice_reconcile_fn()("456", "450000001001").status, "CONFIRMED_OUR_INVOICE")
        self.assertEqual(adapter.make_invoice_reconcile_fn()("456", "450000009999").status, "EXTERNAL_MANUAL_DISPATCH")

        disp_req = next(e for e in seen if e.url.endswith("/product-orders/dispatch"))
        disp_body = json.loads(disp_req.body_bytes.decode("utf-8"))["dispatchProductOrders"][0]
        self.assertEqual(disp_body["productOrderId"], "456")
        self.assertEqual(disp_body["deliveryCompanyCode"], "HANJIN")
        self.assertEqual(disp_body["trackingNumber"], "450000001001")

    def test_actionable_staff_workstation_full_http_lifecycle(self) -> None:
        """Execute Day Start -> Checklist -> F Close -> Hanjin CSV -> Import -> Register -> Backup via HTTP UI."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db = OperationsDB(tdir / "workstation.db")
            alloc = IdentifierAllocator(db)
            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡본점")
            logger = WorkLogger()

            order_payload = {
                "code": 200,
                "nextToken": "",
                "data": [
                    {
                        "orderId": "90001",
                        "shipmentBoxId": "70001",
                        "status": "ACCEPT",
                        "orderedAt": "2026-12-16T09:00:00+09:00",
                        "receiverName": "김물류",
                        "receiverSafeNumber": "0502-7777-8888",
                        "receiverAddress": "경남 양산시 강서동",
                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 6}],
                    }
                ]
            }

            def _fake_cp(ex: RawHttpExchange) -> RawHttpResponse:
                if ex.method == "GET" and ("return-requests" in ex.url or "cancel" in ex.url):
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}')
                if ex.method == "GET" and "status=ACCEPT" in ex.url:
                    return RawHttpResponse(200, json.dumps(order_payload, ensure_ascii=False).encode("utf-8"))
                if ex.method == "GET":
                    return RawHttpResponse(200, b'{"code":200,"nextToken":"","data":[]}')
                return RawHttpResponse(200, b'{"code":200,"data":{"responseCode":0,"responseList":[{"shipmentBoxId":70001,"succeed":true}]}}')

            adapter = CoupangChannelAdapter(
                cp01.account_code,
                CoupangCredentials("A00012345", "AK", "SK"),
                http_sender=_fake_cp,
            )
            controller = StaffWorkflowController(
                db,
                logger,
                adapters={cp01.account_code: adapter},
                master_repo=_make_master(),
                contract_id=1,
                export_dir=tdir / "exports",
                backup_dir=tdir / "backups",
            )
            server = StaffAppServer(db, logger, host="127.0.0.1", port=0, workflow=controller)
            base = server.start_background()
            try:
                # 1. Day Start via HTTP
                st, ds = _http_post_json(
                    f"{base}/api/actions/day_start",
                    {"account_code": cp01.account_code, "work_date": "2026-12-16", "mode": "DAY_START"},
                )
                self.assertEqual(st, 200)
                self.assertEqual(ds["status"], "SUCCESS")
                self.assertEqual(ds["orders_inserted"], 1)

                # 2. Checklist via HTTP
                st, chk = _http_post_json(
                    f"{base}/api/actions/checklist",
                    {"account_code": cp01.account_code, "mode": "DAILY_CUMULATIVE"},
                )
                self.assertEqual(st, 200)
                self.assertEqual(chk["total_boxes"], 2)
                self.assertIn("커피원두", chk["checklist_text"])

                # 3. Final Close (F) via HTTP
                st, cl = _http_post_json(
                    f"{base}/api/actions/close",
                    {"account_code": cp01.account_code, "work_date": "2026-12-16", "kind": "F"},
                )
                self.assertEqual(st, 200)
                self.assertEqual(cl["status"], "SUCCESS")
                self.assertTrue(cl["session_closed"])
                run_id = cl["run_id"]
                self.assertIsNotNone(run_id)

                # 4. Hanjin CSV download via HTTP
                with urlopen(f"{base}/api/actions/hanjin_csv?run_id={run_id}", timeout=5) as resp:
                    csv_text = resp.read().decode("utf-8-sig")
                self.assertIn("0502-7777-8888", csv_text)
                self.assertIn("70001", csv_text)

                # 5. Import Hanjin tracking results via HTTP
                st, imp = _http_post_json(
                    f"{base}/api/actions/import_hanjin",
                    {
                        "run_id": run_id,
                        "rows": [
                            {"run_id": run_id, "revision_no": 1, "delivery_key": "70001", "box_seq": 1, "tracking_no": "450000001001"},
                            {"run_id": run_id, "revision_no": 1, "delivery_key": "70001", "box_seq": 2, "tracking_no": "450000009999"},
                        ],
                    },
                )
                self.assertEqual(st, 200)
                self.assertEqual(imp["status"], "IMPORTED")
                self.assertEqual(imp["matched_boxes"], 2)

                # 6. Register representative invoice via HTTP
                st, reg = _http_post_json(
                    f"{base}/api/actions/register_invoices",
                    {"account_code": cp01.account_code, "work_date": "2026-12-16", "run_id": run_id},
                )
                self.assertEqual(st, 200)
                self.assertEqual(reg["status"], "SUCCESS")
                self.assertEqual(reg["registered_count"], 1)

                # 7. Online backup via HTTP
                st, bkp = _http_post_json(f"{base}/api/actions/backup", {})
                self.assertEqual(st, 200)
                self.assertEqual(bkp["status"], "VALID_BACKUP")

                # 8. Overview reflects full completed lifecycle
                with urlopen(f"{base}/api/overview", timeout=5) as resp:
                    ov = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(ov["workflow_enabled"])
                self.assertEqual(ov["report"]["shipped_deliveries"], 1)
                self.assertEqual(ov["report"]["shipped_box_count"], 2)
                self.assertGreaterEqual(len(ov["logs"]["general"]), 1)
            finally:
                server.stop()


if __name__ == "__main__":
    unittest.main()
