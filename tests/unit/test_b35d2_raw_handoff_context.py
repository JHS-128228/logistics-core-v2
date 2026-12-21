"""Existing managed Q raw handoff and context-aware provider. Synthetic only."""
from dataclasses import replace
from datetime import timedelta
import hashlib
import json
import shutil
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core import order_workflow as flow
from logistics_core._day_start_capture import _query_scope_v2
from logistics_core.identifiers import WorkKind
import test_b35d_managed_raw_context as base
BODY=base.BODY
import test_data04_b3_capture_v2 as cap
import test_data04_b3_schema6_managed_integration as fixture

class RawHandoffContext(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    lines=fixture.ManagedSchema6Tests.lines
    query=fixture.ManagedSchema6Tests.query
    begin=base.ManagedRawAndContext.begin
    raw=base.ManagedRawAndContext.raw
    context=base.ManagedRawAndContext.context
    make=base.ManagedRawAndContext.make

    def fail(self,r,c):
        w,e=self.begin(r,c)
        stored=self.raw(r,e)
        self.good(r.execute('pause','CMD_FAILED_Q',e,'EVIDENCE_SYN',failed=True))
        return w,stored

    def provider(self,c,groups,received):
        class Provider:
            def __call__(self,*args): raise AssertionError('legacy provider used')
            def acquire_with_context(self,account,day,context):
                received.append((account,day,context));return c,groups
        return Provider()

    def test_actual_day_start_raw_failed_q_and_context_auto_handoff(self):
        c,groups,p,q=self.make(); seen=[]; day=fixture.DAY+timedelta(days=1)
        new=replace(c,acquired_at=c.acquired_at+timedelta(days=1),capture_id='SYN-NEXT',known_items=c.expected_items)
        with pr._open_workflow(self.ref) as r:
            old,stored=self.fail(r,c); original=self.good(r.history('CMD_RAW_Q'))
            ctx=self.context(r);self.assertEqual(ctx.required_scopes,(p.scope,q.scope))
        with pr._open_workflow(self.ref) as r:
            result=r.day_start('CP01',day,self.provider(new,groups,seen),as_of=new.acquired_at+timedelta(minutes=1))
            self.assertEqual(seen,[('CP01',day,ctx)])
            self.assertEqual(result.status,'OPENED'); self.assertNotIn(old,result.pending_works)
            self.assertEqual(self.good(r.history('CMD_RAW_Q')),original)
            self.assertEqual((r._runtime._artifacts.root.path/stored['ref']).read_bytes(),BODY)
            view=self.good(r.order_view('CP01')); self.assertEqual(len(view['shipments']),2)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),view)
            self.assertEqual(self.context(r).required_scopes,())
            def never(*args):raise AssertionError('unnecessary reacquisition')
            result=r.day_start('CP01',day,never,as_of=new.acquired_at+timedelta(minutes=2))
            self.assertNotIn(old,result.pending_works)
        handle=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,handle.path)
        manifest=backup._verify_capture(handle)
        self.assertEqual(len(manifest['artifacts']),1)
        self.assertEqual(manifest['artifacts'][0]['sha256'],hashlib.sha256(BODY).hexdigest())

    def test_narrow_success_keeps_old_raw_q_but_allows_independent_shipment(self):
        c,groups,p,q=self.make();a,b,g,h=self.lines();day=fixture.DAY+timedelta(days=1);seen=[]
        new=replace(cap.build((p,),(cap.result(p,(cap.page(a,b),)),),(a,b),('A','B')),acquired_at=c.acquired_at+timedelta(days=1),capture_id='SYN-NARROW')
        with pr._open_workflow(self.ref) as r:
            old,stored=self.fail(r,c)
            result=r.day_start('CP01',day,self.provider(new,groups,seen),as_of=new.acquired_at+timedelta(minutes=1))
            self.assertIn(old,result.pending_works); self.assertEqual(seen[0][2].required_scopes,(p.scope,q.scope))
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(v['query_read_context'].required_scopes,(q.scope,))
            self.assertNotIn(old,v['raw_handoff_eligible'])
            e=v['history'][-1];t=flow._target('CP01','E')
            start=self.good(r.execute('start_close','CMD_P','CP01',day,WorkKind.P,(t,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_PE',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',start['work'],1,t,1,'000000000003'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrences':[list(b.occurrence)]}},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'OPEN')
            self.assertEqual((r._runtime._artifacts.root.path/stored['ref']).read_bytes(),BODY)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.context(r).required_scopes,(q.scope,))

    def test_raw_handoff_marker_and_unstored_or_undeclared_rejected(self):
        c,groups,p,q=self.make();day=fixture.DAY+timedelta(days=1)
        new=replace(c,acquired_at=c.acquired_at+timedelta(days=1),capture_id='SYN-NEXT')
        with pr._open_workflow(self.ref) as r:
            old,stored=self.fail(r,c)
            started=self.good(r.execute('begin','CMD_NEXT','CP01',day,WorkKind.Q));e2=started['after']['attempts'][0][0]
            self.query(r,'CMD_NEXT_DONE',e2,new,groups,('p1','p2'))
            domain=json.loads(json.dumps(self.good(r.order_view('CP01'))));v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            # Construct exact helper inputs from the actual verified read view.
            works=list(v['pending_works'])
            works.extend([self.good(r.history('CMD_NEXT_DONE'))['after']['work'][0]])
            raw=[[stored.get('execution',old+'-E001'),'REQ_RAW','TRY_ONE',1,1,'SYN','STORED']]
            # The stored row execution identifier is the actual old attempt.
            raw[0][0]=next(a[0] for a in v['attempts'] if a[1]==old)
            args=(domain,old,v['history'],works,raw)
            starts={raw[0][0]:_query_scope_v2(c)}
            self.assertTrue(flow._schema6_prior_query_handoff_eligible(*args,starts=starts,raw_contract=3))
            self.assertFalse(flow._schema6_prior_query_handoff_eligible(*args,starts=starts))
            self.assertFalse(flow._schema6_prior_query_handoff_eligible(*args,starts={},raw_contract=3))
            raw[0][6]='PENDING'
            self.assertFalse(flow._schema6_prior_query_handoff_eligible(*args,starts=starts,raw_contract=3))

    def test_late_acquisition_uses_separate_verification_clock(self):
        c,groups,_,_=self.make();seen=[];calls=[]
        start=c.acquired_at-timedelta(minutes=1)
        verified=c.acquired_at+timedelta(seconds=2)
        def clock():
            self.assertEqual(len(seen),1);calls.append(verified);return verified
        with pr._open_workflow(self.ref) as r:
            result=r.day_start('CP01',fixture.DAY,self.provider(c,groups,seen),as_of=start,verification_clock=clock)
            self.assertEqual(result.status,'OPENED');self.assertEqual(calls,[verified])
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(len(v['history']),1)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(len(self.good(r.order_view('CP01'))['shipments']),2)

    def test_clock_reversal_cross_day_and_future_capture_no_application(self):
        c,groups,_,_=self.make();start=c.acquired_at-timedelta(minutes=1)
        with pr._open_workflow(self.ref) as r:
            for sample,reason in ((start-timedelta(seconds=1),'DAY_START_VERIFICATION_CLOCK_REVERSED'),
                                  (start+timedelta(days=1),'DAY_START_ACQUISITION_DAY_CHANGED')):
                result=r.day_start('CP01',fixture.DAY,self.provider(c,groups,[]),as_of=start,verification_clock=lambda:sample)
                self.assertEqual((result.status,result.reason),('DEFERRED',reason))
            with self.assertRaisesRegex(ValueError,'CAPTURE_DAY_OR_ACCOUNT_MISMATCH'):
                r.day_start('CP01',fixture.DAY,self.provider(c,groups,[]),as_of=start,verification_clock=lambda:start)
            self.assertEqual(self.good(r.order_view('CP01'))['order_coverage'],[])
            self.assertEqual(self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))['pending_works'],[])

class HandoffPlanCompatibility(unittest.TestCase):
    def test_versioned_handoff_contracts_not_interchangeable(self):
        from logistics_core._ledger_replay import _validate_plan_fields
        for schema,marker in ((5,2),(6,3)):
            args={'work':'SYNTHETIC','successor_command':'CMD_SYNTHETIC','handoff_contract':marker}
            plan={'action':'HANDOFF_QUERY_SCOPE','args':args}
            _validate_plan_fields(plan,2,new=True,business_schema_version=schema)
            for invalid in (5 if schema==6 else 6,4):
                with self.assertRaisesRegex(Exception,'QUERY_HANDOFF_SCHEMA5_REQUIRED' if invalid==4 else 'INVALID_HANDOFF_CONTRACT'):
                    _validate_plan_fields(plan,2,new=True,business_schema_version=invalid)
            with self.assertRaisesRegex(Exception,'INVALID_HANDOFF_CONTRACT'):
                _validate_plan_fields({'action':'HANDOFF_QUERY_SCOPE','args':{**args,'handoff_contract':True}},2,new=True,business_schema_version=schema)

if __name__=='__main__':unittest.main()
