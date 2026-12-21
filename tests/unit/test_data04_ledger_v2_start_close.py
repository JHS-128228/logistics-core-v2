"""B1 acceptance: actual managed V2, no real dispatch or external API."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import json
import shutil
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr
from logistics_core.database import DbState
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox
import logistics_core.order_workflow as ow
import test_data04_persistent_runtime as fixture
from test_data04_persistent_runtime import begin, query, good, DAY
from test_order_resolution import obs


class StartCloseTests(unittest.TestCase):
    args=fixture.PersistentRuntimeTests.args
    seed=fixture.PersistentRuntimeTests.seed
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(2,20,6))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
        self.seed()
    def targets(self,r):
        return {s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
    def add(self,r,key,items,start):
        _,e=begin(r,WorkKind.Q,'CMD_BEGIN_'+key)
        query(r,e,'CMD_QUERY_'+key,items,start)
        return e
    def start(self,r,key,kind,targets,e):
        return r.execute('start_close',key,'NV01',DAY,kind,tuple(targets),e,'EVIDENCE_START')
    def reject(self,result,error):
        self.assertEqual(result.state,DbState.NOT_APPLIED,result)
        self.assertEqual(result.error,error)
    def test_f_exact_cutoff_atomic_rejection_then_p(self):
        with pr._open_workflow(self.ref) as r:
            e1=self.add(r,'1',(obs('A'),),0)
            e2=self.add(r,'2',(obs('B'),),1)
            t=self.targets(r); before=good(r.order_view('NV01'))
            self.reject(self.start(r,'CMD_BAD_F',WorkKind.F,[t['B']],e2),'ORDER_SCOPE_CONFLICT')
            self.reject(self.start(r,'CMD_OLD_Q',WorkKind.P,[t['A']],e1),'ORDER_CURRENT_FACTS_UNCONFIRMED')
            self.assertEqual(good(r.order_view('NV01')),before)
            p=good(self.start(r,'CMD_P',WorkKind.P,[t['A']],e2))
            self.assertEqual(p['after']['work'][0][4],1)
            self.assertEqual(p['after']['run'][0][2],1)
            self.assertEqual(p['before']['work'],[])
            self.assertEqual(p['before']['run'],[])
            self.assertEqual({x[2]:x[3] for x in p['after']['order_domain']['shipments']},{'A':'FROZEN','B':'OPEN'})
            self.assertEqual(good(r.history('CMD_P')),p)
            duplicate=self.start(r,'CMD_P',WorkKind.P,[t['A']],e2)
            self.assertTrue(duplicate.existing); self.assertEqual(good(duplicate),p)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_P')),p)
    def test_accumulated_open_exceeds_batch_but_small_p_allowed(self):
        with pr._open_workflow(self.ref) as r:
            self.add(r,'1',(obs('A'),obs('B')),0)
            e=self.add(r,'2',(obs('C'),),1); t=self.targets(r)
            self.reject(self.start(r,'CMD_F',WorkKind.F,list(t.values()),e),'ORDER_SCOPE_LIMIT')
            p=good(self.start(r,'CMD_P',WorkKind.P,[t['A']],e))
            self.assertEqual(len(p['after']['revisions']),1)
    def test_partial_coverage_allows_independent_p_not_f(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q')
            good(r.execute('finish_query','CMD_Q_END',e,'EVIDENCE_Q',1,batch=QueryBatch(0,1,('A','B'),(obs('A'),))))
            t=self.targets(r)
            self.reject(self.start(r,'CMD_F',WorkKind.F,[t['A']],e),'ORDER_CURRENT_FACTS_UNCONFIRMED')
            p=good(self.start(r,'CMD_P',WorkKind.P,[t['A']],e))
            self.assertEqual(p['after']['run'][0][3],'IN_PROGRESS')
    def test_freeze_failure_rolls_back_work_and_run(self):
        from logistics_core._db_boundary import BoundaryError
        with pr._open_workflow(self.ref) as r:
            e=self.add(r,'1',(obs('A'),),0); t=self.targets(r)
            before=good(r.order_view('NV01'))
            real=ow.freeze_orders
            def reject_after_write(*args):
                real(*args)
                raise BoundaryError('ORDER_FREEZE_CONFLICT')
            with patch.object(ow,'freeze_orders',reject_after_write):
                self.reject(self.start(r,'CMD_FAIL',WorkKind.P,[t['A']],e),'ORDER_FREEZE_CONFLICT')
            self.assertEqual(good(r.order_view('NV01')),before)
            p=good(self.start(r,'CMD_OK',WorkKind.P,[t['A']],e))
            self.assertEqual(p['after']['work'][0][4],1)
            self.assertEqual(p['after']['run'][0][2],1)
    def test_zero_after_completed_partial(self):
        with pr._open_workflow(self.ref) as r:
            e=self.add(r,'1',(obs('A'),),0); t=self.targets(r)
            p=good(self.start(r,'CMD_P',WorkKind.P,[t['A']],e)); w=p['work']; x=p['after']['attempts'][0][0]
            good(r.execute('finish_close_cycle','CMD_END_P',x,'EVIDENCE_MOCK',mock_boxes=tuple(MockBox('NV01',w,1,t['A'],i,f'{i:010d}') for i in range(1,4)),resolutions={t['A']:{'disposition':'MOCK_COMPLETED','occurrence':list(obs('A').occurrence)}},coverage_execution=e))
            z=good(self.start(r,'CMD_F_ZERO',WorkKind.F,[],e))
            self.assertEqual(z['after']['session'][0][3],'CLOSED')
            self.assertEqual(z['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(z['after']['run'],[])
            self.assertEqual(z['before']['order_domain'],z['after']['order_domain'])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_F_ZERO')),z)
    def test_zero_local_hold_and_p_zero(self):
        with pr._open_workflow(self.ref) as r:
            e=self.add(r,'1',(obs('A',code='NOT_REGISTERED'),),0)
            p=good(self.start(r,'CMD_P_ZERO',WorkKind.P,[],e))
            self.assertEqual(p['after']['session'][0][3],'OPEN')
            self.assertEqual(p['after']['run'],[])
            f=good(self.start(r,'CMD_F_ZERO',WorkKind.F,[],e))
            self.assertEqual(f['after']['session'][0][3],'CLOSED')
            self.assertEqual(f['after']['order_domain']['shipments'][0][3],'HELD')
    def test_empty_subset_cannot_hide_eligible(self):
        with pr._open_workflow(self.ref) as r:
            e=self.add(r,'1',(obs('A'),),0); t=self.targets(r)
            for kind in (WorkKind.P,WorkKind.F):
                self.reject(self.start(r,'CMD_ZERO_'+kind.value,kind,[],e),'ORDER_SCOPE_CONFLICT')
            good(self.start(r,'CMD_P',WorkKind.P,[t['A']],e))

    def test_final_full_eligible_and_local_hold(self):
        with pr._open_workflow(self.ref) as r:
            self.add(r,'1',(obs('A'),obs('B',code='NOT-MAPPED')),0)
            e=self.add(r,'2',(obs('C'),),1); t=self.targets(r)
            f=good(self.start(r,'CMD_F',WorkKind.F,[t['C'],t['A']],e))
            self.assertEqual({x[2]:x[3] for x in f['after']['order_domain']['shipments']},
                             {'A':'FROZEN','B':'HELD','C':'FROZEN'})
            self.assertEqual(f['after']['session'][0][3],'OPEN')
            self.assertEqual(set(json.loads(f['after']['revisions'][0][2])),{t['A'],t['C']})
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_F')),f)

    def test_wire_and_historical_cutoff_reject_correlated_claims(self):
        from logistics_core._ledger_replay import _plan_for_work
        from logistics_core.operation_store import _canonical
        from logistics_core._db_boundary import BoundaryError
        with pr._open_workflow(self.ref) as r:
            e1=self.add(r,'1',(obs('A'),),0); e2=self.add(r,'2',(obs('B'),),1)
            t=self.targets(r); f=good(self.start(r,'CMD_F',WorkKind.F,list(t.values()),e2))
            plan={'action':'START_CLOSE','args':{'account':'NV01','day':DAY.isoformat(),'kind':'F',
                'targets':sorted(t.values()),'coverage_execution':e2,'evidence':'EVIDENCE_START',
                'config':r._runtime._store._order_config.intent}}
            self.assertEqual(_plan_for_work(_canonical(plan),f['work']),plan)
            ow.validate_transition(plan,f['before'],f['after'],f['work'],coverage_order=[e1,e2])
            bad=deepcopy(plan);bad['args']['coverage_execution']=e1
            with self.assertRaises(ValueError):
                ow.validate_transition(bad,f['before'],f['after'],f['work'],coverage_order=[e1,e2])
            bad=deepcopy(plan);bad['args']['coverage_execution']=e2.replace('NV01','NV02')
            with self.assertRaises(BoundaryError): _plan_for_work(_canonical(bad),f['work'])
            bad=deepcopy(f['after']);bad['attempts'][0][3]='SUCCEEDED'
            with self.assertRaises(ValueError): ow.validate_transition(plan,f['before'],bad,f['work'],coverage_order=[e1,e2])
            bad=deepcopy(f['after']);bad['order_domain']['shipments'][0][4]='PLANNED'
            with self.assertRaises(ValueError): ow.validate_transition(plan,f['before'],bad,f['work'],coverage_order=[e1,e2])
            bad=deepcopy(plan);bad['args']['targets']=bad['args']['targets'][:1]
            with self.assertRaises(ValueError): ow.validate_transition(bad,f['before'],f['after'],f['work'],coverage_order=[e1,e2])

    def test_old_occurrence_is_not_new_day_confirmation(self):
        # Focused cutoff unit check with a real query projection and an explicit
        # hypothetical later coverage. Actual C rollover is not implemented.
        from logistics_core._db_boundary import BoundaryError
        from logistics_core.identifiers import make_session_code,make_work_code,make_execution_code
        with pr._open_workflow(self.ref) as r:
            e=self.add(r,'1',(obs('A'),),0); t=self.targets(r)
            domain=json.loads(json.dumps(good(r.order_view('NV01'))))
            next_day=DAY+timedelta(days=1)
            new_e=make_execution_code(make_work_code(make_session_code('NV01',next_day),WorkKind.Q,1),1)
            coverage=list(domain['order_coverage'][0]);coverage[1]=new_e;coverage[2:5]=[1,2,2]
            domain['order_coverage'].append(coverage)
            with self.assertRaisesRegex(BoundaryError,'ORDER_CURRENT_FACTS_UNCONFIRMED'):
                ow._start_close_cutoff(domain,'NV01',next_day.isoformat(),'P',(t['A'],),new_e,[e,new_e])

    def test_box_limit_rejects_f_but_allows_independent_p(self):
        with pr._open_workflow(self.ref) as r:
            self.add(r,'1',(obs('A'),),0)
            e=self.add(r,'2',(obs('B',initial_quantity=18,remaining_quantity=18),),1)
            t=self.targets(r); before=good(r.order_view('NV01'))
            self.reject(self.start(r,'CMD_F',WorkKind.F,list(t.values()),e),'ORDER_FREEZE_PLAN_HELD')
            self.assertEqual(good(r.order_view('NV01')),before)
            good(self.start(r,'CMD_P',WorkKind.P,[t['A']],e))
