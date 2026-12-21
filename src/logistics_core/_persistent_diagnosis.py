"""Read-only pending command diagnosis. Never clears a fence or grants authority.

Positive history requires the same canonical intent, validated ledger, identity
and prior revision/count. Missing history is UNKNOWN, never NOT_APPLIED.
A residual journal or an invalid boundary prevents SQLite access.
"""
from dataclasses import dataclass
from . import _ledger_fence as lf, _ledger_v2 as fmt, _ledger_replay as replay
from ._persistent_schema import _MANAGED_OPS_BINDINGS
from ._ledger_mutation import _inventory
from ._ledger_cross_evidence import _cross_evidence
from . import _persistent_runtime as pr, _persistent_pair as pp
from . import _persistent_boundary as pb, _persistent_fence as pf
from ._db_boundary import BoundaryError
from .backup import _snapshot
from .product_master import _full_authority, _receipt
from .workflow_store import _token
from .workflow_runtime import _account
from .operation_store import _canonical, _digest
from ._persistent_history import _verify_master_history, _history_config
from .workflow_artifacts import validate_artifact_refs


@dataclass(frozen=True)
class _Diagnosis:
    role: str
    state: str
    key: str | None
    outcome: str
    result_sha256: str | None = None
    evidence: object = None
    authority: bool = False
    barrier: str | None = None


def _fence_snapshot(inv):
    path=inv.path/pf._NAMES[inv.role]
    fid=pb._check(path,False,private=True)
    codec=lf if type(inv.binding) in _MANAGED_OPS_BINDINGS else pf
    record=codec._check_record(pb._read_file(path,limit=lf._fence_limit(inv.binding)),inv.binding)
    if pb._check(path,False,private=True)!=fid:
        raise BoundaryError('PERSISTENT_FENCE_CHANGED')
    return fid,record


def _master_pending(inv, pending):
    owner=pr._attach_master(inv)
    def read(sql):
        authority=_full_authority(owner,sql,binding=inv.binding,prior_receipt_key=pending['key'])
        found=_receipt(owner,sql,pending['key'])
        if found is None:
            return None
        text,body=found
        if (text!=_canonical(pending['intent']) or
                pending['scope']!='MASTER' or pending['action']!=pending['intent']['kind'] or
                pending['key']!=pending['intent']['key'] or
                body['revision_before']!=pending['prior']['revision_or_count'] or
                body['revision_id']!=authority.revision):
            raise BoundaryError('PERSISTENT_DIAGNOSTIC_INTENT_MISMATCH')
        # A historical duplicate may already have existed before the intent.
        # Do not infer this execution from an unchanged current digest.
        if (authority.prior_digest is None or
                authority.prior_digest != pending['prior']['content_sha256']):
            return None
        return body
    return pp._good(owner._db._run(read,read_only=True))


def _ops_pending(inv,pending):
    # Same approved lock order, no privilege granted by the dirty fence.
    ref=inv.ref
    with pr._hold_role(ref,'MASTER') as mi:
        master=pr._attach_master(mi); fence=pf._Fence(mi,mi.binding)
        fence.confirm_clean(pr._master_evidence(master))
        store=pp._operations(inv,inv.binding.logical_identity)
        config=_history_config(inv.descriptor)
        def read(sql):
            snap=_snapshot(sql,persistent_binding=inv.binding,
                           allow_unresolved_workflow=True,allow_unresolved_refs=True)
            if sql.execute('SELECT receipt_sha256 FROM workflow_runtime_scope')[0]!=[(inv.binding.descriptor_sha256,)]:
                raise BoundaryError('PERSISTENT_DIAGNOSTIC_SCOPE_MISMATCH')
            if any(a not in inv.descriptor['accounts'] for a, in sql.execute('SELECT account FROM seller_accounts')[0]):
                raise BoundaryError('PERSISTENT_ACCOUNT_MISMATCH')
            # Actual file-backed artifact validation is a later integration.
            # Do not certify a history with any such reference or bytes here.
            if any(validate_artifact_refs(sql,allow_unresolved=True)) or any((inv.path/pp._ARTIFACTS/pp._DATA).iterdir()):
                raise BoundaryError('PERSISTENT_DIAGNOSTIC_ARTIFACT_UNSUPPORTED')
            authority=pp._good(master._db._run(lambda msql:_verify_master_history(sql,config,master,msql),read_only=True))
            fence.confirm_clean(pr._evidence(authority.digest,authority.revision))
            key=pending['key']; _token(key,'CMD_')
            intent=pending['intent']
            if pending['action']!=intent['action'] or pending['scope']!=_account(intent['args']):
                raise BoundaryError('PERSISTENT_DIAGNOSTIC_INTENT_MISMATCH')
            found=store._historical(sql,key)
            if found is None:
                return None
            text,body=found
            rows=sql.execute('SELECT account,plan_sha256,state FROM workflow_dispatches WHERE command_key=?',(key,))[0]
            if (text!=_canonical(intent) or rows!=[(pending['scope'],pending['intent_sha256'],'RESERVED')] or
                    snap[3][1]!=pending['prior']['revision_or_count']+1):
                raise BoundaryError('PERSISTENT_DIAGNOSTIC_INTENT_MISMATCH')
            return body
        body=pp._good(store._db._run(read,read_only=True))
        fence.check(); mi.validate()
        return body


def _barrier_snapshot(inv):
    inv.check_lease()
    marker=pb._read_role_marker(inv.fd,inv.path/pr._ROLES[inv.role],inv.lock_id)
    inv.check_lease()
    return marker


def _ops_v2_observe(inv, record, boundary):
    """Read-only observation, not a recovered owner or a stage permit.

    A pending final-stage commitment is prospective. Missing/mismatched E or
    history never establishes a command outcome. NONAPPLY needs the original
    positive rollback evidence; its pending basis alone cannot supply that.
    """
    pending=record['pending_intent']
    stage=None if pending is None else pending['stage']
    if pending is not None and stage not in ('APPLY','RAW_STORED','LOG_STORED'):
        return None
    accounts=tuple(inv.descriptor['accounts'])
    prepared=inv.ref.prepared
    store=pp._operations(inv,inv.binding.logical_identity)
    def read(sql):
        boundary()
        key=pending['key'] if stage=='APPLY' else None
        physical,found=replay._full_replay(sql,inv.binding,accounts,
                    allow_unresolved_workflow=True,allow_unresolved_refs=pending is not None,key=key)
        rows=_inventory(sql,inv.binding)
        terminal=record['last_terminal']
        if pending is not None:
            expected=pending['expected']
            count,head=fmt._chain(list(rows['operation_registry'].values()),inv.binding)
            if (physical[2],count,head)!=(expected['content_sha256'],expected['revision_or_count'],expected['head_sha256']):
                return None
            terminal={k:expected[k] for k in ('content_sha256','revision_or_count','artifact_sha256','terminal_reference')}
            terminal['terminal']='APPLIED'
        # Reuse the terminal/anchor verifier without publishing a candidate or
        # recreating the old volatile owner. Exact E is independent of A.
        lf._verify_terminal_rows(dict(last_terminal=terminal),rows,physical,
            accounts=accounts,initial_digest=prepared.operations_digest,
            initial_artifact_digest=prepared.initial_artifact_sha256,business_schema_version=inv.binding.business_schema_version)
        from ._ledger_cross_evidence import _DiagnosticRead
        import threading
        observation=_DiagnosticRead(inv,sql,inv.binding,inv.fd,threading.current_thread())
        _cross_evidence(inv,sql,expected_artifact=terminal['artifact_sha256'],deadline=observation)
        boundary()
        if pending is None:
            return None
        args=pending['intent']['args']
        ref=terminal['terminal_reference']
        if stage=='APPLY':
            if (found is None or found[0]!=fmt._bytes(pending['intent']).decode('ascii') or
                    fmt._hash(found[1])!=ref['logical_result_sha256']):
                raise BoundaryError('PERSISTENT_DIAGNOSTIC_INTENT_MISMATCH')
            return found[1]
        # Exact stored reference and independent E/anchor link to the original
        # intent. Return diagnostic file metadata, not a reconstructed writer
        # result or a replay of the original request.
        parts=tuple(pending['key'].split(':'))
        if stage=='RAW_STORED':
            row=next(r for r in rows['request_attempts'].values() if r[:3]==parts)
            if row[7:10]!=(args['body_sha256'],args['byte_count'],args['disposition']):
                raise BoundaryError('PERSISTENT_DIAGNOSTIC_INTENT_MISMATCH')
            return dict(action=ref['action'],key=ref['key'],ref=row[10],sha256=row[7],byte_count=row[8],disposition=row[9])
        row=rows['log_event_refs'][parts]
        return dict(action=ref['action'],key=ref['key'],ref=row[5],event_seq=row[2],payload_sha256=row[3],line_sha256=row[6])
    body=pp._good(store._db._run(read,read_only=True))
    boundary()
    if store._db.cleanup_blocked or inv._quarantine:
        raise BoundaryError('PERSISTENT_DIAGNOSTIC_UNCONFIRMED')
    return body


def _diagnose_pending(ref,role):
    """Return a non-authoritative observation under the stable role lease."""
    v2=type(ref) is pr._ReadyPair and type(ref.prepared) is pp._PreparedPairV2
    scope=pr._hold_inventory(pr._AttachedInventory(ref,role)) if v2 else pr._hold_role(ref,role)
    with scope as inv:
        identity,record=_fence_snapshot(inv)
        marker=_barrier_snapshot(inv) if v2 else None
        barrier=({b'\x00':'CLEAN_CANDIDATE',b'\x01':'ACTIVE_OR_UNCONFIRMED'}.get(marker,'INVALID') if v2 else None)
        pending=record['pending_intent']
        key=None if pending is None else pending['key']
        def boundary():
            inv.validate()
            observed_id,observed=_fence_snapshot(inv)
            if (observed_id!=identity or not (lf._same(observed,record,binding=inv.binding) if v2 else observed==record)):
                raise BoundaryError('PERSISTENT_FENCE_CHANGED')
            if v2 and _barrier_snapshot(inv)!=marker:
                raise BoundaryError('PERSISTENT_CLOSE_BARRIER_UNCONFIRMED')
        body=None
        # CLEAN+1 and DIRTY/HOLD+0 are inconsistent, never certify history
        # from that boundary. Invalid markers are metadata-only observations.
        if v2 and (marker not in (b'\x00',b'\x01') or
                   (record['state']=='CLEAN')!=(marker==b'\x00')):
            outcome='UNKNOWN'
        elif v2 and role=='OPERATIONS':
            body=_ops_v2_observe(inv,record,boundary)
            outcome='APPLIED_HISTORY' if body is not None else ('NO_PENDING_METADATA' if record['state']=='CLEAN' else 'UNKNOWN')
        elif record['state']=='CLEAN':
            outcome='NO_PENDING_METADATA'
        elif pending is None:
            outcome='UNKNOWN'
        else:
            body=(_master_pending if role=='MASTER' else _ops_pending)(inv,pending)
            outcome='APPLIED_HISTORY' if body is not None else 'UNKNOWN'
        boundary()
        if inv._quarantine:
            raise BoundaryError('PERSISTENT_DIAGNOSTIC_UNCONFIRMED')
        return _Diagnosis(role,record['state'],key,outcome,
                          None if body is None else _digest(_canonical(body)),body,barrier=barrier)
