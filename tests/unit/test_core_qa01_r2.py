"""F04 independent-of-implementation expectations, synthetic filesystem only."""
import errno
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from logistics_core.paths import PathLayout, PathMode
from logistics_core.raw_store import (save_response, ContentDisposition,
    ResponsePurpose, PublicationState)
from logistics_core.retry import Budget, Dependencies, Status
from logistics_core.event_log import EventLog


class R2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.layout = PathLayout(self.root, PathMode.TEST)
        self.base = self.root / 'data/naver/raw/logistics_core'
        self.base.mkdir(parents=True)
        self.layout.logs_dir.mkdir(parents=True)
        self.execution = 'NV01-20261130-Q01-E01'
        self.code = self.execution + '-REQ001-A01'
        self.body = b'{"synthetic":true}\r\n'
        self.waits = []

    def save(self, record=None, budget=None):
        return save_response(self.layout, 'naver', self.code,
            datetime(2026, 11, 30, tzinfo=timezone.utc), self.body,
            ContentDisposition.ORIGINAL, budget or Budget(time.monotonic()+30,0,3),
            Dependencies(wait=self.waits.append, record=record),
            purpose=ResponsePurpose.ORDER_RESPONSE)

    def assert_uncertain(self, result):
        self.assertIs(result.publication_state, PublicationState.UNCERTAIN)
        self.assertIs(result.retry.status, Status.BLOCKED)
        self.assertFalse(result.success)
        self.assertIsNone(result.stored)
        self.assertEqual(result.error_code, 'PUBLISH_UNCERTAIN')
        self.assertEqual(result.expected_sha256, hashlib.sha256(self.body).hexdigest())
        self.assertEqual(result.expected_byte_count, len(self.body))
        self.assertTrue(result.target_ref.endswith('REQ001-A01.json'))
        self.assertEqual(len(result.retry.attempts), 1)
        self.assertEqual(self.waits, [])

    def test_link_created_but_confirmation_failed(self):
        real = os.link
        def uncertain(a,b):
            real(a,b)
            raise OSError(errno.EIO,'synthetic private detail')
        with patch('logistics_core.raw_store.os.link', side_effect=uncertain) as link, patch('logistics_core.raw_store.os.path.samefile', side_effect=OSError(errno.EIO,'synthetic')):
            result = self.save()
        self.assert_uncertain(result)
        self.assertEqual(link.call_count,1)
        self.assertEqual((self.root/result.target_ref).read_bytes(),self.body)
        self.assertIsNone(result.cleanup_error)
        self.assertNotIn('private detail',repr(result))

    def test_uncertain_with_cleanup_failure(self):
        real = os.link
        def uncertain(a,b):
            real(a,b)
            raise OSError(errno.EIO,'synthetic')
        with patch('logistics_core.raw_store.os.link',side_effect=uncertain) as link, patch('logistics_core.raw_store.os.path.samefile',side_effect=OSError(errno.EIO,'synthetic')), patch('logistics_core.raw_store.Path.unlink',side_effect=PermissionError(errno.EACCES,'synthetic')):
            result = self.save()
        self.assert_uncertain(result)
        self.assertEqual(link.call_count,1)
        self.assertEqual(result.cleanup_error,'TEMP_CLEANUP_FAILED')
        self.assertEqual((self.root/result.temp_ref).read_bytes(),self.body)
        self.assertEqual((self.root/result.target_ref).read_bytes(),self.body)

    def test_link_failure_no_target_is_still_uncertain(self):
        with patch('logistics_core.raw_store.os.link',side_effect=OSError(errno.EIO,'synthetic')) as link:
            result = self.save()
        self.assert_uncertain(result)
        self.assertEqual(link.call_count,1)
        self.assertFalse((self.root/result.target_ref).exists())

    def test_prepublication_failure_and_cleanup_preserve_first_error(self):
        with patch('logistics_core.raw_store.os.fsync',side_effect=OSError(errno.EBUSY,'synthetic')), patch('logistics_core.raw_store.Path.unlink',side_effect=PermissionError(errno.EACCES,'synthetic')), patch('logistics_core.raw_store.os.link') as link:
            result = self.save()
        self.assertEqual(result.error_code,'TEMPORARY_IO')
        self.assertEqual(result.cleanup_error,'TEMP_CLEANUP_FAILED')
        self.assertIs(result.publication_state,PublicationState.NOT_PUBLISHED)
        self.assertEqual(len(result.retry.attempts),1)
        self.assertTrue((self.root/result.temp_ref).is_file())
        link.assert_not_called()

    def test_verified_publication_with_cleanup_warning(self):
        with patch('logistics_core.raw_store.Path.unlink',side_effect=PermissionError(errno.EACCES,'synthetic')):
            result = self.save()
        self.assertTrue(result.success)
        self.assertIs(result.publication_state,PublicationState.PUBLISHED)
        self.assertEqual(result.cleanup_error,'TEMP_CLEANUP_FAILED')
        self.assertEqual(result.stored.warning,result.cleanup_error)
        self.assertEqual((self.root/result.target_ref).read_bytes(),self.body)

    def test_known_collision_is_not_new_publication(self):
        first = self.save()
        second = self.save()
        self.assertTrue(first.success)
        self.assertIs(second.publication_state,PublicationState.NOT_PUBLISHED)
        self.assertEqual(second.error_code,'TARGET_EXISTS')
        self.assertIsNone(second.stored)
        self.assertEqual((self.root/first.target_ref).read_bytes(),self.body)

    def test_no_attempt_budget(self):
        result = self.save(budget=Budget(time.monotonic()+30,0,0))
        self.assertIs(result.publication_state,PublicationState.NOT_PUBLISHED)
        self.assertEqual(result.error_code,'ATTEMPT_BUDGET')
        self.assertFalse((self.root/result.target_ref).exists())
        self.assertEqual(result.retry.attempts,())

    def test_record_failure_after_confirmed_publication(self):
        def fail(_): raise OSError(errno.EIO,'synthetic')
        result = self.save(record=fail)
        self.assertIs(result.publication_state,PublicationState.PUBLISHED)
        self.assertIs(result.retry.status,Status.BLOCKED)
        self.assertEqual(result.error_code,'ATTEMPT_RECORD_FAILED')
        self.assertEqual((self.root/result.stored.relative_path).read_bytes(),self.body)

    def test_uncertainty_survives_record_failure(self):
        def fail(_): raise OSError(errno.EIO,'synthetic')
        with patch('logistics_core.raw_store.os.link',side_effect=OSError(errno.EIO,'synthetic')):
            result = self.save(record=fail)
        self.assert_uncertain(result)
        self.assertEqual(result.retry.stop_reason,'ATTEMPT_RECORD_FAILED')

    def test_uncertain_publication_logged_without_false_raw_ref(self):
        log = EventLog(self.layout,'naver',self.execution)
        with patch('logistics_core.raw_store.os.link',side_effect=OSError(errno.EIO,'synthetic')):
            result = self.save(record=log.record_attempt)
        self.assert_uncertain(result)
        row = log.storage(result,self.code)
        self.assertEqual(row['outcome'],'BLOCKED')
        self.assertIsNone(row['raw_ref'])
        self.assertFalse(row['published'])
        self.assertEqual(row['publication_state'],'UNCERTAIN')
        self.assertEqual(row['target_ref'],result.target_ref)
        self.assertEqual(row['expected_sha256'],result.expected_sha256)
