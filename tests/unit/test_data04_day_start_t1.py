"""T1 automatic supplementation via independently scoped synthetic snapshots."""
from dataclasses import replace
from datetime import timedelta
import shutil
import unittest

from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_i4 as fixture


class Provider:
    def __init__(self, first, *supplements):
        self.first = first
        self.remaining = iter(supplements)
        self.calls = []

    def __call__(self, account, day, known):
        self.calls.append(('initial', account, day, known))
        return self.first

    def supplement(self, account, day, known, missing):
        self.calls.append(('supplement', account, day, known, missing))
        return next(self.remaining, None)


class SupplementTests(unittest.TestCase):
    create = fixture.DayStartControlTests.create
    query = fixture.DayStartControlTests.query
    prepare = fixture.DayStartControlTests.prepare
    acquired = fixture.DayStartControlTests.acquired
    today = fixture.DayStartControlTests.today

    def capture(self, tag, seq, observations, expected):
        return _make_capture('NV01', 'SYN-T1-'+tag,
            self.acquired+timedelta(days=1, seconds=seq), expected, observations)

    def run_day(self, r, provider):
        return r.day_start('NV01', self.today, provider,
                          as_of=self.acquired+timedelta(days=1, minutes=10))

    def test_prior_missing_auto_switch_and_receipts(self):
        ref=self.create(); a,b=obs('A'),obs('B')
        fresh=replace(a,response_ref='NEXT_A',version=2)
        c1=self.capture('MISS',1,(b,),('A','B'))
        c2=self.capture('FULL',2,(fresh,b),('A','B'))
        provider=Provider(c1,c2)
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            result=self.run_day(r,provider)
            self.assertEqual(result.status,'OPENED',result)
            self.assertEqual(len(provider.calls),2)
            self.assertEqual(provider.calls[1][-1],('A',))
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])
            self.assertEqual(len(result.applied_commands),5)
            receipts={k:good(r.history(k)) for k in result.applied_commands}
        with pr._open_workflow(ref) as r:
            self.assertEqual({k:good(r.history(k)) for k in receipts},receipts)
            provider=Provider(c2)
            self.assertEqual(self.run_day(r,provider).status,'ALREADY_OPEN')
            self.assertEqual(provider.calls,[])
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_multiple_progress_steps_and_new_identity(self):
        ref=self.create(); a,b,c,d=map(obs,'ABCD')
        p=Provider(self.capture('ONE',1,(a,),('A','B','C')),
                   self.capture('TWO',2,(a,b),('A','B','C','D')),
                   self.capture('THREE',3,(a,b,c,d),('A','B','C','D')))
        with pr._open_workflow(ref) as r:
            result=self.run_day(r,p)
            self.assertEqual(result.status,'OPENED',result)
            self.assertEqual([call[-1] for call in p.calls[1:]],[('B','C'),('C','D')])
            self.assertEqual(len(result.applied_commands),6)
            self.assertEqual({s[2] for s in good(r.order_view('NV01'))['shipments']},set('ABCD'))

    def test_no_progress_retains_new_facts_and_stops(self):
        ref=self.create(); a=obs('A'); updated=replace(a,response_ref='NEW_A',version=2,initial_quantity=4,remaining_quantity=4)
        p=Provider(self.capture('ONE',1,(a,),('A','B')),
                   self.capture('TWO',2,(updated,),('A','B')),
                   self.capture('UNUSED',3,(updated,obs('B')),('A','B')))
        with pr._open_workflow(ref) as r:
            result=self.run_day(r,p)
            self.assertEqual(result.status,'OPEN_PARTIAL',result)
            self.assertEqual(len(p.calls),2)
            self.assertEqual(len(result.applied_commands),4)
            d=good(r.order_view('NV01'))
            self.assertEqual(len(d['order_coverage']),2)
            self.assertEqual(len(d['order_observations']),2)
            self.assertEqual(len(result.pending_works),1)

    def test_hold_only_not_repeated(self):
        ref=self.create(); a=obs('A',status='UNKNOWN',confirmation='UNKNOWN')
        p=Provider(self.capture('HOLD',1,(a,),('A',)))
        with pr._open_workflow(ref) as r:
            result=self.run_day(r,p)
            self.assertEqual(result.status,'OPEN_PARTIAL',result)
            self.assertEqual(len(p.calls),1)

    def test_duplicate_and_unavailable_supplement_no_writes(self):
        for duplicate in (False,True):
            with self.subTest(duplicate=duplicate):
                ref=self.create(); c=self.capture('MISS',1,(obs('A'),),('A','B'))
                p=Provider(c,c if duplicate else None)
                with pr._open_workflow(ref) as r:
                    result=self.run_day(r,p)
                    self.assertEqual(result.status,'OPEN_PARTIAL',result)
                    self.assertEqual(len(p.calls),2)
                    self.assertEqual(len(result.applied_commands),2)
                    self.assertEqual(len(good(r.order_view('NV01'))['order_coverage']),1)

    def test_wrong_scope_or_stale_supplement_preserves_partial(self):
        for kind in ('scope','stale','identity'):
            with self.subTest(kind=kind):
                ref=self.create(); a,b=obs('A'),obs('B')
                c=self.capture('MISS',2,(a,),('A','B'))
                if kind=='scope':
                    other=self.capture('BAD',3,(a,),('A',)); error='DAY_START_SUPPLEMENT_SCOPE_REGRESSION'
                elif kind=='stale':
                    other=self.capture('BAD',1,(a,b),('A','B')); error='DAY_START_SUPPLEMENT_NOT_NEWER'
                else:
                    other=self.capture('MISS',3,(a,b),('A','B')); error='CAPTURE_ROOT_IDENTITY_CONFLICT'
                with pr._open_workflow(ref) as r:
                    with self.assertRaisesRegex(ValueError,error): self.run_day(r,Provider(c,other))
                    self.assertEqual(len(good(r.order_view('NV01'))['order_coverage']),1)
                    fresh=self.capture('VALID',4,(a,b),('A','B'))
                    result=self.run_day(r,Provider(fresh))
                    self.assertEqual(result.status,'OPENED',result)
                    self.assertEqual(len(result.applied_commands),2)

    def test_missing_frozen_target_auto_rollover(self):
        ref=self.create(); a,b=obs('A'),obs('B'); fresh=replace(a,response_ref='NEXT_A',version=2)
        p=Provider(self.capture('MISS',1,(b,),('A','B')),
                   self.capture('FULL',2,(fresh,b),('A','B')))
        with pr._open_workflow(ref) as r:
            frozen,paused,targets,e=self.prepare(r,(a,),WorkKind.P)
            result=self.run_day(r,p)
            self.assertEqual(result.status,'OPENED',result)
            self.assertEqual(len(p.calls),2)
            self.assertEqual(good(r.history('CMD_FREEZE')),frozen)
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])

    def test_new_missing_then_hold_does_not_prevent_switch(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_A',version=2)
        b=obs('B',status='UNKNOWN',confirmation='UNKNOWN')
        p=Provider(self.capture('MISS_NEW',1,(fresh,),('A','B')),
                   self.capture('FULL_HOLD',2,(fresh,b),('A','B')))
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            result=self.run_day(r,p)
            self.assertEqual(result.status,'OPEN_PARTIAL',result)
            self.assertEqual(len(p.calls),2)
            self.assertEqual(p.calls[1][3:],(('A','B'),('B',)))
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])
            self.assertEqual(len(result.pending_works),1)
            self.assertEqual({s[2]:s[3] for s in good(r.order_view('NV01'))['shipments']},{'A':'OPEN','B':'HELD'})

    def test_uncertain_frozen_no_missing_no_supplement(self):
        ref=self.create(); a=obs('A'); shipped=replace(a,response_ref='NEXT_A',version=2,status='SHIPPED')
        p=Provider(self.capture('SHIPPED',1,(shipped,),('A',)))
        with pr._open_workflow(ref) as r:
            frozen,paused,targets,e=self.prepare(r,(a,),WorkKind.F)
            result=self.run_day(r,p)
            self.assertEqual(result.reason,'DAY_START_CLOSE_FACTS_REQUIRED')
            self.assertEqual(len(p.calls),1)
            self.assertEqual(good(r.history('CMD_FREEZE')),frozen)
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])

    def test_supplement_provider_failure_keeps_applied_partial(self):
        ref=self.create(); a,b=obs('A'),obs('B')
        class FailingProvider(Provider):
            def supplement(self,*args):
                raise RuntimeError('SYNTHETIC_SUPPLEMENT_FAILED')
        with pr._open_workflow(ref) as r:
            with self.assertRaisesRegex(RuntimeError,'SYNTHETIC_SUPPLEMENT_FAILED'):
                self.run_day(r,FailingProvider(self.capture('MISS',1,(a,),('A','B'))))
            self.assertEqual(len(good(r.order_view('NV01'))['order_coverage']),1)
        with pr._open_workflow(ref) as r:
            result=self.run_day(r,Provider(self.capture('FULL',2,(a,b),('A','B'))))
            self.assertEqual(result.status,'OPENED',result)
            self.assertEqual(len(result.applied_commands),2)
            self.assertEqual(len(good(r.order_view('NV01'))['order_coverage']),2)
