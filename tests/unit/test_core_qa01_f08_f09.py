"""Producer/consumer contract regression for QA01-F08/F09 (synthetic only)."""
from dataclasses import replace
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from logistics_core.event_log import EventLog, LogError, work_view
from logistics_core.paths import PathLayout, PathMode
from logistics_core.raw_store import (ContentDisposition, PublicationState,
                                      ResponsePurpose, save_response)
from logistics_core.retry import (Budget, Dependencies, Status, CONTROL_FAILURE_CODES,
                                  FILE_RETRY_STOP_REASONS)

EX = 'NV01-20261130-Q02-E01'
ATT = EX + '-REQ001-A01'
BODY = b'{"synthetic":true}'


def boom(*_):
    raise OSError(errno.EIO, 'synthetic private exception text')


class StorageLogContractTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.layout = PathLayout(Path(tmp.name), PathMode.TEST)
        self.layout.logs_dir.mkdir(parents=True)
        (self.layout.root/'data/naver/raw/logistics_core').mkdir(parents=True)
        self.log = EventLog(self.layout, 'naver', EX)

    def save(self, budget=None, **kwargs):
        deps = dict(monotonic=lambda: 0, wait=lambda _: False)
        deps.update(kwargs)
        return save_response(self.layout, 'naver', ATT, datetime.now(timezone.utc),
                             BODY, ContentDisposition.ORIGINAL,
                             budget if budget is not None else Budget(100,0,3),
                             Dependencies(**deps), purpose=ResponsePurpose.ORDER_RESPONSE)

    def check_row(self, result, reason, count, error, first=None, last=None):
        self.assertEqual(result.retry.stop_reason, reason)
        self.assertEqual(result.error_code, error)
        row = self.log.storage(result, ATT)
        self.assertEqual((row['retry_stop_reason'],row['attempt_count'],row['error_code'],
                          row['first_storage_error_code'],row['last_storage_error_code']),
                         (reason,count,error,first,last))
        self.assertEqual(row['outcome'],result.retry.status.value)
        self.assertEqual(row['publication_state'],result.publication_state.value)
        rows = [json.loads(line) for line in self.log.path.read_text(encoding='utf-8').splitlines()]
        self.assertEqual(rows[-1],row)
        self.assertEqual(row['schema_version'],1)
        self.assertNotIn('synthetic private exception text',str(rows))
        return row

    def transient(self):
        return patch('logistics_core.raw_store.os.fsync',side_effect=OSError(errno.EBUSY,'synthetic private exception text'))

    def test_clock_before_first_attempt(self):
        r=self.save(monotonic=boom)
        row=self.check_row(r,'CLOCK_DEPENDENCY_ERROR',0,'CLOCK_DEPENDENCY_ERROR')
        self.assertFalse((self.layout.root/r.target_ref).exists())
        self.assertIn('시간 확인 실패',work_view(row)['cause'])

    def test_cancel_before_first_attempt(self):
        r=self.save(cancelled=boom)
        row=self.check_row(r,'CANCEL_DEPENDENCY_ERROR',0,'CANCEL_DEPENDENCY_ERROR')
        self.assertIn('중단 여부 확인 실패',work_view(row)['cause'])

    def test_clock_after_failed_io(self):
        with self.transient() as m:
            r=self.save(monotonic=unittest.mock.Mock(side_effect=[0,0,OSError('synthetic private exception text')]))
        row=self.check_row(r,'CLOCK_DEPENDENCY_ERROR',1,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')
        self.assertEqual(m.call_count,1)
        self.assertIn('일시적 파일',work_view(row)['cause'])
        self.assertIn('시간 확인 실패',work_view(row)['cause'])

    def test_cancel_after_failed_io(self):
        with self.transient():
            r=self.save(cancelled=unittest.mock.Mock(side_effect=[False,OSError('synthetic private exception text')]))
        self.check_row(r,'CANCEL_DEPENDENCY_ERROR',1,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')

    def test_wait_failure(self):
        with self.transient() as m:
            r=self.save(wait=boom)
        row=self.check_row(r,'WAIT_DEPENDENCY_ERROR',1,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')
        self.assertEqual(m.call_count,1)
        self.assertIn('대기 처리 실패',work_view(row)['cause'])

    def test_budget_exhaustion(self):
        with self.transient() as m:
            r=self.save(Budget(100,0,1))
        row=self.check_row(r,'ATTEMPT_BUDGET',1,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')
        self.assertEqual(m.call_count,1)
        self.assertIn('실행 예산 소진',work_view(row)['cause'])
        self.assertIn('실행 이력',work_view(row)['next_action'])

    def test_max_attempts(self):
        with self.transient() as m:
            r=self.save(Budget(100,0,10))
        self.check_row(r,'MAX_ATTEMPTS',3,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')
        self.assertEqual(m.call_count,3)

    def test_deadline_before_wait(self):
        with self.transient():
            r=self.save(Budget(.5,0,3))
        self.check_row(r,'DEADLINE_BEFORE_WAIT',1,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')

    def test_deadline_before_attempt(self):
        r=self.save(Budget(0,0,3))
        self.check_row(r,'DEADLINE',0,'DEADLINE')

    def test_cancelled_during_wait(self):
        with self.transient():
            r=self.save(wait=lambda _:True)
        self.check_row(r,'CANCELLED_DURING_WAIT',1,'TEMPORARY_IO','TEMPORARY_IO','TEMPORARY_IO')
        self.assertIs(r.retry.status,Status.CANCELLED)

    def test_cancelled_before_attempt(self):
        r=self.save(cancelled=lambda:True)
        self.check_row(r,'CANCELLED',0,'CANCELLED')

    def test_first_last_io_differ(self):
        with patch('logistics_core.raw_store.os.fsync',side_effect=[OSError(errno.EBUSY,'private'),OSError(errno.ENOSPC,'private')]):
            r=self.save()
        self.check_row(r,'NOT_RETRYABLE',2,'STORAGE_IO_ERROR','TEMPORARY_IO','STORAGE_IO_ERROR')

    def test_success_after_transient_retains_history(self):
        real=os.fsync
        calls=[]
        def once(fd):
            calls.append(fd)
            if len(calls)==1: raise OSError(errno.EBUSY,'private')
            return real(fd)
        with patch('logistics_core.raw_store.os.fsync',side_effect=once):
            r=self.save()
        row=self.check_row(r,'SUCCESS',2,None,'TEMPORARY_IO','TEMPORARY_IO')
        self.assertIs(r.publication_state,PublicationState.PUBLISHED)
        self.assertEqual((self.layout.root/row['raw_ref']).read_bytes(),BODY)
        self.assertIsNone(work_view(row)['cause'])

    def test_record_failure_after_published(self):
        r=self.save(record=boom)
        row=self.check_row(r,'ATTEMPT_RECORD_FAILED',1,'ATTEMPT_RECORD_FAILED')
        self.assertIs(r.publication_state,PublicationState.PUBLISHED)
        self.assertIn('API 재호출 금지',work_view(row)['next_action'])

    def test_uncertain_and_record_failure(self):
        with patch('logistics_core.raw_store.os.link',side_effect=boom) as m:
            r=self.save(record=boom)
        row=self.check_row(r,'ATTEMPT_RECORD_FAILED',1,'PUBLISH_UNCERTAIN','PUBLISH_UNCERTAIN','PUBLISH_UNCERTAIN')
        self.assertEqual(m.call_count,1)
        self.assertIs(r.publication_state,PublicationState.UNCERTAIN)
        self.assertIsNone(row['raw_ref'])
        v=work_view(row)
        self.assertIn('기록 실패',v['cause'])
        self.assertIn('자동 재저장',v['next_action'])

    def test_collision_and_old_schema_view(self):
        self.assertTrue(self.save().success)
        r=self.save()
        row=self.check_row(r,'NOT_RETRYABLE',1,'TARGET_EXISTS','TARGET_EXISTS','TARGET_EXISTS')
        old={k:v for k,v in row.items() if k not in ('retry_stop_reason','attempt_count','first_storage_error_code','last_storage_error_code')}
        self.assertEqual(work_view(old),work_view(row))

    def test_unknown_codes_rejected_without_append(self):
        r=self.save(Budget(100,0,0))
        before=self.log.path.read_bytes()
        for altered in (replace(r,error_code='synthetic-private'),replace(r,retry=replace(r.retry,stop_reason='synthetic-private')),replace(r,first_storage_error_code='synthetic-private'),replace(r,last_storage_error_code='synthetic-private')):
            with self.subTest():
                with self.assertRaises(LogError): self.log.storage(altered,ATT)
        self.assertEqual(self.log.path.read_bytes(),before)

    def test_control_vocabulary_shared(self):
        self.assertEqual(CONTROL_FAILURE_CODES,{'CLOCK_DEPENDENCY_ERROR','CANCEL_DEPENDENCY_ERROR','DELAY_DEPENDENCY_ERROR','WAIT_DEPENDENCY_ERROR'})
        self.assertTrue(CONTROL_FAILURE_CODES <= FILE_RETRY_STOP_REASONS)


if __name__=='__main__': unittest.main()
