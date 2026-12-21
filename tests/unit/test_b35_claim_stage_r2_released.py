"""R2 release-stage R07: independent expected outcomes, synthetic managed Q."""
import copy
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from test_b35_claim_stage_r2_completion import ManagedR07, CANDIDATE
from test_b35_claim_stage_r2_evidence import row
from test_b35d5_naver_ordinary import normal
from test_b35d3_managed_channel_reads import DAY

POLICY = getattr(ac, '_NV_CLAIM_RELEASE_POLICY', CANDIDATE)

class ReleasedR07(unittest.TestCase):
    setUp=ManagedR07.setUp
    good=ManagedR07.good
    domain=ManagedR07.domain
    acquire=ManagedR07.acquire
    discovery=ManagedR07.discovery

    def released_details(self,r,partial,details,offset=30):
        from datetime import timedelta
        from logistics_core.channel_reads import Response
        from test_b35d3_managed_channel_reads import NOW,scope
        now=NOW+timedelta(seconds=offset); calls=[]; batch=iter(details)
        times=iter((now,now+timedelta(seconds=20),now+timedelta(seconds=21)))
        def transport(req):
            calls.append((req.stream,req.ids))
            data=[partial,normal('3102')] if len(calls)==1 else [next(batch)]
            return Response(200,json.dumps({'data':data}).encode(),now+timedelta(seconds=len(calls)))
        q=self.good(r._acquire_channel_reads('NV01',DAY,(scope('NV01','NV_DETAILS',ids=('3101','3102')),),transport,query_cutoff=now,clock=lambda:next(times),apply=True))
        return q,calls

    def states(self,r):
        return {s[3]:s[4] for s in self.domain(r)['shipments']}

    def test_released_incomplete_stage_one_detail(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',CANDIDATE):
                self.acquire(r,[row(qty=3),normal('3102')])
            self.assertEqual(self.states(r)['3101'],'HELD')
            previous=self.domain(r)['order_coverage'][0]
            partial=row(qty=3,confirmed=False); complete=copy.deepcopy(partial)
            extra=copy.deepcopy(complete['completedClaims'][0]);extra.update(claimId='88000',requestQuantity=5)
            complete['completedClaims'].append(extra)
            q,calls=self.released_details(r,partial,[complete])
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102')),('NV_DETAILS',('3101',))])
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'})
            d=self.domain(r); e=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertEqual(e['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS');self.assertFalse(e['evidence_conflict'])
            self.assertEqual(set(e['related_claims']),{'88000','88001'})
            s=next(s for s in d['shipments'] if s[3]=='3101');self.assertEqual(json.loads(s[6])['plan']['box_count'],3)
            self.assertIn(previous,d['order_coverage'])
            target=s[1]; execution=q['after']['attempts'][-1][0]
            o=flow._observation(next(i[4] for i in d['order_items'] if i[1]=='3101'))
            start=self.good(r.execute('start_close','CMD_R2_RELEASE_P','NV01',DAY,WorkKind.P,(target,),execution,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_R2_RELEASE_PEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i:012d}') for i in range(1,4)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=execution))
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
            self.assertEqual(len(d['mock_box_tracking']),3)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_released_complete_no_extra_detail(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            self.acquire(r,[row(),normal('3102')])
            q,calls=self.released_details(r,row(confirmed=False),[])
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))]); self.assertEqual(self.states(r)['3101'],'OPEN')
            d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_released_unresolved_two_details(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            self.acquire(r,[row(qty=3),normal('3102')]); partial=row(qty=3,confirmed=False)
            q,calls=self.released_details(r,partial,[partial])
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102')),('NV_DETAILS',('3101',))])
            self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'});d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_never_confirmed_no_stage_lookup(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            q,calls=self.discovery(r,[row(qty=3,confirmed=False),normal('3102')],[])
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())]);self.assertEqual(self.states(r)['3101'],'OPEN');d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_pending_claim_preserves_confirmed_and_independent(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            self.acquire(r,[row(),normal('3102')]);d=self.domain(r)
            confirmed=next(i[4] for i in d['order_items'] if i[1]=='3101')
            pending=row(receipt='88002');pending['productOrder']['claimStatus']='CANCEL_REQUEST'
            pending['currentClaim']['cancel']['claimStatus']='CANCEL_REQUEST';pending.pop('completedClaims')
            q,_=self.acquire(r,[pending,normal('3102')],30)
            d=self.domain(r);self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'})
            i=next(i for i in d['order_items'] if i[1]=='3101');self.assertEqual(i[4],confirmed)
            target=next(s[1] for s in d['shipments'] if s[3]=='3101')
            execution=q['after']['attempts'][-1][0]
            independent=next(s[1] for s in d['shipments'] if s[3]=='3102')
            self.assertFalse(r.execute('start_close','CMD_R2_RELEASE_PENDING_P','NV01',DAY,WorkKind.P,(target,),execution,'EVIDENCE_SYN').ok)
            self.assertFalse(r.execute('start_close','CMD_R2_RELEASE_PENDING_F','NV01',DAY,WorkKind.F,tuple(sorted((target,independent))),execution,'EVIDENCE_SYN').ok)
            o=flow._observation(next(i[4] for i in d['order_items'] if i[1]=='3102'))
            start=self.good(r.execute('start_close','CMD_R2_RELEASE_IND_P','NV01',DAY,WorkKind.P,(independent,),execution,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_R2_RELEASE_IND_END',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,independent,i,f'{i:012d}') for i in range(1,5)),
                resolutions={independent:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=execution))
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
            self.assertEqual(len(d['mock_box_tracking']),4)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_released_conflicting_detail_stays_held(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            self.acquire(r,[row(qty=3),normal('3102')]); partial=row(qty=3,confirmed=False)
            conflicting=copy.deepcopy(partial)
            conflicting['currentClaim']['cancel']['cancelCompletedDate']='2026-11-20T08:40:00+09:00'
            conflicting['completedClaims'][0]['cancelCompletedDate']='2026-11-20T08:40:00+09:00'
            extra=copy.deepcopy(conflicting['completedClaims'][0]);extra.update(claimId='88000',requestQuantity=5)
            conflicting['completedClaims'].append(extra)
            _,calls=self.released_details(r,partial,[conflicting])
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102')),('NV_DETAILS',('3101',))])
            self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'});d=self.domain(r)
            e=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertTrue(e['evidence_conflict']);self.assertEqual(e['stage'],'UNRESOLVED')
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_released_known_post_confirmation_claim_no_extra_detail(self):
        with pr._open_workflow(self.ref) as r, patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            self.acquire(r,[row(requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00'),normal('3102')])
            q,calls=self.released_details(r,row(confirmed=False,requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00'),[])
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))])
            self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'});d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
