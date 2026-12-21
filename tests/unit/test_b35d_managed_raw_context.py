"""R2 integration tranche: exact reader batch reuse and managed declared-Q raw.
All data synthetic, no network, no durable v3/real claim or handoff assertion.
"""
from dataclasses import replace, FrozenInstanceError
from datetime import datetime, timezone, timedelta
import hashlib
import json
import shutil
import unittest
from unittest.mock import patch
from logistics_core import channel_observations as co
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from logistics_core._day_start_capture import _query_scope_v2
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.order_resolution import DeliveryComposition
from test_b35c_channel_observations import cp_row, cp_list, nv_detail, nv_row
from test_b35_channel_reads import Fake, cp, DAY as READ_DAY
from test_order_resolution import obs
import test_data04_b3_capture_v2 as cap
import test_data04_b3_schema6_managed_integration as fixture

WHEN=datetime(2026,12,11,4,tzinfo=timezone.utc)
BODY=b'{"code":200,"data":[]}'

def projected(parts,account='CP01'):
    projection=co.OrdinaryProjection(account,parts)
    cs=tuple(co.VerifiedCandidate(projection.project(s,version=1,destination_ref='SYN-DEST',claim_clear=True))
             for s in projection.inventory.sources if s.item_key is not None and s.stream!='NV_CHANGED')
    return projection.inventory,cs

class ProjectionReuse(unittest.TestCase):
    def test_one_replay_per_partition_and_exact_equivalence(self):
        r=co.CoupangReads('CP01','SYNTHETIC',Fake(cp([cp_row('1001'),cp_row('1002')],'a'),cp([cp_row('1001')]))).orders(READ_DAY,READ_DAY,'ACCEPT')
        parts=(('p',r),('d',cp_list(cp_row('1003'))))
        with patch.object(co,'_verify_returned_sources',wraps=co._verify_returned_sources) as replay:
            inv,cs=projected(parts)
            self.assertEqual(replay.call_count,2)
        legacy=tuple(co.VerifiedCandidate(co.project_ordinary(s,dict(parts)[s.partition],version=1,destination_ref='SYN-DEST',claim_clear=True)) for s in inv.sources if s.item_key is not None)
        self.assertEqual(cs,legacy)
        self.assertEqual(co.select_against_history(inv,cs,()).canonical,co.select_against_history(inv,legacy,()).canonical)
        self.assertEqual(len(co.select_against_history(inv,cs,()).winners),3)
    def test_different_acquisition_revalidates_no_cross_call_cache(self):
        a=cp_list(cp_row(qty=13));b=cp_list(cp_row(qty=7));p=co.OrdinaryProjection('CP01',(('p',a),));q=co.OrdinaryProjection('CP01',(('p',b),))
        x=next(s for s in p.inventory.sources if s.item_key); y=next(s for s in q.inventory.sources if s.item_key)
        self.assertEqual(p.project(x,version=1,destination_ref='SYN').remaining_quantity,13)
        self.assertEqual(q.project(y,version=1,destination_ref='SYN').remaining_quantity,7)
        with self.assertRaisesRegex(ValueError,'SOURCE_POINTER'):q.project(x,version=1,destination_ref='SYN')
    def test_bad_source_and_deleted_returned_id_rejected(self):
        r=cp_list(cp_row());p=co.OrdinaryProjection('CP01',(('p',r),));s=next(s for s in p.inventory.sources if s.item_key)
        with self.assertRaisesRegex(ValueError,'SOURCE_POINTER'):p.project(replace(s,item_key='SYN-FAKE'),version=1,destination_ref='SYN')
        with self.assertRaisesRegex(ValueError,'SOURCE_POINTER'):co.OrdinaryProjection('CP01',(('p',replace(r,sources=r.sources[:-1])),))
    def test_naver_missing_and_independent_success_preserved(self):
        r=nv_detail(nv_row('101'),ids=['101','102']);inv,cs=projected((('p',r),),'NV01')
        s=co.select_against_history(inv,cs,());self.assertEqual([c.observation.item_key for c in s.winners],['101']);self.assertEqual(s.unresolved_items,('102',))

class ManagedRawAndContext(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    query=fixture.ManagedSchema6Tests.query
    lines=fixture.ManagedSchema6Tests.lines
    def make(self,*,partial=False):
        a,b,g,h=self.lines();p=cap.partition('p1',cap.scope(0,2));q=cap.partition('p2',cap.scope(2,4,stream='CLAIMS',status_filter=('CANCEL',)))
        c=cap.build((p,q),(cap.result(p,(cap.page(a),)),cap.result(q,(),'TRANSPORT_ERROR') if partial else cap.result(q,(cap.page(b),))),(a,) if partial else (a,b),('B',) if partial else ())
        return c,(g,) if partial else (g,h),p,q
    def begin(self,r,c,key='CMD_RAW_Q',account='CP01'):
        q=self.good(r.execute('begin',key,account,fixture.DAY,WorkKind.Q,query_scope_v2=_query_scope_v2(c)))
        return q['work'],q['after']['attempts'][0][0]
    def context(self,r,account='CP01'):
        return self.good(r._day_start_view(account,capture_context=True,i5_context=True))['query_read_context']
    def raw(self,r,e,key='TRY_ONE',body=BODY):
        return r.record_synthetic_response(e,'REQ_RAW',key,WHEN,body,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
    def test_declared_scope_read_before_q_apply_account_isolated(self):
        c,_,p,q=self.make(partial=True)
        with pr._open_workflow(self.ref) as r:
            old=self.context(r);self.assertEqual((old.checkpoint,old.required_scopes,old.known_items),(0,(),()))
            w,e=self.begin(r,c);ctx=self.context(r)
            self.assertEqual(ctx.required_scopes,(p.scope,q.scope));self.assertEqual(ctx.pending_work_scopes,((w,(p.scope,q.scope)),));self.assertEqual(ctx.known_items,('A','B'))
            self.assertEqual(self.context(r,'NV01').required_scopes,())
            with self.assertRaises(FrozenInstanceError):ctx.checkpoint=4
    def test_applied_partial_scope_and_checkpoint_no_double_count(self):
        c,groups,p,q=self.make(partial=True)
        with pr._open_workflow(self.ref) as r:
            w,e=self.begin(r,c)
            self.query(r,'CMD_PART',e,c,groups,('p1','p2'))
            ctx=self.context(r);self.assertEqual(ctx.checkpoint,0);self.assertEqual(ctx.outstanding_scopes,(q.scope,));self.assertEqual(ctx.unreflected_scopes,());self.assertEqual(ctx.pending_work_scopes,());self.assertEqual(ctx.known_items,('A','B'))
            other=cap.partition('p1',cap.scope(2,4,stream='CLAIMS',status_filter=('OTHER',)))
            # Direct scope equality: other filters do not erase this obligation.
            from logistics_core._day_start_capture import _remaining_capture_scopes_v2
            self.assertEqual(_remaining_capture_scopes_v2(ctx.required_scopes,(),(other.scope,)),(q.scope,))
    def test_raw_exact_bytes_duplicate_reopen_backup_and_work_after_artifact(self):
        c,groups,p,q=self.make()
        with pr._open_workflow(self.ref) as r:
            w,e=self.begin(r,c);domain=self.good(r.order_view('CP01')); receipt=self.good(r.history('CMD_RAW_Q'))
            stored=self.raw(r,e);self.assertEqual(stored['sha256'],hashlib.sha256(BODY).hexdigest());self.assertEqual(stored['byte_count'],len(BODY))
            path=r._runtime._artifacts.root.path/stored['ref'];self.assertEqual(path.read_bytes(),BODY)
            fence=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
            self.assertEqual(fence['last_terminal']['terminal_reference']['action'],'ARTIFACT_RAW')
            self.assertEqual(self.raw(r,e),stored);self.assertEqual(pb._read_file(self.ref.path/pf._NAMES['OPERATIONS']),fence)
            self.assertEqual(self.good(r.order_view('CP01')),domain);self.assertEqual(self.good(r.history('CMD_RAW_Q')),receipt)
            with self.assertRaises(BoundaryError):self.raw(r,e,body=b'{"different":true}')
            self.assertEqual(self.good(r.order_view('CP01')),domain)
        handle=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,handle.path)
        manifest=backup._verify_capture(handle);self.assertEqual(len(manifest['artifacts']),1);self.assertEqual(manifest['artifacts'][0]['sha256'],stored['sha256'])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.raw(r,e),stored)
            self.query(r,'CMD_Q_DONE',e,c,groups,('p1','p2'))
            self.assertEqual(self.context(r).checkpoint,1);self.assertEqual(self.context(r).required_scopes,())
            self.assertEqual(self.good(r.history('CMD_RAW_Q')),receipt)
            self.assertEqual(path.read_bytes(),BODY)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.context(r).checkpoint,1)
    def test_actual_q_p_f_accepts_verified_normal_quantity_change(self):
        # Existing trusted SYNTHETIC v2 observations; no claim that the stored
        # raw bytes prove the v2 facts. Exercise common engine, not API mapping.
        from logistics_core import order_workflow as flow
        from test_order_resolution import newer
        a,b,g,h=self.lines()
        a=replace(a,initial_quantity=13,remaining_quantity=13)
        p=cap.partition('p1',cap.scope())
        c=cap.build((p,),(cap.result(p,(cap.page(a,b),)),),(a,b))
        a2=newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=7)
        b2=replace(b,response_ref='RESPONSE_2')
        updated=replace(cap.build((p,),(cap.result(p,(cap.page(a2,b2),)),),(a2,b2),('A','B')),
                        capture_id='SYN-CAP-2',acquired_at=c.acquired_at+timedelta(minutes=1))
        with pr._open_workflow(self.ref) as r:
            _,e=self.begin(r,c);first=self.query(r,'CMD_FIRST_DONE',e,c,(g,h))
            domain=self.good(r.order_view('CP01'));d=next(row for row in domain['shipments'] if row[3]=='D')
            self.assertEqual(json.loads(d[6])['plan']['box_count'],4)
            _,e2=self.begin(r,updated,key='CMD_SECOND');stored=self.raw(r,e2)
            self.query(r,'CMD_SECOND_DONE',e2,updated,(g,h),position=1)
            domain=self.good(r.order_view('CP01'));d=next(row for row in domain['shipments'] if row[3]=='D')
            self.assertEqual(d[4],'OPEN');self.assertEqual(json.loads(d[6])['plan']['box_count'],2)
            self.assertEqual(next(row[3] for row in domain['shipment_items'] if row[2]=='A'),7)
            for kind,key,nums,line in [(WorkKind.P,'D',('000000000001','000000000002'),a2),(WorkKind.F,'E',('000000000003',),b2)]:
                target=flow._target('CP01',key)
                start=self.good(r.execute('start_close','CMD_START_'+key,'CP01',fixture.DAY,kind,(target,),e2,'EVIDENCE_SYN'))
                execution=start['after']['attempts'][0][0];work=start['work']
                boxes=tuple(flow.MockBox('CP01',work,1,target,i,n) for i,n in enumerate(nums,1))
                end=self.good(r.execute('finish_close_cycle','CMD_END_'+key,execution,'EVIDENCE_SYN',mock_boxes=boxes,
                    resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(line.occurrence)])},coverage_execution=e2))
                self.assertEqual(end['after']['session'][0][3],'OPEN' if kind is WorkKind.P else 'CLOSED')
            self.assertEqual(self.good(r.history('CMD_FIRST_DONE')),first)
            self.assertEqual((r._runtime._artifacts.root.path/stored['ref']).read_bytes(),BODY)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),3)

    def test_raw_without_declaration_rejected_before_intent(self):
        with pr._open_workflow(self.ref) as r:
            q=self.good(r.execute('begin','CMD_UNDECLARED','CP01',fixture.DAY,WorkKind.Q));e=q['after']['attempts'][0][0]
            old=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
            with self.assertRaisesRegex(ValueError,'DECLARATION_REQUIRED'):self.raw(r,e)
            self.assertEqual(pb._read_file(self.ref.path/pf._NAMES['OPERATIONS']),old)
            self.assertEqual(self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))['raw_executions'],())
    def test_naver_declared_raw_is_account_isolated(self):
        p=cap.partition('p1',cap.scope(account='NV01',stream='NV_DETAILS',endpoint='NV_DETAIL',query_basis='PRODUCT_ORDER'))
        c=replace(cap.build((cap.partition('p1',cap.scope()),),(cap.result(cap.partition('p1',cap.scope()),(cap.page(),)),)),
                  account='NV01',request_plan=(p,),partition_results=(cap.result(p,(cap.page(),)),))
        with pr._open_workflow(self.ref) as r:
            _,e=self.begin(r,c,key='CMD_NV_Q',account='NV01');stored=self.raw(r,e,body=b'{"data":[]}')
            self.assertTrue(stored['ref'].startswith('data/naver/raw/logistics_core/NV01/'))
            self.assertEqual(self.context(r,'NV01').required_scopes,(p.scope,))
            self.assertEqual(self.context(r,'CP01').required_scopes,())
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.raw(r,e,body=b'{"data":[]}'),stored)
    def test_raw_tamper_refused_on_reopen_and_backup(self):
        c,_,_,_=self.make()
        with pr._open_workflow(self.ref) as r:
            _,e=self.begin(r,c);stored=self.raw(r,e)
            path=r._runtime._artifacts.root.path/stored['ref']
        # Exact same length, different bytes; identity/size alone insufficient.
        path.write_bytes(b'X'+BODY[1:])
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass
        with self.assertRaises(BoundaryError):backup._capture_pair(self.ref)
    def test_raw_close_work_still_rejected_before_intent(self):
        from logistics_core import order_workflow as flow
        c,groups,_,_=self.make()
        with pr._open_workflow(self.ref) as r:
            _,e=self.begin(r,c);self.query(r,'CMD_Q_DONE',e,c,groups,('p1','p2'))
            start=self.good(r.execute('start_close','CMD_P','CP01',fixture.DAY,WorkKind.P,(flow._target('CP01','D'),),e,'EVIDENCE_SYN'))
            pe=start['after']['attempts'][0][0];old=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
            with self.assertRaisesRegex(ValueError,'SCHEMA6_ARTIFACT_NOT_INTEGRATED'):self.raw(r,pe)
            self.assertEqual(pb._read_file(self.ref.path/pf._NAMES['OPERATIONS']),old)
            self.assertEqual(self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))['raw_executions'],())
    def test_raw_file_failure_retains_pending_intent_and_blocks_reopen(self):
        c,_,_,_=self.make();path=self.ref.path/pf._NAMES['OPERATIONS']
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                _,e=self.begin(r,c)
                with patch('logistics_core.workflow_artifacts.save_response',side_effect=BoundaryError('SYN_RAW_IO_FAILURE')) as call:
                    try:self.raw(r,e)
                    finally:self.assertEqual(call.call_count,1)
        record=pb._read_file(path);self.assertEqual(record['state'],'DIRTY');self.assertEqual(record['pending_intent']['stage'],'RAW_PENDING')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass
        with self.assertRaises(BoundaryError):backup._capture_pair(self.ref)
    def test_raw_bearing_failed_q_handoff_after_declared_scope_resolved(self):
        c,_,_,_=self.make();a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            w,e=self.begin(r,c);stored=self.raw(r,e)
            self.good(r.execute('pause','CMD_FAIL',e,'EVIDENCE_SYN',failed=True))
            q=self.good(r.execute('begin','CMD_NEXT','CP01',fixture.DAY+timedelta(days=1),WorkKind.Q))
            e2=q['after']['attempts'][0][0];new=replace(c,acquired_at=c.acquired_at+timedelta(days=1),capture_id='SYN-NEXT')
            self.query(r,'CMD_NEXT_DONE',e2,new,(g,h),('p1','p2'))
            # R2 D03: successor positively resolves both declared scopes.
            handoff=self.good(r.execute('handoff_query_scope','CMD_HANDOFF',w,'CMD_NEXT_DONE'))
            self.assertEqual(handoff['after']['work'][0][6],'ROLLED_OVER')
            self.assertEqual(self.good(r.execute('handoff_query_scope','CMD_HANDOFF',w,'CMD_NEXT_DONE')),handoff)
            self.assertIn(w,self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))['raw_works'])
            self.assertEqual((r._runtime._artifacts.root.path/stored['ref']).read_bytes(),BODY)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.history('CMD_HANDOFF')),handoff)

if __name__=='__main__':unittest.main()
