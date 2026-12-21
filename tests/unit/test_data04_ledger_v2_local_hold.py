"""AQ-F04/AD-05: real private V2 pair, explicit synthetic observations."""
from dataclasses import asdict, replace
import json
import unittest
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical
from logistics_core.order_workflow import QueryBatch, MockBox, _delivery_digest, validate_transition
from test_data04_ledger_v2_adequacy import AdequacyTests
from test_data04_persistent_runtime import begin, query, good
from cycle_helpers import close
from test_order_resolution import obs


class LocalHoldTests(unittest.TestCase):
    setUp=AdequacyTests.setUp
    seed=AdequacyTests.seed
    args=AdequacyTests.args

    def map(self):
        good(self.master.execute('register_product',product_name='MAPPED SYN',code='NOT-MAPPED',components=((1,1),),**self.args()))

    def view(self,r):
        return good(r.order_view('NV01'))

    def covered(self,r,e,key,items,expected,start):
        return good(r.execute('finish_query',key,e,'EVIDENCE_QUERY',len(items),batch=QueryBatch(start,start+1,expected,items)))

    def resume(self,r,w,key):
        return good(r.execute('resume',key,w))['after']['attempts'][-1][0]

    def test_mixed_duplicate_partial_close_mapping_and_reopen(self):
        self.seed(); a=obs('A'); b=obs('B',code='NOT-MAPPED'); c=obs('C',status='CANCELLED',remaining_quantity=0)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); first=query(r,e,'CMD_QUERY',(a,b,c),0)
            v=self.view(r)
            self.assertEqual(json.loads(v['order_coverage'][0][7])['outcomes'],{'A':'PLANNED','B':'LOCAL_HOLD','C':'EXCLUDED'})
            self.assertEqual(first['after']['work'][0][6],'SUCCEEDED')
            dup=r.execute('finish_query','CMD_QUERY',e,'EVIDENCE_QUERY',3,batch=QueryBatch(0,1,('A','B','C'),(a,b,c)))
            self.assertTrue(dup.existing); self.assertEqual(good(dup),first); self.assertEqual(self.view(r),v)
            close(r,WorkKind.P,'CMD_PART','A',0)
            self.assertEqual(len(self.view(r)['mock_box_tracking']),3)
            self.map()
            _,e=begin(r,WorkKind.Q,'CMD_SECOND'); query(r,e,'CMD_REFRESH',(replace(b,response_ref='NEW'),),1)
            v=self.view(r)
            self.assertEqual({s[2]:s[3] for s in v['shipments']},{'A':'MOCK_COMPLETED','B':'OPEN','C':'EXCLUDED'})
            self.assertEqual({s[2]:s[3] for s in v['shipment_items']},{'A':10,'B':10,'C':0})
            close(r,WorkKind.F,'CMD_FINAL','B',10)
            self.assertEqual(len(self.view(r)['mock_box_tracking']),6)
            self.assertEqual(good(r.history('CMD_QUERY')),first)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_QUERY')),first)
            self.assertEqual(len(self.view(r)['mock_box_tracking']),6)

    def test_same_range_exact_replay_can_fill_missing_without_replan(self):
        self.seed(); a=obs('A',code='NOT-MAPPED'); b=obs('B')
        with pr._open_workflow(self.ref) as r:
            w,e=begin(r,WorkKind.Q,'CMD_FIRST'); first=self.covered(r,e,'CMD_QUERY',(a,),('A','B'),0)
            self.assertEqual(first['after']['work'][0][6],'PARTIAL'); prior=self.view(r)['shipments'][0]
            self.map(); e=self.resume(r,w,'CMD_RESUME'); final=query(r,e,'CMD_FILL',(a,b),0)
            self.assertEqual(final['after']['work'][0][6],'SUCCEEDED')
            v=self.view(r); self.assertEqual(next(s for s in v['shipments'] if s[2]=='A'),prior)
            self.assertEqual(len(v['order_observations']),2)
            _,e=begin(r,WorkKind.Q,'CMD_NEW'); query(r,e,'CMD_REFRESH',(replace(a,response_ref='NEW'),),1)
            self.assertEqual(next(s for s in self.view(r)['shipments'] if s[2]=='A')[3],'OPEN')

    def test_other_range_old_occurrence_never_releases_or_advances(self):
        self.seed(); a=obs('A',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); query(r,e,'CMD_QUERY',(a,),0); self.map()
            w,e=begin(r,WorkKind.Q,'CMD_SECOND'); second=query(r,e,'CMD_REPLAY',(a,),1)
            self.assertEqual(second['after']['work'][0][6],'PARTIAL')
            self.assertEqual(self.view(r)['shipments'][0][3:5],('HELD','LOCAL_UNREGISTERED_CODE'))
            e=self.resume(r,w,'CMD_RESUME'); result=query(r,e,'CMD_REPLAY2',(a,),1)
            self.assertEqual(result['after']['work'][0][6],'PARTIAL')
            e=self.resume(r,w,'CMD_RESUME2'); query(r,e,'CMD_REFRESH',(replace(a,response_ref='NEW'),),1)
            self.assertEqual(self.view(r)['shipments'][0][3],'OPEN')

    def test_conflict_revokes_marker_and_higher_version_required(self):
        self.seed(); a=obs('A',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); query(r,e,'CMD_QUERY',(a,),0)
            prior=self.view(r); w,e=begin(r,WorkKind.Q,'CMD_SECOND')
            result=query(r,e,'CMD_CONFLICT',(replace(a,response_ref='BAD',remaining_quantity=7),),1)
            self.assertEqual(result['after']['work'][0][6],'PARTIAL'); v=self.view(r)
            self.assertEqual(v['shipments'][0][3:5],('HELD','OBSERVATION_ORDER_UNCONFIRMED'))
            self.assertEqual(v['order_items'],prior['order_items']); self.assertEqual(v['shipment_items'],prior['shipment_items'])
            self.map(); e=self.resume(r,w,'CMD_RESUME'); result=query(r,e,'CMD_REPEAT',(replace(a,response_ref='REPEAT'),),1)
            self.assertEqual(result['after']['work'][0][6],'PARTIAL'); self.assertEqual(self.view(r)['shipments'][0][3],'HELD')
            e=self.resume(r,w,'CMD_RESUME2'); query(r,e,'CMD_FRESH',(replace(a,response_ref='FRESH',version=2),),1)
            self.assertEqual(self.view(r)['shipments'][0][3],'OPEN')
        with pr._open_workflow(self.ref) as r: self.assertEqual(self.view(r)['shipments'][0][3],'OPEN')

    def test_missing_revokes_marker_and_same_version_cannot_release(self):
        self.seed(); a=obs('A',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); query(r,e,'CMD_QUERY',(a,),0)
            w,e=begin(r,WorkKind.Q,'CMD_SECOND'); self.covered(r,e,'CMD_MISSING',(),('A',),1)
            self.assertEqual(self.view(r)['shipments'][0][3:5],('HELD','COVERAGE_MISSING'))
            self.map(); e=self.resume(r,w,'CMD_RESUME'); result=query(r,e,'CMD_REPEAT',(replace(a,response_ref='REPEAT'),),1)
            self.assertEqual(result['after']['work'][0][6],'PARTIAL')
            e=self.resume(r,w,'CMD_RESUME2'); query(r,e,'CMD_FRESH',(replace(a,response_ref='FRESH',version=2),),1)
            self.assertEqual(self.view(r)['shipments'][0][3],'OPEN')

    def test_same_version_unmapped_recheck_and_final_guard(self):
        self.seed(); a=obs('A'); b=obs('B',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); query(r,e,'CMD_QUERY',(a,b),0)
            _,e=begin(r,WorkKind.Q,'CMD_SECOND'); result=query(r,e,'CMD_AGAIN',(replace(b,response_ref='NEW'),),1)
            self.assertEqual(result['after']['work'][0][6],'SUCCEEDED')
            v=self.view(r); self.assertEqual(next(s for s in v['shipments'] if s[2]=='B')[3:5],('HELD','LOCAL_UNREGISTERED_CODE'))
            # Approved F policy: only eligible A ships; local hold B carries.
            done=close(r,WorkKind.F,'CMD_FINAL','A',0)
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            current=self.view(r)
            self.assertEqual({s[2]:s[3] for s in current['shipments']},{'A':'MOCK_COMPLETED','B':'HELD'})
            self.assertEqual(len(current['mock_box_tracking']),3)
            self.assertTrue(all(row[1]==next(s[1] for s in v['shipments'] if s[2]=='A') for row in current['mock_box_tracking']))

    def test_historical_semantic_correlated_digest_and_lookup_rejected(self):
        self.seed(); a=obs('A',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); first=query(r,e,'CMD_QUERY',(a,),0)
            body=json.loads(_canonical(first)); after=body['after']; before=body['before']; domain=after['order_domain']
            args={'execution':e,'evidence':'EVIDENCE_QUERY','observed_count':1,'batch':asdict(QueryBatch(0,1,('A',),(a,))),
                  'config':r._runtime._store._order_config.intent}
            plan=json.loads(_canonical({'action':'FINISH_QUERY_CYCLE','args':args}))
            validate_transition(plan,before,after,body['work'])
            pp=json.loads(domain['shipments'][0][5]); pp['lookup'][0]['status']='FOUND'; domain['shipments'][0][5]=_canonical(pp)
            detail=json.loads(domain['order_coverage'][0][7]); detail['delivery_digest']=_delivery_digest(domain['shipments'],domain['shipment_items']); domain['order_coverage'][0][7]=_canonical(detail)
            with self.assertRaises(ValueError): validate_transition(plan,before,after,body['work'])

    def test_parent_conflict_revokes_local_marker(self):
        self.seed(); a=obs('A',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); query(r,e,'CMD_QUERY',(a,),0)
            prior=self.view(r); w,e=begin(r,WorkKind.Q,'CMD_SECOND')
            result=query(r,e,'CMD_CONFLICT',(replace(a,response_ref='BAD',order_key='WRONG'),),1)
            self.assertEqual(result['after']['work'][0][6],'PARTIAL'); v=self.view(r)
            self.assertEqual(v['shipments'][0][3:5],('HELD','IDENTITY_OR_PARENT_CONFLICT'))
            self.assertEqual(v['order_items'],prior['order_items']); self.assertEqual(v['shipment_items'],prior['shipment_items'])
            self.map(); e=self.resume(r,w,'CMD_RESUME'); result=query(r,e,'CMD_REPEAT',(replace(a,response_ref='REPEAT'),),1)
            self.assertEqual(result['after']['work'][0][6],'PARTIAL')
            e=self.resume(r,w,'CMD_RESUME2'); query(r,e,'CMD_FRESH',(replace(a,response_ref='FRESH',version=2),),1)
            self.assertEqual(self.view(r)['shipments'][0][3],'OPEN')

    def test_cohort_limit_not_treated_as_local_hold(self):
        self.seed(); a=obs('A',code='NOT-MAPPED')
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_FIRST'); query(r,e,'CMD_QUERY',(a,),0)
            self.map(); _,e=begin(r,WorkKind.Q,'CMD_SECOND')
            items=(replace(a,response_ref='NEW'),)+tuple(obs(f'B{i}',initial_quantity=100,remaining_quantity=100) for i in range(5))
            result=query(r,e,'CMD_LIMIT',items,1)
            self.assertEqual(result['after']['work'][0][6],'SUCCEEDED')
            v=self.view(r); self.assertTrue(all(s[3:5]==('OPEN','PLANNED') for s in v['shipments']))
            self.assertEqual(set(json.loads(v['order_coverage'][-1][7])['outcomes'].values()),{'PLANNED'})
            self.assertGreater(sum(json.loads(s[5])['plan']['box_count'] for s in v['shipments']),100)
            self.assertFalse(v['mock_box_tracking'])
        with pr._open_workflow(self.ref) as r: self.assertEqual(self.view(r),v)
