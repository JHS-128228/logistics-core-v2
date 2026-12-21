"""R2 context candidate over the existing verified Capture/Coverage prefix.

Not an authorization: all existing R04 checks still apply. Only the versioned
context candidate writes this projection. Legacy coverage is never rewritten.
"""
from collections import defaultdict
import json

from ._channel_acquisition import _NV_CLAIM_CONTEXT_POLICY, _NV_RECONFIRM_POLICIES, _NV_CLAIM_RELEASE_POLICY, _NV_RELEASE_POLICIES, _NV_CLAIM_HISTORY_POLICY, _NV_HISTORY_POLICIES, _NV_DISPATCH_POLICY
from .operation_store import _canonical
from .channel_reads import _time


def _derive(current, previous, unknown_confirmation, *, applicable, source_conflict=False, released=False, preconfirmed=()):
    """Combine related exact receipt evidence, retaining only necessary refs."""
    e=current['evidence']; epoch=e['place_order_at']; observed=current['received_at']
    epochs=[]; records={}; conflict=e['evidence_conflict'] or source_conflict
    if e['place_order_status']=='OK':
        if epoch and epoch<=observed: epochs.append((epoch,current['occurrence']))
        else: unknown_confirmation=True

    def add(entry):
        nonlocal conflict
        v=entry['evidence']
        if (v['order_key'],v['item_key'],v['delivery_key'])!=(e['order_key'],e['item_key'],e['delivery_key']):
            conflict=True; return
        if v['evidence_conflict'] or v['initial_quantity'] is None: return
        if v['initial_quantity']!=e['initial_quantity']:
            conflict=True; return
        for receipt,r in v['claims'].items():
            old=records.get(receipt)
            if old is None:
                records[receipt]={'record':dict(r),'sources':[entry['occurrence']]}
            else:
                if any(old['record'][k] is not None and r[k] is not None and old['record'][k]!=r[k] for k in r):
                    conflict=True; continue
                # Repeated identical observations do not grow the references.
                missing=[k for k,value in r.items() if old['record'][k] is None and value is not None]
                for k in missing: old['record'][k]=r[k]
                if missing and entry['occurrence'] not in old['sources']: old['sources'].append(entry['occurrence'])

    # Prefer actual current evidence. Prior independently confirmed receipts
    # can fill a missing part of the cumulative deduction, but contradictory
    # receipts must not be made equivalent by equal quantity or facts/version.
    add(current)
    for entry in previous:
        v=entry['evidence']
        if entry['received_at']>observed:
            conflict=True; continue
        if (v['order_key'],v['delivery_key'])!=(e['order_key'],e['delivery_key']):
            conflict=True; continue
        if v['place_order_status']=='OK':
            if v['place_order_at'] is None or v['place_order_at']>entry['received_at']:
                unknown_confirmation=True
            else: epochs.append((v['place_order_at'],entry['occurrence']))
        # Old records that did not actually establish completed receipts are
        # not positive evidence for the current deduction.
        if v['claim_status']=='CANCEL_DONE' and entry['normalized_claim'] in ('PARTIAL_COMPLETED','FULL_COMPLETED'):
            add(entry)
    first=min(epochs) if epochs else (None,None)
    earliest=first[0]
    deduction=(e['initial_quantity']-e['remaining_quantity'] if e['initial_quantity'] is not None and e['remaining_quantity'] is not None else None)
    # If an earlier YES root lacked the epoch, an actually completed related
    # receipt observed unconfirmed before any recorded YES and before the known
    # confirmation is sufficient. Do not pretend the missing epoch was restored.
    proof={}
    if unknown_confirmation and earliest is not None and not conflict:
        for entry in preconfirmed:
            v=entry['evidence']
            if (v['place_order_status']!='NOT_YET' or v['evidence_conflict'] or
                    (v['order_key'],v['item_key'],v['delivery_key'],v['initial_quantity'])!=(e['order_key'],e['item_key'],e['delivery_key'],e['initial_quantity']) or
                    entry['normalized_claim'] not in ('PARTIAL_COMPLETED','FULL_COMPLETED') or
                    entry['received_at']>=earliest): continue
            for receipt,r in v['claims'].items():
                if (receipt in records and r==records[receipt]['record'] and r['requested_at'] is not None and
                        r['completed_at'] is not None and r['requested_at']<=r['completed_at']<=entry['received_at']):
                    proof.setdefault(receipt,entry['occurrence'])
        if set(proof)!=set(records): proof={}
    stage='NOT_APPLICABLE'
    if applicable:
        stage='UNRESOLVED'
        if (not conflict and (not unknown_confirmation or bool(proof)) and earliest is not None and (released or (epoch is not None and epoch<=observed))
                and e['claim_status']=='CANCEL_DONE' and deduction is not None
                and 0<deduction<e['initial_quantity'] and e['current_claim_id'] in e['claims']
                and sum(v['record']['quantity'] for v in records.values())==deduction
                and all((r:=v['record'])['requested_at'] is not None and r['completed_at'] is not None
                        and r['requested_at']<=r['completed_at']<earliest for v in records.values())):
            stage='COMPLETE_BEFORE_KNOWN_CONFIRMATIONS'
    result=dict(current,earliest_confirmed_at=earliest,confirmation_basis=first[1],
            unknown_confirmation_epoch=unknown_confirmation,related_claims=records,
            evidence_conflict=conflict,stage=stage)
    if proof and stage=='COMPLETE_BEFORE_KNOWN_CONFIRMATIONS': result['preconfirmation_basis']=proof
    return result


def claim_evidence_enriches(old,new):
    """A later exact response may fill omissions, never erase a contradiction."""
    exact=('order_key','item_key','delivery_key','place_order_status','current_claim_id',
           'claim_status','initial_quantity','remaining_quantity')
    if (old['evidence_conflict'] or new['evidence_conflict'] or
            any(old[k]!=new[k] for k in exact) or
            (old['place_order_at'] is not None and old['place_order_at']!=new['place_order_at']) or
            not set(old['claims'])<=set(new['claims'])):
        return False
    return all(all(value is None or new['claims'][receipt][k]==value for k,value in rec.items())
               for receipt,rec in old['claims'].items())


def claim_evidence_monotone(old,new):
    """A later exact partial-cancel state includes all earlier receipt facts."""
    if (old['remaining_quantity'] is None or new['remaining_quantity'] is None or
            not 0<new['remaining_quantity']<old['remaining_quantity'] or
            old['current_claim_id']==new['current_claim_id'] or
            old['current_claim_id'] not in new['claims'] or new['current_claim_id'] not in new['claims']):
        return False
    # Retained receipt IDs and all nonmissing fields must still agree. Earlier
    # confirmation date must not disappear or change; no epoch reset here.
    previous=dict(old,remaining_quantity=new['remaining_quantity'],current_claim_id=new['current_claim_id'])
    return claim_evidence_enriches(previous,new)


def stage_needs_detail(current,history,*,released=False):
    """Ask only for missing stage facts, not for proof of all past executions.

    A known new/post-confirmation claim or a real contradiction is already a
    protective decision. A detail lookup is for solvable omissions only.
    """
    d=_derive(current,history,False,applicable=True,released=released)
    if d['stage']=='COMPLETE_BEFORE_KNOWN_CONFIRMATIONS' or d['evidence_conflict']:
        return False
    e=d['evidence']; first=d['earliest_confirmed_at']
    if e['initial_quantity'] is None or e['remaining_quantity'] is None: return True
    records=[v['record'] for v in d['related_claims'].values()]
    if first and any(r['requested_at'] is not None and r['requested_at']>=first or
                     r['completed_at'] is not None and r['completed_at']>=first for r in records):
        return False
    total=sum(r['quantity'] for r in records); deduction=e['initial_quantity']-e['remaining_quantity']
    if total>deduction: return False
    return ((not released and (e['place_order_at'] is None or first is None)) or e['current_claim_id'] not in d['related_claims']
            or total<deduction or any(r['requested_at'] is None or r['completed_at'] is None for r in records))


def prior_with_raw_evidence(prior, evidence):
    """Transient prior context for derivation only; never mutate old Coverage."""
    by_execution={d['execution']:d for d in prior}; additions=defaultdict(list)
    seen={tuple(e['occurrence']) for d in prior for e in d.get('claim_stage_context',())}
    for record in evidence:
        execution=record['execution']; entry=record['entry']; ref=tuple(entry['occurrence'])
        if execution not in by_execution or list(ref) not in by_execution[execution]['occurrences'] or ref in seen:
            raise ValueError('CLAIM_STAGE_LEGACY_OCCURRENCE_MISMATCH')
        seen.add(ref); additions[execution].append(entry)
    return tuple(dict(d,claim_stage_context=[*d.get('claim_stage_context',()),*additions[d['execution']]])
                 if additions[d['execution']] else d for d in prior)


def coverage_claim_context(capture, domain, prior):
    """Derive once per Q, from exact selected occurrences and ordered history.

    The caller must verify the Capture against raw bytes and prior selection.
    Semantic replay recomputes this value; it never trusts the stored result
    as a release permission. Legacy/evidence-only Capture bytes are unchanged.
    """
    data=getattr(capture,'_data',{})
    policy=data.get('raw',{}).get('normalization_policy')
    if policy not in (_NV_CLAIM_CONTEXT_POLICY,*_NV_RECONFIRM_POLICIES):
        return None
    reconfirm=policy in _NV_RECONFIRM_POLICIES
    if policy in _NV_HISTORY_POLICIES: prior=prior_with_raw_evidence(prior,data['raw']['prior_claim_evidence'])
    selected=capture.selected_claim_stage_evidence()
    times={_canonical([a['stored']['attempt_code'],a['stored']['sha256']]):_time(a['received_at']).isoformat()
            for p in data['raw']['partitions'] for a in p['attempts'] if a['stored'] is not None}
    wanted={o.item_key for o in capture.observations}
    history=defaultdict(list); covered=set(); seen=set()
    for detail in prior:
        for entry in detail.get('claim_stage_context',()):
            ref=tuple(entry['occurrence']); e=entry['evidence']
            if e['item_key'] not in wanted or ref in seen: continue
            seen.add(ref); covered.add(ref); history[e['item_key']].append(entry)
    unknown=set(); yes_positions=defaultdict(list)
    positions={}
    if reconfirm:
        for i,detail in enumerate(prior):
            for ref in detail.get('occurrences',()):
                positions.setdefault(tuple(ref),i)
        for key,entries in history.items():
            for entry in entries:
                if entry['evidence']['place_order_status']=='OK':
                    yes_positions[key].append(positions.get(tuple(entry['occurrence']),-1))
    for row in domain['order_observations']:
        if row[3] in wanted and tuple(row[:3]) not in covered:
            o=json.loads(row[4])
            if o['confirmation']=='YES':
                unknown.add(row[3])
                if reconfirm: yes_positions[row[3]].append(positions.get(tuple(row[:3]),-1))
    # Equal normalized facts can conceal conflicting receipts in the same Q.
    # Do not choose an arbitrary source as a positive stage classification.
    per_item=defaultdict(list)
    stages=data['raw_facts']['claim_stages']; superseded=frozenset()
    if reconfirm:
        from ._channel_capture_v3 import _from_payload,_nv_stage_superseded
        inv,candidates,_=_from_payload(data['raw_facts'],policy)
        superseded=_nv_stage_superseded(inv,candidates,data['request_plan'],stages,include_released=policy in _NV_RELEASE_POLICIES,dispatch_check=policy==_NV_DISPATCH_POLICY)
    for ref,evidence in stages.items():
        if tuple(json.loads(ref)) not in superseded:
            per_item[evidence['item_key']].append(evidence)
    result=[]
    earlier=context_index(prior)
    for o in capture.observations:
        e=selected[o.occurrence]
        other=per_item[o.item_key]
        source_conflict=any(v['current_claim_id']!=e['current_claim_id'] or
            v['place_order_at']!=e['place_order_at'] or v['place_order_status']!=e['place_order_status'] or
            v['claim_status']!=e['claim_status'] or v['evidence_conflict'] or
            bool(set(v['claims'])-set(e['claims'])) or
            any(any(r[k] is not None and e['claims'][receipt][k] is not None and r[k]!=e['claims'][receipt][k]
                    for k in r) for receipt,r in v['claims'].items() if receipt in e['claims'])
            for v in other)
        if o.occurrence in earlier:
            saved=earlier[o.occurrence]
            if saved['evidence']!=e or saved['received_at']!=times[o.response_ref]:
                raise ValueError('CLAIM_STAGE_OCCURRENCE_CONFLICT')
            result.append(saved)
            continue
        released=(reconfirm and (o.status,o.confirmation,o.claim)==('PAID','NO','PARTIAL_COMPLETED')
                  and (o.item_key in unknown or any(v['evidence']['place_order_status']=='OK' for v in history[o.item_key])))
        first_yes=min(yes_positions[o.item_key],default=len(prior)) if reconfirm else -1
        preconfirmed=tuple(v for v in history[o.item_key] if 0<=positions.get(tuple(v['occurrence']),-1)<first_yes) if reconfirm else ()
        derived=_derive({'occurrence':list(o.occurrence),'evidence':e,'received_at':times[o.response_ref],
                               'normalized_claim':o.claim},
                    history[o.item_key],o.item_key in unknown,
                    applicable=released or (o.status,o.confirmation,o.claim)==('PAID','YES','PARTIAL_COMPLETED'),
                    source_conflict=source_conflict,released=released,preconfirmed=preconfirmed)
        if policy==_NV_DISPATCH_POLICY:
            derived['dispatch_conflict']=any(v.get('dispatch_conflict',False) for v in other)
        result.append(derived)
    return result


def context_index(details, current=None):
    """Exact occurrence lookup from an already validated chronological prefix."""
    result={}
    for entries in (d.get('claim_stage_context',()) for d in details):
        for entry in entries:
            key=tuple(entry['occurrence'])
            if result.setdefault(key,entry)!=entry:
                raise ValueError('CLAIM_STAGE_OCCURRENCE_CONFLICT')
    for entry in current or ():
        key=tuple(entry['occurrence'])
        if result.setdefault(key,entry)!=entry:
            raise ValueError('CLAIM_STAGE_OCCURRENCE_CONFLICT')
    return result


def domain_context_index(domain, current=None):
    return context_index((json.loads(r[7]) for r in domain['order_coverage']),current)


def current_dispatch_conflict(o,contexts):
    """Only current verified occurrence context, never a historical latch."""
    c=contexts.get(o.occurrence) if contexts else None
    return bool(c and c.get('dispatch_conflict'))


def allows_historical_partial(o, contexts):
    """Narrow fact predicate; not a dispatch or release authorization."""
    if not contexts or not o.account.startswith('NV') or (o.status,o.confirmation,o.claim)!=('PAID','YES','PARTIAL_COMPLETED'):
        return False
    c=contexts.get(o.occurrence)
    if not c or c['stage']!='COMPLETE_BEFORE_KNOWN_CONFIRMATIONS' or c['evidence_conflict'] or (c['unknown_confirmation_epoch'] and not c.get('preconfirmation_basis')):
        return False
    e=c['evidence']
    return (tuple(c['occurrence'])==o.occurrence and (e['order_key'],e['item_key'],e['delivery_key'])==(o.order_key,o.item_key,o.item_key)
            and (e['initial_quantity'],e['remaining_quantity'])==(o.initial_quantity,o.remaining_quantity)
            and e['place_order_status']=='OK' and e['claim_status']=='CANCEL_DONE' and c['normalized_claim']==o.claim)


def protects_released_partial(o, contexts):
    """A previously confirmed claim does not become safe on confirmation release."""
    if not contexts or not o.account.startswith('NV') or (o.status,o.confirmation,o.claim)!=('PAID','NO','PARTIAL_COMPLETED'):
        return False
    c=contexts.get(o.occurrence)
    return bool(c and c['stage']=='UNRESOLVED')


def same_claim_stage(a,b,contexts):
    """An equal normalized fact/version is not an equal claim-stage fact."""
    if current_dispatch_conflict(a,contexts) or current_dispatch_conflict(b,contexts): return False
    # The new reconfirmation policy also carries a meaningful stage on a
    # released partial order with a known earlier confirmation. Frozen/close
    # comparison must not treat a new receipt as the same earlier NO fact.
    def released_context(o):
        c=contexts.get(o.occurrence) if contexts else None
        return c if (c and (o.status,o.confirmation,o.claim)==('PAID','NO','PARTIAL_COMPLETED') and c['stage']!='NOT_APPLICABLE') else None
    ca,cb=released_context(a),released_context(b)
    if ca or cb:
        if not ca or not cb or any(c['stage']!='COMPLETE_BEFORE_KNOWN_CONFIRMATIONS' or c['evidence_conflict'] or (c['unknown_confirmation_epoch'] and not c.get('preconfirmation_basis')) for c in (ca,cb)):
            return False
        return (ca['evidence']['current_claim_id'],ca['earliest_confirmed_at'],{k:v['record'] for k,v in ca['related_claims'].items()})==(
            cb['evidence']['current_claim_id'],cb['earliest_confirmed_at'],{k:v['record'] for k,v in cb['related_claims'].items()})
    if (a.status,a.confirmation,a.claim)!=('PAID','YES','PARTIAL_COMPLETED') and (b.status,b.confirmation,b.claim)!=('PAID','YES','PARTIAL_COMPLETED'):
        return True
    # No change to the legacy policy's interpretation of non-context rows.
    if not contexts or (a.occurrence not in contexts and b.occurrence not in contexts): return True
    if not (allows_historical_partial(a,contexts) and allows_historical_partial(b,contexts)): return False
    ca,cb=contexts[a.occurrence],contexts[b.occurrence]; ea,eb=ca['evidence'],cb['evidence']
    return (ea['current_claim_id'],ea['place_order_at'],ca['earliest_confirmed_at'],
            {k:v['record'] for k,v in ca['related_claims'].items()})==(
            eb['current_claim_id'],eb['place_order_at'],cb['earliest_confirmed_at'],
            {k:v['record'] for k,v in cb['related_claims'].items()})
