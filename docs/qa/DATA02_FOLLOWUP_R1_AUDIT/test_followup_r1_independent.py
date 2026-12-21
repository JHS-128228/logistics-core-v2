"""Independent regression probes. Synthetic fixtures, offline only."""
import contextlib, hashlib, io, json, os, sys, tempfile, unittest
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
from collections import Counter
ROOT=Path(os.environ['QA04_PROJECT']); sys.path.insert(0,str(ROOT/'scripts'))
import data02_followup as f
import prepare_data02 as d
NOW=datetime(2026,12,1,12,tzinfo=d.KST)
class Independent(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root=Path(t.name).resolve(); self.sent=[]
        guard=patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)
    def folder(self,name):
        p=self.root/name; p.mkdir(); return p
    def cp(self,data,**kw): return 200,d.json_bytes({'code':200,'data':data,**kw})
    def client(self,ch,send,limit=60):
        def tx(method,url,headers,body):
            u=urlsplit(url); self.sent.append((method,u,body)); return send(u,body)
        return d.Client(ch,{'COUPANG_VENDOR_ID':'AUDIT','COUPANG_ACCESS_KEY':'SYNTH','COUPANG_SECRET_KEY':'SYNTH'} if ch=='coupang' else {},tx,False,call_limit=limit)
    def run_cp(self,send):
        p=self.folder('run'); c=self.client('coupang',send); col=f.Followup(c,p,[],set()); col.collect(NOW); d.load_collection(p,'coupang'); return col,json.loads((p/'index.json').read_bytes())
    def test_I01_context_conflict_and_missing_type(self):
        def send(u,b):
            if u.path.endswith('/returnRequests'):
                q=parse_qs(u.query)
                if q.get('cancelType')==['CANCEL']: return self.cp([{'receiptId':11,'receiptType':'CANCEL'},{'receiptId':12,'receiptType':'RETURN'},{'receiptId':13,'receiptType':'CANCEL'}])
                if q.get('status')==['RU']: return self.cp([{'receiptId':13,'receiptType':'RETURN'},{'receiptId':21},{'receiptId':22,'receiptType':'RETURN'},{'receiptId':23,'receiptType':None}])
            return self.cp([])
        c,i=self.run_cp(send)
        self.assertEqual([e['target'] for e in c.events if e['route']=='c_return'],['21','22'])
        self.assertEqual(next(e['body']['cancelIds'] for e in c.events if e['route']=='c_withdraw_ids'),[11,21,22])
        self.assertEqual(c.summary()['routes']['c_return']['CLAIM_TYPE_UNVERIFIED'],3)
        self.assertTrue(i['bounded_limit_observed'])
    def test_I02_late_conflict_not_reused(self):
        def send(u,b):
            if u.path.endswith('/returnRequests'):
                q=parse_qs(u.query)
                if q.get('status')==['RU']: return self.cp([{'receiptId':31,'receiptType':'RETURN'},{'receiptId':32,'receiptType':'RETURN'}])
                if q.get('status')==['UC']: return self.cp([{'receiptId':32,'receiptType':'CANCEL'},{'receiptId':33,'receiptType':'RETURN'}])
            return self.cp([])
        c,_=self.run_cp(send)
        self.assertEqual([e['target'] for e in c.events if e['route']=='c_return'],['31','33'])
        self.assertEqual(c.summary()['routes']['c_return']['CLAIM_TYPE_UNVERIFIED'],1)
    def pilot(self,ch,wrong_error=False):
        p=self.folder(ch); n=Counter(); out=( [('c_daily','RECEIVED')]*3+[('c_daily','EMPTY')]*2+[('c_daily','FAILED')]+[('c_minute','RECEIVED')]+[('c_minute','EMPTY')]*3 if ch=='coupang' else [('n_conditional','RECEIVED')]*5+[('n_changed','RECEIVED')]*4 ); it=iter(out)
        def send(u,b):
            if u.path.endswith('/oauth2/token'): return 200,b'{}'
            r,s=next(it)
            if s=='FAILED': return (503 if wrong_error else 504),b''
            data=[{'orderId':123}] if s=='RECEIVED' else []
            return self.cp(data) if ch=='coupang' else (200,d.json_bytes({'data':{('contents' if r=='n_conditional' else 'lastChangeStatuses'):data}}))
        c=self.client(ch,send,10); col=d.Collection(c,p)
        def sweep(now):
            if ch=='naver': c._send('POST','/external/v1/oauth2/token','',{},b'SYNTH'); c.token='SYNTH'; col.auth_calls=1
            for r,s in out:
                j=n[r]; n[r]+=1
                if r=='c_daily': params={'createdAtFrom':'2026-11-25+09:00','createdAtTo':'2026-12-01+09:00','status':d.STATUSES[j],'maxPerPage':50}
                elif r=='c_minute': params={'createdAtFrom':'2026-12-01T11:00+09:00','createdAtTo':'2026-12-01T12:00+09:00','status':d.STATUSES[j],'searchType':'timeFrame'}
                elif r=='n_conditional':
                    end=NOW-timedelta(days=j); start=end-timedelta(hours=12); params={'from':start.isoformat(timespec='milliseconds'),'to':end.isoformat(timespec='milliseconds'),'rangeType':'PAYED_DATETIME','page':1,'pageSize':100}
                else: params={'lastChangedFrom':'2026-12-01T00:00:00.000+09:00','lastChangedTo':'2026-12-01T12:00:00.000+09:00','moreSequence':j+1,'limitCount':100}
                col.get(r,params=params)
        col._collect=sweep; col.collect(NOW); return p
    def test_I03_approved_error_code_and_stop_reason(self):
        p=self.pilot('coupang',True); self.assertEqual(len(f.load_pilot(p,'coupang')[0]),9)
        with self.assertRaisesRegex(d.Stop,'PILOT_APPROVED_COUNTS_MISMATCH'): f.load_pilot(p,'coupang',approved=True)
        p=self.pilot('naver'); f.load_pilot(p,'naver',approved=True)
        idx=json.loads((p/'index.json').read_bytes()); idx['stop_reason']='CONSECUTIVE_FAILURES'; (p/'index.json').write_bytes(d.json_bytes(idx))
        with self.assertRaisesRegex(d.Stop,'PILOT_APPROVED_COUNTS_MISMATCH'): f.load_pilot(p,'naver',approved=True)
    def test_I04_repeated_cursor_then_rate_limit(self):
        def send(u,b):
            if u.path.endswith('/seller-products'): return self.cp([],nextToken='LOOP')
            if u.path.endswith('/returnRequests') and parse_qs(u.query).get('status')==['UC']: return 429,b''
            return self.cp([])
        c,i=self.run_cp(send)
        self.assertEqual(i['stop_reason'],'HTTP_429'); self.assertTrue(i['bounded_limit_observed'])
        self.assertEqual(c.summary()['routes']['c_products']['REPEATED_CURSOR'],1)
        self.assertEqual(c.summary()['routes']['c_products']['DUPLICATE_SKIPPED'],1)
        self.assertEqual(c.events[-1]['error'],'HTTP_429'); self.assertEqual(c.client.calls,len(self.sent))
    def test_I05_two_token_cycle(self):
        def send(u,b):
            if u.path.endswith('/seller-products'):
                token=parse_qs(u.query).get('nextToken',[]); return self.cp([],nextToken='B' if token==['A'] else 'A')
            return self.cp([])
        c,i=self.run_cp(send)
        self.assertEqual(len([e for e in c.events if e['route']=='c_products']),3)
        self.assertEqual(i['stop_reason'],'REPEATED_CURSOR'); self.assertTrue(i['bounded_limit_observed'])
    def test_I06_cli_nonapproved_never_touches_storage(self):
        with patch.object(f,'FOLLOWUP_ENABLED',True),patch.object(f,'run_live',side_effect=AssertionError) as live,patch.object(d,'verify_live_directory',side_effect=AssertionError) as verify,patch.object(d,'credentials',side_effect=AssertionError) as cred,contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(f.main(['--inspect-pilot','a'*32,'--confirm-private-storage']),2)
            self.assertEqual(f.main(['--collect-followup','a'*32,'--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']),2)
        live.assert_not_called(); verify.assert_not_called(); cred.assert_not_called()
        self.assertEqual([json.loads(v)['reason'] for v in output.getvalue().splitlines()],['PILOT_NOT_APPROVED']*2)
    def test_I07_known_withdrawn_receipt_not_detail(self):
        # Official return-detail docs say do not look up withdrawn return receipts.
        # Simulate a snapshot where the separate withdrawal list already reports the ID.
        def send(u,b):
            if u.path.endswith('/returnWithdrawRequests'): return self.cp([{'cancelId':71}])
            if u.path.endswith('/returnRequests') and parse_qs(u.query).get('status')==['RU']: return self.cp([{'receiptId':71,'receiptType':'RETURN'},{'receiptId':72,'receiptType':'RETURN'}])
            if u.path.endswith('/returnRequests/71'): return 400,b''
            return self.cp([])
        c,_=self.run_cp(send)
        targets=[e['target'] for e in c.events if e['route']=='c_return']; print('I07 synthetic detail targets:',targets)
        self.assertEqual(targets,['72'])
if __name__=='__main__': unittest.main()
