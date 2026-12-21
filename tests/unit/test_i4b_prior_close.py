"""I4b-B: synthetic, actual managed commands, no API or production DB."""
import unittest, shutil, sqlite3, json
from dataclasses import replace
from datetime import timedelta
from contextlib import closing
from copy import deepcopy
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import MockBox
from logistics_core._db_boundary import BoundaryError
from logistics_core._ledger_replay import _validate_plan_fields, _logical_records
from logistics_core.backup import _WORKFLOW_TABLES, _validate_workflow_recovery
from logistics_core.operation_store import _canonical, _digest
from test_data04_ds_s02_retirement_f01 import create, obs, apply, detail, DAY

class PriorClose(unittest.TestCase):
    def val(self,x):
        self.assertTrue(x.ok,str(x.error)); return x.value
    def pair(self):
        ref=create(); self.addCleanup(shutil.rmtree,ref.path); return ref
    def query(self,r,key,offset,source,observed,expected,pos,account='NV01'):
        q=self.val(r.execute('begin','CMD_BEGIN_'+key,account,DAY+timedelta(days=offset),WorkKind.Q))['after']['attempts'][-1][0]
        return q,self.val(apply(r,key,q,source,observed,expected,pos,offset,account))
    def target(self,r,item):
        return next(s for s in self.val(r.order_view('NV01'))['shipments'] if s[2]==item)
    def start(self,r,key,day,kind,targets,q):
        return self.val(r.execute('start_close','CMD_START_'+key,'NV01',DAY+timedelta(days=day),kind,tuple(targets),q,'EVIDENCE_START'))
    def complete(self,r,key,run,o,target,q,base):
        boxes=tuple(MockBox('NV01',run['work'],1,target,i,f'{base+i:010d}') for i in range(1,(o.remaining_quantity+4)//5+1))
        return self.val(r.execute('finish_close_cycle','CMD_FIN_'+key,run['after']['attempts'][-1][0],'EVIDENCE_FINISH',mock_boxes=boxes,resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)}},coverage_execution=q))
    def close(self,r,key,work,q):
        return r.execute('close_prior_session','CMD_PRIOR_'+key,work,q,'EVIDENCE_PRIOR')
    def reject(self,r,key,work,q):
        x=self.close(r,key,work,q)
        self.assertFalse(x.ok); self.assertTrue(x.nonapply_confirmed); self.assertEqual(x.error,'PRIOR_SESSION_NOT_ELIGIBLE')
    def db(self,ref):
        return closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True))
    def state(self,ref):
        with self.db(ref) as c:
            return [c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
    def test_ordinary_old_scope_and_exact_delta(self):
        ref=self.pair(); a=obs('OLD_MISSING',9,status='UNPAID'); b=obs('OLD_DONE',6); c=obs('NEW_MISSING',4)
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'OLD',0,[a.item_key,b.item_key],[b],[a.item_key,b.item_key],0)
            self.assertEqual(detail(v)[2],'PARTIAL')
            old_done=self.complete(r,'OLD',self.start(r,'OLD',0,WorkKind.P,[self.target(r,b.item_key)[1]],q1),b,self.target(r,b.item_key)[1],q1,300)
            q2,v2=self.query(r,'NEW',1,[a.item_key,c.item_key],[a],[a.item_key,c.item_key],0)
            self.assertEqual(detail(v2),({a.item_key:'EXCLUDED',c.item_key:'MISSING'},0,'PARTIAL'))
            self.val(r.execute('handoff_query_scope','CMD_HANDOFF',v['work'],'CMD_Q_NEW'))
            before=self.state(ref); order=self.val(r.order_view('NV01'))
            done=self.val(self.close(r,'OLD',v['work'],q2))
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            expected=deepcopy(done['before']);expected['session'][0][3]='CLOSED';expected['session'][0][5]='EVIDENCE_PRIOR'
            self.assertEqual(done['after'],expected)
            wanted=deepcopy(before);wanted[2][0]=(*wanted[2][0][:3],'CLOSED',wanted[2][0][4],'EVIDENCE_PRIOR')
            self.assertEqual(self.state(ref),wanted);self.assertEqual(self.val(r.order_view('NV01')),order)
            self.assertEqual(self.val(r.history('CMD_Q_OLD')),v);self.assertEqual(self.val(r.history('CMD_FIN_OLD')),old_done)
            self.assertEqual(self.val(r.history('CMD_Q_NEW')),v2)
            again=self.close(r,'OLD',v['work'],q2);self.assertTrue(again.existing);self.assertEqual(self.val(again),done)
            self.reject(r,'FRESH',v['work'],q2)
            self.assertEqual(self.state(ref),wanted)
        with pr._open_workflow(ref) as r:
            again=self.close(r,'OLD',v['work'],q2);self.assertTrue(again.existing);self.assertEqual(self.val(again),done)
        with self.db(ref) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_rolled_over_is_not_resolution(self):
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            q,v=self.query(r,'OLD',0,['A'],[],['A'],0)
            q2,v2=self.query(r,'NEW',1,['A','B'],[obs('B')],['A','B'],0)
            self.val(r.execute('handoff_query_scope','CMD_HANDOFF',v['work'],'CMD_Q_NEW'))
            self.assertEqual(detail(v2)[0]['A'],'MISSING')
            self.reject(r,'MISSING',v['work'],q2)
            self.assertEqual(self.state(ref)[2][0][3],'OPEN')
    def test_stale_foreign_and_wrong_anchor(self):
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'OLD',0,[],[],[],0)
            q2,v2=self.query(r,'NEW',1,[],[],[],1)
            foreign,_=self.query(r,'OTHER',1,[],[],[],0,'NV02')
            self.reject(r,'STALE',v['work'],q1)
            self.reject(r,'FOREIGN',v['work'],foreign)
            self.reject(r,'NO_ANCHOR',v['work'].replace('Q01','Q02'),q2)
            self.reject(r,'CURRENT',v2['work'],q2)
            self.val(self.close(r,'VALID',v['work'],q2))
            self.assertEqual([row[3] for row in self.state(ref)[2]],['CLOSED','OPEN','OPEN'])
    def test_source_only_partial_does_not_discharge_and_actual_day(self):
        ref=self.pair(); a=obs('A',status='UNPAID'); u=obs('U',status='UNPAID'); c=obs('C',status='UNPAID'); g=obs('G',status='UNPAID')
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'OLD',0,['A'],[],['A'],0)
            e=self.val(r.execute('resume','CMD_RESUME_OLD',v['work']))['after']['attempts'][-1][0]
            old=self.val(apply(r,'DEFER',e,['A','U'],[a,u],['A'],0,1,retire=False,prior=True))
            self.assertEqual(detail(old),({'A':'EXCLUDED'},1,'SUCCESS'))
            # Actual acquisition is day 2, but U is source-only and must not
            # be retroactively assigned to the old day-1 Session.
            old_closed=self.val(self.close(r,'ACTUAL_DAY',v['work'],e))
            self.assertEqual(old_closed['after']['session'][0][3],'CLOSED')
            q2,v2=self.query(r,'SECOND',1,['U','C'],[u],['U','C'],1)
            self.assertEqual(detail(v2),({'U':'EXCLUDED','C':'MISSING'},1,'PARTIAL'))
            u2=replace(u,version=2,response_ref='NEW_U2')
            q3,v3=self.query(r,'THIRD',2,['U','C','G'],[u2,c],['U','C','G'],1)
            self.assertEqual(detail(v3),({'U':'EXCLUDED','C':'EXCLUDED','G':'MISSING'},1,'PARTIAL'))
            self.val(r.execute('handoff_query_scope','CMD_HANDOFF_SECOND',v2['work'],'CMD_Q_THIRD'))
            self.reject(r,'SOURCE_ONLY_PARTIAL',v2['work'],q3)
            e3=self.val(r.execute('resume','CMD_RESUME_THIRD',v3['work']))['after']['attempts'][-1][0]
            u3=replace(u2,version=3,response_ref='NEW_U3'); c2=replace(c,version=2,response_ref='NEW_C2')
            resolved=self.val(apply(r,'THIRD_SUCCESS',e3,['U','C','G'],[u3,c2,g],['U','C','G'],1,2))
            self.assertEqual(detail(resolved)[2],'SUCCESS')
            done=self.val(self.close(r,'SOURCE_ONLY_SUCCESS',v2['work'],e3))
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            self.assertEqual(self.val(r.history('CMD_PRIOR_ACTUAL_DAY')),old_closed)
    def test_foreign_run_observation_not_retroactive_duty(self):
        ref=self.pair(); a=obs('A'); b=obs('B',status='UNPAID'); c=obs('C',status='UNPAID')
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,['A'],[a],['A'],0)
            t=self.target(r,'A')[1]; run=self.start(r,'FIRST',0,WorkKind.P,[t],q1)
            paused=self.val(r.execute('pause','CMD_PAUSE_OLD',run['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            a2=replace(a,version=2,response_ref='NEW_A2')
            q2,v2=self.query(r,'SECOND',1,['A','B'],[a2,b],['A','B'],1)
            self.assertEqual(detail(v2)[0],{'A':'FROZEN_UNCHANGED','B':'EXCLUDED'})
            q3,v3=self.query(r,'THIRD',2,['A','C'],[c],['A','C'],2)
            self.assertEqual(detail(v3)[0],{'A':'MISSING','C':'EXCLUDED'})
            self.reject(r,'FIRST_PENDING',v['work'],q3)
            done=self.val(self.close(r,'SECOND',v2['work'],q3))
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            self.assertEqual(self.target(r,'A')[6],run['work'])
            self.assertEqual(self.val(r.history('CMD_PAUSE_OLD')),paused)
            self.assertEqual([s[3] for s in self.state(ref)[2]],['OPEN','CLOSED','OPEN'])
    def test_safe_release_to_new_open_session(self):
        ref=self.pair(); a=obs('A',11); b=obs('B',status='UNPAID')
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,['A'],[a],['A'],0)
            t=self.target(r,'A')[1]; run=self.start(r,'FIRST',0,WorkKind.P,[t],q1)
            self.val(r.execute('pause','CMD_PAUSE_OLD',run['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            a2=replace(a,version=2,response_ref='NEW_A2')
            q2,v2=self.query(r,'SECOND',1,['A','B'],[a2,b],['A','B'],1)
            self.reject(r,'BEFORE_RELEASE',v['work'],q2)
            rr=self.val(r.execute('resume','CMD_RELEASE_RESUME',run['work'],rollover_day=DAY+timedelta(days=1)))
            released=self.val(r.execute('finish_close_cycle','CMD_RELEASE',rr['after']['attempts'][-1][0],'EVIDENCE_RELEASE',mock_boxes=(),resolutions={t:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a2.occurrence)}},coverage_execution=q2,rollover_day=DAY+timedelta(days=1)))
            self.assertEqual(released['after']['work'][0][6],'ROLLED_OVER')
            before=self.target(r,'A');self.assertEqual((before[1],before[3],before[6]),(t,'OPEN',None))
            done=self.val(self.close(r,'AFTER_RELEASE',v['work'],q2))
            self.assertEqual(done['after']['session'][0][3],'CLOSED');self.assertEqual(self.target(r,'A'),before)
            self.assertEqual(len(self.val(r.order_view('NV01'))['mock_box_tracking']),0)
            self.assertEqual(self.val(r.history('CMD_RELEASE')),released)
    def test_unowned_safe_intake_during_partial(self):
        ref=self.pair(); a=obs('A'); a2=replace(a,version=2,response_ref='NEW_A2')
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,['A'],[a],['A'],0)
            q2,v2=self.query(r,'SECOND',1,['A','B'],[a2],['A','B'],1)
            self.assertEqual(detail(v2)[0],{'A':'PLANNED','B':'MISSING'})
            old=self.val(self.close(r,'TAKEN',v['work'],q2))
            self.assertEqual(old['after']['session'][0][3],'CLOSED')
            self.assertEqual(self.target(r,'A')[3],'OPEN')
            t=self.target(r,'A')[1]
            done=self.complete(r,'SECOND',self.start(r,'SECOND',1,WorkKind.P,[t],q2),a2,t,q2,600)
            self.assertEqual(done['after']['run'][0][3],'COMPLETED')
            self.assertEqual(done['after']['session'][0][3],'OPEN')
    def test_sessionless_and_raw_scope_protected(self):
        from logistics_core.raw_store import ContentDisposition, ResponsePurpose
        from test_data04_ds_s02_retirement_f01 import BASE
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            e=self.val(r.execute('begin','CMD_BEGIN_RAW','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
            raw=r.record_synthetic_response(e,'REQ_PRIOR','TRY_PRIOR',BASE,b'{"synthetic":true}',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            failed=self.val(r.execute('pause','CMD_FAILED_RAW',e,'EVIDENCE_FAILED',failed=True))
            q2,v=self.query(r,'SECOND',1,[],[],[],0)
            self.reject(r,'SESSIONLESS',failed['work'],q2)
            self.assertEqual(self.val(r.history('CMD_FAILED_RAW')),failed)
            self.assertEqual(len(self.state(ref)[2]),1)
        with self.db(ref) as c:
            self.assertEqual(c.execute('SELECT execution,state,ref FROM request_attempts').fetchall(),[(e,'STORED',raw['ref'])])
    def test_release_after_closed_newer_session_then_next_intake(self):
        ref=self.pair(); a=obs('A',11); b=obs('B',6)
        a2=replace(a,version=2,response_ref='NEW_A2'); a3=replace(a,version=3,response_ref='NEW_A3')
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,['A'],[a],['A'],0)
            t=self.target(r,'A')[1]; run=self.start(r,'FIRST',0,WorkKind.F,[t],q1)
            self.val(r.execute('pause','CMD_PAUSE_OLD',run['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            q2,v2=self.query(r,'SECOND',1,['A','B'],[a2,b],['A','B'],1)
            t2=self.target(r,'B')[1]; f2=self.complete(r,'SECOND',self.start(r,'SECOND',1,WorkKind.F,[t2],q2),b,t2,q2,400)
            self.assertEqual(f2['after']['session'][0][3],'CLOSED')
            rr=self.val(r.execute('resume','CMD_RELEASE_RESUME',run['work'],rollover_day=DAY+timedelta(days=1)))
            self.val(r.execute('finish_close_cycle','CMD_RELEASE',rr['after']['attempts'][-1][0],'EVIDENCE_RELEASE',mock_boxes=(),resolutions={t:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a2.occurrence)}},coverage_execution=q2,rollover_day=DAY+timedelta(days=1)))
            self.reject(r,'NO_NEW_INTAKE',v['work'],q2)
            q3,v3=self.query(r,'THIRD',2,['A'],[a3],['A'],2)
            done=self.val(self.close(r,'NEW_INTAKE',v['work'],q3))
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            self.assertEqual(self.target(r,'A')[1],t)
            f3=self.complete(r,'THIRD',self.start(r,'THIRD',2,WorkKind.F,[t],q3),a3,t,q3,500)
            self.assertEqual(f3['after']['session'][0][3],'CLOSED')
            self.assertEqual(len(self.val(r.order_view('NV01'))['mock_box_tracking']),5)
            self.assertEqual([s[3] for s in self.state(ref)[2]],['CLOSED','CLOSED','CLOSED'])
            self.assertEqual(self.val(r.history('CMD_FIN_SECOND')),f2)
    def test_sql_rollback_exact_session_row(self):
        from logistics_core.database import _Sql
        from unittest.mock import patch
        ref=self.pair(); original=_Sql._execute_cursor; hits=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=="UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'":
                try: return original(driver,statement.replace('SET state','SET no_such_column'),parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc: hits.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                q1,v=self.query(r,'FIRST',0,[],[],[],0)
                q2,_=self.query(r,'SECOND',1,[],[],[],1)
                before=self.state(ref)
                with patch.object(_Sql,'_execute_cursor',fail): self.close(r,'SQL_FAILURE',v['work'],q2)
        self.assertTrue(hits);self.assertEqual(self.state(ref),before)
        with self.db(ref) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_PRIOR_SQL_FAILURE'").fetchone(),(0,))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_ack_loss_and_strict_backup(self):
        from logistics_core.database import _Sql, DbState
        from logistics_core import _persistent_backup as backup
        from unittest.mock import patch
        ref=self.pair(); hits=[]; original=_Sql.execute
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,[],[],[],0)
            q2,v2=self.query(r,'SECOND',1,[],[],[],1)
            fence=r._guard.fence
            def execute(sql,stmt,*args,**kw):
                pending=fence.record['pending_intent']; ctx=fence._context
                if stmt=='COMMIT' and pending and pending['action']=='CLOSE_PRIOR_SESSION' and pending['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql and not hits:
                    original(sql,stmt,*args); hits.append(pending['key']); raise sqlite3.OperationalError('SYNTHETIC COMMIT ACK LOSS')
                return original(sql,stmt,*args,**kw)
            with patch.object(_Sql,'execute',execute): result=self.close(r,'ACK',v['work'],q2)
            done=self.val(result);self.assertEqual(hits,['CMD_PRIOR_ACK'])
            self.assertTrue(result.observation_only);self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
        with pr._open_workflow(ref) as r:
            same=self.close(r,'ACK',v['work'],q2);self.assertTrue(same.existing);self.assertEqual(self.val(same),done)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path);self.assertEqual(backup._verify_capture(cap)['version'],2)
    def test_os_account_lock_and_independent_account(self):
        import sys, subprocess
        from logistics_core.account_gate import AccountBusy
        if sys.platform!='linux': self.skipTest('Linux OS lock test')
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,[],[],[],0)
            q2,_=self.query(r,'SECOND',1,[],[],[],1)
            anchor=r._runtime._gate._roots['NV01'].db
            code='import fcntl,sys; f=open(sys.argv[1],"r+b"); fcntl.flock(f,fcntl.LOCK_EX); print("LOCKED",flush=True); sys.stdin.readline()'
            proc=subprocess.Popen([sys.executable,'-c',code,str(anchor)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            try:
                self.assertEqual(proc.stdout.readline().strip(),'LOCKED')
                try:
                    busy=self.close(r,'LOCK',v['work'],q2); self.assertFalse(busy.ok);self.assertEqual(busy.error,'ACCOUNT_BUSY')
                except AccountBusy as exc: self.assertEqual(str(exc),'ACCOUNT_BUSY')
                _,other=self.query(r,'OTHER',1,[],[],[],0,'NV02');self.assertEqual(detail(other)[2],'SUCCESS')
            finally: proc.communicate('\n',timeout=5)
            done=self.val(self.close(r,'LOCK',v['work'],q2));self.assertEqual(done['after']['session'][0][3],'CLOSED')
            same=self.close(r,'LOCK',v['work'],q2);self.assertTrue(same.existing);self.assertEqual(self.val(same),done)
        with self.db(ref) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_PRIOR_LOCK'").fetchone(),(1,))
    def test_prefix_stale_coverage_and_exact_delta_tamper(self):
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,[],[],[],0)
            q2,_=self.query(r,'SECOND',1,[],[],[],1)
            done=self.val(self.close(r,'TAMPER',v['work'],q2)); binding=r._guard.fence.binding
        with self.db(ref) as c:
            reg=c.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall(); aud=c.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
            wf=[c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]; raw=c.execute('SELECT * FROM request_attempts').fetchall()
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        kw=dict(allow_unresolved=True,order_domain=done['after']['order_domain'],business_schema_version=5,request_rows=raw)
        _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(records),**kw)
        row,audit=records[-1]; plan=json.loads(row[6]);self.assertEqual(plan['action'],'CLOSE_PRIOR_SESSION')
        plan['args']['coverage_execution']=q1;text=_canonical(plan)
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter([*records[:-1],((*row[:6],text,_digest(text),*row[8:]),audit)]),**kw)
        body=json.loads(row[11]);body['after']['work'][0][7]='EVIDENCE_TAMPER';text=_canonical(body)
        bad_audit=(*audit[:6],_canonical(body['after']),*audit[7:])
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter([*records[:-1],((*row[:11],text,_digest(text)),bad_audit)]),**kw)
    def test_transferred_ordinary_not_reintroduced_by_later_missing(self):
        ref=self.pair(); a=obs('A'); d=obs('D',status='UNPAID')
        a2=replace(a,version=2,response_ref='NEW_A2')
        with pr._open_workflow(ref) as r:
            q1,v=self.query(r,'FIRST',0,['A','D'],[a],['A','D'],0)
            q2,v2=self.query(r,'SECOND',1,['A','D'],[a2],['A','D'],0)
            self.assertEqual(detail(v2)[0],{'A':'PLANNED','D':'MISSING'})
            self.val(r.execute('handoff_query_scope','CMD_HANDOFF_FIRST',v['work'],'CMD_Q_SECOND'))
            self.reject(r,'STILL_D',v['work'],q2)
            q3,v3=self.query(r,'THIRD',2,['A','D'],[d],['A','D'],0)
            self.assertEqual(detail(v3)[0],{'A':'MISSING','D':'EXCLUDED'})
            self.val(r.execute('handoff_query_scope','CMD_HANDOFF_SECOND',v2['work'],'CMD_Q_THIRD'))
            done=self.val(self.close(r,'FIRST_DONE',v['work'],q3))
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            self.reject(r,'SECOND_STILL_A',v2['work'],q3)
            self.assertEqual([s[3] for s in self.state(ref)[2]],['CLOSED','OPEN','OPEN'])
    def test_contract_marker(self):
        plan={'action':'CLOSE_PRIOR_SESSION','args':dict(work='NV01-20261117-Q01',coverage_execution='NV01-20261118-Q01-E01',evidence='EVIDENCE_TEST',continuity_contract=3)}
        _validate_plan_fields(plan,2,new=True,business_schema_version=5)
        for marker in (None,1,2,True,3.0,'3'):
            bad=deepcopy(plan)
            if marker is None: bad['args'].pop('continuity_contract')
            else: bad['args']['continuity_contract']=marker
            with self.assertRaises(BoundaryError): _validate_plan_fields(bad,2,business_schema_version=5)
        for profile,schema in ((1,5),(2,4)):
            with self.assertRaises(BoundaryError): _validate_plan_fields(plan,profile,business_schema_version=schema)

if __name__=='__main__': unittest.main(verbosity=2)
