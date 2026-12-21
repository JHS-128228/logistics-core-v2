"""B2a frozen observation: private synthetic V2, no external effects."""
import json
import shutil
import unittest
from dataclasses import replace
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch
import test_data04_persistent_runtime as fixture
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs


class CloseCycleTests(unittest.TestCase):
    args=fixture.PersistentRuntimeTests.args
    seed=fixture.PersistentRuntimeTests.seed
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(2,20,6))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
        self.seed()

    def query(self,r,key,expected,observations,start,execution=None):
        if execution is None:
            _,execution=begin(r,WorkKind.Q,'CMD_BEGIN_'+key)
        return good(r.execute('finish_query_cycle','CMD_QUERY_'+key,execution,'EVIDENCE_QUERY',len(observations),batch=QueryBatch(start,start+1,tuple(expected),tuple(observations))))

    def frozen(self,r):
        a,b=obs('A'),obs('B')
        q=self.query(r,'INITIAL',('A','B'),(a,b),0)
        targets=tuple(s[1] for s in q['after']['order_domain']['shipments'])
        p=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.F,targets,q['after']['attempts'][0][0],'EVIDENCE_START'))
        good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][0][0],'EVIDENCE_PAUSE'))
        return a,b,p

    @staticmethod
    def cancel(a):
        return replace(a,response_ref='RESPONSE_CANCEL',version=2,status='CANCELLED',remaining_quantity=0)

    def test_cancel_observed_not_applied_and_resume(self):
        with pr._open_workflow(self.ref) as r:
            a,b,p=self.frozen(r)
            q=self.query(r,'CANCEL',('A','B'),(self.cancel(a),b),1)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=q['after']['order_domain']; s={x[2]:x for x in d['shipments']}
            self.assertEqual(s['A'][3:5],['FROZEN_HELD','FROZEN_OBSERVED'])
            self.assertEqual(s['B'][3],'FROZEN')
            self.assertEqual(d['shipment_items'],p['after']['order_domain']['shipment_items'])
            self.assertEqual(d['order_items'],p['after']['order_domain']['order_items'])
            self.assertEqual(d['mock_box_tracking'],[])
            self.assertEqual(json.loads(d['order_coverage'][-1][7])['outcomes'],{'A':'FROZEN_OBSERVED','B':'FROZEN_UNCHANGED'})
            resumed=good(r.execute('resume','CMD_RESUME',p['work']))
            self.assertEqual(resumed['after']['work'][0][6],'RUNNING')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_QUERY_CANCEL')),q)

    def test_partial_reuse_valid_occurrence_and_missing_recovery(self):
        with pr._open_workflow(self.ref) as r:
            a,b,p=self.frozen(r); cancelled=self.cancel(a)
            q=self.query(r,'PARTIAL',('A','B'),(cancelled,),1)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            resume=good(r.execute('resume','CMD_RESUME_Q',q['work']))
            q2=self.query(r,'RETRY',('A','B'),(cancelled,replace(b,response_ref='RESPONSE_B_NEW')),1,resume['after']['attempts'][-1][0])
            self.assertEqual(q2['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(good(r.execute('resume','CMD_RESUME_F',p['work']))['after']['work'][0][6],'RUNNING')

    def test_same_version_conflict_cannot_be_cleared_by_old_facts(self):
        with pr._open_workflow(self.ref) as r:
            a,b,p=self.frozen(r)
            conflict=replace(a,response_ref='RESPONSE_CONFLICT',initial_quantity=11,remaining_quantity=11)
            q=self.query(r,'CONFLICT',('A','B'),(conflict,b),1)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            resume=good(r.execute('resume','CMD_RESUME_Q',q['work']))
            q2=self.query(r,'OLD',('A','B'),(replace(a,response_ref='RESPONSE_OLD'),b),1,resume['after']['attempts'][-1][0])
            self.assertEqual(q2['after']['work'][0][6],'PARTIAL')
            self.assertEqual({s[2]:s[3] for s in q2['after']['order_domain']['shipments']}['A'],'FROZEN_HELD')

    def test_final_cancel_and_late_order(self):
        from logistics_core.order_workflow import MockBox
        with pr._open_workflow(self.ref) as r:
            a,b,p=self.frozen(r); cancelled=self.cancel(a)
            q=self.query(r,'CANCEL',('A','B'),(cancelled,b),1)
            q2=self.query(r,'LATE',('C',),(obs('C'),),2)
            resumed=good(r.execute('resume','CMD_RESUME',p['work']))
            ex=resumed['after']['attempts'][-1][0]; w=p['work']; qex=q2['after']['attempts'][-1][0]
            t={s[2]:s[1] for s in q2['after']['order_domain']['shipments']}
            resolutions={t['A']:{'disposition':'EXCLUDED','occurrence':list(cancelled.occurrence)},t['B']:{'disposition':'MOCK_COMPLETED','occurrence':list(b.occurrence)}}
            boxes=tuple(MockBox('NV01',w,1,t['B'],i,f'{i:010d}') for i in range(1,4))
            f=good(r.execute('finish_close_cycle','CMD_END',ex,'EVIDENCE_CLOSE',mock_boxes=boxes,resolutions=resolutions,coverage_execution=qex))
            self.assertEqual(f['after']['session'][0][3],'CLOSED')
            self.assertEqual({s[2]:s[3] for s in f['after']['order_domain']['shipments']},{'A':'EXCLUDED','B':'MOCK_COMPLETED','C':'OPEN'})
            self.assertEqual(len(f['after']['order_domain']['mock_box_tracking']),3)
            self.assertEqual(f['before']['revisions'],f['after']['revisions'])
            self.assertEqual(good(r.history('CMD_START')),p)
            # Historical semantics must reject correlated disposition or
            # lifecycle claims even if a caller supplies matching intent.
            from dataclasses import asdict
            from copy import deepcopy
            from logistics_core.order_workflow import validate_transition
            history=[p['before']['order_domain']['order_coverage'][0][1],q['after']['attempts'][-1][0],qex]
            plan={'action':'FINISH_CLOSE_CYCLE','args':{'execution':ex,'evidence':'EVIDENCE_CLOSE',
                'mock_boxes':[asdict(x) for x in boxes],'resolutions':resolutions,'coverage_execution':qex,
                'config':r._runtime._store._order_config.intent}}
            validate_transition(plan,f['before'],f['after'],w,coverage_order=history)
            bad=deepcopy(plan); bad['args']['resolutions'][t['A']]['occurrence']=list(a.occurrence)
            with self.assertRaises(ValueError): validate_transition(bad,f['before'],f['after'],w,coverage_order=history)
            bad=deepcopy(f['after']); bad['session'][0][3]='OPEN'
            with self.assertRaises(ValueError): validate_transition(plan,f['before'],bad,w,coverage_order=history)
            same=r.execute('finish_close_cycle','CMD_END',ex,'EVIDENCE_CLOSE',mock_boxes=boxes,resolutions=resolutions,coverage_execution=qex)
            self.assertTrue(same.existing); self.assertEqual(good(same),f)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_END')),f)

    def test_partial_safe_release_and_later_refreeze(self):
        from logistics_core.order_workflow import MockBox
        with pr._open_workflow(self.ref) as r:
            a,b=obs('A'),obs('B'); q=self.query(r,'INITIAL',('A','B'),(a,b),0)
            t={s[2]:s[1] for s in q['after']['order_domain']['shipments']}
            p=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.P,tuple(t.values()),q['after']['attempts'][0][0],'EVIDENCE_START'))
            w=p['work']; ex=p['after']['attempts'][0][0]
            good(r.execute('pause','CMD_PAUSE',ex,'EVIDENCE_PAUSE'))
            changed=replace(a,response_ref='RESPONSE_PARTIAL',version=2,claim='PARTIAL_COMPLETED',remaining_quantity=6)
            q2=self.query(r,'CHANGE',('A','B'),(changed,b),1)
            self.assertEqual(q2['after']['work'][0][6],'SUCCEEDED')
            resume=good(r.execute('resume','CMD_RESUME',w)); ex=resume['after']['attempts'][-1][0]
            resolutions={t['A']:{'disposition':'SAFE_UNSHIPPED','occurrence':list(changed.occurrence)},t['B']:{'disposition':'MOCK_COMPLETED','occurrence':list(b.occurrence)}}
            boxes=tuple(MockBox('NV01',w,1,t['B'],i,f'{i:010d}') for i in range(1,4))
            f=good(r.execute('finish_close_cycle','CMD_END',ex,'EVIDENCE_CLOSE',mock_boxes=boxes,resolutions=resolutions,coverage_execution=q2['after']['attempts'][-1][0]))
            self.assertEqual(f['after']['session'][0][3],'OPEN')
            self.assertEqual({s[2]:s[3] for s in f['after']['order_domain']['shipments']},{'A':'OPEN','B':'MOCK_COMPLETED'})
            self.assertEqual(next(x[3] for x in f['after']['order_domain']['shipment_items'] if x[2]=='A'),6)
            again=replace(changed,response_ref='RESPONSE_REPLAN')
            q3=self.query(r,'AGAIN',('A',),(again,),2)
            p2=good(r.execute('start_close','CMD_START_2','NV01',DAY,WorkKind.P,(t['A'],),q3['after']['attempts'][0][0],'EVIDENCE_START'))
            neww=p2['work']; newex=p2['after']['attempts'][0][0]
            self.assertNotEqual(neww,w)
            boxes2=tuple(MockBox('NV01',neww,1,t['A'],i,f'{100+i:010d}') for i in range(1,3))
            f2=good(r.execute('finish_close_cycle','CMD_END_2',newex,'EVIDENCE_CLOSE',mock_boxes=boxes2,resolutions={t['A']:{'disposition':'MOCK_COMPLETED','occurrence':list(again.occurrence)}},coverage_execution=q3['after']['attempts'][0][0]))
            self.assertEqual(len(f2['after']['order_domain']['mock_box_tracking']),5)
            self.assertEqual(good(r.history('CMD_END')),f)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_END_2')),f2)

    def test_normal_order_cannot_be_arbitrarily_released(self):
        from logistics_core.database import DbState
        with pr._open_workflow(self.ref) as r:
            a=obs('A'); q=self.query(r,'INITIAL',('A',),(a,),0)
            t=q['after']['order_domain']['shipments'][0][1]; qe=q['after']['attempts'][0][0]
            p=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.F,(t,),qe,'EVIDENCE_START'))
            ex=p['after']['attempts'][0][0]; old=good(r.order_view('NV01'))
            result=r.execute('finish_close_cycle','CMD_BAD_RELEASE',ex,'EVIDENCE_CLOSE',mock_boxes=(),resolutions={t:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a.occurrence)}},coverage_execution=qe)
            self.assertEqual(result.state,DbState.NOT_APPLIED,result)
            self.assertEqual(result.error,'ORDER_SAFE_UNSHIPPED_NO_CHANGE')
            self.assertEqual(good(r.order_view('NV01')),old)

    def test_related_master_change_only_releases_affected_delivery(self):
        from logistics_core.order_workflow import MockBox
        from logistics_core.product_master import ManagementEdit
        other=good(self.master.execute('register_item',item_name='SYN SECOND',base_unit='팩',manufacturer_box_qty=4,**self.args())).entity_id
        good(self.master.execute('register_product',product_name='SYN SECOND SALE',code='SYN-TWO',components=((other,1),),**self.args()))
        with pr._open_workflow(self.ref) as r:
            a,b=obs('A'),obs('B',code='SYN-TWO'); q=self.query(r,'INITIAL',('A','B'),(a,b),0)
            t={s[2]:s[1] for s in q['after']['order_domain']['shipments']}; qe=q['after']['attempts'][0][0]
            p=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.F,tuple(t.values()),qe,'EVIDENCE_START'))
            w=p['work']; ex=p['after']['attempts'][0][0]
            v=good(self.master.read_management((('physical_items',(1,)),)))
            good(self.master.execute('edit',origin=v.origin,edits=(ManagementEdit('physical_items',(1,),v.rows[0].row_version,(('manufacturer_box_qty',2),)),),**self.args()))
            boxes=tuple(MockBox('NV01',w,1,t['B'],i,f'{i:010d}') for i in range(1,4))
            f=good(r.execute('finish_close_cycle','CMD_END',ex,'EVIDENCE_CLOSE',mock_boxes=boxes,resolutions={t['A']:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a.occurrence)},t['B']:{'disposition':'MOCK_COMPLETED','occurrence':list(b.occurrence)}},coverage_execution=qe))
            self.assertEqual(f['after']['session'][0][3],'CLOSED')
            shipments={s[2]:s for s in f['after']['order_domain']['shipments']}
            self.assertEqual(shipments['A'][3],'OPEN')
            self.assertEqual(json.loads(shipments['A'][5])['plan']['box_count'],5)
            self.assertEqual(shipments['B'][3],'MOCK_COMPLETED')
            self.assertEqual(len(f['after']['order_domain']['mock_box_tracking']),3)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_END')),f)

    def test_all_frozen_cancelled_with_existing_local_hold(self):
        with pr._open_workflow(self.ref) as r:
            a,b=obs('A'),obs('B',code='UNMAPPED-SYN'); q=self.query(r,'INITIAL',('A','B'),(a,b),0)
            t={s[2]:s[1] for s in q['after']['order_domain']['shipments']}; qe=q['after']['attempts'][0][0]
            p=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.F,(t['A'],),qe,'EVIDENCE_START'))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][0][0],'EVIDENCE_PAUSE'))
            cancelled=self.cancel(a); q2=self.query(r,'CANCEL',('A',),(cancelled,),1)
            resume=good(r.execute('resume','CMD_RESUME',p['work']))
            f=good(r.execute('finish_close_cycle','CMD_END',resume['after']['attempts'][-1][0],'EVIDENCE_CLOSE',mock_boxes=(),resolutions={t['A']:{'disposition':'EXCLUDED','occurrence':list(cancelled.occurrence)}},coverage_execution=q2['after']['attempts'][0][0]))
            self.assertEqual(f['after']['session'][0][3],'CLOSED')
            self.assertEqual({s[2]:s[3] for s in f['after']['order_domain']['shipments']},{'A':'EXCLUDED','B':'HELD'})
            self.assertEqual(f['after']['order_domain']['mock_box_tracking'],[])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_END')),f)


class FrozenFactsUnitTests(unittest.TestCase):
    def test_trusted_partial_claim_survives_later_uncertain_fact(self):
        from dataclasses import asdict
        from logistics_core.operation_store import _canonical
        from logistics_core.order_workflow import _frozen_query_outcome
        a=obs('A'); partial=replace(a,response_ref='R2',version=2,claim='PARTIAL_COMPLETED',remaining_quantity=6)
        uncertain=replace(a,response_ref='R3',version=3,claim='PENDING')
        invalid=replace(a,response_ref='R4',version=4,claim='PARTIAL_COMPLETED',remaining_quantity=8)
        domain={'order_observations':[[*o.occurrence,o.item_key,_canonical(asdict(o))] for o in (a,partial,uncertain)],
                'order_coverage':[[None]*7+[_canonical({'outcomes':{'A':state},'occurrences':[list(o.occurrence)]})] for o,state in ((a,'PLANNED'),(partial,'FROZEN_OBSERVED'),(uncertain,'HOLD'))]}
        row=(a.order_key,_canonical(asdict(a)),_canonical(asdict(a)),'TARGET_SYN','FROZEN_HELD','CLAIM_PENDING','plan','work',1)
        self.assertEqual(_frozen_query_outcome(row,invalid,domain,[]),('HOLD','REMAINING_QUANTITY_REGRESSION'))
