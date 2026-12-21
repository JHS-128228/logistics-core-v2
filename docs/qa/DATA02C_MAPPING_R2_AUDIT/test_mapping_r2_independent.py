"""R2 independent identity-evidence acceptance tests. Synthetic data only."""
import unittest, json, copy
from itertools import permutations
import data02_mapping_probe as m
import prepare_data02 as d
from test_mapping_independent import row, norder, nlist, norigin, ngroup, MASTER

PRIVATE='SYNTH_R2_PRIVATE_CODE_1909'
CID,OID,GID=181,192,203

def order():
    return norder(cid=CID,oid=OID,gid=GID,sku='A',opt='001')

def listrow():
    return nlist(cid=CID,oid=OID,sku='A')

def detail(route):
    if route=='n_group':
        return ngroup(oid=OID,gid=GID)
    r=norigin(oid=OID)
    if route=='n_channel': return row(route,r[2],channelProductNo=str(CID))
    return r

def target(route,r):
    if route=='n_group': return r[2]['groupProduct'],'groupProductNo',GID
    return r[2]['originProduct'],'originProductNo',OID

def positive(route):
    if route=='n_group': return [('naver_order_group_context','EXACT_MATCH'),('naver_order_group_option_context','EXACT_MATCH')]
    return [('naver_order_origin_context','EXACT_MATCH'),('naver_order_option_context','EXACT_UNIQUE_CODE_CANDIDATE')]

def excluded_aggregate(route, base, reject):
    # Counter-only contribution is independently required by the stated policy;
    # compare the full output to no-detail control and explicit status assertions.
    control=m.summarize(MASTER,base,{})
    control['detail_context_unverified'][route]+=1
    return control

class MappingR2Independent(unittest.TestCase):
    def test_T01_optional_echo_matrix_and_numeric_normalization(self):
        for route in ('n_origin','n_channel','n_group'):
            for echo in ('ABSENT','int','str','padded','maxlen-padded'):
                with self.subTest(route=route,echo=echo):
                    r=detail(route); obj,k,v=target(route,r)
                    if echo!='ABSENT': obj[k]={'int':v,'str':str(v),'padded':'000'+str(v),'maxlen-padded':str(v).zfill(20)}[echo]
                    actual=m.summarize(MASTER,[order(),listrow(),r],{})
                    self.assertEqual(actual['detail_context_unverified'][route],0)
                    for key,status in positive(route): self.assertEqual(actual['candidate_comparisons'][key],{status:1})
    def test_T02_invalid_echo_excludes_all_detail_evidence(self):
        for route in ('n_origin','n_channel','n_group'):
            for v in (None,False,True,0,-1,192.0,'','+192','192\\n','192 ','１９２','1e2','0'*21,'9'*21,[],{},PRIVATE,999999):
                with self.subTest(route=route,echo=repr(v)):
                    r=detail(route); obj,k,_=target(route,r);obj[k]=v
                    # Payload remains structurally eligible to existing classifier.
                    self.assertEqual(d.response_state(route,r[2]),'RECEIVED')
                    base=[order(),listrow()]
                    actual=m.summarize(MASTER,[*base,r],{})
                    self.assertEqual(actual,excluded_aggregate(route,base,r))
                    for key,status in positive(route): self.assertEqual(actual['candidate_comparisons'][key],{'DETAIL_NOT_OBSERVED':1})
                    self.assertNotIn(PRIVATE,json.dumps(actual))
    def test_T03_rejected_absence_and_valid_detail_coexist(self):
        for route in ('n_origin','n_channel','n_group'):
            valid=detail(route); bad=copy.deepcopy(valid)
            obj,k,_=target(route,bad);obj[k]=None
            if route=='n_group': obj['specificProducts']=[]
            else: obj['detailAttribute']['optionInfo']['optionCombinations']=[]
            base=[order(),listrow()]
            control=m.summarize(MASTER,[*base,valid],{})
            control['detail_context_unverified'][route]+=1
            for pair in permutations([valid,bad]):
                with self.subTest(route=route):
                    self.assertEqual(m.summarize(MASTER,[*base,*pair],{}),control)
    def test_T04_rejected_conflicts_no_positive_absence_or_cardinality(self):
        for route in ('n_origin','n_channel','n_group'):
            valid=detail(route);bad=copy.deepcopy(valid)
            obj,k,_=target(route,bad);obj[k]=PRIVATE
            if route=='n_group': obj['specificProducts'][0]['sellerCodeInfo']['sellerManagementCode']=PRIVATE
            else:
                obj['detailAttribute']['sellerCodeInfo']['sellerManagementCode']=PRIVATE
                obj['detailAttribute']['optionInfo']['optionCombinations'][0]['sellerManagerCode']=PRIVATE
            base=[order(),listrow()]
            control=m.summarize(MASTER,[*base,valid],{})
            control['detail_context_unverified'][route]+=2
            actual=m.summarize(MASTER,[bad,*base,valid,bad],{})
            self.assertEqual(actual,control);self.assertNotIn(PRIVATE,json.dumps(actual))
    def test_T05_channel_list_missing_or_ambiguous_cannot_be_rescued(self):
        channel=detail('n_channel');obj,k,v=target('n_channel',channel);obj[k]=v
        for base in ([order()],[order(),listrow(),nlist(cid=CID,oid=OID+1)]):
            with self.subTest(list_count=len(base)-1):
                actual=m.summarize(MASTER,[*base,channel],{})
                self.assertEqual(actual,excluded_aggregate('n_channel',base,channel))
                self.assertEqual(actual['candidate_comparisons']['naver_order_origin_context'],{'DETAIL_NOT_OBSERVED':1})
    def test_T06_valid_list_parent_omitted_and_mismatch_controls(self):
        for value in ('ABSENT',OID,str(OID),OID+1):
            l=listrow();parent=l[2]['contents'][0]
            if value=='ABSENT': parent.pop('originProductNo')
            else: parent['originProductNo']=value
            r=m.summarize(MASTER,[order(),l,detail('n_channel')],{})
            if value==OID+1:
                self.assertEqual(r['detail_context_unverified']['n_channel'],1)
                self.assertEqual(r['candidate_comparisons']['naver_order_list_context'],{'DETAIL_NOT_OBSERVED':1})
            else:
                self.assertEqual(r['detail_context_unverified']['n_channel'],0)
                self.assertEqual(r['candidate_comparisons']['naver_order_list_context'],{'EXACT_MATCH':1})
    def test_T07_malformed_list_parent_not_valid_identity_evidence(self):
        # F17 fixes detail echoes; this independent test follows the upstream
        # identity chain that establishes the trusted origin of n_channel.
        for value in (None,'invalid-id',False,[],0):
            with self.subTest(value=value):
                l=listrow();l[2]['contents'][0]['originProductNo']=value
                self.assertEqual(d.response_state('n_products',l[2]),'RECEIVED')
                ch=detail('n_channel');obj,k,v=target('n_channel',ch);obj[k]=v
                actual=m.summarize(MASTER,[order(),l,ch],{})
                self.assertEqual(actual['detail_context_unverified']['n_channel'],1)
                self.assertNotIn('EXACT_MATCH',actual['candidate_comparisons']['naver_order_list_context'])
                self.assertNotIn('EXACT_MATCH',actual['candidate_comparisons']['naver_order_origin_context'])
                self.assertEqual(actual['relation_multiplicity']['naver_list_product']['distinct_pairs'],0)
                self.assertEqual(actual['relation_multiplicity']['naver_origin_product']['distinct_pairs'],0)
