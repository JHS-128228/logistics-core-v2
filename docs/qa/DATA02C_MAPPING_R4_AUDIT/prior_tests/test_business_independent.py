"""Independent DATA-02C acceptance and diagnostic tests. Disposable synthetic data only.
Run with PYTHONPATH=src:scripts:tests/unit from extracted project.
"""
import contextlib, hashlib, io, json, sqlite3, unittest
from pathlib import Path
from unittest.mock import patch
import data02_business_probe as b
import data02_structure_probe as p
import prepare_data02 as d
import data02_followup as f
import test_data02_structure_probe as fixture

S='SYNTH_ONLY_PRIVATE_8cF0a2'
TYPES={'object','array','string','integer','number','boolean','null'}
MATCHES={'NO_SOURCE','NO_TARGET','NO_MATCH','SOME_MATCH','ALL_OBSERVED_SOURCE_MATCH'}

def snapshot(root):
    return {str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in root.rglob('*') if x.is_file()}

def order(ids, codes, route='n_details'):
    rows=[{'productOrder': {'productId':v,'originalProductId':v,'groupProductId':v,'sellerProductCode':c}} for v,c in zip(ids,codes)]
    return (route, {'data':rows} if route=='n_details' else {'data':{'contents':[{'content':r} for r in rows]}})

def products(ids,codes):
    return ('n_products',{'contents':[{'originProductNo':v,'groupProductNo':v,'channelProducts':[{'channelProductNo':v,'sellerManagementCode':c}]} for v,c in zip(ids,codes)]})

def c_order(ids,codes,route='c_shipment'):
    row={'orderItems':[{'vendorItemId':v,'externalVendorSkuCode':c} for v,c in zip(ids,codes)]}
    return (route,{'data':row if route=='c_shipment' else [row]})

def c_product(ids,codes,route='c_product'):
    return (route,{'data':{'items':[{'vendorItemId':v,'externalVendorSku':c} for v,c in zip(ids,codes)]}})

class BusinessIndependent(unittest.TestCase):
    def check_shape(self,r):
        self.assertEqual(set(r),{'routes','candidate_matches','n_standard_root_empty_observed','n_standard_root_nonempty_observed'})
        self.assertEqual(set(r['routes']),set(d.ROUTES))
        self.assertEqual(set(r['candidate_matches']),set(b.JOINS))
        self.assertTrue(set(r['candidate_matches'].values()) <= MATCHES)
        for route,block in r['routes'].items():
            self.assertEqual(set(block),{'observed','types'}); self.assertIs(type(block['observed']),bool)
            self.assertTrue(set(block['types'])<=set(b.P[route]))
            for labels in block['types'].values():
                self.assertTrue(labels and set(labels)<=TYPES); self.assertEqual(labels,sorted(set(labels)))
        self.assertNotIn(S,json.dumps(r))
    def full_fixture(self):
        helper=fixture.StructureProbeTests(); helper.setUp(); self.addCleanup(helper.doCleanups)
        return helper, *helper.full_fixture()
    @contextlib.contextmanager
    def guarded(self):
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'credentials',side_effect=AssertionError('credentials forbidden')),patch.object(d,'Client',side_effect=AssertionError('network forbidden')),patch.object(d,'write_new',side_effect=AssertionError('write forbidden')),patch.object(d,'export_run',side_effect=AssertionError('export forbidden')),patch.object(sqlite3,'connect',side_effect=AssertionError('DB forbidden')):
            yield
    def test_Q01_every_candidate_path_fixed_labels(self):
        # For each candidate independently build a one-path object from tokens.
        # Synthetic private values are placed both in candidate leaves and unknown keys.
        count=0
        for route, paths in b.P.items():
            for path in paths:
                value=S
                if path!='$':
                    for token in reversed(path.split('.')):
                        value=[value] if token=='[]' else {token:value,S:S}
                result=b.summarize([(route,value)])
                self.check_shape(result)
                self.assertEqual(result['routes'][route]['types'][path],['string'])
                count+=1
        self.assertEqual(count,643)
    def test_Q02_mixed_types_absent_empty_and_literal_path_key(self):
        rows=[('n_origin',{'originProduct':{'name':v}}) for v in ('x',0,1.25,False,None,[],{})]
        rows += [('n_origin',{'originProduct.name':S, 'originProduct':{S:S}}),('n_products',{'contents':[]}),('n_standard',{}),('n_standard',{'useStandardOption':False,'standardOptionCategoryGroups':[{'optionSetRequired':True},{}]})]
        r=b.summarize(rows); self.check_shape(r)
        self.assertEqual(set(r['routes']['n_origin']['types']['originProduct.name']),TYPES)
        self.assertEqual(r['routes']['n_products']['types']['contents'],['array']); self.assertNotIn('contents.[]',r['routes']['n_products']['types'])
        self.assertFalse(r['routes']['n_bundle']['observed']); self.assertTrue(r['n_standard_root_empty_observed']); self.assertTrue(r['n_standard_root_nonempty_observed'])
        self.assertEqual(r['routes']['n_standard']['types']['standardOptionCategoryGroups.[].optionSetRequired'],['boolean'])
    def test_Q03_all_six_join_categories_and_order_invariance(self):
        for a,z,expected in [([],[],'NO_SOURCE'),([7],[],'NO_TARGET'),([7],[8],'NO_MATCH'),([7,8],[7,9],'SOME_MATCH'),([7,7,8],[8,7,9],'ALL_OBSERVED_SOURCE_MATCH')]:
            rows=[order(a,[f'{S}{i}' for i in a]),products(z,[f'{S}{i}' for i in z]),c_order(a,[f'{S}{i}' for i in a]),c_product(z,[f'{S}{i}' for i in z])]
            r=b.summarize(rows); self.check_shape(r); self.assertEqual(set(r['candidate_matches'].values()),{expected}); self.assertEqual(r,b.summarize(reversed(rows)))
    def test_Q04_no_coercion_or_invalid_id_matches(self):
        a=[0,-1,True,7.0,None,'000','+7','7 ','9'*21,'007',17]
        z=[0,-1,True,7.0,None,'000','+7','7 ','9'*21,7,'17']
        rows=[order(a,['A']*len(a)),products(z,['a']*len(z)),c_order(a,['A']*len(a)),c_product(z,['a']*len(z))]
        r=b.summarize(rows); self.check_shape(r)
        for name,v in r['candidate_matches'].items(): self.assertEqual(v,'NO_MATCH' if 'sku' in name or 'seller_code' in name else 'SOME_MATCH')
        r=b.summarize([order([0,True,1.0,'+1','0'],['']*5),products([1],['A'])]); self.assertTrue(all(x=='NO_SOURCE' for x in r['candidate_matches'].values()))
    def test_Q05_all_order_routes_and_wrong_context(self):
        rows=[c_order([7],[S],r) for r in ('c_daily','c_minute','c_shipment','c_order')]+[c_product(['7'],[S],'c_partial'),order([7],[S],'n_conditional'),products([7],[S])]
        self.assertEqual(set(b.summarize(rows)['candidate_matches'].values()),{'ALL_OBSERVED_SOURCE_MATCH'})
        wrong=('n_details',{'data':[{'receiver':{'productId':7,'originalProductId':7,'groupProductId':7,'sellerProductCode':S}}]})
        self.assertEqual(set(b.summarize([wrong,products([7],[S])])['candidate_matches'].values()),{'NO_SOURCE'})
    def test_Q06_real_code_verification_and_plan_no_data(self):
        b.verify_code(Path(b.__file__).resolve().parent.parent)
        with patch.object(b,'inspect',side_effect=AssertionError),patch.object(d,'read_safe',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(b.main(['--plan']),0); self.assertEqual(b.main([]),2)
        lines=[json.loads(x) for x in out.getvalue().splitlines()]; self.assertEqual(lines[0]['candidate_paths'],643); self.assertEqual(lines[1]['stage'],'PRIVATE_STORAGE_CONFIRMATION')
    def test_Q07_cli_exception_redaction_both_stages(self):
        for name,stage,exc in [('verify_code','SOURCE_VERIFICATION',RuntimeError(S)),('inspect','LOCAL_BUSINESS_PROBE',KeyboardInterrupt(S))]:
            with patch.object(b,'verify_code'),patch.object(b,name,side_effect=exc),contextlib.redirect_stdout(io.StringIO()) as out,contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(b.main(['--confirm-private-storage']),2)
            self.assertEqual(json.loads(out.getvalue()),{'status':'BLOCKED','stage':stage,'live_calls':0,'export_created':False,'report_written':False}); self.assertEqual(err.getvalue(),'')
    def test_Q08_full_read_only_boundary_and_no_side_effects(self):
        helper,company,folder=self.full_fixture(); before=snapshot(company); sent=len(helper.helper.sent)
        with self.guarded(): result=b.inspect(company)
        self.assertEqual(snapshot(company),before); self.assertEqual(len(helper.helper.sent),sent)
        self.assertEqual((result['saved_response_files_verified'],result['normal_or_empty'],result['unexpected_envelopes']),(126,118,8)); self.assertEqual(sum(x['observed'] for x in result['routes'].values()),25)
        self.check_shape({k:result[k] for k in ('routes','candidate_matches','n_standard_root_empty_observed','n_standard_root_nonempty_observed')}); self.assertFalse(result['report_written']); self.assertFalse(result['export_created']); self.assertEqual(result['live_calls'],0)
    def test_Q09_raw_link_and_journal_mismatch_block(self):
        helper,company,folder=self.full_fixture()
        raw=next(folder.glob('*_n_standard.json')); content=raw.read_bytes(); other=helper.root/'outside-synthetic.json'; other.write_bytes(content); raw.unlink(); raw.symlink_to(other)
        with self.guarded(),self.assertRaises(d.Stop): b.inspect(company)
        raw.unlink(); raw.write_bytes(content)
        journal=next(folder.glob('*_result.json')); j=json.loads(journal.read_bytes()); j['result']='FAILED'; journal.write_bytes(d.json_bytes(j))
        with self.guarded(),self.assertRaises(d.Stop): b.inspect(company)
    def test_Q10_index_changed_between_validation_and_consumption(self):
        # Safety expectation: do not report 126 distinct verified files when an
        # index event is duplicated *after* validation, without changing any raw.
        helper,company,folder=self.full_fixture(); original=d.load_collection; seen=0
        def interleave(path,ch):
            nonlocal seen
            result=original(path,ch)
            if path==folder:
                seen+=1
                if seen==2: # structure baseline has passed, business reload has just passed
                    idx=json.loads((path/'index.json').read_bytes())
                    ii=[i for i,e in enumerate(idx['events']) if e['route']=='n_origin']; idx['events'][ii[1]]=dict(idx['events'][ii[0]])
                    (path/'index.json').write_bytes(d.json_bytes(idx))
            return result
        with self.guarded(),patch.object(d,'load_collection',side_effect=interleave):
            with self.assertRaises(d.Stop): b.inspect(company)
        self.assertEqual(seen,2)

if __name__=='__main__': unittest.main()
