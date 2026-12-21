"""Single control entry; real isolated Profile2 DB, synthetic provider only."""
from dataclasses import replace
from datetime import timedelta
import json
import shutil
import unittest

from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_i2a as fixture
import test_data04_common_close_continuity as cc


class DayStartControlTests(unittest.TestCase):
    create=fixture.PriorRunRolloverTests.create
    acquired=fixture.PriorRunRolloverTests.acquired
    query=fixture.PriorRunRolloverTests.query
    prepare=fixture.PriorRunRolloverTests.prepare
    today=DAY+timedelta(days=1)

    def capture(self, tag, observations, expected=None, offset=1):
        return _make_capture('NV01','SYN-I4-'+tag,self.acquired+timedelta(days=offset),
                             tuple(o.item_key for o in observations) if expected is None else expected,observations)

    def run_day(self,r,c):
        calls=[]
        def provider(account,day,known):
            calls.append((account,day,known)); return c
        result=r.day_start('NV01',c.acquisition_day,provider,as_of=c.acquired_at)
        self.assertLessEqual(len(calls),1)
        return result,calls

    def test_fresh_and_repeated_today(self):
        ref=self.create(); c=self.capture('FIRST',(obs('A'),),offset=0)
        with pr._open_workflow(ref) as r:
            result,calls=self.run_day(r,c)
            self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(calls),1)
            self.assertEqual(len(result.applied_commands),2)
            self.assertEqual(result.pending_works,())
            for k in result.applied_commands: good(r.history(k))
            again,calls=self.run_day(r,c)
            self.assertEqual(again.status,'ALREADY_OPEN'); self.assertFalse(calls)
            self.assertEqual(again.applied_commands,()); self.assertEqual(again.session,result.session)
        with pr._open_workflow(ref) as r:
            again,calls=self.run_day(r,c); self.assertEqual(again.status,'ALREADY_OPEN'); self.assertFalse(calls)

    def test_normal_prior_switch_with_new_hold(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4)
        new=replace(a,response_ref='NEXT_A',version=2)
        b=obs('B',status='UNKNOWN',confirmation='UNKNOWN')
        with pr._open_workflow(ref) as r:
            q,e=self.query(r,'FIRST',(a,),0)
            result,calls=self.run_day(r,self.capture('NEXT',(new,b)))
            self.assertEqual(result.status,'OPEN_PARTIAL',result); self.assertEqual(calls,[('NV01',self.today,('A',))])
            self.assertEqual(len(result.applied_commands),3)
            v=good(r._day_start_view('NV01'))
            self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
            self.assertEqual(len(v['pending_works']),1); self.assertEqual(v['pending_works'][0][2],self.today.isoformat())
            switched=good(r.history(result.applied_commands[-1])); self.assertEqual(switched['after']['work'][0][6],'PARTIAL')
            domain=good(r.order_view('NV01')); self.assertEqual(len(domain['order_observations']),3)
            targets={s[2]:s[1] for s in domain['shipments']}
            # Today's normal A uses the ordinary P engine despite B's HOLD.
            p=good(r.execute('start_close','CMD_TODAY_P','NV01',self.today,WorkKind.P,(targets['A'],),switched['after']['attempts'][0][0],'EVIDENCE_TODAY_P'))
            from logistics_core.order_workflow import MockBox
            done=good(r.execute('finish_close_cycle','CMD_TODAY_END',p['after']['attempts'][0][0],'EVIDENCE_TODAY_END',
                mock_boxes=(MockBox('NV01',p['work'],1,targets['A'],1,'0000000001'),),resolutions={targets['A']:{'disposition':'MOCK_COMPLETED','occurrence':list(new.occurrence)}},coverage_execution=switched['after']['attempts'][0][0]))
            self.assertEqual(len(done['after']['order_domain']['mock_box_tracking']),1)
            # Existing strict backup correctly rejects unresolved Q. Resolve
            # B using a fresh capture before claiming a strict backup PASS.
            fresh_b=replace(b,response_ref='NEXT_B',version=2,status='PAID',confirmation='NO')
            completed,calls=self.run_day(r,self.capture('B_RESOLVED',(new,fresh_b)))
            self.assertEqual(completed.status,'OPENED',completed)
            self.assertEqual(completed.session,result.session)
            self.assertEqual(len(calls),1)
            self.assertEqual(len(good(r.order_view('NV01'))['mock_box_tracking']),1)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history(result.applied_commands[-1])),switched)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_sessionless_failed_query_next_day(self):
        ref=self.create(); c=self.capture('NEXT',(obs('A'),))
        with pr._open_workflow(ref) as r:
            b=good(r.execute('begin','CMD_FAIL_BEGIN','NV01',DAY,WorkKind.Q))
            failed=good(r.execute('pause','CMD_FAIL_PAUSE',b['after']['attempts'][0][0],'EVIDENCE_FAIL',failed=True))
        with pr._open_workflow(ref) as r:
            result,calls=self.run_day(r,c)
            self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(calls),1)
            old=good(r.history(result.applied_commands[1])); self.assertEqual(old['work'],b['work'])
            row=old['after']['order_domain']['order_coverage'][0]
            self.assertEqual(json.loads(row[7])['acquisition_day'],self.today.isoformat())
            self.assertEqual(good(r.history('CMD_FAIL_PAUSE')),failed)
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])

    def test_prior_frozen_run_single_acquisition(self):
        for kind in (WorkKind.P,WorkKind.F):
            with self.subTest(kind=kind):
                ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_A',version=2)
                with pr._open_workflow(ref) as r:
                    frozen,paused,targets,e=self.prepare(r,(a,),kind)
                with pr._open_workflow(ref) as r:
                    result,calls=self.run_day(r,self.capture('NEXT',(fresh,)))
                    self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(calls),1)
                    self.assertEqual(len(result.applied_commands),5)
                    roll=good(r.history(result.applied_commands[-2])); self.assertEqual(roll['after']['run'][0][3],'ROLLED_OVER')
                    self.assertFalse(roll['after']['order_domain']['mock_box_tracking'])
                    self.assertEqual(good(r.history('CMD_FREEZE')),frozen)
                    self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])

    def test_missing_then_supplement_no_repeat_and_scope_preserved(self):
        ref=self.create(); a,b=obs('A'),obs('B'); fresh=replace(a,response_ref='NEXT_A',version=2)
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            c=self.capture('MISSING',(b,),('A','B'))
            first,calls=self.run_day(r,c); self.assertEqual(first.status,'DEFERRED',first); self.assertEqual(len(calls),1)
            v=good(r._day_start_view('NV01')); self.assertEqual([s[3] for s in v['sessions']],['OPEN'])
            again,calls=self.run_day(r,c); self.assertEqual(again.status,'DEFERRED',again); self.assertFalse(again.applied_commands)
            self.assertEqual(good(r._day_start_view('NV01')),v)
            # Second provider supplies a new independently complete capture,
            # not an unverified union of two responses.
            c2=self.capture('COMPLETE',(fresh,b))
            result,calls=self.run_day(r,c2); self.assertEqual(result.status,'OPENED',result); self.assertEqual(calls,[('NV01',self.today,('A','B'))])
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])

    def test_uncertain_frozen_effect_not_released(self):
        ref=self.create(); a=obs('A'); shipped=replace(a,response_ref='NEXT_A',version=2,status='SHIPPED')
        with pr._open_workflow(ref) as r:
            frozen,paused,targets,e=self.prepare(r,(a,),WorkKind.P)
            result,calls=self.run_day(r,self.capture('SHIPPED',(shipped,obs('B'))))
            self.assertEqual(result.status,'DEFERRED',result); self.assertEqual(result.reason,'DAY_START_CLOSE_FACTS_REQUIRED')
            self.assertEqual(len(calls),1); self.assertEqual(len(result.applied_commands),2)
            self.assertEqual(good(r.history('CMD_FREEZE')),frozen)
            v=good(r._day_start_view('NV01')); self.assertEqual([s[3] for s in v['sessions']],['OPEN'])
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
            self.assertEqual(v['pending_works'][0][0],frozen['work'])

    def test_provider_failure_and_wrong_day_no_commands(self):
        ref=self.create(); c=self.capture('FIRST',(obs('A'),),offset=0)
        with pr._open_workflow(ref) as r:
            def bad(*args): raise RuntimeError('SYNTHETIC_PROVIDER_FAILED')
            with self.assertRaisesRegex(RuntimeError,'SYNTHETIC_PROVIDER_FAILED'):
                r.day_start('NV01',DAY,bad,as_of=c.acquired_at)
            with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_OR_ACCOUNT_MISMATCH'):
                r.day_start('NV01',self.today,lambda *args:c,as_of=c.acquired_at+timedelta(days=1))
            self.assertEqual(good(r._day_start_view('NV01')),dict(sessions=[],pending_works=[],attempts=[]))

    def test_today_closed_and_next_day_ordinary_q01(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            first,calls=self.run_day(r,self.capture('FIRST',(a,),offset=0))
            q=good(r.history(first.applied_commands[-1]))
            done,n=cc.CommonCloseContinuityTests.close(self,r,'I4FINAL',WorkKind.F,(a,),q['after']['attempts'][0][0],0)
            self.assertEqual(n,1)
            closed,calls=self.run_day(r,self.capture('IGNORED',(a,),offset=0))
            self.assertEqual(closed.status,'ALREADY_CLOSED'); self.assertFalse(calls)
            b=obs('B')
            result,calls=self.run_day(r,self.capture('TOMORROW',(b,)))
            self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(result.applied_commands),2)
            self.assertEqual(calls,[('NV01',self.today,())])
            self.assertEqual(good(r.history('CMD_END_I4FINAL')),done)
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])

    def test_applied_prior_root_after_reopen_no_duplicate(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_A',version=2)
        c=self.capture('NEXT',(fresh,))
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            e=good(r.execute('begin','CMD_OLD_BEGIN','NV01',DAY,WorkKind.Q))['after']['attempts'][0][0]
            prior=good(r.execute('finish_day_start_query','CMD_PRIOR_ROOT',e,'EVIDENCE_PRIOR',1,
                batch=c.full_batch((),1),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat()))
        with pr._open_workflow(ref) as r:
            result,calls=self.run_day(r,c)
            self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(result.applied_commands),1)
            self.assertEqual(good(r.history('CMD_PRIOR_ROOT')),prior)
            self.assertEqual(len(good(r.order_view('NV01'))['order_coverage']),3)

    def test_running_q_clean_reopen_and_prior_scope_reject(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_A',version=2); b=obs('B')
        c=self.capture('NEXT',(fresh,b))
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            begun=good(r.execute('begin','CMD_RUNNING','NV01',DAY,WorkKind.Q))
            e=begun['after']['attempts'][0][0]
        with pr._open_workflow(ref) as r:
            # Prior-only contract must not hide an existing unresolved A.
            rejected=r.execute('finish_day_start_query','CMD_BAD_SCOPE',e,'EVIDENCE_BAD_SCOPE',1,
                batch=c.batch_for(('B',),1),capture=json.loads(c.canonical),capture_sha256=c.sha256,
                as_of=c.acquired_at.isoformat(),expand_scope=True,prior_scope=True)
            self.assertTrue(rejected.nonapply_confirmed,rejected); self.assertIn('CAPTURE_SCOPE_CONFLICT',rejected.error)
            result,calls=self.run_day(r,c)
            self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(result.applied_commands),2)
            q=good(r.history(result.applied_commands[0])); self.assertEqual(q['work'],begun['work'])
            self.assertEqual(q['after']['attempts'][0][0],e)
            self.assertEqual(json.loads(q['after']['order_domain']['order_coverage'][-1][7])['expected'],['A'])

    def test_prior_scope_marker_rejects_same_day_and_wrong_values(self):
        from logistics_core._ledger_replay import _validate_plan_fields
        from logistics_core._db_boundary import BoundaryError
        base=dict(execution='',evidence='',observed_count=0,batch={},config={},capture={},capture_sha256='',capture_command=None,scope_union_contract=1,acquisition_day=self.today.isoformat())
        for marker in (True,0,2,'1',None):
            with self.subTest(marker=marker),self.assertRaises((ValueError,BoundaryError)):
                _validate_plan_fields(dict(action='FINISH_DAY_START_QUERY',args=base|{'prior_scope_contract':marker}),2)
        base['prior_scope_contract']=1
        _validate_plan_fields(dict(action='FINISH_DAY_START_QUERY',args=base),2)
        for field in ('acquisition_day','scope_union_contract'):
            bad=base.copy(); del bad[field]
            with self.assertRaises((ValueError,BoundaryError)):
                _validate_plan_fields(dict(action='FINISH_DAY_START_QUERY',args=bad),2)

    def test_prior_confirmed_cancel_and_new_order_single_call(self):
        ref=self.create(); a=obs('A'); b=obs('B'); cancelled=replace(a,response_ref='NEXT_A',version=2,status='CANCELLED',remaining_quantity=0)
        with pr._open_workflow(ref) as r:
            frozen,paused,targets,e=self.prepare(r,(a,),WorkKind.F)
            result,calls=self.run_day(r,self.capture('CANCEL',(cancelled,b)))
            self.assertEqual(result.status,'OPENED',result); self.assertEqual(len(calls),1)
            d=good(r.order_view('NV01')); self.assertEqual({s[2]:s[3] for s in d['shipments']},{'A':'EXCLUDED','B':'OPEN'})
            self.assertFalse(d['mock_box_tracking'])
            self.assertEqual(good(r.history(result.applied_commands[-2]))['after']['run'][0][3],'ROLLED_OVER')
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_independent_account_and_running_close_not_taken_over(self):
        ref=self.create(); a=obs('A')
        with pr._open_workflow(ref) as r:
            q,e=self.query(r,'FIRST',(a,),0)
            target=q['after']['order_domain']['shipments'][0][1]
            frozen=good(r.execute('start_close','CMD_RUNNING_CLOSE','NV01',DAY,WorkKind.P,(target,),e,'EVIDENCE_FREEZE'))
            result,calls=self.run_day(r,self.capture('NEXT',(replace(a,response_ref='NEXT_A',version=2),)))
            self.assertEqual(result.status,'DEFERRED'); self.assertFalse(calls)
            self.assertFalse(result.applied_commands); self.assertEqual(result.pending_works,(frozen['work'],))
            b=replace(obs('B'),account='NV02'); c=_make_capture('NV02','SYN-SECOND',self.acquired+timedelta(days=1),('B',),(b,))
            # The shared pair permits a different account whose state has
            # passed the same authority check; no mutation of NV01.
            result=r.day_start('NV02',self.today,lambda *args:c,as_of=c.acquired_at)
            self.assertEqual(result.status,'OPENED',result)
            self.assertEqual(good(r.history('CMD_RUNNING_CLOSE')),frozen)
            self.assertEqual(good(r._day_start_view('NV01'))['pending_works'][0][6],'RUNNING')

    def test_changed_capture_identity_is_not_new_evidence(self):
        ref=self.create(); a,b=obs('A'),obs('B'); c=self.capture('MISSING',(b,),('A','B'))
        with pr._open_workflow(ref) as r:
            first,calls=self.run_day(r,c); self.assertEqual(first.status,'OPEN_PARTIAL')
            before=good(r._day_start_view('NV01'))
            altered=self.capture('MISSING',(a,b),('A','B'))
            with self.assertRaisesRegex(ValueError,'CAPTURE_ROOT_IDENTITY_CONFLICT'):
                self.run_day(r,altered)
            self.assertEqual(good(r._day_start_view('NV01')),before)
