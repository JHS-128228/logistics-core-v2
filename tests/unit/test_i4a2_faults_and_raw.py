"""R2 fault and original-response protections on real isolated synthetic pairs."""
import json
import shutil
import sqlite3
import unittest
from contextlib import closing
from datetime import timedelta
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core.database import _Sql, DbState
from logistics_core.identifiers import WorkKind
from logistics_core._db_boundary import BoundaryError
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from test_data04_ds_s02_retirement_f01 import create, good, obs, apply, detail, DAY, BASE

class FaultsAndRaw(unittest.TestCase):
    def pair(self):
        ref=create(); self.addCleanup(shutil.rmtree,ref.path); return ref

    def begin(self,r,tag,offset=0):
        return good(r.execute('begin','CMD_BEGIN_'+tag,'NV01',DAY+timedelta(days=offset),WorkKind.Q))['after']['attempts'][-1][0]

    def setup_handoff(self,r):
        e=self.begin(r,'OLD'); old=good(apply(r,'OLD',e,['A'],[],['A'],0))
        e=self.begin(r,'NEW',1); new=good(apply(r,'NEW',e,['A'],[obs('A',5)],['A'],0,1))
        return old,new

    def test_raw_on_first_attempt_not_hidden_by_empty_second_attempt(self):
        ref=self.pair(); d=obs('D',5)
        with pr._open_workflow(ref) as r:
            e=self.begin(r,'RAW')
            raw=r.record_synthetic_response(e,'REQ_AUDIT','TRY_AUDIT',BASE,json.dumps({'synthetic_item':'RAW_ONLY','quantity':5}).encode(),ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            old1=good(r.execute('pause','CMD_FAIL_FIRST',e,'EVIDENCE_FAIL',failed=True))
            e2=good(r.execute('resume','CMD_RESUME_OLD',old1['work']))['after']['attempts'][-1][0]
            old2=good(r.execute('pause','CMD_FAIL_SECOND',e2,'EVIDENCE_FAIL',failed=True))
            self.assertEqual(old2['after']['session'],[])
            e3=self.begin(r,'TODAY',1)
            # The independent synthetic provider supplies its full expected set.
            # RAW_ONLY is intentionally unobserved: no fake success or cursor advance.
            current=good(apply(r,'TODAY',e3,['RAW_ONLY','D'],[d],['RAW_ONLY','D'],0,1))
            self.assertEqual(detail(current),({'D':'PLANNED','RAW_ONLY':'MISSING'},0,'PARTIAL'))
            denied=r.execute('handoff_query_scope','CMD_DENIED',old2['work'],'CMD_Q_TODAY')
            self.assertTrue(denied.nonapply_confirmed,denied)
            self.assertEqual(denied.error,'QUERY_HANDOFF_SCOPE_UNCONFIRMED')
            # Common close helper, no extra staff confirmation or handoff required.
            self.close_d(r,d,e3)
            self.assertEqual(good(r.history('CMD_FAIL_FIRST')),old1)
            self.assertEqual(good(r.history('CMD_FAIL_SECOND')),old2)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_FAIL_SECOND')),old2)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT execution,state,ref FROM request_attempts').fetchall(),[(e,'STORED',raw['ref'])])
            self.assertEqual(c.execute('SELECT state FROM work_executions WHERE work=?',(old2['work'],)).fetchone(),('FAILED',))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def close_d(self,r,d,e):
        from logistics_core.order_workflow import MockBox
        t=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='D')
        run=good(r.execute('start_close','CMD_RAW_CLOSE','NV01',DAY+timedelta(days=1),WorkKind.P,(t,),e,'EVIDENCE_START'))
        done=good(r.execute('finish_close_cycle','CMD_RAW_FINISH',run['after']['attempts'][-1][0],'EVIDENCE_END',mock_boxes=(MockBox('NV01',run['work'],1,t,1,'0000000031'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrence':list(d.occurrence)}},coverage_execution=e))
        self.assertEqual(done['after']['run'][0][3],'COMPLETED')

    def test_failed_update_preserves_prior_and_successor(self):
        ref=self.pair(); original=_Sql._execute_cursor; hits=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=="UPDATE work_executions SET state='ROLLED_OVER' WHERE work=? AND account=? AND kind='Q' AND state=?":
                try: return original(driver,statement.replace('SET state','SET no_such_column'),parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc: hits.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                old,new=self.setup_handoff(r)
                with patch.object(_Sql,'_execute_cursor',fail):
                    r.execute('handoff_query_scope','CMD_BAD_UPDATE',old['work'],'CMD_Q_NEW')
        self.assertTrue(hits)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT state FROM work_executions WHERE work=?',(old['work'],)).fetchone(),('PARTIAL',))
            self.assertEqual(c.execute('SELECT state FROM work_executions WHERE work=?',(new['work'],)).fetchone(),('SUCCEEDED',))
            self.assertEqual(c.execute('SELECT count(*) FROM operation_registry WHERE step_key=?',('CMD_BAD_UPDATE',)).fetchone(),(0,))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_commit_ack_loss_and_exact_retry(self):
        ref=self.pair(); hits=[]; original=_Sql.execute
        with pr._open_workflow(ref) as r:
            old,new=self.setup_handoff(r); fence=r._guard.fence
            def execute(sql,stmt,*args,**kw):
                pending=fence.record['pending_intent']; ctx=fence._context
                if stmt=='COMMIT' and pending and pending['action']=='HANDOFF_QUERY_SCOPE' and pending['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql and not hits:
                    # Commit succeeds at SQLite, but the confirmation callback is not reached.
                    original(sql,stmt,*args); hits.append(pending['key']); raise sqlite3.OperationalError('SYNTHETIC COMMIT ACK LOSS')
                return original(sql,stmt,*args,**kw)
            with patch.object(_Sql,'execute',execute):
                result=r.execute('handoff_query_scope','CMD_ACK',old['work'],'CMD_Q_NEW')
            handoff=good(result); self.assertEqual(hits,['CMD_ACK'])
            self.assertTrue(result.observation_only)
            self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(handoff['after']['work'][0][6],'ROLLED_OVER')
            self.assertEqual(handoff['after']['attempts'],old['after']['attempts'])
            self.assertEqual(handoff['after']['order_domain'],new['after']['order_domain'])
        with pr._open_workflow(ref) as r:
            same=r.execute('handoff_query_scope','CMD_ACK',old['work'],'CMD_Q_NEW')
            self.assertTrue(same.existing); self.assertEqual(good(same),handoff)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_no_handoff_until_latest_coverage_and_stale_successor_rejected(self):
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            e=self.begin(r,'OLD'); old=good(apply(r,'OLD',e,['A'],[],['A'],0))
            e=self.begin(r,'SECOND',1)
            # No applied successor coverage yet; pause preserves Q obligation.
            good(r.execute('pause','CMD_PAUSE_SECOND',e,'EVIDENCE_PAUSE',failed=True))
            bad=r.execute('handoff_query_scope','CMD_BAD_NO_ROOT',old['work'],'CMD_PAUSE_SECOND')
            self.assertTrue(bad.nonapply_confirmed,bad)
            e=self.begin(r,'THIRD',2); current=good(apply(r,'THIRD',e,['A'],[],['A'],0,2))
            e=self.begin(r,'FOURTH',3); final=good(apply(r,'FOURTH',e,['A'],[obs('A',5)],['A'],0,3))
            stale=r.execute('handoff_query_scope','CMD_STALE',old['work'],'CMD_Q_THIRD')
            self.assertTrue(stale.nonapply_confirmed,stale)
            self.assertEqual(stale.error,'QUERY_HANDOFF_SUCCESSOR_NOT_APPLIED')
            h=good(r.execute('handoff_query_scope','CMD_FRESH',old['work'],'CMD_Q_FOURTH'))
            self.assertEqual(h['after']['work'][0][6],'ROLLED_OVER')
            self.assertEqual(h['after']['order_domain'],final['after']['order_domain'])

if __name__=='__main__': unittest.main(verbosity=2)
