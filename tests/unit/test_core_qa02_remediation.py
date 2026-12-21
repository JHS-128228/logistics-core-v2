"""QA02-F01–F03: real disposable DB, control faults, latest evidence, recovery."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from logistics_core import database as dbm, operation_store as osm
from logistics_core._db_boundary import BoundaryError
from logistics_core.backup import create_backup
from logistics_core.event_log import EventLog, work_view
from logistics_core.paths import PathLayout, PathMode

WORK = 'NV01-20261130-Q01'
P = osm.SyntheticPlan(WORK,'STEP_FIRST','ITEM_A',0,42)
ID = WORK+'-D001'


def busy():
    exc=sqlite3.OperationalError('synthetic busy')
    exc.sqlite_errorcode=sqlite3.SQLITE_BUSY
    return exc


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':'))


class RemediationTests(unittest.TestCase):
    def setUp(self):
        self.store=osm.OperationStore()
        self.assertTrue(self.store.initialize().ok)
        self.addCleanup(self.dispose,self.store._db)

    def dispose(self, db):
        # Test-only disposal after explicitly closed handles. Product hold is
        # tested separately; this is not a recovery procedure.
        if not db._removed:
            db._root.cleanup()
            db._removed=True

    def sql(self, statement, params=()):
        con=sqlite3.connect(self.store.path,isolation_level=None)
        try:
            cur=con.cursor()
            try:
                cur.execute(statement,params)
                return cur.fetchall()
            finally:
                cur.close()
        finally:
            con.close()

    def counts(self):
        return tuple(self.sql('SELECT COUNT(*) FROM '+table)[0][0]
                     for table in ('synthetic_item','operation_registry','audit_trail'))

    def cached(self,status,opid,phases):
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            r=self.store.submit_with_retry(P)
            connect.assert_not_called()
        self.assertIs(r.result.status,status)
        self.assertEqual(r.result.operation_id,opid)
        self.assertEqual([a.phase for a in r.attempts],phases)
        return r

    def log(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        layout=PathLayout(Path(tmp.name),PathMode.TEST);layout.logs_dir.mkdir(parents=True)
        return EventLog(layout,'naver',WORK+'-E01')

    def commit_fault(self, number, exc, confirmed=False):
        real=dbm._Sql.execute;count=0
        def fault(sql,stmt,params=(),**kw):
            nonlocal count
            if stmt=='COMMIT':
                count+=1
                if count==number:
                    real(sql,stmt,params,**(kw if confirmed else {}))
                    raise exc
            return real(sql,stmt,params,**kw)
        return patch.object(dbm._Sql,'execute',fault)

    def test_cancel_callback_before_first_no_stale_result(self):
        cancel=threading.Event()
        with patch.object(cancel,'is_set',side_effect=RuntimeError),patch.object(dbm,'_connect') as connect:
            r=self.store.submit_with_retry(P,cancel_event=cancel)
            connect.assert_not_called()
        self.assertEqual(r.stop_reason,'CANCEL_DEPENDENCY_ERROR')
        self.assertEqual(r.attempts,())
        self.assertIsNone(r.result.operation_id)
        self.assertEqual(self.counts(),(0,0,0))
        self.assertIs(self.cached(osm.OperationStatus.HELD,None,[]),r)

    def test_preentry_interrupt_does_not_reuse_initialization_result(self):
        old=self.store._db.last_result
        with patch.object(self.store._db,'_run',side_effect=KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        self.assertIs(self.store._db.last_result,old)
        self.cached(osm.OperationStatus.HELD,None,[])
        self.assertEqual(self.counts(),(0,0,0))

    def test_interrupt_and_rollback_response_failure(self):
        real=dbm._Sql.execute
        def fault(sql,stmt,params=(),**kw):
            if stmt.startswith('INSERT INTO audit_trail'):
                raise KeyboardInterrupt()
            if stmt=='ROLLBACK':
                real(sql,stmt,params,**kw)
                raise sqlite3.OperationalError('rollback response lost')
            return real(sql,stmt,params,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        r=self.cached(osm.OperationStatus.UNKNOWN,ID,['REGISTER','APPLY'])
        self.assertTrue(r.result.application.rollback_error)
        self.assertTrue(self.store.cleanup_blocked)
        self.assertEqual(self.counts(),(0,1,0))

    def test_registration_control_error_logged_with_id(self):
        cancel=threading.Event();log=self.log()
        with patch.object(cancel,'is_set',side_effect=[False,RuntimeError()]):
            r=self.store.submit_with_retry(P,cancel_event=cancel,event_log=log)
        self.assertEqual(self.counts(),(0,1,0))
        self.assertTrue(self.store.cleanup_blocked)
        row=json.loads(log.path.read_text(encoding='utf-8'))
        self.assertEqual(row['stop_reason'],'CANCEL_DEPENDENCY_ERROR')
        self.assertIn('실행 중단 여부 확인 실패',work_view(row)['cause'])
        self.assertIs(self.cached(osm.OperationStatus.HELD,ID,['REGISTER']),r)

    def test_interrupt_in_registration_confirmed(self):
        with self.commit_fault(1,KeyboardInterrupt(),confirmed=True):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        r=self.cached(osm.OperationStatus.HELD,ID,['REGISTER'])
        self.assertEqual(r.stop_reason,'DB_EXECUTION_INTERRUPTED')
        self.assertEqual(self.counts(),(0,1,0))
        self.assertTrue(self.store.cleanup_blocked)

    def test_interrupt_in_registration_unknown_id_not_guessed(self):
        with self.commit_fault(1,KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        self.cached(osm.OperationStatus.UNKNOWN,None,['REGISTER'])
        self.assertEqual(self.counts(),(0,1,0));self.assertTrue(self.store.cleanup_blocked)
        with self.assertRaises(BoundaryError):self.store.reconcile(P)

    def test_interrupt_after_registration_control(self):
        cancel=threading.Event()
        with patch.object(cancel,'is_set',side_effect=[False,KeyboardInterrupt()]):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P,cancel_event=cancel)
        self.cached(osm.OperationStatus.HELD,ID,['REGISTER'])
        self.assertEqual(self.counts(),(0,1,0))

    def test_apply_confirmed_system_exit(self):
        with self.commit_fault(2,SystemExit(5),confirmed=True):
            with self.assertRaises(SystemExit):self.store.submit_with_retry(P)
        r=self.cached(osm.OperationStatus.APPLIED,ID,['REGISTER','APPLY'])
        self.assertEqual(r.result.evidence.after_value,42)
        self.assertFalse(r.ok);self.assertEqual(self.counts(),(1,1,1))

    def test_apply_interrupt_unknown(self):
        with self.commit_fault(2,KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        self.cached(osm.OperationStatus.UNKNOWN,ID,['REGISTER','APPLY'])
        self.assertEqual(self.counts(),(1,1,1));self.assertTrue(self.store.cleanup_blocked)

    def test_lost_apply_control_error_before_observation(self):
        cancel=threading.Event();log=self.log()
        with self.commit_fault(2,sqlite3.OperationalError('lost')),patch.object(cancel,'is_set',side_effect=[False,False,RuntimeError()]):
            r=self.store.submit_with_retry(P,cancel_event=cancel,event_log=log)
        self.assertIs(self.cached(osm.OperationStatus.UNKNOWN,ID,['REGISTER','APPLY']),r)
        self.assertFalse(r.result.reconciled);self.assertEqual(r.stop_reason,'CANCEL_DEPENDENCY_ERROR')
        self.assertEqual(self.counts(),(1,1,1));self.assertTrue(self.store.cleanup_blocked)

    def test_interrupt_during_observation(self):
        real=dbm._Sql.execute;commits=0
        def fault(sql,stmt,params=(),**kw):
            nonlocal commits
            if stmt=='COMMIT':
                commits+=1
                if commits==2:
                    real(sql,stmt,params);raise sqlite3.OperationalError('lost')
            if stmt=='PRAGMA quick_check':raise KeyboardInterrupt()
            return real(sql,stmt,params,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        r=self.cached(osm.OperationStatus.UNKNOWN,ID,['REGISTER','APPLY','OBSERVE'])
        self.assertIs(r.result.observation,r.attempts[-1].result)
        self.assertFalse(r.result.reconciled);self.assertTrue(self.store.cleanup_blocked)
        self.assertEqual(self.counts(),(1,1,1))

    def test_interrupt_after_accepted_observation(self):
        real=self.store.reconcile
        def observed_then_interrupt(plan):
            self.assertTrue(real(plan).reconciled)
            raise KeyboardInterrupt()
        with self.commit_fault(2,sqlite3.OperationalError('lost')),patch.object(self.store,'reconcile',side_effect=observed_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        r=self.cached(osm.OperationStatus.APPLIED,ID,['REGISTER','APPLY','OBSERVE'])
        self.assertTrue(r.result.reconciled);self.assertIsNotNone(r.result.evidence)
        self.assertEqual(self.counts(),(1,1,1));self.assertFalse(self.store.cleanup_blocked)

    def test_apply_confirmed_interrupt_and_close_error(self):
        original=dbm._connect;calls=0
        class Proxy:
            def __init__(self,conn):self.conn=conn
            def __getattr__(self,name):return getattr(self.conn,name)
            def close(self):
                self.conn.close();raise sqlite3.OperationalError('synthetic close response lost')
        def connect(*args):
            nonlocal calls
            calls+=1
            conn=original(*args)
            return Proxy(conn) if calls==2 else conn
        with self.commit_fault(2,KeyboardInterrupt(),confirmed=True),patch.object(dbm,'_connect',side_effect=connect):
            with self.assertRaises(KeyboardInterrupt):self.store.submit_with_retry(P)
        r=self.cached(osm.OperationStatus.APPLIED,ID,['REGISTER','APPLY'])
        self.assertTrue(r.result.application.cleanup_errors);self.assertTrue(self.store.cleanup_blocked)
        with self.assertRaises(BoundaryError):self.store.cleanup()

    def repeated_uncertainty(self, *, cancel=None, expire=False):
        real=dbm._Sql.execute;commits=0;now=[100.0]
        def fault(sql,stmt,params=(),**kw):
            nonlocal commits
            if stmt=='COMMIT':
                commits+=1
                if commits==2:raise busy()
                if commits==4:
                    real(sql,stmt,params)
                    if expire:now[0]=161.0
                    raise sqlite3.OperationalError('second lost')
            return real(sql,stmt,params,**kw)
        log=self.log()
        with patch.object(dbm._Sql,'execute',fault),patch.object(osm.time,'monotonic',side_effect=lambda:now[0]),patch.object(osm.time,'sleep'):
            r=self.store.submit_with_retry(P,cancel_event=cancel,event_log=log)
        self.assertIs(self.cached(osm.OperationStatus.UNKNOWN,ID,['REGISTER','APPLY','OBSERVE','APPLY']),r)
        self.assertFalse(r.result.reconciled);self.assertIsNone(r.result.observation)
        self.assertEqual(self.counts(),(1,1,1));self.assertTrue(self.store.cleanup_blocked)
        row=json.loads(log.path.read_text(encoding='utf-8'))
        self.assertFalse(row['reconciled']);self.assertNotIn('대사 확인',work_view(row)['message'])
        self.assertNotIn('DB 반영 DB 반영',work_view(row)['message'])
        return r

    def test_second_uncertainty_cancel_before_observation(self):
        cancel=threading.Event()
        with patch.object(cancel,'is_set',side_effect=[False,False,False,False,True]),patch.object(cancel,'wait',return_value=False):
            r=self.repeated_uncertainty(cancel=cancel)
        self.assertEqual(r.stop_reason,'CANCELLED')

    def test_second_uncertainty_deadline_before_observation(self):
        r=self.repeated_uncertainty(expire=True)
        self.assertEqual(r.stop_reason,'DEADLINE')

    def test_second_uncertainty_control_error_before_observation(self):
        cancel=threading.Event()
        with patch.object(cancel,'is_set',side_effect=[False,False,False,False,RuntimeError()]),patch.object(cancel,'wait',return_value=False):
            r=self.repeated_uncertainty(cancel=cancel)
        self.assertEqual(r.stop_reason,'CANCEL_DEPENDENCY_ERROR')

    def apply_history(self):
        self.assertTrue(self.store.submit_with_retry(P).ok)
        self.assertTrue(self.store.submit(osm.SyntheticPlan(WORK,'STEP_NOOP','ITEM_A',1,42)).ok)
        self.assertTrue(self.store.submit(osm.SyntheticPlan(WORK,'STEP_NEXT','ITEM_A',1,88)).ok)

    def reject_backup(self):
        # capture candidate only for deterministic test teardown
        original=dbm.DisposableDatabase
        def factory(**kw):
            d=original(**kw);self.addCleanup(self.dispose,d);return d
        before=self.store.path.read_bytes()
        with patch.object(dbm,'DisposableDatabase',side_effect=factory):
            with self.assertRaisesRegex(BoundaryError,'BACKUP_RECOVERY_EVIDENCE_MISMATCH'):create_backup(self.store)
        self.assertTrue(self.store.cleanup_blocked)
        self.assertEqual(self.store.path.read_bytes(),before)
        self.assertEqual(self.sql('PRAGMA integrity_check'),[('ok',)])

    def test_historical_noop_and_latest_value_valid(self):
        self.apply_history()
        b=create_backup(self.store);self.addCleanup(b.cleanup)
        r=b.restore();self.addCleanup(r.cleanup)
        self.assertEqual(b.verify().counts,(1,3,2))
        self.assertEqual(r.verify().counts,(1,3,2))
        self.assertEqual(r.info.generation,b.info.generation+1)

    def test_missing_audit_rejected(self):
        self.apply_history();self.sql('DELETE FROM audit_trail WHERE operation_id=?',(ID,))
        self.reject_backup()

    def test_altered_audit_rejected(self):
        self.apply_history();self.sql("UPDATE audit_trail SET before_json='{}' WHERE operation_id=?",(ID,))
        self.reject_backup()

    def test_registry_digest_mismatch_rejected(self):
        self.apply_history();self.sql('UPDATE operation_registry SET result_sha256=? WHERE operation_id=?',('0'*64,ID))
        self.reject_backup()

    def test_latest_data_mismatch_rejected(self):
        self.apply_history();self.sql('UPDATE synthetic_item SET value=99')
        self.reject_backup()

    def test_orphan_item_rejected(self):
        self.apply_history();self.sql("INSERT INTO synthetic_item VALUES('ITEM_EXTRA',7,1)")
        self.reject_backup()

    def test_noop_wrong_historical_value_rejected(self):
        self.apply_history()
        noop=WORK+'-D002'
        plan=osm.SyntheticPlan(WORK,'STEP_NOOP','ITEM_A',1,77).canonical()
        text=canonical({'before_value':77,'before_version':1,'after_value':77,'after_version':1,'changed':False})
        self.sql('UPDATE operation_registry SET plan_json=?,plan_sha256=?,result_json=?,result_sha256=? WHERE operation_id=?',
                 (plan,hashlib.sha256(plan.encode()).hexdigest(),text,hashlib.sha256(text.encode()).hexdigest(),noop))
        self.reject_backup()

    def test_history_chain_inconsistent_despite_valid_local_digest(self):
        self.apply_history()
        next_id=WORK+'-D003'
        body=json.loads(self.sql('SELECT result_json FROM operation_registry WHERE operation_id=?',(next_id,))[0][0])
        body['before_value']=77
        text=canonical(body)
        self.sql('UPDATE operation_registry SET result_json=?,result_sha256=? WHERE operation_id=?',(text,hashlib.sha256(text.encode()).hexdigest(),next_id))
        self.sql('UPDATE audit_trail SET before_json=? WHERE operation_id=?',(canonical({'value':77,'version':1}),next_id))
        self.reject_backup()


if __name__=='__main__':unittest.main()
