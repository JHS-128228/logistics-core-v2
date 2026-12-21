"""D5-B managed synthetic integration, including actual ProductMaster reads."""
from datetime import date
from dataclasses import replace
from unittest.mock import patch
import unittest
import sqlite3
import json

from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql, DbState
from logistics_core.identifiers import WorkKind
from logistics_core.product_master import SyntheticProductMaster, ProductMasterRepository, ManagementEdit
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox, OrderConfig
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.workflow_recovery import _validate_history
from test_order_resolution import obs, newer

DAY=date(2026,12,3)


class ManagedOrderTests(unittest.TestCase):
    def setUp(self):
        self.master=SyntheticProductMaster()
        self.assertTrue(self.master.initialize().ok)
        self.addCleanup(self.master.cleanup)
        self.n=0
        self.item=self.good(self.master.register_item(item_name='SYN ITEM',base_unit='팩',manufacturer_box_qty=4,**self.args())).entity_id
        for code,qty in (('SYN-ONE',1),('SYN-TWO',2)):
            self.good(self.master.register_product(product_name='SYN SALE',code=code,components=((self.item,qty),),**self.args()))
        contract=self.good(self.master.register_contract(carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('S',600),('C',1200),('E',1600)),**self.args())).entity_id
        self.config=OrderConfig(self.master.repository(),contract,PlanningLimits(20,100,100))

    def args(self):
        self.n+=1;return dict(change_id=f'B-{self.n}',actor_ref='TEST',reason='SYNTHETIC')

    def good(self,r):
        self.assertTrue(r.ok,r);return r.value

    def create(self):
        return WorkflowRuntime.create(('NV01','NV02'),order_config=self.config)

    def begin(self,r,kind=WorkKind.Q,account='NV01',key='CMD_BEGIN'):
        b=self.good(r.execute('begin',key,account,DAY,kind))
        return b['work'],b['after']['attempts'][-1][0]

    def query(self,r,execution,observations,*,start=0,expected=None,key='CMD_QUERY'):
        batch=QueryBatch(start,start+1,tuple(o.item_key for o in observations) if expected is None else expected,observations)
        return r.execute('finish_query',key,execution,'EVIDENCE_QUERY',len(set(observations)),batch=batch)

    def state(self,r):
        from logistics_core.order_workflow import all_projection
        def read(sql):
            _validate_history(r._store,sql)
            return all_projection(sql)
        return self.good(r._store._db._run(read,read_only=True))

    def target(self,r,item,account='NV01'):
        return next(s[1] for s in self.state(r)['shipments'] if s[0]==account and s[2]==item)

    def finish(self,r,work,execution,targets,*,key='CMD_FINISH'):
        boxes=[]; index=0
        for target,count in targets:
            for i in range(1,count+1):
                index+=1
                boxes.append(MockBox('NV01',work,1,target,i,f'{index:010d}'))
        return r.execute('finish_close',key,execution,'EVIDENCE_MOCK',mock_boxes=tuple(boxes))

    def test_normal_query_freeze_complete_and_replay(self):
        a=obs('A'); b=obs('B',code='SYN-TWO',initial_quantity=1,remaining_quantity=1)
        with self.create() as r:
            _,e=self.begin(r)
            with patch.object(ProductMasterRepository,'read_codes',autospec=True,side_effect=ProductMasterRepository.read_codes) as read:
                result=self.good(self.query(r,e,(a,b)))
                self.assertEqual(read.call_count,1)
            self.assertEqual(result['after']['work'][0][6],'SUCCEEDED')
            d=self.state(r); self.assertEqual(len(d['orders']),1);self.assertEqual(len(d['order_items']),2)
            self.assertEqual(len(d['shipments']),2); self.assertEqual(len(d['shipment_items']),2)
            self.assertEqual(d['order_coverage'][0][4:6],(1,'SUCCESS'))
            again=self.query(r,e,(a,b));self.assertTrue(again.ok);self.assertTrue(again.existing)
            self.assertEqual(d,self.state(r))
            work,close=self.begin(r,WorkKind.F,key='CMD_CLOSE_BEGIN')
            ta,tb=self.target(r,'A'),self.target(r,'B')
            with patch.object(ProductMasterRepository,'read_codes',autospec=True,side_effect=ProductMasterRepository.read_codes) as read:
                self.good(r.execute('freeze','CMD_FREEZE',close,(ta,tb),'EVIDENCE_FREEZE'))
                self.assertEqual(read.call_count,1)
            f=self.finish(r,work,close,((ta,3),(tb,1)))
            self.good(f)
            d=self.state(r)
            self.assertEqual([s[3] for s in d['shipments']],['MOCK_COMPLETED']*2)
            self.assertEqual({s[2]:s[8] for s in d['shipments']},{'A':'0000000003','B':'0000000004'})
            self.assertEqual(len(d['mock_box_tracking']),4)
            self.assertEqual(f.value['after']['session'][0][3],'CLOSED')
            again=self.finish(r,work,close,((ta,3),(tb,1)));self.assertTrue(again.ok);self.assertTrue(again.existing)
            r.cleanup()

    def test_partial_coverage_resume_and_checkpoint(self):
        a=obs('A');b=obs('B')
        with self.create() as r:
            work,e=self.begin(r)
            p=self.good(self.query(r,e,(a,),expected=('A','B')))
            self.assertEqual(p['after']['work'][0][6],'PARTIAL')
            self.assertEqual(self.state(r)['order_coverage'][0][4:6],(0,'PARTIAL'))
            resumed=self.good(r.execute('resume','CMD_RESUME',work));e2=resumed['after']['attempts'][-1][0]
            wrong=self.query(r,e2,(b,),start=1,key='CMD_GAP');self.assertFalse(wrong.ok)
            self.assertEqual(wrong.error,'ORDER_CHECKPOINT_CONFLICT')
            wrong=self.query(r,e2,(b,),key='CMD_SCOPE');self.assertEqual(wrong.error,'ORDER_COVERAGE_SCOPE_CONFLICT')
            p=self.good(self.query(r,e2,(a,b),key='CMD_QUERY2'))
            self.assertEqual(p['after']['work'][0][6],'SUCCEEDED')
            data=self.state(r)
            self.assertEqual(len(data['order_observations']),2)
            self.assertEqual([x[4] for x in data['order_coverage']],[0,1]);r.cleanup()

    def test_occurrence_conflict_and_parent_binding(self):
        a=obs('A')
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(a,)))
            _,e=self.begin(r,key='CMD_Q2')
            data=self.state(r)
            conflict=self.query(r,e,(replace(a,code='SYN-TWO'),),start=1,key='CMD_CONFLICT')
            self.assertEqual(conflict.error,'ORDER_OCCURRENCE_CONFLICT');self.assertEqual(self.state(r),data)
            self.good(self.query(r,e,(newer(a,order_key='OTHER'),),start=1,key='CMD_PARENT'))
            data=self.state(r);self.assertEqual(data['orders'],[('NV01','01')]);self.assertEqual(data['shipments'][0][3],'HELD');self.assertEqual(data['shipment_items'][0][3],10)

    def test_atomic_coverage_failure_rolls_back_rows(self):
        with self.create() as r:
            _,e=self.begin(r);orig=_Sql.execute
            def execute(sql,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO order_coverage'): raise sqlite3.OperationalError('synthetic')
                return orig(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):
                failed=self.query(r,e,(obs(),))
            self.assertFalse(failed.ok);self.assertTrue(failed.nonapply_confirmed)
            self.assertTrue(all(not v for v in self.state(r).values()))
            self.good(self.query(r,e,(obs(),),key='CMD_REDO'));r.cleanup()

    def test_mock_match_mismatch_and_numeric_duplicates(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs(),)))
            work,close=self.begin(r,WorkKind.F,key='CMD_CLOSE_BEGIN');t=self.target(r,'001')
            self.good(r.execute('freeze','CMD_FREEZE',close,(t,),'EVIDENCE_FREEZE'))
            before=self.state(r)
            valid=tuple(MockBox('NV01',work,1,t,i,f'{i:010d}') for i in (1,2,3))
            for i,boxes in enumerate((valid[:2],(valid[0],valid[1],replace(valid[2],ordinal=4)),(valid[0],valid[1],replace(valid[2],scope_revision=2)),(valid[0],valid[1],replace(valid[2],tracking_number='000000000001')))):
                result=r.execute('finish_close',f'CMD_BAD{i}',close,'EVIDENCE_MOCK',mock_boxes=boxes)
                self.assertFalse(result.ok);self.assertEqual(self.state(r),before)
            self.good(r.execute('finish_close','CMD_OK',close,'EVIDENCE_MOCK',mock_boxes=valid));r.cleanup()

    def test_wrong_target_and_cross_account(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs(),)))
            _,e2=self.begin(r,account='NV02',key='CMD_OTHER')
            self.good(self.query(r,e2,(obs(account='NV02'),),key='CMD_OTHER_QUERY'))
            work,close=self.begin(r,WorkKind.P,key='CMD_CLOSE_BEGIN')
            target=self.target(r,'001','NV02')
            fail=r.execute('freeze','CMD_WRONG',close,(target,),'EVIDENCE_FREEZE');self.assertEqual(fail.error,'ORDER_NOT_FREEZABLE')
            self.assertEqual(len(self.state(r)['shipments']),2)
            self.good(r.execute('freeze','CMD_FREEZE',close,(self.target(r,'001'),),'EVIDENCE_FREEZE'))
            self.good(self.finish(r,work,close,((self.target(r,'001'),3),)));r.cleanup()

    def test_protected_run_and_revise_no_exclusion_bypass(self):
        a=obs()
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(a,)))
            work,close=self.begin(r,WorkKind.P,key='CMD_CLOSE_BEGIN');t=self.target(r,'001')
            self.good(r.execute('freeze','CMD_FREEZE',close,(t,),'EVIDENCE_FREEZE'))
            self.good(r.execute('pause','CMD_PAUSE',close,'EVIDENCE_PAUSE'))
            _,q=self.begin(r,key='CMD_Q2')
            self.good(self.query(r,q,(newer(a,status='CANCELLED',remaining_quantity=0),),start=1,key='CMD_CANCEL'))
            self.assertEqual(self.state(r)['shipments'][0][3],'FROZEN_HELD')
            # Incomplete query prevents resuming the Run; no unverified release.
            fail=r.execute('resume','CMD_RESUME_CLOSE',work);self.assertFalse(fail.ok)

    def test_empty_close_only_empty_verified_scope(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,()))
            _,close=self.begin(r,WorkKind.F,key='CMD_CLOSE_BEGIN')
            result=r.execute('finish_close','CMD_EMPTY',close,'EVIDENCE_EMPTY',empty=True,mock_boxes=())
            self.good(result);r.cleanup()

    def test_mock_scope_backup_reopen_and_legacy_bypass_blocked(self):
        with self.create() as r:
            receipt=r.receipt
            with self.assertRaises(BoundaryError):r.backup()
            with self.assertRaises(BoundaryError):
                with WorkflowRuntime.open(receipt):pass
            _,e=self.begin(r)
            with self.assertRaises(ValueError):r.execute('finish_query','CMD_BYPASS',e,'EVIDENCE_BYPASS',0)
            self.good(self.query(r,e,()))
            _,close=self.begin(r,WorkKind.F,key='CMD_CLOSE_BEGIN')
            with self.assertRaises(ValueError):r.execute('finish_close','CMD_BYPASS2',close,'EVIDENCE_BYPASS',empty=True)
            self.good(r.execute('finish_close','CMD_EMPTY',close,'EVIDENCE_EMPTY',empty=True,mock_boxes=()));r.cleanup()

    def test_projection_tamper_blocks_history_and_new_commands(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs(),)))
            self.good(r._store._db._run(lambda sql:sql.execute("UPDATE shipments SET reason='TAMPER'")))
            bad=r.history('CMD_QUERY');self.assertFalse(bad.ok);self.assertTrue(r._store._integrity_hold)
            with self.assertRaises(BoundaryError):r.execute('begin','CMD_BLOCKED','NV01',DAY,WorkKind.Q)

    def test_finalize_cannot_hide_unselected_open_order(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs('A'),obs('B'))))
            work,close=self.begin(r,WorkKind.F,key='CMD_CLOSE_BEGIN');t=self.target(r,'A')
            self.good(r.execute('freeze','CMD_FREEZE',close,(t,),'EVIDENCE_FREEZE'))
            fail=self.finish(r,work,close,((t,3),));self.assertEqual(fail.error,'ORDER_FINAL_UNRESOLVED')
            self.assertEqual(self.state(r)['mock_box_tracking'],[])

    def test_item_hold_does_not_block_other_partial_close(self):
        a=obs('A'); b=obs('B',code='UNREGISTERED')
        with self.create() as r:
            q,e=self.begin(r);p=self.good(self.query(r,e,(a,b)))
            self.assertEqual(p['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(p['after']['session'][0][3],'OPEN')
            data=self.good(r.order_view('NV01'))
            self.assertEqual({s[2]:s[3] for s in data['shipments']},{'A':'OPEN','B':'HELD'})
            self.assertEqual(data['order_coverage'][0][4:6],(1,'SUCCESS'))
            work,close=self.begin(r,WorkKind.P,key='CMD_PARTIAL');t=self.target(r,'A')
            self.good(r.execute('freeze','CMD_FREEZE',close,(t,),'EVIDENCE_FREEZE'))
            self.good(self.finish(r,work,close,((t,3),)))
            _,e=self.begin(r,key='CMD_QUERY2_BEGIN')
            self.good(self.query(r,e,(a,newer(b,code='SYN-ONE')),start=1,key='CMD_QUERY2'))
            self.assertEqual({s[2]:s[3] for s in self.good(r.order_view('NV01'))['shipments']},{'A':'MOCK_COMPLETED','B':'OPEN'})
            work,close=self.begin(r,WorkKind.F,key='CMD_FINAL');t=self.target(r,'B')
            self.good(r.execute('freeze','CMD_FREEZE2',close,(t,),'EVIDENCE_FREEZE'))
            duplicate=self.finish(r,work,close,((t,3),),key='CMD_DUPLICATE')
            self.assertEqual(duplicate.error,'MOCK_TRACKING_ALREADY_USED')
            boxes=tuple(MockBox('NV01',work,1,t,i,f'{i+3:010d}') for i in (1,2,3))
            self.good(r.execute('finish_close','CMD_FINISH2',close,'EVIDENCE_MOCK',mock_boxes=boxes));r.cleanup()

    def test_old_occurrence_does_not_clear_hold(self):
        a=obs()
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(a,)))
            q,e=self.begin(r,key='CMD_QUERY2')
            conflicting=replace(a,response_ref='CONFLICT',code='SYN-TWO')
            self.good(self.query(r,e,(conflicting,),start=1,key='CMD_CONFLICT'))
            self.assertEqual(self.state(r)['shipments'][0][3],'HELD')
            e=self.good(r.execute('resume','CMD_RESUME',q))['after']['attempts'][-1][0]
            self.good(self.query(r,e,(a,),start=1,key='CMD_OLD'))
            self.assertEqual(self.state(r)['shipments'][0][3],'HELD')
            e=self.good(r.execute('resume','CMD_RESUME2',q))['after']['attempts'][-1][0]
            self.good(self.query(r,e,(newer(a),),start=1,key='CMD_FRESH'))
            self.assertEqual(self.state(r)['shipments'][0][3],'OPEN');r.cleanup()

    def test_confirmed_quantity_cannot_be_rewritten_via_hold(self):
        a=obs()
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(a,)))
            q,e=self.begin(r,key='CMD_QUERY2')
            wrong=newer(a,initial_quantity=9,remaining_quantity=9)
            self.good(self.query(r,e,(wrong,),start=1,key='CMD_WRONG'))
            e=self.good(r.execute('resume','CMD_RESUME',q))['after']['attempts'][-1][0]
            self.good(self.query(r,e,(newer(wrong,response_ref='R3'),),start=1,key='CMD_WRONG2'))
            data=self.state(r);self.assertEqual(data['shipments'][0][3],'HELD');self.assertEqual(data['shipment_items'][0][3],10)

    def test_master_change_after_freeze_blocks_mock_close(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs(),)))
            work,close=self.begin(r,WorkKind.F,key='CMD_CLOSE_BEGIN');t=self.target(r,'001')
            self.good(r.execute('freeze','CMD_FREEZE',close,(t,),'EVIDENCE_FREEZE'))
            before=self.state(r)
            view=self.good(self.config.repository.read_management((('physical_items',(self.item,)),)))
            change=ManagementEdit('physical_items',(self.item,),view.rows[0].row_version,(('manufacturer_box_qty',2),))
            self.good(self.master.edit(origin=view.origin,edits=(change,),**self.args()))
            fail=self.finish(r,work,close,((t,3),));self.assertEqual(fail.error,'ORDER_FROZEN_MASTER_CHANGED');self.assertEqual(self.state(r),before)

    def test_revise_latches_hold_no_scope_release(self):
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs(),)))
            work,close=self.begin(r,WorkKind.P,key='CMD_CLOSE_BEGIN');t=self.target(r,'001')
            self.good(r.execute('freeze','CMD_FREEZE',close,(t,),'EVIDENCE_FREEZE'))
            self.good(r.execute('revise','CMD_HOLD',close,1,{t:'HELD'},'EVIDENCE_HOLD'))
            data=self.state(r);self.assertEqual(data['shipments'][0][3],'FROZEN_HELD');self.assertEqual(data['shipments'][0][7],2)
            for i,status in enumerate(('ELIGIBLE','EXCLUDED')):
                fail=r.execute('revise',f'CMD_RELEASE{i}',close,2,{t:status},'EVIDENCE_RELEASE');self.assertFalse(fail.ok)
                self.assertEqual(self.state(r),data)

    def test_commit_ack_loss_reconciles_existing_order_projection(self):
        with self.create() as r:
            _,e=self.begin(r);orig=_Sql.execute;flag={'audit':False,'injected':False}
            def execute(sql,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO audit_trail'):flag['audit']=True
                if statement=='COMMIT' and flag['audit'] and not flag['injected']:
                    flag['injected']=True;orig(sql,statement);raise OSError('synthetic ACK loss')
                return orig(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):result=self.query(r,e,(obs(),))
            self.assertTrue(result.ok,result);self.assertTrue(result.observation_only)
            self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(result.reconciliation.prior.state,DbState.UNKNOWN)
            self.assertEqual(len(self.state(r)['order_coverage']),1)
            self.assertTrue(self.query(r,e,(obs(),)).existing);r.cleanup()

    def test_failed_commit_has_no_order_projection(self):
        with self.create() as r:
            _,e=self.begin(r);orig=_Sql.execute;flag={'audit':False,'injected':False}
            def execute(sql,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO audit_trail'):flag['audit']=True
                if statement=='COMMIT' and flag['audit'] and not flag['injected']:
                    flag['injected']=True;raise OSError('synthetic before commit')
                return orig(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):result=self.query(r,e,(obs(),))
            self.assertEqual(result.state,DbState.NOT_APPLIED);self.assertTrue(result.nonapply_confirmed)
            self.assertTrue(all(not v for v in self.state(r).values()))
            self.assertEqual(self.query(r,e,(obs(),)).error,'DISPATCH_NOT_APPLIED_TERMINAL')
            self.good(self.query(r,e,(obs(),),key='CMD_NEW'));r.cleanup()

    def test_current_ledger_intent_matches_coverage(self):
        from logistics_core.operation_store import _canonical,_digest
        with self.create() as r:
            _,e=self.begin(r);self.good(self.query(r,e,(obs(),)))
            def corrupt(sql):
                row=sql.execute("SELECT plan_json FROM operation_registry WHERE step_key='CMD_QUERY'")[0][0][0]
                plan=json.loads(row);plan['args']['batch']['expected_items']=['OTHER'];text=_canonical(plan)
                sql.execute("UPDATE operation_registry SET plan_json=?,plan_sha256=? WHERE step_key='CMD_QUERY'",(text,_digest(text)))
                sql.execute("UPDATE workflow_dispatches SET plan_sha256=? WHERE command_key='CMD_QUERY'",(_digest(text),))
            self.good(r._store._db._run(corrupt))
            self.assertFalse(r.order_view('NV01').ok);self.assertTrue(r._store._integrity_hold)

    # D6-F01: explicitly inspect the disposable DB after a confirmed hold.
    # The diagnostic private SQL access is test-only, never an app entrypoint.
    def _raw_domain(self,r):
        from logistics_core.order_workflow import all_projection
        return self.good(r._store._db._run(all_projection,read_only=True))

    def _assert_integrity_rollback(self,r,result,before,key):
        self.assertFalse(result.ok,result)
        self.assertTrue(r._store._integrity_hold)
        self.assertEqual(self._raw_domain(r),before)
        self.assertEqual(self.good(r._store._db._run(lambda sql:sql.execute(
            'SELECT step_key FROM operation_registry WHERE step_key=?',(key,))[0],read_only=True)),[])
        with self.assertRaises(BoundaryError):r.order_view('NV01')
        with self.assertRaises(BoundaryError):r.cleanup()

    def test_d6_unexpected_schema_objects_block_before_command(self):
        for ddl in (
                "CREATE TRIGGER d6_same AFTER UPDATE ON shipments WHEN NEW.state='OPEN' BEGIN UPDATE shipments SET state='HELD',reason='TAMPER' WHERE account=NEW.account AND target=NEW.target; END",
                'CREATE VIEW d6_view AS SELECT * FROM shipments',
                'CREATE INDEX d6_index ON shipments(state)',
                'CREATE TABLE d6_table(x TEXT) STRICT'):
            with self.subTest(ddl=ddl),self.create() as r:
                _,e=self.begin(r)
                before=self._raw_domain(r)
                self.good(r._store._db._run(lambda sql:sql.execute(ddl)))
                result=self.query(r,e,(obs(),))
                self.assertEqual(result.error,'ORDER_DOMAIN_EVIDENCE_MISMATCH')
                self._assert_integrity_rollback(r,result,before,'CMD_QUERY')
                self.assertEqual(self.good(r._store._db._run(lambda sql:sql.execute(
                    "SELECT command_key FROM workflow_dispatches WHERE command_key='CMD_QUERY'")[0],read_only=True)),[])

    def test_d6_cross_account_trigger_rejected_before_begin(self):
        with self.create() as r:
            _,e=self.begin(r,account='NV02',key='CMD_NV02')
            self.good(self.query(r,e,(obs('B',account='NV02'),),key='CMD_NV02_Q'))
            before=self._raw_domain(r)
            self.good(r._store._db._run(lambda sql:sql.execute("""CREATE TRIGGER d6_cross
                AFTER INSERT ON shipments WHEN NEW.account='NV01'
                BEGIN UPDATE shipments SET state='HELD',reason='CROSS_ACCOUNT_TRIGGER' WHERE account='NV02'; END""")))
            result=r.execute('begin','CMD_NV01','NV01',DAY,WorkKind.Q)
            self._assert_integrity_rollback(r,result,before,'CMD_NV01')

    def test_d6_intended_delivery_values_checked_in_transaction(self):
        # Fault injection independent of the schema check. A valid-looking
        # plan with a different label also must not be accepted.
        for tamper in ('held','excluded','plan','quantity'):
            with self.subTest(tamper=tamper),self.create() as r:
                _,e=self.begin(r); before=self._raw_domain(r); orig=_Sql.execute
                seen=[]
                def execute(sql,statement,*args,**kwargs):
                    result=orig(sql,statement,*args,**kwargs)
                    if statement.startswith('UPDATE shipments SET state=?,reason=?,plan_json=?') and not seen:
                        seen.append(True)
                        if tamper=='held':
                            orig(sql,"UPDATE shipments SET state='HELD',reason='TAMPER'")
                        elif tamper=='excluded':
                            orig(sql,"UPDATE shipments SET state='EXCLUDED',reason='CANCELLED',plan_json=NULL")
                            orig(sql,'UPDATE shipment_items SET quantity=0')
                        elif tamper=='quantity':orig(sql,'UPDATE shipment_items SET quantity=1')
                        else:
                            p=json.loads(orig(sql,'SELECT plan_json FROM shipments')[0][0][0])
                            p['plan']['runs'][0]['checklist_name']='TAMPER'
                            from logistics_core.operation_store import _canonical
                            orig(sql,'UPDATE shipments SET plan_json=?',(_canonical(p),))
                    return result
                with patch.object(_Sql,'execute',execute):result=self.query(r,e,(obs(),))
                self.assertTrue(seen)
                self.assertTrue(result.nonapply_confirmed,result)
                self._assert_integrity_rollback(r,result,before,'CMD_QUERY')

    def test_d6_global_replay_rejects_cross_account_change_before_commit(self):
        with self.create() as r:
            _,e=self.begin(r,account='NV02',key='CMD_NV02')
            self.good(self.query(r,e,(obs('B',account='NV02'),),key='CMD_NV02_Q'))
            _,e=self.begin(r,key='CMD_NV01'); before=self._raw_domain(r); orig=_Sql.execute
            seen=[]
            def execute(sql,statement,*args,**kwargs):
                result=orig(sql,statement,*args,**kwargs)
                if statement.startswith('INSERT INTO shipments') and not seen:
                    seen.append(True)
                    orig(sql,"UPDATE shipments SET state='HELD',reason='CROSS_ACCOUNT_TAMPER' WHERE account='NV02'")
                return result
            with patch.object(_Sql,'execute',execute):result=self.query(r,e,(obs('A'),))
            self.assertTrue(seen)
            self.assertTrue(result.nonapply_confirmed,result)
            self._assert_integrity_rollback(r,result,before,'CMD_QUERY')

    def test_d6_coverage_bound_to_historical_delivery_state(self):
        # Change after apply_query's local exact postcondition has passed.
        # The ledger replay must still reject contradictory success evidence.
        from logistics_core import order_workflow
        for outcome in ('PLANNED','EXCLUDED'):
            with self.subTest(outcome=outcome),self.create() as r:
                _,e=self.begin(r);before=self._raw_domain(r);orig=order_workflow.apply_query
                a=obs() if outcome=='PLANNED' else obs(status='CANCELLED',claim='FULL_COMPLETED',remaining_quantity=0)
                def apply(sql,*args,**kwargs):
                    result=orig(sql,*args,**kwargs)
                    sql.execute("UPDATE shipments SET state='HELD',reason='TAMPER'")
                    return result
                with patch.object(order_workflow,'apply_query',apply):result=self.query(r,e,(a,))
                self.assertTrue(result.nonapply_confirmed,result)
                self._assert_integrity_rollback(r,result,before,'CMD_QUERY')

    def test_d6_schema_change_after_reservation_checked_in_write_transaction(self):
        with self.create() as r:
            _,e=self.begin(r); before=self._raw_domain(r); orig=_Sql.execute;seen=[]
            def execute(sql,statement,*args,**kwargs):
                result=orig(sql,statement,*args,**kwargs)
                if statement.startswith('INSERT INTO workflow_dispatches') and not seen:
                    seen.append(True)
                    orig(sql,'CREATE VIEW d6_after_reserve AS SELECT * FROM shipments')
                return result
            with patch.object(_Sql,'execute',execute):result=self.query(r,e,(obs(),))
            self.assertTrue(seen)
            self._assert_integrity_rollback(r,result,before,'CMD_QUERY')


    def test_d6_r3_exact_reason_and_plan_after_local_check(self):
        from logistics_core import order_workflow
        from logistics_core.operation_store import _canonical
        for variant in ('hold','checklist','invoice','freight'):
            with self.subTest(variant=variant),self.create() as r:
                _,e=self.begin(r);before=self._raw_domain(r);orig=order_workflow.apply_query
                def apply(sql,*args,**kwargs):
                    result=orig(sql,*args,**kwargs)
                    if variant=='hold':
                        sql.execute("UPDATE shipments SET reason='UNJUSTIFIED_HOLD'")
                    else:
                        body=json.loads(sql.execute('SELECT plan_json FROM shipments')[0][0][0])
                        run=body['plan']['runs'][0]
                        if variant=='freight':run['freight']['band_code']='E'
                        else:run[variant+'_name']='ALTERED'
                        sql.execute('UPDATE shipments SET plan_json=?',(_canonical(body),))
                    return result
                a=obs(code='UNKNOWN-SKU') if variant=='hold' else obs()
                with patch.object(order_workflow,'apply_query',apply):result=self.query(r,e,(a,))
                self.assertTrue(result.nonapply_confirmed,result)
                self._assert_integrity_rollback(r,result,before,'CMD_QUERY')

    def test_d6_r3_correlated_coverage_and_projection_change(self):
        # The persistent digest alone cannot defend against jointly altered
        # rows and coverage. The separate in-memory expectation must reject.
        from logistics_core import order_workflow
        from logistics_core.operation_store import _canonical
        with self.create() as r:
            _,e=self.begin(r);before=self._raw_domain(r);orig=order_workflow.apply_query
            def apply(sql,*args,**kwargs):
                result=orig(sql,*args,**kwargs)
                sql.execute("UPDATE shipments SET reason='UNJUSTIFIED_HOLD'")
                detail=json.loads(sql.execute('SELECT detail_json FROM order_coverage')[0][0][0])
                detail['delivery_digest']=order_workflow._delivery_digest(
                    sql.execute('SELECT * FROM shipments')[0],sql.execute('SELECT * FROM shipment_items')[0])
                sql.execute('UPDATE order_coverage SET detail_json=?',(_canonical(detail),))
                return result
            with patch.object(order_workflow,'apply_query',apply):result=self.query(r,e,(obs(code='UNKNOWN-SKU'),))
            self.assertTrue(result.nonapply_confirmed,result)
            self._assert_integrity_rollback(r,result,before,'CMD_QUERY')

    def test_d6_r3_final_check_runs_after_global_replay(self):
        from logistics_core import workflow_recovery
        with self.create() as r:
            _,e=self.begin(r);before=self._raw_domain(r);orig=workflow_recovery._validate_history
            seen=[]
            def validate(store,sql):
                orig(store,sql)
                if sql.execute("SELECT 1 FROM operation_registry WHERE step_key='CMD_QUERY'")[0] and not seen:
                    seen.append(True)
                    sql.execute("UPDATE shipments SET reason='LATE_CHANGE'")
            with patch.object(workflow_recovery,'_validate_history',validate):result=self.query(r,e,(obs(code='UNKNOWN-SKU'),))
            self.assertTrue(seen)
            self.assertTrue(result.nonapply_confirmed,result)
            self._assert_integrity_rollback(r,result,before,'CMD_QUERY')

    def test_d6_r3_historical_receipt_uses_its_own_plan(self):
        from copy import deepcopy
        from logistics_core.order_workflow import validate_transition
        from logistics_core.operation_store import _canonical
        with self.create() as r:
            _,e=self.begin(r);a=obs()
            receipt=self.good(self.query(r,e,(a,)))
            intent=json.loads(self.good(r._store._db._run(lambda sql:sql.execute(
                "SELECT plan_json FROM operation_registry WHERE step_key='CMD_QUERY'")[0][0][0],read_only=True)))
            validate_transition(intent,receipt['before'],receipt['after'],receipt['work'])
            altered=deepcopy(receipt['after']);sh=altered['order_domain']['shipments'][0]
            p=json.loads(sh[5]);p['plan']['runs'][0]['checklist_name']='ALTERED';sh[5]=_canonical(p)
            with self.assertRaises(ValueError):validate_transition(intent,receipt['before'],altered,receipt['work'])
            # Missing digest is not a compatibility bypass for an earlier
            # disposable receipt. No in-place migration is authorized.
            altered=deepcopy(receipt['after']);c=altered['order_domain']['order_coverage'][0]
            detail=json.loads(c[7]);del detail['delivery_digest'];c[7]=_canonical(detail)
            with self.assertRaises((KeyError,ValueError)):validate_transition(intent,receipt['before'],altered,receipt['work'])


if __name__=='__main__':unittest.main()
