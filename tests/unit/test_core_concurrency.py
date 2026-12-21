"""CORE-07: deterministic real thread/process competition in synthetic roots."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import multiprocessing as mp
import os
import sqlite3
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from logistics_core.account_gate import AccountGate, AccountBusy
from logistics_core._db_boundary import BoundaryError
from logistics_core.retry import (execute, Budget, OperationContext, RetryPolicy,
                                  Status, AttemptOutcome, Dependencies)
from logistics_core.errors import Safety
from logistics_core.paths import PathLayout, PathMode
from logistics_core.raw_store import (save_response, ContentDisposition, ResponsePurpose,
                                      PublicationState)
from logistics_core.event_log import EventLog, Stage, Outcome, LogError

WORK='NV01-20261130-Q01'
EX=WORK+'-E01'
ATT=EX+'-REQ001-A01'


def _gate_worker(gate, code, ready, release, pipe):
    try:
        with gate.hold(code):
            pipe.send('ACQUIRED')
            ready.set()
            if not release.wait(15):
                raise RuntimeError('TIMEOUT')
    except AccountBusy:
        pipe.send('BUSY')
    finally:
        pipe.close()


def _owner_worker(gate, pipe):
    try:
        gate.cleanup()
    except BoundaryError as exc:
        pipe.send(str(exc))
    finally:
        pipe.close()


def _save(root, body=b'{}', code=ATT, disposition=ContentDisposition.ORIGINAL):
    return save_response(PathLayout(Path(root),PathMode.TEST),'naver',code,
        datetime(2026,11,30,tzinfo=timezone.utc),body,disposition,
        Budget(time.monotonic()+30,0,3),purpose=ResponsePurpose.ORDER_RESPONSE)


def _raw_worker(root, ready, release, pipe):
    original=os.link
    def paused(a,b):
        ready.set()
        if not release.wait(15):
            raise OSError('synthetic timeout')
        return original(a,b)
    try:
        with patch('logistics_core.raw_store.os.link',side_effect=paused):
            r=_save(root)
        pipe.send((r.success,r.error_code))
    finally:
        pipe.close()


class GateTests(unittest.TestCase):
    def setUp(self):
        self.gate=AccountGate(('NV01','NV02','CP01'))
        self.addCleanup(self.gate.cleanup)
        self.ctx=mp.get_context('spawn')

    def launch(self, fn, args):
        recv, send=self.ctx.Pipe(duplex=False)
        p=self.ctx.Process(target=fn,args=(*args,send))
        p.start(); send.close()
        self.addCleanup(recv.close)
        self.addCleanup(self.stop,p)
        return p,recv

    @staticmethod
    def stop(p):
        if p.is_alive(): p.terminate()
        p.join(10)
        if p.is_alive(): raise RuntimeError('WORKER_NOT_TERMINATED')
        p.close()

    def receive(self, pipe):
        self.assertTrue(pipe.poll(20),'worker did not respond')
        return pipe.recv()

    def test_same_account_across_work_date_kind_thread(self):
        def attempt():
            with self.gate.hold('NV01-20261201-F01-E01'):
                return True
        with self.gate.hold(WORK):
            with ThreadPoolExecutor(1) as pool:
                with self.assertRaisesRegex(AccountBusy,'ACCOUNT_BUSY'):
                    pool.submit(attempt).result(5)
        self.assertTrue(attempt())

    def test_other_accounts_independent(self):
        with self.gate.hold(WORK),self.gate.hold('NV02-20261130-P01'),self.gate.hold('CP01'):
            pass

    def test_exception_releases(self):
        with self.assertRaises(OSError):
            with self.gate.hold(WORK): raise OSError('synthetic business failure')
        with self.gate.hold(WORK): pass

    def test_invalid_unregistered_account(self):
        with self.assertRaises(BoundaryError):
            with self.gate.hold('NV99'): pass
        with self.assertRaises(ValueError):
            with self.gate.hold('../NV01'): pass

    def test_held_scope_cannot_cleanup(self):
        with self.gate.hold(WORK):
            with self.assertRaises(AccountBusy): self.gate.cleanup()
            self.assertTrue(self.gate._roots['NV01'].db.exists())

    def test_process_conflict_and_independence(self):
        ready=self.ctx.Event(); release=self.ctx.Event(); release.set()
        with self.gate.hold(WORK):
            p,pipe=self.launch(_gate_worker,(self.gate,'NV01-20261201-F01',ready,release))
            self.assertEqual(self.receive(pipe),'BUSY'); p.join(20); self.assertEqual(p.exitcode,0)
            p2,pipe2=self.launch(_gate_worker,(self.gate,'CP01',ready,release))
            self.assertEqual(self.receive(pipe2),'ACQUIRED'); p2.join(20); self.assertEqual(p2.exitcode,0)
        with self.gate.hold(WORK): pass

    def test_process_exit_releases_native_lock(self):
        ready=self.ctx.Event(); release=self.ctx.Event()
        p,pipe=self.launch(_gate_worker,(self.gate,WORK,ready,release))
        self.assertEqual(self.receive(pipe),'ACQUIRED'); self.assertTrue(ready.wait(5))
        with self.assertRaises(AccountBusy):
            with self.gate.hold(WORK): pass
        with self.assertRaises(AccountBusy): self.gate.cleanup()
        p.terminate(); p.join(20); self.assertFalse(p.is_alive())
        with self.gate.hold(WORK): pass

    def test_child_cannot_cleanup(self):
        p,pipe=self.launch(_owner_worker,(self.gate,))
        self.assertEqual(self.receive(pipe),'GATE_OWNER_REQUIRED'); p.join(20); self.assertEqual(p.exitcode,0)


class DatabaseCompetitionTests(unittest.TestCase):
    def test_two_real_connections_apply_same_registered_work_once(self):
        from logistics_core import database as dbm
        from logistics_core.operation_store import OperationStore, SyntheticPlan
        store=OperationStore(); self.addCleanup(store.cleanup)
        self.assertTrue(store.initialize().ok)
        plan,text,digest=store._plan(SyntheticPlan(WORK,'STEP_RACE','ITEM_RACE',0,42))
        registered=store._db._run(store._register_action(plan,text,digest))
        self.assertTrue(registered.ok)
        operation=registered.value[0]
        apply=store._apply_action(plan,text,digest,operation)
        # Exercise the actual internal SQL algorithm with two native connections.
        # Full public multi-owner attach remains a CORE-09 requirement.
        first_written=threading.Event(); second_busy=threading.Event(); first_done=threading.Event()
        def worker(first):
            conn=dbm._connect(store.path,False)
            errors=[]; sql=dbm._Sql(conn,errors)
            try:
                sql.execute('PRAGMA foreign_keys=ON')
                if first:
                    sql.execute('BEGIN IMMEDIATE')
                    result=apply(sql)
                    first_written.set()
                    if not second_busy.wait(10): raise RuntimeError('NO_CONTENTION')
                    sql.execute('COMMIT'); first_done.set()
                else:
                    if not first_written.wait(10): raise RuntimeError('NO_FIRST_WRITE')
                    with self.assertRaises(sqlite3.OperationalError) as caught:
                        sql.execute('BEGIN IMMEDIATE')
                    self.assertEqual(caught.exception.sqlite_errorcode,sqlite3.SQLITE_BUSY)
                    second_busy.set()
                    if not first_done.wait(10): raise RuntimeError('NO_COMMIT')
                    sql.execute('BEGIN IMMEDIATE'); result=apply(sql); sql.execute('COMMIT')
                self.assertEqual(errors,[])
                return result
            finally:
                try:
                    if conn.in_transaction: sql.execute('ROLLBACK')
                finally:
                    conn.close()
        with ThreadPoolExecutor(2) as pool:
            first=pool.submit(worker,True); second=pool.submit(worker,False)
            a,b=first.result(25),second.result(25)
        self.assertEqual(a[0],b[0]); self.assertFalse(a[1]); self.assertTrue(b[1])
        snapshot=store._db._run(lambda sql:(sql.execute('SELECT value,version FROM synthetic_item')[0],sql.execute('SELECT COUNT(*) FROM audit_trail')[0],sql.execute('SELECT COUNT(*) FROM operation_registry')[0]),read_only=True)
        self.assertTrue(snapshot.ok); self.assertEqual(snapshot.value,([(42,1)],[(1,)],[(1,)]))


class RetryConcurrencyTests(unittest.TestCase):
    def runop(self, fn, budget=None, ex=EX):
        return execute(fn,OperationContext(ex.rsplit('-',1)[0],ex,ex+'-REQ001',Safety.READ),
                       RetryPolicy.READ_RETRY,budget or Budget(time.monotonic()+30,5,5))

    def test_same_execution_fresh_budget_nested_thread(self):
        seen=[]
        def outer(*_):
            with ThreadPoolExecutor(1) as pool:
                result=pool.submit(self.runop,lambda *_:seen.append('inner') or AttemptOutcome.ok()).result(5)
            self.assertEqual(result.stop_reason,'NESTED_RETRY'); return AttemptOutcome.ok()
        self.assertEqual(self.runop(outer).status,Status.SUCCEEDED); self.assertEqual(seen,[])

    def test_same_budget_different_execution(self):
        b=Budget(time.monotonic()+30,5,5)
        def outer(*_):
            with ThreadPoolExecutor(1) as pool:
                result=pool.submit(self.runop,lambda *_:AttemptOutcome.ok(),b,'CP01-20261130-Q01-E01').result(5)
            self.assertEqual(result.status,Status.BLOCKED); return AttemptOutcome.ok()
        self.assertEqual(self.runop(outer,b).status,Status.SUCCEEDED); self.assertEqual(b.network_remaining,4)

    def test_independent_execution_and_budget(self):
        def outer(*_):
            with ThreadPoolExecutor(1) as pool:
                result=pool.submit(self.runop,lambda *_:AttemptOutcome.ok(),None,'CP01-20261130-Q01-E01').result(5)
            self.assertEqual(result.status,Status.SUCCEEDED); return AttemptOutcome.ok()
        self.assertEqual(self.runop(outer).status,Status.SUCCEEDED)

    def test_guard_released_after_base_exception(self):
        def interrupt(*_): raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt): self.runop(interrupt)
        self.assertEqual(self.runop(lambda *_:AttemptOutcome.ok()).status,Status.SUCCEEDED)


class RawConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.base=self.root/'data/naver/raw/logistics_core'; self.base.mkdir(parents=True)

    def test_real_process_suffix_and_redaction_conflict(self):
        ctx=mp.get_context('spawn'); ready=ctx.Event(); release=ctx.Event(); recv,send=ctx.Pipe(False)
        p=ctx.Process(target=_raw_worker,args=(self.root,ready,release,send)); p.start(); send.close()
        try:
            self.assertTrue(ready.wait(20),'worker did not reach publish')
            for body,disp in ((b'not json',ContentDisposition.ORIGINAL),(b'{}',ContentDisposition.REDACTED)):
                r=_save(self.root,body,disposition=disp)
                self.assertFalse(r.success); self.assertEqual(r.error_code,'TARGET_EXISTS')
            # A different request attempt is independent even while first publishes.
            self.assertTrue(_save(self.root,b'other',code=ATT[:-2]+'02').success)
            release.set(); self.assertTrue(recv.poll(20)); self.assertEqual(recv.recv(),(True,None)); p.join(20)
            self.assertEqual(p.exitcode,0)
            self.assertEqual(len(list(self.base.rglob('REQ001-A01.*'))),1)
            self.assertEqual(list(self.base.rglob('*.claim')),[])
        finally:
            release.set()
            if p.is_alive(): p.terminate()
            p.join(20); p.close(); recv.close()

    def test_uncertain_claim_preserved_no_second_publication(self):
        with patch('logistics_core.raw_store.os.link',side_effect=OSError('synthetic')):
            r=_save(self.root)
        self.assertEqual(r.publication_state,PublicationState.UNCERTAIN)
        self.assertEqual(len(list(self.base.rglob('*.claim'))),1)
        r2=_save(self.root,b'not json'); self.assertEqual(r2.error_code,'TARGET_EXISTS')
        self.assertEqual(list(self.base.rglob('*.bin')),[])

    def test_post_publish_directory_swap_never_success(self):
        original=os.link
        def relocate(a,b):
            original(a,b)
            parent=Path(a).parent
            parent.rename(parent.with_name(parent.name+'-moved'))
            parent.mkdir()
        with patch('logistics_core.raw_store.os.link',side_effect=relocate): r=_save(self.root)
        self.assertFalse(r.success); self.assertEqual(r.publication_state,PublicationState.UNCERTAIN)
        self.assertEqual(r.error_code,'PUBLISH_UNCERTAIN'); self.assertEqual(len(list(self.base.rglob('*.claim'))),1)
        # Same-user path swap cannot be prevented by pathname pre/post checks.
        self.assertEqual(len(list(self.base.rglob('REQ001-A01.json'))),1)

    def test_log_path_loss_after_write_blocks_writer(self):
        layout=PathLayout(self.root,PathMode.TEST); layout.logs_dir.mkdir(parents=True)
        log=EventLog(layout,'naver',EX)
        with patch('logistics_core.event_log._check_dir',side_effect=[None, OSError('synthetic')]):
            with self.assertRaisesRegex(LogError,'LOG_APPEND_UNCERTAIN'):
                log.execution(Stage.WORK,Outcome.STARTED)
        with self.assertRaisesRegex(LogError,'LOG_WRITER_BLOCKED'):
            log.execution(Stage.WORK,Outcome.STARTED)


if __name__=='__main__': unittest.main()
