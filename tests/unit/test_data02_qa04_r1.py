"""QA04-R1 development regression: synthetic only, no operational files or network."""
import importlib.util
from pathlib import Path
from datetime import datetime
import contextlib, io, json, tempfile, unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('data02_r1',Path(__file__).resolve().parents[2]/'scripts'/'prepare_data02.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
NOW=datetime(2026,12,1,12,tzinfo=m.KST)

class R1(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve(); self.company=self.root/'CompanyData'; self.company.mkdir()
        self.project=self.root/'logistics_core_project'; self.project.mkdir(); self.run='e'*32
        self.folders={ch:m.mkdir_chain(self.company,'data',ch,'raw','data02',self.run) for ch in m.HOSTS}
        guard=patch.object(m.request.OpenerDirector,'open',side_effect=AssertionError('network forbidden')); guard.start(); self.addCleanup(guard.stop)
    def client(self,ch,send):
        c=m.Client(ch,{'COUPANG_VENDOR_ID':'TEST','COUPANG_ACCESS_KEY':'x','COUPANG_SECRET_KEY':'x'} if ch=='coupang' else {},send,False); c.token='TEST'; return c
    def read(self,ch): return json.loads((self.folders[ch]/'index.json').read_bytes())
    def test_rate_and_auth_stop_immediate(self):
        for status in (401,429):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as t:
                c=self.client('coupang',lambda *a:(status,b'PRIVATE_ERROR'))
                col=m.Collection(c,Path(t).resolve()); col.collect(NOW)
                index=json.loads((Path(t)/'index.json').read_bytes())
                self.assertEqual((c.calls,index['state'],index['stop_reason']),(1,'STOPPED',f'HTTP_{status}'))
                self.assertNotIn('PRIVATE_ERROR',json.dumps(index))
    def test_repeated_403_5xx_network_stop(self):
        for status in (403,503,None):
            def send(*a):
                if status is None: raise m.Stop('NETWORK_ERROR')
                return status,b'PRIVATE'
            with self.subTest(status=status), tempfile.TemporaryDirectory() as t:
                c=self.client('coupang',send); col=m.Collection(c,Path(t).resolve()); col.collect(NOW)
                self.assertEqual(c.calls,3); self.assertEqual(col.halted,'CONSECUTIVE_FAILURES')
    def test_permission_failure_does_not_block_other_route_after_success(self):
        results=iter([(403,b''),(200,b'{"code":200,"data":[]}'),(503,b''),(503,b'')])
        c=self.client('coupang',lambda *a:next(results)); col=m.Collection(c,self.folders['coupang'])
        for state in m.STATUSES[:4]: col.get('c_daily',params={'status':state})
        self.assertEqual(c.calls,4); self.assertIsNone(col.halted)
    def test_journal_and_counter_replay(self):
        c=self.client('coupang',lambda *a:(200,b'{"code":200,"data":[]}'))
        col=m.Collection(c,self.folders['coupang']); col.collect(NOW); idx=self.read('coupang')
        self.assertEqual(idx['format_version'],2); self.assertEqual(idx['calls'],len(idx['events']))
        self.assertEqual(idx['events'][0]['params']['status'],'ACCEPT')
        self.assertEqual(idx['events'][0]['sequence'],1)
        self.assertTrue((self.folders['coupang']/'001_intent.json').exists())
        self.assertTrue((self.folders['coupang']/'001_result.json').exists())
        rows,counts,_=m.load_collection(self.folders['coupang'],'coupang')
        self.assertEqual(counts['c_daily']['EMPTY'],6); self.assertTrue(rows)
        p=self.folders['coupang']/'001_result.json'; v=json.loads(p.read_bytes()); v['params']['status']='INSTRUCT'; p.write_bytes(m.json_bytes(v))
        with self.assertRaisesRegex(m.Stop,'INVALID_INDEX'): m.load_collection(self.folders['coupang'],'coupang')
    def test_auth_checkpoint_after_failure(self):
        c=self.client('naver',lambda *a:self.fail('network'))
        def auth(): c.calls+=1; raise m.Stop('HTTP_401')
        with patch.object(c,'authenticate',side_effect=auth),self.assertRaisesRegex(m.Stop,'HTTP_401'):
            m.Collection(c,self.folders['naver']).collect(NOW)
        idx=self.read('naver'); self.assertEqual((idx['calls'],idx['auth_calls'],idx['state']),(1,1,'STOPPED')); self.assertEqual(idx['events'],[])
        rows,_,_=m.load_collection(self.folders['naver'],'naver'); self.assertEqual(rows,[])
    def test_local_write_failure_stops_before_next_call(self):
        c=self.client('coupang',lambda *a:(200,b'{"code":200,"data":[]}'))
        orig=m.write_new
        def fail_raw(p,data):
            if p.name=='001_c_daily.json': raise m.Stop('UNSAFE_PATH')
            return orig(p,data)
        with patch.object(m,'write_new',side_effect=fail_raw),self.assertRaisesRegex(m.Stop,'LOCAL_STORAGE_FAILURE'):
            m.Collection(c,self.folders['coupang']).collect(NOW)
        self.assertEqual(c.calls,1); self.assertEqual(self.read('coupang')['stop_reason'],'LOCAL_STORAGE_FAILURE')
    def test_local_review_partial_no_network_no_value(self):
        m.write_new(self.folders['coupang']/'001_c_daily.json',b'{"code":200,"data":[{"orderId":123456789,"PRIVATE_DYNAMIC":{"name":"PRIVATE_VALUE"}}]}')
        m.write_new(self.folders['coupang']/'002_c_daily.json',b'{')
        with patch.object(m,'transport',side_effect=AssertionError),patch.object(m,'credentials',side_effect=AssertionError):
            result=m.local_structure_review(self.company,self.run)
        review=self.company/'data'/'data02_private_review'/result['review']; v=json.loads(review.read_bytes()); body=json.dumps(v)
        self.assertEqual(v['channels']['coupang']['state'],'UNVERIFIED_PARTIAL_LOCAL_ONLY'); self.assertNotIn('PRIVATE_VALUE',body); self.assertNotIn('123456789',body)
        self.assertIn('PRIVATE_DYNAMIC',body); self.assertIn('INVALID_OR_INCOMPLETE_JSON',body); self.assertFalse((self.project/'data').exists())
    def test_collection_and_export_independent_cli(self):
        with patch.object(m,'LIVE_ENABLED',True),patch.object(m,'checked'),patch.object(m,'run_live',return_value=self.run) as run,patch.object(m,'export_run',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(m.main(['--collect','--allow-live-read','--qa04-reviewed']),0)
            self.assertEqual(m.main(['--replay',self.run,'--qa04-reviewed']),2); run.assert_called_once()
    def test_live_acl_failure_before_credentials_or_network(self):
        with patch.object(m,'verify_live_directory',side_effect=m.Stop('WINDOWS_ACL_UNVERIFIED')),patch.object(m,'credentials',side_effect=AssertionError),patch.object(m,'transport',side_effect=AssertionError):
            with self.assertRaisesRegex(m.Stop,'WINDOWS_ACL_UNVERIFIED'): m.run_live(self.project,self.company,private_storage_confirmed=True)
    def test_export_gate_is_separate_from_network_gate(self):
        with patch.object(m,'EXPORT_ENABLED',True),patch.object(m,'LIVE_ENABLED',False),patch.object(m,'checked'),patch.object(m,'run_live',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(m.main(['--collect','--allow-live-read','--qa04-reviewed']),2)
    def test_query_values_and_missing_required(self):
        bad=[('c_daily',{'createdAtFrom':'2026-99-01+09:00'}),('c_daily',{'maxPerPage':51}),('c_daily',{'status':'INVALID'}),('c_daily',{'createdAtFrom':'2026-11-01+09:00','createdAtTo':'2026-12-01+09:00'}),('n_changed',{'lastChangedFrom':'2026-12-01T00:00:00'}),('n_conditional',{'page':True})]
        for route,params in bad:
            with self.subTest(route=route,params=params),self.assertRaisesRegex(m.Stop,'INVALID_READ_QUERY'): m.route_request(route,'TEST',params=params)
        with self.assertRaisesRegex(m.Stop,'INVALID_READ_QUERY'): m.route_request('c_daily','TEST',params={'status':'ACCEPT'},complete=True)
    def test_all_routes_have_envelope_and_path_candidate(self):
        self.assertEqual(set(m.ROUTES),set(m.EXPORT_SCHEMAS)); self.assertEqual(set(m.C_LIST)|set(m.C_OBJECT),{r for r in m.ROUTES if r.startswith('c_')})
        self.assertEqual(m.response_state('c_return',{'code':200,'data':[]}), 'EMPTY')
        self.assertEqual(m.response_state('c_return',{'code':200,'data':{}}), 'UNEXPECTED_ENVELOPE')
        self.assertEqual(m.response_state('n_changed',{'data':{'contents':[]}}), 'UNEXPECTED_ENVELOPE')
    def test_path_and_type_rejection(self):
        for route,obj in [('c_daily',{'code':200,'data':[{'receiver':{'name':{'orderId':'12'}}}]}),('n_origin',{'originProduct':{'productOrder':{'productId':'12'}}}),('c_daily',{'code':200,'data':[{'quantity':True}]}),('n_details',{'data':[{'productOrder':{'lastChangedType':'CLAIM_REQUESTED'}}]})]:
            self.assertTrue(list(m.path_issues(obj,m.export_schema(route,obj))))
        obj={'data':{'lastChangeStatuses':[{'productOrderId':'123','lastChangedType':'CLAIM_REQUESTED'}]}}
        self.assertFalse(list(m.path_issues(obj,m.export_schema('n_changed',obj))))
        self.assertEqual(m.Synth([('naver',obj)]).convert(obj,'naver')['data']['lastChangeStatuses'][0]['lastChangedType'],'CLAIM_REQUESTED')
    def test_unknown_change_enum_not_copied(self):
        obj={'lastChangedType':'PRIVATE_NOT_A_CODE'}; s=m.Synth([('naver',obj)])
        self.assertNotEqual(s.convert(obj,'naver')['lastChangedType'],obj['lastChangedType']); self.assertEqual(s.unknown_enums,1)

if __name__=='__main__': unittest.main()
