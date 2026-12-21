"""IN-F01/B2b acceptance; disposable V2 only, no external effects."""
from dataclasses import replace
import json
import shutil
import unittest
from logistics_core import _persistent_runtime as pr
from logistics_core.database import DbState
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox
import test_data04_persistent_runtime as fixture
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs

class ContinuityTests(unittest.TestCase):
    args=fixture.PersistentRuntimeTests.args
    seed=fixture.PersistentRuntimeTests.seed
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(3,10,5))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
        self.seed()
    def query(self,r,key,expected,observed,start,execution=None):
        if execution is None:
            _,execution=begin(r,WorkKind.Q,'CMD_BEGIN_'+key)
        return good(r.execute('finish_query','CMD_QUERY_'+key,execution,'EVIDENCE_QUERY',len(observed),batch=QueryBatch(start,start+1,tuple(expected),tuple(observed))))
    def start(self,r,key,kind,items,q):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        return r.execute('start_close','CMD_'+key,'NV01',DAY,kind,tuple(targets[i] for i in items),q['after']['attempts'][-1][0],'EVIDENCE_START')
    def reject(self,result,error):
        self.assertEqual(result.state,DbState.NOT_APPLIED,result)
        self.assertTrue(result.nonapply_confirmed,result)
        self.assertEqual(result.error,error)
    def close_one(self,r,started,q,o,key,offset=0):
        target=next(s[1] for s in started['after']['order_domain']['shipments'] if s[2]==o.item_key)
        work=started['work']; ex=started['after']['attempts'][-1][0]
        boxes=tuple(MockBox('NV01',work,1,target,i,f'{offset+i:010d}') for i in range(1,4))
        return good(r.execute('finish_close_cycle','CMD_'+key,ex,'EVIDENCE_CLOSE',mock_boxes=boxes,resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)}},coverage_execution=q['after']['attempts'][-1][0]))
    def test_cohort_complete_individual_p_and_final_bound(self):
        a,b=obs('A'),obs('B')
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,'AB',('A','B'),(a,b),0)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            domain=q['after']['order_domain']
            self.assertEqual([(s[3],json.loads(s[5])['plan']['box_count']) for s in domain['shipments']],[('OPEN',3)]*2)
            self.reject(self.start(r,'OVER_F',WorkKind.F,('A','B'),q),'ORDER_FREEZE_PLAN_HELD')
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
            p=good(self.start(r,'P',WorkKind.P,('A',),q)); self.close_one(r,p,q,a,'DONE_P')
            f=good(self.start(r,'F',WorkKind.F,('B',),q)); done=self.close_one(r,f,q,b,'DONE_F',10)
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_QUERY_AB')),q)
            self.assertEqual(good(r.history('CMD_DONE_F')),done)
    def test_partial_query_independent_pause_resume_and_close(self):
        a=obs('A')
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,'PARTIAL',('A','B'),(a,),0)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            self.reject(self.start(r,'NO_F',WorkKind.F,('A',),q),'ORDER_CURRENT_FACTS_UNCONFIRMED')
            p=good(self.start(r,'P',WorkKind.P,('A',),q))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
        with pr._open_workflow(self.ref) as r:
            resumed=good(r.execute('resume','CMD_RESUME',p['work']))
            done=self.close_one(r,resumed,q,a,'DONE_P')
            self.assertEqual(done['after']['session'][0][3],'OPEN')
            self.assertFalse(good(r.order_view('NV02'))['shipments'])
            self.assertEqual(good(r.history('CMD_QUERY_PARTIAL')),q)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_DONE_P')),done)
    def test_selected_missing_blocks_resume(self):
        a,b=obs('A'),obs('B')
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,'PARTIAL',('A','B'),(a,),0)
            p=good(self.start(r,'P',WorkKind.P,('A',),q))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            retry=good(r.execute('resume','CMD_Q_RESUME',q['work']))
            new=self.query(r,'RETRY',('A','B'),(b,),0,retry['after']['attempts'][-1][0])
            self.assertEqual(new['after']['work'][0][6],'PARTIAL')
            self.reject(r.execute('resume','CMD_P_RESUME',p['work']),'QUERY_REQUIRES_RESUME')
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_QUERY_RETRY')),new)
    def test_cohort_mixed_local_hold_and_missing_remain_distinct(self):
        a,b,c=obs('A'),obs('B'),obs('C',code='UNMAPPED')
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,'MIX',('A','B','C'),(a,b,c),0)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            detail=json.loads(q['after']['order_domain']['order_coverage'][-1][7])
            self.assertEqual(detail['outcomes'],{'A':'PLANNED','B':'PLANNED','C':'LOCAL_HOLD'})
            q2=self.query(r,'MISSING',('A','B','C'),(a,c),1)
            self.assertEqual(q2['after']['work'][0][6],'PARTIAL')
            self.assertEqual(json.loads(q2['after']['order_domain']['order_coverage'][-1][7])['outcomes']['B'],'MISSING')
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])

    def _selected_unsafe(self, observed):
        a=obs('A')
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,'PARTIAL',('A','B'),(a,),0)
            p=good(self.start(r,'P',WorkKind.P,('A',),q))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            retry=good(r.execute('resume','CMD_Q_RESUME',q['work']))
            q2=self.query(r,'UNSAFE',('A','B'),(observed,),0,retry['after']['attempts'][-1][0])
            self.assertEqual(q2['after']['work'][0][6],'PARTIAL')
            self.reject(r.execute('resume','CMD_P_RESUME',p['work']),'QUERY_REQUIRES_RESUME')
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
            self.assertFalse(r._guard.failed)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_QUERY_UNSAFE')),q2)

    def test_selected_conflict_blocks_resume(self):
        self._selected_unsafe(replace(obs('A'),response_ref='RESPONSE_CONFLICT',initial_quantity=11,remaining_quantity=11))

    def test_selected_external_effect_blocks_resume(self):
        self._selected_unsafe(replace(obs('A'),response_ref='RESPONSE_EXTERNAL',version=2,status='SHIPPED'))
