"""F09–F11 regression: entirely synthetic fixtures, no live network."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import data02_followup as f
import prepare_data02 as d
NOW=datetime(2026,12,1,12,tzinfo=d.KST)

class FollowupR1Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve(); self.sent=[]
        guard=patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)

    def client(self,ch,send,limit=60):
        def tx(method,url,headers,body):
            self.sent.append((method,url,body)); return send(urlsplit(url),body)
        c=d.Client(ch,{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'SYNTH','COUPANG_SECRET_KEY':'SYNTH'} if ch=='coupang' else {},tx,False,call_limit=limit)
        if ch=='naver':
            def auth():
                c._send('POST','/external/v1/oauth2/token','',{},b'SYNTH'); c.token='SYNTH'
            c.authenticate=auth
        return c

    def folder(self,name):
        p=self.root/name; p.mkdir(); return p

    def cp(self,data,**kwargs): return 200,d.json_bytes({'code':200,'data':data,**kwargs})

    def test_receipt_context_conflicts_and_withdrawal(self):
        p=self.folder('claims')
        def send(url,body):
            if url.path.endswith('/returnRequests'):
                q=parse_qs(url.query)
                if q['cancelType']==['CANCEL']:
                    return self.cp([{'receiptId':101,'receiptType':'CANCEL'}, {'receiptId':102,'receiptType':'RETURN'}, {'receiptId':103,'receiptType':'CANCEL'}])
                return self.cp([{'receiptId':201,'receiptType':'RETURN'}, {'receiptId':202}, {'receiptId':103,'receiptType':'RETURN'}, {'receiptId':203,'receiptType':'UNKNOWN'}, {'receiptId':204,'receiptType':None}])
            return self.cp([])
        c=self.client('coupang',send); col=f.Followup(c,p,[],set()); col.collect(NOW)
        self.assertEqual([e['target'] for e in col.events if e['route']=='c_return'],['201','202'])
        batch=next(e['body']['cancelIds'] for e in col.events if e['route']=='c_withdraw_ids')
        self.assertEqual(set(batch),{101,201,202})
        self.assertEqual(col.summary()['routes']['c_return']['CLAIM_TYPE_UNVERIFIED'],4)
        self.assertTrue(col.limited); d.load_collection(p,'coupang')
        # Validated original response still contains the conflicting value.
        e=next(e for e in col.events if e['route']=='c_returns')
        self.assertEqual(json.loads((p/e['file']).read_bytes())['data'][1]['receiptType'],'RETURN')

    def test_cancel_only_still_withdraws(self):
        p=self.folder('cancel')
        def send(url,body):
            if url.path.endswith('/returnRequests') and parse_qs(url.query)['cancelType']==['CANCEL']:
                return self.cp([{'receiptId':101,'receiptType':'CANCEL'}])
            return self.cp([])
        col=f.Followup(self.client('coupang',send),p,[],set()); col.collect(NOW)
        self.assertFalse(any(e['route']=='c_return' for e in col.events))
        self.assertEqual(next(e['body'] for e in col.events if e['route']=='c_withdraw_ids'),{'cancelIds':[101]})
        d.load_collection(p,'coupang')

    def pilot(self,ch,p,*,wrong=False):
        # Exact approved aggregate contract, but invented response values and requests.
        # Use the production collection/journal machinery; only sweep sequence mocked.
        if ch=='coupang':
            outcomes=[('c_daily','RECEIVED')]*3+[('c_daily','EMPTY')]*2+[('c_daily','FAILED')]+[('c_minute','RECEIVED')]+[('c_minute','EMPTY')]*3
        else:
            outcomes=[('n_conditional','RECEIVED')]*5+[('n_changed','RECEIVED')]*4
        if wrong: outcomes[0]=(outcomes[0][0],'EMPTY')
        itr=iter(outcomes)
        def send(url,body):
            if url.path.endswith('/oauth2/token'): return 200,b'{}'
            route,state=next(itr)
            if state=='FAILED': return 504,b''
            data=[{'orderId':123}] if state=='RECEIVED' else []
            if ch=='coupang': return self.cp(data)
            return 200,d.json_bytes({'data':{('contents' if route=='n_conditional' else 'lastChangeStatuses'):data}})
        c=self.client(ch,send,10); col=d.Collection(c,p)
        def sweep(now):
            if ch=='naver': c.authenticate(); col.auth_calls=1
            n=Counter()
            for route,state in outcomes:
                i=n[route]; n[route]+=1
                if route=='c_daily': params={'createdAtFrom':'2026-11-25+09:00','createdAtTo':'2026-12-01+09:00','status':d.STATUSES[i],'maxPerPage':50}
                elif route=='c_minute': params={'createdAtFrom':'2026-12-01T11:00+09:00','createdAtTo':'2026-12-01T12:00+09:00','status':d.STATUSES[i],'searchType':'timeFrame'}
                elif route=='n_conditional':
                    end=NOW-timedelta(days=i); start=end-timedelta(hours=12)
                    params={'from':start.isoformat(timespec='milliseconds'),'to':end.isoformat(timespec='milliseconds'),'rangeType':'PAYED_DATETIME','page':1,'pageSize':100}
                else: params={'lastChangedFrom':'2026-12-01T00:00:00.000+09:00','lastChangedTo':'2026-12-01T12:00:00.000+09:00','moreSequence':i+1,'limitCount':100}
                col.get(route,params=params)
        from collections import Counter
        col._collect=sweep; col.collect(NOW)
        return col

    def test_approved_exact_counts_both_channels(self):
        for ch in d.HOSTS:
            with self.subTest(channel=ch):
                p=self.folder(ch); self.pilot(ch,p)
                before={q.name:hashlib.sha256(q.read_bytes()).hexdigest() for q in p.iterdir()}
                rows,keys,errors=f.load_pilot(p,ch,approved=True)
                self.assertEqual(len(rows),9); self.assertEqual(errors,f.APPROVED_ERRORS[ch]); self.assertEqual(len(keys),10 if ch=='coupang' else 9)
                self.assertEqual(before,{q.name:hashlib.sha256(q.read_bytes()).hexdigest() for q in p.iterdir()})

    def test_wrong_distribution_even_when_eligible(self):
        for ch in d.HOSTS:
            with self.subTest(channel=ch):
                p=self.folder(ch); self.pilot(ch,p,wrong=True)
                self.assertEqual(len(f.load_pilot(p,ch)[0]),9)
                with self.assertRaisesRegex(d.Stop,'PILOT_APPROVED_COUNTS_MISMATCH'): f.load_pilot(p,ch,approved=True)

    def test_unapproved_cli_run_denied_before_access(self):
        with patch.object(f,'FOLLOWUP_ENABLED',True),patch.object(f,'run_live',side_effect=AssertionError) as live,patch.object(f,'read_pilots',side_effect=AssertionError) as read,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(f.main(['--collect-followup','a'*32,'--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']),2)
            self.assertEqual(f.main(['--inspect-pilot','a'*32,'--confirm-private-storage']),2)
            live.assert_not_called(); read.assert_not_called()
        self.assertEqual([json.loads(x)['reason'] for x in out.getvalue().splitlines()],['PILOT_NOT_APPROVED']*2)

    def test_repeated_cursor_reason_persisted(self):
        p=self.folder('repeat')
        def send(url,body): return self.cp([],nextToken='LOOP') if url.path.endswith('/seller-products') else self.cp([])
        col=f.Followup(self.client('coupang',send),p,[],set()); col.collect(NOW)
        idx=json.loads((p/'index.json').read_bytes()); self.assertTrue(idx['bounded_limit_observed']); self.assertEqual(idx['stop_reason'],'REPEATED_CURSOR')
        self.assertEqual(col.summary()['routes']['c_products'],{'EMPTY':2,'REPEATED_CURSOR':1,'DUPLICATE_SKIPPED':1})
        self.assertEqual(col.summary()['stop_reason'],'REPEATED_CURSOR'); d.load_collection(p,'coupang')
        self.assertTrue(any(e['route']=='c_returns' and e['params'].get('status')=='PR' for e in col.events))

    def test_no_cursor_not_partial(self):
        p=self.folder('normal'); col=f.Followup(self.client('coupang',lambda *a:self.cp([])),p,[],set()); col.collect(NOW)
        idx=json.loads((p/'index.json').read_bytes()); self.assertFalse(idx['bounded_limit_observed']); self.assertIsNone(idx['stop_reason']); d.load_collection(p,'coupang')

if __name__=='__main__': unittest.main()
