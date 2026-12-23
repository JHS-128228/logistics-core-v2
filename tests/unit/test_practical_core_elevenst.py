"""11st (ST) Phase 2 Full Read, Claim, Confirm, Dispatch & Reconcile Unit Test Suite.

Covers:
1. EUC-KR / CP949 XML parsing (multi-order, bundle dlvNo grouping, empty result_code=0, API error,
   malformed XML, partial_fields_only non-clobbering for orderlistalladdr) and official _ST_STATUS_MAP.
2. M02/M03 exact SKU matching (`sellerStockCd` priority without `.strip()`, fallback to `sellerPrdCd`).
3. O10 live-write guard (`allow_live_writes=False` raises `LiveWriteNotApprovedError`) & Hanjin `00011`.
4. `reqpackaging` confirm (dedup by main `prdNo`, `addPrdYn=N -> addPrdNo=null`, 0/FAILED/UNKNOWN/partial).
5. `reqdelivery` dispatch (`01`/`00011`, 0/FAILED/UNKNOWN).
6. 3-state GET reconcile via `orderlistalladdr` (confirm + invoice, DB-backed lookup after restart).
7. Shipment-scoped 11st claim reconciliation (sibling isolation, WITHDRAW > DONE > REQ regardless of order,
   partial/full cancel deduction, return/exchange holds).
8. End-to-end Day Start -> Packing -> Checklist -> Close P -> Hanjin -> Invoice Register -> Reconcile
   & Single-Order Detail lookup by `dlvNo` without clobbering SKU.
9. Pending failed-range recovery & multi-account `.env` loading.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from logistics_core.identifiers import WorkKind
from logistics_core.practical_core import (
    ChannelSyncService,
    CloseService,
    ElevenStChannelAdapter,
    ElevenStCredentials,
    IdentifierAllocator,
    InvoiceService,
    LiveWriteNotApprovedError,
    OperationsDB,
    OrderDocumentStore,
    WorkLogger,
    build_checklist,
    build_hanjin_rows,
    build_overview_payload,
    extract_exact_sku_code,
    plan_deliveries_for_orders,
    render_checklist_text,
)
from logistics_core.practical_core.channel_adapters import (
    RawHttpExchange,
    RawHttpResponse,
    _ST_STATUS_MAP,
    _parse_11st_orders_xml,
)
from logistics_core.practical_core.cli import _load_adapters_and_accounts
from logistics_core.practical_core.staff_ui import StaffWorkflowController
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)

KST = timezone(timedelta(hours=9))


class _ReadOnlyMasterStub:
    def __init__(
        self,
        contract: FreightContract,
        items: tuple[ItemPacking, ...],
        code_map: dict[str, CodeLookup],
    ) -> None:
        self._contract = contract
        self._items = items
        self._code_map = code_map

    def read_codes(self, codes: tuple[str, ...], *, contract_id: int | None = None) -> MasterSnapshot:
        results = tuple(
            self._code_map.get(
                c,
                CodeLookup(code=c, status="NOT_FOUND", sales_product_id=None, product_name=None, components=()),
            )
            for c in codes
        )
        return MasterSnapshot(
            identity="synthetic-st-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


def _xml_resp(xml_str: str, *, status: int = 200) -> RawHttpResponse:
    return RawHttpResponse(
        status=status,
        body=xml_str.encode("euc-kr"),
        headers={"Content-Type": "application/xml;charset=euc-kr"},
    )


def _sample_11st_complete_xml_euckr() -> bytes:
    """Synthetic EUC-KR 11st XML with 1 bundle order (2 lines same dlvNo)."""
    xml_str = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <ns2:order>
    <ordNo>20261222123456789</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <dlvNo>9001002001</dlvNo>
    <ordPrdStat>202</ordPrdStat>
    <ordDt>2026-12-22 09:15:00</ordDt>
    <ordStlEndDt>2026-12-22 09:15:30</ordStlEndDt>
    <dlvSndDue>2026-12-23 23:59:59</dlvSndDue>
    <prdNo>55510001</prdNo>
    <prdStckNo>88810001</prdStckNo>
    <prdNm>테스트 박스 상품 A</prdNm>
    <slctPrdOptNm>옵션: 기본형</slctPrdOptNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd>
    <sellerPrdCd>PRD-A-FALLBACK</sellerPrdCd>
    <ordQty>2</ordQty>
    <selPrc>12000</selPrc>
    <ordAmt>24000</ordAmt>
    <ordPayAmt>24000</ordPayAmt>
    <ordPayAmtPerSeq>24000</ordPayAmtPerSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <bndlDlvSeq>1</bndlDlvSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>0501-1111-2222</rcvrPrtblNo>
    <rcvrTlphn>02-1234-5678</rcvrTlphn>
    <rcvrMailNo>06236</rcvrMailNo>
    <rcvrBaseAddr>서울특별시 강남구 테헤란로 123</rcvrBaseAddr>
    <rcvrDtlsAddr>101동 202호</rcvrDtlsAddr>
    <ordDlvReqCont>문 앞에 놓아주세요</ordDlvReqCont>
    <ordNm>김주문자</ordNm>
    <ordPrtblTel>010-9999-8888</ordPrtblTel>
    <ordTlphnNo></ordTlphnNo>
    <invcNo></invcNo>
    <dlvEtprsCd></dlvEtprsCd>
    <dlvMthdCd>01</dlvMthdCd>
  </ns2:order>
  <ns2:order>
    <ordNo>20261222123456789</ordNo>
    <ordPrdSeq>2</ordPrdSeq>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <dlvNo>9001002001</dlvNo>
    <ordPrdStat>202</ordPrdStat>
    <ordDt>2026-12-22 09:15:00</ordDt>
    <ordStlEndDt>2026-12-22 09:15:30</ordStlEndDt>
    <prdNo>55510002</prdNo>
    <prdStckNo>88810002</prdStckNo>
    <prdNm>테스트 상품 B</prdNm>
    <slctPrdOptNm></slctPrdOptNm>
    <sellerStockCd></sellerStockCd>
    <sellerPrdCd>SKU-B-PRD</sellerPrdCd>
    <ordQty>1</ordQty>
    <bndlDlvYN>Y</bndlDlvYN>
    <bndlDlvSeq>1</bndlDlvSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>0501-1111-2222</rcvrPrtblNo>
    <rcvrMailNo>06236</rcvrMailNo>
    <rcvrBaseAddr>서울특별시 강남구 테헤란로 123</rcvrBaseAddr>
    <rcvrDtlsAddr>101동 202호</rcvrDtlsAddr>
    <ordDlvReqCont>문 앞에 놓아주세요</ordDlvReqCont>
    <ordNm>김주문자</ordNm>
    <ordPrtblTel>010-9999-8888</ordPrtblTel>
  </ns2:order>
</ns2:orders>"""
    return xml_str.encode("euc-kr")


def _sample_11st_empty_xml_euckr() -> bytes:
    xml_str = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <result_code>0</result_code>
  <result_text>조회된 결과가 없습니다.</result_text>
</ns2:orders>"""
    return xml_str.encode("euc-kr")


def _sample_11st_error_xml_euckr() -> bytes:
    xml_str = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <result_code>-3100</result_code>
  <result_text>인증키가 유효하지 않습니다.</result_text>
</ns2:orders>"""
    return xml_str.encode("euc-kr")


def _result_order_xml(code: str, text: str = "성공") -> str:
    return f"""<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <result_code>{code}</result_code>
  <result_text>{text}</result_text>
</ResultOrder>"""


def _orderlistalladdr_xml(rows: list[dict[str, str]]) -> str:
    items = []
    for r in rows:
        items.append(
            f"""  <ns2:order>
    <dlvNo>{r['dlvNo']}</dlvNo>
    <ordCnQty>{r.get('ordCnQty', '0')}</ordCnQty>
    <ordNo>{r['ordNo']}</ordNo>
    <ordPrdSeq>{r.get('ordPrdSeq', '1')}</ordPrdSeq>
    <ordPrdStatNm>{r.get('ordPrdStatNm', '')}</ordPrdStatNm>
    <ordPrdStat>{r['ordPrdStat']}</ordPrdStat>
    <ordQty>{r.get('ordQty', '1')}</ordQty>
    <prdNm>{r.get('prdNm', '테스트 상품')}</prdNm>
    <prdNo>{r.get('prdNo', '55510001')}</prdNo>
    <rcvrNm>{r.get('rcvrNm', '홍길동')}</rcvrNm>
    <rcvrPrtblNo>{r.get('rcvrPrtblNo', '0501-1111-2222')}</rcvrPrtblNo>
    <rcvrMailNo>{r.get('rcvrMailNo', '06236')}</rcvrMailNo>
    <rcvrBaseAddr>{r.get('rcvrBaseAddr', '서울특별시 강남구 테헤란로 123')}</rcvrBaseAddr>
    <rcvrDtlsAddr>{r.get('rcvrDtlsAddr', '101동 202호')}</rcvrDtlsAddr>
    <dlvMthdCd>{r.get('dlvMthdCd', '01')}</dlvMthdCd>
    <dlvEtprsCd>{r.get('dlvEtprsCd', '')}</dlvEtprsCd>
    <invcNo>{r.get('invcNo', '')}</invcNo>
    <sndEndDt>{r.get('sndEndDt', '')}</sndEndDt>
  </ns2:order>"""
        )
    return (
        '<?xml version="1.0" encoding="euc-kr" standalone="yes"?>\n'
        '<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">\n'
        + "\n".join(items)
        + "\n</ns2:orders>"
    )


class TestPracticalCoreElevenSt(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.db = OperationsDB(self.tmp_path / "LogisticsOperations.db")
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.logger = WorkLogger()
        self.work_date = date(2026, 12, 22)

        self.contract = FreightContract(
            contract_id=1,
            carrier_code="HANJIN",
            deduction_mm=100,
            max_size_mm=1700,
            max_weight_g=20000,
            default_band_code="C",
            bands=(("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600)),
        )
        self.items = (
            ItemPacking(
                item_id=101,
                manufacturer_box_qty=None,
                max_pack_qty=None,
                invoice_name="테스트상품A",
                checklist_name="테스트상품A",
                specs=(
                    PackSpec(2, True, (300, 200, 150), 2000, "테스트상품A 2팩", "테스트상품A 2팩", None, None),
                    PackSpec(1, True, (200, 150, 100), 1000, "테스트상품A 1팩", "테스트상품A 1팩", None, None),
                ),
                freight_rules=(FreightRule(2, "AUTO", None),),
                packing_group_id=None,
                dimensions_mm=(None, None, None),
                weight_g=None,
                category="테스트",
                storage_location="A-01",
            ),
            ItemPacking(
                item_id=102,
                manufacturer_box_qty=None,
                max_pack_qty=None,
                invoice_name="테스트상품B",
                checklist_name="테스트상품B",
                specs=(
                    PackSpec(1, True, (250, 200, 100), 1200, "테스트상품B 1팩", "테스트상품B 1팩", None, None),
                ),
                freight_rules=(FreightRule(1, "AUTO", None),),
                packing_group_id=None,
                dimensions_mm=(None, None, None),
                weight_g=None,
                category="테스트",
                storage_location="A-02",
            ),
        )
        self.master = _ReadOnlyMasterStub(
            self.contract,
            self.items,
            {
                "SKU-A-EXACT": CodeLookup(
                    code="SKU-A-EXACT",
                    status="FOUND",
                    sales_product_id=1001,
                    product_name="테스트 박스 상품 A",
                    components=(Component(item_id=101, item_name="테스트상품A", quantity=1, base_unit="팩", display_order=1),),
                ),
                "SKU-B-PRD": CodeLookup(
                    code="SKU-B-PRD",
                    status="FOUND",
                    sales_product_id=1002,
                    product_name="테스트 상품 B",
                    components=(Component(item_id=102, item_name="테스트상품B", quantity=1, base_unit="팩", display_order=1),),
                ),
            },
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_official_st_status_map(self) -> None:
        self.assertEqual(_ST_STATUS_MAP["202"], "PAYED")
        self.assertEqual(_ST_STATUS_MAP["301"], "PREPARING")
        self.assertEqual(_ST_STATUS_MAP["401"], "DELIVERING")
        self.assertEqual(_ST_STATUS_MAP["501"], "DELIVERED")
        self.assertEqual(_ST_STATUS_MAP["601"], "CLAIM_REQUEST")
        self.assertEqual(_ST_STATUS_MAP["701"], "CANCEL_REQUEST")
        self.assertEqual(_ST_STATUS_MAP["801"], "REAPPROVAL_WAITING")
        self.assertEqual(_ST_STATUS_MAP["901"], "PURCHASE_DECIDED")
        self.assertEqual(_ST_STATUS_MAP["A01"], "RETURNED")
        self.assertEqual(_ST_STATUS_MAP["B01"], "CANCELED")
        self.assertEqual(_ST_STATUS_MAP["C01"], "CANCELED")

    def test_xml_parsing_euckr_bundle_empty_error_and_partial_mode(self) -> None:
        headers = {"Content-Type": "application/xml;charset=euc-kr"}
        ships, issues, _meta = _parse_11st_orders_xml(_sample_11st_complete_xml_euckr(), headers, default_status="PAYED")
        self.assertEqual(issues, [])
        self.assertEqual(len(ships), 1)
        shp = ships[0]
        self.assertEqual(shp["orderId"], "20261222123456789")
        self.assertEqual(shp["shipmentBoxId"], "9001002001")
        self.assertEqual(shp["status"], "PAYED")
        self.assertEqual(shp["receiver"]["name"], "홍길동")
        self.assertEqual(shp["receiver"]["safeNumber"], "0501-1111-2222")
        self.assertEqual(shp["parcelPrintMessage"], "문 앞에 놓아주세요")
        self.assertEqual(len(shp["orderItems"]), 2)
        self.assertEqual(shp["orderItems"][0]["sequenceNo"], "1:55510001")
        self.assertEqual(shp["orderItems"][0]["sellerStockCd"], "SKU-A-EXACT")
        self.assertEqual(shp["orderItems"][1]["sequenceNo"], "2:55510002")
        self.assertEqual(shp["orderItems"][1]["sellerStockCd"], "")
        self.assertEqual(shp["orderItems"][1]["sellerPrdCd"], "SKU-B-PRD")

        # Partial status XML (orderlistalladdr) with empty <sellerStockCd/> must NOT emit empty SKU or orderer
        partial_xml = _orderlistalladdr_xml(
            [{"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "1", "ordPrdStat": "301"}]
        ).replace("</prdNo>", "</prdNo><sellerStockCd/>").encode("euc-kr")
        pships, pissues, _ = _parse_11st_orders_xml(partial_xml, headers, default_status="", partial_fields_only=True)
        self.assertEqual(pissues, [])
        self.assertEqual(len(pships), 1)
        self.assertEqual(pships[0]["status"], "PREPARING")
        self.assertNotIn("orderer", pships[0])
        self.assertNotIn("parcelPrintMessage", pships[0])
        self.assertNotIn("sellerStockCd", pships[0]["orderItems"][0])
        self.assertNotIn("sellerPrdCd", pships[0]["orderItems"][0])

        # F-11: Unexpected root tag like <html/> MUST fail with INVALID_XML_ROOT (not empty success!)
        ships_html, issues_html, _ = _parse_11st_orders_xml(b"<html><body>error</body></html>", headers)
        self.assertEqual(ships_html, [])
        self.assertEqual(issues_html, ["INVALID_XML_ROOT"])

        # Empty valid response
        ships_e, issues_e, meta_e = _parse_11st_orders_xml(_sample_11st_empty_xml_euckr(), headers)
        self.assertEqual(ships_e, [])
        self.assertEqual(issues_e, [])
        self.assertEqual(meta_e.get("result_code"), "0")

        # API error response
        ships_err, issues_err, _ = _parse_11st_orders_xml(_sample_11st_error_xml_euckr(), headers)
        self.assertEqual(ships_err, [])
        self.assertEqual(issues_err, ["API_11ST_ERROR:-3100"])

        # Malformed XML
        ships_bad, issues_bad, _ = _parse_11st_orders_xml(b"<orders><broken>", headers)
        self.assertEqual(ships_bad, [])
        self.assertEqual(issues_bad, ["XML_PARSE_ERROR"])

    def test_exact_sku_extraction_no_strip_and_fallback(self) -> None:
        code1, fld1 = extract_exact_sku_code("ST", {"sellerStockCd": " SKU-SPACE ", "sellerPrdCd": "PRD-1"})
        self.assertEqual(code1, " SKU-SPACE ")
        self.assertEqual(fld1, "sellerStockCd")

        code2, fld2 = extract_exact_sku_code("ST", {"sellerStockCd": "", "sellerPrdCd": " PRD-RAW "})
        self.assertEqual(code2, " PRD-RAW ")
        self.assertEqual(fld2, "sellerPrdCd")

        code3, fld3 = extract_exact_sku_code("ST", {"sellerStockCd": "", "sellerPrdCd": None})
        self.assertIsNone(code3)
        self.assertEqual(fld3, "sellerStockCd/sellerPrdCd")

    def test_o10_live_write_guard_and_hanjin_carrier_code(self) -> None:
        # Both live transport AND injected custom http_sender MUST enforce allow_live_writes=False (F-08)
        for sender in (None, lambda _ex: RawHttpResponse(200, b"", {})):
            adp = ElevenStChannelAdapter(
                "ST01",
                ElevenStCredentials(api_key="live-key"),
                http_sender=sender,
                allow_live_writes=False,
                delivery_company_code="HANJIN",
            )
            self.assertEqual(adp.delivery_company_code, "00011")
            with self.assertRaises(LiveWriteNotApprovedError):
                adp.make_confirm_fn()("9001002001", {"orderId": "20261222123456789"})
            with self.assertRaises(LiveWriteNotApprovedError):
                adp.make_invoice_register_fn()("9001002001", "1234567890", {})

    def test_reqpackaging_confirm_dedup_null_addprdno_and_outcomes(self) -> None:
        seen_urls: list[str] = []
        resp_queue: list[RawHttpResponse] = []

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            return resp_queue.pop(0)

        adp = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials(api_key="k"),
            http_sender=_sender,
            allow_live_writes=True,
            sleep_fn=lambda _: None,
        )
        # Bundle: 2 items with same prdNo (deduped to 1 call), 1 different main prdNo, 1 add-on (skipped)
        ctx_payload = {
            "orderId": "20261222123456789",
            "orderItems": [
                {"ordPrdSeq": "1", "prdNo": "55510001", "addPrdYn": "N", "addPrdNo": "0"},
                {"ordPrdSeq": "2", "prdNo": "55510001", "addPrdYn": "N", "addPrdNo": "0"},
                {"ordPrdSeq": "3", "prdNo": "55510002", "addPrdYn": "N", "addPrdNo": "0"},
                {"ordPrdSeq": "4", "prdNo": "55510009", "addPrdYn": "Y", "addPrdNo": "55510001"},
            ],
        }
        resp_queue[:] = [_xml_resp(_result_order_xml("0")), _xml_resp(_result_order_xml("0"))]
        r_ok = adp.make_confirm_fn()("9001002001", ctx_payload)
        self.assertEqual(r_ok.outcome, "CONFIRMED")
        self.assertEqual(len(seen_urls), 2)
        self.assertTrue(seen_urls[0].endswith("/rest/ordservices/reqpackaging/20261222123456789/1/N/null/9001002001"))
        self.assertTrue(seen_urls[1].endswith("/rest/ordservices/reqpackaging/20261222123456789/3/N/null/9001002001"))

        # Definite business failure (-3214) on first call -> FAILED
        resp_queue[:] = [_xml_resp(_result_order_xml("-3214", "주문상태 오류"))]
        r_fail = adp.make_confirm_fn()("9001002001", ctx_payload)
        self.assertEqual(r_fail.outcome, "FAILED")

        # Ambiguous / already confirmed (-3206) -> UNKNOWN
        resp_queue[:] = [_xml_resp(_result_order_xml("-3206", "발주확인 완료"))]
        r_unk1 = adp.make_confirm_fn()("9001002001", ctx_payload)
        self.assertEqual(r_unk1.outcome, "UNKNOWN")

        # Partial confirmation (1st OK, 2nd fails) -> UNKNOWN (must reconcile!)
        resp_queue[:] = [_xml_resp(_result_order_xml("0")), _xml_resp(_result_order_xml("-3214", "오류"))]
        r_partial = adp.make_confirm_fn()("9001002001", ctx_payload)
        self.assertEqual(r_partial.outcome, "UNKNOWN")
        self.assertIn("ST_CONFIRM_PARTIAL", r_partial.detail)

        # HTTP 500 -> UNKNOWN; HTTP 400 / 403 -> FAILED; empty or undocumented result_code -> UNKNOWN (F-11)
        resp_queue[:] = [RawHttpResponse(status=500, body=b"err", headers={})] * 5
        r_500 = adp.make_confirm_fn()("9001002001", ctx_payload)
        self.assertEqual(r_500.outcome, "UNKNOWN")

        resp_queue[:] = [RawHttpResponse(status=400, body=b"bad", headers={})]
        self.assertEqual(adp.make_confirm_fn()("9001002001", ctx_payload).outcome, "FAILED")

        resp_queue[:] = [RawHttpResponse(status=403, body=b"forbidden", headers={})]
        self.assertEqual(adp.make_confirm_fn()("9001002001", ctx_payload).outcome, "FAILED")

        resp_queue[:] = [_xml_resp(_result_order_xml("", "빈코드"))]
        self.assertEqual(adp.make_confirm_fn()("9001002001", ctx_payload).outcome, "UNKNOWN")

        resp_queue[:] = [_xml_resp(_result_order_xml("-9999", "미정의코드"))]
        self.assertEqual(adp.make_confirm_fn()("9001002001", ctx_payload).outcome, "UNKNOWN")

    def test_reqdelivery_dispatch_hanjin_00011_and_outcomes(self) -> None:
        seen_urls: list[str] = []
        resp_queue: list[RawHttpResponse] = []

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            return resp_queue.pop(0)

        adp = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials(api_key="k"),
            http_sender=_sender,
            allow_live_writes=True,
            sleep_fn=lambda _: None,
        )
        reg = adp.make_invoice_register_fn()

        resp_queue[:] = [_xml_resp(_result_order_xml("0", "발송처리 완료"))]
        r_ok = reg("9001002001", "412345678901", {})
        self.assertEqual(r_ok.outcome, "REGISTERED")
        self.assertIn("/rest/ordservices/reqdelivery/", seen_urls[-1])
        self.assertTrue(seen_urls[-1].endswith("/01/00011/412345678901/9001002001"))

        resp_queue[:] = [_xml_resp(_result_order_xml("-3320", "송장번호 오류"))]
        self.assertEqual(reg("9001002001", "BAD", {}).outcome, "FAILED")

        resp_queue[:] = [_xml_resp(_result_order_xml("-3308", "이미 발송처리"))]
        self.assertEqual(reg("9001002001", "412345678901", {}).outcome, "UNKNOWN")

        resp_queue[:] = [RawHttpResponse(status=400, body=b"bad", headers={})]
        self.assertEqual(reg("9001002001", "412345678901", {}).outcome, "FAILED")

        resp_queue[:] = [_xml_resp(_result_order_xml("", "빈코드"))]
        self.assertEqual(reg("9001002001", "412345678901", {}).outcome, "UNKNOWN")

        resp_queue[:] = [RawHttpResponse(status=503, body=b"down", headers={})] * 5
        self.assertEqual(reg("9001002001", "412345678901", {}).outcome, "UNKNOWN")

    def test_3state_get_reconcilers_confirm_and_invoice_with_db_lookup(self) -> None:
        current_resp: list[RawHttpResponse] = []

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            self.assertIn("/rest/claimservice/orderlistalladdr/20261222123456789", ex.url)
            return current_resp[0]

        # Fresh adapter with EMPTY _dlv_meta_cache (simulating process restart!)
        adp = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials(api_key="k"),
            http_sender=_sender,
            sleep_fn=lambda _: None,
        )
        lookup = lambda dk: {"orderId": "20261222123456789", "dlvNo": dk, "orderItems": []} if dk == "9001002001" else None
        confirm_rec = adp.make_confirm_reconcile_fn(order_lookup_fn=lookup)
        inv_rec = adp.make_invoice_reconcile_fn(order_lookup_fn=lookup)

        # Confirm reconcile: 301 -> True, 202 -> False, mixed/601 -> None, unknown dlv -> None
        current_resp[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "1", "ordPrdStat": "301"},
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "2", "ordPrdStat": "301"},
        ]))]
        self.assertIs(confirm_rec("9001002001"), True)

        current_resp[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "1", "ordPrdStat": "202"},
        ]))]
        self.assertIs(confirm_rec("9001002001"), False)

        current_resp[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "1", "ordPrdStat": "301"},
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "2", "ordPrdStat": "202"},
        ]))]
        self.assertIsNone(confirm_rec("9001002001"))
        self.assertIsNone(confirm_rec("UNKNOWN-DLV"))

        # Invoice reconcile: matching -> CONFIRMED_OUR_INVOICE, mismatch -> EXTERNAL_MANUAL_DISPATCH,
        # empty in 301 -> NOT_REGISTERED, empty in 401 -> UNVERIFIABLE
        current_resp[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdStat": "401", "invcNo": "4123-4567-8901", "dlvEtprsCd": "00011"},
        ]))]
        o_ours = inv_rec("9001002001", "412345678901")
        self.assertEqual(o_ours.status, "CONFIRMED_OUR_INVOICE")
        self.assertEqual(o_ours.remote_tracking_no, "412345678901")

        o_ext = inv_rec("9001002001", "999999999999")
        self.assertEqual(o_ext.status, "EXTERNAL_MANUAL_DISPATCH")
        self.assertEqual(o_ext.remote_tracking_no, "412345678901")

        current_resp[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdStat": "301", "invcNo": ""},
        ]))]
        self.assertEqual(inv_rec("9001002001", "412345678901").status, "NOT_REGISTERED")

        current_resp[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdStat": "401", "invcNo": ""},
        ]))]
        self.assertEqual(inv_rec("9001002001", "412345678901").status, "UNVERIFIABLE")
        self.assertEqual(inv_rec("UNKNOWN-DLV", "412345678901").status, "UNVERIFIABLE")

    def test_st_claim_reconciliation_sibling_isolation_withdrawal_and_partial_cancel(self) -> None:
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")

        two_ship_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <ns2:order>
    <ordNo>202612229990001</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-1</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510001</prdNo><prdNm>상품A</prdNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd><ordQty>2</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
  <ns2:order>
    <ordNo>202612229990001</ordNo><ordPrdSeq>2</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-2</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510002</prdNo><prdNm>상품B</prdNm>
    <sellerStockCd></sellerStockCd><sellerPrdCd>SKU-B-PRD</sellerPrdCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
</ns2:orders>"""

        cancel_req_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<s2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <ns2:order>
    <ordNo>202612229990001</ordNo><ordPrdSeq>1</ordPrdSeq><dlvNo>DLV-1</dlvNo>
    <ordPrdCnSeq>70001</ordPrdCnSeq><ordCnQty>1</ordCnQty><ordCnStatCd>01</ordCnStatCd>
    <createDt>2026-12-22 10:00:00</createDt>
  </ns2:order>
</s2:orders>"""

        cancel_withdraw_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<s2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <ns2:order>
    <ordNo>202612229990001</ordNo><ordPrdSeq>1</ordPrdSeq><dlvNo>DLV-1</dlvNo>
    <ordPrdCnSeq>70001</ordPrdCnSeq><ordCnQty>1</ordCnQty><ordCnStatCd>05</ordCnStatCd>
    <createDt>2026-12-22 10:05:00</createDt>
  </ns2:order>
</s2:orders>"""

        cancel_done_partial_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<s2:orders xmlns:ns2="http://skt.tmall.business.openapi.service.vo.order/">
  <ns2:order>
    <ordNo>202612229990001</ordNo><ordPrdSeq>1</ordPrdSeq><dlvNo>DLV-1</dlvNo>
    <ordPrdCnSeq>70002</ordPrdCnSeq><ordCnQty>1</ordCnQty><ordCnStatCd>02</ordCnStatCd>
    <createDt>2026-12-22 10:10:00</createDt>
  </ns2:order>
</s2:orders>"""

        mode = {"stage": "REQ_ONLY"}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/complete/" in ex.url:
                return _xml_resp(two_ship_xml)
            if "/cancelorders/" in ex.url and mode["stage"] in ("REQ_ONLY", "WITHDRAW_AND_REQ"):
                return _xml_resp(cancel_req_xml)
            if "/withdrawcanceledorders/" in ex.url and mode["stage"] == "WITHDRAW_AND_REQ":
                return _xml_resp(cancel_withdraw_xml)
            if "/canceledorders/" in ex.url and mode["stage"] == "PARTIAL_DONE":
                return _xml_resp(cancel_done_partial_xml)
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials(api_key="k"), http_sender=_sender, sleep_fn=lambda _: None)
        sync = ChannelSyncService(self.db, self.alloc, self.store, self.logger)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)

        # 1) Active cancel request on DLV-1 holds ONLY DLV-1; sibling DLV-2 stays PLANNED
        streams1 = adp.fetch_incremental_q_orders(self.work_date, lookback_days=1, cutoff_kst=cutoff)
        sync.run_multi_stream_sync("ST01", self.work_date, streams=[(s, (lambda _rr=rr: _rr)) for s, rr in streams1])
        orders1 = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned1 = {p.delivery_key: p for p in plan_deliveries_for_orders(
            account_code="ST01", channel_prefix="ST", orders=orders1, master_repo=self.master, contract_id=1
        )}
        self.assertEqual(planned1["DLV-1"].status, "HELD")
        self.assertEqual(planned1["DLV-1"].hold_reason, "ACTIVE_CLAIM_CANCEL_REQUEST")
        self.assertEqual(planned1["DLV-2"].status, "PLANNED")

        # 2) Withdrawal clears hold on DLV-1 (WITHDRAW > REQ precedence for claimSeq 70001)
        mode["stage"] = "WITHDRAW_AND_REQ"
        streams2 = adp.fetch_incremental_q_orders(self.work_date, lookback_days=1, cutoff_kst=cutoff)
        sync.run_multi_stream_sync("ST01", self.work_date, streams=[(s, (lambda _rr=rr: _rr)) for s, rr in streams2])
        orders2 = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned2 = {p.delivery_key: p for p in plan_deliveries_for_orders(
            account_code="ST01", channel_prefix="ST", orders=orders2, master_repo=self.master, contract_id=1
        )}
        self.assertEqual(planned2["DLV-1"].status, "PLANNED")
        self.assertIsNotNone(planned2["DLV-1"].plan)
        self.assertEqual(sum(r.pack_qty * r.count for r in planned2["DLV-1"].plan.runs), 2)

        # 3) Partial cancel done (70002, qty=1 of 2) deducts DLV-1 remaining qty to 1
        mode["stage"] = "PARTIAL_DONE"
        streams3 = adp.fetch_incremental_q_orders(self.work_date, lookback_days=1, cutoff_kst=cutoff)
        sync.run_multi_stream_sync("ST01", self.work_date, streams=[(s, (lambda _rr=rr: _rr)) for s, rr in streams3])
        orders3 = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned3 = {p.delivery_key: p for p in plan_deliveries_for_orders(
            account_code="ST01", channel_prefix="ST", orders=orders3, master_repo=self.master, contract_id=1
        )}
        self.assertEqual(planned3["DLV-1"].status, "PLANNED")
        self.assertIsNotNone(planned3["DLV-1"].plan)
        self.assertEqual(sum(r.pack_qty * r.count for r in planned3["DLV-1"].plan.runs), 1)

    def test_end_to_end_st_phase2_close_hanjin_dispatch_and_single_detail_no_sku_clobber(self) -> None:
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01 테스트상사")

        seen_urls: list[str] = []
        seen_headers: list[dict[str, str]] = []
        remote_state = {"stat": "202", "invc": ""}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            seen_headers.append(dict(ex.headers))
            if "/rest/ordservices/complete/" in ex.url:
                return RawHttpResponse(
                    status=200,
                    body=_sample_11st_complete_xml_euckr(),
                    headers={"Content-Type": "application/xml;charset=euc-kr"},
                )
            if "/rest/ordservices/reqpackaging/" in ex.url:
                remote_state["stat"] = "301"
                return _xml_resp(_result_order_xml("0", "발주확인 완료"))
            if "/rest/ordservices/reqdelivery/" in ex.url:
                remote_state["stat"] = "401"
                remote_state["invc"] = ex.url.rsplit("/", 2)[-2]
                return _xml_resp(_result_order_xml("0", "발송처리 완료"))
            if "/rest/claimservice/orderlistalladdr/" in ex.url:
                return _xml_resp(_orderlistalladdr_xml([
                    {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "1", "ordPrdStat": remote_state["stat"], "invcNo": remote_state["invc"], "dlvEtprsCd": "00011"},
                    {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "2", "ordPrdStat": remote_state["stat"], "invcNo": remote_state["invc"], "dlvEtprsCd": "00011"},
                ]))
            return RawHttpResponse(
                status=200,
                body=_sample_11st_empty_xml_euckr(),
                headers={"Content-Type": "application/xml;charset=euc-kr"},
            )

        adapter = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials(api_key="test-st-key"),
            http_sender=_sender,
            allow_live_writes=True,
            sleep_fn=lambda _: None,
        )
        sync = ChannelSyncService(self.db, self.alloc, self.store, self.logger)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        streams = adapter.fetch_full_orders(self.work_date, lookback_days=10, cutoff_kst=cutoff)
        # 10 days split into <=7d chunks => 13 Phase 2 streams (incl. ST_SHIPPING 401) x 2 chunks = 26 calls
        self.assertEqual(len(streams), 26)
        self.assertTrue(all(h.get("openapikey") == "test-st-key" for h in seen_headers))

        out = sync.run_multi_stream_sync(
            "ST01",
            self.work_date,
            streams=[(s, (lambda _rr=rr: _rr)) for s, rr in streams],
            mark_day_start_sync=True,
            trace_consumer=adapter.consume_http_traces,
        )
        self.assertEqual(out.status, "SUCCESS")
        self.assertEqual(out.orders_inserted, 1)
        self.assertIn("9001002001", out.verified_delivery_keys)

        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(
            account_code="ST01",
            channel_prefix="ST",
            orders=orders,
            master_repo=self.master,
            contract_id=1,
        )
        self.assertEqual(len(planned), 1)
        self.assertEqual(planned[0].status, "PLANNED")
        self.assertEqual(planned[0].delivery_key, "9001002001")

        # Checklist renders 11번가(ST)
        chk = build_checklist(planned, title="11번가 테스트")
        self.assertIn("ST", chk.by_channel_rows)
        self.assertIn("11번가(ST)", render_checklist_text(chk))

        # Close via StaffWorkflowController (confirm via reqpackaging)
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adapter}, master_repo=self.master, contract_id=1)
        close_res = wf.execute_close("ST01", self.work_date, "P", cutoff_kst=cutoff)
        self.assertEqual(close_res["confirmed_count"], 1)
        self.assertEqual(close_res["failed_confirm_count"], 0)
        self.assertEqual(close_res["unknown_confirm_count"], 0)

        # Hanjin export
        _run_rev, hanjin_rows = build_hanjin_rows(self.db, close_res["run_id"])
        self.assertGreaterEqual(len(hanjin_rows), 1)
        self.assertEqual(hanjin_rows[0]["receiver_name"], "홍길동")
        self.assertEqual(hanjin_rows[0]["receiver_tel"], "0501-1111-2222")
        self.assertIn("테헤란로 123", hanjin_rows[0]["receiver_address"])

        # Invoice dispatch via reqdelivery with Hanjin 00011
        inv_res = adapter.make_invoice_register_fn()("9001002001", "412345678901", orders[0]["doc"])
        self.assertEqual(inv_res.outcome, "REGISTERED")
        self.assertTrue(any("/reqdelivery/" in u and "/01/00011/412345678901/9001002001" in u for u in seen_urls))

        # Single-order detail refresh by dlvNo resolves parent ordNo and updates status/invcNo
        # WITHOUT clobbering sellerStockCd/sellerPrdCd!
        detail_res = wf.fetch_single_order_detail("ST01", "9001002001", work_date=self.work_date)
        self.assertEqual(detail_res["status"], "SUCCESS")
        refreshed_orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        shp_after = refreshed_orders[0]["doc"]["shipments"][0]
        self.assertEqual(shp_after["status"], "DELIVERING")
        self.assertEqual(shp_after["invoiceNumber"], "412345678901")
        self.assertEqual(shp_after["orderItems"][0]["sellerStockCd"], "SKU-A-EXACT")
        self.assertEqual(shp_after["orderItems"][1]["sellerPrdCd"], "SKU-B-PRD")

    def test_staff_workflow_unknown_confirm_reconcile_after_restart(self) -> None:
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        state = {"confirm_unknown": True}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/rest/ordservices/complete/" in ex.url:
                return RawHttpResponse(
                    status=200,
                    body=_sample_11st_complete_xml_euckr(),
                    headers={"Content-Type": "application/xml;charset=euc-kr"},
                )
            if "/rest/ordservices/reqpackaging/" in ex.url and state["confirm_unknown"]:
                return _xml_resp(_result_order_xml("-3206", "이미 발주확인"))
            if "/rest/claimservice/orderlistalladdr/" in ex.url:
                return _xml_resp(_orderlistalladdr_xml([
                    {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "1", "ordPrdStat": "301"},
                    {"ordNo": "20261222123456789", "dlvNo": "9001002001", "ordPrdSeq": "2", "ordPrdStat": "301"},
                ]))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp1 = ElevenStChannelAdapter("ST01", ElevenStCredentials(api_key="k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf1 = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp1}, master_repo=self.master, contract_id=1)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        wf1.run_day_start_or_sync("ST01", self.work_date, mode="DAY_START", cutoff_kst=cutoff)
        close_res = wf1.execute_close("ST01", self.work_date, "P", cutoff_kst=cutoff)
        self.assertEqual(close_res["unknown_confirm_count"], 1)

        # Simulate process restart with brand-new adapter (empty _dlv_meta_cache)
        adp2 = ElevenStChannelAdapter("ST01", ElevenStCredentials(api_key="k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf2 = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp2}, master_repo=self.master, contract_id=1)
        rec_res = wf2.reconcile_and_resume_close("ST01", self.work_date, close_res["run_id"])
        self.assertEqual(rec_res["reconciled_unknown_count"], 1)
        self.assertEqual(rec_res["confirmed_count"], 0)
        self.assertEqual(rec_res["failed_confirm_count"], 0)
        self.assertEqual(rec_res["unknown_confirm_count"], 0)
        with self.db.read_connection() as conn:
            rd_st = conn.execute(
                "SELECT current_status FROM run_deliveries WHERE run_id = ? AND delivery_key = ?",
                (close_res["run_id"], "9001002001"),
            ).fetchone()["current_status"]
        self.assertEqual(rd_st, "CONFIRMED")
        self.assertEqual(st01.account_code, "ST01")

    def test_pending_failed_range_recovery_for_11st(self) -> None:
        self.alloc.register_channel("ST", "11st")
        self.alloc.register_account("ST", "11번가01")

        call_state = {"fail_target_url": None, "allow_fail": True, "urls": []}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            call_state["urls"].append(ex.url)
            if call_state["allow_fail"] and "/complete/" in ex.url:
                if call_state["fail_target_url"] is None:
                    call_state["fail_target_url"] = ex.url
                if ex.url == call_state["fail_target_url"]:
                    return RawHttpResponse(status=500, body=b"Internal Error", headers={})
            return RawHttpResponse(
                status=200,
                body=_sample_11st_empty_xml_euckr(),
                headers={"Content-Type": "application/xml;charset=euc-kr"},
            )

        adapter = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials(api_key="test-st-key"),
            http_sender=_sender,
            allow_live_writes=True,
            sleep_fn=lambda _: None,
        )
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adapter})
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)

        res1 = wf.run_day_start_or_sync("ST01", self.work_date, mode="DAY_START", cutoff_kst=cutoff)
        self.assertNotEqual(res1["status"], "SUCCESS")

        call_state["allow_fail"] = False
        call_state["urls"].clear()
        res2 = wf.run_pending_recovery("ST01", self.work_date, cutoff_kst=cutoff)
        self.assertEqual(res2["status"], "SUCCESS")
        self.assertEqual(res2["remaining_failed_ranges"], 0)
        self.assertEqual(len(call_state["urls"]), 1)
        self.assertIn("/complete/", call_state["urls"][0])

    def test_env_multi_account_loader_and_staff_ui_overview(self) -> None:
        env = {
            "COMPANY_NAME": "우리상사",
            "ELEVENST_API_KEY": "key-st01",
            "ST02_API_KEY": "key-st02",
            "ST02_DISPLAY_NAME": "11번가02 지점",
        }
        adapters = _load_adapters_and_accounts(self.db, {}, env_map=env)
        self.assertIn("ST01", adapters)
        self.assertIn("ST02", adapters)
        self.assertIsInstance(adapters["ST01"], ElevenStChannelAdapter)
        self.assertIsInstance(adapters["ST02"], ElevenStChannelAdapter)

        overview = build_overview_payload(self.db, self.logger, work_date=self.work_date.isoformat())
        acc_map = {a["account_code"]: a["display_name"] for a in overview["accounts"]}
        self.assertEqual(acc_map["ST01"], "11번가01 우리상사")
        self.assertEqual(acc_map["ST02"], "11번가02 지점")

    def test_live_probe_claimservice_empty_minus1_and_cntrtenddt(self) -> None:
        """Live probe #1 & F-16: claimservice empty returns result_code=-1 + '해당 건이 없습니다.', real -1 auth error still fails, cnTrtEndDt extracted."""
        from logistics_core.practical_core.channel_adapters import _parse_11st_claims_xml

        hdrs = {"Content-Type": "application/xml;charset=euc-kr"}
        empty_claim_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <result_code>-1</result_code>
  <result_text>해당 건이 없습니다.</result_text>
</ns2:orders>""".encode("euc-kr")
        claims, issues, _ = _parse_11st_claims_xml(empty_claim_xml, hdrs, claim_family="CANCEL", receipt_status="CANCEL_REQUEST", claim_stage="REQ")
        self.assertEqual(claims, [])
        self.assertEqual(issues, [])

        auth_err_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <result_code>-1</result_code>
  <result_text>ERROR : OpenAPI Key 에 해당하는 유저가 없습니다.</result_text>
</ns2:orders>""".encode("euc-kr")
        _, err_issues, _ = _parse_11st_claims_xml(auth_err_xml, hdrs, claim_family="CANCEL", receipt_status="CANCEL_REQUEST", claim_stage="REQ")
        self.assertEqual(err_issues, ["API_11ST_ERROR:-1"])

        canceled_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order>
    <ordNo>202612228880001</ordNo><ordPrdSeq>1</ordPrdSeq><dlvNo>8880001</dlvNo>
    <ordPrdCnSeq>99001</ordPrdCnSeq><ordCnQty>1</ordCnQty><ordCnStatCd>02</ordCnStatCd>
    <createDt>2026-12-22 09:00:00</createDt>
    <cnTrtEndDt>2026-12-22 11:30:00</cnTrtEndDt>
  </ns2:order>
</ns2:orders>""".encode("euc-kr")
        c_rows, c_issues, _ = _parse_11st_claims_xml(canceled_xml, hdrs, claim_family="CANCEL", receipt_status="CANCELED", claim_stage="DONE")
        self.assertEqual(c_issues, [])
        self.assertEqual(len(c_rows), 1)
        self.assertIn("2026-12-22T11:30:00+09:00", c_rows[0]["updatedAt"])

    def test_f01_multi_ordno_bundle_packing_confirm_and_reconcile(self) -> None:
        """F-01: Two distinct ordNos sharing one physical dlvNo MUST both be packed, confirmed, and verified."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")

        bundle_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order>
    <ordNo>202612220001001</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>BUNDLE-DLV-1</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510001</prdNo><prdNm>상품A</prdNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd><ordQty>2</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
  <ns2:order>
    <ordNo>202612220001002</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>BUNDLE-DLV-1</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510002</prdNo><prdNm>상품B</prdNm>
    <sellerStockCd></sellerStockCd><sellerPrdCd>SKU-B-PRD</sellerPrdCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
</ns2:orders>"""
        seen_urls: list[str] = []
        partial_reconcile = {"only_first": False}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            if "/complete/" in ex.url:
                return _xml_resp(bundle_xml)
            if "/reqpackaging/" in ex.url:
                return _xml_resp(_result_order_xml("0"))
            if "/orderlistalladdr/" in ex.url:
                rows = [{"ordNo": "202612220001001", "dlvNo": "BUNDLE-DLV-1", "ordPrdSeq": "1", "ordPrdStat": "301"}]
                if not partial_reconcile["only_first"]:
                    rows.append({"ordNo": "202612220001002", "dlvNo": "BUNDLE-DLV-1", "ordPrdSeq": "1", "ordPrdStat": "301"})
                return _xml_resp(_orderlistalladdr_xml(rows))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp}, master_repo=self.master, contract_id=1)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        wf.run_day_start_or_sync("ST01", self.work_date, mode="DAY_START", cutoff_kst=cutoff)

        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        self.assertEqual(len(planned), 1)
        self.assertEqual(planned[0].status, "PLANNED")
        self.assertEqual(set(planned[0].bundled_order_ids), {"202612220001001", "202612220001002"})
        # Must include BOTH item 101 (qty 2) AND item 102 (qty 1)!
        assert planned[0].plan is not None
        qty_by_item = {}
        for r in planned[0].plan.runs:
            qty_by_item[r.item_id] = qty_by_item.get(r.item_id, 0) + r.pack_qty * r.count
        self.assertEqual(qty_by_item, {101: 2, 102: 1})

        # Confirm calls reqpackaging for BOTH ordNos
        ctx = wf._lookup_st_delivery_context("ST01", "BUNDLE-DLV-1")
        assert ctx is not None
        self.assertEqual(set(ctx["orderIds"]), {"202612220001001", "202612220001002"})
        seen_urls.clear()
        c_res = wf._make_confirm_fn_for("ST01", adp)("BUNDLE-DLV-1", {})
        self.assertEqual(c_res.outcome, "CONFIRMED")
        req_urls = [u for u in seen_urls if "/reqpackaging/" in u]
        self.assertEqual(len(req_urls), 2)
        self.assertTrue(any("/202612220001001/1/N/null/BUNDLE-DLV-1" in u for u in req_urls))
        self.assertTrue(any("/202612220001002/1/N/null/BUNDLE-DLV-1" in u for u in req_urls))

        # F-05: Missing sibling ordNo in orderlistalladdr -> confirm reconcile MUST return None (unverifiable)!
        rec_fn = wf._make_confirm_reconcile_fn_for("ST01", adp)
        partial_reconcile["only_first"] = True
        self.assertIsNone(rec_fn("BUNDLE-DLV-1"))
        partial_reconcile["only_first"] = False
        self.assertIs(rec_fn("BUNDLE-DLV-1"), True)

    def test_f02_f05_reconcile_null_tracking_partial_rows_and_state_mismatch(self) -> None:
        """F-02 & F-05: 'null' tracking, tracking in 301, partial rows, conflicting tracks, wrong carrier."""
        resp_holder: list[RawHttpResponse] = []
        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=lambda _ex: resp_holder[0], allow_live_writes=True, sleep_fn=lambda _: None)
        lookup = lambda _dk: {
            "orderId": "O1",
            "orderIds": ["O1"],
            "dlvNo": "D1",
            "orderItems": [
                {"ordNo": "O1", "ordPrdSeq": "1"},
                {"ordNo": "O1", "ordPrdSeq": "2"},
            ],
        }
        inv_rec = adp.make_invoice_reconcile_fn(order_lookup_fn=lookup)
        conf_rec = adp.make_confirm_reconcile_fn(order_lookup_fn=lookup)

        # Literal "null" tracking in 301 -> NOT_REGISTERED (never EXTERNAL_MANUAL_DISPATCH!)
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "301", "invcNo": "null"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "301", "invcNo": "null"},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "NOT_REGISTERED")

        # Literal "null" tracking in 401 -> UNVERIFIABLE
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "null"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "null"},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        # Expected tracking in 301 (undispatched state) -> UNVERIFIABLE
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "301", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "301", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        # Partial tracking (line 1 populated, line 2 empty) -> UNVERIFIABLE
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "", "dlvEtprsCd": "00011"},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        # Conflicting tracking numbers across lines -> UNVERIFIABLE
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "412345678999", "dlvEtprsCd": "00011"},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        # Different carrier (CJ 00034) with same tracking in 401 -> EXTERNAL_MANUAL_DISPATCH
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00034"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00034"},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "EXTERNAL_MANUAL_DISPATCH")

        # F-05: Only 1 of 2 expected ordPrdSeq returned -> confirm reconcile returns None AND invoice returns UNVERIFIABLE
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "301", "invcNo": ""},
        ]))]
        self.assertIsNone(conf_rec("D1"))
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

    def test_f03_post_freeze_claim_blocks_invoice_register_and_resume(self) -> None:
        """F-03: Active claim arriving AFTER freeze MUST block both initial invoice register and resume."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        reqdelivery_calls: list[str] = []

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/complete/" in ex.url:
                return RawHttpResponse(status=200, body=_sample_11st_complete_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})
            if "/reqpackaging/" in ex.url:
                return _xml_resp(_result_order_xml("0"))
            if "/reqdelivery/" in ex.url:
                reqdelivery_calls.append(ex.url)
                return _xml_resp(_result_order_xml("0"))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp}, master_repo=self.master, contract_id=1)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        wf.run_day_start_or_sync("ST01", self.work_date, mode="DAY_START", cutoff_kst=cutoff)
        close_res = wf.execute_close("ST01", self.work_date, "P", cutoff_kst=cutoff)
        run_id = close_res["run_id"]
        _rev, hrows = build_hanjin_rows(self.db, run_id)
        wf.invoice_service.import_hanjin_results(
            run_id,
            [{"run_id": run_id, "revision_no": 1, "delivery_key": "9001002001", "box_seq": idx + 1, "tracking_no": f"41234567890{idx}"} for idx in range(len(hrows))],
        )

        # Now a CANCEL_REQUEST arrives AFTER freeze!
        self.store.upsert_order(
            st01.account_id,
            "20261222123456789",
            {
                "orderId": "20261222123456789",
                "claims": [{
                    "orderId": "20261222123456789",
                    "receiptId": "ST-CANCEL-REQ-999",
                    "receiptType": "CANCEL",
                    "receiptStatus": "CANCEL_REQUEST",
                    "claimFamily": "CANCEL",
                    "claimStage": "REQ",
                    "claimSeq": "999",
                    "claimDlvNo": "9001002001",
                    "ordPrdSeq": "1",
                    "returnItems": [{"shipmentBoxId": "9001002001", "ordPrdSeq": "1", "cancelCount": 1}],
                }],
            },
            source_op="ST_CLAIM_CANCEL_REQ",
            source_observed_at_utc="2026-12-22T15:00:00+09:00",
        )

        reg_res = wf.register_invoices("ST01", self.work_date, run_id)
        self.assertEqual(reg_res["status"], "NOOP")
        self.assertEqual(reg_res["registered_count"], 0)
        self.assertIn("9001002001", reg_res["skipped_incomplete"])
        self.assertEqual(reqdelivery_calls, [])

    def test_f04_crash_remnant_intent_saved_must_reconcile_before_resend(self) -> None:
        """F-04: Crash after external write leaving INTENT_SAVED MUST be reconciled via GET, NEVER blindly resent on resume."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        self.store.upsert_order(
            st01.account_id,
            "ORD-CRASH-1",
            {
                "orderId": "ORD-CRASH-1",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "ORD-CRASH-1",
                    "shipmentBoxId": "DLV-CRASH-1",
                    "dlvNo": "DLV-CRASH-1",
                    "status": "PAYED",
                    "orderItems": [{"sequenceNo": "1:55510001", "ordNo": "ORD-CRASH-1", "ordPrdSeq": "1", "prdNo": "55510001", "sellerStockCd": "SKU-A-EXACT", "shippingCount": 1}],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)

        close_svc = CloseService(self.db, self.alloc, self.logger)
        # Simulate crash right inside confirm_fn AFTER external write succeeded (leaves INTENT_SAVED in DB!)
        with self.assertRaises(RuntimeError):
            close_svc.execute_close(
                "ST01",
                self.work_date,
                WorkKind.P,
                planned,
                confirm_fn=lambda _dk, _p: (_ for _ in ()).throw(RuntimeError("SIMULATED_CRASH")),
            )

        with self.db.read_connection() as conn:
            run_id = int(conn.execute("SELECT MAX(run_id) FROM close_runs").fetchone()[0])
            st_before = conn.execute("SELECT status FROM external_actions WHERE run_id = ?", (run_id,)).fetchone()["status"]
        self.assertEqual(st_before, "INTENT_SAVED")

        # Direct resume MUST NOT blindly resend INTENT_SAVED!
        resent: list[str] = []
        close_svc.resume_close_run("ST01", self.work_date, run_id, confirm_fn=lambda dk, _p: (resent.append(dk) or None))  # type: ignore[arg-type]
        self.assertEqual(resent, [])

        # Reconcile via GET checks INTENT_SAVED and confirms it without resending!
        checked: list[str] = []
        resolved = close_svc.reconcile_unknown_confirmations(run_id, lambda dk: (checked.append(dk) or True))
        self.assertEqual(checked, ["DLV-CRASH-1"])
        self.assertEqual(resolved, 1)

        # Same crash protection for InvoiceService
        inv_svc = InvoiceService(self.db, self.alloc, self.logger)
        inv_svc.import_hanjin_results(run_id, [{"run_id": run_id, "revision_no": 1, "delivery_key": "DLV-CRASH-1", "box_seq": 1, "tracking_no": "412345678901"}])
        with self.assertRaises(RuntimeError):
            inv_svc.register_invoices_for_run(
                "ST01",
                self.work_date,
                run_id,
                register_fn=lambda _dk, _rt, _p: (_ for _ in ()).throw(RuntimeError("SIMULATED_INV_CRASH")),
            )

        inv_resent: list[str] = []
        res_noop = inv_svc.resume_invoice_registration("ST01", run_id, register_fn=lambda dk, _rt, _p: (inv_resent.append(dk) or None))  # type: ignore[arg-type]
        self.assertEqual(res_noop.status, "NOOP")
        self.assertEqual(inv_resent, [])

        from logistics_core.practical_core.invoice_service import InvoiceReconcileOutcome
        inv_rec = inv_svc.reconcile_unknown_invoices(run_id, lambda _dk, rt: InvoiceReconcileOutcome("CONFIRMED_OUR_INVOICE", remote_tracking_no=rt))
        self.assertEqual(inv_rec["confirmed_our_invoice"], 1)

    def test_f06_f07_addon_merge_mixed_status_and_ordcnqty_hold(self) -> None:
        """F-06 & F-07: Add-on orderlistalladdr merge creates 0 duplicates; mixed 202+701 and unexplained ordCnQty hold."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        hdrs = {"Content-Type": "application/xml;charset=euc-kr"}

        addon_complete = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order>
    <ordNo>O-ADDON</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-ADDON</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510001</prdNo><prdNm>본품</prdNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
  <ns2:order>
    <ordNo>O-ADDON</ordNo><ordPrdSeq>2</ordPrdSeq><addPrdNo>55510001</addPrdNo><addPrdYn>Y</addPrdYn>
    <dlvNo>DLV-ADDON</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510002</prdNo><prdNm>추가품</prdNm>
    <sellerStockCd></sellerStockCd><sellerPrdCd>SKU-B-PRD</sellerPrdCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
</ns2:orders>""".encode("euc-kr")
        ships_full, _, _ = _parse_11st_orders_xml(addon_complete, hdrs, default_status="PAYED")
        self.store.upsert_order(st01.account_id, "O-ADDON", {"orderId": "O-ADDON", "status": "PAYED", "shipments": ships_full}, source_op="ST_COMPLETE", source_observed_at_utc="2026-12-22T10:00:00+09:00")

        # Now orderlistalladdr omits addPrdNo and returns empty <sellerStockCd/> + ordCnQty=1 on line 1
        status_xml = _orderlistalladdr_xml([
            {"ordNo": "O-ADDON", "dlvNo": "DLV-ADDON", "ordPrdSeq": "1", "prdNo": "55510001", "ordPrdStat": "301", "ordCnQty": "1"},
            {"ordNo": "O-ADDON", "dlvNo": "DLV-ADDON", "ordPrdSeq": "2", "prdNo": "55510002", "ordPrdStat": "301", "ordCnQty": "0"},
        ]).replace("</prdNo>", "</prdNo><sellerStockCd/>").encode("euc-kr")
        ships_part, _, _ = _parse_11st_orders_xml(status_xml, hdrs, default_status="", partial_fields_only=True)
        self.store.upsert_order(st01.account_id, "O-ADDON", {"orderId": "O-ADDON", "status": "PREPARING", "shipments": ships_part}, source_op="ST_ORDER_STATUS", source_observed_at_utc="2026-12-22T11:00:00+09:00")

        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        items_after = orders[0]["doc"]["shipments"][0]["orderItems"]
        # F-06: Still exactly 2 items (0 duplicates!) and SKUs + addPrdNo preserved!
        self.assertEqual(len(items_after), 2)
        self.assertEqual(items_after[0]["sellerStockCd"], "SKU-A-EXACT")
        self.assertEqual(items_after[1]["sellerPrdCd"], "SKU-B-PRD")
        self.assertEqual(items_after[1]["addPrdNo"], "55510001")

        # F-07: Unexplained ordCnQty=1 MUST hold the delivery!
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        self.assertEqual(planned[0].status, "HELD")
        self.assertEqual(planned[0].hold_reason, "ACTIVE_CLAIM_CLAIM_QTY_UNVERIFIED")

        # F-07: Mixed line statuses (202 + 701 CANCEL_REQUEST) -> shipment status becomes CANCEL_REQUEST
        mixed_xml = _orderlistalladdr_xml([
            {"ordNo": "O-MIX", "dlvNo": "DLV-MIX", "ordPrdSeq": "1", "prdNo": "55510001", "ordPrdStat": "202"},
            {"ordNo": "O-MIX", "dlvNo": "DLV-MIX", "ordPrdSeq": "2", "prdNo": "55510002", "ordPrdStat": "701"},
        ]).encode("euc-kr")
        ships_mix, _, _ = _parse_11st_orders_xml(mixed_xml, hdrs, default_status="", partial_fields_only=True)
        self.assertEqual(ships_mix[0]["status"], "CANCEL_REQUEST")

    def test_f12_f13_f14_stream_checkpoints_105_chunking_no_redirect_and_retry_trace(self) -> None:
        """F-12, F-13, F-14: Independent stream checkpoints, >100 ordNo chunking, 3xx no-redirect, retry trace persisted."""
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        from logistics_core.practical_core.channel_adapters import _stdlib_http_sender

        # F-12: Stream checkpoints independence + 105 ordNo chunked into 2 calls (100 + 5)
        seen_urls: list[str] = []
        attempts_by_url: dict[str, int] = {}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            attempts_by_url[ex.url] = attempts_by_url.get(ex.url, 0) + 1
            # Fail once with 503 on first ST_COMPLETE call to verify F-14 retry trace!
            if "/complete/" in ex.url and attempts_by_url[ex.url] == 1:
                return RawHttpResponse(status=503, body=b"retry", headers={})
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        self.alloc.register_channel("ST", "11st")
        self.alloc.register_account("ST", "11번가01")
        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, sleep_fn=lambda _: None)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)

        # ST_COMPLETE has recent checkpoint (13:50), ST_CLAIM_CANCEL_REQ has NO checkpoint -> must use 10d lookback (2 chunks)!
        streams = adp.fetch_incremental_q_orders(
            self.work_date,
            lookback_days=10,
            checkpoint_iso="2026-12-22T13:50:00+09:00",
            stream_checkpoints={"ST_COMPLETE": "2026-12-22T13:50:00+09:00"},
            cutoff_kst=cutoff,
        )
        complete_calls = [s for s, _ in streams if s == "ST_COMPLETE"]
        cancel_calls = [s for s, _ in streams if s == "ST_CLAIM_CANCEL_REQ"]
        self.assertEqual(len(complete_calls), 1)
        self.assertEqual(len(cancel_calls), 2)

        # F-14: Sync persists BOTH 503 + 200 retry attempts for ST_COMPLETE!
        sync = ChannelSyncService(self.db, self.alloc, self.store, self.logger)
        sync.run_multi_stream_sync("ST01", self.work_date, streams=[(s, (lambda _rr=rr: _rr)) for s, rr in streams], trace_consumer=adp.consume_http_traces)
        with self.db.read_connection() as conn:
            att_statuses = [
                int(r["http_status"])
                for r in conn.execute(
                    """
                    SELECT ha.http_status
                    FROM http_attempts ha
                    JOIN http_requests hr ON ha.request_id = hr.request_id
                    WHERE hr.operation_name = 'ST_COMPLETE'
                    ORDER BY ha.http_attempt_id ASC
                    """
                ).fetchall()
            ]
        self.assertEqual(att_statuses, [503, 200])

        # F-12: 105 ordNos chunked into 2 calls (100 + 5)
        seen_urls.clear()
        rr_105 = adp.fetch_order_status_by_ord_nos([f"ORD{i:04d}" for i in range(105)])
        self.assertEqual(len(rr_105.attempts), 2)
        self.assertEqual(len(seen_urls), 2)
        self.assertIn("ORD0104", seen_urls[1])

        # F-13: _stdlib_http_sender MUST NOT follow 302 redirects (no header leak / no GET replay)
        hit_target = {"called": False}

        class _RedirHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args):  # noqa: A002
                return

            def do_GET(self):  # noqa: N802
                if self.path == "/start":
                    self.send_response(302)
                    self.send_header("Location", "/leaked")
                    self.end_headers()
                else:
                    hit_target["called"] = True
                    self.send_response(200)
                    self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _RedirHandler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            port = srv.server_address[1]
            resp_302 = _stdlib_http_sender(timeout_s=5.0)(
                RawHttpExchange(method="GET", url=f"http://127.0.0.1:{port}/start", headers={"openapikey": "SECRET"})
            )
            self.assertEqual(resp_302.status, 302)
            self.assertFalse(hit_target["called"])
        finally:
            srv.shutdown()
            t.join(timeout=2.0)
            srv.server_close()

    def test_n01_legacy_st_sequence_no_migration_prevents_duplicate_items(self) -> None:
        """N-01: Legacy Round 1 ST sequenceNo ({ordPrdSeq}:{addPrdNo}) canonicalizes on upsert without duplicating items."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")

        # Seed legacy Round 1 document directly into DB (sequenceNo="1:0" and "2:55510001")
        self.store.upsert_order(
            st01.account_id,
            "O-LEGACY-N01",
            {
                "orderId": "O-LEGACY-N01",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-LEGACY-N01",
                    "shipmentBoxId": "DLV-LEGACY-1",
                    "dlvNo": "DLV-LEGACY-1",
                    "status": "PAYED",
                    "orderItems": [
                        {
                            "sequenceNo": "1:0",
                            "ordNo": "O-LEGACY-N01",
                            "ordPrdSeq": "1",
                            "addPrdNo": "0",
                            "prdNo": "55510001",
                            "sellerStockCd": "SKU-A-EXACT",
                            "shippingCount": 2,
                        },
                        {
                            "sequenceNo": "2:55510001",
                            "ordNo": "O-LEGACY-N01",
                            "ordPrdSeq": "2",
                            "addPrdNo": "55510001",
                            "prdNo": "55510002",
                            "sellerPrdCd": "SKU-B-PRD",
                            "shippingCount": 1,
                        },
                    ],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T09:00:00+09:00",
        )

        # Upsert Round 2 canonical document (sequenceNo="1:55510001" and "2:55510002")
        self.store.upsert_order(
            st01.account_id,
            "O-LEGACY-N01",
            {
                "orderId": "O-LEGACY-N01",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-LEGACY-N01",
                    "shipmentBoxId": "DLV-LEGACY-1",
                    "dlvNo": "DLV-LEGACY-1",
                    "status": "PAYED",
                    "orderItems": [
                        {
                            "sequenceNo": "1:55510001",
                            "ordNo": "O-LEGACY-N01",
                            "ordPrdSeq": "1",
                            "prdNo": "55510001",
                            "shippingCount": 2,
                        },
                        {
                            "sequenceNo": "2:55510002",
                            "ordNo": "O-LEGACY-N01",
                            "ordPrdSeq": "2",
                            "prdNo": "55510002",
                            "shippingCount": 1,
                        },
                    ],
                }],
            },
            source_op="ST_ORDER_STATUS",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )

        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        items = orders[0]["doc"]["shipments"][0]["orderItems"]
        self.assertEqual(len(items), 2)
        self.assertEqual({it["sequenceNo"] for it in items}, {"1:55510001", "2:55510002"})
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        self.assertEqual(len(planned), 1)
        self.assertEqual(planned[0].status, "PLANNED")
        assert planned[0].plan is not None
        qty_by_item: dict[int, int] = {}
        for r in planned[0].plan.runs:
            qty_by_item[r.item_id] = qty_by_item.get(r.item_id, 0) + r.pack_qty * r.count
        self.assertEqual(qty_by_item, {101: 2, 102: 1})

    def test_n02_n03_pre_freeze_partial_cancel_ships_post_freeze_blocks_and_sibling_isolated(self) -> None:
        """N-02 & N-03: Pre-freeze partial cancel ships cleanly; post-freeze cancel blocks ONLY affected shipment, not sibling."""
        from logistics_core.practical_core.close_service import ConfirmAttemptResult
        from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")

        # Case A (N-02): DLV-1 has qty=2 with 1 cancelled BEFORE freeze -> frozen qty=1 MUST register cleanly!
        self.store.upsert_order(
            st01.account_id,
            "O-PRE-CANCEL",
            {
                "orderId": "O-PRE-CANCEL",
                "status": "PAYED",
                "shipments": [
                    {
                        "orderId": "O-PRE-CANCEL",
                        "shipmentBoxId": "DLV-PRE-1",
                        "dlvNo": "DLV-PRE-1",
                        "status": "PAYED",
                        "orderItems": [{
                            "sequenceNo": "1:55510001",
                            "ordNo": "O-PRE-CANCEL",
                            "ordPrdSeq": "1",
                            "prdNo": "55510001",
                            "sellerStockCd": "SKU-A-EXACT",
                            "shippingCount": 2,
                        }],
                    },
                    {
                        "orderId": "O-PRE-CANCEL",
                        "shipmentBoxId": "DLV-PRE-2",
                        "dlvNo": "DLV-PRE-2",
                        "status": "PAYED",
                        "orderItems": [{
                            "sequenceNo": "2:55510002",
                            "ordNo": "O-PRE-CANCEL",
                            "ordPrdSeq": "2",
                            "prdNo": "55510002",
                            "sellerPrdCd": "SKU-B-PRD",
                            "shippingCount": 1,
                        }],
                    },
                ],
                "claims": [{
                    "orderId": "O-PRE-CANCEL",
                    "receiptId": "ST-CANCEL-DONE-1",
                    "receiptType": "CANCEL",
                    "receiptStatus": "CANCELED",
                    "claimFamily": "CANCEL",
                    "claimStage": "DONE",
                    "claimSeq": "1",
                    "claimDlvNo": "DLV-PRE-1",
                    "ordPrdSeq": "1",
                    "returnItems": [{"shipmentBoxId": "DLV-PRE-1", "ordPrdSeq": "1", "cancelCount": 1}],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )

        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        by_dk = {p.delivery_key: p for p in planned}
        self.assertEqual(by_dk["DLV-PRE-1"].status, "PLANNED")
        self.assertEqual(dict(by_dk["DLV-PRE-1"].frozen_line_qtys), {"O-PRE-CANCEL:1:55510001": 1})
        self.assertEqual(by_dk["DLV-PRE-2"].status, "PLANNED")

        close_svc = CloseService(self.db, self.alloc, self.logger)
        inv_svc = InvoiceService(self.db, self.alloc, self.logger)
        cr1 = close_svc.execute_close(
            "ST01",
            self.work_date,
            WorkKind.P,
            planned,
            confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"),
        )
        assert cr1.run is not None
        r1_id = cr1.run.run_id
        inv_svc.import_hanjin_results(
            r1_id,
            [
                {"run_id": r1_id, "revision_no": 1, "delivery_key": "DLV-PRE-1", "box_seq": 1, "tracking_no": "412345678901"},
                {"run_id": r1_id, "revision_no": 1, "delivery_key": "DLV-PRE-2", "box_seq": 1, "tracking_no": "412345678902"},
            ],
        )
        sent_a: list[str] = []
        reg1 = inv_svc.register_invoices_for_run(
            "ST01",
            self.work_date,
            r1_id,
            register_fn=lambda dk, _rt, _p: (sent_a.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")),
        )
        self.assertEqual(reg1.status, "SUCCESS")
        self.assertEqual(set(sent_a), {"DLV-PRE-1", "DLV-PRE-2"})

        # Case B (N-02 & N-03): Two sibling shipments frozen; post-freeze cancel hits ONLY DLV-POST-1 ->
        # DLV-POST-1 is blocked (POST_FREEZE_QTY_CHANGED_REVISION_REQUIRED) while sibling DLV-POST-2 still ships!
        self.store.upsert_order(
            st01.account_id,
            "O-POST-SIBLING",
            {
                "orderId": "O-POST-SIBLING",
                "status": "PAYED",
                "shipments": [
                    {
                        "orderId": "O-POST-SIBLING",
                        "shipmentBoxId": "DLV-POST-1",
                        "dlvNo": "DLV-POST-1",
                        "status": "PAYED",
                        "orderItems": [{
                            "sequenceNo": "1:55510001",
                            "ordNo": "O-POST-SIBLING",
                            "ordPrdSeq": "1",
                            "prdNo": "55510001",
                            "sellerStockCd": "SKU-A-EXACT",
                            "shippingCount": 2,
                        }],
                    },
                    {
                        "orderId": "O-POST-SIBLING",
                        "shipmentBoxId": "DLV-POST-2",
                        "dlvNo": "DLV-POST-2",
                        "status": "PAYED",
                        "orderItems": [{
                            "sequenceNo": "2:55510002",
                            "ordNo": "O-POST-SIBLING",
                            "ordPrdSeq": "2",
                            "prdNo": "55510002",
                            "sellerPrdCd": "SKU-B-PRD",
                            "shippingCount": 1,
                        }],
                    },
                ],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T11:00:00+09:00",
        )
        orders2 = [o for o in self.store.extract_orders_readonly(account_id=st01.account_id) if o["external_order_id"] == "O-POST-SIBLING"]
        planned2 = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders2, master_repo=self.master, contract_id=1)
        cr2 = close_svc.execute_close(
            "ST01",
            self.work_date,
            WorkKind.P,
            planned2,
            confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"),
        )
        assert cr2.run is not None
        r2_id = cr2.run.run_id
        inv_svc.import_hanjin_results(
            r2_id,
            [
                {"run_id": r2_id, "revision_no": 1, "delivery_key": "DLV-POST-1", "box_seq": 1, "tracking_no": "412345678911"},
                {"run_id": r2_id, "revision_no": 1, "delivery_key": "DLV-POST-2", "box_seq": 1, "tracking_no": "412345678912"},
            ],
        )
        # Post-freeze completed partial cancel hits ONLY DLV-POST-1
        self.store.upsert_order(
            st01.account_id,
            "O-POST-SIBLING",
            {
                "orderId": "O-POST-SIBLING",
                "claims": [{
                    "orderId": "O-POST-SIBLING",
                    "receiptId": "ST-CANCEL-DONE-POST-1",
                    "receiptType": "CANCEL",
                    "receiptStatus": "CANCELED",
                    "claimFamily": "CANCEL",
                    "claimStage": "DONE",
                    "claimSeq": "55",
                    "claimDlvNo": "DLV-POST-1",
                    "ordPrdSeq": "1",
                    "returnItems": [{"shipmentBoxId": "DLV-POST-1", "ordPrdSeq": "1", "cancelCount": 1}],
                }],
            },
            source_op="ST_CLAIM_CANCEL_DONE",
            source_observed_at_utc="2026-12-22T12:00:00+09:00",
        )
        sent_b: list[str] = []
        reg2 = inv_svc.register_invoices_for_run(
            "ST01",
            self.work_date,
            r2_id,
            register_fn=lambda dk, _rt, _p: (sent_b.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")),
        )
        self.assertEqual(sent_b, ["DLV-POST-2"])
        self.assertEqual(reg2.registered_count, 1)
        self.assertIn("DLV-POST-1", reg2.skipped_incomplete)
        self.assertNotIn("DLV-POST-2", reg2.skipped_incomplete)

    def test_n04_revised_cancelled_protected_from_invoice_reconcile_and_resume(self) -> None:
        """N-04: REVISED_CANCELLED deliveries MUST NOT be overwritten by invoice reconcile or resent by resume."""
        from logistics_core.practical_core.close_service import ConfirmAttemptResult
        from logistics_core.practical_core.invoice_service import InvoiceReconcileOutcome, InvoiceRegisterAttemptResult

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        self.store.upsert_order(
            st01.account_id,
            "O-REV-N04",
            {
                "orderId": "O-REV-N04",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-REV-N04",
                    "shipmentBoxId": "DLV-REV-N04",
                    "dlvNo": "DLV-REV-N04",
                    "status": "PAYED",
                    "orderItems": [{
                        "sequenceNo": "1:55510001",
                        "ordNo": "O-REV-N04",
                        "ordPrdSeq": "1",
                        "prdNo": "55510001",
                        "sellerStockCd": "SKU-A-EXACT",
                        "shippingCount": 1,
                    }],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        close_svc = CloseService(self.db, self.alloc, self.logger)
        inv_svc = InvoiceService(self.db, self.alloc, self.logger)

        cr = close_svc.execute_close("ST01", self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert cr.run is not None
        rid = cr.run.run_id
        inv_svc.import_hanjin_results(rid, [{"run_id": rid, "revision_no": 1, "delivery_key": "DLV-REV-N04", "box_seq": 1, "tracking_no": "412345678901"}])

        # Create an INVOICE_REGISTER INTENT_SAVED remnant via simulated crash
        with self.assertRaises(RuntimeError):
            inv_svc.register_invoices_for_run(
                "ST01",
                self.work_date,
                rid,
                register_fn=lambda _dk, _rt, _p: (_ for _ in ()).throw(RuntimeError("CRASH")),
            )

        # Operator revises run to cancel DLV-REV-N04
        close_svc.revise_run_for_cancellation(rid, "DLV-REV-N04")

        # Reconcile returning NOT_REGISTERED or UNVERIFIABLE MUST skip REVISED_CANCELLED and preserve status
        rec1 = inv_svc.reconcile_unknown_invoices(rid, lambda _dk, _rt: InvoiceReconcileOutcome("NOT_REGISTERED"))
        self.assertEqual(rec1["not_registered"], 0)
        rec2 = inv_svc.reconcile_unknown_invoices(rid, lambda _dk, _rt: InvoiceReconcileOutcome("UNVERIFIABLE"))
        self.assertEqual(rec2["unverifiable"], 0)

        with self.db.read_connection() as conn:
            st = conn.execute("SELECT current_status FROM run_deliveries WHERE run_id = ? AND delivery_key = 'DLV-REV-N04'", (rid,)).fetchone()["current_status"]
        self.assertEqual(st, "REVISED_CANCELLED")

        # Even if an external_action row is FAILED, resume MUST skip REVISED_CANCELLED (0 sends!)
        self.db.execute_write_with_retry(
            lambda conn: conn.execute("UPDATE external_actions SET status = 'FAILED' WHERE run_id = ? AND action_type = 'INVOICE_REGISTER'", (rid,))
        )
        sent: list[str] = []
        res_resume = inv_svc.resume_invoice_registration(
            "ST01",
            rid,
            register_fn=lambda dk, _rt, _p: (sent.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")),
        )
        self.assertEqual(res_resume.status, "NOOP")
        self.assertEqual(sent, [])

    def test_f01_residual_multi_ordno_bundle_partial_refresh_holds_close_detail_and_mismatch(self) -> None:
        """F-01 residual: partial pre-close refresh of multi-ordNo bundle holds entire dlvNo; single-detail queries all ordNos; bundle mismatch fails closed."""
        self.alloc.register_channel("ST", "11st")
        self.alloc.register_account("ST", "11번가01")

        full_bundle_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order>
    <ordNo>O-BUN-1</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-BUN-1</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510001</prdNo><prdNm>상품A</prdNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
  <ns2:order>
    <ordNo>O-BUN-2</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-BUN-1</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510002</prdNo><prdNm>상품B</prdNm>
    <sellerStockCd></sellerStockCd><sellerPrdCd>SKU-B-PRD</sellerPrdCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
</ns2:orders>"""

        partial_bundle_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order>
    <ordNo>O-BUN-1</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-BUN-1</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510001</prdNo><prdNm>상품A</prdNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
</ns2:orders>"""

        phase = {"pre_close": False}
        seen_urls: list[str] = []

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            seen_urls.append(ex.url)
            if "/complete/" in ex.url:
                return _xml_resp(partial_bundle_xml if phase["pre_close"] else full_bundle_xml)
            if "/orderlistalladdr/" in ex.url:
                rows = [{"ordNo": "O-BUN-1", "dlvNo": "DLV-BUN-1", "ordPrdSeq": "1", "ordPrdStat": "202"}]
                if not phase["pre_close"]:
                    rows.append({"ordNo": "O-BUN-2", "dlvNo": "DLV-BUN-1", "ordPrdSeq": "1", "ordPrdStat": "202"})
                return _xml_resp(_orderlistalladdr_xml(rows))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp}, master_repo=self.master, contract_id=1)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        wf.run_day_start_or_sync("ST01", self.work_date, mode="DAY_START", cutoff_kst=cutoff)

        # Pre-close refresh drops O-BUN-2 -> entire DLV-BUN-1 MUST be held as unverified!
        phase["pre_close"] = True
        close_res = wf.execute_close("ST01", self.work_date, "P", cutoff_kst=cutoff)
        self.assertEqual(close_res["frozen_count"], 0)
        self.assertGreaterEqual(close_res["held_unverified_orders"], 1)

        # Single-order detail lookup by dlvNo MUST query BOTH O-BUN-1 and O-BUN-2!
        phase["pre_close"] = False
        seen_urls.clear()
        wf.fetch_single_order_detail("ST01", "DLV-BUN-1", work_date=self.work_date)
        status_urls = [u for u in seen_urls if "/orderlistalladdr/" in u]
        self.assertTrue(any("O-BUN-1" in u and "O-BUN-2" in u for u in status_urls))

        # Confirm with stale/mismatched bundled_order_ids vs DB context MUST fail closed without calling reqpackaging!
        seen_urls.clear()
        conf_fn = wf._make_confirm_fn_for("ST01", adp)
        c_res = conf_fn("DLV-BUN-1", {"bundled_order_ids": ["O-BUN-1"]})
        self.assertEqual(c_res.outcome, "FAILED")
        self.assertIn("ST_BUNDLE_ORDER_SET_MISMATCH", c_res.detail)
        self.assertEqual([u for u in seen_urls if "/reqpackaging/" in u], [])

    def test_f02_f05_f06_f07_f11_residuals_carrier_tracking_cache_receiver_mixed_and_xml_root(self) -> None:
        """Residuals for F-02, F-05, F-06, F-07, F-11."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        hdrs = {"Content-Type": "application/xml;charset=euc-kr"}

        resp_holder: list[RawHttpResponse] = []
        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=lambda _ex: resp_holder[0], allow_live_writes=True, sleep_fn=lambda _: None)
        lookup = lambda _dk: {
            "orderId": "O1",
            "orderIds": ["O1"],
            "dlvNo": "D1",
            "orderItems": [
                {"ordNo": "O1", "ordPrdSeq": "1", "addPrdNo": "0", "addPrdYn": "N", "prdNo": "55510001"},
                {"ordNo": "O1", "ordPrdSeq": "2", "addPrdNo": "0", "addPrdYn": "N", "prdNo": "55510002"},
            ],
        }
        inv_rec = adp.make_invoice_reconcile_fn(order_lookup_fn=lookup)

        # F-02: Missing dlvEtprsCd on 1 of 2 rows OR all rows -> UNVERIFIABLE
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": ""},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": ""},
            {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": ""},
        ]))]
        self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        # F-02: Implausible tracking "INVALID" with Hanjin 00011 OR CJ 00034 -> UNVERIFIABLE
        for carrier in ("00011", "00034"):
            resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
                {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "INVALID", "dlvEtprsCd": carrier},
                {"ordNo": "O1", "dlvNo": "D1", "ordPrdSeq": "2", "ordPrdStat": "401", "invcNo": "INVALID", "dlvEtprsCd": carrier},
            ]))]
            self.assertEqual(inv_rec("D1", "412345678901").status, "UNVERIFIABLE")

        # F-05: Partial orderlistalladdr response MUST NOT shrink _dlv_meta_cache expected lines!
        adp._remember_shipment_meta([{
            "orderId": "O1",
            "dlvNo": "D-CACHE",
            "orderItems": [
                {"ordNo": "O1", "ordPrdSeq": "1", "prdNo": "55510001"},
                {"ordNo": "O1", "ordPrdSeq": "2", "prdNo": "55510002"},
            ],
        }])
        resp_holder[:] = [_xml_resp(_orderlistalladdr_xml([
            {"ordNo": "O1", "dlvNo": "D-CACHE", "ordPrdSeq": "1", "ordPrdStat": "301"},
        ]))]
        adp.fetch_order_status_by_ord_nos(["O1"])
        self.assertEqual(len(adp._dlv_meta_cache["D-CACHE"]["orders"]["O1"]), 2)

        # F-06: Partial orderlistalladdr with empty rcvrNm/rcvrBaseAddr preserves existing receiver fields!
        self.store.upsert_order(
            st01.account_id,
            "O-RCVR",
            {
                "orderId": "O-RCVR",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-RCVR",
                    "shipmentBoxId": "DLV-RCVR",
                    "dlvNo": "DLV-RCVR",
                    "status": "PAYED",
                    "receiver": {"name": "홍길동", "safeNumber": "0501-1111-2222", "addr1": "서울 강남구", "addr2": "101호", "postCode": "06123"},
                    "orderItems": [{"sequenceNo": "1:55510001", "ordNo": "O-RCVR", "ordPrdSeq": "1", "prdNo": "55510001", "sellerStockCd": "SKU-A-EXACT", "shippingCount": 1}],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        empty_rcvr_xml = (
            '<?xml version="1.0" encoding="euc-kr" standalone="yes"?>'
            '<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">'
            '<ns2:order><ordNo>O-RCVR</ordNo><dlvNo>DLV-RCVR</dlvNo><ordPrdSeq>1</ordPrdSeq>'
            '<prdNo>55510001</prdNo><ordPrdStat>301</ordPrdStat><ordQty>1</ordQty>'
            '<rcvrNm/><rcvrBaseAddr/><rcvrDtlsAddr/><rcvrPrtblNo/><rcvrMailNo/></ns2:order>'
            '</ns2:orders>'
        ).encode("euc-kr")
        ships_part, _, _ = _parse_11st_orders_xml(empty_rcvr_xml, hdrs, default_status="", partial_fields_only=True)
        self.assertNotIn("receiver", ships_part[0])
        self.store.upsert_order(st01.account_id, "O-RCVR", {"orderId": "O-RCVR", "status": "PREPARING", "shipments": ships_part}, source_op="ST_ORDER_STATUS", source_observed_at_utc="2026-12-22T11:00:00+09:00")
        rcvr_after = self.store.extract_orders_readonly(account_id=st01.account_id)[0]["doc"]["shipments"][0]["receiver"]
        self.assertEqual(rcvr_after["addr2"], "101호")
        self.assertEqual(rcvr_after["postCode"], "06123")

        # F-07: Mixed 202+401, mixed 202+102, and unknown ordPrdStat="999" MUST ALL be HELD!
        for case_id, stats, expected_status in (
            ("MIX-401", ("202", "401"), "MIXED_STATUS_HOLD"),
            ("MIX-102", ("202", "102"), "MIXED_STATUS_HOLD"),
            ("UNK-999", ("999", "999"), "UNKNOWN_STAT_999"),
        ):
            xml_b = _orderlistalladdr_xml([
                {"ordNo": f"O-{case_id}", "dlvNo": f"DLV-{case_id}", "ordPrdSeq": "1", "prdNo": "55510001", "ordPrdStat": stats[0]},
                {"ordNo": f"O-{case_id}", "dlvNo": f"DLV-{case_id}", "ordPrdSeq": "2", "prdNo": "55510002", "ordPrdStat": stats[1]},
            ]).encode("euc-kr")
            ships_m, _, _ = _parse_11st_orders_xml(xml_b, hdrs, default_status="", partial_fields_only=True)
            self.assertEqual(ships_m[0]["status"], expected_status)
            ships_m[0]["orderItems"][0]["sellerStockCd"] = "SKU-A-EXACT"
            ships_m[0]["orderItems"][1]["sellerPrdCd"] = "SKU-B-PRD"
            planned_m = plan_deliveries_for_orders(
                account_code="ST01",
                channel_prefix="ST",
                orders=[{"external_order_id": f"O-{case_id}", "doc": {"orderId": f"O-{case_id}", "shipments": ships_m}}],
                master_repo=self.master,
                contract_id=1,
            )
            self.assertEqual(planned_m[0].status, "HELD")

        # F-11: <orders><result_code>0</result_code></orders> from reqpackaging/reqdelivery MUST return UNKNOWN (ST_INVALID_XML_ROOT)!
        wrong_root = _xml_resp(
            '<?xml version="1.0" encoding="euc-kr"?><orders><result_code>0</result_code><result_text>OK</result_text></orders>'
        )
        resp_holder[:] = [wrong_root]
        c_res = adp.make_confirm_fn(order_lookup_fn=lookup)("D1", {})
        self.assertEqual(c_res.outcome, "UNKNOWN")
        self.assertIn("ST_INVALID_XML_ROOT", c_res.detail)

        i_res = adp.make_invoice_register_fn()("D1", "412345678901", {})
        self.assertEqual(i_res.outcome, "UNKNOWN")
        self.assertIn("ST_INVALID_XML_ROOT", i_res.detail)

    def test_f03_f04_f17_residuals_resume_claim_block_corrupt_doc_retry_crash_and_ui_unknown_counts(self) -> None:
        """Residuals for F-03 (resume claim block, corrupt/missing doc), F-04 (retry crash), and F-17 (UI remaining unknown counts)."""
        from logistics_core.practical_core.close_service import ConfirmAttemptResult
        from logistics_core.practical_core.invoice_service import InvoiceReconcileOutcome, InvoiceRegisterAttemptResult

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        self.store.upsert_order(
            st01.account_id,
            "O-F3417",
            {
                "orderId": "O-F3417",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-F3417",
                    "shipmentBoxId": "DLV-F3417",
                    "dlvNo": "DLV-F3417",
                    "status": "PAYED",
                    "orderItems": [{
                        "sequenceNo": "1:55510001",
                        "ordNo": "O-F3417",
                        "ordPrdSeq": "1",
                        "prdNo": "55510001",
                        "sellerStockCd": "SKU-A-EXACT",
                        "shippingCount": 1,
                    }],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)

        close_svc = CloseService(self.db, self.alloc, self.logger)
        inv_svc = InvoiceService(self.db, self.alloc, self.logger)

        # F-04 retry crash on CloseService: initial FAILED -> resume crashes -> status MUST flip to INTENT_SAVED BEFORE crash!
        cr = close_svc.execute_close("ST01", self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("FAILED", "NET_ERR"))
        assert cr.run is not None
        rid = cr.run.run_id
        with self.assertRaises(RuntimeError):
            close_svc.resume_close_run("ST01", self.work_date, rid, confirm_fn=lambda _dk, _p: (_ for _ in ()).throw(RuntimeError("RETRY_CRASH")))
        with self.db.read_connection() as conn:
            act_st = conn.execute("SELECT status FROM external_actions WHERE run_id = ? AND action_type = 'ORDER_CONFIRM'", (rid,)).fetchone()["status"]
        self.assertEqual(act_st, "INTENT_SAVED")
        resent_c: list[str] = []
        close_svc.resume_close_run("ST01", self.work_date, rid, confirm_fn=lambda dk, _p: (resent_c.append(dk) or ConfirmAttemptResult("CONFIRMED")))
        self.assertEqual(resent_c, [])

        # F-17: StaffWorkflowController.reconcile_and_resume_close with persistent UNVERIFIABLE returns status="PARTIAL" & unknown_confirm_count=1!
        adp_unverif = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials("k"),
            http_sender=lambda _ex: RawHttpResponse(status=500, body=b"err", headers={}),
            allow_live_writes=True,
            sleep_fn=lambda _: None,
        )
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp_unverif}, master_repo=self.master, contract_id=1)
        rc_close = wf.reconcile_and_resume_close("ST01", self.work_date, rid)
        self.assertEqual(rc_close["status"], "PARTIAL")
        self.assertEqual(rc_close["unknown_confirm_count"], 1)

        # Now confirm via reconcile so we can test invoice retry crash, F-03 resume block, corrupt doc, and F-17 invoice UI counts!
        self.assertEqual(close_svc.reconcile_unknown_confirmations(rid, lambda _dk: True), 1)
        inv_svc.import_hanjin_results(rid, [{"run_id": rid, "revision_no": 1, "delivery_key": "DLV-F3417", "box_seq": 1, "tracking_no": "412345678901"}])

        # F-04 retry crash on InvoiceService: initial FAILED -> resume crashes -> INTENT_SAVED persisted BEFORE crash!
        reg_fail = inv_svc.register_invoices_for_run("ST01", self.work_date, rid, register_fn=lambda _dk, _rt, _p: InvoiceRegisterAttemptResult("FAILED", "NET_ERR"))
        self.assertEqual(reg_fail.failed_count, 1)
        with self.assertRaises(RuntimeError):
            inv_svc.resume_invoice_registration("ST01", rid, register_fn=lambda _dk, _rt, _p: (_ for _ in ()).throw(RuntimeError("INV_RETRY_CRASH")))
        with self.db.read_connection() as conn:
            inv_st = conn.execute("SELECT status FROM external_actions WHERE run_id = ? AND action_type = 'INVOICE_REGISTER'", (rid,)).fetchone()["status"]
        self.assertEqual(inv_st, "INTENT_SAVED")

        # F-17: reconcile_and_resume_invoices with persistent UNVERIFIABLE returns status="PARTIAL" & unknown_count=1!
        rc_inv = wf.reconcile_and_resume_invoices("ST01", rid)
        self.assertEqual(rc_inv["status"], "PARTIAL")
        self.assertEqual(rc_inv["unknown_count"], 1)

        # Flip back to FAILED to test F-03 resume_invoice_registration blocks on corrupt JSON, missing doc, AND active claim!
        def _corrupt_doc(conn):
            conn.execute("UPDATE external_actions SET status = 'FAILED' WHERE run_id = ? AND action_type = 'INVOICE_REGISTER'", (rid,))
            conn.execute("UPDATE run_deliveries SET current_status = 'INVOICE_FAILED' WHERE run_id = ? AND delivery_key = 'DLV-F3417'", (rid,))
            oj = conn.execute("SELECT latest_doc_json FROM orders WHERE account_id = ? AND external_order_id = 'O-F3417'", (st01.account_id,)).fetchone()["latest_doc_json"]
            conn.execute("UPDATE orders SET latest_doc_json = '{corrupt' WHERE account_id = ? AND external_order_id = 'O-F3417'", (st01.account_id,))
            return oj

        orig_json = self.db.execute_write_with_retry(_corrupt_doc).value

        sent_inv: list[str] = []
        r_corrupt = inv_svc.resume_invoice_registration("ST01", rid, register_fn=lambda dk, _rt, _p: (sent_inv.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_corrupt.status, "NOOP")
        self.assertIn("DLV-F3417", r_corrupt.skipped_incomplete)
        self.assertEqual(sent_inv, [])

        # Missing order doc (another dummy order exists so account has orders, but O-F3417 is deleted)
        def _delete_order_doc(conn):
            conn.execute("DELETE FROM order_change_events WHERE account_id = ?", (st01.account_id,))
            conn.execute("DELETE FROM orders WHERE account_id = ? AND external_order_id = 'O-F3417'", (st01.account_id,))

        self.db.execute_write_with_retry(_delete_order_doc)
        self.store.upsert_order(st01.account_id, "O-OTHER", {"orderId": "O-OTHER", "shipments": []}, source_op="ST_COMPLETE", source_observed_at_utc="2026-12-22T10:00:00+09:00")
        r_missing = inv_svc.resume_invoice_registration("ST01", rid, register_fn=lambda dk, _rt, _p: (sent_inv.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_missing.status, "NOOP")
        self.assertIn("DLV-F3417", r_missing.skipped_incomplete)
        self.assertEqual(sent_inv, [])

        # Restore O-F3417 and add post-freeze CANCEL_REQUEST -> resume_invoice_registration MUST block!
        import json as _json
        self.store.upsert_order(
            st01.account_id,
            "O-F3417",
            _json.loads(orig_json),
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        self.store.upsert_order(
            st01.account_id,
            "O-F3417",
            {
                "orderId": "O-F3417",
                "claims": [{
                    "orderId": "O-F3417",
                    "receiptId": "ST-CANCEL-REQ-RESUME",
                    "receiptType": "CANCEL",
                    "receiptStatus": "CANCEL_REQUEST",
                    "claimFamily": "CANCEL",
                    "claimStage": "REQ",
                    "claimSeq": "77",
                    "claimDlvNo": "DLV-F3417",
                    "ordPrdSeq": "1",
                    "returnItems": [{"shipmentBoxId": "DLV-F3417", "ordPrdSeq": "1", "cancelCount": 1}],
                }],
            },
            source_op="ST_CLAIM_CANCEL_REQ",
            source_observed_at_utc="2026-12-22T14:00:00+09:00",
        )
        r_claim = inv_svc.resume_invoice_registration("ST01", rid, register_fn=lambda dk, _rt, _p: (sent_inv.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_claim.status, "NOOP")
        self.assertIn("DLV-F3417", r_claim.skipped_incomplete)
        self.assertEqual(sent_inv, [])
        self.assertEqual(InvoiceReconcileOutcome("UNVERIFIABLE").status, "UNVERIFIABLE")

    def test_r3_01_restart_reconcile_missing_bundled_order_stays_unverifiable(self) -> None:
        """R3-01 (P0): After restart with 1 of 2 bundled ordNos missing from DB, confirm & invoice GET reconcile MUST stay UNVERIFIABLE."""
        import json as _json

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        bundle_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order>
    <ordNo>O-R301-1</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-R301</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510001</prdNo><prdNm>상품A</prdNm>
    <sellerStockCd>SKU-A-EXACT</sellerStockCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
  <ns2:order>
    <ordNo>O-R301-2</ordNo><ordPrdSeq>1</ordPrdSeq><addPrdNo>0</addPrdNo><addPrdYn>N</addPrdYn>
    <dlvNo>DLV-R301</dlvNo><ordPrdStat>202</ordPrdStat><prdNo>55510002</prdNo><prdNm>상품B</prdNm>
    <sellerStockCd></sellerStockCd><sellerPrdCd>SKU-B-PRD</sellerPrdCd><ordQty>1</ordQty>
    <rcvrNm>홍길동</rcvrNm><rcvrPrtblNo>010-1111-2222</rcvrPrtblNo><rcvrBaseAddr>서울</rcvrBaseAddr>
  </ns2:order>
</ns2:orders>"""
        mode = {"stage": "CONFIRM_UNK"}

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/complete/" in ex.url:
                return _xml_resp(bundle_xml)
            if "/reqpackaging/" in ex.url:
                return _xml_resp(_result_order_xml("-3206", "UNKNOWN"))
            if "/reqdelivery/" in ex.url:
                return _xml_resp(_result_order_xml("-1", "UNKNOWN"))
            if "/orderlistalladdr/" in ex.url:
                if mode["stage"] == "CONFIRM_UNK":
                    # Remote returns ONLY O-R301-1 as 301!
                    return _xml_resp(_orderlistalladdr_xml([
                        {"ordNo": "O-R301-1", "dlvNo": "DLV-R301", "ordPrdSeq": "1", "ordPrdStat": "301"},
                    ]))
                return _xml_resp(_orderlistalladdr_xml([
                    {"ordNo": "O-R301-1", "dlvNo": "DLV-R301", "ordPrdSeq": "1", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
                ]))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp1 = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf1 = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp1}, master_repo=self.master, contract_id=1)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        wf1.run_day_start_or_sync("ST01", self.work_date, mode="DAY_START", cutoff_kst=cutoff)
        close_res = wf1.execute_close("ST01", self.work_date, "P", cutoff_kst=cutoff)
        rid = close_res["run_id"]
        self.assertEqual(close_res["unknown_confirm_count"], 1)

        # Save O-R301-2 JSON, then delete O-R301-2 to simulate missing doc after process restart
        def _pop_ord2(conn):
            row = conn.execute("SELECT latest_doc_json FROM orders WHERE account_id = ? AND external_order_id = 'O-R301-2'", (st01.account_id,)).fetchone()
            conn.execute("DELETE FROM order_change_events WHERE account_id = ?", (st01.account_id,))
            conn.execute("DELETE FROM orders WHERE account_id = ? AND external_order_id = 'O-R301-2'", (st01.account_id,))
            return row["latest_doc_json"]

        ord2_json = self.db.execute_write_with_retry(_pop_ord2).value

        # Fresh adapter & controller (restarted process)
        adp2 = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf2 = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp2}, master_repo=self.master, contract_id=1)
        rc_c = wf2.reconcile_and_resume_close("ST01", self.work_date, rid)
        self.assertEqual(rc_c["reconciled_unknown_count"], 0)
        self.assertEqual(rc_c["unknown_confirm_count"], 1)
        self.assertEqual(rc_c["status"], "PARTIAL")

        # Now restore O-R301-2 temporarily, confirm & import tracking, trigger invoice UNKNOWN, then delete O-R301-2 again
        self.store.upsert_order(st01.account_id, "O-R301-2", _json.loads(ord2_json), source_op="ST_COMPLETE", source_observed_at_utc="2026-12-22T10:00:00+09:00")
        wf2.close_service.reconcile_unknown_confirmations(rid, lambda _dk: True)
        _rev, hrows = build_hanjin_rows(self.db, rid)
        wf2.invoice_service.import_hanjin_results(
            rid,
            [{"run_id": rid, "revision_no": 1, "delivery_key": "DLV-R301", "box_seq": idx + 1, "tracking_no": f"41234567890{idx + 1}"} for idx in range(len(hrows))],
        )
        mode["stage"] = "INV_UNK"
        reg_unk = wf2.register_invoices("ST01", self.work_date, rid)
        self.assertEqual(reg_unk["unknown_count"], 1)

        # Delete O-R301-2 again and restart -> invoice reconcile MUST stay UNVERIFIABLE!
        self.db.execute_write_with_retry(_pop_ord2)
        adp3 = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf3 = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp3}, master_repo=self.master, contract_id=1)
        rc_i = wf3.reconcile_and_resume_invoices("ST01", rid)
        self.assertEqual(rc_i["reconciled"]["confirmed_our_invoice"], 0)
        self.assertEqual(rc_i["reconciled"]["unverifiable"], 1)
        self.assertEqual(rc_i["status"], "PARTIAL")

    def test_r3_02_r3_03_r3_05_zero_orders_revised_confirm_and_legacy_corrupt_snapshot(self) -> None:
        """R3-02, R3-03, R3-05 (P0/P1): 0 account orders blocks ST invoice register & resume; REVISED_CANCELLED blocks confirm resume/reconcile; legacy/corrupt snapshot blocks invoice."""
        import json as _json
        from logistics_core.practical_core.close_service import ConfirmAttemptResult
        from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        self.store.upsert_order(
            st01.account_id,
            "O-R3235",
            {
                "orderId": "O-R3235",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-R3235",
                    "shipmentBoxId": "DLV-R3235",
                    "dlvNo": "DLV-R3235",
                    "status": "PAYED",
                    "orderItems": [{
                        "sequenceNo": "1:55510001",
                        "ordNo": "O-R3235",
                        "ordPrdSeq": "1",
                        "prdNo": "55510001",
                        "sellerStockCd": "SKU-A-EXACT",
                        "shippingCount": 2,
                    }],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        close_svc = CloseService(self.db, self.alloc, self.logger)
        inv_svc = InvoiceService(self.db, self.alloc, self.logger)

        # R3-03 (P0): FAILED confirm -> revise_run_for_cancellation -> resume_close_run & reconcile MUST make 0 calls!
        cr_rev = close_svc.execute_close("ST01", self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("FAILED", "ERR"))
        assert cr_rev.run is not None
        rid_rev = cr_rev.run.run_id
        close_svc.revise_run_for_cancellation(rid_rev, "DLV-R3235")
        confirm_calls: list[str] = []
        close_svc.resume_close_run("ST01", self.work_date, rid_rev, confirm_fn=lambda dk, _p: (confirm_calls.append(dk) or ConfirmAttemptResult("CONFIRMED")))
        self.assertEqual(confirm_calls, [])
        self.db.execute_write_with_retry(
            lambda conn: conn.execute("UPDATE external_actions SET status = 'UNKNOWN_PENDING_RECONCILE' WHERE run_id = ? AND action_type = 'ORDER_CONFIRM'", (rid_rev,))
        )
        rec_calls: list[str] = []
        self.assertEqual(close_svc.reconcile_unknown_confirmations(rid_rev, lambda dk: (rec_calls.append(dk) or True)), 0)
        self.assertEqual(rec_calls, [])
        with self.db.read_connection() as conn:
            st_rev = conn.execute("SELECT current_status FROM run_deliveries WHERE run_id = ? AND delivery_key = 'DLV-R3235'", (rid_rev,)).fetchone()["current_status"]
        self.assertEqual(st_rev, "REVISED_CANCELLED")

        # Now create a fresh confirmed Run for R3-02 & R3-05
        cr = close_svc.execute_close("ST01", self.work_date, WorkKind.P, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert cr.run is not None
        rid = cr.run.run_id
        inv_svc.import_hanjin_results(rid, [{"run_id": rid, "revision_no": 1, "delivery_key": "DLV-R3235", "box_seq": 1, "tracking_no": "412345678901"}])

        # R3-05 (P1): Corrupt plan_snapshot_json MUST block invoice register!
        with self.db.read_connection() as conn:
            orig_snap = conn.execute("SELECT plan_snapshot_json FROM run_deliveries WHERE run_id = ?", (rid,)).fetchone()["plan_snapshot_json"]
            orig_order = conn.execute("SELECT latest_doc_json FROM orders WHERE account_id = ? AND external_order_id = 'O-R3235'", (st01.account_id,)).fetchone()["latest_doc_json"]

        self.db.execute_write_with_retry(lambda conn: conn.execute("UPDATE run_deliveries SET plan_snapshot_json = '{corrupt' WHERE run_id = ?", (rid,)))
        sent: list[str] = []
        r_cor = inv_svc.register_invoices_for_run("ST01", self.work_date, rid, register_fn=lambda dk, _rt, _p: (sent.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_cor.status, "NOOP")
        self.assertEqual(sent, [])

        # R3-05 (P1): Legacy snapshot without frozen_line_qtys + post-freeze partial cancel MUST block invoice register!
        legacy_snap = _json.loads(orig_snap)
        legacy_snap.pop("frozen_line_qtys", None)
        self.db.execute_write_with_retry(lambda conn: conn.execute("UPDATE run_deliveries SET plan_snapshot_json = ? WHERE run_id = ?", (_json.dumps(legacy_snap), rid)))
        r_leg = inv_svc.register_invoices_for_run("ST01", self.work_date, rid, register_fn=lambda dk, _rt, _p: (sent.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_leg.status, "NOOP")
        self.assertIn("DLV-R3235", r_leg.skipped_incomplete)
        self.assertEqual(sent, [])

        # Restore valid snapshot, then delete ALL orders for ST01 (0 orders in account!) -> R3-02 (P0): MUST block BOTH register AND resume!
        self.db.execute_write_with_retry(lambda conn: conn.execute("UPDATE run_deliveries SET plan_snapshot_json = ? WHERE run_id = ?", (orig_snap, rid)))
        # First create a FAILED action while order exists so we can also test resume when 0 orders remain
        r_f = inv_svc.register_invoices_for_run("ST01", self.work_date, rid, register_fn=lambda _dk, _rt, _p: InvoiceRegisterAttemptResult("FAILED", "NET"))
        self.assertEqual(r_f.failed_count, 1)

        def _wipe_all_orders(conn):
            conn.execute("DELETE FROM order_change_events WHERE account_id = ?", (st01.account_id,))
            conn.execute("DELETE FROM orders WHERE account_id = ?", (st01.account_id,))

        self.db.execute_write_with_retry(_wipe_all_orders)
        r_res0 = inv_svc.resume_invoice_registration("ST01", rid, register_fn=lambda dk, _rt, _p: (sent.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_res0.status, "NOOP")
        self.assertIn("DLV-R3235", r_res0.skipped_incomplete)
        self.assertEqual(sent, [])

        # Reset run_delivery back to CONFIRMED and test initial register_invoices_for_run with 0 orders
        self.db.execute_write_with_retry(lambda conn: conn.execute("UPDATE run_deliveries SET current_status = 'CONFIRMED' WHERE run_id = ?", (rid,)))
        r_reg0 = inv_svc.register_invoices_for_run("ST01", self.work_date, rid, register_fn=lambda dk, _rt, _p: (sent.append(dk) or InvoiceRegisterAttemptResult("REGISTERED")))
        self.assertEqual(r_reg0.status, "NOOP")
        self.assertIn("DLV-R3235", r_reg0.skipped_incomplete)
        self.assertEqual(sent, [])
        self.assertTrue(bool(orig_order))

    def test_r3_04_r3_07_r3_09_cross_order_mixed_status_partial_receiver_and_single_stream_pairs(self) -> None:
        """R3-04 (P0), R3-07 (P1), R3-09 (P2): Cross-order mixed dlvNo holds; partial phone change preserves addr2/postCode; run_sync returns pairs."""
        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        hdrs = {"Content-Type": "application/xml;charset=euc-kr"}

        # R3-04 (P0): Two different ordNos sharing one dlvNo with 202+401 or 202+102 MUST hold entire dlvNo!
        for tag, bad_status in (("DELIV", "DELIVERING"), ("WAIT", "PAYMENT_WAITING")):
            o1 = {
                "external_order_id": f"O-{tag}-1",
                "doc": {
                    "orderId": f"O-{tag}-1",
                    "status": "PAYED",
                    "shipments": [{
                        "orderId": f"O-{tag}-1",
                        "shipmentBoxId": f"DLV-{tag}",
                        "dlvNo": f"DLV-{tag}",
                        "status": "PAYED",
                        "orderItems": [{"sequenceNo": "1:55510001", "ordNo": f"O-{tag}-1", "ordPrdSeq": "1", "prdNo": "55510001", "sellerStockCd": "SKU-A-EXACT", "shippingCount": 1}],
                    }],
                },
            }
            o2 = {
                "external_order_id": f"O-{tag}-2",
                "doc": {
                    "orderId": f"O-{tag}-2",
                    "status": bad_status,
                    "shipments": [{
                        "orderId": f"O-{tag}-2",
                        "shipmentBoxId": f"DLV-{tag}",
                        "dlvNo": f"DLV-{tag}",
                        "status": bad_status,
                        "orderItems": [{"sequenceNo": "1:55510002", "ordNo": f"O-{tag}-2", "ordPrdSeq": "1", "prdNo": "55510002", "sellerPrdCd": "SKU-B-PRD", "shippingCount": 1}],
                    }],
                },
            }
            pl = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=[o1, o2], master_repo=self.master, contract_id=1)
            self.assertEqual(len(pl), 1)
            self.assertEqual(pl[0].status, "HELD")
            self.assertIn("MIXED_STATUS_HOLD", pl[0].hold_reason or "")

        # R3-07 (P1): Partial orderlistalladdr with changed phone but empty addr2/postCode preserves existing addr2 & postCode!
        self.store.upsert_order(
            st01.account_id,
            "O-R307",
            {
                "orderId": "O-R307",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-R307",
                    "shipmentBoxId": "DLV-R307",
                    "dlvNo": "DLV-R307",
                    "status": "PAYED",
                    "receiver": {"name": "홍길동", "safeNumber": "010-1111-1111", "addr1": "서울 강남구", "addr2": "101호", "postCode": "06123"},
                    "orderItems": [{"sequenceNo": "1:55510001", "ordNo": "O-R307", "ordPrdSeq": "1", "prdNo": "55510001", "sellerStockCd": "SKU-A-EXACT", "shippingCount": 1}],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        partial_phone_xml = (
            '<?xml version="1.0" encoding="euc-kr" standalone="yes"?>'
            '<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">'
            '<ns2:order><ordNo>O-R307</ordNo><dlvNo>DLV-R307</dlvNo><ordPrdSeq>1</ordPrdSeq>'
            '<prdNo>55510001</prdNo><ordPrdStat>301</ordPrdStat><ordQty>1</ordQty>'
            '<rcvrNm>홍길동</rcvrNm><rcvrBaseAddr>서울 강남구</rcvrBaseAddr><rcvrPrtblNo>010-9999-8888</rcvrPrtblNo>'
            '<rcvrDtlsAddr/><rcvrMailNo/></ns2:order></ns2:orders>'
        ).encode("euc-kr")
        ships_p, _, _ = _parse_11st_orders_xml(partial_phone_xml, hdrs, default_status="", partial_fields_only=True)
        self.assertNotIn("receiver", ships_p[0])
        self.store.upsert_order(st01.account_id, "O-R307", {"orderId": "O-R307", "status": "PREPARING", "shipments": ships_p}, source_op="ST_ORDER_STATUS", source_observed_at_utc="2026-12-22T11:00:00+09:00")
        rcvr = [o for o in self.store.extract_orders_readonly(account_id=st01.account_id) if o["external_order_id"] == "O-R307"][0]["doc"]["shipments"][0]["receiver"]
        self.assertEqual(rcvr["addr2"], "101호")
        self.assertEqual(rcvr["postCode"], "06123")

        # R3-09 (P2): Single-stream day_start() populates verified_order_delivery_pairs!
        adp = ElevenStChannelAdapter(
            "ST01",
            ElevenStCredentials("k"),
            http_sender=lambda _ex: RawHttpResponse(status=200, body=_sample_11st_complete_xml_euckr(), headers=hdrs),
            sleep_fn=lambda _: None,
        )
        sync = ChannelSyncService(self.db, self.alloc, self.store, self.logger)
        out = sync.day_start(
            "ST01",
            self.work_date,
            stream_name="ST_COMPLETE",
            reader_fn=lambda: adp.fetch_order_complete_by_ord_no("20261222123456789"),
        )
        self.assertIn(("20261222123456789", "9001002001"), out.verified_order_delivery_pairs)

    def test_r3_06_r3_08_concurrent_retry_single_send_and_mixed_invoice_resume_partial(self) -> None:
        """R3-06 (P1) & R3-08 (P1): Concurrent retries invoke external fn at most once; 1 resumed success + 1 unverifiable -> PARTIAL."""
        import threading
        from logistics_core.practical_core.close_service import ConfirmAttemptResult
        from logistics_core.practical_core.invoice_service import InvoiceRegisterAttemptResult

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        for idx in (1, 2):
            self.store.upsert_order(
                st01.account_id,
                f"O-R368-{idx}",
                {
                    "orderId": f"O-R368-{idx}",
                    "status": "PAYED",
                    "shipments": [{
                        "orderId": f"O-R368-{idx}",
                        "shipmentBoxId": f"DLV-R368-{idx}",
                        "dlvNo": f"DLV-R368-{idx}",
                        "status": "PAYED",
                        "orderItems": [{
                            "sequenceNo": "1:55510001",
                            "ordNo": f"O-R368-{idx}",
                            "ordPrdSeq": "1",
                            "prdNo": "55510001",
                            "sellerStockCd": "SKU-A-EXACT",
                            "shippingCount": 1,
                        }],
                    }],
                },
                source_op="ST_COMPLETE",
                source_observed_at_utc="2026-12-22T10:00:00+09:00",
            )
        orders = self.store.extract_orders_readonly(account_id=st01.account_id)
        planned = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders, master_repo=self.master, contract_id=1)
        close_svc = CloseService(self.db, self.alloc, self.logger)
        inv_svc = InvoiceService(self.db, self.alloc, self.logger)

        # R3-06 (P1): Concurrent confirm retries on same FAILED action -> external confirm_fn called EXACTLY ONCE!
        cr = close_svc.execute_close(
            "ST01",
            self.work_date,
            WorkKind.P,
            [p for p in planned if p.delivery_key == "DLV-R368-1"],
            confirm_fn=lambda _dk, _p: ConfirmAttemptResult("FAILED", "NET"),
        )
        assert cr.run is not None
        rid1 = cr.run.run_id

        barrier = threading.Barrier(2)
        c_calls: list[str] = []
        c_lock = threading.Lock()
        orig_claim_exec = close_svc.resume_close_run

        def _worker_confirm():
            barrier.wait(timeout=5.0)
            orig_claim_exec(
                "ST01",
                self.work_date,
                rid1,
                confirm_fn=lambda dk, _p: (c_lock.acquire(), c_calls.append(dk), c_lock.release(), ConfirmAttemptResult("CONFIRMED"))[3],
            )

        t1 = threading.Thread(target=_worker_confirm)
        t2 = threading.Thread(target=_worker_confirm)
        t1.start()
        t2.start()
        t1.join(timeout=10.0)
        t2.join(timeout=10.0)
        self.assertEqual(len(c_calls), 1)

        # Same R3-06 concurrency guard for InvoiceService.resume_invoice_registration!
        inv_svc.import_hanjin_results(rid1, [{"run_id": rid1, "revision_no": 1, "delivery_key": "DLV-R368-1", "box_seq": 1, "tracking_no": "412345678901"}])
        inv_svc.register_invoices_for_run("ST01", self.work_date, rid1, register_fn=lambda _dk, _rt, _p: InvoiceRegisterAttemptResult("FAILED", "NET"))
        barrier2 = threading.Barrier(2)
        i_calls: list[str] = []

        def _worker_inv():
            barrier2.wait(timeout=5.0)
            inv_svc.resume_invoice_registration(
                "ST01",
                rid1,
                register_fn=lambda dk, _rt, _p: (c_lock.acquire(), i_calls.append(dk), c_lock.release(), InvoiceRegisterAttemptResult("REGISTERED"))[3],
            )

        ti1 = threading.Thread(target=_worker_inv)
        ti2 = threading.Thread(target=_worker_inv)
        ti1.start()
        ti2.start()
        ti1.join(timeout=10.0)
        ti2.join(timeout=10.0)
        self.assertEqual(len(i_calls), 1)

        # R3-08 (P1): Run with 2 deliveries: D1 stays UNVERIFIABLE, D2 FAILED succeeds on resume -> status MUST be PARTIAL (not SUCCESS)!
        self.store.upsert_order(
            st01.account_id,
            "O-R368-3",
            {
                "orderId": "O-R368-3",
                "status": "PAYED",
                "shipments": [{
                    "orderId": "O-R368-3",
                    "shipmentBoxId": "DLV-R368-3",
                    "dlvNo": "DLV-R368-3",
                    "status": "PAYED",
                    "orderItems": [{"sequenceNo": "1:55510001", "ordNo": "O-R368-3", "ordPrdSeq": "1", "prdNo": "55510001", "sellerStockCd": "SKU-A-EXACT", "shippingCount": 1}],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T10:00:00+09:00",
        )
        orders_m = [o for o in self.store.extract_orders_readonly(account_id=st01.account_id) if o["external_order_id"] in ("O-R368-2", "O-R368-3")]
        planned_m = plan_deliveries_for_orders(account_code="ST01", channel_prefix="ST", orders=orders_m, master_repo=self.master, contract_id=1)
        cr2 = close_svc.execute_close("ST01", self.work_date, WorkKind.P, planned_m, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
        assert cr2.run is not None
        rid2 = cr2.run.run_id
        inv_svc.import_hanjin_results(
            rid2,
            [
                {"run_id": rid2, "revision_no": 1, "delivery_key": "DLV-R368-2", "box_seq": 1, "tracking_no": "412345678902"},
                {"run_id": rid2, "revision_no": 1, "delivery_key": "DLV-R368-3", "box_seq": 1, "tracking_no": "412345678903"},
            ],
        )
        # DLV-R368-2 -> UNKNOWN, DLV-R368-3 -> FAILED
        inv_svc.register_invoices_for_run(
            "ST01",
            self.work_date,
            rid2,
            register_fn=lambda dk, _rt, _p: InvoiceRegisterAttemptResult("UNKNOWN", "TIMEOUT") if dk == "DLV-R368-2" else InvoiceRegisterAttemptResult("FAILED", "ERR"),
        )

        def _mixed_sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/orderlistalladdr/" in ex.url:
                return RawHttpResponse(status=500, body=b"unverifiable", headers={})
            if "/reqdelivery/" in ex.url:
                return _xml_resp(_result_order_xml("0", "OK"))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp_m = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_mixed_sender, allow_live_writes=True, sleep_fn=lambda _: None)
        wf_m = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp_m}, master_repo=self.master, contract_id=1)
        rc_m = wf_m.reconcile_and_resume_invoices("ST01", rid2)
        self.assertEqual(rc_m["registered_count"], 1)
        self.assertEqual(rc_m["unknown_count"], 1)
        self.assertEqual(rc_m["status"], "PARTIAL")

    def test_st_shipping_401_and_open_order_refresh_updates_payed_and_preparing_to_delivering(self) -> None:
        """ST_SHIPPING (ST-02-23) + open_order_ids refresh updates PAYED/PREPARING orders to DELIVERING (401) with tracking & no SKU clobber."""
        from logistics_core.practical_core.staff_ui import list_stored_orders_payload

        self.alloc.register_channel("ST", "11st")
        st01 = self.alloc.register_account("ST", "11번가01")
        # Seed existing PAYED (O-SHIP-1) and PREPARING (O-SHIP-2) orders in DB
        self.store.upsert_order(
            st01.account_id,
            "O-SHIP-1",
            {
                "orderId": "O-SHIP-1",
                "status": "PAYED",
                "paidAt": "2026-12-22T09:00:00+09:00",
                "shipments": [{
                    "orderId": "O-SHIP-1",
                    "shipmentBoxId": "DLV-SHIP-1",
                    "dlvNo": "DLV-SHIP-1",
                    "status": "PAYED",
                    "orderItems": [{"sequenceNo": "1:55510001", "ordNo": "O-SHIP-1", "ordPrdSeq": "1", "prdNo": "55510001", "sellerStockCd": "SKU-A-EXACT", "shippingCount": 1}],
                }],
            },
            source_op="ST_COMPLETE",
            source_observed_at_utc="2026-12-22T09:00:00+09:00",
        )
        self.store.upsert_order(
            st01.account_id,
            "O-SHIP-2",
            {
                "orderId": "O-SHIP-2",
                "status": "PREPARING",
                "paidAt": "2026-12-22T09:30:00+09:00",
                "shipments": [{
                    "orderId": "O-SHIP-2",
                    "shipmentBoxId": "DLV-SHIP-2",
                    "dlvNo": "DLV-SHIP-2",
                    "status": "PREPARING",
                    "orderItems": [{"sequenceNo": "1:55510002", "ordNo": "O-SHIP-2", "ordPrdSeq": "1", "prdNo": "55510002", "sellerPrdCd": "SKU-B-PRD", "shippingCount": 1}],
                }],
            },
            source_op="ST_PACKAGING",
            source_observed_at_utc="2026-12-22T09:30:00+09:00",
        )
        # Before sync: PREPARING maps to Korean status_group CONFIRMED ('발주확정')
        pre_list = list_stored_orders_payload(self.db, account_code="ST01")
        by_oid_pre = {o["external_order_id"]: o for o in pre_list["orders"]}
        self.assertEqual(by_oid_pre["O-SHIP-2"]["status_group"], "CONFIRMED")
        self.assertEqual(by_oid_pre["O-SHIP-2"]["status_label_ko"], "발주확정")

        shipping_xml = """<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders xmlns:ns2="http://skt.tmall.business.openapi.spring.service.client.domain/">
  <ns2:order><ordNo>O-SHIP-1</ordNo><ordPrdSeq>1</ordPrdSeq><invcNo>412345678901</invcNo><dlvEtprsCd>00011</dlvEtprsCd><sndEndDt>2026-12-22 13:00:00</sndEndDt></ns2:order>
</ns2:orders>"""

        def _sender(ex: RawHttpExchange) -> RawHttpResponse:
            if "/ordservices/shipping/" in ex.url:
                return _xml_resp(shipping_xml)
            if "/claimservice/orderlistalladdr/" in ex.url:
                return _xml_resp(_orderlistalladdr_xml([
                    {"ordNo": "O-SHIP-1", "dlvNo": "DLV-SHIP-1", "ordPrdSeq": "1", "prdNo": "55510001", "ordPrdStat": "401", "invcNo": "412345678901", "dlvEtprsCd": "00011"},
                    {"ordNo": "O-SHIP-2", "dlvNo": "DLV-SHIP-2", "ordPrdSeq": "1", "prdNo": "55510002", "ordPrdStat": "401", "invcNo": "412345678902", "dlvEtprsCd": "00011"},
                ]))
            return RawHttpResponse(status=200, body=_sample_11st_empty_xml_euckr(), headers={"Content-Type": "application/xml;charset=euc-kr"})

        adp = ElevenStChannelAdapter("ST01", ElevenStCredentials("k"), http_sender=_sender, sleep_fn=lambda _: None)
        wf = StaffWorkflowController(self.db, self.logger, adapters={"ST01": adp}, master_repo=self.master, contract_id=1)
        cutoff = datetime(2026, 12, 22, 14, 0, 0, tzinfo=KST)
        wf.run_day_start_or_sync("ST01", self.work_date, mode="SYNC", cutoff_kst=cutoff)

        # Both O-SHIP-1 (discovered by ST_SHIPPING + open) and O-SHIP-2 (open DB order) MUST now be DELIVERING with tracking & preserved SKU!
        post_list = list_stored_orders_payload(self.db, account_code="ST01")
        by_oid_post = {o["external_order_id"]: o for o in post_list["orders"]}
        self.assertEqual(by_oid_post["O-SHIP-1"]["effective_status"], "DELIVERING")
        self.assertEqual(by_oid_post["O-SHIP-1"]["tracking_no"], "412345678901")
        self.assertEqual(by_oid_post["O-SHIP-2"]["effective_status"], "DELIVERING")
        self.assertEqual(by_oid_post["O-SHIP-2"]["tracking_no"], "412345678902")

        stored = {o["external_order_id"]: o["doc"] for o in self.store.extract_orders_readonly(account_id=st01.account_id)}
        # Zero phantom shipments; original dlvNos and SKUs intact!
        self.assertEqual(len(stored["O-SHIP-1"]["shipments"]), 1)
        self.assertEqual(stored["O-SHIP-1"]["shipments"][0]["dlvNo"], "DLV-SHIP-1")
        self.assertEqual(stored["O-SHIP-1"]["shipments"][0]["orderItems"][0]["sellerStockCd"], "SKU-A-EXACT")
        self.assertEqual(len(stored["O-SHIP-2"]["shipments"]), 1)
        self.assertEqual(stored["O-SHIP-2"]["shipments"][0]["orderItems"][0]["sellerPrdCd"], "SKU-B-PRD")


if __name__ == "__main__":
    unittest.main()
