"""R2 predeclared managed Q read boundary (isolated Pair only).

Reuses existing readers, Q lifecycle and artifact owner. Opt-in apply uses
the raw-backed Capture v3 contract; default preserves the D3 development path.
Only supported scope encodings are translated. Never guess legacy equivalence.
"""
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
import json

from .channel_reads import (CP_STATES, CoupangReads, NaverReads, Request, Response,
                            ReadResult, TransportError, _id, _aware, _iso, KST)
from ._day_start_capture import (_CaptureScopeV2, _CapturePartitionV2,
    _partition_payload_v2, _remaining_capture_scopes_v2)
from .identifiers import WorkKind, parse_identifier, IdentifierKind
from .operation_store import _canonical, _digest
from .raw_store import ContentDisposition, ResponsePurpose
from ._db_boundary import BoundaryError

# A new namespace distinguishes predeclared real-reader scopes from historical
# synthetic Coverage. Neither the legacy decoder nor a v2 root may discharge it.
BASIS_PREFIX = 'CHANNEL_READ_V3:'
_CONVERSION = 'CHANNEL_READ_V3_DECLARATION'
_NV_ORDINARY_POLICY = 'NV_ORDINARY_R1'
_NV_CANCEL_POLICY = 'NV_CONFIRMED_CANCEL_R1'
_NV_POST_CONFIRM_POLICY = 'NV_CONFIRMED_CANCEL_R2'
_NV_EXTERNAL_POLICY = 'NV_ORDINARY_EXTERNAL_R1'
# R2 evidence candidate only; not selected by the default managed collector.
_NV_CLAIM_STAGE_POLICY = 'NV_CLAIM_STAGE_R2'
# Versioned Coverage context candidate. Do not reinterpret existing evidence-only roots.
_NV_CLAIM_CONTEXT_POLICY = 'NV_CLAIM_STAGE_R2_CONTEXT'
# Follow-up candidate: preserve the previous context's immutable replay rules.
_NV_CLAIM_COMPLETION_POLICY = 'NV_CLAIM_STAGE_R2_CONTEXT_RECONFIRM'
# Release-stage R07 extends only the new contract; previous replay is immutable.
_NV_CLAIM_RELEASE_POLICY = 'NV_CLAIM_STAGE_R2_CONTEXT_RELEASE'
_NV_CLAIM_HISTORY_POLICY = 'NV_CLAIM_STAGE_R2_CONTEXT_RAW_HISTORY'
# Current Schema 7 collector selection; immutable replay policy IDs above stay unchanged.
_NV_DISPATCH_POLICY = "NV_CLAIM_STAGE_R2_CONTEXT_DISPATCH"
_NV_HISTORY_POLICIES = (_NV_CLAIM_HISTORY_POLICY, _NV_DISPATCH_POLICY)
_NV_SCHEMA7_DEFAULT_POLICY = _NV_DISPATCH_POLICY
_NV_RELEASE_POLICIES = (_NV_CLAIM_RELEASE_POLICY, *_NV_HISTORY_POLICIES)
_NV_RECONFIRM_POLICIES = (_NV_CLAIM_COMPLETION_POLICY, *_NV_RELEASE_POLICIES)
_NV_CLAIM_STAGE_POLICIES = (_NV_CLAIM_STAGE_POLICY, _NV_CLAIM_CONTEXT_POLICY, *_NV_RECONFIRM_POLICIES)
_NV_POST_CONFIRM_POLICIES = (_NV_POST_CONFIRM_POLICY, _NV_EXTERNAL_POLICY, *_NV_CLAIM_STAGE_POLICIES)
_NV_CANCEL_POLICIES = (_NV_CANCEL_POLICY, *_NV_POST_CONFIRM_POLICIES)
_NV_POLICIES = (_NV_ORDINARY_POLICY, *_NV_CANCEL_POLICIES)
_NV_DYNAMIC_POLICY = 'NV_CHANGED_DETAILS_R1'
_CP_DYNAMIC_POLICY = 'CP_NEEDED_DETAILS_R1'
_NV_RECOVERY_DYNAMIC_POLICY = 'NV_KNOWN_DETAILS_R2'
_CP_RECOVERY_DYNAMIC_POLICY = 'CP_KNOWN_DETAILS_R2'
_CP_CANCEL_POLICY = 'CP_CONFIRMED_CANCEL_R1'
_CP_CANCEL_HISTORY_POLICY = 'CP_CONFIRMED_CANCEL_R2'
_CP_EXTERNAL_POLICY = 'CP_ORDINARY_EXTERNAL_R1'
_CP_HISTORY_POLICIES = (_CP_CANCEL_HISTORY_POLICY, _CP_EXTERNAL_POLICY)
_CP_CANCEL_POLICIES = (_CP_CANCEL_POLICY, *_CP_HISTORY_POLICIES)

def _valid_normalization(policy, account):
    return ((policy in _NV_POLICIES and account.startswith('NV'))
            or (policy in _CP_CANCEL_POLICIES and account.startswith('CP')))


def _valid_dynamic(policy, normalization, account, plan):
    if policy in (_NV_DYNAMIC_POLICY,_NV_RECOVERY_DYNAMIC_POLICY):
        streams=('NV_CHANGED',) if policy==_NV_DYNAMIC_POLICY else ('NV_CHANGED','NV_CONDITIONAL')
        if normalization in _NV_RECONFIRM_POLICIES: streams=('NV_CHANGED','NV_CONDITIONAL','NV_DETAILS')
        return normalization in _NV_POLICIES and account.startswith('NV') and any(p.scope.stream in streams for p in plan)
    if policy in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY):
        return normalization in (None, *_CP_CANCEL_POLICIES) and account.startswith('CP') and any(p.scope.stream.startswith(('CP_LIST_', 'CP_CLAIM_')) or p.scope.stream=='CP_ORDER_DETAIL' for p in plan)
    return False



def _spec(stream):
    if stream in ('CP_LIST_'+s for s in CP_STATES):
        return ('CP_ORDER_LIST','CREATED_KST_DAY','SET',(stream[8:],),'ALL')
    if stream == 'CP_CLAIM_CANCEL':
        return ('CP_CLAIM_LIST','CANCEL_CREATED_KST_DAY','ALL',(),'ALL')
    if stream in ('CP_CLAIM_RETURN_'+s for s in ('RU','UC','CC','PR')):
        return ('CP_CLAIM_LIST','RETURN_CREATED_KST_DAY','SET',(stream.rsplit('_',1)[1],),'ALL')
    if stream == 'CP_ORDER_DETAIL': return ('CP_ORDER_DETAIL','ORDER_ID','ALL',(),'SET')
    if stream == 'CP_SHIPMENT_DETAIL': return ('CP_SHIPMENT_DETAIL','SHIPMENT_ID','ALL',(),'SET')
    if stream == 'NV_CHANGED': return ('NV_CHANGED','LAST_CHANGED','ALL',(),'ALL')
    if stream == 'NV_CONDITIONAL': return ('NV_CONDITIONAL','PAYED_DATETIME','ALL',(),'ALL')
    if stream == 'NV_DETAILS': return ('NV_DETAILS','PRODUCT_ORDER_ID_NO_QUANTITY_COMPAT','ALL',(),'SET')
    raise ValueError('CHANNEL_SCOPE_UNSUPPORTED')


def read_scope(account, stream, *, lower=None, upper=None, ids=()):
    endpoint,basis,status_mode,states,id_mode = _spec(stream)
    if account[:2] != stream[:2]: raise ValueError('CHANNEL_SCOPE_ACCOUNT')
    if type(ids) is not tuple: raise ValueError('CHANNEL_SCOPE_IDS')
    if id_mode == 'SET':
        if lower is not None or upper is not None or not ids: raise ValueError('CHANNEL_SCOPE_IDS')
        for key in ids: _id(key,naver=stream.startswith('NV_'))
    elif ids or lower is None or upper is None:
        raise ValueError('CHANNEL_SCOPE_BOUNDS')
    return _CaptureScopeV2(account,stream,endpoint,BASIS_PREFIX+basis,
            lower,upper,status_mode,states,id_mode,tuple(sorted(set(ids))))


def _pieces(scope, cutoff):
    if type(scope) is not _CaptureScopeV2: raise ValueError('CHANNEL_SCOPE_UNSUPPORTED')
    if scope != read_scope(scope.account,scope.stream,lower=scope.lower,
                           upper=scope.upper,ids=scope.requested_ids):
        raise ValueError('CHANNEL_SCOPE_UNSUPPORTED')
    if scope.id_mode == 'SET':
        # One CP native ID per request; NV reader already chunks at 300.
        if scope.stream.startswith('CP_'):
            return tuple(read_scope(scope.account,scope.stream,ids=(i,)) for i in scope.requested_ids)
        return tuple(read_scope(scope.account,scope.stream,ids=scope.requested_ids[i:i+300])
                     for i in range(0,len(scope.requested_ids),300))
    lo,hi=scope.lower,scope.upper
    if scope.stream.startswith('CP_'):
        if any(t.astimezone(KST).time()!=datetime.min.time() for t in (lo,hi)):
            raise ValueError('CHANNEL_SCOPE_DAY_BOUNDARY')
        # Day API has no sub-day cutoff. Today may include newer facts; the
        # fixed request end is the calendar-day boundary, not freshness proof.
        if hi.astimezone(KST).date()>cutoff.astimezone(KST).date()+timedelta(days=1):
            raise ValueError('CHANNEL_SCOPE_FUTURE')
        step=timedelta(days=31)
    else:
        _iso(lo); _iso(hi)
        if hi>cutoff: raise ValueError('CHANNEL_SCOPE_FUTURE')
        step=timedelta(days=1)
    result=[]
    while lo<hi:
        end=min(lo+step,hi)
        result.append(read_scope(scope.account,scope.stream,lower=lo,upper=end))
        lo=end
    return tuple(result)


def _plan(account, scopes, context, cutoff, *, reuse_discoveries=False):
    if type(scopes) is not tuple or not scopes: raise ValueError('CHANNEL_SCOPE_REQUIRED')
    selected=[]; unsupported=[]
    for scope in scopes:
        if type(scope) is not _CaptureScopeV2 or scope.account!=account:
            raise ValueError('CHANNEL_SCOPE_ACCOUNT')
        pieces=_pieces(scope,cutoff)
        for piece in pieces:
            selected.extend(_remaining_capture_scopes_v2((piece,),(),tuple(selected)))
    # Existing exact subtraction, not equivalence inferred from stream alone.
    required=(_remaining_capture_scopes_v2(context.outstanding_scopes,context.unreflected_scopes,())
              if reuse_discoveries else context.required_scopes)
    for old in required:
        if not old.query_basis.startswith(BASIS_PREFIX):
            unsupported.append(old); continue
        for remainder in _remaining_capture_scopes_v2((old,),(),tuple(selected)):
            selected.extend(_pieces(remainder,cutoff))
    unique=tuple(dict.fromkeys(selected))
    return tuple(_CapturePartitionV2(f'R{i:05d}',s,_CONVERSION) for i,s in enumerate(unique,1)),tuple(unsupported)


def _request_key(request):
    # Only opaque digests in existing artifact identity columns; no raw URL,
    # credential, pagination token or customer information in the ledger.
    return 'REQ_'+_digest(_canonical(asdict(request)))[:48].upper()


def _attempt_key_from_digest(partition_id,index,request_key,status,received_at,body_sha256):
    # The same original key commitment for a response or a verified stored row.
    value=dict(partition=partition_id,index=index,request_key=request_key,
               status=status,received_at=received_at,body_sha256=body_sha256)
    return 'TRY_'+_digest(_canonical(value))[:48].upper()


def _attempt_key(partition_id, index, request_key, response):
    import hashlib
    return _attempt_key_from_digest(partition_id,index,request_key,response.status,
                                    response.received_at.isoformat(),hashlib.sha256(response.body).hexdigest())


@dataclass(frozen=True, slots=True)
class StoredAttempt:
    partition_id: str
    index: int
    request_key: str
    attempt_key: str
    attempt_code: str
    raw_ref: str = field(repr=False)
    sha256: str
    byte_count: int


@dataclass(frozen=True, slots=True)
class ManagedRead:
    execution: str
    query_cutoff: datetime
    acquired_at: datetime
    verified_at: datetime
    plan: tuple[_CapturePartitionV2,...] = field(repr=False)
    partitions: tuple[tuple[str,ReadResult],...] = field(repr=False)
    stored: tuple[StoredAttempt,...] = field(repr=False)
    unsupported_prior_scopes: tuple[_CaptureScopeV2,...] = field(repr=False)
    known_items: tuple[str,...] = field(repr=False)
    # Never claim this read is an applied Capture or Coverage success.
    status: str = 'RAW_ACQUIRED_NOT_APPLIED'
    normalization_policy: str | None = None
    dynamic_detail_policy: str | None = None
    prior_claim_evidence: tuple = field(default=(), repr=False)


def _declaration(plan, known_items, *, cutoff=None, normalization_policy=None, dynamic_detail_policy=None):
    value=dict(request_plan=[_partition_payload_v2(p) for p in plan],expected_items=list(known_items))
    if cutoff is not None: value['query_cutoff']=_aware(cutoff).isoformat()
    if normalization_policy is not None:
        if cutoff is None or any(not _valid_normalization(normalization_policy,p.scope.account) for p in plan):
            raise ValueError('CHANNEL_NORMALIZATION_POLICY')
        value['normalization_policy']=normalization_policy
    if dynamic_detail_policy is not None:
        if cutoff is None or not _valid_dynamic(dynamic_detail_policy,normalization_policy,plan[0].scope.account,plan):
            raise ValueError('CHANNEL_DYNAMIC_POLICY')
        value['dynamic_detail_policy']=dynamic_detail_policy
    return value



def _dynamic_details(account, base_plan, base_results, policy, *, known_items=(), normalization=_NV_ORDINARY_POLICY):
    """Deterministic suffix authorized by the immutable initial Q declaration.

    Only actual NV_CHANGED product order IDs with valid parent relationships
    qualify. Already requested IDs are not fetched twice in this acquisition,
    even if the first request failed. A sufficient later ordinary conditional
    fact may satisfy discovery without a detail request. No new ID is guessed.
    """
    if policy is None: return ()
    if policy not in (_NV_DYNAMIC_POLICY,_NV_RECOVERY_DYNAMIC_POLICY) or not account.startswith('NV'):
        raise ValueError('CHANNEL_DYNAMIC_POLICY')
    if tuple(p.partition_id for p in base_plan)!=tuple(pid for pid,_ in base_results):
        raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
    from ._channel_capture_v3 import _raw_facts
    # Existing reader replay and relationship verification, once for this
    # base batch (not once per item). No additional network call here.
    inv,candidates,routes=_raw_facts(account,base_results,normalization)
    markers={}; conditional={}; parents={}
    by_ref={s.ref:s for s in inv.sources if s.item_key is not None}
    for source in inv.sources:
        if source.item_key is not None:
            parents.setdefault(source.item_key,set()).add(source.order_key)
            if source.stream=='NV_CHANGED': markers.setdefault(source.item_key,set()).add(source)
    for c in candidates:
        o=c.observation; src=by_ref[(o.response_ref,o.object_ref)]
        if src.stream=='NV_CONDITIONAL': conditional.setdefault(o.item_key,[]).append((src,c))
    requested={k for p in base_plan if p.scope.stream=='NV_DETAILS' for k in p.scope.requested_ids}
    if policy==_NV_RECOVERY_DYNAMIC_POLICY:
        # All known items are already existing Coverage obligations. Native
        # IDs only; do not derive requests from legacy/synthetic identifiers.
        for key in known_items:
            try: _id(key,naver=True)
            except ValueError: continue
            markers.setdefault(key,set())
    needed=[]
    for key,discoveries in sorted(markers.items()):
        if key in requested: continue
        full=conditional.get(key,())
        sufficient=(key not in inv.untrusted_items and key not in inv.untrusted_deliveries
            and len(parents.get(key,()))==1 and bool(full)
            and len({c.observation.facts for _,c in full})==1
            and any(src.partition not in inv.incomplete_partitions
                    and (c.observation.claim=='NONE' or normalization in _NV_CANCEL_POLICIES and c.observation.claim in ('PARTIAL_COMPLETED','FULL_COMPLETED'))
                    and c.observation.remaining_quantity is not None
                    and (c.observation.claim=='FULL_COMPLETED' or (c.observation.destination_ref is not None and routes.get(key)=='HANJIN'
                        and (c.observation.claim=='NONE' or c.observation.code is not None)))
                    and discoveries<=set(c.dependencies) for src,c in full))
        if not sufficient: needed.append(key)
    return tuple(_CapturePartitionV2(f'R{len(base_plan)+i+1:05d}',
        read_scope(account,'NV_DETAILS',ids=tuple(needed[j:j+300])),_CONVERSION)
        for i,j in enumerate(range(0,len(needed),300)))


def _nv_stage_next_details(account,base,plan,results,policy,*,known_items=(),prior=(),normalization=_NV_CLAIM_COMPLETION_POLICY):
    """Versioned R07 suffix: exact native targets, up to two detail requests.

    Reuse the verified prior coverage prefix and base planner. No additional
    query for complete current+related history, and no transport retry here.
    The same pure function is used for acquisition and stored/raw replay.
    """
    from collections import defaultdict,Counter
    from ._channel_capture_v3 import _raw_facts, _nv_stage_superseded
    from ._claim_stage_context import stage_needs_detail
    from .channel_reads import _time
    if len(plan)!=len(results): raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
    stages={}; inv,candidates,routes=_raw_facts(account,results,normalization,claim_stages=stages)
    asked=Counter(k for p in plan if p.scope.stream=='NV_DETAILS' for k in p.scope.requested_ids)
    need=set()
    if tuple(plan)==tuple(base):
        ordinary=_dynamic_details(account,base,results,policy,known_items=known_items,normalization=normalization)
        need.update(k for p in ordinary for k in p.scope.requested_ids)
    history=defaultdict(list);seen=set()
    for detail in prior:
        for e in detail.get('claim_stage_context',()):
            key=tuple(e['occurrence'])
            if key in seen: continue
            seen.add(key);history[e['evidence']['item_key']].append(e)
    for entries in history.values(): entries.sort(key=lambda e:(e['received_at'],e['occurrence']))
    sources={s.ref:s for s in inv.sources if s.item_key is not None}
    positions={p.partition_id:i for i,p in enumerate(plan)}
    times={(a.partition,a.attempt_index):_time(a.received_at).isoformat() for a in inv.attempts if a.received_at is not None}
    grouped=defaultdict(list)
    for c in candidates:
        o=c.observation;src=sources[(o.response_ref,o.object_ref)]
        grouped[o.item_key].append((src,c))
    dispatch_pending=set()
    if normalization==_NV_DISPATCH_POLICY:
        superseded=_nv_stage_superseded(inv,candidates,[{'partition_id':p.partition_id} for p in plan],stages,
                                       include_released=True,dispatch_check=True)
        dispatch_pending={e['item_key'] for ref,e in stages.items()
                          if e.get('dispatch_conflict') and tuple(json.loads(ref)) not in superseded}
    for key,group in grouped.items():
        if (key in need or asked[key]>=2 or key in inv.untrusted_items or key in inv.untrusted_deliveries or
                len({s.order_key for s,_ in group})!=1): continue
        position=max(positions[s.partition] for s,_ in group)
        latest=[(s,c) for s,c in group if positions[s.partition]==position]
        if len(latest)!=1: continue
        src,c=latest[0]; o=c.observation
        if key in dispatch_pending and src.partition not in inv.incomplete_partitions:
            if not any(p.scope.stream=='NV_DETAILS' and key in p.scope.requested_ids and p.partition_id in inv.incomplete_partitions for p in plan):
                need.add(key)
            continue
        released=(normalization in _NV_RELEASE_POLICIES and o.confirmation=='NO' and
                  any(e['evidence']['place_order_status']=='OK' for e in history[key]))
        if (src.partition in inv.incomplete_partitions or routes.get(key)!='HANJIN' or
            (o.status,o.claim)!=('PAID','PARTIAL_COMPLETED') or (o.confirmation!='YES' and not released) or
            (asked[key] and src.stream!='NV_DETAILS') or
            o.destination_ref is None or o.code is None): continue
        if any(p.scope.stream=='NV_DETAILS' and key in p.scope.requested_ids and p.partition_id in inv.incomplete_partitions for p in plan): continue
        current=dict(occurrence=[account,*src.ref],evidence=stages[_canonical(src.ref)],
                     received_at=times[(src.partition,src.attempt_index)],normalized_claim=o.claim)
        if stage_needs_detail(current,history[key],released=released): need.add(key)
    needed=sorted(need)
    return tuple(_CapturePartitionV2(f'R{len(plan)+i+1:05d}',read_scope(account,'NV_DETAILS',ids=tuple(needed[j:j+300])),_CONVERSION)
        for i,j in enumerate(range(0,len(needed),300)))


def _claim_planner_prior(sql,account,execution):
    """Verified Ledger chronological prefix; never use future Coverage on replay."""
    from .order_workflow import _coverage_order
    rows={r[0]:json.loads(r[1]) for r in sql.execute('SELECT execution,detail_json FROM order_coverage WHERE account=?',(account,))[0]}
    order=_coverage_order(sql,account)
    if len(order)!=len(rows) or set(order)!=set(rows): raise ValueError('CAPTURE_V2_COVERAGE_PREFIX_MISMATCH')
    if execution in order: order=order[:order.index(execution)]
    return tuple(rows[key] for key in order)


def _claim_history_items(account, results, known_items):
    """Related native IDs in the declared base, including discovery-only IDs."""
    from .channel_observations import inventory
    return set(known_items)|{s.item_key for s in inventory(account,tuple(results)).sources if s.item_key is not None}


def _claim_history_prior(sql, reader, account, execution, wanted):
    from ._channel_capture_v3 import related_legacy_claim_evidence
    from ._claim_stage_context import prior_with_raw_evidence
    prior=_claim_planner_prior(sql,account,execution)
    evidence=related_legacy_claim_evidence(sql,reader,account,prior,wanted)
    return prior_with_raw_evidence(prior,evidence),evidence


def _read_claim_history(runtime, account, execution, wanted):
    """Use the existing verified read boundary, no network or new DB."""
    from ._ledger_cross_evidence import _SnapshotArtifacts
    owner=runtime._runtime._store._ledger_owner()
    def materialize(sql,found):
        return _claim_history_prior(sql,_SnapshotArtifacts(owner.inv,sql),account,execution,wanted)
    with owner.store._gate.hold(account):
        with owner.fence.invocation('READ',gate=owner.store._gate,scope=account) as call:
            result=owner._verified_read(materialize,deadline=call)
    owner._check()
    if not result.ok: raise BoundaryError('CHANNEL_RAW_VERIFICATION_UNCONFIRMED')
    return result.value


def _cp_known_ship_items(known_items):
    """Decode only canonical CP item keys already required by Coverage."""
    ships={}
    for key in known_items:
        try:
            parts=json.loads(key)
            if type(parts) is not list or len(parts)!=3 or _canonical(parts)!=key or any(type(x) is not str for x in parts):
                continue
            for part in parts: _id(part)
        except (TypeError,ValueError): continue
        ships.setdefault(parts[1],set()).add(key)
    return ships


def _cp_next_details(account, plan, results, *, known_items=()):
    """Derive a deterministic next wave from verified CP responses.

    First resolve claim parents without a reliable shipment ID. Then obtain
    only missing/incomplete/conflicting shipment facts. Receipt IDs are never
    request targets. A failed declared detail remains a Coverage obligation.
    """
    from ._channel_capture_v3 import _raw_facts
    inv,candidates,routes=_raw_facts(account,results)
    if tuple(p.partition_id for p in plan)!=tuple(pid for pid,_ in results):
        raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
    asked_orders={k for p in plan if p.scope.stream=='CP_ORDER_DETAIL' for k in p.scope.requested_ids}
    asked_ships={k for p in plan if p.scope.stream=='CP_SHIPMENT_DETAIL' for k in p.scope.requested_ids}
    claims={}; parents={}; sheets={}; facts={}
    scopes={p.partition_id:p.scope for p in plan}
    for src in inv.sources:
        if src.delivery_key is not None and src.order_key is not None:
            parents.setdefault(src.delivery_key,set()).add(src.order_key)
        if src.stream.startswith('CP_CLAIM_'):
            group=claims.setdefault((src.partition,src.attempt_index,src.path[:2]),[set(),set()])
            if src.order_key is not None: group[0].add(src.order_key)
            if src.delivery_key is not None: group[1].add(src.delivery_key)
        elif src.kind=='CP_SHIPMENT' and src.delivery_key is not None and src.order_key is not None:
            # A detail returning a different native ID is evidence, not a new
            # discovery authorizing an unrelated query.
            scope=scopes[src.partition]
            if scope.stream=='CP_ORDER_DETAIL' and src.order_key not in scope.requested_ids: continue
            if scope.stream=='CP_SHIPMENT_DETAIL' and src.delivery_key not in scope.requested_ids: continue
            sheets.setdefault(src.delivery_key,set()).add((src.partition,src.attempt_index,src.path))
    by_ref={s.ref:s for s in inv.sources if s.item_key is not None}
    for c in candidates:
        src=by_ref[(c.observation.response_ref,c.observation.object_ref)]
        facts.setdefault((src.delivery_key,src.partition,src.attempt_index,src.path[:-2]),[]).append(c.observation)
    need_orders=set(); claim_ships=set(); claim_orders=set()
    for (pid,_,_), (orders,ships) in claims.items():
        if len(orders)!=1: continue
        order=next(iter(orders))
        if not ships or pid in inv.incomplete_partitions:
            need_orders.add(order); claim_orders.add(order)
        claim_ships.update(ships)
    pending=sorted(need_orders-asked_orders)
    if pending:
        return tuple(_CapturePartitionV2(f'R{len(plan)+i+1:05d}',read_scope(account,'CP_ORDER_DETAIL',ids=(key,)),_CONVERSION) for i,key in enumerate(pending))
    known_by_ship=_cp_known_ship_items(known_items)
    needed=set(claim_ships)|set(known_by_ship).difference(sheets)
    for ship,locations in sheets.items():
        if len(parents.get(ship,()))!=1: continue
        if parents[ship]&claim_orders: needed.add(ship)
        # Sufficient full ordinary response: exact same line set/facts in all
        # occurrences, known destination/carrier. An unrelated page failure alone
        # does not make a valid observed sheet need a redundant call.
        variants=[]; sufficient=True
        for pid,index,path in locations:
            rows=facts.get((ship,pid,index,path),())
            variants.append(frozenset(o.facts for o in rows))
            if (not rows or len({o.item_key for o in rows})!=len(rows)
                or not known_by_ship.get(ship,set())<={o.item_key for o in rows} 
                or ship in inv.untrusted_deliveries or routes.get(ship)!='HANJIN'
                or any(o.item_key in inv.untrusted_items or o.status!='PAID' or o.claim not in ('NONE','PARTIAL_COMPLETED','FULL_COMPLETED')
                    or o.confirmation=='UNKNOWN' or o.remaining_quantity is None or o.code is None or o.destination_ref is None for o in rows)):
                sufficient=False
        if not sufficient or len(set(variants))!=1: needed.add(ship)
    pending=sorted(k for k in needed-asked_ships if len(parents.get(k,()))==1 or (k in known_by_ship and not parents.get(k)))
    return tuple(_CapturePartitionV2(f'R{len(plan)+i+1:05d}',read_scope(account,'CP_SHIPMENT_DETAIL',ids=(key,)),_CONVERSION) for i,key in enumerate(pending))


def _declared_base(declared, plan, known_items, cutoff, normalization_policy, dynamic_detail_policy):
    if dynamic_detail_policy is None:
        base=plan
    else:
        if type(declared) is not dict or type(declared.get('request_plan')) is not list:
            raise ValueError('CHANNEL_DECLARATION_MISMATCH')
        base=plan[:len(declared['request_plan'])]
    if not base or _canonical(declared)!=_canonical(_declaration(base,known_items,cutoff=cutoff,
            normalization_policy=normalization_policy,dynamic_detail_policy=dynamic_detail_policy)):
        raise ValueError('CHANNEL_DECLARATION_MISMATCH')
    return base


def _verify_dynamic_plan(account,base,plan,results,policy,*,known_items=(),normalization=_NV_ORDINARY_POLICY,prior=()):
    if normalization in _NV_RECONFIRM_POLICIES and policy in (_NV_DYNAMIC_POLICY,_NV_RECOVERY_DYNAMIC_POLICY):
        prefix=tuple(base)
        while True:
            extra=_nv_stage_next_details(account,base,prefix,tuple(results[:len(prefix)]),policy,known_items=known_items,prior=prior,normalization=normalization)
            if not extra: break
            prefix+=extra
            if prefix!=tuple(plan[:len(prefix)]): raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
        if prefix!=tuple(plan): raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
    elif policy in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY):
        prefix=tuple(base)
        while True:
            extra=_cp_next_details(account,prefix,tuple(results[:len(prefix)]),known_items=known_items if policy==_CP_RECOVERY_DYNAMIC_POLICY else ())
            if not extra: break
            prefix+=extra
            if prefix!=tuple(plan[:len(prefix)]): raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
        if prefix!=tuple(plan): raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')
    elif tuple(plan)!=tuple(base)+_dynamic_details(account,base,tuple(results[:len(base)]),policy,known_items=known_items,normalization=normalization):
        raise ValueError('CHANNEL_DYNAMIC_PLAN_MISMATCH')


def _verify_stored_read(runtime, read, *, vendor_id=None):
    """Revalidate supplied acquisition against verified declaration/raw rows.

    No transport, writes, or authority promotion. Source/attempt metadata is
    still supplied by the caller, not reconstructed from durable Capture v3.
    A mismatched supplied record is not a database integrity fault.
    """
    if type(read) is not ManagedRead or read.status!='RAW_ACQUIRED_NOT_APPLIED':
        raise ValueError('CHANNEL_ACQUISITION_RECORD_REQUIRED')
    execution=parse_identifier(read.execution)
    if execution.kind is not IdentifierKind.EXECUTION or execution.work_kind is not WorkKind.Q:
        raise ValueError('CHANNEL_ACQUISITION_EXECUTION')
    account=execution.account_code
    owner=runtime._runtime._store._ledger_owner()
    if owner is None or not runtime._runtime._store._managed_schema6():
        raise ValueError('SCHEMA6_REQUIRED')
    from ._day_start_capture import _query_start_scopes_v2
    # The existing full verified read includes all actual artifact file bytes,
    # identities and the current ledger/fence, not merely the metadata rows.
    def materialize(sql,found):
        declaration=_query_start_scopes_v2(sql,account).get(read.execution)
        rows=sql.execute('SELECT * FROM request_attempts WHERE execution=?',(read.execution,))[0]
        prior=_claim_planner_prior(sql,account,read.execution) if read.normalization_policy in _NV_RECONFIRM_POLICIES else ()
        if read.normalization_policy in _NV_HISTORY_POLICIES:
            from ._ledger_cross_evidence import _SnapshotArtifacts
            base=_declared_base(declaration,read.plan,read.known_items,read.query_cutoff,read.normalization_policy,read.dynamic_detail_policy)
            prior,derived=_claim_history_prior(sql,_SnapshotArtifacts(owner.inv,sql),account,read.execution,
                _claim_history_items(account,read.partitions[:len(base)],read.known_items))
            if derived!=read.prior_claim_evidence: raise ValueError('CHANNEL_CLAIM_HISTORY_MISMATCH')
        return declaration,rows,prior
    with owner.store._gate.hold(account):
        with owner.fence.invocation('READ',gate=owner.store._gate,scope=account) as call:
            result=owner._verified_read(materialize,deadline=call)
    owner._check()
    if not result.ok: raise BoundaryError('CHANNEL_RAW_VERIFICATION_UNCONFIRMED')
    declared,rows,prior=result.value
    base=_declared_base(declared,read.plan,read.known_items,read.query_cutoff if declared and 'query_cutoff' in declared else None,read.normalization_policy,read.dynamic_detail_policy)
    if (tuple(p.partition_id for p in read.plan)!=tuple(p for p,_ in read.partitions)
            or any(p.scope.account!=account or p.boundary_conversion!=_CONVERSION for p in read.plan)):
        raise ValueError('CHANNEL_DECLARATION_MISMATCH')
    if not (_aware(read.query_cutoff)<=_aware(read.acquired_at)<=_aware(read.verified_at)):
        raise ValueError('CHANNEL_ACQUISITION_TIME')
    if any(t.astimezone(KST).date()!=execution.work_date for t in (read.acquired_at,read.verified_at)):
        raise ValueError('CHANNEL_ACQUISITION_DAY_CHANGED')
    by_key={(r[1],r[2]):r for r in rows}
    expected=[]; last=None
    # Replay exactly the declared scope, using only the supplied recorded
    # requests. Then bind every response to the actual persisted row. No
    # request or response is inferred from a terminal flag or arbitrary ID.
    for part,(_,partition) in zip(read.plan,read.partitions):
        if type(partition) is not ReadResult: raise ValueError('CHANNEL_RESULT_MISMATCH')
        i=0
        def recorded(request):
            nonlocal i,last
            if i>=len(partition.attempts): raise ValueError('CHANNEL_RESULT_MISMATCH')
            attempt=partition.attempts[i]; n=i; i+=1
            if attempt.request!=request: raise ValueError('CHANNEL_RESULT_MISMATCH')
            response=attempt.response
            if response is None:
                if attempt.error!='TRANSPORT_ERROR': raise ValueError('CHANNEL_RESULT_MISMATCH')
                raise TransportError('RECORDED_TRANSPORT_ERROR')
            received=_aware(response.received_at)
            if (last is not None and received<last) or not _aware(read.query_cutoff)<=received<=_aware(read.acquired_at):
                raise ValueError('CHANNEL_ACQUISITION_TIME')
            last=received
            if received.astimezone(KST).date()!=execution.work_date:
                raise ValueError('CHANNEL_ACQUISITION_DAY_CHANGED')
            key=_request_key(request); attempt_key=_attempt_key(part.partition_id,n,key,response)
            row=by_key.pop((key,attempt_key),None)
            if (row is None or row[6]!='STORED' or row[7]!=attempt.digest or row[8]!=len(response.body)
                    or row[9]!='ORIGINAL'):
                raise ValueError('CHANNEL_RAW_LINK_MISMATCH')
            if len(row)==13:
                from ._channel_provenance import verify_provenance,encode_provenance
                if (verify_provenance(row[12],read.execution,declared,key,attempt_key,response.body)!=(request,response) or
                        row[12]!=encode_provenance(declared,part.partition_id,n,request,response)):
                    raise ValueError('CHANNEL_PROVENANCE_MISMATCH')
            expected.append(StoredAttempt(part.partition_id,n,key,attempt_key,row[5],row[10],row[7],row[8]))
            return response
        reader=CoupangReads(account,vendor_id,recorded) if account.startswith('CP') else NaverReads(account,recorded)
        if _read_partition(reader,part.scope)!=partition or i!=len(partition.attempts):
            raise ValueError('CHANNEL_RESULT_MISMATCH')
    _verify_dynamic_plan(account,base,read.plan,read.partitions,read.dynamic_detail_policy,known_items=read.known_items,normalization=read.normalization_policy,prior=prior)
    if by_key or tuple(expected)!=read.stored:
        raise ValueError('CHANNEL_RAW_LINK_MISMATCH')
    return True


def _read_partition(reader, scope):
    stream=scope.stream
    if stream.startswith('CP_') and scope.id_mode=='ALL':
        first=scope.lower.astimezone(KST).date()
        last=scope.upper.astimezone(KST).date()-timedelta(days=1)
        if stream.startswith('CP_LIST_'): return reader.orders(first,last,stream[8:])
        if stream=='CP_CLAIM_CANCEL': return reader.claims(first,last,'CANCEL')
        return reader.claims(first,last,'RETURN',return_status=stream.rsplit('_',1)[1])
    if stream=='CP_ORDER_DETAIL': return reader.order(scope.requested_ids[0])
    if stream=='CP_SHIPMENT_DETAIL': return reader.shipment(scope.requested_ids[0])
    if stream=='NV_CHANGED': return reader.changed(scope.lower,scope.upper)
    if stream=='NV_CONDITIONAL': return reader.conditional(scope.lower,scope.upper)
    if stream=='NV_DETAILS': return reader.details(scope.requested_ids)
    raise ValueError('CHANNEL_SCOPE_UNSUPPORTED')


def _collect(runtime, account, work_date, scopes, transport, *, query_cutoff,
             clock, vendor_id=None, apply=False, nv_ordinary=True, applied_commands=None):
    """Internal integration seam; opt-in raw-backed v3 for isolated Pair.

    Q BEGIN/RESUME precedes any reader call. Successful raw storage uses the
    existing artifact transaction. Expected transport errors remain in reader
    attempts; uncertain storage is propagated and never retried as HTTP.
    When apply is false, acquired work is paused (FAILED Q, not HTTP failure).
    A process interruption leaves the declared running Q for existing recovery.
    """
    if not runtime._runtime._store._managed_schema6(): raise ValueError('SCHEMA6_REQUIRED')
    if not callable(transport) or not callable(clock): raise ValueError('CHANNEL_CALLBACK_REQUIRED')
    cutoff=_aware(query_cutoff)
    start=_aware(clock())
    if type(work_date) is not date or cutoff>start or start.astimezone(KST).date()!=work_date:
        raise ValueError('CHANNEL_ACQUISITION_TIME')
    # Validate reader construction before declaring work or invoking transport.
    if account.startswith('CP'):
        CoupangReads(account,vendor_id,transport)
    elif account.startswith('NV') and vendor_id is None:
        NaverReads(account,transport)
    else: raise ValueError('CHANNEL_SCOPE_ACCOUNT')
    view=runtime._day_start_view(account,capture_context=True,i5_context=True)
    if not view.ok: raise BoundaryError('CHANNEL_QUERY_VIEW_UNCONFIRMED')
    v=view.value; context=v['query_read_context']
    if type(scopes) is not tuple or not scopes: raise ValueError('CHANNEL_SCOPE_REQUIRED')
    if type(nv_ordinary) is not bool: raise ValueError('CHANNEL_NORMALIZATION_POLICY')
    # Only derived discovery scopes are flexible; a previous actual DETAIL
    # declaration or outstanding scope still has to be completed exactly.
    reuse=bool(apply and context.discovery_scopes and any(
        (s.stream in ('NV_CHANGED','NV_CONDITIONAL') if account.startswith('NV') else
         s.stream.startswith(('CP_LIST_','CP_CLAIM_')) or s.stream=='CP_ORDER_DETAIL')
        for s in scopes+context.required_scopes) and (not account.startswith('NV') or nv_ordinary))
    plan,unsupported=_plan(account,scopes,context,cutoff,reuse_discoveries=reuse)
    policy=(_NV_SCHEMA7_DEFAULT_POLICY if runtime._guard.fence.binding.business_schema_version==7 else _NV_ORDINARY_POLICY) if apply and nv_ordinary and account.startswith('NV') else None
    if apply and account.startswith('CP'):
        if runtime._guard.fence.binding.business_schema_version==7:
            policy=_CP_EXTERNAL_POLICY
        elif any(p.scope.stream=='CP_CLAIM_CANCEL' for p in plan):
            policy=_CP_CANCEL_HISTORY_POLICY
    dynamic=_NV_DYNAMIC_POLICY if policy in _NV_POLICIES and any(p.scope.stream=='NV_CHANGED' for p in plan) else None
    if policy in _NV_RECONFIRM_POLICIES: dynamic=_NV_DYNAMIC_POLICY
    if reuse and account.startswith('NV') and _valid_dynamic(_NV_RECOVERY_DYNAMIC_POLICY,policy,account,plan):
        dynamic=_NV_RECOVERY_DYNAMIC_POLICY
    if apply and account.startswith('CP') and _valid_dynamic(_CP_DYNAMIC_POLICY,policy,account,plan):
        dynamic=_CP_RECOVERY_DYNAMIC_POLICY if reuse else _CP_DYNAMIC_POLICY
    if dynamic in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY):
        ordered=tuple(p for p in plan if p.scope.stream not in ('CP_ORDER_DETAIL','CP_SHIPMENT_DETAIL'))+tuple(p for p in plan if p.scope.stream=='CP_ORDER_DETAIL')+tuple(p for p in plan if p.scope.stream=='CP_SHIPMENT_DETAIL')
        plan=tuple(_CapturePartitionV2(f'R{i:05d}',p.scope,p.boundary_conversion) for i,p in enumerate(ordered,1))
    elif dynamic is not None:
        # Known/retry details must follow discovery too; otherwise a later
        # marker would make an already requested ID unnecessarily unresolved.
        ordered=tuple(p for p in plan if p.scope.stream!='NV_DETAILS')+tuple(p for p in plan if p.scope.stream=='NV_DETAILS')
        plan=tuple(_CapturePartitionV2(f'R{i:05d}',p.scope,p.boundary_conversion) for i,p in enumerate(ordered,1))
    declaration=_declaration(plan,context.known_items,cutoff=cutoff if apply else None,normalization_policy=policy,dynamic_detail_policy=dynamic)
    # Reuse the existing running/ownership admission. Never silently append
    # requests to an earlier running Q or overwrite its immutable declaration.
    same=[w for w in v['pending_works'] if w[2]==work_date.isoformat() and w[3]=='Q']
    if len(same)>1 or (same and same[0][6]=='RUNNING'):
        raise BoundaryError('CHANNEL_QUERY_REQUIRES_EXISTING_RECOVERY')
    key='CMD_CR_'+uuid4().hex.upper()
    if same: result=runtime.execute('resume',key,same[0][0],query_scope_v2=declaration)
    else: result=runtime.execute('begin',key,account,work_date,WorkKind.Q,query_scope_v2=declaration)
    if not result.ok: raise BoundaryError('CHANNEL_QUERY_DECLARATION_UNCONFIRMED')
    if applied_commands is not None and not result.existing: applied_commands.append(key)
    execution=result.value['after']['attempts'][-1][0]
    stored=[]; partitions=[]; last=start
    base=plan
    queue=list(base)
    claim_prior=tuple(json.loads(row[7]) for row in v['domain']['order_coverage']) if policy in _NV_RECONFIRM_POLICIES else ()
    prior_claim_evidence=()
    for part in queue:
        index=0
        def record(request):
            nonlocal index,last
            if type(request) is not Request or request.account!=account or request.stream!=part.scope.stream:
                raise BoundaryError('CHANNEL_REQUEST_SCOPE_MISMATCH')
            n=index; index+=1; response=transport(request)
            if type(response) is not Response or type(response.body) is not bytes or type(response.status) is not int:
                raise BoundaryError('CHANNEL_TRANSPORT_RESULT_INVALID')
            received=_aware(response.received_at)
            # Preserve even an HTTP error body, before the reader can parse it.
            req=_request_key(request); attempt=_attempt_key(part.partition_id,n,req,response)
            extra={}
            if runtime._guard.fence.binding.business_schema_version==7:
                from ._channel_provenance import encode_provenance
                extra['provenance']=encode_provenance(declaration,part.partition_id,n,request,response)
            raw=runtime.record_synthetic_response(execution,req,attempt,response.received_at,response.body,
                        ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE,**extra)
            stored.append(StoredAttempt(part.partition_id,n,req,attempt,raw['attempt_code'],raw['ref'],raw['sha256'],raw['byte_count']))
            if received<last: raise BoundaryError('CHANNEL_RECEIVE_CLOCK_REVERSED')
            last=received
            if received.astimezone(KST).date()!=work_date: raise BoundaryError('CHANNEL_ACQUISITION_DAY_CHANGED')
            return response
        reader=CoupangReads(account,vendor_id,record) if account.startswith('CP') else NaverReads(account,record)
        partitions.append((part.partition_id,_read_partition(reader,part.scope)))
        if policy in _NV_HISTORY_POLICIES and len(partitions)==len(base):
            wanted=_claim_history_items(account,partitions,context.known_items)
            # No extra verified read for a new account or unrelated old rows.
            contextual={tuple(e['occurrence']) for d in claim_prior for e in d.get('claim_stage_context',())}
            if any(row[3] in wanted and tuple(row[:3]) not in contextual for row in v['domain']['order_observations']):
                claim_prior,prior_claim_evidence=_read_claim_history(runtime,account,execution,wanted)
        if policy in _NV_RECONFIRM_POLICIES and dynamic in (_NV_DYNAMIC_POLICY,_NV_RECOVERY_DYNAMIC_POLICY) and len(partitions)==len(queue):
            queue.extend(_nv_stage_next_details(account,base,tuple(queue),tuple(partitions),dynamic,known_items=context.known_items,prior=claim_prior,normalization=policy))
        elif dynamic in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY) and len(partitions)==len(queue):
            queue.extend(_cp_next_details(account,tuple(queue),tuple(partitions),known_items=context.known_items if dynamic==_CP_RECOVERY_DYNAMIC_POLICY else ()))
        elif dynamic not in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY) and len(partitions)==len(base):
            queue.extend(_dynamic_details(account,base,tuple(partitions),dynamic,known_items=context.known_items,normalization=policy))
    plan=tuple(queue)
    acquired=_aware(clock())
    if acquired<last or acquired.astimezone(KST).date()!=work_date:
        raise BoundaryError('CHANNEL_ACQUISITION_TIME')
    # Reuse reader replay verification, once per actual partition; no re-fetch.
    from .channel_observations import inventory
    inventory(account,tuple(partitions))
    checked=runtime._day_start_view(account,capture_context=True,i5_context=True)
    if not checked.ok or execution not in {a[0] for a in checked.value['attempts'] if a[3]=='RUNNING'}:
        raise BoundaryError('CHANNEL_QUERY_VERIFICATION_UNCONFIRMED')
    provisional=ManagedRead(execution,cutoff,acquired,acquired,plan,tuple(partitions),tuple(stored),unsupported,context.known_items,normalization_policy=policy,dynamic_detail_policy=dynamic,prior_claim_evidence=prior_claim_evidence)
    _verify_stored_read(runtime,provisional,vendor_id=vendor_id)
    verified=_aware(clock())
    if verified<acquired or verified.astimezone(KST).date()!=work_date:
        raise BoundaryError('CHANNEL_VERIFICATION_TIME')
    read=ManagedRead(execution,cutoff,acquired,verified,plan,tuple(partitions),tuple(stored),unsupported,context.known_items,normalization_policy=policy,dynamic_detail_policy=dynamic,prior_claim_evidence=prior_claim_evidence)
    if apply:
        from ._channel_capture_v3 import build_capture
        current=runtime._day_start_view(account,capture_context=True,i5_context=True)
        if not current.ok: raise BoundaryError('CHANNEL_QUERY_VERIFICATION_UNCONFIRMED')
        capture=build_capture(read,vendor_id,current.value['domain'])
        batch=capture.batch_for(tuple(p.partition_id for p in plan),current.value['query_read_context'].checkpoint)
        key='CMD_CR_'+uuid4().hex.upper()
        result=runtime.execute('finish_query_cycle',key,execution,'EVIDENCE_CHANNEL_READ_V3',len(batch['observations']),
            batch=batch,capture_v3=json.loads(capture.canonical),capture_sha256=capture.sha256,groups=capture.groups)
        if applied_commands is not None and result.ok and not result.existing: applied_commands.append(key)
        return result
    # No fake applied capture. Use existing Q failure lifecycle until the v3
    # application contract is implemented, leaving obligations and raw intact.
    paused=runtime.execute('pause','CMD_CR_'+uuid4().hex.upper(),execution,'EVIDENCE_RAW_UNAPPLIED',failed=True)
    if not paused.ok: raise BoundaryError('CHANNEL_QUERY_PAUSE_UNCONFIRMED')
    return read


@dataclass(frozen=True, slots=True)
class _ManagedChannelProvider:
    """Private Day Start input; predeclared scopes, no independent engine."""
    scopes: tuple
    transport: object = field(repr=False)
    clock: object = field(repr=False)
    vendor_id: str | None = None

    def __call__(self,*args,**kwargs):
        raise ValueError('MANAGED_CHANNEL_PROVIDER_REQUIRES_PREDECLARED_Q')
