"""§151-I4: restricted synthetic orchestration over existing managed commands.

No API adapter, new transaction protocol, authority cache, or recovery engine.
Each acquisition uses the existing verified command path. A provider with
an explicit supplement capability can supply a newer independent snapshot
for missing identities, without merging observations or retrying writes.
"""
from dataclasses import dataclass, replace
from datetime import date
import json

from ._db_boundary import BoundaryError
from ._day_start_capture import _FiniteCapture, _aware, _KST, _scope_context, _required_scope, _deferred_source_items
from .identifiers import WorkKind, parse_identifier, make_session_code
from .operation_store import _canonical, _digest
from .order_resolution import Observation, PriorDelivery, _frozen_fact_decision
from .order_workflow import _coverage_acquisition_day, _residual_scope


@dataclass(frozen=True, slots=True)
class _DayStartResult:
    status: str
    reason: str | None
    session: str | None
    pending_works: tuple[str, ...]
    applied_commands: tuple[str, ...]


class _SupplementUnavailable(Exception):
    """Provider has no further independently complete-scope acquisition."""


def _day_start(runtime, account, work_date, provider, *, as_of):
    """T1: automatic read-only supplementation, never retry an uncertain write.

    Optional provider.supplement(account, day, known_items, missing_items)
    returns a new independent finite snapshot (or None if unavailable).
    A plain callable retains its I4 single-acquisition contract. The adapter,
    not staff, supplies this capability. No pages/observations are unioned.
    """
    if not callable(provider):
        raise ValueError('DAY_START_INPUT_INVALID')
    supplement = getattr(provider, 'supplement', None)
    if not callable(supplement):
        return _day_start_once(runtime, account, work_date, provider, as_of=as_of)
    applied = []
    previous = None
    previous_missing = frozenset()
    last_result = None
    while True:
        acquired = None
        missing = frozenset()

        def acquire(a, day, known):
            nonlocal acquired, missing
            c = (provider(a, day, known) if previous is None else
                 supplement(a, day, tuple(sorted(set(known).union(previous.expected_items))),
                            tuple(sorted(previous_missing))))
            if c is None and previous is not None:
                raise _SupplementUnavailable()
            if type(c) is not _FiniteCapture:
                raise ValueError('DAY_START_CAPTURE_REQUIRED')
            c.require_current_day(a, day, as_of=as_of)
            if previous is not None:
                if c.capture_id == previous.capture_id:
                    if c != previous:
                        raise ValueError('CAPTURE_ROOT_IDENTITY_CONFLICT')
                    raise _SupplementUnavailable()
                if c.acquired_at <= previous.acquired_at:
                    raise ValueError('DAY_START_SUPPLEMENT_NOT_NEWER')
                if not set(previous.expected_items) <= set(c.expected_items):
                    raise ValueError('DAY_START_SUPPLEMENT_SCOPE_REGRESSION')
            acquired = c
            missing = frozenset(set(c.expected_items).union(known) -
                                {o.item_key for o in c.observations})
            return c

        try:
            result = _day_start_once(runtime, account, work_date, acquire, as_of=as_of)
        except _SupplementUnavailable:
            return last_result
        applied.extend(result.applied_commands)
        last_result = replace(result, applied_commands=tuple(applied))
        # HOLD is not missing evidence. Likewise a command/authority failure
        # or unresolved live close must not become a retry loop.
        eligible = (result.status == 'OPEN_PARTIAL' or
                    (result.status == 'DEFERRED' and result.reason in (
                        'DAY_START_PRIOR_QUERY_UNRESOLVED',
                        'DAY_START_CAPTURE_INCOMPLETE',
                        'DAY_START_CLOSE_FACTS_REQUIRED')))
        if acquired is None or not eligible or not missing:
            return last_result
        # Continue only on real coverage progress: a prior missing identity
        # is now observed and no previously observed identity became missing.
        # Newly discovered expected identities may still expand the scope.
        if previous is not None and (not previous_missing - missing or
                missing.intersection(o.item_key for o in previous.observations)):
            return last_result
        previous, previous_missing = acquired, missing


def _day_start_once(runtime, account, work_date, provider, *, as_of):
    """Use the current verified state, never blindly replay a failed command.

    provider(account, work_date, known_items) returns one independently scoped
    _FiniteCapture. as_of is a trusted synthetic clock, not API freshness proof.
    The enclosing persistent runtime owns the exclusive operations lease.
    Every mutation goes through its unchanged managed command authority.
    """
    _aware(as_of)
    if type(work_date) is not date or work_date != as_of.astimezone(_KST).date() or not callable(provider):
        raise ValueError('DAY_START_INPUT_INVALID')
    today = work_date.isoformat()
    commands = []
    capture = None
    root = None

    def read():
        result = runtime._day_start_view(account, capture_context=True)
        if not result.ok:
            raise BoundaryError('DAY_START_VIEW_UNCONFIRMED')
        return result.value

    def report(status, reason=None):
        v = read()
        session = next((r[0] for r in v['sessions'] if r[2] == today), None)
        return _DayStartResult(status, reason, session,
                               tuple(w[0] for w in v['pending_works']), tuple(commands))

    def key(action, identity):
        return 'CMD_DS_' + _digest(_canonical([action, account, today, capture.sha256, identity]))[:40].upper()

    def command(action, identity, *args, evidence=False, **kwargs):
        k = key(action, identity)
        if evidence:
            args = (*args, 'EVIDENCE_' + k[7:])
        result = runtime.execute(action, k, *args, **kwargs)
        if result.ok:
            if not result.existing:
                commands.append(k)
            return result.value, None
        if result.nonapply_confirmed:
            return None, result.error or 'DAY_START_COMMAND_NOT_APPLIED'
        raise BoundaryError('DAY_START_COMMAND_UNCONFIRMED')

    def context(v):
        domain = v['domain']
        position = max((r[4] for r in domain['order_coverage']), default=0)
        previous, known, partial = _scope_context(account, domain, v['history'], position)
        return position, previous, known, partial

    def deferred_source_items(v, day):
        return (_deferred_source_items(account, day, v['domain'], v['roots'])
                if day < today else set())

    def pending(v, kind):
        return [w for w in v['pending_works'] if (w[3] == 'Q') == (kind == 'Q')]

    def query(v, day, *, reference=None):
        nonlocal root
        pos, previous, known, partial = context(v)
        # In automatic cross-day orchestration only actual existing prior
        # obligations belong to the prior Q, even if some are missing.
        # Source-only new identities stay in the full durable capture and
        # are collected for today's switch, not assigned to yesterday.
        # Previously applied expected scopes (including legacy union) remain
        # immutable. Ordinary same-day queries retain I3 scope expansion.
        prior_only = day < today
        expand = True
        scope = _required_scope(capture, v['domain'], v['history'], pos,
                                expand_scope=expand, prior_only=prior_only)
        q = pending(v, 'Q')
        if len(q) > 1 or (q and q[0][2] != day):
            return None, 'DAY_START_QUERY_SCOPE_UNRESOLVED'
        if q and q[0][6] == 'RUNNING':
            # A clean exclusive owner and a verified existing Q attempt are
            # required. Q has no external write; do not pause/recreate it.
            execution = next(a[0] for a in v['attempts'] if a[1] == q[0][0] and a[3] == 'RUNNING')
        else:
            if q:
                identity = [q[0][0], max(a[2] for a in v['attempts'] if a[1] == q[0][0])]
                started, err = command('resume', identity, q[0][0])
            else:
                started, err = command('begin', day, account, date.fromisoformat(day), WorkKind.Q)
            if err:
                return None, err
            execution = started['after']['attempts'][-1][0]
        batch = capture.batch_for(tuple(scope), pos)
        k = key('finish_day_start_query', execution)
        result = runtime.execute('finish_day_start_query', k, execution, 'EVIDENCE_' + k[7:],
            len(batch.observations), batch=batch, capture=json.loads(capture.canonical),
            capture_sha256=capture.sha256, as_of=as_of.isoformat(), capture_command=reference,
            reuse_confirmed=reference is not None, expand_scope=expand, prior_scope=prior_only)
        if not result.ok:
            if result.nonapply_confirmed:
                return None, result.error or 'DAY_START_QUERY_NOT_APPLIED'
            raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
        if not result.existing:
            commands.append(k)
        root = reference or k
        return result.value, None

    v = read()
    if any(r[2] > today for r in v['sessions'] + v['pending_works']):
        raise ValueError('DAY_START_DATE_REGRESSION')
    current = next((r for r in v['sessions'] if r[2] == today), None)
    if current and current[3] == 'CLOSED':
        return report('ALREADY_CLOSED')
    if current and not pending(v, 'Q'):
        return report('ALREADY_OPEN')
    if any(w[6] == 'RUNNING' for w in pending(v, 'CLOSE')):
        return report('DEFERRED', 'DAY_START_RUNNING_CLOSE_REQUIRES_EXISTING_RECOVERY')
    prior = next((r for r in v['sessions'] if r[3] == 'OPEN' and r[2] < today), None)
    q = pending(v, 'Q')
    day = prior[2] if prior else (q[0][2] if q else today)
    pos, previous, known, _ = context(v)
    capture = provider(account, work_date,
                       tuple(sorted(previous | known | deferred_source_items(v, day))))
    if type(capture) is not _FiniteCapture:
        raise ValueError('DAY_START_CAPTURE_REQUIRED')
    capture.require_current_day(account, work_date, as_of=as_of)
    # Provider read is outside the managed write path. Refresh the verified
    # view before choosing commands; each existing command rechecks authority.
    refreshed = read()
    if refreshed != v:
        return report('DEFERRED', 'DAY_START_STATE_CHANGED')
    v = refreshed
    matches = [(k, c, e) for k, (c, e) in v['roots'].items() if c.capture_id == capture.capture_id]
    if matches:
        root, existing, execution = matches[0]
        if existing != capture:
            raise ValueError('CAPTURE_ROOT_IDENTITY_CONFLICT')
        if not v['history'] or v['history'][-1] != execution:
            return report('DEFERRED', 'DAY_START_CAPTURE_ALREADY_USED')
        # Resume orchestration after a prior applied Q, without applying the
        # same root or manufacturing a fresh observation.
        if day == today:
            return report('OPEN_PARTIAL', 'DAY_START_FRESH_CAPTURE_REQUIRED')
    else:
        _, err = query(v, day)
        if err:
            return report('DEFERRED', err)
        v = read()
    if day == today:
        return report('OPEN_PARTIAL' if pending(v, 'Q') else 'OPENED')

    # A sessionless earlier FAILED Q has now created its original Session.
    prior = next((r for r in v['sessions'] if r[3] == 'OPEN' and r[2] == day), None)
    if prior is None:
        return report('DEFERRED', 'DAY_START_PRIOR_SESSION_UNRESOLVED')
    coverage = v['history'][-1]
    cutoff = next(r for r in v['domain']['order_coverage'] if r[1] == coverage)
    if _coverage_acquisition_day(cutoff) != today:
        return report('DEFERRED', 'DAY_START_PRIOR_FACTS_REQUIRED')
    close = pending(v, 'CLOSE')
    if close:
        if len(close) != 1 or close[0][2] != day or close[0][6] == 'RUNNING':
            return report('DEFERRED', 'DAY_START_CLOSE_UNRESOLVED')
        work = close[0][0]
        domain = v['domain']
        observed = {o.item_key: o for o in capture.observations}
        items = {r[1]: r for r in domain['order_items']}
        outcomes = json.loads(cutoff[7])
        resolutions = {}
        for sh in domain['shipments']:
            if sh[6] != work:
                continue
            o = observed.get(sh[2]); item = items[sh[2]]
            if o is None or item[4] is None or list(o.occurrence) not in outcomes['occurrences']:
                return report('DEFERRED', 'DAY_START_CLOSE_FACTS_REQUIRED')
            decision = _frozen_fact_decision(o, PriorDelivery(Observation(**json.loads(item[4])), 'FROZEN'))
            outcome = outcomes['outcomes'].get(sh[2])
            if (decision.action, decision.reason) == ('EXCLUDE', 'CANCELLED') and outcome == 'FROZEN_OBSERVED':
                disposition = 'EXCLUDED'
            elif decision.action in ('KEEP','UPDATE','REGISTER') and o.status == 'PAID' and outcome in ('FROZEN_UNCHANGED','FROZEN_OBSERVED','PLANNED'):
                disposition = 'SAFE_UNSHIPPED'
            else:
                return report('DEFERRED', 'DAY_START_CLOSE_FACTS_REQUIRED')
            resolutions[sh[1]] = dict(disposition=disposition, occurrence=list(o.occurrence))
        if not resolutions:
            return report('DEFERRED', 'DAY_START_CLOSE_SCOPE_REQUIRED')
        identity = [work, max(a[2] for a in v['attempts'] if a[1] == work)]
        resumed, err = command('resume', identity, work, **({'rollover_day': work_date} if pending(v, 'Q') else {}))
        if err:
            return report('DEFERRED', err)
        execution = resumed['after']['attempts'][-1][0]
        _, err = command('finish_close_cycle', execution, execution, evidence=True,
                         mock_boxes=(), resolutions=resolutions, coverage_execution=coverage, rollover_day=work_date)
        if err:
            return report('DEFERRED', err)
        v = read()
    if pending(v, 'Q'):
        # Do not retry unchanged partial evidence. Missing/HOLD cases need a
        # fresh provider capture; no automatic repeated read loop.
        return report('DEFERRED', 'DAY_START_PRIOR_QUERY_UNRESOLVED')
    if (capture.missing_items or
            deferred_source_items(v, day) - {o.item_key for o in capture.observations}):
        return report('DEFERRED', 'DAY_START_CAPTURE_INCOMPLETE')
    pos, _, _, _ = context(v)
    scope = _required_scope(capture, v['domain'], v['history'], pos)
    batch = capture.batch_for(tuple(scope), pos)
    _, err = command('day_start_switch', prior[0], account, work_date, prior[0], evidence=True,
                     batch=batch, capture=json.loads(capture.canonical), capture_sha256=capture.sha256,
                     as_of=as_of.isoformat(), capture_command=root)
    if err:
        return report('DEFERRED', err)
    v = read()
    return report('OPEN_PARTIAL' if pending(v, 'Q') else 'OPENED')


def _i5_key(action,account,day,capture,identity):
    return 'CMD_DS_I5_' + _digest(_canonical([action,account,day,capture.sha256,identity]))[:40].upper()


def _i5_rollover_resolutions(v,work,capture,coverage,*,historical=False):
    """Select safe residual targets only, from the existing verified view."""
    domain=v['domain']
    from ._day_start_capture import _CaptureV2
    from ._channel_capture_v3 import CaptureV3
    if type(capture) in (_CaptureV2,CaptureV3):
        from .order_workflow import _schema6_release_facts
        day=capture.acquisition_day.isoformat(); result={}
        if not v['history'] or v['history'][-1]!=coverage: return None
        preflight=v['rollover_preflight']
        if preflight['account']!=capture.account or preflight['execution']!=coverage:
            raise BoundaryError('SCHEMA6_ROLLOVER_SELECTION_MISMATCH')
        ready=set(preflight['ready_targets' if historical else 'current_ready_targets'])
        for sh in domain['shipments']:
            if sh[7]!=work or sh[4] not in ('FROZEN','FROZEN_HELD'): continue
            facts=_schema6_release_facts(domain,capture.account,day,coverage,v['history'],sh[1],work)
            if facts is None: continue
            disposition,lines=facts
            if disposition=='SAFE_UNSHIPPED' and sh[1] not in ready: continue
            result[sh[1]]={'disposition':disposition,'occurrences':[list(o.occurrence) for o,_ in lines]}
        return result or None
    cutoff=next(r for r in domain['order_coverage'] if r[1]==coverage)
    if _coverage_acquisition_day(cutoff)!=capture.acquisition_day.isoformat(): return None
    observed={o.item_key:o for o in capture.observations}
    items={r[1]:r for r in domain['order_items']}
    detail=json.loads(cutoff[7]); resolutions={}
    # A stale occurrence cannot be used for new-day release, even if a
    # repeated capture includes it. Match the existing CORE fresh-fact rule.
    first_seen={}
    for row in domain['order_coverage']:
        day=_coverage_acquisition_day(row)
        for occurrence in json.loads(row[7])['occurrences']:
            ref=tuple(occurrence)
            first_seen[ref]=min(first_seen.get(ref,day),day)
    for sh in domain['shipments']:
        if sh[6]!=work or sh[3] not in ('FROZEN','FROZEN_HELD'): continue
        o=observed.get(sh[2]); item=items[sh[2]]
        if (o is None or item[4] is None or list(o.occurrence) not in detail['occurrences'] or
                first_seen.get(o.occurrence)!=capture.acquisition_day.isoformat()): continue
        decision=_frozen_fact_decision(o,PriorDelivery(Observation(**json.loads(item[4])),'FROZEN'))
        outcome=detail['outcomes'].get(sh[2])
        if (decision.action,decision.reason)==('EXCLUDE','CANCELLED') and outcome=='FROZEN_OBSERVED':
            disposition='EXCLUDED'
        elif decision.action in ('KEEP','UPDATE','REGISTER') and o.status=='PAID' and outcome in ('FROZEN_UNCHANGED','FROZEN_OBSERVED','PLANNED'):
            disposition='SAFE_UNSHIPPED'
        else: continue
        resolutions[sh[1]]=dict(disposition=disposition,occurrence=list(o.occurrence))
    return resolutions or None


def _day_start_i5(runtime,account,work_date,provider,*,as_of,notify=lambda message: None,verification_clock=None):
    """Schema5/Profile2 orchestration, using the existing managed commands.

    No direct SQL writes or new lifecycle engine. A current applied full root
    can drive housekeeping; no prior-only reapplication or DAY_START_SWITCH.
    """
    from ._day_start_capture import (_retirement_scope,_deferred_retirement_items,
                                     _terminal_retirement_candidates)
    from .identifiers import make_work_code
    _aware(as_of)
    if type(work_date) is not date or work_date!=as_of.astimezone(_KST).date() or not callable(provider):
        raise ValueError('DAY_START_INPUT_INVALID')
    today=work_date.isoformat(); commands=[]; last_rejection=None
    reentry_actions=('pause','handoff_query_scope','close_prior_session','resume')
    reentry_attempted=set()
    original_failed=set()
    entry_view=None
    labels={'pause':'이전 마감 보류','handoff_query_scope':'이전 조회 의무 인계',
            'close_prior_session':'이전 업무일 종료','resume':'이전 마감 재개',
            'finish_close_cycle':'이전 주문 이월','begin':'주문조회 시작'}

    def read():
        result=runtime._day_start_view(account,capture_context=True,i5_context=True)
        if not result.ok: raise BoundaryError('DAY_START_VIEW_UNCONFIRMED')
        return result.value

    def report(status,reason=None):
        v=read(); session=next((r[0] for r in v['sessions'] if r[2]==today),None)
        pending=sum(w[2]<today for w in v['pending_works'])
        prior_sessions=sum(s[2]<today and s[3]=='OPEN' for s in v['sessions'])
        if pending or prior_sessions:
            notify(f'이전 미정리 업무 {pending}건 · 미종료 업무일 {prior_sessions}건 유지')
        if reason in (exhausted,deferred): notify('이번 업무 호출의 자동 정리 한도 도달 - 기존 이력 및 보호 유지')
        return _DayStartResult(status,reason,session,tuple(w[0] for w in v['pending_works']),tuple(commands))

    # Read-only plan construction uses the actual store builders. All writes
    # still go through the existing managed runtime and its admission checks.
    from .database import DbState
    import sqlite3
    store=runtime._runtime._store
    grouped=store._managed_schema6()
    from ._day_start_capture import _CaptureV2
    # Legacy deterministic as_of remains unchanged. The optional clock is a
    # separate post-acquisition verification sample, not a rewritten cutoff.
    verification_at=as_of
    context_provider=getattr(provider,'acquire_with_context',None) if grouped else None
    if verification_clock is not None and (not callable(verification_clock) or not callable(context_provider)):
        raise ValueError('DAY_START_VERIFICATION_CLOCK_INVALID')
    from .order_resolution import DeliveryComposition
    groups_by_capture={}
    scope_paused=set()
    exhausted='DAY_START_SQL_RETRY_EXHAUSTED'
    deferred='DAY_START_SQL_RETRY_SCOPE_CHANGED'

    def keys(capture,action,identity,day):
        base=_i5_key(action,account,day,capture,identity)
        return base,_i5_key(action,account,day,capture,['SQL_RETRY',1,base])

    def plan_args(key,args,evidence):
        return (*args,'EVIDENCE_'+key[4:]) if evidence else args

    def terminal(v,key,action,args,evidence,kwargs):
        if key in v['foreign_housekeeping_keys']: raise BoundaryError('DAY_START_RETRY_ACCOUNT_CONFLICT')
        digest=_digest(store._housekeeping_plan(action,*plan_args(key,args,evidence),**kwargs))
        dispatch=v['housekeeping_dispatches'].get(key)
        if action=='handoff_query_scope' and args[0] in v['raw_works']:
            # Historical unmarked dispatches keep their exact digest and
            # budget. New keys for raw-bearing Work use the canonical marker.
            if dispatch is None or dispatch[0]!=digest:
                digest=_digest(store._housekeeping_plan(action,*plan_args(key,args,evidence),**kwargs,raw_bearing=True))
        applied=v['housekeeping_applied'].get(key)
        if applied is not None:
            if dispatch!=(digest,'RESERVED',None) or applied!=digest: raise BoundaryError('DAY_START_RETRY_PLAN_CONFLICT')
            return 'APPLIED',None
        if dispatch is None: return None,None
        h,state,raw=dispatch
        if h!=digest or state!='NOT_APPLIED': raise BoundaryError('DAY_START_RETRY_PLAN_CONFLICT')
        return failure_shape(raw)

    def failure_shape(raw):
        try: failure=json.loads(raw)
        except (TypeError,ValueError): raise BoundaryError('DAY_START_RETRY_TERMINAL_INVALID')
        if (type(failure) is not dict or set(failure)!={'state','nonapply_confirmed','failure_stage','error','sqlite_code'} or
                _canonical(failure)!=raw or failure['state']!='NOT_APPLIED' or failure['nonapply_confirmed'] is not True):
            raise BoundaryError('DAY_START_RETRY_TERMINAL_INVALID')
        code=failure['sqlite_code']
        # Only the native exceptions corresponding to the two C03 driver
        # primary codes. Other error types remain terminal, never retried.
        eligible=(failure['failure_stage']=='WORK' and type(code) is int and
                  (code&255,failure['error']) in ((sqlite3.SQLITE_ERROR,'OperationalError'),(sqlite3.SQLITE_CONSTRAINT,'IntegrityError')))
        return ('SQL' if eligible else 'TERMINAL'),failure

    def pair(v,capture,action,identity,args,evidence,kwargs,day):
        k0,k1=keys(capture,action,identity,day)
        a,fa=terminal(v,k0,action,args,evidence,kwargs)
        b,fb=terminal(v,k1,action,args,evidence,kwargs)
        if b is not None and a!='SQL': raise BoundaryError('DAY_START_RETRY_PARENT_INVALID')
        return k0,k1,a,b

    def applied_auto(v,capture,action,identity,actual,args,evidence,kwargs,day):
        k0,k1,a,b=pair(v,capture,action,identity,args,evidence,kwargs,day)
        if (actual==k0 and a=='APPLIED') or (actual==k1 and b=='APPLIED'): return True
        if action!='resume': return False
        origin=reentry_origin(v,capture,action,identity,args,evidence,kwargs,allow_applied=True)
        return bool(origin and origin[5]==actual and origin[6]==capture)

    def prior_budget(v,capture,action,identity,args,evidence,kwargs):
        # For non-running cleanup, identify prior roots by the same actual
        # target and attempt, not today's capture ID. A changed unrelated
        # observation is not a new logical task. If we cannot establish a
        # changed relevant fact, preserve the old budget conservatively.
        if action not in ('resume','handoff_query_scope','close_prior_session'): return False
        domain=v['domain']; target=args[0]
        if action=='resume':
            if grouped:
                owned={sh[1] for sh in domain['shipments'] if sh[7]==target}
                relevant={r[2] for r in domain['shipment_items'] if r[1] in owned}
            else: relevant={sh[2] for sh in domain['shipments'] if sh[6]==target}
        elif action=='handoff_query_scope':
            executions={a[0] for a in v['attempts'] if a[1]==target}
            relevant={item for r in domain['order_coverage'] if r[1] in executions for item in json.loads(r[7])['expected']}
        else:
            # Prior session eligibility is a whole-session property; do not
            # infer a changed target merely from an unrelated new order.
            relevant=set()
        def facts(c):
            from dataclasses import asdict
            result={}
            for o in c.observations:
                if o.item_key not in relevant: continue
                d=asdict(o); d.pop('response_ref',None); d.pop('version',None)
                result[o.item_key]=d
            return result
        for old_key,(old,ex) in v['roots'].items():
            if old_key not in v['full_roots'] or (old==capture and action!='resume'): continue
            day=old.acquisition_day.isoformat()
            old_args=args; old_kwargs=dict(kwargs)
            if action=='resume':
                if old.acquisition_day<=parse_identifier(target).work_date: continue
                old_kwargs['rollover_day']=old.acquisition_day
            elif action=='handoff_query_scope': old_kwargs['successor_command']=old_key
            else: old_args=(target,ex)
            # A new attempt sequence by itself is not evidence of changed
            # order facts. Check actual historical attempts for RESUME too.
            identities=([target,a[2]] for a in v['attempts'] if a[1]==target) if action=='resume' else (identity,)
            for old_identity in identities:
                if old==capture and old_identity==identity: continue
                k0,k1=keys(old,action,old_identity,day)
                if not any(k in v['housekeeping_dispatches'] or k in v['foreign_housekeeping_keys'] for k in (k0,k1)): continue
                _,_,a,b=pair(v,old,action,old_identity,old_args,evidence,old_kwargs,day)
                # A positively completed v2 RESUME has consumed this old
                # attempt's obligation. On a subsequent attempt (e.g. stale-day
                # PAUSE), do not let its retained SQL failures shadow the new
                # legitimate lifecycle. Match the actual successor receipt.
                if action=='resume' and a=='SQL' and b in (None,'SQL') and old_identity[1]<identity[1]:
                    _,_,applied,root,_,_=v2_chain(v,action,old,k0,k1,old_args,evidence,old_kwargs)
                    if applied and root is not None:
                        receipts=[r for r in v['resume_receipts'].values() if r[0]==applied and
                                  r[2]['attempts'][-1][1]==target and r[2]['attempts'][-1][2]==old_identity[1]+1]
                        if len(receipts)!=1: raise BoundaryError('DAY_START_REENTRY_RECEIPT_UNCONFIRMED')
                        continue
                previous_facts=facts(old); latest_facts=facts(capture)
                # Missing/omitted observations are not positive evidence of
                # meaningful changed facts. A currently observed related
                # item must supply the change; admission is still required.
                changed=any(item not in previous_facts or previous_facts[item]!=fact for item,fact in latest_facts.items())
                if a=='SQL' and b in (None,'SQL') and not changed:
                    return True
                if a=='TERMINAL' or b=='TERMINAL': return True
        return False

    def historical_plans(v, action, args, kwargs):
        # Rebuild failed plan hashes from actual applied historical roots.
        for root_key,(old,ex) in v['roots'].items():
            if root_key not in v['full_roots'] or old.acquisition_day<=parse_identifier(args[0]).work_date: continue
            old_args=args; old_kwargs=dict(kwargs)
            if action=='handoff_query_scope': old_kwargs['successor_command']=root_key
            elif action=='close_prior_session': old_args=(args[0],ex)
            elif action=='resume': old_kwargs['rollover_day']=old.acquisition_day
            yield old,old_args,old_kwargs

    def reentry_key(action,old,k0,k1,n):
        return _i5_key(action,account,old.acquisition_day.isoformat(),old,['REENTRY',1,k0,k1,n])

    def reentry_chain(v,action,old,k0,k1,args,evidence,kwargs):
        # A continuous prefix, bounded by verified dispatch inventory.
        inventory=set(v['housekeeping_dispatches'])|set(v['foreign_housekeeping_keys'])
        previous=None; next_key=None; applied=False
        plans=list(historical_plans(v,action,args,kwargs)) if action!='pause' else [(old,args,kwargs)]
        for n in range(1,len(inventory)+2):
            k=reentry_key(action,old,k0,k1,n)
            if k not in inventory:
                if next_key is None: next_key=k
                continue
            if next_key is not None or applied:
                raise BoundaryError('DAY_START_REENTRY_LINEAGE_INVALID')
            if k in v['foreign_housekeeping_keys']:
                raise BoundaryError('DAY_START_RETRY_ACCOUNT_CONFLICT')
            row=v['housekeeping_dispatches'][k]; matches=[]
            for candidate,aa,kk in plans:
                if candidate.acquired_at<old.acquired_at: continue
                text=store._housekeeping_plan(action,*plan_args(k,aa,evidence),**kk)
                possible={_digest(text)}
                if action=='handoff_query_scope' and aa[0] in v['raw_works']:
                    possible={_digest(store._housekeeping_plan(action,*plan_args(k,aa,evidence),**kk,raw_bearing=True))}
                if row[0] in possible: matches.append((aa,kk))
            if not matches: raise BoundaryError('DAY_START_REENTRY_PLAN_UNCONFIRMED')
            aa,kk=matches[0]
            state,_=terminal(v,k,action,aa,evidence,kk)
            if state not in ('SQL','APPLIED'): return None,None,False
            previous=k; applied=state=='APPLIED'
        return next_key,previous,applied

    def v2_key(action,old,k0,k1,n,current):
        return _i5_key(action,account,old.acquisition_day.isoformat(),old,
                       ['REENTRY',2,k0,k1,n,current.sha256])

    def v2_chain(v,action,old,k0,k1,args,evidence,kwargs):
        """Resolve only actual applied roots and a continuous verified prefix."""
        inventory=set(v['housekeeping_dispatches'])|set(v['foreign_housekeeping_keys'])
        order={ex:i for i,ex in enumerate(v['history'])}
        roots={c.sha256:(k,ex) for k,(c,ex) in v['roots'].items() if k in v['full_roots']}
        old_root=roots[old.sha256]; old_pos=order[old_root[1]]
        plans=[(c,aa,kk,roots[c.sha256]) for c,aa,kk in historical_plans(v,action,args,kwargs)
               if order[roots[c.sha256][1]]>=old_pos and c.acquired_at>=old.acquired_at]
        gap=None; previous=None; applied=None; applied_root=None; last_pos=old_pos
        has_v1=False; has_v2=False
        stamps=v['housekeeping_reserved']; last_stamp=stamps[k1] if k1 in stamps else stamps[k0]
        for n in range(1,len(inventory)+2):
            if reentry_key(action,old,k0,k1,n) in inventory: has_v1=True
            hits=[]
            for c,aa,kk,r in plans:
                key=v2_key(action,old,k0,k1,n,c)
                if key in inventory: hits.append((key,c,aa,kk,r))
            if not hits:
                if gap is None: gap=n
                continue
            has_v2=True
            if len(hits)!=1 or gap is not None or applied is not None:
                raise BoundaryError('DAY_START_REENTRY_LINEAGE_INVALID')
            key,c,aa,kk,(root_key,ex)=hits[0]
            if order[ex]<last_pos: raise BoundaryError('DAY_START_REENTRY_LINEAGE_INVALID')
            state,_=terminal(v,key,action,aa,evidence,kk)
            # Verified reservation stamps are an additional conservative
            # chronology check (not standalone authority). A late original
            # K1 or regressing wall-clock evidence cannot extend the lineage.
            stamp=stamps[key]
            if stamp<=last_stamp or stamp<=v['applied_stamps'][root_key]:
                raise BoundaryError('DAY_START_REENTRY_CHRONOLOGY_UNCONFIRMED')
            last_stamp=stamp
            if state not in ('SQL','APPLIED'): return None,None,None,None,has_v1,has_v2
            last_pos=order[ex]; previous=key
            if state=='APPLIED':
                positions=v['applied_order']; receipt=positions.get(key)
                root_position=positions.get(root_key)
                if action=='resume' and (receipt is None or root_position is None or root_position>=receipt or
                        any(root_position<positions.get(r,0)<receipt for r in v['roots'])):
                    raise BoundaryError('DAY_START_REENTRY_ROOT_UNCONFIRMED')
                applied=key; applied_root=c
        if has_v1 and has_v2: raise BoundaryError('DAY_START_REENTRY_LINEAGE_INVALID')
        return gap,previous,applied,applied_root,has_v1,has_v2

    def reentry_origin(v,capture,action,identity,args,evidence,kwargs,*,allow_applied=False):
        if action not in reentry_actions: return None
        candidates=[]
        plans=historical_plans(v,action,args,kwargs) if action!='pause' else [(capture,args,kwargs)]
        for old,aa,kk in plans:
            day=old.acquisition_day.isoformat()
            k0,k1=keys(old,action,identity,day)
            if not any(k in v['housekeeping_dispatches'] or k in v['foreign_housekeeping_keys'] for k in (k0,k1)): continue
            _,_,a,b=pair(v,old,action,identity,aa,evidence,kk,day)
            if (a,b)!=('SQL','SQL') and not (action!='pause' and a=='SQL' and b is None and old!=capture): return None
            candidate=(old,k0,k1,b)
            if candidate not in candidates: candidates.append(candidate)
        if len(candidates)!=1: return None
        old,k0,k1,b=candidates[0]
        if action!='pause':
            n,previous,applied,applied_root,has_v1,has_v2=v2_chain(v,action,old,k0,k1,args,evidence,kwargs)
            if n is None: return None
            if (has_v2 or action=='resume' or b is None) and has_v1:
                raise BoundaryError('DAY_START_REENTRY_LINEAGE_INVALID')
            if has_v2 or action=='resume' or b is None:
                if applied and not allow_applied: return None
                if old.acquired_at>capture.acquired_at: return None
                return old,k0,k1,v2_key(action,old,k0,k1,n,capture),previous,applied,applied_root
        nxt,previous,applied=reentry_chain(v,action,old,k0,k1,args,evidence,kwargs)
        if nxt is None or applied: return None
        return old,k0,k1,nxt,previous,None,None

    def issue(v,capture,action,identity,*args,evidence=False,retry=False,key_day=None,progress_label=None,**kwargs):
        nonlocal last_rejection
        last_rejection=None
        day=key_day or today
        key=_i5_key(action,account,day,capture,identity)
        reentry=False
        target=(account,action,args[0])
        label=progress_label or labels.get(action,'업무 처리')
        if retry:
            if target in original_failed or target in reentry_attempted:
                notify(label+' - 이번 호출의 추가 실행 제한, 기존 상태 유지')
                return None,deferred,v
            k0,k1,a,b=pair(v,capture,action,identity,args,evidence,kwargs,day)
            if a=='TERMINAL' or b=='TERMINAL':
                notify(label+' - 기존 실패 이력에 따라 보류')
                return None,'DISPATCH_NOT_APPLIED_TERMINAL',v
            blocked=exhausted if b=='SQL' else (deferred if a is None and prior_budget(v,capture,action,identity,args,evidence,kwargs) else None)
            if blocked:
                if action not in reentry_actions or target in reentry_attempted:
                    notify(label+' - 기존 실행 한도 유지')
                    return None,blocked,v
                origin=reentry_origin(entry_view,capture,action,identity,args,evidence,kwargs)
                if origin is None or origin!=reentry_origin(v,capture,action,identity,args,evidence,kwargs):
                    notify(label+' - 재진입 조건 미충족, 기존 상태 유지')
                    return None,blocked,v
                if action!='pause' and not any(c==capture and k in v['full_roots'] and ex==v['history'][-1]
                                                for k,(c,ex) in v['roots'].items()):
                    return None,blocked,v
                reentry_attempted.add(target)
                key=origin[3]; reentry=True
                notify(label+' - 이전 실패 이력 확인 완료, 업무 재진입 중 (이번 호출 1회)')
            else:
                if target in reentry_attempted: return None,deferred,v
                key=k1 if a=='SQL' else k0
        elif key in v['not_applied']: return None,'DISPATCH_NOT_APPLIED_TERMINAL',v
        for _ in range(1 if reentry or not retry else 2):
            before=v
            notify(label+(' - 재시도 중 (2/2)' if retry and key==k1 else ' - 처리 중'))
            result=runtime.execute(action,key,*plan_args(key,args,evidence),**kwargs)
            if result.ok:
                if not result.existing: commands.append(key)
                new=read()
                if retry and terminal(new,key,action,args,evidence,kwargs)[0]!='APPLIED':
                    raise BoundaryError('DAY_START_RETRY_RECEIPT_UNCONFIRMED')
                notify(label+' - 처리 완료')
                return result.value,None,new
            if not (result.nonapply_confirmed and not result.rollback_error and not result.cleanup_errors):
                notify(label+' - 결과 미확정, 보호 유지')
                raise BoundaryError('DAY_START_COMMAND_UNCONFIRMED')
            normal_holds={'PRIOR_SESSION_NOT_ELIGIBLE':'미해결 업무 또는 종료 조건 미충족',
                          'QUERY_HANDOFF_NOT_ELIGIBLE':'인계 조건 미충족',
                          'QUERY_HANDOFF_SCOPE_UNCONFIRMED':'조회 범위 미확정',
                          'QUERY_REQUIRES_RESUME':'재개 조건 미충족',
                          'ORDER_CURRENT_FACTS_UNCONFIRMED':'최신 주문 상태 미확정',
                          'ORDER_CANCELLATION_UNCONFIRMED':'취소 상태 미확정',
                          'ORDER_SAFE_UNSHIPPED_UNCONFIRMED':'미출고 상태 미확정'}
            if result.sqlite_code is None and result.error in normal_holds:
                notify(label+' - 보류 ('+normal_holds[result.error]+')')
            else:
                notify(label+(' - 재진입 실패 (미적용 확인)' if reentry else ' - 재시도 실패 (미적용 확인)' if retry and key==k1 else ' - 처리 실패 (미적용 확인)'))
            last_rejection=(key,result); v=read()
            if retry:
                state,failure=terminal(v,key,action,args,evidence,kwargs)
                if state=='SQL':
                    if not reentry and action in reentry_actions: original_failed.add(target)
                    if (result.state is not DbState.NOT_APPLIED or result.failure_stage!=failure['failure_stage'] or
                            result.error!=failure['error'] or type(result.sqlite_code) is not int or result.sqlite_code!=failure['sqlite_code']):
                        raise BoundaryError('DAY_START_RETRY_TERMINAL_INVALID')
                    # The only change permitted between the failed command
                    # and retry is its verified NONAPPLY ledger entry.
                    excluded={'not_applied','housekeeping_dispatches','housekeeping_reserved'}
                    if ({k:x for k,x in v.items() if k not in excluded}!=
                            {k:x for k,x in before.items() if k not in excluded}):
                        return None,'DAY_START_STATE_CHANGED',v
                    if key==k0:
                        if terminal(v,k1,action,args,evidence,kwargs)[0] is not None:
                            raise BoundaryError('DAY_START_RETRY_PARENT_INVALID')
                        key=k1
                        continue
                    return None,exhausted,v
            return None,result.error or 'DAY_START_COMMAND_NOT_APPLIED',v
        raise BoundaryError('DAY_START_RETRY_BOUND_EXCEEDED')

    def current_root(v,*,allow_older=False):
        if not v['history']: return None
        e=v['history'][-1]
        for k,(c,ex) in v['roots'].items():
            if (ex==e and k in v['full_roots'] and parse_identifier(ex).work_date==c.acquisition_day and
                    (c.acquisition_day==work_date or (allow_older and c.acquisition_day<work_date))):
                if c.acquisition_day==work_date: c.require_current_day(account,work_date,as_of=verification_at)
                elif c.acquired_at>verification_at: raise ValueError('DAY_START_CAPTURE_NOT_NEWER')
                return k,c,ex
        return None

    def raw_free(v,w):
        return not any(a[0] in v['raw_executions'] for a in v['attempts'] if a[1]==w[0])

    def active_rollover(v,root,w):
        if root is None: return None
        _,c,coverage=root; day=c.acquisition_day.isoformat()
        matches=[a for a in v['attempts'] if a[1]==w[0] and a[3]=='RUNNING']
        recorded=v['active_resumes'].get(w[0])
        if len(matches)!=1 or not recorded: return None
        active=matches[0]; key,args,life=recorded
        if (life['attempts']!=[list(a) for a in v['attempts'] if a[1]==w[0]] or
                life['work']!=[list(w)] or args.get('work')!=w[0] or
                args.get('grouped_close_contract' if grouped else 'cross_day_contract')!=1 or args.get('continuity_contract')!=3 or
                args.get('rollover_day')!=day or active[2]<=1 or
                not applied_auto(v,c,'resume',[w[0],active[2]-1],key,(w[0],),False,{'rollover_day':c.acquisition_day},day) or
                active[0] in v['raw_executions'] or active[0] in v['log_executions'] or
                len(life['run'])!=1 or life['run'][0][3]!='IN_PROGRESS' or
                len(life['revisions'])!=1 or life['revisions'][0][1]!=1 or
                life['session']!=[list(s) for s in v['sessions'] if s[0]==w[5]]): return None
        domain=v['domain']
        if grouped:
            from .order_workflow import _schema6_mock_residual
            residual=_schema6_mock_residual(dict(life,order_domain=domain),w[0],v['dispositions'].get(w[0],{}))
        else: residual=_residual_scope(dict(life,order_domain=domain),w[0],v['dispositions'].get(w[0],{}))
        if not residual: return None
        return active[0]

    def sql_finish_rows(v,root,execution,resume_key):
        # The verified managed view already checked the ledger, terminal,
        # fence and rollback. Derive only this automatic attempt's I5 keys.
        # No reconstruction of an old hash authorizes a changed FINISH.
        _,c,_=root; day=c.acquisition_day.isoformat()
        fkeys=keys(c,'finish_close_cycle',execution,day)
        if any(k in v['foreign_housekeeping_keys'] or k in v['housekeeping_applied'] for k in fkeys): return None
        rows=tuple(v['housekeeping_dispatches'].get(k) for k in fkeys)
        if rows[0] is None: return None
        stamp=v['applied_stamps'].get(resume_key)
        if stamp is None: return None
        for k,row in zip(fkeys,rows):
            if row is None: continue
            if (row[1]!='NOT_APPLIED' or k not in v['not_applied'] or
                    failure_shape(row[2])[0]!='SQL' or v['housekeeping_reserved'][k]<=stamp): return None
            stamp=v['housekeeping_reserved'][k]
        return tuple((k,row) for k,row in zip(fkeys,rows) if row is not None)

    def finish_scope_matches(rows,root,execution,resolutions):
        _,c,coverage=root
        return bool(resolutions) and all(row[0]==_digest(store._housekeeping_plan(
            'finish_close_cycle',*plan_args(k,(execution,),True),mock_boxes=(),
            resolutions=resolutions,coverage_execution=coverage,rollover_day=c.acquisition_day))
            for k,row in rows)

    def scope_pause_pending(v,root,execution):
        _,c,_=root
        pkeys=keys(c,'pause',[execution,'SQL_SCOPE_CHANGED'],c.acquisition_day.isoformat())
        return any(k in v['housekeeping_dispatches'] or k in v['foreign_housekeeping_keys'] for k in pkeys)

    def changed_sql_scope(v,root,w,execution,resolutions):
        if not grouped or current_root(v,allow_older=True)!=root or active_rollover(v,root,w)!=execution: return False
        rows=sql_finish_rows(v,root,execution,v['active_resumes'][w[0]][0])
        return bool(rows and (scope_pause_pending(v,root,execution) or not finish_scope_matches(rows,root,execution,resolutions)))

    def changed_pause_identity(v,root,execution):
        # An already issued PAUSE keeps its retry lineage, including a
        # stale-day PAUSE. MASTER drift cannot open a second budget for it.
        _,c,_=root; day=c.acquisition_day.isoformat()
        issued=[[execution,reason] for reason in ('SQL_RETRY_EXHAUSTED','STALE_DAY','SQL_SCOPE_CHANGED')
                if any(k in v['housekeeping_dispatches'] or k in v['foreign_housekeeping_keys']
                       for k in keys(c,'pause',[execution,reason],day))]
        if len(issued)>1: raise BoundaryError('DAY_START_RETRY_PAUSE_PROVENANCE_INVALID')
        return issued[0] if issued else [execution,'SQL_SCOPE_CHANGED']

    def pause_changed_scope(v,root,w,execution):
        # PAUSE only terminates the verified automatic attempt; it neither
        # releases shipments nor replays the failed FINISH. The old dispatch
        # and its retry budget are immutable. A new attempt must pass all
        # existing close admission and current MASTER checks independently.
        _,c,_=root
        identity=changed_pause_identity(v,root,execution)
        _,err,v=issue(v,c,'pause',identity,execution,
                      evidence=True,retry=True,key_day=c.acquisition_day.isoformat())
        if err is None: scope_paused.add(w[0])
        return v,err

    def repeated_sql_scope_pause(v,root,w,resolutions):
        # Do not obtain another same-day SQL budget for a previously failed
        # identical selection just by changing the attempt number. A changed
        # subset is a distinct action; previous terminal records remain intact.
        if not grouped: return False
        for a in v['attempts']:
            if a[1]!=w[0] or a[2]<=1 or a[3]!='PARTIAL': continue
            execution=a[0]; receipt=v['resume_receipts'].get(execution)
            if not receipt: continue
            for key,(old,ex) in v['roots'].items():
                if key not in v['full_roots'] or old.acquisition_day!=work_date: continue
                old_root=(key,old,ex); identity=[execution,'SQL_SCOPE_CHANGED']
                if not scope_pause_pending(v,old_root,execution): continue
                if not applied_auto(v,old,'resume',[w[0],a[2]-1],receipt[0],(w[0],),False,{'rollover_day':work_date},today): continue
                p0,p1,pa,pb=pair(v,old,'pause',identity,(execution,),True,{},today)
                if 'APPLIED' not in (pa,pb):
                    if (pa,pb)!=('SQL','SQL'): continue
                    _,_,applied=reentry_chain(v,'pause',old,p0,p1,(execution,),True,{})
                    if not applied: continue
                rows=sql_finish_rows(v,old_root,execution,receipt[0])
                if not rows: raise BoundaryError('DAY_START_RETRY_PAUSE_PROVENANCE_INVALID')
                if finish_scope_matches(rows,old_root,execution,resolutions): return True
        return False

    def technical_pause_this_day(v,root,w):
        # A later ordinary RESUME/PAUSE does not erase the same-day technical
        # pause. Consult existing verified history for actual prior attempts.
        for root_key,(old,ex) in v['roots'].items():
            if root_key not in v['full_roots'] or old.acquisition_day!=work_date: continue
            for a in v['attempts']:
                if a[1]!=w[0] or a[2]<=1 or a[3]!='PARTIAL': continue
                execution=a[0]
                pkeys=keys(old,'pause',[execution,'SQL_RETRY_EXHAUSTED'],today)
                if not any(k in v['housekeeping_dispatches'] for k in pkeys): continue
                receipt=v['resume_receipts'].get(execution)
                if not receipt or not applied_auto(v,old,'resume',[w[0],a[2]-1],receipt[0],(w[0],),False,{'rollover_day':work_date},today): continue
                _,_,pa,pb=pair(v,old,'pause',[execution,'SQL_RETRY_EXHAUSTED'],(execution,),True,{},today)
                if 'APPLIED' not in (pa,pb):
                    if (pa,pb)!=('SQL','SQL'): continue
                    _,_,applied=reentry_chain(v,'pause',old,*pkeys,(execution,),True,{})
                    if not applied: continue
                # Suppression is not authorization. If a later legitimate
                # operation has changed the residual scope, historical
                # FINISH plans may no longer be reproducible. Still require
                # both verified positive terminal rows and exact PAUSE and
                # RESUME receipts. For unchanged active scope require exact
                # original FINISH plan hashes as well.
                fkeys=keys(old,'finish_close_cycle',execution,today)
                rows=[v['housekeeping_dispatches'].get(k) for k in fkeys]
                if not all(row and row[1]=='NOT_APPLIED' and failure_shape(row[2])[0]=='SQL' for row in rows):
                    raise BoundaryError('DAY_START_RETRY_PAUSE_PROVENANCE_INVALID')
                if old==root[1] and a[2]==max(x[2] for x in v['attempts'] if x[1]==w[0]):
                    old_resolutions=_i5_rollover_resolutions(v,w[0],old,ex)
                    if grouped:
                        # Positive technical PAUSE and both terminal SQL rows
                        # already verified above. A later MASTER change can
                        # alter the reconstructible subset. Keep the old retry
                        # budget (suppression only), never retry a new hash.
                        if not old_resolutions or any(v['housekeeping_dispatches'][k][0]!=_digest(
                                store._housekeeping_plan('finish_close_cycle',*plan_args(k,(execution,),True),
                                mock_boxes=(),resolutions=old_resolutions,coverage_execution=ex,rollover_day=work_date))
                                for k in fkeys): return True
                    if not old_resolutions: raise BoundaryError('DAY_START_RETRY_PAUSE_PROVENANCE_INVALID')
                    _,_,f0,f1=pair(v,old,'finish_close_cycle',execution,(execution,),True,dict(mock_boxes=(),resolutions=old_resolutions,coverage_execution=ex,rollover_day=work_date),today)
                    if f0!='SQL' or f1!='SQL': raise BoundaryError('DAY_START_RETRY_PAUSE_PROVENANCE_INVALID')
                return True
        return False

    def repeated_fact_pause(v,root,w,resolutions):
        # Reconstruct the prior I5 RESUME and limited PAUSE from APPLIED
        # receipts, not a caller marker. Same actual facts must not resume
        # again merely because the attempt number or capture ID changed.
        resumed=v['active_resumes'].get(w[0]); paused=v['last_pauses'].get(w[0])
        if not resumed or not paused: return False
        rkey,rargs,rlife=resumed; pkey,pargs,plife=paused
        a=rlife['attempts'][-1]; execution=a[0]
        if (rargs.get('rollover_day')!=today or rargs.get('grouped_close_contract' if grouped else 'cross_day_contract')!=1 or
                rargs.get('continuity_contract')!=3 or pargs.get('execution')!=execution or
                plife['attempts'][-1][0]!=execution or plife['attempts'][-1][3]!='PARTIAL' or
                a[2]!=max(x[2] for x in v['attempts'] if x[1]==w[0])): return False
        for k,(old,ex) in v['roots'].items():
            if (k not in v['full_roots'] or old.acquisition_day!=work_date or
                    not applied_auto(v,old,'resume',[w[0],a[2]-1],rkey,(w[0],),False,{'rollover_day':work_date},today)): continue
            if pkey!=_i5_key('pause',account,today,old,[execution,'FACT_REJECT']): continue
            old_obs={o.item_key:o for o in old.observations}; domain=v['domain']
            owned=({s[1]:tuple(sorted(a[2] for a in domain['shipment_items'] if a[1]==s[1])) for s in domain['shipments'] if s[7]==w[0] and s[4] in ('FROZEN','FROZEN_HELD')} if grouped else
                   {s[1]:s[2] for s in domain['shipments'] if s[6]==w[0] and s[3] in ('FROZEN','FROZEN_HELD')})
            if grouped and ex==root[2]:
                fkeys=keys(old,'finish_close_cycle',execution,today)
                issued=[k for k in fkeys if k in v['housekeeping_dispatches']]
                if issued:
                    return all(v['housekeeping_dispatches'][k][0]==_digest(store._housekeeping_plan(
                        'finish_close_cycle',*plan_args(k,(execution,),True),mock_boxes=(),
                        resolutions=resolutions,coverage_execution=ex,rollover_day=work_date)) for k in issued)
            old_resolutions=_i5_rollover_resolutions(v,w[0],old,ex) or {}
            covers={r[1]:r for r in domain['order_coverage']}
            if (ex not in covers or root[2] not in covers or set(old_resolutions)!=set(resolutions) or not set(resolutions)<=set(owned) or
                    json.loads(covers[ex][7])['master']!=json.loads(covers[root[2]][7])['master']): return False
            if grouped:
                return all(all(k in old_obs for k in owned[t]) and {tuple(ref) for ref in r['occurrences']}=={old_obs[k].occurrence for k in owned[t]} for t,r in resolutions.items())
            return all(owned[t] in old_obs and tuple(r['occurrence'])==old_obs[owned[t]].occurrence
                       for t,r in resolutions.items())
        return False

    def finish_rollover(v,root,w,execution,resolutions):
        _,c,coverage=root
        if grouped:
            # RESUME returns a fresh verified view. Recompute a *new* FINISH
            # selection there, rather than reusing pre-RESUME eligibility.
            resolutions=_i5_rollover_resolutions(v,w[0],c,coverage)
            fkeys=keys(c,'finish_close_cycle',execution,today)
            dispatches=v['housekeeping_dispatches']
            if changed_sql_scope(v,root,w,execution,resolutions):
                return pause_changed_scope(v,root,w,execution)
            if any(k in dispatches for k in fkeys):
                # An already issued intent is immutable. A changed current
                # subset is not a retry of that intent; preserve its evidence.
                if not resolutions or any(k in dispatches and dispatches[k][0]!=_digest(
                        store._housekeeping_plan('finish_close_cycle',*plan_args(k,(execution,),True),
                            mock_boxes=(),resolutions=resolutions,coverage_execution=coverage,rollover_day=work_date))
                        for k in fkeys):
                    return v,'DAY_START_STATE_CHANGED'
            elif not resolutions:
                # The verified automatic RESUME is now ineligible. Close only
                # its attempt using the existing PAUSE, not any shipment. A
                # different key distinguishes no FINISH from a rejected one.
                _,pause_error,v=issue(v,c,'pause',[execution,'NO_CURRENT_PLAN'],execution,evidence=True)
                return v,pause_error
        _,err,v=issue(v,c,'finish_close_cycle',execution,execution,evidence=True,retry=True,mock_boxes=(),
            resolutions=resolutions,coverage_execution=coverage,rollover_day=work_date)
        if not err: return v,None
        if grouped and err in ('DAY_START_STATE_CHANGED',exhausted):
            current=_i5_rollover_resolutions(v,w[0],c,coverage)
            if changed_sql_scope(v,root,w,execution,current):
                return pause_changed_scope(v,root,w,execution)
        if err==exhausted:
            if (current_root(v)!=root or active_rollover(v,root,w)!=execution or
                    _i5_rollover_resolutions(v,w[0],c,coverage)!=resolutions): return v,'DAY_START_STATE_CHANGED'
            _,pause_error,v=issue(v,c,'pause',[execution,'SQL_RETRY_EXHAUSTED'],execution,evidence=True,retry=True)
            return v,pause_error
        if (grouped and err=='ORDER_SAFE_UNSHIPPED_PLAN_UNSUPPORTED' and last_rejection is not None and
                last_rejection[0] in v['not_applied'] and last_rejection[1].nonapply_confirmed and
                last_rejection[1].failure_stage=='WORK' and last_rejection[1].sqlite_code is None and
                current_root(v)==root and active_rollover(v,root,w)==execution):
            _,pause_error,v=issue(v,c,'pause',[execution,'FACT_REJECT'],execution,evidence=True)
            return v,pause_error
        allowed=('ORDER_CURRENT_FACTS_UNCONFIRMED','ORDER_CANCELLATION_UNCONFIRMED','ORDER_SAFE_UNSHIPPED_UNCONFIRMED')
        # Managed pre-intent rejection has no dispatch row; post-intent
        # rollback is NOT_APPLIED in the verified ledger and is excluded.
        # An unknown result never reaches this branch.
        if (err not in allowed or last_rejection is None or
                last_rejection[0] in v['not_applied'] or last_rejection[1].failure_stage!='WORK' or
                last_rejection[1].sqlite_code is not None or current_root(v)!=root or
                active_rollover(v,root,w)!=execution): return v,err
        _,pause_error,v=issue(v,c,'pause',[execution,'FACT_REJECT'],execution,evidence=True)
        return v,pause_error

    def cleanup(v,root):
        root_key,c,coverage=root
        # Only a verified latest applied root may supply evidence to these
        # operations. All mutation admission is still checked by CORE.
        running=[w for w in v['pending_works'] if w[6]=='RUNNING']
        if running:
            if len(running)!=1 or running[0][3]=='Q': return v,'DAY_START_RUNNING_WORK_REQUIRES_RECOVERY'
            w=running[0]; execution=active_rollover(v,root,w)
            resolutions=_i5_rollover_resolutions(v,w[0],c,coverage) if execution else None
            if not execution or (not grouped and not resolutions): return v,'DAY_START_RUNNING_CLOSE_REQUIRES_EXISTING_RECOVERY'
            v,err=finish_rollover(v,root,w,execution,resolutions)
            if err: return v,err
        for w in list(v['pending_works']):
            if w[2]>=today or w[3]!='Q' or w[6] not in ('FAILED','PARTIAL') or (not raw_free(v,w) and w[0] not in v['raw_handoff_eligible']): continue
            _,err,v=issue(v,c,'handoff_query_scope',w[0],w[0],retry=True,successor_command=root_key)
            if err and err not in ('QUERY_HANDOFF_NOT_ELIGIBLE','QUERY_HANDOFF_SCOPE_UNCONFIRMED','DISPATCH_NOT_APPLIED_TERMINAL',exhausted,deferred):
                return v,err
        current=next((r for r in v['sessions'] if r[2]==today),None)
        if current and current[3]=='OPEN':
            for w in list(v['pending_works']):
                if w[2]>=today or w[3]=='Q' or w[6] not in ('FAILED','PARTIAL'): continue
                for _ in range(1 if w[0] in scope_paused else 2):
                    resolutions=_i5_rollover_resolutions(v,w[0],c,coverage)
                    if (not resolutions or technical_pause_this_day(v,root,w) or
                            repeated_fact_pause(v,root,w,resolutions) or repeated_sql_scope_pause(v,root,w,resolutions)): break
                    seq=max(a[2] for a in v['attempts'] if a[1]==w[0])
                    resumed,err,v=issue(v,c,'resume',[w[0],seq],w[0],retry=True,rollover_day=work_date)
                    if err:
                        if err in ('QUERY_REQUIRES_RESUME','DISPATCH_NOT_APPLIED_TERMINAL',exhausted,deferred) or (grouped and err=='ORDER_SCOPE_UNRESOLVED'): break
                        return v,err
                    execution=resumed['after']['attempts'][-1][0]
                    active=next(x for x in v['pending_works'] if x[0]==w[0])
                    was_paused=w[0] in scope_paused
                    v,err=finish_rollover(v,root,active,execution,resolutions)
                    if err: return v,err
                    if was_paused or w[0] not in scope_paused: break
                    w=next((x for x in v['pending_works'] if x[0]==w[0]),None)
                    if w is None or w[6] not in ('FAILED','PARTIAL'): break
        for session in list(v['sessions']):
            if session[2]>=today or session[3]!='OPEN': continue
            anchor=make_work_code(session[0],WorkKind.Q,1)
            _,err,v=issue(v,c,'close_prior_session',session[0],anchor,coverage,evidence=True,retry=True)
            if err and err not in ('PRIOR_SESSION_NOT_ELIGIBLE','DISPATCH_NOT_APPLIED_TERMINAL',exhausted,deferred): return v,err
        return v,None

    def status(v,initial=False):
        current=next((r for r in v['sessions'] if r[2]==today),None)
        if current and current[3]=='CLOSED': return 'ALREADY_CLOSED'
        if any(w[2]==today and w[3]=='Q' for w in v['pending_works']): return 'OPEN_PARTIAL'
        return 'OPENED' if initial or commands else 'ALREADY_OPEN'

    notify('이전 업무 이력 및 현재 상태 확인 중')
    v=read(); entry_view=v
    notify('이전 업무 이력 확인 완료')
    if any(r[2]>today for r in v['sessions']+v['pending_works']): raise ValueError('DAY_START_DATE_REGRESSION')
    current=next((r for r in v['sessions'] if r[2]==today),None)
    running=[w for w in v['pending_works'] if w[6]=='RUNNING']
    from ._channel_acquisition import _ManagedChannelProvider
    # Only a declared read-only Q inherited at a verified exclusive OPEN.
    # Either no raw, or all raw is verified STORED and every unapplied
    # declaration is an explicit detail-ID scope. Dynamic discoveries and
    # uncertain publication, same-owner acquisition and P/F stay protected.
    if (grouped and type(provider) is _ManagedChannelProvider and len(running)==1
            and running[0][3]=='Q' and not (current and current[3]=='CLOSED')):
        active=[a[0] for a in v['attempts'] if a[1]==running[0][0] and a[3]=='RUNNING']
        if (len(active)==1 and active[0] in runtime._inherited_running_queries
                and (active[0] in v['raw_free_channel_queries'] or active[0] in v['stored_detail_channel_queries'])):
            execution=active[0]
            # Existing PAUSE preserves all declarations and artifacts. Fresh
            # same-day RESUME or next-day Q re-reads the declared IDs, never
            # synthesizing the result of an earlier interrupted request.
            reason='RAW_FREE_Q' if execution in v['raw_free_channel_queries'] else 'STORED_DETAIL_Q'
            key='CMD_CR_RECOVER_'+_digest(_canonical([execution,reason]))[:32].upper()
            result=runtime.execute('pause',key,execution,'EVIDENCE_'+key[4:],failed=True)
            if not result.ok:
                if result.nonapply_confirmed and not result.rollback_error and not result.cleanup_errors:
                    return report('DEFERRED',result.error or 'DAY_START_QUERY_NOT_APPLIED')
                raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
            if not result.existing: commands.append(key)
            v=read(); entry_view=v
            running=[w for w in v['pending_works'] if w[6]=='RUNNING']
            if running: raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
            current=next((r for r in v['sessions'] if r[2]==today),None)
    root=current_root(v)
    stale_active=None
    if running and running[0][3]!='Q':
        if root and active_rollover(v,root,running[0]):
            v,err=cleanup(v,root)
            return report('DEFERRED',err) if err else report(status(v))
        old_root=current_root(v,allow_older=True)
        execution=active_rollover(v,old_root,running[0]) if old_root else None
        if not execution or old_root[1].acquisition_day>=work_date:
            return report('DEFERRED','DAY_START_RUNNING_CLOSE_REQUIRES_EXISTING_RECOVERY')
        old=old_root[1]; old_day=old.acquisition_day.isoformat()
        resolutions=_i5_rollover_resolutions(v,running[0][0],old,old_root[2])
        changed=changed_sql_scope(v,old_root,running[0],execution,resolutions)
        if not changed:
            if grouped:
                # A stale attempt is not re-executed. A changed old intent
                # without a verified SQL NONAPPLY must still be protected.
                fkeys=keys(old,'finish_close_cycle',execution,old_day)
                if any(k in v['housekeeping_dispatches'] for k in fkeys):
                    if not resolutions or any(k in v['housekeeping_dispatches'] and v['housekeeping_dispatches'][k][0]!=_digest(
                            store._housekeeping_plan('finish_close_cycle',*plan_args(k,(execution,),True),
                                mock_boxes=(),resolutions=resolutions,coverage_execution=old_root[2],rollover_day=old.acquisition_day))
                            for k in fkeys): return report('DEFERRED','DAY_START_STATE_CHANGED')
                elif not resolutions:
                    resolutions=_i5_rollover_resolutions(v,running[0][0],old,old_root[2],historical=True)
            if not resolutions: return report('DEFERRED','DAY_START_RUNNING_CLOSE_REQUIRES_EXISTING_RECOVERY')
            _,_,f0,f1=pair(v,old,'finish_close_cycle',execution,(execution,),True,
                dict(mock_boxes=(),resolutions=resolutions,coverage_execution=old_root[2],rollover_day=old.acquisition_day),old_day)
            if f0 not in (None,'SQL') or f1 not in (None,'SQL'):
                return report('DEFERRED','DAY_START_RUNNING_CLOSE_REQUIRES_EXISTING_RECOVERY')
        stale_active=(old_root,running[0],execution,changed)
    if current and current[3]=='CLOSED':
        if root and not running:
            v,err=cleanup(v,root)
            if err: return report('DEFERRED',err)
        return report('ALREADY_CLOSED')
    prior_cleanup=any(w[2]<today for w in v['pending_works']) or any(s[2]<today and s[3]=='OPEN' for s in v['sessions'])
    today_q=[w for w in v['pending_works'] if w[2]==today and w[3]=='Q']
    if root and prior_cleanup and not running:
        prior_command_count=len(commands)
        v,err=cleanup(v,root)
        # Complete a previously applied acquisition without another provider
        # call. If no cleanup was possible, a genuinely pending current Q may
        # still request a fresh capture in this invocation.
        if err: return report('DEFERRED',err)
        if len(commands)>prior_command_count or not today_q: return report(status(v))
    if current and not today_q and not running:
        # Prior Q requires a fresh independent root if none is applied.
        if not (not root and any(w[2]<today and w[3]=='Q' for w in v['pending_works'])):
            return report('ALREADY_OPEN')

    def acquire(v,acquisition):
        nonlocal verification_at
        pos=max((r[4] for r in v['domain']['order_coverage']),default=0)
        rows={r[1]:r for r in v['domain']['order_coverage']}
        if grouped:
            required=v['query_read_context'].known_items
        else:
            previous,known,_=_scope_context(account,v['domain'],v['history'],pos)
            deferred=_deferred_retirement_items(account,rows,v['history'],v['roots'],contract=2)
            latest={}
            for e in v['history']: latest.update(json.loads(rows[e][7])['outcomes'])
            retired={i for i in _terminal_retirement_candidates(account,v['domain'],()) if latest.get(i) not in (None,'HOLD','MISSING')}
            required=tuple(sorted((previous|known|deferred)-retired))
        notify('최신 주문정보 조회 중')
        c=acquisition(required)
        if grouped:
            if type(c) is not tuple or len(c)!=2 or type(c[0]) is not _CaptureV2 or type(c[1]) is not tuple or any(type(g) is not DeliveryComposition for g in c[1]): raise ValueError('DAY_START_CAPTURE_V2_REQUIRED')
            c,groups=c
            if not set(required)<=set(c.known_items): raise ValueError('DAY_START_CAPTURE_SCOPE_UNCONFIRMED')
            groups_by_capture[c.sha256]=groups
        elif type(c) is not _FiniteCapture: raise ValueError('DAY_START_CAPTURE_REQUIRED')
        latest_view=read()
        if verification_clock is not None:
            sampled=verification_clock()
            _aware(sampled)
            if sampled<verification_at: return None,'DAY_START_VERIFICATION_CLOCK_REVERSED'
            if sampled.astimezone(_KST).date()!=work_date or c.acquisition_day!=work_date:
                return None,'DAY_START_ACQUISITION_DAY_CHANGED'
            verification_at=sampled
        c.require_current_day(account,work_date,as_of=verification_at)
        if latest_view!=v: return None,'DAY_START_STATE_CHANGED'
        for k,(existing,e) in v['roots'].items():
            if existing.capture_id==c.capture_id:
                if existing!=c: raise ValueError('CAPTURE_ROOT_IDENTITY_CONFLICT')
                return None,'DAY_START_CAPTURE_ALREADY_USED'
        if any(c.acquired_at<existing.acquired_at for existing,e in v['roots'].values()):
            return None,'DAY_START_CAPTURE_NOT_NEWER'
        notify('주문정보 수집 완료 - 결과 반영 전 확인 완료')
        return c,None

    def apply(v,c):
        for w in list(v['pending_works']):
            if w[2]<today and w[3]=='Q' and w[6]=='RUNNING':
                active=[a for a in v['attempts'] if a[1]==w[0] and a[3]=='RUNNING']
                if len(active)!=1: raise BoundaryError('DAY_START_QUERY_SCOPE_UNRESOLVED')
                _,err,v=issue(v,c,'pause',active[0][0],active[0][0],evidence=True,failed=True,progress_label='이전 주문조회 보류')
                if err: return v,err
        q=[w for w in v['pending_works'] if w[2]==today and w[3]=='Q']
        if len(q)>1: return v,'DAY_START_QUERY_SCOPE_UNRESOLVED'
        if q and q[0][6]=='RUNNING':
            execution=next(a[0] for a in v['attempts'] if a[1]==q[0][0] and a[3]=='RUNNING')
        else:
            if grouped:
                from ._day_start_capture import _query_scope_v2
                scope_args={'query_scope_v2':_query_scope_v2(c)}
            else: scope_args={}
            if q:
                identity=[q[0][0],max(a[2] for a in v['attempts'] if a[1]==q[0][0])]
                started,err,v=issue(v,c,'resume',identity,q[0][0],progress_label='주문조회 재개',**scope_args)
            else: started,err,v=issue(v,c,'begin',today,account,work_date,WorkKind.Q,**scope_args)
            if err: return v,err
            execution=started['after']['attempts'][-1][0]
        pos=max((r[4] for r in v['domain']['order_coverage']),default=0)
        if grouped: scope=tuple(p.partition_id for p in c.request_plan)
        else: scope=_retirement_scope(c,v['domain'],v['history'],pos,v['roots'],contract=2)
        batch=c.batch_for(tuple(scope),pos)
        k=_i5_key('finish_day_start_query',account,today,c,execution)
        if k in v['not_applied']: return v,'DISPATCH_NOT_APPLIED_TERMINAL'
        notify('주문조회 결과 반영 중')
        try:
            if grouped:
                result=runtime.execute('finish_query_cycle',k,execution,'EVIDENCE_'+k[4:],len(batch['observations']),
                    batch=batch,capture_v2=json.loads(c.canonical),capture_sha256=c.sha256,groups=groups_by_capture[c.sha256])
            else:
                result=runtime.execute('finish_day_start_query',k,execution,'EVIDENCE_'+k[4:],len(batch.observations),
                    batch=batch,capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=as_of.isoformat(),
                    capture_command=None,reuse_confirmed=False,expand_scope=True,prior_scope=False,retire_scope=True)
        except Exception:
            notify('주문조회 결과 반영 미확정 - 안전 상태 확인 필요')
            raise
        if not result.ok:
            if result.nonapply_confirmed and not result.rollback_error and not result.cleanup_errors:
                notify('주문조회 결과 반영 실패 - 미적용 확인')
                return read(),result.error or 'DAY_START_QUERY_NOT_APPLIED'
            notify('주문조회 결과 반영 미확정 - 안전 상태 확인 필요')
            raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
        if not result.existing: commands.append(k)
        try:
            v=read(); root=current_root(v)
            if root is None or root[0]!=k: raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
        except Exception:
            notify('주문조회 결과 반영 미확정 - 안전 상태 확인 필요')
            raise
        notify('주문조회 결과 반영 확인 완료')
        return cleanup(v,root)

    initial=not bool(current)
    # Actual raw provider must declare Q BEFORE HTTP. Reuse the existing
    # acquisition and existing cleanup, not the v2 capture-before-BEGIN path.
    from ._channel_acquisition import _ManagedChannelProvider, _collect
    if type(provider) is _ManagedChannelProvider:
        from ._channel_capture_v3 import CaptureV3
        from datetime import datetime
        if not grouped: raise ValueError('SCHEMA6_REQUIRED')
        if stale_active or running:
            return report('DEFERRED','DAY_START_RUNNING_WORK_REQUIRES_RECOVERY')
        notify('최신 주문정보 조회 및 반영 중')
        result=_collect(runtime,account,work_date,provider.scopes,provider.transport,
                        query_cutoff=as_of,clock=provider.clock,vendor_id=provider.vendor_id,
                        apply=True,applied_commands=commands)
        if not result.ok:
            if result.nonapply_confirmed and not result.rollback_error and not result.cleanup_errors:
                return report('DEFERRED',result.error or 'DAY_START_QUERY_NOT_APPLIED')
            raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
        v=read()
        execution=result.value['after']['attempts'][-1][0]
        roots=[(key,c,ex) for key,(c,ex) in v['roots'].items()
               if ex==execution and key in v['full_roots'] and type(c) is CaptureV3]
        if len(roots)!=1 or not commands or roots[0][0]!=commands[-1]:
            raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
        verification_at=datetime.fromisoformat(roots[0][1]._data['raw']['verified_at'])
        root=current_root(v)
        if root!=roots[0]: raise BoundaryError('DAY_START_QUERY_UNCONFIRMED')
        v,err=cleanup(v,root)
        return report('DEFERRED',err) if err else report(status(v,initial))
    if callable(context_provider):
        c,err=acquire(v,lambda known:context_provider(account,work_date,v['query_read_context']))
    else:
        c,err=acquire(v,lambda known:provider(account,work_date,known))
    if err:
        return report('OPEN_PARTIAL' if today_q and err=='DAY_START_CAPTURE_ALREADY_USED' else 'DEFERRED',err)
    if stale_active:
        old_root,w,execution,changed=stale_active
        if active_rollover(v,old_root,w)!=execution: return report('DEFERRED','DAY_START_STATE_CHANGED')
        old=old_root[1]; old_day=old.acquisition_day.isoformat()
        # Reuse the actual technical PAUSE pair if it was already attempted.
        # Crossing midnight is not permission to create two more PAUSEs.
        technical=[execution,'SQL_RETRY_EXHAUSTED']
        fact=[execution,'FACT_REJECT']
        tk0,tk1,ta,tb=pair(v,old,'pause',technical,(execution,),True,{},old_day)
        fk0=_i5_key('pause',account,old_day,old,fact)
        if fk0 in v['not_applied']:
            return report('DEFERRED','DISPATCH_NOT_APPLIED_TERMINAL')
        identity=(changed_pause_identity(v,old_root,execution) if changed else
                  technical if ta is not None or tb is not None else [execution,'STALE_DAY'])
        _,err,v=issue(v,old,'pause',identity,execution,evidence=True,retry=True,key_day=old_day)
        if err: return report('DEFERRED',err)
    v,err=apply(v,c)
    if err: return report('DEFERRED',err)
    # Supplement only actual missing identities on the applied current Q;
    # no extra provider calls for HOLD or unresolved previous work.
    supplement=getattr(provider,'supplement',None)
    while not grouped and callable(supplement) and status(v)=='OPEN_PARTIAL':
        latest=next(r for r in v['domain']['order_coverage'] if r[1]==v['history'][-1])
        detail=json.loads(latest[7]); missing={i for i,o in detail['outcomes'].items() if o=='MISSING'}
        if not missing: break
        def extra(known):
            new=supplement(account,work_date,tuple(sorted(set(known)|set(c.expected_items))),tuple(sorted(missing)))
            if new is None: raise _SupplementUnavailable()
            if type(new) is not _FiniteCapture: raise ValueError('DAY_START_CAPTURE_REQUIRED')
            if new.capture_id==c.capture_id:
                if new!=c: raise ValueError('CAPTURE_ROOT_IDENTITY_CONFLICT')
                raise _SupplementUnavailable()
            if new.acquired_at<=c.acquired_at: raise ValueError('DAY_START_SUPPLEMENT_NOT_NEWER')
            if not set(c.expected_items)<=set(new.expected_items): raise ValueError('DAY_START_SUPPLEMENT_SCOPE_REGRESSION')
            observed={o.item_key for o in new.observations}
            if not (missing&observed) or not {o.item_key for o in c.observations}<=observed:
                raise _SupplementUnavailable()
            return new
        try: new,err=acquire(v,extra)
        except _SupplementUnavailable: break
        if err: return report('DEFERRED',err)
        v,err=apply(v,new)
        if err: return report('DEFERRED',err)
        c=new
    return report(status(v,initial))
