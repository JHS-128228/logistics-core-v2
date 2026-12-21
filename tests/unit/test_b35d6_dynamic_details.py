"""D6: immutable parent declaration + replay-derived NV detail closure."""
import json
import unittest
from datetime import timedelta
from dataclasses import replace
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_acquisition import (_dynamic_details,_verify_dynamic_plan,_NV_DYNAMIC_POLICY,_CONVERSION)
from logistics_core._day_start_capture import _CapturePartitionV2
from logistics_core.channel_reads import NaverReads,Response,TransportError
from test_b35d3_managed_channel_reads import scope,NOW,DAY,clock
from test_b35d5_naver_ordinary import normal,changed
from test_b35_channel_reads import Fake
import test_data04_b3_schema6_managed_integration as fixture


def window(now=NOW):
    return scope('NV01','NV_CHANGED',lower=now-timedelta(hours=1),upper=now)


def markers(ids):
    return {'data':{'count':len(ids),'lastChangeStatuses':[changed(i)['data']['lastChangeStatuses'][0] for i in ids]}}

class DynamicPlanTests(unittest.TestCase):
    def test_chunk_dedup_and_exact_replay_closure(self):
        base=(_CapturePartitionV2('R00001',window(),_CONVERSION),
              _CapturePartitionV2('R00002',scope('NV01','NV_DETAILS',ids=('101',)),_CONVERSION))
        ids=tuple(str(i) for i in range(101,403))
        a=NaverReads('NV01',Fake(markers((*ids,'101','102')))).changed(NOW-timedelta(hours=1),NOW)
        b=NaverReads('NV01',Fake({'data':[normal()]})).details(('101',))
        results=(('R00001',a),('R00002',b))
        suffix=_dynamic_details('NV01',base,results,_NV_DYNAMIC_POLICY)
        self.assertEqual([len(p.scope.requested_ids) for p in suffix],[300,1])
        self.assertEqual({k for p in suffix for k in p.scope.requested_ids},set(ids)-{'101'})
        _verify_dynamic_plan('NV01',base,base+suffix,results,_NV_DYNAMIC_POLICY)
        for wrong in (base,base+suffix[:-1],base+suffix+(replace(suffix[-1],partition_id='R00005'),),
                      base+(replace(suffix[0],scope=scope('NV01','NV_DETAILS',ids=('999',))),)+suffix[1:]):
            with self.assertRaisesRegex(ValueError,'CHANNEL_DYNAMIC_PLAN_MISMATCH'):
                _verify_dynamic_plan('NV01',base,wrong,results,_NV_DYNAMIC_POLICY)
    def test_no_detail_for_sufficient_later_conditional(self):
        cond=scope('NV01','NV_CONDITIONAL',lower=NOW-timedelta(hours=1),upper=NOW)
        base=(_CapturePartitionV2('R00001',window(),_CONVERSION),_CapturePartitionV2('R00002',cond,_CONVERSION))
        a=NaverReads('NV01',Fake(markers(('101',)))).changed(NOW-timedelta(hours=1),NOW)
        b=NaverReads('NV01',Fake({'data':{'contents':[{'content':normal()}],'pagination':{'page':1,'hasNext':False}}})).conditional(cond.lower,cond.upper)
        self.assertEqual(_dynamic_details('NV01',base,(('R00001',a),('R00002',b)),_NV_DYNAMIC_POLICY),())
    def test_partial_page_keeps_discovered_id(self):
        base=(_CapturePartitionV2('R00001',window(),_CONVERSION),)
        page=markers(('101',));page['data']['more']={'moreFrom':(NOW-timedelta(minutes=30)).isoformat(timespec='milliseconds'),'moreSequence':'101'}
        result=NaverReads('NV01',Fake(page,TransportError('SYN'))).changed(NOW-timedelta(hours=1),NOW)
        self.assertFalse(result.collection_complete)
        suffix=_dynamic_details('NV01',base,(('R00001',result),),_NV_DYNAMIC_POLICY)
        self.assertEqual(tuple(p.scope.requested_ids for p in suffix),(('101',),))
    def test_no_detail_from_empty_discovery(self):
        base=(_CapturePartitionV2('R00001',window(),_CONVERSION),)
        a=NaverReads('NV01',Fake(markers(()))).changed(NOW-timedelta(hours=1),NOW)
        self.assertEqual(_dynamic_details('NV01',base,(('R00001',a),),_NV_DYNAMIC_POLICY),())

class DynamicManagedTests(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def domain(self,r): return self.good(r.order_view('NV01'))
    def test_day_start_discovery_to_detail_to_packing_and_reopen(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append((req.stream,req.ids))
                view=self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))
                self.assertEqual(view['pending_works'][0][6],'RUNNING')
                if req.stream=='NV_DETAILS': self.assertTrue(view['raw_executions'])
                data=markers(('101','101')) if req.stream=='NV_CHANGED' else {'data':[normal()]}
                return Response(200,json.dumps(data).encode(),NOW+timedelta(seconds=1))
            report=r._day_start_channel_reads('NV01',DAY,(window(),),transport,query_cutoff=NOW,clock=clock())
            self.assertEqual(report.status,'OPENED',report)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_DETAILS',('101',))])
            d=self.domain(r); self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],4)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.domain(r),d)
    def test_earlier_conditional_same_fact_does_not_defeat_later_detail(self):
        calls=[]
        cond=scope('NV01','NV_CONDITIONAL',lower=NOW-timedelta(hours=1),upper=NOW)
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append(req.stream)
                if req.stream=='NV_CONDITIONAL': data={'data':{'contents':[{'content':normal()}],'pagination':{'page':1,'hasNext':False}}}
                elif req.stream=='NV_CHANGED': data=markers(('101',))
                else: data={'data':[normal()]}
                return Response(200,json.dumps(data).encode(),NOW+timedelta(seconds=1))
            report=r._day_start_channel_reads('NV01',DAY,(cond,window()),transport,query_cutoff=NOW,clock=clock())
            self.assertEqual(report.status,'OPENED',report)
            self.assertEqual(calls,['NV_CONDITIONAL','NV_CHANGED','NV_DETAILS'])
            d=self.domain(r);self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],4)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_predeclared_detail_runs_after_discovery_without_duplicate(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append((req.stream,req.ids))
                data=markers(('101',)) if req.stream=='NV_CHANGED' else {'data':[normal()]}
                return Response(200,json.dumps(data).encode(),NOW+timedelta(seconds=1))
            report=r._day_start_channel_reads('NV01',DAY,(scope('NV01','NV_DETAILS',ids=('101',)),window()),transport,query_cutoff=NOW,clock=clock())
            self.assertEqual(report.status,'OPENED',report)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_DETAILS',('101',))])
            self.assertEqual(json.loads(self.domain(r)['shipments'][0][6])['plan']['box_count'],4)
    def test_rehashed_policy_removal_cannot_apply(self):
        from logistics_core._channel_capture_v3 import decode_capture_v3
        from logistics_core.operation_store import _canonical,_digest
        with pr._open_workflow(self.ref) as r:
            original=r.execute; rejected=[]
            def intercept(action,key,*args,**kw):
                if action=='finish_query_cycle':
                    forged=json.loads(_canonical(kw['capture_v3']))
                    self.assertEqual(forged['raw'].pop('dynamic_detail_policy'),_NV_DYNAMIC_POLICY)
                    text=_canonical(forged); sha=_digest(text); cap=decode_capture_v3(text,sha)
                    bad=dict(kw,capture_v3=forged,capture_sha256=sha,
                             batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),0))
                    result=original(action,'CMD_BAD_DYNAMIC',*args,**bad)
                    self.assertFalse(result.ok,result);rejected.append(result)
                return original(action,key,*args,**kw)
            def transport(req):
                data=markers(('101',)) if req.stream=='NV_CHANGED' else {'data':[normal()]}
                return Response(200,json.dumps(data).encode(),NOW+timedelta(seconds=1))
            with patch.object(r,'execute',side_effect=intercept):
                result=r._acquire_channel_reads('NV01',DAY,(window(),),transport,query_cutoff=NOW,clock=clock(),apply=True)
            self.assertTrue(result.ok,result);self.assertEqual(len(rejected),1)
            self.assertEqual(json.loads(self.domain(r)['shipments'][0][6])['plan']['box_count'],4)
    def test_partial_detail_next_day_retries_original_id(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append((req.stream,req.ids))
                if req.stream=='NV_DETAILS':return Response(503,b'{}',NOW+timedelta(seconds=1))
                return Response(200,json.dumps(markers(('101',))).encode(),NOW+timedelta(seconds=1))
            report=r._day_start_channel_reads('NV01',DAY,(window(),),transport,query_cutoff=NOW,clock=clock())
            self.assertEqual(report.status,'OPEN_PARTIAL',report)
            view=self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))
            self.assertIn(scope('NV01','NV_DETAILS',ids=('101',)),view['query_read_context'].required_scopes)
        later=NOW+timedelta(days=1);day=DAY+timedelta(days=1)
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append((req.stream,req.ids))
                data=markers(()) if req.stream=='NV_CHANGED' else {'data':[normal()]}
                # Prior change range must also be re-read; return the actual
                # old discovery only for the original window.
                if req.stream=='NV_CHANGED' and dict(req.params)['lastChangedFrom']!=dict(NaverReads('NV01',Fake(markers(()))).changed(later-timedelta(hours=1),later).attempts[0].request.params)['lastChangedFrom']:
                    data=markers(('101',))
                return Response(200,json.dumps(data).encode(),later+timedelta(seconds=1))
            times=iter((later,later+timedelta(seconds=3),later+timedelta(seconds=4)))
            report=r._day_start_channel_reads('NV01',day,(window(later),),transport,query_cutoff=later,clock=lambda:next(times))
            self.assertEqual(report.status,'OPENED',report)
            self.assertEqual([ids for stream,ids in calls if stream=='NV_DETAILS'],[('101',),('101',)])
            view=self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))
            self.assertEqual(view['query_read_context'].required_scopes,())
            self.assertEqual([(s[2],s[3]) for s in view['sessions']],[(DAY.isoformat(),'CLOSED'),(day.isoformat(),'OPEN')])
