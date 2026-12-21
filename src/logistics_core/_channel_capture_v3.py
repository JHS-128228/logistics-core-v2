"""Raw-backed schema6 Q contract, using existing readers and CORE transitions.

This is the initial full-root implementation. It is not a production provider:
claim receipts/reassignments, unsupported route/destination semantics and
conflicting facts remain unresolved; no v2 occurrence or terminal is invented.
"""
from dataclasses import asdict, replace
from datetime import datetime
from types import SimpleNamespace
import hashlib
import json

from ._channel_acquisition import (StoredAttempt, _declaration, _pieces,
    _read_partition, _request_key, _attempt_key, _CONVERSION, _NV_ORDINARY_POLICY, _NV_CANCEL_POLICY, _NV_POST_CONFIRM_POLICY, _NV_POST_CONFIRM_POLICIES, _NV_EXTERNAL_POLICY, _NV_CLAIM_STAGE_POLICIES, _NV_RECONFIRM_POLICIES, _NV_CLAIM_RELEASE_POLICY, _NV_RELEASE_POLICIES, _NV_CLAIM_HISTORY_POLICY, _NV_HISTORY_POLICIES, _NV_DISPATCH_POLICY, _NV_CANCEL_POLICIES, _NV_POLICIES,
    _NV_DYNAMIC_POLICY, _CP_DYNAMIC_POLICY, _NV_RECOVERY_DYNAMIC_POLICY, _CP_RECOVERY_DYNAMIC_POLICY, _CP_CANCEL_POLICY, _CP_CANCEL_HISTORY_POLICY, _CP_HISTORY_POLICIES, _CP_EXTERNAL_POLICY, _CP_CANCEL_POLICIES, _valid_normalization, _valid_dynamic, _declared_base, _verify_dynamic_plan)
from ._day_start_capture import (_CapturePartitionV2, _scope_from_payload_v2,
    _partition_payload_v2, _remaining_capture_scopes_v2, _items, _COVERAGE_OK_V2)
from .channel_reads import CoupangReads, NaverReads, Response, TransportError, _aware, _id, _time, KST
from .channel_observations import (OrdinaryProjection, VerifiedCandidate, SourceLink,
    Inventory, AttemptLink, PartitionLink, select_candidates, delivery_compositions, _at)
from .order_resolution import Observation, DeliveryComposition, _validate_observation
from .operation_store import _canonical, _digest
from .identifiers import parse_identifier, IdentifierKind, WorkKind
from .product_master import _int


def _fail():
    raise ValueError('RAW_BACKED_CAPTURE_V3_MISMATCH')


def _raw_manifest(read, vendor_id):
    links={(s.partition_id,s.index):s for s in read.stored}
    parts=[]
    for pid,result in read.partitions:
        attempts=[]
        for i,a in enumerate(result.attempts):
            link=links.get((pid,i))
            attempts.append(dict(request_key=_request_key(a.request), error=a.error,
                status=a.response.status if a.response is not None else None,
                received_at=a.response.received_at.isoformat() if a.response is not None else None,
                stored=asdict(link) if link is not None else None))
        parts.append(dict(partition_id=pid,attempts=attempts))
    result=dict(execution=read.execution, vendor_id=vendor_id,
        query_cutoff=read.query_cutoff.isoformat(),acquired_at=read.acquired_at.isoformat(),
        verified_at=read.verified_at.isoformat(),partitions=parts)
    if read.normalization_policy is not None: result['normalization_policy']=read.normalization_policy
    if read.dynamic_detail_policy is not None: result['dynamic_detail_policy']=read.dynamic_detail_policy
    if read.normalization_policy in _NV_HISTORY_POLICIES: result['prior_claim_evidence']=list(read.prior_claim_evidence)
    return result


def _nv_dispatch_conflict(row,envelope):
    """A current paid order contradicts substantive dispatch fields.

    This is uncertainty, not proof of external shipment. An invoice alone,
    absent optional delivery fields or a pre-collection status is insufficient.
    An asserted dispatch/pickup time (even if malformed) requires clarification.
    """
    delivery=envelope.get('delivery')
    return (row.get('productOrderStatus')=='PAYED' and type(delivery) is dict
            and (any(delivery.get(k) not in (None,'') for k in ('sendDate','pickupDate'))
                 or delivery.get('deliveryStatus') in ('COLLECT_CARGO','DELIVERING','DELIVERY_COMPLETION','DELIVERY_FAIL')))


def _nv_clear(row, envelope, *, shipped=False):
    """Restricted ordinary paid order: no outstanding or historical claim evidence.

    Do not enable quantityClaimCompatibility or infer remaining from quantity.
    Unknown/malformed claim containers must not silently become NONE.
    """
    return ((row.get('productOrderStatus') in ('DELIVERING','DELIVERED','PURCHASE_DECIDED') and row.get('placeOrderStatus')=='OK'
             if shipped else row.get('productOrderStatus')=='PAYED' and row.get('placeOrderStatus') in ('NOT_YET','OK'))
        and all(row.get(k) in (None,'') for k in ('claimType','claimStatus','claimId'))
        and all(envelope.get(k) in (None,{},[]) for k in ('currentClaim','completedClaims','cancel','return','exchange','claims'))
        and (row.get('logisticsDirectContracted') is None or row.get('logisticsDirectContracted') is False)
        and type(row.get('quantity')) is int and row['quantity']>0
        and type(row.get('initialQuantity')) is int and type(row.get('remainQuantity')) is int
        and row['quantity']==row['initialQuantity']==row['remainQuantity'])


def _nv_shipped(row, envelope):
    # Actual delivery, not expectedDeliveryCompany or a returned receipt.
    # SHIPPED is a channel observation; the existing CORE owns reconciliation.
    delivery=envelope.get('delivery')
    return (_nv_clear(row,envelope,shipped=True) and type(delivery) is dict
        and envelope.get('beforeClaim') in (None,{},[])
        and delivery.get('deliveryMethod')=='DELIVERY' and delivery.get('deliveryCompany')=='HANJIN'
        and (delivery.get('isWrongTrackingNumber') is None or delivery.get('isWrongTrackingNumber') is False))


def _nv_completed_cancel(row, envelope, *, post_confirmation=False):
    """Pre-confirmation completed cancellation; current remaining is cumulative.

    Use the documented currentClaim.cancel (or legacy cancel), not receipt
    order or requested quantity as a second deduction. Preserve prior raw
    sources. Only cancellation evidence is admitted by this narrow policy.
    """
    if (row.get('placeOrderStatus') not in (('NOT_YET','OK') if post_confirmation else ('NOT_YET',)) or row.get('claimType')!='CANCEL'
            or row.get('claimStatus')!='CANCEL_DONE'
            or not (row.get('logisticsDirectContracted') is None or row.get('logisticsDirectContracted') is False)
            or any(envelope.get(k) not in (None,{},[]) for k in
                   ('beforeClaim','return','exchange','claims'))):
        return None
    initial,remaining,quantity=(row.get(k) for k in ('initialQuantity','remainQuantity','quantity'))
    try:
        _int(initial); _int(remaining,0); _int(quantity)
        rid=_id(row.get('claimId'),naver=True)
    except ValueError: return None
    if not 0<=remaining<initial or quantity!=initial: return None
    if row.get('productOrderStatus')!=('CANCELED' if remaining==0 else 'PAYED'): return None
    def receipt_quantity(receipt):
        if type(receipt) is not dict or receipt.get('claimStatus')!='CANCEL_DONE': return None
        if receipt.get('claimId')!=rid: return None
        qty=receipt.get('requestQuantity')
        return qty if type(qty) is int and 0<qty<=initial-remaining else None
    current=envelope.get('currentClaim'); legacy=envelope.get('cancel')
    if current not in (None,{},[]):
        if type(current) is not dict or any(v not in (None,{},[]) for k,v in current.items() if k!='cancel'): return None
        qty=receipt_quantity(current.get('cancel'))
        if legacy not in (None,{},[]) and receipt_quantity(legacy)!=qty: return None
    else:
        qty=receipt_quantity(legacy)
    if qty is None: return None
    completed=envelope.get('completedClaims')
    if completed not in (None,[]):
        if type(completed) is not list: return None
        seen={}
        for entry in completed:
            if type(entry) is not dict or entry.get('claimType')!='CANCEL' or entry.get('claimStatus')!='CANCEL_DONE': return None
            try: key=_id(entry.get('claimId'),naver=True); n=_int(entry.get('requestQuantity'))
            except ValueError: return None
            if key in seen and seen[key]!=n: return None
            seen[key]=n
        if rid in seen and seen[rid]!=qty: return None
        seen[rid]=qty
        if sum(seen.values())>initial-remaining: return None
    return ('FULL_COMPLETED' if remaining==0 else 'PARTIAL_COMPLETED',remaining)


def _nv_claim_stage_evidence(row, envelope, source, *, received_at):
    """Derive current-source stage evidence, not a release/dispatch decision.

    A complete current receipt set still needs the verified confirmation epoch
    history. Never infer the first confirmation from the latest placeOrderDate.
    Retain only claim/stage fields needed by the approved R2 contract. A partial
    receipt sum can establish quantity but not the stage of all deductions.
    """
    def stamp(value):
        try: return _time(value).isoformat()
        except (ValueError, TypeError, OverflowError): return None
    def receipt_id(value):
        try: return _id(value, naver=True)
        except ValueError: return None
    # A supplied but invalid timestamp must not be confused with an absent one
    # when merging two views of the same receipt.
    def time_field(obj, key):
        value=obj.get(key)
        return stamp(value), value not in (None, '') and stamp(value) is None
    confirmation, invalid_confirmation=time_field(row,'placeOrderDate')
    received=stamp(received_at)
    current_id=receipt_id(row.get('claimId'))
    records={}; conflict=invalid_confirmation or received is None
    def add(obj):
        nonlocal conflict
        if type(obj) is not dict:
            conflict=True; return
        key=receipt_id(obj.get('claimId')); qty=obj.get('requestQuantity')
        requested,bad_request=time_field(obj,'claimRequestDate')
        completed,bad_completion=time_field(obj,'cancelCompletedDate')
        if (key is None or obj.get('claimStatus')!='CANCEL_DONE'
                or type(qty) is not int or qty<=0 or bad_request or bad_completion):
            conflict=True; return
        value={'quantity':qty,'requested_at':requested,'completed_at':completed}
        old=records.get(key)
        if old is not None:
            if any(old[k] is not None and value[k] is not None and old[k]!=value[k] for k in value):
                conflict=True; return
            value={k:old[k] if value[k] is None else value[k] for k in value}
        records[key]=value
    current=envelope.get('currentClaim'); legacy=envelope.get('cancel')
    if current not in (None,{},[]):
        if type(current) is dict: add(current.get('cancel'))
        else: conflict=True
    if legacy not in (None,{},[]): add(legacy)
    history=envelope.get('completedClaims')
    if history not in (None,[]):
        if type(history) is list:
            for entry in history:
                if type(entry) is not dict or entry.get('claimType')!='CANCEL': conflict=True
                else: add(entry)
        else: conflict=True
    initial,remaining=row.get('initialQuantity'),row.get('remainQuantity')
    quantity_known=type(initial) is int and type(remaining) is int and 0<=remaining<=initial
    deduction=initial-remaining if quantity_known else None
    stage='NOT_APPLICABLE'
    normalized=_nv_completed_cancel(row,envelope,post_confirmation=True)
    if normalized is not None and normalized[0]=='PARTIAL_COMPLETED' and row.get('placeOrderStatus')=='OK':
        stage='UNRESOLVED'
        if (not conflict and confirmation is not None and received is not None
                and confirmation<=received and current_id in records
                and sum(r['quantity'] for r in records.values())==deduction
                and all(r['requested_at'] is not None and r['completed_at'] is not None
                        and r['requested_at']<=r['completed_at']<confirmation for r in records.values())):
            stage='COMPLETE_BEFORE_CURRENT_CONFIRMATION'
    return {'order_key':source.order_key,'item_key':source.item_key,'delivery_key':source.delivery_key,
            'place_order_status':row.get('placeOrderStatus') if row.get('placeOrderStatus') in ('OK','NOT_YET','CANCEL') else None,
            'place_order_at':confirmation,'current_claim_id':current_id,
            'claim_status':row.get('claimStatus') if row.get('claimStatus') in ('CANCEL_DONE','CANCEL_REQUEST','CANCELING','CANCEL_REJECT','CANCEL_WITHDRAW') else None,
            'initial_quantity':initial if quantity_known else None,'remaining_quantity':remaining if quantity_known else None,
            'claims':records,'evidence_conflict':conflict,'current_stage_evidence':stage}


def _raw_facts(account, partitions, policy=None, *, cancel_gaps=None, claim_stages=None):
    """Derive facts from actual source objects, not from supplied versions.

    Hanjin is used only when explicitly identified in the CP response. Unknown
    route is not made up for NV. Raw address values never enter the ledger.
    CP partial cancellation: official original quantity minus confirmed cancel
    quantity, only with no pending cancel and pre-confirmation ACCEPT state.
    """
    projection=OrdinaryProjection(account,partitions); inv=projection.inventory
    if policy is not None and not _valid_normalization(policy,account): _fail()
    if policy==_NV_DISPATCH_POLICY and claim_stages is None: claim_stages={}
    candidates=[]; routes={}; changed={}
    attempt_links={(a.partition,a.attempt_index):a for a in inv.attempts} if (policy in _NV_CLAIM_STAGE_POLICIES and claim_stages is not None) or policy in _NV_RECONFIRM_POLICIES else {}
    positions={pid:i for i,(pid,_) in enumerate(partitions)}
    if policy in _NV_POLICIES:
        for source in inv.sources:
            if source.item_key is not None and source.stream=='NV_CHANGED':
                changed.setdefault(source.item_key,[]).append(source)
    for s in inv.sources:
        if s.item_key is None or s.stream=='NV_CHANGED': continue
        body=projection._bodies[(s.partition,s.attempt_index)]
        row=_at(body,s.path)
        deps=(); stage_info=None
        if s.kind=='CP_LINE_SEQUENCE':
            sheet=_at(body,s.path[:-2]); addr=sheet.get('receiver')
            dest=('DEST_'+_digest(_canonical(addr))) if type(addr) is dict and all(type(addr.get(k)) is str and addr[k].strip() for k in ('name','addr1')) else None
            route='HANJIN' if sheet.get('deliveryCompanyName')=='한진택배' else 'UNKNOWN'
            o=projection.project(s,version=1,destination_ref=dest)
            n,hold,cancel=(row.get(k) for k in ('shippingCount','holdCountForCancel','cancelCount'))
            if (policy==_CP_EXTERNAL_POLICY and o.status=='SHIPPED' and route=='HANJIN'
                    and type(n) is int and n>0 and type(hold) is int and hold==0 and type(cancel) is int and cancel==0):
                # The current channel shipping stage entails confirmation for the
                # normalized business state, not evidence of our own API write.
                o=replace(o,confirmation='YES')
            if (sheet.get('status')=='ACCEPT' and type(n) is int and type(hold) is int and type(cancel) is int
                    and hold==0 and 0<cancel<=n):
                o=replace(o,claim='FULL_COMPLETED' if cancel==n else 'PARTIAL_COMPLETED',remaining_quantity=n-cancel)
        else:
            addr=row.get('shippingAddress')
            dest=('DEST_'+_digest(_canonical(addr))) if type(addr) is dict and all(type(addr.get(k)) is str and addr[k].strip() for k in ('name','baseAddress')) else None
            route='UNKNOWN'; clear=False; cancelled=None
            if policy in _NV_POLICIES:
                envelope=_at(body,s.path[:-1])
                shipped=policy in (_NV_EXTERNAL_POLICY,*_NV_CLAIM_STAGE_POLICIES) and _nv_shipped(row,envelope)
                clear=_nv_clear(row,envelope) or shipped
                cancelled=_nv_completed_cancel(row,envelope,post_confirmation=policy in _NV_POST_CONFIRM_POLICIES) if policy in _NV_CANCEL_POLICIES else None
                if ((clear or cancelled is not None) and row.get('expectedDeliveryMethod')=='DELIVERY'
                        and row.get('expectedDeliveryCompany')=='HANJIN'):
                    route='HANJIN'
                if shipped: route='HANJIN'
                if policy in _NV_RECONFIRM_POLICIES and cancelled is not None and s.stream=='NV_DETAILS':
                    attempt=attempt_links[(s.partition,s.attempt_index)]
                    stage_info=_nv_claim_stage_evidence(row,envelope,s,received_at=attempt.received_at)
                # Matching ordinary changed observations are discovery evidence,
                # not versions or quantities. Require subsequent full response,
                # same parent and compatible explicit change type/status. Never
                # use receipt order to choose between conflicting full facts.
                if clear or cancelled is not None:
                    eligible=[]
                    for d in changed.get(s.item_key,()):
                        marker=_at(projection._bodies[(d.partition,d.attempt_index)],d.path)
                        if (d.order_key==s.order_key and positions[d.partition]<positions[s.partition]
                                and (marker.get('receiverAddressChanged') is None or marker.get('receiverAddressChanged') is False)
                                and ((clear and marker.get('lastChangedType')=='PAYED' and marker.get('productOrderStatus')=='PAYED'
                                      and all(marker.get(k) in (None,'') for k in ('claimType','claimStatus','claimId')))
                                     or (shipped and marker.get('lastChangedType') in ('DISPATCHED','PURCHASE_DECIDED')
                                         and marker.get('productOrderStatus')==row.get('productOrderStatus')
                                         and all(marker.get(k) in (None,'') for k in ('claimType','claimStatus','claimId')))
                                     or (cancelled is not None and marker.get('lastChangedType')=='CLAIM_COMPLETED'
                                         and marker.get('productOrderStatus')==row.get('productOrderStatus')
                                         and marker.get('claimType')=='CANCEL' and marker.get('claimStatus')=='CANCEL_DONE'
                                         and (marker.get('claimId') in (None,'',row.get('claimId')) or
                                             (stage_info is not None and not stage_info['evidence_conflict'] and
                                              marker.get('claimId') in stage_info['claims']))))):
                            eligible.append(d)
                    deps=tuple(eligible)
            o=projection.project(s,version=1,destination_ref=dest,claim_clear=clear)
            if cancelled is not None:
                claim,remaining=cancelled
                o=replace(o,status='CANCELLED' if remaining==0 else 'PAID',claim=claim,remaining_quantity=remaining)
        _validate_observation(o)
        if policy in _NV_CLAIM_STAGE_POLICIES and claim_stages is not None:
            attempt=attempt_links[(s.partition,s.attempt_index)]
            evidence=stage_info if stage_info is not None else _nv_claim_stage_evidence(row,envelope,s,received_at=attempt.received_at)
            if policy==_NV_DISPATCH_POLICY:
                evidence['dispatch_conflict']=_nv_dispatch_conflict(row,envelope)
            claim_stages[_canonical(s.ref)]=evidence
        candidates.append(VerifiedCandidate(o,deps))
        routes.setdefault(s.delivery_key,set()).add(route)
    if policy==_NV_DISPATCH_POLICY:
        # A paid discovery marker can be reconciled by a later exact shipped
        # detail when the intervening full paid source was contradictory and
        # is explicitly superseded. This does not convert a marker or an
        # invoice into a shipped observation.
        superseded=_nv_stage_superseded(inv,candidates,[{'partition_id':pid} for pid,_ in partitions],claim_stages,
                                       include_released=True,dispatch_check=True)
        sources={s.ref:s for s in inv.sources if s.item_key is not None}
        predecessors={}
        for old in candidates:
            o=old.observation; ref=(o.response_ref,o.object_ref)
            if ref in superseded and claim_stages[_canonical(ref)]['dispatch_conflict']:
                predecessors.setdefault(o.item_key,[]).append(old)
        revised=[]
        for c in candidates:
            o=c.observation; src=sources[(o.response_ref,o.object_ref)]
            if o.status=='SHIPPED' and src.stream=='NV_DETAILS' and src.partition not in inv.incomplete_partitions:
                eligible=set(c.dependencies)
                for old in predecessors.get(o.item_key,()):
                    prev=old.observation; earlier=sources[(prev.response_ref,prev.object_ref)]
                    if positions[earlier.partition]>=positions[src.partition] or not _nv_external_advance(prev,o): continue
                    for d in changed.get(o.item_key,()):
                        marker=_at(projection._bodies[(d.partition,d.attempt_index)],d.path)
                        if (d in old.dependencies and d.order_key==src.order_key and positions[d.partition]<positions[earlier.partition]
                                and marker.get('lastChangedType')=='PAYED' and marker.get('productOrderStatus')=='PAYED'
                                and all(marker.get(k) in (None,'') for k in ('claimType','claimStatus','claimId'))):
                            eligible.add(d)
                if eligible!=set(c.dependencies):
                    c=replace(c,dependencies=tuple(sorted(eligible,key=lambda d:(d.partition,d.attempt_index,d.path,d.kind))))
            revised.append(c)
        candidates=revised
    route_map={k:next(iter(v)) if len(v)==1 else 'UNKNOWN' for k,v in routes.items()}
    if policy in _CP_CANCEL_POLICIES:
        # R2 gaps are a requirement to be checked against the verified historical
        # projection, not evidence of a missing receipt or an applied fact.
        if policy in _CP_HISTORY_POLICIES and cancel_gaps is None: _fail()
        dependencies=_cp_completed_cancel_dependencies(projection,candidates,positions,
            gaps=cancel_gaps if policy in _CP_HISTORY_POLICIES else None)
        candidates=[replace(c,dependencies=dependencies.get((c.observation.response_ref,c.observation.object_ref),())) for c in candidates]
    return inv,tuple(candidates),route_map



def _cp_completed_cancel_dependencies(projection,candidates,positions,*,gaps=None):
    """Only completed, unshipped payment-stage cancellations.

    The direct current sheet supplies cumulative cancellation, never subtract
    receipt quantity a second time.  Receipt IDs are used solely to deduplicate
    receipt facts. Require the complete actual returnItems relationship, one
    original shipment per receipt and an unambiguous vendor-item match inside
    that shipment. No fallback to SKU, receipt ID, or response ordering alone.
    """
    inv=projection.inventory
    groups={}; details={}
    for src in inv.sources:
        if src.stream.startswith('CP_CLAIM_'):
            groups.setdefault((src.partition,src.attempt_index,src.path[:2]),[]).append(src)
        elif src.kind=='CP_LINE_SEQUENCE' and src.stream=='CP_SHIPMENT_DETAIL' and src.partition not in inv.incomplete_partitions:
            details.setdefault((src.order_key,src.delivery_key),{}).setdefault((src.partition,src.attempt_index,src.path[:-2]),[]).append(src)
    observations={(c.observation.response_ref,c.observation.object_ref):c.observation for c in candidates}
    receipts={}; invalid=set(); invalid_shipments=set()
    for (pid,i,path),links in groups.items():
        row=_at(projection._bodies[(pid,i)],path)
        ship_keys={(s.order_key,s.delivery_key) for s in links if s.order_key is not None and s.delivery_key is not None}
        receipt=None
        try:
            receipt=_id(row.get('receiptId')); order=_id(row.get('orderId'))
            if (pid in inv.incomplete_partitions or any(s.stream!='CP_CLAIM_CANCEL' for s in links)
                    or row.get('receiptType')!='CANCEL' or row.get('receiptStatus')!='RETURNS_COMPLETED'):
                raise ValueError()
            lines=row['returnItems']
            if type(lines) is not list or not lines: raise ValueError()
            parent=[s for s in links if s.kind in ('CP_CLAIM_RECEIPT','CP_ORDER')]
            if len(parent)!=2 or any(s.order_key!=order for s in links): raise ValueError()
            entries={}; shipments=set(); mapped={}
            for j,line in enumerate(lines):
                ship=_id(line['shipmentBoxId']); vendor=_id(line['vendorItemId'])
                n,cancel=line['purchaseCount'],line['cancelCount']
                if (type(n) is not int or type(cancel) is not int or not 0<cancel<=n
                        or line.get('releaseStatus')!='N' or vendor in entries): raise ValueError()
                item_links=[s for s in links if s.kind=='CP_SHIPMENT' and s.path==path+('returnItems',j) and s.delivery_key==ship]
                if len(item_links)!=1: raise ValueError()
                shipments.add(ship); entries[vendor]=(n,cancel); mapped[vendor]=tuple(parent+item_links)
            if len(shipments)!=1 or len(links)!=2+len(lines): raise ValueError()
            ship=next(iter(shipments)); key=(order,ship)
            if ship_keys!={key}: raise ValueError()
            signature=(key,tuple(sorted(entries.items())))
            receipts.setdefault(receipt,[]).append((signature,mapped,pid))
        except (KeyError,TypeError,ValueError):
            if receipt is not None: invalid.add(receipt)
            invalid_shipments.update(ship_keys)
    by_ship={}
    for receipt,versions in receipts.items():
        if receipt in invalid or len({v[0] for v in versions})!=1:
            invalid_shipments.update(v[0][0] for v in versions); continue
        by_ship.setdefault(versions[0][0][0],[]).append(versions)
    result={}
    for key,all_receipts in by_ship.items():
        if key in invalid_shipments or key[1] in inv.untrusted_deliveries: continue
        sheets=details.get(key,{})
        if len(sheets)!=1: continue
        (pid,i,path),sources=next(iter(sheets.items()))
        if any(s.item_key in inv.untrusted_items for s in sources): continue
        if any(positions[v[2]]>=positions[pid] for versions in all_receipts for v in versions): continue
        body=projection._bodies[(pid,i)]; sheet=_at(body,path)
        if sheet.get('status')!='ACCEPT' or len(sources)!=len(sheet['orderItems']): continue
        by_vendor={}; valid=True
        for s in sources:
            row=_at(body,s.path)
            try: vendor=_id(row.get('vendorItemId'))
            except ValueError: valid=False; break
            if vendor in by_vendor: valid=False; break
            by_vendor[vendor]=(s,row)
        if not valid: continue
        quantities={}; deps={}
        for versions in all_receipts:
            for vendor,(n,cancel) in versions[0][0][1]:
                quantities.setdefault(vendor,[]).append((n,cancel))
                for _,mapped,_ in versions: deps.setdefault(vendor,set()).update(mapped[vendor])
        proposed={}; proposed_gaps={}
        for vendor,counts in quantities.items():
            if vendor not in by_vendor: valid=False; break
            s,row=by_vendor[vendor]; o=observations[s.ref]
            n,hold,cancel=(row.get(k) for k in ('shippingCount','holdCountForCancel','cancelCount'))
            if (any(type(x) is not int for x in (n,hold,cancel)) or hold!=0
                    or any(original!=n for original,_ in counts)
                    or sum(c for _,c in counts)>cancel
                    or (gaps is None and sum(c for _,c in counts)!=cancel)
                    or not 0<cancel<=n or o.remaining_quantity!=n-cancel
                    or o.claim!=('FULL_COMPLETED' if cancel==n else 'PARTIAL_COMPLETED')):
                valid=False; break
            proposed[s.ref]=tuple(sorted(deps[vendor],key=lambda x:(x.partition,x.attempt_index,x.path,x.kind)))
            if gaps is not None and cancel>sum(c for _,c in counts):
                proposed_gaps[_canonical(s.ref)]=cancel-sum(c for _,c in counts)
        if valid:
            result.update(proposed)
            if gaps is not None: gaps.update(proposed_gaps)
    return result


def _inventory_payload(inv,candidates,routes,policy=None,*,cancel_gaps=None,claim_stages=None):
    value=dict(inventory=asdict(inv),facts=[asdict(c.observation) for c in candidates],routes=routes)
    if policy is not None:
        value['dependencies']=[[asdict(d) for d in c.dependencies] for c in candidates]
    if policy in _CP_HISTORY_POLICIES:
        if type(cancel_gaps) is not dict: _fail()
        value['cancel_gaps']=cancel_gaps
    if policy in _NV_CLAIM_STAGE_POLICIES:
        if type(claim_stages) is not dict: _fail()
        value['claim_stages']=claim_stages
    return json.loads(_canonical(value))


def _from_payload(value,policy=None):
    d=value['inventory']
    inv=Inventory(d['account'],tuple(AttemptLink(**dict(a,requested_ids=tuple(a['requested_ids']))) for a in d['attempts']),
        tuple(PartitionLink(**dict(p,issues=tuple(p['issues']),missing_ids=tuple(p['missing_ids']),unexpected_ids=tuple(p['unexpected_ids']))) for p in d['partitions']),
        tuple(SourceLink(**dict(s,path=tuple(s['path']))) for s in d['sources']),tuple(d['incomplete_partitions']),
        tuple(d['untrusted_items']),tuple(d['untrusted_deliveries']))
    if policy is None:
        facts=tuple(VerifiedCandidate(Observation(**o)) for o in value['facts'])
    else:
        if len(value['dependencies'])!=len(value['facts']): _fail()
        facts=tuple(VerifiedCandidate(Observation(**o),tuple(SourceLink(**dict(s,path=tuple(s['path']))) for s in deps))
                    for o,deps in zip(value['facts'],value['dependencies']))
    routes=value['routes']
    gaps=value.get('cancel_gaps') if policy in _CP_HISTORY_POLICIES else None
    if policy in _CP_HISTORY_POLICIES:
        refs={_canonical((c.observation.response_ref,c.observation.object_ref)) for c in facts if c.dependencies}
        if type(gaps) is not dict or any(k not in refs or type(n) is not int or n<=0 for k,n in gaps.items()): _fail()
    stages=value.get('claim_stages') if policy in _NV_CLAIM_STAGE_POLICIES else None
    if policy in _NV_CLAIM_STAGE_POLICIES:
        sources={_canonical(s.ref):s for s in inv.sources if s.item_key is not None and s.stream!='NV_CHANGED'}
        if type(stages) is not dict or set(stages)!={_canonical((c.observation.response_ref,c.observation.object_ref)) for c in facts}: _fail()
        for key,evidence in stages.items():
            source=sources.get(key)
            if (source is None or type(evidence) is not dict or
                    (policy==_NV_DISPATCH_POLICY and type(evidence.get('dispatch_conflict')) is not bool) or
                    (evidence.get('order_key'),evidence.get('item_key'),evidence.get('delivery_key'))!=
                    (source.order_key,source.item_key,source.delivery_key)): _fail()
    if _inventory_payload(inv,facts,routes,policy,cancel_gaps=gaps,claim_stages=stages)!=value: _fail()
    return inv,facts,routes


def _ordinary_advance(old,new):
    # Current direct shipment detail + monotonic ordinary pre-shipment facts.
    # The existing CORE still decides eligibility, ownership and prior effects.
    # No numeric version is accepted from an API/caller.
    if (old.key==new.key and old.order_key==new.order_key and old.status=='PAID' and new.status=='SHIPPED'
            and old.initial_quantity==new.initial_quantity and old.code==new.code
            and old.destination_ref==new.destination_ref and old.destination_ref is not None):
        return True  # existing CORE reconciles external shipment, not a new parcel
    return (old.key==new.key and old.order_key==new.order_key and old.status==new.status=='PAID'
        and old.confirmation in ('NO','YES') and new.confirmation in ('NO','YES')
        and not (old.confirmation=='YES' and new.confirmation=='NO')
        and old.initial_quantity==new.initial_quantity and old.code==new.code
        and old.destination_ref==new.destination_ref and old.destination_ref is not None
        and old.claim in ('NONE','PARTIAL_COMPLETED') and new.claim in ('NONE','PARTIAL_COMPLETED','FULL_COMPLETED')
        and type(old.remaining_quantity) is int and type(new.remaining_quantity) is int
        and 0<=new.remaining_quantity<=old.remaining_quantity
        and (new.claim!='NONE' or old.claim=='NONE'))


def _prior(account,domain):
    from .order_workflow import _observation
    result={}
    for row in domain['order_items']:
        if row[0]!=account: _fail()
        if row[3] is not None:
            o=_observation(row[3]); _validate_observation(o)
            if o.key!=(account,row[1]) or o.order_key!=row[2] or o.item_key in result: _fail()
            result[o.item_key]=o
    return result


def _confirmed_history_covers(old,new,gap):
    # The current detail is authoritative for the cumulative quantity. Prior
    # confirmed quantities may cover the gap in the *queried receipt list*;
    # do not invent historical receipt IDs or subtract their quantities again.
    if (old is None or old.status!='PAID' or old.claim not in ('PARTIAL_COMPLETED','FULL_COMPLETED')
            or old.initial_quantity is None or old.remaining_quantity is None
            or new.initial_quantity!=old.initial_quantity or new.remaining_quantity is None):
        return False
    return (0<=old.remaining_quantity<=old.initial_quantity
        and old.initial_quantity-old.remaining_quantity>=gap
        and (old.facts==new.facts or _ordinary_advance(old,new)))


def _nv_ordinary_advance(old,new):
    return (old.status==new.status=='PAID' and old.claim==new.claim=='NONE'
        and old.confirmation=='NO' and new.confirmation=='YES'
        and old.remaining_quantity==new.remaining_quantity and _ordinary_advance(old,new))


def _nv_cancel_advance(old,new):
    if _nv_ordinary_advance(old,new): return True
    if (old.key!=new.key or old.order_key!=new.order_key or old.status!='PAID'
            or old.confirmation!='NO' or new.confirmation!='NO'
            or old.claim not in ('NONE','PARTIAL_COMPLETED','UNKNOWN')
            or new.claim not in ('PARTIAL_COMPLETED','FULL_COMPLETED')
            or old.initial_quantity!=new.initial_quantity
            or type(new.remaining_quantity) is not int): return False
    if old.claim=='UNKNOWN':
        # A previous unconfirmed read does not establish a conflicting quantity.
        # The existing CORE still checks any separately confirmed prior facts.
        if old.remaining_quantity is not None: return False
        if new.claim=='PARTIAL_COMPLETED':
            return (new.status=='PAID' and 0<new.remaining_quantity<new.initial_quantity
                and old.code==new.code and old.destination_ref==new.destination_ref
                and new.destination_ref is not None)
    elif type(old.remaining_quantity) is not int or not 0<=new.remaining_quantity<old.remaining_quantity:
        return False
    if new.claim=='FULL_COMPLETED':
        return (new.status=='CANCELLED' and new.remaining_quantity==0
            and (new.code is None or new.code==old.code)
            and (new.destination_ref is None or new.destination_ref==old.destination_ref))
    return new.status=='PAID' and _ordinary_advance(old,new)


def _nv_external_advance(old,new):
    if _nv_post_confirm_advance(old,new): return True
    # Exact ordinary current external shipment; don't generalize to a claim,
    # changed quantities, destination or existing conflicting ownership.
    return (old.status=='PAID' and new.status=='SHIPPED' and new.confirmation=='YES'
        and old.confirmation in ('NO','YES') and old.claim==new.claim=='NONE'
        and old.remaining_quantity==new.remaining_quantity and new.remaining_quantity is not None
        and _ordinary_advance(old,new))


def _nv_reconfirm_advance(old,new):
    # Exact paid/unshipped confirmation release only. CORE still determines
    # whether the actual claim is safe, and preserves all owned deliveries.
    return (_nv_external_advance(old,new) or
        (old.key==new.key and old.order_key==new.order_key
         and old.status==new.status=='PAID' and old.confirmation=='YES' and new.confirmation=='NO'
         and old.claim==new.claim=='PARTIAL_COMPLETED'
         and old.initial_quantity==new.initial_quantity
         and old.remaining_quantity==new.remaining_quantity and new.remaining_quantity is not None
         and old.code==new.code and old.destination_ref==new.destination_ref and new.destination_ref is not None))


def _nv_post_confirm_advance(old,new):
    """Record a verified current confirmed cancellation; never authorize release.

    The existing CORE owns the confirmed-order HOLD, frozen/issued and
    completed shipment rules. A retained historical claim is not assumed to
    have happened after confirmation merely because its current status is OK.
    """
    if _nv_cancel_advance(old,new): return True
    if (old.key!=new.key or old.order_key!=new.order_key or old.status!='PAID'
            or old.confirmation not in ('NO','YES') or new.confirmation!='YES'
            or old.claim not in ('NONE','PARTIAL_COMPLETED','UNKNOWN')
            or new.claim not in ('PARTIAL_COMPLETED','FULL_COMPLETED')
            or old.initial_quantity!=new.initial_quantity
            or type(new.remaining_quantity) is not int): return False
    if old.claim=='UNKNOWN':
        if old.remaining_quantity is not None: return False
    elif type(old.remaining_quantity) is not int or new.remaining_quantity>old.remaining_quantity:
        return False
    elif new.remaining_quantity==old.remaining_quantity and not (
            old.confirmation=='NO' and old.claim==new.claim=='PARTIAL_COMPLETED'):
        return False
    if new.claim=='FULL_COMPLETED':
        return (new.status=='CANCELLED' and new.remaining_quantity==0
            and (new.code is None or new.code==old.code)
            and (new.destination_ref is None or new.destination_ref==old.destination_ref))
    return (new.status=='PAID' and 0<new.remaining_quantity<new.initial_quantity
        and old.code==new.code and old.destination_ref==new.destination_ref
        and new.destination_ref is not None)


def _cp_superseded(inv,candidates,plan):
    """Only an exact, complete direct shipment detail may supersede earlier
    monotone full facts. No receipt-order-only choice, identity reassignment,
    partial composition union, or unsupported claim discharge.
    """
    refs={s.ref:s for s in inv.sources if s.item_key is not None}
    pos={p['partition_id']:i for i,p in enumerate(plan)}
    sheets={}; result=set()
    for c in candidates:
        o=c.observation; src=refs[(o.response_ref,o.object_ref)]
        sheets.setdefault((src.order_key,src.delivery_key),{}).setdefault((src.partition,src.attempt_index,src.path[:-2]),[]).append(c)
    for (order,ship),groups in sheets.items():
        if ship in inv.untrusted_deliveries: continue
        direct=[(key,rows) for key,rows in groups.items() if key[0] not in inv.incomplete_partitions
                and refs[(rows[0].observation.response_ref,rows[0].observation.object_ref)].stream=='CP_SHIPMENT_DETAIL']
        if len(direct)!=1: continue
        key,rows=direct[0]; latest={c.observation.item_key:c.observation for c in rows}
        if len(latest)!=len(rows) or set(latest)&set(inv.untrusted_items): continue
        older=[]; valid=True
        for other,values in groups.items():
            if other==key: continue
            if pos[other[0]]>=pos[key[0]] or len(values)!=len(latest) or {c.observation.item_key for c in values}!=set(latest):
                valid=False; break
            for c in values:
                o=c.observation; new=latest[o.item_key]
                if o.facts==new.facts: continue
                if not _ordinary_advance(o,new): valid=False; break
                older.append((o.response_ref,o.object_ref))
            if not valid: break
        if valid: result.update(older)
    return frozenset(result)


def _current_source(source, fact, inv, policy, cp_dynamic, *, nv_recovery=False):
    if source.partition in inv.incomplete_partitions: return False
    if source.stream==('NV_DETAILS' if policy in _NV_POLICIES else 'CP_SHIPMENT_DETAIL'):
        return True
    if (policy in (_NV_EXTERNAL_POLICY,*_NV_CLAIM_STAGE_POLICIES) and source.stream=='NV_CONDITIONAL'
            and fact.status=='SHIPPED' and fact.confirmation=='YES' and fact.claim=='NONE'
            and fact.remaining_quantity is not None and fact.code is not None and fact.destination_ref is not None):
        return True
    if (policy in _NV_CANCEL_POLICIES and source.stream=='NV_CONDITIONAL'
            and fact.claim in ('PARTIAL_COMPLETED','FULL_COMPLETED')
            and fact.remaining_quantity is not None
            and (fact.claim=='FULL_COMPLETED' or fact.destination_ref is not None and fact.code is not None)):
        return True
    if (nv_recovery and source.stream=='NV_CONDITIONAL' and fact.status=='PAID' and fact.claim=='NONE'
            and fact.confirmation in ('NO','YES') and fact.remaining_quantity is not None
            and fact.destination_ref is not None and fact.code is not None):
        # R2 recovery only: this is the same full ordinary product-order
        # shape verified by _raw_facts/_nv_clear, not a changed-list marker.
        return True
    # Existing CP query contract: no redundant detail when full current list
    # proves the same ordinary paid-order progression. This new policy does
    # not authorize a shipped transition from list, regressions, or a claim
    # receipt discharge; those still require other evidence.
    return (cp_dynamic and fact.status=='PAID' and fact.code is not None
            and fact.destination_ref is not None and fact.initial_quantity is not None
            and fact.remaining_quantity is not None
            and ((source.stream=='CP_LIST_ACCEPT' and fact.confirmation=='NO')
                 or (source.stream=='CP_LIST_INSTRUCT' and fact.confirmation=='YES')))


def _nv_stage_superseded(inv,candidates,plan,stages,*,include_released=False,dispatch_check=False):
    """Prefer a later complete-scope detail which only enriches equal facts.

    Exact identity, same normalized facts, same current claim and compatible
    receipt fields are required. The dispatch policy also allows a later
    adequate direct detail to resolve a conflicting current paid source.
    All actual source bytes stay in the root.
    """
    from ._claim_stage_context import claim_evidence_enriches,claim_evidence_monotone
    refs={s.ref:s for s in inv.sources if s.item_key is not None}
    positions={p['partition_id']:i for i,p in enumerate(plan)}
    grouped={}; result=set()
    for c in candidates:
        o=c.observation; src=refs[(o.response_ref,o.object_ref)]
        grouped.setdefault(o.item_key,[]).append((src,c))
    for item,group in grouped.items():
        if item in inv.untrusted_items or item in inv.untrusted_deliveries: continue
        pos=max(positions[s.partition] for s,_ in group)
        last=[(s,c) for s,c in group if positions[s.partition]==pos]
        if len(last)!=1: continue
        src,new=last[0]; o=new.observation
        if src.stream!='NV_DETAILS' or src.partition in inv.incomplete_partitions: continue
        e=stages[_canonical(src.ref)]
        partial=(o.status,o.claim)==('PAID','PARTIAL_COMPLETED') and o.confirmation in (('YES','NO') if include_released else ('YES',))
        if not partial and not dispatch_check: continue
        if dispatch_check and e.get('dispatch_conflict'): continue
        for oldsrc,old in group:
            if positions[oldsrc.partition]>=pos: continue
            prev=old.observation; pe=stages[_canonical(oldsrc.ref)]
            compatible=((prev.facts==o.facts and claim_evidence_enriches(pe,e)) or
                ((prev.status,prev.confirmation,prev.claim)==('PAID','YES','PARTIAL_COMPLETED')
                 and _nv_reconfirm_advance(prev,o) and claim_evidence_monotone(pe,e)))
            if dispatch_check and pe.get('dispatch_conflict'):
                sufficient=(o.code is not None and o.destination_ref is not None and
                    o.confirmation in ('YES','NO') and o.remaining_quantity is not None and o.remaining_quantity>0)
                if sufficient and ((o.status=='PAID' and o.claim in ('NONE','PARTIAL_COMPLETED') and compatible)
                    or (o.status=='SHIPPED' and _nv_external_advance(prev,o))):
                    result.add(oldsrc.ref)
            elif partial and compatible:
                result.add(oldsrc.ref)
    return frozenset(result)


def _select(payload, domain):
    account=payload['account']; policy=payload['raw'].get('normalization_policy'); inv,candidates,routes=_from_payload(payload['raw_facts'],policy)
    if inv.account!=account: _fail()
    # Resolve history-dependent receipt gaps only against the verified prior
    # projection. Raw replay separately recomputes every gap from actual bytes.
    prior=_prior(account,domain)
    if policy in _CP_HISTORY_POLICIES:
        gaps=payload['raw_facts']['cancel_gaps']
        candidates=tuple(replace(c,dependencies=()) if (gap:=gaps.get(_canonical((c.observation.response_ref,c.observation.object_ref)))) is not None
            and not _confirmed_history_covers(prior.get(c.observation.item_key),c.observation,gap) else c for c in candidates)
    # Validate exact source/dependencies before assigning versions.
    known=tuple(payload['known_items']); dynamic=payload['raw'].get('dynamic_detail_policy') in (_NV_DYNAMIC_POLICY,_NV_RECOVERY_DYNAMIC_POLICY)
    cp_dynamic=payload['raw'].get('dynamic_detail_policy') in (_CP_DYNAMIC_POLICY,_CP_RECOVERY_DYNAMIC_POLICY)
    superseded=_cp_superseded(inv,candidates,payload['request_plan']) if cp_dynamic else (_nv_stage_superseded(inv,candidates,payload['request_plan'],payload['raw_facts']['claim_stages'],include_released=policy in _NV_RELEASE_POLICIES,dispatch_check=policy==_NV_DISPATCH_POLICY) if policy in _NV_RECONFIRM_POLICIES else frozenset())
    if cp_dynamic:
        # A failed targeted recheck must not authorize stale list facts for
        # that shipment. Preserve all original source links and scope results.
        failed={k for p in payload['request_plan'] if p['scope']['stream']=='CP_SHIPMENT_DETAIL' and p['partition_id'] in inv.incomplete_partitions for k in p['scope']['requested_ids']}
        inv=replace(inv,untrusted_deliveries=tuple(sorted(set(inv.untrusted_deliveries)|failed)))
    select_candidates(inv,candidates,known_items=known,prefer_complete_dependencies=dynamic,superseded_refs=superseded,
        resolve_claim_dependencies=policy in _CP_CANCEL_POLICIES)
    sources={s.ref:s for s in inv.sources if s.item_key is not None}
    grouped={}
    for c in candidates: grouped.setdefault(c.observation.item_key,[]).append(c)
    compared=[]
    for key,group in grouped.items():
        old=prior.get(key); active=[c for c in group if (c.observation.response_ref,c.observation.object_ref) not in superseded]
        if not active or len({c.observation.facts for c in active})!=1: continue
        first=active[0].observation
        if old is None: version=1
        elif old.facts==first.facts: version=old.version
        elif ((_nv_reconfirm_advance(old,first) if policy in _NV_RECONFIRM_POLICIES else _nv_external_advance(old,first) if policy in (_NV_EXTERNAL_POLICY,*_NV_CLAIM_STAGE_POLICIES) else _nv_post_confirm_advance(old,first) if policy==_NV_POST_CONFIRM_POLICY else _nv_cancel_advance(old,first) if policy==_NV_CANCEL_POLICY else _nv_ordinary_advance(old,first) if policy==_NV_ORDINARY_POLICY else _ordinary_advance(old,first)) and any(
                _current_source(sources[(c.observation.response_ref,c.observation.object_ref)],first,inv,policy,cp_dynamic,
                    nv_recovery=payload['raw'].get('dynamic_detail_policy')==_NV_RECOVERY_DYNAMIC_POLICY) for c in active)):
            version=old.version+1
        else: continue
        compared.extend(replace(c,observation=replace(c.observation,version=version)) for c in group)
    selection=select_candidates(inv,tuple(compared),known_items=known,prefer_complete_dependencies=dynamic,superseded_refs=superseded,
        resolve_claim_dependencies=policy in _CP_CANCEL_POLICIES)
    partition_ids=tuple(p['partition_id'] for p in payload['request_plan'])
    observations,groups,_=delivery_compositions(selection,partition_ids,routes=routes)
    stored={(p['partition_id'],i):a['stored'] for p in payload['raw']['partitions'] for i,a in enumerate(p['attempts']) if a['stored'] is not None}
    # Existing source coordinates -> durable actual occurrence, not a new ID.
    def durable(o):
        s=sources[(o.response_ref,o.object_ref)]; link=stored[(s.partition,s.attempt_index)]
        return replace(o,response_ref=_canonical([link['attempt_code'],link['sha256']]))
    observations=tuple(sorted((durable(o) for o in observations),key=lambda o:o.occurrence))
    groups=tuple(groups)
    chosen={o.item_key for o in observations}; pending=set(selection.unresolved_items)
    uncertain={o.item_key for o in observations if o.status=='UNKNOWN' or
               (o.status!='SHIPPED' and (o.claim=='UNKNOWN' or o.confirmation=='UNKNOWN' or o.remaining_quantity is None))}
    if policy==_NV_DISPATCH_POLICY:
        uncertain.update(e['item_key'] for ref,e in payload['raw_facts']['claim_stages'].items()
                         if e['dispatch_conflict'] and tuple(json.loads(ref)) not in superseded)
    uncertain.update(k for g in groups if not g.complete for k in g.item_keys)
    # Every actual source is retained separately in raw_facts. Parent order and
    # shipment references are not product IDs; claim/unknown relations stay open.
    claim_items={}
    if policy in _CP_CANCEL_POLICIES:
        for c in selection.winners:
            if c.observation.item_key not in chosen: continue
            for d in c.dependencies:
                if d.stream.startswith('CP_CLAIM_'): claim_items.setdefault(d,set()).add(c.observation.item_key)
    results=[]
    for plan in payload['request_plan']:
        pid=plan['partition_id']; links=[s for s in inv.sources if s.partition==pid]
        items=tuple(sorted({s.item_key for s in links if s.item_key is not None}.union(k for s in links for k in claim_items.get(s,()))))
        complete=pid not in inv.incomplete_partitions and not any(s in selection.unresolved_sources for s in links)
        if policy in _CP_CANCEL_POLICIES and any(s.stream.startswith('CP_CLAIM_') and s not in claim_items for s in links): complete=False
        complete=complete and set(items)<=chosen and not set(items)&(pending|uncertain)
        # Nonempty order/shipment-only result is not proof of item normalization.
        if links and not items: complete=False
        results.append(dict(partition_id=pid,actual_scope=plan['scope'],boundary_conversion=plan['boundary_conversion'],
            state='SUCCESS' if complete else 'PARTIAL',item_keys=items))
    return json.loads(_canonical(dict(observations=[asdict(o) for o in observations],groups=[asdict(g) for g in groups],
        expected_items=selection.expected_items,partition_results=results)))


class CaptureV3:
    """Canonical root, explicit v3; legacy decoder is never used for this root."""
    def __init__(self,text):
        self._text=text
        d=json.loads(text); self._data=d
        if _canonical(d)!=text or set(d)!={'acquisition_contract','account','capture_id','acquired_at','acquisition_day','known_items',
                'request_plan','raw','raw_facts','observations','groups','expected_items','partition_results'} or d['acquisition_contract']!=3: _fail()
        p=parse_identifier(d['raw']['execution']); self.account=d['account']
        if p.kind is not IdentifierKind.EXECUTION or p.work_kind is not WorkKind.Q or p.account_code!=self.account or d['capture_id']!=d['raw']['execution']: _fail()
        if 'normalization_policy' in d['raw'] and not _valid_normalization(d['raw']['normalization_policy'],self.account): _fail()
        self.acquired_at=datetime.fromisoformat(d['acquired_at']); self.acquisition_day=self.acquired_at.astimezone(KST).date()
        if self.acquisition_day!=p.work_date or d['acquisition_day']!=p.work_date.isoformat() or d['raw']['acquired_at']!=d['acquired_at']: _fail()
        self.known_items=tuple(d['known_items']); self.expected_items=tuple(d['expected_items'])
        if self.known_items!=_items(self.known_items) or self.expected_items!=_items(self.expected_items) or not set(self.known_items)<=set(self.expected_items): _fail()
        self.request_plan=tuple(_CapturePartitionV2(p['partition_id'],_scope_from_payload_v2(p['scope']),p['boundary_conversion']) for p in d['request_plan'])
        if 'dynamic_detail_policy' in d['raw'] and not _valid_dynamic(d['raw']['dynamic_detail_policy'],d['raw'].get('normalization_policy'),self.account,self.request_plan): _fail()
        if not self.request_plan or tuple(p.partition_id for p in self.request_plan)!=_items(tuple(p.partition_id for p in self.request_plan)) or any(p.scope.account!=self.account or p.boundary_conversion!=_CONVERSION for p in self.request_plan): _fail()
        self.observations=tuple(Observation(**o) for o in d['observations'])
        for o in self.observations: _validate_observation(o)
        if len({o.item_key for o in self.observations})!=len(self.observations) or any(o.account!=self.account or o.item_key not in self.expected_items for o in self.observations): _fail()
        self.groups=tuple(DeliveryComposition(**dict(g,item_keys=tuple(g['item_keys']))) for g in d['groups'])
        self.partition_results=tuple(SimpleNamespace(partition_id=r['partition_id'],actual_scope=_scope_from_payload_v2(r['actual_scope']),state=r['state']) for r in d['partition_results'])
        if tuple(r.partition_id for r in self.partition_results)!=tuple(p.partition_id for p in self.request_plan) or any(r.actual_scope!=p.scope or r.state not in ('SUCCESS','PARTIAL') for r,p in zip(self.partition_results,self.request_plan)): _fail()
    def __eq__(self,other):
        if type(other) is not CaptureV3: return NotImplemented
        return self._text==other._text

    def require_current_day(self,account,work_day,*,as_of):
        from ._day_start_capture import _FiniteCapture
        _FiniteCapture.require_current_day(self,account,work_day,as_of=as_of)
        if _aware(datetime.fromisoformat(self._data['raw']['verified_at']))>_aware(as_of):
            raise ValueError('CAPTURE_DAY_OR_ACCOUNT_MISMATCH')

    @property
    def canonical(self): return self._text
    @property
    def sha256(self): return _digest(self._text)
    @property
    def missing_items(self): return tuple(sorted(set(self.expected_items)-{o.item_key for o in self.observations}))
    def batch_for(self,selected_partition_ids,start_position):
        selected=tuple(p.partition_id for p in self.request_plan)
        if selected_partition_ids!=selected: raise ValueError('CAPTURE_V3_FULL_ROOT_REQUIRED')
        _int(start_position,0); _int(start_position+1)
        return dict(acquisition_contract=3,capture_sha256=self.sha256,selected_partition_ids=selected,start_position=start_position,
                    end_position=start_position+1,expected_items=self.expected_items,observations=[asdict(o) for o in self.observations])
    def validate_prior(self,domain,groups):
        try: expected=_select(self._data,domain)
        except (KeyError,TypeError,AttributeError,IndexError,OverflowError) as exc:
            raise ValueError('RAW_BACKED_CAPTURE_V3_MISMATCH') from exc
        if any(self._data[k]!=v for k,v in expected.items()) or tuple(groups)!=self.groups: _fail()
    def selected_claim_stage_evidence(self):
        """Evidence for the exact selected durable occurrence only.

        Call after raw replay and validate_prior; this projection is not a
        claim-stage permission. Never use the observation's facts/version to
        join evidence from another receipt or an earlier selected occurrence.
        """
        d=self._data; policy=d['raw'].get('normalization_policy')
        if policy not in _NV_CLAIM_STAGE_POLICIES: return {}
        inv,_,_=_from_payload(d['raw_facts'],policy)
        stages=d['raw_facts']['claim_stages']
        stored={(p['partition_id'],i):a['stored'] for p in d['raw']['partitions']
                for i,a in enumerate(p['attempts']) if a['stored'] is not None}
        by_occurrence={}
        for source in inv.sources:
            key=_canonical(source.ref)
            if key not in stages: continue
            link=stored.get((source.partition,source.attempt_index))
            if link is None or link['sha256']!=source.digest: _fail()
            occurrence=(self.account,_canonical([link['attempt_code'],link['sha256']]),source.ref[1])
            if occurrence in by_occurrence: _fail()
            by_occurrence[occurrence]=(source,key)
        selected={}
        for o in self.observations:
            match=by_occurrence.get(o.occurrence)
            if match is None: _fail()
            source,key=match
            if (source.order_key,source.item_key,source.delivery_key)!=(o.order_key,o.item_key,o.item_key): _fail()
            # Return a detached copy. The verified Capture remains immutable.
            selected[o.occurrence]=json.loads(_canonical(stages[key]))
        return selected

    def coverage_results(self,outcomes):
        # A technically complete response is not a completed business scope.
        return [dict(r,state='SUCCESS' if r['state']=='SUCCESS' and all(outcomes.get(k) in _COVERAGE_OK_V2 for k in r['item_keys']) else 'PARTIAL') for r in self._data['partition_results']]
    def completed_scopes(self,outcomes):
        return tuple(p.scope for p,r in zip(self.request_plan,self.coverage_results(outcomes)) if r['state']=='SUCCESS')


def related_legacy_claim_evidence(sql,reader,account,prior,wanted):
    """Only earlier selected Coverage occurrences, never arbitrary raw rows.

    The enclosing verifier replays the original immutable capture and artifact
    chain. Re-read only relevant selected legacy objects, binding exact digest,
    response occurrence, account, parent/item/delivery and normalized quantity.
    This is a transient projection, not a new historical context or permission.
    """
    from ._day_start_capture import _applied_roots
    from .channel_reads import _unique_object, _reject_constant
    contextual={tuple(e['occurrence']) for d in prior for e in d.get('claim_stage_context',())}
    observed={tuple(r[:3]):r[3] for r in sql.execute('SELECT account,response_ref,object_ref,item_key FROM order_observations WHERE account=?',(account,))[0]}
    relevant={tuple(ref) for d in prior for ref in d['occurrences']
              if tuple(ref) not in contextual and observed.get(tuple(ref)) in wanted}
    if not relevant: return ()
    roots={execution:cap for cap,execution in _applied_roots(sql,account,schema_version=7).values()}
    result=[];seen=set()
    for detail in prior:
        execution=detail['execution']; cap=roots.get(execution)
        if not isinstance(cap,CaptureV3): continue
        if detail['capture_sha256']!=cap.sha256: _fail()
        obs=[o for o in cap.observations if o.occurrence in relevant and o.occurrence not in seen and list(o.occurrence) in detail['occurrences']]
        if not obs: continue
        d=cap._data; policy=d['raw'].get('normalization_policy')
        if policy not in _NV_POLICIES: continue
        inv,_,_=_from_payload(d['raw_facts'],policy)
        stored={(p['partition_id'],i):a for p in d['raw']['partitions'] for i,a in enumerate(p['attempts']) if a['stored'] is not None}
        sources={}
        for source in inv.sources:
            if source.item_key is None or source.stream not in ('NV_CONDITIONAL','NV_DETAILS'): continue
            a=stored.get((source.partition,source.attempt_index))
            if a is None or a['stored']['sha256']!=source.digest: _fail()
            link=a['stored']; key=(account,_canonical([link['attempt_code'],link['sha256']]),source.ref[1])
            if key in sources: _fail()
            sources[key]=(source,a)
        # One local read/parse per related raw response, not per line.
        bodies={}
        def read_source(source,a):
            link=a['stored']; key=link['attempt_code']
            if key not in bodies:
                rows=sql.execute('SELECT * FROM request_attempts WHERE execution=? AND attempt_code=?',(execution,key))[0]
                if len(rows)!=1: _fail()
                r=rows[0]
                if (r[6],r[9],r[10],r[7],r[8])!=('STORED','ORIGINAL',link['raw_ref'],link['sha256'],link['byte_count']): _fail()
                body,_=reader._read(r[10])
                if len(body)!=r[8] or hashlib.sha256(body).hexdigest()!=r[7]: _fail()
                bodies[key]=json.loads(body,object_pairs_hook=_unique_object,parse_constant=_reject_constant)
            doc=bodies[key]; row=_at(doc,source.path); envelope=_at(doc,source.path[:-1])
            if (envelope.get('order',{}).get('orderId'),row.get('productOrderId'))!=(source.order_key,source.item_key): _fail()
            return _nv_claim_stage_evidence(row,envelope,source,received_at=a['received_at']),row,envelope
        for o in obs:
            seen.add(o.occurrence)
            if o.confirmation!='YES' and o.claim not in ('PARTIAL_COMPLETED','FULL_COMPLETED'): continue
            if o.occurrence not in sources: _fail()
            source,a=sources[o.occurrence]
            if (source.order_key,source.item_key,source.delivery_key)!=(o.order_key,o.item_key,o.item_key): _fail()
            if source.partition in inv.incomplete_partitions or o.item_key in inv.untrusted_items or o.item_key in inv.untrusted_deliveries: continue
            e,row,envelope=read_source(source,a)
            if e['place_order_status']!=('OK' if o.confirmation=='YES' else 'NOT_YET' if o.confirmation=='NO' else 'CANCEL'): continue
            if (e['initial_quantity'],e['remaining_quantity'])!=(o.initial_quantity,o.remaining_quantity): continue
            if o.claim in ('PARTIAL_COMPLETED','FULL_COMPLETED') and _nv_completed_cancel(row,envelope,post_confirmation=True)!=(o.claim,o.remaining_quantity): continue
            # Older selection could collapse equal normalized facts with
            # different receipts. Such an ambiguous observation must not be
            # promoted to positive receipt evidence by this new policy.
            from ._claim_stage_context import claim_evidence_enriches
            for ref,(other,attempt) in sources.items():
                if ref==o.occurrence or other.item_key!=o.item_key: continue
                other_e,_,_=read_source(other,attempt)
                if not (claim_evidence_enriches(e,other_e) or claim_evidence_enriches(other_e,e)):
                    e['evidence_conflict']=True
                    if other_e['place_order_status']!=e['place_order_status'] or (other_e['place_order_at'] is not None and other_e['place_order_at']!=e['place_order_at']):
                        e['place_order_at']=None
            result.append(dict(execution=execution,entry=dict(occurrence=list(o.occurrence),evidence=e,
                received_at=_time(a['received_at']).isoformat(),normalized_claim=o.claim)))
    return tuple(result)


def build_capture(read,vendor_id,domain):
    account=parse_identifier(read.execution).account_code
    gaps={}; stages={}
    inv,candidates,routes=_raw_facts(account,read.partitions,read.normalization_policy,cancel_gaps=gaps,claim_stages=stages)
    payload=json.loads(_canonical(dict(acquisition_contract=3,account=account,capture_id=read.execution,
        acquired_at=read.acquired_at.isoformat(),acquisition_day=read.acquired_at.astimezone(KST).date().isoformat(),
        known_items=read.known_items,request_plan=[_partition_payload_v2(p) for p in read.plan],raw=_raw_manifest(read,vendor_id),
        raw_facts=_inventory_payload(inv,candidates,routes,read.normalization_policy,cancel_gaps=gaps,claim_stages=stages))))
    payload.update(_select(payload,domain))
    return CaptureV3(_canonical(payload))


def decode_capture_v3(text,digest):
    if type(text) is not str or _digest(text)!=digest: _fail()
    try: return CaptureV3(text)
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError) as exc: raise ValueError('RAW_BACKED_CAPTURE_V3_MISMATCH') from exc


def _verify_raw_capture(sql,reader,capture,execution,*,raw_rows=None):
    """Rebuild reader results from existing stored bytes; no API call.

    Used before dispatch AND during full artifact verification (including
    backup copies). The raw row itself, not a caller-provided file path, locates
    the response. A no-response transport failure cannot complete a scope.
    """
    from ._day_start_capture import _query_start_scopes_v2
    d=capture._data; raw=d['raw']; p=parse_identifier(execution)
    policy=raw.get('normalization_policy'); dynamic=raw.get('dynamic_detail_policy')
    keys={'execution','vendor_id','query_cutoff','acquired_at','verified_at','partitions'}
    if policy is not None: keys.add('normalization_policy')
    if dynamic is not None: keys.add('dynamic_detail_policy')
    if policy in _NV_HISTORY_POLICIES: keys.add('prior_claim_evidence')
    if set(raw)!=keys or raw['execution']!=execution or p.account_code!=capture.account: _fail()
    cutoff=_aware(datetime.fromisoformat(raw['query_cutoff'])); acquired=_aware(datetime.fromisoformat(raw['acquired_at'])); verified=_aware(datetime.fromisoformat(raw['verified_at']))
    if not cutoff<=acquired<=verified or any(t.astimezone(KST).date()!=p.work_date for t in (acquired,verified)): _fail()
    # Existing applied Q order establishes chronology; historical replay stops
    # at this execution, not at later roots. Cutoff is a query bound, not a
    # fact timestamp, so earlier requested ranges remain valid.
    previous=None
    for text, in sql.execute("""SELECT r.plan_json FROM operation_registry r JOIN audit_trail a ON a.operation_id=r.operation_id
        WHERE r.state='APPLIED' AND a.reason='FINISH_QUERY_CYCLE' AND json_type(r.plan_json,'$.args.capture_v3')='object' ORDER BY a.audit_id""")[0]:
        older=json.loads(text)['args']['capture_v3']['raw']
        if older['execution']==execution: break
        if parse_identifier(older['execution']).account_code==capture.account:
            previous=_aware(datetime.fromisoformat(older['verified_at']))
    if previous is not None and acquired<previous: _fail()
    declared=_query_start_scopes_v2(sql,capture.account).get(execution)
    base=_declared_base(declared,capture.request_plan,capture.known_items,cutoff,policy,dynamic)
    if raw_rows is None: raw_rows=sql.execute('SELECT * FROM request_attempts WHERE execution=?',(execution,))[0]
    rows={(r[1],r[2]):r for r in raw_rows if r[0]==execution}; results=[]; last=None
    if tuple(x['partition_id'] for x in raw['partitions'])!=tuple(x.partition_id for x in capture.request_plan): _fail()
    for plan,part in zip(capture.request_plan,raw['partitions']):
        if _pieces(plan.scope,cutoff)!=(plan.scope,): _fail()
        if set(part)!={'partition_id','attempts'}: _fail()
        attempts=part['attempts']; index=0
        def replay(request):
            nonlocal index,last
            if index>=len(attempts): _fail()
            n=index; index+=1; a=attempts[n]; key=_request_key(request)
            if set(a)!={'request_key','error','status','received_at','stored'} or key!=a['request_key']: _fail()
            if a['stored'] is None:
                if a['status'] is not None or a['received_at'] is not None or a['error']!='TRANSPORT_ERROR': _fail()
                raise TransportError('RECORDED_TRANSPORT_ERROR')
            link=StoredAttempt(**a['stored']); row=rows.pop((key,link.attempt_key),None)
            if row is None or row[6]!='STORED' or row[9]!='ORIGINAL' or (row[5],row[10],row[7],row[8])!=(link.attempt_code,link.raw_ref,link.sha256,link.byte_count): _fail()
            if (link.partition_id,link.index,link.request_key)!=(plan.partition_id,n,key): _fail()
            received=datetime.fromisoformat(a['received_at']); instant=_aware(received)
            if not cutoff<=instant<=acquired or instant.astimezone(KST).date()!=p.work_date or last is not None and instant<last or previous is not None and instant<previous: _fail()
            last=instant
            body,_=reader._read(row[10])
            if len(body)!=row[8] or hashlib.sha256(body).hexdigest()!=row[7] or type(a['status']) is not int: _fail()
            response=Response(a['status'],body,received)
            if link.attempt_key!=_attempt_key(plan.partition_id,n,key,response): _fail()
            if len(row)==13:
                from ._channel_provenance import verify_provenance,encode_provenance
                if (verify_provenance(row[12],execution,declared,key,link.attempt_key,body)!=(request,response) or
                        row[12]!=encode_provenance(declared,plan.partition_id,n,request,response)): _fail()
            return response
        adapter=CoupangReads(capture.account,raw['vendor_id'],replay) if capture.account.startswith('CP') else NaverReads(capture.account,replay)
        result=_read_partition(adapter,plan.scope)
        if index!=len(attempts) or [a.error for a in result.attempts]!=[a['error'] for a in attempts]: _fail()
        results.append((plan.partition_id,result))
    if rows: _fail()
    from ._channel_acquisition import _claim_planner_prior
    prior=_claim_planner_prior(sql,capture.account,execution) if policy in _NV_RECONFIRM_POLICIES else ()
    if policy in _NV_HISTORY_POLICIES:
        from ._channel_acquisition import _claim_history_items
        from ._claim_stage_context import prior_with_raw_evidence
        evidence=related_legacy_claim_evidence(sql,reader,capture.account,prior,
            _claim_history_items(capture.account,results[:len(base)],capture.known_items))
        if raw['prior_claim_evidence']!=list(evidence): _fail()
        prior=prior_with_raw_evidence(prior,evidence)
    _verify_dynamic_plan(capture.account,base,capture.request_plan,tuple(results),dynamic,known_items=capture.known_items,normalization=policy,prior=prior)
    gaps={}; stages={}
    inv,candidates,routes=_raw_facts(capture.account,tuple(results),policy,cancel_gaps=gaps,claim_stages=stages)
    if _inventory_payload(inv,candidates,routes,policy,cancel_gaps=gaps,claim_stages=stages)!=d['raw_facts']: _fail()
    return True


def verify_raw_capture(sql,reader,capture,execution,*,raw_rows=None):
    try: return _verify_raw_capture(sql,reader,capture,execution,raw_rows=raw_rows)
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError) as exc:
        raise ValueError('RAW_BACKED_CAPTURE_V3_MISMATCH') from exc

def verify_applied_raw_captures(sql,reader,raw_rows):
    for text, in sql.execute("SELECT plan_json FROM operation_registry WHERE state='APPLIED' AND json_type(plan_json,'$.args.capture_v3')='object'")[0]:
        args=json.loads(text)['args']
        capture=decode_capture_v3(_canonical(args['capture_v3']),args['capture_sha256'])
        verify_raw_capture(sql,reader,capture,args['execution'],raw_rows=raw_rows)
    if any(len(r)==13 and r[12] is not None for r in raw_rows):
        from ._channel_provenance import pending_naver_discoveries
        pending_naver_discoveries(sql,reader,raw_rows=raw_rows)
        from ._channel_provenance import pending_coupang_discoveries
        pending_coupang_discoveries(sql,reader,raw_rows=raw_rows)
