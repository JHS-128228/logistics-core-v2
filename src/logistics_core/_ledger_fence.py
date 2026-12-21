"""R4-C2a: DELTA_V2 fence record codec and prospective workflow transitions.

This module constructs/validates *data*, never grants authority. No SQL, lease,
publication, journal permit, rollback ticket, or trusted P advancement here.
The owner must independently prove the approved v0.3 conditions before using
any candidate. In particular nonapply_basis is not a rollback proof.
"""
import re
from . import _persistent_boundary as pb, _persistent_fence as legacy
from . import _ledger_v2 as fmt
from ._ledger_replay import _PLAN_FIELDS, _plan_for_work, _validate_plan_payload, _validate_plan_fields
from ._persistent_schema import _MANAGED_OPS_BINDINGS
from ._db_boundary import BoundaryError
from .identifiers import parse_identifier, IdentifierKind
from .workflow_store import _token

_ERR = 'DELTA_V2_FENCE_INVALID'
_MAX = 2**63 - 1
_REF = {'key','action','scope','intent_sha256','operation_id','logical_result_sha256'}
_EXPECTED = {'content_sha256','revision_or_count','head_sha256','artifact_sha256','terminal_reference'}
_TERMINAL = (_EXPECTED - {'head_sha256'}) | {'terminal'}
_PENDING = {'intent','intent_sha256','prior','key','action','scope','stage','expected',
            'reserve_expected','apply_expected','nonapply_basis'}
_WORK = frozenset(_PLAN_FIELDS)
_RAW = ('RAW_RESERVE','RAW_PENDING','RAW_FILE','RAW_STORED')
_LOG = ('LOG_PENDING','LOG_FILE','LOG_STORED')
_FINAL = {'APPLY','NONAPPLY','RAW_STORED','LOG_STORED'}
_EMPTY_ARTIFACT = fmt._hash(['OPS_ARTIFACT_V2',[]])


def _require(value):
    if not value:
        raise BoundaryError(_ERR)


def _keys(value, fields):
    _require(type(value) is dict and set(value)==fields)


def _fence_limit(binding):
    # Only a trusted V2 binding opts into the workload codec. Legacy and
    # explicit bounded fixture paths retain their original metadata policy.
    return legacy._fence_limit(binding)


def _same(a,b,*,binding=None):
    limit=_fence_limit(binding)
    return pb._canonical(a,limit=limit)==pb._canonical(b,limit=limit)


def _clone(value,*,binding=None):
    limit=_fence_limit(binding)
    return pb._parse(pb._canonical(value,limit=limit),limit=limit)


def _count(n):
    _require(type(n) is int and 0<=n<=_MAX)


def _hashes(value,*fields):
    _require(all(legacy._valid_digest(value[k]) for k in fields))


def _identifier(value, kind):
    try:
        parts=parse_identifier(value)
    except ValueError as exc:
        raise BoundaryError(_ERR) from exc
    _require(parts.kind is kind)
    return parts


def _check_token(value,prefix):
    try:
        _token(value,prefix)
    except ValueError as exc:
        raise BoundaryError(_ERR) from exc


def _identity(value):
    action=value['action']; key=value['key']; scope=value['scope']
    _identifier(scope,IdentifierKind.ACCOUNT)
    _require(type(action) is str and action in _WORK | {'ARTIFACT_RAW','ARTIFACT_LOG'})
    if action in _WORK:
        _check_token(key,'CMD_')
    else:
        _require(type(key) is str)
        parts=key.split(':')
        _require(len(parts)==(3 if action=='ARTIFACT_RAW' else 2))
        _require(_identifier(parts[0],IdentifierKind.EXECUTION).account_code==scope)
        _check_token(parts[1],'REQ_' if action=='ARTIFACT_RAW' else 'EVT_')
        if action=='ARTIFACT_RAW': _check_token(parts[2],'TRY_')
    _hashes(value,'intent_sha256')


def _reference(ref,*,applied,identity=None):
    _keys(ref,_REF); _identity(ref)
    if identity is not None:
        _require(all(ref[k]==identity[k] for k in ('key','action','scope','intent_sha256')))
    if applied and ref['action'] in _WORK:
        op=ref['operation_id']
        _require(type(op) is str and '-D' in op)
        work,seq=op.rsplit('-D',1)
        _require(re.fullmatch(r'[0-9]{3,19}',seq) is not None)
        n=int(seq); _require(0<n<=_MAX and seq==f'{n:03d}')
        _require(_identifier(work,IdentifierKind.WORK).account_code==ref['scope'])
        _hashes(ref,'logical_result_sha256')
    else:
        _require(ref['operation_id'] is None and ref['logical_result_sha256'] is None)


def _effect_text(terminal, ref):
    """Exact DB anchor encoding; no authority or SQL access."""
    if terminal=='INITIALIZED':
        _require(ref is None)
        return None
    _require(terminal in ('APPLIED','NOT_APPLIED'))
    _reference(ref,applied=terminal=='APPLIED')
    # Normal new STORED effects use APPLIED; NOT_APPLIED remains work-only.
    _require(ref['action'] in _WORK or terminal=='APPLIED')
    raw=fmt._bytes(dict(terminal=terminal,terminal_reference=ref))
    _require(len(raw)<=legacy._LIMIT)
    return raw.decode('ascii')


def _parse_effect(text):
    if text is None: return None
    _require(fmt._text(text) and len(text)<=legacy._LIMIT)
    value=fmt._parse(text.encode('utf-8'))
    _keys(value,{'terminal','terminal_reference'})
    _require(value['terminal'] in ('APPLIED','NOT_APPLIED') and
             _effect_text(value['terminal'],value['terminal_reference'])==text)
    return value


def _verify_terminal_rows(record,rows,physical,*,accounts,initial_digest,initial_artifact_digest,business_schema_version=4):
    """Match the durable terminal to the already fully validated rows.

    For NOT_APPLIED the existing dispatch stores an intent hash, not its
    preimage; _validate_dispatches supplies the positive failure evidence.
    Artifact APPLIED references are checked against the exact STORED row;
    the caller also verifies the full referenced file inventory.
    """
    # Preserve the existing managed terminal verification error contract.
    def require(ok):
        if not ok:
            raise BoundaryError('DELTA_V2_MANAGED_WORK_UNCONFIRMED')
    t=record['last_terminal']; registry=list(rows['operation_registry'].values())
    require(physical[2]==t['content_sha256'] and len(registry)==t['revision_or_count'])
    require(rows['workflow_runtime_scope'][(1,)][2]==_effect_text(t['terminal'],t['terminal_reference']))
    if t['terminal']=='INITIALIZED':
        require(t['content_sha256']==initial_digest and
                 t['artifact_sha256']==initial_artifact_digest and
                 not registry and not rows['workflow_dispatches'])
        return
    ref=t['terminal_reference']; key=ref['key']
    require(ref['scope'] in accounts)
    if ref['action'] not in _WORK:
        require(t['terminal']=='APPLIED' and ref['operation_id'] is None and ref['logical_result_sha256'] is None)
        parts=tuple(key.split(':'))
        if ref['action']=='ARTIFACT_RAW':
            found=[r for r in rows['request_attempts'].values() if r[:3]==parts]
            require(len(found)==1 and found[0][6]=='STORED')
        else:
            require(ref['action']=='ARTIFACT_LOG')
            row=rows['log_event_refs'].get(parts)
            require(row is not None and row[4]=='STORED')
        return
    dispatch=rows['workflow_dispatches'].get((key,))
    require(dispatch is not None and dispatch[1:3]==(ref['scope'],ref['intent_sha256']))
    found=[row for row in registry if row[2]==key]
    if t['terminal']=='APPLIED':
        require(len(found)==1 and dispatch[4:]==('RESERVED',None))
        row=found[0]; event=fmt._event(row[11],schema_version=business_schema_version)
        require(row[0]==ref['operation_id'] and row[7]==ref['intent_sha256'] and
                 fmt._parse(row[6].encode('utf-8'))['action']==ref['action'] and
                 event['account']==ref['scope'] and event['ordinal']==len(registry) and
                 event['logical_result_sha256']==ref['logical_result_sha256'])
    else:
        require(t['terminal']=='NOT_APPLIED' and not found and dispatch[4]=='NOT_APPLIED' and
                 ref['operation_id'] is None and ref['logical_result_sha256'] is None)


def _commitment(value,*,stage,identity):
    _keys(value,_EXPECTED); _count(value['revision_or_count'])
    _hashes(value,'content_sha256','head_sha256','artifact_sha256')
    if stage in _FINAL:
        _reference(value['terminal_reference'],applied=stage!='NONAPPLY',identity=identity)
    else:
        _require(value['terminal_reference'] is None)


def _terminal(value):
    _keys(value,_TERMINAL); _count(value['revision_or_count'])
    _hashes(value,'content_sha256','artifact_sha256')
    state=value['terminal']
    _require(state in ('INITIALIZED','APPLIED','NOT_APPLIED'))
    if state=='INITIALIZED':
        _require(value['terminal_reference'] is None and value['revision_or_count']==0 and
                 value['artifact_sha256']==_EMPTY_ARTIFACT)
    else:
        _reference(value['terminal_reference'],applied=state=='APPLIED')
        _require(state=='APPLIED' or value['terminal_reference']['action'] in _WORK)


def _intent(p,binding):
    _identity(p)
    plan=p['intent']; _keys(plan,{'action','args'})
    _require(plan['action']==p['action'] and type(plan['args']) is dict)
    args=plan['args']; action=p['action']
    if action in _WORK:
        _validate_plan_fields(plan,binding.input_limit_version,business_schema_version=binding.business_schema_version)
        field,kind=('account',IdentifierKind.ACCOUNT) if action in ('BEGIN','START_CLOSE') else (
            ('work',IdentifierKind.WORK) if action in ('RESUME','HANDOFF_QUERY_SCOPE','CLOSE_PRIOR_SESSION') else ('execution',IdentifierKind.EXECUTION))
        _require(_identifier(args[field],kind).account_code==p['scope'])
    else:
        fields=({'execution','request_key','attempt_key','received_at','body_sha256','byte_count','disposition','purpose'}
                if action=='ARTIFACT_RAW' else {'execution','event_key','method','args','kwargs'})
        if action=='ARTIFACT_RAW' and binding.business_schema_version==7:
            fields=fields|{'provenance'}
        _keys(args,fields)
        _require(_identifier(args['execution'],IdentifierKind.EXECUTION).account_code==p['scope'])
        components=[args['execution']]
        if action=='ARTIFACT_RAW':
            _check_token(args['request_key'],'REQ_'); _check_token(args['attempt_key'],'TRY_')
            components.extend((args['request_key'],args['attempt_key']))
            if binding.business_schema_version==7:
                from ._channel_provenance import _decode,validate_provenance_row
                try:
                    d,_,_=_decode(fmt._bytes(args['provenance']).decode('utf-8'))
                    validate_provenance_row((args['execution'],args['request_key'],args['attempt_key'],1,1,'','PENDING',args['body_sha256'],args['byte_count'],args['disposition'],None,None,fmt._bytes(args['provenance']).decode('utf-8')))
                    _require(d['received_at']==args['received_at'])
                except (ValueError,TypeError,KeyError) as exc:
                    raise BoundaryError(_ERR) from exc
        else:
            _check_token(args['event_key'],'EVT_'); components.append(args['event_key'])
        _require(':'.join(components)==p['key'])
    # Workload policy comes from the binding, never the pending intent.
    from ._persistent_runtime import _validate_payload
    try:
        if action in _WORK:
            _validate_plan_payload(plan,binding.input_limit_version)
        else:
            _validate_payload(plan)
        raw=fmt._bytes(plan)
    except (ValueError,TypeError,UnicodeError) as exc:
        raise BoundaryError(_ERR) from exc
    _require((action in _WORK and binding.input_limit_version==2 or len(raw)<=legacy._INTENT_LIMIT)
             and fmt._hash(plan)==p['intent_sha256'])


def _pending(p,prior,binding):
    _keys(p,_PENDING); _terminal(p['prior']); _require(_same(p['prior'],prior)); _intent(p,binding)
    stage=p['stage']; action=p['action']; reserve=p['reserve_expected']; apply=p['apply_expected']; basis=p['nonapply_basis']; e=p['expected']
    stages=('RESERVE','APPLY','NONAPPLY') if action in _WORK else (_RAW if action=='ARTIFACT_RAW' else _LOG)
    _require(type(stage) is str and stage in ('INTENT',*stages))
    if stage=='INTENT':
        _require(e is reserve is apply is basis is None); return
    _commitment(e,stage=stage,identity=p)
    if action not in _WORK:
        _require(reserve is apply is basis is None)
        _require(e['revision_or_count']==prior['revision_or_count'])
        if stage in ('RAW_RESERVE','RAW_PENDING','LOG_PENDING'):
            _require(e['artifact_sha256']==prior['artifact_sha256'])
        return
    _commitment(reserve,stage='RESERVE',identity=p)
    _require(reserve['revision_or_count']==prior['revision_or_count'] and reserve['artifact_sha256']==prior['artifact_sha256'])
    if apply is not None:
        _commitment(apply,stage='APPLY',identity=p)
        _plan_for_work(fmt._bytes(p['intent']).decode('ascii'),apply['terminal_reference']['operation_id'].rsplit('-D',1)[0],input_limit_version=binding.input_limit_version,business_schema_version=binding.business_schema_version)
        _require(apply['revision_or_count']==reserve['revision_or_count']+1 and
                 apply['artifact_sha256']==reserve['artifact_sha256'] and apply['head_sha256']!=reserve['head_sha256'])
    if stage=='RESERVE':
        _require(_same(e,reserve) and apply is basis is None)
    elif stage=='APPLY':
        _require(apply is not None and _same(e,apply) and basis is None)
    else:
        _require(e['revision_or_count']==reserve['revision_or_count'] and e['head_sha256']==reserve['head_sha256'] and
                 e['artifact_sha256']==reserve['artifact_sha256'])
        _require((basis=='PRE_APPLY_CONFIRMED' and apply is None) or
                 (basis=='COMMIT_ROLLBACK_CONFIRMED' and apply is not None))


def _base(binding):
    _require(type(binding) in _MANAGED_OPS_BINDINGS)
    return dict(lifecycle_version=1,pair_id=binding.pair_id,descriptor_sha256=binding.descriptor_sha256,
                role='OPERATIONS',logical_identity=binding.logical_identity,generation=1,business_schema_version=binding.business_schema_version,
                envelope_version=2,digest_format='OPS_DELTA_V2',scope='OPERATIONS')


def _check_record(record,binding):
    base=_base(binding)
    _keys(record,set(base)|{'epoch','record_seq','state','owner_instance','reason','last_terminal','pending_intent'})
    _require(all(type(record[k]) is type(v) and record[k]==v for k,v in base.items()))
    _count(record['epoch']); _count(record['record_seq']); _require(record['record_seq']>=record['epoch']+1)
    state=record['state']; reason=record['reason']; pending=record['pending_intent']
    _require(state in ('CLEAN','DIRTY','HOLD') and reason in ('INITIALIZED','OWNER_OPEN','COMMAND_PENDING','COMMAND_TERMINAL','NORMAL_CLOSE','UNCONFIRMED'))
    _terminal(record['last_terminal'])
    if state=='CLEAN':
        _require(pending is None and record['owner_instance'] is None and reason in ('INITIALIZED','NORMAL_CLOSE'))
    else:
        owner=record['owner_instance']; _require(type(owner) is str and re.fullmatch(r'[0-9a-f]{32}',owner) is not None)
    if pending is not None: _pending(pending,record['last_terminal'],binding)
    # Canonical serialization also rejects non-JSON scalars and enforces size.
    pb._canonical(record,limit=_fence_limit(binding))
    return record


def _parse_record(raw,binding):
    return _check_record(pb._parse(raw,limit=_fence_limit(binding)),binding)


def _initial_record(binding,content_sha256):
    result=dict(_base(binding),epoch=0,record_seq=1,state='CLEAN',owner_instance=None,reason='INITIALIZED',pending_intent=None,
                last_terminal=dict(content_sha256=content_sha256,revision_or_count=0,terminal='INITIALIZED',artifact_sha256=_EMPTY_ARTIFACT,terminal_reference=None))
    return _check_record(result,binding)


def _candidate(record,binding,**changes):
    _check_record(record,binding)
    result=_clone(dict(record,record_seq=record['record_seq']+1,**changes),binding=binding)
    return _check_record(result,binding)


def _candidate_open(record,binding,owner):
    _check_record(record,binding); _require(record['state']=='CLEAN')
    return _candidate(record,binding,state='DIRTY',epoch=record['epoch']+1,owner_instance=owner,reason='OWNER_OPEN')


def _candidate_intent(record,binding,*,key,action,scope,canonical_intent):
    _check_record(record,binding); _require(record['state']=='DIRTY' and record['pending_intent'] is None)
    _require(type(canonical_intent) is str)
    try: plan=fmt._parse(canonical_intent.encode('utf-8'))
    except UnicodeError as exc: raise BoundaryError(_ERR) from exc
    p=dict(intent=plan,intent_sha256=fmt._hash(plan),prior=record['last_terminal'],key=key,action=action,scope=scope,stage='INTENT',expected=None,reserve_expected=None,apply_expected=None,nonapply_basis=None)
    return _candidate(record,binding,reason='COMMAND_PENDING',pending_intent=p)


def _candidate_work_stage(record,binding,stage,expected):
    """Construct next record only; the caller must prove G and original ticket.

    In particular APPLY->NONAPPLY is representable, not authorized by this API.
    No artifact stage writer until its checked file contract is implemented.
    """
    _check_record(record,binding); p=record['pending_intent']
    _require(record['state']=='DIRTY' and p is not None and p['action'] in _WORK)
    old=p['stage']; changes={'stage':stage,'expected':expected}
    if (old,stage)==('INTENT','RESERVE'): changes['reserve_expected']=expected
    elif (old,stage)==('RESERVE','APPLY'): changes['apply_expected']=expected
    elif stage=='NONAPPLY' and old in ('RESERVE','APPLY'):
        changes['nonapply_basis']='PRE_APPLY_CONFIRMED' if old=='RESERVE' else 'COMMIT_ROLLBACK_CONFIRMED'
    else: raise BoundaryError('DELTA_V2_FENCE_STAGE_TRANSITION_INVALID')
    return _candidate(record,binding,pending_intent=dict(p,**changes))


def _candidate_terminal(record,binding,observed):
    """Data projection only. observed must come from caller's full post-close proof."""
    _check_record(record,binding); p=record['pending_intent']
    _require(record['state']=='DIRTY' and p is not None and p['stage'] in _FINAL)
    _commitment(observed,stage=p['stage'],identity=p); _require(_same(observed,p['expected']))
    terminal={k:p['expected'][k] for k in _TERMINAL-{'terminal'}}
    terminal['terminal']='NOT_APPLIED' if p['stage']=='NONAPPLY' else 'APPLIED'
    return _candidate(record,binding,reason='COMMAND_TERMINAL',last_terminal=terminal,pending_intent=None)


def _candidate_recover(record,binding,owner):
    # Projection only; caller must hold the new lease and prove the current terminal.
    _check_record(record,binding)
    _require(binding.business_schema_version in (5,6,7) and record['state']=='DIRTY' and owner!=record['owner_instance'])
    p=record['pending_intent']
    _require(p is None or p['stage']=='APPLY')
    terminal=record['last_terminal'] if p is None else _candidate_terminal(record,binding,p['expected'])['last_terminal']
    return _candidate(record,binding,epoch=record['epoch']+1,owner_instance=owner,reason='OWNER_OPEN',
                      pending_intent=None,last_terminal=terminal)


def _candidate_close(record,binding):
    _check_record(record,binding)
    _require(record['state']=='DIRTY' and record['pending_intent'] is None)
    return _candidate(record,binding,state='CLEAN',owner_instance=None,reason='NORMAL_CLOSE')


def _work_commitment(record,binding,stage,expected_rows):
    """Bridge C1's independent row map to an exact V2 commitment.

    Only the trusted transaction adapter may supply expected_rows in product
    use. This formatter does not prove the provenance of that map or that the
    transaction committed. Business commands do not change artifact files;
    caller must separately compare the actual complete artifact inventory.
    """
    from ._ledger_transaction import _physical_expected
    _check_record(record,binding); p=record['pending_intent']
    _require(record['state']=='DIRTY' and p is not None and p['action'] in _WORK)
    _require(stage in ('RESERVE','APPLY','NONAPPLY'))
    dispatch=expected_rows['workflow_dispatches'].get((p['key'],))
    _require(dispatch is not None and dispatch[1:3]==(p['scope'],p['intent_sha256']))
    rows=list(expected_rows['operation_registry'].values())
    found=[r for r in rows if r[2]==p['key']]
    n,head=fmt._chain(rows,binding)
    ref=None
    if stage=='APPLY':
        _require(len(found)==1 and dispatch[4:]==('RESERVED',None))
        row=found[0]; event=fmt._event(row[11],schema_version=binding.business_schema_version); _require(event['ordinal']==n and event['account']==p['scope'])
        _require(row[6]==fmt._bytes(p['intent']).decode('ascii') and row[7]==p['intent_sha256'])
        ref=dict(key=p['key'],action=p['action'],scope=p['scope'],intent_sha256=p['intent_sha256'],
                 operation_id=row[0],logical_result_sha256=event['logical_result_sha256'])
    elif stage=='RESERVE':
        _require(not found and dispatch[4:]==('RESERVED',None))
    else:
        _require(not found and dispatch[4]=='NOT_APPLIED' and type(dispatch[5]) is str)
        ref=dict(key=p['key'],action=p['action'],scope=p['scope'],intent_sha256=p['intent_sha256'],
                 operation_id=None,logical_result_sha256=None)
    anchor=(record['last_terminal']['terminal'],record['last_terminal']['terminal_reference']) if stage=='RESERVE' else (
        'APPLIED' if stage=='APPLY' else 'NOT_APPLIED',ref)
    _require(expected_rows['workflow_runtime_scope'][(1,)][2]==_effect_text(*anchor))
    digest=_physical_expected(expected_rows,binding)[2]
    result=dict(content_sha256=digest,revision_or_count=n,head_sha256=head,
                artifact_sha256=p['prior']['artifact_sha256'],terminal_reference=ref)
    # Validate the entire proposed transition, including preserved commitments.
    _candidate_work_stage(record,binding,stage,result)
    return result


# Pre-file stages only. No file or STORED authority is granted by these
# formatters. In particular the unapproved after-INTENT no-change exception
# is not represented here.
_PREFILE = {'RAW_RESERVE': ('ARTIFACT_RAW','INTENT'),
            'RAW_PENDING': ('ARTIFACT_RAW','RAW_RESERVE'),
            'LOG_PENDING': ('ARTIFACT_LOG','INTENT')}


def _artifact_prefile_row(record,binding,stage,rows):
    """Select exactly the one unresolved row allowed by this pending intent."""
    _check_record(record,binding)
    p=record['pending_intent']
    _require(record['state']=='DIRTY' and p is not None and stage in _PREFILE)
    action,previous=_PREFILE[stage]
    successors={'RAW_PENDING':'RAW_FILE','LOG_PENDING':'LOG_FILE'}
    _require(p['action']==action and (p['stage'] in (previous,stage) or
             (stage in successors and p['stage']==successors[stage])))
    args=p['intent']['args']
    raw=[r for r in rows['request_attempts'].values() if r[6]!='STORED']
    logs=[r for r in rows['log_event_refs'].values() if r[4]!='STORED']
    if action=='ARTIFACT_RAW':
        _require(len(raw)==1 and not logs)
        row=raw[0]
        _require(row[:3]==(args['execution'],args['request_key'],args['attempt_key']))
        if stage=='RAW_RESERVE':
            _require(row[6]=='RESERVED' and row[7:12]==(None,)*5)
        else:
            _require(row[6]=='PENDING' and row[7:10]==(args['body_sha256'],args['byte_count'],args['disposition']) and row[11] is None)
        if binding.business_schema_version==7:
            _require(len(row)==13 and row[12]==fmt._bytes(args['provenance']).decode('utf-8'))
        return 'request_attempts',row
    _require(not raw and len(logs)==1)
    row=logs[0]
    _require(row[:2]==(args['execution'],args['event_key']) and row[4]=='PENDING' and row[6:]==(None,None))
    return 'log_event_refs',row


def _artifact_prefile_commitment(record,binding,stage,prior,rows):
    """Expected SQL map only, never infer E from an actual file or SQL read."""
    from ._ledger_transaction import _physical_expected
    _check_record(record,binding); p=record['pending_intent']
    _require(p is not None and stage in _PREFILE and (p['action'],p['stage'])==_PREFILE[stage])
    name,row=_artifact_prefile_row(record,binding,stage,rows)
    key=fmt._row_key(name,row,schema_version=binding.business_schema_version)
    # Only the registered stage row may change; anchor/chain/work must not.
    _require(all(rows[n]==prior[n] for n in rows if n!=name))
    _require({k:v for k,v in rows[name].items() if k!=key}=={k:v for k,v in prior[name].items() if k!=key})
    if stage=='RAW_PENDING':
        old=prior[name].get(key)
        _require(old is not None and old[:6]==row[:6] and old[6:12] == ('RESERVED',None,None,None,None,None) and old[12:]==row[12:])
    else:
        _require(key not in prior[name])
    old_e=p['prior'] if p['stage']=='INTENT' else p['expected']
    _require(_physical_expected(prior,binding)[2]==old_e['content_sha256'])
    n,head=fmt._chain(list(rows['operation_registry'].values()),binding)
    _require(n==old_e['revision_or_count'] and (p['stage']=='INTENT' or head==old_e['head_sha256']))
    result=dict(content_sha256=_physical_expected(rows,binding)[2],revision_or_count=n,head_sha256=head,
                artifact_sha256=old_e['artifact_sha256'],terminal_reference=None)
    return result


def _candidate_artifact_prefile(record,binding,stage,expected):
    _check_record(record,binding); p=record['pending_intent']
    _require(p is not None and stage in _PREFILE and (p['action'],p['stage'])==_PREFILE[stage] and record['state']=='DIRTY')
    old_e=p['prior'] if p['stage']=='INTENT' else p['expected']
    _commitment(expected,stage=stage,identity=p)
    _require(expected['revision_or_count']==old_e['revision_or_count'] and expected['artifact_sha256']==old_e['artifact_sha256'] and
             expected['content_sha256']!=old_e['content_sha256'] and (p['stage']=='INTENT' or expected['head_sha256']==old_e['head_sha256']))
    return _candidate(record,binding,pending_intent=dict(p,stage=stage,expected=expected))


def _candidate_artifact_file(record,binding,stage,artifact_sha256):
    """File-only commitment; the caller must prove exact expected bytes/IDs.

    SQL digest, chain, count and last terminal remain unchanged. No STORED or
    authority transition is created here.
    """
    _check_record(record,binding); p=record['pending_intent']
    _require(record['state']=='DIRTY' and p is not None and
             (p['action'],p['stage'],stage) in (('ARTIFACT_RAW','RAW_PENDING','RAW_FILE'),
                                             ('ARTIFACT_LOG','LOG_PENDING','LOG_FILE')))
    e=dict(p['expected'],artifact_sha256=artifact_sha256)
    _commitment(e,stage=stage,identity=p)
    _require(e['artifact_sha256']!=p['expected']['artifact_sha256'])
    return _candidate(record,binding,pending_intent=dict(p,stage=stage,expected=e))


_STORED = {'RAW_STORED': ('ARTIFACT_RAW','RAW_FILE'), 'LOG_STORED': ('ARTIFACT_LOG','LOG_FILE')}

def _artifact_reference(p):
    ref=dict(key=p['key'],action=p['action'],scope=p['scope'],intent_sha256=p['intent_sha256'],
             operation_id=None,logical_result_sha256=None)
    _require(ref['action'] in ('ARTIFACT_RAW','ARTIFACT_LOG'))
    _reference(ref,applied=True,identity=p)
    return ref

def _artifact_stored_commitment(record,binding,stage,prior,rows,file_proof):
    """Exactly one original pending row + the approved effect anchor.

    file_proof is independently fixed by the original writer (not the STORED
    callback or the observed SQL). No already-STORED/no-change special case.
    """
    from ._ledger_transaction import _physical_expected
    from .operation_store import _canonical
    _check_record(record,binding); p=record['pending_intent']
    _require(p is not None and record['state']=='DIRTY' and stage in _STORED and
             (p['action'],p['stage'])==_STORED[stage])
    name,old=_artifact_prefile_row(record,binding,'RAW_PENDING' if stage=='RAW_STORED' else 'LOG_PENDING',prior)
    key=fmt._row_key(name,old,schema_version=binding.business_schema_version)
    proof_name,proof_key,ref,identity,line_sha=file_proof
    _require((name,key)==(proof_name,proof_key) and type(identity) is tuple and len(identity)==2 and
             all(type(i) is int and i>=0 for i in identity) and identity[1]>0)
    fid=_canonical(list(identity))
    if stage=='RAW_STORED':
        _require(ref==old[10] and line_sha is None)
        target=(*old[:6],'STORED',*old[7:11],fid,*old[12:])
    else:
        _require(ref==old[5] and legacy._valid_digest(line_sha))
        target=(*old[:4],'STORED',old[5],line_sha,fid)
    reference=_artifact_reference(p)
    anchor=prior['workflow_runtime_scope'][(1,)]
    _require(anchor[2]==_effect_text(record['last_terminal']['terminal'],record['last_terminal']['terminal_reference']))
    _require(rows['workflow_runtime_scope']=={(1,):(*anchor[:2],_effect_text('APPLIED',reference))})
    wanted=dict(prior[name]); wanted[key]=target
    _require(rows[name]==wanted and all(rows[n]==prior[n] for n in rows if n not in (name,'workflow_runtime_scope')))
    old_e=p['expected']; _require(_physical_expected(prior,binding)[2]==old_e['content_sha256'])
    n,head=fmt._chain(list(rows['operation_registry'].values()),binding)
    _require((n,head)==(old_e['revision_or_count'],old_e['head_sha256']))
    return dict(content_sha256=_physical_expected(rows,binding)[2],revision_or_count=n,head_sha256=head,
                artifact_sha256=old_e['artifact_sha256'],terminal_reference=reference)

def _candidate_artifact_stored(record,binding,stage,expected):
    _check_record(record,binding); p=record['pending_intent']
    _require(p is not None and record['state']=='DIRTY' and stage in _STORED and
             (p['action'],p['stage'])==_STORED[stage])
    _commitment(expected,stage=stage,identity=p)
    old=p['expected']
    _require(all(expected[k]==old[k] for k in ('revision_or_count','head_sha256','artifact_sha256')) and
             expected['content_sha256']!=old['content_sha256'])
    return _candidate(record,binding,pending_intent=dict(p,stage=stage,expected=expected))
