"""I3 finite capture scope union: actual synthetic Profile2 workflow."""
from dataclasses import replace
from datetime import timedelta
import json
import sqlite3
from contextlib import closing
from copy import deepcopy
import shutil
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.order_workflow import QueryBatch, validate_transition
from logistics_core.identifiers import WorkKind, make_session_code
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_i1b as fixture
import test_data04_common_close_continuity as cc

class ScopeUnionTests(unittest.TestCase):
    create=fixture.CaptureBindingTests.create
    acquired=fixture.CaptureBindingTests.acquired
    close=cc.CommonCloseContinuityTests.close
    def capture(self,tag,items,scope,offset=0):
        return _make_capture('NV01','SYN-'+tag,self.acquired+timedelta(days=offset),scope,items)
    def apply(self,r,tag,c,e,scope,pos=0,expand=False):
        b=c.batch_for(scope,pos)
        return r.execute('finish_day_start_query','CMD_Q_'+tag,e,'EVIDENCE_'+tag,len(b.observations),batch=b,
            capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),expand_scope=expand)
    def begin(self,r):
        return good(r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
    def resume(self,r,tag,w):
        return good(r.execute('resume','CMD_RESUME_'+tag,w))['after']['attempts'][-1][0]
    def detail(self,q):
        e=q['after']['attempts'][-1][0]
        row=next(r for r in q['after']['order_domain']['order_coverage'] if r[1]==e)
        return json.loads(row[7]),row[4:6]
    def test_same_day_expansion_independent_partial_close_then_ordinary_resume(self):
        ref=self.create(); a,b,c=(obs(k,initial_quantity=4,remaining_quantity=4) for k in ('A','B','C'))
        with pr._open_workflow(ref) as r:
            e=self.begin(r)
            first=good(self.apply(r,'FIRST',self.capture('FIRST',(b,),('A','B')),e,('A','B')))
            self.assertEqual(self.detail(first)[0]['outcomes'],{'A':'MISSING','B':'PLANNED'})
            e=self.resume(r,'TWO',first['work']); fresh_b=replace(b,response_ref='R2',version=2)
            source=self.capture('SECOND',(fresh_b,c),('B','C'))
            for tag,scope,expand in [('SHRINK',('B','C'),True),('INVENT',('A','B','C','D'),True),('LEGACY',('A','B','C'),False)]:
                bad=self.apply(r,tag,source,e,scope,expand=expand)
                self.assertTrue(bad.nonapply_confirmed,bad); self.assertIn('CAPTURE_SCOPE_CONFLICT',bad.error)
            second=good(self.apply(r,'SECOND',source,e,('A','B','C'),expand=True))
            self.assertEqual(second['work'],first['work'])
            self.assertEqual(self.detail(second)[0]['outcomes'],{'A':'MISSING','B':'PLANNED','C':'PLANNED'})
            self.assertEqual(self.detail(second)[1],[0,'PARTIAL'])
            done,n=self.close(r,'NEW',WorkKind.P,(c,),e,0); self.assertEqual(n,1)
            self.assertEqual(good(r.history('CMD_Q_FIRST')),first)
            e=self.resume(r,'THREE',first['work'])
            # Ordinary retry must retain the expanded scope, not revert to A/B.
            bad=r.execute('finish_query_cycle','CMD_SHRINK_ORDINARY',e,'EVIDENCE_SHRINK',2,
                          batch=QueryBatch(0,1,('A','B'),(a,fresh_b)))
            self.assertTrue(bad.nonapply_confirmed,bad); self.assertIn('ORDER_COVERAGE_SCOPE_CONFLICT',bad.error)
            last=good(r.execute('finish_query_cycle','CMD_ORDINARY',e,'EVIDENCE_ORDINARY',3,
                batch=QueryBatch(0,1,('A','B','C'),(a,fresh_b,c))))
            self.assertEqual(last['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(self.detail(last)[1],[1,'SUCCESS'])
            self.assertEqual(len(last['after']['order_domain']['mock_box_tracking']),1)
            with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
                plan=json.loads(con.execute("SELECT plan_json FROM operation_registry WHERE step_key='CMD_Q_SECOND'").fetchone()[0])
            validate_transition(plan,second['before'],second['after'],second['work'])
            unmarked=deepcopy(plan); del unmarked['args']['scope_union_contract']
            with self.assertRaises(ValueError):
                validate_transition(unmarked,second['before'],second['after'],second['work'])
        with pr._open_workflow(ref) as r:
            for k,v in [('CMD_Q_FIRST',first),('CMD_Q_SECOND',second),('CMD_END_NEW',done),('CMD_ORDINARY',last)]:
                self.assertEqual(good(r.history(k)),v)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
    def test_next_day_expansion_twice_preserves_original_and_new_missing_then_switch(self):
        ref=self.create(); a,b,c,d_new=(obs(k) for k in ('A','B','C','D'))
        with pr._open_workflow(ref) as r:
            e=self.begin(r)
            first=good(self.apply(r,'FIRST',self.capture('FIRST',(),('A',)),e,('A',)))
            e=self.resume(r,'TWO',first['work'])
            second=good(self.apply(r,'SECOND',self.capture('SECOND',(b,),('B','C'),1),e,('A','B','C'),expand=True))
            d,pos=self.detail(second); self.assertEqual(d['outcomes'],{'A':'MISSING','B':'PLANNED','C':'MISSING'}); self.assertEqual(pos,[0,'PARTIAL'])
            self.assertEqual(d['acquisition_day'],(DAY+timedelta(days=1)).isoformat())
            e=self.resume(r,'THREE',first['work']); fresh_b=replace(b,response_ref='NEXT_B',version=2)
            source=self.capture('THIRD',(fresh_b,d_new),('B','D'),1)
            third=good(self.apply(r,'THIRD',source,e,('A','B','C','D'),expand=True))
            self.assertEqual(self.detail(third)[0]['outcomes'],{'A':'MISSING','B':'PLANNED','C':'MISSING','D':'PLANNED'})
            self.assertEqual(self.detail(third)[1],[0,'PARTIAL'])
            e=self.resume(r,'FOUR',first['work'])
            source=self.capture('FOURTH',(a,fresh_b,c,d_new),('A','B','C','D'),1)
            fourth=good(self.apply(r,'FOURTH',source,e,('A','B','C','D'),expand=True))
            self.assertEqual(self.detail(fourth)[1],[1,'SUCCESS'])
            today=DAY+timedelta(days=1)
            sw=good(r.execute('day_start_switch','CMD_SWITCH','NV01',today,make_session_code('NV01',DAY),'EVIDENCE_SWITCH',
                batch=source.full_batch((),1),capture=json.loads(source.canonical),capture_sha256=source.sha256,
                as_of=source.acquired_at.isoformat(),capture_command='CMD_Q_FOURTH'))
            self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED')
            self.assertEqual(sw['after']['session'][0][2:4],[today.isoformat(),'OPEN'])
            self.assertEqual(sw['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual({x[2] for x in sw['after']['order_domain']['shipments']},{'A','B','C','D'})
        with pr._open_workflow(ref) as r:
            for k,v in [('CMD_Q_FIRST',first),('CMD_Q_SECOND',second),('CMD_Q_THIRD',third),('CMD_Q_FOURTH',fourth),('CMD_SWITCH',sw)]: self.assertEqual(good(r.history(k)),v)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
    def test_marker_validation(self):
        from logistics_core._ledger_replay import _validate_plan_fields
        from logistics_core._db_boundary import BoundaryError
        base={'execution':'','evidence':'','observed_count':0,'batch':{},'config':{},'capture':{},'capture_sha256':'','capture_command':None}
        for v in (True,0,2,'1',None):
            with self.subTest(v=v),self.assertRaises((ValueError,BoundaryError)):
                _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base|{'scope_union_contract':v}},2)
        _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base|{'scope_union_contract':1}},2)
        with self.assertRaises((ValueError,BoundaryError)):
            _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base|{'scope_union_contract':1}},1)
    def test_prior_run_resume_on_next_day_while_unrelated_query_missing(self):
        for kind in (WorkKind.P,WorkKind.F):
            with self.subTest(kind=kind):
                ref=self.create(); a,b=obs('A'),obs('B'); fresh=replace(a,response_ref='NEXT_A',version=2)
                today=DAY+timedelta(days=1)
                with pr._open_workflow(ref) as r:
                    e=self.begin(r)
                    first=good(self.apply(r,'FIRST',self.capture('FIRST',(a,),('A','B')),e,('A','B')))
                    target=next(s[1] for s in first['after']['order_domain']['shipments'] if s[2]=='A')
                    run=good(r.execute('start_close','CMD_FREEZE','NV01',DAY,kind,(target,),e,'EVIDENCE_FREEZE'))
                    paused=good(r.execute('pause','CMD_PAUSE',run['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
                    e=self.resume(r,'Q',first['work'])
                    # An incomplete next-day capture does not permit release of A.
                    missing=good(self.apply(r,'MISSING',self.capture('MISSING',(),('A','B'),1),e,('A','B'),expand=True))
                    bad=r.execute('resume','CMD_BAD_MISSING',run['work'],rollover_day=today)
                    self.assertTrue(bad.nonapply_confirmed,bad); self.assertIn('QUERY_REQUIRES_RESUME',bad.error)
                    e=self.resume(r,'Q2',first['work'])
                    q=good(self.apply(r,'NEXT',self.capture('NEXT',(fresh,),('A','B'),1),e,('A','B'),expand=True))
                    self.assertEqual(self.detail(q)[0]['outcomes']['B'],'MISSING')
                    # Old same-day resume cannot treat tomorrow's acquisition as old-day facts.
                    for tag,kw in [('OLD',{}),('FUTURE',{'rollover_day':today+timedelta(days=1)})]:
                        bad=r.execute('resume','CMD_BAD_'+tag,run['work'],**kw)
                        self.assertTrue(bad.nonapply_confirmed,bad); self.assertIn('QUERY_REQUIRES_RESUME',bad.error)
                    resumed=good(r.execute('resume','CMD_ROLLOVER_RESUME',run['work'],rollover_day=today))
                    self.assertEqual(resumed['after']['revisions'],run['after']['revisions'])
                    end=good(r.execute('finish_close_cycle','CMD_ROLL',resumed['after']['attempts'][-1][0],'EVIDENCE_ROLL',mock_boxes=(),resolutions={target:{'disposition':'SAFE_UNSHIPPED','occurrence':list(fresh.occurrence)}},coverage_execution=e,rollover_day=today))
                    self.assertEqual(end['after']['run'][0][3],'ROLLED_OVER')
                    self.assertEqual(end['after']['session'][0][3],'OPEN')
                    self.assertEqual(end['after']['order_domain']['mock_box_tracking'],[])
                    self.assertEqual(next(s[3] for s in end['after']['order_domain']['shipments'] if s[2]=='A'),'OPEN')
                    self.assertEqual(good(r.history('CMD_Q_NEXT')),q)
                    e=self.resume(r,'Q3',first['work'])
                    source=self.capture('COMPLETE',(fresh,b),('A','B'),1)
                    last=good(self.apply(r,'COMPLETE',source,e,('A','B'),expand=True))
                    self.assertEqual(last['after']['work'][0][6],'SUCCEEDED')
                    sw=good(r.execute('day_start_switch','CMD_SWITCH','NV01',today,make_session_code('NV01',DAY),'EVIDENCE_SWITCH',batch=source.full_batch((),1),capture=json.loads(source.canonical),capture_sha256=source.sha256,as_of=source.acquired_at.isoformat(),capture_command='CMD_Q_COMPLETE'))
                    self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED')
                with pr._open_workflow(ref) as r:
                    for key,value in [('CMD_FREEZE',run),('CMD_PAUSE',paused),('CMD_Q_MISSING',missing),('CMD_ROLLOVER_RESUME',resumed),('CMD_ROLL',end),('CMD_SWITCH',sw)]: self.assertEqual(good(r.history(key)),value)
                cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
                self.assertEqual(backup._verify_capture(cap)['version'],2)
    def test_next_day_cancel_and_external_effect_distinct_with_replay_counterexample(self):
        from logistics_core._db_boundary import BoundaryError
        from logistics_core._ledger_replay import _logical_records
        from logistics_core.backup import _validate_workflow_recovery, _WORKFLOW_TABLES
        from logistics_core.operation_store import _canonical, _digest
        today=DAY+timedelta(days=1)
        for status in ('CANCELLED','SHIPPED'):
            with self.subTest(status=status):
                ref=self.create(); a=obs('A')
                fresh=replace(a,response_ref='NEXT_A',version=2,status=status,remaining_quantity=0 if status=='CANCELLED' else 10)
                with pr._open_workflow(ref) as r:
                    e=self.begin(r)
                    q=good(self.apply(r,'FIRST',self.capture('FIRST',(a,),('A','B')),e,('A','B')))
                    target=next(s[1] for s in q['after']['order_domain']['shipments'] if s[2]=='A')
                    started=good(r.execute('start_close','CMD_FREEZE','NV01',DAY,WorkKind.F,(target,),e,'EVIDENCE_FREEZE'))
                    good(r.execute('pause','CMD_PAUSE',started['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
                    e=self.resume(r,'Q',q['work'])
                    latest=good(self.apply(r,'NEXT',self.capture('NEXT',(fresh,),('A','B'),1),e,('A','B'),expand=True))
                    self.assertEqual(self.detail(latest)[0]['outcomes']['B'],'MISSING')
                    resume=r.execute('resume','CMD_RESUME_NEXT',started['work'],rollover_day=today)
                    if status=='SHIPPED':
                        self.assertTrue(resume.nonapply_confirmed,resume)
                        self.assertIn('QUERY_REQUIRES_RESUME',resume.error)
                        self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
                        self.assertEqual(good(r.history('CMD_FREEZE')),started)
                        continue
                    resumed=good(resume)
                    end=good(r.execute('finish_close_cycle','CMD_ROLL',resumed['after']['attempts'][-1][0],
                        'EVIDENCE_ROLL',mock_boxes=(),resolutions={target:{'disposition':'EXCLUDED','occurrence':list(fresh.occurrence)}},
                        coverage_execution=e,rollover_day=today))
                    self.assertEqual(end['after']['run'][0][3],'ROLLED_OVER')
                    self.assertEqual(end['after']['order_domain']['shipments'][0][3:5],['EXCLUDED','CANCELLED'])
                    self.assertEqual(end['after']['order_domain']['mock_box_tracking'],[])
                    self.assertEqual(good(r.history('CMD_Q_NEXT')),latest)
                    binding=r._guard.fence.binding
                with pr._open_workflow(ref) as r:
                    self.assertEqual(good(r.history('CMD_ROLL')),end)
                # Alter only logical replay input (no DB modification). A
                # recomputed plan digest cannot make tomorrow's date valid.
                with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
                    reg=con.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall()
                    aud=con.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
                    wf=[con.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
                records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
                i=next(i for i,(row,_) in enumerate(records) if row[2]=='CMD_RESUME_NEXT')
                row,audit=records[i]; plan=json.loads(row[6]); plan['args']['rollover_day']=(today+timedelta(days=1)).isoformat()
                text=_canonical(plan); records[i]=((*row[:6],text,_digest(text),*row[8:]),audit)
                with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
                    _validate_workflow_recovery([[],reg,aud],wf,allow_unresolved=True,
                        order_domain=end['after']['order_domain'],logical_records=iter(records))
