"""Real candidate Q lifecycle and coverage transaction; no managed authority."""
import json
import unittest
from dataclasses import replace
from datetime import date
from logistics_core import order_workflow as flow, _ledger_replay as replay
from logistics_core._db_boundary import BoundaryError
from logistics_core.workflow_store import WorkflowStore
from logistics_core.identifiers import make_session_code, make_execution_code, WorkKind
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_capture_v2 as cap
from test_order_resolution import newer


class QueryCoverageTests(unittest.TestCase):
    setUp=rows.GroupedRowsTests.setUp
    args=rows.GroupedRowsTests.args
    good=rows.GroupedRowsTests.good
    line=rows.GroupedRowsTests.line
    group=rows.GroupedRowsTests.group
    state=rows.GroupedRowsTests.state
    quantities=rows.GroupedRowsTests.quantities

    def begin(self):
        self.store=object.__new__(WorkflowStore)
        self.day=date(2026,12,11)
        work,_=self.store._begin_transition(self.sql,'CP01',self.day.isoformat(),WorkKind.Q,make_session_code('CP01',self.day),continuity=True,schema_version=6)
        return make_execution_code(work,1)

    def resume_fixture(self,execution):
        # Only the attempt admission fixture is synthetic. Query finish itself
        # uses the existing active-attempt check and _finish transition.
        work=execution.rsplit('-',1)[0]
        seq=self.con.execute('SELECT MAX(seq)+1 FROM execution_attempts WHERE work=?',(work,)).fetchone()[0]
        self.assertEqual(self.con.execute('SELECT state FROM work_executions WHERE work=?',(work,)).fetchone(),('PARTIAL',))
        self.con.execute("UPDATE work_executions SET state='RUNNING',evidence=NULL WHERE work=?",(work,))
        execution=make_execution_code(work,seq)
        self.con.execute("INSERT INTO execution_attempts VALUES (?,?,?,'RUNNING',NULL)",(execution,work,seq))
        return execution

    def finish(self,execution,c,groups,selected=('p1',),prior=(),position=0):
        return self.store._finish_schema6_query_candidate(self.sql,self.config,execution,'EVIDENCE_SYN',c,c.batch_for(selected,position),groups,binding=rows.B,prior_executions=prior)[2]

    def root(self,lines=(),known=(),parts=None,results=None,tag='ROOT1'):
        p=cap.partition('p1',cap.scope())
        return replace(cap.build(parts or (p,),results or (cap.result(p,(cap.page(*lines),)),),lines,known),capture_id=tag)

    def detail(self,execution):
        return json.loads(self.con.execute('SELECT detail_json FROM order_coverage WHERE execution=?',(execution,)).fetchone()[0])

    def test_normal_multiline_query_lifecycle_and_checkpoint(self):
        e=self.begin(); a,b=self.line('A'),self.line('B')
        q=self.finish(e,self.root((a,b)),(self.group('D','A','B'),))
        self.assertTrue(q.success); self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)
        self.assertEqual(self.state('D')[0],'OPEN'); self.assertEqual(self.quantities('D'),[('A',2),('B',2)])
        self.assertEqual(self.detail(e)['outcomes'],{'A':'PLANNED','B':'PLANNED'})
        self.assertEqual(self.con.execute('SELECT state FROM execution_attempts').fetchone(),('SUCCEEDED',))
        self.assertEqual(self.con.execute('SELECT state FROM work_sessions').fetchone(),('OPEN',))
        self.assertEqual(self.con.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_partial_pages_then_retry_same_root_without_readding(self):
        e=self.begin(); a,b=self.line('A'),self.line('B',order_key='02')
        p,q=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        c=self.root((a,b),parts=(p,q),results=(cap.result(p,(cap.page(a),)),cap.result(q,(cap.page(b),))))
        first=self.finish(e,c,(self.group('D','A'),));self.assertFalse(first.success)
        self.assertEqual(self.detail(e)['unresolved_items'],['B']); self.assertEqual(flow._checkpoint(self.sql,'CP01'),0)
        self.assertEqual(self.state('D')[0],'OPEN'); self.assertIsNone(self.state('E'))
        e2=self.resume_fixture(e);second=self.finish(e2,c,(self.group('E','B',order_key='02'),),('p2',),(e,))
        self.assertTrue(second.success); self.assertEqual(self.detail(e2)['unresolved_items'],[])
        self.assertEqual(self.detail(e2)['outstanding_ranges'],[]);self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)
        self.assertEqual(self.state('D')[0],'OPEN');self.assertEqual(self.state('E')[0],'OPEN')

    def test_failed_range_not_cleared_by_unrelated_success(self):
        e=self.begin();a=self.line('A')
        p,q=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        c=self.root((a,),parts=(p,q),results=(cap.result(p,(cap.page(a),)),cap.result(q,(),'TRANSPORT_ERROR')))
        self.assertFalse(self.finish(e,c,(self.group('D','A'),)).success)
        e2=self.resume_fixture(e);r=cap.partition('p1',cap.scope(4,6)); c2=self.root(parts=(r,),results=(cap.result(r,(cap.page(),)),),tag='ROOT2')
        self.assertFalse(self.finish(e2,c2,(),prior=(e,)).success)
        self.assertEqual(len(self.detail(e2)['outstanding_ranges']),1);self.assertEqual(self.state('D')[0],'OPEN')
        e3=self.resume_fixture(e2);r=cap.partition('p1',cap.scope(2,4)); c3=self.root(parts=(r,),results=(cap.result(r,(cap.page(),)),),tag='ROOT3')
        self.assertTrue(self.finish(e3,c3,(),prior=(e,e2)).success);self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)

    def test_missing_known_protects_only_its_delivery_and_not_cancel(self):
        e=self.begin();a,b=self.line('A'),self.line('B',order_key='02')
        self.assertTrue(self.finish(e,self.root((a,b)),(self.group('D','A'),self.group('E','B',order_key='02'))).success)
        e2=self.begin();c=self.root((b,),known=('A','B'),tag='ROOT2')
        self.assertFalse(self.finish(e2,c,(self.group('E','B',order_key='02'),),prior=(e,),position=1).success)
        self.assertEqual(self.state('D')[:2],('HELD','COVERAGE_MISSING'));self.assertEqual(self.quantities('D'),[('A',2)])
        self.assertEqual(self.state('E')[0],'OPEN'); self.assertEqual(self.detail(e2)['unresolved_items'],['A'])
        e3=self.resume_fixture(e2);c3=self.root((a,),known=('A',),tag='ROOT3')
        self.assertTrue(self.finish(e3,c3,(self.group('D','A'),),prior=(e,e2),position=1).success)
        self.assertEqual(self.state('D')[0],'OPEN')

    def test_local_mapping_hold_does_not_block_checkpoint(self):
        e=self.begin();a,b=self.line('A',code='SYN-MISSING'),self.line('B',order_key='02')
        self.assertTrue(self.finish(e,self.root((a,b)),(self.group('D','A'),self.group('E','B',order_key='02'))).success)
        self.assertEqual(self.state('D')[:2],('HELD','UNREGISTERED_CODE'));self.assertEqual(self.state('E')[0],'OPEN')
        self.assertEqual(self.detail(e)['outcomes'],{'A':'LOCAL_HOLD','B':'PLANNED'})

    def test_unknown_group_not_counted_as_success(self):
        e=self.begin();a,b=self.line('A'),self.line('B',order_key='02')
        self.assertFalse(self.finish(e,self.root((a,b)),(self.group('D','A',complete=False),self.group('E','B',order_key='02'))).success)
        self.assertIsNone(self.state('D')); self.assertEqual(self.state('E')[0],'OPEN')
        self.assertEqual(self.detail(e)['unresolved_items'],['A'])

    def test_history_omission_and_stale_position_rollback(self):
        e=self.begin();a=self.line('A');self.finish(e,self.root((a,)),(self.group('D','A'),))
        e2=self.begin();b=self.line('B',order_key='02');before=flow.projection(self.sql,'CP01',schema_version=6)
        for prior,pos in (((),1),((e,),0),((e,e),1)):
            self.con.execute('SAVEPOINT q')
            with self.assertRaises(BoundaryError): self.finish(e2,self.root((b,),tag='ROOT2'),(self.group('E','B',order_key='02'),),prior=prior,position=pos)
            self.con.execute('ROLLBACK TO q');self.con.execute('RELEASE q')
            self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_rollback_covers_lifecycle_and_rows(self):
        e=self.begin();a=self.line('A');before=flow.projection(self.sql,'CP01',schema_version=6)
        self.con.execute('SAVEPOINT q');self.finish(e,self.root((a,)),(self.group('D','A'),));self.con.execute('ROLLBACK TO q');self.con.execute('RELEASE q')
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.assertEqual(self.con.execute('SELECT state FROM execution_attempts').fetchone(),('RUNNING',));self.assertEqual(self.con.execute('SELECT * FROM work_sessions').fetchall(),[])

    def test_new_checkpoint_does_not_silently_drop_durable_open_item(self):
        e=self.begin();a=self.line('A');self.assertTrue(self.finish(e,self.root((a,)),(self.group('D','A'),)).success)
        e2=self.begin(); b=self.line('B',order_key='02')
        self.assertFalse(self.finish(e2,self.root((b,),tag='ROOT2'),(self.group('E','B',order_key='02'),),prior=(e,),position=1).success)
        self.assertEqual(self.detail(e2)['expected'],['A','B']);self.assertEqual(self.detail(e2)['unresolved_items'],['A'])
        self.assertEqual(self.state('D')[0],'HELD'); self.assertEqual(self.state('E')[0],'OPEN')

    def test_old_root_cannot_clear_new_failure(self):
        e=self.begin();c=self.root();self.assertTrue(self.finish(e,c,()).success)
        e2=self.begin();p=cap.partition('p1',cap.scope()); newer=self.root(parts=(p,),results=(cap.result(p,(),'TRANSPORT_ERROR'),),tag='ROOT2')
        self.assertFalse(self.finish(e2,newer,(),prior=(e,),position=1).success)
        e3=self.resume_fixture(e2);before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaisesRegex(BoundaryError,'PRIOR_ROOT_REUSE_UNCONFIRMED'):
            self.finish(e3,c,(),prior=(e,e2),position=1)
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)

    def test_same_root_prefix_cannot_claim_different_request(self):
        e=self.begin();p,q=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4));c=self.root(parts=(p,q),results=(cap.result(p,(cap.page(),)),cap.result(q,(cap.page(),))))
        self.assertFalse(self.finish(e,c,()).success)
        data=self.detail(e);data['request_plan']=[]
        from logistics_core.operation_store import _canonical
        self.con.execute('UPDATE order_coverage SET detail_json=? WHERE execution=?',(_canonical(data),e))
        e2=self.resume_fixture(e)
        with self.assertRaisesRegex(BoundaryError,'COVERAGE_PREFIX_MISMATCH'):
            self.finish(e2,c,(),selected=('p2',),prior=(e,))
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0)

    def test_empty_success_and_no_authority_promotion(self):
        e=self.begin();self.assertTrue(self.finish(e,self.root(),()).success)
        self.assertEqual(self.detail(e)['outcomes'],{});self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)
        with self.assertRaisesRegex(BoundaryError,'REPLAY_BINDING_UNSUPPORTED'):
            replay._full_replay(self.sql,rows.B,('CP01',),allow_unresolved_workflow=True,allow_unresolved_refs=True)

if __name__=='__main__':unittest.main()
