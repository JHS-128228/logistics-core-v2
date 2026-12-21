"""Existing reserve/apply/nonapply callbacks on a disposable schema6 file.
Not an owner/lease/fence test. No private candidate ledger appends in this driver.
"""
from dataclasses import asdict
from datetime import date
import json
import unittest
from logistics_core import _ledger_transaction as tx, _ledger_replay as replay, _ledger_v2 as fmt, order_workflow as flow
from logistics_core._ledger_mutation import _inventory
from logistics_core.database import DisposableDatabase, DbState
from logistics_core.identifiers import WorkKind, make_session_code
from logistics_core.operation_store import _canonical
from logistics_core._db_boundary import BoundaryError
import test_data04_b3_schema6_query_ledger as q
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_capture_v2 as cap
B=rows.B
DAY=date(2026,12,11)

class TransactionTests(unittest.TestCase):
    args=q.QueryLedgerTests.args; good=q.QueryLedgerTests.good
    line=q.QueryLedgerTests.line; group=q.QueryLedgerTests.group; root=q.QueryLedgerTests.root
    def setUp(self):
        q.QueryLedgerTests.setUp(self)
        self.db=DisposableDatabase(); self.addCleanup(self.db.cleanup)
        self.good(self.db._run(lambda s:fmt._initialize_empty(s,B)))
        self.prior=self.good(self.db._run(lambda s:_inventory(s,B),read_only=True)); self.key=0

    def command(self,action,args,transition,*,fail=False):
        self.key+=1; key=f'CMD_TX{self.key}'; text=_canonical(dict(action=action,args=args)); account='CP01'
        self.prior,expected=self.good(self.db._run(lambda s:tx._reserve(s,B,q.ACCOUNTS,self.prior,key=key,account=account,plan_text=text,stamp='synthetic')))
        result=self.db._run(lambda s:tx._apply(s,B,q.ACCOUNTS,self.prior,key=key,plan_text=text,transition=transition,stamp='synthetic'))
        if fail:
            self.assertFalse(result.ok,result)
            self.assertTrue(result.nonapply_confirmed,result)
            self.assertEqual(self.good(self.db._run(lambda s:_inventory(s,B),read_only=True)),self.prior)
            failure=_canonical(dict(state='NOT_APPLIED',nonapply_confirmed=True,failure_stage='WORK',error=result.error,sqlite_code=result.sqlite_code))
            self.prior,_=self.good(self.db._run(lambda s:tx._nonapply(s,B,q.ACCOUNTS,self.prior,key=key,plan_text=text,failure_code=failure)))
            return result
        body,self.prior,expected=self.good(result)
        self.assertEqual(self.good(self.db._run(lambda s:fmt._physical_snapshot(s,B),read_only=True)),expected)
        self.assertEqual(self.good(self.db._run(lambda s:replay._full_replay(s,B,q.ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True,_schema6_transaction=True,key=key),read_only=True)),(expected,(text,body)))
        return body

    def begin(self):
        return self.command('BEGIN',dict(account='CP01',day=DAY.isoformat(),kind='Q',continuity_contract=3),lambda s:self.store._begin_transition(s,'CP01',DAY.isoformat(),WorkKind.Q,make_session_code('CP01',DAY),continuity=True,schema_version=6))['after']['attempts'][-1][0]

    def finish(self,e,c,groups,*,selected=('p1',),position=0,fail=False):
        batch=c.batch_for(selected,position)
        args=dict(execution=e,evidence='EVIDENCE_SYN',observed_count=len(batch['observations']),batch=batch,config=self.config.intent,capture_v2=json.loads(c.canonical),capture_sha256=c.sha256,groups=[asdict(g) for g in groups])
        def transition(s):
            w,b,_=self.store._finish_schema6_query_candidate(s,self.config,e,'EVIDENCE_SYN',c,batch,groups,binding=B,prior_executions=tuple(flow._coverage_order(s,'CP01')))
            if fail: raise BoundaryError('SYNTHETIC_WORK_FAILURE')
            return w,b
        return self.command('FINISH_QUERY_CYCLE',args,transition,fail=fail)

    def start(self,e,kind,keys):
        targets=tuple(sorted(flow._target('CP01',k) for k in keys))
        args=dict(account='CP01',day=DAY.isoformat(),kind=kind.value,targets=list(targets),coverage_execution=e,evidence='EVIDENCE_SYN',config=self.config.intent,continuity_contract=3,grouped_close_contract=1)
        return self.command('START_CLOSE',args,lambda s:self.store._start_schema6_close_transition(s,self.config,'CP01',DAY,kind,targets,e,'EVIDENCE_SYN',binding=B,prefix=tuple(flow._coverage_order(s,'CP01'))))

    def complete(self,body,e,groups,*,fail=False):
        w=body['work']; execution=body['after']['attempts'][-1][0]
        boxes=tuple(flow.MockBox('CP01',w,1,flow._target('CP01',k),i,n) for k,nums,lines in groups for i,n in enumerate(nums,1))
        # Expected observation references come from independent fixture inputs,
        # not from the result of the implementation under test.
        resolutions={flow._target('CP01',k):dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence) for o in sorted(lines,key=lambda o:o.item_key)]) for k,nums,lines in groups}
        args=dict(execution=execution,evidence='EVIDENCE_CLOSE',mock_boxes=flow.box_payload(self.config,boxes,'CP01',w),resolutions=resolutions,coverage_execution=e,config=self.config.intent,grouped_close_contract=1)
        def transition(s):
            work,before,actual=self.store._finish_schema6_close_transition(s,self.config,execution,'EVIDENCE_CLOSE',boxes,e,binding=B,prefix=tuple(flow._coverage_order(s,'CP01')))
            self.assertEqual(_canonical(actual),_canonical(args))
            if fail: raise BoundaryError('SYNTHETIC_WORK_FAILURE')
            return work,before
        return self.command('FINISH_CLOSE_CYCLE',args,transition,fail=fail)

    def resume(self,w,kind):
        args=dict(work=w,continuity_contract=3,**({'grouped_close_contract':1} if kind!='Q' else {}))
        return self.command('RESUME',args,lambda s:self.store._resume_transition(s,w,args,schema_version=6))

    def test_actual_reserve_apply_q_p_f(self):
        e=self.begin(); a,b,c=self.line('A',4),self.line('B',4),self.line('C',order_key='02')
        self.finish(e,self.root((a,b,c)),(self.group('D','A','B'),self.group('E','C',order_key='02')))
        p=self.complete(self.start(e,WorkKind.P,('D',)),e,(('D',('9999999999','000000000010'),(a,b)),))
        self.assertEqual(p['after']['session'][0][3],'OPEN')
        f=self.complete(self.start(e,WorkKind.F,('E',)),e,(('E',('000000000011',),(c,)),))
        self.assertEqual(f['after']['session'][0][3],'CLOSED'); self.assertEqual(len(self.prior['mock_box_tracking']),3)
        self.assertEqual(len(self.prior['operation_registry']),6); self.assertEqual(len(self.prior['workflow_dispatches']),6)
        self.assertEqual(self.prior['shipments'][('CP01',flow._target('CP01','D'))][9],'9999999999')
        blocked=self.db._run(lambda s:replay._full_replay(s,B,q.ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True),read_only=True)
        self.assertFalse(blocked.ok); self.assertEqual(blocked.error,'DELTA_V2_REPLAY_BINDING_UNSUPPORTED')

    def test_query_failure_rollback_nonapply_and_retry(self):
        e=self.begin(); a=self.line('A'); c=self.root((a,)); g=(self.group('D','A'),)
        self.finish(e,c,g,fail=True)
        self.assertEqual(len(self.prior['order_coverage']),0); self.assertEqual(len(self.prior['shipments']),0)
        self.finish(e,c,g); self.assertEqual(len(self.prior['order_coverage']),1)
        self.assertEqual(len(self.prior['operation_registry']),2); self.assertEqual(len(self.prior['workflow_dispatches']),3)

    def test_partial_run_resume_and_rollback(self):
        e=self.begin(); a,b=self.line('A'),self.line('B',order_key='02')
        self.finish(e,self.root((a,b)),(self.group('D','A'),self.group('E','B',order_key='02')))
        f=self.start(e,WorkKind.F,('D','E')); self.complete(f,e,(('D',('000000000001',),(a,)),),fail=True)
        self.assertFalse(self.prior['mock_box_tracking']); partial=self.complete(f,e,(('D',('000000000001',),(a,)),))
        self.assertEqual(partial['after']['run'][0][3],'IN_PROGRESS')
        r=self.resume(f['work'],'F'); final=self.complete(r,e,(('E',('000000000002',),(b,)),))
        self.assertEqual(final['after']['session'][0][3],'CLOSED'); self.assertEqual(len(self.prior['mock_box_tracking']),2)

    def test_partial_query_resume(self):
        e=self.begin(); a,b=self.line('A'),self.line('B',order_key='02')
        p,r=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        c=self.root((a,b),parts=(p,r),results=(cap.result(p,(cap.page(a),)),cap.result(r,(cap.page(b),))))
        part=self.finish(e,c,(self.group('D','A'),)); self.assertEqual(part['after']['work'][0][6],'PARTIAL')
        r=self.resume(part['work'],'Q'); e2=r['after']['attempts'][-1][0]
        full=self.finish(e2,c,(self.group('E','B',order_key='02'),),selected=('p2',))
        self.assertEqual(full['after']['work'][0][6],'SUCCEEDED');self.assertEqual(len(self.prior['shipments']),2)

    def strict_refs(self):
        return self.good(self.db._run(lambda s:replay._full_replay(s,B,q.ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True,_schema6_transaction=True,_master_config=self.config),read_only=True))[2]

    def verify_refs(self,refs):
        from logistics_core import _persistent_history as hist
        return self.master._db._run(lambda s:hist._verify_references(self.master,s,refs,self.config,binding=None),read_only=True)

    def test_history_missing_mapping_after_registration(self):
        e=self.begin(); a=self.line('A',code='SYN-MISSING'); self.finish(e,self.root((a,)),(self.group('D','A'),))
        self.assertEqual(self.prior['shipments'][('CP01',flow._target('CP01','D'))][4],'HELD')
        refs=self.strict_refs(); old=next(iter(refs)); self.good(self.verify_refs(refs))
        self.good(self.master.register_product(product_name='SYN NEW',code='SYN-MISSING',components=((self.item,1),),**self.args()))
        current=self.good(self.verify_refs(refs)).revision; self.assertGreater(current,old)
        reference=next(x for x in refs[old] if type(x) is tuple and x[0]=='SCHEMA6_QUERY')
        body=json.loads(reference[2]); coverage=body['after']['order_domain']['order_coverage'][0]
        detail=json.loads(coverage[7]); detail['master']['revision_id']=current; coverage[7]=_canonical(detail)
        forged=(reference[0],reference[1],_canonical(body),reference[3])
        r=self.verify_refs({current:{forged}}); self.assertFalse(r.ok,r); self.assertEqual(r.error,'SCHEMA6_HISTORICAL_QUERY_MISMATCH')

    def test_history_empty_query_has_actual_revision(self):
        e=self.begin(); self.finish(e,self.root(),())
        refs=self.strict_refs(); self.assertEqual(len(refs),1); self.good(self.verify_refs(refs))
        rev,entries=next(iter(refs.items())); self.assertEqual(len(entries),1)
        self.assertEqual(next(iter(entries))[0],'SCHEMA6_QUERY')
        self.assertFalse(self.verify_refs({rev+100:entries}).ok)

    def test_history_multiple_queries_and_partial_resume(self):
        self.test_partial_query_resume()
        refs=self.strict_refs(); self.good(self.verify_refs(refs))
        entries=[x for xs in refs.values() for x in xs if type(x) is tuple and x[0]=='SCHEMA6_QUERY']
        self.assertEqual(sorted(len(json.loads(x[3])) for x in entries),[0,1])

    def test_history_missing_query_master_reference_rejected(self):
        from logistics_core import _persistent_history as hist
        e=self.begin(); self.finish(e,self.root(),()); refs=self.strict_refs()
        reference=next(iter(next(iter(refs.values())))); body=json.loads(reference[2]); row=body['after']['order_domain']['order_coverage'][0]
        detail=json.loads(row[7]); del detail['master']; row[7]=_canonical(detail)
        with self.assertRaisesRegex(BoundaryError,'SCHEMA6_QUERY_MASTER_REFERENCE_MISSING'):
            hist._ReferenceCollector(self.config,schema_version=6,require_query_semantics=True).add(reference[1],_canonical(body))
