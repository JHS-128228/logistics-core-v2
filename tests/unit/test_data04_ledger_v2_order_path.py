"""Private V2 managed owner, real MASTER and existing OrderConfig workflow."""
import os
import json
import sqlite3
import unittest
from contextlib import contextmanager, closing
from datetime import date
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_fence as pf, _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.order_workflow import QueryBatch, MockBox
from logistics_core.identifiers import WorkKind
from logistics_core.product_master import ProductMasterRepository
from test_order_resolution import obs
import test_data04_ledger_v2_managed_work as fixture


def good(result):
    if not result.ok:
        raise AssertionError(result)
    return result.value


class LedgerOrderPathTests(unittest.TestCase):
    setUp = fixture.ManagedWorkTests.setUp
    owner = fixture.ManagedWorkTests.owner

    def seed(self):
        # Fixture-only construction using the existing real guarded MASTER
        # transactions. No product V2 management entry or migration.
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'MASTER')) as inv:
            owner=pr._attach_master(inv); fence=pf._Fence(inv,inv.binding)
            owner._persistent_write_guard=pr._MasterWriteGuard(owner,fence)
            def args(n): return dict(change_id=f'SEED-{n}',actor_ref='TEST',reason='SYNTHETIC')
            item=good(owner.register_item(item_name='SYN ITEM',base_unit='팩',manufacturer_box_qty=4,**args(1))).entity_id
            good(owner.register_product(product_name='SYN SALE',code='SYN-ONE',components=((item,1),),**args(2)))
            good(owner.register_contract(carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('S',600),('C',1200),('E',1600)),**args(3)))

    def advance_master(self):
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'MASTER')) as inv:
            owner=pr._attach_master(inv); fence=pf._Fence(inv,inv.binding)
            owner._persistent_write_guard=pr._MasterWriteGuard(owner,fence)
            good(owner.register_item(item_name='OTHER SYN ITEM',base_unit='팩',manufacturer_box_qty=2,
                                     change_id='SEED-4',actor_ref='TEST',reason='SYNTHETIC'))

    @contextmanager
    def runtime(self):
        with self.owner() as (o,s):
            o._bind_order_config()
            r=object.__new__(WorkflowRuntime)
            r._store=s; r._gate=s._gate; r._closed=r._cleaned=r._quarantine=False
            r._owner_pid=os.getpid()
            yield o,s,r

    def begin(self,r,kind,key,account='NV01'):
        b=good(r.execute('begin',key,account,date(2026,12,4),kind))
        return b['work'],b['after']['attempts'][-1][0]

    def query(self,r,e,key,item,start,account='NV01'):
        o=obs(item,account=account)
        return good(r.execute('finish_query',key,e,'EVIDENCE_QUERY',1,batch=QueryBatch(start,start+1,(item,),(o,))))

    def close(self,r,kind,key,item,start):
        from cycle_helpers import close
        return close(r,kind,key,item,start,day=date(2026,12,4))

    def test_actual_order_query_partial_final_and_history(self):
        self.seed()
        with self.runtime() as (o,s,r):
            _,e=self.begin(r,WorkKind.Q,'CMD_Q1')
            first=self.query(r,e,'CMD_QUERY1','A',0)
            view=good(r.order_view('NV01'))
            self.assertEqual([row[3] for row in view['shipments']],['OPEN'])
            self.assertEqual(view['shipment_items'][0][3],10)
            self.assertEqual(good(r.history('CMD_QUERY1')),first)
            self.close(r,WorkKind.P,'CMD_PART','A',0)
            old_revision=json.loads(view['shipments'][0][5])['master']['revision_id']
            self.advance_master()
            self.assertEqual(good(r.history('CMD_QUERY1')),first)
            _,e=self.begin(r,WorkKind.Q,'CMD_Q2')
            self.query(r,e,'CMD_QUERY2','B',1)
            final=self.close(r,WorkKind.F,'CMD_FINAL','B',10)
            view=good(r.order_view('NV01'))
            self.assertEqual([row[3] for row in view['shipments']],['MOCK_COMPLETED']*2)
            self.assertEqual(len(view['mock_box_tracking']),6)
            revisions={row[2]:json.loads(row[5])['master']['revision_id'] for row in view['shipments']}
            self.assertEqual(revisions['A'],old_revision)
            self.assertGreater(revisions['B'],old_revision)
            self.assertEqual(final['after']['session'][0][3],'CLOSED')
            self.assertEqual(good(r.history('CMD_FINAL_FINISH')),final)
            self.assertEqual(good(r.order_view('NV02'))['shipments'],[])
            self.assertFalse(o.failed)

    def test_repository_requires_exact_live_owner(self):
        self.seed()
        with self.assertRaises(BoundaryError): pr._PersistentReadRepository(self.ref)
        with self.runtime() as (o,s,r):
            repo=s._order_config.repository
            with self.assertRaises(BoundaryError): repo.read_codes(('SYN-ONE',),contract_id=1)
            with self.assertRaises(BoundaryError): repo.read_codes(('SYN-ONE',),contract_id=2)
            with self.assertRaises(BoundaryError): o._bind_order_config()
            with self.assertRaises(BoundaryError):
                with pr._hold_role(self.ref,'OPERATIONS'): pass
        with self.assertRaises(BoundaryError): repo.read_codes(('SYN-ONE',),contract_id=1)

    def test_master_read_failure_never_applies_query(self):
        self.seed()
        with self.runtime() as (o,s,r):
            _,e=self.begin(r,WorkKind.Q,'CMD_Q1')
            before=pb._read_file(self.path)
            def fail(*a,**kw): raise BoundaryError('SYNTHETIC_MASTER_READ_FAILURE')
            with patch.object(ProductMasterRepository,'read_codes',fail):
                obs1=obs('A')
                result=r.execute('finish_query','CMD_QUERY1',e,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('A',),(obs1,)))
            self.assertFalse(result.ok)
            self.assertTrue(o.failed)
            self.assertNotEqual(pb._read_file(self.path),before)
            self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RESERVE')
            with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True)) as con:
                self.assertEqual(con.execute('SELECT count(*) FROM shipments').fetchone(),(0,))
                self.assertEqual(con.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_QUERY1'").fetchone(),(0,))

    def test_d6_final_query_verifier_failure_rolls_back(self):
        from logistics_core import order_workflow
        self.seed()
        with self.runtime() as (o,s,r):
            _,e=self.begin(r,WorkKind.Q,'CMD_Q1')
            original=order_workflow.verify_query_evidence
            hits=[]
            def reject(sql,*a,**kw):
                original(sql,*a,**kw)
                hits.append(True)
                raise BoundaryError('SYNTHETIC_D6_FINAL_FAILURE')
            with patch.object(order_workflow,'verify_query_evidence',reject):
                ob=obs('A')
                result=r.execute('finish_query','CMD_QUERY1',e,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('A',),(ob,)))
            self.assertEqual(hits,[True]); self.assertFalse(result.ok); self.assertTrue(o.failed)
            with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True)) as con:
                self.assertEqual(con.execute('SELECT count(*) FROM shipments').fetchone(),(0,))
                self.assertEqual(con.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_QUERY1'").fetchone(),(0,))

    def test_second_account_order_is_isolated(self):
        self.seed()
        with self.runtime() as (o,s,r):
            _,e=self.begin(r,WorkKind.Q,'CMD_Q1')
            self.query(r,e,'CMD_QUERY1','A',0)
            before=good(r.order_view('NV01'))
            _,e=self.begin(r,WorkKind.Q,'CMD_Q2',account='NV02')
            self.query(r,e,'CMD_QUERY2','A',0,account='NV02')
            self.assertEqual(good(r.order_view('NV01')),before)
            other=good(r.order_view('NV02'))
            self.assertEqual(len(other['shipments']),1)
            self.assertEqual(other['shipments'][0][0],'NV02')
            self.assertEqual(other['shipment_items'][0][3],10)
