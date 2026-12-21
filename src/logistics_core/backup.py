"""CORE-08: owned synthetic SQLite snapshots; no active replacement or attach.

All file and connection ownership is explicit. The manifest is not an access
capability; only the original in-process owner can verify/restore/clean up.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import hashlib
import json
import os
import sqlite3
import uuid

from ._db_boundary import BoundaryError
from . import database as dbm
from .operation_store import OperationStore, SyntheticPlan, _applied_evidence, _digest


@dataclass(frozen=True)
class SnapshotInfo:
    format: int
    kind: str
    created_at: str
    source_identity: str
    source_generation: int
    identity: str
    generation: int
    sha256: str
    byte_count: int
    content_sha256: str
    counts: tuple[int, ...]
    parent_sha256: str | None = None


def _manifest(info):
    return (json.dumps(asdict(info), sort_keys=True, ensure_ascii=True,
                       separators=(',', ':')) + '\n').encode('ascii')


def _validate_recovery(tables):
    """Synthetic registry/audit evidence and version history, not order rules.

    Reuse the rows already read for the content digest. Old operations are
    checked against their historical version, never against today's value.
    """
    items, registry, audits = tables
    by_operation = {}
    for _, op, *audit in audits:
        by_operation.setdefault(op, []).append(tuple(audit))
    changes = {}
    noops = []
    try:
        for (op, work, step, seq, kind, version, text, digest, state,
             registered_at, applied_at, result, result_digest) in registry:
            data = json.loads(text)
            if data.pop('operation_kind') != kind or data.pop('plan_version') != version:
                raise ValueError
            plan = SyntheticPlan(**data)
            if (plan.canonical() != text or _digest(text) != digest or
                    plan.work_code != work or plan.step_key != step or
                    op != f'{work}-D{seq:03d}' or not registered_at or not applied_at):
                raise ValueError
            _, ev = _applied_evidence(plan,op,digest,state,result,result_digest,
                                     applied_at,by_operation.pop(op,[]))
            if ev.changed:
                versions = changes.setdefault(plan.target,{})
                if ev.after_version in versions:
                    raise ValueError
                versions[ev.after_version] = ev
            else:
                noops.append((plan.target,ev))
        if by_operation:
            raise ValueError
        current = {}
        for target, versions in changes.items():
            previous = None
            for v, ev in sorted(versions.items()):
                expected = (None,0) if previous is None else (previous.after_value,previous.after_version)
                if (ev.before_value,ev.before_version) != expected or v != expected[1]+1:
                    raise ValueError
                previous = ev
            current[target] = (previous.after_value,previous.after_version)
        for target, ev in noops:
            historical = changes.get(target,{}).get(ev.after_version)
            if historical is None or historical.after_value != ev.after_value:
                raise ValueError
        if current != {target:(value,version) for target,value,version in items}:
            raise ValueError
    except (BoundaryError,TypeError,ValueError,KeyError,AttributeError) as exc:
        raise BoundaryError('BACKUP_RECOVERY_EVIDENCE_MISMATCH') from exc



_WORKFLOW_TABLES = (('business_days','day'),('seller_accounts','account'),
                    ('work_sessions','session'),('work_executions','work'),
                    ('execution_attempts','execution'),('close_runs','work'),
                    ('run_scope_revisions','work,revision'))


def _validate_workflow_recovery(tables, workflow, *, allow_unresolved=False, order_domain=None, logical_records=None,business_schema_version=4,request_rows=None,closure_capture=None):
    """Verify workflow ledger continuity and compare all current table rows.

    Replay recorded before/after projections, not business actions. Historical
    Session values may change in commands for another work in the same day.
    This checks the internal ledger only, not the truth of external evidence.
    """
    from .identifiers import IdentifierKind, parse_identifier
    from .operation_store import _canonical
    items, registry, audits = tables
    days, accounts, sessions, works, attempts, runs, revisions = workflow
    by_op = {r[0]: r for r in registry}
    known_sessions = {}
    known_works = {}
    fields = ('work','attempts','run','revisions')
    known_orders = {}
    coverage_order = {}
    atomic_starts={}
    dispositions={}
    release_proofs={}
    capture_roots={}
    begin_contracts={}; resume_contracts={}
    latest_query={}; last_event={}; closure_roots=[]
    first_begin={}; query_events={}; raw_handoffs=set(); query_starts={}; pending_query_scopes={}
    prior_scopes={}; query_sessions={}
    def prior_scope(plan,work):
        from .order_workflow import _prior_session_eligible
        account=parse_identifier(work).account_code
        return _prior_session_eligible(plan,work,known_orders.get(account,{}),coverage_order.get(account,[]),
            known_works,known_sessions,prior_scopes,query_sessions,request_rows,raw_handoffs=raw_handoffs)
    def closure_scope(plan,work,domain,history):
        from .order_workflow import _session_closure_scope
        return _session_closure_scope(plan,work,domain,history,known_works,known_sessions,closure_roots,last_event,request_rows,dispositions)
    if order_domain is not None:
        from .order_workflow import ORDER_NAMES, validate_transition, _independent_partial_resume

    def coordinates(work):
        parts = parse_identifier(work)
        if parts.kind is not IdentifierKind.WORK:
            raise ValueError
        return parts.account_code,parts.work_date.isoformat()

    def project(work):
        return {'session':known_sessions.get(coordinates(work),[]),
                **known_works.get(work,{k:[] for k in fields})}

    def day_project(account,day):
        return {'session':known_sessions.get((account,day),[]),
                'works':{w:project(w) for w in known_works if coordinates(w)==(account,day)}}

    def put(work, snapshot):
        if set(snapshot)!={'session',*fields} or len(snapshot['work'])!=1 or snapshot['work'][0][0]!=work:
            raise ValueError
        coords=coordinates(work)
        if tuple(snapshot['work'][0][1:3])!=coords:
            raise ValueError
        if len(snapshot['session'])>1 or any(tuple(r[1:3])!=coords for r in snapshot['session']):
            raise ValueError
        if any(r[1]!=work for r in snapshot['attempts']) or any(r[0]!=work for k in ('run','revisions') for r in snapshot[k]):
            raise ValueError
        known_sessions[coords]=snapshot['session']
        known_works[work]={k:snapshot[k] for k in fields}

    try:
        track_prior=(business_schema_version==5 and (
            (closure_capture is not None and closure_capture[1]['action']=='CLOSE_PRIOR_SESSION') or
            any(json.loads(r[6])['action']=='CLOSE_PRIOR_SESSION' for r in registry)))
        if items or len(registry)!=len(audits) or len(by_op)!=len(registry):
            raise ValueError
        seen=set(); sequences={}
        records = ((by_op[a[1]],a) for a in audits) if logical_records is None else logical_records
        for registry_row, audit_row in records:
            _, op, event, target_kind, target, before_json, after_json, reason, ref, recorded = audit_row
            (_, work, key, seq, kind, version, plan_text, plan_digest, state,
             registered, applied, result_text, result_digest)=registry_row
            plan=json.loads(plan_text); body=json.loads(result_text)
            if (op in seen or event!=1 or target_kind!='WORKFLOW' or target!=work or
                kind!='WORKFLOW_TRANSITION' or version!=1 or state!='APPLIED' or not registered or not applied or
                seq!=sequences.get(work,0)+1 or op!=f'{work}-D{seq:03d}' or
                _canonical(plan)!=plan_text or _digest(plan_text)!=plan_digest or
                _canonical(body)!=result_text or _digest(result_text)!=result_digest or
                set(body)!={'operation_id','work','before','after'} or body['operation_id']!=op or body['work']!=work or
                (before_json,after_json,reason,ref,recorded)!=(_canonical(body['before']),_canonical(body['after']),plan['action'],key,applied)):
                raise ValueError
            seen.add(op); sequences[work]=seq
            before=dict(body['before']); after=dict(body['after'])
            if order_domain is not None:
                account=coordinates(work)[0]
                if before.get('order_domain')!=known_orders.get(account,{k:[] for k in ORDER_NAMES}):
                    raise ValueError
                history=coverage_order.setdefault(account,[])
                common_final=plan['args'].get('close_contract') in (2,3)
                if business_schema_version in (6,7):
                    from ._ledger_replay import _schema6_candidate_action
                    if not _schema6_candidate_action(plan,work): raise ValueError('SCHEMA6_QUERY_LEDGER_CONTRACT')
                if plan['action'] in ('FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
                    from ._day_start_capture import _validate_binding
                    capture=_validate_binding(plan['args'],capture_roots,before['order_domain'],history)
                if plan['action']=='DAY_START_SWITCH':
                    from ._day_start_capture import _validate_switch_prior, _validate_switch_scope
                    args=plan['args']; prior=before.get('previous_session',[])
                    _validate_switch_scope(args,capture,before['order_domain'],capture_roots)
                    _validate_switch_prior(args,capture,before['order_domain'],history,prior,
                        [v['work'][0] for w,v in known_works.items() if coordinates(w)[0]==account],
                        [v['run'][0] for w,v in known_works.items() if coordinates(w)[0]==account and v['run']],
                        before['session'])
                    coords=tuple(prior[0][1:3])
                    if prior!=known_sessions.get(coords) or any(a==account and (a,d)!=coords and rows and rows[0][3]=='OPEN' for (a,d),rows in known_sessions.items()):
                        raise ValueError('DAY_START_PRIOR_HISTORY_MISMATCH')
                    validate_transition(plan,before,after,work)
                    known_sessions[coords]=after['previous_session']
                    before.pop('previous_session'); after.pop('previous_session')
                elif plan['action']=='BEGIN' and business_schema_version in (5,6,7):
                    p=parse_identifier(work); day=p.work_date.isoformat(); args=plan['args']
                    prior=[v for w,v in known_works.items() if coordinates(w)[0]==account]
                    if ((('continuity_contract' in args) and (type(args['continuity_contract']) is not int or args['continuity_contract'] not in (1,2,3))) or
                            (args['account'],args['day'],args['kind'])!=(account,day,'Q') or p.work_kind.value!='Q' or
                            (args.get('continuity_contract') not in (2,3) and any(a==account and d!=day and rows and rows[0][3]=='OPEN' for (a,d),rows in known_sessions.items()))):
                        raise ValueError('INVALID_CONTINUITY_HISTORY')
                    from .workflow_store import _same_day_run_admission,_cross_day_run_admission
                    from .identifiers import make_session_code,make_execution_code
                    session=make_session_code(account,p.work_date)
                    current=before['session']; state=(current[0][3],) if current else None
                    try:
                        common=(account,day,'Q',session,state,[v['work'][0] for v in prior],[v['run'][0] for v in prior if v['run']])
                        if args.get('continuity_contract') in (2,3):
                            _cross_day_run_admission(*common,{rows[0][0] for (a,d),rows in known_sessions.items() if a==account and rows and rows[0][3]=='OPEN'},continuity=args['continuity_contract'])
                        else: _same_day_run_admission(*common)
                    except BoundaryError as exc:
                        raise ValueError('INVALID_CONTINUITY_HISTORY') from exc
                    if 'continuity_contract' not in args:
                        # I1 schema5 BEGIN had the legacy single paused Run
                        # exception only. Stripping the new marker cannot
                        # turn a later multi-Run admission into legacy history.
                        pending=[v['work'][0] for v in prior if v['work'][0][6] in ('FAILED','PARTIAL')]
                        active=[v['run'][0] for v in prior if v['run'] and v['run'][0][3]=='IN_PROGRESS']
                        if (pending or active) and not (len(active)==1 and len(pending)==1 and pending[0][0]==active[0][0]):
                            raise ValueError('INVALID_LEGACY_BEGIN_HISTORY')
                    seq=1+max((v['work'][0][4] for v in prior if v['work'][0][2:4]==[day,'Q']),default=0)
                    if (p.work_no!=seq or any(before[k] for k in fields) or after['session']!=current or
                            after['work']!=[[work,account,day,'Q',seq,session if current else None,'RUNNING',None]] or
                            after['attempts']!=[[make_execution_code(work,1),work,1,'RUNNING',None]] or after['run'] or after['revisions']):
                        raise ValueError('INVALID_CONTINUITY_BEGIN_HISTORY')
                    begin_contracts[work]=args.get('continuity_contract')
                    validate_transition(plan,before,after,work)
                elif business_schema_version in (6,7) and plan['action']=='FINISH_QUERY_CYCLE':
                    from ._day_start_capture import _decode_managed_capture,_require_query_start_scopes_v2
                    args=plan['args']; cap=_decode_managed_capture(args)
                    _require_query_start_scopes_v2(cap,work,query_starts,history)
                    from .order_workflow import _validate_schema6_query_coverage_transition
                    cov={r[1]:json.loads(r[7]) for r in before['order_domain']['order_coverage']}
                    _validate_schema6_query_coverage_transition(plan,before,after,work,tuple(cov[e] for e in history),start_scopes=tuple(v for w,v in pending_query_scopes.get(account,()) if w!=work))
                    pending_query_scopes[account]=[]
                elif business_schema_version in (6,7) and 'grouped_close_contract' in plan['args']:
                    from .order_workflow import _validate_schema6_close_transition,_schema6_mock_resume_facts,_schema6_rollover_releases,_record_dispositions
                    from .workflow_store import _cross_day_run_admission
                    p=parse_identifier(work); day=p.work_date.isoformat(); kind=p.work_kind.value
                    prior=[v for w,v in known_works.items() if coordinates(w)[0]==account]
                    other_unresolved=any(w!=work and coordinates(w)[0]==account and v['work'][0][6] not in ('SUCCEEDED','ROLLED_OVER') for w,v in known_works.items())
                    if plan['action']=='START_CLOSE':
                        session=before['session'][0]
                        _cross_day_run_admission(account,day,kind,session[0],(session[3],),[v['work'][0] for v in prior],[v['run'][0] for v in prior if v['run']],
                            {rows[0][0] for (a,d),rows in known_sessions.items() if a==account and rows and rows[0][3]=='OPEN'},continuity=3)
                        if p.work_no!=1+max((v['work'][0][4] for v in prior if v['work'][0][2:4]==[day,kind]),default=0): raise ValueError('INVALID_START_CLOSE_HISTORY')
                        run_seq=1+max((v['run'][0][2] for v in prior if v['run'] and v['run'][0][1]==session[0]),default=0)
                        _validate_schema6_close_transition(plan,before,after,work,history,other_unresolved=other_unresolved,run_seq=run_seq)
                        atomic_starts[work]=bool(after['run'])
                    elif plan['action']=='RESUME':
                        rollover=plan['args'].get('rollover_day')
                        if rollover is not None:
                            eligible=(not any(v['work'][0][2]>rollover or v['work'][0][6]=='RUNNING' for v in prior) and
                                      bool(_schema6_rollover_releases(before,work,history,dispositions.get(work,{}),rollover,allow_partial=True)))
                        else:
                            eligible=(not any(v['work'][0][2]>day or v['work'][0][6]=='RUNNING' for v in prior) and
                                      _schema6_mock_resume_facts(before,work,history,dispositions.get(work,{})))
                        if not atomic_starts.get(work) or not eligible: raise ValueError('INVALID_CONTINUITY_RESUME_HISTORY')
                        resume_contracts[work]=plan['args']
                        validate_transition(plan,before,after,work)
                    else:
                        if not atomic_starts.get(work): raise ValueError('ORDER_CYCLE_START_REQUIRED')
                        if plan['args'].get('rollover_day')!=resume_contracts.get(work,{}).get('rollover_day'):
                            raise ValueError('INVALID_CROSS_DAY_FINISH_HISTORY')
                        other_numbers={r[6] for a,d in known_orders.items() if a!=account for r in d['mock_box_tracking']}
                        if any(str(int(b['tracking_number'])) in other_numbers for b in plan['args']['mock_boxes']): raise ValueError('MOCK_TRACKING_DUPLICATE')
                        _validate_schema6_close_transition(plan,before,after,work,history,other_unresolved=other_unresolved,dispositions=dispositions.get(work,{}))
                        dispositions[work]=_record_dispositions(dispositions.get(work,{}),plan['args'])
                        if after['run'][0][3]!='IN_PROGRESS': atomic_starts[work]=False
                elif plan['action']=='START_CLOSE':
                    # New lifecycle allocation is checked against the replay
                    # prefix, not against caller-supplied state or timestamps.
                    p=parse_identifier(work); prior=[(w,v) for w,v in known_works.items() if coordinates(w)[0]==account]
                    pending=[v['work'][0] for w,v in prior if v['work'][0][6] in ('FAILED','PARTIAL')]
                    same_day=[v for w,v in prior if coordinates(w)[1]==p.work_date.isoformat()]
                    last_seq=max((v['work'][0][4] for v in same_day if v['work'][0][3]==p.work_kind.value),default=0)
                    if 'continuity_contract' in plan['args']:
                        marker=plan['args']['continuity_contract']; day=p.work_date.isoformat()
                        if (business_schema_version!=5 or type(marker) is not int or marker not in (1,2,3) or p.work_no!=last_seq+1 or
                                (marker not in (2,3) and any(a==account and d!=day and rows and rows[0][3]=='OPEN' for (a,d),rows in known_sessions.items()))):
                            raise ValueError('INVALID_CONTINUITY_HISTORY')
                        from .workflow_store import _same_day_run_admission,_cross_day_run_admission
                        session=before['session'][0]
                        try:
                            common=(account,day,p.work_kind.value,session[0],(session[3],),[v['work'][0] for w,v in prior],[v['run'][0] for w,v in prior if v['run']])
                            if marker in (2,3):
                                _cross_day_run_admission(*common,{rows[0][0] for (a,d),rows in known_sessions.items() if a==account and rows and rows[0][3]=='OPEN'},continuity=marker)
                            else: _same_day_run_admission(*common)
                        except BoundaryError as exc:
                            raise ValueError('INVALID_CONTINUITY_HISTORY') from exc
                    else:
                        if (p.work_no!=last_seq+1 or any(a==account and d!=p.work_date.isoformat() and rows and rows[0][3]=='OPEN' for (a,d),rows in known_sessions.items()) or
                                any(v['work'][0][6]=='RUNNING' or (v['run'] and v['run'][0][3]=='IN_PROGRESS') for w,v in prior) or
                                any(coordinates(w)[1]>p.work_date.isoformat() for w,v in prior) or
                                (pending and not ((p.work_kind.value=='P' or (common_final and p.work_kind.value=='F')) and len(pending)==1 and pending[0][3]=='Q' and pending[0][5]==before['session'][0][0]))):
                            raise ValueError('INVALID_START_CLOSE_HISTORY')
                    if after['run'] and after['run'][0][2]!=1+max((v['run'][0][2] for v in same_day if v['run']),default=0):
                        raise ValueError('INVALID_START_CLOSE_RUN_SEQUENCE')
                    blocked,frozen=bool(pending),()
                    if plan['args'].get('close_contract')==3 and not plan['args']['targets']:
                        blocked,frozen=closure_scope(plan,work,before['order_domain'],history)
                    start_context=validate_transition(plan,before,after,work,coverage_order=history,other_unresolved=blocked,prior_frozen=frozen,
                        release_proofs=release_proofs if business_schema_version==5 else None)
                    atomic_starts[work]=start_context if after['run'] else None
                elif plan['action']=='RESUME' and business_schema_version in (5,6,7) and parse_identifier(work).work_kind.value=='Q':
                    if any(coordinates(w)[0]==account and (coordinates(w)[1]>coordinates(work)[1] or v['work'][0][6]=='RUNNING') for w,v in known_works.items()):
                        raise ValueError('INVALID_CONTINUITY_RESUME_HISTORY')
                    validate_transition(plan,before,after,work)
                elif plan['action']=='RESUME' and parse_identifier(work).work_kind.value!='Q':
                    account_works=[v['work'][0] for w,v in known_works.items() if coordinates(w)[0]==account]
                    newer=any(w[2]>coordinates(work)[1] for w in account_works)
                    args=plan['args']; rollover_day=args.get('rollover_day')
                    cross=business_schema_version==5 and args.get('cross_day_contract')==1 and newer
                    if business_schema_version==5 and (any(w[6]=='RUNNING' for w in account_works) or (newer and not cross)):
                        raise ValueError('INVALID_CONTINUITY_RESUME_HISTORY')
                    if cross:
                        from .workflow_store import _cross_day_resume_facts
                        if work not in atomic_starts or not _cross_day_resume_facts(before,work,history,account_works,rollover_day,close_contract=common_final,continuity=args.get('continuity_contract',2),dispositions=dispositions.get(work,{}) if args.get('scope_contract')==1 else None):
                            raise ValueError('INVALID_CROSS_DAY_RESUME_HISTORY')
                    else:
                        from .workflow_store import _same_day_resume_facts
                        if not _same_day_resume_facts(before,work,history,account_works,atomic_start=work in atomic_starts,
                                close_contract=common_final,rollover_day=rollover_day,continuity=args.get('continuity_contract',2),release_proofs=release_proofs if business_schema_version==5 else None,dispositions=dispositions.get(work,{}) if args.get('scope_contract')==1 and work in atomic_starts else None):
                            raise ValueError('INVALID_INDEPENDENT_PARTIAL_RESUME')
                    resume_contracts[work]=args
                    validate_transition(plan,before,after,work)
                elif plan['action']=='CLOSE_PRIOR_SESSION':
                    if business_schema_version in (6,7):
                        from .order_workflow import _schema6_prior_session_eligible
                        eligible=(history and plan['args']['coverage_execution']==history[-1] and _schema6_prior_session_eligible(before['order_domain'],account,coordinates(work)[1],history,
                            [v['work'][0] for v in known_works.values()], [r for rows in known_sessions.values() for r in rows], [r for v in known_works.values() for r in v['revisions']]))
                    else: eligible=business_schema_version==5 and prior_scope(plan,work)
                    if not eligible: raise ValueError('PRIOR_SESSION_NOT_ELIGIBLE')
                    validate_transition(plan,before,after,work)
                elif plan['action']=='HANDOFF_QUERY_SCOPE':
                    from ._day_start_capture import _handoff_facts
                    latest=latest_query.get(account)
                    successor=latest[1:] if latest and latest[0]==plan['args']['successor_command'] else (None,0)
                    if business_schema_version in (6,7):
                        from .order_workflow import _schema6_prior_query_handoff_eligible
                        if (not latest or latest[0]!=plan['args']['successor_command'] or latest[1]['action']!='FINISH_QUERY_CYCLE' or
                                not history or latest[1]['args']['execution']!=history[-1] or
                                not _schema6_prior_query_handoff_eligible(before['order_domain'],work,history,
                                    [v['work'][0] for v in known_works.values()],request_rows,starts=query_starts,raw_contract=plan['args'].get('handoff_contract'))):
                            raise ValueError('QUERY_HANDOFF_NOT_ELIGIBLE')
                    else:
                        if business_schema_version!=5: raise ValueError('QUERY_HANDOFF_SCHEMA5_REQUIRED')
                        _handoff_facts(before,work,*successor,last_event.get(work,0),history,
                            [v['work'][0] for w,v in known_works.items() if coordinates(w)[0]==account],request_rows,
                            contract=plan['args'].get('handoff_contract'),begin_index=first_begin.get(work),query_events=query_events.get(account,()))
                    validate_transition(plan,before,after,work)
                    if plan['args'].get('handoff_contract')==2: raw_handoffs.add(work)
                elif plan['action']=='FINISH_CLOSE_CYCLE':
                    if work not in atomic_starts: raise ValueError('ORDER_CYCLE_START_REQUIRED')
                    args=plan['args']
                    if args.get('cross_day_contract')==1 and (resume_contracts.get(work,{}).get('cross_day_contract')!=1 or resume_contracts[work].get('rollover_day')!=args['rollover_day']):
                        raise ValueError('INVALID_CROSS_DAY_FINISH_HISTORY')
                    other_unresolved=any(w!=work and coordinates(w)[0]==account and v['work'][0][6] not in ('SUCCEEDED','ROLLED_OVER') for w,v in known_works.items())
                    if parse_identifier(work).work_kind.value=='F' and not common_final and other_unresolved:
                        raise ValueError('UNRESOLVED_WORK')
                    frozen=()
                    if args.get('close_contract')==3:
                        other_unresolved,frozen=closure_scope(plan,work,before['order_domain'],history)
                    validate_transition(plan,before,after,work,coverage_order=history,initial=atomic_starts[work],other_unresolved=other_unresolved,prior_frozen=frozen,release_proofs=release_proofs if business_schema_version==5 else None,dispositions=dispositions.get(work,{}) if args.get('scope_contract')==1 else None)
                    from .order_workflow import _record_dispositions
                    dispositions[work]=_record_dispositions(dispositions.get(work,{}),args)
                    if business_schema_version==5 and (args.get('cross_day_contract')==1 or args.get('scope_contract')==1):
                        from .order_workflow import _record_safe_release
                        old_ships={tuple(r[:2]):r for r in before['order_domain']['shipments']}
                        new_ships={tuple(r[:2]):r for r in after['order_domain']['shipments']}
                        _record_safe_release(release_proofs,plan,work,[dict(table='shipments',before=old_ships.get(k),after=r)
                            for k,r in new_ships.items() if old_ships.get(k)!=r])
                    if after['run'][0][3]!='IN_PROGRESS': atomic_starts[work]=None
                else:
                    query=plan['action'] in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY')
                    prior_q=query and begin_contracts.get(work)==3 and any(coordinates(w)[0]==account and coordinates(w)[1]<coordinates(work)[1] and v['work'][0][3]=='Q' and v['work'][0][6] in ('FAILED','PARTIAL') for w,v in known_works.items())
                    if prior_q:
                        from ._day_start_capture import _require_handoff_root
                        _require_handoff_root(plan['args'],coordinates(work)[1])
                    if query and not prior_q and not before['session']:
                        day=coordinates(work)[1]
                        other=[d for (a,d),rows in known_sessions.items() if a==account and d!=day and rows and rows[0][3]=='OPEN']
                        if other:
                            if business_schema_version!=5 or begin_contracts.get(work) not in (2,3) or any(d>=day for d in other):
                                raise ValueError('INVALID_CROSS_DAY_QUERY_HISTORY')
                            from .workflow_store import _cross_day_query_scope
                            try: _cross_day_query_scope(account,day,plan['args']['batch']['expected_items'],before['order_domain'],capture_roots,other)
                            except BoundaryError as exc: raise ValueError('INVALID_CROSS_DAY_QUERY_HISTORY') from exc
                    validate_transition(plan,before,after,work)
                if track_prior:
                    from .order_workflow import _record_prior_session_scope
                    _record_prior_session_scope(prior_scopes,query_sessions,plan,work,before,after,history,capture_roots,known_sessions)
                if plan['action'] in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
                    history.append(plan['args']['execution'])
                    if business_schema_version==5:
                        query_events.setdefault(account,[]).append((audit_row[0],plan,next(r for r in after['order_domain']['order_coverage'] if r[1]==history[-1])))
                    if plan['action']=='FINISH_DAY_START_QUERY' and plan['args']['capture_command'] is None:
                        capture_roots[key]=(capture,plan['args']['execution'])
                        closure_roots.append((plan['args'],audit_row[0]))
                known_orders[account]=after.pop('order_domain'); before.pop('order_domain')
            prev_before=before.pop('previous',None); prev_after=after.pop('previous',None)
            if before!=project(work) or (prev_before is None)!=(prev_after is None):
                raise ValueError
            if prev_before is not None:
                if plan['action']!='FINISH_ROLLOVER' or len(prev_before['session'])!=1:
                    raise ValueError
                account,day=prev_before['session'][0][1:3]
                if account!=coordinates(work)[0] or day>=coordinates(work)[1] or prev_before!=day_project(account,day):
                    raise ValueError
                if set(prev_before['works'])!=set(prev_after['works']) or len(prev_after['session'])!=1:
                    raise ValueError
                for w,s in prev_after['works'].items():
                    if coordinates(w)!=(account,day) or s['session']!=prev_after['session']:
                        raise ValueError
                    put(w,s)
                if prev_after!=day_project(account,day):
                    raise ValueError
            put(work,after)
            if business_schema_version in (6,7) and parse_identifier(work).work_kind.value=='Q' and plan['action'] in ('BEGIN','RESUME'):
                query_starts[after['attempts'][-1][0]]=plan['args'].get('query_scope_v2')
                if plan['args'].get('query_scope_v2') is not None: pending_query_scopes.setdefault(account,[]).append((work,plan['args']['query_scope_v2']))
            last_event[work]=audit_row[0]
            if business_schema_version==5 and plan['action']=='BEGIN': first_begin.setdefault(work,audit_row[0])
            if plan['action'] in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
                latest_query[coordinates(work)[0]]=(key,plan,audit_row[0])
        if seen!=set(by_op):
            raise ValueError
        if order_domain is not None:
            actual={k:sorted((r for d in known_orders.values() for r in d[k]),key=lambda r:tuple(r)) for k in ORDER_NAMES}
            current={k:sorted((list(r) for r in order_domain[k]),key=lambda r:tuple(r)) for k in ORDER_NAMES}
            if actual!=current:
                raise ValueError
        expected_days=sorted({coordinates(w)[1] for w in known_works})
        expected_accounts=sorted({coordinates(w)[0] for w in known_works})
        expected_sessions=sorted((r for rows in known_sessions.values() for r in rows),key=lambda r:r[0])
        projections=[sorted((r for s in known_works.values() for r in s[k]),key=order) for k,order in
                     zip(fields,(lambda r:r[0],lambda r:r[0],lambda r:r[0],lambda r:(r[0],r[1])))]
        expected=[[[d] for d in expected_days],[[a] for a in expected_accounts],expected_sessions,*projections]
        if _canonical(expected)!=_canonical(workflow):
            raise ValueError
        if not allow_unresolved and (any(r[6] not in ('SUCCEEDED','ROLLED_OVER') for r in works) or any(r[3]=='RUNNING' for r in attempts) or any(r[3]=='IN_PROGRESS' for r in runs)):
            raise BoundaryError('UNRESOLVED_WORKFLOW')
        if closure_capture is not None:
            work,plan=closure_capture
            if plan['action']=='CLOSE_PRIOR_SESSION':
                if business_schema_version in (6,7):
                    from .order_workflow import _schema6_prior_session_eligible
                    account,day=coordinates(work); history=coverage_order.get(account,[])
                    closure_capture.append(bool(history and plan['args']['coverage_execution']==history[-1] and _schema6_prior_session_eligible(known_orders[account],account,day,history,[v['work'][0] for v in known_works.values()],[r for rows in known_sessions.values() for r in rows],[r for v in known_works.values() for r in v['revisions']])))
                else: closure_capture.append(prior_scope(plan,work))
            else:
                account=parse_identifier(plan['args']['coverage_execution']).account_code
                closure_capture.append(closure_scope(plan,work,known_orders[account],coverage_order[account]))
        return atomic_starts
    except (TypeError,ValueError,KeyError,IndexError,AttributeError) as exc:
        raise BoundaryError('BACKUP_WORKFLOW_EVIDENCE_MISMATCH') from exc

def _snapshot(sql, *, allow_unresolved_workflow=False, persistent_binding=None,
              allow_unresolved_refs=None):
    # Legacy behavior remains unchanged. Persistent ORDER support is a separate
    # explicit binding, not implied by allowing unresolved work.
    if persistent_binding is None and allow_unresolved_refs is not None:
        raise BoundaryError('PERSISTENT_SNAPSHOT_POLICY_REQUIRED')
    if persistent_binding is not None and type(allow_unresolved_refs) is not bool:
        raise BoundaryError('PERSISTENT_SNAPSHOT_POLICY_REQUIRED')
    refs_unresolved = allow_unresolved_workflow if persistent_binding is None else allow_unresolved_refs
    if sql.execute('PRAGMA integrity_check')[0] != [('ok',)]:
        raise BoundaryError('BACKUP_INTEGRITY_FAILED')
    if sql.execute('PRAGMA foreign_key_check')[0]:
        raise BoundaryError('BACKUP_FOREIGN_KEY_FAILED')
    identity = sql.execute('SELECT singleton,identity,generation FROM db_identity')[0]
    if (len(identity) != 1 or identity[0][0] != 1 or
            type(identity[0][2]) is not int or identity[0][2] < 1):
        raise BoundaryError('BACKUP_IDENTITY_INVALID')
    if sql.execute("SELECT COUNT(*) FROM operation_registry WHERE state!='APPLIED'")[0] != [(0,)]:
        raise BoundaryError('UNRESOLVED_OPERATION')
    tables = [sql.execute('SELECT * FROM ' + table + ' ORDER BY ' + key)[0]
              for table,key in (('synthetic_item','target'), ('operation_registry','operation_id'),
                                ('audit_trail','audit_id'))]
    table_names={r[0] for r in sql.execute("SELECT name FROM sqlite_master WHERE type='table'")[0]}
    base_names={'db_identity','synthetic_item','operation_registry','audit_trail'}
    workflow_names={name for name,_ in _WORKFLOW_TABLES}
    from .order_workflow import ORDER_NAMES, validate_projection
    order_domain=None
    managed_names=base_names|workflow_names|{'workflow_dispatches','workflow_runtime_scope','request_attempts','log_event_refs'}
    if persistent_binding is not None:
        from ._persistent_schema import BINDING_TABLE
        if table_names != managed_names|ORDER_NAMES|{BINDING_TABLE}:
            raise BoundaryError('BACKUP_SCHEMA_UNSUPPORTED')
        order_domain=validate_projection(sql,binding=persistent_binding)
        table_names=managed_names
    elif table_names==managed_names|ORDER_NAMES:
        if not allow_unresolved_workflow:
            raise BoundaryError('ORDER_BACKUP_UNSUPPORTED')
        order_domain=validate_projection(sql)
        table_names=managed_names
    if table_names==base_names:
        _validate_recovery(tables)
    elif table_names in (base_names|workflow_names,base_names|workflow_names|{'workflow_dispatches','workflow_runtime_scope','request_attempts','log_event_refs'}):
        workflow=[sql.execute('SELECT * FROM '+name+' ORDER BY '+order)[0] for name,order in _WORKFLOW_TABLES]
        _validate_workflow_recovery(tables,workflow,allow_unresolved=allow_unresolved_workflow,order_domain=order_domain,business_schema_version=getattr(persistent_binding,'business_schema_version',4))
        tables.extend(workflow)
        if 'workflow_dispatches' in table_names:
            from .workflow_runtime import _validate_dispatches
            tables.extend(_validate_dispatches(sql,allow_unresolved=refs_unresolved))
            from .workflow_artifacts import validate_artifact_refs
            tables.extend(validate_artifact_refs(sql,allow_unresolved=refs_unresolved))
    else:
        raise BoundaryError('BACKUP_SCHEMA_UNSUPPORTED')
    if order_domain is not None:
        tables.extend(order_domain[k] for k in sorted(order_domain))
    if persistent_binding is not None:
        tables.append([persistent_binding.row])
    data = json.dumps(tables, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')
    return identity[0][1], identity[0][2], hashlib.sha256(data).hexdigest(), tuple(map(len,tables))


def _hash(db):
    db._root.validate()
    with db.path.open('rb') as f:
        length = os.fstat(f.fileno()).st_size
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    db._root.validate()
    return digest, length


def _observe(db, *, validator=_snapshot):
    result = db._run(validator, read_only=True)
    if not result.ok:
        db._blocked = True
        raise BoundaryError(result.error or 'BACKUP_OBSERVATION_FAILED')
    return result.value


def _copy(source, target, expected_identity, *, validator=_snapshot):
    """Copy from a consistent source transaction, never retry a failed copy."""
    target._check_owner()
    def progress(status, remaining, total):
        if status not in (sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE):
            raise BoundaryError('BACKUP_BUSY_OR_ERROR')

    source_observed = False
    def action(sql):
        nonlocal source_observed
        snapshot = validator(sql)
        if snapshot[:2] != expected_identity:
            raise BoundaryError('BACKUP_IDENTITY_MISMATCH')
        source_observed = True
        target._root.validate()
        target._busy = True
        conn = None
        primary = None
        try:
            conn = dbm._connect(target.path, False)
            sql._conn.backup(conn, pages=128, progress=progress, sleep=0)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                if conn is not None:
                    conn.close()
            except BaseException as exc:
                target._blocked = True
                source._blocked = True
                if primary is None:
                    if not isinstance(exc, Exception):
                        raise
                    raise BoundaryError('BACKUP_TARGET_CLOSE_FAILED') from exc
                primary.add_note('BACKUP_TARGET_CLOSE_FAILED:' + type(exc).__name__)
            finally:
                target._busy = False
        target._root.validate()
        return snapshot

    result = source._run(action, read_only=True)
    if not result.ok:
        if not source_observed or result.failure_stage != 'WORK' or result.rollback_error or result.cleanup_errors:
            source._blocked = True
        error = BoundaryError(result.error or 'BACKUP_SOURCE_FAILED')
        if target._blocked:
            error.add_note('BACKUP_TARGET_CLOSE_FAILED')
        if result.cleanup_errors:
            error.add_note(';'.join(result.cleanup_errors))
        raise error
    try:
        source._root.validate()
    except BaseException:
        source._blocked = True
        raise
    snapshot = _observe(target, validator=validator)
    if snapshot != result.value:
        raise BoundaryError('BACKUP_CONTENT_MISMATCH')
    return snapshot


def _copy_schema6_candidate(source,target,binding,accounts,config,master):
    """Verified SQLite copy of an isolated, mock-only schema6 candidate.

    Reuse the existing consistent copy and comparison boundary, including
    historical MASTER verification on one read snapshot. No persistent
    pair, terminal fence, dispatch/raw artifact or activation contract is
    admitted here. The caller owns both disposable files; the target must
    be empty. This is not a public backup/restore or recovery entrypoint.
    """
    from ._db_boundary import OwnedRoot
    from ._persistent_schema import _OpsBindingSchema6Candidate
    from ._ledger_v2 import _physical_snapshot
    from ._persistent_history import _verify_schema6_candidate_history
    from .product_master import SyntheticProductMaster
    if (type(binding) is not _OpsBindingSchema6Candidate or
            type(source) is not dbm.DisposableDatabase or type(target) is not dbm.DisposableDatabase or
            type(source._root) is not OwnedRoot or type(target._root) is not OwnedRoot or
            type(master) is not SyntheticProductMaster or type(master._db) is not dbm.DisposableDatabase or
            type(master._db._root) is not OwnedRoot or getattr(master,'_persistent_binding',None) is not None or
            len({source.path,target.path,master._db.path})!=3):
        raise BoundaryError('SCHEMA6_CANDIDATE_COPY_SCOPE')
    source._check_owner(); target._check_owner(); master._check()
    source._root.validate(); target._root.validate()
    if target.path.stat().st_size!=0:
        raise BoundaryError('SCHEMA6_CANDIDATE_COPY_TARGET_NOT_EMPTY')
    def with_master(master_sql):
        def validator(sql):
            physical=_physical_snapshot(sql,binding)
            # No assertion of managed/terminal or external-file evidence.
            # Reject rather than silently ignoring any such record.
            if (sql.execute('SELECT last_effect_json FROM workflow_runtime_scope')[0]!=[(None,)] or
                    any(sql.execute('SELECT 1 FROM '+table+' LIMIT 1')[0] for table in
                        ('workflow_dispatches','request_attempts','log_event_refs'))):
                raise BoundaryError('SCHEMA6_CANDIDATE_COPY_MANAGED_EVIDENCE')
            _verify_schema6_candidate_history(sql,config,master,master_sql,ops_binding=binding,accounts=accounts)
            return physical
        return _copy(source,target,(binding.logical_identity,1),validator=validator)
    result=master._db._run(with_master,read_only=True)
    if not result.ok:
        # No usable destination is reported on failure. Preserve an uncertain
        # nonempty copy; a still-empty disposable target needs no hold.
        try:
            target._root.validate()
            if target.path.stat().st_size:
                target._blocked=True
        except BaseException:
            target._blocked=True
            raise
        raise BoundaryError(result.error or 'SCHEMA6_CANDIDATE_COPY_FAILED')
    return result.value


class BackupSnapshot:
    """Read-only snapshot handle (including a restored, inactive candidate)."""
    def __init__(self, db, info):
        self._db = db
        self._info = info

    @property
    def path(self):
        return self._db.path

    @property
    def manifest_path(self):
        return self._db._root.manifest

    @property
    def info(self):
        return self._info

    @property
    def cleanup_blocked(self):
        return self._db.cleanup_blocked

    def verify(self):
        """Require both physical copy integrity and synthetic recovery evidence.

        A structurally valid but inconsistent source/snapshot is not a
        certified recovery candidate. No operational activation is implied.
        """
        self._db._check_owner()
        try:
            self._db._root.validate()
            if self.manifest_path.read_bytes() != _manifest(self.info):
                raise BoundaryError('BACKUP_MANIFEST_MISMATCH')
            if _hash(self._db) != (self.info.sha256, self.info.byte_count):
                raise BoundaryError('BACKUP_HASH_MISMATCH')
            if _observe(self._db) != (self.info.identity, self.info.generation,
                                      self.info.content_sha256, self.info.counts):
                raise BoundaryError('BACKUP_CONTENT_MISMATCH')
            return self.info
        except BaseException:
            self._db._blocked = True
            raise

    def restore(self):
        """Create inactive candidate, never overwrite or replay the live source."""
        if self.info.kind != 'BACKUP':
            raise BoundaryError('RESTORE_REQUIRES_BACKUP')
        self.verify()
        return _create_snapshot(self._db, (self.info.identity,self.info.generation),
                                parent=self.info)

    def cleanup(self):
        self.verify()
        self._db.cleanup()


def _create_snapshot(source, expected_identity, *, parent=None):
    target = dbm.DisposableDatabase(_backup_manifest=True)
    try:
        snap = _copy(source, target, expected_identity)
        identity, generation, content, counts = snap
        if parent is not None:
            if (content, counts) != (parent.content_sha256, parent.counts):
                raise BoundaryError('BACKUP_CONTENT_MISMATCH')
            identity, generation = uuid.uuid4().hex, generation + 1
            def update(sql):
                if sql.execute('UPDATE db_identity SET identity=?,generation=? WHERE singleton=1 AND identity=? AND generation=?',
                               (identity,generation,*expected_identity))[1] != 1:
                    raise BoundaryError('RESTORE_IDENTITY_MISMATCH')
            result = target._run(update)
            if not result.ok:
                raise BoundaryError(result.error or 'RESTORE_IDENTITY_FAILED')
            if _observe(target) != (identity,generation,content,counts):
                raise BoundaryError('RESTORE_CONTENT_MISMATCH')
        digest, length = _hash(target)
        info = SnapshotInfo(1, 'RESTORED' if parent else 'BACKUP',
                            datetime.now(timezone.utc).isoformat(), *expected_identity,
                            identity,generation,digest,length,content,counts,
                            parent.sha256 if parent else None)
        target._root.validate()
        with target._root.manifest.open('r+b') as f:
            if f.read(1):
                raise BoundaryError('MANIFEST_NOT_EMPTY')
            f.write(_manifest(info))
            f.flush()
            os.fsync(f.fileno())
        handle = BackupSnapshot(target,info)
        handle.verify()
        return handle
    except BaseException as exc:
        target._blocked = True
        exc.add_note('Preserved synthetic snapshot root: ' + str(target.path.parent))
        raise


def create_backup(store):
    """Back up only an initialized owned synthetic store with no pending work."""
    if type(store) is not OperationStore:
        raise BoundaryError('BACKUP_REQUIRES_OWNED_STORE')
    store._check()
    if store._managed_active or store.cleanup_blocked:
        raise BoundaryError('BACKUP_SOURCE_BLOCKED')
    return _create_snapshot(store._db, (store._identity,1))


def create_workflow_backup(store):
    """Back up an owned internal workflow store; no activation or attach."""
    from .workflow_store import WorkflowStore
    if type(store) is not WorkflowStore:
        raise BoundaryError('BACKUP_REQUIRES_WORKFLOW_STORE')
    store._guard()
    if store.cleanup_blocked:
        raise BoundaryError('BACKUP_SOURCE_BLOCKED')
    return _create_snapshot(store._db,(store._identity,1))
