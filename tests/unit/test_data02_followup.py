"""Follow-up test fixtures use invented IDs, local temporary files, and mock transport."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import data02_followup as f
import prepare_data02 as d
NOW=datetime(2026,12,1,12,tzinfo=d.KST)

CORDER={'shipmentBoxId':101,'orderId':201,'orderItems':[{'sellerProductId':301,'externalVendorSkuCode':'SYNTH-SKU'}], 'receiver':{'sellerProductId':999999,'shipmentBoxId':999999}}
NORDER={'productOrderId':'501','orderId':'999999','groupProductId':999999,'content':{'order':{'orderId':'601'},'productOrder':{'productOrderId':'501','originalProductId':'701','productId':'801','groupProductId':901},'receiver':{'orderId':'999999'}}}

class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve(); self.sent=[]
        guard=patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)

    def client(self,ch,send=None):
        c=d.Client(ch,{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'x','COUPANG_SECRET_KEY':'x'} if ch=='coupang' else {},send or self.transport,False,call_limit=f.LIMIT)
        if ch=='naver':
            def auth():
                c._send('POST','/external/v1/oauth2/token','',{},b'SYNTH'); c.token='SYNTH'
            c.authenticate=auth
        return c

    def transport(self,method,url,headers,body):
        self.sent.append((method,url,body)); p=urlsplit(url); path=p.path; q=parse_qs(p.query)
        if 'oauth2/token' in path: return 200,b'{"access_token":"SYNTH"}'
        if 'api-gateway.coupang.com' in url:
            if path.endswith('/seller-products'):
                n=int(q.get('nextToken',['1'])[0]); data=[{'sellerProductId':300+n+i*100,'items':[{'externalVendorSkuCode':f'SKU-{i}-{n}'}]} for i in range(10)]
                return 200,d.json_bytes({'code':200,'data':data,**({'nextToken':str(n+1)} if n<20 else {})})
            if '/seller-products/' in path and '/external-vendor-sku-codes/' not in path:
                sid=path.split('/seller-products/')[1].split('/')[0]; data={'sellerProductId':int(sid),'items':[{'externalVendorSkuCode':'SYNTH-SKU-'+sid}]}
            elif path.endswith('/returnRequests'):
                kind=q['cancelType'][0]
                data=[{'receiptId':401 if kind=='CANCEL' else 403,'receiptType':kind}]
            elif path.endswith('/returnWithdrawRequests'): data=[{'cancelId':402}]
            elif path.endswith('/exchangeRequests') or path.endswith('/returnWithdrawList') or '/returnRequests/' in path or path.endswith('/history') or path.endswith('/ordersheets') or '/external-vendor-sku-codes/' in path: data=[]
            elif '/ordersheets/' in path: data=CORDER
            else: raise AssertionError('unexpected route')
            return 200,d.json_bytes({'code':200,'data':data})
        if path.endswith('/product-order-ids'): obj={'data':['502']}
        elif path.endswith('/product-orders/query'): obj={'data':[{'order':{'orderId':'601'},'productOrder':{'productOrderId':'501','originalProductId':'701','productId':'801','groupProductId':901}}]}
        elif path.endswith('/products/search'):
            page=json.loads(body)['page']; obj={'contents':[{'originProductNo':700+page+i*100,'groupProductNo':900+page+i*100,'channelProducts':[{'channelProductNo':800+page+i*100,'categoryId':str(30000+i)}]} for i in range(10)],'totalPages':20,'last':page==20}
        elif '/origin-products/' in path or '/channel-products/' in path: obj={'originProduct':{'leafCategoryId':'30000','deliveryInfo':{'deliveryBundleGroupId':123}},'groupProduct':{'groupProductNo':901}}
        elif '/standard-group-products/' in path: obj={'groupProduct':{'leafCategoryId':'30000'}}
        elif '/bundle-groups/' in path: obj={'deliveryBundleGroup':{}}
        elif path.endswith('/standard-purchase-option-guides'): obj={'useOptionYn':True,'optionGuides':[]}
        elif path.endswith('/standard-options'): obj={'optionSetRequired':True}
        elif path.endswith('/return-delivery-companies'): obj=[]
        else: raise AssertionError('unexpected route')
        return 200,d.json_bytes(obj)

    def rows(self,ch):
        if ch=='coupang': return [(ch,'c_daily',{'code':200,'data':[CORDER]}, {})]
        return [(ch,'n_conditional',{'data':{'contents':[NORDER]}},{})]

    def run_collection(self,ch,send=None,rows=None):
        folder=self.root/ch; folder.mkdir(); c=self.client(ch,send)
        col=f.Followup(c,folder,self.rows(ch) if rows is None else rows,set())
        col.collect(NOW)
        d.load_collection(folder,ch)
        return col

    def test_coupang_all_routes_and_budgets(self):
        col=self.run_collection('coupang'); s=col.summary()
        self.assertEqual(set(e['route'] for e in col.events),set(col.groups))
        self.assertLessEqual(s['calls'],60); self.assertEqual(s['calls'],len(self.sent))
        self.assertTrue(all(n<=f.BUDGETS['coupang'][g] for g,n in s['spent'].items()))
        self.assertEqual(sum(s['spent'].values()),s['calls'])
        self.assertNotIn('999999',str(self.sent)); self.assertNotIn('SYNTH',json.dumps(s))
        self.assertEqual(len(col.keys),len(col.events))
        self.assertLess([e['route'] for e in col.events].index('c_summary'),[e['route'] for e in col.events].index('c_products')+4)

    def test_naver_all_routes_and_auth_budget(self):
        col=self.run_collection('naver'); s=col.summary()
        self.assertEqual(set(e['route'] for e in col.events),set(col.groups)); self.assertEqual(s['auth_calls'],1)
        self.assertEqual(s['calls'],len(self.sent)); self.assertLessEqual(s['calls'],60)
        self.assertTrue(all(n<=f.BUDGETS['naver'][g] for g,n in s['spent'].items()))
        self.assertEqual(sum(s['spent'].values()),s['calls'])
        self.assertNotIn('999999',str(self.sent)); self.assertNotIn('601',json.dumps(s))
        self.assertEqual(next(e['target'] for e in col.events if e['route']=='n_order_ids'),'601')
        body=next(e['body'] for e in col.events if e['route']=='n_details'); self.assertEqual(body,{'productOrderIds':['501','502']})

    def test_missing_prereq_explicit(self):
        def send(method,url,*args):
            if '/seller-products' in url or '/return' in url or '/exchangeRequests' in url: return 200,b'{"code":200,"data":[]}'
            raise AssertionError('unexpected call')
        col=self.run_collection('coupang',send,rows=[]); summary=col.summary()['routes']
        for route in ('c_shipment','c_order','c_history','c_return','c_withdraw_ids','c_product','c_partial','c_summary'):
            self.assertEqual(summary[route],{'MISSING_PREREQUISITE':1})

    def test_401_429_immediate_stop(self):
        for status in (401,429):
            with self.subTest(status=status):
                folder=self.root/str(status); folder.mkdir(); c=self.client('coupang',lambda *a:(status,b'PRIVATE'))
                col=f.Followup(c,folder,self.rows('coupang'),set()); col.collect(NOW)
                self.assertEqual(c.calls,1); self.assertEqual(col.halted,f'HTTP_{status}'); d.load_collection(folder,'coupang')

    def test_three_failures_stop(self):
        col=self.run_collection('coupang',lambda *a:(503,b'PRIVATE'))
        self.assertEqual(col.client.calls,3); self.assertEqual(col.halted,'CONSECUTIVE_FAILURES')

    def test_group_budget_not_transferred(self):
        folder=self.root/'group'; folder.mkdir(); c=self.client('coupang',lambda *a:(200,b'{"code":200,"data":{}}'))
        col=f.Followup(c,folder,[],set())
        for i in range(1,15): col.get('c_shipment',target=i)
        self.assertEqual(c.calls,9); self.assertEqual(col.summary()['routes']['c_shipment']['LIMIT_REACHED'],1)
        col.get('c_product',target=1); self.assertEqual(c.calls,10); self.assertEqual(col.spent['products'],1)

    def test_all_group_budgets_exhaustion_including_auth(self):
        for ch in d.HOSTS:
            with self.subTest(channel=ch):
                folder=self.root/ch; folder.mkdir()
                def send(method,url,*args):
                    if 'oauth2/token' in url: return 200,b'{}'
                    if ch=='coupang':
                        return 200,d.json_bytes({'code':200,'data':[] if 'returnRequests' in url else {}})
                    if 'product-order-ids' in url: return 200,b'{"data":[]}'
                    if 'bundle-groups' in url: return 200,b'{"deliveryBundleGroup":{}}'
                    return 200,b'{"originProduct":{}}'
                c=self.client(ch,send); col=f.Followup(c,folder,[],set())
                if ch=='naver':
                    c.authenticate(); col.auth_calls=1; col.spent['orders']=1
                routes={'coupang':{'orders':'c_shipment','claims':'c_return','products':'c_product'},
                        'naver':{'orders':'n_order_ids','products':'n_origin','policy':'n_bundle'}}[ch]
                for group,route in routes.items():
                    for v in range(1,f.BUDGETS[ch][group]+3): col.get(route,target=v)
                self.assertEqual(c.calls,60)
                self.assertEqual(dict(col.spent),f.BUDGETS[ch])
                for route in routes.values(): self.assertEqual(col.reasons[route],'LIMIT_REACHED')

    def test_duplicate_old_and_new_failures_not_retried(self):
        folder=self.root/'dup'; folder.mkdir(); c=self.client('coupang',lambda *a:(404,b''))
        key=f.request_key('c_shipment',101,{}); col=f.Followup(c,folder,[],{key})
        col.get('c_shipment',target='101'); col.get('c_shipment',target=102); col.get('c_shipment',target='102')
        self.assertEqual(c.calls,1); self.assertEqual(col.skipped['c_shipment'],2)
        for r in ('c_daily','c_inventory','c_invoice','n_details'):
            with self.assertRaisesRegex(d.Stop,'FOLLOWUP_ROUTE_FORBIDDEN'): col.get(r)

    def test_batch_duplicate_normalized(self):
        self.assertEqual(f.request_key('n_details',body={'productOrderIds':['1','2']}),f.request_key('n_details',body={'productOrderIds':['2','1']}))
        self.assertEqual(f.request_key('c_products',params={'nextToken':7}),f.request_key('c_products',params={'nextToken':'7'}))

    def test_invalid_cursor_journal_is_reusable(self):
        def send(method,url,*args):
            if urlsplit(url).path.endswith('/seller-products'): return 200,b'{"code":200,"data":[],"nextToken":"BAD\\nCURSOR"}'
            return self.transport(method,url,*args)
        col=self.run_collection('coupang',send); e=next(e for e in col.events if e.get('preflight_rejected'))
        self.assertEqual(e['error'],'INVALID_READ_QUERY'); self.assertFalse(e['attempted'])

    def test_pilot_immutable_and_vendor_mismatch(self):
        folder=self.root/'pilot'; folder.mkdir(); sent=[]
        def send(*a):
            sent.append(a); return (403,b'PRIVATE') if len(sent)==3 else (200,d.json_bytes({'code':200,'data':[CORDER]}))
        c=d.Client('coupang',{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'x','COUPANG_SECRET_KEY':'x'},send,False,call_limit=10)
        col=d.Collection(c,folder); col.collect(NOW)
        snapshot={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
        rows,keys,errors=f.load_pilot(folder,'coupang','TEST')
        self.assertEqual((len(rows),len(keys),errors),(9,10,{'HTTP_403':1}))
        with self.assertRaisesRegex(d.Stop,'PILOT_VENDOR_MISMATCH'): f.load_pilot(folder,'coupang','OTHER')
        self.assertEqual(snapshot,{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()})
        p=next(folder.glob('*_c_daily.json')); p.write_bytes(b'{}')
        with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): f.load_pilot(folder,'coupang','TEST')

    def test_auth_failure_keeps_index(self):
        folder=self.root/'auth'; folder.mkdir(); c=self.client('naver',lambda *a:(401,b'')); col=f.Followup(c,folder,[],set())
        with self.assertRaisesRegex(d.Stop,'HTTP_401'): col.collect(NOW)
        idx=json.loads((folder/'index.json').read_bytes()); self.assertEqual((idx['auth_calls'],idx['calls'],idx['stop_reason']),(1,1,'HTTP_401')); d.load_collection(folder,'naver')

    def test_prior_gate_and_followup_locked_before_access(self):
        with patch.object(f,'run_live',side_effect=AssertionError) as live, patch.object(d,'preflight',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(f.main(['--collect-followup','a'*32,'--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']),2)
            live.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())['reason'],'FOLLOWUP_NOT_AUTHORIZED')
        with patch.object(d,'run_live',side_effect=AssertionError) as live,contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(d.main(['--collect','--qa04-reviewed','--allow-live-read','--confirm-private-storage']),2); live.assert_not_called()

    def test_error_code_does_not_echo_private_text(self):
        self.assertEqual(f.error_code('PRIVATE123'),'OTHER_ERROR'); self.assertEqual(f.error_code('HTTP_400'),'HTTP_400')

    def test_inspection_requires_storage_confirmation(self):
        with patch.object(f,'read_pilots',side_effect=AssertionError) as read,contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.main(['--inspect-pilot','a'*32]),2); read.assert_not_called()

    def test_once_marker_exclusive_and_old_files_preserved(self):
        company=self.root/'CompanyData'; project=self.root/'project'; project.mkdir(); company.mkdir(); prior={}
        for ch in d.HOSTS:
            folder=d.mkdir_chain(company,'data',ch,'raw','data02','a'*32); (folder/'SYNTH').write_bytes(b'SYNTH'); prior[ch]=(self.rows(ch),set(),{})
        # Stop before any network call after first exclusive claim; same pilot cannot claim again.
        with patch.object(f,'FOLLOWUP_ENABLED',True),patch.object(d,'preflight'),patch.object(d,'credentials',return_value={}),patch.object(f,'read_pilots',return_value=prior),patch.object(d,'windows_parent_guard',return_value=contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d.Client,'__init__',side_effect=RuntimeError('synthetic stop')),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError): f.run_live(project,company,'a'*32)
            with self.assertRaises(FileExistsError): f.run_live(project,company,'a'*32)
        self.assertEqual((company/'data'/'coupang'/'raw'/'data02'/('a'*32)/'SYNTH').read_bytes(),b'SYNTH')

if __name__=='__main__': unittest.main()
