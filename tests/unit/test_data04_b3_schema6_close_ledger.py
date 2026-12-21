"""Same-day synthetic Q/P/F ledger; no managed authority or live effects."""
import json
import unittest
from datetime import date, timedelta
from logistics_core import order_workflow as flow, _ledger_replay as replay, _ledger_v2 as fmt
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical
import test_data04_b3_schema6_query_ledger as q
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_capture_v2 as cap

class CloseLedgerTests(unittest.TestCase):
    setUp=q.QueryLedgerTests.setUp
    args=q.QueryLedgerTests.args; good=q.QueryLedgerTests.good
    line=q.QueryLedgerTests.line; group=q.QueryLedgerTests.group
    state=q.QueryLedgerTests.state; quantities=q.QueryLedgerTests.quantities
    root=q.QueryLedgerTests.root; detail=q.QueryLedgerTests.detail
    begin=q.QueryLedgerTests.begin; finish=q.QueryLedgerTests.finish; prefix=q.QueryLedgerTests.prefix
    def start(self,e,kind,keys):
        self.nkey+=1
        return self.store._start_schema6_close_ledger_candidate(self.sql,self.config,'CP01',date(2026,12,11),kind,tuple(flow._target('CP01',k) for k in keys),e,'EVIDENCE_SYN',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_S{self.nkey}')
    def complete(self,body,e,groups):
        self.nkey+=1
        work=body['work']; execution=body['after']['attempts'][-1][0]
        boxes=tuple(flow.MockBox('CP01',work,1,flow._target('CP01',k),i,n) for k,nums in groups for i,n in enumerate(nums,1))
        return self.store._finish_schema6_close_ledger_candidate(self.sql,self.config,execution,'EVIDENCE_CLOSE',boxes,e,binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_C{self.nkey}')
    def query(self,*lines,groups,position=0,known=(),tag='ROOT1'):
        e=self.begin(); self.finish(e,self.root(lines,known=known,tag=tag),groups,position=position); return e
    def test_query_partial_final_same_lifecycle(self):
        a,b,c=self.line('A',4),self.line('B',4),self.line('C',order_key='02')
        e=self.query(a,b,c,groups=(self.group('D','A','B'),self.group('E','C',order_key='02')))
        p=self.start(e,WorkKind.P,('D',)); self.assertEqual(p['after']['run'][0][3],'IN_PROGRESS')
        p=self.complete(p,e,(('D',('9999999999','000000000010')),))
        self.assertEqual(p['after']['run'][0][3],'COMPLETED');self.assertEqual(p['after']['session'][0][3],'OPEN')
        f=self.start(e,WorkKind.F,('E',));f=self.complete(f,e,(('E',('000000000011',)),))
        self.assertEqual(f['after']['run'][0][3],'COMPLETED');self.assertEqual(f['after']['session'][0][3],'CLOSED')
        self.assertEqual(self.prefix()['CP01'],(e,));self.assertEqual(self.state('D')[0],'MOCK_COMPLETED')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(3,))
    def test_partial_query_does_not_block_normal_delivery(self):
        e=self.begin();a=self.line('A');self.finish(e,cap.fixture(a),(self.group('D','A'),))
        f=self.complete(self.start(e,WorkKind.F,('D',)),e,(('D',('000000000001',)),))
        self.assertEqual(f['after']['run'][0][3],'COMPLETED');self.assertEqual(f['after']['session'][0][3],'OPEN')
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0);self.assertEqual(self.prefix()['CP01'],(e,))
    def test_local_hold_does_not_block_final(self):
        a,b=self.line('A'),self.line('B',order_key='02',code='SYN-MISSING')
        e=self.query(a,b,groups=(self.group('D','A'),self.group('E','B',order_key='02')))
        f=self.complete(self.start(e,WorkKind.F,('D',)),e,(('D',('000000000001',)),))
        self.assertEqual(f['after']['session'][0][3],'CLOSED');self.assertEqual(self.state('E')[:2],('HELD','UNREGISTERED_CODE'))
    def test_empty_final_after_partial(self):
        e=self.query(self.line('A'),groups=(self.group('D','A'),))
        self.complete(self.start(e,WorkKind.P,('D',)),e,(('D',('000000000001',)),))
        f=self.start(e,WorkKind.F,());self.assertEqual(f['after']['session'][0][3],'CLOSED');self.assertEqual(f['after']['run'],[])
    def test_empty_final_not_when_open_exists(self):
        e=self.query(self.line('A'),groups=(self.group('D','A'),))
        with self.assertRaises(BoundaryError): self.start(e,WorkKind.F,())
        self.assertEqual(self.con.execute('SELECT count(*) FROM work_executions').fetchone(),(1,))
    def test_new_eligible_delivery_prevents_final_session_close(self):
        a,b=self.line('A'),self.line('B',order_key='02')
        e=self.query(a,b,groups=(self.group('D','A'),self.group('E','B',order_key='02')))
        f=self.complete(self.start(e,WorkKind.F,('D',)),e,(('D',('000000000001',)),))
        self.assertEqual(f['after']['run'][0][3],'COMPLETED');self.assertEqual(f['after']['session'][0][3],'OPEN');self.assertEqual(self.state('E')[0],'OPEN')
    def test_same_run_subset_resume_does_not_repeat_completed_delivery(self):
        a,b,c=self.line('A'),self.line('B',order_key='02'),self.line('C',order_key='03')
        e=self.query(a,b,c,groups=(self.group('D','A'),self.group('E','B',order_key='02'),self.group('G','C',order_key='03')))
        f=self.start(e,WorkKind.F,('D','E','G'))
        first=self.complete(f,e,(('D',('000000000001',)),))
        self.assertEqual(first['after']['work'][0][6],'PARTIAL');self.assertEqual(first['after']['run'][0][3],'IN_PROGRESS')
        self.nkey+=1
        resumed=self.store._schema6_query_lifecycle_candidate(self.sql,'RESUME',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_R{self.nkey}',work=f['work'])
        with self.assertRaises(BoundaryError): self.complete(resumed,e,(('D',('000000000099',)),))
        final=self.complete(resumed,e,(('E',('000000000002',)),('G',('000000000003',))))
        self.assertEqual(final['after']['session'][0][3],'CLOSED');self.assertEqual(final['after']['run'][0][3],'COMPLETED')
        self.assertEqual(final['after']['attempts'][0][3],'PARTIAL');self.assertEqual(final['after']['attempts'][1][3],'SUCCEEDED')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(3,));self.assertEqual(self.prefix()['CP01'],(e,))
    def test_partial_close_and_other_run_while_query_pending(self):
        a,b,c=self.line('A'),self.line('B',order_key='02'),self.line('C',order_key='03')
        p,r=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        e=self.begin();self.finish(e,self.root((a,b,c),parts=(p,r),results=(cap.result(p,(cap.page(a,b,c),)),cap.result(r,(),'TRANSPORT_ERROR'))),(self.group('D','A'),self.group('E','B',order_key='02'),self.group('G','C',order_key='03')))
        start=self.start(e,WorkKind.P,('D','E'))
        first=self.complete(start,e,(('D',('000000000001',)),));self.assertEqual(first['after']['run'][0][3],'IN_PROGRESS')
        other=self.complete(self.start(e,WorkKind.P,('G',)),e,(('G',('000000000003',)),));self.assertEqual(other['after']['run'][0][3],'COMPLETED')
        self.nkey+=1;resumed=self.store._schema6_query_lifecycle_candidate(self.sql,'RESUME',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_R{self.nkey}',work=start['work'])
        final=self.complete(resumed,e,(('E',('000000000002',)),))
        self.assertEqual(final['after']['session'][0][3],'OPEN');self.assertEqual(final['after']['run'][0][3],'COMPLETED')
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0);self.assertEqual(self.prefix()['CP01'],(e,))
    def test_query_update_between_partial_and_resume_holds_only_affected_delivery(self):
        from test_order_resolution import newer
        a,b,c=self.line('A'),self.line('B',order_key='02'),self.line('C',order_key='03')
        e=self.query(a,b,c,groups=(self.group('D','A'),self.group('E','B',order_key='02'),self.group('G','C',order_key='03')))
        start=self.start(e,WorkKind.F,('D','E','G'));self.complete(start,e,(('D',('000000000001',)),))
        b2=newer(b,status='CANCELLED',remaining_quantity=0)
        e2=self.query(b2,c,groups=(self.group('E','B',order_key='02'),self.group('G','C',order_key='03')),position=1,known=('B','C'),tag='ROOT2')
        self.assertEqual(self.state('E')[0],'FROZEN_HELD');self.assertEqual(self.state('G')[0],'FROZEN')
        self.nkey+=1;resumed=self.store._schema6_query_lifecycle_candidate(self.sql,'RESUME',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_R{self.nkey}',work=start['work'])
        final=self.complete(resumed,e2,(('G',('000000000003',)),))
        self.assertEqual(final['after']['run'][0][3],'IN_PROGRESS');self.assertEqual(final['after']['session'][0][3],'OPEN')
        self.assertEqual(self.state('G')[0],'MOCK_COMPLETED');self.assertEqual(self.state('E')[0],'FROZEN_HELD');self.assertEqual(self.prefix()['CP01'],(e,e2))
        # B3-4E: verified full cancellation is now a legal residual
        # disposition. Preserve the old normal-delivery and ownership checks
        # above; require actual exclusion, no extra tracking and F completion.
        self.nkey+=1
        resumed=self.store._schema6_query_lifecycle_candidate(self.sql,'RESUME',binding=rows.B,accounts=q.ACCOUNTS,key=f'CMD_R{self.nkey}',work=start['work'])
        result=self.store._finish_schema6_close_ledger_candidate(self.sql,self.config,resumed['after']['attempts'][-1][0],'EVIDENCE_CLOSE',(),e2,binding=rows.B,accounts=q.ACCOUNTS,key='CMD_CANCEL_RESIDUAL',release_targets=(flow._target('CP01','E'),))
        self.assertEqual(self.state('E'),('EXCLUDED','CANCELLED',None));self.assertEqual(self.quantities('E'),[('B',0)])
        self.assertEqual(result['after']['run'][0][3],'COMPLETED');self.assertEqual(result['after']['session'][0][3],'CLOSED')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(2,));self.prefix()
    def test_prior_coverage_cannot_override_newer_query(self):
        a=self.line('A'); e=self.query(a,groups=(self.group('D','A'),))
        e2=self.query(a,groups=(self.group('D','A'),),position=1,known=('A',),tag='ROOT2')
        with self.assertRaises(BoundaryError): self.start(e,WorkKind.P,('D',))
        self.assertEqual(self.state('D')[0],'OPEN');self.assertEqual(self.prefix()['CP01'],(e,e2))
        self.complete(self.start(e2,WorkKind.P,('D',)),e2,(('D',('000000000001',)),))
    def test_cross_account_tracking_duplicate(self):
        e=self.query(self.line('A'),groups=(self.group('D','A'),))
        self.complete(self.start(e,WorkKind.P,('D',)),e,(('D',('000000000001',)),))
        e2=self.begin('CP02');p=cap.partition('p1',cap.scope(account='CP02')); b=self.line('A',account='CP02')
        c=cap.Capture('CP02','ROOT2',cap.BASE+timedelta(days=10),(),(b,),(p,),(cap.result(p,(cap.page(b),)),))
        self.finish(e2,c,(self.group('D','A',account='CP02'),))
        start=self.store._start_schema6_close_ledger_candidate(self.sql,self.config,'CP02',date(2026,12,11),WorkKind.P,(flow._target('CP02','D'),),e2,'EVIDENCE_SYN',binding=rows.B,accounts=q.ACCOUNTS,key='CMD_CP02_START')
        box=flow.MockBox('CP02',start['work'],1,flow._target('CP02','D'),1,'000000000001')
        with self.assertRaisesRegex(BoundaryError,'MOCK_TRACKING_ALREADY_USED'):
            self.store._finish_schema6_close_ledger_candidate(self.sql,self.config,start['after']['attempts'][-1][0],'EVIDENCE_CLOSE',(box,),e2,binding=rows.B,accounts=q.ACCOUNTS,key='CMD_CP02_FINISH')
        self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(1,));self.assertEqual(self.prefix()['CP02'],(e2,))
    def test_wrong_box_and_rollback(self):
        e=self.query(self.line('A'),groups=(self.group('D','A'),));p=self.start(e,WorkKind.P,('D',))
        with self.assertRaises(BoundaryError): self.complete(p,e,())
        self.assertEqual(self.state('D')[0],'FROZEN')
        self.con.execute('SAVEPOINT close_step');self.complete(p,e,(('D',('000000000001',)),));self.con.execute('ROLLBACK TO close_step');self.con.execute('RELEASE close_step')
        self.assertEqual(self.state('D')[0],'FROZEN');self.assertEqual(self.prefix()['CP01'],(e,));self.assertEqual(self.con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(0,))
    def test_replay_rejects_forged_final_outcome(self):
        a,b=self.line('A'),self.line('B',order_key='02')
        e=self.query(a,b,groups=(self.group('D','A'),self.group('E','B',order_key='02')))
        f=self.complete(self.start(e,WorkKind.F,('D',)),e,(('D',('000000000001',)),))
        registry,audit=replay._read_records(self.sql); row=list(registry[-1]); au=list(audit[-1]); event=json.loads(row[11]); plan=json.loads(row[6])
        f['after']['session'][0][3]='CLOSED';f['after']['session'][0][5]='EVIDENCE_CLOSE'
        event['lifecycle_after']['session']=f['after']['session'];event['logical_result_sha256']=fmt._hash(f);row[11]=_canonical(event);row[12]=fmt._hash(event)
        au[5]=replay._audit_ref(event,'BEFORE',f['before']);au[6]=replay._audit_ref(event,'AFTER',f['after'])
        # Independent semantic check, not just digest equality.
        with self.assertRaisesRegex(BoundaryError,'SCHEMA6_CLOSE_LEDGER_SEMANTICS'):
            flow._validate_schema6_close_transition(plan,f['before'],f['after'],f['work'],[e])
        from logistics_core.backup import _validate_workflow_recovery, _WORKFLOW_TABLES
        # Rehashed copies are supplied to replay without disabling immutable triggers.
        forged_registry=[*registry[:-1],tuple(row)]; forged_audit=[*audit[:-1],tuple(au)]
        workflow=[self.sql.execute('SELECT * FROM '+table+' ORDER BY '+order)[0] for table,order in _WORKFLOW_TABLES]
        workflow[2]=[tuple(f['after']['session'][0])]
        with self.assertRaises(BoundaryError):
            _validate_workflow_recovery([[],forged_registry,forged_audit],workflow,allow_unresolved=True,
                order_domain=flow.all_projection(self.sql,schema_version=6),logical_records=replay._logical_records(forged_registry,forged_audit,rows.B,q.ACCOUNTS),business_schema_version=6)
    def test_new_schema_still_cannot_grant_full_authority(self):
        e=self.query(self.line('A'),groups=(self.group('D','A'),)); self.complete(self.start(e,WorkKind.P,('D',)),e,(('D',('000000000001',)),))
        with self.assertRaisesRegex(BoundaryError,'REPLAY_BINDING_UNSUPPORTED'):
            replay._full_replay(self.sql,rows.B,q.ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True)

if __name__=='__main__': unittest.main()
