"""Next-day automatic residual disposal in a synthetic candidate database."""
import unittest
from datetime import date
from logistics_core.identifiers import WorkKind
from logistics_core import order_workflow as flow
from logistics_core._db_boundary import BoundaryError
from test_order_resolution import newer
import test_data04_b3_schema6_day_start as ds
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_schema6_query_ledger as q

class RolloverTests(unittest.TestCase):
    setUp=ds.DayStartTests.setUp
    args=ds.DayStartTests.args; good=ds.DayStartTests.good
    line=ds.DayStartTests.line; group=ds.DayStartTests.group
    state=ds.DayStartTests.state; quantities=ds.DayStartTests.quantities
    root=ds.DayStartTests.root; detail=ds.DayStartTests.detail
    begin=ds.DayStartTests.begin; finish=ds.DayStartTests.finish; prefix=ds.DayStartTests.prefix
    query=ds.DayStartTests.query; start=ds.DayStartTests.start; complete=ds.DayStartTests.complete
    begin_next=ds.DayStartTests.begin_next; current=ds.DayStartTests.current
    sessions=ds.DayStartTests.sessions; start_next=ds.DayStartTests.start_next
    def pending(self,kind=WorkKind.P,extra=False):
        a,b,c=[self.line(k,4,order_key=order) for k,order in [('A','01'),('B','01'),('C','02')]]
        g,h=self.group('D','A','B'),self.group('E','C',order_key='02')
        items=[a,b,c]; groups=[g,h]; targets=['D','E']
        if extra:
            d=self.line('X',order_key='03'); j=self.group('G','X',order_key='03'); items.append(d); groups.append(j); targets.append('G')
        old=self.query(*items,groups=tuple(groups)); run=self.start(old,kind,tuple(targets))
        self.complete(run,old,(('E',('000000000001',)),)); return a,b,g,run['work']
    def status(self,work):
        return self.con.execute('SELECT state FROM close_runs WHERE work=?',(work,)).fetchone()[0]
    def cancel(self,o): return newer(o,status='CANCELLED',remaining_quantity=0)
    def test_cancelled_prior_run_automatically_retired(self):
        a,b,g,work=self.pending(WorkKind.F); today=self.begin_next()
        self.finish(today,self.current(self.cancel(a),self.cancel(b),known=('A','B')),(g,),position=1)
        self.assertEqual(self.status(work),'ROLLED_OVER'); self.assertEqual(self.state('D')[:2],('EXCLUDED','CANCELLED'))
        self.assertEqual(self.quantities('D'),[('A',0),('B',0)]); self.assertEqual(self.sessions(),[('2026-12-11','CLOSED'),('2026-12-12','OPEN')])
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(1,)); self.prefix()
    def test_partial_cancel_replanned_and_processed_today(self):
        a,b,g,work=self.pending();today=self.begin_next()
        self.finish(today,self.current(newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1),self.cancel(b),known=('A','B')),(g,),position=1)
        self.assertEqual(self.status(work),'ROLLED_OVER');self.assertEqual(self.quantities('D'),[('A',1),('B',0)])
        self.assertEqual(self.state('D')[0],'OPEN'); self.assertEqual(self.sessions()[0][1],'CLOSED')
        self.complete(self.start_next(today,('D',)),today,(('D',('000000000002',)),))
        self.assertEqual(self.state('D')[0],'MOCK_COMPLETED');self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(2,));self.prefix()
    def test_pending_claim_preserves_owner_and_new_delivery(self):
        a,b,g,work=self.pending();today=self.begin_next();n=self.line('N',order_key='04')
        self.finish(today,self.current(newer(a,claim='PENDING'),self.cancel(b),n,known=('A','B')),(g,self.group('J','N',order_key='04')),position=1)
        self.assertEqual(self.status(work),'IN_PROGRESS');self.assertEqual(self.state('D')[0],'FROZEN_HELD')
        self.complete(self.start_next(today,('J',)),today,(('J',('000000000002',)),));self.prefix()
    def test_missing_other_residual_retains_run(self):
        a,b,g,work=self.pending(extra=True);today=self.begin_next()
        self.finish(today,self.current(self.cancel(a),self.cancel(b),known=('A','B','X')),(g,),position=1)
        self.assertEqual(self.status(work),'IN_PROGRESS');self.assertEqual(self.state('D')[0],'FROZEN_HELD');self.prefix()
    def test_shipped_fact_not_released(self):
        a,b,g,work=self.pending();today=self.begin_next()
        self.finish(today,self.current(newer(a,status='SHIPPED'),self.cancel(b),known=('A','B')),(g,),position=1)
        self.assertEqual(self.status(work),'IN_PROGRESS'); self.assertEqual(self.state('D')[0],'FROZEN_HELD');self.prefix()
    def test_transaction_rollback_preserves_prior_run_and_retry(self):
        a,b,g,work=self.pending();today=self.begin_next(); c=self.current(self.cancel(a),self.cancel(b),known=('A','B'))
        self.con.execute('SAVEPOINT crossday');self.finish(today,c,(g,),position=1)
        self.assertEqual(self.status(work),'ROLLED_OVER');self.con.execute('ROLLBACK TO crossday');self.con.execute('RELEASE crossday')
        self.assertEqual(self.status(work),'IN_PROGRESS');self.assertEqual(self.state('D')[0],'FROZEN');self.prefix()
        self.finish(today,c,(g,),position=1);self.assertEqual(self.status(work),'ROLLED_OVER');self.prefix()
    def test_no_automatic_release_using_old_occurrence(self):
        a,b,g,work=self.pending();e=self.query(self.cancel(a),self.cancel(b),groups=(g,),position=1,known=('A','B'),tag='ROOT2')
        self.assertEqual(self.state('D')[0],'FROZEN_HELD');today=self.begin_next()
        self.finish(today,self.current(self.cancel(a),self.cancel(b),known=('A','B')),(g,),position=2)
        self.assertEqual(self.status(work),'IN_PROGRESS');self.prefix()
    def test_fresh_unchanged_frozen_automatically_carries(self):
        a,b,g,work=self.pending();today=self.begin_next()
        self.finish(today,self.current(newer(a),newer(b),known=('A','B')),(g,),position=1)
        self.assertEqual(self.status(work),'ROLLED_OVER');self.assertEqual(self.state('D')[0],'OPEN')
        self.assertEqual(self.quantities('D'),[('A',4),('B',4)]);self.assertEqual(self.sessions()[0][1],'CLOSED')
        self.complete(self.start_next(today,('D',)),today,(('D',('000000000002','000000000003')),))
        self.assertEqual(self.state('D')[0],'MOCK_COMPLETED');self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(3,));self.prefix()
    def test_stale_unchanged_frozen_not_released(self):
        a,b,g,work=self.pending();today=self.begin_next()
        self.finish(today,self.current(a,b,known=('A','B')),(g,),position=1)
        self.assertEqual(self.status(work),'IN_PROGRESS');self.assertEqual(self.state('D')[0],'FROZEN');self.prefix()
    def test_unknown_route_does_not_release_old_hanjin_frozen(self):
        a,b,g,work=self.pending();today=self.begin_next()
        self.finish(today,self.current(newer(a),newer(b),known=('A','B')),(self.group('D','A','B',route='UNKNOWN'),),position=1)
        self.assertEqual(self.status(work),'IN_PROGRESS');self.assertEqual(self.state('D')[0],'FROZEN');self.prefix()
    def test_unregistered_replan_does_not_block_new_delivery(self):
        a,b,g,work=self.pending();today=self.begin_next();n=self.line('N',order_key='04')
        a2=newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1,code='SYN-MISSING')
        self.finish(today,self.current(a2,self.cancel(b),n,known=('A','B')),(g,self.group('J','N',order_key='04')),position=1)
        self.assertEqual(self.status(work),'IN_PROGRESS');self.assertEqual(self.state('D')[0],'FROZEN_HELD')
        self.complete(self.start_next(today,('J',)),today,(('J',('000000000002',)),));self.prefix()
    def test_rollover_record_does_not_accept_wrong_day(self):
        import json
        from logistics_core import _ledger_replay as replay
        from logistics_core.operation_store import _canonical
        a,b,g,work=self.pending();today=self.begin_next()
        self.finish(today,self.current(self.cancel(a),self.cancel(b),known=('A','B')),(g,),position=1)
        row=self.con.execute("SELECT plan_json FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.args.rollover_day') IS NOT NULL AND json_extract(plan_json,'$.action')='FINISH_CLOSE_CYCLE'",(work,)).fetchone()
        plan=json.loads(row[0]);plan['args']['rollover_day']='2026-12-13'
        with self.assertRaises(BoundaryError): replay._plan_for_work(_canonical(plan),work,input_limit_version=2,business_schema_version=6)
        self.prefix()
