"""Private DELTA_V2 logical history adapter (full-only).

No pair creation, trust promotion or public workflow entry here. Callers must
own the transaction; R4-C supplies independently expected mutation evidence.
"""
import hashlib

from ._db_boundary import BoundaryError
from . import _ledger_v2 as fmt
from .identifiers import IdentifierKind, parse_identifier
from .operation_store import _canonical
from .order_workflow import ORDER_TABLES, validate_projection
from .workflow_store import _token

_LIFECYCLE = {'session':'work_sessions','work':'work_executions',
              'attempts':'execution_attempts','run':'close_runs','revisions':'run_scope_revisions'}
_NAMES = tuple(name for name,_ in ORDER_TABLES)


def _account(work, accounts):
    p = parse_identifier(work)
    fmt._require(p.kind is IdentifierKind.WORK and p.account_code in accounts,
                 'DELTA_V2_ACCOUNT_MISMATCH')
    return p.account_code


_PLAN_FIELDS = {
    'BEGIN': {'account','day','kind'},
    'START_CLOSE': {'account','day','kind','targets','coverage_execution','evidence','config'},
    'FINISH_QUERY': {'execution','evidence','observed_count','batch','config'},
    'FINISH_QUERY_CYCLE': {'execution','evidence','observed_count','batch','config'},
    'FINISH_DAY_START_QUERY': {'execution','evidence','observed_count','batch','config','capture','capture_sha256','capture_command'},
    'DAY_START_SWITCH': {'execution','previous_session','evidence','observed_count','batch','config','capture','capture_sha256','capture_command','capture_reuse_contract'},
    'PAUSE': {'execution','evidence','failed'},
    'RESUME': {'work'},
    'HANDOFF_QUERY_SCOPE': {'work','successor_command'},
    'CLOSE_PRIOR_SESSION': {'work','coverage_execution','evidence'},
    'FREEZE': {'execution','scope','evidence','config'},
    'REVISE': {'execution','expected_revision','scope','evidence'},
    'FINISH_CLOSE': {'execution','evidence','empty','mock_boxes'},
    'FINISH_CLOSE_CYCLE': {'execution','evidence','mock_boxes','resolutions','coverage_execution','config'},
}


def _new_final_contract(plan,input_limit_version):
    action=plan['action']; args=plan['args']
    if input_limit_version!=2 or action not in ('START_CLOSE','RESUME','FINISH_CLOSE_CYCLE'): return False
    if action=='START_CLOSE': return args['kind']=='F'
    p=parse_identifier(args['work'] if action=='RESUME' else args['execution'])
    fmt._require(p.kind is (IdentifierKind.WORK if action=='RESUME' else IdentifierKind.EXECUTION))
    return p.work_kind.value=='F'


def _validate_plan_fields(plan,input_limit_version,*,new=False,business_schema_version=4):
    # Physical format 7 uses the unchanged grouped business contract 6.
    if business_schema_version==7: business_schema_version=6
    fmt._require(type(plan) is dict and set(plan)=={'action','args'})
    action=plan['action']; args=plan['args']
    fmt._require(type(action) is str and action in _PLAN_FIELDS and type(args) is dict)
    if 'grouped_close_contract' in args:
        fmt._require(business_schema_version==6 and input_limit_version==2 and action in ('START_CLOSE','FINISH_CLOSE_CYCLE','RESUME')
                     and type(args['grouped_close_contract']) is int and args['grouped_close_contract']==1
                     and set(args)==_PLAN_FIELDS[action]|{'grouped_close_contract'}|({'continuity_contract'} if action in ('START_CLOSE','RESUME') else set())|({'rollover_day'} if action in ('RESUME','FINISH_CLOSE_CYCLE') and 'rollover_day' in args else set())
                     and (action not in ('START_CLOSE','RESUME') or type(args['continuity_contract']) is int and args['continuity_contract']==3),
                     'SCHEMA6_CLOSE_LEDGER_CONTRACT')
        return
    if 'capture_v2' in args or 'capture_v3' in args:
        field='capture_v3' if 'capture_v3' in args else 'capture_v2'
        fmt._require(business_schema_version==6 and input_limit_version==2 and action=='FINISH_QUERY_CYCLE'
                     and set(args)==_PLAN_FIELDS[action]|{field,'capture_sha256','groups'},'SCHEMA6_QUERY_LEDGER_CONTRACT')
        from ._day_start_capture import _decode_managed_capture,_exact_managed_batch
        cap=_decode_managed_capture(args)
        _exact_managed_batch(cap,args['batch'])
        fmt._require(type(args['groups']) is list and all(type(g) is dict and set(g)=={'account','order_key','external_delivery_key','item_keys','complete','route'} and type(g['item_keys']) is list for g in args['groups']),'SCHEMA6_QUERY_LEDGER_CONTRACT')
        return
    if action in ('HANDOFF_QUERY_SCOPE','CLOSE_PRIOR_SESSION'):
        fmt._require((business_schema_version in (5,6)) and input_limit_version==2,'QUERY_HANDOFF_SCHEMA5_REQUIRED')
    query_scope='query_scope_v2' in args
    if query_scope:
        fmt._require(business_schema_version==6 and input_limit_version==2 and
            ((action=='BEGIN' and args.get('kind')=='Q') or (action=='RESUME' and parse_identifier(args['work']).work_kind.value=='Q')) and
            args.get('continuity_contract')==3,'QUERY_SCOPE_V2_INVALID')
        from ._day_start_capture import _decode_query_scope_v2
        _decode_query_scope_v2(args['query_scope_v2'],args['account'] if action=='BEGIN' else parse_identifier(args['work']).account_code)
    handoff='handoff_contract' in args
    fmt._require(not handoff or (action=='HANDOFF_QUERY_SCOPE' and type(args['handoff_contract']) is int and (business_schema_version,args['handoff_contract']) in ((5,2),(6,3))),'INVALID_HANDOFF_CONTRACT')
    if action=='CLOSE_PRIOR_SESSION':
        fmt._require(type(args.get('continuity_contract')) is int and args['continuity_contract']==3,'INVALID_CONTINUITY_CONTRACT')
    if action in ('FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
        fmt._require(input_limit_version==2,'DAY_START_PROFILE2_REQUIRED')
    if action=='DAY_START_SWITCH':
        fmt._require(args.get('capture') is None and args.get('capture_command') is not None and type(args.get('capture_reuse_contract')) is int and args['capture_reuse_contract']==1,'CAPTURE_REUSE_REFERENCE_REQUIRED')
    switch_scope=action=='DAY_START_SWITCH' and 'switch_scope_contract' in args
    fmt._require(not switch_scope or (type(args['switch_scope_contract']) is int and args['switch_scope_contract']==1),'INVALID_SWITCH_SCOPE_CONTRACT')
    fmt._require(not new or action!='DAY_START_SWITCH' or switch_scope,'INVALID_SWITCH_SCOPE_CONTRACT')
    continuity='continuity_contract' in args
    eligible_continuity=(input_limit_version==2 and ((business_schema_version==5 and
        (action in ('START_CLOSE','RESUME','CLOSE_PRIOR_SESSION') or (action=='BEGIN' and args.get('kind')=='Q'))) or
        (business_schema_version==6 and (action=='CLOSE_PRIOR_SESSION' or (action=='BEGIN' and args.get('kind')=='Q') or
            (action=='RESUME' and parse_identifier(args['work']).work_kind.value=='Q')))))
    fmt._require(not continuity or (eligible_continuity and type(args['continuity_contract']) is int and args['continuity_contract'] in ((3,) if action=='RESUME' else (1,2,3))),'INVALID_CONTINUITY_CONTRACT')
    fmt._require(not new or not eligible_continuity or args.get('continuity_contract')==3,'INVALID_CONTINUITY_CONTRACT')
    marked='close_contract' in args
    capture_day = action=='FINISH_DAY_START_QUERY' and 'acquisition_day' in args
    capture_reuse = action=='FINISH_DAY_START_QUERY' and 'capture_reuse_contract' in args
    scope_union=action=='FINISH_DAY_START_QUERY' and 'scope_union_contract' in args
    fmt._require(not scope_union or (type(args['scope_union_contract']) is int and args['scope_union_contract']==1),'CAPTURE_SCOPE_CONTRACT_INVALID')
    prior_scope=action=='FINISH_DAY_START_QUERY' and 'prior_scope_contract' in args
    fmt._require(not prior_scope or (capture_day and scope_union and type(args['prior_scope_contract']) is int and args['prior_scope_contract']==1),'CAPTURE_PRIOR_SCOPE_CONTRACT_INVALID')
    retirement='retirement_contract' in args
    fmt._require(not retirement or (action=='FINISH_DAY_START_QUERY' and business_schema_version==5 and
        input_limit_version==2 and scope_union and not prior_scope and args.get('capture_command') is None and
        type(args['retirement_contract']) is int and args['retirement_contract'] in (1,2)),'CAPTURE_RETIREMENT_CONTRACT_INVALID')
    fmt._require(not (new and retirement) or args['retirement_contract']==2,'CAPTURE_RETIREMENT_CONTRACT_INVALID')
    rollover=action in ('FINISH_CLOSE_CYCLE','RESUME') and 'rollover_day' in args
    fmt._require(not rollover or input_limit_version==2,'DAY_START_PROFILE2_REQUIRED')
    cross='cross_day_contract' in args
    fmt._require(not cross or (rollover and business_schema_version==5 and type(args['cross_day_contract']) is int and args['cross_day_contract']==1),'INVALID_CROSS_DAY_CONTRACT')
    fmt._require(not (new and business_schema_version==5 and rollover and action=='RESUME') or cross,'INVALID_CROSS_DAY_CONTRACT')
    scope_contract='scope_contract' in args
    scope_eligible=(business_schema_version==5 and input_limit_version==2 and action in ('RESUME','FINISH_CLOSE_CYCLE') and parse_identifier(args['work'] if action=='RESUME' else args['execution']).work_kind.value in ('P','F'))
    fmt._require(not scope_contract or (scope_eligible and type(args['scope_contract']) is int and args['scope_contract']==1),'INVALID_RESIDUAL_SCOPE_CONTRACT')
    fmt._require(not new or not scope_eligible or scope_contract,'INVALID_RESIDUAL_SCOPE_CONTRACT')
    fmt._require(set(args)==_PLAN_FIELDS[action]|({'query_scope_v2'} if query_scope else set())|({'handoff_contract'} if handoff else set())|({'scope_contract'} if scope_contract else set())|({'rollover_day'} if rollover else set())|({'close_contract'} if marked else set())|({'acquisition_day'} if capture_day else set())|({'capture_reuse_contract'} if capture_reuse else set())|({'scope_union_contract'} if scope_union else set())|({'prior_scope_contract'} if prior_scope else set())|({'switch_scope_contract'} if switch_scope else set())|({'continuity_contract'} if continuity else set())|({'cross_day_contract'} if cross else set())|({'retirement_contract'} if retirement else set()))
    fmt._require(not capture_reuse or (type(args['capture_reuse_contract']) is int and args['capture_reuse_contract']==1 and args['capture_command'] is not None),'CAPTURE_REUSE_REFERENCE_REQUIRED')
    eligible=_new_final_contract(plan,input_limit_version)
    scoped=eligible and business_schema_version==5 and (action=='START_CLOSE' or (action=='FINISH_CLOSE_CYCLE' and not rollover))
    fmt._require(not marked or (eligible and type(args['close_contract']) is int and args['close_contract'] in ((2,3) if scoped else (2,))),'INVALID_CLOSE_CONTRACT')
    fmt._require(not (new or rollover) or not eligible or marked,'INVALID_CLOSE_CONTRACT')
    fmt._require(not new or not scoped or args.get('close_contract')==3,'INVALID_CLOSE_CONTRACT')


def _validate_plan_payload(plan,input_limit_version):
    from ._persistent_runtime import _validate_payload
    from ._persistent_fence import _INTENT_LIMIT
    fmt._require(type(input_limit_version) is int and input_limit_version in (1,2))
    limit=_INTENT_LIMIT if input_limit_version==1 else None
    _validate_payload(plan,limit=limit)
    args=plan['args']; action=plan['action']
    if 'config' in args:
        from .order_resolution import PlanningLimits,_validate_limit_contract
        from .product_master import _int
        try:
            config=args['config']
            if type(config) is not dict or set(config)!={'identity','contract_id','limits'}:
                raise ValueError('INVALID_HISTORY_CONFIG')
            _int(config['contract_id'])
            _validate_limit_contract(PlanningLimits(**config['limits']),input_limit_version)
        except (ValueError,TypeError,KeyError) as exc:
            raise BoundaryError('DELTA_V2_HISTORY_PROFILE_MISMATCH') from exc
    if action in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
        # Normalized observations are dictionaries, not dataclasses. Preserve
        # the existing admission's per-observation byte limit in history too.
        batch=args['batch']
        fmt._require(type(batch) is dict and type(batch.get('observations')) is list)
        for observation in batch['observations']:
            fmt._require(type(observation) is dict)
            if len(fmt._bytes(observation))>32*1024:
                raise ValueError('PERSISTENT_OBSERVATION_LIMIT')


def _plan_for_work(text,work,*,input_limit_version=1,business_schema_version=4):
    from .identifiers import make_session_code,make_work_code
    from ._persistent_fence import _INTENT_LIMIT
    fmt._require(type(input_limit_version) is int and input_limit_version in (1,2))
    limit=_INTENT_LIMIT if input_limit_version==1 else None
    fmt._require(fmt._text(text) and (limit is None or len(text.encode('utf-8'))<=limit))
    plan=fmt._parse(text.encode('utf-8'))
    # Physical format 7 uses the unchanged grouped business contract 6.
    if business_schema_version==7: business_schema_version=6
    fmt._require(type(plan) is dict and set(plan)=={'action','args'})
    action=plan['action']; args=plan['args']
    _validate_plan_fields(plan,input_limit_version,business_schema_version=business_schema_version)
    _validate_plan_payload(plan,input_limit_version)
    p=parse_identifier(work)
    if action in ('BEGIN','START_CLOSE'):
        fmt._require((args['account'],args['day'],args['kind'])==
                     (p.account_code,p.work_date.isoformat(),p.work_kind.value))
        if action=='START_CLOSE':
            _token(args['evidence'],'EVIDENCE_')
            e=parse_identifier(args['coverage_execution'])
            fmt._require(p.work_kind.value in ('P','F') and e.kind is IdentifierKind.EXECUTION and e.work_kind.value=='Q' and (e.account_code,e.work_date)==(p.account_code,p.work_date))
    elif action=='HANDOFF_QUERY_SCOPE':
        fmt._require(args['work']==work and p.work_kind.value=='Q')
        _token(args['successor_command'],'CMD_')
    elif action=='CLOSE_PRIOR_SESSION':
        q=parse_identifier(args['coverage_execution'])
        fmt._require(args['work']==work and p.work_kind.value=='Q' and p.work_no==1 and
                     q.kind is IdentifierKind.EXECUTION and q.work_kind.value=='Q' and q.account_code==p.account_code,
                     'PRIOR_SESSION_NOT_ELIGIBLE')
        _token(args['evidence'],'EVIDENCE_')
    elif action=='RESUME':
        fmt._require(args['work']==work)
        if 'rollover_day' in args:
            from datetime import date
            day=args['rollover_day']
            fmt._require(p.work_kind.value in ('P','F') and type(day) is str and date.fromisoformat(day).isoformat()==day and day>p.work_date.isoformat(),'ORDER_ROLLOVER_FACTS_REQUIRED')
    else:
        e=parse_identifier(args['execution'])
        fmt._require(e.kind is IdentifierKind.EXECUTION and
                     make_work_code(make_session_code(e.account_code,e.work_date),e.work_kind,e.work_no)==work)
        _token(args['evidence'],'EVIDENCE_')
        if action in ('FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
            fmt._require(e.work_kind.value=='Q')
        if action in ('FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
            from ._day_start_capture import _binding_shape
            _binding_shape(args,args['execution'])
            if action=='DAY_START_SWITCH':
                prior=parse_identifier(args['previous_session'])
                fmt._require(p.work_no==1 and e.execution_no==1 and prior.kind is IdentifierKind.SESSION and prior.account_code==p.account_code and prior.work_date<p.work_date,'DAY_START_SWITCH_IDENTITY')
        if action=='FINISH_CLOSE_CYCLE':
            q=parse_identifier(args['coverage_execution'])
            fmt._require(e.work_kind.value in ('P','F') and q.kind is IdentifierKind.EXECUTION and q.work_kind.value=='Q' and q.account_code==p.account_code and (q.work_date.isoformat()==args.get('rollover_day') if args.get('cross_day_contract')==1 or (args.get('grouped_close_contract')==1 and 'rollover_day' in args) else q.work_date==p.work_date))
            if 'rollover_day' in args:
                from datetime import date
                day=args['rollover_day']
                fmt._require(type(day) is str and date.fromisoformat(day).isoformat()==day and day>p.work_date.isoformat(),'ORDER_ROLLOVER_FACTS_REQUIRED')
    return plan


def _split(snapshot, account, *, switch=False, schema_version=4):
    # Normalize tuples from the existing snapshot API to canonical row arrays.
    snapshot = fmt._parse(fmt._bytes(snapshot))
    fields=dict(_LIFECYCLE,**({'previous_session':'work_sessions'} if switch else {}))
    fmt._require(type(snapshot) is dict and set(snapshot)==set(fields)|{'order_domain'})
    life = {k:snapshot[k] for k in fields}
    for name, table in fields.items():
        rows=life[name]
        fmt._require(type(rows) is list)
        keys=[fmt._row_key(table,r,schema_version=schema_version) for r in rows]
        fmt._require(len(set(keys))==len(keys))
        if name=='previous_session':
            fmt._require(len(rows)==1 and rows[0][1]==account)
        elif name in ('session','work','run'):
            fmt._require(len(rows)<=1)
        else:
            # Existing snapshots order attempts by seq, revisions by revision.
            order=[r[2 if name=='attempts' else 1] for r in rows]
            fmt._require(order==sorted(set(order)))
    domain=snapshot['order_domain']
    fmt._require(type(domain) is dict and set(domain)==set(_NAMES))
    maps={}
    for name in _NAMES:
        rows=domain[name]; fmt._require(type(rows) is list)
        keys=[fmt._row_key(name,r,schema_version=schema_version) for r in rows]
        fmt._require(all(k[0]==account for k in keys) and
                     keys==sorted(set(keys),key=fmt._sort_key))
        maps[name]=dict(zip(keys,rows))
    return life,maps


def _domain(maps):
    return {name:[maps[name][k] for k in sorted(maps[name],key=fmt._sort_key)] for name in _NAMES}


def _diff(old,new):
    return [{'table':name,'key':list(key),'before':old[name].get(key),'after':new[name].get(key)}
            for name in _NAMES for key in sorted(old[name].keys()|new[name].keys(),key=fmt._sort_key)
            if old[name].get(key)!=new[name].get(key)]


def _audit_ref(event, side, snapshot):
    return fmt._bytes({'format':event['format'],'ordinal':event['ordinal'],'side':side,
                       'event_sha256':fmt._hash(event),'logical_snapshot_sha256':fmt._hash(snapshot)}).decode('ascii')


def _schema6_candidate_action(plan,work):
    kind=parse_identifier(work).work_kind.value; action=plan['action']; args=plan['args']
    return (action=='PAUSE' and set(args)==_PLAN_FIELDS[action]) or (kind=='Q' and ((action=='FINISH_QUERY_CYCLE' and ('capture_v2' in args or 'capture_v3' in args)) or
            (action in ('BEGIN','RESUME','CLOSE_PRIOR_SESSION') and args.get('continuity_contract')==3) or
            (action=='HANDOFF_QUERY_SCOPE' and (set(args)==_PLAN_FIELDS[action] or (set(args)==_PLAN_FIELDS[action]|{'handoff_contract'} and args['handoff_contract']==3))))) or (
            kind in ('P','F') and action in ('START_CLOSE','FINISH_CLOSE_CYCLE','RESUME') and args.get('grouped_close_contract')==1)


def _encode_event(binding, accounts, ordinal, head, op, work, key, plan_text, before, after, *, coverage_prior=None, start_scopes=()):
    """Pure event representation; not an expected-mutation proof."""
    candidate=binding.business_schema_version in (6,7)
    fmt._require(type(binding) in (*fmt._MANAGED_OPS_BINDINGS,fmt._OpsBindingSchema6Candidate) and (not candidate or type(coverage_prior) is tuple))
    account=_account(work,accounts); _token(key,'CMD_')
    plan=_plan_for_work(plan_text,work,input_limit_version=binding.input_limit_version,business_schema_version=binding.business_schema_version)
    switch=plan['action']=='DAY_START_SWITCH'
    version=binding.business_schema_version
    lb,old=_split(before,account,switch=switch,schema_version=version); la,new=_split(after,account,switch=switch,schema_version=version)
    body={'operation_id':op,'work':work,'before':dict(lb,order_domain=_domain(old)),
          'after':dict(la,order_domain=_domain(new))}
    if candidate:
        fmt._require(_schema6_candidate_action(plan,work),'SCHEMA6_QUERY_LEDGER_CONTRACT')
    if candidate and plan['action']=='FINISH_QUERY_CYCLE':
        from .order_workflow import _validate_schema6_query_coverage_transition
        _validate_schema6_query_coverage_transition(plan,body['before'],body['after'],work,coverage_prior,start_scopes=start_scopes)
    elif not (candidate and 'grouped_close_contract' in plan['args'] and plan['action']!='RESUME'):
        from .order_workflow import validate_transition
        validate_transition(plan,body['before'],body['after'],work)
    # Grouped close requires chronological admission and other-work state.
    # The mandatory candidate prefix check after append verifies both.
    event={'format':3 if switch else 2,'ordinal':ordinal,'operation_id':op,'work':work,'account':account,
           'command_key':key,'plan_sha256':fmt._hash(plan),'prev_event_sha256':head,
           'lifecycle_before':lb,'lifecycle_after':la,'changes':_diff(old,new),
           'logical_result_sha256':fmt._hash(body)}
    fmt._event(fmt._bytes(event).decode('ascii'),schema_version=version)
    return event,body


def _append_event(sql,binding,accounts,*,op,work,key,seq,plan_text,before,after,stamp,coverage_prior=None):
    """Append registry and audit in caller's single write transaction.

    Must be followed by full validation before commit; not a standalone command.
    No commit, reservation, or authoritative result publication in this helper.
    """
    from ._persistent_schema import _verify_ops_v2_binding,_verify_ops_schema6_candidate
    if type(binding) is fmt._OpsBindingSchema6Candidate and type(coverage_prior) is tuple:
        _verify_ops_schema6_candidate(sql,binding)
    else:
        _verify_ops_v2_binding(sql,binding)
    fmt._require(fmt._integer(seq) and seq>0 and op==f'{work}-D{seq:03d}' and
                 fmt._text(stamp) and bool(stamp))
    rows=sql.execute('SELECT * FROM operation_registry')[0]
    n,head=fmt._chain(rows,binding)
    start_scopes=()
    if binding.business_schema_version in (6,7) and fmt._parse(plan_text.encode('utf-8'))['action']=='FINISH_QUERY_CYCLE':
        from ._day_start_capture import _query_unreflected_scopes_v2
        start_scopes=_query_unreflected_scopes_v2(sql,_account(work,accounts),work)
    event,body=_encode_event(binding,accounts,n+1,head,op,work,key,plan_text,before,after,coverage_prior=coverage_prior,start_scopes=start_scopes)
    digest=fmt._hash(event)
    sql.execute("INSERT INTO operation_registry VALUES(?,?,?,?,'WORKFLOW_TRANSITION',1,?,?,'APPLIED',?,?,?,?)",
                (op,work,key,seq,plan_text,event['plan_sha256'],stamp,stamp,fmt._bytes(event).decode('ascii'),digest))
    sql.execute("INSERT INTO audit_trail VALUES(?,?,1,'WORKFLOW',?,?,?,?,?,?)",
                (n+1,op,work,_audit_ref(event,'BEFORE',body['before']),_audit_ref(event,'AFTER',body['after']),
                 fmt._parse(plan_text.encode('utf-8'))['action'],key,stamp))
    return body


def _logical_records(registry,audits,binding,accounts):
    """Yield validated physical event -> original logical registry/audit pair.

    One replay-local order map per account. No durable or cross-call cache.
    Logical stream must be exhausted by the existing lifecycle validator.
    """
    # Schema6 candidate Q coverage gets limited semantic validation. The
    # full replay/authority path is still disabled; row reconstruction alone
    # does not establish the correctness of a business action.
    fmt._require(type(binding) in (*fmt._MANAGED_OPS_BINDINGS,fmt._OpsBindingSchema6Candidate),
                 'DELTA_V2_REPLAY_BINDING_UNSUPPORTED')
    version=binding.business_schema_version
    fmt._chain(registry,binding)
    by_op={r[0]:r for r in registry}; maps={}; seen=set(); query_details={}; pending_scopes={}
    fmt._require(len(registry)==len(audits)==len(by_op))
    for ordinal,audit in enumerate(audits,1):
        op=audit[1]; fmt._require(op in by_op and op not in seen)
        row=by_op[op]; text=row[11]; event=fmt._event(text,schema_version=version); account=_account(row[1],accounts)
        fmt._require(event['ordinal']==ordinal==audit[0] and event['account']==account)
        _token(event['command_key'],'CMD_')
        plan=_plan_for_work(row[6],row[1],input_limit_version=binding.input_limit_version,business_schema_version=binding.business_schema_version)
        if version in (6,7):
            fmt._require(fmt._hash(plan)==event['plan_sha256'],'DELTA_V2_PLAN_DIGEST_MISMATCH')
        current=maps.setdefault(account,{name:{} for name in _NAMES})
        before=dict(event['lifecycle_before'],order_domain=_domain(current))
        for change in event['changes']:
            table=current[change['table']]; key=tuple(change['key'])
            fmt._require(table.get(key)==change['before'],'DELTA_V2_BEFORE_MISMATCH')
            if change['after'] is None: del table[key]
            else: table[key]=change['after']
        after=dict(event['lifecycle_after'],order_domain=_domain(current))
        switch=plan['action']=='DAY_START_SWITCH'
        fmt._require(event['format']==(3 if switch else 2),'DAY_START_EVENT_FORMAT_MISMATCH')
        _split(before,account,switch=switch,schema_version=version)
        _split(after,account,switch=switch,schema_version=version)
        body={'operation_id':op,'work':row[1],'before':before,'after':after}
        if version in (6,7) and plan['action'] in ('BEGIN','RESUME') and plan['args'].get('query_scope_v2') is not None:
            pending_scopes.setdefault(account,[]).append((row[1],plan['args']['query_scope_v2']))
        if version in (6,7) and ('capture_v2' in plan['args'] or 'capture_v3' in plan['args']):
            from .order_workflow import _validate_schema6_query_coverage_transition
            details=query_details.setdefault(account,[])
            try:
                details.append(_validate_schema6_query_coverage_transition(plan,before,after,row[1],tuple(details),start_scopes=tuple(v for w,v in pending_scopes.get(account,()) if w!=row[1])))
                pending_scopes[account]=[]
            except (ValueError,TypeError,KeyError,IndexError,AttributeError) as exc:
                raise BoundaryError('SCHEMA6_QUERY_LEDGER_SEMANTICS') from exc
        # Canonical bytes are local to this event; never reuse across a yield.
        body_raw=fmt._bytes(body); body_hash=hashlib.sha256(body_raw).hexdigest()
        fmt._require(body_hash==event['logical_result_sha256'],'DELTA_V2_LOGICAL_DIGEST_MISMATCH')
        before_raw=fmt._bytes(before); after_raw=fmt._bytes(after)
        event_hash=hashlib.sha256(text.encode('utf-8')).hexdigest()
        before_ref=fmt._bytes({'format':event['format'],'ordinal':ordinal,'side':'BEFORE',
                              'event_sha256':event_hash,'logical_snapshot_sha256':hashlib.sha256(before_raw).hexdigest()}).decode('ascii')
        after_ref=fmt._bytes({'format':event['format'],'ordinal':ordinal,'side':'AFTER',
                             'event_sha256':event_hash,'logical_snapshot_sha256':hashlib.sha256(after_raw).hexdigest()}).decode('ascii')
        fmt._require(audit[2:]==(1,'WORKFLOW',row[1],before_ref,after_ref,
                     plan['action'],row[2],row[10]),'DELTA_V2_AUDIT_MISMATCH')
        seen.add(op)
        yield (*row[:11],body_raw.decode('utf-8'),body_hash),(*audit[:5],before_raw.decode('utf-8'),after_raw.decode('utf-8'),*audit[7:])
    fmt._require(seen==set(by_op))


def _read_records(sql):
    return (sql.execute('SELECT * FROM operation_registry ORDER BY operation_id')[0],
            sql.execute('SELECT * FROM audit_trail ORDER BY audit_id')[0])


def _same_physical_rows(first,second):
    """Exact typed ordered SQL rows, not a digest or loose numeric equality."""
    if type(first) is not type(second) or len(first)!=len(second): return False
    for a,b in zip(first,second):
        if type(a) is not type(b) or len(a)!=len(b): return False
        for left,right in zip(a,b):
            if type(left) is not type(right) or len(left)!=len(right): return False
            if any(type(x) is not type(y) or x!=y for x,y in zip(left,right)):
                return False
    return True


def _full_replay(sql,binding,accounts,*,allow_unresolved_workflow,allow_unresolved_refs,key=None,capture_start=None,_master_config=None,_schema6_transaction=False):
    """Return physical snapshot and optional historical logical body only on
    complete local SQL validation. Cross-MASTER/fence/artifact file authority
    remain required at the enclosing R4-C/D boundary. The private MASTER
    path also returns collected refs only after complete replay and the
    original second read pair has matched exactly in this same snapshot.
    """
    # Managed schema6 requires the explicit managed binding. A candidate
    # remains restricted to the opt-in local transaction check; the enclosing
    # authority boundary must still validate MASTER, fence and artifact files.
    grouped=binding.business_schema_version in (6,7)
    fmt._require(type(binding) in fmt._MANAGED_OPS_BINDINGS or (type(binding) is fmt._OpsBindingSchema6Candidate and
        _schema6_transaction is True and capture_start is None),
        'DELTA_V2_REPLAY_BINDING_UNSUPPORTED')
    from .backup import _WORKFLOW_TABLES,_validate_workflow_recovery
    from .workflow_runtime import _validate_dispatches
    from .workflow_artifacts import validate_artifact_refs
    fmt._require(type(allow_unresolved_workflow) is bool and type(allow_unresolved_refs) is bool)
    fmt._require(type(accounts) is tuple and bool(accounts) and len(set(accounts))==len(accounts))
    fmt._require(all(parse_identifier(a).kind is IdentifierKind.ACCOUNT and (parse_identifier(a).prefix in ('NV','CP') if grouped else parse_identifier(a).prefix=='NV') for a in accounts))
    if key is not None: _token(key,'CMD_')
    physical=fmt._physical_snapshot(sql,binding)
    fmt._require(all(a in accounts for a, in sql.execute('SELECT account FROM seller_accounts')[0]))
    fmt._require(all(a in accounts for a, in sql.execute('SELECT account FROM workflow_dispatches')[0]))
    registry,audits=_read_records(sql)
    anchor=sql.execute('SELECT last_effect_json FROM workflow_runtime_scope WHERE singleton=1')[0][0][0]
    fmt._require(anchor is not None or (not registry and not sql.execute(
        "SELECT 1 FROM workflow_dispatches WHERE state='NOT_APPLIED' LIMIT 1")[0]),'DELTA_V2_TERMINAL_ANCHOR_MISSING')
    if grouped:
        # Physical schema/FK integrity has already been checked; the existing
        # lifecycle validator compares the whole reconstructed domain, not just
        # the selected delivery. Legacy single-item projection is inapplicable.
        from .order_workflow import all_projection
        domain=all_projection(sql,schema_version=6)
    else:
        domain=validate_projection(sql,binding=binding,_delta_v2=True)
    workflow=[sql.execute('SELECT * FROM '+name+' ORDER BY '+order)[0] for name,order in _WORKFLOW_TABLES]
    found=None
    collector=None; reference_error=None
    if _master_config is not None:
        from ._persistent_history import _ReferenceCollector
        collector=_ReferenceCollector(_master_config,schema_version=6 if grouped else binding.business_schema_version,require_query_semantics=grouped)
    def records():
        nonlocal found,reference_error
        for row,audit in _logical_records(registry,audits,binding,accounts):
            if row[2]==key: found=(row[6],fmt._parse(row[11].encode('utf-8')))
            if collector is not None and reference_error is None:
                try:
                    collector.add(row[6],row[11])
                except (BoundaryError,AttributeError,StopIteration) as exc:
                    # Preserve original precedence: full recovery/dispatch/ref
                    # and second SQL read faults precede collector-domain errors.
                    reference_error=exc
            yield row,audit
    closure_capture=list(capture_start) if capture_start is not None and len(capture_start)==2 else None
    try:
        starts=_validate_workflow_recovery([[],registry,audits],workflow,allow_unresolved=allow_unresolved_workflow,
                                    order_domain=domain,logical_records=records(),business_schema_version=binding.business_schema_version,
                                    request_rows=sql.execute('SELECT * FROM request_attempts')[0],closure_capture=closure_capture)
        _validate_dispatches(sql,allow_unresolved=allow_unresolved_refs)
        raw_refs,_=validate_artifact_refs(sql,allow_unresolved=allow_unresolved_refs)
        if grouped:
            # Every schema6 raw row must belong to a Q with its own recorded
            # declaration, including earlier raw rows after a new WORK terminal.
            # Ref metadata validation above and the outer file/fence check remain.
            if raw_refs:
                from ._day_start_capture import _query_start_scopes_v2,_decode_query_scope_v2
                declared={}
                for execution in {r[0] for r in raw_refs}:
                    p=parse_identifier(execution)
                    fmt._require(p.work_kind.value=='Q' and p.account_code in accounts,'SCHEMA6_RAW_QUERY_DECLARATION_REQUIRED')
                    if p.account_code not in declared:
                        declared[p.account_code]=_query_start_scopes_v2(sql,p.account_code)
                    scope=declared[p.account_code].get(execution)
                    fmt._require(scope is not None,'SCHEMA6_RAW_QUERY_DECLARATION_REQUIRED')
                    _decode_query_scope_v2(scope,p.account_code)
                if binding.business_schema_version==7:
                    from ._channel_provenance import _decode
                    for row in raw_refs:
                        p=parse_identifier(row[0]); d,_,_=_decode(row[12])
                        fmt._require(d['declaration_sha256']==fmt._hash(declared[p.account_code][row[0]]),'CHANNEL_PROVENANCE_MISMATCH')
            from .order_workflow import _schema6_coverage_prefix,_coverage_order
            for account in accounts:
                details,_=_schema6_coverage_prefix(sql,account,tuple(_coverage_order(sql,account)))
                fmt._require(all('master' in d for d in details),'SCHEMA6_QUERY_MASTER_REFERENCE_MISSING')
            # Local anchor must refer to the latest applied work or an actual
            # NOT_APPLIED dispatch. Never infer the external fence/COMMIT ACK.
            from ._ledger_fence import _parse_effect
            effect=_parse_effect(anchor)
            if effect is not None:
                ref=effect['terminal_reference']; terminal=effect['terminal']
                if ref['action']=='ARTIFACT_RAW':
                    # Artifact effects have no command dispatch or logical
                    # transition. Verify the exact STORED Q row, not a forged
                    # WORK receipt. The existing enclosing fence, full physical
                    # digest and file identity/hash verifier still prove authority.
                    execution,request,attempt=ref['key'].split(':')
                    identity=parse_identifier(execution)
                    raw=sql.execute('SELECT state FROM request_attempts WHERE execution=? AND request_key=? AND attempt_key=?',
                                    (execution,request,attempt))[0]
                    fmt._require(terminal=='APPLIED' and identity.account_code==ref['scope'] and
                        identity.work_kind.value=='Q' and raw==[('STORED',)],'SCHEMA6_TRANSACTION_ANCHOR_MISMATCH')
                    if binding.business_schema_version==7:
                        row=next(r for r in raw_refs if r[:3]==(execution,request,attempt))
                        d,_,_=_decode(row[12])
                        args=dict(execution=execution,request_key=request,attempt_key=attempt,
                            received_at=d['received_at'],body_sha256=row[7],byte_count=row[8],
                            disposition=row[9],purpose='ORDER_RESPONSE',provenance=d)
                        fmt._require(fmt._hash(dict(action='ARTIFACT_RAW',args=args))==ref['intent_sha256'],
                                     'CHANNEL_PROVENANCE_INTENT_MISMATCH')
                else:
                    dispatch=sql.execute('SELECT account,plan_sha256,state FROM workflow_dispatches WHERE command_key=?',(ref['key'],))[0]
                    fmt._require(dispatch==[(ref['scope'],ref['intent_sha256'],'RESERVED' if terminal=='APPLIED' else 'NOT_APPLIED')], 'SCHEMA6_TRANSACTION_ANCHOR_MISMATCH')
                    matches=[r for r in registry if r[2]==ref['key']]
                    if terminal=='APPLIED':
                        fmt._require(len(matches)==1,'SCHEMA6_TRANSACTION_ANCHOR_MISMATCH')
                        r=matches[0]; event=fmt._event(r[11],schema_version=6)
                        fmt._require((r[0],event['logical_result_sha256'],event['ordinal'],fmt._parse(r[6].encode('utf-8'))['action'])==
                            (ref['operation_id'],ref['logical_result_sha256'],len(registry),ref['action']), 'SCHEMA6_TRANSACTION_ANCHOR_MISMATCH')
                    else:
                        fmt._require(not matches,'SCHEMA6_TRANSACTION_ANCHOR_MISMATCH')
    except (ValueError,TypeError,KeyError,IndexError,AttributeError) as exc:
        raise BoundaryError('DELTA_V2_REPLAY_MISMATCH') from exc
    if capture_start is not None:
        work=capture_start[0]
        capture_start[:]=[work,starts.get(work)]
        if closure_capture is not None: capture_start.append(closure_capture[2])
    if collector is not None:
        try:
            second=_read_records(sql)
        except (KeyError,IndexError,TypeError,ValueError) as exc:
            raise BoundaryError('PERSISTENT_HISTORICAL_REFERENCE_INVALID') from exc
        fmt._require(_same_physical_rows((registry,audits),second),'DELTA_V2_REPLAY_MISMATCH')
        if reference_error is not None:
            raise reference_error
        return physical,found,collector.refs
    return physical,found


def _schema6_query_ledger_prefix(sql,binding,accounts,*,_master_config=None):
    """Verify candidate Q and grouped mock close lifecycle, derive Q Ledger order.

    Reuse existing lifecycle history comparison. Optional MASTER collection
    derives references only, after successful replay and a second record read.
    No full delivery mutation, historical MASTER verification, real P/F
    dispatch, Day Start or authority is conferred.
    Never use as a production admission gate.
    """
    from ._persistent_schema import _verify_ops_schema6_candidate
    from .order_workflow import all_projection,_schema6_coverage_prefix
    from .backup import _WORKFLOW_TABLES,_validate_workflow_recovery
    _verify_ops_schema6_candidate(sql,binding)
    fmt._verify_schema(sql,binding)
    fmt._require(type(accounts) is tuple and len(set(accounts))==len(accounts) and
        {a for a, in sql.execute('SELECT account FROM seller_accounts')[0]}<=set(accounts),'SCHEMA6_QUERY_LEDGER_ACCOUNT_MISMATCH')
    registry,audits=_read_records(sql)
    executions={a:[] for a in accounts}
    collector=None
    if _master_config is not None:
        from ._persistent_history import _ReferenceCollector
        collector=_ReferenceCollector(_master_config,schema_version=6)
    def records():
        for row,audit in _logical_records(registry,audits,binding,accounts):
            plan=fmt._parse(row[6].encode('utf-8'))
            fmt._require(_schema6_candidate_action(plan,row[1]), 'SCHEMA6_QUERY_LEDGER_CONTRACT')
            if plan['action']=='FINISH_QUERY_CYCLE': executions[_account(row[1],accounts)].append(plan['args']['execution'])
            if collector is not None: collector.add(row[6],row[11])
            yield row,audit
    workflow=[sql.execute('SELECT * FROM '+name+' ORDER BY '+order)[0] for name,order in _WORKFLOW_TABLES]
    _validate_workflow_recovery([[],registry,audits],workflow,allow_unresolved=True,
        order_domain=all_projection(sql,schema_version=6),logical_records=records(),business_schema_version=6,
        request_rows=sql.execute('SELECT * FROM request_attempts')[0])
    for account in accounts: _schema6_coverage_prefix(sql,account,tuple(executions[account]))
    prefix={a:tuple(v) for a,v in executions.items()}
    if collector is not None:
        fmt._require(_same_physical_rows((registry,audits),_read_records(sql)), 'DELTA_V2_REPLAY_MISMATCH')
        return prefix,collector.refs
    return prefix
