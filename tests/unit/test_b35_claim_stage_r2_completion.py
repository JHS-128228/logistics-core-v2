"""Approved R2 follow-up: synthetic managed Q/P/F, no external effects."""
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from test_b35d3_managed_channel_reads import DAY
from test_b35_claim_stage_r2_context import POLICY
from test_b35_claim_stage_r2_evidence import row
import test_b35_nv_confirmed_cancel as cancel_fixture
from test_b35d5_naver_ordinary import normal

CANDIDATE=getattr(ac,'_NV_CLAIM_COMPLETION_POLICY',POLICY)

class ManagedReconfirmation(unittest.TestCase):
    setUp=cancel_fixture.ManagedCancel.setUp
    good=cancel_fixture.ManagedCancel.good
    domain=cancel_fixture.ManagedCancel.domain
    acquire=cancel_fixture.ManagedCancel.acquire

    def item(self,r):
        d=self.domain(r); s=next(s for s in d['shipments'] if s[3]=='3101')
        item=next(i for i in d['order_items'] if i[1]=='3101')
        return s,flow._observation(item[3]),flow._observation(item[4]) if item[4] else None

    def test_historical_claim_release_reconfirm_and_final(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            self.acquire(r,[row()]);s,o,_=self.item(r);self.assertEqual((s[4],o.confirmation),('OPEN','YES'))
            self.acquire(r,[row(confirmed=False)],10);s,o,_=self.item(r)
            self.assertEqual((s[4],o.confirmation,o.remaining_quantity),('OPEN','NO',11))
            renewed=row();renewed['productOrder']['placeOrderDate']='2026-11-21T09:00:00+09:00'
            q,_=self.acquire(r,[renewed],20);s,o,_=self.item(r)
            self.assertEqual((s[4],o.confirmation,o.remaining_quantity),('OPEN','YES',11))
            self.assertEqual(json.loads(s[6])['plan']['box_count'],3)
            e=q['after']['attempts'][-1][0];target=s[1]
            start=self.good(r.execute('start_close','CMD_RECONF_F','NV01',DAY,WorkKind.F,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_RECONF_END',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i:012d}') for i in (1,2,3)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_post_confirm_claim_stays_protected_after_release_and_reconfirm(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            initial=normal('3101',qty=19,placeOrderStatus='OK',placeOrderDate='2026-11-20T09:00:00+09:00')
            self.acquire(r,[initial,normal('3102')]);s,o,confirmed=self.item(r);self.assertEqual(s[4],'OPEN')
            params=dict(requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
            self.acquire(r,[row(**params),normal('3102')],10);s,o,c=self.item(r)
            self.assertEqual((s[4],o.confirmation,c),('HELD','YES',confirmed))
            self.acquire(r,[row(confirmed=False,**params),normal('3102')],20);s,o,c=self.item(r)
            self.assertEqual((s[4],o.confirmation,c),('HELD','NO',confirmed))
            renewed=row(**params);renewed['productOrder']['placeOrderDate']='2026-11-21T09:00:00+09:00'
            q,_=self.acquire(r,[renewed,normal('3102')],30);s,o,c=self.item(r)
            self.assertEqual((s[4],o.confirmation,c),('HELD','YES',confirmed))
            e=q['after']['attempts'][-1][0]
            self.assertFalse(r.execute('start_close','CMD_RECONF_DENY','NV01',DAY,WorkKind.P,(s[1],),e,'EVIDENCE_SYN').ok)
            self.assertEqual(next(x[4] for x in self.domain(r)['shipments'] if x[3]=='3102'),'OPEN');d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

class ManagedR07(unittest.TestCase):
    setUp=cancel_fixture.ManagedCancel.setUp
    good=cancel_fixture.ManagedCancel.good
    domain=cancel_fixture.ManagedCancel.domain
    acquire=cancel_fixture.ManagedCancel.acquire

    def discovery(self,r,conditional,details,offset=0):
        from datetime import timedelta
        from logistics_core.channel_reads import Response
        from test_b35d3_managed_channel_reads import NOW,scope
        from test_b35d6_dynamic_details import window
        from test_b35d5_naver_ordinary import changed
        now=NOW+timedelta(seconds=offset);calls=[];batch=iter(details)
        times=iter((now,now+timedelta(seconds=20),now+timedelta(seconds=21)))
        def transport(req):
            calls.append((req.stream,req.ids))
            if req.stream=='NV_CHANGED':
                ms=[]
                for x in conditional:
                    o=x['productOrder'];m=changed(o['productOrderId'])['data']['lastChangeStatuses'][0]
                    if o.get('claimStatus')=='CANCEL_DONE':
                        m.update(lastChangedType='CLAIM_COMPLETED',productOrderStatus=o['productOrderStatus'],claimType='CANCEL',claimStatus='CANCEL_DONE',claimId=o['claimId'])
                    ms.append(m)
                body={'data':{'count':len(ms),'lastChangeStatuses':ms}}
            elif req.stream=='NV_CONDITIONAL': body={'data':{'contents':[{'content':x} for x in conditional],'pagination':{'page':1,'hasNext':False}}}
            else:
                self.assertEqual(req.ids,('3101',))
                body={'data':next(batch)}
            return Response(200,json.dumps(body).encode(),now+timedelta(seconds=len(calls)))
        q=self.good(r._acquire_channel_reads('NV01',DAY,(window(now),scope('NV01','NV_CONDITIONAL',lower=now-timedelta(hours=1),upper=now)),transport,query_cutoff=now,clock=lambda:next(times),apply=True))
        return q,calls

    def test_incomplete_stage_filled_by_one_targeted_detail(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            # Earlier incomplete response identifies only the final 3 of 8;
            # the direct detail supplies the other receipt, not a conflicting quantity.
            import copy
            partial=row(qty=3);complete=copy.deepcopy(partial)
            extra=copy.deepcopy(complete['completedClaims'][0]);extra.update(claimId='88000',requestQuantity=5)
            complete['completedClaims'].append(extra)
            q,calls=self.discovery(r,[partial,normal('3102')],[[complete]])
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',))])
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'OPEN','3102':'OPEN'})
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            e=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertFalse(e['evidence_conflict']);self.assertEqual(set(e['related_claims']),{'88000','88001'})
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_prior_history_is_sufficient_without_detail(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            self.acquire(r,[row(receipt='88000',qty=5,confirmed=False),normal('3102')])
            q,calls=self.discovery(r,[row(qty=3),normal('3102')],[],30)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())]);self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual({s[3]:s[4] for s in self.domain(r)['shipments']},{'3101':'OPEN','3102':'OPEN'})
            d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_two_details_at_most_when_stage_still_incomplete(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            partial=row(qty=3)
            q,calls=self.discovery(r,[partial,normal('3102')],[[partial],[partial]])
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',)),('NV_DETAILS',('3101',))])
            self.assertEqual({s[3]:s[4] for s in self.domain(r)['shipments']},{'3101':'HELD','3102':'OPEN'})
            d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_conflicting_receipt_is_not_enrichment(self):
        import copy
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            partial=row(qty=3);complete=copy.deepcopy(partial)
            # A different non-missing completion for the same receipt is a
            # contradiction, even when the later response fills the quantity gap.
            complete['currentClaim']['cancel']['cancelCompletedDate']='2026-11-20T08:40:00+09:00'
            complete['completedClaims'][0]['cancelCompletedDate']='2026-11-20T08:40:00+09:00'
            extra=copy.deepcopy(complete['completedClaims'][0]);extra.update(claimId='88000',requestQuantity=5)
            complete['completedClaims'].append(extra)
            _,calls=self.discovery(r,[partial,normal('3102')],[[complete]])
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',))])
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'HELD','3102':'OPEN'})
            e=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertTrue(e['evidence_conflict'])
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_latest_detail_monotone_cancellation_not_a_conflict(self):
        import copy
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            partial=row(qty=3);complete=row(receipt='88002',qty=1)
            complete['productOrder']['remainQuantity']=10
            for receipt,qty in (('88001',3),('88000',5)):
                extra=copy.deepcopy(partial['completedClaims'][0]);extra.update(claimId=receipt,requestQuantity=qty)
                complete['completedClaims'].append(extra)
            q,calls=self.discovery(r,[partial,normal('3102')],[[complete]])
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',))])
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'OPEN','3102':'OPEN'})
            o=flow._observation(next(i[4] for i in d['order_items'] if i[1]=='3101'))
            self.assertEqual(o.remaining_quantity,10)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_verified_preconfirmation_receipt_resolves_legacy_epoch_gap(self):
        with pr._open_workflow(self.ref) as r:
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
                times=dict(requested='2026-12-11T00:30:00+00:00',completed='2026-12-11T00:40:00+00:00')
                self.acquire(r,[row(confirmed=False,**times),normal('3102')])
            confirmed=row(**times);confirmed['productOrder']['placeOrderDate']='2026-12-11T01:00:05+00:00'
            # Older applied policy lacks a claim-stage context, not the
            # actual order facts. Do not demand the historical epoch itself.
            self.discovery(r,[confirmed,normal('3102')],[],10)
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
                q,calls=self.discovery(r,[confirmed,normal('3102')],[],40)
            # F01 may replay outstanding discovery ranges; R07 must not fetch
            # a detail merely to reconstruct the missing epoch.
            self.assertTrue(calls);self.assertTrue(all(stream in ('NV_CHANGED','NV_CONDITIONAL') for stream,_ in calls))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'OPEN','3102':'OPEN'})
            e=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertTrue(e['unknown_confirmation_epoch'])  # not falsely restored
            self.assertIn('88001',e['preconfirmation_basis'])
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

class ManagedOwnership(unittest.TestCase):
    setUp=cancel_fixture.ManagedCancel.setUp
    good=cancel_fixture.ManagedCancel.good
    domain=cancel_fixture.ManagedCancel.domain
    acquire=cancel_fixture.ManagedCancel.acquire

    def start(self,r,kind,q,target,tag,day=DAY):
        return self.good(r.execute('start_close','CMD_R2_OWN_'+tag,'NV01',day,kind,(target,),q['after']['attempts'][-1][0],'EVIDENCE_SYN'))

    def test_new_claim_does_not_release_frozen_owner(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            q,_=self.acquire(r,[row(),normal('3102')]);d=self.domain(r)
            target=next(s[1] for s in d['shipments'] if s[3]=='3101')
            start=self.start(r,WorkKind.P,q,target,'P')
            self.good(r.execute('pause','CMD_R2_OWN_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            before=self.domain(r);frozen=next(s for s in before['shipments'] if s[1]==target)
            self.assertEqual(frozen[4],'FROZEN');self.assertIsNotNone(frozen[7])
            newer=row(receipt='88002',requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
            q,_=self.acquire(r,[newer,normal('3102')],10)
            d=self.domain(r);protected=next(s for s in d['shipments'] if s[1]==target)
            self.assertEqual(protected[4],'FROZEN_HELD');self.assertEqual(protected[6:],frozen[6:])
            self.assertEqual(d['mock_box_tracking'],before['mock_box_tracking'])
            self.assertEqual(next(i[4] for i in d['order_items'] if i[1]=='3101'),next(i[4] for i in before['order_items'] if i[1]=='3101'))
            self.assertFalse(r.execute('start_close','CMD_R2_OWN_DENY','NV01',DAY,WorkKind.P,(target,),q['after']['attempts'][-1][0],'EVIDENCE_SYN').ok)
            independent=next(s[1] for s in d['shipments'] if s[3]=='3102')
            normal_o=flow._observation(next(i[4] for i in d['order_items'] if i[1]=='3102'))
            p=self.start(r,WorkKind.P,q,independent,'IND')
            end=self.good(r.execute('finish_close_cycle','CMD_R2_OWN_IND_END',p['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',p['work'],1,independent,i,f'{i:012d}') for i in range(1,5)),
                resolutions={independent:dict(disposition='MOCK_COMPLETED',occurrences=[list(normal_o.occurrence)])},coverage_execution=q['after']['attempts'][-1][0]))
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_frozen_historical_partial_rolls_over_and_closes_once(self):
        from datetime import timedelta
        from logistics_core.channel_reads import Response
        from test_b35d3_managed_channel_reads import NOW,scope
        day=DAY+timedelta(days=1);now=NOW+timedelta(days=1);times=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            q,_=self.acquire(r,[row()]);d=self.domain(r);target=d['shipments'][0][1]
            start=self.start(r,WorkKind.F,q,target,'F')
            self.good(r.execute('pause','CMD_R2_OWN_FPAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            calls=[]
            def transport(req):
                calls.append((req.stream,req.ids))
                return Response(200,json.dumps({'data':[row()]}).encode(),now+timedelta(seconds=1))
            report=r._day_start_channel_reads('NV01',day,(scope('NV01','NV_DETAILS',ids=('3101',)),),transport,query_cutoff=now,clock=lambda:next(times))
            self.assertEqual(calls,[('NV_DETAILS',('3101',))]);self.assertEqual(report.status,'OPENED')
            view=self.good(r._day_start_view('NV01',capture_context=True,i5_context=True));d=view['domain']
            self.assertEqual([s[3] for s in view['sessions']],['CLOSED','OPEN'])
            self.assertEqual(d['shipments'][0][4],'OPEN');self.assertEqual(d['shipments'][0][7:],(None,None,None))
            self.assertEqual(d['mock_box_tracking'],[])
            execution=view['history'][-1];o=flow._observation(d['order_items'][0][4])
            f=self.good(r.execute('start_close','CMD_R2_OWN_TODAY','NV01',day,WorkKind.F,(target,),execution,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_R2_OWN_TODAY_END',f['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',f['work'],1,target,i,f'{i:012d}') for i in range(1,4)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=execution))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.domain(r)
            self.assertEqual(len(d['mock_box_tracking']),3)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

class ManagedLedger(unittest.TestCase):
    setUp=cancel_fixture.ManagedCancel.setUp
    good=cancel_fixture.ManagedCancel.good
    domain=cancel_fixture.ManagedCancel.domain
    acquire=cancel_fixture.ManagedCancel.acquire

    def test_rehashed_claim_context_rejected_and_legacy_root_unchanged(self):
        from copy import deepcopy
        from logistics_core import _ledger_replay as replay, _ledger_v2 as fmt
        from logistics_core.operation_store import _canonical
        from logistics_core._db_boundary import BoundaryError
        with pr._open_workflow(self.ref) as r:
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',ac._NV_EXTERNAL_POLICY):
                self.acquire(r,[normal('3102')])
            old=self.domain(r)['order_coverage'][0]
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
                self.acquire(r,[row(),normal('3102')],10)
            d=self.domain(r);self.assertIn(old,d['order_coverage']);self.assertNotIn('claim_stage_context',json.loads(old[7]))
            registry=list(r._guard.rows['operation_registry'].values());audits=sorted(r._guard.rows['audit_trail'].values(),key=lambda a:a[0]);binding=r._guard.fence.binding
            records=list(replay._logical_records(registry,audits,binding,('CP01','NV01')))
            logical,audit=records[-1];body=json.loads(logical[11]);row0=next(x for x in registry if x[0]==logical[0]);event=json.loads(row0[11])
            change=next(x for x in event['changes'] if x['table']=='order_coverage')
            for field in ('receipt','epoch','stage'):
                with self.subTest(field=field):
                    forged=deepcopy(body);ev=deepcopy(event);ar=list(audits[-1]);rr=list(row0)
                    cov=next(x for x in forged['after']['order_domain']['order_coverage'] if x[:2]==change['after'][:2]);detail=json.loads(cov[7]);entry=next(x for x in detail['claim_stage_context'] if x['evidence']['item_key']=='3101')
                    if field=='receipt': entry['evidence']['current_claim_id']='88009'
                    elif field=='epoch': entry['earliest_confirmed_at']='2026-11-21T00:00:00+00:00'
                    else: entry['stage']='UNRESOLVED'
                    cov[7]=_canonical(detail);next(x for x in ev['changes'] if x['table']=='order_coverage')['after']=cov
                    ev['logical_result_sha256']=fmt._hash(forged);rr[11]=_canonical(ev);rr[12]=fmt._hash(ev)
                    ar[5]=replay._audit_ref(ev,'BEFORE',forged['before']);ar[6]=replay._audit_ref(ev,'AFTER',forged['after'])
                    altered=[tuple(rr) if x[0]==rr[0] else x for x in registry]
                    self.assertEqual(fmt._chain(altered,binding)[0],len(registry))
                    with self.assertRaisesRegex(BoundaryError,'SCHEMA6_QUERY_LEDGER_SEMANTICS'):
                        list(replay._logical_records(altered,[*audits[:-1],tuple(ar)],binding,('CP01','NV01')))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

class ManagedRemainingCases(unittest.TestCase):
    setUp=ManagedR07.setUp
    good=ManagedR07.good
    domain=ManagedR07.domain
    discovery=ManagedR07.discovery
    def test_13_to_7_current_sufficient_repeat_and_final(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
            x=row(qty=6);x['productOrder'].update(quantity=13,initialQuantity=13,remainQuantity=7)
            q,calls=self.discovery(r,[x],[])
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())]);d=self.domain(r)
            s=d['shipments'][0];o=flow._observation(d['order_items'][0][4]);self.assertEqual((s[4],o.remaining_quantity),('OPEN',7));self.assertEqual(json.loads(s[6])['plan']['box_count'],2)
            q,calls=self.discovery(r,[x],[],30);self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())]);d=self.domain(r)
            after=flow._observation(d['order_items'][0][4]);self.assertEqual((after.version,after.remaining_quantity),(o.version,7))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],2)
            e=q['after']['attempts'][-1][0];target=s[1]
            start=self.good(r.execute('start_close','CMD_R2_13_F','NV01',DAY,WorkKind.F,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_R2_13_END',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i:012d}') for i in (1,2)),resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(after.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),2)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

class ProtectedResolver(unittest.TestCase):
    def test_historical_partial_context_is_not_progress_release(self):
        from logistics_core.order_resolution import resolve_observation,PriorDelivery
        from logistics_core._claim_stage_context import _derive
        from test_b35_claim_stage_r2_evidence import project
        payload,facts=project(row(),policy=CANDIDATE);o=facts[0].observation
        context=_derive(dict(occurrence=list(o.occurrence),evidence=next(iter(payload['claim_stages'].values())),received_at='2026-12-11T01:00:01+00:00',normalized_claim=o.claim),[],False,applicable=True)
        ctx={o.occurrence:context}
        self.assertEqual(resolve_observation(o,claim_context=ctx).action,'REGISTER')
        for state in ('FROZEN','ISSUED','SENT','UNKNOWN','COMPLETED'):
            with self.subTest(state=state):
                d=resolve_observation(o,PriorDelivery(o,state),claim_context=ctx)
                self.assertEqual(d.action,'HISTORY' if state=='COMPLETED' else 'HOLD');self.assertIsNone(d.quantity)
