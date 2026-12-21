"""F02: actual SQL NONAPPLY followed by a normal MASTER change, managed I5."""
import json
import sqlite3
import unittest
from contextlib import closing, ExitStack
from datetime import timedelta
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.database import _Sql, DbState
from logistics_core._db_boundary import BoundaryError
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._day_start_control import _i5_key
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import DeliveryComposition
from logistics_core.product_master import ManagementEdit
from test_order_resolution import obs, newer
import test_data04_b3_schema6_managed_cross_day as cross
import test_data04_b3_schema6_managed_integration as fixture


class InterruptedBeforePause(Exception):
    pass


class F02ManagedTests(unittest.TestCase):
    setUp = fixture.ManagedSchema6Tests.setUp
    good = fixture.ManagedSchema6Tests.good
    capture = cross.ManagedCrossDayTests.capture
    day_start = cross.ManagedCrossDayTests.day_start
    query = fixture.ManagedSchema6Tests.query

    def view(self, r):
        return self.good(r._day_start_view('CP01', capture_context=True, i5_context=True))

    def never(self, *args):
        self.fail('existing applied Q must be reused')

    def prepare(self, *, only_a=False):
        self.master = pr._PersistentMasterManager(self.ref)
        self.good(self.master.execute('register_product', change_id='F02-EXTRA', actor_ref='TEST', reason='SYNTHETIC', product_name='SYN TWO', components=((1,1),), code='SYN-TWO'))
        a, a_other, b, c, d = [obs(k,account='CP01',order_key=o,initial_quantity=n,remaining_quantity=n,code=code)
            for k,o,n,code in [('A1','O1',6,'SYN-TWO'),('A2','O1',3,'SYN-ONE'),('B','O2',4,'SYN-ONE'),('C','O3',10,'SYN-ONE'),('D','O4',5,'SYN-ONE')]]
        self.groups = (DeliveryComposition('CP01','O1','T1',('A1','A2'),True,'HANJIN'),
                       DeliveryComposition('CP01','O2','T2',('B',),True,'HANJIN'),
                       DeliveryComposition('CP01','O3','T3',('C',),True,'HANJIN'),
                       DeliveryComposition('CP01','O4','T4',('D',),True,'HANJIN'))
        self.ta,self.tb,self.tc,self.td = [flow._target('CP01',x) for x in ('T1','T2','T3','T4')]
        self.old_lines = (a,a_other) if only_a else (a,a_other,b,c)
        self.today_lines = (newer(a),newer(a_other),d) if only_a else (newer(a),newer(a_other),newer(b,status='CANCELLED',remaining_quantity=0),newer(c),d)
        self.active_groups = (self.groups[0],self.groups[3]) if only_a else self.groups
        self.cap = self.capture(self.today_lines,tuple(o.item_key for o in self.old_lines),cross.NEXT)
        self.at = self.cap.acquired_at+timedelta(minutes=2)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.day_start(r,cross.DAY,self.capture(self.old_lines),self.groups[:1] if only_a else self.groups[:3],()).status,'OPENED')
            old = self.view(r)['history'][-1]
            targets = (self.ta,) if only_a else tuple(sorted((self.ta,self.tb,self.tc)))
            run = self.good(r.execute('start_close','CMD_F02_F','CP01',cross.DAY,WorkKind.F,targets,old,'EVIDENCE_SYN'))
            self.work = run['work']
            self.good(r.execute('pause','CMD_F02_P',run['after']['attempts'][0][0],'EVIDENCE_SYN'))
            q = self.good(r.execute('begin','CMD_F02_Q','CP01',cross.NEXT,WorkKind.Q))
            self.coverage = q['after']['attempts'][0][0]
            self.query(r,'CMD_F02_QEND',self.coverage,self.cap,self.active_groups,position=1)
            self.qreceipt = self.good(r.history('CMD_F02_QEND'))
        self.failed = {}; self.faults=[]; self.acks=[]; self.edits=[]

    def active(self, value, change_id):
        mv = self.good(self.master.read_management((('product_codes',('SYN-TWO',)),)))
        edit = ManagementEdit('product_codes',('SYN-TWO',),mv.rows[0].row_version,(('is_active',value),))
        result = self.good(self.master.execute('edit',origin=mv.origin,edits=(edit,),change_id=change_id,actor_ref='TEST',reason='SYNTHETIC'))
        self.assertEqual(result.outcome,'CHANGED')
        self.edits.append(result.revision_id)

    def injected_day(self, r, *, faults=1, change=True, interrupt=False, pause_ack=False, non_sql=False):
        orig = _Sql._execute_cursor; real = r.execute; original_commit = _Sql.execute
        def fault(sql,statement,parameters,*,on_executed=None):
            pending = r._guard.fence.record['pending_intent']
            if (pending and pending['action']=='FINISH_CLOSE_CYCLE' and pending['stage']=='RESERVE' and
                    statement.startswith('UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL') and len(self.faults)<faults):
                self.faults.append(pending['key'])
                if non_sql: raise RuntimeError('synthetic non-SQL work failure')
                return orig(sql,'SELECT * FROM synthetic_missing_table',(),on_executed=on_executed)
            return orig(sql,statement,parameters,on_executed=on_executed)
        def commit(sql,stmt,*args,**kwargs):
            ctx=r._guard.fence._context; pending=r._guard.fence.record['pending_intent']
            if (pause_ack and stmt=='COMMIT' and ctx is not None and sql is ctx.witness._sql and
                    pending['action']=='PAUSE' and pending['stage']=='APPLY' and not self.acks):
                self.acks.append(pending['key']); original_commit(sql,stmt,*args,**kwargs)
                raise sqlite3.OperationalError('synthetic F02 PAUSE ACK loss')
            return original_commit(sql,stmt,*args,**kwargs)
        def interleaved(name,*args,**kwargs):
            if name=='pause' and interrupt and self.failed:
                raise InterruptedBeforePause('synthetic orchestration interruption after confirmed NONAPPLY')
            result=real(name,*args,**kwargs)
            if name=='finish_close_cycle' and not result.ok and args[0] in self.faults:
                self.assertEqual(result.state,DbState.NOT_APPLIED)
                self.assertTrue(result.nonapply_confirmed)
                self.assertFalse(result.rollback_error); self.assertFalse(result.cleanup_errors)
                self.assertEqual(result.failure_stage,'WORK')
                if non_sql: self.assertIsNone(result.sqlite_code)
                else: self.assertEqual(result.sqlite_code & 255,sqlite3.SQLITE_ERROR)
                row=self.view(r)['housekeeping_dispatches'][args[0]]
                self.assertEqual(row[1],'NOT_APPLIED')
                self.failed[args[0]]=row
                if change and len(self.failed)==faults: self.active(False,'F02-DISABLE')
            if name=='pause' and args[0] in self.acks:
                self.assertTrue(result.ok,result); self.assertTrue(result.observation_only)
                self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            return result
        with ExitStack() as stack:
            stack.enter_context(patch.object(_Sql,'_execute_cursor',fault))
            stack.enter_context(patch.object(r,'execute',interleaved))
            if pause_ack: stack.enter_context(patch.object(_Sql,'execute',commit))
            return r.day_start('CP01',cross.NEXT,self.never,as_of=self.at)

    def check_terminal(self,v):
        self.assertTrue(self.failed)
        self.assertTrue(all(v['housekeeping_dispatches'][k]==row for k,row in self.failed.items()))
        self.assertTrue(all(k in v['not_applied'] and k not in v['housekeeping_applied'] for k in self.failed))

    def assert_ready(self,r,*,only_a=False):
        v=self.view(r); self.check_terminal(v)
        ships={s[1]:s for s in v['domain']['shipments']}
        self.assertEqual(ships[self.ta][7],self.work)
        if not only_a:
            self.assertEqual((ships[self.tb][4],ships[self.tb][7]),('EXCLUDED',None))
            self.assertEqual((ships[self.tc][4],ships[self.tc][7]),('OPEN',None))
        self.assertEqual((ships[self.td][4],ships[self.td][7]),('OPEN',None))
        self.assertFalse(any(w[6]=='RUNNING' for w in v['pending_works']))
        self.assertFalse(v['domain']['mock_box_tracking'])
        self.assertEqual(self.good(r.history('CMD_F02_QEND')),self.qreceipt)
        return v

    def close_ready(self,r,day,coverage,lines,*,only_a=False):
        by_id={o.item_key:o for o in lines}
        targets=[(self.td,by_id['D'],2,100)]
        if not only_a: targets.append((self.tc,by_id['C'],3,200))
        for target,line,count,base in targets:
            p=self.good(r.execute('start_close','CMD_F02_NEW'+str(base),'CP01',day,WorkKind.P if base==100 else WorkKind.F,(target,),coverage,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_F02_END'+str(base),p['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('CP01',p['work'],1,target,i,f'{base+i:012d}') for i in range(1,count+1)),
                resolutions={target:{'disposition':'MOCK_COMPLETED','occurrences':[list(line.occurrence)]}},coverage_execution=coverage))
        v=self.view(r); self.check_terminal(v)
        self.assertEqual(len(v['domain']['mock_box_tracking']),2 if only_a else 5)
        self.assertEqual(self.good(r.history('CMD_F02_QEND')),self.qreceipt)
        self.assertEqual(next(s for s in v['domain']['shipments'] if s[1]==self.ta)[7],self.work)
        return v['domain']

    def reopen_integrity(self,final):
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),final)
        with closing(sqlite3.connect((self.ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_one_sql_failure_changed_scope_same_call_pause_ack_and_close(self):
        self.prepare()
        with pr._open_workflow(self.ref) as r:
            result=self.injected_day(r,pause_ack=True)
            self.assertEqual(result.status,'OPENED'); self.assertEqual(len(self.faults),1); self.assertEqual(len(self.acks),1)
            v=self.assert_ready(r)
            again=r.day_start('CP01',cross.NEXT,self.never,as_of=self.at)
            self.assertEqual(again.applied_commands,()); self.assertEqual(self.view(r),v)
            final=self.close_ready(r,cross.NEXT,self.coverage,self.today_lines)
        self.reopen_integrity(final)

    def test_two_sql_failures_then_changed_scope(self):
        self.prepare()
        with pr._open_workflow(self.ref) as r:
            result=self.injected_day(r,faults=2)
            self.assertEqual(result.status,'OPENED'); self.assertEqual(len(self.faults),2)
            self.assert_ready(r)
            final=self.close_ready(r,cross.NEXT,self.coverage,self.today_lines)
        self.reopen_integrity(final)

    def test_interruption_after_nonapply_reopens_same_day_without_capture(self):
        self.prepare()
        with self.assertRaises(InterruptedBeforePause):
            with pr._open_workflow(self.ref) as r: self.injected_day(r,interrupt=True)
        with pr._open_workflow(self.ref) as r:
            before=self.view(r); self.check_terminal(before)
            self.assertTrue(any(w[6]=='RUNNING' for w in before['pending_works']))
            result=r.day_start('CP01',cross.NEXT,self.never,as_of=self.at)
            self.assertEqual(result.status,'OPENED'); self.assert_ready(r)
            final=self.close_ready(r,cross.NEXT,self.coverage,self.today_lines)
        self.reopen_integrity(final)

    def test_interruption_then_next_day_uses_one_fresh_capture(self):
        self.prepare()
        with self.assertRaises(InterruptedBeforePause):
            with pr._open_workflow(self.ref) as r: self.injected_day(r,interrupt=True)
        day=cross.NEXT+timedelta(days=1)
        lines=tuple(newer(o,response_ref='SYN-DAY-THREE') for o in self.today_lines)
        known=tuple(sorted(o.item_key for o in self.today_lines)); c=self.capture(lines,known,day)
        with pr._open_workflow(self.ref) as r:
            before=self.view(r); self.check_terminal(before)
            self.assertTrue(any(w[6]=='RUNNING' for w in before['pending_works']))
            result=self.day_start(r,day,c,self.active_groups,known)
            self.assertEqual(result.status,'OPENED'); v=self.assert_ready(r)
            final=self.close_ready(r,day,v['history'][-1],lines)
        self.reopen_integrity(final)

    def test_empty_changed_scope_keeps_old_budget_and_new_work_available(self):
        self.prepare(only_a=True)
        with pr._open_workflow(self.ref) as r:
            result=self.injected_day(r)
            self.assertEqual(result.status,'OPENED'); v=self.assert_ready(r,only_a=True)
            self.active(True,'F02-ENABLE')
            # Same exact scope has a prior SQL failure and was paused. Do
            # not gain a fresh same-day budget by changing attempt identity.
            again=r.day_start('CP01',cross.NEXT,self.never,as_of=self.at)
            self.assertEqual(again.applied_commands,()); self.assertEqual(self.view(r)['attempts'],v['attempts'])
            final=self.close_ready(r,cross.NEXT,self.coverage,self.today_lines,only_a=True)
        self.reopen_integrity(final)

    def test_unchanged_sql_scope_preserves_original_retry_limit(self):
        self.prepare()
        with pr._open_workflow(self.ref) as r:
            self.injected_day(r,faults=2,change=False)
            self.assertEqual(len(self.faults),2)
            v=self.view(r); self.check_terminal(v)
            self.assertFalse(any(w[6]=='RUNNING' for w in v['pending_works']))
            self.assertTrue(all(s[7]==self.work for s in v['domain']['shipments'] if s[1] in (self.ta,self.tb,self.tc)))
            again=r.day_start('CP01',cross.NEXT,self.never,as_of=self.at)
            self.assertEqual(again.applied_commands,()); self.assertEqual(self.view(r),v)

    def test_unconfirmed_work_failure_does_not_authorize_scope_pause(self):
        self.prepare()
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as r: self.injected_day(r,non_sql=True)
        self.assertEqual(len(self.faults),1); self.assertFalse(self.failed); self.assertFalse(self.edits)
        record=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
        self.assertEqual(record['state'],'DIRTY')
        self.assertEqual(record['pending_intent']['key'],self.faults[0])
        self.assertEqual(record['pending_intent']['action'],'FINISH_CLOSE_CYCLE')
        with closing(sqlite3.connect((self.ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('SELECT state FROM work_executions WHERE work=?',(self.work,)).fetchone(),('RUNNING',))
            self.assertEqual(con.execute('SELECT state FROM workflow_dispatches WHERE command_key=?',(self.faults[0],)).fetchone(),('RESERVED',))
            self.assertEqual(con.execute('SELECT count(*) FROM shipments WHERE run_work=?',(self.work,)).fetchone(),(3,))
            self.assertEqual(con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(0,))
        # Existing authority recovery must not treat this unproven command
        # as the positive SQL NONAPPLY used by the F02 continuation.
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): self.fail('unconfirmed intent granted authority')

    def test_stale_day_pause_retry_lineage_survives_master_change(self):
        self.prepare()
        with self.assertRaises(InterruptedBeforePause):
            with pr._open_workflow(self.ref) as r: self.injected_day(r,faults=2,change=False,interrupt=True)
        day=cross.NEXT+timedelta(days=1)
        lines=tuple(newer(o,response_ref='SYN-DAY-THREE') for o in self.today_lines)
        known=tuple(sorted(o.item_key for o in self.today_lines)); c=self.capture(lines,known,day)
        with pr._open_workflow(self.ref) as r:
            before=self.view(r); self.check_terminal(before)
            execution=next(a[0] for a in before['attempts'] if a[1]==self.work and a[3]=='RUNNING')
            k0=_i5_key('pause','CP01',cross.NEXT.isoformat(),self.cap,[execution,'STALE_DAY'])
            k1=_i5_key('pause','CP01',cross.NEXT.isoformat(),self.cap,['SQL_RETRY',1,k0])
            reentry=_i5_key('pause','CP01',cross.NEXT.isoformat(),self.cap,['REENTRY',1,k0,k1,1])
            changed=_i5_key('pause','CP01',cross.NEXT.isoformat(),self.cap,[execution,'SQL_SCOPE_CHANGED'])
            orig=_Sql._execute_cursor; pause_faults=[]
            def fault(sql,statement,parameters,*,on_executed=None):
                pending=r._guard.fence.record['pending_intent']
                if (pending and pending['action']=='PAUSE' and pending['stage']=='RESERVE' and
                        statement.startswith('UPDATE execution_attempts SET state=?,evidence=?') and len(pause_faults)<2):
                    pause_faults.append(pending['key'])
                    return orig(sql,'SELECT * FROM synthetic_missing_table',(),on_executed=on_executed)
                return orig(sql,statement,parameters,on_executed=on_executed)
            with patch.object(_Sql,'_execute_cursor',fault):
                result=self.day_start(r,day,c,self.active_groups,known)
            self.assertEqual(result.status,'DEFERRED'); self.assertEqual(pause_faults,[k0,k1])
            blocked=self.view(r); self.assertEqual(blocked['history'][-1],self.coverage)
            paused_rows={k:blocked['housekeeping_dispatches'][k] for k in pause_faults}
            self.assertTrue(all(row[1]=='NOT_APPLIED' for row in paused_rows.values()))
            self.active(False,'F02-DISABLE')
            result=self.day_start(r,day,c,self.active_groups,known)
            self.assertEqual(result.status,'OPENED')
            v=self.assert_ready(r)
            self.assertTrue(all(v['housekeeping_dispatches'][k]==row for k,row in paused_rows.items()))
            self.assertIn(reentry,v['housekeeping_applied']); self.assertNotIn(changed,v['housekeeping_dispatches'])
            final=self.close_ready(r,day,v['history'][-1],lines)
        self.reopen_integrity(final)

if __name__=='__main__': unittest.main(verbosity=2)
