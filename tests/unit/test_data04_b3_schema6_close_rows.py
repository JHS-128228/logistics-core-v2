"""Schema6 candidate freeze and shared mock matching; no managed authority."""
import json
import unittest
from dataclasses import replace

import test_data04_b3_schema6_grouped_rows as fixtures
from test_data04_b3_schema6_physical import B, OLD
from test_order_resolution import newer
from logistics_core import order_workflow as flow
from logistics_core._db_boundary import BoundaryError


class GroupedCloseRowsTests(unittest.TestCase):
    setUp = fixtures.GroupedRowsTests.setUp
    args = fixtures.GroupedRowsTests.args
    good = fixtures.GroupedRowsTests.good
    line = fixtures.GroupedRowsTests.line
    group = fixtures.GroupedRowsTests.group
    apply = fixtures.GroupedRowsTests.apply
    state = fixtures.GroupedRowsTests.state
    quantities = fixtures.GroupedRowsTests.quantities

    def run_fixture(self, keys, kind='P'):
        day='2026-12-04'; session='CP01-20261204'; work=session+'-'+kind+'01'
        self.con.execute('INSERT INTO business_days VALUES (?)',(day,))
        self.con.execute("INSERT INTO work_sessions VALUES (?,?,?,'OPEN','SYN',NULL)",(session,'CP01',day))
        self.con.execute("INSERT INTO work_executions VALUES (?,?,?,?,1,?,'RUNNING',NULL)",(work,'CP01',day,kind,session))
        self.con.execute("INSERT INTO close_runs VALUES (?,?,1,'IN_PROGRESS','SYN',NULL)",(work,session))
        scope={flow._target('CP01',k):'ELIGIBLE' for k in keys}
        self.con.execute('INSERT INTO run_scope_revisions VALUES (?,1,?,?)',(work,json.dumps(scope),'SYN'))
        return work,scope

    def freeze(self, work, scope):
        flow.freeze_orders(self.sql,self.config,'CP01',work,scope,binding=B)

    def complete(self, work, boxes, keys):
        flow._complete_schema6_mock_rows(self.sql,self.config,'CP01',work,'EVIDENCE_SYN',boxes,
                                        tuple(flow._target('CP01',k) for k in keys),binding=B)

    def boxes(self, work, key, *numbers):
        return tuple(flow.MockBox('CP01',work,1,flow._target('CP01',key),i,n) for i,n in enumerate(numbers,1))

    def test_p_shared_matching_numeric_max_and_multiple_lines(self):
        self.apply((self.line('A',4),self.line('B',4)),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        self.assertEqual(self.state('D')[0],'FROZEN')
        self.complete(work,self.boxes(work,'D','9999999999','000000000010'),('D',))
        self.assertEqual(self.state('D')[0],'MOCK_COMPLETED')
        self.assertEqual(self.quantities('D'),[('A',4),('B',4)])
        self.assertEqual(self.con.execute('SELECT representative FROM shipments').fetchone()[0],'9999999999')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone()[0],2)
        self.assertEqual(self.con.execute('SELECT state FROM work_sessions').fetchone()[0],'OPEN')
        self.assertEqual(self.con.execute('SELECT state FROM close_runs').fetchone()[0],'IN_PROGRESS')
        with self.assertRaises(BoundaryError): self.complete(work,self.boxes(work,'D','9999999999','000000000010'),('D',))

    def test_f_same_row_path_and_held_sibling_not_blocking(self):
        a,b,c=(self.line('A'),self.line('B'),self.line('C'))
        g,h=self.group('D','A','B'),self.group('E','C')
        self.apply((a,b,c),(g,h)); work,scope=self.run_fixture(('D','E'),'F'); self.freeze(work,scope)
        self.apply((a,newer(b,status='CANCELLED',remaining_quantity=0),c),(g,h))
        self.assertEqual(self.state('D')[0],'FROZEN_HELD')
        self.complete(work,self.boxes(work,'E','000000000001'),('E',))
        self.assertEqual(self.state('E')[0],'MOCK_COMPLETED')
        self.assertEqual(self.state('D')[0],'FROZEN_HELD')
        self.assertEqual(self.con.execute('SELECT state FROM work_sessions').fetchone()[0],'OPEN')
        self.assertEqual(self.con.execute('SELECT state FROM close_runs').fetchone()[0],'IN_PROGRESS')

    def test_zero_line_kept_in_plan(self):
        a,b=self.line('A',4),self.line('B',4); g=self.group('D','A','B')
        self.apply((a,b),(g,)); self.apply((a,newer(b,status='CANCELLED',remaining_quantity=0,code=None)),(g,))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        self.complete(work,self.boxes(work,'D','000000000001'),('D',))
        self.assertEqual(self.quantities('D'),[('A',4),('B',0)])

    def test_bad_box_match_no_row_mutation(self):
        self.apply((self.line('A',4),self.line('B',4)),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        before=flow.projection(self.sql,'CP01',schema_version=6)
        for boxes in (self.boxes(work,'D','000000000001'),self.boxes(work,'D','000000000001','000000000001'),
                      tuple(replace(x,scope_revision=2) for x in self.boxes(work,'D','000000000001','000000000002'))):
            with self.subTest(boxes=boxes),self.assertRaises((BoundaryError,ValueError)):
                self.complete(work,boxes,('D',))
            self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_quantity_tamper_detected_before_freeze(self):
        self.apply((self.line('A'),self.line('B')),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.con.execute("UPDATE shipment_items SET quantity=3 WHERE item_key='A'")
        with self.assertRaises(BoundaryError): self.freeze(work,scope)
        self.assertEqual(self.state('D')[0],'OPEN')

    def test_missing_member_detected_before_close(self):
        self.apply((self.line('A'),self.line('B')),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        self.con.execute("DELETE FROM shipment_items WHERE item_key='B'")
        with self.assertRaises(BoundaryError): self.complete(work,self.boxes(work,'D','000000000001'),('D',))
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone()[0],0)

    def test_cross_schema_and_scope_rejected(self):
        self.apply((self.line('A'),self.line('B')),(self.group('D','A'),self.group('E','B')))
        work,scope=self.run_fixture(('D',))
        with self.assertRaises(BoundaryError): flow.freeze_orders(self.sql,self.config,'CP01',work,scope,binding=OLD)
        with self.assertRaises(BoundaryError): self.freeze(work,{flow._target('CP01','E'):'ELIGIBLE'})
        self.freeze(work,scope)
        with self.assertRaises(BoundaryError): self.complete(work,self.boxes(work,'E','000000000001'),('E',))
        self.assertEqual(self.state('E')[0],'OPEN')

    def test_candidate_transaction_rollback(self):
        self.apply((self.line('A'),self.line('B')),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        before=flow.projection(self.sql,'CP01',schema_version=6)
        self.con.execute('SAVEPOINT mock_close')
        self.complete(work,self.boxes(work,'D','000000000001'),('D',))
        self.con.execute('ROLLBACK TO mock_close'); self.con.execute('RELEASE mock_close')
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_unrelated_master_revision_allows_frozen_plan(self):
        self.apply((self.line('A'),self.line('B')),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        frozen=self.state('D')[2]
        self.good(self.master.register_item(item_name='OTHER SYN',base_unit='팩',manufacturer_box_qty=3,**self.args()))
        self.complete(work,self.boxes(work,'D','000000000001'),('D',))
        self.assertEqual(self.state('D')[2],frozen)

    def test_related_master_change_not_dispatched(self):
        from logistics_core.product_master import ManagementEdit
        self.apply((self.line('A'),self.line('B')),(self.group('D','A','B'),))
        work,scope=self.run_fixture(('D',)); self.freeze(work,scope)
        view=self.good(self.repo.read_management((('physical_items',(self.item,)),)))
        edit=ManagementEdit('physical_items',(self.item,),view.rows[0].row_version,(('manufacturer_box_qty',2),))
        self.good(self.master.edit(origin=view.origin,edits=(edit,),**self.args()))
        before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaisesRegex(BoundaryError,'FROZEN_MASTER_CHANGED'):
            self.complete(work,self.boxes(work,'D','000000000001'),('D',))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_global_numeric_tracking_reuse_rejected_other_delivery(self):
        self.apply((self.line('A'),self.line('B')),(self.group('D','A'),self.group('E','B')))
        work,scope=self.run_fixture(('D','E')); self.freeze(work,scope)
        self.complete(work,self.boxes(work,'D','0000000001'),('D',))
        before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaisesRegex(BoundaryError,'TRACKING_ALREADY_USED'):
            self.complete(work,self.boxes(work,'E','000000000001'),('E',))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.complete(work,self.boxes(work,'E','000000000002'),('E',))
        self.assertEqual(self.state('E')[0],'MOCK_COMPLETED')

if __name__=='__main__': unittest.main()
