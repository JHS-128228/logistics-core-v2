"""Independent offline tests. Use only synthetic transport, temporary storage and mocked Windows gates."""
import contextlib, hashlib, io, json, os, sys, tempfile, threading, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from datetime import datetime
from urllib.parse import urlsplit, parse_qs
import prepare_data02 as d
import data02_followup as f
# Fixture constructor reused from prior independent pilot test, not its expectations.
import test_followup_r1_independent as prev
NOW=datetime(2026,12,2,11,tzinfo=d.KST)
FLAGS=['--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']
REAL_CLIENT=d.Client
class RecoveryAudit(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name).resolve(); self.sent=[]
        p=patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); p.start(); self.addCleanup(p.stop)
        p=patch.dict(sys.modules,{'bcrypt':SimpleNamespace(hashpw=lambda *a:b'SYNTH')}); p.start(); self.addCleanup(p.stop)
    def folder(self,name):
        p=self.root/name; p.mkdir(); return p
    def client(self,send,limit=52):
        def tx(method,url,headers,body):
            u=urlsplit(url); self.sent.append((method,u,body)); self.assertEqual(u.hostname,'api.commerce.naver.com'); return send(u,body)
        return REAL_CLIENT('naver',{'NAVER_CLIENT_ID':'SYNTH','NAVER_CLIENT_SECRET':'SYNTH'},tx,False,call_limit=limit)
    def reply(self,u,b):
        path=u.path
        if path.endswith('/oauth2/token'): obj={'access_token':'SYNTH','token_type':'Bearer','expires_in':3600}
        elif path.endswith('/products/search'):
            page=json.loads(b)['page']; obj={'contents':[{'originProductNo':10000+page*100+i,'channelProductNo':20000+page*100+i,'groupProductNo':30000+page*100+i,'categoryId':40000+i,'deliveryBundleGroupId':50000+i} for i in range(25)],'last':False,'totalPages':20}
        elif '/origin-products/' in path or '/channel-products/' in path: obj={'originProduct':{}}
        elif '/standard-group-products/' in path: obj={'groupProduct':{}}
        elif '/bundle-groups/' in path: obj={'deliveryBundleGroup':{}}
        elif path.endswith('/standard-purchase-option-guides'): obj={'useOptionYn':True,'optionGuides':[]}
        elif path.endswith('/standard-options'): obj={'optionSetRequired':False}
        elif path.endswith('/return-delivery-companies'): obj=[]
        else: raise AssertionError(path)
        return 200,d.json_bytes(obj)
    def collect(self,send,rows=(),keys=()):
        p=self.folder('new'+str(len(list(self.root.iterdir())))); c=self.client(send); col=f.NaverRecovery(c,p,rows,keys); col.collect(NOW); d.load_collection(p,'naver'); return col,p
    def test_J01_full_budget_actual_auth_and_route_whitelist(self):
        c,p=self.collect(self.reply)
        self.assertEqual(len(self.sent),52); self.assertEqual(c.auth_calls,1); self.assertEqual(dict(c.spent),{'auth':1,'products':40,'policy':11})
        self.assertEqual({e['route'] for e in c.events},{'n_products','n_origin','n_channel','n_group','n_bundle','n_guides','n_standard','n_carriers'})
        self.assertEqual([m for m,u,b in self.sent if m!='GET'],['POST']*(1+sum(e['route']=='n_products' for e in c.events)))
        self.assertEqual(len({(m,u.geturl(),b) for m,u,b in self.sent}),52); self.assertNotIn(b'SYNTH',b''.join(x.read_bytes() for x in p.iterdir()))
    def test_J02_permission_failure_after_success(self):
        for status in (401,403,429):
            self.sent.clear()
            def send(u,b): return (status,b'') if '/return-delivery-companies' in u.path else self.reply(u,b)
            c,p=self.collect(send); self.assertEqual(len(self.sent),3); self.assertEqual(c.halted,f'HTTP_{status}'); self.assertEqual(json.loads((p/'index.json').read_bytes())['stop_reason'],f'HTTP_{status}'); self.assertEqual(len(d.load_collection(p,'naver')[0]),1)
    def test_J03_auth_failure_no_data_calls(self):
        for status in (401,403,429):
            self.sent.clear(); p=self.folder('auth'+str(status)); c=f.NaverRecovery(self.client(lambda u,b:(status,b'')),p,[],set())
            with self.assertRaisesRegex(d.Stop,f'HTTP_{status}'): c.collect(NOW)
            idx=json.loads((p/'index.json').read_bytes()); self.assertEqual((idx['calls'],idx['auth_calls'],idx['events'],idx['stop_reason']),(1,1,[],f'HTTP_{status}')); d.load_collection(p,'naver'); self.assertEqual(len(self.sent),1)
    def test_J04_missing_prereqs_no_guessed_ids(self):
        def send(u,b):
            if u.path.endswith('/products/search'): return 200,b'{"contents":[],"last":true}'
            return self.reply(u,b)
        c,p=self.collect(send); self.assertEqual(len(self.sent),3); self.assertEqual([e['route'] for e in c.events],['n_products','n_carriers'])
        self.assertEqual(c.summary()['routes']['n_origin'],{'MISSING_PREREQUISITE':1})
    def test_J05_duplicate_failed_call_not_repeated(self):
        c=f.NaverRecovery(self.client(lambda u,b:(504,b'')),self.folder('dup'),[],{f.request_key('n_origin','77')}); c.client.token='SYNTH'
        c.get('n_origin','77'); c.get('n_origin',88); c.get('n_origin','88'); self.assertEqual(len(self.sent),1)
        for r in ('n_order_ids','n_details','n_changed','n_conditional','n_bundle_list','c_products'):
            with self.assertRaisesRegex(d.Stop,'FOLLOWUP_ROUTE_FORBIDDEN'): c.get(r)
        self.assertEqual(len(self.sent),1)
    # Build prior runs using independent pilot fixture and manually specified documented counts.
    def cp(self,data,**kw): return prev.Independent.cp(self,data,**kw)
    def prior_client(self,ch,send,limit=60): return prev.Independent.client(self,ch,send,limit)
    def prior_fixture(self,wrong_error=False):
        company=self.folder('CompanyData')
        # prior independent helper accepts a client factory; use a local alias only.
        original=self.client; self.client=self.prior_client
        try:
            for ch in ('coupang','naver'):
                pilot=prev.Independent.pilot(self,ch); root=d.mkdir_chain(company,'data',ch,'raw','data02'); pilot.rename(root/f.APPROVED_PILOT)
                dest=root/f.APPROVED_FOLLOWUP; dest.mkdir()
                if ch=='coupang': d.write_new(root/f'followup-{f.APPROVED_PILOT}.json',d.json_bytes({'run':f.APPROVED_FOLLOWUP,'state':'CLAIMED'}))
                if ch=='coupang':
                    entries=[('c_shipment','ok'),('c_history','bad'),('c_order','ok')]*3+[('c_returns','ok')]*4+[('c_returns','empty')]+[('c_return','ok')]*3+[('c_withdraw','empty'),('c_withdraw_ids','empty'),('c_exchange','ok'),('c_products','ok')]+[('c_product','ok')]*12+[('c_partial','ok')]*11+[('c_summary','ok')]*11
                else: entries=[('n_order_ids','ok'),('n_details','ok'),('n_products','fail'),('n_carriers','fail'),('n_origin','fail')]
                it=iter(entries)
                def send(u,b):
                    if u.path.endswith('/oauth2/token'): return 200,b'{}'
                    r,s=next(it)
                    if s=='fail': return (404 if wrong_error and r=='n_origin' else 403),b''
                    if ch=='coupang': return self.cp(None if s=='bad' else [] if s=='empty' else {'sellerProductId':800} if r in ('c_shipment','c_product','c_partial') else [{'orderId':710}])
                    return 200,d.json_bytes({'data':['812'] if r=='n_order_ids' else [{'order':{'orderId':'711'},'productOrder':{'productOrderId':'812','originalProductId':'913','productId':'914','groupProductId':'915'}}]})
                cl=self.prior_client(ch,send); col=d.Collection(cl,dest)
                def sweep(now):
                    if ch=='naver': cl._send('POST','/external/v1/oauth2/token','',{},b'SYNTH'); cl.token='SYNTH'; col.auth_calls=1
                    for i,(r,s) in enumerate(entries,1):
                        params={}; body=None; target=None
                        if d.ROUTES[r][3]: target='SYNTH-'+str(i) if r=='c_summary' else '913' if r=='n_origin' else str(100+i)
                        if r=='c_returns': params={'createdAtFrom':'2026-11-25','createdAtTo':'2026-12-01','cancelType':'RETURN','maxPerPage':50,'nextToken':str(i)}
                        if r=='c_withdraw': params={'dateFrom':'2026-11-25','dateTo':'2026-12-01','pageIndex':1,'sizePerPage':100}
                        if r=='c_exchange': params={'createdAtFrom':'2026-11-25T00:00:00','createdAtTo':'2026-12-01T12:00:00','maxPerPage':30}
                        if r=='c_products': params={'vendorId':'AUDIT','maxPerPage':100}
                        if r=='c_withdraw_ids': body={'cancelIds':[123]}
                        if r=='n_products': body={'page':1,'size':100}
                        if r=='n_details': body={'productOrderIds':['812']}
                        col.get(r,target=target,params=params,body=body)
                col._collect=sweep; col.collect(NOW); d.load_collection(dest,ch)
        finally: self.client=original
        self.sent.clear(); return company
    @contextlib.contextmanager
    def local_gates(self):
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'preflight'):
            yield
    def test_J06_prior_wrong_permission_code_rejected(self):
        company=self.prior_fixture(True)
        with self.local_gates(),patch.object(d,'credentials',side_effect=AssertionError) as cred,patch.object(f,'RECOVERY_ENABLED',True):
            with self.assertRaisesRegex(d.Stop,'RECOVERY_PRIOR_MISMATCH'): f.run_recovery(self.root,company,f.APPROVED_FOLLOWUP)
            cred.assert_not_called(); self.assertEqual(self.sent,[])
    def test_J07_prior_coupang_tamper_blocks(self):
        company=self.prior_fixture(); q=next((company/'data'/'coupang'/'raw'/'data02'/f.APPROVED_FOLLOWUP).glob('*_c_history.json')); q.write_bytes(b'{}')
        with self.local_gates(),patch.object(d,'credentials',side_effect=AssertionError) as cred,patch.object(f,'RECOVERY_ENABLED',True):
            with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): f.run_recovery(self.root,company,f.APPROVED_FOLLOWUP)
            cred.assert_not_called(); self.assertEqual(self.sent,[])
    def test_J08_prior_reuse_and_concurrent_marker(self):
        company=self.prior_fixture(); before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in company.rglob('*') if p.is_file()}; barrier=threading.Barrier(2); results=[]; failures=[]
        def worker():
            try: barrier.wait(timeout=5); results.append(f.run_recovery(self.root,company,f.APPROVED_FOLLOWUP))
            except BaseException as e: failures.append(e)
        with self.local_gates(),patch.object(d,'credentials',return_value={'NAVER_CLIENT_ID':'SYNTH','NAVER_CLIENT_SECRET':'SYNTH'}) as cred,patch.object(f,'RECOVERY_ENABLED',True),patch.object(d,'Client',side_effect=lambda ch,cr,call_limit:self.client(self.reply,call_limit)),contextlib.redirect_stdout(io.StringIO()):
            rows,keys=f.recovery_prior(company); self.assertEqual(len(rows),11); self.assertEqual(len(keys),11); self.assertNotIn(f.request_key('n_origin','913'),keys); self.assertIn(f.request_key('n_details',body={'productOrderIds':['812']}),keys)
            a=threading.Thread(target=worker); b=threading.Thread(target=worker); a.start(); b.start(); a.join(15); b.join(15); self.assertFalse(a.is_alive() or b.is_alive()); self.assertEqual(len(results),1); self.assertEqual(len(failures),1); self.assertIsInstance(failures[0],FileExistsError); self.assertTrue(all(x.args[1]=='naver' for x in cred.call_args_list))
        self.assertEqual(len(self.sent),52); self.assertEqual(results[0]['coupang_calls'],0); self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before}); self.assertEqual(len(list((company/'data'/'naver'/'raw'/'data02').glob('naver-recovery-*.json'))),1); self.assertFalse(list(company.rglob('*.zip')))
    def test_J09_locks_and_nonapproved_run_no_sensitive_access(self):
        with patch.object(d,'credentials',side_effect=AssertionError) as cred,patch.object(d,'verify_live_directory',side_effect=AssertionError) as ver,contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.main(['--naver-recovery',f.APPROVED_FOLLOWUP]+FLAGS),2); self.assertEqual(f.main(['--collect-followup',f.APPROVED_PILOT]+FLAGS),2)
            with patch.object(f,'RECOVERY_ENABLED',True):
                self.assertEqual(f.main(['--naver-recovery','a'*32]+FLAGS),2)
                self.assertEqual(f.main(['--naver-recovery',f.APPROVED_FOLLOWUP]+FLAGS[:-1]),2)
            cred.assert_not_called(); ver.assert_not_called()
        self.assertFalse(d.LIVE_ENABLED or d.EXPORT_ENABLED or f.FOLLOWUP_ENABLED or f.RECOVERY_ENABLED)
    def test_J10_interrupted_run_consumes_marker_and_preserves_prior(self):
        company=self.prior_fixture(); before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in company.rglob('*') if p.is_file()}
        def send(u,b):
            if '/return-delivery-companies' in u.path: raise KeyboardInterrupt()
            return self.reply(u,b)
        with self.local_gates(),patch.object(d,'credentials',return_value={'NAVER_CLIENT_ID':'SYNTH','NAVER_CLIENT_SECRET':'SYNTH'}),patch.object(f,'RECOVERY_ENABLED',True),patch.object(d,'Client',side_effect=lambda ch,cr,call_limit:self.client(send,call_limit)),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(KeyboardInterrupt): f.run_recovery(self.root,company,f.APPROVED_FOLLOWUP)
            root=company/'data'/'naver'/'raw'/'data02'; marker=json.loads((root/f'naver-recovery-{f.APPROVED_FOLLOWUP}.json').read_bytes()); dest=root/marker['run']; idx=json.loads((dest/'index.json').read_bytes())
            self.assertEqual(idx['stop_reason'],'INTERRUPTED_OR_LOCAL_FAILURE'); self.assertEqual(idx['calls'],3); self.assertEqual(len(d.load_collection(dest,'naver')[0]),1)
            with self.assertRaises(FileExistsError): f.run_recovery(self.root,company,f.APPROVED_FOLLOWUP)
        self.assertEqual(len(self.sent),3); self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before})
    def test_J11_mismatched_prior_marker_blocks(self):
        company=self.prior_fixture(); marker=company/'data'/'coupang'/'raw'/'data02'/f'followup-{f.APPROVED_PILOT}.json'; marker.write_bytes(d.json_bytes({'run':'a'*32,'state':'CLAIMED'}))
        with self.local_gates(),patch.object(d,'credentials',side_effect=AssertionError) as cred,patch.object(f,'RECOVERY_ENABLED',True):
            with self.assertRaisesRegex(d.Stop,'RECOVERY_PRIOR_MISMATCH'): f.run_recovery(self.root,company,f.APPROVED_FOLLOWUP)
            cred.assert_not_called(); self.assertEqual(self.sent,[])
if __name__=='__main__': unittest.main()
