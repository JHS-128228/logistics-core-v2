"""Real whole-app restart tests with trusted local receipt, no live paths."""
from datetime import date
from pathlib import Path
import json
import tempfile
import copy
import multiprocessing as mp
import os
import unittest
from unittest.mock import patch

from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core.database import DbState, _Sql
from logistics_core import database as dbm
from logistics_core.identifiers import WorkKind
from logistics_core.workflow_store import WorkflowStore
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.backup import _snapshot

DAY=date(2026,11,30)
Q='NV01-20261130-Q01'


def _begin(r,key='CMD_BEGIN',account='NV01'):
    return r.execute('begin',key,account,DAY,WorkKind.Q)


def _finish(r,key='CMD_FINISH',account='NV01'):
    return r.execute('finish_query',key,account+'-20261130-Q01-E01','EVIDENCE_OK',0)


def _app(receipt,mode,pipe):
    # New app process; no existing coordinator or WorkflowStore object passed.
    with WorkflowRuntime.open(receipt) as r:
        if mode=='after_apply':
            result=_begin(r)
            if not result.ok: os._exit(98)
            os._exit(91)
        if mode=='before_commit':
            original=_Sql.execute
            def execute(sql,statement,*a,**k):
                result=original(sql,statement,*a,**k)
                if statement.startswith('INSERT INTO audit_trail'):os._exit(93)
                return result
            with patch.object(_Sql,'execute',execute):_begin(r)
            os._exit(99)
        if mode=='after_reserve':
            with patch.object(WorkflowStore,'_command',side_effect=lambda *a,**k:os._exit(92)):
                _begin(r)
            os._exit(99)
        if mode=='normal':
            pipe.send((_begin(r),_finish(r)))
        elif mode=='observe':
            pipe.send(r.history('CMD_BEGIN'))
        elif mode=='finish':
            pipe.send(_finish(r))
    pipe.close()


class _FailedClose:
    def __init__(self,conn):self.conn=conn
    def __getattr__(self,name):return getattr(self.conn,name)
    def close(self):raise OSError('synthetic close failure')


def _close_failed_app(receipt,pipe,leave):
    retained=[]; original=dbm._connect
    def connect(path,read_only):
        wrapped=_FailedClose(original(path,read_only));retained.append(wrapped);return wrapped
    with WorkflowRuntime.open(receipt) as r:
        with patch.object(dbm,'_connect',side_effect=connect):
            observed=r.history('CMD_BEGIN')
        if not observed.cleanup_errors:os._exit(97)
    # Context exited, but the DB connection was not closed. Native owner
    # lease must remain held, with no GC dependency, until process exit.
    pipe.send('QUARANTINED');pipe.close();leave.wait(30);os._exit(0)


def _persist_creator(path):
    with WorkflowRuntime.create() as r:
        with open(path,'x',encoding='utf-8') as f:
            json.dump(r.receipt,f);f.flush();os.fsync(f.fileno())
        if not _begin(r).ok:os._exit(96)
        os._exit(91)


def _persist_reader(path,pipe):
    with open(path,encoding='utf-8') as f:receipt=json.load(f)
    with WorkflowRuntime.open(receipt) as r:pipe.send(r.history('CMD_BEGIN'))
    pipe.close()


class RuntimeTests(unittest.TestCase):
    def create(self):
        with WorkflowRuntime.create() as r:
            return r.receipt

    def spawn(self,receipt,mode,expected=0):
        ctx=mp.get_context('spawn'); recv,send=ctx.Pipe(duplex=False)
        p=ctx.Process(target=_app,args=(receipt,mode,send)); p.start(); send.close()
        try:
            self.assertTrue(recv.poll(35))
            try: result=recv.recv()
            except EOFError: result=None
            p.join(20); self.assertFalse(p.is_alive()); self.assertEqual(p.exitcode,expected)
            return result
        finally:
            if p.is_alive(): p.terminate(); p.join(10)
            if not p.is_alive(): p.close()
            recv.close()

    def test_whole_app_clean_restart_preserves_work_and_no_replay(self):
        ref=self.create(); first=self.spawn(ref,'normal')
        self.assertTrue(all(r.ok for r in first))
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(_begin(r).value,first[0].value)
            self.assertEqual(r.history('CMD_FINISH').value,first[1].value)
            rows=r._store.state().value
            self.assertEqual(len(rows['operation_registry']),2)
            r.cleanup()

    def test_whole_app_exit_after_commit_recovers_same_operation(self):
        ref=self.create(); self.spawn(ref,'after_apply',91)
        obs=self.spawn(ref,'observe'); self.assertTrue(obs.ok)
        self.assertEqual(obs.value['operation_id'],Q+'-D001')
        self.assertTrue(self.spawn(ref,'finish').ok)
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(_begin(r).value,obs.value)
            self.assertEqual(len(r._store.state().value['operation_registry']),2)
            r.cleanup()

    def test_whole_app_exit_after_reserve_blocks_same_account_and_cleanup(self):
        ref=self.create(); self.spawn(ref,'after_reserve',92)
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(r.history('CMD_BEGIN').state,DbState.UNKNOWN)
            self.assertEqual(_begin(r).error,'DISPATCH_ALREADY_RESERVED')
            self.assertEqual(_begin(r,'CMD_NEW').error,'UNRESOLVED_DISPATCH')
            # Other account independent within verified same scope.
            self.assertTrue(_begin(r,'CMD_CP','CP01').ok)
            self.assertTrue(_finish(r,'CMD_CP_DONE','CP01').ok)
            self.assertEqual(len(r._store.state().value['operation_registry']),2)
            with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_DISPATCH'):r.cleanup()

    def test_whole_app_exit_before_commit_preserves_uncertain_database(self):
        ref=self.create();self.spawn(ref,'before_commit',93)
        try:
            with WorkflowRuntime.open(ref) as r:
                self.assertEqual(r.history('CMD_BEGIN').state,DbState.UNKNOWN)
                self.assertEqual(_begin(r).error,'DISPATCH_ALREADY_RESERVED')
                with self.assertRaises(BoundaryError):r.cleanup()
        except BoundaryError as exc:
            # Hot journal is outside the currently approved fixed-file root;
            # no implicit SQLite write/recovery or deletion is authorized.
            self.assertEqual(str(exc),'UNEXPECTED_ROOT_ENTRY')

    def test_live_owner_cannot_be_replaced(self):
        with WorkflowRuntime.create() as r:
            with self.assertRaises(AccountBusy):
                with WorkflowRuntime.open(r.receipt):pass
            r.cleanup()

    def test_duplicate_key_changed_plan_rejected(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(_begin(r).ok); self.assertTrue(_finish(r).ok)
            self.assertEqual(_begin(r,account='CP01').error,'WORKFLOW_COMMAND_CONFLICT')
            self.assertEqual(len(r._store.state().value['operation_registry']),2)
            r.cleanup()

    def test_positive_nonapplication_terminal_not_reused(self):
        with WorkflowRuntime.create() as r:
            bad=r.execute('begin','CMD_BAD','NV01',DAY,WorkKind.P)
            self.assertFalse(bad.ok); self.assertTrue(bad.nonapply_confirmed)
            self.assertEqual(r.execute('begin','CMD_BAD','NV01',DAY,WorkKind.P).error,'DISPATCH_NOT_APPLIED_TERMINAL')
            self.assertTrue(_begin(r).ok); self.assertTrue(_finish(r).ok); r.cleanup()

    def test_receipt_path_injection_rejected(self):
        with WorkflowRuntime.create() as r:
            ref=r.receipt; ref['database']['name']='../../CompanyData'
            with self.assertRaisesRegex(BoundaryError,'INVALID_SCOPE_RECEIPT'):
                with WorkflowRuntime.open(ref):pass
            r.cleanup()

    def test_other_scope_locks_not_valid_for_database(self):
        a=self.create(); b=self.create(); mixed=copy.deepcopy(a); mixed['locks']=b['locks']
        with self.assertRaisesRegex(BoundaryError,'RUNTIME_RECEIPT_MISMATCH'):
            with WorkflowRuntime.open(mixed):pass
        for ref in (a,b):
            with WorkflowRuntime.open(ref) as r:r.cleanup()

    def test_historical_success_readable_after_later_unresolved_reservation(self):
        with WorkflowRuntime.create() as r:
            ref=r.receipt; self.assertTrue(_begin(r).ok); first=_finish(r)
            self.assertTrue(first.ok)
            with patch.object(WorkflowStore,'_command',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):_begin(r,'CMD_LATER')
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(r.history('CMD_FINISH').value,first.value)
            self.assertEqual(_begin(r,'CMD_LATER').error,'DISPATCH_ALREADY_RESERVED')
            self.assertEqual(_begin(r,'CMD_NEW').error,'UNRESOLVED_DISPATCH')

    def test_creator_process_exit_and_receipt_file_recovery(self):
        ctx=mp.get_context('spawn')
        with tempfile.TemporaryDirectory(prefix='core09-receipt-') as d:
            path=str(Path(d)/'receipt.json')
            p=ctx.Process(target=_persist_creator,args=(path,));p.start()
            try:
                p.join(35);self.assertFalse(p.is_alive());self.assertEqual(p.exitcode,91)
            finally:
                if p.is_alive():p.terminate();p.join(10)
                if not p.is_alive():p.close()
            recv,send=ctx.Pipe(duplex=False);p=ctx.Process(target=_persist_reader,args=(path,send));p.start();send.close()
            try:
                self.assertTrue(recv.poll(35));result=recv.recv();self.assertTrue(result.ok);self.assertTrue(result.observation_only)
                p.join(20);self.assertEqual(p.exitcode,0)
            finally:
                if p.is_alive():p.terminate();p.join(10)
                if not p.is_alive():p.close()
                recv.close()
            with open(path,encoding='utf-8') as f:ref=json.load(f)
            with WorkflowRuntime.open(ref) as r:
                self.assertTrue(_begin(r).existing);self.assertTrue(_finish(r).ok);r.cleanup()

    def test_connection_close_uncertainty_retains_native_owner_lease(self):
        ref=self.create();ctx=mp.get_context('spawn');leave=ctx.Event();recv,send=ctx.Pipe(duplex=False)
        p=ctx.Process(target=_close_failed_app,args=(ref,send,leave));p.start();send.close()
        try:
            self.assertTrue(recv.poll(35));self.assertEqual(recv.recv(),'QUARANTINED')
            with self.assertRaises(AccountBusy):
                with WorkflowRuntime.open(ref):pass
        finally:
            leave.set();p.join(20)
            if p.is_alive():p.terminate();p.join(10)
            self.assertFalse(p.is_alive());self.assertEqual(p.exitcode,0);p.close();recv.close()
        with WorkflowRuntime.open(ref) as r:r.cleanup()

    def test_same_owner_unknown_commit_keeps_prior_history(self):
        with WorkflowRuntime.create() as r:
            ref=r.receipt;self.assertTrue(_begin(r).ok);first=_finish(r);self.assertTrue(first.ok)
            original=_Sql.execute;flag={'audit':False}
            def execute(sql,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO audit_trail'):flag['audit']=True
                if statement=='COMMIT' and flag['audit']:
                    original(sql,statement);raise OSError('synthetic ACK loss')
                return original(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):
                result=_begin(r,'CMD_LATER')
            self.assertEqual(result.state,DbState.UNKNOWN)
            self.assertEqual(r.history('CMD_FINISH').value,first.value)
            self.assertTrue(r.history('CMD_LATER').observation_only)
            with self.assertRaises(BoundaryError):_begin(r,'CMD_NEW')
        with WorkflowRuntime.open(ref) as r:
            self.assertTrue(_begin(r,'CMD_LATER').existing)
            self.assertTrue(r.execute('finish_query','CMD_LATER_DONE','NV01-20261130-Q02-E01','EVIDENCE_OK',0).ok)
            r.cleanup()

    def test_managed_single_reconciliation_after_commit_response_lost(self):
        with WorkflowRuntime.create() as r:
            original=_Sql.execute;flag={'audit':False,'injected':False}
            def execute(sql,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO audit_trail'):flag['audit']=True
                if statement=='COMMIT' and flag['audit'] and not flag['injected']:
                    flag['injected']=True;original(sql,statement);raise OSError('ACK lost')
                return original(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):result=_begin(r)
            self.assertTrue(result.ok);self.assertTrue(result.observation_only)
            self.assertEqual(result.reconciliation.prior.state,DbState.UNKNOWN)
            self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(result.value['operation_id'],Q+'-D001')
            self.assertTrue(_begin(r).existing);self.assertTrue(_finish(r).ok);r.cleanup()

    def test_managed_confirmed_commit_rollback_preserves_terminal_evidence(self):
        with WorkflowRuntime.create() as r:
            original=_Sql.execute;flag={'audit':False,'injected':False}
            def execute(sql,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO audit_trail'):flag['audit']=True
                if statement=='COMMIT' and flag['audit'] and not flag['injected']:
                    flag['injected']=True;raise OSError('before commit')
                return original(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):result=_begin(r,'CMD_FAIL')
            self.assertEqual(result.state,DbState.NOT_APPLIED);self.assertTrue(result.nonapply_confirmed)
            self.assertEqual(result.reconciliation.state,DbState.NOT_APPLIED)
            self.assertEqual(_begin(r,'CMD_FAIL').error,'DISPATCH_NOT_APPLIED_TERMINAL')
            self.assertTrue(_begin(r).ok);self.assertTrue(_finish(r).ok);r.cleanup()

    def test_managed_rollover_scope_and_independent_account(self):
        def cmd(r,name,*a,**k):
            value=r.execute(name,*a,**k);self.assertTrue(value.ok,value);return value.value
        with WorkflowRuntime.create() as r:
            ref=r.receipt
            self.assertTrue(_begin(r).ok);self.assertTrue(_finish(r).ok)
            self.assertTrue(_begin(r,'CMD_CP','CP01').ok);self.assertTrue(_finish(r,'CMD_CP_DONE','CP01').ok)
            work=cmd(r,'begin','CMD_PART','NV01',DAY,WorkKind.P)['work'];execution=work+'-E01'
            cmd(r,'freeze','CMD_FREEZE',execution,['TARGET_A','TARGET_B'],'EVIDENCE_FREEZE')
            cmd(r,'revise','CMD_REVISE',execution,1,{'TARGET_A':'ELIGIBLE','TARGET_B':'HELD'},'EVIDENCE_HOLD')
            cmd(r,'pause','CMD_PAUSE',execution,'EVIDENCE_PAUSE')
        with WorkflowRuntime.open(ref) as r:
            next_day=date(2026,12,1);e=cmd(r,'begin_rollover','CMD_NEXT','NV01',next_day)['work']+'-E01'
            view=r.rollover_view('NV01');self.assertTrue(view.ok)
            resolution={work:{'evidence':'EVIDENCE_CONFIRMED','targets':{'TARGET_A':'CARRIED_FORWARD','TARGET_B':'EXCLUDED'}}}
            body=cmd(r,'finish_rollover','CMD_ROLLOVER',e,view.value['digest'],'EVIDENCE_PRIOR','EVIDENCE_TODAY',0,resolution)
            self.assertEqual(body['after']['previous']['session'][0][3],'CLOSED')
            self.assertEqual(r.history('CMD_FREEZE').value['after']['revisions'][0][0],work)
            self.assertEqual(r.rollover_view('CP01').value['snapshot']['session'][0][3],'OPEN')
            w=cmd(r,'begin','CMD_FINAL','NV01',next_day,WorkKind.F)['work']
            cmd(r,'finish_close','CMD_FINAL_DONE',w+'-E01','EVIDENCE_FINAL',empty=True)
            b=r.backup();b.cleanup();r.cleanup()

    def test_backup_snapshot_includes_dispatches_and_rejects_missing_evidence(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(_begin(r).ok); self.assertTrue(_finish(r).ok)
            before=r._store._db._run(_snapshot,read_only=True)
            self.assertTrue(before.ok)
            r._store._db._run(lambda sql:sql.execute("DELETE FROM workflow_dispatches WHERE command_key='CMD_BEGIN'"))
            after=r._store._db._run(_snapshot,read_only=True)
            self.assertFalse(after.ok); self.assertEqual(after.error,'DISPATCH_EVIDENCE_MISSING')

    def test_cleanup_refuses_unresolved_reservation_even_if_work_succeeded(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(_begin(r).ok); self.assertTrue(_finish(r).ok)
            with patch.object(WorkflowStore,'_command',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):_begin(r,'CMD_LATER')
            with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_DISPATCH'):r.cleanup()
            self.assertFalse(r._store._db._run(_snapshot,read_only=True).ok)

if __name__=='__main__':unittest.main()
