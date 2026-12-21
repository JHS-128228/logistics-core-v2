"""B3-5C1: pure, in-memory D-01 acquisition candidate.

No STORED artifact assertion, coverage SUCCESS, DB write or managed replay.
Reader results are from the trusted in-process reader, not an external wire
format. Explicit verified semantic versions and dependency refs are inputs from
future reconciliation; arrival order is never an ordering proof.
"""
from dataclasses import dataclass, asdict, replace
from datetime import date, datetime
import json

from .channel_reads import (ReadResult, CoupangReads, NaverReads, CP_BASE, TransportError,
                            _id, _aware, _time, _unique_object, _reject_constant)
from .operation_store import _canonical, _digest
from .order_resolution import Observation, _validate_observation
from .product_master import _int, _text
from .identifiers import parse_identifier, IdentifierKind

_FIELDS = {'CP_ORDER':'orderId','CP_SHIPMENT':'shipmentBoxId',
           'CP_LINE_SEQUENCE':'sequenceNo','CP_CLAIM_RECEIPT':'receiptId',
           'NV_ORDER':'orderId','NV_PRODUCT_ORDER':'productOrderId'}

@dataclass(frozen=True, slots=True)
class SourceLink:
    partition: str
    attempt_index: int
    digest: str
    stream: str
    path: tuple
    kind: str
    external_id: str
    order_key: str | None
    delivery_key: str | None
    item_key: str | None

    @property
    def ref(self):
        # Local reference to actual attempt and object location, NOT an artifact ID.
        return (_canonical([self.partition,self.attempt_index,self.digest]),
                _canonical(self.path))

@dataclass(frozen=True, slots=True)
class AttemptLink:
    partition: str
    attempt_index: int
    stream: str
    digest: str | None
    received_at: str | None
    status: int | None
    error: str | None
    method: str
    request_digest: str
    requested_ids: tuple[str,...]

@dataclass(frozen=True, slots=True)
class PartitionLink:
    partition: str
    terminal: bool
    issues: tuple[str,...]
    missing_ids: tuple[str,...]
    unexpected_ids: tuple[str,...]

@dataclass(frozen=True, slots=True)
class Inventory:
    account: str
    attempts: tuple[AttemptLink,...]
    partitions: tuple[PartitionLink,...]
    sources: tuple[SourceLink,...]
    incomplete_partitions: tuple[str,...]
    untrusted_items: tuple[str,...]
    untrusted_deliveries: tuple[str,...]


def _at(obj,path):
    for part in path:
        if type(part) is int and part >= 0 and type(obj) is list:
            obj=obj[part]
        elif type(part) is str and type(obj) is dict:
            obj=obj[part]
        else:
            raise ValueError('D01_INVALID_OBJECT_PATH')
    if type(obj) is not dict:
        raise ValueError('D01_INVALID_OBJECT')
    return obj


def _relation(stream,kind,path,body):
    """Raw namespace relationship, no inference from address/vendor ID."""
    if stream.startswith('CP_CLAIM_'):
        # Claim receipt is NOT a line. Parent order may be known; association
        # to shipment is only from its own returnItems entry.
        row=_at(body,path[:2]); order=_id(row['orderId'])
        ship=_id(_at(body,path)['shipmentBoxId']) if kind=='CP_SHIPMENT' else None
        return order,ship,None
    if stream.startswith('CP_'):
        row=_at(body,path[:-2] if kind=='CP_LINE_SEQUENCE' else path)
        order,ship=_id(row['orderId']),_id(row['shipmentBoxId'])
        item=_canonical([order,ship,_id(_at(body,path)['sequenceNo'])]) if kind=='CP_LINE_SEQUENCE' else None
        return order,ship,item
    if stream=='NV_CHANGED':
        row=_at(body,path); order=_id(row['orderId'],naver=True)
        item=_id(row['productOrderId'],naver=True)
    elif stream in ('NV_CONDITIONAL','NV_DETAILS'):
        row=_at(body,path[:-1]); order=_id(row['order']['orderId'],naver=True)
        item=_id(row['productOrder']['productOrderId'],naver=True)
    else:
        raise ValueError('D01_UNKNOWN_STREAM')
    return order,item,item if kind=='NV_PRODUCT_ORDER' else None


def _verify_returned_sources(result):
    """Replay the existing reader against recorded attempts, without network.

    Pointer validation alone cannot detect a removed valid pointer, false
    terminal or dropped missing ID. Reuse the actual request/response parser
    and compare its full result. This only verifies recorded inputs, not the
    existence of unrecorded requests or durable authority of the bytes.
    """
    if not result.attempts:
        if result != ReadResult((),(),(),True):
            raise ValueError('D01_ATTEMPT_MISMATCH')
        return
    first = result.attempts[0].request
    index = 0
    def recorded(request):
        nonlocal index
        if index >= len(result.attempts):
            raise ValueError('D01_ATTEMPT_MISMATCH')
        attempt = result.attempts[index]; index += 1
        if request != attempt.request:
            raise ValueError('D01_ATTEMPT_MISMATCH')
        if attempt.response is None and attempt.error == 'TRANSPORT_ERROR':
            raise TransportError('RECORDED_TRANSPORT_ERROR')
        # None reproduces an invalid callback result, not a successful response.
        return attempt.response
    try:
        params = dict(first.params); stream = first.stream
        if stream.startswith('CP_'):
            path = first.url.removeprefix(CP_BASE).split('/')
            vendor = path[3]
            reader = CoupangReads(first.account,vendor,recorded,
                max_pages=len(result.attempts),page_size=params.get('maxPerPage',50))
            if stream.startswith('CP_LIST_') or stream.startswith('CP_CLAIM_'):
                lo=date.fromisoformat(params['createdAtFrom'][:10]); hi=date.fromisoformat(params['createdAtTo'][:10])
                if stream.startswith('CP_LIST_'):
                    replay=reader.orders(lo,hi,params['status'])
                else:
                    replay=reader.claims(lo,hi,params['cancelType'],return_status=params.get('status'))
            elif stream=='CP_ORDER_DETAIL': replay=reader.order(path[-2])
            elif stream=='CP_SHIPMENT_DETAIL': replay=reader.shipment(path[-1])
            else: raise ValueError('D01_ATTEMPT_MISMATCH')
        else:
            reader=NaverReads(first.account,recorded,max_pages=min(len(result.attempts),10000),
                page_size=params.get('limitCount',params.get('pageSize',300)))
            if stream=='NV_CHANGED': replay=reader.changed(_time(params['lastChangedFrom']),_time(params['lastChangedTo']))
            elif stream=='NV_CONDITIONAL': replay=reader.conditional(_time(params['from']),_time(params['to']))
            elif stream=='NV_DETAILS': replay=reader.details(tuple(k for a in result.attempts for k in a.request.ids))
            else: raise ValueError('D01_ATTEMPT_MISMATCH')
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,OverflowError):
        raise ValueError('D01_ATTEMPT_MISMATCH') from None
    if index!=len(result.attempts) or replay.attempts!=result.attempts:
        raise ValueError('D01_ATTEMPT_MISMATCH')
    if replay.sources!=result.sources:
        raise ValueError('D01_SOURCE_POINTER_MISMATCH')
    if (replay.missing_ids,replay.unexpected_ids)!=(result.missing_ids,result.unexpected_ids):
        raise ValueError('D01_RETURNED_SCOPE_MISMATCH')
    if (replay.issues,replay.terminal)!=(result.issues,result.terminal):
        raise ValueError('D01_RESULT_METADATA_MISMATCH')


def inventory(account,partitions):
    return _inventory_with_bodies(account,partitions)[0]


def _inventory_with_bodies(account,partitions):
    """Bind all returned typed IDs in their original order, including repeats.

    Invalid identity relationships remain unresolved instead of deleting IDs.
    A malformed source pointer itself is a contract failure, not an API gap.
    """
    if parse_identifier(account).kind is not IdentifierKind.ACCOUNT:
        raise ValueError('D01_ACCOUNT')
    if type(partitions) is not tuple or not partitions:
        raise ValueError('D01_PARTITIONS')
    names=[p for p,_ in partitions]
    if len(set(names))!=len(names): raise ValueError('D01_DUPLICATE_PARTITION')
    attempts=[]; results=[]; sources=[]; incomplete=set(); untrusted=set(); untrusted_deliveries=set(); parsed={}
    for partition,result in partitions:
        _text(partition)
        if type(result) is not ReadResult: raise ValueError('D01_READER_RESULT')
        _verify_returned_sources(result)
        if not result.attempts or not result.collection_complete: incomplete.add(partition)
        results.append(PartitionLink(partition,result.terminal,result.issues,result.missing_ids,result.unexpected_ids))
        bodies={}; digests={}
        for i,a in enumerate(result.attempts):
            if a.request.account!=account or not a.request.stream.startswith(account[:2]+'_'):
                raise ValueError('D01_ACCOUNT_OR_CHANNEL')
            r=a.response; digests[i]=a.digest
            attempts.append(AttemptLink(partition,i,a.request.stream,digests[i],
                _aware(r.received_at).isoformat() if r is not None and a.error!='TIMEZONE_REQUIRED' else None,
                r.status if r is not None else None,a.error,a.request.method,
                _digest(_canonical(asdict(a.request))),a.request.ids))
            if r is not None and a.error is None:
                bodies[i]=json.loads(r.body,object_pairs_hook=_unique_object,parse_constant=_reject_constant)
                parsed[(partition,i)]=bodies[i]
        for s in result.sources:
            try:
                if type(s.attempt_index) is not int or s.attempt_index<0: raise ValueError()
                a=result.attempts[s.attempt_index]; body=bodies[s.attempt_index]
                row=_at(body,s.object_path)
                if (s.kind[:2]!=account[:2] or _id(row[_FIELDS[s.kind]],naver=s.kind.startswith('NV_'))!=s.id):
                    raise ValueError()
            except (KeyError,IndexError,TypeError,ValueError):
                raise ValueError('D01_SOURCE_POINTER_MISMATCH') from None
            try:
                order,delivery,item=_relation(a.request.stream,s.kind,s.object_path,body)
            except (KeyError,IndexError,TypeError,ValueError):
                order=delivery=item=None; incomplete.add(partition)
            if s.kind=='CP_SHIPMENT' and not a.request.stream.startswith('CP_CLAIM_') and delivery is not None:
                # A malformed sibling line must not leave an apparently complete
                # shipping object consisting of only the valid lines.
                rows=row.get('orderItems')
                try:
                    if type(rows) is not list or not rows: raise ValueError()
                    for r in rows: _id(r['sequenceNo'])
                except (KeyError,TypeError,ValueError): untrusted_deliveries.add(delivery)
            # Reject wrong detail IDs locally, without deleting returned IDs.
            if item is not None and (
                (a.request.stream=='NV_DETAILS' and item not in a.request.ids) or
                (a.request.stream=='CP_SHIPMENT_DETAIL' and delivery!=a.request.url.rsplit('/',1)[-1]) or
                (a.request.stream=='CP_ORDER_DETAIL' and order!=a.request.url.split('/')[-2])):
                untrusted.add(item)
            sources.append(SourceLink(partition,s.attempt_index,digests[s.attempt_index],a.request.stream,
                s.object_path,s.kind,s.id,order,delivery,item))
    return Inventory(account,tuple(attempts),tuple(results),tuple(sources),tuple(sorted(incomplete)),tuple(sorted(untrusted)),tuple(sorted(untrusted_deliveries))), parsed


@dataclass(frozen=True, slots=True)
class VerifiedCandidate:
    """An already verified normalized fact, NOT a proof from a transport result.

    version must have been assigned by trusted semantic comparison with history;
    this module does not assign version from receipt time or list position.
    dependencies are actual source links needed for this fact (e.g. claim).
    """
    observation: Observation
    dependencies: tuple[SourceLink,...] = ()


def select_candidates(inv, candidates, *, known_items=(), prefer_complete_dependencies=False, superseded_refs=frozenset(), resolve_claim_dependencies=False):
    """Choose one eligible fact per item; unresolved relations never disappear.

    Pure candidate contract. No claim of authority, coverage, or durability.
    A conflicting equal version, parent or ambiguous claim protects its scope.
    """
    if type(inv) is not Inventory or type(candidates) is not tuple:
        raise ValueError('D01_CANDIDATES')
    if type(known_items) is not tuple: raise ValueError('D01_KNOWN_ITEMS')
    for k in known_items: _text(k)
    # NV detail omissions already carry product-order IDs, not CP shipment
    # or claim IDs. Preserve discovered obligations even without known_items.
    if inv.account.startswith('NV'):
        known_items=tuple(sorted(set(known_items).union(k for p in inv.partitions for k in p.missing_ids)))
    item_sources={}; by_ref={}; by_item={}; blocked=set(inv.untrusted_items); blocked_orders=set(); blocked_deliveries=set(inv.untrusted_deliveries)
    unresolved=[]
    for s in inv.sources:
        if s.item_key is not None:
            if s.ref in by_ref and by_ref[s.ref]!=s: raise ValueError('D01_ITEM_REFERENCE_COLLISION')
            by_ref[s.ref]=s
            item_sources.setdefault(s.item_key,[]).append(s)
    candidate_by_ref={}; all_sources=set(inv.sources)
    for c in candidates:
        if type(c) is not VerifiedCandidate: raise ValueError('D01_CANDIDATE')
        o=c.observation; _validate_observation(o)
        s=by_ref.get((o.response_ref,o.object_ref))
        if o.account!=inv.account or s is None or (s.item_key,s.order_key)!=(o.item_key,o.order_key):
            raise ValueError('D01_OBSERVATION_SOURCE_MISMATCH')
        if s.stream=='NV_CHANGED': raise ValueError('D01_CHANGED_NOT_FULL_FACT')
        if type(c.dependencies) is not tuple or any(d not in all_sources for d in c.dependencies):
            raise ValueError('D01_DEPENDENCY_MISMATCH')
        if any(d.order_key!=o.order_key or (d.delivery_key is not None and d.delivery_key!=s.delivery_key) for d in c.dependencies):
            raise ValueError('D01_DEPENDENCY_SCOPE_MISMATCH')
        previous=candidate_by_ref.setdefault(s.ref,c)
        if previous!=c: raise ValueError('D01_SAME_OCCURRENCE_CONFLICT')
        by_item.setdefault(o.item_key,[]).append(c)
    parents={}
    for s in inv.sources:
        if s.delivery_key is not None and s.order_key is not None:
            parents.setdefault(s.delivery_key,set()).add(s.order_key)
    blocked_deliveries.update(k for k,v in parents.items() if len(v)>1)
    # A repeated sequence in a single shipping object is not a duplicate page.
    for item,links in item_sources.items():
        cp=[(s.partition,s.attempt_index,s.path[:-2]) for s in links if s.kind=='CP_LINE_SEQUENCE']
        if len(cp)!=len(set(cp)): blocked.add(item)
    winners={}
    for item,links in item_sources.items():
        group=by_item.get(item,[])
        # All full facts must be compared or explicitly accounted for upstream.
        full={s.ref for s in links if s.stream!='NV_CHANGED'}
        supplied={(c.observation.response_ref,c.observation.object_ref) for c in group}
        if not group or full!=supplied or len({s.order_key for s in links})!=1:
            blocked.add(item); continue
        group=[c for c in group if (c.observation.response_ref,c.observation.object_ref) not in superseded_refs]
        if not group:
            blocked.add(item); continue
        top=max(c.observation.version for c in group)
        current=[c for c in group if c.observation.version==top]
        if len({c.observation.facts for c in current})!=1:
            blocked.add(item); continue
        # Under the explicitly versioned dynamic policy, choose an equivalent
        # fact that actually covers every discovery marker, if one exists.
        # Historical roots keep their original tie-break; conflicting facts
        # were already excluded above. Never transfer dependencies to a fact.
        if prefer_complete_dependencies:
            markers={s for s in links if s.stream=='NV_CHANGED'}
            eligible=[c for c in current if markers<=set(c.dependencies)]
            if eligible: current=eligible
        if resolve_claim_dependencies:
            # Prefer a current fact carrying its actual verified claim links;
            # never attach another fact's dependencies to the winner.
            claim_links={d for c in current for d in c.dependencies if d.stream.startswith('CP_CLAIM_')}
            eligible=[c for c in current if claim_links and claim_links<=set(c.dependencies)]
            if eligible: current=eligible
        # Stable choice among semantically identical facts, independent of arrival.
        winner=min(current,key=lambda c:(c.observation.response_ref,c.observation.object_ref,_canonical([asdict(d) for d in c.dependencies])))
        if any(s.stream=='NV_CHANGED' and s not in winner.dependencies for s in links):
            blocked.add(item); continue
        winners[item]=winner
    # Raw claim IDs remain typed; an unaccounted claim protects the known order
    # or known delivery. No receipt is converted into an item occurrence.
    claim_shipments={}
    claim_groups={}
    for s in inv.sources:
        if s.stream.startswith('CP_CLAIM_'):
            claim_groups.setdefault((s.partition,s.attempt_index,s.path[:2]),set()).add(s)
    proven={d for c in winners.values() for d in c.dependencies} if resolve_claim_dependencies else set()
    resolved={s for links in claim_groups.values() if links<=proven for s in links}
    for s in inv.sources:
        if s.stream.startswith('CP_CLAIM_') and s.kind=='CP_SHIPMENT' and s.delivery_key is not None:
            claim_shipments.setdefault((s.partition,s.attempt_index,s.path[:2]),set()).add(s.delivery_key)
    for s in inv.sources:
        if s in resolved: continue
        if s.stream.startswith('CP_CLAIM_') or s.item_key is None and s.order_key is None:
            # Claim reconciliation must be explicit in a selected fact's dependencies.
            # A single line cannot discharge an order-wide claim. For now all
            # claim scope remains unresolved (actual relation contract pending).
            unresolved.append(s)
            if s.delivery_key is not None: blocked_deliveries.add(s.delivery_key)
            elif s.order_key is not None:
                ships=claim_shipments.get((s.partition,s.attempt_index,s.path[:2]))
                if ships and s.partition not in inv.incomplete_partitions:
                    blocked_deliveries.update(ships)
                else: blocked_orders.add(s.order_key)
    if any(s.order_key is None and s.delivery_key is None for s in unresolved):
        blocked.update(item_sources)
    # Missing/conflicting line blocks its delivery, not every delivery in root.
    for item in blocked:
        blocked_deliveries.update(s.delivery_key for s in item_sources.get(item,()) if s.delivery_key is not None)
    for item,links in item_sources.items():
        if any(s.order_key in blocked_orders or s.delivery_key in blocked_deliveries for s in links): blocked.add(item)
    for item in blocked: winners.pop(item,None)
    missing=set(known_items).union(item_sources)-winners.keys()
    return Selection(inv,tuple(sorted(set(known_items).union(item_sources))),
        tuple(winners[k] for k in sorted(winners)),tuple(sorted(missing)),tuple(unresolved),
        tuple(sorted(candidate_by_ref.values(),key=lambda c:c.observation.occurrence)),tuple(sorted(set(known_items))))


@dataclass(frozen=True, slots=True)
class Selection:
    inventory: Inventory
    expected_items: tuple[str,...]
    winners: tuple[VerifiedCandidate,...]
    unresolved_items: tuple[str,...]
    unresolved_sources: tuple[SourceLink,...]
    compared: tuple[VerifiedCandidate,...]
    known_items: tuple[str,...]

    @property
    def canonical(self):
        # Explicit candidate marker prevents legacy v2 decoder accepting it.
        return _canonical(dict(acquisition_contract=3,stage='IN_MEMORY_CANDIDATE',
            inventory=asdict(self.inventory),known_items=self.known_items,expected_items=self.expected_items,
            compared=[asdict(c) for c in self.compared],winners=[asdict(c) for c in self.winners],unresolved_items=self.unresolved_items,
            unresolved_sources=[asdict(s) for s in self.unresolved_sources]))

    @property
    def sha256(self): return _digest(self.canonical)

    def candidate_batch(self,selected_partitions):
        """No earlier applied receipt claim; D-03 must bind real history.

        Missing decisive/dependency partition cannot fall back to older facts.
        Same delivery is atomic within this candidate subset.
        """
        selected=set(selected_partitions)
        if not selected or not selected<={a.partition for a in self.inventory.attempts}:
            raise ValueError('D01_SELECTION')
        refs={(s.ref):s for s in self.inventory.sources if s.item_key is not None}
        available=[]; blocked=set()
        for c in self.winners:
            o=c.observation; s=refs[(o.response_ref,o.object_ref)]
            if s.partition in selected and all(d.partition in selected for d in c.dependencies):
                available.append(c)
            else: blocked.add(s.delivery_key)
        observations=tuple(c.observation for c in available if refs[(c.observation.response_ref,c.observation.object_ref)].delivery_key not in blocked)
        return tuple(sorted(observations,key=lambda o:o.occurrence)),tuple(sorted(set(self.expected_items)-{o.item_key for o in observations}))


class OrdinaryProjection:
    """One acquisition-local reader replay and parsed-body snapshot.

    Construct only from the original reader results, never from caller-supplied
    inventory or parsed JSON. No process cache, DB, or durable authority. A new
    acquisition always constructs a new projection and revalidates all results.
    """
    def __init__(self, account, partitions):
        self.inventory, self._bodies = _inventory_with_bodies(account, partitions)
        self._sources = frozenset(self.inventory.sources)

    def project(self, source, *, version, destination_ref, claim_clear=False):
        if type(source) is not SourceLink or source.item_key is None or source.stream=='NV_CHANGED':
            raise ValueError('D01_FULL_FACT_REQUIRED')
        if source not in self._sources:
            raise ValueError('D01_SOURCE_POINTER_MISMATCH')
        body = self._bodies[(source.partition,source.attempt_index)]
        return _project_ordinary_verified(self.inventory.account, source, body,
            version=version, destination_ref=destination_ref, claim_clear=claim_clear)


def project_ordinary(source, result, *, version, destination_ref, claim_clear=False):
    """Compatibility single-source entry; batch callers use OrdinaryProjection."""
    if type(source) is not SourceLink or source.item_key is None or source.stream=='NV_CHANGED':
        raise ValueError('D01_FULL_FACT_REQUIRED')
    a=result.attempts[source.attempt_index]
    if a.digest!=source.digest or a.request.stream!=source.stream or a.error is not None:
        raise ValueError('D01_SOURCE_POINTER_MISMATCH')
    return OrdinaryProjection(a.request.account,((source.partition,result),)).project(source,
        version=version,destination_ref=destination_ref,claim_clear=claim_clear)


def _project_ordinary_verified(account, source, body, *, version, destination_ref, claim_clear):
    """Original mapper after acquisition-local exact source membership check."""
    _int(version)
    if destination_ref is not None: _text(destination_ref)
    if type(claim_clear) is not bool: raise ValueError('D01_CLAIM_CLEAR')
    row=_at(body,source.path)
    def quantity(v):
        try: return _int(v,0)
        except ValueError: return None
    def code(v):
        try: return _text(v)
        except ValueError: return None
    if source.kind=='CP_LINE_SEQUENCE':
        sheet=_at(body,source.path[:-2]); state=sheet.get('status')
        status={'ACCEPT':'PAID','INSTRUCT':'PAID','DEPARTURE':'SHIPPED','DELIVERING':'SHIPPED','FINAL_DELIVERY':'SHIPPED'}.get(state,'UNKNOWN') if type(state) is str else 'UNKNOWN'
        confirmation={'ACCEPT':'NO','INSTRUCT':'YES'}.get(state,'UNKNOWN') if type(state) is str else 'UNKNOWN'
        initial=quantity(row.get('shippingCount')); hold=quantity(row.get('holdCountForCancel')); cancelled=quantity(row.get('cancelCount'))
        claim='NONE' if hold==0 and cancelled==0 else 'UNKNOWN'
        remaining=initial if claim=='NONE' else None
        selected=code(row.get('externalVendorSkuCode'))
    elif source.kind=='NV_PRODUCT_ORDER':
        state=row.get('productOrderStatus'); place=row.get('placeOrderStatus')
        status={'PAYED':'PAID','PAYMENT_WAITING':'UNPAID','DELIVERING':'SHIPPED','DELIVERED':'SHIPPED','PURCHASE_DECIDED':'SHIPPED'}.get(state,'UNKNOWN') if type(state) is str else 'UNKNOWN'
        confirmation={'NOT_YET':'NO','OK':'YES','CANCEL':'NO'}.get(place,'UNKNOWN') if type(place) is str else 'UNKNOWN'
        initial=quantity(row.get('initialQuantity')); remaining=quantity(row.get('remainQuantity'))
        qty=quantity(row.get('quantity'))
        # Compatibility and quantity claims are not established. Only an
        # explicitly cleared ordinary equality is projected as usable quantity.
        claim='NONE' if claim_clear and row.get('claimType') in (None,'') and row.get('claimStatus') in (None,'') else 'UNKNOWN'
        if claim!='NONE' or not (initial==qty==remaining and initial is not None): remaining=None
        opt=row.get('optionManageCode')
        # Only absent/null/empty (contract candidate), never malformed or
        # nonempty unregistered codes, can choose the ordinary seller code.
        selected=code(row.get('sellerProductCode')) if opt is None or opt=='' else code(opt)
    else: raise ValueError('D01_FULL_FACT_REQUIRED')
    o=Observation(account,source.order_key,source.item_key,*source.ref,
        version,status,confirmation,claim,initial,remaining,selected,destination_ref)
    _validate_observation(o)
    return o


def verify_candidate(text, digest, account, partitions, candidates, *, known_items=()):
    """Exact candidate check against independently supplied in-memory inputs.

    This is not a durable decoder: authoritative semantic evidence, actual
    artifact refs and ledger replay dispatch still belong to G1/G2. A digest
    calculated over a manipulated payload alone is insufficient.
    """
    if type(text) is not str or type(digest) is not str or _digest(text)!=digest:
        raise ValueError('D01_CANDIDATE_DIGEST')
    fresh=select_candidates(inventory(account,partitions),candidates,known_items=known_items)
    if text!=fresh.canonical: raise ValueError('D01_CANDIDATE_MISMATCH')
    return fresh


def select_against_history(inv, candidates, prior_observations, *, known_items=()):
    """Bind ordinary/equivalent current facts to the existing observation versions.

    Prior observations must be supplied by the existing verified read view; this
    function neither authenticates that view nor advances an external checkpoint.
    C1 candidate version numbers are NOT accepted as external freshness evidence.
    Only equivalent facts (or one unambiguous first observation) are assigned a
    version here. Conflicting facts need the actual current-detail/claim evidence
    contract; they remain missing rather than resurrecting an older observation.
    """
    if type(prior_observations) is not tuple:
        raise ValueError('D01_PRIOR_REQUIRED')
    prior = {}
    for o in prior_observations:
        _validate_observation(o)
        if o.account != inv.account or o.item_key in prior:
            raise ValueError('D01_PRIOR_SCOPE')
        prior[o.item_key] = o
    # Validate every input source/dependency before narrowing. Do not silently
    # accept a malformed observation merely because its item is conflicted.
    select_candidates(inv, candidates, known_items=known_items)
    groups = {}
    for c in candidates:
        groups.setdefault(c.observation.item_key, []).append(c)
    comparable = []
    for item, group in groups.items():
        previous = prior.get(item)
        facts = {c.observation.facts for c in group}
        if len(facts) != 1 or (previous is not None and previous.facts not in facts):
            continue
        version = previous.version if previous is not None else 1
        comparable.extend(replace(c, observation=replace(c.observation, version=version)) for c in group)
    return select_candidates(inv, tuple(comparable), known_items=known_items)


def delivery_compositions(selection, selected_partitions, *, routes):
    """Map a selected root to existing CORE DeliveryComposition inputs.

    A CP complete composition needs ONE actual shipping object with the exact
    selected line set and equivalent chosen facts, not a union of partial sheets.
    NV remains one product-order per delivery. Routes must already have been
    verified externally; no address/parcel-carrier inference is made here.
    Existing grouped CORE still checks durable membership, ownership and prior
    confirmed facts. Local occurrence refs are not durable artifact IDs.
    """
    from .order_resolution import DeliveryComposition
    if type(selection) is not Selection or type(routes) is not dict:
        raise ValueError('D01_COMPOSITION_INPUT')
    if any(type(k) is not str or v not in ('HANJIN','DIRECT','UNKNOWN') for k,v in routes.items()):
        raise ValueError('D01_ROUTE_INVALID')
    observations, missing = selection.candidate_batch(selected_partitions)
    available = set(selected_partitions)
    sources = {s.ref:s for s in selection.inventory.sources if s.item_key is not None}
    by_delivery = {}; actual_sheets = {}; compared = {}
    for c in selection.compared:
        o = c.observation
        compared[(o.response_ref,o.object_ref)] = c
    for o in observations:
        s = sources[(o.response_ref,o.object_ref)]
        by_delivery.setdefault((s.order_key,s.delivery_key), []).append(o)
    for s in selection.inventory.sources:
        if s.kind == 'CP_LINE_SEQUENCE' and s.partition in available and s.delivery_key is not None:
            actual_sheets.setdefault((s.order_key,s.delivery_key), {}).setdefault((s.partition,s.attempt_index,s.path[:-2]), []).append(s)
    groups = []
    for (order,delivery), lines in sorted(by_delivery.items()):
        keys = tuple(sorted(o.item_key for o in lines)); current = {o.item_key:o for o in lines}
        if selection.inventory.account.startswith('NV'):
            complete = keys == (delivery,)
        else:
            def matches(sheet):
                if tuple(sorted(s.item_key for s in sheet)) != keys:
                    return False
                for s in sheet:
                    c = compared.get(s.ref)
                    if c is None or c.observation.facts != current[s.item_key].facts or c.observation.version != current[s.item_key].version:
                        return False
                    if any(d.partition not in available for d in c.dependencies):
                        return False
                return True
            complete = any(matches(sheet) for sheet in actual_sheets.get((order,delivery),{}).values())
        groups.append(DeliveryComposition(selection.inventory.account,order,delivery,keys,complete,routes.get(delivery,'UNKNOWN')))
    return observations, tuple(groups), missing


def prior_observations_from_view(account, view):
    """Read existing schema6 latest observations; no DB/authority handle.

    Only the existing managed verified read is a valid production source of
    this view. The helper does not promote arbitrary dictionaries to authority.
    Historical protection is still enforced by the existing CORE application.
    """
    from .order_workflow import _observation
    if parse_identifier(account).kind is not IdentifierKind.ACCOUNT:
        raise ValueError('D01_PRIOR_SCOPE')
    seen=set(); prior=[]
    try:
        for row in view['domain']['order_items']:
            if len(row)!=5 or row[0]!=account or row[1] in seen:
                raise ValueError('D01_PRIOR_SCOPE')
            o=_observation(row[3])
            if (o.account,o.item_key,o.order_key)!=tuple(row[:3]):
                raise ValueError('D01_PRIOR_SCOPE')
            seen.add(row[1]); prior.append(o)
    except (TypeError,KeyError,IndexError) as exc:
        raise ValueError('D01_PRIOR_SCOPE') from exc
    return tuple(sorted(prior,key=lambda o:o.item_key))
