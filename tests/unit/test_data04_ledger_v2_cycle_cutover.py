"""Fresh V2 command cutover; actual owner, no migration or external effect."""
import shutil
import unittest
from dataclasses import replace
from logistics_core import _persistent_runtime as pr
from logistics_core.database import DbState
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox
from test_data04_persistent_runtime import begin, good, DAY
import test_data04_persistent_runtime as fixture
from test_order_resolution import obs

class CycleCutoverTests(unittest.TestCase):
    args=fixture.PersistentRuntimeTests.args
    seed=fixture.PersistentRuntimeTests.seed
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(2,20,6))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0; self.seed()
    def deny(self,r,name,*a,**kw):
        before={p:p.read_bytes() for p in self.ref.path.rglob('*') if p.is_file()}
        result=r.execute(name,*a,**kw)
        self.assertEqual((result.state,result.error,result.nonapply_confirmed),(DbState.NOT_APPLIED,'ORDER_CYCLE_COMMAND_REQUIRED',True))
        self.assertEqual({p:p.read_bytes() for p in self.ref.path.rglob('*') if p.is_file()},before)
        self.assertFalse(r._guard.failed)
        self.assertIsNone(r._guard.fence.record['pending_intent'])
        self.assertIsNone(r._guard.rows['workflow_dispatches'].get((a[0],)))
    def test_legacy_new_entry_and_finish_cannot_bypass(self):
        a,b=obs('A'),obs('B')
        with pr._open_workflow(self.ref) as r:
            _,q=begin(r,WorkKind.Q,'CMD_Q')
            batch=QueryBatch(0,1,('A','B'),(a,b))
            first=good(r.execute('finish_query','CMD_QUERY',q,'EVIDENCE_QUERY',2,batch=batch))
            self.assertEqual(r._guard.fence.record['last_terminal']['terminal_reference']['action'],'FINISH_QUERY_CYCLE')
            dup=r.execute('finish_query_cycle','CMD_QUERY',q,'EVIDENCE_QUERY',2,batch=batch)
            self.assertTrue(dup.existing and dup.observation_only); self.assertEqual(good(dup),first)
            self.deny(r,'begin','CMD_OLD_P','NV01',DAY,WorkKind.P)
            self.deny(r,'begin','CMD_OLD_F','NV01',DAY,WorkKind.F)
            t={s[2]:s[1] for s in first['after']['order_domain']['shipments']}
            p=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.F,tuple(t.values()),q,'EVIDENCE_START'))
            e=p['after']['attempts'][-1][0]; w=p['work']
            self.deny(r,'freeze','CMD_OLD_FREEZE',e,(t['A'],),'EVIDENCE_FREEZE')
            self.deny(r,'revise','CMD_OLD_REVISE',e,1,{t['A']:'HELD',t['B']:'ELIGIBLE'},'EVIDENCE_REVISE')
            self.deny(r,'finish_close','CMD_OLD_END',e,'EVIDENCE_CLOSE',mock_boxes=())
            good(r.execute('pause','CMD_PAUSE',e,'EVIDENCE_PAUSE'))
            _,q2=begin(r,WorkKind.Q,'CMD_Q2')
            cancelled=replace(a,response_ref='CANCEL',version=2,status='CANCELLED',remaining_quantity=0)
            latest=good(r.execute('finish_query','CMD_QUERY2',q2,'EVIDENCE_QUERY',2,batch=QueryBatch(1,2,('A','B'),(cancelled,b))))
            self.assertEqual(latest['after']['work'][0][6],'SUCCEEDED')
            e=good(r.execute('resume','CMD_RESUME',w))['after']['attempts'][-1][0]
            boxes=tuple(MockBox('NV01',w,1,t['B'],i,f'{i:010d}') for i in range(1,4))
            done=good(r.execute('finish_close_cycle','CMD_END',e,'EVIDENCE_CLOSE',mock_boxes=boxes,resolutions={t['A']:{'disposition':'EXCLUDED','occurrence':list(cancelled.occurrence)},t['B']:{'disposition':'MOCK_COMPLETED','occurrence':list(b.occurrence)}},coverage_execution=q2))
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            self.assertEqual({s[2]:s[3] for s in done['after']['order_domain']['shipments']},{'A':'EXCLUDED','B':'MOCK_COMPLETED'})
            self.assertEqual(len(done['after']['order_domain']['mock_box_tracking']),3)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_END')),done)
            self.assertEqual(good(r.history('CMD_QUERY')),first)
