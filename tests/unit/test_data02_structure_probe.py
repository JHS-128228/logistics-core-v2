"""Synthetic-only value-free structure probe tests; no real network or storage."""
import contextlib
import hashlib
import io
import json
import unittest
from unittest.mock import patch
from pathlib import Path
import test_data02_naver_recovery as fixture
import data02_structure_probe as p
import prepare_data02 as d
import data02_followup as f

SECRET='PRIVATE_SENTINEL_42'

class StructureProbeTests(unittest.TestCase):
    def setUp(self):
        self.helper=fixture.NaverRecoveryTests(); self.helper.setUp()
        self.addCleanup(self.helper.doCleanups)
        self.root=self.helper.root

    def full_fixture(self):
        company=self.helper.prior_fixture()
        root=company/'data'/'naver'/'raw'/'data02'
        d.write_new(root/f'naver-recovery-{f.APPROVED_FOLLOWUP}.json',d.json_bytes({'run':p.RECOVERY_RUN,'state':'CLAIMED'}))
        folder=root/p.RECOVERY_RUN; folder.mkdir()
        entries=[('n_products',0),('n_carriers',0)]
        for r,n in (('n_origin',16),('n_channel',15),('n_group',8)):
            entries.extend((r,i) for i in range(n))
        for i in range(5): entries.extend([('n_guides',i),('n_standard',i)])
        pending=iter(entries)
        def send(url,body):
            if 'oauth2/token' in url.path: return 200,b'{}'
            route,i=next(pending)
            obj={'n_products':{'contents':[{'channelProducts':[{'deliveryBundleGroupId':123}]}]},
                 'n_carriers':[{}], 'n_origin':{'originProduct':{'deliveryInfo':{'deliveryBundleGroupId':456}}},
                 'n_channel':{'originProduct':{}},'n_group':{'groupProduct':{}},
                 'n_guides':{'useOptionYn':True,'optionGuides':[]},
                 'n_standard':{'data':{'optionSetRequired':'false'},SECRET:SECRET}}[route]
            return 200,d.json_bytes(obj)
        c=self.helper.client('naver',send); col=d.Collection(c,folder)
        def sweep(now):
            c.authenticate(); col.auth_calls=1
            for route,i in entries:
                kw={}
                if route=='n_products': kw['body']={'page':1,'size':100}
                if route in ('n_guides','n_standard'): kw['params']={'categoryId':str(300+i)}
                if d.ROUTES[route][3]: kw['target']=str(100+i)
                col.get(route,**kw)
        col._collect=sweep; col.collect(fixture.NOW)
        return company,folder

    def test_types_only_and_unknown_keys(self):
        obj={'data':{'optionSetRequired':SECRET},SECRET:{'name':SECRET},'optionSetRequired':None}
        s=p.shape(obj,p.DIAGNOSTICS['n_standard'])
        self.assertEqual(s['data.optionSetRequired'],['string']); self.assertEqual(s['optionSetRequired'],['null'])
        self.assertNotIn(SECRET,json.dumps(s))
        self.assertEqual(p.shape({'data':[]},('data','data.[]')),{'data':['array'],'data.[]':['absent']})
        self.assertEqual(p.shape([{'optionSetRequired':True},{'optionSetRequired':1}],('[].optionSetRequired',)),{'[].optionSetRequired':['boolean','integer']})

    def test_all_126_verified_and_unchanged(self):
        company,folder=self.full_fixture()
        before={x:hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()}
        sent=len(self.helper.sent)
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'credentials',side_effect=AssertionError),patch.object(d,'Client',side_effect=AssertionError),patch.object(d,'write_new',side_effect=AssertionError):
            result=p.inspect(company)
        self.assertEqual(result['saved_response_files_verified'],126)
        self.assertEqual(result['unexpected_envelopes'],8)
        self.assertEqual(result['mismatches']['c_history'][0]['responses'],3)
        self.assertEqual(result['mismatches']['n_standard'][0]['responses'],5)
        self.assertTrue(result['naver_bundle_candidate_present']['n_products'])
        self.assertNotIn(SECRET,json.dumps(result)); self.assertNotIn('456',json.dumps(result))
        self.assertEqual(before,{x:hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()})
        self.assertEqual(sent,len(self.helper.sent))

    def test_modified_diagnostic_file_blocked(self):
        company,folder=self.full_fixture()
        next(folder.glob('*_n_standard.json')).write_bytes(b'{}')
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'):
            with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): p.inspect(company)

    def test_wrong_marker_blocked(self):
        company,folder=self.full_fixture()
        (folder.parent/f'naver-recovery-{f.APPROVED_FOLLOWUP}.json').write_bytes(b'{}')
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'):
            with self.assertRaisesRegex(d.Stop,'RECOVERY_MARKER_MISMATCH'): p.inspect(company)

    def test_cli_no_confirmation_and_exception_redacted(self):
        with patch.object(p,'inspect',side_effect=RuntimeError(SECRET)) as inspect,patch.object(p,'verify_code'),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(p.main([]),2); inspect.assert_not_called()
            self.assertEqual(p.main(['--confirm-private-storage']),2); inspect.assert_called_once()
        self.assertNotIn(SECRET,out.getvalue())

if __name__=='__main__': unittest.main()
