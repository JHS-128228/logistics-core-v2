"""§151-I1a: capture inputs and recovery discovery, not rollover support."""
from dataclasses import replace
from datetime import datetime, date, timedelta, timezone
import json
import unittest
from logistics_core import _persistent_runtime as pr
from logistics_core._day_start_capture import _make_capture, _decode_capture
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical, _digest
from test_order_resolution import obs
from test_data04_persistent_runtime import DAY, good
import test_data04_common_close_continuity as fixture

class FiniteCaptureTests(unittest.TestCase):
    acquired = datetime(2026, 12, 8, 15, 1, tzinfo=timezone.utc)
    def capture(self, expected=('B','A'), observations=None):
        return _make_capture('NV01','SYN-CAPTURE-1',self.acquired,expected,
                             (obs('A'),) if observations is None else observations)
    def test_independent_scope_missing_and_known_union(self):
        c=self.capture(); self.assertEqual(c.expected_items,('A','B')); self.assertEqual(c.missing_items,('B',))
        batch=c.full_batch(('C','A'),7)
        self.assertEqual(batch.expected_items,('A','B','C'))
        self.assertEqual((batch.start_position,batch.end_position),(7,8))
        self.assertEqual(batch.observations,(obs('A'),))
        self.assertEqual(c.batch_for(('B',),0).observations,())
    def test_canonical_identity_and_subset_reuse(self):
        a,b=obs('A'),obs('B'); c=self.capture(observations=(b,a)); d=self.capture(('A','B'),(a,b))
        self.assertEqual(c.canonical,d.canonical); self.assertEqual(c.sha256,d.sha256)
        decoded=_decode_capture(c.canonical,c.sha256); self.assertEqual(decoded,c)
        self.assertEqual(decoded.batch_for(('B',),1).observations,(b,)); self.assertEqual(c.missing_items,())
    def test_actual_acquisition_day_not_work_day_wrapper(self):
        c=self.capture(); self.assertEqual(c.acquisition_day,date(2026,12,9))
        c.require_current_day('NV01',date(2026,12,9),as_of=self.acquired+timedelta(minutes=1))
        for account,day,clock in [('NV01',date(2026,12,8),self.acquired),('NV01',date(2026,12,10),self.acquired+timedelta(days=1)),('NV02',date(2026,12,9),self.acquired),('NV01',date(2026,12,9),self.acquired-timedelta(seconds=1))]:
            with self.subTest(account=account,day=day,clock=clock):
                with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_OR_ACCOUNT_MISMATCH'): c.require_current_day(account,day,as_of=clock)
        with self.assertRaisesRegex(ValueError,'CAPTURE_AWARE_TIME_REQUIRED'): _make_capture('NV01','SYN',self.acquired.replace(tzinfo=None),(),())
    def test_scope_account_occurrence_conflicts(self):
        a,b=obs('A'),obs('B')
        for expected, observations in [(('A','A'),(a,)),(('B',),(a,)),(('A',),(replace(a,account='NV02'),)),(('A',),(a,a)),(('A',),(a,replace(a,status='SHIPPED'))),(('A','B'),(a,replace(b,object_ref=a.object_ref)))]:
            with self.subTest(expected=expected,observations=observations):
                with self.assertRaises(ValueError): self.capture(expected,observations)
    def test_digest_and_canonical_day_validation(self):
        c=self.capture()
        with self.assertRaisesRegex(ValueError,'CAPTURE_DIGEST_MISMATCH'): _decode_capture(c.canonical,'0'*64)
        data=json.loads(c.canonical); data['acquisition_day']='2026-12-08'; text=_canonical(data)
        with self.assertRaisesRegex(ValueError,'CAPTURE_NONCANONICAL_OR_DAY_MISMATCH'): _decode_capture(text,_digest(text))
        text=' '+c.canonical
        with self.assertRaisesRegex(ValueError,'CAPTURE_NONCANONICAL_OR_DAY_MISMATCH'): _decode_capture(text,_digest(text))
    def test_no_aggregate_workload_cap(self):
        expected=tuple(f'SYN-{i}' for i in range(5000)); c=self.capture(expected,())
        self.assertEqual(len(c.missing_items),5000); self.assertEqual(len(c.full_batch((),0).expected_items),5000)
        # Scope-only validation, not 5000-order execution.

class DayStartDiscoveryTests(unittest.TestCase):
    create=fixture.CommonCloseContinuityTests.create
    def test_sessionless_failure_visible_and_existing_resume(self):
        ref=self.create()
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r._day_start_view('NV01')),dict(sessions=[],pending_works=[],attempts=[]))
            start=good(r.execute('begin','CMD_I1_BEGIN','NV01',DAY,WorkKind.Q)); work=start['work']; execution=start['after']['attempts'][0][0]
            failed=good(r.execute('pause','CMD_I1_FAIL',execution,'EVIDENCE_I1_FAIL',failed=True))
            self.assertEqual(failed['after']['work'][0][6],'FAILED'); self.assertFalse(failed['after']['session'])
        with pr._open_workflow(ref) as r:
            v=good(r._day_start_view('NV01')); self.assertFalse(v['sessions']); self.assertEqual([row[0] for row in v['pending_works']],[work]); self.assertEqual(v['pending_works'][0][5:7],(None,'FAILED')); self.assertEqual(v['attempts'][0][3],'FAILED')
            self.assertEqual(good(r._day_start_view('NV02')),dict(sessions=[],pending_works=[],attempts=[]))
            resumed=good(r.execute('resume','CMD_I1_RESUME',work)); self.assertEqual(resumed['work'],work)
            a=obs('A'); acquired=datetime.combine(DAY,datetime.min.time(),tzinfo=timezone(timedelta(hours=9)))
            c=_make_capture('NV01','SYN-I1',acquired,('A',),(a,)); c.require_current_day('NV01',DAY,as_of=acquired)
            # Same-day engine only; capture is not yet stored in the plan.
            q=good(r.execute('finish_query_cycle','CMD_I1_FINISH',resumed['after']['attempts'][-1][0],'EVIDENCE_I1_QUERY',1,batch=c.full_batch((),0)))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED'); self.assertEqual(q['after']['session'][0][3],'OPEN')
            v=good(r._day_start_view('NV01')); self.assertEqual(len(v['sessions']),1); self.assertFalse(v['pending_works']); self.assertFalse(v['attempts'])
            self.assertEqual(good(r.history('CMD_I1_FAIL')),failed)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_I1_FINISH')),q); self.assertEqual(len(good(r.order_view('NV01'))['shipments']),1)
    def test_running_work_observed_without_mutation(self):
        ref=self.create()
        with pr._open_workflow(ref) as r:
            b=good(r.execute('begin','CMD_I1_RUN','NV01',DAY,WorkKind.Q)); first=good(r._day_start_view('NV01'))
            self.assertFalse(first['sessions']); self.assertEqual(first['pending_works'][0][6],'RUNNING'); self.assertEqual(first['attempts'][0][3],'RUNNING')
            with self.assertRaisesRegex(ValueError,'INVALID_DAY_START_ACCOUNT'): r._day_start_view('NV03')
            self.assertEqual(good(r._day_start_view('NV01')),first); self.assertEqual(good(r.history('CMD_I1_RUN')),b)
            good(r.execute('pause','CMD_I1_PAUSE',b['after']['attempts'][0][0],'EVIDENCE_I1_PAUSE'))
