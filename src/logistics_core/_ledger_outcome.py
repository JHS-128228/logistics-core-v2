"""R4-C2c1: local post-close SQL observation for a published work stage.

Private component, NOT a managed owner or terminal authority. MASTER,
artifact content, trusted P, reservation proof consumption, same-snapshot
public reads and terminal publication remain enclosing-owner obligations.
No ticket acceptance, next-stage permission or business result is issued.
"""
from dataclasses import dataclass
import time
import sqlite3
from . import _ledger_fence as lf, _ledger_transaction as tx, _ledger_v2 as fmt
from . import _ledger_replay as replay
from ._ledger_mutation import _inventory, _copy
from ._ledger_publication import _LiveFence, _Invocation, _call_valid, _same_call
from ._db_boundary import BoundaryError
from .database import DbState
from .identifiers import parse_identifier

# Explicit business rejections from existing lifecycle/order transitions.
# Unclassified failures remain held until their actual call path is verified.
_BUSINESS_REJECTIONS=frozenset((
    "WORK_DATE_REGRESSION", "PREVIOUS_SESSION_RECONCILIATION_REQUIRED", "SESSION_CLOSED",
    "INITIAL_QUERY_REQUIRED", "ACCOUNT_WORK_RUNNING", "EXISTING_WORK_REQUIRES_RESUME",
    "EXISTING_RUN_REQUIRES_RESUME", "INITIAL_QUERY_REQUIRES_RESUME", "EXECUTION_NOT_ACTIVE",
    "WORK_NOT_ACTIVE", "NOT_QUERY", "INITIAL_QUERY_MISMATCH", "WORK_NOT_RESUMABLE",
    "PRIOR_SESSION_NOT_ELIGIBLE", "QUERY_HANDOFF_NOT_ELIGIBLE", "QUERY_HANDOFF_SUCCESSOR_NOT_APPLIED", "QUERY_HANDOFF_SCOPE_UNCONFIRMED", "QUERY_HANDOFF_ROOT_REQUIRED", "NEWER_DAY_WORK_EXISTS", "QUERY_REQUIRES_RESUME", "FREEZE_NOT_ALLOWED", "RUN_NOT_ACTIVE",
    "SCOPE_REVISION_CONFLICT", "NOT_CLOSE", "EXISTING_RUN_CANNOT_BE_EMPTY", "UNRESOLVED_SCOPE",
    "UNRESOLVED_WORK", "SESSION_NOT_OPEN", "ORDER_CHECKPOINT_CONFLICT", "ORDER_COVERAGE_SCOPE_CONFLICT",
    "ORDER_SCOPE_LIMIT", "ORDER_NOT_FREEZABLE", "ORDER_CURRENT_FACTS_UNCONFIRMED",
    "ORDER_FREEZE_PLAN_HELD", "ORDER_FREEZE_CONFLICT", "ORDER_SCOPE_CONFLICT",
    "ORDER_SCOPE_RELEASE_UNSUPPORTED", "ORDER_EMPTY_CLOSE_CONFLICT", "ORDER_EMPTY_COVERAGE_REQUIRED",
    "ORDER_SCOPE_UNRESOLVED", "ORDER_FROZEN_MASTER_CHANGED", "MOCK_BOX_COUNT_MISMATCH", "MOCK_BOX_MATCH_MISMATCH",
    "MOCK_TRACKING_DUPLICATE", "MOCK_TRACKING_ALREADY_USED", "ORDER_FINAL_UNRESOLVED",
    "ORDER_CLOSE_COVERAGE_INVALID", "ORDER_CLOSE_DISPOSITION_UNSUPPORTED", "ORDER_CANCELLATION_UNCONFIRMED",
    "ORDER_SAFE_UNSHIPPED_UNCONFIRMED", "ORDER_SAFE_UNSHIPPED_NO_CHANGE", "ORDER_SAFE_UNSHIPPED_PLAN_UNSUPPORTED",
    "ORDER_CYCLE_START_REQUIRED", "COHORT_QUANTITY_OVERFLOW",
))


def _require(ok):
    if not ok:
        raise BoundaryError('DELTA_V2_LOCAL_OUTCOME_UNCONFIRMED')


@dataclass(frozen=True)
class _LocalOutcome:
    # Deliberately no DbResult.ok or authoritative result conversion.
    outcome: str
    write_result: object
    observation: object = None


def _closed(fence, context, db, deadline):
    _require(type(fence) is _LiveFence and fence._context is context and
             context.witness._db is db and not context.active and not fence.failed and
             context.published and context._ready_to_commit and
             fence.file_id==context.stage_id and lf._same(fence.record,context.new,binding=fence.binding) and
             _same_call(context.deadline,deadline) and _call_valid(fence,deadline) and
             not db._busy and not context.witness._active and not context.witness._failed)
    fence.inventory.validate()
    fence._check_record(fence.record, fence.file_id)


def _observe_sql(sql, fence, stage, expected, rows, body, *, rolled_back):
    """Compare actual SQL and logical receipt in the exact observation snapshot."""
    p=fence.record['pending_intent']; key=p['key']; binding=fence.binding
    accounts=tuple(fence.inventory.descriptor['accounts'])
    physical,found=replay._full_replay(sql,binding,accounts,
                allow_unresolved_workflow=True,allow_unresolved_refs=True,key=key)
    _require(physical==tx._physical_expected(rows,binding) and
             physical[2]==expected['content_sha256'] and _inventory(sql,fence.binding)==rows)
    n,head=fmt._chain(list(rows['operation_registry'].values()),binding)
    _require(n==expected['revision_or_count'] and head==expected['head_sha256'])
    dispatch=rows['workflow_dispatches'].get((key,))
    _require(dispatch is not None and dispatch[1:3]==(p['scope'],p['intent_sha256']) and
             dispatch[4:]==('RESERVED',None))
    if stage=='RESERVE':
        _require(found is None and body is None)
        return 'RESERVE_OBSERVED'
    _require(stage=='APPLY' and type(body) is dict)
    parts=parse_identifier(body['work'])
    _require(parts.account_code==p['scope'])
    prior=p['intent']['args']['previous_session'] if p['intent']['action']=='DAY_START_SWITCH' else None
    actual=tx._snapshot_expected(rows,parts.account_code,parts.work_date.isoformat(),body['work'],previous_session=prior)
    if rolled_back:
        _require(found is None and fmt._bytes(actual)==fmt._bytes(body['before']))
        return 'ROLLBACK_OBSERVED'
    ref=expected['terminal_reference']
    _require(found is not None and found[0]==fmt._bytes(p['intent']).decode('ascii') and
             fmt._bytes(found[1])==fmt._bytes(body) and fmt._bytes(actual)==fmt._bytes(body['after']) and
             ref['operation_id']==body['operation_id'] and ref['logical_result_sha256']==fmt._hash(body))
    return 'APPLY_OBSERVED'


def _run_work_stage(fence,db,prior,*,stage,deadline,stamp,transition=None,verify_final=None,prior_artifacts=None,managed_store=None):
    """Execute one existing mutation callback and observe its real SQL outcome.

    The caller must supply independently trusted prior rows and a verified
    INTENT/RESERVE record. This helper cannot authorize an APPLY from a
    mere observed reservation, or a NONAPPLY, and cannot accept reconciliation.
    Its private return is local evidence only, even when the observation passes.
    Supplying prior_artifacts additionally checks MASTER and exact file evidence
    within the original observation snapshot; it still cannot confer authority.
    """
    _require(type(fence) is _LiveFence and not fence.failed and fence._context is None and _call_valid(fence,deadline,kinds=('WORK',)))
    p=fence.record['pending_intent']; binding=fence.binding
    if managed_store is not None:
        from .workflow_runtime import _ManagedStore
        _require(type(managed_store) is _ManagedStore and managed_store._db is db and
                 managed_store._pending_command is None and prior_artifacts is not None and
                 getattr(managed_store,'_ledger_command_guard',None) is not None and
                 managed_store._ledger_command_guard.fence is fence)
    _require((p['stage'],stage) in (('INTENT','RESERVE'),('RESERVE','APPLY')))
    _require((stage=='RESERVE' and transition is None and verify_final is None) or
             (stage=='APPLY' and callable(transition)))
    prior=_copy(prior,fence.binding)
    if stage=='APPLY' and prior_artifacts is not None:
        # A cross-checked reservation cannot be re-created from a new fence
        # object or from an arbitrary SQL read. The proof is one-shot.
        permission=getattr(fence,'_apply_permission',None)
        fence._apply_permission=None
        try:
            _require(permission is not None and permission[0] is db and
                     _same_call(permission[1],deadline) and permission[2] is prior_artifacts and
                     permission[3]==prior and db.last_result is permission[4] and
                     lf._same(permission[5],fence.record,binding=fence.binding) and permission[6]==fence.file_id)
        except BaseException:
            fence.failed=True
            raise
    prior_commitment=p['prior'] if stage=='RESERVE' else p['reserve_expected']
    _require(tx._physical_expected(prior,binding)[2]==prior_commitment['content_sha256'])
    accounts=tuple(fence.inventory.descriptor['accounts']); text=fmt._bytes(p['intent']).decode('ascii')
    capture={}
    def write(sql):
        if prior_artifacts is not None:
            from ._ledger_cross_evidence import _cross_evidence
            _cross_evidence(fence.inventory,sql,expected_artifact=prior_commitment['artifact_sha256'],
                            deadline=deadline,prior_artifacts=prior_artifacts)
        context=fence.begin(db,sql,deadline=deadline); capture['context']=context
        if stage=='RESERVE':
            rows,_=tx._reserve(context.witness,binding,accounts,prior,key=p['key'],account=p['scope'],plan_text=text,stamp=stamp,
                               managed_context=context if managed_store is not None else None)
            body=None
        else:
            def business(adapter):
                try:
                    return transition(adapter)
                except BoundaryError as exc:
                    if (managed_store is not None and str(exc) in _BUSINESS_REJECTIONS
                            and not adapter._failed and not context.witness._failed and
                            not managed_store._integrity_hold):
                        adapter._verify(); context.check()
                        context._business_abort=str(exc)
                    raise
                except sqlite3.Error as exc:
                    gate=adapter._business_gate
                    if (managed_store is not None and binding.business_schema_version in (5,6,7) and
                            gate is not None and gate._driver_abort is exc and gate.witness is context.witness and
                            not context.attempted and not context.published and not fence.failed and
                            not managed_store._integrity_hold and not context.witness._sql._cleanup_errors):
                        # This is a candidate for closed rollback observation only.
                        context._sql_abort=(exc,gate)
                    raise
            body,rows,_=tx._apply(context.witness,binding,accounts,prior,key=p['key'],plan_text=text,transition=business,stamp=stamp,verify_final=verify_final,
                                  managed_context=context if managed_store is not None else None)
        if prior_artifacts is not None:
            from ._ledger_cross_evidence import _cross_live_evidence
            _cross_live_evidence(context, expected_artifact=prior_commitment['artifact_sha256'],
                                 prior_artifacts=prior_artifacts)
        expected=context.publish_work(stage,rows)
        capture.update(rows=rows,body=body,expected=expected)
        # Preserve the original APPLY logical result as the executor's ticket value.
        return expected if stage=='RESERVE' else body
    try:
        result=db._run(write)
        if stage=='APPLY' and managed_store is not None and 'expected' not in capture:
            c=capture.get('context')
            if c is not None and (getattr(c,'_business_abort',None) is not None or getattr(c,'_sql_abort',None) is not None):
                return _observe_preapply(fence,db,c,result,prior,deadline,prior_artifacts,managed_store)
        # Never turn a RESERVE ACK loss, pre-publication failure, cleanup failure,
        # or incomplete publication into permission to move to another stage.
        if 'expected' not in capture or result.cleanup_errors or result.rollback_error:
            fence.failed=True
            return _LocalOutcome('UNCONFIRMED',result)
        context=capture['context']; _closed(fence,context,db,deadline)
        _require(db.last_result is result and lf._same(fence.record['pending_intent']['expected'],capture['expected'],binding=fence.binding))
        ticket=None; rolled_back=False; confirmed=False; rows=capture['rows']; expected=capture['expected']; body=capture['body']
        if result.ok:
            _require(result.value==(expected if stage=='RESERVE' else body) and db._commit_ticket is None)
        elif (stage=='APPLY' and managed_store is not None and binding.business_schema_version in (5,6,7)
              and result.state is DbState.APPLIED and result.failure_stage=='COMMIT' and result.error
              and result.value==body and db._commit_ticket is None and not db.cleanup_blocked
              and not managed_store._integrity_hold and not fence.inventory._quarantine):
            confirmed=True
        elif stage=='APPLY' and result.state is DbState.UNKNOWN and result.failure_stage=='COMMIT':
            ticket=db._commit_ticket
            _require(type(ticket) is tuple and len(ticket)==3 and ticket[0] is result and
                     type(ticket[2]) is bool and fmt._bytes(ticket[1])==fmt._bytes(body))
            rolled_back=ticket[2]
            if managed_store is not None:
                # Same pending-command tuple contract as WorkflowStore._command.
                managed_store._pending_command=(p['key'],text,ticket,False)
            if rolled_back:
                rows=prior; expected=p['reserve_expected']
        else:
            fence.failed=True
            return _LocalOutcome('UNCONFIRMED',result)
        def observe(sql):
            # During _run the connection is active, so use strict lease/fence
            # checks rather than the post-close busy-state check.
            _require(_call_valid(fence,deadline) and not fence.failed)
            fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)
            value=_observe_sql(sql,fence,stage,expected,rows,body,rolled_back=rolled_back)
            if prior_artifacts is not None:
                from ._ledger_cross_evidence import _cross_evidence
                _cross_evidence(fence.inventory,sql,expected_artifact=expected['artifact_sha256'],
                                deadline=deadline,prior_artifacts=prior_artifacts)
            fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)
            _require(_call_valid(fence,deadline))
            return value
        if ticket is not None and managed_store is not None:
            pending=managed_store._pending_command
            _require(pending is not None and pending[:2]==(p['key'],text) and
                     pending[2] is ticket and pending[3] is False)
            managed_store._pending_command=None  # original one-use consumption
        observed=db._run(observe,read_only=True) if ticket is None else db._run(observe,_reconcile_ticket=ticket)
        if not observed.ok:
            fence.failed=True
            return _LocalOutcome('UNCONFIRMED',result,observed)
        _closed(fence,context,db,deadline)
        # Intentionally do not call _accept_reconciliation or clear _context.
        outcome=_LocalOutcome(observed.value,result,observed)
        if observed.value=='RESERVE_OBSERVED' and prior_artifacts is not None:
            # Store the independent C1 expectation, never a map read back from A.
            context._reservation_proof=(outcome,_copy(capture['rows'],fence.binding),prior_artifacts)
        if observed.value=='ROLLBACK_OBSERVED' and managed_store is not None:
            context._nonapply_proof=(outcome,_copy(prior,fence.binding),prior_artifacts,managed_store,True)
        if observed.value=='APPLY_OBSERVED' and managed_store is not None:
            context._terminal_proof=(outcome, _copy(capture['rows'],fence.binding),
                                     lf._clone(capture['expected'],binding=fence.binding), fmt._bytes(body),
                                     prior_artifacts, 'UNKNOWN' if ticket is not None else 'CONFIRMED' if confirmed else 'NORMAL', managed_store)
        return outcome
    except BaseException:
        fence.failed=True
        raise


def _consume_reservation(fence, db, outcome, *, deadline, prior_artifacts):
    """One-use same-owner RESERVE -> APPLY prerequisite, not terminal authority.

    Only an original normally returned reservation with full cross evidence
    can advance. The expected row map is carried from the actual mutation
    callback, not reconstructed from the post-COMMIT database observation.
    The next write repeats full prior comparison in its own snapshot.
    """
    try:
        context=fence._context
        _require(context is not None and hasattr(context,'_reservation_proof'))
        proof=context._reservation_proof
        # Consume even if a subsequent validation fails. Never restore a proof.
        del context._reservation_proof
        _closed(fence,context,db,deadline)
        _require(type(outcome) is _LocalOutcome and outcome is proof[0] and
                 outcome.outcome=='RESERVE_OBSERVED' and outcome.write_result.ok and
                 outcome.observation.ok and db.last_result is outcome.observation and
                 not db.cleanup_blocked and db._commit_ticket is None and
                 prior_artifacts is proof[2])
        p=fence.record['pending_intent']
        _require(p['stage']=='RESERVE' and lf._same(p['expected'],p['reserve_expected'],binding=fence.binding) and
                 tx._physical_expected(proof[1],fence.binding)[2]==p['reserve_expected']['content_sha256'] and
                 prior_artifacts.digest==p['reserve_expected']['artifact_sha256'])
        # Exact old context and expected record were verified above. No owner
        # replacement, new deadline, ticket acceptance or P advancement here.
        fence._apply_permission=(db,deadline,prior_artifacts,_copy(proof[1],fence.binding),
                                 outcome.observation,lf._clone(fence.record,binding=fence.binding),fence.file_id)
        fence._context=None
        return _copy(proof[1],fence.binding)
    except BaseException:
        fence.failed=True
        raise


def _sql_abort_closed(context):
    proof=getattr(context,'_sql_abort',None)
    if proof is None: return False
    exc,gate=proof
    return (context.fence.binding.business_schema_version in (5,6,7) and gate.witness is context.witness and
            gate._driver_abort is exc and gate.closed and gate.sql._business_gate is None and
            not gate.sql._cleanup_errors and context.witness._failed and gate.failed and
            not context.attempted and not context.published)


def _closed_preapply(fence,context,db,deadline):
    _require(type(fence) is _LiveFence and fence._context is context and
             not context.active and not context.attempted and not context.published and
             not context._ready_to_commit and not context.witness._active and
             (not context.witness._failed or _sql_abort_closed(context)) and
             context.witness._db is db and not db._busy and
             _same_call(context.deadline,deadline) and _call_valid(fence,deadline) and not fence.failed and
             fence.file_id==context.old_id and lf._same(fence.record,context.old,binding=fence.binding))
    fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)


def _observe_preapply(fence,db,context,result,prior,deadline,artifacts,store):
    _closed_preapply(fence,context,db,deadline)
    _require(result.state is DbState.NOT_APPLIED and result.nonapply_confirmed and
             result.failure_stage=='WORK' and
             (result.error==getattr(context,'_business_abort',None) or
              (_sql_abort_closed(context) and result.error==type(context._sql_abort[0]).__name__ and
               result.sqlite_code==context._sql_abort[0].sqlite_errorcode)) and
             not result.cleanup_errors and not result.rollback_error and db._commit_ticket is None and
             not fence.inventory._quarantine and not db.cleanup_blocked and not store._integrity_hold and db.last_result is result)
    p=fence.record['pending_intent']; expected=p['reserve_expected']; binding=fence.binding
    def read(sql):
        fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)
        physical,found=replay._full_replay(sql,binding,tuple(fence.inventory.descriptor['accounts']),
                         allow_unresolved_workflow=True,allow_unresolved_refs=True,key=p['key'])
        _require(found is None and physical==tx._physical_expected(prior,binding) and
                 physical[2]==expected['content_sha256'] and _inventory(sql,fence.binding)==prior and
                 prior['workflow_dispatches'][(p['key'],)][4:]==('RESERVED',None) and
                 fmt._chain(list(prior['operation_registry'].values()),binding)==
                 (expected['revision_or_count'],expected['head_sha256']))
        from ._ledger_cross_evidence import _cross_evidence
        _cross_evidence(fence.inventory,sql,expected_artifact=expected['artifact_sha256'],
                        deadline=deadline,prior_artifacts=artifacts)
        fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)
        return 'PRE_APPLY_OBSERVED'
    observed=db._run(read,read_only=True)
    _require(observed.ok)
    _closed_preapply(fence,context,db,deadline)
    outcome=_LocalOutcome('PRE_APPLY_OBSERVED',result,observed)
    context._nonapply_proof=(outcome,_copy(prior,fence.binding),artifacts,store,False)
    return outcome


def _artifact_prefile_prior(owner,deadline):
    """Consume the exact same-owner pending proof, or the initial P."""
    from ._ledger_managed import _LedgerWorkOwner
    _require(type(owner) is _LedgerWorkOwner)
    f=owner.fence; db=owner.db; store=owner.store
    p=f.record['pending_intent']
    _require(not owner.failed and not f.failed and not store.cleanup_blocked and
             not store._gate._blocked and store._ledger_command_guard is owner and
             f._context is None and p is not None and p['action'] not in lf._WORK and
             p['scope'] in store._gate._active and f.record['state']=='DIRTY' and
             _call_valid(f,deadline))
    owner.inv.validate(); f._check_record(f.record,f.file_id)
    proof=getattr(f,'_artifact_prefile_proof',None)
    f._artifact_prefile_proof=None
    if p['stage']=='INTENT':
        _require(proof is None)
        prior=owner.rows
    else:
        _require(p['stage'] in lf._PREFILE and proof is not None and proof[0] is owner and
                 _same_call(proof[1],deadline) and proof[2] is db.last_result and
                 lf._same(proof[3],f.record,binding=f.binding) and proof[4]==f.file_id and proof[5] is owner.artifacts)
        prior=proof[6]
    prior=_copy(prior,f.binding)
    old=p['prior'] if p['stage']=='INTENT' else p['expected']
    _require(tx._physical_expected(prior,f.binding)[2]==old['content_sha256'] and
             owner.artifacts.digest==old['artifact_sha256'])
    return p,prior,old


def _retain_artifact_prefile(owner,deadline,observation,rows):
    f=owner.fence
    f._artifact_prefile_proof=(owner,deadline,observation,lf._clone(f.record,binding=f.binding),f.file_id,owner.artifacts,_copy(rows,f.binding))


def _run_artifact_prefile(owner,stage,action,*,deadline):
    """Private stage executor; return callback value only to the enclosing owner.

    No terminal, public API result or ACK acceptance. The owner retains P
    unchanged until final STORED authority. A second RAW SQL stage consumes
    the original successful observation once, not a disk-derived baseline.
    File publication and final STORED are deliberately not enabled here.
    """
    from ._ledger_cross_evidence import _cross_evidence
    f=owner.fence; db=owner.db; store=owner.store
    try:
        p,prior,old=_artifact_prefile_prior(owner,deadline)
        _require(callable(action) and stage in lf._PREFILE and (p['action'],p['stage'])==lf._PREFILE[stage])
        prior_artifacts=owner.artifacts
        captured={}
        def write(sql):
            c=f.begin(db,sql,deadline=deadline)
            value,rows,_=tx._artifact_sql(c.witness,f.binding,owner.accounts,prior,stage=stage,action=action,
                managed_context=c if type(c.invocation) is _Invocation else None)
            expected=c.publish_artifact_prefile(stage,prior,rows,prior_artifacts)
            captured.update(context=c,rows=rows,expected=expected)
            return value
        result=db._run(write)
        _require(result.ok and not db.cleanup_blocked and db._commit_ticket is None and db.last_result is result)
        c=captured['context']; rows=captured['rows']; expected=captured['expected']
        _closed(f,c,db,deadline)
        _require(lf._same(expected,f.record['pending_intent']['expected'],binding=f.binding))
        def observe(sql):
            _require(_inventory(sql,f.binding)==rows and tx._full(sql,f.binding,owner.accounts)==tx._physical_expected(rows,f.binding))
            _cross_evidence(owner.inv,sql,expected_artifact=expected['artifact_sha256'],deadline=deadline,
                            prior_artifacts=prior_artifacts,prefile=(f.record,stage,rows))
            return True
        observation=db._run(observe,read_only=True)
        _closed(f,c,db,deadline)
        _require(observation.ok and observation.value is True and db.last_result is observation and
                 not db.cleanup_blocked and not store._integrity_hold and owner.artifacts is prior_artifacts)
        f._context=None
        _retain_artifact_prefile(owner,deadline,observation,rows)
        return result.value
    except BaseException:
        f._artifact_prefile_proof=None
        owner.failed=f.failed=store._integrity_hold=True
        raise


def _read_artifact_prefile(owner,action,*,deadline):
    """Verified original callback reads while a pre-file stage is pending.

    Rebind only the last observation, never the expected rows or original P.
    """
    from ._ledger_cross_evidence import _cross_evidence
    f=owner.fence; db=owner.db; store=owner.store
    try:
        p,prior,old=_artifact_prefile_prior(owner,deadline)
        _require(callable(action))
        record=lf._clone(f.record,binding=f.binding); identity=f.file_id; artifacts=owner.artifacts
        prefile=None if p['stage']=='INTENT' else (record,p['stage'],prior)
        def read(sql):
            _require(_inventory(sql,f.binding)==prior and tx._full(sql,f.binding,owner.accounts)==tx._physical_expected(prior,f.binding))
            _cross_evidence(owner.inv,sql,expected_artifact=old['artifact_sha256'],deadline=deadline,
                            prior_artifacts=artifacts,prefile=prefile)
            return action(sql)
        result=db._run(read,read_only=True)
        owner.inv.validate(); f._check_record(record,identity)
        _require(result.ok and not db.cleanup_blocked and db.last_result is result and
                 lf._same(record,f.record,binding=f.binding) and identity==f.file_id and owner.artifacts is artifacts and _call_valid(f,deadline))
        if prefile is not None:
            _retain_artifact_prefile(owner,deadline,result,prior)
        return result.value
    except BaseException:
        f._artifact_prefile_proof=None
        owner.failed=f.failed=store._integrity_hold=True
        raise


def _run_artifact_file(owner,plan,ref,body,*,append,writer,deadline):
    """Observe the original writer, then publish only the FILE-stage evidence.

    The prepared bytes and invocation come from the existing validated
    WorkflowArtifacts callback. The checked native identity comes from its
    original writer. The private enclosing owner must bind this callback; a
    FILE proof is not a STORED proof, trusted P, or public result.
    """
    import hashlib
    import json
    from . import _persistent_boundary as pb
    from ._persistent_runtime import _ArtifactRoot, _validate_payload
    from .operation_store import _canonical
    from types import SimpleNamespace
    from .workflow_artifacts import WorkflowArtifacts, _payload
    from .event_log import EventLog
    from ._ledger_cross_evidence import _cross_evidence
    f=owner.fence; db=owner.db; store=owner.store
    reader=None
    try:
        p,rows,old=_artifact_prefile_prior(owner,deadline)
        stage=p['stage']; record=lf._clone(f.record,binding=f.binding); original_id=f.file_id
        _validate_payload(plan)
        _require(type(append) is bool and type(body) is bytes and callable(writer) and
                 stage==('LOG_PENDING' if append else 'RAW_PENDING') and
                 _canonical(plan)==fmt._bytes(p['intent']).decode('ascii'))
        name,row=lf._artifact_prefile_row(record,f.binding,stage,rows)
        prior=owner.artifacts
        reader=WorkflowArtifacts(SimpleNamespace(_quarantine=False),_ArtifactRoot(owner.inv))
        known={r[0]:r for r in prior.files}; previous=known.get(ref)
        if append:
            line=json.loads(body)
            _require(type(line) is dict and EventLog._line_bytes(line)==body and
                     ref==row[5] and line['execution_code']==row[0] and
                     line['event_key']==row[1] and line['event_seq']==row[2] and _payload(line)==row[3])
            if previous is None:
                _require(row[2]==1 and reader._lookup(ref) is None)
                prefix=b''
            else:
                prefix,identity=reader._read(ref)
                _require((ref,identity,hashlib.sha256(prefix).hexdigest(),len(prefix))==previous)
            expected_body=prefix+body
        else:
            _require(previous is None and ref==row[10] and reader._lookup(ref) is None and
                     (hashlib.sha256(body).hexdigest(),len(body))==row[7:9])
            expected_body=body
        # Confirm all old file/directory identities and bytes before calling the
        # writer. This also closes the original SQL snapshot before file IO.
        def before(sql):
            _require(_inventory(sql,f.binding)==rows and tx._full(sql,f.binding,owner.accounts)==tx._physical_expected(rows,f.binding))
            return _cross_evidence(owner.inv,sql,expected_artifact=old['artifact_sha256'],deadline=deadline,
                                   prior_artifacts=prior,prefile=(record,stage,rows))
        check=db._run(before,read_only=True)
        owner.inv.validate(); f._check_record(record,original_id)
        _require(check.ok and check.value==prior and db.last_result is check and not db.cleanup_blocked and _call_valid(f,deadline))
        identity=writer()
        _require(type(identity) is tuple and len(identity)==2 and all(type(i) is int and i>=0 for i in identity) and
                 identity[1]>0 and (previous is None or identity==previous[1]))
        expected_files=dict(known)
        expected_files[ref]=(ref,identity,hashlib.sha256(expected_body).hexdigest(),len(expected_body))
        files=tuple(expected_files[k] for k in sorted(expected_files,key=lambda x:x.encode('utf-8')))
        digest=fmt._hash(['OPS_ARTIFACT_V2',[[r,list(i),h,n] for r,i,h,n in files]])
        old_dirs=dict(prior.directories)
        def observe(sql,*,flush=True):
            _require(_inventory(sql,f.binding)==rows and tx._full(sql,f.binding,owner.accounts)==tx._physical_expected(rows,f.binding))
            ev=_cross_evidence(owner.inv,sql,expected_artifact=digest,deadline=deadline,
                               prefile=(record,stage,rows),include_pending=True)
            _require(ev.files==files and all(dict(ev.directories).get(k)==v for k,v in old_dirs.items()))
            if not flush:
                return ev
            # Existing content/identity inventory rejects any unrelated entry.
            # Sync new directory entries before recording the FILE evidence.
            for directory,did in sorted(ev.directories,key=lambda r:-len(r[0].split('/'))):
                pb._fsync_dir(reader.root.path/directory,did)
            pb._fsync_dir(reader.root.path,tuple(owner.inv.descriptor['artifacts']['root_id']))
            actual=_cross_evidence(owner.inv,sql,expected_artifact=digest,deadline=deadline,
                               prefile=(record,stage,rows),include_pending=True)
            _require(actual==ev)
            return ev
        observed=db._run(observe,read_only=True)
        owner.inv.validate(); f._check_record(record,original_id)
        _require(observed.ok and db.last_result is observed and not db.cleanup_blocked and not store._integrity_hold and
                 owner.artifacts is prior and _call_valid(f,deadline))
        candidate=lf._candidate_artifact_file(record,f.binding,'LOG_FILE' if append else 'RAW_FILE',digest)
        owner._publish(candidate,deadline)
        # Publication itself can fail or change evidence. Recheck the same
        # independent expected file list after the fence has been recorded.
        closed=db._run(lambda sql:observe(sql,flush=False),read_only=True)
        owner.inv.validate(); f._check_record(candidate,f.file_id)
        _require(closed.ok and closed.value==observed.value and db.last_result is closed and
                 not db.cleanup_blocked and owner.artifacts is prior and _call_valid(f,deadline))
        # Keep the exact prepared line hash, not one derived from the stored
        # callback. Existing FILE proof is one-use and binds the original owner.
        file_proof=(name,fmt._row_key(name,row,schema_version=f.binding.business_schema_version),ref,identity,hashlib.sha256(body).hexdigest() if append else None)
        f._artifact_file_proof=(owner,deadline,closed,lf._clone(f.record,binding=f.binding),f.file_id,prior,file_proof,_copy(rows,f.binding),closed.value)
        return identity
    except BaseException:
        if reader is not None and reader.runtime._quarantine:
            owner.inv._quarantine=True
        f._artifact_prefile_proof=None
        f._artifact_file_proof=None
        owner.failed=f.failed=store._integrity_hold=True
        raise


def _artifact_file_prior(owner,deadline):
    """Consume the original FILE proof; only a verified read may rebind it."""
    from ._ledger_managed import _LedgerWorkOwner
    f=owner.fence; db=owner.db; store=owner.store
    proof=getattr(f,'_artifact_file_proof',None)
    f._artifact_file_proof=None
    p=f.record['pending_intent']
    _require(type(owner) is _LedgerWorkOwner and not owner.failed and not f.failed and
             not store.cleanup_blocked and not store._gate._blocked and store._ledger_command_guard is owner and
             f._context is None and proof is not None and p is not None and p['stage'] in ('RAW_FILE','LOG_FILE') and p['scope'] in store._gate._active and
             _call_valid(f,deadline))
    original,limit,observation,record,identity,prior_artifacts,file_proof,prior,artifacts=proof
    _require(original is owner and _same_call(limit,deadline) and observation is db.last_result and observation.ok and
             lf._same(record,f.record,binding=f.binding) and identity==f.file_id and prior_artifacts is owner.artifacts and
             artifacts.digest==p['expected']['artifact_sha256'] and
             tx._physical_expected(prior,f.binding)[2]==p['expected']['content_sha256'])
    owner.inv.validate(); f._check_record(record,identity)
    return proof


def _read_artifact_file(owner,action,*,deadline):
    """Original LOG verification callback, with FILE evidence in its snapshot."""
    from ._ledger_cross_evidence import _cross_evidence
    f=owner.fence; db=owner.db; store=owner.store
    try:
        proof=_artifact_file_prior(owner,deadline)
        original,limit,previous,record,identity,prior_artifacts,file_proof,rows,artifacts=proof
        stage='RAW_PENDING' if record['pending_intent']['stage']=='RAW_FILE' else 'LOG_PENDING'
        def read(sql):
            _require(_inventory(sql,f.binding)==rows and tx._full(sql,f.binding,owner.accounts)==tx._physical_expected(rows,f.binding))
            _cross_evidence(owner.inv,sql,expected_artifact=artifacts.digest,deadline=deadline,
                            prior_artifacts=artifacts,prefile=(record,stage,rows),include_pending=True)
            return action(sql)
        checked=db._run(read,read_only=True)
        owner.inv.validate(); f._check_record(record,identity)
        _require(checked.ok and db.last_result is checked and not db.cleanup_blocked and
                 not store._integrity_hold and owner.artifacts is prior_artifacts and
                 lf._same(record,f.record,binding=f.binding) and identity==f.file_id and _call_valid(f,deadline))
        f._artifact_file_proof=(original,limit,checked,record,identity,prior_artifacts,file_proof,rows,artifacts)
        return checked.value
    except BaseException:
        f._artifact_file_proof=None
        owner.failed=f.failed=store._integrity_hold=True
        raise

def _run_artifact_stored(owner,stage,action,*,deadline):
    """Consume original FILE proof and commit the exact STORED effect + anchor.

    No response-loss acceptance or no-change path. The enclosing owner must
    complete terminal publication before returning any authoritative result.
    """
    from ._ledger_cross_evidence import _cross_evidence
    f=owner.fence; db=owner.db; store=owner.store
    try:
        proof=_artifact_file_prior(owner,deadline)
        original,limit,observation,record,identity,prior_artifacts,file_proof,prior,artifacts=proof
        p=record['pending_intent']
        _require(stage in lf._STORED and (p['action'],p['stage'])==lf._STORED[stage])
        captured={}
        def write(sql):
            c=f.begin(db,sql,deadline=deadline)
            value,rows,expected=tx._artifact_stored_sql(c.witness,f.binding,owner.accounts,prior,
                                     record=record,stage=stage,action=action,file_proof=file_proof,
                                     managed_context=c if type(c.invocation) is _Invocation else None)
            _require(lf._same(expected,c.publish_artifact_stored(stage,prior,rows,file_proof,artifacts),binding=f.binding))
            captured.update(context=c,rows=rows,expected=expected)
            return value
        result=db._run(write)
        _require(result.ok and not db.cleanup_blocked and db._commit_ticket is None and db.last_result is result)
        c=captured['context']; rows=captured['rows']; expected=captured['expected']
        _closed(f,c,db,deadline)
        def observe(sql):
            _require(_inventory(sql,f.binding)==rows and tx._full(sql,f.binding,owner.accounts)==tx._physical_expected(rows,f.binding))
            # Strict verifier: all references now STORED, no pending exemption.
            return _cross_evidence(owner.inv,sql,expected_artifact=expected['artifact_sha256'],deadline=deadline,prior_artifacts=artifacts)
        checked=db._run(observe,read_only=True)
        _closed(f,c,db,deadline)
        _require(checked.ok and checked.value==artifacts and db.last_result is checked and
                 not db.cleanup_blocked and not store._integrity_hold and owner.artifacts is prior_artifacts and
                 lf._same(expected,f.record['pending_intent']['expected'],binding=f.binding))
        f._context=None
        f._artifact_stored_proof=(owner,deadline,checked,lf._clone(f.record,binding=f.binding),f.file_id,prior_artifacts,_copy(rows,f.binding),artifacts)
        return result.value
    except BaseException:
        f._artifact_file_proof=None
        f._artifact_stored_proof=None
        owner.failed=f.failed=store._integrity_hold=True
        raise
