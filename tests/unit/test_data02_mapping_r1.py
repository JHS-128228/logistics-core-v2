"""R1 synthetic regressions. No CompanyData or real API access."""
import io
import json
import unittest
import zipfile
from openpyxl import Workbook
import data02_mapping_probe as m
import prepare_data02 as d
from test_data02_mapping_probe import MASTER, row, sources


def workbook(rows):
    wb=Workbook()
    for r in rows: wb.active.append(r)
    stream=io.BytesIO(); wb.save(stream); wb.close(); return stream.getvalue()


def altered(raw, old, new):
    out=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as zin,zipfile.ZipFile(out,'w') as zout:
        for name in zin.namelist():
            data=zin.read(name)
            if name=='xl/worksheets/sheet1.xml':
                assert old in data
                data=data.replace(old,new,1)
            zout.writestr(name,data)
    return out.getvalue()


class MappingR1Tests(unittest.TestCase):
    def test_understated_row_and_column(self):
        raw=workbook([['등록상품ID','옵션ID','업체상품코드'],[21,22,'A'],[21,23,'C']])
        for wrong in (b'A1:C2',b'A1:B3'):
            with self.subTest(wrong=wrong), self.assertRaises(d.Stop):
                m.parse_xlsx(altered(raw,b'A1:C3',wrong),'coupang')
        self.assertEqual(m.parse_xlsx(raw,'coupang'),('PARSED',[('21','22','A',None),('21','23','C',None)],0))

    def test_extreme_and_inconsistent_cell_coordinates(self):
        raw=workbook([['등록상품ID','옵션ID','업체상품코드'],[21,22,'A']])
        for wrong in (b'r="XFD1048576"',b'r="C1"',b'r="B2"'):
            with self.subTest(wrong=wrong), self.assertRaises(d.Stop):
                m.parse_xlsx(altered(raw,b'r="C2"',wrong),'coupang')

    def test_repeated_and_ambiguous_secondary_header(self):
        for header in ('판매자상품코드\t상품번호','상품번호\t판매자상품코드','상품번호\t판매자상품코드\t판매자 상품코드'):
            raw=('상품번호\t판매자상품코드\n10\tA\n'+header+'\n11\tC\n').encode()
            self.assertEqual(m.parse_csv(raw,'naver'),('MULTIPLE_HEADERS_UNVERIFIED',[],0))
        raw=workbook([['등록상품ID','옵션ID','업체상품코드'],[21,22,'A'],['업체상품코드','등록상품ID','옵션ID'],['C',21,23]])
        self.assertEqual(m.parse_xlsx(raw,'coupang'),('MULTIPLE_HEADERS_UNVERIFIED',[],0))

    def test_coupang_coverage_absence_and_invalid_detail(self):
        order=sources()[0]
        key='coupang_order_product_context'
        def detail(items): return row('c_product',{'data':{'sellerProductId':21,'items':items}},sellerProductId='21')
        cases=[([], 'DETAIL_NOT_OBSERVED'),([detail([{'vendorItemId':99,'externalVendorSku':'A'}])],'OBSERVED_DETAIL_TARGET_ABSENT'),([detail({})],'IDENTITY_UNVERIFIED'),([detail([{'vendorItemId':99},{}])],'IDENTITY_UNVERIFIED'),([detail([{'vendorItemId':22,'externalVendorSku':'C'}])],'CODE_MISMATCH')]
        for extra,expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(m.summarize(MASTER,[order]+extra,{})['candidate_comparisons'][key],{expected:1})

    def test_group_incomplete_signature_not_absence(self):
        order=sources()[-1]
        detail=row('n_group',{'groupProduct':{'specificProducts':[{'originProductNo':11,'sellerCodeInfo':{'sellerManagementCode':'A'},'standardPurchaseOptions':[{'optionId':3}]}]}},groupProductNo='12')
        counts=m.summarize(MASTER,[order,detail],{})['candidate_comparisons']
        self.assertEqual(counts['naver_order_group_context'],{'EXACT_MATCH':1})
        self.assertEqual(counts['naver_order_group_option_context'],{'IDENTITY_UNVERIFIED':1})

    def test_option_code_candidate_absence_not_mismatch(self):
        order=sources()[-1]
        def detail(options):return row('n_origin',{'originProduct':{'detailAttribute':{'optionInfo':{'optionCombinations':options}}}},originProductNo='11')
        key='naver_order_option_context'
        for extra,expected in [([], 'DETAIL_NOT_OBSERVED'),([detail([{'id':7,'sellerManagerCode':'A'}])],'OBSERVED_DETAIL_TARGET_ABSENT'),([detail([{'id':7}])],'IDENTITY_UNVERIFIED'),([detail([{'id':7,'sellerManagerCode':'C'},{}])],'IDENTITY_UNVERIFIED')]:
            with self.subTest(expected=expected): self.assertEqual(m.summarize(MASTER,[order]+extra,{})['candidate_comparisons'][key],{expected:1})

    def test_multiplicity_fixed_aggregates_and_duplicate_elision(self):
        secret='SYNTH_NOT_OUTPUT_9234'; other='SYNTH_OTHER_5612'
        pairs={('21','22'):{secret,other},('21','23'):{secret},(None,'23'):{secret},('21','24'):{None}}
        self.assertEqual(m.multiplicity(pairs),{'valid_contexts':2,'distinct_codes':2,'distinct_pairs':3,'shared_code_groups':1,'conflicting_contexts':1})
        self.assertNotIn(secret,json.dumps(m.multiplicity(pairs)))
        api=sources(); api.append(api[1]); api.append(row('c_product',{'data':{'sellerProductId':21,'items':[{'vendorItemId':23,'externalVendorSku':'A'}]}},sellerProductId='21'))
        stats=m.summarize(MASTER,api,{})['relation_multiplicity']['coupang_catalog_option']
        self.assertEqual(stats,{'valid_contexts':2,'distinct_codes':1,'distinct_pairs':2,'shared_code_groups':1,'conflicting_contexts':0})

    def test_naver_option_and_tabular_cardinality(self):
        api=sources()+[row('n_origin',{'originProduct':{'detailAttribute':{'optionInfo':{'optionCombinations':[{'id':8,'sellerManagerCode':'C'}]}}}},originProductNo='11')]
        tables={'naver_list':('PARSED',[('10','7','A','C'),('10','8','A','C'),('10','8','A','C')],0)}
        stats=m.summarize(MASTER,api,tables)['relation_multiplicity']
        for key in ('naver_combination_option','naver_list_option_code'):
            self.assertEqual(stats[key],{'valid_contexts':2,'distinct_codes':1,'distinct_pairs':2,'shared_code_groups':1,'conflicting_contexts':0})

if __name__=='__main__':unittest.main()
