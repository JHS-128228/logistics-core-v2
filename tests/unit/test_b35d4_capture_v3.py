"""Raw-backed managed query with isolated synthetic responses."""
import json
import unittest
import shutil
from unittest.mock import patch
from logistics_core import _persistent_backup as backup, order_workflow as flow
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical, _digest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr
from logistics_core.channel_reads import Response
from test_b35d3_managed_channel_reads import scope, NOW, DAY, clock
import test_data04_b3_schema6_managed_integration as fixture
import test_b35_channel_reads as samples

class ManagedV3(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def view(self,r):
        return self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
    def acquire(self,r,scopes,body,offset=0):
        now=NOW+timedelta(seconds=offset)
        times=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        return self.good(r._acquire_channel_reads('CP01',DAY,scopes,
            lambda req: Response(200,json.dumps(body).encode(),now+timedelta(seconds=1)),
            query_cutoff=NOW,clock=lambda:next(times),vendor_id='SYNTHETIC',apply=True))
    def test_empty_real_list(self):
        with pr._open_workflow(self.ref) as r:
            q=self.acquire(r,(scope(),),samples.cp([]))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(self.view(r)['query_read_context'].required_scopes,())
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.view(r)['query_read_context'].checkpoint,1)
    def test_detail_normal_cancel(self):
        s=scope(stream='CP_SHIPMENT_DETAIL',ids=('1001',))
        body=samples.sheet(seqs=('001',))
        body.update(receiver={'name':'SYN CUSTOMER','addr1':'SYN ADDRESS'},deliveryCompanyName='한진택배')
        row=body['orderItems'][0];row.update(shippingCount=13,holdCountForCancel=0,cancelCount=0,externalVendorSkuCode='SYN-ONE')
        with pr._open_workflow(self.ref) as r:
            q=self.acquire(r,(s,),samples.cp(body))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.good(r.order_view('CP01'))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],4)
            row['cancelCount']=6
            q=self.acquire(r,(s,),samples.cp(body),offset=10)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.good(r.order_view('CP01'))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],2)
            e=q['after']['attempts'][-1][0]; target=d['shipments'][0][1];o=flow._observation(d['order_items'][0][3])
            self.assertEqual((o.version,o.remaining_quantity),(2,7))
            start=self.good(r.execute('start_close','CMD_V3_F','CP01',DAY,WorkKind.F,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_V3_FEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('CP01',start['work'],1,target,i,n) for i,n in enumerate(('000000000001','000000000002'),1)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED')
            d=self.good(r.order_view('CP01'))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),d)

    def test_partial_http_error_preserves_independent_plan_and_backup(self):
        s=scope(stream='CP_SHIPMENT_DETAIL',ids=('1001','1002'))
        body=samples.sheet(seqs=('001',))
        body.update(receiver={'name':'SYN CUSTOMER','addr1':'SYN ADDRESS'},deliveryCompanyName='한진택배')
        body['orderItems'][0].update(shippingCount=4,holdCountForCancel=0,cancelCount=0,externalVendorSkuCode='SYN-ONE')
        with pr._open_workflow(self.ref) as r:
            def read(req):
                ok=req.url.endswith('/1001')
                return Response(200 if ok else 503,json.dumps(samples.cp(body) if ok else {'error':'SYN'}).encode(),NOW+timedelta(seconds=1))
            q=self.good(r._acquire_channel_reads('CP01',DAY,(s,),read,query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC',apply=True))
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            d=self.good(r.order_view('CP01'));self.assertEqual(len(d['shipments']),1)
            self.assertEqual(d['shipments'][0][4],'OPEN')
            self.assertTrue(self.view(r)['query_read_context'].required_scopes)
            # P uses exactly the existing close path and leaves the Session open.
            e=q['after']['attempts'][-1][0]; target=d['shipments'][0][1];o=flow._observation(d['order_items'][0][3])
            start=self.good(r.execute('start_close','CMD_V3_P','CP01',DAY,WorkKind.P,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_V3_PEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=(flow.MockBox('CP01',start['work'],1,target,1,'000000000001'),),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'OPEN')
            after=self.good(r.order_view('CP01'))
        h=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path)
        self.assertEqual(len(backup._verify_capture(h)['artifacts']),2)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.good(r.order_view('CP01')),after)
    def test_rehashed_raw_link_cannot_commit(self):
        from logistics_core._channel_capture_v3 import decode_capture_v3
        with pr._open_workflow(self.ref) as r:
            original=r.execute; calls=[]
            def intercept(action,key,*args,**kwargs):
                if action=='finish_query_cycle':
                    forged=json.loads(_canonical(kwargs['capture_v3']))
                    forged['raw']['partitions'][0]['attempts'][0]['status']=503
                    text=_canonical(forged); sha=_digest(text)
                    cap=decode_capture_v3(text,sha)
                    bad=dict(kwargs,capture_v3=forged,capture_sha256=sha,batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),0))
                    rejected=original(action,'CMD_BAD_V3',*args,**bad)
                    self.assertFalse(rejected.ok,rejected); calls.append(rejected)
                return original(action,key,*args,**kwargs)
            with patch.object(r,'execute',side_effect=intercept):
                q=self.acquire(r,(scope(),),samples.cp([]))
            self.assertEqual(len(calls),1);self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
    def test_naver_empty_change_query(self):
        s=scope('NV01','NV_CHANGED',lower=NOW-timedelta(hours=1),upper=NOW)
        with pr._open_workflow(self.ref) as r:
            q=self.good(r._acquire_channel_reads('NV01',DAY,(s,),lambda req:Response(200,json.dumps(samples.changed()).encode(),NOW+timedelta(seconds=1)),query_cutoff=NOW,clock=clock(),apply=True))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))['query_read_context'].checkpoint,1)
            self.assertEqual(self.good(r.order_view('CP01'))['order_coverage'],[])
    def test_naver_unconfirmed_claim_is_not_success(self):
        from test_b35c_channel_observations import nv_row
        s=scope('NV01','NV_DETAILS',ids=('101',))
        row=nv_row(sellerProductCode='SYN-ONE',remainQuantity=7,claimType='CANCEL')
        with pr._open_workflow(self.ref) as r:
            q=self.good(r._acquire_channel_reads('NV01',DAY,(s,),lambda req:Response(200,json.dumps({'data':[row]}).encode(),NOW+timedelta(seconds=1)),query_cutoff=NOW,clock=clock(),apply=True))
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            d=self.good(r.order_view('NV01'))
            self.assertEqual(d['order_coverage'][-1][5],'PARTIAL')
            self.assertFalse(any(s[4]=='OPEN' for s in d['shipments']))
