"""§145 profile2 common close and independent Session termination."""
from copy import deepcopy
from dataclasses import replace, asdict
import json
import sqlite3
from contextlib import closing
import shutil
import unittest

from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._db_boundary import BoundaryError
from logistics_core._ledger_replay import _validate_plan_fields, _logical_records
from logistics_core.backup import _WORKFLOW_TABLES, _validate_workflow_recovery
from logistics_core.database import DbState
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical,_digest
from logistics_core.order_workflow import QueryBatch, MockBox, validate_transition
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs
import test_data04_common_close_continuity as fixture


class CommonCloseContract2Tests(unittest.TestCase):
    create=fixture.CommonCloseContinuityTests.create
    def query(self,r,label,expected,items,pos,execution=None):
        if execution is None: _,execution=begin(r,WorkKind.Q,'CMD_Q_'+label)
        return good(r.execute('finish_query_cycle','CMD_QE_'+label,execution,'EVIDENCE_QUERY',len(items),batch=QueryBatch(pos,pos+1,tuple(expected),tuple(items))))
    def start(self,r,label,q,items):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        args=('CMD_START_'+label,'NV01',DAY,WorkKind.F,tuple(targets[o.item_key] for o in items),q['after']['attempts'][-1][0],'EVIDENCE_START')
        return good(r.execute('start_close',*args))
    def finish_args(self,r,label,p,q,items,offset=0):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        boxes=[]
        for o in items:
            for i in range(1,(o.remaining_quantity+3)//4+1):
                offset+=1; boxes.append(MockBox('NV01',p['work'],1,targets[o.item_key],i,f'{offset:010d}'))
        res={targets[o.item_key]:{'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)} for o in items}
        return ('CMD_END_'+label,p['after']['attempts'][-1][0],'EVIDENCE_END'),dict(mock_boxes=tuple(boxes),resolutions=res,coverage_execution=q['after']['attempts'][-1][0])
    def finish(self,r,label,p,q,items,offset=0):
        args,kw=self.finish_args(r,label,p,q,items,offset)
        return good(r.execute('finish_close_cycle',*args,**kw))
    def states(self,r): return {s[2]:s[3] for s in good(r.order_view('NV01'))['shipments']}
    def assert_completed(self,f,session):
        self.assertEqual(f['after']['work'][0][6],'SUCCEEDED'); self.assertEqual(f['after']['run'][0][3],'COMPLETED'); self.assertEqual(f['after']['session'][0][3],session)
    def retry_query(self,r,q,label,expected,items,pos):
        resumed=good(r.execute('resume','CMD_RESUME_'+label,q['work']))
        return self.query(r,label,expected,items,pos,resumed['after']['attempts'][-1][0])
    def test_unrelated_partial_q_defer_then_requery_and_final(self):
        ref=self.create(); a=obs('A',initial_quantity=7,remaining_quantity=7); b=obs('B',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'PART',('A','B'),(a,),0); self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            p=self.start(r,'A',q,(a,)); args,kw=self.finish_args(r,'A',p,q,(a,)); f=good(r.execute('finish_close_cycle',*args,**kw))
            self.assert_completed(f,'OPEN'); self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED'})
            duplicate=r.execute('finish_close_cycle',*args,**kw); self.assertTrue(duplicate.existing); self.assertEqual(good(duplicate),f)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_END_A')),f)
            q2=self.retry_query(r,q,'RETRY',('A','B'),(a,b),0); self.assertEqual(q2['after']['work'][0][6],'SUCCEEDED')
            p2=self.start(r,'B',q2,(b,)); f2=self.finish(r,'B',p2,q2,(b,),offset=2); self.assert_completed(f2,'CLOSED')
            self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED','B':'MOCK_COMPLETED'})
            self.assertEqual(len(good(r.order_view('NV01'))['mock_box_tracking']),3)
            duplicate=r.execute('finish_close_cycle',*args,**kw); self.assertTrue(duplicate.existing); self.assertEqual(good(duplicate),f)
        h=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,h.path); self.assertEqual(backup._verify_capture(h)['source_descriptor']['input_limit_version'],2)
        candidate=backup._inactive_candidate(h); self.addCleanup(shutil.rmtree,candidate.path); self.assertEqual(backup._verify_capture(candidate)['databases'],backup._verify_capture(h)['databases'])
    def test_frozen_f_resume_unrelated_gap_then_same_query_recovery(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',status='CANCELLED',remaining_quantity=0)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'FIRST',('A',),(a,),0); p=self.start(r,'F',q,(a,))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            q2=self.query(r,'GAP',('A','B'),(a,),1); self.assertEqual(q2['after']['work'][0][6],'PARTIAL')
        with pr._open_workflow(ref) as r:
            resumed=good(r.execute('resume','CMD_RESUME_F',p['work'])); self.assertEqual(resumed['work'],p['work'])
            f=self.finish(r,'F',resumed,q2,(a,)); self.assert_completed(f,'OPEN')
            q3=self.retry_query(r,q2,'RETRY',('A','B'),(a,b),1)
            zero=self.start(r,'ZERO',q3,()); self.assertEqual(zero['after']['session'][0][3],'CLOSED'); self.assertFalse(zero['after']['run'])
            self.assertEqual(good(r.history('CMD_END_F')),f)
    def test_omitted_ready_order_must_remain_open_then_finish(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'BOTH',('A','B'),(a,b),0); p=self.start(r,'A',q,(a,)); f=self.finish(r,'A',p,q,(a,)); self.assert_completed(f,'OPEN')
            self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED','B':'OPEN'})
            p2=self.start(r,'B',q,(b,)); f2=self.finish(r,'B',p2,q,(b,),offset=1); self.assert_completed(f2,'CLOSED')
            self.assertEqual(len(good(r.order_view('NV01'))['mock_box_tracking']),2)
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_END_A')),f)
    def test_late_new_and_positive_local_hold_safe_carry(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',code='NOT-MAPPED'); c=obs('C')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'FIRST',('A','B'),(a,b),0); self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            p=self.start(r,'F',q,(a,)); good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][0][0],'EVIDENCE_PAUSE'))
            m=pr._PersistentMasterManager(ref); good(m.execute('register_product',change_id='CC-MAP',actor_ref='TEST',reason='SYNTHETIC',product_name='NOW MAPPED',components=((1,1),),code='NOT-MAPPED'))
            q2=self.query(r,'LATE',('B','C'),(replace(b,response_ref='RESPONSE_NEW'),c),1)
            resumed=good(r.execute('resume','CMD_RESUME_F',p['work'])); f=self.finish(r,'F',resumed,q2,(a,)); self.assert_completed(f,'CLOSED')
            self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED','B':'OPEN','C':'OPEN'})
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_END_F')),f)
    def test_zero_partial_defers_then_existing_q_resume_zero_closes(self):
        ref=self.create(); a=obs('A',code='NOT-MAPPED'); b=obs('B',status='CANCELLED',remaining_quantity=0)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'PART',('A','B'),(a,),0); p=self.start(r,'ZERO',q,())
            self.assertEqual(p['after']['session'][0][3],'OPEN'); self.assertEqual(p['after']['work'][0][6],'SUCCEEDED'); self.assertFalse(p['after']['run'])
            self.assertEqual(self.start(r,'ZERO',q,()),p)
            q2=self.retry_query(r,q,'RETRY',('A','B'),(a,b),0)
            f=self.start(r,'FINAL',q2,()); self.assertEqual(f['after']['session'][0][3],'CLOSED'); self.assertFalse(f['after']['run'])
            self.assertEqual(good(r.history('CMD_START_ZERO')),p); self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
    def test_selected_missing_no_false_dispatch(self):
        ref=self.create(); a=obs('A'); b=obs('B')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'BOTH',('A','B'),(a,b),0)
            q2=self.query(r,'MISSING',('A','B'),(b,),1)
            target=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A')
            result=r.execute('start_close','CMD_BAD','NV01',DAY,WorkKind.F,(target,),q2['after']['attempts'][-1][0],'EVIDENCE_START')
            self.assertEqual(result.state,DbState.NOT_APPLIED); self.assertTrue(result.nonapply_confirmed); self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])
    def test_marker_exactness_and_no_new_downgrade(self):
        plan={'action':'RESUME','args':{'work':'NV01-20261203-F01','close_contract':2}}
        _validate_plan_fields(plan,2,new=True)
        for v in (True,2.0,1,'2',None):
            bad=deepcopy(plan); bad['args']['close_contract']=v
            with self.assertRaises(BoundaryError): _validate_plan_fields(bad,2,new=True)
        with self.assertRaises(BoundaryError): _validate_plan_fields(plan,1)
        bad=deepcopy(plan); bad['args']['work']='NV01-20261203-P01'
        with self.assertRaises(BoundaryError): _validate_plan_fields(bad,2)
        old=deepcopy(plan); old['args'].pop('close_contract'); _validate_plan_fields(old,2)
        with self.assertRaises(BoundaryError): _validate_plan_fields(old,2,new=True)
    def test_full_prefix_rejects_false_closed_and_false_open(self):
        for omit in (True,False):
            with self.subTest(omit=omit):
                ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',initial_quantity=4,remaining_quantity=4)
                with pr._open_workflow(ref) as r:
                    items=(a,b) if omit else (a,); q=self.query(r,'Q',tuple(o.item_key for o in items),items,0)
                    p=self.start(r,'A',q,(a,)); f=self.finish(r,'A',p,q,(a,)); binding=r._guard.fence.binding
                    self.assert_completed(f,'OPEN' if omit else 'CLOSED')
                with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
                    reg=c.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall(); aud=c.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall(); wf=[c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
                records=list(_logical_records(reg,aud,binding,('NV01','NV02'))); row,audit=records[-1]; plan=json.loads(row[6]); body=json.loads(row[11]); self.assertEqual(plan['args']['close_contract'],2)
                body['after']['session'][0][3]='CLOSED' if omit else 'OPEN'; body['after']['session'][0][5]='EVIDENCE_END' if omit else None
                # Local encoding is intentionally not a chronology authority.
                validate_transition(plan,body['before'],body['after'],body['work'])
                text=_canonical(body); altered=(*row[:11],text,_digest(text)); aa=(*audit[:6],_canonical(body['after']),*audit[7:]); wf2=deepcopy(wf); wf2[2]=[tuple(body['after']['session'][0])]
                with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
                    _validate_workflow_recovery([[],reg,aud],wf2,allow_unresolved=True,order_domain=f['after']['order_domain'],logical_records=iter([*records[:-1],(altered,aa)]))
    def test_known_missing_before_start_is_not_late_arrival(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'PART',('A','B'),(a,),0); p=self.start(r,'A',q,(a,))
            good(r.execute('pause','CMD_PAUSE_F',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            q2=self.retry_query(r,q,'RETRY',('A','B'),(a,b),0)
            self.assertEqual(q2['after']['work'][0][6],'SUCCEEDED')
            resumed=good(r.execute('resume','CMD_RESUME_F',p['work']))
            f=self.finish(r,'A',resumed,q2,(a,)); self.assert_completed(f,'OPEN')
            self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED','B':'OPEN'})
            p2=self.start(r,'B',q2,(b,)); f2=self.finish(r,'B',p2,q2,(b,),offset=1); self.assert_completed(f2,'CLOSED')
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_END_A')),f)
    def test_uncertain_existing_hold_resolved_to_open_not_late_arrival(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'FIRST',('A','B'),(a,b),0)
            q2=self.query(r,'GAP',('A','B'),(a,),1)
            self.assertEqual(self.states(r),{'A':'OPEN','B':'HELD'})
            p=self.start(r,'A',q2,(a,)); good(r.execute('pause','CMD_PAUSE_F',p['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            newer=replace(b,response_ref='RESPONSE_B_NEW',version=2)
            q3=self.retry_query(r,q2,'RETRY',('A','B'),(a,newer),1)
            self.assertEqual(q3['after']['work'][0][6],'SUCCEEDED')
            resumed=good(r.execute('resume','CMD_RESUME_F',p['work']))
            f=self.finish(r,'A',resumed,q3,(a,)); self.assert_completed(f,'OPEN')
            self.assertEqual(self.states(r),{'A':'MOCK_COMPLETED','B':'OPEN'})
            p2=self.start(r,'B',q3,(newer,)); f2=self.finish(r,'B',p2,q3,(newer,),offset=1); self.assert_completed(f2,'CLOSED')
    def test_last_session_sql_failure_is_not_normal_deferral(self):
        from unittest.mock import patch
        from logistics_core._ledger_live_journal import _JournalWitness
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); hit=[]
        orig=_JournalWitness.execute
        def fail(w,s,p=()):
            if s=="UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'":
                # Real SQLite statement fault, after common close writes have
                # run. The protected authorizer rejects this mismatched SQL.
                hit.append(True)
                return orig(w,'UPDATE work_sessions SET no_such_column=? WHERE session=? AND state=\'OPEN\'',p)
            return orig(w,s,p)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                q=self.query(r,'FIRST',('A',),(a,),0); p=self.start(r,'A',q,(a,)); args,kw=self.finish_args(r,'A',p,q,(a,))
                with patch.object(_JournalWitness,'execute',fail): r.execute('finish_close_cycle',*args,**kw)
        self.assertEqual(hit,[True])
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT state FROM work_sessions').fetchall(),[('OPEN',)])
            self.assertEqual(c.execute('SELECT state FROM close_runs').fetchall(),[('IN_PROGRESS',)])
            self.assertEqual(c.execute('SELECT state FROM shipments').fetchall(),[('FROZEN',)])
            self.assertEqual(c.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(0,))
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_END_A'").fetchone(),(0,))
