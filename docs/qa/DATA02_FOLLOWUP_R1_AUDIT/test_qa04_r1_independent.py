"""Independent QA04-R1 tests. Only synthetic inputs, tempfile and mocked HTTP.
Run QA04_PROJECT=/path python -S -m unittest discover -s <this directory> -p test_qa04_r1_independent.py -v
"""
import importlib.util, os, json, tempfile, unittest, hashlib, zipfile, stat
from pathlib import Path
from datetime import datetime
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
ROOT=Path(os.environ['QA04_PROJECT'])
spec=importlib.util.spec_from_file_location('data02_ind',ROOT/'scripts'/'prepare_data02.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
NOW=datetime(2026,12,1,12,tzinfo=m.KST)
class IndependentR1(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve(); self.company=self.root/'synthetic_company'; self.company.mkdir(); self.project=self.root/'project'; self.project.mkdir(); self.run='a'*32
        self.folders={ch:m.mkdir_chain(self.company,'data',ch,'raw','data02',self.run) for ch in m.HOSTS}
        g=patch.object(m.request.OpenerDirector,'open',side_effect=AssertionError('NETWORK FORBIDDEN')); g.start(); self.addCleanup(g.stop)
    def client(self,ch,send):
        creds={'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'SYNTH','COUPANG_SECRET_KEY':'SYNTH'} if ch=='coupang' else {}
        c=m.Client(ch,creds,send,False); c.token='SYNTH'; return c
    def idx(self,ch): return json.loads((self.folders[ch]/'index.json').read_bytes())
    def pair(self):
        def sendc(*a): return 200,b'{"code":200,"data":[]}'
        def sendn(method,url,*a):
            if 'last-changed-statuses' in url: return 200,b'{"data":{"lastChangeStatuses":[]}}'
            if '/product-orders?' in url: return 200,b'{"data":{"contents":[]}}'
            if '/products/search' in url: return 200,b'{"contents":[],"last":true}'
            if 'return-delivery-companies' in url: return 200,b'[]'
            raise AssertionError('unexpected route')
        m.Collection(self.client('coupang',sendc),self.folders['coupang']).collect(NOW)
        c=self.client('naver',sendn)
        with patch.object(c,'authenticate'): m.Collection(c,self.folders['naver']).collect(NOW)
    def test_B01_real_v2_journal_export_no_network(self):
        self.pair(); before={p:p.read_bytes() for f in self.folders.values() for p in f.iterdir()}
        with patch.object(m,'credentials',side_effect=AssertionError),patch.object(m,'transport',side_effect=AssertionError):
            result=m.export_run(self.company,self.project,self.run)
        with zipfile.ZipFile(self.project/'data'/'synthetic'/result['export']) as z:
            self.assertIsNone(z.testzip()); self.assertNotIn('index.json',z.namelist()); self.assertNotIn('TEST',z.read('summary.json').decode())
        self.assertEqual(before,{p:p.read_bytes() for p in before})
    def test_B02_429_after_success_preserves_checkpoint(self):
        seq=iter([(200,b'{"code":200,"data":[],"nextToken":"NEXT"}'),(429,b'PRIVATE_HTTP_BODY')]); c=self.client('coupang',lambda *a:next(seq)); m.Collection(c,self.folders['coupang']).collect(NOW)
        idx=self.idx('coupang'); self.assertEqual((c.calls,idx['state'],idx['stop_reason']),(2,'STOPPED','HTTP_429'))
        rows,counts,_=m.load_collection(self.folders['coupang'],'coupang'); self.assertEqual(len(rows),1); self.assertEqual(counts['c_daily']['RATE_LIMIT_ERROR'],1)
        self.assertNotIn('PRIVATE_HTTP_BODY',json.dumps(idx)); self.assertEqual(idx['events'][1]['params']['nextToken'],'NEXT')
    def test_B03_invalid_server_cursor_does_not_invalidate_verified_prior_response(self):
        # An invalid continuation token must never be sent; the completed request and
        # explicit preflight rejection should remain verifiable without reacquisition.
        calls=[]
        def send(*a):
            calls.append(a); return (200,m.json_bytes({'code':200,'data':[],'nextToken':'BAD\nCURSOR'})) if len(calls)==1 else (200,b'{"code":200,"data":[]}')
        c=self.client('coupang',send); m.Collection(c,self.folders['coupang']).collect(NOW)
        idx=self.idx('coupang'); self.assertEqual(idx['events'][1]['error'],'INVALID_READ_QUERY'); self.assertFalse(idx['events'][1]['attempted']); self.assertEqual(idx['calls'],len(calls))
        self.assertTrue((self.folders['coupang']/'001_c_daily.json').exists())
        rows,_,_=m.load_collection(self.folders['coupang'],'coupang')
        self.assertTrue(rows)
    def test_B04_invalid_envelope_retained_but_not_discovered(self):
        calls=[]
        def send(method,url,*a):
            calls.append(url); return (200,b'{"code":200,"data":{"shipmentBoxId":987654321}}') if len(calls)==1 else (200,b'{"code":200,"data":[]}')
        c=self.client('coupang',send); m.Collection(c,self.folders['coupang']).collect(NOW)
        idx=self.idx('coupang'); self.assertEqual(idx['events'][0]['result'],'UNEXPECTED_ENVELOPE'); self.assertEqual((self.folders['coupang']/idx['events'][0]['file']).read_bytes(),b'{"code":200,"data":{"shipmentBoxId":987654321}}'); self.assertFalse(any('/987654321' in u for u in calls))
        rows,counts,_=m.load_collection(self.folders['coupang'],'coupang'); self.assertEqual(counts['c_daily']['UNEXPECTED_ENVELOPE'],1)
    def test_B05_new_route_type_dynamic_secret_block(self):
        for obj in ({'data':{'lastChangeStatuses':[{'lastChangedType':{'PAYED':'SYNTH'}}]}},{'data':{'lastChangeStatuses':[{'accessToken':'SYNTH'}]}},{'data':{'lastChangeStatuses':[{'receiverAddressChanged':1}]}}):
            self.assertTrue(list(m.path_issues(obj,m.export_schema('n_changed',obj))))
    def test_B06_official_change_codes(self):
        codes='PAY_WAITING PAYED EXCHANGE_OPTION DELIVERY_ADDRESS_CHANGED GIFT_RECEIVED CLAIM_REJECTED DISPATCHED CLAIM_REQUESTED COLLECT_DONE CLAIM_COMPLETED PURCHASE_DECIDED HOPE_DELIVERY_INFO_CHANGED CLAIM_REDELIVERING'.split()
        x={'data':{'lastChangeStatuses':[{'lastChangedType':v} for v in codes+['SYNTH_UNKNOWN']]}}
        self.assertFalse(list(m.path_issues(x,m.export_schema('n_changed',x)))); s=m.Synth([('naver',x)]); y=s.convert(x,'naver'); out=[v['lastChangedType'] for v in y['data']['lastChangeStatuses']]; self.assertEqual(out[:-1],codes); self.assertNotEqual(out[-1],'SYNTH_UNKNOWN'); self.assertEqual(s.unknown_enums,1)
    def test_B07_read_race_diagnostic(self):
        # Diagnostic, not safety pass: read_safe follows a file replaced after checked().
        f=self.root/'approved.json'; f.write_bytes(b'APPROVED'); outside=self.root/'other.json'; outside.write_bytes(b'SYNTH_OUTSIDE'); original=m.checked
        def swap(p,*a,**kw):
            ret=original(p,*a,**kw)
            if p==f: f.unlink(); f.symlink_to(outside)
            return ret
        with patch.object(m,'checked',side_effect=swap): self.assertEqual(m.read_safe(f),b'SYNTH_OUTSIDE')
    def test_B08_publish_race_diagnostic(self):
        # Diagnostic: ZIP checked before publication, but final link can publish a replacement.
        self.pair(); real_link=os.link
        def swap(stage,target,*a,**kw):
            stage.unlink()
            with zipfile.ZipFile(stage,'w') as z: z.writestr('not_approved.json',b'SYNTH_OUTSIDE')
            return real_link(stage,target,*a,**kw)
        with patch.object(m.os,'link',side_effect=swap): result=m.export_run(self.company,self.project,self.run)
        with zipfile.ZipFile(self.project/'data'/'synthetic'/result['export']) as z: self.assertEqual(z.namelist(),['not_approved.json'])
    def test_B09_fractional_collision_diagnostic(self):
        x={'quantity':1.25}; s=m.Synth([('coupang',x)])
        with patch.object(m.secrets,'randbelow',return_value=0): self.assertEqual(s.convert(x,'coupang')['quantity'],1.25)
    def test_B10_local_review_partial_reuses_raw(self):
        f=self.folders['naver']/'001_n_changed.json'; f.write_bytes(b'{"data":{"lastChangeStatuses":[{"SYNTH_PRIVATE_KEY":"SYNTH_PRIVATE_VALUE"}]}}')
        with patch.object(m,'credentials',side_effect=AssertionError),patch.object(m,'transport',side_effect=AssertionError): r=m.local_structure_review(self.company,self.run)
        p=self.company/'data'/'data02_private_review'/r['review']; obj=json.loads(p.read_bytes()); self.assertEqual(obj['channels']['naver']['state'],'UNVERIFIED_PARTIAL_LOCAL_ONLY'); self.assertIn('SYNTH_PRIVATE_KEY',p.read_text()); self.assertNotIn('SYNTH_PRIVATE_VALUE',p.read_text()); self.assertFalse(r['export_created'])
