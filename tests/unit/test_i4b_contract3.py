"""I4b-A exact marker and replay evidence; isolated synthetic pair."""
from copy import deepcopy
from datetime import timedelta
from dataclasses import replace
from contextlib import closing
import json, sqlite3, unittest
from logistics_core import _persistent_runtime as pr
from logistics_core._ledger_replay import _validate_plan_fields, _logical_records
from logistics_core._db_boundary import BoundaryError
from logistics_core.backup import _WORKFLOW_TABLES, _validate_workflow_recovery
from logistics_core.operation_store import _canonical, _digest
from logistics_core.identifiers import WorkKind
from test_data04_ds_s02_retirement_f01 import DAY, apply, obs
import test_i4a2_acceptance_candidate as helper

class Contract(unittest.TestCase):
    pair=helper.Acceptance.pair; applied=helper.Acceptance.applied; begin=helper.Acceptance.begin; close=helper.Acceptance.close
    def test_exact_marker_allowlist(self):
        base={'action':'START_CLOSE','args':dict(account='NV01',day='2026-11-17',kind='F',targets=[],coverage_execution='NV01-20261117-Q01-E01',evidence='EVIDENCE_TEST',config={},continuity_contract=3,close_contract=3)}
        _validate_plan_fields(base,2,new=True,business_schema_version=5)
        for marker in (2,None,True,3.0,'3'):
            p=deepcopy(base)
            if marker is None: p['args'].pop('close_contract')
            else: p['args']['close_contract']=marker
            with self.assertRaises(BoundaryError): _validate_plan_fields(p,2,new=True,business_schema_version=5)
        historical=deepcopy(base); historical['args']['close_contract']=2
        _validate_plan_fields(historical,2,business_schema_version=5)
        for p,v,s in [(base,1,5),(base,2,4)]:
            with self.assertRaises(BoundaryError): _validate_plan_fields(p,v,business_schema_version=s)
        p=deepcopy(base); p['args']['kind']='P'
        with self.assertRaises(BoundaryError): _validate_plan_fields(p,2,business_schema_version=5)
        p={'action':'RESUME','args':{'work':'NV01-20261117-F01','close_contract':3,'continuity_contract':3}}
        with self.assertRaises(BoundaryError): _validate_plan_fields(p,2,business_schema_version=5)
        p['args']['close_contract']=2
        _validate_plan_fields(p,2,business_schema_version=5)
        with self.assertRaises(BoundaryError): _validate_plan_fields(p,2,new=True,business_schema_version=5)
        p['args']['scope_contract']=1; _validate_plan_fields(p,2,new=True,business_schema_version=5)
        p={'action':'FINISH_CLOSE_CYCLE','args':dict(execution='NV01-20261117-F01-E01',evidence='EVIDENCE_TEST',mock_boxes=[],resolutions={},coverage_execution='NV01-20261117-Q01-E01',config={},close_contract=3)}
        _validate_plan_fields(p,2,business_schema_version=5)
        with self.assertRaises(BoundaryError): _validate_plan_fields(p,2,new=True,business_schema_version=5)
        p['args']['scope_contract']=1; _validate_plan_fields(p,2,new=True,business_schema_version=5)
        p['args']['rollover_day']='2026-11-18'; p['args']['cross_day_contract']=1
        with self.assertRaises(BoundaryError): _validate_plan_fields(p,2,business_schema_version=5)
        p['args']['close_contract']=2; _validate_plan_fields(p,2,new=True,business_schema_version=5)

    def test_prior_partial_root_closure_and_historical_marker_tamper(self):
        ref=self.pair(); day=DAY+timedelta(days=1)
        with pr._open_workflow(ref) as r:
            q=self.begin(r,'OLD',0); old=self.applied(apply(r,'OLD',q,['A'],[],['A'],0))
            q=self.begin(r,'ROOT',1); a=obs('A',5,status='UNPAID'); b=obs('B',5)
            self.applied(apply(r,'ROOT',q,['A','B'],[a,b],['A','B'],0,1))
            done=self.close(r,'TODAY',1,WorkKind.F,b,q,'0000000060')
            self.assertEqual(done['after']['session'][0][3],'CLOSED')
            self.assertEqual(self.applied(r.history('CMD_Q_OLD')),old)
            binding=r._guard.fence.binding
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            reg=c.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall(); aud=c.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
            wf=[c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]; raw=c.execute('SELECT * FROM request_attempts').fetchall()
            self.assertEqual(c.execute('SELECT day,state FROM work_sessions ORDER BY day').fetchall(),[(DAY.isoformat(),'OPEN'),(day.isoformat(),'CLOSED')])
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)]); self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        kw=dict(allow_unresolved=True,order_domain=done['after']['order_domain'],business_schema_version=5,request_rows=raw)
        _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(records),**kw)
        row,audit=records[-1]; plan=json.loads(row[6]); self.assertEqual(plan['args']['close_contract'],3)
        plan['args']['close_contract']=2; text=_canonical(plan)
        # Old contract cannot justify closing over an unresolved earlier Q.
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter([*records[:-1],((*row[:6],text,_digest(text),*row[8:]),audit)]),**kw)
        with pr._open_workflow(ref) as r: self.assertEqual(self.applied(r.history('CMD_END_TODAY')),done)
    def test_prior_owner_and_safe_changed_observation(self):
        ref=self.pair(); day=DAY+timedelta(days=1)
        with pr._open_workflow(ref) as r:
            q=self.begin(r,'OLD',0); a=obs('A',5); b=obs('B',5)
            self.applied(apply(r,'OLD',q,['A'],[a],['A'],0))
            t=next(s[1] for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]=='A')
            run=self.applied(r.execute('start_close','CMD_START_OLD','NV01',DAY,WorkKind.P,(t,),q,'EVIDENCE_START'))
            ex=run['after']['attempts'][-1][0]
            paused=self.applied(r.execute('pause','CMD_PAUSE',ex,'EVIDENCE_PAUSE'))
            q=self.begin(r,'NEW',1); a2=replace(a,response_ref='RESPONSE_A2',version=2,claim='PARTIAL_COMPLETED',remaining_quantity=4)
            v=self.applied(apply(r,'NEW',q,['A','B'],[a2,b],['A','B'],1,1))
            from test_data04_ds_s02_retirement_f01 import detail
            self.assertEqual(detail(v)[0]['A'],'FROZEN_OBSERVED')
            self.assertEqual(detail(v)[2],'SUCCESS')
            frozen=next(s for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]=='A')
            self.assertEqual((frozen[6],frozen[7]),(run['work'],1))
            f=self.close(r,'NEW',1,WorkKind.F,b,q,'0000000061')
            self.assertEqual(f['after']['session'][0][3],'CLOSED')
            self.assertEqual(next(s for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]=='A'),frozen)
            self.assertEqual(self.applied(r.history('CMD_PAUSE')),paused)
        with pr._open_workflow(ref) as r: self.assertEqual(self.applied(r.history('CMD_END_NEW')),f)

if __name__=='__main__': unittest.main(verbosity=2)
