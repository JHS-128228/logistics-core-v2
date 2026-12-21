"""Development regression tests for QA01-F01~F03; no operational resources."""
import sqlite3
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock
from logistics_core.errors import ErrorFacts, ErrorKind as K, Safety
from logistics_core.retry import (AttemptOutcome as O, Budget, Dependencies,
    OperationContext, RetryPolicy as P, Status as S, execute)


class QA01R1Tests(unittest.TestCase):
    def run_op(self, op, policy=P.READ_RETRY, safety=Safety.READ, **kw):
        args=dict(monotonic=lambda: 0, cancelled=lambda: False,
                  utc_now=lambda: datetime(2026, 11, 30, tzinfo=timezone.utc),
                  wait=lambda _: False, jitter=lambda: 0)
        args.update(kw)
        return execute(op, OperationContext('NV01-20261130-Q01', 'NV01-20261130-Q01-E01',
                       'NV01-20261130-Q01-E01-REQ001', safety), policy,
                       Budget(100, 20, 20), Dependencies(**args))

    def test_f01_result_reference_after_record_error(self):
        for payload in (b'', b'\x00synthetic\xff', None, {'synthetic': 1}):
            with self.subTest(payload=payload):
                op=Mock(return_value=O.ok(payload))
                r=self.run_op(op, record=Mock(side_effect=OSError('synthetic')))
                self.assertEqual((r.status,r.stop_reason,op.call_count,len(r.attempts)),
                                 (S.BLOCKED,'ATTEMPT_RECORD_FAILED',1,1))
                self.assertTrue(r.attempts[0].success)
                self.assertIs(r.value,payload)

    def test_f01_successful_read_not_repeated_on_save(self):
        payload=b'synthetic'; op=Mock(return_value=O.ok(payload))
        r=self.run_op(op,record=Mock(side_effect=OSError()))
        store=Mock(side_effect=[O.fail(ErrorFacts(K.FILE_TRANSIENT,replay_safe=True)), O.ok()])
        saved=self.run_op(lambda *_:store(r.value),P.FILE_RETRY,Safety.LOCAL_REPLAY_SAFE)
        self.assertEqual((saved.status,op.call_count,store.call_count),(S.SUCCEEDED,1,2))
        self.assertTrue(all(c.args[0] is payload for c in store.call_args_list))

    def test_f02_invalid_facts_after_commit(self):
        facts=[ErrorFacts('invalid'),ErrorFacts(K.DB_BUSY,http_status=503,replay_safe=True),
               ErrorFacts(K.DB_BUSY,replay_safe=1),ErrorFacts(K.UNKNOWN),
               ErrorFacts(K.DB_BUSY),ErrorFacts(K.FILE_TRANSIENT,replay_safe=True)]
        for f in facts:
            with self.subTest(f=f):
                db=sqlite3.connect(':memory:')
                try:
                    db.execute('create table x(n int)')
                    def op(*_):
                        db.execute('insert into x values(1)'); db.commit(); return O.fail(f)
                    r=self.run_op(op,P.DB_RETRY,Safety.LOCAL_REPLAY_SAFE)
                    self.assertEqual((r.status,len(r.attempts),db.execute('select count(*) from x').fetchone()[0]),(S.COMMIT_CHECK_REQUIRED,1,1))
                finally:
                    db.close()

    def test_f02_confirmed_rollback_can_retry(self):
        db=sqlite3.connect(':memory:')
        try:
            db.execute('create table x(n int)')
            def op(n,_):
                db.execute('insert into x values(1)')
                if n==1:
                    db.rollback(); return O.fail(ErrorFacts(K.DB_BUSY,replay_safe=True))
                db.commit(); return O.ok('committed')
            r=self.run_op(op,P.DB_RETRY,Safety.LOCAL_REPLAY_SAFE)
            self.assertEqual((r.status,len(r.attempts),db.execute('select count(*) from x').fetchone()[0]),(S.SUCCEEDED,2,1))
        finally: db.close()

    def test_f02_commit_success_record_failure_preserves_value(self):
        r=self.run_op(lambda *_:O.ok('commit-evidence'),P.DB_RETRY,Safety.LOCAL_REPLAY_SAFE,record=Mock(side_effect=OSError()))
        self.assertEqual((r.status,r.value,len(r.attempts)),(S.COMMIT_CHECK_REQUIRED,'commit-evidence',1))

    def test_f03_before_attempt_dependency_failure(self):
        for key in ('cancelled','monotonic'):
            op=Mock(return_value=O.ok())
            r=self.run_op(op,**{key:Mock(side_effect=RuntimeError('synthetic'))})
            self.assertEqual((r.status,len(r.attempts),op.call_count),(S.BLOCKED,0,0))

    def test_f03_after_attempt_dependency_failure(self):
        for key in ('cancelled','monotonic','jitter','wait'):
            with self.subTest(dependency=key):
                op=Mock(return_value=O.fail(ErrorFacts(K.TIMEOUT)))
                def broken(*_):
                    if op.called: raise RuntimeError('synthetic')
                    return 0
                sink=Mock()
                r=self.run_op(op,record=sink,**{key:broken})
                self.assertEqual((r.status,len(r.attempts),op.call_count,sink.call_count),(S.BLOCKED,1,1,1))
                self.assertEqual(r.attempts[0].decision.error_kind,K.TIMEOUT)
                self.assertNotIn('synthetic',repr(r))

    def test_f03_wall_clock_failure_even_at_last_attempt(self):
        for outcomes in ([O.fail(ErrorFacts(K.HTTP,429,retry_after='Mon, 30 Nov 2026 00:00:10 GMT'))],
                         [O.fail(ErrorFacts(K.TIMEOUT)),O.fail(ErrorFacts(K.HTTP,429,retry_after='Mon, 30 Nov 2026 00:00:10 GMT'))]):
            op=Mock(side_effect=outcomes)
            r=self.run_op(op,utc_now=Mock(side_effect=RuntimeError('synthetic')))
            self.assertEqual((r.status,len(r.attempts),op.call_count),(S.BLOCKED,len(outcomes),len(outcomes)))

    def test_f03_invalid_clock_values(self):
        for value in (float('nan'),float('inf'),10**400,None,True):
            op=Mock(return_value=O.ok())
            r=self.run_op(op,monotonic=lambda:value)
            self.assertEqual((r.status,len(r.attempts),op.call_count),(S.BLOCKED,0,0))

    def test_f03_control_failure_does_not_mask_success(self):
        for p,s in ((P.READ_RETRY,Safety.READ),(P.NO_REPLAY,Safety.EXTERNAL_MUTATION),(P.DB_RETRY,Safety.LOCAL_REPLAY_SAFE)):
            op=Mock(return_value=O.ok('evidence'))
            def clock():
                if op.called: raise RuntimeError('synthetic')
                return 0
            r=self.run_op(op,p,s,monotonic=clock)
            self.assertEqual((r.status,r.value,op.call_count),(S.SUCCEEDED,'evidence',1))

    def test_f03_failure_after_auth_attempt(self):
        read=Mock(return_value=O.fail(ErrorFacts(K.HTTP,401,token_expired_confirmed=True)))
        auth=Mock(return_value=O.fail(ErrorFacts(K.TIMEOUT)))
        def cancelled():
            if auth.called: raise RuntimeError('synthetic')
            return False
        ctx=OperationContext('NV01-20261130-Q01','NV01-20261130-Q01-E01','REQ001',Safety.READ)
        r=execute(read,ctx,P.READ_RETRY,Budget(100,20,20),Dependencies(monotonic=lambda:0,cancelled=cancelled),refresh_auth=auth)
        self.assertEqual((r.status,len(r.attempts),len(r.auth_attempts),read.call_count,auth.call_count),(S.BLOCKED,1,1,1,1))

    def test_f03_after_record_dependency_failure(self):
        op=Mock(return_value=O.fail(ErrorFacts(K.TIMEOUT)))
        sink=Mock()
        def clock():
            if sink.called: raise RuntimeError('synthetic')
            return 0
        r=self.run_op(op,monotonic=clock,record=sink)
        self.assertEqual((r.status,len(r.attempts),op.call_count,sink.call_count),(S.BLOCKED,1,1,1))

    def test_f03_interrupts_propagate(self):
        for exc in (KeyboardInterrupt,SystemExit):
            with self.assertRaises(exc): self.run_op(Mock(side_effect=exc))
            self.assertEqual(self.run_op(lambda *_:O.ok()).status,S.SUCCEEDED)
