"""Independent follow-up checks; offline synthetic only. QA04_PROJECT points to extracted code."""
import contextlib, hashlib, io, json, os, sys, tempfile, threading, unittest
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
ROOT=Path(os.environ['QA04_PROJECT']); sys.path.insert(0,str(ROOT/'scripts'))
import prepare_data02 as d
import data02_followup as f
NOW=datetime(2026,12,1,12,tzinfo=d.KST)
CREDS={'COUPANG_VENDOR_ID':'AUDIT','COUPANG_ACCESS_KEY':'SYNTH','COUPANG_SECRET_KEY':'SYNTH'}
class Audit(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name).resolve(); self.sent=[]
        guard=patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)
    def client(self,ch,send,limit=60):
        def tx(method,url,headers,body):
            self.sent.append((method,url,body)); return send(method,urlsplit(url),body)
        return d.Client(ch,CREDS if ch=='coupang' else {'NAVER_CLIENT_ID':'SYNTH','NAVER_CLIENT_SECRET':'SYNTH'},tx,False,call_limit=limit)
    def folder(self,name):
        p=self.root/name; p.mkdir(); return p
    def raw(self,p): return {x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in p.iterdir() if x.is_file()}
    def cp(self, data, **kwargs): return 200,d.json_bytes({'code':200,'data':data,**kwargs})
    def pilot(self,folder,invalid=False):
        n=0
        def send(method,url,body):
            nonlocal n; n+=1
            if n==3: return 504,b''
            return self.cp({'unexpected':True} if invalid and n==4 else [{'shipmentBoxId':211,'orderId':311}])
        c=self.client('coupang',send,10); d.Collection(c,folder).collect(NOW)
    def test_H01_pilot_hash_and_immutable(self):
        p=self.folder('pilot'); self.pilot(p); before=self.raw(p); self.sent.clear()
        rows,keys,errors=f.load_pilot(p,'coupang','AUDIT')
        self.assertEqual((len(rows),len(keys),errors),(9,10,{'HTTP_504':1})); self.assertEqual(before,self.raw(p)); self.assertEqual(self.sent,[])
        with self.assertRaisesRegex(d.Stop,'PILOT_VENDOR_MISMATCH'): f.load_pilot(p,'coupang','OTHER')
        q=next(p.glob('*_c_daily.json')); q.write_bytes(b'{}')
        with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): f.load_pilot(p,'coupang','AUDIT')
    def test_H02_pilot_nine_raw_not_nine_usable(self):
        p=self.folder('pilot'); self.pilot(p,True)
        # Known pilot contract: nine usable responses from each channel, not nine arbitrary saved bodies.
        with self.assertRaises(d.Stop):
            rows,keys,errors=f.load_pilot(p,'coupang','AUDIT')
            print('H02 synthetic usable/records/errors',len(rows),len(keys),errors)
    def test_H03_return_only_receipt(self):
        p=self.folder('return')
        def send(method,url,body):
            path=url.path; q=parse_qs(url.query)
            if path.endswith('/returnRequests'):
                if q.get('cancelType')==['CANCEL']: return self.cp([{'receiptId':v,'receiptType':'CANCEL'} for v in (101,102,103,104)])
                return self.cp([{'receiptId':901,'receiptType':'RETURN'}])
            if '/returnRequests/' in path:
                if path.endswith('/901'): return self.cp([{'receiptId':901,'receiptType':'RETURN'}])
                return 400,b''
            if path.endswith('/seller-products') or path.endswith('/returnWithdrawRequests') or path.endswith('/returnWithdrawList') or path.endswith('/exchangeRequests'): return self.cp([])
            raise AssertionError(path)
        c=self.client('coupang',send); col=f.Followup(c,p,[],set()); col.collect(NOW); d.load_collection(p,'coupang')
        targets=[e['target'] for e in col.events if e['route']=='c_return']; print('H03 synthetic c_return targets',targets)
        self.assertEqual(targets,['901'])
    def test_H04_rate_limit_and_cross_group_stop(self):
        p=self.folder('rate'); c=self.client('coupang',lambda *a:(429,b'')); col=f.Followup(c,p,[],set()); col.collect(NOW)
        self.assertEqual(c.calls,1); self.assertEqual(col.halted,'HTTP_429'); self.assertEqual(sum(col.spent.values()),1); d.load_collection(p,'coupang')
    def test_H05_independent_group_limits_actual_auth(self):
        p=self.folder('budget')
        def send(method,url,body):
            if url.path.endswith('/oauth2/token'): return 200,b'{"access_token":"SYNTH","token_type":"Bearer","expires_in":3600}'
            if url.path.endswith('/product-order-ids'): return 200,b'{"data":[]}'
            if '/origin-products/' in url.path: return 200,b'{"originProduct":{}}'
            if '/bundle-groups/' in url.path: return 200,b'{"deliveryBundleGroup":{}}'
            raise AssertionError(url.path)
        c=self.client('naver',send); col=f.Followup(c,p,[],set()); col.in_sweep=True
        from types import SimpleNamespace
        with patch.dict(sys.modules,{'bcrypt':SimpleNamespace(hashpw=lambda *args:b'SYNTH')}):
            before=c.calls; c.authenticate(); col.auth_calls=c.calls-before; col.spent['orders']+=col.auth_calls
        for route in ('n_order_ids','n_origin','n_bundle'):
            for x in range(1,65): col.get(route,target=x)
        self.assertEqual(c.calls,60); self.assertEqual(len(self.sent),60); self.assertEqual(dict(col.spent),{'orders':9,'products':40,'policy':11}); self.assertEqual(col.auth_calls,1)
        self.assertTrue(all(e['attempted'] for e in col.events)); self.assertEqual(len(col.events),59)
    def test_H06_failed_call_and_duplicate_batch_not_retried(self):
        p=self.folder('dup'); c=self.client('coupang',lambda *a:(504,b'')); col=f.Followup(c,p,[],set())
        col.get('c_withdraw_ids',body={'cancelIds':[101,102]}); col.get('c_withdraw_ids',body={'cancelIds':[102,101]}); self.assertEqual(c.calls,1)
        self.assertEqual(col.skipped['c_withdraw_ids'],1)
        for route in ('c_daily','c_minute','c_invoice','n_bundle_list'):
            with self.assertRaisesRegex(d.Stop,'FOLLOWUP_ROUTE_FORBIDDEN'): col.get(route)
    def test_H07_cursor_cycle_marks_partial(self):
        p=self.folder('cursor')
        def send(method,url,body):
            if url.path.endswith('/seller-products'): return self.cp([],nextToken='LOOP')
            return self.cp([])
        c=self.client('coupang',send); col=f.Followup(c,p,[],set()); col.collect(NOW); idx=json.loads((p/'index.json').read_bytes())
        self.assertEqual(len([e for e in col.events if e['route']=='c_products']),2)
        # Known repeated token means the page sweep is not complete; retain the bounded flag.
        print('H07 synthetic index state/limited',idx['state'],idx['bounded_limit_observed'],col.summary()['routes']['c_products'])
        self.assertTrue(idx['bounded_limit_observed'])
    def test_H08_actual_exclusive_create_concurrency(self):
        p=self.folder('claim')/'followup-test.json'; barrier=threading.Barrier(2); results=[]
        def worker(x):
            barrier.wait()
            try: d.write_new(p,str(x).encode()); results.append('won')
            except FileExistsError: results.append('blocked')
        a=threading.Thread(target=worker,args=(1,)); b=threading.Thread(target=worker,args=(2,)); a.start(); b.start(); a.join(); b.join()
        self.assertCountEqual(results,['won','blocked']); self.assertIn(p.read_bytes(),(b'1',b'2'))
    def test_H09_cli_lock_no_sensitive_access(self):
        with patch.object(f,'run_live',side_effect=AssertionError) as run,patch.object(d,'credentials',side_effect=AssertionError) as creds,patch.object(d,'preflight',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.main(['--collect-followup','a'*32,'--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']),2)
            self.assertEqual(d.main(['--collect','--qa04-reviewed','--allow-live-read','--confirm-private-storage']),2)
            self.assertEqual(d.main(['--local-review','a'*32,'--qa04-reviewed']),2)
            self.assertEqual(d.main(['--replay','a'*32,'--qa04-reviewed']),2)
            run.assert_not_called(); creds.assert_not_called()
    def test_H10_naver_context_only(self):
        p=self.folder('context'); c=self.client('naver',lambda *a: (_ for _ in ()).throw(AssertionError('unexpected send')))
        rows=[('naver','n_conditional',{'data':{'contents':[{'productOrderId':'101','content':{'order':{'orderId':'201'},'productOrder':{'productOrderId':'101','productId':'301','originalProductId':'401','groupProductId':0},'receiver':{'orderId':'999'}}}]}},{}),('naver','n_changed',{'data':{'lastChangeStatuses':[{'orderId':'202','productOrderId':'102','receiver':{'orderId':'998'}}]}},{})]
        col=f.Followup(c,p,rows,set()); o=col.norders(); self.assertEqual(f.ids(o,'orderId'),['201','202']); self.assertEqual(f.ids(o,'productOrderId'),['101','102']); self.assertEqual(f.ids(o,'productId'),['301']); self.assertEqual(f.ids(o,'groupProductId'),[])
    def test_H11_integrated_followup_once_and_pilot_preservation(self):
        from types import SimpleNamespace
        from contextlib import nullcontext
        vault=self.folder('vault'); project=self.folder('project'); pilot='a'*32
        dirs={ch:d.mkdir_chain(vault,'data',ch,'raw','data02',pilot) for ch in d.HOSTS}
        self.pilot(dirs['coupang'])
        def nsend(method,url,body):
            if url.path.endswith('/oauth2/token'): return 200,b'{"access_token":"SYNTH","token_type":"Bearer","expires_in":3600}'
            if url.path.endswith('/product-orders'): return 200,b'{"data":{"contents":[]}}'
            if url.path.endswith('/last-changed-statuses'): return 200,b'{"data":{"lastChangeStatuses":[]}}'
            raise AssertionError(url.path)
        with patch.dict(sys.modules,{'bcrypt':SimpleNamespace(hashpw=lambda *a:b'SYNTH')}):
            d.Collection(self.client('naver',nsend,10),dirs['naver']).collect(NOW)
        before={ch:self.raw(p) for ch,p in dirs.items()}; self.sent.clear()
        def send(method,url,headers,body):
            self.sent.append((method,url,body)); path=urlsplit(url).path
            if 'coupang' in url:
                if path.endswith('/history') or path.endswith('/ordersheets') or path.endswith('/seller-products') or path.endswith('/returnRequests') or path.endswith('/returnWithdrawRequests') or path.endswith('/exchangeRequests'): return self.cp([])
                if '/ordersheets/' in path: return self.cp({})
                raise AssertionError(path)
            if path.endswith('/oauth2/token'): return 200,b'{"access_token":"SYNTH","token_type":"Bearer","expires_in":3600}'
            if path.endswith('/products/search'): return 200,b'{"contents":[],"last":true}'
            if path.endswith('/return-delivery-companies'): return 200,b'[]'
            raise AssertionError(path)
        real_client=d.Client
        def factory(ch,creds,call_limit): return real_client(ch,creds,send,False,call_limit=call_limit)
        with patch.object(f,'FOLLOWUP_ENABLED',True),patch.object(d,'preflight'),patch.object(d,'credentials',side_effect=lambda c,ch: CREDS if ch=='coupang' else {'NAVER_CLIENT_ID':'SYNTH','NAVER_CLIENT_SECRET':'SYNTH'}),patch.object(d,'windows_parent_guard',side_effect=lambda p:nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'Client',side_effect=factory),patch.dict(sys.modules,{'bcrypt':SimpleNamespace(hashpw=lambda *a:b'SYNTH')}),contextlib.redirect_stdout(io.StringIO()):
            result=f.run_live(project,vault,pilot); sent_count=len(self.sent)
            with self.assertRaises(FileExistsError): f.run_live(project,vault,pilot)
        self.assertEqual(len(self.sent),sent_count); self.assertEqual(before,{ch:self.raw(p) for ch,p in dirs.items()}); self.assertFalse(result['export_created'])
        self.assertEqual(result['status'],'FOLLOWUP_ENDED_REVIEW_REQUIRED'); self.assertNotEqual(result['run'],pilot)
        for ch in d.HOSTS: self.assertTrue((dirs[ch].parent/result['run']/'index.json').is_file())
        self.assertTrue((dirs['coupang'].parent/f'followup-{pilot}.json').is_file())
if __name__=='__main__': unittest.main()
