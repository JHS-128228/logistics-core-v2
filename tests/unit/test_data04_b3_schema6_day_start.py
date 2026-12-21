"""Cross-day candidate Q and automatic prior Session cleanup, no live effects."""
import unittest
from datetime import date,timedelta
from dataclasses import replace
from logistics_core import order_workflow as flow
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from test_order_resolution import newer
import test_data04_b3_schema6_close_ledger as cl
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_schema6_query_ledger as q
import test_data04_b3_capture_v2 as cap

class DayStartTests(unittest.TestCase):
    setUp=cl.CloseLedgerTests.setUp
    args=cl.CloseLedgerTests.args; good=cl.CloseLedgerTests.good
    line=cl.CloseLedgerTests.line; group=cl.CloseLedgerTests.group
    state=cl.CloseLedgerTests.state; quantities=cl.CloseLedgerTests.quantities
    root=cl.CloseLedgerTests.root; detail=cl.CloseLedgerTests.detail
    begin=cl.CloseLedgerTests.begin; finish=cl.CloseLedgerTests.finish; prefix=cl.CloseLedgerTests.prefix
    query=cl.CloseLedgerTests.query; start=cl.CloseLedgerTests.start; complete=cl.CloseLedgerTests.complete
    def begin_next(self):
        self.nkey+=1
        b=self.store._schema6_query_lifecycle_candidate(self.sql,'BEGIN',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_B{self.nkey}',account='CP01',day=date(2026,12,12))
        return b['after']['attempts'][-1][0]
    def current(self,*lines,known=(),parts=None,results=None):
        c=self.root(lines,known=known,parts=parts,results=results,tag='ROOT_NEXT')
        return replace(c,acquired_at=c.acquired_at+timedelta(days=1))
    def sessions(self):
        return self.con.execute('SELECT day,state FROM work_sessions ORDER BY day').fetchall()
    def start_next(self,e,targets):
        self.nkey+=1
        return self.store._start_schema6_close_ledger_candidate(self.sql,self.config,'CP01',date(2026,12,12),WorkKind.P,tuple(flow._target('CP01',t) for t in targets),e,'EVIDENCE_SYN',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_S{self.nkey}')
    def test_carry_unshipped_and_new_order_without_duplicate(self):
        a=self.line('A',4); b=self.line('B',order_key='02'); g=self.group('D','A'); h=self.group('E','B',order_key='02')
        old=self.query(a,groups=(g,)); today=self.begin_next()
        self.finish(today,self.current(newer(a),b,known=('A',)),(g,h),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','CLOSED'),('2026-12-12','OPEN')]); self.assertEqual(self.quantities('D'),[('A',4)])
        self.assertEqual(self.prefix()['CP01'],(old,today)); self.assertEqual(self.con.execute("SELECT count(*) FROM operation_registry WHERE json_extract(plan_json,'$.action')='CLOSE_PRIOR_SESSION'").fetchone(),(1,))
        self.complete(self.start_next(today,('D','E')),today,(('D',('000000000001',)),('E',('000000000002',))))
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(2,))
    def test_missing_old_order_protects_only_old_scope(self):
        a=self.line('A'); b=self.line('B',order_key='02'); self.query(a,groups=(self.group('D','A'),)); today=self.begin_next()
        self.finish(today,self.current(b,known=('A',)),(self.group('E','B',order_key='02'),),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','OPEN'),('2026-12-12','OPEN')]); self.assertEqual(self.state('D')[:2],('HELD','COVERAGE_MISSING'))
        self.complete(self.start_next(today,('E',)),today,(('E',('000000000001',)),)); self.assertEqual(self.state('E')[0],'MOCK_COMPLETED'); self.prefix()
    def test_old_completed_delivery_not_required_again(self):
        a=self.line('A'); old=self.query(a,groups=(self.group('D','A'),)); self.complete(self.start(old,WorkKind.P,('D',)),old,(('D',('000000000001',)),))
        today=self.begin_next(); self.finish(today,self.current(),(),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','CLOSED'),('2026-12-12','OPEN')]); self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(1,)); self.prefix()
    def test_stale_capture_cannot_start_new_day(self):
        self.query(self.line('A'),groups=(self.group('D','A'),)); today=self.begin_next()
        with self.assertRaises(BoundaryError): self.finish(today,self.root(tag='STALE'),(),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','OPEN')]); self.assertEqual(self.con.execute('SELECT count(*) FROM order_coverage').fetchone(),(1,)); self.prefix()
    def test_rollback_restores_previous_session_and_query(self):
        a=self.line('A'); g=self.group('D','A'); self.query(a,groups=(g,)); today=self.begin_next()
        self.con.execute('SAVEPOINT ds'); self.finish(today,self.current(newer(a),known=('A',)),(g,),position=1)
        self.con.execute('ROLLBACK TO ds'); self.con.execute('RELEASE ds')
        self.assertEqual(self.sessions(),[('2026-12-11','OPEN')]); self.assertEqual(self.con.execute('SELECT count(*) FROM order_coverage').fetchone(),(1,)); self.prefix()
    def test_active_prior_run_not_retired_new_delivery_can_close(self):
        a,b=self.line('A'),self.line('B',order_key='02'); g,h=self.group('D','A'),self.group('E','B',order_key='02')
        old=self.query(a,b,groups=(g,h)); run=self.start(old,WorkKind.P,('D','E')); self.complete(run,old,(('D',('000000000001',)),))
        c=self.line('C',order_key='03'); today=self.begin_next(); self.finish(today,self.current(b,c,known=('B',)),(h,self.group('G','C',order_key='03')),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','OPEN'),('2026-12-12','OPEN')]); self.assertEqual(self.state('E')[0],'FROZEN')
        self.complete(self.start_next(today,('G',)),today,(('G',('000000000002',)),)); self.assertEqual(self.state('G')[0],'MOCK_COMPLETED'); self.prefix()
    def test_prior_partial_query_handoff_after_gap_recovered(self):
        a,b=self.line('A'),self.line('B',order_key='02'); g,h=self.group('D','A'),self.group('E','B',order_key='02')
        p,r=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        old=self.begin(); self.finish(old,self.root((a,),parts=(p,r),results=(cap.result(p,(cap.page(a),)),cap.result(r,(),'TRANSPORT_ERROR')),known=('B',)),(g,))
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0)
        today=self.begin_next(); both=cap.partition('p1',cap.scope(0,4)); a2=newer(a)
        c=self.current(a2,b,known=('A','B'),parts=(both,),results=(cap.result(both,(cap.page(a2,b),)),))
        self.finish(today,c,(g,h),position=0)
        self.assertEqual(self.sessions(),[('2026-12-11','CLOSED'),('2026-12-12','OPEN')]);self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)
        self.assertEqual(self.con.execute('SELECT state FROM work_executions WHERE day=?',('2026-12-11',)).fetchone(),('ROLLED_OVER',))
        self.assertEqual(self.con.execute('SELECT state FROM execution_attempts WHERE execution=?',(old,)).fetchone(),('PARTIAL',));self.prefix()
    def test_old_partial_query_not_retired_by_unrelated_success(self):
        a,b=self.line('A'),self.line('B',order_key='02'); g,h=self.group('D','A'),self.group('E','B',order_key='02')
        p,r=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        old=self.begin();self.finish(old,self.root((a,),parts=(p,r),results=(cap.result(p,(cap.page(a),)),cap.result(r,(),'TRANSPORT_ERROR'))),(g,))
        today=self.begin_next(); a2=newer(a); other=cap.partition('p1',cap.scope(4,6)); self.finish(today,self.current(a2,b,parts=(other,),results=(cap.result(other,(cap.page(a2,b),)),)),(g,h),position=0)
        self.assertEqual(self.sessions(),[('2026-12-11','OPEN'),('2026-12-12','OPEN')]);self.assertEqual(flow._checkpoint(self.sql,'CP01'),0)
        self.complete(self.start_next(today,('E',)),today,(('E',('000000000001',)),));self.prefix()
    def test_unrelated_current_page_failure_does_not_prevent_prior_session_closure(self):
        a=self.line('A');g=self.group('D','A');self.query(a,groups=(g,));today=self.begin_next();a2=newer(a)
        p,r=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        self.finish(today,self.current(a2,known=('A',),parts=(p,r),results=(cap.result(p,(cap.page(a2),)),cap.result(r,(),'TRANSPORT_ERROR'))),(g,),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','CLOSED'),('2026-12-12','OPEN')]);self.assertEqual(flow._checkpoint(self.sql,'CP01'),1);self.prefix()
    def test_old_occurrence_repeated_today_does_not_transfer(self):
        a=self.line('A');g=self.group('D','A');self.query(a,groups=(g,));today=self.begin_next()
        self.finish(today,self.current(a,known=('A',)),(g,),position=1)
        self.assertEqual(self.sessions(),[('2026-12-11','OPEN'),('2026-12-12','OPEN')])
        with self.assertRaises(BoundaryError):self.start_next(today,('D',))
        self.prefix()
    def test_forged_prior_closure_rejected_by_replay(self):
        from logistics_core import _ledger_replay as replay
        from logistics_core.operation_store import _canonical
        a=self.line('A');g=self.group('D','A');old=self.query(a,groups=(g,));today=self.begin_next()
        self.finish(today,self.current(known=('A',)),(),position=1)
        work=old.rsplit('-',1)[0];before=self.store._snapshot(self.sql,'CP01','2026-12-11',work,schema_version=6)
        self.con.execute('SAVEPOINT forged');self.con.execute("UPDATE work_sessions SET state='CLOSED',close_evidence='EVIDENCE_FORGED' WHERE day='2026-12-11'")
        after=self.store._snapshot(self.sql,'CP01','2026-12-11',work,schema_version=6)
        details,_=flow._schema6_coverage_prefix(self.sql,'CP01',(old,today))
        replay._append_event(self.sql,rows.B,q.ACCOUNTS,op=work+'-D003',work=work,key='CMD_FORGED',seq=3,plan_text=_canonical({'action':'CLOSE_PRIOR_SESSION','args':self.store._close_prior_args(work,today,'EVIDENCE_FORGED')}),before=before,after=after,stamp='SYN',coverage_prior=details)
        with self.assertRaises(BoundaryError):self.prefix()
        self.con.execute('ROLLBACK TO forged');self.con.execute('RELEASE forged');self.prefix()
    def test_old_query_handoff_despite_new_unrelated_failed_range(self):
        a,b=self.line('A'),self.line('B',order_key='02'); g,h=self.group('D','A'),self.group('E','B',order_key='02')
        p,r=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        old=self.begin();self.finish(old,self.root((a,),parts=(p,r),results=(cap.result(p,(cap.page(a),)),cap.result(r,(),'TRANSPORT_ERROR')),known=('B',)),(g,))
        today=self.begin_next(); a2=newer(a); both=cap.partition('p1',cap.scope(0,4)); other=cap.partition('p2',cap.scope(4,6))
        self.finish(today,self.current(a2,b,known=('A','B'),parts=(both,other),results=(cap.result(both,(cap.page(a2,b),)),cap.result(other,(),'TRANSPORT_ERROR'))),(g,h),position=0)
        self.assertEqual(self.sessions(),[('2026-12-11','CLOSED'),('2026-12-12','OPEN')]); self.assertEqual(flow._checkpoint(self.sql,'CP01'),0)
        self.assertEqual(self.con.execute('SELECT state FROM work_executions ORDER BY day').fetchall(),[('ROLLED_OVER',),('PARTIAL',)]); self.prefix()
