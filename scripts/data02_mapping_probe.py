"""DATA-02C local product mapping evidence, not an operational resolver.
Fixed aggregate stdout; no external API, DB or report writes; actual read locked.
"""
from collections import Counter, defaultdict
from contextlib import closing
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
from pathlib import Path
import warnings
import zipfile

import data02_business_probe as b
import data02_structure_probe as p
import prepare_data02 as d

MAPPING_ENABLED = True
MAX_INPUT = 32 * 1024 * 1024
MAX_ROWS = 20000
MAX_CELLS = 2_000_000
INPUTS = {
    'coupang_price': ('price_inventory_261201.xlsx', 'coupang'),
    'coupang_detail': ('Coupang_detailinfo_261201.xlsx', 'coupang'),
    'naver_list': ('Product_20261201_142840.csv', 'naver'),
    'naver_template': ('스마트스토어상품_20261201_142855.xlsx', 'naver'),
}
# Explicit candidate labels, not an assertion about the current files. Ambiguous
# or unsupported headers are not silently treated as successful comparisons.
HEADERS = {
    'coupang': {'product': ('등록상품ID','등록상품 ID','판매상품ID','판매상품 ID','등록상품번호','업체상품ID','업체상품 ID','sellerProductId'),
                'option': ('옵션ID','옵션 ID','vendorItemId'),
                'code': ('업체상품코드','업체상품 코드','externalVendorSku')},
    'naver': {'product': ('상품번호','채널상품번호','스마트스토어 상품번호','상품번호(스마트스토어)','channelProductNo'),
              'code': ('판매자상품코드','판매자 상품코드','판매자 상품 코드','판매자관리코드','판매자 관리코드','sellerManagementCode'),
              'option': ('옵션번호','옵션 번호','옵션ID','옵션 ID'),
              'option_code': ('옵션관리코드','옵션 관리코드','판매자 옵션코드','판매자옵션코드','sellerManagerCode')},
}
BASE = {'live_calls':0,'db_writes':0,'export_created':False,'report_written':False}
FIELDS = ('item_code','is_active','packing_group','product_packs','full_box_packs','shipping_type')


def require(condition):
    if not condition: raise d.Stop('MAPPING_CONTRACT_UNVERIFIED')


def code(value):
    # Do not strip, case-fold, or coerce numeric codes. Whitespace-only is missing.
    return value if type(value) is str and value.strip() and len(value)<=1024 else None


def ident(value, *, excel=False):
    if type(value) not in (int,str): return None
    if excel and type(value) is int and len(str(value))>15: return None
    text=str(value)
    return str(int(text)) if d.ID_RE.fullmatch(text) and int(text)>0 else None


def optional_echo_matches(product, field, expected):
    # An absent optional echo is not a contradiction. A present value must
    # identify the requested entity; even explicit null is unverified.
    # This is an evidence policy, not a claim about API response validity.
    return expected is not None and (field not in product or ident(product[field]) == expected)


def obj(value): return value if type(value) is dict else {}
def arr(value): return value if type(value) is list else []
def child(value,*keys):
    for k in keys: value=obj(value).get(k)
    return value


def same_source_bytes(path):
    d.verify_live_directory(path.parent,private=True)
    # Reuse audited private ACL inspection, not its credential-reading function.
    d.verify_credential_file(path)
    return d.read_safe(path,MAX_INPUT)


def master_from_bytes(raw):
    require(len(raw)>=100 and raw[:16]==b'SQLite format 3\0' and raw[18:20]==b'\x01\x01')
    # An isolated in-memory snapshot avoids SQLite opening the real database,
    # its journal or SHM, and avoids a pathname race at sqlite3.connect().
    with closing(sqlite3.connect(':memory:')) as conn:
        conn.deserialize(raw)
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('PRAGMA temp_store=MEMORY')
        conn.execute('PRAGMA query_only=ON')
        require(conn.execute("SELECT type FROM pragma_table_list WHERE schema='main' AND name='products'").fetchall()==[('table',)])
        require(set(FIELDS)<={x[1] for x in conn.execute('PRAGMA main.table_xinfo(products)') if x[6]==0})
        rows=conn.execute('SELECT '+','.join(FIELDS)+' FROM main.products LIMIT ?', (MAX_ROWS+1,)).fetchall()
    require(0<len(rows)<=MAX_ROWS)
    return rows


def master_read(company):
    path=company/'database'/'ProductsDB.db'
    def no_sidecars():
        for suffix in ('-wal','-shm','-journal'):
            try: Path(str(path)+suffix).lstat()
            except FileNotFoundError: continue
            raise d.Stop('DATABASE_SIDECAR_PRESENT')
    no_sidecars(); raw=same_source_bytes(path); no_sidecars()
    return master_from_bytes(raw)


def master_index(rows):
    idx=defaultdict(list); invalid=0; fulls=defaultdict(set); rates=defaultdict(set)
    for sku,active,group,packs,full,rate in rows:
        valid=(type(active) is int and active in (0,1) and code(group) is not None
               and type(packs) is int and type(full) is int and 0<packs<=full
               and code(rate) is not None)
        invalid+=not valid
        if code(sku) is not None: idx[sku].append((active,valid))
        if valid and active==1:
            fulls[group].add(full); rates[(group,packs)].add(rate)
    summary={'rows':len(rows),'invalid_code_rows':sum(code(r[0]) is None for r in rows),
             'duplicate_code_groups':sum(len(v)>1 for v in idx.values()),
             'inactive_rows':sum(type(r[1]) is int and r[1]==0 for r in rows),
             'invalid_packing_or_status_rows':invalid,
             'active_full_box_conflict_groups':sum(len(v)>1 for v in fulls.values()),
             'active_shipping_type_conflict_groups':sum(len(v)>1 for v in rates.values())}
    return idx,summary


def db_match(sku,idx):
    if sku is None: return 'MISSING_OR_INVALID_CODE'
    rows=idx.get(sku,())
    if not rows: return 'NOT_IN_MASTER'
    if len(rows)!=1: return 'AMBIGUOUS_MASTER_CODE'
    active,valid=rows[0]
    if type(active) is int and active==0: return 'INACTIVE_MASTER'
    return 'ACTIVE_VALID' if valid else 'INVALID_MASTER_RULE'


class DetailCoverage:
    """Observed response coverage, not evidence of a complete live catalog."""
    def __init__(self):
        self.complete=set(); self.incomplete=set()

    def observe(self,parent,valid):
        (self.complete if valid else self.incomplete).add(parent)

    def missing(self,parent):
        if parent in self.incomplete: return 'IDENTITY_UNVERIFIED'
        if parent in self.complete: return 'OBSERVED_DETAIL_TARGET_ABSENT'
        return 'DETAIL_NOT_OBSERVED'


def context_match(sku,context,table,coverage=None,parent=None):
    if sku is None: return 'MISSING_OR_INVALID_CODE'
    if context is None or any(v is None for v in context): return 'IDENTITY_UNVERIFIED'
    candidates=table.get(context,set())
    if not candidates: return coverage.missing(parent) if coverage is not None else 'DETAIL_NOT_OBSERVED'
    if len(candidates)!=1: return 'CONFLICT_OR_AMBIGUOUS'
    if coverage is not None and parent in coverage.incomplete: return 'IDENTITY_UNVERIFIED'
    value=next(iter(candidates))
    if value is None: return 'TARGET_CODE_MISSING'
    return 'EXACT_MATCH' if sku==value else 'CODE_MISMATCH'


def option_signature(values):
    if type(values) is not list or not values: return None
    pairs=[(ident(obj(v).get('optionId')),code(obj(v).get('valueName'))) for v in values]
    if any(None in pair for pair in pairs) or len({x[0] for x in pairs})!=len(pairs): return None
    return tuple(sorted(pairs))


def api_snapshot(company):
    # Same F13 audited approved-run checks and parsed loader results; retain
    # request identity for detail APIs whose payload does not echo the ID.
    require(p.inspect(company)['saved_response_files_verified']==126)
    saved=set(); mismatches=Counter(); rows=[]
    for ch,run in b.FOLDERS:
        folder=company/'data'/ch/'raw'/'data02'/run
        with d.windows_parent_guard(folder):
            d.verify_live_directory(folder,private=True)
            collection=d.load_collection(folder,ch)
            b.approved_snapshot(ch,run,collection)
            require(hashlib.sha256(d.read_safe(folder/'index.json')).hexdigest()==collection.index_sha256)
            eligible=iter(collection[0])
            for event in collection.index['events']:
                if 'file' not in event: continue
                key=(ch,run,event['file']); require(key not in saved); saved.add(key)
                route=event['route']; require(d.ROUTES[route][0]==ch)
                if event['result']=='UNEXPECTED_ENVELOPE':
                    # Loader already validated hash and classification; not a
                    # product identity source. Do not reclassify it.
                    mismatches[route]+=1; continue
                row=next(eligible,None); require(row is not None and row[:2]==(ch,route))
                rows.append(row)
            require(next(eligible,None) is None)
            require(hashlib.sha256(d.read_safe(folder/'index.json')).hexdigest()==collection.index_sha256)
    require(len(saved)==126 and len(rows)==118 and mismatches=={'c_history':3,'n_standard':5})
    return rows


def api_indexes(rows):
    c_orders=set(); n_orders=set(); c_detail=defaultdict(set)
    n_list=defaultdict(set); n_origins=defaultdict(set); n_options=defaultdict(set)
    n_groups=defaultdict(set); n_group_options=defaultdict(set); n_option_ids=defaultdict(set)
    # First list pass establishes contextual channel/origin relation.
    # Count rejected candidate relations, not distinct IDs or response files.
    invalid_context=Counter()
    for _,route,data,_ in rows:
        if route=='n_products':
            for origin in arr(obj(data).get('contents')):
                for ch in arr(obj(origin).get('channelProducts')):
                    ch=obj(ch); cid=ident(ch.get('channelProductNo')); oid=ident(ch.get('originProductNo'))
                    if not cid or not optional_echo_matches(obj(origin),'originProductNo',oid):
                        invalid_context['n_products']+=1; continue
                    n_origins[cid].add(oid); n_list[(cid,oid)].add(code(ch.get('sellerManagementCode')))
    n_detail=defaultdict(set)
    coverage={name:DetailCoverage() for name in ('c_product','n_origin_options','n_group','n_group_options')}
    for _,route,data,meta in rows:
        if route in ('c_daily','c_minute','c_shipment','c_order'):
            root=obj(data).get('data'); orders=[root] if route=='c_shipment' else arr(root)
            for order in orders:
                for item in arr(obj(order).get('orderItems')):
                    item=obj(item)
                    c_orders.add((ident(item.get('sellerProductId')),ident(item.get('vendorItemId')),code(item.get('externalVendorSkuCode'))))
        elif route=='c_product':
            product=obj(obj(data).get('data')); sid=ident(product.get('sellerProductId'))
            if not sid or sid!=ident(meta.get('sellerProductId')):
                invalid_context['c_product']+=1; continue
            items=product.get('items')
            coverage['c_product'].observe((sid,), type(items) is list and all(ident(obj(item).get('vendorItemId')) is not None for item in items))
            for item in arr(items):
                item=obj(item); vid=ident(item.get('vendorItemId'))
                if vid: c_detail[(sid,vid)].add(code(item.get('externalVendorSku')))
        elif route in ('n_conditional','n_details'):
            path='data.contents.[].content.productOrder' if route=='n_conditional' else 'data.[].productOrder'
            for item in p.nodes(data,path):
                item=obj(item)
                n_orders.add((ident(item.get('productId')),ident(item.get('originalProductId')),
                    ident(item.get('groupProductId')),code(item.get('sellerProductCode')),
                    code(item.get('optionManageCode')),option_signature(item.get('standardPurchaseOptions'))))
        elif route in ('n_origin','n_channel'):
            product=obj(obj(data).get('originProduct'))
            if route=='n_origin': oid=ident(meta.get('originProductNo'))
            else:
                origins=n_origins.get(ident(meta.get('channelProductNo')),set())
                oid=next(iter(origins)) if len(origins)==1 else None
            if not product or not optional_echo_matches(product,'originProductNo',oid):
                invalid_context[route]+=1; continue
            n_detail[(oid,)].add(code(child(product,'detailAttribute','sellerCodeInfo','sellerManagementCode')))
            combinations=child(product,'detailAttribute','optionInfo','optionCombinations')
            coverage['n_origin_options'].observe((oid,), type(combinations) is list and all(ident(obj(o).get('id')) is not None and code(obj(o).get('sellerManagerCode')) is not None for o in combinations))
            for option in arr(combinations):
                option=obj(option); sku=code(option.get('sellerManagerCode')); opt=ident(option.get('id'))
                # The option code must be unique within the same origin, not
                # inferred from the order's free-text option description.
                if opt: n_option_ids[(oid,opt)].add(sku)
                if sku: n_options[(oid,sku)].add(opt)
        elif route=='n_group':
            gid=ident(meta.get('groupProductNo')); product=obj(obj(data).get('groupProduct'))
            if not optional_echo_matches(product,'groupProductNo',gid):
                invalid_context['n_group']+=1; continue
            members=product.get('specificProducts')
            valid_members=type(members) is list and all(ident(obj(member).get('originProductNo')) is not None for member in members)
            coverage['n_group'].observe((gid,),valid_members)
            coverage['n_group_options'].observe((gid,),valid_members and all(option_signature(obj(member).get('standardPurchaseOptions')) is not None for member in members))
            for member in arr(members):
                member=obj(member); oid=ident(member.get('originProductNo'))
                if not oid: continue
                sku=code(child(member,'sellerCodeInfo','sellerManagementCode'))
                n_groups[(gid,oid)].add(sku)
                sig=option_signature(member.get('standardPurchaseOptions'))
                if sig: n_group_options[(gid,oid,sig)].add(sku)
    return c_orders,n_orders,c_detail,n_list,n_origins,n_detail,n_options,n_option_ids,n_groups,n_group_options,invalid_context,coverage


def header_profile(row,channel):
    # Trim header presentation only; never product codes. Repeated/conflicting
    # labels cannot be resolved by taking the first one.
    names=[v.strip() if type(v) is str else None for v in row]
    found={}
    for field,labels in HEADERS[channel].items():
        matches=[i for i,v in enumerate(names) if v in labels]
        if len(matches)>1: return None
        if matches: found[field]=matches[0]
    if 'code' not in found or ('product' not in found and 'option' not in found): return None
    return found


def looks_like_header(row,channel):
    names={v.strip() for v in row if type(v) is str}
    return sum(bool(names.intersection(labels)) for labels in HEADERS[channel].values())>=2


def table_rows(records,channel):
    # Fixed six-row header search accommodates title rows. No unknown labels
    # leave the process. Multi-option cells are explicitly withheld.
    it=iter(records); profile=None
    for _,row in zip(range(6),it):
        if len(row)>512: raise d.Stop('TABLE_ROW_LIMIT')
        profile=header_profile(row,channel)
        if profile: break
        if looks_like_header(row,channel): return 'HEADER_UNVERIFIED',[],0
    if not profile: return 'HEADER_UNVERIFIED',[],0
    rows=[]; multi=0
    for number,row in enumerate(it,1):
        if number>MAX_ROWS or len(row)>512: raise d.Stop('TABLE_ROW_LIMIT')
        if looks_like_header(row,channel): return 'MULTIPLE_HEADERS_UNVERIFIED',[],0
        def get(k):
            i=profile.get(k); return row[i] if i is not None and i<len(row) else None
        cells=[get(k) for k in ('product','option','code','option_code')]
        if all(v is None or v=='' for v in cells): continue
        if any(type(v) is str and ('\n' in v or '\r' in v) for v in cells): multi+=1; continue
        # Formula cells (even with cached values) are not identity evidence.
        if any(type(v) is str and v.startswith('=') for v in cells):
            multi+=1; continue
        prod,opt,sku,option_sku=cells
        rows.append((ident(prod,excel=True),ident(opt,excel=True),code(sku),code(option_sku)))
    return 'PARSED',rows,multi


def parse_csv(raw,channel):
    # Documented Naver list is CP949 tab-separated; UTF-8 BOM also supported.
    try: text=raw.decode('utf-8-sig')
    except UnicodeDecodeError: text=raw.decode('cp949')
    return table_rows(csv.reader(io.StringIO(text,newline=''),delimiter='\t',strict=True),channel)


def verify_worksheet_bounds(ws):
    """Check actual XML coordinates before openpyxl can pad/truncate rows.

    Missing, malformed or inconsistent coordinates are unsupported. This
    deliberately rejects rather than guesses when dimensions understate data.
    Uses read-only worksheet's source stream (openpyxl 3.1.5); other versions
    without this interface fail closed. Never resets to unbounded dimensions.
    """
    from openpyxl.xml.functions import iterparse
    from openpyxl.utils.cell import column_index_from_string
    ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    max_row,max_col=ws.max_row,ws.max_column
    require(type(max_row) is int and type(max_col) is int and
            0<max_row<=MAX_ROWS+6 and 0<max_col<=512 and max_row*max_col<=MAX_CELLS)
    previous_row=0; current_row=None; previous_col=0; count=0
    with ws._get_source() as source:
        for event,element in iterparse(source,events=('start','end')):
            if event=='start' and element.tag==ns+'row':
                raw=element.get('r','')
                require(current_row is None and re.fullmatch(r'[1-9][0-9]{0,4}',raw) is not None)
                current_row=int(raw)
                require(previous_row<current_row<=max_row)
                previous_row=current_row; previous_col=0
            elif event=='start' and element.tag==ns+'c':
                coord=re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,4})',element.get('r',''))
                require(current_row is not None and coord is not None and int(coord[2])==current_row)
                col=column_index_from_string(coord[1]); count+=1
                require(previous_col<col<=max_col and count<=MAX_CELLS)
                previous_col=col
            elif event=='end':
                if element.tag==ns+'row': current_row=None
                element.clear()


def coupang_detail_reference_header(row):
    # The supplied detail workbook contains structure, but no seller SKU.
    # Exact labels, unique occurrences; never infer a code from names/barcodes.
    names=[v.strip() if type(v) is str else None for v in row]
    required=('등록상품ID','옵션 ID','등록 옵션명','승인상태')
    return (all(names.count(label)==1 for label in required)
            and not any(v in HEADERS['coupang']['code'] for v in names)
            and sum(names.count(label) for label in HEADERS['coupang']['product'])==1
            and sum(names.count(label) for label in HEADERS['coupang']['option'])==1)


def parse_xlsx(raw,channel,*,template=False,detail_reference=False):
    # This is runtime Python ingestion code, not an Excel editing/export tool.
    from openpyxl import load_workbook
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries=archive.infolist()
        require(len(entries)<=1000 and sum(x.file_size for x in entries)<=128*1024*1024)
        require(len({x.filename for x in entries})==len(entries))
        require(not any(x.flag_bits&1 for x in entries))
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
        try:
            candidates=[]
            for ws in wb.worksheets:
                if ws.sheet_state!='visible': continue
                verify_worksheet_bounds(ws)
                if template:
                    # This input role is deliberately reference-only: the supplied
                    # bulk-edit workbook has guidance/example rows. No rows
                    # are asserted to be a verified sales catalog.
                    match=any(header_profile(r,channel) is not None for r in ws.iter_rows(max_row=min(6,ws.max_row),values_only=True))
                    if match: candidates.append(('TEMPLATE_HEADER_ONLY',[],0))
                elif (detail_reference and channel=='coupang' and
                      any(coupang_detail_reference_header(r) for r in ws.iter_rows(max_row=min(6,ws.max_row),values_only=True))):
                    candidates.append(('STRUCTURE_HEADER_ONLY',[],0))
                else:
                    status,rows,multi=table_rows(ws.iter_rows(values_only=True),channel)
                    if status=='MULTIPLE_HEADERS_UNVERIFIED': return status,[],0
                    if status=='PARSED': candidates.append((status,rows,multi))
            if len(candidates)==1: return candidates[0]
            return ('HEADER_UNVERIFIED' if not candidates else 'MULTIPLE_SHEETS_UNVERIFIED'),[],0
        finally: wb.close()


def tabular_read(company):
    base=company/'data'/'data02_mapping_inputs'; result={}
    d.verify_live_directory(base,private=True)
    for label,(name,ch) in INPUTS.items():
        path=base/name
        try: path.lstat()
        except FileNotFoundError:
            result[label]=('FILE_MISSING',[],0); continue
        raw=same_source_bytes(path)
        result[label]=parse_csv(raw,ch) if name.endswith('.csv') else parse_xlsx(raw,ch,template=(label=='naver_template'),detail_reference=(label=='coupang_detail'))
    return result


def multiplicity(table):
    """Only fixed aggregate counts of distinct valid identity/code pairs."""
    forward=defaultdict(set); reverse=defaultdict(set)
    for context,values in table.items():
        if not context or any(v is None for v in context): continue
        for sku in values:
            if code(sku) is None: continue
            forward[context].add(sku); reverse[sku].add(context)
    return {'valid_contexts':len(forward),'distinct_codes':len(reverse),
            'distinct_pairs':sum(len(v) for v in forward.values()),
            'shared_code_groups':sum(len(v)>1 for v in reverse.values()),
            'conflicting_contexts':sum(len(v)>1 for v in forward.values())}


def summarize(master,api,tables,*,modified_tabular=False):
    idx,master_stats=master_index(master)
    co,no,cd,nl,orig,nd,opts,opt_ids,ng,ngopts,invalid,coverage=api_indexes(api)
    c_order_codes=defaultdict(set); n_order_codes=defaultdict(set); n_group_order_codes=defaultdict(set); n_group_order_options=defaultdict(set)
    counts={name:Counter() for name in ('coupang_order_master','coupang_order_product_context','coupang_catalog_master',
        'naver_order_product_code_master','naver_order_option_code_master','naver_order_list_context','naver_order_origin_context',
        'naver_order_option_context','naver_order_group_context','naver_order_group_option_context','naver_list_catalog_master','naver_detail_catalog_master','naver_option_catalog_master','naver_group_catalog_master')}
    for sid,vid,sku in co:
        c_order_codes[(sid,vid)].add(sku)
        counts['coupang_order_master'][db_match(sku,idx)]+=1
        counts['coupang_order_product_context'][context_match(sku,(sid,vid),cd,coverage['c_product'],(sid,))]+=1
    for values in cd.values():
        for sku in values: counts['coupang_catalog_master'][db_match(sku,idx)]+=1
    for cid,oid,gid,sku,option,sig in no:
        n_order_codes[(cid,oid)].add(sku)
        if gid and sig:
            n_group_order_codes[(gid,oid,sig)].add(sku)
            n_group_order_options[(gid,oid,sig)].add(option)
        counts['naver_order_product_code_master'][db_match(sku,idx)]+=1
        counts['naver_order_option_code_master'][db_match(option,idx)]+=1
        counts['naver_order_list_context']['CONFLICT_OR_AMBIGUOUS' if len(orig.get(cid,set()))>1 else context_match(sku,(cid,oid),nl)]+=1
        counts['naver_order_origin_context'][context_match(sku,(oid,),nd)]+=1
        if option is None: status='MISSING_OR_INVALID_CODE'
        elif oid is None: status='IDENTITY_UNVERIFIED'
        elif not opts.get((oid,option)): status=coverage['n_origin_options'].missing((oid,))
        else:
            ids=opts[(oid,option)]
            if len(ids)!=1 or None in ids or opt_ids[(oid,next(iter(ids)))]!={option}: status='CONFLICT_OR_AMBIGUOUS'
            elif (oid,) in coverage['n_origin_options'].incomplete: status='IDENTITY_UNVERIFIED'
            else: status='EXACT_UNIQUE_CODE_CANDIDATE'
        counts['naver_order_option_context'][status]+=1
        if gid:
            counts['naver_order_group_context'][context_match(sku,(gid,oid),ng,coverage['n_group'],(gid,))]+=1
            counts['naver_order_group_option_context'][context_match(sku,(gid,oid,sig),ngopts,coverage['n_group_options'],(gid,))]+=1
    for label,table in [('naver_list_catalog_master',nl),('naver_detail_catalog_master',nd),('naver_option_catalog_master',opt_ids),('naver_group_catalog_master',ng)]:
        for values in table.values():
            for sku in values: counts[label][db_match(sku,idx)]+=1
    relations={'coupang_order_option':c_order_codes,'coupang_catalog_option':cd,
        'naver_order_product':n_order_codes,'naver_list_product':nl,'naver_origin_product':nd,
        'naver_combination_option':opt_ids,'naver_group_member':ng,'naver_group_standard_option':ngopts,
        'naver_order_group_standard_product_code':n_group_order_codes,'naver_order_group_standard_option_code':n_group_order_options}
    table_stats={}
    # Naver product-list candidates use channel+origin relationship. The
    # separate option ID comparison is a candidate only; the Excel ID domain
    # and interpretation of multi-value cells are not established.
    for label,(_,channel) in INPUTS.items():
        state,rows,multi=tables.get(label,('FILE_MISSING',[],0)); m=Counter(); relation=Counter(); opt_m=Counter(); opt_relation=Counter(); duplicate=Counter(); unidentified=0; by_identity=defaultdict(set)
        table_product_codes=defaultdict(set); table_option_codes=defaultdict(set)
        code_only=Counter(); option_code_only=Counter()
        for prod,opt,sku,opt_sku in rows:
            if modified_tabular:
                # The user identified these exports as edited copies. Even a
                # syntactically valid numeric ID is not verified provenance.
                prod=opt=None
            if prod is None and opt is None:
                unidentified+=1
                # Retain only code-membership evidence, never a contextual
                # match or a relation for an unidentified row.
                code_only[db_match(sku,idx)]+=1
                if opt_sku is not None: option_code_only[db_match(opt_sku,idx)]+=1
                continue
            by_identity[(prod,opt)].add((sku,opt_sku))
            m[db_match(sku,idx)]+=1
            duplicate[(prod,opt,sku,opt_sku)]+=1
            if channel=='coupang':
                table_product_codes[(prod,opt)].add(sku)
                relation[context_match(sku,(prod,opt),cd,coverage['c_product'],(prod,))]+=1
            else:
                table_product_codes[(prod,)].add(sku); table_option_codes[(prod,opt)].add(opt_sku)
                origins=orig.get(prod,set()); oid=next(iter(origins)) if len(origins)==1 else None
                relation[context_match(sku,(prod,oid),nl)]+=1
                if opt_sku is not None:
                    opt_m[db_match(opt_sku,idx)]+=1
                    opt_relation[context_match(opt_sku,(oid,opt),opt_ids,coverage['n_origin_options'],(oid,))]+=1
        relations[label+'_product_code']=table_product_codes
        if channel=='naver': relations[label+'_option_code']=table_option_codes
        table_stats[label]={'status':state,'parsed_rows':len(rows),'unresolved_multivalue_or_formula_rows':multi,
            'unidentified_rows':unidentified,'conflicting_identity_groups':sum(len(v)>1 for v in by_identity.values()),
            'duplicate_identity_code_rows':sum(v-1 for v in duplicate.values()),'master_code':dict(m),'master_code_without_identity':dict(code_only),'option_code_master_without_identity':dict(option_code_only),'api_context':dict(relation),'option_code_master':dict(opt_m),'option_id_code_candidate':dict(opt_relation)}
    return {'status':'DATA02_MAPPING_PROBE_OK','master':master_stats,'order_context_samples':{'coupang':len(co),'naver':len(no)},
        'candidate_comparisons':{k:dict(v) for k,v in counts.items()},'detail_context_unverified':{r:invalid[r] for r in ('c_product','n_origin','n_channel','n_group')},
        'list_context_unverified':{'n_products':invalid['n_products']},
        'relation_multiplicity':{k:multiplicity(v) for k,v in relations.items()},
        'tabular_identity_policy':'MODIFIED_INPUTS_CODE_ONLY' if modified_tabular else 'CANDIDATE_IDENTITIES',
        'tabular':table_stats,'saved_response_files_verified':126,'eligible_api_responses':118,'mapping_finalized':False,**BASE}


def verify_code(project):
    b.verify_code(project)
    require(Path(b.__file__).resolve()==(project/'scripts'/'data02_business_probe.py').resolve())
    require(hashlib.sha256(Path(b.__file__).read_bytes()).hexdigest()=='0d141b3d16df5dbb5cba39fb8aeff75b9d4ca72e98568c846f633da61fb8059c')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',action='store_true')
    parser.add_argument('--confirm-private-storage',action='store_true')
    parser.add_argument('--allow-products-read',action='store_true')
    parser.add_argument('--confirm-inputs-static',action='store_true')
    parser.add_argument('--modified-tabular-inputs',action='store_true',help='Disregard all IDs in edited spreadsheet/CSV copies')
    args=parser.parse_args(argv)
    if args.plan:
        print(json.dumps({'status':'DATA02_MAPPING_PLAN_ONLY','enabled':MAPPING_ENABLED,'api_responses':126,'tabular_inputs':len(INPUTS),**BASE})); return 0
    stage='APPROVAL'
    try:
        require(MAPPING_ENABLED and args.confirm_private_storage and args.allow_products_read and args.confirm_inputs_static)
        project=Path(__file__).absolute().parent.parent; company=project.parent/'CompanyData'
        stage='SOURCE_VERIFICATION'; verify_code(project)
        stage='DEPENDENCY_VERIFICATION'
        import openpyxl
        require(hasattr(sqlite3.Connection,'deserialize'))
        stage='API_SNAPSHOT'; api=api_snapshot(company)
        stage='MASTER_SNAPSHOT'; master=master_read(company)
        stage='TABULAR_SNAPSHOT'; tables=tabular_read(company)
        stage='AGGREGATION'; result=summarize(master,api,tables,modified_tabular=args.modified_tabular_inputs)
        print(json.dumps(result,ensure_ascii=True,separators=(',',':')))
    except (Exception,KeyboardInterrupt):
        print(json.dumps({'status':'BLOCKED','stage':stage,**BASE})); return 2
    return 0

if __name__=='__main__': raise SystemExit(main())
