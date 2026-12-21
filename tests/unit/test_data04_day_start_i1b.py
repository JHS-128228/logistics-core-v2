"""I1b-1 capture binding on synthetic Profile2 only, no cross-day switch."""
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
import json
import shutil
import sqlite3
from contextlib import closing
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture, _validate_binding
from logistics_core.database import DbState
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical, _digest
from logistics_core.order_workflow import QueryBatch
from test_order_resolution import obs
from test_data04_persistent_runtime import DAY, good
import test_data04_common_close_continuity as fixture

class CaptureBindingTests(unittest.TestCase):
    create=fixture.CommonCloseContinuityTests.create
    close=fixture.CommonCloseContinuityTests.close
    acquired=datetime.combine(DAY,datetime.min.time(),tzinfo=timezone(timedelta(hours=9)))
    def capture(self,*observations,scope=None,cid='SYN-CAP-ONE'):
        return _make_capture('NV01',cid,self.acquired,tuple(o.item_key for o in observations) if scope is None else scope,observations)
    def query(self,r,tag,c,pos,*,ref=None,scope=None,execution=None):
        if execution is None:
            b=good(r.execute('begin','CMD_B_'+tag,'NV01',DAY,WorkKind.Q)); execution=b['after']['attempts'][-1][0]
        return r.execute('finish_day_start_query','CMD_Q_'+tag,execution,'EVIDENCE_Q_'+tag,
            len(c.batch_for(c.expected_items if scope is None else scope,pos).observations),
            batch=c.batch_for(c.expected_items if scope is None else scope,pos),capture=json.loads(c.canonical),
            capture_sha256=c.sha256,as_of=self.acquired.isoformat(),capture_command=ref)
    def test_root_reference_reopen_close_and_backup(self):
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); c=self.capture(a)
        with pr._open_workflow(ref) as r:
            q=good(self.query(r,'ROOT',c,0)); self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
        with pr._open_workflow(ref) as r:
            q2=good(self.query(r,'REF',c,1,ref='CMD_Q_ROOT'))
            self.assertEqual(q2['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(len(good(r.order_view('NV01'))['order_observations']),1)
            self.assertEqual(good(r.history('CMD_Q_ROOT')),q)
            binding=r._guard.fence.binding
            f,n=self.close(r,'FINAL',WorkKind.F,(a,),q2['after']['attempts'][-1][0],0)
            self.assertEqual(n,1)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_REF')),q2)
            self.assertEqual(good(r.history('CMD_END_FINAL')),f)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
        candidate=backup._inactive_candidate(cap); self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['version'],2)
        # Correlated logical evidence, not a modified on-disk operating DB:
        # even if the plan digest is recomputed, a nonexistent root is invalid.
        from logistics_core._ledger_replay import _logical_records
        from logistics_core.backup import _validate_workflow_recovery,_WORKFLOW_TABLES
        from logistics_core._db_boundary import BoundaryError
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            reg=con.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall()
            aud=con.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
            wf=[con.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        i=next(i for i,(row,_) in enumerate(records) if row[2]=='CMD_Q_REF')
        row,audit=records[i]; plan=json.loads(row[6]); plan['args']['capture_command']='CMD_GHOST'
        text=_canonical(plan); altered=(*row[:6],text,_digest(text),*row[8:])
        records[i]=(altered,audit)
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            _validate_workflow_recovery([[],reg,aud],wf,allow_unresolved=True,
                order_domain=f['after']['order_domain'],logical_records=iter(records))
    def test_duplicate_root_and_checkpoint_rejection_then_common_reference(self):
        ref=self.create(); c=self.capture(obs('A'))
        with pr._open_workflow(ref) as r:
            root=good(self.query(r,'ROOT',c,0)); e=root['after']['attempts'][-1][0]
            repeat=self.query(r,'ROOT',c,0,execution=e)
            self.assertTrue(repeat.existing); self.assertEqual(good(repeat),root)
            b=good(r.execute('begin','CMD_NEXT','NV01',DAY,WorkKind.Q)); e=b['after']['attempts'][-1][0]
            for result,error in [(self.query(r,'DUP',c,1,execution=e),'CAPTURE_ROOT_ALREADY_RECORDED'),
                (self.query(r,'POS',c,0,ref='CMD_Q_ROOT',execution=e),'ORDER_CHECKPOINT_CONFLICT')]:
                self.assertTrue(result.nonapply_confirmed); self.assertIn(error,result.error)
            q=good(self.query(r,'VALID',c,1,ref='CMD_Q_ROOT',execution=e))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
    def test_missing_scope_kept_and_same_work_resume(self):
        ref=self.create(); a,b=obs('A'),obs('B'); first=self.capture(a,scope=('A','B'))
        with pr._open_workflow(ref) as r:
            partial=good(self.query(r,'FIRST',first,0)); self.assertEqual(partial['after']['work'][0][6],'PARTIAL')
            resumed=good(r.execute('resume','CMD_RESUME',partial['work']))
            new=self.capture(a,b,cid='SYN-CAP-TWO')
            q=good(self.query(r,'NEXT',new,0,execution=resumed['after']['attempts'][-1][0])); self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual({s[2] for s in good(r.order_view('NV01'))['shipments']},{'A','B'})
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_FIRST')),partial)
            self.assertEqual(good(r.history('CMD_Q_NEXT')),q)
    def test_reject_wrong_day_and_batch_before_command(self):
        ref=self.create(); c=self.capture(obs('A'))
        with pr._open_workflow(ref) as r:
            start=good(r.execute('begin','CMD_B','NV01',DAY,WorkKind.Q)); e=start['after']['attempts'][0][0]
            args=dict(batch=c.full_batch((),0),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=(self.acquired+timedelta(days=1)).isoformat())
            with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_OR_ACCOUNT_MISMATCH'):
                r.execute('finish_day_start_query','CMD_Q_BAD',e,'EVIDENCE_Q',1,**args)
            args['as_of']=self.acquired.isoformat(); args['batch']=QueryBatch(0,1,('A',),())
            with self.assertRaisesRegex(ValueError,'CAPTURE_BATCH_MISMATCH'):
                r.execute('finish_day_start_query','CMD_Q_BAD',e,'EVIDENCE_Q',0,**args)
            good(self.query(r,'GOOD',c,0,execution=e))
    def test_unapplied_ref_not_authority_and_retry_common(self):
        ref=self.create(); c=self.capture(obs('A'))
        with pr._open_workflow(ref) as r:
            start=good(r.execute('begin','CMD_B','NV01',DAY,WorkKind.Q)); e=start['after']['attempts'][0][0]
            out=self.query(r,'BAD',c,0,ref='CMD_NONEXISTENT',execution=e)
            self.assertEqual(out.state,DbState.NOT_APPLIED); self.assertIn('CAPTURE_ROOT_NOT_APPLIED',out.error)
            q=good(self.query(r,'GOOD',c,0,execution=e)); self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_Q_GOOD')),q)
    def test_reject_stale_reference_after_new_facts(self):
        ref=self.create(); a=obs('A'); c=self.capture(a)
        with pr._open_workflow(ref) as r:
            good(self.query(r,'ROOT',c,0))
            start=good(r.execute('begin','CMD_B_NEW','NV01',DAY,WorkKind.Q)); e=start['after']['attempts'][0][0]
            newer=replace(a,response_ref='RESPONSE_2',version=2)
            good(r.execute('finish_query_cycle','CMD_NEW',e,'EVIDENCE_NEW',1,batch=QueryBatch(1,2,('A',),(newer,))))
            b=good(r.execute('begin','CMD_B_LATER','NV01',DAY,WorkKind.Q)); e=b['after']['attempts'][0][0]
            rejected=self.query(r,'STALE',c,2,ref='CMD_Q_ROOT',execution=e)
            self.assertEqual(rejected.state,DbState.NOT_APPLIED); self.assertIn('CAPTURE_REFERENCE_SUPERSEDED',rejected.error)
            fresh=self.capture(newer,cid='SYN-CAP-FRESH')
            good(self.query(r,'FRESH',fresh,2,execution=e))
    def test_prefix_binding_missing_root_duplicate_scope_and_digest(self):
        c=self.capture(obs('A')); dom={k:[] for k in ('order_coverage','order_observations','order_items','shipments')}
        from logistics_core.identifiers import make_session_code,make_work_code,make_execution_code
        e=make_execution_code(make_work_code(make_session_code('NV01',DAY),WorkKind.Q,1),1)
        args=dict(execution=e,capture=json.loads(c.canonical),capture_command=None,capture_sha256=c.sha256,batch=json.loads(_canonical(asdict(c.full_batch((),0)))))
        self.assertEqual(_validate_binding(args,{},dom,[]),c)
        for changed,roots,reason in [(dict(capture=None,capture_command='CMD_X'),{},'CAPTURE_ROOT_NOT_APPLIED'),(dict(capture_sha256='0'*64),{},'CAPTURE_DIGEST_MISMATCH'),({}, {'CMD_X':(c,e)},'CAPTURE_ROOT_ALREADY_RECORDED'),(dict(batch=json.loads(_canonical(asdict(c.batch_for((),0))))),{},'CAPTURE_SCOPE_CONFLICT')]:
            with self.subTest(reason=reason),self.assertRaisesRegex(ValueError,reason):
                _validate_binding(args|changed,roots,dom,[])
