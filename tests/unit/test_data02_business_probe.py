"""Synthetic-only; no real API/credentials/database or production fixtures."""
import contextlib
import hashlib
import io
import json
import unittest
from unittest.mock import patch
import test_data02_structure_probe as fixture
import data02_business_probe as b
import prepare_data02 as d

PRIVATE='PRIVATE_RAW_SENTINEL_456789'

class BusinessProbeTests(unittest.TestCase):
    def test_static_paths_and_all_routes(self):
        self.assertEqual(set(b.P),set(d.ROUTES))
        self.assertEqual(len(b.JOINS),6)
        self.assertTrue(all(path in b.P[r] for _,src,dst in b.JOINS.values() for r,path in src+dst))

    def test_types_and_unknown_keys_are_not_values(self):
        obj={'originProduct':{'name':PRIVATE,'detailAttribute':{'sellerCodeInfo':{'sellerManagementCode':PRIVATE}},PRIVATE:{'vendorItemId':PRIVATE}},PRIVATE:PRIVATE}
        result=b.summarize([('n_origin',obj)])
        self.assertEqual(result['routes']['n_origin']['types']['originProduct.detailAttribute.sellerCodeInfo.sellerManagementCode'],['string'])
        self.assertNotIn(PRIVATE,json.dumps(result)); self.assertFalse(result['routes']['n_bundle']['observed'])
        self.assertNotIn('originProduct.deliveryInfo.deliveryBundleGroupId',result['routes']['n_origin']['types'])

    def test_grouped_standard_and_empty_root(self):
        s=b.summarize([('n_standard',{}),('n_standard',{'useStandardOption':False,'standardOptionCategoryGroups':[{'optionSetRequired':True}]})])
        self.assertTrue(s['n_standard_root_empty_observed']); self.assertTrue(s['n_standard_root_nonempty_observed'])
        self.assertEqual(s['routes']['n_standard']['types']['standardOptionCategoryGroups.[].optionSetRequired'],['boolean'])
        self.assertNotIn('optionSetRequired',s['routes']['n_standard']['types'])

    def test_coupang_exact_id_and_sku_comparison(self):
        # Invented identifiers, not production values or actual mapping rules.
        order={'data':[{'orderItems':[{'vendorItemId':111,'externalVendorSkuCode':PRIVATE},{'vendorItemId':'222','externalVendorSkuCode':'SYNTH-02'}]}]}
        product={'data':{'items':[{'vendorItemId':'111','externalVendorSku':PRIVATE},{'vendorItemId':222,'externalVendorSku':'synth-02'}]}}
        s=b.summarize([('c_daily',order),('c_product',product)])
        self.assertEqual(s['candidate_matches']['c_order_option_to_product_option'],'ALL_OBSERVED_SOURCE_MATCH')
        self.assertEqual(s['candidate_matches']['c_order_sku_to_product_sku'],'SOME_MATCH')
        self.assertNotIn(PRIVATE,json.dumps(s)); self.assertNotIn('111',json.dumps(s))

    def test_naver_mapping_candidates_not_inferred_from_wrong_path(self):
        row={'data':{'contents':[{'content':{'productOrder':{'productId':'801','originalProductId':'701','groupProductId':'901','sellerProductCode':'SYNTH-A'},'receiver':{'productId':'999'}}}]}}
        product={'contents':[{'originProductNo':701,'groupProductNo':901,'channelProducts':[{'channelProductNo':801,'sellerManagementCode':'SYNTH-B'}]}]}
        s=b.summarize([('n_conditional',row),('n_products',product)])
        for name in ('channel','origin','group'): self.assertEqual(s['candidate_matches'][f'n_order_{name}_to_product_list'],'ALL_OBSERVED_SOURCE_MATCH')
        self.assertEqual(s['candidate_matches']['n_order_seller_code_to_list_management_code_candidate'],'NO_MATCH')
        self.assertNotIn('SYNTH-A',json.dumps(s))

    def test_no_source_and_no_target(self):
        self.assertEqual(b.summarize([])['candidate_matches']['c_order_option_to_product_option'],'NO_SOURCE')
        self.assertEqual(b.summarize([('c_shipment',{'data':{'orderItems':[{'vendorItemId':1}]}})])['candidate_matches']['c_order_option_to_product_option'],'NO_TARGET')

    def test_full_fixture_readonly_and_counts(self):
        helper=fixture.StructureProbeTests(); helper.setUp(); self.addCleanup(helper.doCleanups)
        company,folder=helper.full_fixture()
        before={x:hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()}
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'credentials',side_effect=AssertionError),patch.object(d,'Client',side_effect=AssertionError),patch.object(d,'write_new',side_effect=AssertionError),patch.object(d,'export_run',side_effect=AssertionError):
            result=b.inspect(company)
            self.assertEqual(result['saved_response_files_verified'],126)
            self.assertEqual(sum(x['observed'] for x in result['routes'].values()),25)
            self.assertEqual(result['unexpected_envelopes'],8)
            self.assertNotIn(fixture.SECRET,json.dumps(result))
            self.assertFalse(result['report_written'])
            self.assertEqual(before,{x:hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()})
            next(folder.glob('*_n_standard.json')).write_bytes(b'{}')
            with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): b.inspect(company)
            # Restore nothing; compare before deliberately tampering in separate test.
        after={x:hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()}
        self.assertEqual(set(before),set(after)); self.assertEqual(sum(before[k]!=after[k] for k in before),1)

    def test_cli_plan_and_failure_redacted(self):
        with patch.object(b,'inspect',side_effect=RuntimeError(PRIVATE)) as inspect,patch.object(b,'verify_code'),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(b.main(['--plan']),0); inspect.assert_not_called()
            self.assertEqual(b.main([]),2); inspect.assert_not_called()
            self.assertEqual(b.main(['--confirm-private-storage']),2); inspect.assert_called_once()
        self.assertNotIn(PRIVATE,out.getvalue())

if __name__=='__main__': unittest.main()
