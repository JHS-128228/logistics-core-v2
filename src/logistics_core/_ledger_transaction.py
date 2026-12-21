"""R4-C1 transaction callbacks, not a persistent owner/authority entry.

Caller must own the actual write transaction, a trusted previous map, the
approved intent, reservation proof, and master/lease/fence contracts. These
callbacks only prove expected SQL effects and full local replay. They do not
publish a fence, commit, accept an ACK or issue an authoritative result.
"""
from . import _ledger_v2 as fmt, _ledger_replay as replay
from ._ledger_mutation import _ExpectedSql
from .identifiers import parse_identifier
from .operation_store import _canonical
from .workflow_store import _token


def _ordered(rows,name):
    return [rows[name][k] for k in sorted(rows[name],key=fmt._sort_key)]


def _physical_expected(rows,binding):
    return fmt._digest_rows(binding,lambda name,pk:_ordered(rows,name))


def _snapshot_expected(rows,account,day,work,*,previous_session=None):
    # Existing logical snapshot order; no reads of the live SQL results.
    life={
        'session':[r for r in _ordered(rows,'work_sessions') if r[1:3]==(account,day)],
        'work':[r for r in _ordered(rows,'work_executions') if r[0]==work],
        'attempts':sorted((r for r in _ordered(rows,'execution_attempts') if r[1]==work),key=lambda r:r[2]),
        'run':[r for r in _ordered(rows,'close_runs') if r[0]==work],
        'revisions':sorted((r for r in _ordered(rows,'run_scope_revisions') if r[0]==work),key=lambda r:r[1]),
    }
    if previous_session is not None:
        life['previous_session']=[rows['work_sessions'][(previous_session,)]]
    life['order_domain']={name:[r for r in _ordered(rows,name) if r[0]==account] for name in replay._NAMES}
    return fmt._parse(fmt._bytes(life))


def _full(sql,binding,accounts,*,_schema6_transaction=False):
    return replay._full_replay(sql,binding,accounts,allow_unresolved_workflow=True,
                               allow_unresolved_refs=True,**({'_schema6_transaction':True} if _schema6_transaction else {}))[0]


def _start(sql,binding,accounts,prior,*,artifact_stage=None,managed_context=None,capture_start=None):
    # No schema6 publication/authority admission until historical semantic
    # validation and the managed descriptor/terminal chain are integrated.
    if type(binding) is fmt._OpsBindingSchema6Candidate:
        fmt._require(managed_context is None and artifact_stage is None and capture_start is None,'SCHEMA6_MANAGED_AUTHORITY_UNAVAILABLE')
    adapter=_ExpectedSql(sql,binding,prior,artifact_stage=artifact_stage)
    if managed_context is None:
        if capture_start is None:
            physical=_full(adapter,binding,accounts,**({'_schema6_transaction':True} if type(binding) is fmt._OpsBindingSchema6Candidate else {}))
        else:
            physical,_=replay._full_replay(adapter,binding,accounts,allow_unresolved_workflow=True,allow_unresolved_refs=True,capture_start=capture_start)
        fmt._require(physical==_physical_expected(prior,binding),'DELTA_V2_EXPECTED_PHYSICAL_MISMATCH')
    else:
        from ._ledger_publication import _LivePublication
        from ._ledger_live_journal import _JournalWitness
        c=managed_context
        fmt._require(type(c) is _LivePublication and type(sql) is _JournalWitness
                     and c.witness is sql and sql._publication is c
                     and c.binding is binding and c.fence._context is c and c.active
                     and not c.fence.failed and c.phase==0 and not c.attempted and not c.published
                     and c.old['pending_intent'] is not None,
                     'DELTA_V2_MUTATION_BLOCKED')
        if artifact_stage is None:
            fmt._require(c.old['pending_intent']['stage'] in ('INTENT','RESERVE'),
                         'DELTA_V2_MUTATION_BLOCKED')
        adapter._initial_replay(accounts,_physical_expected(prior,binding),artifact_stage=artifact_stage,
                                **({'capture_start':capture_start} if capture_start is not None else {}))
    adapter._close_start_capture=capture_start
    return adapter


def _finish(adapter,sql,binding,accounts):
    rows=adapter.seal()
    expected=_physical_expected(rows,binding)
    fmt._require(_full(sql,binding,accounts,**({'_schema6_transaction':True} if type(binding) is fmt._OpsBindingSchema6Candidate else {}))==expected,'DELTA_V2_EXPECTED_PHYSICAL_MISMATCH')
    return rows,expected


def _artifact_sql(sql,binding,accounts,prior,*,stage,action,managed_context=None):
    """Run one original Artifact SQL callback with full expected-row checks.

    Internal SQL-only building block: the future managed Artifact owner must
    establish the prior/intent, exact allowed file proof, stage publication,
    COMMIT result and final effect anchor. In particular STORED here is not
    a terminal or public authorization. No file-only or no-change stage.
    """
    from ._ledger_mutation import _ARTIFACT_STAGES
    fmt._require(type(stage) is str and stage in _ARTIFACT_STAGES,
                 'DELTA_V2_ARTIFACT_STAGE_INVALID')
    adapter=_start(sql,binding,accounts,prior,artifact_stage=stage,managed_context=managed_context)
    value=action(adapter)
    rows,expected=_finish(adapter,sql,binding,accounts)
    return value,rows,expected


def _reserve(sql,binding,accounts,prior,*,key,account,plan_text,stamp,managed_context=None):
    _token(key,'CMD_'); fmt._require(account in accounts and fmt._text(stamp) and bool(stamp))
    plan=fmt._parse(plan_text.encode('utf-8'))
    fmt._require(type(plan) is dict and set(plan)=={'action','args'} and plan['action'] in replay._PLAN_FIELDS)
    args=plan['args']; replay._validate_plan_fields(plan,binding.input_limit_version,new=True,business_schema_version=binding.business_schema_version)
    fmt._require(parse_identifier(args.get('account',args.get('execution',args.get('work')))).account_code==account)
    adapter=_start(sql,binding,accounts,prior,managed_context=managed_context)
    fmt._require((key,) not in prior['workflow_dispatches'],'DELTA_V2_RESERVATION_EXISTS')
    applied={r[2] for r in prior['operation_registry'].values()}
    fmt._require(not any(r[1]==account and r[4]=='RESERVED' and r[0] not in applied for r in prior['workflow_dispatches'].values()),'UNRESOLVED_DISPATCH')
    adapter.execute("INSERT INTO workflow_dispatches VALUES(?,?,?,?,'RESERVED',NULL)",(key,account,fmt._hash(plan),stamp))
    return _finish(adapter,sql,binding,accounts)


def _set_effect(adapter,binding,*,key,plan,account,terminal,body=None):
    from ._ledger_fence import _effect_text
    ref=dict(key=key,action=plan['action'],scope=account,intent_sha256=fmt._hash(plan),
             operation_id=body['operation_id'] if body is not None else None,
             logical_result_sha256=fmt._hash(body) if body is not None else None)
    text=_effect_text(terminal,ref)
    old=adapter._rows['workflow_runtime_scope'][(1,)][2]
    adapter.execute('UPDATE workflow_runtime_scope SET last_effect_json=? WHERE singleton=? AND receipt_sha256=? AND last_effect_json IS ?',
                    (text,1,binding.descriptor_sha256,old))


def _apply(sql,binding,accounts,reserved,*,key,plan_text,transition,stamp,verify_final=None,managed_context=None):
    """Use the existing WorkflowStore transition closure, not another engine."""
    _token(key,'CMD_'); fmt._require(fmt._text(stamp) and bool(stamp))
    plan=fmt._parse(plan_text.encode('utf-8')); dispatch=reserved['workflow_dispatches'].get((key,))
    fmt._require(dispatch is not None and dispatch[2]==fmt._hash(plan) and dispatch[4:] == ('RESERVED',None),'DELTA_V2_RESERVATION_MISMATCH')
    fmt._require(not any(r[2]==key for r in reserved['operation_registry'].values()),'DELTA_V2_ALREADY_APPLIED')
    replay._validate_plan_fields(plan,binding.input_limit_version,new=True,business_schema_version=binding.business_schema_version)
    capture=None
    if plan['action']=='FINISH_CLOSE_CYCLE' and plan['args'].get('close_contract') in (2,3):
        from .identifiers import make_session_code,make_work_code
        p=parse_identifier(plan['args']['execution'])
        capture=[make_work_code(make_session_code(p.account_code,p.work_date),p.work_kind,p.work_no)]
    if plan['args'].get('close_contract')==3:
        if plan['action']=='START_CLOSE' and not plan['args']['targets']: capture=[None,plan]
        elif plan['action']=='FINISH_CLOSE_CYCLE': capture.append(plan)
    if plan['action']=='CLOSE_PRIOR_SESSION': capture=[plan['args']['work'],plan]
    adapter=_start(sql,binding,accounts,reserved,managed_context=managed_context,capture_start=capture)
    coverage_prior=None
    if binding.business_schema_version in (6,7):
        from .order_workflow import _coverage_order,_schema6_coverage_prefix
        coverage_prior,_=_schema6_coverage_prefix(adapter,dispatch[1],tuple(_coverage_order(adapter,dispatch[1])))
    if managed_context is not None and binding.input_limit_version==2:
        fmt._require(managed_context.old['pending_intent']['stage']=='RESERVE','B2_SCOPE_BLOCKED')
        work,observed_before=adapter._business_transition(transition)
    else:
        work,observed_before=transition(adapter)
    parts=parse_identifier(work); account=parts.account_code; day=parts.work_date.isoformat()
    fmt._require(account==dispatch[1],'DELTA_V2_RESERVATION_MISMATCH')
    prior_session=plan['args']['previous_session'] if plan['action']=='DAY_START_SWITCH' else None
    before=_snapshot_expected(reserved,account,day,work,previous_session=prior_session)
    fmt._require(fmt._bytes(observed_before)==fmt._bytes(before),'DELTA_V2_EXPECTED_BEFORE_MISMATCH')
    after=_snapshot_expected(adapter._rows,account,day,work,previous_session=prior_session)
    seq=max((r[3] for r in reserved['operation_registry'].values() if r[1]==work),default=0)+1
    op=f'{work}-D{seq:03d}'
    body=replay._append_event(adapter,binding,accounts,op=op,work=work,key=key,seq=seq,plan_text=plan_text,before=before,after=after,stamp=stamp,coverage_prior=coverage_prior)
    _set_effect(adapter,binding,key=key,plan=plan,account=account,terminal='APPLIED',body=body)
    # Same original callback as D6; no replacing its evidence with derived A.
    if verify_final is not None: verify_final(adapter)
    rows,expected=_finish(adapter,sql,binding,accounts)
    return body,rows,expected


def _nonapply(sql,binding,accounts,reserved,*,key,plan_text,failure_code):
    """Only constructs NOT_APPLIED SQL effects; caller must prove rollback.

    Does not itself confer positive nonapply or terminal authority.
    """
    _token(key,'CMD_')
    plan=fmt._parse(plan_text.encode('utf-8'))
    dispatch=reserved['workflow_dispatches'].get((key,))
    fmt._require(type(plan) is dict and set(plan)=={'action','args'} and plan['action'] in replay._PLAN_FIELDS)
    fmt._require(dispatch is not None and dispatch[1] in accounts and dispatch[2]==fmt._hash(plan)
                 and dispatch[4:]==('RESERVED',None),'DELTA_V2_RESERVATION_MISMATCH')
    adapter=_start(sql,binding,accounts,reserved)
    fmt._require(not any(r[2]==key for r in reserved['operation_registry'].values()),'DELTA_V2_ALREADY_APPLIED')
    adapter.execute("UPDATE workflow_dispatches SET state='NOT_APPLIED',failure_code=? WHERE command_key=? AND state='RESERVED'",(failure_code,key))
    _set_effect(adapter,binding,key=key,plan=plan,account=dispatch[1],terminal='NOT_APPLIED')
    return _finish(adapter,sql,binding,accounts)


def _artifact_stored_sql(sql,binding,accounts,prior,*,record,stage,action,file_proof,managed_context=None):
    from . import _ledger_fence as lf
    p=record['pending_intent']
    fmt._require(stage in lf._STORED and p is not None and (p['action'],p['stage'])==lf._STORED[stage])
    adapter=_start(sql,binding,accounts,prior,artifact_stage=stage,managed_context=managed_context)
    value=action(adapter)
    ref=lf._artifact_reference(p)
    adapter._set_artifact_anchor(lf._effect_text('APPLIED',ref))
    rows,_=_finish(adapter,sql,binding,accounts)
    expected=lf._artifact_stored_commitment(record,binding,stage,prior,rows,file_proof)
    return value,rows,expected
