"""Synthetic-only DATA-02C R1 independent change-boundary tests."""
import io, json, unittest, zipfile, contextlib
from unittest.mock import patch
from itertools import permutations
import data02_mapping_probe as m
import prepare_data02 as d
from test_mapping_independent import xlsx, row, corder, cproduct, norder, nlist, norigin, ngroup, MASTER, FLAGS


def rewrite(raw, fn):
    out=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            data=src.read(name)
            if name=='xl/worksheets/sheet1.xml': data=fn(data)
            dst.writestr(name,data)
    return out.getvalue()

class MappingR1Independent(unittest.TestCase):
    def test_S01_sparse_worksheet_and_coordinate_order(self):
        raw=xlsx([['등록상품ID','옵션ID','업체상품코드'],[51,61,'0007'],[],[51,62,' 07']])
        self.assertEqual(m.parse_xlsx(raw,'coupang'),('PARSED',[('51','61','0007',None),('51','62',' 07',None)],0))
        for a,b in [(b'r="C4"',b'r="D4"'),(b'r="C4"',b'r="B4"'),(b'r="4"',b'r="2"'),(b'r="C4"',b'r="C2"')]:
            with self.subTest(replacement=b),self.assertRaises(d.Stop):
                m.parse_xlsx(rewrite(raw,lambda x:x.replace(a,b,1)),'coupang')
    def test_S02_limits_before_read_and_missing_dimension(self):
        raw=xlsx([['상품번호','판매자상품코드'],[41,'A'],[42,'001']])
        with patch.object(m,'MAX_CELLS',5),self.assertRaises(d.Stop):m.parse_xlsx(raw,'naver')
        with patch.object(m,'MAX_ROWS',1),self.assertRaises(d.Stop):m.parse_xlsx(raw,'naver')
        with self.assertRaises(d.Stop):m.parse_xlsx(rewrite(raw,lambda x:x.replace(b'<dimension ref="A1:B3"/>',b'')),'naver')
    def test_S03_repeated_header_after_valid_data_discard_all(self):
        raw='제목\n상품번호\t판매자상품코드\n41\t0007\n\n판매자 상품코드\t채널상품번호\n0008\t42\n'.encode('cp949')
        self.assertEqual(m.parse_csv(raw,'naver'),('MULTIPLE_HEADERS_UNVERIFIED',[],0))
        normal='제목\n상품번호\t판매자상품코드\n41\t0007\n42\t0008\n'.encode('cp949')
        self.assertEqual(m.parse_csv(normal,'naver'),('PARSED',[('41',None,'0007',None),('42',None,'0008',None)],0))
    def test_S04_coupang_conflict_and_partial_detail_order_independent(self):
        order=corder(sid=51,vid=61,sku='A')
        valid=cproduct(sid=51,vid=61,sku='A')
        broken=row('c_product',{'data':{'sellerProductId':51,'items':[{'vendorItemId':'bad','externalVendorSku':'A'}]}},sellerProductId='51')
        mismatch=cproduct(sid=51,vid=61,sku='001')
        missing=cproduct(sid=51,vid=61,sku=None)
        for extra,expected in [([valid,broken],'IDENTITY_UNVERIFIED'),([valid,mismatch,broken],'CONFLICT_OR_AMBIGUOUS'),([missing],'TARGET_CODE_MISSING'),([cproduct(sid=51,vid=62)],'OBSERVED_DETAIL_TARGET_ABSENT'),([cproduct(sid=52,vid=61)],'DETAIL_NOT_OBSERVED')]:
            for perm in permutations(extra):
                with self.subTest(expected=expected): self.assertEqual(m.summarize(MASTER,[order,*perm],{})['candidate_comparisons']['coupang_order_product_context'],{expected:1})
    def test_S05_group_and_combination_incomplete_precedence(self):
        order=norder(cid=71,oid=72,gid=73,sku='A',opt='001')
        normal=ngroup(oid=72,gid=73); partial=row('n_group',{'groupProduct':{'specificProducts':[{'originProductNo':72,'sellerCodeInfo':{'sellerManagementCode':'A'},'standardPurchaseOptions':[{'optionId':4}]}]}},groupProductNo='73')
        origin=norigin(oid=72); malformed=norigin(oid=72,opts=[{'id':8}])
        result=m.summarize(MASTER,[order,normal,partial,origin,malformed],{})['candidate_comparisons']
        self.assertEqual(result['naver_order_group_context'],{'EXACT_MATCH':1})
        self.assertEqual(result['naver_order_group_option_context'],{'IDENTITY_UNVERIFIED':1})
        self.assertEqual(result['naver_order_option_context'],{'IDENTITY_UNVERIFIED':1})
    def test_S06_multiplicity_independent_pair_oracle_and_no_values(self):
        secret='SYNTH_MAPPING_SECRET_71a'; other='SYNTH_OTHER_92b'
        tuples=[(51,61,secret),(51,61,other),(51,62,secret),(51,62,secret),(52,61,other),(53,None,secret),(54,63,None)]
        rows=[corder(sid=s,vid=v,sku=k) for s,v,k in tuples]
        pairs={(s,v,k) for s,v,k in tuples if s and v and k is not None}
        contexts={(s,v) for s,v,k in pairs};codes={k for s,v,k in pairs}
        expected={'valid_contexts':len(contexts),'distinct_codes':len(codes),'distinct_pairs':len(pairs),'shared_code_groups':sum(sum(1 for a,b in contexts if (a,b,k) in pairs)>1 for k in codes),'conflicting_contexts':sum(sum(1 for k in codes if (a,b,k) in pairs)>1 for a,b in contexts)}
        self.assertEqual(expected,{'valid_contexts':3,'distinct_codes':2,'distinct_pairs':4,'shared_code_groups':2,'conflicting_contexts':1})
        out=m.summarize(MASTER,rows,{})
        self.assertEqual(out['relation_multiplicity']['coupang_order_option'],expected)
        for forbidden in (secret,other):self.assertNotIn(forbidden,json.dumps(out))
        self.assertEqual(out,m.summarize(MASTER,list(reversed(rows))+rows,{}))
    def test_S07_naver_group_and_tabular_relation_domains(self):
        order=norder(cid=71,oid=72,gid=73,sku='A',opt='001')
        rows=[order,order,norder(cid=74,oid=75,gid=73,sku='A',opt='001'),norder(cid=76,oid=77,gid=None,sku='A',opt='001')]
        t={'naver_list':('PARSED',[('71','81','A','001'),('71','82','A','001'),('71','82','A','001'),('74','81','A','A')],0)}
        r=m.summarize(MASTER,rows,t)['relation_multiplicity']
        self.assertEqual(r['naver_order_group_standard_product_code'],{'valid_contexts':2,'distinct_codes':1,'distinct_pairs':2,'shared_code_groups':1,'conflicting_contexts':0})
        self.assertEqual(r['naver_list_product_code'],{'valid_contexts':2,'distinct_codes':1,'distinct_pairs':2,'shared_code_groups':1,'conflicting_contexts':0})
        self.assertEqual(r['naver_list_option_code'],{'valid_contexts':3,'distinct_codes':2,'distinct_pairs':3,'shared_code_groups':1,'conflicting_contexts':0})
    def test_S08_explicit_malformed_echo_not_equivalent_to_absence(self):
        order=norder(cid=71,oid=72,gid=73,sku='A',opt='001')
        origin=norigin(oid=72); origin[2]['originProduct']['originProductNo']='invalid-id'
        group=ngroup(oid=72,gid=73); group[2]['groupProduct']['groupProductNo']='invalid-id'
        # Minimal response envelopes actually pass the unchanged loader's classifier.
        self.assertEqual(d.response_state('n_origin',origin[2]),'RECEIVED')
        self.assertEqual(d.response_state('n_group',group[2]),'RECEIVED')
        result=m.summarize(MASTER,[order,origin,group],{})
        # A present but invalid echo is not a verified identity. Unlike an absent
        # optional echo, it is contradictory/incomplete evidence. No positive match.
        with self.subTest(route='n_origin'):
            self.assertEqual(result['detail_context_unverified']['n_origin'],1)
            self.assertNotIn('EXACT_UNIQUE_CODE_CANDIDATE',result['candidate_comparisons']['naver_order_option_context'])
        with self.subTest(route='n_group'):
            self.assertEqual(result['detail_context_unverified']['n_group'],1)
            self.assertNotIn('EXACT_MATCH',result['candidate_comparisons']['naver_order_group_context'])

if __name__=='__main__':unittest.main(verbosity=2)
