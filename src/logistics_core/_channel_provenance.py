"""A: minimum local request metadata; no recovery authority or new storage.

The codec validates the existing opaque keys against typed request/status/time
and raw bytes. Declaration/reader replay and intent binding remain separate
required checks; a recomputed hash alone cannot establish those facts.
"""
from dataclasses import asdict
from datetime import datetime
import json
import re

from .channel_reads import Request, Response, TransportError, CP_BASE, _aware
from .operation_store import _canonical, _digest
from .identifiers import parse_identifier, IdentifierKind

_FIELDS = {'version','declaration_sha256','partition_id','index','request','status','received_at'}
_REQUEST = {'account','stream','method','url','params','ids'}


def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError('CHANNEL_PROVENANCE_INVALID')
        result[k]=v
    return result


def _decode(text):
    if type(text) is not str: raise ValueError('CHANNEL_PROVENANCE_INVALID')
    d=json.loads(text,object_pairs_hook=_unique)
    if (type(d) is not dict or set(d)!=_FIELDS or _canonical(d)!=text or
            type(d['version']) is not int or d['version']!=1 or
            type(d['declaration_sha256']) is not str or not re.fullmatch(r'[0-9a-f]{64}',d['declaration_sha256']) or
            type(d['partition_id']) is not str or not re.fullmatch(r'R[0-9]{5,}',d['partition_id']) or int(d['partition_id'][1:])<1 or
            d['partition_id']!=f"R{int(d['partition_id'][1:]):05d}" or
            type(d['index']) is not int or not 0<=d['index']<10000 or
            type(d['status']) is not int or not 100<=d['status']<=599 or
            type(d['received_at']) is not str):
        raise ValueError('CHANNEL_PROVENANCE_INVALID')
    received=datetime.fromisoformat(d['received_at']); _aware(received)
    if received.isoformat()!=d['received_at']: raise ValueError('CHANNEL_PROVENANCE_INVALID')
    v=d['request']
    if (type(v) is not dict or set(v)!=_REQUEST or
            any(type(v[k]) is not str for k in ('account','stream','method','url')) or
            type(v['params']) is not list or any(type(p) is not list or len(p)!=2 or type(p[0]) is not str or type(p[1]) not in (str,int) for p in v['params']) or
            type(v['ids']) is not list or any(type(x) is not str for x in v['ids'])):
        raise ValueError('CHANNEL_PROVENANCE_INVALID')
    request=Request(v['account'],v['stream'],v['method'],v['url'],tuple(tuple(p) for p in v['params']),tuple(v['ids']))
    # Use the existing read-only transport allowlist; never issue a request.
    from .channel_transport import _cp_validate, _nv_validate
    try:
        account=parse_identifier(request.account)
        if account.kind is not IdentifierKind.ACCOUNT: raise ValueError
        if request.account.startswith('NV'):
            _nv_validate(request,request.account)
        elif request.account.startswith('CP'):
            m=re.fullmatch(re.escape(CP_BASE)+r'/v[56]/vendors/([A-Za-z0-9]{1,64})/.*',request.url)
            if not m: raise ValueError
            _cp_validate(request,request.account,m[1])
        else: raise ValueError
    except (ValueError,TransportError) as exc:
        raise ValueError('CHANNEL_PROVENANCE_INVALID') from exc
    return d,request,received


def encode_provenance(declaration,partition_id,index,request,response):
    if type(declaration) is not dict or type(request) is not Request or type(response) is not Response or type(response.body) is not bytes or type(response.received_at) is not datetime:
        raise ValueError('CHANNEL_PROVENANCE_INVALID')
    text=_canonical(dict(version=1,declaration_sha256=_digest(_canonical(declaration)),
              partition_id=partition_id,index=index,request=asdict(request),status=response.status,
              received_at=response.received_at.isoformat()))
    _decode(text)
    return text


def verify_provenance(text,execution,declaration,request_key,attempt_key,body):
    """Recompute both existing key commitments, using the actual original bytes.

    Caller must supply the already verified immutable declaration for execution;
    this is not a substitute for later reader/planner replay or authority.
    """
    from ._channel_acquisition import _request_key,_attempt_key
    d,request,received=_decode(text)
    p=parse_identifier(execution)
    if (p.kind is not IdentifierKind.EXECUTION or p.work_kind.value!='Q' or p.account_code!=request.account or
            type(declaration) is not dict or d['declaration_sha256']!=_digest(_canonical(declaration)) or
            type(body) is not bytes or _request_key(request)!=request_key):
        raise ValueError('CHANNEL_PROVENANCE_MISMATCH')
    response=Response(d['status'],body,received)
    if _attempt_key(d['partition_id'],d['index'],request_key,response)!=attempt_key:
        raise ValueError('CHANNEL_PROVENANCE_MISMATCH')
    return request,response


def validate_provenance_row(row):
    """Physical metadata consistency only. Legacy/synthetic NULL is not proof."""
    from ._channel_acquisition import _request_key,_attempt_key_from_digest
    if len(row)!=13: raise ValueError('CHANNEL_PROVENANCE_INVALID')
    if row[12] is None: return
    d,request,_=_decode(row[12]); p=parse_identifier(row[0])
    if p.kind is not IdentifierKind.EXECUTION or p.work_kind.value!='Q' or p.account_code!=request.account or _request_key(request)!=row[1]:
        raise ValueError('CHANNEL_PROVENANCE_MISMATCH')
    if row[6] in ('PENDING','STORED'):
        # Existing attempt-key formula, without reconstructing unknown bytes.
        if _attempt_key_from_digest(d['partition_id'],d['index'],row[1],d['status'],d['received_at'],row[7])!=row[2] or row[9]!='ORIGINAL':
            raise ValueError('CHANNEL_PROVENANCE_MISMATCH')


def _naver_list_discoveries(reader, execution, declaration, rows):
    """Replay only actual stored list-page prefixes. No success is inferred
    from an interrupted prefix; this returns identities for future reads only.
    The existing artifact/authority verifier owns file and intent verification.
    """
    import hashlib
    from ._channel_acquisition import _read_partition, _pieces
    from ._day_start_capture import _decode_query_scope_v2, _scope_from_payload_v2
    from .channel_reads import NaverReads, KST
    account=parse_identifier(execution).account_code
    if not account.startswith('NV'): return set()
    recorded={}
    for row in rows:
        if row[0]!=execution or len(row)!=13 or row[12] is None: continue
        meta,request,_=_decode(row[12])
        if request.stream not in ('NV_CHANGED','NV_CONDITIONAL'): continue
        if row[6]!='STORED' or row[9]!='ORIGINAL': raise ValueError('CHANNEL_DISCOVERY_RAW_UNCONFIRMED')
        body,_=reader._read(row[10])
        if len(body)!=row[8] or hashlib.sha256(body).hexdigest()!=row[7]: raise ValueError('CHANNEL_DISCOVERY_RAW_UNCONFIRMED')
        pair=verify_provenance(row[12],execution,declaration,row[1],row[2],body)
        if pair[1].received_at.astimezone(KST).date()!=parse_identifier(execution).work_date:
            raise ValueError('CHANNEL_DISCOVERY_RAW_UNCONFIRMED')
        records=recorded.setdefault(meta['partition_id'],{})
        if meta['index'] in records: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        records[meta['index']]=pair
    if not recorded: return set()
    _decode_query_scope_v2(declaration,account)
    scopes={p['partition_id']:_scope_from_payload_v2(p['scope']) for p in declaration['request_plan']}
    cutoff=datetime.fromisoformat(declaration['query_cutoff']) if 'query_cutoff' in declaration else None
    found=set()
    for pid,records in recorded.items():
        scope=scopes.get(pid)
        if (scope is None or scope.stream not in ('NV_CHANGED','NV_CONDITIONAL') or
                _pieces(scope,cutoff if cutoff is not None else min(_aware(r.received_at) for _,r in records.values()))!=(scope,) or set(records)!=set(range(len(records)))):
            raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        index=0
        def replay(request):
            nonlocal index
            if index==len(records):
                # Missing next response is interruption, never an empty page.
                raise TransportError('STORED_PREFIX_ENDED')
            req,response=records[index]
            if request!=req: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
            index+=1
            if cutoff is not None and _aware(response.received_at)<_aware(cutoff): raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
            return response
        result=_read_partition(NaverReads(account,replay),scope)
        if index!=len(records): raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        found.update(s.id for s in result.sources if s.kind=='NV_PRODUCT_ORDER')
    return found


def pending_naver_discoveries(sql,reader,*,raw_rows=None):
    """Use the existing PAUSE/FINISH/HANDOFF chronology as the recovery boundary.

    A PAUSE is an immutable receipt on a terminal attempt; later executions
    cannot supply its raw prefix. Only positive applied v3 item outcomes retire
    discoveries. This read-only check also runs on historical artifact replay.
    No new ledger state, historical receipt rewrite or authority is granted.
    """
    from ._day_start_capture import _query_start_scopes_v2, _COVERAGE_OK_V2
    if raw_rows is None: raw_rows=sql.execute('SELECT * FROM request_attempts')[0]
    by_execution={}
    for row in raw_rows:
        if len(row)==13 and row[12] is not None and parse_identifier(row[0]).account_code.startswith('NV'):
            by_execution.setdefault(row[0],[]).append(row)
    if not by_execution: return {}
    coverage={row[1]:row for row in sql.execute('SELECT * FROM order_coverage')[0]}
    starts={}; applied=set(); pending={}
    for work,text in sql.execute("""SELECT r.work_code,r.plan_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.state='APPLIED'
        AND a.reason IN ('PAUSE','FINISH_QUERY_CYCLE','HANDOFF_QUERY_SCOPE') ORDER BY a.audit_id""")[0]:
        p=parse_identifier(work); account=p.account_code
        if not account.startswith('NV') or p.work_kind.value!='Q': continue
        plan=json.loads(text); action=plan['action']; args=plan['args']
        if action=='PAUSE':
            execution=args['execution']
            if execution in applied or execution not in by_execution: continue
            if account not in starts: starts[account]=_query_start_scopes_v2(sql,account)
            keys=_naver_list_discoveries(reader,execution,starts[account].get(execution),by_execution[execution])
            if keys: pending.setdefault(work,set()).update(keys)
        elif action=='FINISH_QUERY_CYCLE':
            execution=args['execution']; applied.add(execution)
            required=set().union(*(ids for w,ids in pending.items() if parse_identifier(w).account_code==account))
            if not required: continue
            capture=args.get('capture_v3')
            if capture is None or not required<=set(capture['known_items']):
                raise ValueError('CHANNEL_DISCOVERY_SCOPE_UNCONFIRMED')
            row=coverage[execution]; detail=json.loads(row[7])
            positive={k for k,v in detail['outcomes'].items() if v in _COVERAGE_OK_V2}
            if not required<=set(detail['expected']) or not (required-positive)<=set(detail['unresolved_items']):
                raise ValueError('CHANNEL_DISCOVERY_SCOPE_UNCONFIRMED')
            for w in tuple(pending):
                if parse_identifier(w).account_code==account:
                    pending[w].difference_update(positive)
                    if not pending[w]: del pending[w]
        elif pending.get(work):
            raise ValueError('CHANNEL_DISCOVERY_HANDOFF_UNCONFIRMED')
    return {w:tuple(sorted(ids)) for w,ids in pending.items()}


def _coupang_discoveries(reader, execution, declaration, rows):
    """Recover real CP identities from a verified stored response prefix.

    An absent response is represented only as an incomplete in-memory reader
    result. It is never a stored attempt or an applied scope. Reuse the existing
    dynamic planner to validate suffix requests; don't infer a new receipt ID.
    """
    import hashlib
    from ._channel_acquisition import (_read_partition, _pieces, _cp_next_details,
        _CP_DYNAMIC_POLICY, _CP_RECOVERY_DYNAMIC_POLICY, read_scope, _valid_dynamic)
    from ._day_start_capture import _decode_query_scope_v2, _scope_from_payload_v2, _CapturePartitionV2
    from .channel_reads import CoupangReads, KST
    from .channel_observations import inventory
    parts = parse_identifier(execution)
    account = parts.account_code
    if not account.startswith('CP'): return (), ()
    recorded = {}; vendors = set()
    for row in rows:
        if row[0] != execution or len(row) != 13 or row[12] is None: continue
        meta, request, _ = _decode(row[12])
        if row[6] != 'STORED' or row[9] != 'ORIGINAL':
            raise ValueError('CHANNEL_DISCOVERY_RAW_UNCONFIRMED')
        body, _ = reader._read(row[10])
        if len(body) != row[8] or hashlib.sha256(body).hexdigest() != row[7]:
            raise ValueError('CHANNEL_DISCOVERY_RAW_UNCONFIRMED')
        pair = verify_provenance(row[12], execution, declaration, row[1], row[2], body)
        if pair[1].received_at.astimezone(KST).date() != parts.work_date:
            raise ValueError('CHANNEL_DISCOVERY_RAW_UNCONFIRMED')
        vendor = re.fullmatch(re.escape(CP_BASE)+r'/v[56]/vendors/([A-Za-z0-9]{1,64})/.*', request.url)
        if not vendor: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        vendors.add(vendor[1]); records = recorded.setdefault(meta['partition_id'], {})
        if meta['index'] in records: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        records[meta['index']] = pair
    if not recorded: return (), ()
    if len(vendors) != 1: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
    vendor = next(iter(vendors))
    _decode_query_scope_v2(declaration, account)
    plan = [_CapturePartitionV2(p['partition_id'], _scope_from_payload_v2(p['scope']), p['boundary_conversion'])
            for p in declaration['request_plan']]
    cutoff = datetime.fromisoformat(declaration['query_cutoff']) if 'query_cutoff' in declaration else None
    bound = cutoff if cutoff is not None else min(_aware(r.received_at) for records in recorded.values() for _, r in records.values())
    results = []; index_part = 0
    while index_part < len(plan):
        part = plan[index_part]; index_part += 1
        records = recorded.pop(part.partition_id, {})
        if _pieces(part.scope, bound) != (part.scope,) or set(records) != set(range(len(records))):
            raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        index = 0
        def replay(request):
            nonlocal index
            if index == len(records): raise TransportError('STORED_PREFIX_ENDED')
            req, response = records[index]; index += 1
            if request != req or cutoff is not None and _aware(response.received_at) < _aware(cutoff):
                raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
            return response
        result = _read_partition(CoupangReads(account, vendor, replay), part.scope)
        if index != len(records): raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
        results.append((part.partition_id, result))
        if index_part == len(plan) and recorded:
            dynamic = declaration.get('dynamic_detail_policy')
            if (dynamic not in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY) or
                    not _valid_dynamic(dynamic, declaration.get('normalization_policy'), account, plan)):
                raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
            extra = _cp_next_details(account, tuple(plan), tuple(results), known_items=tuple(declaration['expected_items']) if dynamic == _CP_RECOVERY_DYNAMIC_POLICY else ())
            if not extra: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
            plan.extend(extra)
    if recorded: raise ValueError('CHANNEL_DISCOVERY_PREFIX_MISMATCH')
    inv = inventory(account, tuple(results)); scopes = {p.partition_id:p.scope for p in plan}
    items = set(); ships = set(); orders = set(); claims = {}
    # A full valid sheet has concrete item identities. Its item obligations
    # can be discharged by current eligible ordinary observations; don't
    # invent an exact DETAIL request obligation for such a discovery.
    sheet_items = {}
    for source in inv.sources:
        if source.kind == 'CP_LINE_SEQUENCE' and source.item_key is not None:
            sheet_items.setdefault((source.partition,source.attempt_index,source.path[:-2]),[]).append(source.item_key)
    for source in inv.sources:
        scope = scopes[source.partition]
        if scope.stream.startswith('CP_CLAIM_'):
            group = claims.setdefault((source.partition, source.attempt_index, source.path[:2]), [set(), set()])
            if source.kind == 'CP_ORDER': group[0].add(source.external_id)
            if source.kind == 'CP_SHIPMENT': group[1].add(source.external_id)
            continue
        # A wrong returned detail is not an authorized discovery. The original
        # requested target remains a declaration/planner obligation.
        if scope.stream == 'CP_ORDER_DETAIL' and source.order_key not in scope.requested_ids: continue
        if scope.stream == 'CP_SHIPMENT_DETAIL' and source.delivery_key not in scope.requested_ids: continue
        if source.kind == 'CP_SHIPMENT':
            keys=sheet_items.get((source.partition,source.attempt_index,source.path),())
            if (not keys or len(set(keys))!=len(keys) or source.delivery_key is None or
                    source.delivery_key in inv.untrusted_deliveries or set(keys)&set(inv.untrusted_items)):
                ships.add(source.external_id)
        if source.kind == 'CP_ORDER' and source.delivery_key is None: orders.add(source.external_id)
        if source.item_key is not None: items.add(source.item_key)
    for (pid, _, _), (parents, deliveries) in claims.items():
        ships.update(deliveries)
        if not deliveries or pid in inv.incomplete_partitions: orders.update(parents)
    # Keep actual discovered identities even if the current API list is empty.
    # Claims and incomplete identity sheets require exact typed scope. Complete
    # sheets retain actual item obligations; no scope-equivalence shortcut.
    required = tuple(read_scope(account, 'CP_ORDER_DETAIL', ids=(k,)) for k in sorted(orders)) + tuple(
        read_scope(account, 'CP_SHIPMENT_DETAIL', ids=(k,)) for k in sorted(ships))
    return tuple(sorted(items)), required


def _require_coupang_discoveries(capture, account, pending):
    from ._day_start_capture import _remaining_capture_scopes_v2
    from ._channel_capture_v3 import CaptureV3
    obligations = [v for w, v in pending.items() if parse_identifier(w).account_code == account]
    required = set().union(*(set(items) for items, _ in obligations))
    scopes = tuple(s for _, ss in obligations for s in ss)
    if (required or scopes) and (type(capture) is not CaptureV3 or
            not required <= set(capture.known_items) or
            _remaining_capture_scopes_v2(scopes, (), tuple(p.scope for p in capture.request_plan))):
        raise ValueError('CHANNEL_DISCOVERY_SCOPE_UNCONFIRMED')


def pending_coupang_discoveries(sql, reader, *, raw_rows=None):
    """Same existing PAUSE/FINISH/HANDOFF chronology as NV, plus CP scopes."""
    from ._day_start_capture import (_query_start_scopes_v2, _COVERAGE_OK_V2,
        _scope_from_payload_v2, _remaining_capture_scopes_v2)
    from ._channel_capture_v3 import decode_capture_v3
    if raw_rows is None: raw_rows = sql.execute('SELECT * FROM request_attempts')[0]
    by_execution = {}
    for row in raw_rows:
        if len(row) == 13 and row[12] is not None and parse_identifier(row[0]).account_code.startswith('CP'):
            by_execution.setdefault(row[0], []).append(row)
    if not by_execution: return {}
    coverage = {row[1]: row for row in sql.execute('SELECT * FROM order_coverage')[0]}
    starts = {}; applied = set(); pending = {}
    for work, text in sql.execute("""SELECT r.work_code,r.plan_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.state='APPLIED'
        AND a.reason IN ('PAUSE','FINISH_QUERY_CYCLE','HANDOFF_QUERY_SCOPE') ORDER BY a.audit_id""")[0]:
        p = parse_identifier(work); account = p.account_code
        if not account.startswith('CP') or p.work_kind.value != 'Q': continue
        plan = json.loads(text); action = plan['action']; args = plan['args']
        if action == 'PAUSE':
            execution = args['execution']
            if execution in applied or execution not in by_execution: continue
            if account not in starts: starts[account] = _query_start_scopes_v2(sql, account)
            items, scopes = _coupang_discoveries(reader, execution, starts[account].get(execution), by_execution[execution])
            if items or scopes:
                old_items, old_scopes = pending.get(work, ((), ()))
                pending[work] = (tuple(sorted(set(old_items)|set(items))), tuple(dict.fromkeys(old_scopes+scopes)))
        elif action == 'FINISH_QUERY_CYCLE':
            execution = args['execution']; applied.add(execution)
            if not any(parse_identifier(w).account_code == account for w in pending): continue
            capture = decode_capture_v3(_canonical(args['capture_v3']), args['capture_sha256']) if 'capture_v3' in args else None
            _require_coupang_discoveries(capture, account, pending)
            detail = json.loads(coverage[execution][7]); selected = set(detail['selected_partition_ids'])
            complete = tuple(_scope_from_payload_v2(r['actual_scope']) for r in detail['partition_results']
                             if r['partition_id'] in selected and r['state'] == 'SUCCESS')
            outstanding = tuple(_scope_from_payload_v2(r) for r in detail['outstanding_ranges'])
            positive = {k for k, v in detail['outcomes'].items() if v in _COVERAGE_OK_V2}
            for w in tuple(pending):
                if parse_identifier(w).account_code != account: continue
                items, scopes = pending[w]
                missing = set(items)-positive
                remaining = _remaining_capture_scopes_v2(scopes, (), complete)
                if (not set(items) <= set(detail['expected']) or not missing <= set(detail['unresolved_items']) or
                        _remaining_capture_scopes_v2(remaining, (), outstanding)):
                    raise ValueError('CHANNEL_DISCOVERY_SCOPE_UNCONFIRMED')
                if missing or remaining: pending[w] = (tuple(sorted(missing)), remaining)
                else: del pending[w]
        elif pending.get(work):
            raise ValueError('CHANNEL_DISCOVERY_HANDOFF_UNCONFIRMED')
    return pending
