"""Related legacy raw evidence: managed synthetic workflow, not live API."""
import copy
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from test_b35_claim_stage_r2_completion import ManagedR07
from test_b35_claim_stage_r2_evidence import row
from test_b35d5_naver_ordinary import normal
from test_b35d3_managed_channel_reads import DAY

LEGACY=ac._NV_EXTERNAL_POLICY
POLICY=getattr(ac,'_NV_CLAIM_HISTORY_POLICY',ac._NV_CLAIM_RELEASE_POLICY)

class RawHistory(unittest.TestCase):
    setUp=ManagedR07.setUp
    good=ManagedR07.good
    domain=ManagedR07.domain
    acquire=ManagedR07.acquire
    discovery=ManagedR07.discovery

    def seed(self,r,policy):
        old=row(receipt='88000',qty=5,confirmed=False)
        old['productOrder']['remainQuantity']=14
        with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',policy):
            self.acquire(r,[old,normal('3102')])
        return self.domain(r)

    def test_ordinary_legacy_raw_reused_and_final(self):
        with pr._open_workflow(self.ref) as r:
            before=self.seed(r,LEGACY)
            self.assertNotIn('claim_stage_context',json.loads(before['order_coverage'][-1][7]))
            current=row(qty=3)
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
                q,calls=self.discovery(r,[current,normal('3102')],[[current],[current]],30)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())])
            d=self.domain(r);self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
            s=next(s for s in d['shipments'] if s[3]=='3101');self.assertEqual(s[4],'OPEN')
            self.assertEqual(json.loads(s[6])['plan']['box_count'],3)
            c=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertEqual(set(c['related_claims']),{'88000','88001'})
            self.assertEqual(c['related_claims']['88000']['sources'],[next(list(x[:3]) for x in before['order_observations'] if x[3]=='3101')])
            e=q['after']['attempts'][-1][0];targets=tuple(sorted(s[1] for s in d['shipments']))
            start=self.good(r.execute('start_close','CMD_RAW_HIST_F','NV01',DAY,WorkKind.F,targets,e,'EVIDENCE_SYN'))
            boxes=[];res={}
            for s in d['shipments']:
                o=flow._observation(next(i[4] for i in d['order_items'] if i[1]==s[3]))
                for i in range(1,json.loads(s[6])['plan']['box_count']+1):
                    boxes.append(flow.MockBox('NV01',start['work'],1,s[1],i,f'{len(boxes)+1:012d}'))
                res[s[1]]=dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])
            end=self.good(r.execute('finish_close_cycle','CMD_RAW_HIST_FEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(boxes),resolutions=res,coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.domain(r)
            self.assertEqual(len(d['mock_box_tracking']),7)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_evidence_only_root_and_forged_history_rejected(self):
        from logistics_core.operation_store import _canonical,_digest
        from logistics_core._channel_capture_v3 import decode_capture_v3
        with pr._open_workflow(self.ref) as r:
            before=self.seed(r,ac._NV_CLAIM_STAGE_POLICY)
            self.assertNotIn('claim_stage_context',json.loads(before['order_coverage'][-1][7]))
            original=r.execute; rejected=[]
            def intercept(action,key,*args,**kwargs):
                if action=='finish_query_cycle':
                    root=copy.deepcopy(kwargs['capture_v3'])
                    record=next(x for x in root['raw']['prior_claim_evidence'] if x['entry']['evidence']['item_key']=='3101')
                    record['entry']['evidence']['claims']['88000']['completed_at']='2026-11-19T23:20:00+00:00'
                    text=_canonical(root);sha=_digest(text);cap=decode_capture_v3(text,sha)
                    bad=dict(kwargs,capture_v3=root,capture_sha256=sha,batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),kwargs['batch']['start_position']))
                    result=original(action,'CMD_RAW_HIST_FORGE',*args,**bad)
                    self.assertFalse(result.ok);rejected.append(result)
                return original(action,key,*args,**kwargs)
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY),patch.object(r,'execute',side_effect=intercept):
                q,calls=self.acquire(r,[row(qty=3),normal('3102')],30)
            self.assertEqual(len(rejected),1);self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))])
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED');d=self.domain(r)
            self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'OPEN','3102':'OPEN'})
            self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_legacy_confirmation_prevents_reclassification_after_reconfirm(self):
        with pr._open_workflow(self.ref) as r:
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',LEGACY):
                self.acquire(r,[normal('3101',qty=19,placeOrderStatus='OK',placeOrderDate='2026-11-20T09:00:00+09:00'),normal('3102')])
            before=self.domain(r);confirmed=next(i[4] for i in before['order_items'] if i[1]=='3101')
            current=row(requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
            current['productOrder']['placeOrderDate']='2026-11-21T09:00:00+09:00'
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
                q,calls=self.acquire(r,[current,normal('3102')],30)
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))]);d=self.domain(r)
            s=next(s for s in d['shipments'] if s[3]=='3101');self.assertEqual(s[4],'HELD')
            c=next(c for c in json.loads(d['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']=='3101')
            self.assertEqual(c['earliest_confirmed_at'],'2026-11-20T00:00:00+00:00');self.assertEqual(c['stage'],'UNRESOLVED')
            self.assertEqual(next(i[4] for i in d['order_items'] if i[1]=='3101'),confirmed)
            self.assertFalse(r.execute('start_close','CMD_RAW_HIST_DENY','NV01',DAY,WorkKind.P,(s[1],),q['after']['attempts'][-1][0],'EVIDENCE_SYN').ok)
            self.assertEqual(next(s[4] for s in d['shipments'] if s[3]=='3102'),'OPEN')
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_ambiguous_old_receipt_not_positive_and_current_complete_recovers(self):
        from datetime import timedelta
        from logistics_core.channel_reads import Response
        from test_b35d3_managed_channel_reads import NOW,scope
        with pr._open_workflow(self.ref) as r:
            # Old policy could select equal normalized facts with different
            # receipt IDs. Neither historical receipt is sufficient on its own.
            old=row(receipt='88000',qty=5,confirmed=False);old['productOrder']['remainQuantity']=14
            alternative=row(receipt='88009',qty=5,confirmed=False);alternative['productOrder']['remainQuantity']=14
            times=iter((NOW,NOW+timedelta(seconds=3),NOW+timedelta(seconds=4)))
            def transport(req):
                body={'data':{'contents':[{'content':old}],'pagination':{'page':1,'hasNext':False}}} if req.stream=='NV_CONDITIONAL' else {'data':[alternative]}
                return Response(200,json.dumps(body).encode(),NOW+timedelta(seconds=1))
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',LEGACY):
                q=self.good(r._acquire_channel_reads('NV01',DAY,(scope('NV01','NV_CONDITIONAL',lower=NOW-timedelta(hours=1),upper=NOW),scope('NV01','NV_DETAILS',ids=('3101',))),transport,query_cutoff=NOW,clock=lambda:next(times),apply=True))
            before=self.domain(r)
            self.assertTrue(any(x[3]=='3101' for x in before['order_observations']))
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
                q,calls=self.acquire(r,[row(qty=3)],30)
                self.assertEqual(calls,[('NV_DETAILS',('3101',)),('NV_DETAILS',('3101',))])
                d=self.domain(r);self.assertEqual(d['shipments'][0][4],'HELD')
                c=json.loads(d['order_coverage'][-1][7])['claim_stage_context'][0]
                self.assertEqual(set(c['related_claims']),{'88001'})
                complete=row(qty=3);extra=copy.deepcopy(complete['completedClaims'][0]);extra.update(claimId='88000',requestQuantity=5);complete['completedClaims'].append(extra)
                q,calls=self.acquire(r,[complete],60)
                self.assertEqual(calls,[('NV_DETAILS',('3101',))]);d=self.domain(r)
                self.assertEqual(d['shipments'][0][4],'OPEN');self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],3)
            self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
