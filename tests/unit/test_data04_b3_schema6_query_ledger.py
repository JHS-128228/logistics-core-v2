"""Actual schema6 candidate Q + DELTA registry/audit, not managed authority."""
import json
from datetime import date, timedelta
import unittest
from copy import deepcopy
from unittest.mock import patch

from logistics_core import _ledger_replay as replay, _ledger_v2 as fmt, order_workflow as flow
from logistics_core._db_boundary import BoundaryError
from logistics_core._persistent_runtime import _PersistentReadRepository
from logistics_core.order_resolution import PlanningLimits
from logistics_core.operation_store import _canonical
import test_data04_b3_schema6_query_coverage as qc
Q=qc.QueryCoverageTests
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_capture_v2 as cap

ACCOUNTS=('CP01','CP02','NV01')

class QueryLedgerTests(unittest.TestCase):
    args=Q.args; good=Q.good; line=Q.line; group=Q.group; state=Q.state; quantities=Q.quantities
    root=Q.root; detail=Q.detail

    def setUp(self):
        rows.GroupedRowsTests.setUp(self)
        # Simulate only the persistent read capability/lease; actual MASTER
        # lookup and packing still run through the seeded synthetic repository.
        repo=object.__new__(_PersistentReadRepository)
        repo._identity=self.repo._owner._identity; repo._input_limit_version=2
        read=patch.object(_PersistentReadRepository,'read_codes',side_effect=self.repo.read_codes)
        read.start(); self.addCleanup(read.stop)
        self.config=flow.OrderConfig(repo,self.contract,PlanningLimits(None,None,None))
        self.nkey=0
        self.con.execute('DELETE FROM seller_accounts')
        self.store=object.__new__(qc.WorkflowStore)

    def begin(self,account='CP01'):
        self.nkey+=1
        result=self.store._schema6_query_lifecycle_candidate(self.sql,'BEGIN',binding=rows.B,accounts=ACCOUNTS,key=f'CMD_B{self.nkey}',account=account,day=date(2026,12,11))
        return result['after']['attempts'][-1][0]

    def resume_fixture(self,e):
        self.nkey+=1
        result=self.store._schema6_query_lifecycle_candidate(self.sql,'RESUME',binding=rows.B,accounts=ACCOUNTS,key=f'CMD_R{self.nkey}',work=e.rsplit('-',1)[0])
        return result['after']['attempts'][-1][0]

    def finish(self,e,c,groups,selected=('p1',),position=0,key=None):
        self.nkey+=1
        return self.store._finish_schema6_query_ledger_candidate(self.sql,self.config,e,'EVIDENCE_SYN',c,c.batch_for(selected,position),groups,binding=rows.B,accounts=ACCOUNTS,key=key or f'CMD_Q{self.nkey}')

    def prefix(self):
        return replay._schema6_query_ledger_prefix(self.sql,rows.B,ACCOUNTS)

    def test_real_query_records_and_replay(self):
        e=self.begin(); a,b=self.line('A'),self.line('B')
        body,result=self.finish(e,self.root((a,b)),(self.group('D','A','B'),))
        self.assertTrue(result.success); self.assertEqual(self.prefix()['CP01'],(e,))
        registry,audit=replay._read_records(self.sql)
        self.assertEqual(len(registry),2); self.assertEqual(len(audit),2)
        decoded=list(replay._logical_records(registry,audit,rows.B,ACCOUNTS))
        self.assertEqual(json.loads(decoded[-1][0][11]),body)
        self.assertEqual(self.quantities('D'),[('A',2),('B',2)])
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)
        self.assertEqual(body['after']['session'][0][3],'OPEN')
        self.assertEqual(body['after']['work'][0][6],'SUCCEEDED')
        self.assertEqual(self.con.execute('PRAGMA foreign_key_check').fetchall(),[])
        with self.assertRaisesRegex(BoundaryError,'REPLAY_BINDING_UNSUPPORTED'):
            replay._full_replay(self.sql,rows.B,ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True)

    def test_partial_supplement_uses_recorded_order(self):
        e=self.begin(); a,b=self.line('A'),self.line('B',order_key='02')
        p,q=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        c=self.root((a,b),parts=(p,q),results=(cap.result(p,(cap.page(a),)),cap.result(q,(cap.page(b),))))
        self.assertFalse(self.finish(e,c,(self.group('D','A'),))[1].success)
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0)
        self.assertEqual(self.detail(e)['unresolved_items'],['B'])
        e2=self.resume_fixture(e)
        self.assertTrue(self.finish(e2,c,(self.group('E','B',order_key='02'),),('p2',))[1].success)
        self.assertEqual(self.prefix()['CP01'],(e,e2)); self.assertEqual(flow._checkpoint(self.sql,'CP01'),1)
        self.assertEqual(self.quantities('D'),[('A',2)]); self.assertEqual(self.quantities('E'),[('B',2)])

    def test_unrelated_empty_success_does_not_clear_failed_scope(self):
        e=self.begin();a=self.line('A')
        p,q=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        c=self.root((a,),parts=(p,q),results=(cap.result(p,(cap.page(a),)),cap.result(q,(),'TRANSPORT_ERROR')))
        self.assertFalse(self.finish(e,c,(self.group('D','A'),))[1].success)
        e2=self.resume_fixture(e); r=cap.partition('p1',cap.scope(4,6))
        self.assertFalse(self.finish(e2,self.root(parts=(r,),results=(cap.result(r,(cap.page(),)),),tag='ROOT2'),())[1].success)
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0); self.assertEqual(self.state('D')[0],'OPEN')
        e3=self.resume_fixture(e2); r=cap.partition('p1',cap.scope(2,4))
        self.assertTrue(self.finish(e3,self.root(parts=(r,),results=(cap.result(r,(cap.page(),)),),tag='ROOT3'),())[1].success)
        self.assertEqual(self.prefix()['CP01'],(e,e2,e3))

    def test_missing_known_delivery_preserved(self):
        e=self.begin();a,b=self.line('A'),self.line('B',order_key='02')
        self.finish(e,self.root((a,b)),(self.group('D','A'),self.group('E','B',order_key='02')))
        e2=self.begin(); self.assertFalse(self.finish(e2,self.root((b,),known=('A','B'),tag='ROOT2'),(self.group('E','B',order_key='02'),),position=1)[1].success)
        self.assertEqual(self.state('D')[:2],('HELD','COVERAGE_MISSING')); self.assertEqual(self.state('E')[0],'OPEN')
        self.assertEqual(self.prefix()['CP01'],(e,e2))

    def test_unrecorded_row_change_is_not_prefix(self):
        e=self.begin();a=self.line('A');self.finish(e,self.root((a,)),(self.group('D','A'),))
        self.con.execute("UPDATE shipment_items SET quantity=99 WHERE item_key='A'")
        before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            self.begin()
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.assertEqual(self.con.execute('SELECT count(*) FROM operation_registry').fetchone(),(2,))

    def test_duplicate_command_and_transaction_rollback(self):
        e=self.begin();a=self.line('A');c=self.root((a,));groups=(self.group('D','A'),)
        self.con.execute('SAVEPOINT q');self.finish(e,c,groups,key='CMD_FIRST'); self.con.execute('ROLLBACK TO q');self.con.execute('RELEASE q')
        self.assertEqual(self.prefix()['CP01'],()); self.assertEqual(self.con.execute('SELECT state FROM execution_attempts').fetchone(),('RUNNING',))
        self.finish(e,c,groups,key='CMD_FIRST'); e2=self.begin()
        with self.assertRaisesRegex(BoundaryError,'DUPLICATE_KEY'):
            self.finish(e2,self.root(tag='ROOT2'),(),position=1,key='CMD_FIRST')
        self.assertEqual(self.prefix()['CP01'],(e,))

    def test_rehashed_forged_coverage_fails_semantics(self):
        e=self.begin(); a=self.line('A'); c=cap.fixture(a)
        body,_=self.finish(e,c,(self.group('D','A'),))
        registry,audits=replay._read_records(self.sql); row=list(registry[-1]); audit=list(audits[-1]); event=json.loads(row[11])
        forged=deepcopy(body); cov=forged['after']['order_domain']['order_coverage'][0]; detail=json.loads(cov[7])
        # Hashes and event/audit references are recomputed; missing range is
        # still required by the original plan, regardless of the new hashes.
        detail['outstanding_ranges']=[];detail['unresolved_items']=[]
        cov[4]=1;cov[5]='SUCCESS';cov[7]=_canonical(detail)
        forged['after']['work'][0][6]='SUCCEEDED';forged['after']['attempts'][0][3]='SUCCEEDED'
        event['lifecycle_after']['work']=forged['after']['work'];event['lifecycle_after']['attempts']=forged['after']['attempts']
        next(x for x in event['changes'] if x['table']=='order_coverage')['after']=cov
        event['logical_result_sha256']=fmt._hash(forged);row[11]=_canonical(event);row[12]=fmt._hash(event)
        audit[5]=replay._audit_ref(event,'BEFORE',forged['before']);audit[6]=replay._audit_ref(event,'AFTER',forged['after'])
        with self.assertRaisesRegex(BoundaryError,'SCHEMA6_QUERY_LEDGER_SEMANTICS'):
            list(replay._logical_records([*registry[:-1],tuple(row)],[*audits[:-1],tuple(audit)],rows.B,ACCOUNTS))

    def test_local_mapping_hold_is_completed_acquisition(self):
        e=self.begin();a=self.line('A',code='SYN-MISSING');b=self.line('B',order_key='02')
        self.assertTrue(self.finish(e,self.root((a,b)),(self.group('D','A'),self.group('E','B',order_key='02')))[1].success)
        self.assertEqual(self.detail(e)['outcomes'],{'A':'LOCAL_HOLD','B':'PLANNED'})
        self.assertEqual(self.state('D')[:2],('HELD','UNREGISTERED_CODE')); self.assertEqual(self.state('E')[0],'OPEN')

    def test_partial_cancel_zero_and_changed_plan_replay(self):
        from test_order_resolution import newer
        e=self.begin();a,b=self.line('A',4),self.line('B',4);groups=(self.group('D','A','B'),)
        self.finish(e,self.root((a,b)),groups)
        e2=self.begin();a2=newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1);b2=newer(b,status='CANCELLED',remaining_quantity=0,code=None)
        self.assertTrue(self.finish(e2,self.root((a2,b2),tag='ROOT2'),groups,position=1)[1].success)
        self.assertEqual(self.quantities('D'),[('A',1),('B',0)])
        self.assertEqual(json.loads(self.state('D')[2])['plan']['box_count'],1)
        self.assertEqual(self.prefix()['CP01'],(e,e2))

    def test_cross_account_q_history_and_pending_independence(self):
        e=self.begin(); a=self.line('A'); self.assertFalse(self.finish(e,cap.fixture(a),(self.group('D','A'),))[1].success)
        e2=self.begin('CP02');p=cap.partition('p1',cap.scope(account='CP02'))
        b=self.line('A',account='CP02');g=self.group('D','A',account='CP02')
        c=cap.Capture('CP02','ROOT2',cap.BASE+timedelta(days=10),(),(b,),(p,),(cap.result(p,(cap.page(b),)),))
        self.assertTrue(self.finish(e2,c,(g,))[1].success)
        self.assertEqual(self.prefix(),{'CP01':(e,), 'CP02':(e2,), 'NV01':()})
        self.assertEqual(flow._checkpoint(self.sql,'CP01'),0);self.assertEqual(flow._checkpoint(self.sql,'CP02'),1)
        self.assertEqual(self.con.execute('SELECT state FROM work_executions ORDER BY account').fetchall(),[('PARTIAL',),('SUCCEEDED',)])

    def test_lifecycle_tamper_without_event_rejected(self):
        e=self.begin();self.finish(e,self.root(),())
        self.con.execute("UPDATE execution_attempts SET evidence='EVIDENCE_FORGED' WHERE execution=?",(e,))
        with self.assertRaises(BoundaryError): self.prefix()


del Q
if __name__=='__main__':unittest.main()
