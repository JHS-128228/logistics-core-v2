"""CP1-c/d End-to-End Verification Suite: Day Start -> Q -> Exact Mapping -> Packing/Freight -> Checklist."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from logistics_core.channel_reads import Attempt, CoupangReads, ReadResult, Request, Response
from logistics_core.practical_core import (
    ChannelSyncService,
    IdentifierAllocator,
    OperationsDB,
    OrderDocumentStore,
    WorkLogger,
    build_checklist,
    extract_exact_sku_code,
    plan_deliveries_for_orders,
    render_checklist_text,
)
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)


def _json_response(payload: dict, status: int = 200) -> Response:
    return Response(
        status=status,
        body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        received_at=datetime(2026, 12, 16, 2, 0, 0, tzinfo=timezone.utc),
    )


class _ReadOnlyMasterStub:
    """Decoupled read-only ProductMasterRepository test double returning real MasterSnapshot objects."""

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
            identity="synthetic-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


class TestPracticalCoreCP1cdE2E(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = OperationsDB(Path(self._tmp.name) / "LogisticsOperations.db")
        self.alloc = IdentifierAllocator(self.db)
        self.store = OrderDocumentStore(self.db)
        self.logger = WorkLogger()
        self.sync = ChannelSyncService(self.db, self.alloc, self.store, self.logger)

        self.alloc.register_channel("CP", "Coupang")
        self.alloc.register_channel("NV", "Naver")
        self.cp01 = self.alloc.register_account("CP", "쿠팡 본점")
        self.nv01 = self.alloc.register_account("NV", "네이버 본점")

        # Real Hanjin contract rules (M14: -10cm deduction, S~E up to 170cm actual)
        self.contract = FreightContract(
            contract_id=1,
            carrier_code="HANJIN",
            deduction_mm=100,
            max_size_mm=1700,
            max_weight_g=20000,
            default_band_code="C",
            bands=(("S", 600), ("A", 800), ("B", 1000), ("C", 1200), ("D", 1400), ("E", 1600)),
        )
        item_a = ItemPacking(
            item_id=10,
            manufacturer_box_qty=4,
            max_pack_qty=None,
            invoice_name="커피원두",
            checklist_name="커피원두",
            specs=(
                PackSpec(4, True, (300, 250, 200), 2000, "커피원두 4팩", "커피원두 4팩 완박스", None, None),
                PackSpec(2, True, (250, 200, 150), 1000, "커피원두 2팩", "커피원두 2팩", None, None),
            ),
            freight_rules=(
                FreightRule(4, "AUTO", None),  # 750 - 100 = 650 -> A band (<=800)
            ),
            packing_group_id=None,
            dimensions_mm=(None, None, None),
            weight_g=None,
            category="음료",
            storage_location="A-01",
        )
        item_big = ItemPacking(
            item_id=20,
            manufacturer_box_qty=None,
            max_pack_qty=None,
            invoice_name="초대형 화물",
            checklist_name="초대형 화물",
            specs=(
                PackSpec(1, True, (800, 600, 400), 5000, None, None, None, None),  # sum=1800 > 1700
            ),
            freight_rules=(),
            packing_group_id=None,
            dimensions_mm=(None, None, None),
            weight_g=None,
            category=None,
            storage_location=None,
        )
        code_map = {
            "SKU-COFFEE-2P": CodeLookup(
                code="SKU-COFFEE-2P",
                status="FOUND",
                sales_product_id=100,
                product_name="커피원두 2팩 세트",
                components=(Component(item_id=10, item_name="프리미엄 커피원두", base_unit="팩", quantity=2, display_order=1),),
            ),
            "SKU-OVERSIZE": CodeLookup(
                code="SKU-OVERSIZE",
                status="FOUND",
                sales_product_id=200,
                product_name="초대형 상품",
                components=(Component(item_id=20, item_name="초대형 화물", base_unit="개", quantity=1, display_order=2),),
            ),
        }
        self.repo = _ReadOnlyMasterStub(self.contract, (item_a, item_big), code_map)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_exact_sku_extraction_rules_cp_and_nv(self) -> None:
        self.assertEqual(
            extract_exact_sku_code("CP", {"externalVendorSkuCode": " SKU-01 "}),
            (" SKU-01 ", "externalVendorSkuCode"),
        )
        self.assertEqual(
            extract_exact_sku_code("NV", {"optionManageCode": "OPT-1", "sellerProductCode": "SEL-1"}),
            ("OPT-1", "optionManageCode"),
        )
        self.assertEqual(
            extract_exact_sku_code("NV", {"optionManageCode": "", "sellerProductCode": "SEL-1"}),
            ("SEL-1", "sellerProductCode"),
        )
        self.assertEqual(
            extract_exact_sku_code("NV", {"optionManageCode": " ", "sellerProductCode": "SEL-1"}),
            (" ", "optionManageCode"),
        )

    def test_full_cp1_e2e_day_start_to_checklist_and_incremental(self) -> None:
        d16 = date(2026, 12, 16)

        def fake_cp_transport(req: Request) -> Response:
            return _json_response(
                {
                    "code": 200,
                    "data": [
                        {
                            "orderId": 9001,
                            "shipmentBoxId": 8101,
                            "status": "ACCEPT",
                            "orderedAt": "2026-12-16T00:10:00Z",
                            "customPromo": "VIP_WINTER",
                            "orderItems": [
                                {
                                    "sequenceNo": 1,
                                    "shippingCount": 4,
                                    "cancelCount": 1,  # partial cancel -> effective 3 sets = 6 packs!
                                    "externalVendorSkuCode": "SKU-COFFEE-2P",
                                }
                            ],
                        },
                        {
                            "orderId": 9002,
                            "shipmentBoxId": 8102,
                            "status": "ACCEPT",
                            "orderedAt": "2026-12-16T00:15:00Z",
                            "orderItems": [
                                {
                                    "sequenceNo": 1,
                                    "shippingCount": 1,
                                    "externalVendorSkuCode": "sku-coffee-2p",  # case mismatch -> HELD
                                }
                            ],
                        },
                        {
                            "orderId": 9003,
                            "shipmentBoxId": 8103,
                            "status": "ACCEPT",
                            "orderedAt": "2026-12-16T00:20:00Z",
                            "orderItems": [
                                {
                                    "sequenceNo": 1,
                                    "shippingCount": 1,
                                    "externalVendorSkuCode": "SKU-OVERSIZE",  # >170cm -> HELD
                                }
                            ],
                        },
                    ],
                    "nextToken": "",
                }
            )

        cp_reader = CoupangReads("CP01", "A00012345", fake_cp_transport)
        sync_cp = self.sync.day_start(
            "CP01", d16, stream_name="CP_ACCEPT", reader_fn=lambda: cp_reader.orders(d16, d16, "ACCEPT")
        )
        self.assertEqual(sync_cp.status, "SUCCESS")

        nv_req = Request("NV01", "NV_DETAILS", "POST", "https://synthetic.local/nv")
        nv_rr = ReadResult(
            attempts=(
                Attempt(
                    nv_req,
                    _json_response(
                        {
                            "data": [
                                {
                                    "orderId": "NV-5001",
                                    "productOrderId": "NVPO-5001",
                                    "status": "PAYED",
                                    "optionManageCode": "",
                                    "sellerProductCode": "SKU-COFFEE-2P",
                                    "quantity": 2,
                                }
                            ]
                        }
                    ),
                ),
            ),
            sources=(),
            issues=(),
            terminal=True,
        )
        sync_nv = self.sync.day_start("NV01", d16, stream_name="NV_DETAILS", reader_fn=lambda: nv_rr)
        self.assertEqual(sync_nv.status, "SUCCESS")

        cp_orders = self.store.extract_orders_readonly(account_id=self.cp01.account_id)
        nv_orders = self.store.extract_orders_readonly(account_id=self.nv01.account_id)

        cp_planned = plan_deliveries_for_orders(
            account_code="CP01",
            channel_prefix="CP",
            orders=cp_orders,
            master_repo=self.repo,
            contract_id=self.contract.contract_id,
        )
        nv_planned = plan_deliveries_for_orders(
            account_code="NV01",
            channel_prefix="NV",
            orders=nv_orders,
            master_repo=self.repo,
            contract_id=self.contract.contract_id,
        )

        by_key = {p.delivery_key: p for p in cp_planned + nv_planned}
        self.assertEqual(by_key["8101"].status, "PLANNED")
        self.assertEqual(by_key["8101"].plan.box_count, 2)  # 1x4팩 완박스 + 1x2팩 잔량
        self.assertEqual(by_key["8102"].status, "HELD")
        self.assertIn("sku-coffee-2p", by_key["8102"].issues[0].guidance_ko)
        self.assertEqual(by_key["8103"].status, "HELD")
        self.assertEqual(by_key["8103"].hold_reason, "SIZE_LIMIT_EXCEEDED")
        self.assertEqual(by_key["NVPO-5001"].status, "PLANNED")
        self.assertEqual(by_key["NVPO-5001"].plan.box_count, 1)  # 1x4팩 완박스

        doc = build_checklist(
            cp_planned + nv_planned,
            title="2026-12-16 출고 포장 체크리스트",
            mode="DAILY_CUMULATIVE",
            failed_or_missing_accounts=["CP02"],
        )
        self.assertEqual(doc.total_boxes, 3)
        self.assertEqual(len(doc.held_deliveries), 2)
        rendered = render_checklist_text(doc)
        self.assertIn("미조회/실패 계정: CP02", rendered)
        self.assertIn("커피원두 4팩 완박스 [완박스] — 2박스", rendered)
        self.assertIn("[계정별: CP01]", rendered)
        self.assertIn("[계정별: NV01]", rendered)

        inc_doc = build_checklist(
            cp_planned + nv_planned,
            title="2026-12-16 Q02 추가분",
            mode="INCREMENTAL",
            prior_delivery_keys=frozenset({"8101", "8102", "8103", "NVPO-5001"}),
        )
        self.assertEqual(inc_doc.total_boxes, 0)
        self.assertEqual(inc_doc.planned_delivery_count, 0)


if __name__ == "__main__":
    unittest.main()
