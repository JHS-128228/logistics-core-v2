"""CP6 Readiness Verification Suite:
- Full CP1->CP5 End-to-End Synthetic Lifecycle
- CLI Smoke Tests (report, extract, backup)
- 5,000-Order Scale Performance & DB/WAL Size Measurement (O12, Linux Synthetic)
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from urllib.request import urlopen

from logistics_core.channel_reads import Attempt, CoupangReads, ReadResult, Request, Response
from logistics_core.identifiers import WorkKind
from logistics_core.practical_core.close_service import ConfirmAttemptResult
from logistics_core.practical_core import (
    ChannelSyncService,
    CloseService,
    IdentifierAllocator,
    InvoiceRegisterAttemptResult,
    InvoiceService,
    OperationsDB,
    OrderDocumentStore,
    StaffAppServer,
    WorkLogger,
    backup_operations_db,
    build_checklist,
    build_operational_report,
    export_hanjin_csv,
    plan_deliveries_for_orders,
    stage_restore_candidate,
)
from logistics_core.practical_core.cli import main as cli_main, run_scale_benchmark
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
            identity="synthetic-master-v1",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


class TestPracticalCoreCP6Readiness(unittest.TestCase):
    def test_full_cp1_to_cp5_lifecycle_and_cli_smoke(self) -> None:
        """Full synthetic E2E: Day Start -> Q -> Plan -> Checklist -> P -> Hanjin CSV -> Import -> Register -> Backup -> Report -> UI -> CLI."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db_path = tdir / "LogisticsOperations.db"
            db = OperationsDB(db_path)
            alloc = IdentifierAllocator(db)
            store = OrderDocumentStore(db)
            logger = WorkLogger()
            sync = ChannelSyncService(db, alloc, store, logger)
            close = CloseService(db, alloc, logger)
            inv = InvoiceService(db, alloc, logger)

            alloc.register_channel("CP", "Coupang")
            cp01 = alloc.register_account("CP", "쿠팡 본점")
            work_date = date(2026, 12, 16)

            # 1) CP1: Day Start via CoupangReads
            payload = {
                "code": 200,
                "nextToken": "",
                "data": [
                    {
                        "orderId": 90001,
                        "shipmentBoxId": 70001,
                        "status": "ACCEPT",
                        "orderedAt": "2026-12-16T00:10:00Z",
                        "receiverName": "최종검증",
                        "receiverSafeNumber": "0502-8888-9999",
                        "receiverPostCode": "50612",
                        "receiverAddress": "경남 양산시 강서동",
                        "orderItems": [{"sequenceNo": 1, "externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 6}],
                    }
                ]
            }
            resp = Response(
                status=200,
                body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                received_at=datetime(2026, 12, 16, 1, 0, 0, tzinfo=timezone.utc),
            )
            reader = CoupangReads(cp01.account_code, "A00012345", lambda _req: resp)
            sync_out = sync.day_start(
                cp01.account_code,
                work_date,
                stream_name="CP_ACCEPT",
                reader_fn=lambda: reader.orders(work_date, work_date, "ACCEPT"),
            )
            self.assertEqual(sync_out.status, "SUCCESS", f"logs={logger.entries}")
            self.assertEqual(sync_out.orders_inserted, 1)

            # 2) CP1-c/d: Exact mapping + packing + checklist
            contract = FreightContract(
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
            master = _ReadOnlyMasterStub(
                contract,
                (item_a,),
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
            with db.read_connection() as conn:
                order_rows = [
                    {"external_order_id": str(r["external_order_id"]), "doc": json.loads(r["latest_doc_json"])}
                    for r in conn.execute("SELECT external_order_id, latest_doc_json FROM orders").fetchall()
                ]
            planned = plan_deliveries_for_orders(
                account_code=cp01.account_code, channel_prefix="CP", orders=order_rows, master_repo=master, contract_id=1
            )
            chk = build_checklist(planned, title="CP6 E2E 체크리스트", mode="DAILY_CUMULATIVE")
            self.assertEqual(chk.total_boxes, 2)

            # 3) CP2: F close + Hanjin CSV export
            close_res = close.execute_close(cp01.account_code, work_date, WorkKind.F, planned, confirm_fn=lambda _dk, _p: ConfirmAttemptResult("CONFIRMED"))
            assert close_res.run is not None
            self.assertTrue(close_res.session_closed)
            hanjin_csv = tdir / "hanjin.csv"
            exp_res = export_hanjin_csv(db, close_res.run.run_id, hanjin_csv)
            self.assertEqual(exp_res.status, "PUBLISHED")
            self.assertEqual(exp_res.row_count, 2)

            # 4) CP3: Hanjin import + representative tracking + batch register
            imp = inv.import_hanjin_results(
                close_res.run.run_id,
                [
                    {"run_id": close_res.run.run_id, "revision_no": 1, "delivery_key": "70001", "box_seq": 1, "tracking_no": "450000001001"},
                    {"run_id": close_res.run.run_id, "revision_no": 1, "delivery_key": "70001", "box_seq": 2, "tracking_no": "450000009999"},
                ],
            )
            self.assertEqual(imp.status, "IMPORTED")
            reg = inv.register_invoices_for_run(
                cp01.account_code,
                work_date,
                close_res.run.run_id,
                register_fn=lambda _dk, _rt, _p: InvoiceRegisterAttemptResult("REGISTERED"),
            )
            self.assertEqual(reg.status, "SUCCESS")

            # 5) CP4: Verified online backup & inactive restore candidate
            bkp = backup_operations_db(db_path, tdir / "backups")
            self.assertEqual(bkp.status, "VALID_BACKUP")
            assert bkp.backup_path is not None and bkp.manifest_path is not None
            cand = stage_restore_candidate(bkp.backup_path, bkp.manifest_path, tdir / "staging")
            self.assertEqual(cand.status, "INACTIVE_CANDIDATE_VERIFIED")

            # 6) CP5 + CLI smoke: report, extract, backup, staff UI
            rep = build_operational_report(db, account_code=cp01.account_code)
            self.assertEqual(rep.shipped_deliveries, 1)
            self.assertEqual(rep.shipped_box_count, 2)
            self.assertEqual(rep.shipped_item_quantities, {10: 6})

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["report", "--db", str(db_path), "--account", cp01.account_code])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["shipped_box_count"], 2)

            cli_csv = tdir / "cli_extract.csv"
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli_main(["extract", "--db", str(db_path), "--fields", "receiverName,status", "--out", str(cli_csv)])
            self.assertEqual(rc2, 0)
            self.assertTrue(cli_csv.exists())

            server = StaffAppServer(db, logger, host="127.0.0.1", port=0)
            base = server.start_background()
            try:
                ov = json.loads(urlopen(f"{base}/api/overview").read().decode("utf-8"))
                self.assertEqual(ov["report"]["shipped_deliveries"], 1)
            finally:
                server.stop()

    def test_scale_5000_orders_benchmark(self) -> None:
        """O12: Measure 5,000 synthetic orders upsert timing and post-checkpoint DB/WAL size."""
        stats = run_scale_benchmark(5000)
        print(
            f"\n[CP6 5,000 orders Linux synthetic] elapsed={stats['elapsed_sec']}s "
            f"({stats['orders_per_sec']} orders/s) | "
            f"before_ckpt(db={stats['before_ckpt_db_bytes']:,}B, wal={stats['before_ckpt_wal_bytes']:,}B) | "
            f"after_ckpt(db={stats['after_ckpt_db_bytes']:,}B, wal={stats['after_ckpt_wal_bytes']:,}B)"
        )
        self.assertEqual(stats["order_count"], 5000)
        self.assertEqual(stats["after_ckpt_wal_bytes"], 0)
        self.assertLess(stats["elapsed_sec"], 15.0)
        self.assertLess(stats["after_ckpt_db_bytes"], 10 * 1024 * 1024)  # < 10 MB for 5,000 orders!


if __name__ == "__main__":
    unittest.main()
