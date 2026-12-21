import errno
import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from dataclasses import replace

from logistics_core.event_log import EventLog, LogError, Outcome, Stage, Operation, AuditKind, work_view
from logistics_core.paths import PathLayout, PathMode
from logistics_core.raw_store import save_response, ResponsePurpose, ContentDisposition
from logistics_core.errors import ErrorFacts, ErrorKind, Safety
from logistics_core.retry import (AttemptOutcome, Budget, Dependencies, OperationContext, RetryPolicy, Status, execute)

CODE='NV01-20261130-Q01-E01'
REQ=CODE+'-REQ001'
ATT=REQ+'-A01'

class LogTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.layout=PathLayout(Path(self.temp.name),PathMode.TEST)
        self.layout.logs_dir.mkdir(parents=True)
        (self.layout.root/'data/naver/raw/logistics_core').mkdir(parents=True)
        self.log=EventLog(self.layout,'naver',CODE)
    def rows(self):
        return [json.loads(x) for x in self.log.path.read_text(encoding='utf-8').splitlines()]
    def emit(self, **kw): return self.log.execution(Stage.WORK,Outcome.STARTED,**kw)
    def budget(self): return Budget(time.monotonic()+30,20,20)
    def deps(self, **kw): return Dependencies(wait=lambda _:False,jitter=lambda:0,**kw)
    def ctx(self,safety=Safety.READ): return OperationContext(CODE.rsplit('-',1)[0],CODE,REQ,safety)
    def store(self, deps=None):
        return save_response(self.layout,'naver',ATT,datetime.now(timezone.utc),b'{"test":true}',ContentDisposition.ORIGINAL,self.budget(),deps,purpose=ResponsePurpose.ORDER_RESPONSE)
    def test_sequence(self):
        self.emit(); self.log.execution(Stage.WORK,Outcome.SUCCEEDED)
        self.assertEqual([r['event_seq'] for r in self.rows()],[1,2]); self.assertTrue(self.rows()[0]['occurred_at'].endswith('+00:00'))
    def test_path(self): self.assertEqual(self.log.path.relative_to(self.layout.logs_dir).as_posix(),'20261130/NV01/Q01-E01.jsonl')
    def test_new_execution(self):
        self.emit(); old=self.log.path.read_bytes(); other=EventLog(self.layout,'naver',CODE[:-2]+'02'); other.execution(Stage.WORK,Outcome.STARTED)
        self.assertEqual(old,self.log.path.read_bytes()); self.assertNotEqual(other.path,self.log.path)
    def test_collision(self):
        self.emit(); old=self.log.path.read_bytes()
        with self.assertRaisesRegex(LogError,'LOG_EXISTS'): EventLog(self.layout,'naver',CODE)
        self.assertEqual(old,self.log.path.read_bytes())
    def test_wrong_channel(self):
        with self.assertRaises(LogError): EventLog(self.layout,'coupang',CODE)
    def test_wrong_code(self):
        with self.assertRaises(LogError): EventLog(self.layout,'naver','../'+CODE)
    def test_live_unconnected(self):
        with self.assertRaisesRegex(LogError,'LIVE_ACCESS_NOT_ENABLED'): EventLog(PathLayout(self.layout.root,PathMode.LIVE),'naver',CODE)
    def test_long_path(self):
        with self.assertRaisesRegex(LogError,'PATH_TOO_LONG'): EventLog(self.layout,'naver','NV'+'1'*250+'-20261130-Q01-E01')
    def test_bad_request(self):
        with self.assertRaises(LogError): self.log.api(REQ.replace('E01','E02'),1,Operation.QUERY,Outcome.SUCCEEDED)
        self.assertEqual(self.rows(),[])
    def test_missing_values(self):
        r=self.log.api(REQ,1,Operation.QUERY,Outcome.UNKNOWN)
        self.assertIsNone(r['http_status']); self.assertIsNone(r['elapsed_ms']); self.assertIsNone(r['raw_ref'])
    def test_bad_status(self):
        with self.assertRaises(LogError): self.log.api(REQ,1,Operation.QUERY,Outcome.SUCCEEDED,http_status=999)
    def test_free_method(self):
        with self.assertRaises(LogError): self.log.api(REQ,1,Operation.QUERY,Outcome.FAILED,method='secret')
    def test_no_free_payload(self):
        with self.assertRaises(TypeError): self.log.execution(Stage.WORK,Outcome.STARTED,payload={'secret':'secret'})
    def test_invalid_count(self):
        with self.assertRaises(LogError): self.log.execution(Stage.QUERY,Outcome.SUCCEEDED,count=True)
    def test_work_view(self):
        r=self.log.execution(Stage.QUERY,Outcome.SUCCEEDED,count=12)
        self.assertEqual(work_view(r)['message'],'주문조회 완료 (12건)'); self.assertEqual(len(self.rows()),1)
    def test_debug_hidden(self): self.assertIsNone(work_view(self.log.diagnostic(Stage.QUERY)))
    def test_critical(self): self.assertEqual(self.log.error(Stage.WORK,ErrorKind.UNKNOWN,Outcome.BLOCKED,critical=True)['level'],'CRITICAL')
    def test_invalid_error_outcome(self):
        with self.assertRaises(LogError): self.log.error(Stage.WORK,ErrorKind.UNKNOWN,Outcome.SUCCEEDED)
    def test_api_success_not_work_success(self):
        r=self.log.api(REQ,1,Operation.QUERY,Outcome.SUCCEEDED,http_status=200); self.assertIsNone(work_view(r))
        self.log.execution(Stage.WORK,Outcome.FAILED); self.assertEqual(self.rows()[-1]['outcome'],'FAILED')
    def test_audit_notice(self): self.assertFalse(self.log.audit_notice(AuditKind.DB_APPLIED,Outcome.SUCCEEDED)['durable_audit'])
    def test_transient_open(self):
        real=__import__('os').open; calls=[]
        def once(*a,**k):
            calls.append(1)
            if len(calls)==1: raise OSError(errno.EBUSY,'secret')
            return real(*a,**k)
        with patch('logistics_core.event_log.os.open',side_effect=once): self.emit(budget=self.budget(),dependencies=self.deps())
        self.assertEqual(len(calls),2); self.assertEqual(len(self.rows()),1)
    def test_transient_exhaustion(self):
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.EBUSY,'secret')) as m:
            with self.assertRaisesRegex(LogError,'LOG_OPEN_TRANSIENT'): self.emit(budget=self.budget(),dependencies=self.deps())
        self.assertEqual(m.call_count,3); self.assertEqual(self.rows(),[])
    def test_permanent_open(self):
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.ENOSPC,'secret')) as m:
            with self.assertRaisesRegex(LogError,'LOG_OPEN_FAILED'): self.emit(budget=self.budget(),dependencies=self.deps())
        self.assertEqual(m.call_count,1)
    def test_uncertain_fsync(self):
        with patch('logistics_core.event_log.os.fsync',side_effect=OSError(errno.EBUSY,'secret')) as m:
            with self.assertRaisesRegex(LogError,'LOG_APPEND_UNCERTAIN'): self.emit(budget=self.budget(),dependencies=self.deps())
        self.assertEqual(m.call_count,1); old=self.log.path.read_bytes()
        with self.assertRaisesRegex(LogError,'LOG_WRITER_BLOCKED'): self.emit()
        self.assertEqual(old,self.log.path.read_bytes())
    def test_partial_write(self):
        import os
        real=os.write
        with patch('logistics_core.event_log.os.write',side_effect=lambda fd,data:real(fd,data[:5])):
            with self.assertRaisesRegex(LogError,'LOG_APPEND_UNCERTAIN'): self.emit()
        self.assertEqual(len(self.log.path.read_bytes()),5)
    def test_no_recursive_record(self):
        self.emit(budget=self.budget(),dependencies=self.deps(record=lambda _:self.fail('recursive')))
    def test_retry_callback(self):
        calls=[]
        def op(n,_):
            calls.append(n)
            return AttemptOutcome.fail(ErrorFacts(ErrorKind.HTTP,http_status=503)) if n==1 else AttemptOutcome.ok()
        r=execute(op,self.ctx(),RetryPolicy.READ_RETRY,self.budget(),self.deps(record=self.log.record_attempt))
        self.assertEqual(r.status,Status.SUCCEEDED); self.assertEqual(calls,[1,2]); self.assertEqual([r['outcome'] for r in self.rows()],['FAILED','SUCCEEDED'])
    def test_auth_refresh(self):
        r=execute(lambda n,_:AttemptOutcome.fail(ErrorFacts(ErrorKind.HTTP,http_status=401,token_expired_confirmed=True)) if n==1 else AttemptOutcome.ok(),self.ctx(),RetryPolicy.READ_RETRY,self.budget(),self.deps(record=self.log.record_attempt),refresh_auth=lambda *_:AttemptOutcome.ok())
        self.assertEqual(r.status,Status.SUCCEEDED); self.assertEqual([x['role'] for x in self.rows()],['REQUEST','AUTH_REFRESH','REQUEST'])
    def test_callback_failure(self):
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.EBUSY,'secret')) as m:
            r=execute(lambda *_:AttemptOutcome.ok(),self.ctx(),RetryPolicy.READ_RETRY,self.budget(),self.deps(record=self.log.record_attempt))
        self.assertEqual(r.status,Status.BLOCKED); self.assertEqual(m.call_count,1)
    def test_mutation_callback_failure(self):
        calls=[]
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.ENOSPC,'secret')):
            r=execute(lambda *_:(calls.append(1),AttemptOutcome.ok())[1],self.ctx(Safety.EXTERNAL_MUTATION),RetryPolicy.NO_REPLAY,self.budget(),self.deps(record=self.log.record_attempt))
        self.assertEqual(r.status,Status.VERIFY_REQUIRED); self.assertEqual(calls,[1])
    def test_commit_callback_failure(self):
        c=OperationContext(self.log.work_code,CODE,ATT,Safety.LOCAL_REPLAY_SAFE)
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.ENOSPC,'secret')):
            r=execute(lambda *_:AttemptOutcome.ok(),c,RetryPolicy.DB_RETRY,self.budget(),self.deps(record=self.log.record_attempt))
        self.assertEqual(r.status,Status.COMMIT_CHECK_REQUIRED)
    def test_storage_reference(self):
        r=self.store(self.deps(record=self.log.record_attempt)); self.assertTrue(r.success)
        row=self.log.storage(r,ATT); self.assertEqual(row['sha256'],r.stored.sha256); self.assertEqual(row['raw_ref'],r.stored.relative_path); self.assertEqual(len(self.rows()),2)
    def test_storage_blocked_published(self):
        r=self.store(self.deps(record=lambda _: (_ for _ in ()).throw(ValueError('secret'))))
        self.assertFalse(r.success); self.assertIsNotNone(r.stored)
        row=self.log.storage(r,ATT); self.assertTrue(row['published']); self.assertEqual(row['outcome'],'BLOCKED')
    def test_storage_wrong_ref(self):
        r=self.store(); bad=replace(r,published_response=replace(r.stored,relative_path='../secret.json'))
        with self.assertRaises(LogError): self.log.storage(bad,ATT)
    def test_auth_raw_forbidden(self):
        r=self.store()
        with self.assertRaises(LogError): self.log.api(REQ,1,Operation.AUTH,Outcome.SUCCEEDED,raw_ref=r.stored.relative_path)
    def test_file_replaced(self):
        self.log.path.rename(self.log.path.with_suffix('.old')); self.log.path.write_bytes(b'other')
        with self.assertRaisesRegex(LogError,'LOG_FILE_CHANGED'): self.emit()
        self.assertEqual(self.log.path.read_bytes(),b'other')
    def test_link(self):
        target=self.layout.logs_dir/'20261201'; other=self.layout.root/'other'; other.mkdir()
        try: target.symlink_to(other,target_is_directory=True)
        except OSError: self.skipTest('symlink unavailable')
        with self.assertRaises(LogError): EventLog(self.layout,'naver',CODE.replace('20261130','20261201'))
        self.assertEqual(list(other.iterdir()),[])
    def test_mutation_view_next_action(self):
        row=self.log.error(Stage.MUTATION,ErrorKind.MUTATION_UNKNOWN,Outcome.VERIFY_REQUIRED)
        self.assertIn('재전송 금지',work_view(row)['next_action'])
