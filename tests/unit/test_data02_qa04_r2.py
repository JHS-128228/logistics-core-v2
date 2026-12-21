"""F07, pilot and local boundary tests; all inputs synthetic, no live API."""
import contextlib, importlib.util, io, json, os, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location('data02_r2',Path(__file__).resolve().parents[2]/'scripts'/'prepare_data02.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
NOW=datetime(2026,12,1,12,tzinfo=m.KST)

class R2(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve(); self.folder=self.root/'run'; self.folder.mkdir()
        self.company=self.root/'CompanyData'; self.company.mkdir(); self.project=self.root/'project'; self.project.mkdir()
        guard=patch.object(m.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)
    def client(self,send,ch='coupang',**kw):
        return m.Client(ch,{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'x','COUPANG_SECRET_KEY':'x'} if ch=='coupang' else {},send,False,**kw)
    def invalid_cursor(self):
        sent=[]
        def send(*args):
            sent.append(args); return 200,m.json_bytes({'code':200,'data':[],'nextToken':'BAD\nCURSOR'} if len(sent)==1 else {'code':200,'data':[]})
        c=self.client(send); m.Collection(c,self.folder).collect(NOW); return c,sent
    def idx(self): return json.loads((self.folder/'index.json').read_bytes())
    def change(self,index,i,event,*,intent=False):
        index['events'][i-1]=event; (self.folder/'index.json').write_bytes(m.json_bytes(index)); (self.folder/f'{i:03d}_result.json').write_bytes(m.json_bytes(event))
        if intent:
            p=self.folder/f'{i:03d}_intent.json'; old=json.loads(p.read_bytes()); old['params']=event['params']; p.write_bytes(m.json_bytes(old))
    def test_f07_partial_verified_and_not_sent(self):
        c,sent=self.invalid_cursor(); idx=self.idx(); e=idx['events'][1]
        self.assertEqual((e['attempted'],e['preflight_rejected'],e['error']),(False,True,'INVALID_READ_QUERY'))
        self.assertEqual(c.calls,len(sent)); self.assertTrue(idx['bounded_limit_observed']); self.assertFalse(any('BAD' in a[1] for a in sent))
        rows,counts,bounded=m.load_collection(self.folder,'coupang'); self.assertTrue(rows and bounded); self.assertEqual(counts['c_daily']['PREFLIGHT_REJECTED'],1)
        self.assertFalse((self.folder/'002_c_daily.json').exists())
    def test_valid_request_cannot_be_disguised_as_preflight_rejection(self):
        self.invalid_cursor(); idx=self.idx(); e=idx['events'][1]; e['params']['nextToken']='VALID'
        self.change(idx,2,e,intent=True)
        with self.assertRaisesRegex(m.Stop,'INVALID_INDEX'): m.load_collection(self.folder,'coupang')
    def test_rejection_error_code_must_match(self):
        self.invalid_cursor(); idx=self.idx(); e=idx['events'][1]; e['error']='INVALID_TARGET'; self.change(idx,2,e)
        with self.assertRaisesRegex(m.Stop,'INVALID_INDEX'): m.load_collection(self.folder,'coupang')
    def test_rejected_record_cannot_have_raw_hash(self):
        self.invalid_cursor(); idx=self.idx(); e=idx['events'][1]; e['sha256']='0'*64; self.change(idx,2,e)
        with self.assertRaisesRegex(m.Stop,'INVALID_INDEX'): m.load_collection(self.folder,'coupang')
    def test_coupang_pilot_cap(self):
        sent=[]
        def send(*args): sent.append(args); return 200,b'{"code":200,"data":[]}'
        c=self.client(send,call_limit=m.PILOT_CALLS); m.Collection(c,self.folder).collect(NOW); idx=self.idx()
        self.assertEqual((len(sent),idx['calls'],idx['call_limit'],idx['stop_reason']),(10,10,10,'BUDGET_EXHAUSTED')); self.assertTrue(m.load_collection(self.folder,'coupang')[2])
    def test_naver_pilot_cap_includes_auth(self):
        sent=[]
        def send(method,url,*args):
            sent.append(url)
            if 'oauth2/token' in url: return 200,b'{"access_token":"SYNTH"}'
            if 'last-changed-statuses' in url: return 200,b'{"data":{"lastChangeStatuses":[]}}'
            return 200,b'{"data":{"contents":[]}}'
        c=self.client(send,'naver',call_limit=m.PILOT_CALLS)
        def auth(): c._send('POST','/external/v1/oauth2/token','',{},b'SYNTH'); c.token='SYNTH'
        with patch.object(c,'authenticate',side_effect=auth): m.Collection(c,self.folder).collect(NOW)
        idx=self.idx(); self.assertEqual((len(sent),idx['auth_calls'],sum(e['attempted'] for e in idx['events'])),(10,1,9)); m.load_collection(self.folder,'naver')
        with self.assertRaisesRegex(m.Stop,'BUDGET_EXHAUSTED'): c._send('GET','/test','',{},None)
    def test_read_normal_and_hardlink_rejected(self):
        f=self.root/'safe.json'; f.write_bytes(b'SYNTH'); self.assertEqual(m.read_safe(f),b'SYNTH')
        os.link(f,self.root/'alias.json')
        with self.assertRaises(m.Stop): m.read_safe(f)
    def test_read_replacement_not_returned(self):
        f=self.root/'approved.json'; f.write_bytes(b'APPROVED'); other=self.root/'other.json'; other.write_bytes(b'OTHER'); real=m.checked
        def swap(p,*args,**kwargs):
            ret=real(p,*args,**kwargs)
            if p==f: os.replace(other,f)
            return ret
        with patch.object(m,'checked',side_effect=swap),self.assertRaises(m.Stop): m.read_safe(f)
    def test_preflight_no_secret_content_or_network(self):
        fake=SimpleNamespace(gensalt=lambda **kw:b'SALT',hashpw=lambda *a:b'HASH',checkpw=lambda *a:True)
        with patch.object(m,'verify_live_directory') as dirs,patch.object(m,'verify_credential_file') as files,patch.object(m,'credentials',side_effect=AssertionError),patch.object(m,'read_safe',side_effect=AssertionError),patch.object(m,'write_new',side_effect=AssertionError),patch.dict(sys.modules,{'bcrypt':fake,'logistics_core._db_windows_boundary':SimpleNamespace(WindowsBoundary=object)}):
            result=m.preflight(self.project,self.company)
        self.assertEqual(result['live_calls'],0); self.assertEqual(files.call_count,2); self.assertTrue(any(c.kwargs.get('private') for c in dirs.call_args_list)); self.assertFalse(list(self.company.iterdir()))
    def test_live_requires_private_confirmation(self):
        with patch.object(m,'preflight',side_effect=AssertionError),self.assertRaisesRegex(m.Stop,'PRIVATE_STORAGE_CONFIRMATION_REQUIRED'): m.run_live(self.project,self.company)
    def test_plan_and_preflight_no_unlock(self):
        with patch.object(m,'LIVE_ENABLED',False),contextlib.redirect_stdout(io.StringIO()) as out: self.assertEqual(m.main(['--plan']),0)
        p=json.loads(out.getvalue()); self.assertEqual(p['limits']['initial_live_calls_per_channel'],10); self.assertFalse(p['collection_enabled'] or p['export_enabled'])
        with patch.object(m,'preflight',return_value={'status':'PREFLIGHT_METADATA_OK','live_calls':0}),patch.object(m,'run_live',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()): self.assertEqual(m.main(['--preflight']),0)
    def test_actual_entry_uses_pilot_cap(self):
        for ch in m.HOSTS: (self.company/'data'/ch/'raw').mkdir(parents=True)
        with patch.object(m,'preflight'),patch.object(m,'credentials',return_value={}),patch.object(m,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(m,'verify_live_directory'),patch.object(m.Collection,'collect') as collect,patch.object(m,'Client',wraps=m.Client) as client,contextlib.redirect_stdout(io.StringIO()):
            m.run_live(self.project,self.company,private_storage_confirmed=True)
        self.assertEqual(collect.call_count,2); self.assertEqual([c.kwargs['call_limit'] for c in client.call_args_list],[10,10])

if __name__=='__main__': unittest.main()
