"""T2 actual synthetic process death and acknowledgement loss, no recovery authority."""
from dataclasses import replace
from datetime import timedelta
from contextlib import closing
import hashlib
import multiprocessing as mp
import shutil
import signal
import sqlite3
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_diagnosis as diag, _persistent_backup as backup, _persistent_fence as pf, _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
from logistics_core._ledger_terminal import _ClosedPublication
from logistics_core.database import _Sql, DbState
from logistics_core._day_start_capture import _make_capture
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_i4 as fixture
import test_data04_day_start_t1 as t1

ACQUIRED=fixture.DayStartControlTests.acquired+timedelta(days=1)
TODAY=DAY+timedelta(days=1)

def capture(tag, seq=0, missing=False):
    a=replace(obs('A'),response_ref='NEXT_A',version=2)
    return _make_capture('NV01','SYN-T2-'+tag,ACQUIRED+timedelta(seconds=seq),('A','B') if missing else ('A',),( ) if missing else (a,))

def day(r,provider):
    return r.day_start('NV01',TODAY,provider,as_of=ACQUIRED+timedelta(minutes=10))

def child(config, pipe, mode):
    ref=pr._load_open_config(config)
    def stop(value):
        pipe.send(value); pipe.recv()
    c=capture('FULL')
    publish=_ClosedPublication.publish
    execute=_Sql._execute_cursor
    def terminal(pub):
        p=pub.old['pending_intent']
        if (p is not None and p['action']=='DAY_START_SWITCH' and p['stage']=='APPLY' and pub.new['reason']=='COMMAND_TERMINAL'):
            stop(('SWITCH_APPLY',p['key']))
        return publish(pub)
    def journal(sql,statement,parameters,*,on_executed=None):
        result=execute(sql,statement,parameters,on_executed=on_executed)
        if statement=="INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)":
            stop(('SWITCH_JOURNAL',))
        return result
    class StoppedProvider:
        def __call__(self,*args): return capture('MISSING',missing=True)
        def supplement(self,*args): stop(('SUPPLEMENT',))
    with pr._open_workflow(ref) as r:
        if mode=='apply':
            with patch.object(_ClosedPublication,'publish',terminal): day(r,lambda *args:c)
        elif mode=='journal':
            with patch.object(_Sql,'_execute_cursor',journal): day(r,lambda *args:c)
        elif mode=='supplement': day(r,StoppedProvider())
        else: result=day(r,lambda *args:c)
    if mode=='clean': stop(('CLEAN',result.status,result.applied_commands))
    pipe.send(('UNEXPECTED_RETURN',))

@unittest.skipUnless(sys.platform=='linux','Linux synthetic Profile2')
class DayStartCrashTests(unittest.TestCase):
    create=fixture.DayStartControlTests.create
    query=fixture.DayStartControlTests.query
    acquired=fixture.DayStartControlTests.acquired
    today=TODAY
    def setup_prior(self):
        ref=self.create()
        with pr._open_workflow(ref) as r: self.query(r,'FIRST',(obs('A'),),0)
        return ref
    def kill(self,ref,mode,expected):
        ctx=mp.get_context('spawn'); a,b=ctx.Pipe(); p=ctx.Process(target=child,args=(pr._open_config(ref),b,mode));p.start();b.close()
        try:
            self.assertTrue(a.poll(60),mode); value=a.recv();self.assertEqual(value[0],expected,value)
        finally:
            if p.is_alive():p.kill()
            p.join(10);a.close()
        self.assertEqual(p.exitcode,-signal.SIGKILL);return value
    def hashes(self,ref):
        return {str(p.relative_to(ref.path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ref.path.rglob('*') if p.is_file()}
    def blocked(self,ref):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(ref): self.fail('dirty pair opened')
    def diagnose(self,ref):
        before=self.hashes(ref);result=diag._diagnose_pending(ref,'OPERATIONS');self.assertFalse(result.authority);self.assertEqual(before,self.hashes(ref));return result
    def test_switch_actual_commit_ack_loss(self):
        ref=self.setup_prior();original=_Sql.execute; hits=[]; results=[]; c=capture('ACK')
        with pr._open_workflow(ref) as r:
            fence=r._guard.fence
            def execute(sql,stmt,*a,**kw):
                p=fence.record['pending_intent'];ctx=fence._context
                if stmt=='COMMIT' and p and p['action']=='DAY_START_SWITCH' and p['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql and not hits:
                    original(sql,stmt,*a);hits.append(p['key']);raise sqlite3.OperationalError('SYNTHETIC SWITCH COMMIT ACK LOSS')
                return original(sql,stmt,*a,**kw)
            original_command=r.execute
            def command(name,*a,**kw):
                result=original_command(name,*a,**kw)
                if name=='day_start_switch':results.append(result)
                return result
            with patch.object(_Sql,'execute',execute),patch.object(r,'execute',command):result=day(r,lambda *args:c)
            self.assertEqual(result.status,'OPENED',result);self.assertEqual(len(hits),1);self.assertEqual(len(results),1)
            self.assertTrue(results[0].observation_only);self.assertEqual(results[0].reconciliation.state,DbState.APPLIED)
            sw=good(r.history(hits[0]));self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED');self.assertEqual(sw['after']['session'][0][3],'OPEN')
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history(hits[0])),sw);self.assertEqual(day(r,lambda *a:self.fail('unexpected fetch')).status,'ALREADY_OPEN')
        cap=backup._capture_pair(ref);self.addCleanup(shutil.rmtree,cap.path);self.assertEqual(backup._verify_capture(cap)['version'],2)
        candidate=backup._inactive_candidate(cap);self.addCleanup(shutil.rmtree,candidate.path);self.assertEqual(backup._verify_capture(candidate)['version'],2)
    def test_clean_process_death_lost_application_result(self):
        ref=self.setup_prior();value=self.kill(ref,'clean','CLEAN');self.assertEqual(value[1],'OPENED')
        with pr._open_workflow(ref) as r:
            view=good(r._day_start_view('NV01'));self.assertEqual([s[3] for s in view['sessions']],['CLOSED','OPEN'])
            self.assertEqual(day(r,lambda *a:self.fail('unexpected fetch')).status,'ALREADY_OPEN')
            sw=good(r.history(value[2][-1]));self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED')
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM work_sessions').fetchone(),(2,));self.assertEqual(con.execute('SELECT count(*) FROM work_executions WHERE day=?',(TODAY.isoformat(),)).fetchone(),(1,))
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)]);self.assertFalse(con.execute('PRAGMA foreign_key_check').fetchall())
    def test_switch_process_death_after_apply_before_terminal(self):
        ref=self.setup_prior();value=self.kill(ref,'apply','SWITCH_APPLY');result=self.diagnose(ref)
        self.assertEqual((result.key,result.outcome),(value[1],'APPLIED_HISTORY'));self.assertEqual(result.evidence['after']['previous_session'][0][3],'CLOSED');self.assertEqual(result.evidence['after']['session'][0][3],'OPEN');self.blocked(ref)
    def test_switch_process_death_mid_transaction(self):
        ref=self.setup_prior();self.kill(ref,'journal','SWITCH_JOURNAL');before=self.hashes(ref)
        self.assertTrue(list(ref.path.glob('*-journal')))
        with patch('logistics_core.database._connect') as connect:
            with self.assertRaises(BoundaryError):diag._diagnose_pending(ref,'OPERATIONS')
            connect.assert_not_called()
        self.assertEqual(before,self.hashes(ref));self.blocked(ref)
    def test_death_during_supplement_no_pending_not_recovered(self):
        ref=self.setup_prior();self.kill(ref,'supplement','SUPPLEMENT');record=pb._read_file(ref.path/pf._NAMES['OPERATIONS']);self.assertIsNone(record['pending_intent']);self.assertNotEqual(record['state'],'CLEAN')
        result=self.diagnose(ref);self.assertEqual((result.key,result.outcome,result.barrier),(None,'UNKNOWN','ACTIVE_OR_UNCONFIRMED'));self.blocked(ref)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM work_sessions').fetchone(),(1,));self.assertEqual(con.execute('SELECT count(*) FROM work_executions WHERE day=?',(TODAY.isoformat(),)).fetchone(),(0,));self.assertFalse(con.execute('PRAGMA foreign_key_check').fetchall())

    def test_supplement_and_rollover_commit_ack_loss(self):
        from logistics_core.identifiers import WorkKind
        ref=self.create();a,b=obs('A'),obs('B');fresh=replace(a,response_ref='NEXT_A',version=2)
        first=_make_capture('NV01','SYN-T2-MISS',ACQUIRED+timedelta(seconds=1),('A','B'),(b,))
        full=_make_capture('NV01','SYN-T2-FULL',ACQUIRED+timedelta(seconds=2),('A','B'),(fresh,b))
        provider=t1.Provider(first,full);original=_Sql.execute;hits=[];receipts=[]
        with pr._open_workflow(ref) as r:
            frozen,_,_,_=fixture.DayStartControlTests.prepare(self,r,(a,),WorkKind.P)
            fence=r._guard.fence
            def execute(sql,stmt,*args,**kw):
                p=fence.record['pending_intent'];ctx=fence._context
                if stmt=='COMMIT' and p and p['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql:
                    action=p['action'];args_plan=p['intent']['args']
                    if ((action=='FINISH_DAY_START_QUERY' and args_plan.get('capture_sha256')==full.sha256) or action=='FINISH_CLOSE_CYCLE') and action not in hits:
                        original(sql,stmt,*args);hits.append(action);raise sqlite3.OperationalError('SYNTHETIC COMMIT ACK LOSS')
                return original(sql,stmt,*args,**kw)
            original_command=r.execute
            def command(name,*args,**kw):
                out=original_command(name,*args,**kw)
                if getattr(out,'observation_only',False) and not out.existing:receipts.append(out)
                return out
            with patch.object(_Sql,'execute',execute),patch.object(r,'execute',command): result=day(r,provider)
            self.assertEqual(result.status,'OPENED',result);self.assertEqual(hits,['FINISH_DAY_START_QUERY','FINISH_CLOSE_CYCLE']);self.assertEqual(len(receipts),2)
            self.assertTrue(all(x.reconciliation.state is DbState.APPLIED for x in receipts));self.assertEqual(len(provider.calls),2)
            self.assertEqual(good(r.history('CMD_FREEZE')),frozen);self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
            saved={k:good(r.history(k)) for k in result.applied_commands}
        with pr._open_workflow(ref) as r:
            self.assertEqual({k:good(r.history(k)) for k in saved},saved);self.assertEqual(day(r,lambda *args:self.fail('unexpected fetch')).status,'ALREADY_OPEN')
        cap=backup._capture_pair(ref);self.addCleanup(shutil.rmtree,cap.path);self.assertEqual(backup._verify_capture(cap)['version'],2)
