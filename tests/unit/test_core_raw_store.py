import errno
import hashlib
import os
from pathlib import Path
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from unittest.mock import patch

from logistics_core.paths import PathLayout, PathMode
from logistics_core.raw_store import (save_response, ContentDisposition as CD,
    ResponsePurpose as RP, RawStoreError)
from logistics_core.retry import Budget, Dependencies, Status


class RawStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.layout = PathLayout(self.root, PathMode.TEST)
        self.base = self.root / 'data/naver/raw/logistics_core'
        self.base.mkdir(parents=True)
        self.code = 'NV01-20261130-Q01-E01-REQ001-A01'
        self.received = datetime(2026, 11, 30, tzinfo=timezone.utc)
        self.delays = []

    def save(self, body=b'{"synthetic": true}\n', **kw):
        args = dict(layout=self.layout, channel='naver', attempt_code=self.code,
                    received_at=self.received, body=body, disposition=CD.ORIGINAL,
                    budget=Budget(time.monotonic()+30, 0, 3),
                    dependencies=Dependencies(wait=lambda d: self.delays.append(d)),
                    purpose=RP.ORDER_RESPONSE)
        args.update(kw)
        return save_response(**args)

    def files(self):
        return [p for p in self.base.rglob('*') if p.is_file()]

    def assert_saved(self, body, suffix='.json', **kw):
        r = self.save(body, **kw)
        self.assertTrue(r.success, r.error_code)
        p = self.root / r.stored.relative_path
        self.assertTrue(p.name.endswith(suffix))
        self.assertEqual(p.read_bytes(), body)
        self.assertEqual(r.stored.sha256, hashlib.sha256(body).hexdigest())
        self.assertEqual(r.stored.byte_count, len(body))
        self.assertEqual(r.stored.received_at, self.received)
        self.assertEqual(r.stored.attempt_code, kw.get('attempt_code', self.code))
        self.assertEqual(r.stored.disposition, kw.get('disposition', CD.ORIGINAL))
        return p

    def test_json_exact(self): self.assert_saved(b' {"a":1, "b":2}\r\n ')
    def test_bom(self): self.assert_saved(b'\xef\xbb\xbf{}\n')
    def test_utf16(self): self.assert_saved('{}\n'.encode('utf-16'))
    def test_non_json(self): self.assert_saved(b'<html>synthetic</html>', '.bin')
    def test_bad_json(self): self.assert_saved(b'{', '.bin')
    def test_nan_not_json(self): self.assert_saved(b'NaN', '.bin')
    def test_empty(self): self.assert_saved(b'', '.bin')
    def test_binary(self): self.assert_saved(b'\x00\xff\x00', '.bin')
    def test_redacted(self): self.assert_saved(b'{}', '.redacted.json', disposition=CD.REDACTED)
    def test_unknown_denied(self):
        with self.assertRaisesRegex(RawStoreError, 'CONTENT_NOT_APPROVED'): self.save(disposition=CD.UNKNOWN)
        self.assertEqual(self.files(), [])
    def test_forbidden_denied(self):
        with self.assertRaises(RawStoreError): self.save(disposition=CD.FORBIDDEN)
    def test_auth_denied_even_if_approved(self):
        with self.assertRaisesRegex(RawStoreError, 'RESPONSE_PURPOSE_NOT_APPROVED'): self.save(purpose=RP.AUTH_RESPONSE)
        self.assertEqual(self.files(), [])
    def test_unknown_purpose(self):
        with self.assertRaises(RawStoreError): self.save(purpose=RP.UNKNOWN)
    def test_no_response(self):
        with self.assertRaises(RawStoreError): self.save(None)
    def test_mutable(self):
        with self.assertRaises(RawStoreError): self.save(bytearray(b'{}'))
    def test_naive_time(self):
        with self.assertRaises(RawStoreError): self.save(received_at=datetime(2026,1,1))
    def test_channel_mismatch(self):
        with self.assertRaises(RawStoreError): self.save(channel='coupang')
    def test_unsupported(self):
        with self.assertRaises(RawStoreError): self.save(channel='other')
    def test_bad_id(self):
        with self.assertRaises(RawStoreError): self.save(attempt_code='../Q01')
    def test_bad_level(self):
        with self.assertRaises(RawStoreError): self.save(attempt_code='NV01-20261130-Q01-E01')
    def test_length(self):
        with self.assertRaisesRegex(RawStoreError, 'PATH_TOO_LONG'):
            self.save(attempt_code='NV01-20261130-Q01-E01-REQ'+'9'*260+'-A01')
    def test_live_unconnected(self):
        r=self.save(layout=PathLayout(self.root,PathMode.LIVE))
        self.assertEqual(r.error_code,'LIVE_ACCESS_NOT_ENABLED')
        self.assertEqual(self.files(),[])
    def test_same_content_conflict(self):
        p=self.assert_saved(b'{}'); r=self.save(b'{}')
        self.assertEqual(r.error_code,'TARGET_EXISTS'); self.assertEqual(p.read_bytes(),b'{}')
    def test_other_suffix_conflict(self):
        p=self.assert_saved(b'{}'); r=self.save(b'bad')
        self.assertEqual(r.error_code,'TARGET_EXISTS'); self.assertEqual(self.files(),[p])
    def test_redaction_collision(self):
        self.assert_saved(b'{}', '.redacted.json',disposition=CD.REDACTED)
        self.assertEqual(self.save(b'{}').error_code,'TARGET_EXISTS')
    def test_distinct_attempts(self):
        p=self.assert_saved(b'{}'); q=self.assert_saved(b'[]',attempt_code=self.code[:-2]+'02')
        self.assertNotEqual(p,q)
    def test_recovery_and_previous_day(self):
        p=self.assert_saved(b'{}'); q=self.assert_saved(b'[]',attempt_code=self.code.replace('E01','E02'))
        self.assertNotEqual(p,q); self.assertIn('20261130',q.parts)
    def test_transient_fsync_then_success(self):
        real=os.fsync; count=0
        def fail_once(fd):
            nonlocal count
            count+=1
            if count==1: raise OSError(errno.EBUSY,'private detail')
            real(fd)
        with patch('logistics_core.raw_store.os.fsync',side_effect=fail_once):
            self.assert_saved(b'{}')
        self.assertEqual(count,2); self.assertEqual(self.delays,[1]); self.assertEqual(len(self.files()),1)
    def test_exhausted(self):
        with patch('logistics_core.raw_store.os.fsync',side_effect=OSError(errno.EBUSY,'hidden')):
            r=self.save()
        self.assertEqual(len(r.retry.attempts),3); self.assertEqual(self.delays,[1,2]); self.assertEqual(self.files(),[])
    def test_disk_full_no_retry(self):
        with patch('logistics_core.raw_store.os.fsync',side_effect=OSError(errno.ENOSPC,'secret')):
            r=self.save()
        self.assertEqual(len(r.retry.attempts),1); self.assertEqual(self.files(),[]); self.assertNotIn('secret',repr(r))
    def test_unsupported_link(self):
        with patch('logistics_core.raw_store.os.link',side_effect=OSError(errno.ENOSYS,'hidden')):
            r=self.save()
        self.assertEqual(r.error_code,'ATOMIC_PUBLISH_UNSUPPORTED'); self.assertEqual(self.files(),[])
    def test_unknown_link(self):
        with patch('logistics_core.raw_store.os.link',side_effect=OSError(errno.EIO,'hidden')):
            r=self.save()
        self.assertEqual(r.error_code,'PUBLISH_UNCERTAIN'); self.assertEqual(len(r.retry.attempts),1); self.assertEqual(self.files(),[])
    def test_link_completed_but_error(self):
        real=os.link
        def completed(a,b):
            real(a,b); raise OSError(errno.EIO,'unknown')
        with patch('logistics_core.raw_store.os.link',side_effect=completed): self.assert_saved(b'{}')
        self.assertEqual(len(self.files()),1)
    def test_cleanup_after_success(self):
        with patch('logistics_core.raw_store.Path.unlink',side_effect=PermissionError('secret')):
            r=self.save(b'{}')
        self.assertTrue(r.success); self.assertEqual(r.stored.warning,'TEMP_CLEANUP_FAILED'); self.assertEqual(len(r.retry.attempts),1)
    def test_link_dir_blocked(self):
        dst=self.root/'other';dst.mkdir()
        try: (self.base/'NV01').symlink_to(dst,target_is_directory=True)
        except OSError: self.skipTest('symlink creation unavailable')
        r=self.save(); self.assertEqual(r.error_code,'UNSAFE_DIRECTORY'); self.assertEqual(list(dst.iterdir()),[])
    def test_same_target_parallel(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.save(b'{}'),range(2)))
        self.assertEqual(sum(r.success for r in results),1); self.assertEqual(len(self.files()),1)
    def test_budget_no_io(self):
        r=self.save(budget=Budget(time.monotonic()+30,0,0))
        self.assertEqual(r.retry.status,Status.BLOCKED); self.assertEqual(self.files(),[])
    def test_mock_api_not_recalled(self):
        from unittest.mock import Mock
        api=Mock(return_value=b'{}'); body=api(); real=os.fsync
        with patch('logistics_core.raw_store.os.fsync',side_effect=[OSError(errno.EBUSY,'hidden'),None]):
            r=self.save(body)
        self.assertTrue(r.success); api.assert_called_once_with()

    def test_record_failure_after_publish_retains_reference(self):
        def fail(_): raise RuntimeError('hidden')
        r=self.save(b'{}', dependencies=Dependencies(record=fail))
        self.assertFalse(r.success)
        self.assertEqual(r.error_code,'ATTEMPT_RECORD_FAILED')
        self.assertIsNotNone(r.stored)
        self.assertEqual((self.root/r.stored.relative_path).read_bytes(),b'{}')
        self.assertEqual(len(r.retry.attempts),1)
