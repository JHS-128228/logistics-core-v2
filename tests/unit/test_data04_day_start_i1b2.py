"""Actual acquisition day for prior Q; no live Session switch yet."""
from datetime import datetime, timedelta, timezone
from dataclasses import asdict, replace
from copy import deepcopy
import json
import shutil
import sqlite3
from contextlib import closing
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture, _validate_binding, _binding_shape
from logistics_core.order_workflow import QueryBatch, _coverage_acquisition_day, _close_cutoff_facts, validate_transition
from logistics_core.identifiers import WorkKind, make_session_code, make_work_code, make_execution_code, parse_identifier
from logistics_core.operation_store import _canonical
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_common_close_continuity as fixture

TODAY=DAY+timedelta(days=1)
KST=timezone(timedelta(hours=9))
ACQUIRED=datetime.combine(TODAY,datetime.min.time(),tzinfo=KST)

def execution(day):
    return make_execution_code(make_work_code(make_session_code('NV01',day),WorkKind.Q,1),1)

def capture(day=TODAY):
    return _make_capture('NV01','SYN-TODAY',datetime.combine(day,datetime.min.time(),tzinfo=KST),('A',),(obs('A'),))

def args(c,e,pos,*,ref=None):
    return dict(execution=e,capture=json.loads(c.canonical) if ref is None else None,
                capture_command=ref,capture_sha256=c.sha256,batch=json.loads(_canonical(asdict(c.full_batch((),pos)))),
                **({'acquisition_day':c.acquisition_day.isoformat()} if c.acquisition_day!=parse_identifier(e).work_date else {}))

class AcquisitionDayTests(unittest.TestCase):
    create=fixture.CommonCloseContinuityTests.create
    def prior_query(self,r,c):
        b=good(r.execute('begin','CMD_BEGIN_OLD','NV01',DAY,WorkKind.Q)); e=b['after']['attempts'][0][0]
        failed=good(r.execute('pause','CMD_FAIL_OLD',e,'EVIDENCE_FAIL',failed=True))
        self.assertEqual(failed['after']['session'],[])
        resumed=good(r.execute('resume','CMD_RESUME_OLD',b['work'])); e=resumed['after']['attempts'][-1][0]
        q=good(r.execute('finish_day_start_query','CMD_CAPTURE',e,'EVIDENCE_CAPTURE',1,
                batch=c.full_batch((),0),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=ACQUIRED.isoformat()))
        self.assertEqual(q['work'],b['work']); self.assertEqual(q['after']['work'][0][2],DAY.isoformat())
        self.assertEqual(q['after']['session'][0][2],DAY.isoformat()); self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
        return q,e,failed

    def test_actual_next_day_failed_query_recovery_reopen_backup(self):
        ref=self.create(); c=capture()
        with pr._open_workflow(ref) as r:
            q,e,failed=self.prior_query(r,c)
            domain=good(r.order_view('NV01')); row=domain['order_coverage'][0]
            self.assertEqual(row[1],e); self.assertEqual(json.loads(row[7])['acquisition_day'],TODAY.isoformat())
            self.assertEqual(_coverage_acquisition_day(row),TODAY.isoformat())
            self.assertEqual(len(domain['order_observations']),1)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_CAPTURE')),q)
            self.assertEqual(good(r.history('CMD_FAIL_OLD')),failed)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
        candidate=backup._inactive_candidate(cap); self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['version'],2)

    def test_cross_day_root_can_bind_today_ref_at_history_prefix(self):
        ref=self.create(); c=capture()
        with pr._open_workflow(ref) as r:
            q,e,_=self.prior_query(r,c)
            domain=json.loads(_canonical(good(r.order_view('NV01'))))
        self.assertEqual(_validate_binding(args(c,execution(TODAY),1,ref='CMD_CAPTURE'),{'CMD_CAPTURE':(c,e)},domain,[e]),c)
        # Old-day normal close cannot use later acquisition as old-day fact.
        _,shipments,verified,_,_=_close_cutoff_facts(domain,'NV01',DAY.isoformat(),e,[e])
        self.assertFalse(verified(next(iter(shipments.values())),'PLANNED'))
        # Prospective coverage in a logical copy, not a live switch.
        row=deepcopy(domain['order_coverage'][0]); row[1]=execution(TODAY)
        row[2:5]=[1,2,2]; d=json.loads(row[7]); d.pop('acquisition_day'); row[7]=_canonical(d)
        domain['order_coverage'].append(row)
        _,shipments,verified,_,_=_close_cutoff_facts(domain,'NV01',TODAY.isoformat(),row[1],[e,row[1]])
        self.assertTrue(verified(next(iter(shipments.values())),'PLANNED'))

    def test_acquisition_day_plan_coverage_mismatch_rejected(self):
        ref=self.create(); c=capture()
        with pr._open_workflow(ref) as r: q,e,_=self.prior_query(r,c)
        before=json.loads(_canonical(q['before'])); after=json.loads(_canonical(q['after']))
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            plan=json.loads(con.execute("SELECT plan_json FROM operation_registry WHERE step_key='CMD_CAPTURE'").fetchone()[0])
        validate_transition(plan,before,after,q['work'])
        row=after['order_domain']['order_coverage'][0]; d=json.loads(row[7]); d.pop('acquisition_day'); row[7]=_canonical(d)
        with self.assertRaisesRegex(ValueError,'CAPTURE_COVERAGE_DAY_MISMATCH'):
            validate_transition(plan,before,after,q['work'])

    def test_marker_and_backward_day_rejected(self):
        c=capture(); original=args(c,execution(DAY),0)
        self.assertEqual(_binding_shape(original,original['execution']),c)
        for value in (DAY.isoformat(),(TODAY+timedelta(days=1)).isoformat(),None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                _binding_shape(original|{'acquisition_day':value},original['execution'])
        missing=dict(original); del missing['acquisition_day']
        with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_OR_ACCOUNT_MISMATCH'):
            _binding_shape(missing,missing['execution'])
        ref=self.create()
        with pr._open_workflow(ref) as r:
            b=good(r.execute('begin','CMD_BEGIN','NV01',TODAY,WorkKind.Q)); e=b['after']['attempts'][0][0]
            stale=capture(DAY)
            with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_OR_ACCOUNT_MISMATCH'):
                r.execute('finish_day_start_query','CMD_STALE',e,'EVIDENCE_STALE',1,batch=stale.full_batch((),0),capture=json.loads(stale.canonical),capture_sha256=stale.sha256,as_of=stale.acquired_at.isoformat())
            q=good(r.execute('finish_day_start_query','CMD_VALID',e,'EVIDENCE_VALID',1,batch=c.full_batch((),0),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=ACQUIRED.isoformat()))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')

    def test_next_day_partial_same_work_and_no_regression_of_capture_day(self):
        ref=self.create(); a=obs('A'); b=obs('B')
        with pr._open_workflow(ref) as r:
            start=good(r.execute('begin','CMD_BEGIN_OLD','NV01',DAY,WorkKind.Q)); e=start['after']['attempts'][0][0]
            previous=good(r.execute('finish_query_cycle','CMD_PARTIAL',e,'EVIDENCE_PARTIAL',1,
                batch=QueryBatch(0,1,('A','B'),(a,))))
            self.assertEqual(previous['after']['work'][0][6],'PARTIAL')
        with pr._open_workflow(ref) as r:
            resumed=good(r.execute('resume','CMD_RESUME',previous['work'])); e=resumed['after']['attempts'][-1][0]
            fresh=replace(a,response_ref='RESPONSE_TODAY'); c=_make_capture('NV01','SYN-NEXT',ACQUIRED,('A','B'),(fresh,b))
            q=good(r.execute('finish_day_start_query','CMD_CAPTURE',e,'EVIDENCE_CAPTURE',2,
                batch=c.full_batch((),0),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=ACQUIRED.isoformat()))
            self.assertEqual(q['work'],previous['work']); self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            domain=json.loads(_canonical(good(r.order_view('NV01'))))
            history=[previous['after']['attempts'][-1][0],e]
            self.assertEqual([_coverage_acquisition_day(next(row for row in domain['order_coverage'] if row[1]==x)) for x in history], [DAY.isoformat(),TODAY.isoformat()])
            self.assertEqual(len(domain['order_observations']),3)
            old=_make_capture('NV01','SYN-OLD',datetime.combine(DAY,datetime.min.time(),tzinfo=KST),('A','B'),(a,b))
            # A historical prefix cannot grant a new older-day capture after a newer one.
            with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_REGRESSION'):
                _validate_binding(args(old,execution(DAY),1),{},domain,history)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_PARTIAL')),previous)
            self.assertEqual(good(r.history('CMD_CAPTURE')),q)

    def test_old_occurrence_not_refreshed_by_later_coverage_tag(self):
        ref=self.create(); c=capture(DAY)
        with pr._open_workflow(ref) as r:
            start=good(r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q)); e=start['after']['attempts'][0][0]
            good(r.execute('finish_day_start_query','CMD_ORIGINAL',e,'EVIDENCE_ORIGINAL',1,
                batch=c.full_batch((),0),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat()))
            domain=json.loads(_canonical(good(r.order_view('NV01'))))
        row=deepcopy(domain['order_coverage'][0]); row[1]=execution(TODAY); row[2:5]=[1,2,2]
        domain['order_coverage'].append(row)
        _,shipments,verified,_,_=_close_cutoff_facts(domain,'NV01',TODAY.isoformat(),row[1],[e,row[1]])
        self.assertFalse(verified(next(iter(shipments.values())),'PLANNED'))
