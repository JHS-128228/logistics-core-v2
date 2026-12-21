import unittest
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from unittest.mock import Mock
from logistics_core.errors import ErrorFacts, ErrorKind as K, Safety
from logistics_core.retry import (AttemptOutcome as O, Budget, Dependencies, OperationContext,
                                  RetryPolicy as P, Status as S, execute)


def http(code, **kw):
    return O.fail(ErrorFacts(K.HTTP, code, **kw))


def failure(kind, **kw):
    return O.fail(ErrorFacts(kind, **kw))


class Clock:
    def __init__(self):
        self.t = 0
        self.waits = []
        self.cancel = False
        self.now = datetime(2026, 11, 30, tzinfo=timezone.utc)

    def wait(self, seconds):
        self.waits.append(seconds)
        self.t += seconds

    def deps(self, **kwargs):
        values = dict(monotonic=lambda: self.t, utc_now=lambda: self.now,
                      wait=self.wait, cancelled=lambda: self.cancel, jitter=lambda: .5)
        values.update(kwargs)
        return Dependencies(**values)


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.budget = Budget(100, 30, 30)
        self.ctx = OperationContext('NV01-20261130-Q01', 'E01', 'page1', Safety.READ)

    def run_op(self, outcomes, policy=P.READ_RETRY, safety=Safety.READ, **kw):
        op = Mock(side_effect=outcomes)
        ctx = OperationContext(self.ctx.work_code, self.ctx.execution_code, self.ctx.request_ref, safety)
        result = execute(op, ctx, policy, self.budget, kw.pop('dependencies', self.clock.deps()), **kw)
        return result, op

    def test_T01_empty_success(self):
        for val in ([], None, 0, False):
            r, op = self.run_op([O.ok(val)])
            self.assertIs(r.status, S.SUCCEEDED)
            self.assertEqual(r.value, val)
            self.assertEqual(op.call_count, 1)
        self.assertEqual(self.clock.waits, [])

    def test_T02_recover_and_T29_history(self):
        r, op = self.run_op([http(503), O.ok('ok')])
        self.assertIs(r.status, S.SUCCEEDED)
        self.assertEqual(op.call_count, 2)
        self.assertEqual(self.clock.waits, [1.5])
        self.assertEqual([a.number for a in r.attempts], [1, 2])
        self.assertTrue(all(a.context == self.ctx for a in r.attempts))
        self.assertEqual(r.last_error.error_kind, K.TRANSIENT_SERVER)

    def test_T03_exhausted(self):
        r, op = self.run_op([http(503), http(503)])
        self.assertEqual((r.status, r.stop_reason, op.call_count), (S.FAILED, 'MAX_ATTEMPTS', 2))
        self.assertEqual(self.clock.waits, [1.5])

    def test_T04_permanent(self):
        for code in (400, 403, 401, 404, 501):
            r, op = self.run_op([http(code)])
            self.assertEqual((r.status, op.call_count), (S.FAILED, 1))
        self.assertEqual(self.clock.waits, [])

    def test_T05_retry_after(self):
        r, op = self.run_op([http(429, retry_after='10'), O.ok()])
        self.assertIs(r.status, S.SUCCEEDED)
        self.assertEqual(self.clock.waits, [10])

    def test_T06_retry_after_limit(self):
        for raw in ('61', '9' * 5000):
            r, op = self.run_op([http(429, retry_after=raw)])
            self.assertEqual((r.status, r.stop_reason, op.call_count), (S.BLOCKED, 'RETRY_AFTER_LIMIT', 1))
        self.assertEqual(self.clock.waits, [])

    def test_T07_http_date(self):
        date = format_datetime(self.clock.now + timedelta(seconds=30), usegmt=True)
        r, _ = self.run_op([http(429, retry_after=date), O.ok()])
        self.assertIs(r.status, S.SUCCEEDED)
        self.assertEqual(self.clock.waits, [30])

    def test_T08_bad_and_past_date(self):
        for raw, expected in [('bad', 'INVALID_RETRY_AFTER'), (format_datetime(self.clock.now - timedelta(seconds=30), usegmt=True), None)]:
            r, _ = self.run_op([http(429, retry_after=raw), O.ok()])
            self.assertEqual(r.attempts[0].diagnostic, expected)
        self.assertEqual(self.clock.waits, [1.5, 1.5])

    def test_T09_refresh(self):
        refresh = Mock(return_value=O.ok())
        r, op = self.run_op([http(401, token_expired_confirmed=True), O.ok()], refresh_auth=refresh)
        self.assertEqual((r.status, op.call_count, refresh.call_count), (S.SUCCEEDED, 2, 1))
        self.assertEqual(len(r.auth_attempts), 1)
        self.assertEqual(self.budget.network_remaining, 27)

    def test_T10_no_unconfirmed_refresh(self):
        refresh = Mock(return_value=O.ok())
        r, op = self.run_op([http(401)], refresh_auth=refresh)
        self.assertEqual((r.status, op.call_count, refresh.call_count), (S.FAILED, 1, 0))

    def test_T11_no_remaining_budget(self):
        self.budget.network_remaining = 2
        refresh = Mock(return_value=O.ok())
        r, op = self.run_op([http(401, token_expired_confirmed=True)], refresh_auth=refresh)
        self.assertEqual((r.status, op.call_count, refresh.call_count), (S.BLOCKED, 1, 0))
        self.budget.network_remaining = 30
        r, op = self.run_op([http(503), http(401, token_expired_confirmed=True)], refresh_auth=refresh)
        self.assertEqual((r.status, op.call_count, refresh.call_count), (S.FAILED, 2, 0))

    def test_T12_auth_retry(self):
        r, op = self.run_op([http(503), http(503), O.ok()], P.AUTH_RETRY, Safety.AUTH)
        self.assertEqual((r.status, op.call_count), (S.SUCCEEDED, 3))
        self.assertEqual(self.clock.waits, [1, 2])

    def test_T13_refresh_failure_or_shared_budget(self):
        for budget, n in [(30, 3), (3, 1)]:
            self.budget.network_remaining = budget
            refresh = Mock(return_value=http(503))
            r, op = self.run_op([http(401, token_expired_confirmed=True)], refresh_auth=refresh)
            self.assertIsNot(r.status, S.SUCCEEDED)
            self.assertEqual((op.call_count, refresh.call_count), (1, n))

    def test_T14_detail_two_attempts(self):
        for _ in ('cancel', 'return'):
            for last, status in [(O.ok(), S.SUCCEEDED), (http(503), S.FAILED)]:
                r, op = self.run_op([http(503), last], P.DETAIL_RETRY)
                self.assertEqual((r.status, op.call_count), (status, 2))

    def test_T15_parse_schema(self):
        r, op = self.run_op([failure(K.PARSE_ERROR), O.ok()])
        self.assertEqual((r.status, op.call_count), (S.SUCCEEDED, 2))
        r, op = self.run_op([failure(K.SCHEMA_ERROR)])
        self.assertEqual((r.status, op.call_count), (S.FAILED, 1))

    def test_T16_mutation_no_replay(self):
        for error in (failure(K.TIMEOUT), http(503), failure(K.MUTATION_UNKNOWN), http(429, retry_after='2')):
            r, op = self.run_op([error], P.NO_REPLAY, Safety.EXTERNAL_MUTATION)
            self.assertEqual((r.status, op.call_count), (S.VERIFY_REQUIRED, 1))
        self.assertEqual(self.clock.waits, [])

    def test_T17_verify_five(self):
        r, op = self.run_op([failure(K.VERIFY_PENDING)] * 4 + [O.ok()], P.VERIFY_RETRY)
        self.assertEqual((r.status, op.call_count), (S.SUCCEEDED, 5))
        self.assertEqual(self.clock.waits, [1, 2, 4, 8])

    def test_T18_verify_conflict(self):
        r, op = self.run_op([failure(K.IDENTITY_CONFLICT)], P.VERIFY_RETRY)
        self.assertEqual((r.status, op.call_count), (S.FAILED, 1))

    def test_T19_db_safe(self):
        r, op = self.run_op([failure(K.DB_BUSY, replay_safe=True), O.ok()], P.DB_RETRY, Safety.LOCAL_REPLAY_SAFE)
        self.assertEqual((r.status, op.call_count), (S.SUCCEEDED, 2))
        self.assertEqual(self.clock.waits, [1])

    def test_T20_commit_unknown(self):
        r, op = self.run_op([failure(K.COMMIT_UNKNOWN)], P.DB_RETRY, Safety.LOCAL_REPLAY_SAFE)
        self.assertEqual((r.status, op.call_count), (S.COMMIT_CHECK_REQUIRED, 1))

    def test_T21_db_unsafe(self):
        r, op = self.run_op([failure(K.DB_BUSY)], P.DB_RETRY, Safety.LOCAL_REPLAY_SAFE)
        # QA01-F02: missing rollback evidence is not a confirmed failure.
        self.assertEqual((r.status, op.call_count), (S.COMMIT_CHECK_REQUIRED, 1))

    def test_T22_save_reuses_ram(self):
        payload = {'synthetic': 1}
        read, read_op = self.run_op([O.ok(payload)])
        seen = []
        def save(n, remaining):
            seen.append(read.value)
            return failure(K.FILE_TRANSIENT, replay_safe=True) if n == 1 else O.ok()
        ctx = OperationContext('NV01-20261130-Q01', 'E01', 'file1', Safety.LOCAL_REPLAY_SAFE)
        r = execute(save, ctx, P.FILE_RETRY, self.budget, self.clock.deps())
        self.assertIs(r.status, S.SUCCEEDED)
        self.assertEqual(read_op.call_count, 1)
        self.assertEqual(len(seen), 2)
        self.assertTrue(all(v is payload for v in seen))

    def test_T23_permanent_local(self):
        for kind in (K.STORAGE_ERROR, K.INTEGRITY_ERROR):
            r, op = self.run_op([failure(kind)], P.FILE_RETRY, Safety.LOCAL_REPLAY_SAFE)
            self.assertEqual((r.status, op.call_count), (S.FAILED, 1))

    def test_T24_deadline_and_budget(self):
        self.budget.deadline = 1.5
        r, op = self.run_op([http(503)])
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 1))
        self.assertEqual(self.clock.waits, [])
        self.budget.deadline = 100
        def overrun(seconds):
            self.clock.t = 100
        r, op = self.run_op([http(503)], dependencies=self.clock.deps(wait=overrun))
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 1))
        self.clock.t = 0
        self.budget.network_remaining = 1
        r, op = self.run_op([http(503)])
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 1))

    def test_T25_before_start(self):
        self.budget.network_remaining = 0
        r, op = self.run_op([])
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 0))
        self.clock.cancel = True
        r, op = self.run_op([])
        self.assertEqual((r.status, op.call_count), (S.CANCELLED, 0))

    def test_T26_cancel_wait(self):
        r, op = self.run_op([http(503)], dependencies=self.clock.deps(wait=lambda _: True))
        self.assertEqual((r.status, op.call_count), (S.CANCELLED, 1))

    def test_T27_policy_mismatch(self):
        r, op = self.run_op([], P.READ_RETRY, Safety.EXTERNAL_MUTATION)
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 0))
        r, op = self.run_op([], 'READ_RETRY')
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 0))

    def test_T28_unexpected_and_interrupt(self):
        r, op = self.run_op([RuntimeError('synthetic secret')])
        self.assertEqual((r.status, op.call_count), (S.FAILED, 1))
        with self.assertRaises(KeyboardInterrupt):
            self.run_op([KeyboardInterrupt()])
        r, _ = self.run_op([O.ok()])
        self.assertIs(r.status, S.SUCCEEDED)

    def test_T30_no_raw_error(self):
        sink = Mock()
        r, _ = self.run_op([RuntimeError('SYNTHETIC_SECRET')], dependencies=self.clock.deps(record=sink))
        self.assertNotIn('SYNTHETIC_SECRET', repr(r) + repr(sink.call_args))

    def test_T31_independent_requests(self):
        first, op1 = self.run_op([O.ok()])
        second, op2 = self.run_op([http(503), O.ok()])
        self.assertEqual((first.status, second.status, op1.call_count, op2.call_count), (S.SUCCEEDED, S.SUCCEEDED, 1, 2))

    def test_T32_references_preserved(self):
        r, _ = self.run_op([O.fail(ErrorFacts(K.VERIFY_PENDING), verified_refs=('synthetic1',), unresolved_refs=('synthetic2',)), O.ok()], P.VERIFY_RETRY)
        self.assertEqual(r.attempts[0].verified_refs, ('synthetic1',))
        self.assertEqual(r.attempts[0].unresolved_refs, ('synthetic2',))

    def test_T33_record_failure_after_mutation(self):
        sink = Mock(side_effect=OSError('synthetic failure'))
        r, op = self.run_op([O.ok()], P.NO_REPLAY, Safety.EXTERNAL_MUTATION, dependencies=self.clock.deps(record=sink))
        self.assertEqual((r.status, op.call_count), (S.VERIFY_REQUIRED, 1))

    def test_T34_business_errors(self):
        for kind in (K.MAPPING_ERROR, K.RATE_NOT_FOUND):
            r, op = self.run_op([failure(kind)])
            self.assertEqual((r.status, op.call_count), (S.FAILED, 1))

    def test_nested_block(self):
        inner = Mock(return_value=O.ok())
        def outer(n, remaining):
            nested = execute(inner, self.ctx, P.READ_RETRY, self.budget, self.clock.deps())
            self.assertEqual(nested.stop_reason, 'NESTED_RETRY')
            return O.ok(nested)
        r = execute(outer, self.ctx, P.READ_RETRY, self.budget, self.clock.deps())
        self.assertIs(r.status, S.SUCCEEDED)
        inner.assert_not_called()
        self.assertEqual(self.budget.network_remaining, 29)

    def test_refresh_once_verify(self):
        refresh = Mock(return_value=O.ok())
        r, op = self.run_op([http(401, token_expired_confirmed=True)] * 2, P.VERIFY_RETRY, refresh_auth=refresh)
        self.assertEqual((r.status, op.call_count, refresh.call_count), (S.FAILED, 2, 1))

    def test_local_counts_separate(self):
        self.budget.network_remaining = 0
        r, op = self.run_op([failure(K.FILE_TRANSIENT, replay_safe=True)] * 3, P.EXPORT_RETRY, Safety.LOCAL_REPLAY_SAFE)
        self.assertEqual((r.status, op.call_count, self.budget.local_remaining), (S.FAILED, 3, 27))
        self.assertEqual(self.clock.waits, [1, 2])

    def test_db_unexpected_commit_safety(self):
        r, op = self.run_op([RuntimeError('unknown commit')], P.DB_RETRY, Safety.LOCAL_REPLAY_SAFE)
        self.assertEqual((r.status, op.call_count), (S.COMMIT_CHECK_REQUIRED, 1))

    def test_mutation_definitive_rejection(self):
        r, op = self.run_op([http(403, definitive_rejection=True)], P.NO_REPLAY, Safety.EXTERNAL_MUTATION)
        self.assertEqual((r.status, op.call_count), (S.FAILED, 1))

    def test_max_60_allowed(self):
        r, op = self.run_op([http(429, retry_after='60'), O.ok()])
        self.assertEqual((r.status, op.call_count), (S.SUCCEEDED, 2))
        self.assertEqual(self.clock.waits, [60])

    def test_record_failure_stops_retry(self):
        r, op = self.run_op([http(503)], dependencies=self.clock.deps(record=Mock(side_effect=OSError())))
        self.assertEqual((r.status, op.call_count, r.stop_reason), (S.BLOCKED, 1, 'ATTEMPT_RECORD_FAILED'))

    def test_last_rate_limit_still_holds(self):
        r, op = self.run_op([http(503), http(429, retry_after='61')])
        self.assertEqual((r.status, r.stop_reason, op.call_count), (S.BLOCKED, 'RETRY_AFTER_LIMIT', 2))
        self.assertEqual(self.clock.waits, [1.5])

    def test_invalid_jitter_stops(self):
        r, op = self.run_op([http(503)], dependencies=self.clock.deps(jitter=lambda: float('nan')))
        self.assertEqual((r.status, op.call_count), (S.BLOCKED, 1))
        self.assertEqual(self.clock.waits, [])

    def test_invalid_outcome_db_requires_check(self):
        r, op = self.run_op([None], P.DB_RETRY, Safety.LOCAL_REPLAY_SAFE)
        self.assertEqual((r.status, op.call_count), (S.COMMIT_CHECK_REQUIRED, 1))

    def test_budget_validation(self):
        for args in [(float('inf'), 2, 1), (100, -1, 0), (100, True, 0)]:
            with self.assertRaises(ValueError):
                Budget(*args)
