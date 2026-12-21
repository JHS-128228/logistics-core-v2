"""Additional §145 profile2 workflow edges with existing engines."""
import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState, _Sql
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import QueryBatch, MockBox
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs
import test_data04_common_close_contract2 as fixture

class CommonCloseEdgesTests(unittest.TestCase):
    create=fixture.CommonCloseContract2Tests.create
    query=fixture.CommonCloseContract2Tests.query
    start=fixture.CommonCloseContract2Tests.start
    finish_args=fixture.CommonCloseContract2Tests.finish_args
    finish=fixture.CommonCloseContract2Tests.finish
    states=fixture.CommonCloseContract2Tests.states
    assert_completed=fixture.CommonCloseContract2Tests.assert_completed

    def test_profile2_final_safe_unshipped_and_cancel(self):
        ref=self.create(); a=obs('A',initial_quantity=8,remaining_quantity=8); b=obs('B',initial_quantity=4,remaining_quantity=4); c=obs('C',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'FIRST',('A','B','C'),(a,b,c),0)
            p=self.start(r,'F',q,(a,b,c)); good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            a2=replace(a,response_ref='RESPONSE_CHANGED',version=2,claim='PARTIAL_COMPLETED',remaining_quantity=4)
            b2=replace(b,response_ref='RESPONSE_CANCEL',version=2,status='CANCELLED',remaining_quantity=0)
            q2=self.query(r,'UPDATED',('A','B','C'),(a2,b2,c),1)
            resumed=good(r.execute('resume','CMD_RESUME',p['work'])); t={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
            res={t['A']:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a2.occurrence)},t['B']:{'disposition':'EXCLUDED','occurrence':list(b2.occurrence)},t['C']:{'disposition':'MOCK_COMPLETED','occurrence':list(c.occurrence)}}
            f=good(r.execute('finish_close_cycle','CMD_END',resumed['after']['attempts'][-1][0],'EVIDENCE_END',mock_boxes=(MockBox('NV01',p['work'],1,t['C'],1,'0000000001'),),resolutions=res,coverage_execution=q2['after']['attempts'][-1][0]))
            self.assert_completed(f,'CLOSED'); self.assertEqual(self.states(r),{'A':'OPEN','B':'EXCLUDED','C':'MOCK_COMPLETED'})
            self.assertEqual(len(good(r.order_view('NV01'))['mock_box_tracking']),1)
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_END')),f)

    def test_other_account_continues_and_zero_cannot_hide_open(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); c=obs('C',account='NV02',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'PART',('A','B'),(a,),0)
            bad=r.execute('start_close','CMD_BAD_ZERO','NV01',DAY,WorkKind.F,(),q['after']['attempts'][-1][0],'EVIDENCE_START')
            self.assertEqual(bad.state,DbState.NOT_APPLIED); self.assertEqual(bad.error,'ORDER_SCOPE_CONFLICT')
            p=self.start(r,'A',q,(a,)); f=self.finish(r,'A',p,q,(a,)); self.assert_completed(f,'OPEN')
            qb=good(r.execute('begin','CMD_B_Q','NV02',DAY,WorkKind.Q)); ex=qb['after']['attempts'][-1][0]
            q2=good(r.execute('finish_query_cycle','CMD_B_QE',ex,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('C',),(c,))))
            t=good(r.order_view('NV02'))['shipments'][0][1]
            p2=good(r.execute('start_close','CMD_B_START','NV02',DAY,WorkKind.F,(t,),ex,'EVIDENCE_START'))
            f2=good(r.execute('finish_close_cycle','CMD_B_END',p2['after']['attempts'][-1][0],'EVIDENCE_END',mock_boxes=(MockBox('NV02',p2['work'],1,t,1,'0000000002'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrence':list(c.occurrence)}},coverage_execution=ex))
            self.assert_completed(f2,'CLOSED'); self.assertEqual(good(r.history('CMD_END_A')),f)
            self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED'}); self.assertEqual(len(good(r.order_view('NV02'))['mock_box_tracking']),1)

    def test_native_driver_sql_failure_after_common_disposition(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); seen=[]
        original=_Sql._execute_cursor
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=="UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'":
                try:
                    return original(driver,"UPDATE work_sessions SET no_such_column=? WHERE session=? AND state='OPEN'",parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc:
                    seen.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                q=self.query(r,'FIRST',('A',),(a,),0); p=self.start(r,'A',q,(a,)); args,kw=self.finish_args(r,'A',p,q,(a,))
                with patch.object(_Sql,'_execute_cursor',fail): r.execute('finish_close_cycle',*args,**kw)
        self.assertTrue(seen,'native SQLite error must be observed')
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT state FROM work_sessions').fetchall(),[('OPEN',)])
            self.assertEqual(c.execute('SELECT state FROM close_runs').fetchall(),[('IN_PROGRESS',)])
            self.assertEqual(c.execute('SELECT state FROM shipments').fetchall(),[('FROZEN',)])
            self.assertEqual(c.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(0,))
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_END_A'").fetchone(),(0,))
