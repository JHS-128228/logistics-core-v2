"""Candidate close dispositions with actual Q/P/F lifecycle and ledger."""
import unittest
import json
from logistics_core import order_workflow as flow
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from test_order_resolution import newer
import test_data04_b3_schema6_close_ledger as cl
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_schema6_query_ledger as q

class ReleaseLedgerTests(unittest.TestCase):
    setUp=cl.CloseLedgerTests.setUp
    args=cl.CloseLedgerTests.args; good=cl.CloseLedgerTests.good
    line=cl.CloseLedgerTests.line; group=cl.CloseLedgerTests.group
    state=cl.CloseLedgerTests.state; quantities=cl.CloseLedgerTests.quantities
    root=cl.CloseLedgerTests.root; detail=cl.CloseLedgerTests.detail
    begin=cl.CloseLedgerTests.begin; finish=cl.CloseLedgerTests.finish; prefix=cl.CloseLedgerTests.prefix
    query=cl.CloseLedgerTests.query; start=cl.CloseLedgerTests.start; complete=cl.CloseLedgerTests.complete
    def resume(self,body):
        self.nkey+=1
        return self.store._schema6_query_lifecycle_candidate(self.sql,'RESUME',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_R{self.nkey}',work=body['work'])
    def release(self,body,e,keys,groups=()):
        self.nkey+=1; work=body['work']
        boxes=tuple(flow.MockBox('CP01',work,1,flow._target('CP01',k),i,n) for k,nums in groups for i,n in enumerate(nums,1))
        return self.store._finish_schema6_close_ledger_candidate(self.sql,self.config,body['after']['attempts'][-1][0],'EVIDENCE_CLOSE',boxes,e,binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_X{self.nkey}',release_targets=tuple(flow._target('CP01',k) for k in keys))
    def setup_pending(self,kind=WorkKind.F):
        a,b,c=self.line('A',4),self.line('B',4),self.line('C',order_key='02')
        g,h=self.group('D','A','B'),self.group('E','C',order_key='02')
        e=self.query(a,b,c,groups=(g,h)); run=self.start(e,kind,('D','E'))
        first=self.complete(run,e,(('E',('000000000001',)),))
        self.assertEqual(first['after']['work'][0][6],'PARTIAL')
        return a,b,g,run
    def observe(self,a,b,g,tag='ROOT2',position=1):
        return self.query(a,b,groups=(g,),position=position,known=('A','B'),tag=tag)
    def test_all_cancelled_run_and_final_session_close(self):
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,status='CANCELLED',remaining_quantity=0),newer(b,status='CANCELLED',remaining_quantity=0),g)
        self.assertEqual(self.detail(e)['outcomes'],{'A':'FROZEN_OBSERVED','B':'FROZEN_OBSERVED'})
        self.assertEqual(self.quantities('D'),[('A',4),('B',4)])
        final=self.release(self.resume(run),e,('D',))
        self.assertEqual(self.state('D'),('EXCLUDED','CANCELLED',None))
        self.assertEqual(self.quantities('D'),[('A',0),('B',0)])
        self.assertEqual(final['after']['run'][0][3],'COMPLETED'); self.assertEqual(final['after']['session'][0][3],'CLOSED')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(1,))
        self.assertEqual(self.con.execute('PRAGMA foreign_key_check').fetchall(),[]);self.prefix()
    def test_partial_cancel_replans_and_releases_without_new_tracking(self):
        a,b,g,run=self.setup_pending(WorkKind.P)
        e=self.observe(newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1),newer(b,status='CANCELLED',remaining_quantity=0),g)
        result=self.release(self.resume(run),e,('D',))
        self.assertEqual(result['after']['run'][0][3],'COMPLETED');self.assertEqual(result['after']['session'][0][3],'OPEN')
        self.assertEqual(self.quantities('D'),[('A',1),('B',0)])
        self.assertEqual(self.state('D')[:2],('OPEN','PLANNED'))
        packed=json.loads(self.state('D')[2]);self.assertEqual(packed['plan']['runs'][0]['pack_qty'],1)
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(1,)); self.prefix()
        # A later same-day P can use the already-qualified release facts;
        # no new API capture is forced merely because ownership was released.
        final=self.complete(self.start(e,WorkKind.P,('D',)),e,(('D',('000000000002',)),))
        self.assertEqual(final['after']['run'][0][3],'COMPLETED');self.assertEqual(self.state('D')[0],'MOCK_COMPLETED')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(2,));self.prefix()
    def test_final_safe_replan_can_close_session(self):
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1),b,g)
        result=self.release(self.resume(run),e,('D',))
        self.assertEqual(self.quantities('D'),[('A',1),('B',4)])
        self.assertEqual(result['after']['run'][0][3],'COMPLETED');self.assertEqual(result['after']['session'][0][3],'CLOSED');self.prefix()
    def test_pending_claim_is_not_cancellation(self):
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,claim='PENDING'),newer(b,status='CANCELLED',remaining_quantity=0),g)
        self.assertEqual(self.detail(e)['outcomes'],{'A':'HOLD','B':'HOLD'})
        with self.assertRaises(BoundaryError):self.resume(run)
        self.assertEqual(self.quantities('D'),[('A',4),('B',4)]);self.prefix()
    def test_missing_member_is_not_cancellation(self):
        a,b,g,run=self.setup_pending()
        e=self.query(newer(a,status='CANCELLED',remaining_quantity=0),groups=(self.group('D','A'),),position=1,known=('A','B'),tag='ROOT2')
        self.assertIn('B',self.detail(e)['unresolved_items'])
        with self.assertRaises(BoundaryError):self.resume(run)
        self.assertEqual(self.quantities('D'),[('A',4),('B',4)]);self.prefix()
    def test_observed_shipment_prevents_release(self):
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,status='SHIPPED'),newer(b,status='CANCELLED',remaining_quantity=0),g)
        self.assertEqual(self.detail(e)['outcomes'],{'A':'HOLD','B':'HOLD'})
        with self.assertRaises(BoundaryError):self.resume(run)
        self.assertEqual(self.state('D')[0],'FROZEN_HELD');self.prefix()
    def test_safe_release_rollback_and_retry(self):
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,status='CANCELLED',remaining_quantity=0),newer(b,status='CANCELLED',remaining_quantity=0),g)
        resumed=self.resume(run)
        self.con.execute('SAVEPOINT release_step');self.release(resumed,e,('D',));self.con.execute('ROLLBACK TO release_step');self.con.execute('RELEASE release_step')
        self.assertEqual(self.state('D')[0],'FROZEN_HELD'); self.assertEqual(self.quantities('D'),[('A',4),('B',4)]); self.prefix()
        self.assertEqual(self.release(resumed,e,('D',))['after']['session'][0][3],'CLOSED');self.prefix()
    def test_release_not_allowed_from_old_coverage(self):
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,status='CANCELLED',remaining_quantity=0),newer(b,status='CANCELLED',remaining_quantity=0),g)
        resumed=self.resume(run)
        with self.assertRaises(BoundaryError):self.release(resumed,self.prefix()['CP01'][0],('D',))
        self.assertEqual(self.state('D')[0],'FROZEN_HELD');self.release(resumed,e,('D',));self.prefix()

    def test_mixed_normal_and_cancelled_in_one_resume(self):
        a,b,c=[self.line(k,order_key=f'0{i}') for i,k in enumerate('ABC',1)]
        gs=tuple(self.group(k,x.item_key,order_key=x.order_key) for k,x in zip('DEG',(a,b,c)))
        e=self.query(a,b,c,groups=gs); run=self.start(e,WorkKind.F,('D','E','G'))
        self.complete(run,e,(('D',('000000000001',)),))
        e2=self.query(newer(b,status='CANCELLED',remaining_quantity=0),c,groups=gs[1:],position=1,known=('B','C'),tag='ROOT2')
        result=self.release(self.resume(run),e2,('E',),(('G',('000000000002',)),))
        self.assertEqual(result['after']['session'][0][3],'CLOSED')
        self.assertEqual(self.state('E')[0],'EXCLUDED'); self.assertEqual(self.state('G')[0],'MOCK_COMPLETED')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(2,));self.prefix()
    def test_released_delivery_remains_independent_of_original_run(self):
        a,b,c=[self.line(k,4,order_key=f'0{i}') for i,k in enumerate('ABC',1)]
        gs=tuple(self.group(k,x.item_key,order_key=x.order_key) for k,x in zip('DEG',(a,b,c)))
        e=self.query(a,b,c,groups=gs);run=self.start(e,WorkKind.P,('D','E','G'))
        self.complete(run,e,(('D',('000000000001',)),))
        e2=self.query(newer(b,claim='PARTIAL_COMPLETED',remaining_quantity=1),c,groups=gs[1:],position=1,known=('B','C'),tag='ROOT2')
        partial=self.release(self.resume(run),e2,('E',))
        self.assertEqual(partial['after']['work'][0][6],'PARTIAL');self.assertEqual(self.state('E')[0],'OPEN')
        # Finish the original residual without reclaiming the detached E.
        result=self.complete(self.resume(run),e2,(('G',('000000000002',)),))
        self.assertEqual(result['after']['run'][0][3],'COMPLETED');self.assertEqual(self.state('E')[0],'OPEN');self.prefix()
    def test_incomplete_shipped_observation_not_erased_by_later_cancel(self):
        a,b,g,run=self.setup_pending()
        e=self.query(newer(a,status='SHIPPED'),groups=(self.group('D','A'),),position=1,known=('A','B'),tag='ROOT2')
        self.assertIn('B',self.detail(e)['unresolved_items'])
        a2=newer(a,status='CANCELLED',remaining_quantity=0,version=3,response_ref='RESPONSE_3')
        e2=q.QueryLedgerTests.resume_fixture(self,e)
        self.finish(e2,self.root((a2,newer(b,status='CANCELLED',remaining_quantity=0)),known=('A','B'),tag='ROOT3'),(g,),position=1)
        self.assertEqual(self.detail(e2)['outcomes'],{'A':'HOLD','B':'HOLD'})
        with self.assertRaises(BoundaryError):self.resume(run)
        self.assertEqual(self.state('D')[0],'FROZEN_HELD');self.prefix()
    def test_forged_release_with_wrong_occurrence_rejected(self):
        from copy import deepcopy
        a,b,g,run=self.setup_pending()
        e=self.observe(newer(a,status='CANCELLED',remaining_quantity=0),newer(b,status='CANCELLED',remaining_quantity=0),g)
        result=self.release(self.resume(run),e,('D',))
        text=self.con.execute("SELECT plan_json FROM operation_registry WHERE step_key=?",(f'CMD_X{self.nkey}',)).fetchone()[0]
        plan=json.loads(text); forged=deepcopy(plan);target=flow._target('CP01','D')
        forged['args']['resolutions'][target]['occurrences'][0]=list(a.occurrence)
        with self.assertRaises(BoundaryError):flow._validate_schema6_close_transition(forged,result['before'],result['after'],result['work'],self.prefix()['CP01'],dispositions={flow._target('CP01','E'):'MOCK_COMPLETED'})
        self.prefix()

if __name__=='__main__':unittest.main()
