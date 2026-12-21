"""Header compatibility and code-only evidence: synthetic inputs only."""
import io
import json
import unittest
from openpyxl import Workbook
from test_data02_mapping_probe import m, MASTER, sources


def xlsx(rows):
    w=Workbook(); s=w.active
    for row in rows: s.append(row)
    out=io.BytesIO(); w.save(out); w.close(); return out.getvalue()


class MappingR4Tests(unittest.TestCase):
    def test_coupang_export_header_and_unidentified_code(self):
        raw=xlsx([['guide'],['section'],['업체상품 ID','Product ID','옵션 ID','업체상품코드'],[None,None,None,'A'],[21,999,22,'A']])
        tables={'coupang_price':m.parse_xlsx(raw,'coupang')}
        self.assertEqual(tables['coupang_price'],('PARSED',[(None,None,'A',None),('21','22','A',None)],0))
        s=m.summarize(MASTER,sources(),tables)
        self.assertEqual(s['tabular']['coupang_price']['master_code_without_identity'],{'ACTIVE_VALID':1})
        self.assertEqual(s['tabular']['coupang_price']['api_context'],{'EXACT_MATCH':1})
        self.assertEqual(s['relation_multiplicity']['coupang_price_product_code']['valid_contexts'],1)

    def test_naver_export_header_without_id(self):
        text='그룹상품번호\t상품번호(스마트스토어)\t판매자상품코드\t옵션\n\t\tA\t"red\nblue"\n12\t10\tA\t\n'
        parsed=m.parse_csv(text.encode('cp949'),'naver')
        self.assertEqual(parsed,('PARSED',[(None,None,'A',None),('10',None,'A',None)],0))
        s=m.summarize(MASTER,sources(),{'naver_list':parsed})
        self.assertEqual(s['tabular']['naver_list']['master_code_without_identity'],{'ACTIVE_VALID':1})
        self.assertEqual(s['tabular']['naver_list']['api_context'],{'EXACT_MATCH':1})

    def test_reference_only_no_sku_inference(self):
        raw=xlsx([['guide'],['등록상품ID','옵션 ID','등록 옵션명','승인상태','바코드'],[21,22,'A','approved','A']])
        self.assertEqual(m.parse_xlsx(raw,'coupang',detail_reference=True),('STRUCTURE_HEADER_ONLY',[],0))
        self.assertEqual(m.parse_xlsx(raw,'coupang'),('HEADER_UNVERIFIED',[],0))
        raw=xlsx([['등록상품ID','업체상품 ID','옵션 ID','등록 옵션명','승인상태']])
        self.assertEqual(m.parse_xlsx(raw,'coupang',detail_reference=True),('HEADER_UNVERIFIED',[],0))

    def test_unidentified_codes_not_mapped_and_no_values_exported(self):
        rows=[(None,None,'A','C'),(None,None,'B',None),(None,None,'SYNTHETIC_SECRET',None),(None,None,None,None)]
        result=m.summarize(MASTER,sources(),{'naver_list':('PARSED',rows,0)})
        s=result['tabular']['naver_list']
        self.assertEqual(s['master_code_without_identity'],{'ACTIVE_VALID':1,'INACTIVE_MASTER':1,'NOT_IN_MASTER':1,'MISSING_OR_INVALID_CODE':1})
        self.assertEqual(s['option_code_master_without_identity'],{'ACTIVE_VALID':1})
        self.assertEqual(s['api_context'],{})
        self.assertEqual(result['relation_multiplicity']['naver_list_product_code']['valid_contexts'],0)
        self.assertNotIn('SYNTHETIC_SECRET',json.dumps(result))

    def test_duplicate_aliases_and_midstream_headers_blocked(self):
        self.assertIsNone(m.header_profile(['업체상품 ID','등록상품ID','업체상품코드'],'coupang'))
        self.assertIsNone(m.header_profile(['상품번호','상품번호(스마트스토어)','판매자상품코드'],'naver'))
        text='상품번호(스마트스토어)\t판매자상품코드\n10\tA\n상품번호(스마트스토어)\t판매자상품코드\n'
        self.assertEqual(m.parse_csv(text.encode(),'naver'),('MULTIPLE_HEADERS_UNVERIFIED',[],0))

    def test_modified_copy_numeric_ids_never_context_evidence(self):
        tables={'naver_list':('PARSED',[('10','7','A','C')],0),
                'coupang_price':('PARSED',[('21','22','A',None)],0)}
        result=m.summarize(MASTER,sources(),tables,modified_tabular=True)
        self.assertEqual(result['tabular_identity_policy'],'MODIFIED_INPUTS_CODE_ONLY')
        for label in tables:
            self.assertEqual(result['tabular'][label]['master_code_without_identity'],{'ACTIVE_VALID':1})
            self.assertEqual(result['tabular'][label]['api_context'],{})
            self.assertEqual(result['relation_multiplicity'][label+'_product_code']['valid_contexts'],0)
        self.assertEqual(result['candidate_comparisons']['naver_order_list_context'],{'EXACT_MATCH':1})

    def test_cli_modified_mode_and_locked_path(self):
        import contextlib
        from unittest.mock import patch
        flags=['--confirm-private-storage','--allow-products-read','--confirm-inputs-static','--modified-tabular-inputs']
        with patch.object(m,'api_snapshot',return_value=sources()) as api, patch.object(m,'master_read',return_value=MASTER), patch.object(m,'tabular_read',return_value={'naver_list':('PARSED',[('10',None,'A',None)],0)}), patch.object(m,'verify_code'), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(flags),2)
            api.assert_not_called()
            out.seek(0);out.truncate()
            with patch.object(m,'MAPPING_ENABLED',True):
                self.assertEqual(m.main(flags),0)
            result=json.loads(out.getvalue())
            self.assertEqual(result['tabular_identity_policy'],'MODIFIED_INPUTS_CODE_ONLY')
            self.assertEqual(result['tabular']['naver_list']['api_context'],{})
