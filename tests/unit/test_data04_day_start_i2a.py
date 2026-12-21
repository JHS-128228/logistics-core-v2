"""Profile2 next-day synthetic disposition via the existing close cycle."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import shutil
import unittest
from copy import deepcopy
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import validate_transition, _same_dispatch_plan
from logistics_core._db_boundary import BoundaryError
from logistics_core._ledger_replay import _validate_plan_fields
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_common_close_continuity as fixture

class PriorRunRolloverTests(unittest.TestCase):
    create=fixture.CommonCloseContinuityTests.create
    acquired=datetime.combine(DAY,datetime.min.time(),tzinfo=timezone(timedelta(hours=9)))
    today=DAY+timedelta(days=1)
    def query(self,r,tag,observations,pos,*,offset=0):
        capture=_make_capture('NV01','SYN-'+tag,self.acquired+timedelta(days=offset),tuple(o.item_key for o in observations),observations)
        e=good(r.execute('begin','CMD_BEGIN_'+tag,'NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
        result=good(r.execute('finish_day_start_query','CMD_Q_'+tag,e,'EVIDENCE_'+tag,len(observations),batch=capture.full_batch((),pos),capture=json.loads(capture.canonical),capture_sha256=capture.sha256,as_of=capture.acquired_at.isoformat()))
        return result,e
    def prepare(self,r,items,kind):
        q,e=self.query(r,'FIRST',items,0)
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        frozen=good(r.execute('start_close','CMD_FREEZE','NV01',DAY,kind,tuple(targets[o.item_key] for o in items),e,'EVIDENCE_FREEZE'))
        paused=good(r.execute('pause','CMD_PAUSE',frozen['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
        return frozen,paused,targets,e
    def finish(self,r,tag,e,q,targets,items,*,day=None,dispositions=None):
        return r.execute('finish_close_cycle','CMD_ROLL_'+tag,e,'EVIDENCE_'+tag,mock_boxes=(),coverage_execution=q,
                         resolutions={targets[o.item_key]:{'disposition':(dispositions or {}).get(o.item_key,'SAFE_UNSHIPPED'),'occurrence':list(o.occurrence)} for o in items},rollover_day=day or self.today)
    def test_unchanged_partial_run_release_reopen_backup(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_DAY')
        with pr._open_workflow(ref) as r:
            f,p,targets,oldq=self.prepare(r,(a,),WorkKind.P)
            q,eq=self.query(r,'NEXT',(fresh,),1,offset=1)
            e=good(r.execute('resume','CMD_RESUME',f['work']))['after']['attempts'][-1][0]
            bad=self.finish(r,'OLD',e,oldq,targets,(a,))
            self.assertTrue(bad.nonapply_confirmed); self.assertIn('ORDER_CURRENT_FACTS_UNCONFIRMED',bad.error)
            bad=self.finish(r,'STALE_REF',e,eq,targets,(a,))
            self.assertTrue(bad.nonapply_confirmed); self.assertIn('ORDER_CURRENT_FACTS_UNCONFIRMED',bad.error)
            with self.assertRaisesRegex(ValueError,'ORDER_ROLLOVER_FACTS_REQUIRED'):
                self.finish(r,'SAME_DAY',e,eq,targets,(fresh,),day=DAY)
            with self.assertRaisesRegex(ValueError,'ORDER_ROLLOVER_FACTS_REQUIRED'):
                self.finish(r,'DISPATCH',e,eq,targets,(fresh,),dispositions={'A':'MOCK_COMPLETED'})
            bad=self.finish(r,'FUTURE',e,eq,targets,(fresh,),day=self.today+timedelta(days=1))
            self.assertTrue(bad.nonapply_confirmed); self.assertIn('ORDER_CURRENT_FACTS_UNCONFIRMED',bad.error)
            result=good(self.finish(r,'VALID',e,eq,targets,(fresh,)))
            self.assertEqual(result['after']['work'][0][6],'ROLLED_OVER')
            self.assertEqual(result['after']['run'][0][3],'ROLLED_OVER')
            self.assertEqual(result['after']['attempts'][-1][3],'SUCCEEDED')
            self.assertEqual(result['after']['session'][0][3],'OPEN')
            self.assertEqual(result['after']['revisions'],f['after']['revisions'])
            old=f['after']['order_domain']['shipments'][0]; new=result['after']['order_domain']['shipments'][0]
            self.assertEqual(new[:3],old[:3]); self.assertTrue(_same_dispatch_plan(old[5],new[5])); self.assertEqual(new[3:5],['OPEN','PLANNED']); self.assertEqual(new[6:],[None,None,None])
            self.assertEqual(result['after']['order_domain']['mock_box_tracking'],[])
            again=self.finish(r,'VALID',e,eq,targets,(fresh,)); self.assertTrue(again.existing); self.assertEqual(good(again),result)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_ROLL_VALID')),result); self.assertEqual(good(r.history('CMD_FREEZE')),f)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
        candidate=backup._inactive_candidate(cap); self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['version'],2)
    def test_final_run_cancellation_and_unchanged_release(self):
        ref=self.create(); a=obs('A'); b=obs('B'); fresh=replace(a,response_ref='NEXT_A'); cancelled=replace(b,response_ref='NEXT_B',version=2,status='CANCELLED',remaining_quantity=0)
        with pr._open_workflow(ref) as r:
            f,p,targets,oldq=self.prepare(r,(a,b),WorkKind.F)
            q,eq=self.query(r,'NEXT',(fresh,cancelled),1,offset=1)
            e=good(r.execute('resume','CMD_RESUME',f['work']))['after']['attempts'][-1][0]
            bad=self.finish(r,'PART',e,eq,targets,(fresh,)); self.assertTrue(bad.nonapply_confirmed); self.assertIn('ORDER_SCOPE_CONFLICT',bad.error)
            result=good(self.finish(r,'VALID',e,eq,targets,(fresh,cancelled),dispositions={'B':'EXCLUDED'}))
            self.assertEqual(result['after']['session'][0][3],'OPEN'); self.assertEqual(result['after']['run'][0][3],'ROLLED_OVER')
            self.assertEqual({s[2]:s[3] for s in result['after']['order_domain']['shipments']},{'A':'OPEN','B':'EXCLUDED'})
            self.assertFalse(result['after']['order_domain']['mock_box_tracking'])
            # Reconstruct exact independent plan arguments, then inject invalid history.
            cfg=json.loads(f['after']['order_domain']['shipments'][0][5]); cfg={'identity':cfg['master']['identity'],'contract_id':cfg['contract']['contract_id'],'limits':{'deliveries':None,'boxes_per_delivery':None,'boxes_per_cohort':None}}
            args={'execution':e,'evidence':'EVIDENCE_VALID','mock_boxes':[],'coverage_execution':eq,'config':cfg,'close_contract':2,'rollover_day':self.today.isoformat(),'resolutions':{targets[o.item_key]:{'disposition':'EXCLUDED' if o.item_key=='B' else 'SAFE_UNSHIPPED','occurrence':list(o.occurrence)} for o in (fresh,cancelled)}}
            plan={'action':'FINISH_CLOSE_CYCLE','args':args}
            validate_transition(plan,result['before'],result['after'],result['work'],coverage_order=[oldq,eq])
            forged=deepcopy(result['after']); forged['session'][0][3]='CLOSED'; forged['session'][0][5]='EVIDENCE_VALID'
            with self.assertRaises(ValueError): validate_transition(plan,result['before'],forged,result['work'],coverage_order=[oldq,eq])
            stale=deepcopy(plan); stale['args']['rollover_day']=(self.today+timedelta(days=1)).isoformat()
            with self.assertRaises(ValueError): validate_transition(stale,result['before'],result['after'],result['work'],coverage_order=[oldq,eq])
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_ROLL_VALID')),result)

    def test_prior_completed_receipt_and_new_master_plan_preserved(self):
        from logistics_core.product_master import ManagementEdit
        ref=self.create(); a=obs('A'); b=obs('B',initial_quantity=4,remaining_quantity=4)
        fresh=replace(a,response_ref='NEXT_A')
        with pr._open_workflow(ref) as r:
            q,oldq=self.query(r,'FIRST',(a,b),0)
            done,_=fixture.CommonCloseContinuityTests.close(self,r,'DONE',WorkKind.P,(b,),oldq,0)
            targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
            f=good(r.execute('start_close','CMD_FREEZE','NV01',DAY,WorkKind.P,(targets['A'],),oldq,'EVIDENCE_FREEZE'))
            good(r.execute('pause','CMD_PAUSE',f['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            q,eq=self.query(r,'NEXT',(fresh,),1,offset=1)
        m=pr._PersistentMasterManager(ref)
        v=good(m.read_management((('physical_items',(1,)),)))
        good(m.execute('edit',origin=v.origin,edits=(ManagementEdit('physical_items',(1,),v.rows[0].row_version,(('manufacturer_box_qty',2),)),),change_id='ROLL-MASTER-EDIT',actor_ref='TEST',reason='SYNTHETIC'))
        with pr._open_workflow(ref) as r:
            e=good(r.execute('resume','CMD_RESUME',f['work']))['after']['attempts'][-1][0]
            result=good(self.finish(r,'VALID',e,eq,targets,(fresh,)))
            before={s[2]:s for s in f['after']['order_domain']['shipments']}; after={s[2]:s for s in result['after']['order_domain']['shipments']}
            self.assertEqual(after['A'][:3],before['A'][:3]); self.assertEqual(json.loads(after['A'][5])['plan']['box_count'],5)
            self.assertEqual(after['B'],before['B']); self.assertEqual(result['after']['order_domain']['mock_box_tracking'],done['after']['order_domain']['mock_box_tracking'])
            self.assertEqual(good(r.history('CMD_END_DONE')),done)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_ROLL_VALID')),result); self.assertEqual(good(r.history('CMD_END_DONE')),done)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_unknown_external_shipment_not_released(self):
        ref=self.create(); a=obs('A'); external=replace(a,response_ref='NEXT_SHIPPED',version=2,status='SHIPPED',confirmation='YES')
        with pr._open_workflow(ref) as r:
            f,p,targets,oldq=self.prepare(r,(a,),WorkKind.P)
            q,eq=self.query(r,'EXTERNAL',(external,),1,offset=1)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            domain=good(r.order_view('NV01')); self.assertEqual(domain['shipments'][0][3],'FROZEN_HELD'); self.assertFalse(domain['mock_box_tracking'])
            # Existing RESUME cannot run a scope with an unresolved selected Q.
            # A release request on that paused execution is a confirmed rejection,
            # not a write, fake shipment or forced recovery.
            bad=self.finish(r,'INVALID',f['after']['attempts'][-1][0],eq,targets,(external,))
            self.assertTrue(bad.nonapply_confirmed); self.assertIn('EXECUTION_NOT_ACTIVE',bad.error)
            self.assertEqual(good(r.order_view('NV01')),domain)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_PAUSE')),p); self.assertEqual(good(r.order_view('NV01')),domain)

    def test_contract_profile_and_final_marker(self):
        plan={'action':'FINISH_CLOSE_CYCLE','args':{'execution':'NV01-20261203-F01-E01','evidence':'EVIDENCE_X','mock_boxes':[],'resolutions':{},'coverage_execution':'NV01-20261203-Q01-E01','config':{},'rollover_day':'2026-12-04','close_contract':2}}
        _validate_plan_fields(plan,2,new=True)
        with self.assertRaises(BoundaryError): _validate_plan_fields(plan,1)
        plan['args'].pop('close_contract')
        with self.assertRaises(BoundaryError): _validate_plan_fields(plan,2)

    def test_native_run_terminal_failure_rolls_back_release(self):
        import sqlite3
        from contextlib import closing
        from unittest.mock import patch
        from logistics_core.database import _Sql
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_DAY')
        original=_Sql._execute_cursor; seen=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=="UPDATE close_runs SET state='ROLLED_OVER',close_evidence=? WHERE work=? AND state='IN_PROGRESS'":
                try:
                    return original(driver,"UPDATE close_runs SET no_such_column=? WHERE work=?",parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc:
                    seen.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                f,p,targets,oldq=self.prepare(r,(a,),WorkKind.P)
                q,eq=self.query(r,'NEXT',(fresh,),1,offset=1)
                resumed=good(r.execute('resume','CMD_RESUME',f['work']))
                e=resumed['after']['attempts'][-1][0]
                before=good(r.order_view('NV01'))
                with patch.object(_Sql,'_execute_cursor',fail): self.finish(r,'FAULT',e,eq,targets,(fresh,))
        self.assertTrue(seen)
        # Read-only observation of the isolated database. No fence clear,
        # retry, or promotion of a failed command to successful recovery.
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT * FROM shipments WHERE account=? ORDER BY account,target',('NV01',)).fetchall(),before['shipments'])
            self.assertEqual(c.execute('SELECT * FROM close_runs WHERE work=?',(f['work'],)).fetchall(),[tuple(resumed['after']['run'][0])])
            self.assertEqual(c.execute('SELECT state FROM work_executions WHERE work=?',(f['work'],)).fetchall(),[('RUNNING',)])
            self.assertEqual(c.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(0,))
            self.assertEqual(c.execute('SELECT count(*) FROM operation_registry WHERE step_key=?',('CMD_ROLL_FAULT',)).fetchone(),(0,))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
