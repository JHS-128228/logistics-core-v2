"""QA04-R2 independent tests. No real API or operational paths. Native Windows ACL mocked only where explicitly stated."""
import contextlib, importlib.util, io, json, os, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(os.environ['QA04_PROJECT'])
spec=importlib.util.spec_from_file_location('candidate', ROOT/'scripts'/'prepare_data02.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
NOW=datetime(2026,12,1,12,tzinfo=m.KST)
class IndependentR2(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve(); self.project=self.root/'project'; self.project.mkdir(); self.company=self.root/'CompanyData'; self.company.mkdir(); (self.project/'scripts').mkdir()
        self.run='f'*32
        self.folder=m.mkdir_chain(self.company,'data','coupang','raw','data02',self.run)
        g=patch.object(m.request.OpenerDirector,'open',side_effect=AssertionError('NETWORK FORBIDDEN')); g.start(); self.addCleanup(g.stop)
    def client(self,send,limit=10):
        return m.Client('coupang',{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'SYNTH','COUPANG_SECRET_KEY':'SYNTH'},send,False,call_limit=limit)
    def rejected(self):
        sent=[]
        def send(*a):
            sent.append(a); return 200,m.json_bytes({'code':200,'data':[],'nextToken':'\rBAD'} if len(sent)==1 else {'code':200,'data':[]})
        c=self.client(send); m.Collection(c,self.folder).collect(NOW)
        return sent,json.loads((self.folder/'index.json').read_bytes())
    def test_C01_rejection_and_budget_coexist(self):
        sent,idx=self.rejected(); rows,counts,bounded=m.load_collection(self.folder,'coupang')
        self.assertEqual(len(sent),10); self.assertEqual(idx['calls'],10); self.assertEqual(len(rows),10); self.assertEqual(len(idx['events']),11); self.assertTrue(bounded)
        self.assertEqual(counts['c_daily']['PREFLIGHT_REJECTED'],1); self.assertTrue(all('BAD' not in x[1] for x in sent)); self.assertFalse((self.folder/'002_c_daily.json').exists())
    def test_C02_rejected_intent_mismatch(self):
        self.rejected(); p=self.folder/'002_intent.json'; i=json.loads(p.read_bytes()); i['attempted']=True; p.write_bytes(m.json_bytes(i))
        with self.assertRaises(m.Stop): m.load_collection(self.folder,'coupang')
    def test_C03_rejected_orphan_response(self):
        self.rejected(); (self.folder/'002_c_daily.json').write_bytes(b'{"code":200,"data":[]}')
        with self.assertRaisesRegex(m.Stop,'UNEXPECTED_RAW_FILES'): m.load_collection(self.folder,'coupang')
    def test_C04_invalid_attempt_counter(self):
        _,idx=self.rejected(); idx['call_limit']=9; (self.folder/'index.json').write_bytes(m.json_bytes(idx))
        with self.assertRaisesRegex(m.Stop,'INVALID_INDEX'): m.load_collection(self.folder,'coupang')
    def test_C05_real_auth_path_and_run_entry_pilot(self):
        # Actual Client.authenticate, call/collect/run_live; mock bcrypt primitive, OS guard and HTTP transport only.
        (self.company/'data'/'naver'/'raw').mkdir(parents=True)
        sent=[]; cls=m.Client
        def send(method,url,headers,body):
            sent.append((method,url))
            if 'oauth2/token' in url: return 200,b'{"access_token":"SYNTH","token_type":"Bearer","expires_in":3600}'
            if 'coupang' in url: return 200,b'{"code":200,"data":[]}'
            if 'last-changed-statuses' in url: return 200,b'{"data":{"lastChangeStatuses":[]}}'
            return 200,b'{"data":{"contents":[]}}'
        def factory(ch,creds,**kw): return cls(ch,creds,send,False,**kw)
        creds={'coupang':{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'SYNTH','COUPANG_SECRET_KEY':'SYNTH'},'naver':{'NAVER_CLIENT_ID':'SYNTH','NAVER_CLIENT_SECRET':'SYNTH'}}
        fake=SimpleNamespace(hashpw=lambda *a:b'SYNTH')
        with patch.object(m,'preflight'),patch.object(m,'verify_live_directory'),patch.object(m,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(m,'credentials',side_effect=lambda c,ch:creds[ch]),patch.object(m,'Client',side_effect=factory),patch.dict(sys.modules,{'bcrypt':fake}),contextlib.redirect_stdout(io.StringIO()): run=m.run_live(self.project,self.company,private_storage_confirmed=True)
        self.assertEqual(sum('coupang' in u for _,u in sent),10); self.assertEqual(sum('naver' in u for _,u in sent),10); self.assertEqual(sum('oauth2/token' in u for _,u in sent),1)
        for ch in m.HOSTS:
            f=self.company/'data'/ch/'raw'/'data02'/run; idx=json.loads((f/'index.json').read_bytes()); self.assertEqual(idx['calls'],10); self.assertEqual(idx['auth_calls'],int(ch=='naver')); m.load_collection(f,ch)
        self.assertFalse((self.project/'data').exists())
    def test_C06_rate_limit_on_last_budget_slot(self):
        calls=[]
        def send(*a):
            calls.append(a); return (429,b'') if len(calls)==10 else (200,b'{"code":200,"data":[]}')
        m.Collection(self.client(send),self.folder).collect(NOW); idx=json.loads((self.folder/'index.json').read_bytes()); self.assertEqual((len(calls),idx['stop_reason'],idx['calls']),(10,'HTTP_429',10)); m.load_collection(self.folder,'coupang')
    def test_C07_symlink_swap_blocked(self):
        f=self.root/'approved'; f.write_bytes(b'APPROVED'); other=self.root/'other'; other.write_bytes(b'OTHER'); original=m.checked
        def swap(p,*a,**kw):
            r=original(p,*a,**kw)
            if p==f: f.unlink(); f.symlink_to(other)
            return r
        with patch.object(m,'checked',side_effect=swap),self.assertRaises(m.Stop): m.read_safe(f)
    def test_C08_regular_parent_replacement_read_blocked(self):
        d=self.root/'dir'; d.mkdir(); f=d/'approved'; f.write_bytes(b'APPROVED'); replacement=self.root/'replacement'; replacement.mkdir(); (replacement/'approved').write_bytes(b'OTHER'); original=m.checked
        def swap(p,*a,**kw):
            r=original(p,*a,**kw)
            if p==f: d.rename(self.root/'old'); replacement.rename(d)
            return r
        with patch.object(m,'checked',side_effect=swap),self.assertRaises(m.Stop): m.read_safe(f)
    def test_C09_local_review_destination_private_gate(self):
        # Simulate an existing child directory with an explicit untrusted read ACE.
        # Mock only Windows ACL decision, actual CLI and report creation on Linux.
        target=self.company/'data'/'data02_private_review'; target.mkdir()
        (self.folder/'001_c_daily.json').write_bytes(b'{"code":200,"data":[{"SYNTH_PRIVATE_KEY":1}]}')
        checked_dirs=[]
        def acl(p,*,private=False):
            checked_dirs.append((p,private))
            if p==target: raise m.Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')
        with patch.object(m,'__file__',str(self.project/'scripts'/'prepare_data02.py')),patch.object(m,'LIVE_ENABLED',True),patch.object(m,'verify_live_directory',side_effect=acl),contextlib.redirect_stdout(io.StringIO()) as out:
            rc=m.main(['--local-review',self.run,'--qa04-reviewed'])
        self.assertEqual((rc,list(target.iterdir())),(2,[]),'report destination never passed to private ACL gate; CLI='+out.getvalue())
    def test_C10_preflight_block_before_credentials(self):
        with patch.object(m,'preflight',side_effect=m.Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')),patch.object(m,'credentials',side_effect=AssertionError('credentials read')),patch.object(m,'Client',side_effect=AssertionError('client created')),self.assertRaisesRegex(m.Stop,'WINDOWS_PRIVATE_ACL_UNVERIFIED'):
            m.run_live(self.project,self.company,private_storage_confirmed=True)
if __name__=='__main__': unittest.main()
