"""F10: known path failures must not be presented as unknown (synthetic only)."""
from dataclasses import replace
from datetime import datetime, timezone
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from logistics_core.event_log import EventLog, LogError, work_view
from logistics_core.paths import PathLayout, PathMode, PathError
from logistics_core.raw_store import save_response, ContentDisposition, ResponsePurpose
from logistics_core.retry import Budget, Dependencies

class PathWorkViewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.layout = PathLayout(Path(tmp.name), PathMode.TEST)
        self.layout.logs_dir.mkdir(parents=True)
        self.base = self.layout.root/'data/naver/raw/logistics_core'
        self.base.mkdir(parents=True)
        self.execution = 'NV01-20261130-Q01-E01'
        self.attempt = self.execution+'-REQ001-A01'
        self.log = EventLog(self.layout,'naver',self.execution)

    def save(self):
        return save_response(self.layout,'naver',self.attempt,datetime.now(timezone.utc),b'{}',
            ContentDisposition.ORIGINAL,Budget(100,0,3),Dependencies(monotonic=lambda:0),
            purpose=ResponsePurpose.ORDER_RESPONSE)

    def check(self,result,code,word):
        self.assertFalse(result.success)
        self.assertEqual(result.error_code,code)
        row = self.log.storage(result,self.attempt)
        view = work_view(row)
        self.assertEqual(row['error_code'],code)
        self.assertIn(word,view['cause'])
        self.assertNotIn('원인 미확인',view['cause'])
        self.assertTrue(view['next_action'])
        self.assertNotIn(str(self.layout.root),str(view))
        return row

    def test_missing_path(self):
        self.base.rmdir()
        self.check(self.save(),'PATH_NOT_FOUND','존재하지 않음')

    def test_wrong_type(self):
        self.base.rmdir(); self.base.write_bytes(b'synthetic')
        self.check(self.save(),'PATH_WRONG_TYPE','유형 불일치')

    def test_other_known_path_codes(self):
        cases = {'PATH_ACCESS_ERROR':'접근 실패','ROOT_NOT_DIRECTORY':'디렉터리가 아님',
            'PATH_TOO_LONG':'길이 제한','UNSAFE_DIRECTORY':'링크',
            'INVALID_PATH_COMPONENT':'구성 요소','INVALID_ABSOLUTE_PATH':'절대경로',
            'LIVE_ACCESS_NOT_ENABLED':'미활성화','LIVE_PATH_NOT_APPROVED':'승인되지 않은',
            'LIVE_LINK_OR_REPARSE_POINT':'재분석 지점','PATH_OUTSIDE_ROOT':'범위 이탈'}
        for code,word in cases.items():
            with self.subTest(code=code),patch('logistics_core.raw_store._ensure_dirs',side_effect=PathError(code)):
                self.check(self.save(),code,word)

    def test_unknown_rejected(self):
        self.base.rmdir(); result = self.save(); before = self.log.path.read_bytes()
        with self.assertRaises(LogError):
            self.log.storage(replace(result,error_code='SYNTHETIC_UNKNOWN'),self.attempt)
        self.assertEqual(self.log.path.read_bytes(),before)

    def test_old_row_projection(self):
        self.base.rmdir(); row = self.check(self.save(),'PATH_NOT_FOUND','존재하지 않음')
        old = {k:v for k,v in row.items() if k not in ('retry_stop_reason','attempt_count','first_storage_error_code','last_storage_error_code')}
        self.assertEqual(work_view(row),work_view(old))

    def test_unknown_legacy_not_invented(self):
        self.base.rmdir(); row = self.check(self.save(),'PATH_NOT_FOUND','존재하지 않음')
        row['error_code']='LEGACY_UNKNOWN'; row.pop('retry_stop_reason',None)
        self.assertIn('원인 미확인',work_view(row)['cause'])
