"""Naver-only recovery: synthetic requests and disposable raw directories."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime
from urllib.parse import urlsplit
import test_data02_followup as existing
import test_data02_followup_r1 as r1
import data02_followup as f
import prepare_data02 as d

NOW=existing.NOW
FLAGS=['--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']

class NaverRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve(); self.sent=[]
        guard=patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)

    def client(self,ch,send=None,limit=52):
        if send is None: send=lambda url,body: existing.FollowupTests.transport(self,'GET',url.geturl(),{},body)
        return r1.FollowupR1Tests.client(self,ch,send,limit)

    def cp(self,data,**kwargs): return r1.FollowupR1Tests.cp(self,data,**kwargs)

    def run_new(self,send=None):
        folder=self.root/'new'; folder.mkdir()
        rows=existing.FollowupTests.rows(self,'naver')
        col=f.NaverRecovery(self.client('naver',send),folder,rows,set()); col.collect(NOW)
        d.load_collection(folder,'naver'); return col

    def test_only_eight_routes_and_budgets(self):
        col=self.run_new(); s=col.summary()
        self.assertEqual(set(e['route'] for e in col.events),set(f.GROUPS['naver']['products']+f.GROUPS['naver']['policy']))
        self.assertEqual(s['auth_calls'],1); self.assertEqual(s['spent']['auth'],1)
        self.assertEqual(s['calls'],52); self.assertEqual(s['spent']['products'],40); self.assertEqual(s['spent']['policy'],11)
        self.assertTrue(all('api.commerce.naver.com' in url for _,url,_ in self.sent))
        self.assertEqual(len(col.events),51)
        self.assertEqual(len(col.keys),51)

    def test_permission_error_stops_immediately(self):
        col=self.run_new(lambda url,body: (200,b'{}') if 'oauth2/token' in url.path else (403,b''))
        self.assertEqual(col.client.calls,2); self.assertEqual(col.halted,'HTTP_403')
        self.assertEqual([e['route'] for e in col.events],['n_products'])

    def test_429_stops_immediately(self):
        col=self.run_new(lambda url,body: (200,b'{}') if 'oauth2/token' in url.path else (429,b''))
        self.assertEqual(col.client.calls,2); self.assertEqual(col.halted,'HTTP_429')

    def test_forbidden_routes_and_wrong_limit(self):
        with self.assertRaisesRegex(d.Stop,'RECOVERY_CHANNEL_FORBIDDEN'): f.NaverRecovery(self.client('coupang'),self.root,[],set())
        with self.assertRaisesRegex(d.Stop,'FOLLOWUP_LIMIT_MISMATCH'): f.NaverRecovery(self.client('naver',limit=60),self.root,[],set())
        col=f.NaverRecovery(self.client('naver'),self.root,[],set())
        for route in ('n_details','n_order_ids','c_products','n_bundle_list'):
            with self.assertRaisesRegex(d.Stop,'FOLLOWUP_ROUTE_FORBIDDEN'): col.get(route)
        self.assertEqual(col.client.calls,0)

    def test_duplicate_requests_skipped(self):
        col=f.NaverRecovery(self.client('naver',lambda *a:(200,b'[]')),self.root,[],{f.request_key('n_carriers')})
        col.get('n_carriers'); self.assertEqual(col.client.calls,0)

    def test_cli_locks_and_explicit_approval(self):
        args=['--naver-recovery',f.APPROVED_FOLLOWUP]
        with patch.object(f,'run_recovery',return_value={'status':'MOCK'}) as run, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(f.main(args+FLAGS),2); run.assert_not_called()
            with patch.object(f,'RECOVERY_ENABLED',True):
                for flag in FLAGS: self.assertEqual(f.main(args+[x for x in FLAGS if x!=flag]),2)
                self.assertEqual(f.main(['--naver-recovery','a'*32]+FLAGS),2)
                run.assert_not_called(); self.assertEqual(f.main(args+FLAGS),0); run.assert_called_once()
        self.assertFalse(f.FOLLOWUP_ENABLED); self.assertFalse(d.LIVE_ENABLED); self.assertFalse(d.EXPORT_ENABLED)

    def prior_fixture(self):
        company=self.root/'CompanyData'; company.mkdir()
        for ch in d.HOSTS:
            root=d.mkdir_chain(company,'data',ch,'raw','data02')
            folder=root/f.APPROVED_PILOT; folder.mkdir()
            r1.FollowupR1Tests.pilot(self,ch,folder)
            folder=root/f.APPROVED_FOLLOWUP; folder.mkdir()
            if ch=='coupang': d.write_new(root/f'followup-{f.APPROVED_PILOT}.json',d.json_bytes({'run':f.APPROVED_FOLLOWUP,'state':'CLAIMED'}))
            entries=[(route,state,i) for route,counts in f.RECOVERY_PRIOR_COUNTS[ch].items() for state,count in counts.items() for i in range(count)]
            if ch=='coupang':
                # Real sweep interleaves history diagnostics with successful calls.
                histories=[e for e in entries if e[0]=='c_history']
                entries=[e for e in entries if e[0]!='c_history']
                for i,e in enumerate(histories): entries.insert(i*3+1,e)
            itr=iter(entries)
            def send(url,body):
                if 'oauth2/token' in url.path: return 200,b'{}'
                route,state,i=next(itr)
                if state=='FAILED': return 403,b''
                if ch=='coupang':
                    return self.cp(None if state=='UNEXPECTED_ENVELOPE' else [] if state=='EMPTY' else {'sellerProductId':301} if route in d.C_OBJECT else [{'orderId':201}])
                return 200,d.json_bytes({'data':['501'] if route=='n_order_ids' else [{'order':{'orderId':'601'},'productOrder':{'productOrderId':'501','originalProductId':'701','productId':'801'}}]})
            c=self.client(ch,send,60); col=d.Collection(c,folder)
            def sweep(now):
                if ch=='naver': c.authenticate(); col.auth_calls=1
                seq=0
                for route,state,i in entries:
                    seq+=1; params={}; body=None; target=None
                    if d.ROUTES[route][3]: target='SKU-'+str(seq) if route=='c_summary' else str(100+seq)
                    if route=='c_returns': params={'createdAtFrom':'2026-11-25','createdAtTo':'2026-12-01','cancelType':'RETURN','maxPerPage':50,'nextToken':str(seq)}
                    if route=='c_withdraw': params={'dateFrom':'2026-11-25','dateTo':'2026-12-01','pageIndex':1,'sizePerPage':100}
                    if route=='c_exchange': params={'createdAtFrom':'2026-11-25T00:00:00','createdAtTo':'2026-12-01T12:00:00','maxPerPage':30}
                    if route=='c_products': params={'vendorId':'TEST','maxPerPage':100}
                    if route=='c_withdraw_ids': body={'cancelIds':[101]}
                    if route=='n_products': body={'page':1,'size':100}
                    if route=='n_details': body={'productOrderIds':['501']}
                    col.get(route,target=target,params=params,body=body)
            col._collect=sweep; col.collect(NOW)
            d.load_collection(folder,ch)
        return company

    def test_prior_integrity_and_new_recovery_once(self):
        company=self.prior_fixture(); project=self.root/'project'; project.mkdir()
        before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in company.rglob('*') if p.is_file()}
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'preflight'),patch.object(d,'credentials',return_value={}) as creds,patch.object(f,'RECOVERY_ENABLED',True),patch.object(d,'Client',side_effect=lambda ch,cr,call_limit:self.mock_client(ch,call_limit)),contextlib.redirect_stdout(io.StringIO()):
            rows,keys=f.recovery_prior(company); self.assertEqual(len(rows),11)
            self.assertNotIn(f.request_key('n_products',body={'page':1,'size':100}),keys)
            result=f.run_recovery(project,company,f.APPROVED_FOLLOWUP)
            self.assertEqual(result['status'],'NAVER_RECOVERY_ENDED_REVIEW_REQUIRED'); self.assertEqual(result['coupang_calls'],0)
            with self.assertRaises(FileExistsError): f.run_recovery(project,company,f.APPROVED_FOLLOWUP)
            self.assertTrue(all(c.args[1]=='naver' for c in creds.call_args_list))
        self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before})

    def mock_client(self,ch,limit):
        c=self.real_client(ch,{},lambda method,url,h,b: (200,b'{}') if 'oauth2/token' in url else (403,b''),False,call_limit=limit)
        def auth():
            c._send('POST','/external/v1/oauth2/token','',{},b'SYNTH'); c.token='SYNTH'
        c.authenticate=auth; return c

    def test_prior_raw_tamper_blocks(self):
        company=self.prior_fixture()
        p=next((company/'data'/'naver'/'raw'/'data02'/f.APPROVED_FOLLOWUP).glob('*_n_details.json')); p.write_bytes(b'{}')
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'):
            with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): f.recovery_prior(company)

# Preserve actual constructor for the orchestration mock.
NaverRecoveryTests.real_client=staticmethod(d.Client)
if __name__=='__main__': unittest.main()
