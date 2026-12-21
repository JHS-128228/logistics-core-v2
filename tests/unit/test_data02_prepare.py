"""Isolated fixture tests. No operating data, credentials or external network."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json, zipfile, contextlib, io, hashlib
from datetime import datetime

spec=importlib.util.spec_from_file_location('prepare_data02',Path(__file__).resolve().parents[2]/'scripts'/'prepare_data02.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class TestData02(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve(); self.project=self.root/'logistics_core_project'; self.project.mkdir()
        self.company=self.root/'CompanyData'; self.company.mkdir()
        self.run='a'*32
        self.folders={ch:m.mkdir_chain(self.company,'data',ch,'raw','data02',self.run) for ch in m.HOSTS}
    def put(self,ch,items):
        events=[]
        for i,(route,obj,extra) in enumerate(items,1):
            f=f'{i:03d}_{route}.json'; raw=m.json_bytes(obj)
            m.write_new(self.folders[ch]/f,raw)
            events.append({'route':route,'result':'RECEIVED','file':f,'sha256':hashlib.sha256(raw).hexdigest(),**extra})
        m.write_new(self.folders[ch]/'index.json',m.json_bytes({'channel':ch,'events':events,'calls':len(events)}))
    def fixtures(self,extra=None):
        c={'code':200,'data':[{'orderId':123456789,'vendorItemId':9988776655,'externalVendorSkuCode':'PRIVATE_SKU_ABC','receiver':{'name':'PRIVATE_PERSON_ABC','address':'PRIVATE_ADDR_ABC','safeNumber':'PRIVATE_TEL_ABC'},'status':'ACCEPT','orderedAt':'2026-11-15T09:00:00+09:00','quantity':3}]}
        if extra:c['data'][0].update(extra)
        self.put('coupang', [('c_daily',c,{}),('c_product',{'code':'SUCCESS','data':{'sellerProductId':445566,'sellerItemId':9988776655,'amountInStock':987654321,'salePrice':333330}}, {'target':'445566'})])
        self.put('naver', [('n_conditional',{'data':{'contents':[{'productOrderId':'123456789','orderId':'123456789','productOrderStatus':'PAYED','quantity':2,'sellerProductCode':'PRIVATE_SKU_ABC'}]}},{}),('n_order_ids',{'data':['123456789']},{'target':'123456789'})])
    def export(self):
        result=m.export_run(self.company,self.project,self.run)
        with zipfile.ZipFile(self.project/'data'/'synthetic'/result['export']) as z:
            self.assertIsNone(z.testzip()); return {n:json.loads(z.read(n)) for n in z.namelist()}
    def test_all_routes_fixed(self):
        self.assertEqual(len(m.ROUTES),26)
        self.assertEqual({r for r,s in m.ROUTES.items() if s[1]=='POST'},{'n_details','n_products','c_withdraw_ids'})
        with self.assertRaises(m.Stop): m.route_request('n_confirm')
    def test_reject_path_injection(self):
        for t in ('../confirm','12/dispatch','12%2Fconfirm','https://bad', 'a?x=1'):
            with self.assertRaises(m.Stop): m.route_request('n_origin',target=t)
            with self.assertRaises(m.Stop): m.route_request('c_summary',target=t)
    def test_reject_vendor_and_body(self):
        with self.assertRaises(m.Stop): m.route_request('c_daily','a/b')
        with self.assertRaises(m.Stop): m.route_request('n_origin',target='123',body={})
        with self.assertRaises(m.Stop): m.route_request('n_details',body={'productOrderIds':['12'],'confirm':True})
        with self.assertRaises(m.Stop): m.route_request('n_products',body={'page':1,'size':1,'salePrice':1})
        with self.assertRaises(m.Stop): m.route_request('c_products','ABC',params={'vendorId':'OTHER'})
    def test_hmac_query(self):
        seen=[]
        def send(method,url,headers,body): seen.append((method,url,headers,body)); return 200,b'{"code":200,"data":[]}'
        c=m.Client('coupang',{'COUPANG_ACCESS_KEY':'test','COUPANG_SECRET_KEY':'test','COUPANG_VENDOR_ID':'TEST'},send,False)
        c.call('c_daily',params={'createdAtFrom':'2026-12-01+09:00','status':'ACCEPT'})
        self.assertEqual(seen[0][0],'GET'); self.assertIn('%2B09%3A00',seen[0][1]); self.assertIn('signature=',seen[0][2]['Authorization']); self.assertIsNone(seen[0][3])
    def test_channel_mismatch_and_budget(self):
        c=m.Client('naver',{},lambda *a:self.fail('network'),False); c.token='TEST'
        with self.assertRaises(m.Stop): c.call('c_daily')
        c.calls=m.MAX_CALLS
        with self.assertRaisesRegex(m.Stop,'BUDGET'): c.call('n_products',body={'page':1,'size':10})
    def test_collect_coupang_mock_all_types(self):
        def send(method,url,headers,body):
            self.assertTrue(url.startswith(m.HOSTS['coupang']+'/')); self.assertEqual(method,'POST' if url.endswith('/returnWithdrawList') else 'GET')
            return 200,m.json_bytes({'code':200,'data':[{'orderId':123,'shipmentBoxId':123,'receiptId':123,'sellerProductId':123,'vendorItemId':123,'externalVendorSkuCode':'SKU_1'}]})
        c=m.Client('coupang',{'COUPANG_ACCESS_KEY':'x','COUPANG_SECRET_KEY':'x','COUPANG_VENDOR_ID':'TEST'},send,False)
        coll=m.Collection(c,self.folders['coupang']); coll.collect(datetime(2026,12,1,12,tzinfo=m.KST))
        self.assertEqual({e['route'] for e in coll.events},{r for r,s in m.ROUTES.items() if s[0]=='coupang'})
        self.assertLessEqual(c.calls,m.MAX_CALLS)
    def test_collect_naver_mock_all_types(self):
        seen=[]
        def send(method,url,headers,body):
            self.assertTrue(url.startswith(m.HOSTS['naver']+'/')); seen.append((method,url))
            if url.endswith('/products/search'): obj={'contents':[{'originProductNo':123,'groupProductNo':789,'channelProducts':[{'channelProductNo':456,'categoryId':'12345'}]}],'last':True}
            elif '/v2/products/' in url: obj={'originProduct':{'name':'TEST','deliveryBundleGroupId':42}}
            elif '/standard-group-products/' in url: obj={'groupProduct':{'name':'TEST'}}
            elif '/bundle-groups/' in url: obj={'deliveryBundleGroup':{'deliveryBundleGroupId':42}}
            elif '/standard-purchase-option-guides?' in url: obj={'useOptionYn':True,'optionGuides':[]}
            elif '/standard-options?' in url: obj={'optionSetRequired':False}
            elif url.endswith('/return-delivery-companies'): obj=[]
            elif '/last-changed-statuses?' in url: obj={'data':{'lastChangeStatuses':[{'orderId':'123','productOrderId':'123'}]}}
            elif '/product-orders?' in url: obj={'data':{'contents':[{'orderId':'123','productOrderId':'123'}]}}
            elif url.endswith('/product-order-ids'): obj={'data':['123']}
            else: obj={'data':[{'orderId':'123','productOrderId':'123'}]}
            return 200,m.json_bytes(obj)
        c=m.Client('naver',{},send,False); c.token='TEST'
        with patch.object(c,'authenticate'):
            coll=m.Collection(c,self.folders['naver']); coll.collect(datetime(2026,12,1,12,tzinfo=m.KST))
        self.assertEqual({e['route'] for e in coll.events},{r for r,s in m.ROUTES.items() if s[0]=='naver'})
        self.assertEqual({u.split('/external/')[1] for method,u in seen if method=='POST'},{'v1/products/search','v1/pay-order/seller/product-orders/query'})
    def test_http_error_not_empty_and_no_raw_error(self):
        c=m.Client('naver',{},lambda *a:(403,b'PRIVATE ERROR'),False); c.token='TEST'
        coll=m.Collection(c,self.folders['naver']); self.assertIsNone(coll.get('n_products',body={'page':1,'size':10}))
        self.assertEqual(coll.events[0]['result'],'FAILED'); self.assertEqual(coll.events[0]['error'],'HTTP_403'); self.assertEqual(list(self.folders['naver'].iterdir()),[])
    def test_strict_json(self):
        for raw in (b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e999}',b'{'):
            with self.assertRaises(m.Stop): m.strict_json(raw)
    def test_synthetic_export_no_source_values_or_files(self):
        self.fixtures(); before={p:p.read_bytes() for f in self.folders.values() for p in f.iterdir()}; out=self.export(); body=json.dumps(out)
        for v in ('PRIVATE_PERSON_ABC','PRIVATE_ADDR_ABC','PRIVATE_TEL_ABC','PRIVATE_SKU_ABC','123456789','9988776655','987654321','333330','2026-11-15','sha256','index.json'):
            self.assertNotIn(v,body)
        self.assertEqual(before,{p:p.read_bytes() for p in before}); self.assertIn('ACCEPT',body); self.assertIn('PAYED',body)
        self.assertEqual(len(out),5); self.assertEqual(out['summary.json']['responses'],4)
    def test_alias_link_and_channel_isolation(self):
        self.fixtures(); out=self.export()
        order=out['coupang/c_daily/001.json']['response']['data'][0]
        inv=out['coupang/c_product/002.json']
        self.assertEqual(order['vendorItemId'],inv['response']['data']['sellerItemId'])
        self.assertEqual(str(inv['response']['data']['sellerProductId']),inv['request_identity']['sellerProductId'])
        n=out['naver/n_conditional/003.json']['response']['data']['contents'][0]
        nids=out['naver/n_order_ids/004.json']; self.assertEqual(n['productOrderId'],nids['response']['data'][0]); self.assertEqual(n['orderId'],nids['request_identity']['orderId'])
        self.assertNotEqual(str(order['orderId']),n['orderId']); self.assertNotEqual(n['orderId'],n['productOrderId'])
    def test_unknown_dynamic_field_blocks_all_export(self):
        self.fixtures({'PRIVATE_DYNAMIC_KEY_123':'secret'})
        with self.assertRaisesRegex(m.Stop,'UNCLASSIFIED'): self.export()
        self.assertFalse((self.project/'data').exists())
        self.assertEqual(len(list((self.company/'data'/'data02_private_review').iterdir())),1)
    def test_secret_key_blocks_export(self):
        self.fixtures({'access_token':'SECRET'})
        with self.assertRaisesRegex(m.Stop,'UNCLASSIFIED'): self.export()
    def test_unknown_enum_not_retained(self):
        s=m.Synth([('naver',{'status':'SECRET_STATUS'})]); out=s.convert({'status':'SECRET_STATUS'},'naver')
        self.assertNotEqual(out['status'],'SECRET_STATUS'); self.assertEqual(s.unknown_enums,1)
    def test_shape_types_dates_and_order(self):
        obj={'createdAt':'2026-10-03T09:00:00+09:00','modifiedAt':'2026-10-03T10:00:00+09:00','data':[None,'',True,False,1,1.5,-2.5,0]}
        out=m.Synth([('naver',obj)]).convert(obj,'naver')
        self.assertEqual([type(x) for x in obj['data']],[type(x) for x in out['data']]); self.assertEqual(out['data'][:4],obj['data'][:4]); self.assertLess(out['data'][6],0)
        self.assertEqual(datetime.fromisoformat(out['modifiedAt'])-datetime.fromisoformat(out['createdAt']),datetime.fromisoformat(obj['modifiedAt'])-datetime.fromisoformat(obj['createdAt']))
    def test_raw_modified_blocks_replay(self):
        self.fixtures(); (self.folders['coupang']/'001_c_daily.json').write_bytes(b'{}')
        with self.assertRaisesRegex(m.Stop,'RAW_CHANGED'): self.export()
    def test_unexpected_raw_file_blocks(self):
        self.fixtures(); (self.folders['naver']/'secret.env').write_text('PRIVATE')
        with self.assertRaisesRegex(m.Stop,'UNEXPECTED_RAW_FILES'): self.export()
    def test_unfinished_run_blocks(self):
        self.put('coupang', [('c_daily',{'code':200,'data':[]},{})])
        with self.assertRaises((m.Stop,OSError)): self.export()
    def test_hardlink_refusal(self):
        self.fixtures(); import os
        p=self.folders['coupang']/'001_c_daily.json'; os.link(p,self.root/'hardlink')
        with self.assertRaisesRegex(m.Stop,'UNSAFE_PATH'): self.export()
    def test_default_gate_no_access(self):
        with patch.object(m,'LIVE_ENABLED',False), patch.object(m,'run_live',side_effect=AssertionError), patch.object(m,'export_run',side_effect=AssertionError), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(m.main(['--collect','--allow-live-read','--qa04-reviewed']),2)
            self.assertEqual(m.main(['--replay',self.run,'--qa04-reviewed']),2)
            self.assertEqual(m.main(['--plan']),0)
    def test_replay_no_network(self):
        self.fixtures()
        with patch.object(m,'transport',side_effect=AssertionError),patch.object(m,'credentials',side_effect=AssertionError):
            self.export(); self.export()
        self.assertEqual(len(list((self.project/'data'/'synthetic').glob('*.zip'))),2)

    def test_naver_auth_not_saved(self):
        import sys, types
        seen=[]
        fake=types.SimpleNamespace(hashpw=lambda password,salt: b'FAKE_SIGNATURE')
        def send(method,url,headers,body):
            seen.append((method,url,headers,body))
            return 200,b'{"access_token":"PRIVATE_TOKEN","token_type":"Bearer","expires_in":3600}'
        c=m.Client('naver',{'NAVER_CLIENT_ID':'TEST_ID','NAVER_CLIENT_SECRET':'TEST_SECRET'},send,False)
        with patch.dict(sys.modules,{'bcrypt':fake}): c.authenticate()
        self.assertEqual(c.token,'PRIVATE_TOKEN'); self.assertEqual(c.calls,1)
        self.assertEqual(seen[0][0],'POST'); self.assertEqual(seen[0][1],m.HOSTS['naver']+'/external/v1/oauth2/token')
        self.assertIn(b'type=SELF',seen[0][3]); self.assertFalse(any(self.folders['naver'].iterdir()))
    def test_redirect_handler_denies(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,'',{},'https://bad'))
    def test_null_data_not_empty(self):
        c=m.Client('coupang',{'COUPANG_ACCESS_KEY':'test','COUPANG_SECRET_KEY':'test','COUPANG_VENDOR_ID':'TEST'},lambda *a:(200,b'{"code":200,"data":null}'),False)
        coll=m.Collection(c,self.folders['coupang'])
        self.assertIsNone(coll.get('c_daily',params={'status':'ACCEPT'})); self.assertEqual(coll.events[0]['result'],'UNEXPECTED_ENVELOPE')
    def test_business_error_saved_privately(self):
        c=m.Client('coupang',{'COUPANG_ACCESS_KEY':'test','COUPANG_SECRET_KEY':'test','COUPANG_VENDOR_ID':'TEST'},lambda *a:(200,b'{"code":400,"message":"PRIVATE_ERROR"}'),False)
        coll=m.Collection(c,self.folders['coupang']); self.assertIsNone(coll.get('c_daily'))
        self.assertEqual(coll.events[0]['result'],'BUSINESS_ERROR'); self.assertIn(b'PRIVATE_ERROR',(self.folders['coupang']/coll.events[0]['file']).read_bytes())

    def test_withdraw_post_strict_body(self):
        ch,method,path,query,body=m.route_request('c_withdraw_ids','TEST',body={'cancelIds':[1,2]})
        self.assertEqual((ch,method,query),('coupang','POST',''))
        self.assertTrue(path.endswith('/returnWithdrawList')); self.assertEqual(json.loads(body),{'cancelIds':[1,2]})
        for bad in (None,{}, {'cancelIds':[]},{'cancelIds':[True]}, {'cancelIds':['1']},{'cancelIds':[1,1]}, {'cancelIds':[0]}, {'cancelIds':list(range(1,52))},{'cancelIds':[1],'approval':True}):
            with self.subTest(bad=bad), self.assertRaises(m.Stop): m.route_request('c_withdraw_ids','TEST',body=bad)
    def test_excluded_routes_not_callable(self):
        for route in (*m.NOT_ROUTED,'n_confirm','n_dispatch','c_ack','c_invoice','n_bundle_create'):
            self.assertNotIn(route,m.ROUTES)
            with self.assertRaises(m.Stop): m.route_request(route)
    def test_new_naver_read_targets(self):
        for route,key in [('n_group','groupProductNo'),('n_bundle','deliveryBundleGroupId')]:
            self.assertEqual(m.ROUTES[route][3],key)
            self.assertEqual(m.route_request(route,target='12')[1],'GET')
            for v in ('0','-1','12/confirm'):
                with self.assertRaises(m.Stop): m.route_request(route,target=v)
        for route in ('n_guides','n_standard'):
            self.assertEqual(m.route_request(route,params={'categoryId':'123'})[3],'categoryId=123')
            for params in ({},{'categoryId':'12&x=3'},{'categoryId':'123','update':1}):
                with self.assertRaises(m.Stop): m.route_request(route,params=params)
    def test_withdraw_relation_in_export(self):
        self.put('coupang',[('c_returns',{'code':200,'data':[{'receiptId':991}]},{}),('c_withdraw_ids',{'code':'200','data':[{'cancelId':991}]},{'cancel_ids':[991]})])
        self.put('naver',[('n_group',{'groupProduct':{'name':'PRIVATE'}},{'target':'100'})])
        o=self.export(); a=o['coupang/c_returns/001.json']['response']['data'][0]['receiptId']; b=o['coupang/c_withdraw_ids/002.json']
        self.assertEqual(a,b['request_identity']['cancelIds'][0]); self.assertEqual(a,b['response']['data'][0]['cancelId']); self.assertNotEqual(a,991)
    def test_category_and_group_link(self):
        self.put('coupang',[('c_daily',{'code':200,'data':[]},{})]); self.put('naver',[('n_products',{'contents':[{'groupProductNo':42,'categoryId':'123'}]},{}),('n_group',{'groupProduct':{'leafCategoryId':'123'}},{'target':'42'}),('n_guides',{'useOptionYn':True,'optionGuides':[]},{'category_id':'123'})])
        o=self.export(); a=o['naver/n_products/002.json']['response']['contents'][0]; b=o['naver/n_group/003.json']; c=o['naver/n_guides/004.json']
        self.assertEqual(str(a['groupProductNo']),b['request_identity']['groupProductNo']); self.assertEqual(a['categoryId'],b['response']['groupProduct']['leafCategoryId']); self.assertEqual(a['categoryId'],c['request_identity']['categoryId'])
    def test_unknown_field_new_route_blocks(self):
        self.put('coupang',[('c_daily',{'code':200,'data':[]},{})]); self.put('naver',[('n_bundle',{'deliveryBundleGroup':{'PRIVATE_DYNAMIC':'value'}},{'target':'42'})])
        with self.assertRaisesRegex(m.Stop,'UNCLASSIFIED'): self.export()
    def test_new_envelope_is_not_automatically_success(self):
        c=m.Client('naver',{},lambda *a:(200,b'{"name":"PRIVATE"}'),False); c.token='TEST'; coll=m.Collection(c,self.folders['naver'])
        self.assertIsNone(coll.get('n_bundle',target='1')); self.assertEqual(coll.events[0]['result'],'UNEXPECTED_ENVELOPE')
    def test_budget_exhaustion_no_fake_request_events(self):
        c=m.Client('naver',{},lambda *a:self.fail('network'),False); c.calls=m.MAX_CALLS; coll=m.Collection(c,self.folders['naver'])
        self.assertIsNone(coll.get('n_carriers')); self.assertEqual(coll.events,[]); self.assertTrue(coll.limited)
    def test_plan_exclusions_and_limits(self):
        f=io.StringIO()
        with contextlib.redirect_stdout(f): self.assertEqual(m.main(['--plan']),0)
        o=json.loads(f.getvalue()); self.assertEqual(o['live_calls'],0); self.assertEqual(o['excluded_or_pending']['n_bundle_list'],'SIDE_EFFECT_EXCLUDED'); self.assertGreater(o['limits']['product_details_per_type'],5)
    def test_new_list_carriers_replay(self):
        self.put('coupang',[('c_daily',{'code':200,'data':[]},{})]); self.put('naver',[('n_carriers',[{'name':'PRIVATE'}],{})]); o=self.export()
        self.assertIsInstance(o['naver/n_carriers/002.json']['response'],list); self.assertNotIn('PRIVATE',json.dumps(o))

    def test_coupang_cursor_and_cap(self):
        from urllib.parse import urlsplit, parse_qs
        observed=[]
        def send(method,url,headers,body):
            q=parse_qs(urlsplit(url).query)
            if 'maxPerPage' in q and urlsplit(url).path.endswith('/ordersheets'):
                observed.append(q); return 200,m.json_bytes({'code':200,'data':[],'nextToken':str(len(observed))})
            return 200,m.json_bytes({'code':200,'data':[]})
        c=m.Client('coupang',{'COUPANG_ACCESS_KEY':'x','COUPANG_SECRET_KEY':'x','COUPANG_VENDOR_ID':'TEST'},send,False); coll=m.Collection(c,self.folders['coupang']); coll.collect(datetime(2026,12,1,12,tzinfo=m.KST))
        self.assertEqual(len(observed),6*m.MAX_ORDER_PAGES); self.assertIn('nextToken',observed[1]); self.assertTrue(coll.limited)
    def test_naver_cursor_passes_more_sequence(self):
        from urllib.parse import urlsplit, parse_qs
        observed=[]
        def send(method,url,headers,body):
            if '/last-changed-statuses?' in url:
                q=parse_qs(urlsplit(url).query); observed.append(q)
                data={'lastChangeStatuses':[]}
                if 'moreSequence' not in q: data['more']={'moreFrom':q['lastChangedFrom'][0],'moreSequence':'12345'}
                return 200,m.json_bytes({'data':data})
            if url.endswith('/products/search'): return 200,b'{"contents":[],"last":true}'
            if url.endswith('/return-delivery-companies'): return 200,b'[]'
            return 200,b'{"data":{"contents":[]}}'
        c=m.Client('naver',{},send,False); c.token='TEST'; coll=m.Collection(c,self.folders['naver'])
        with patch.object(c,'authenticate'): coll.collect(datetime(2026,12,1,12,tzinfo=m.KST))
        self.assertEqual(len(observed),14); self.assertEqual(observed[1]['moreSequence'],['12345'])
    def test_permission_summary_and_limit_flag(self):
        self.fixtures(); p=self.folders['coupang']/'index.json'; index=json.loads(p.read_bytes()); index['bounded_limit_observed']=True; index['events'].append({'route':'c_partial','result':'FAILED','error':'HTTP_403'}); index['calls']+=1; p.write_bytes(m.json_bytes(index))
        out=self.export()['summary.json']; self.assertTrue(out['bounded_limit_observed']['coupang']); self.assertEqual(out['coverage']['coupang']['c_partial']['AUTH_OR_PERMISSION_ERROR'],1); self.assertEqual(out['coverage']['coupang']['c_withdraw_ids'],{'NOT_QUERIED':1})

    def test_naver_order_documented_ids_only(self):
        obj={'productOrder':{'productId':'123','originalProductId':'456','groupProductId':789},'contents':[{'channelProductNo':123,'originProductNo':456,'groupProductNo':789,'productId':'123'}]}
        out=m.Synth([('naver',obj)]).convert(obj,'naver'); a=out['productOrder']; b=out['contents'][0]
        self.assertEqual(a['productId'],str(b['channelProductNo'])); self.assertEqual(a['originalProductId'],str(b['originProductNo'])); self.assertEqual(a['groupProductId'],b['groupProductNo']); self.assertNotEqual(b['productId'],a['productId'])

if __name__=='__main__': unittest.main()
