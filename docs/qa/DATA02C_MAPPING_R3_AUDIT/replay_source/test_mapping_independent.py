"""Independent synthetic mapping audit. No operational data, credentials or network.
Run under extracted candidate PYTHONPATH=src:scripts:tests/unit:<audit-dir>.
"""
import contextlib, hashlib, io, json, os, re, sqlite3, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import data02_mapping_probe as m
import prepare_data02 as d
import data02_structure_probe as p
import data02_business_probe as b
import test_data02_structure_probe as fixture
from openpyxl import Workbook

S='SYNTH_SECRET_fA1b2'
MASTER=[('001',1,'G',1,4,'R'),('A',1,'G',2,4,'R'),('B',0,'G',1,4,'R'),('BAD',1,'G',5,4,'R')]
FLAGS=['--allow-products-read','--confirm-private-storage','--confirm-inputs-static']
def row(route,obj,**meta): return (d.ROUTES[route][0],route,obj,meta)
def db_bytes(rows=MASTER):
    with contextlib.closing(sqlite3.connect(':memory:')) as c:
        c.execute('CREATE TABLE products(item_code TEXT,is_active INTEGER,packing_group TEXT,product_packs INTEGER,full_box_packs INTEGER,shipping_type TEXT)')
        c.executemany('INSERT INTO products VALUES(?,?,?,?,?,?)',rows); c.commit(); return c.serialize()
def xlsx(rows):
    wb=Workbook(); ws=wb.active
    for x in rows: ws.append(x)
    out=io.BytesIO(); wb.save(out); wb.close(); return out.getvalue()
def snapshot(root): return {str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in root.rglob('*') if x.is_file()}
def norder(cid=10,oid=11,gid=12,sku='A',opt='001',sig=None):
    return row('n_details',{'data':[{'productOrder':{'productId':cid,'originalProductId':oid,'groupProductId':gid,'sellerProductCode':sku,'optionManageCode':opt,'standardPurchaseOptions':sig or [{'optionId':4,'valueName':'X'},{'optionId':3,'valueName':'Y'}]}}]})
def nlist(cid=10,oid=11,sku='A'):
    return row('n_products',{'contents':[{'originProductNo':oid,'channelProducts':[{'channelProductNo':cid,'originProductNo':oid,'sellerManagementCode':sku}]}]})
def norigin(oid=11,sku='A',opts=None):
    return row('n_origin',{'originProduct':{'detailAttribute':{'sellerCodeInfo':{'sellerManagementCode':sku},'optionInfo':{'optionCombinations':opts if opts is not None else [{'id':7,'sellerManagerCode':'001'}]}}}},originProductNo=str(oid))
def ngroup(oid=11,gid=12,sku='A',sig=None):
    return row('n_group',{'groupProduct':{'specificProducts':[{'originProductNo':oid,'sellerCodeInfo':{'sellerManagementCode':sku},'standardPurchaseOptions':sig or [{'optionId':3,'valueName':'Y'},{'optionId':4,'valueName':'X'}]}]}},groupProductNo=str(gid))
def corder(sid=21,vid=22,sku='A'):
    return row('c_shipment',{'data':{'orderItems':[{'sellerProductId':sid,'vendorItemId':vid,'externalVendorSkuCode':sku}]}})
def cproduct(sid=21,vid=22,sku='A'):
    return row('c_product',{'data':{'sellerProductId':sid,'items':[{'vendorItemId':vid,'externalVendorSku':sku}]}},sellerProductId=str(sid))

class MappingIndependent(unittest.TestCase):
    def test_M01_memory_sqlite_read_only_and_fixed_fields(self):
        raw=db_bytes(); real=sqlite3.connect; seen=[]; statements=[]
        def connect(path,*args,**kwargs):
            seen.append(path); self.assertEqual(path,':memory:'); c=real(path,*args,**kwargs); c.set_trace_callback(statements.append); return c
        with patch.object(m.sqlite3,'connect',side_effect=connect): self.assertEqual(m.master_from_bytes(raw),MASTER)
        self.assertEqual(seen,[':memory:']); self.assertTrue(any('query_only=ON' in x for x in statements)); self.assertTrue(any('trusted_schema=OFF' in x for x in statements)); self.assertTrue(any('SELECT '+','.join(m.FIELDS) in x for x in statements))
        # sqlite3_deserialize internally emits the synthetic trace ATTACH x AS 'main'; it is not a pathname attachment.
        self.assertFalse(any(re.match(r'\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ATTACH)',x,re.I) for x in statements if x != "ATTACH x AS 'main'"))
    def test_M02_sidecars_links_and_corrupt_db_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            company=Path(tmp); folder=company/'database';folder.mkdir(); path=folder/'ProductsDB.db';path.write_bytes(db_bytes());before=path.read_bytes()
            with patch.object(d,'verify_live_directory'),patch.object(d,'verify_credential_file'):
                for suffix in ('-wal','-shm','-journal'):
                    side=Path(str(path)+suffix);side.touch()
                    with self.assertRaises(d.Stop):m.master_read(company)
                    side.unlink()
                self.assertEqual(m.master_read(company),MASTER)
                linked=folder/'link';os.link(path,linked)
                with self.assertRaises(d.Stop):m.master_read(company)
                linked.unlink(); path.unlink();path.symlink_to(folder/'other');(folder/'other').write_bytes(before)
                with self.assertRaises(d.Stop):m.master_read(company)
            with self.assertRaises(d.Stop):m.master_from_bytes(b'bad')
            with contextlib.closing(sqlite3.connect(':memory:')) as c:
                c.execute('CREATE TABLE products(item_code TEXT)'); raw=c.serialize()
            with self.assertRaises(d.Stop):m.master_from_bytes(raw)
    def test_M03_csv_exact_codes_bom_cp949_and_malformed(self):
        text='상품번호\t판매자상품코드\t옵션번호\t옵션관리코드\n10\t001\t7\t A\n11\tA\t8\t"C\nD"\n'
        for enc in ('utf-8-sig','cp949'):
            self.assertEqual(m.parse_csv(text.encode(enc),'naver'),('PARSED',[('10','7','001',' A')],1))
        with self.assertRaises(Exception):m.parse_csv('상품번호\t판매자상품코드\n10\t"unterminated'.encode(),'naver')
    def test_M04_xlsx_declared_dimension_must_not_silently_drop_rows(self):
        raw=xlsx([['등록상품ID','옵션ID','업체상품코드'],[21,22,'A'],[21,23,'001']]); out=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as zin,zipfile.ZipFile(out,'w') as zout:
            for name in zin.namelist():
                blob=zin.read(name)
                if name=='xl/worksheets/sheet1.xml':
                    self.assertIn(b'<dimension ref="A1:C3"',blob); blob=blob.replace(b'<dimension ref="A1:C3"',b'<dimension ref="A1:C2"')
                zout.writestr(name,blob)
        try:state,rows,multi=m.parse_xlsx(out.getvalue(),'coupang')
        except d.Stop:return # explicitly rejected is safe
        self.assertTrue(state!='PARSED' or rows==[('21','22','A',None),('21','23','001',None)],(state,len(rows)))
    def test_M05_second_header_must_not_be_treated_as_data(self):
        text='상품번호\t판매자상품코드\n10\tA\n판매자상품코드\t상품번호\n001\t11\n'
        state,rows,_=m.parse_csv(text.encode(),'naver')
        # Contract says multi-header sheets are unverified; accepting as parsed is wrong.
        self.assertNotEqual(state,'PARSED',(state,rows))
    def test_M06_observed_detail_missing_option_not_uncollected_detail(self):
        no_detail=m.summarize(MASTER,[corder()],{})['candidate_comparisons']['coupang_order_product_context']
        observed=m.summarize(MASTER,[corder(),cproduct(vid=99)],{})['candidate_comparisons']['coupang_order_product_context']
        self.assertEqual(no_detail,{'DETAIL_NOT_OBSERVED':1})
        self.assertNotEqual(observed,no_detail,'observed product detail with different option must be distinguishable from uncollected detail')
    def test_M07_group_observed_member_or_signature_missing_not_uncollected_group(self):
        missing=m.summarize(MASTER,[norder()],{})['candidate_comparisons']
        member=m.summarize(MASTER,[norder(),ngroup(oid=99)],{})['candidate_comparisons']
        wrongsig=m.summarize(MASTER,[norder(),ngroup(sig=[{'optionId':4,'valueName':'OTHER'}])],{})['candidate_comparisons']
        with self.subTest('member'):self.assertNotEqual(member['naver_order_group_context'],missing['naver_order_group_context'])
        with self.subTest('signature'):self.assertNotEqual(wrongsig['naver_order_group_option_context'],missing['naver_order_group_option_context'])
    def test_M08_contextual_option_conflict_and_group_signature_order(self):
        data=[corder(),cproduct(sid=99),norder(),nlist(),norigin(),ngroup()]; c=m.summarize(MASTER,data,{})['candidate_comparisons']
        self.assertEqual(c['coupang_order_product_context'],{'DETAIL_NOT_OBSERVED':1})
        self.assertEqual(c['naver_order_list_context'],{'EXACT_MATCH':1});self.assertEqual(c['naver_order_group_option_context'],{'EXACT_MATCH':1})
        self.assertEqual(c['naver_order_option_context'],{'EXACT_UNIQUE_CODE_CANDIDATE':1})
        c=m.summarize(MASTER,data+[norigin(opts=[{'id':8,'sellerManagerCode':'001'}])],{})['candidate_comparisons']
        self.assertEqual(c['naver_order_option_context'],{'CONFLICT_OR_AMBIGUOUS':1})
    def test_M09_exact_db_codes_and_candidate_not_operational_rule(self):
        idx,stats=m.master_index(MASTER+[('A',1,'G2',1,4,'R')]); self.assertEqual(m.db_match('001',idx),'ACTIVE_VALID');self.assertEqual(m.db_match('1',idx),'NOT_IN_MASTER');self.assertEqual(m.db_match('A',idx),'AMBIGUOUS_MASTER_CODE');self.assertEqual(m.db_match('B',idx),'INACTIVE_MASTER');self.assertEqual(m.db_match('BAD',idx),'INVALID_MASTER_RULE');self.assertEqual(stats['duplicate_code_groups'],1)
    def test_M10_full_snapshot_and_cli_aggregate_no_mutation(self):
        helper=fixture.StructureProbeTests();helper.setUp();self.addCleanup(helper.doCleanups);company,_=helper.full_fixture()
        db=company/'database';db.mkdir();(db/'ProductsDB.db').write_bytes(db_bytes(MASTER+[(S,1,'G',1,4,S)]))
        tables=company/'data'/'data02_mapping_inputs';tables.mkdir();(tables/m.INPUTS['naver_list'][0]).write_bytes(('상품번호\t판매자상품코드\n10\t'+S+'\n').encode());(tables/m.INPUTS['coupang_price'][0]).write_bytes(xlsx([['등록상품ID','옵션ID','업체상품코드'],[21,22,S]]))
        before=snapshot(company);expected=[]
        for ch,run in b.FOLDERS:
            folder=company/'data'/ch/'raw'/'data02'/run
            index=json.loads((folder/'index.json').read_bytes())
            for e in index['events']:
                if e['result'] in ('RECEIVED','EMPTY'):expected.append((ch,e['route'],json.loads((folder/e['file']).read_bytes())))
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(d,'verify_credential_file'),patch.object(d,'credentials',side_effect=AssertionError),patch.object(d,'Client',side_effect=AssertionError),patch.object(d,'write_new',side_effect=AssertionError):
            rows=m.api_snapshot(company); self.assertEqual([r[:3] for r in rows],expected);self.assertEqual(len(rows),118)
            master=m.master_read(company);tables_result=m.tabular_read(company)
            result=m.summarize(master,rows,tables_result);self.assertEqual(result['saved_response_files_verified'],126);self.assertEqual(result['eligible_api_responses'],118);self.assertNotIn(S,json.dumps(result));self.assertFalse(result['mapping_finalized'])
            # Run CLI with only the location routing redirected to the disposable fixture.
            read_api=m.api_snapshot;read_master=m.master_read;read_tables=m.tabular_read
            with patch.object(m,'MAPPING_ENABLED',True),patch.object(m,'verify_code'),patch.object(m,'api_snapshot',side_effect=lambda _:read_api(company)),patch.object(m,'master_read',side_effect=lambda _:read_master(company)),patch.object(m,'tabular_read',side_effect=lambda _:read_tables(company)),contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(m.main(FLAGS),0);self.assertEqual(json.loads(out.getvalue()),result);self.assertNotIn(S,out.getvalue())
        self.assertEqual(before,snapshot(company))
    def test_M11_mapping_snapshot_index_interleave_blocked(self):
        helper=fixture.StructureProbeTests();helper.setUp();self.addCleanup(helper.doCleanups);company,folder=helper.full_fixture(); target=folder/'index.json'; original=d.load_collection
        def load(path,ch):
            result=original(path,ch)
            if path==folder:target.write_bytes(target.read_bytes()+b' ')
            return result
        with patch.object(d,'windows_parent_guard',side_effect=lambda *a:contextlib.nullcontext()),patch.object(d,'verify_live_directory'),patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'load_collection',side_effect=load):
            with self.assertRaises(d.Stop):m.api_snapshot(company)
    def test_M12_cli_lock_and_error_only_fixed_output(self):
        with patch.object(m,'api_snapshot',side_effect=AssertionError('no access')) as api,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(FLAGS),2);api.assert_not_called();self.assertEqual(json.loads(out.getvalue())['stage'],'APPROVAL')
        with patch.object(m,'MAPPING_ENABLED',True),patch.object(m,'verify_code'),patch.object(m,'api_snapshot',side_effect=RuntimeError(S)),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(FLAGS),2);self.assertNotIn(S,out.getvalue());self.assertEqual(json.loads(out.getvalue()),{'status':'BLOCKED','stage':'API_SNAPSHOT',**m.BASE})

    def test_M13_shared_sku_multiple_contexts_must_be_observable(self):
        # Both codes are valid master codes. A shared code is not itself an error,
        # but the mapping plan requires distinguishing multiplicity before design.
        shared=[corder(vid=22,sku='A'),corder(vid=23,sku='A'),cproduct(vid=22,sku='A'),cproduct(vid=23,sku='A')]
        unique=[corder(vid=22,sku='A'),corder(vid=23,sku='001'),cproduct(vid=22,sku='A'),cproduct(vid=23,sku='001')]
        a=m.summarize(MASTER,shared,{});z=m.summarize(MASTER,unique,{})
        self.assertNotEqual(a,z,'shared seller code across two option contexts indistinguishable from distinct codes')
    def test_M14_code_hash_plan_and_no_runtime_file_access(self):
        project=Path(m.__file__).absolute().parent.parent
        m.verify_code(project)
        with patch.object(m,'master_read',side_effect=AssertionError),patch.object(m,'tabular_read',side_effect=AssertionError),patch.object(m,'api_snapshot',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(['--plan']),0)
        self.assertEqual(json.loads(out.getvalue()),{'status':'DATA02_MAPPING_PLAN_ONLY','enabled':False,'api_responses':126,'tabular_inputs':4,**m.BASE})

    def test_M15_memory_query_only_effective_and_no_database_filename(self):
        raw=db_bytes(); real=sqlite3.connect; audit=self; checks=[]
        class Connection(sqlite3.Connection):
            def close(self):
                checks.append((self.execute('PRAGMA query_only').fetchone()[0],self.execute('PRAGMA trusted_schema').fetchone()[0],self.execute('PRAGMA temp_store').fetchone()[0]))
                audit.assertTrue(all(not item[2] for item in self.execute('PRAGMA database_list')))
                with audit.assertRaises(sqlite3.OperationalError): self.execute('DELETE FROM products')
                super().close()
        with patch.object(m.sqlite3,'connect',side_effect=lambda path,*a,**kw:real(path,*a,factory=Connection,**kw)):
            self.assertEqual(m.master_from_bytes(raw),MASTER)
        self.assertEqual(checks,[(1,0,2)])
    def test_M16_workbook_multiple_sheets_formula_and_numeric_precision(self):
        rows=[['등록상품ID','옵션ID','업체상품코드'],[21,22,'001'],[21,23,'=1+1'],[21,1234567890123456,123]]
        state,parsed,multi=m.parse_xlsx(xlsx(rows),'coupang')
        self.assertEqual((state,parsed,multi),('PARSED',[('21','22','001',None),('21',None,None,None)],1))
        wb=Workbook()
        for r in rows:wb.active.append(r)
        ws=wb.create_sheet('SYNTH_ONLY')
        for r in rows:ws.append(r)
        out=io.BytesIO();wb.save(out);wb.close()
        self.assertEqual(m.parse_xlsx(out.getvalue(),'coupang'),('MULTIPLE_SHEETS_UNVERIFIED',[],0))
    def test_M17_channel_detail_requires_unique_list_and_matching_origin(self):
        detail=row('n_channel',{'originProduct':{'originProductNo':11,'detailAttribute':{'sellerCodeInfo':{'sellerManagementCode':'A'}}}},channelProductNo='10')
        base=[norder(),detail]
        c=m.summarize(MASTER,base,{})
        self.assertEqual(c['detail_context_unverified']['n_channel'],1)
        self.assertEqual(c['candidate_comparisons']['naver_order_origin_context'],{'DETAIL_NOT_OBSERVED':1})
        c=m.summarize(MASTER,base+[nlist()],{})
        self.assertEqual(c['candidate_comparisons']['naver_order_origin_context'],{'EXACT_MATCH':1})
        c=m.summarize(MASTER,base+[nlist(),nlist(oid=99)],{})
        self.assertEqual(c['detail_context_unverified']['n_channel'],1)
        self.assertEqual(c['candidate_comparisons']['naver_order_list_context'],{'CONFLICT_OR_AMBIGUOUS':1})

if __name__=='__main__':unittest.main(verbosity=2)
