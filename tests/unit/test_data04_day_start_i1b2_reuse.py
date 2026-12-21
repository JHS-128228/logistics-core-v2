"""Capture-bound reuse of local planning and frozen observations (Profile2)."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import shutil
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import QueryBatch
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_common_close_continuity as fixture

class CaptureReuseTests(unittest.TestCase):
    create=fixture.CommonCloseContinuityTests.create
    acquired=datetime.combine(DAY,datetime.min.time(),tzinfo=timezone(timedelta(hours=9)))
    def capture(self,tag,*observations):
        return _make_capture('NV01','SYN-'+tag,self.acquired,tuple(o.item_key for o in observations),observations)
    def start(self,r,tag):
        b=good(r.execute('begin','CMD_BEGIN_'+tag,'NV01',DAY,WorkKind.Q))
        return b['after']['attempts'][-1][0]
    def finish(self,r,tag,c,pos,e,*,root=None,reuse=False):
        b=c.full_batch((),pos)
        return r.execute('finish_day_start_query','CMD_Q_'+tag,e,'EVIDENCE_'+tag,len(b.observations),
            batch=b,capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),
            capture_command=root,reuse_confirmed=reuse)
    def domain(self,r): return good(r.order_view('NV01'))
    def coverage(self,r,q):
        e=q['after']['attempts'][-1][0]
        return json.loads(next(row[7] for row in self.domain(r)['order_coverage'] if row[1]==e))
    def test_local_hold_reuse_current_master_and_reopen_backup(self):
        ref=self.create(); a=obs('A',code='NOT-MAPPED'); c=self.capture('LOCAL',a)
        with pr._open_workflow(ref) as r:
            q=good(self.finish(r,'ROOT',c,0,self.start(r,'ROOT')))
            self.assertEqual(self.coverage(r,q)['outcomes'],{'A':'LOCAL_HOLD'})
            old=self.domain(r)['shipments'][0]
            q2=good(self.finish(r,'HELD',c,1,self.start(r,'HELD'),root='CMD_Q_ROOT',reuse=True))
            self.assertEqual(self.coverage(r,q2)['outcomes'],{'A':'LOCAL_HOLD'})
        m=pr._PersistentMasterManager(ref)
        good(m.execute('register_product',change_id='REUSE-MAP',actor_ref='TEST',reason='SYNTHETIC',product_name='NOW MAPPED',components=((1,1),),code='NOT-MAPPED'))
        with pr._open_workflow(ref) as r:
            e=self.start(r,'REPLAN'); q3=good(self.finish(r,'REPLAN',c,2,e,root='CMD_Q_ROOT',reuse=True))
            self.assertEqual(self.coverage(r,q3)['outcomes'],{'A':'PLANNED'})
            dom=self.domain(r); self.assertEqual(len(dom['order_observations']),1)
            new=dom['shipments'][0]; self.assertEqual(new[:3],old[:3]); self.assertEqual(tuple(new[3:5]),('OPEN','PLANNED'))
            self.assertGreater(json.loads(new[5])['master']['revision_id'],json.loads(old[5])['master']['revision_id'])
            again=self.finish(r,'REPLAN',c,2,e,root='CMD_Q_ROOT',reuse=True)
            self.assertTrue(again.existing); self.assertEqual(good(again),q3)
        with pr._open_workflow(ref) as r:
            for tag,result in [('ROOT',q),('HELD',q2),('REPLAN',q3)]: self.assertEqual(good(r.history('CMD_Q_'+tag)),result)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
        candidate=backup._inactive_candidate(cap); self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['version'],2)
    def test_legacy_reference_without_marker_keeps_prior_behavior(self):
        ref=self.create(); c=self.capture('LOCAL',obs('A',code='NOT-MAPPED'))
        with pr._open_workflow(ref) as r:
            q=good(self.finish(r,'ROOT',c,0,self.start(r,'ROOT'))); old=self.domain(r)['shipments']
            q2=good(self.finish(r,'LEGACY',c,1,self.start(r,'LEGACY'),root='CMD_Q_ROOT'))
            self.assertEqual(self.coverage(r,q2)['outcomes'],{'A':'HOLD'})
            self.assertEqual(self.domain(r)['shipments'],old); self.assertEqual(q2['after']['work'][0][6],'PARTIAL')
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_ROOT')),q); self.assertEqual(good(r.history('CMD_Q_LEGACY')),q2)
    def test_frozen_reuse_preserves_owner_and_plan(self):
        ref=self.create(); a=obs('A'); c=self.capture('FIRST',a)
        with pr._open_workflow(ref) as r:
            q=good(self.finish(r,'ROOT',c,0,self.start(r,'ROOT'))); target=self.domain(r)['shipments'][0][1]
            p=good(r.execute('start_close','CMD_START_CLOSE','NV01',DAY,WorkKind.P,(target,),q['after']['attempts'][-1][0],'EVIDENCE_FREEZE'))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            changed=replace(a,version=2,response_ref='RESPONSE_2',confirmation='YES'); current=self.capture('FROZEN',changed)
            q2=good(self.finish(r,'FROZEN',current,1,self.start(r,'FROZEN')))
            self.assertEqual(self.coverage(r,q2)['outcomes'],{'A':'FROZEN_OBSERVED'}); old=self.domain(r)['shipments']
            q3=good(self.finish(r,'REUSE',current,2,self.start(r,'REUSE'),root='CMD_Q_FROZEN',reuse=True))
            self.assertEqual(self.coverage(r,q3)['outcomes'],{'A':'FROZEN_OBSERVED'})
            dom=self.domain(r); self.assertEqual(dom['shipments'],old); self.assertEqual(len(dom['order_observations']),2); self.assertFalse(dom['mock_box_tracking'])
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_REUSE')),q3); self.assertEqual(self.domain(r)['shipments'],old)
    def test_reuse_requires_reference_and_preserves_followup(self):
        ref=self.create(); c=self.capture('FIRST',obs('A'))
        with pr._open_workflow(ref) as r:
            e=self.start(r,'ROOT')
            with self.assertRaisesRegex(ValueError,'CAPTURE_REUSE_REFERENCE_REQUIRED'): self.finish(r,'BAD',c,0,e,reuse=True)
            q=good(self.finish(r,'ROOT',c,0,e)); e=self.start(r,'NEXT')
            bad=self.finish(r,'BAD_REF',c,1,e,root='CMD_GHOST',reuse=True); self.assertTrue(bad.nonapply_confirmed)
            good(self.finish(r,'GOOD_REF',c,1,e,root='CMD_Q_ROOT',reuse=True)); self.assertEqual(good(r.history('CMD_Q_ROOT')),q)

    def test_next_day_same_prior_work_replan_does_not_hide_missing(self):
        ref=self.create(); a=obs('A',code='NOT-MAPPED'); b=obs('B')
        with pr._open_workflow(ref) as r:
            e=self.start(r,'OLD')
            old=good(r.execute('finish_query_cycle','CMD_OLD',e,'EVIDENCE_OLD',1,
                batch=QueryBatch(0,1,('A','B'),(a,))))
            self.assertEqual(old['after']['work'][0][6],'PARTIAL')
            e=good(r.execute('resume','CMD_RESUME_OLD',old['work']))['after']['attempts'][-1][0]
            fresh=replace(a,response_ref='RESPONSE_TODAY')
            c=_make_capture('NV01','SYN-NEXT-DAY',self.acquired+timedelta(days=1),('A','B'),(fresh,))
            q=good(self.finish(r,'NEXT_ROOT',c,0,e))
            self.assertEqual(self.coverage(r,q)['outcomes'],{'A':'LOCAL_HOLD','B':'MISSING'})
        m=pr._PersistentMasterManager(ref)
        good(m.execute('register_product',change_id='REUSE-MAP',actor_ref='TEST',reason='SYNTHETIC',
                       product_name='NOW MAPPED',components=((1,1),),code='NOT-MAPPED'))
        with pr._open_workflow(ref) as r:
            e=good(r.execute('resume','CMD_RESUME_NEXT',old['work']))['after']['attempts'][-1][0]
            q2=good(self.finish(r,'NEXT_REF',c,0,e,root='CMD_Q_NEXT_ROOT',reuse=True))
            self.assertEqual(self.coverage(r,q2)['outcomes'],{'A':'PLANNED','B':'MISSING'})
            self.assertEqual(q2['work'],old['work']); self.assertEqual(q2['after']['work'][0][6],'PARTIAL')
            self.assertEqual(self.coverage(r,q2)['acquisition_day'],(DAY+timedelta(days=1)).isoformat())
            e=good(r.execute('resume','CMD_RESUME_REST',old['work']))['after']['attempts'][-1][0]
            complete=_make_capture('NV01','SYN-NEXT-REST',c.acquired_at,('A','B'),(fresh,b))
            q3=good(self.finish(r,'NEXT_COMPLETE',complete,0,e))
            self.assertEqual(q3['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(self.coverage(r,q3)['outcomes'],{'A':'PLANNED','B':'PLANNED'})
            self.assertEqual(len(self.domain(r)['order_observations']),3)
        with pr._open_workflow(ref) as r:
            for key,result in [('CMD_OLD',old),('CMD_Q_NEXT_ROOT',q),('CMD_Q_NEXT_REF',q2),('CMD_Q_NEXT_COMPLETE',q3)]:
                self.assertEqual(good(r.history(key)),result)

    def test_newer_observation_prevents_reuse_without_blocking_work(self):
        ref=self.create(); a=obs('A',code='NOT-MAPPED'); c=self.capture('FIRST',a)
        with pr._open_workflow(ref) as r:
            q=good(self.finish(r,'ROOT',c,0,self.start(r,'ROOT')))
            updated=replace(a,version=2,response_ref='RESPONSE_2',status='CANCELLED',remaining_quantity=0)
            fresh=self.capture('FRESH',updated)
            q2=good(self.finish(r,'NEW',fresh,1,self.start(r,'NEW')))
            self.assertEqual(self.coverage(r,q2)['outcomes'],{'A':'EXCLUDED'})
            e=self.start(r,'RETRY')
            bad=self.finish(r,'STALE',c,2,e,root='CMD_Q_ROOT',reuse=True)
            self.assertTrue(bad.nonapply_confirmed); self.assertIn('CAPTURE_REFERENCE_SUPERSEDED',bad.error)
            q3=good(self.finish(r,'VALID',fresh,2,e,root='CMD_Q_NEW',reuse=True))
            self.assertEqual(self.coverage(r,q3)['outcomes'],{'A':'EXCLUDED'})
            self.assertEqual(good(r.history('CMD_Q_ROOT')),q)
