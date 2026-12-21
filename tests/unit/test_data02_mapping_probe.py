"""Synthetic fixtures only; actual storage must never be accessed by tests."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import data02_mapping_probe as m
import prepare_data02 as d
import test_data02_structure_probe as fixture


def row(route, payload, **meta):
    return (d.ROUTES[route][0],route,payload,meta)


def products_db(rows):
    with contextlib.closing(sqlite3.connect(':memory:')) as conn:
        conn.execute('CREATE TABLE products (item_code TEXT, is_active INTEGER, packing_group TEXT, product_packs INTEGER, full_box_packs INTEGER, shipping_type TEXT)')
        conn.executemany('INSERT INTO products VALUES (?,?,?,?,?,?)',rows)
        conn.commit()
        return conn.serialize()


MASTER=[('A',1,'G',1,4,'R'),('B',0,'G',2,4,'R'),('C',1,'G',2,4,'R'),('BAD',1,'G',9,4,'R')]


def sources():
    combo={'id':7,'sellerManagerCode':'C'}
    opts=[{'optionId':3,'valueName':'XL'}]
    product={'detailAttribute':{'sellerCodeInfo':{'sellerManagementCode':'A'},'optionInfo':{'optionCombinations':[combo]}}}
    order={'productId':'10','originalProductId':'11','groupProductId':12,'sellerProductCode':'A','optionManageCode':'C','standardPurchaseOptions':opts}
    citem={'sellerProductId':21,'vendorItemId':22,'externalVendorSkuCode':'A'}
    return [row('c_daily',{'data':[{'orderItems':[citem,citem]}]}),
        row('c_product',{'data':{'sellerProductId':21,'items':[{'vendorItemId':22,'externalVendorSku':'A'}]}},sellerProductId='21'),
        row('n_products',{'contents':[{'originProductNo':11,'channelProducts':[{'channelProductNo':10,'originProductNo':11,'sellerManagementCode':'A'}]}]}),
        row('n_origin',{'originProduct':product},originProductNo='11'),
        row('n_channel',{'originProduct':product},channelProductNo='10'),
        row('n_group',{'groupProduct':{'specificProducts':[{'originProductNo':11,'sellerCodeInfo':{'sellerManagementCode':'A'},'standardPurchaseOptions':opts}]}},groupProductNo='12'),
        row('n_details',{'data':[{'productOrder':order},{'productOrder':order}]})]


class MappingTests(unittest.TestCase):
    def test_locked_plan_no_reads(self):
        with patch.object(m,'api_snapshot',side_effect=AssertionError('no data')), patch.object(m,'master_read',side_effect=AssertionError('no data')), patch.object(m,'tabular_read',side_effect=AssertionError('no data')), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(['--plan']),0)
            self.assertEqual(json.loads(out.getvalue())['enabled'],False)
            out.seek(0); out.truncate()
            self.assertEqual(m.main(['--allow-products-read','--confirm-private-storage','--confirm-inputs-static']),2)
            self.assertEqual(json.loads(out.getvalue())['stage'],'APPROVAL')

    def test_approval_gates_and_redacted_error(self):
        with patch.object(m,'MAPPING_ENABLED',True), patch.object(m,'verify_code',side_effect=RuntimeError('SENSITIVE_SECRET')), contextlib.redirect_stdout(io.StringIO()) as out:
            for flags in ([],['--allow-products-read','--confirm-private-storage']):
                self.assertEqual(m.main(flags),2)
            self.assertEqual(m.main(['--allow-products-read','--confirm-private-storage','--confirm-inputs-static']),2)
            self.assertNotIn('SENSITIVE_SECRET',out.getvalue())

    def test_master_snapshot_and_code_exactness(self):
        raw=products_db(MASTER+[('01',1,'G',1,4,'R'),('D',1,'G',1,5,'S'),('A',1,'G',1,4,'R')])
        idx,stats=m.master_index(m.master_from_bytes(raw))
        self.assertEqual(m.db_match('A',idx),'AMBIGUOUS_MASTER_CODE')
        self.assertEqual(m.db_match('B',idx),'INACTIVE_MASTER')
        self.assertEqual(m.db_match('BAD',idx),'INVALID_MASTER_RULE')
        self.assertEqual(m.db_match('01',idx),'ACTIVE_VALID')
        self.assertEqual(m.db_match('1',idx),'NOT_IN_MASTER')
        self.assertEqual(m.db_match(' C',idx),'NOT_IN_MASTER')
        self.assertEqual(m.code(1),None)
        self.assertEqual(stats['active_full_box_conflict_groups'],1)
        self.assertEqual(stats['active_shipping_type_conflict_groups'],1)

    def test_master_wrong_format_or_view(self):
        with self.assertRaises(d.Stop): m.master_from_bytes(b'not a database')
        with contextlib.closing(sqlite3.connect(':memory:')) as conn:
            conn.execute('CREATE VIEW products AS SELECT 1 AS item_code')
            with self.assertRaises(d.Stop): m.master_from_bytes(conn.serialize())

    def test_master_sidecar_rejected_before_read(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'database'; folder.mkdir(); (folder/'ProductsDB.db-wal').touch()
            with patch.object(m,'same_source_bytes',side_effect=AssertionError('do not read')):
                with self.assertRaises(d.Stop): m.master_read(Path(tmp))

    def test_contextual_matches_and_dedup(self):
        result=m.summarize(MASTER,sources(),{})
        counts=result['candidate_comparisons']
        self.assertEqual(result['order_context_samples'],{'coupang':1,'naver':1})
        for key in ('coupang_order_product_context','naver_order_list_context','naver_order_origin_context','naver_order_group_context','naver_order_group_option_context'):
            self.assertEqual(counts[key],{'EXACT_MATCH':1},key)
        self.assertEqual(counts['naver_order_option_context'],{'EXACT_UNIQUE_CODE_CANDIDATE':1})
        self.assertEqual(counts['naver_order_option_code_master'],{'ACTIVE_VALID':1})
        self.assertFalse(result['mapping_finalized'])

    def test_cross_product_code_not_match_and_conflicting_detail(self):
        api=sources()
        api[1]=row('c_product',{'data':{'sellerProductId':99,'items':[{'vendorItemId':22,'externalVendorSku':'A'}]}},sellerProductId='99')
        result=m.summarize(MASTER,api,{})
        self.assertEqual(result['candidate_comparisons']['coupang_order_product_context'],{'DETAIL_NOT_OBSERVED':1})
        api=sources()+[row('c_product',{'data':{'sellerProductId':21,'items':[{'vendorItemId':22,'externalVendorSku':'B'}]}},sellerProductId='21')]
        self.assertEqual(m.summarize(MASTER,api,{})['candidate_comparisons']['coupang_order_product_context'],{'CONFLICT_OR_AMBIGUOUS':1})

    def test_naver_option_and_group_context_conflict(self):
        api=sources()+[row('n_origin',{'originProduct':{'detailAttribute':{'optionInfo':{'optionCombinations':[{'id':8,'sellerManagerCode':'C'}]}}}},originProductNo='11')]
        self.assertEqual(m.summarize(MASTER,api,{})['candidate_comparisons']['naver_order_option_context'],{'CONFLICT_OR_AMBIGUOUS':1})
        api=sources(); api[5]=row('n_group',{'groupProduct':{'specificProducts':[{'originProductNo':99,'sellerCodeInfo':{'sellerManagementCode':'A'},'standardPurchaseOptions':[{'optionId':3,'valueName':'XL'}]}]}},groupProductNo='12')
        self.assertEqual(m.summarize(MASTER,api,{})['candidate_comparisons']['naver_order_group_option_context'],{'OBSERVED_DETAIL_TARGET_ABSENT':1})

    def test_request_identity_mismatch(self):
        api=sources(); api[1]=row('c_product',{'data':{'sellerProductId':21,'items':[{'vendorItemId':22,'externalVendorSku':'A'}]}},sellerProductId='999')
        result=m.summarize(MASTER,api,{})
        self.assertEqual(result['detail_context_unverified']['c_product'],1)
        self.assertEqual(result['candidate_comparisons']['coupang_order_product_context'],{'DETAIL_NOT_OBSERVED':1})

    def test_csv_multiline_exact_code_and_header_ambiguity(self):
        text='상품번호\t판매자상품코드\t옵션번호\t옵션관리코드\n10\tA\t7\tC\n10\t01\t"7\n8"\t"C\nB"\n10\t A\t\t\n'
        state,rows,multi=m.parse_csv(text.encode('cp949'),'naver')
        self.assertEqual((state,len(rows),multi),('PARSED',2,1))
        self.assertEqual(rows[1][2],' A')
        self.assertEqual(m.header_profile(['상품번호','판매자상품코드','판매자 상품코드'],'naver'),None)

    def test_xlsx_synthetic_and_precision_guard(self):
        from openpyxl import Workbook
        wb=Workbook(); ws=wb.active
        ws.append(['등록상품ID','옵션ID','업체상품코드'])
        ws.append([21,22,'A']); ws.append([21,23,123]); ws.append([21,24,'=1+1']); ws.append([21,1234567890123456,'C'])
        bio=io.BytesIO(); wb.save(bio); wb.close()
        state,rows,multi=m.parse_xlsx(bio.getvalue(),'coupang')
        self.assertEqual((state,len(rows),multi),('PARSED',3,1))
        self.assertEqual(rows[0],('21','22','A',None)); self.assertIsNone(rows[1][2]); self.assertIsNone(rows[2][1])
        table={'coupang_price':(state,rows,multi)}
        result=m.summarize(MASTER,sources(),table)
        self.assertEqual(result['tabular']['coupang_price']['api_context']['EXACT_MATCH'],1)

    def test_registration_template_example_not_compared(self):
        from openpyxl import Workbook
        wb=Workbook(); ws=wb.active
        ws.append(['상품번호','판매자상품코드']); ws.append(['100','EXAMPLE'])
        bio=io.BytesIO(); wb.save(bio); wb.close()
        self.assertEqual(m.parse_xlsx(bio.getvalue(),'naver',template=True),('TEMPLATE_HEADER_ONLY',[],0))

    def test_tabular_conflicts_and_missing_identity(self):
        tables={'coupang_price':('PARSED',[('21','22','A',None),('21','22','B',None),(None,None,'A',None)],0)}
        summary=m.summarize(MASTER,sources(),tables)['tabular']['coupang_price']
        self.assertEqual(summary['conflicting_identity_groups'],1)
        self.assertEqual(summary['unidentified_rows'],1)
        self.assertEqual(sum(summary['master_code'].values()),2)

    def test_wrong_origin_not_treated_as_confirmed_list_identity(self):
        api=sources()+[row('n_products',{'contents':[{'originProductNo':99,'channelProducts':[{'channelProductNo':10,'originProductNo':99,'sellerManagementCode':'A'}]}]})]
        self.assertEqual(m.summarize(MASTER,api,{})['candidate_comparisons']['naver_order_list_context'],{'CONFLICT_OR_AMBIGUOUS':1})

    def test_aggregate_output_no_actual_values(self):
        secret='PRIVATE_SENTINEL_77'; api=sources(); api[0]=row('c_daily',{'data':[{'orderItems':[{'externalVendorSkuCode':secret,'sellerProductId':123,'vendorItemId':456}],secret:secret}]})
        output=json.dumps(m.summarize(MASTER,api,{'naver_list':('PARSED',[('123','456',secret,secret)],0)}))
        self.assertNotIn(secret,output); self.assertNotIn('123',output); self.assertNotIn('456',output)

    def test_synthetic_master_and_tabular_files_read_without_mutation(self):
        from openpyxl import Workbook
        with TemporaryDirectory() as tmp:
            company=Path(tmp).resolve(); dbdir=company/'database'; dbdir.mkdir()
            target=dbdir/'ProductsDB.db'; target.write_bytes(products_db(MASTER))
            folder=company/'data'/'data02_mapping_inputs'; folder.mkdir(parents=True)
            csv_path=folder/m.INPUTS['naver_list'][0]
            csv_path.write_bytes('상품번호\t판매자상품코드\n10\tA\n'.encode('cp949'))
            wb=Workbook(); ws=wb.active; ws.append(['등록상품ID','옵션ID','업체상품코드']); ws.append([21,22,'A'])
            path=folder/m.INPUTS['coupang_price'][0]; wb.save(path); wb.close()
            before={str(x.relative_to(company)):hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()}
            with patch.object(d,'verify_live_directory'),patch.object(d,'verify_credential_file'),patch.object(d,'credentials',side_effect=AssertionError('no auth')),patch.object(d,'Client',side_effect=AssertionError('no network')):
                actual=m.master_read(company); tables=m.tabular_read(company)
            after={str(x.relative_to(company)):hashlib.sha256(x.read_bytes()).hexdigest() for x in company.rglob('*') if x.is_file()}
            self.assertEqual(before,after); self.assertEqual(actual,MASTER)
            self.assertEqual(tables['naver_list'],('PARSED',[('10',None,'A',None)],0))
            self.assertEqual(tables['coupang_price'],('PARSED',[('21','22','A',None)],0))
            self.assertEqual(tables['coupang_detail'][0],'FILE_MISSING')
            self.assertEqual(tables['naver_template'][0],'FILE_MISSING')

    def test_naver_excel_option_candidate_is_contextual(self):
        tables={'naver_list':('PARSED',[('10','7','A','C'),('10','8','A','C')],0)}
        result=m.summarize(MASTER,sources(),tables)['tabular']['naver_list']
        self.assertEqual(result['option_id_code_candidate'],{'EXACT_MATCH':1,'OBSERVED_DETAIL_TARGET_ABSENT':1})

    def test_approved_synthetic_126_snapshot(self):
        helper=fixture.StructureProbeTests(); helper.setUp(); self.addCleanup(helper.doCleanups)
        company,_=helper.full_fixture()
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()), patch.object(d,'verify_live_directory'), patch.object(d,'credentials',side_effect=AssertionError('no credentials')), patch.object(d,'Client',side_effect=AssertionError('no network')), patch.object(d,'write_new',side_effect=AssertionError('no writes')):
            rows=m.api_snapshot(company)
            self.assertEqual(len(rows),118)
            self.assertEqual(m.summarize(MASTER,rows,{})['saved_response_files_verified'],126)


if __name__=='__main__': unittest.main()
