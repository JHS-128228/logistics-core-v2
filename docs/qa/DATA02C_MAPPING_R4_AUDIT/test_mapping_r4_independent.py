"""R4 independent acceptance; only synthetic files and temporary directories."""
import unittest, json, io, contextlib, hashlib, zipfile
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from openpyxl import Workbook
import data02_mapping_probe as m
import prepare_data02 as d
import test_data02_structure_probe as fixture
from test_mapping_independent import xlsx, db_bytes, snapshot, FLAGS, corder, cproduct, norder, nlist, norigin, ngroup

SECRET='SYNTH_R4_PRIVATE_4981'
MASTER=[('0007',1,'G',1,4,'R'),(' 07',1,'G',1,4,'R'),('INACTIVE',0,'G',1,4,'R'),('BAD',1,'G',5,4,'R'),('DUP',1,'G',1,4,'R'),('DUP',1,'G',1,4,'R')]
ZERO={'valid_contexts':0,'distinct_codes':0,'distinct_pairs':0,'shared_code_groups':0,'conflicting_contexts':0}
MOD=FLAGS+['--modified-tabular-inputs']

class MappingR4Independent(unittest.TestCase):
    def test_V01_layout_and_code_membership_row_oracle(self):
        raw=xlsx([['title'],['caption'],['업체상품 ID','Product ID','옵션 ID','other','other2','업체상품코드'],[None,88,None,None,None,'0007'],[21,88,22,None,None,'0007'],[None,None,None,None,None,' 07'],[33,None,34,None,None,'INACTIVE'],[None,None,None,None,None,'BAD'],[None,None,None,None,None,'DUP'],[None,None,None,None,None,'7'],[None,99,None,None,None,7]])
        state,rows,multi=m.parse_xlsx(raw,'coupang')
        self.assertEqual((state,len(rows),multi),('PARSED',8,0))
        s=m.summarize(MASTER,[],{'coupang_price':(state,rows,multi)},modified_tabular=True)['tabular']['coupang_price']
        self.assertEqual(s['master_code_without_identity'],{'ACTIVE_VALID':3,'INACTIVE_MASTER':1,'INVALID_MASTER_RULE':1,'AMBIGUOUS_MASTER_CODE':1,'NOT_IN_MASTER':1,'MISSING_OR_INVALID_CODE':1})
        self.assertEqual(s['unidentified_rows'],8)
        for key in ('master_code','api_context','option_code_master','option_id_code_candidate'):self.assertEqual(s[key],{})
        self.assertEqual(s['duplicate_identity_code_rows'],0);self.assertEqual(s['conflicting_identity_groups'],0)
    def test_V02_code_only_id_independence_and_api_invariance(self):
        api=[corder(sku='0007'),cproduct(sku='0007'),norder(sku='0007',opt=' 07'),nlist(sku='0007'),norigin(sku='0007',opts=[{'id':7,'sellerManagerCode':' 07'}]),ngroup(sku='0007')]
        baseline=m.summarize(MASTER,api,{})
        rows=[('10','7','0007',' 07'),('10','8','0007','DUP'),('11','7','BAD','INACTIVE'),(None,None,SECRET,None)]
        a=m.summarize(MASTER,api,{'naver_list':('PARSED',rows,0)},modified_tabular=True)
        b=m.summarize(MASTER,api,{'naver_list':('PARSED',[(str(99+i),str(200+i),c,o) for i,(_,__,c,o) in enumerate(rows)],0)},modified_tabular=True)
        self.assertEqual(a,b)
        for key in ('candidate_comparisons','detail_context_unverified','list_context_unverified','order_context_samples','master'):self.assertEqual(a[key],baseline[key])
        for label,stats in a['relation_multiplicity'].items():
            if label in {name+"_product_code" for name in m.INPUTS}|{name+"_option_code" for name,(_,ch) in m.INPUTS.items() if ch=="naver"}:self.assertEqual(stats,ZERO)
            else:self.assertEqual(stats,baseline['relation_multiplicity'][label])
        s=a['tabular']['naver_list'];self.assertEqual(s['master_code_without_identity'],{'ACTIVE_VALID':2,'INVALID_MASTER_RULE':1,'NOT_IN_MASTER':1});self.assertEqual(s['option_code_master_without_identity'],{'ACTIVE_VALID':1,'AMBIGUOUS_MASTER_CODE':1,'INACTIVE_MASTER':1});self.assertNotIn(SECRET,json.dumps(a));self.assertFalse(a['mapping_finalized'])
    def test_V03_reference_roles_never_supply_codes(self):
        detail=xlsx([['title'],['guide'],['caption'],['등록상품ID','옵션 ID','등록 옵션명','승인상태','바코드'],[21,22,'0007','approved','0007']])
        template=xlsx([['guide'],['상품번호(스마트스토어)','판매자상품코드','옵션번호','옵션관리코드'],[10,'0007',7,' 07']])
        self.assertEqual(m.parse_xlsx(detail,'coupang',detail_reference=True),('STRUCTURE_HEADER_ONLY',[],0))
        self.assertEqual(m.parse_xlsx(template,'naver',template=True),('TEMPLATE_HEADER_ONLY',[],0))
        # No guessing from incomplete or ambiguous reference header.
        bad=xlsx([['등록상품ID','옵션 ID','등록 옵션명','승인상태','업체상품ID'],[21,22,'0007','yes',21]])
        self.assertEqual(m.parse_xlsx(bad,'coupang',detail_reference=True),('HEADER_UNVERIFIED',[],0))
    def test_V04_actual_encoding_and_conservative_parse_boundaries(self):
        text='그룹상품번호\t상품번호(스마트스토어)\t판매자상품코드\t옵션번호\t옵션관리코드\n11\t\t0007\t\t 07\n12\t123\t0007\t7\tDUP\n13\t=1+2\t0007\t\t\n14\t"12\n34"\t0007\t\t\n'
        for enc in ('cp949','utf-8-sig'):
            self.assertEqual(m.parse_csv(text.encode(enc),'naver'),('PARSED',[(None,None,'0007',' 07'),('123','7','0007','DUP')],2))
        self.assertEqual(m.parse_csv('판매자상품코드\n0007\n'.encode(),'naver'),('HEADER_UNVERIFIED',[],0))
        self.assertEqual(m.parse_csv('상품번호(스마트스토어)\t판매자상품코드\n10\t0007\n판매자상품코드\t상품번호(스마트스토어)\n0007\t11\n'.encode(),'naver'),('MULTIPLE_HEADERS_UNVERIFIED',[],0))
    def test_V05_code_only_mode_is_explicit_not_automatic(self):
        api=[corder(sku='0007'),cproduct(sku='0007')]; tables={'coupang_price':('PARSED',[('21','22','0007',None)],0)}
        for flags,mode,context in [(FLAGS,'CANDIDATE_IDENTITIES',{'EXACT_MATCH':1}),(MOD,'MODIFIED_INPUTS_CODE_ONLY',{})]:
            with patch.object(m,'MAPPING_ENABLED',True),patch.object(m,'api_snapshot',return_value=api),patch.object(m,'master_read',return_value=MASTER),patch.object(m,'tabular_read',return_value=tables),contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(m.main(flags),0)
            s=json.loads(out.getvalue());self.assertEqual(s['tabular_identity_policy'],mode);self.assertEqual(s['tabular']['coupang_price']['api_context'],context)
        with patch.object(m,'api_snapshot',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(MOD),2);self.assertEqual(json.loads(out.getvalue())['stage'],'APPROVAL')
    def test_V06_integrated_modified_mode_all_four_files_no_mutation(self):
        helper=fixture.StructureProbeTests();helper.setUp();self.addCleanup(helper.doCleanups);company,_=helper.full_fixture()
        db=company/'database';db.mkdir();(db/'ProductsDB.db').write_bytes(db_bytes(MASTER+[(SECRET,1,'G',1,4,'R')]))
        base=company/'data'/'data02_mapping_inputs';base.mkdir()
        blobs={'coupang_price':xlsx([['title'],['caption'],['업체상품 ID','Product ID','옵션 ID','업체상품코드'],[21,99,22,SECRET],[None,None,None,'0007']]),'coupang_detail':xlsx([['등록상품ID','옵션 ID','등록 옵션명','승인상태'],[21,22,SECRET,'yes']]),'naver_list':('상품번호(스마트스토어)\t판매자상품코드\t옵션번호\t옵션관리코드\n10\t'+SECRET+'\t7\t 07\n').encode('cp949'),'naver_template':xlsx([['상품번호(스마트스토어)','판매자상품코드'],[10,SECRET]])}
        for label,raw in blobs.items():(base/m.INPUTS[label][0]).write_bytes(raw)
        before=snapshot(company); funcs=(m.api_snapshot,m.master_read,m.tabular_read)
        with contextlib.ExitStack() as st:
            for name in ('verify_live_directory','verify_credential_file'):st.enter_context(patch.object(d,name))
            st.enter_context(patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()))
            for name in ('credentials','Client','write_new'):st.enter_context(patch.object(d,name,side_effect=AssertionError('forbidden')))
            st.enter_context(patch.object(m,'MAPPING_ENABLED',True))
            for name,fn in zip(('api_snapshot','master_read','tabular_read'),funcs):st.enter_context(patch.object(m,name,side_effect=lambda _,fn=fn:fn(company)))
            out=st.enter_context(contextlib.redirect_stdout(io.StringIO()));self.assertEqual(m.main(MOD),0)
        result=json.loads(out.getvalue()); self.assertNotIn(SECRET,out.getvalue());self.assertEqual(result['tabular_identity_policy'],'MODIFIED_INPUTS_CODE_ONLY');self.assertEqual((result['saved_response_files_verified'],result['eligible_api_responses']),(126,118))
        for label,state,count in [('coupang_price','PARSED',2),('coupang_detail','STRUCTURE_HEADER_ONLY',0),('naver_list','PARSED',1),('naver_template','TEMPLATE_HEADER_ONLY',0)]:
            s=result['tabular'][label];self.assertEqual((s['status'],s['parsed_rows']),(state,count));self.assertEqual(s['api_context'],{});self.assertEqual(s['unidentified_rows'],count);self.assertEqual(result['relation_multiplicity'][label+'_product_code'],ZERO)
        self.assertEqual(before,snapshot(company));self.assertFalse(result['export_created']);self.assertEqual(result['db_writes'],0)

if __name__=='__main__': unittest.main(verbosity=2)
