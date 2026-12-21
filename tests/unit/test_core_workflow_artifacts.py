"""Durable raw/log identity, actual process exits between file and DB ACK."""
from datetime import date,datetime,timezone
import hashlib
import multiprocessing as mp
import os
import unittest
from unittest.mock import patch

from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState
from logistics_core.event_log import EventLog,Stage,Outcome,Operation
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition,ResponsePurpose,save_response
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.workflow_artifacts import _log_relative,_raw_relative

DAY=date(2026,11,30)
E='NV01-20261130-Q01-E01'
A=E+'-REQ001-A01'
BODY=b'{"synthetic":true}'


def raw(r,body=BODY,disposition=ContentDisposition.ORIGINAL):
    return r.save_raw(A,datetime.now(timezone.utc),body,disposition,purpose=ResponsePurpose.ORDER_RESPONSE)


def log(r,key='EVT_ONE',count=0):
    return r.log(E,key,'execution',Stage.QUERY,Outcome.SUCCEEDED,count=count)


def finish(r):
    return r.execute('finish_query','CMD_DONE',E,'EVIDENCE_OK',0)


def _crash_app(receipt,mode):
    with WorkflowRuntime.open(receipt) as r:
        if mode=='raw_after':
            def after(*a,**k):
                result=save_response(*a,**k)
                os._exit(91 if result.success and not result.cleanup_error else 99)
            with patch('logistics_core.workflow_artifacts.save_response',side_effect=after):raw(r)
        if mode=='raw_before':
            with patch('logistics_core.workflow_artifacts.save_response',side_effect=lambda *a,**k:os._exit(92)):raw(r)
        if mode=='log_after':
            original=EventLog._write_once
            def after(self,line):
                original(self,line)
                os._exit(93)
            with patch.object(EventLog,'_write_once',after):log(r)
        if mode=='log_torn':
            def partial(self,line):
                with self.path.open('ab') as f:
                    f.write(line[:len(line)//2]); f.flush(); os.fsync(f.fileno())
                os._exit(94)
            with patch.object(EventLog,'_write_once',partial):log(r)
    os._exit(99)


class ArtifactTests(unittest.TestCase):
    def init(self,r):
        self.assertTrue(r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q).ok)

    def reserve(self,r):
        value=r.reserve_attempt(E,'REQ_QUERY','TRY_ONE')
        self.assertEqual(value['attempt_code'],A);return value

    def create(self,*,attempt=False):
        with WorkflowRuntime.create() as r:
            self.init(r)
            if attempt:self.reserve(r)
            return r.receipt

    def crash(self,receipt,mode,code):
        p=mp.get_context('spawn').Process(target=_crash_app,args=(receipt,mode));p.start()
        try:
            p.join(35);self.assertFalse(p.is_alive());self.assertEqual(p.exitcode,code)
        finally:
            if p.is_alive():p.terminate();p.join(10)
            if not p.is_alive():p.close()

    def test_request_numbers_stable_after_reopen_and_duplicate_raw(self):
        ref=self.create(attempt=True)
        with WorkflowRuntime.open(ref) as r:
            self.assertFalse(self.reserve(r)['new']);one=raw(r)
            self.assertEqual(raw(r),one)
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_CONTENT_CONFLICT'):raw(r,b'not JSON')
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_CONTENT_CONFLICT'):raw(r,BODY,ContentDisposition.REDACTED)
            second=r.reserve_attempt(E,'REQ_QUERY','TRY_TWO')
            self.assertEqual(second['attempt_code'],E+'-REQ001-A02')
            r.save_raw(second['attempt_code'],datetime.now(timezone.utc),b'other',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            other=r.reserve_attempt(E,'REQ_DETAIL','TRY_ONE')
            self.assertEqual(other['attempt_code'],E+'-REQ002-A01')
            r.save_raw(other['attempt_code'],datetime.now(timezone.utc),b'{}',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            self.assertTrue(finish(r).ok)
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(r.recover_raw(A),one)
            self.assertFalse(self.reserve(r)['new']);self.assertEqual(self.reserve(r)['state'],'STORED')
            r.cleanup()

    def test_raw_publication_ack_gap_recovered_without_body_or_write(self):
        ref=self.create(attempt=True);self.crash(ref,'raw_after',91)
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(finish(r).error,'UNRESOLVED_RAW_REFERENCE')
            with patch('logistics_core.workflow_artifacts.save_response',side_effect=AssertionError('no republish')):
                value=r.recover_raw(A); self.assertEqual(value['sha256'],hashlib.sha256(BODY).hexdigest())
                self.assertEqual(raw(r),value)
            self.assertTrue(finish(r).ok);r.cleanup()

    def test_raw_missing_after_intent_never_republished(self):
        ref=self.create(attempt=True);self.crash(ref,'raw_before',92)
        with WorkflowRuntime.open(ref) as r:
            with patch('logistics_core.workflow_artifacts.save_response',side_effect=AssertionError('no republish')):
                with self.assertRaisesRegex(BoundaryError,'RAW_PUBLICATION_UNCONFIRMED'):r.recover_raw(A)
                with self.assertRaisesRegex(BoundaryError,'RAW_PUBLICATION_UNCONFIRMED'):raw(r)
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_UNRESOLVED'):r.reserve_attempt(E,'REQ_QUERY','TRY_TWO')
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_UNRESOLVED'):r.reserve_attempt(E,'REQ_NEW','TRY_ONE')
            with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_RAW_REFERENCE'):r.cleanup()

    def test_raw_second_suffix_or_corruption_blocks_recovery(self):
        with WorkflowRuntime.create() as r:
            self.init(r);self.reserve(r);one=raw(r)
            root=r._artifacts.root.path
            (root/_raw_relative(A,'.bin')).write_bytes(BODY)
            with self.assertRaisesRegex(BoundaryError,'RAW_PUBLICATION_UNCONFIRMED'):r.recover_raw(A)
            (root/_raw_relative(A,'.bin')).unlink()
            (root/one['ref']).write_bytes(b'corrupt')
            with self.assertRaisesRegex(BoundaryError,'RAW_EVIDENCE_MISMATCH'):r.recover_raw(A)
            with self.assertRaisesRegex(BoundaryError,'RAW_EVIDENCE_MISMATCH'):r.backup()

    def test_corrupted_raw_blocks_new_transition_not_old_db_evidence(self):
        with WorkflowRuntime.create() as r:
            self.init(r);self.reserve(r);one=raw(r);prior=r.history('CMD_BEGIN')
            (r._artifacts.root.path/one['ref']).write_bytes(b'damaged')
            blocked=finish(r)
            self.assertEqual(blocked.error,'RAW_EVIDENCE_MISMATCH')
            self.assertEqual(r.history('CMD_BEGIN').value,prior.value)
            with self.assertRaisesRegex(BoundaryError,'RAW_EVIDENCE_MISMATCH'):r.cleanup()

    def test_retained_claim_not_deleted(self):
        with WorkflowRuntime.create() as r:
            self.init(r);self.reserve(r);one=raw(r)
            claim=(r._artifacts.root.path/one['ref']).parent/'.REQ001-A01.claim';claim.mkdir()
            with self.assertRaisesRegex(BoundaryError,'RAW_PUBLICATION_UNCONFIRMED'):r.recover_raw(A)
            self.assertTrue(claim.is_dir())

    def test_log_event_key_reuse_and_different_keys_same_event_code(self):
        ref=self.create()
        with WorkflowRuntime.open(ref) as r:
            first=log(r);self.assertEqual(log(r),first)
            self.assertEqual(log(r,'EVT_TWO')['event_seq'],2)
            with self.assertRaisesRegex(BoundaryError,'LOG_EVENT_CONTENT_CONFLICT'):log(r,count=1)
            self.assertTrue(finish(r).ok)
        with WorkflowRuntime.open(ref) as r:
            self.assertEqual(r.recover_log(E,'EVT_ONE'),first)
            self.assertEqual(log(r),first)
            self.assertEqual(log(r,'EVT_THREE')['event_seq'],3)
            self.assertEqual(len((r._artifacts.root.path/_log_relative(E)).read_bytes().splitlines()),3)
            r.cleanup()

    def test_log_append_ack_gap_recovered_without_payload_or_append(self):
        ref=self.create();self.crash(ref,'log_after',93)
        with WorkflowRuntime.open(ref) as r:
            with patch.object(EventLog,'_write_once',side_effect=AssertionError('no append')):
                row=r.recover_log(E,'EVT_ONE');self.assertEqual(row['event_seq'],1);self.assertEqual(log(r),row)
            self.assertEqual(log(r,'EVT_TWO')['event_seq'],2)
            self.assertTrue(finish(r).ok);r.cleanup()

    def test_torn_log_never_reappends_and_does_not_reverse_db_success(self):
        ref=self.create();self.crash(ref,'log_torn',94)
        with WorkflowRuntime.open(ref) as r:
            with patch.object(EventLog,'_write_once',side_effect=AssertionError('no append')):
                with self.assertRaisesRegex(BoundaryError,'LOG_TAIL_UNCONFIRMED'):r.recover_log(E,'EVT_ONE')
                with self.assertRaisesRegex(BoundaryError,'LOG_EVENT_UNRESOLVED'):log(r,'EVT_TWO')
            self.assertTrue(finish(r).ok)
            self.assertTrue(r.history('CMD_DONE').ok)
            with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_LOG_REFERENCE'):r.cleanup()

    def test_log_duplicate_line_or_modified_prior_row_blocks_append(self):
        with WorkflowRuntime.create() as r:
            self.init(r);log(r)
            path=r._artifacts.root.path/_log_relative(E); original=path.read_bytes()
            path.write_bytes(original+original)
            with self.assertRaisesRegex(BoundaryError,'LOG_SEQUENCE_UNCONFIRMED'):log(r,'EVT_TWO')
            path.write_bytes(original.replace(b'"count":0',b'"count":1'))
            with self.assertRaisesRegex(BoundaryError,'LOG_EVIDENCE_MISMATCH'):r.recover_log(E,'EVT_ONE')

    def test_raw_ref_in_log_must_be_confirmed(self):
        with WorkflowRuntime.create() as r:
            self.init(r);self.reserve(r)
            ref=_raw_relative(A,'.json');req=E+'-REQ001'
            with self.assertRaisesRegex(BoundaryError,'LOG_RAW_REFERENCE_UNCONFIRMED'):
                r.log(E,'EVT_API','api',req,1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=ref)
            self.assertEqual(raw(r)['ref'],ref)
            self.assertEqual(r.log(E,'EVT_API','api',req,1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=ref)['raw_ref'],ref)
            self.assertTrue(finish(r).ok);r.cleanup()

    def test_backup_restore_carries_reference_ledger_not_files(self):
        with WorkflowRuntime.create() as r:
            self.init(r);self.reserve(r);raw(r);log(r);self.assertTrue(finish(r).ok)
            snapshot=r.backup();candidate=snapshot.restore()
            try:
                self.assertEqual(snapshot.info.content_sha256,candidate.info.content_sha256)
                self.assertNotEqual(snapshot.info.identity,candidate.info.identity)
                result=candidate._db._run(lambda sql:(sql.execute('SELECT state FROM request_attempts')[0],sql.execute('SELECT state FROM log_event_refs')[0]),read_only=True)
                self.assertEqual(result.value,([('STORED',)],[('STORED',)]))
            finally:candidate.cleanup();snapshot.cleanup()
            r.cleanup()

    def test_unknown_extra_artifact_prevents_any_cleanup(self):
        with WorkflowRuntime.create() as r:
            self.init(r);self.reserve(r);one=raw(r);self.assertTrue(finish(r).ok)
            extra=r._artifacts.root.path/'data'/'unexpected.txt';extra.write_bytes(b'synthetic')
            with self.assertRaisesRegex(BoundaryError,'UNEXPECTED_ARTIFACT_ENTRY'):r.backup()
            with self.assertRaisesRegex(BoundaryError,'UNEXPECTED_ARTIFACT_ENTRY'):r.cleanup()
            self.assertTrue(r.path.exists());self.assertTrue((r._artifacts.root.path/one['ref']).exists());self.assertTrue(extra.exists())

if __name__=='__main__':unittest.main()
