"""R4-B private synthetic representation tests, not a V2 entry/guard test."""
import json
import sqlite3
import unittest
from logistics_core import _ledger_v2 as fmt, _ledger_replay as replay
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql
from logistics_core._persistent_history import _collect, _verify_master_history
from logistics_core._persistent_schema import _OpsBindingV2, _Binding, _install_binding
from logistics_core.identifiers import WorkKind
from test_data04_ledger_v2_format import VECTORS, ANCHORS
from test_order_resolution import obs
import test_order_workflow as legacy

BINDING=_OpsBindingV2('1'*32,'3'*64,'2'*32)
ACCOUNTS=('NV01','NV02')
# FK dependency order; test-only transfer into private fresh memory DB.
COPY=('seller_accounts','business_days','work_sessions','work_executions',
      'execution_attempts','close_runs','run_scope_revisions','workflow_dispatches',
      'orders','order_items','shipments','shipment_items','order_observations',
      'order_coverage','mock_box_tracking','request_attempts','log_event_refs')

class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:'); self.addCleanup(self.con.close)
        self.con.execute('PRAGMA foreign_keys=ON'); self.con.execute('BEGIN')
        self.sql=_Sql(self.con,[]); fmt._initialize_empty(self.sql,BINDING)

    def validate(self,key=None,accounts=ACCOUNTS):
        return replay._full_replay(self.sql,BINDING,accounts,allow_unresolved_workflow=True,
                                   allow_unresolved_refs=True,key=key)

    def insert(self,name,row):
        self.con.execute('INSERT INTO '+name+' VALUES('+','.join('?' for _ in row)+')',row)

    def golden(self):
        records=VECTORS['applied']['records']
        for name in COPY:
            for r in records:
                if r[0]=='ROW' and r[1]==name: self.insert(name,r[3])
        v=VECTORS['begin']; event=v['event']
        stamp=next(r[3][10] for r in records if r[:2]==['ROW','operation_registry'])
        body=replay._append_event(self.sql,BINDING,ACCOUNTS,op=event['operation_id'],work=event['work'],
                                   key=event['command_key'],seq=1,plan_text=fmt._bytes(v['plan']).decode(),
                                   before=v['body']['before'],after=v['body']['after'],stamp=stamp)
        self.assertEqual(body,v['body'])
        from logistics_core.operation_store import _canonical
        self.con.execute('UPDATE workflow_runtime_scope SET last_effect_json=? WHERE singleton=1',(_canonical(ANCHORS['applied']['anchor']),))

    def test_empty(self):
        self.assertEqual(self.validate()[0][2],VECTORS['initial']['content_sha256'])
        self.assertIsNone(self.validate('CMD_ABSENT')[1])

    def test_golden_writer_and_logical_history(self):
        self.golden(); physical,found=self.validate('CMD_BEGIN')
        self.assertEqual(physical[2],VECTORS['applied']['content_sha256'])
        self.assertEqual(found[1],VECTORS['begin']['body'])
        self.assertEqual(self.con.execute('SELECT result_json FROM operation_registry').fetchone()[0].encode().hex(),VECTORS['begin']['event_bytes_hex'])

    def test_unrecorded_current_row(self):
        self.golden(); self.con.execute("UPDATE work_executions SET state='FAILED'")
        with self.assertRaises(BoundaryError): self.validate()

    def test_account_allowlist(self):
        self.golden()
        with self.assertRaises(BoundaryError): self.validate(accounts=('NV02',))

    def test_missing_dispatch(self):
        self.golden(); self.con.execute('DELETE FROM workflow_dispatches')
        with self.assertRaisesRegex(BoundaryError,'DISPATCH_EVIDENCE_MISSING'): self.validate()

    def test_semantic_audit_mismatch(self):
        self.golden(); reg,aud=replay._read_records(self.sql)
        corrupt=list(aud[0]);corrupt[5]=corrupt[6]
        with self.assertRaisesRegex(BoundaryError,'AUDIT_MISMATCH'):
            list(replay._logical_records(reg,[tuple(corrupt)],BINDING,ACCOUNTS))

    def test_wrong_before_with_rehashed_event(self):
        self.golden(); reg,aud=replay._read_records(self.sql)
        row=list(reg[0]); event=fmt._event(row[11]);event['changes']=[dict(table='orders',key=['NV01','X'],before=['NV01','X'],after=None)]
        row[11]=fmt._bytes(event).decode();row[12]=fmt._hash(event)
        with self.assertRaisesRegex(BoundaryError,'BEFORE_MISMATCH'):
            list(replay._logical_records([tuple(row)],aud,BINDING,ACCOUNTS))

    def test_missing_audit(self):
        self.golden(); reg,_=replay._read_records(self.sql)
        with self.assertRaises(BoundaryError): list(replay._logical_records(reg,[],BINDING,ACCOUNTS))

    def test_logical_hash_rejects_rehashed_event(self):
        self.golden(); reg,aud=replay._read_records(self.sql)
        row=list(reg[0]); event=fmt._event(row[11]);event['logical_result_sha256']='0'*64
        row[11]=fmt._bytes(event).decode();row[12]=fmt._hash(event)
        with self.assertRaisesRegex(BoundaryError,'LOGICAL_DIGEST_MISMATCH'):
            list(replay._logical_records([tuple(row)],aud,BINDING,ACCOUNTS))

    def test_plan_cannot_claim_another_account(self):
        self.golden();reg,aud=replay._read_records(self.sql)
        row=list(reg[0]);plan=json.loads(row[6]);plan['args']['account']='NV02'
        row[6]=fmt._bytes(plan).decode();row[7]=fmt._hash(plan)
        event=fmt._event(row[11]);event['plan_sha256']=row[7]
        row[11]=fmt._bytes(event).decode();row[12]=fmt._hash(event)
        with self.assertRaises(BoundaryError):list(replay._logical_records([tuple(row)],aud,BINDING,ACCOUNTS))

    def test_reserved_and_strict(self):
        self.golden(); self.con.execute("INSERT INTO workflow_dispatches VALUES('CMD_PENDING','NV02',?,'synthetic','RESERVED',NULL)",('f'*64,))
        self.assertEqual(self.validate()[0][3][1],1)
        with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_DISPATCH'):
            replay._full_replay(self.sql,BINDING,ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=False)
        with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_WORKFLOW'):
            replay._full_replay(self.sql,BINDING,ACCOUNTS,allow_unresolved_workflow=False,allow_unresolved_refs=True)

    def test_legacy_multi_account_logical_equivalence(self):
        fixture=legacy.ManagedOrderTests('test_normal_query_freeze_complete_and_replay')
        self.addCleanup(fixture.doCleanups); fixture.setUp()
        with fixture.create() as r:
            _,e=fixture.begin(r); fixture.good(fixture.query(r,e,(obs('A'),)))
            w2,e2=fixture.begin(r,account='NV02',key='CMD_B2')
            b=obs('B',account='NV02'); c=obs('C',account='NV02')
            partial=fixture.good(fixture.query(r,e2,(b,),expected=('B','C'),key='CMD_Q2'))
            self.assertEqual(partial['after']['work'][0][6],'PARTIAL')
            resumed=fixture.good(r.execute('resume','CMD_R2',w2));e2=resumed['after']['attempts'][-1][0]
            fixture.good(r.execute('pause','CMD_PA2',e2,'EVIDENCE_FAILED',failed=True))
            resumed=fixture.good(r.execute('resume','CMD_R3',w2));e2=resumed['after']['attempts'][-1][0]
            fixture.good(fixture.query(r,e2,(b,c),key='CMD_Q3'))
            work,close=fixture.begin(r,WorkKind.F,key='CMD_CB')
            target=fixture.target(r,'A');fixture.good(r.execute('freeze','CMD_FR',close,(target,),'EVIDENCE_FREEZE'))
            fixture.good(fixture.finish(r,work,close,((target,3),)))
            def capture(sql):
                reg,aud=replay._read_records(sql)
                return ({name:sql.execute('SELECT * FROM '+name)[0] for name in COPY},reg,aud,_collect(sql,fixture.config))
            data,reg,aud,refs=fixture.good(r._store._db._run(capture,read_only=True))
            r.cleanup()
        for name in COPY:
            for row in data[name]: self.insert(name,row)
        by_op={r[0]:r for r in reg}
        for audit in aud:
            row=by_op[audit[1]]; body=json.loads(row[11])
            actual=replay._append_event(self.sql,BINDING,ACCOUNTS,op=row[0],work=row[1],key=row[2],seq=row[3],plan_text=row[6],before=body['before'],after=body['after'],stamp=row[10])
            self.assertEqual(actual,body)
            # Fixture transfer only; production APPLY writes the anchor via expected SQL.
            from logistics_core.operation_store import _canonical
            ref=dict(key=row[2],action=json.loads(row[6])['action'],scope=row[1].split('-')[0],intent_sha256=row[7],operation_id=row[0],logical_result_sha256=fmt._hash(body))
            self.con.execute('UPDATE workflow_runtime_scope SET last_effect_json=? WHERE singleton=1',(_canonical(dict(terminal='APPLIED',terminal_reference=ref)),))
        for row in reg:
            self.assertEqual(self.validate(row[2])[1],(row[6],json.loads(row[11])))
        actual_reg,actual_aud=replay._read_records(self.sql)
        self.assertEqual(_collect(self.sql,fixture.config,logical_records=replay._logical_records(actual_reg,actual_aud,BINDING,ACCOUNTS)),refs)
        # Bind only the isolated test master to the already-fixed synthetic pair;
        # reuse the existing full authority and historical packing verifier.
        fixture.good(fixture.master.register_item(item_name='SYN LATER',base_unit='팩',manufacturer_box_qty=2,**fixture.args()))
        master_binding=_Binding('MASTER',BINDING.pair_id,BINDING.descriptor_sha256,fixture.master._identity,3)
        fixture.good(fixture.master._db._run(lambda sql:_install_binding(sql,master_binding)))
        fixture.master._persistent_binding=master_binding
        proof=fixture.good(fixture.master._db._run(lambda sql:_verify_master_history(self.sql,fixture.config,fixture.master,sql,ops_binding=BINDING,accounts=ACCOUNTS),read_only=True))
        self.assertGreater(proof.revision,max(refs))
        wrong=_OpsBindingV2('4'*32,BINDING.descriptor_sha256,BINDING.logical_identity)
        mismatch=fixture.master._db._run(lambda sql:_verify_master_history(self.sql,fixture.config,fixture.master,sql,ops_binding=wrong,accounts=ACCOUNTS),read_only=True)
        self.assertFalse(mismatch.ok)
        self.assertEqual(mismatch.error,'PERSISTENT_HISTORICAL_MASTER_MISMATCH')
        print('R4B synthetic logical comparison:',len(reg),'events;',
              sum(len(r[11]) for r in reg),'V1 registry result bytes;',
              sum(len(r[11]) for r in actual_reg),'V2 registry result bytes')
        self.assertTrue(any(fmt._event(row[11])['changes'] for row in actual_reg))
        self.assertTrue(any(c['before'] is not None and c['after'] is not None for row in actual_reg for c in fmt._event(row[11])['changes']))
        self.assertLess(sum(len(r[11]) for r in actual_reg),sum(len(r[11]) for r in reg))
        # Actual SQL tamper outside immutable ledger must be detected.
        self.con.execute("UPDATE shipment_items SET quantity=999 WHERE account='NV02'")
        with self.assertRaises(BoundaryError): self.validate('CMD_BEGIN')

if __name__=='__main__': unittest.main()
