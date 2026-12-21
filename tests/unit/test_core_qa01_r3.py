"""QA01 F05–F07: synthetic data only; no API or operating data."""
import errno
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from logistics_core.paths import PathLayout, PathMode
from logistics_core.event_log import EventLog, LogError, Outcome, Stage, work_view
from logistics_core.errors import ErrorFacts, ErrorKind, Safety
from logistics_core.retry import AttemptOutcome, Budget, Dependencies, OperationContext, RetryPolicy, Status, execute
from logistics_core.raw_store import save_response, ContentDisposition, ResponsePurpose

EX='NV01-20261130-Q01-E01'
REQ=EX+'-REQ001'
ATT=REQ+'-A01'

class R3Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.layout=PathLayout(Path(tmp.name),PathMode.TEST)
        self.layout.logs_dir.mkdir(parents=True)
        (self.layout.root/'data/naver/raw/logistics_core').mkdir(parents=True)
        self.log=EventLog(self.layout,'naver',EX)
    def deps(self, **kwargs):
        return Dependencies(monotonic=lambda:0,wait=lambda _:False,jitter=lambda:0,**kwargs)
    def ctx(self,safety): return OperationContext(self.log.work_code,EX,REQ,safety)
    def rows(self): return [json.loads(x) for x in self.log.path.read_text(encoding='utf-8').splitlines()]
    def save(self,deps=None):
        return save_response(self.layout,'naver',ATT,datetime.now(timezone.utc),b'{"synthetic":true}',ContentDisposition.ORIGINAL,Budget(100,0,3),deps or self.deps(),purpose=ResponsePurpose.ORDER_RESPONSE)
    def emit(self,budget,deps=None): return self.log.execution(Stage.WORK,Outcome.STARTED,budget=budget,dependencies=deps or self.deps())
    def test_collision_view(self):
        self.assertTrue(self.save().success)
        v=work_view(self.log.storage(self.save(),ATT))
        self.assertIn('이미 존재',v['cause']); self.assertIn('덮어쓰기 금지',v['next_action'])
    def test_storage_access_view(self):
        for err in (errno.EACCES,errno.ENOSPC):
            with self.subTest(err=err):
                with patch('logistics_core.raw_store.os.fsync',side_effect=OSError(err,'private')):
                    result=self.save()
                v=work_view(self.log.storage(result,ATT))
                self.assertIn('권한',v['next_action']); self.assertNotIn('private',str(v))
    def test_uncertain_storage_view(self):
        with patch('logistics_core.raw_store.os.link',side_effect=OSError(errno.EIO,'private')):
            v=work_view(self.log.storage(self.save(),ATT))
        self.assertIn('미확인',v['cause']); self.assertIn('자동 재저장',v['next_action']); self.assertIn('API 재호출 금지',v['next_action'])
    def test_published_record_failure_view(self):
        def fail(_): raise OSError('private')
        r=self.save(self.deps(record=fail)); self.assertIsNotNone(r.stored)
        v=work_view(self.log.storage(r,ATT)); self.assertIn('기록 실패',v['cause']); self.assertIn('API 재호출 금지',v['next_action'])
    def test_unknown_view(self):
        v=work_view(self.log.error(Stage.QUERY,ErrorKind.UNKNOWN,Outcome.FAILED))
        self.assertIn('미확인',v['cause']); self.assertIn('임의로 재실행하지',v['next_action'])
    def test_initial_auth(self):
        r=execute(lambda *_:AttemptOutcome.ok('synthetic-secret'),self.ctx(Safety.AUTH),RetryPolicy.AUTH_RETRY,Budget(100,3,0),self.deps(record=self.log.record_attempt))
        self.assertIs(r.status,Status.SUCCEEDED); row=self.rows()[0]; self.assertEqual(row['role'],'AUTH'); self.assertIsNone(row['auth_parent_ref']); self.assertNotIn('synthetic-secret',self.log.path.read_text())
    def expired(self,n,_): return AttemptOutcome.fail(ErrorFacts(ErrorKind.HTTP,http_status=401,token_expired_confirmed=True)) if n==1 else AttemptOutcome.ok()
    def test_refresh_success(self):
        r=execute(self.expired,self.ctx(Safety.READ),RetryPolicy.READ_RETRY,Budget(100,3,0),self.deps(record=self.log.record_attempt),refresh_auth=lambda *_:AttemptOutcome.ok())
        self.assertIs(r.status,Status.SUCCEEDED); rows=self.rows(); self.assertEqual([x['role'] for x in rows],['REQUEST','AUTH_REFRESH','REQUEST']); self.assertEqual(rows[1]['auth_parent_ref'],REQ)
        self.assertEqual(len({(x['request_ref'],x['role'],x['attempt_no']) for x in rows}),3)
    def test_refresh_failed(self):
        r=execute(self.expired,self.ctx(Safety.READ),RetryPolicy.READ_RETRY,Budget(100,3,0),self.deps(record=self.log.record_attempt),refresh_auth=lambda *_:AttemptOutcome.fail(ErrorFacts(ErrorKind.HTTP,http_status=403)))
        self.assertIs(r.status,Status.FAILED); self.assertEqual([x['role'] for x in self.rows()],['REQUEST','AUTH_REFRESH']); self.assertEqual(r.stop_reason,'AUTH_REFRESH_AUTH_REJECTED')
    def test_refresh_budget(self):
        r=execute(self.expired,self.ctx(Safety.READ),RetryPolicy.READ_RETRY,Budget(100,2,0),self.deps(record=self.log.record_attempt),refresh_auth=lambda *_:self.fail('unexpected auth'))
        self.assertEqual(r.stop_reason,'AUTH_AND_READ_BUDGET_REQUIRED'); self.assertEqual(len(self.rows()),1)
    def test_budget_stop(self):
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.EBUSY,'private')) as m:
            with self.assertRaises(LogError) as e: self.emit(Budget(100,0,1))
        err=e.exception; self.assertEqual((err.code,err.stop_reason,err.first_io_code,err.last_io_code,err.attempt_count,m.call_count),('ATTEMPT_BUDGET','ATTEMPT_BUDGET','LOG_OPEN_TRANSIENT','LOG_OPEN_TRANSIENT',1,1)); self.assertFalse(err.append_uncertain)
    def test_max_attempts(self):
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.EBUSY,'private')) as m:
            with self.assertRaises(LogError) as e: self.emit(Budget(100,0,5))
        self.assertEqual((e.exception.stop_reason,e.exception.attempt_count,m.call_count),('MAX_ATTEMPTS',3,3)); self.assertEqual(e.exception.last_io_code,'LOG_OPEN_TRANSIENT')
    def test_deadline(self):
        with patch('logistics_core.event_log.os.open',side_effect=OSError(errno.EBUSY,'private')) as m:
            with self.assertRaises(LogError) as e: self.emit(Budget(.5,0,3))
        self.assertEqual((e.exception.stop_reason,m.call_count),('DEADLINE_BEFORE_WAIT',1))
    def test_cancelled(self):
        with patch('logistics_core.event_log.os.open') as m:
            with self.assertRaises(LogError) as e: self.emit(Budget(100,0,3),self.deps(cancelled=lambda:True))
        self.assertEqual((e.exception.stop_reason,e.exception.attempt_count,m.call_count),('CANCELLED',0,0)); self.assertIsNone(e.exception.last_io_code)
    def test_first_and_last_error(self):
        with patch('logistics_core.event_log.os.open',side_effect=[OSError(errno.EBUSY,'private'),OSError(errno.ENOSPC,'private')]) as m:
            with self.assertRaises(LogError) as e: self.emit(Budget(100,0,3))
        self.assertEqual((e.exception.first_io_code,e.exception.last_io_code,e.exception.stop_reason,m.call_count),('LOG_OPEN_TRANSIENT','LOG_OPEN_FAILED','NOT_RETRYABLE',2)); self.assertNotIn('private',str(e.exception))
    def test_uncertain_append(self):
        with patch('logistics_core.event_log.os.fsync',side_effect=OSError(errno.EBUSY,'private')) as m:
            with self.assertRaises(LogError) as e: self.emit(Budget(100,0,3))
        self.assertEqual((e.exception.code,e.exception.attempt_count,m.call_count),('LOG_APPEND_UNCERTAIN',1,1)); self.assertTrue(e.exception.append_uncertain)
        with self.assertRaisesRegex(LogError,'LOG_WRITER_BLOCKED'): self.log.execution(Stage.WORK,Outcome.FAILED)
