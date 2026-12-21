"""Full-only cross-DB and file observation inside an existing V2 SQL snapshot.

Private evidence component: no owner advancement, terminal, or write permission.
The enclosing owner must retain the verified prior file/directory evidence and
check the original fence, deadline and close result before advancing authority.
"""
from dataclasses import dataclass
import hashlib
import time
import threading
from types import SimpleNamespace

from . import _persistent_runtime as pr, _persistent_pair as pp, _persistent_fence as pf
from . import _ledger_v2 as fmt
from ._persistent_history import _verify_master_history, _history_config
from ._persistent_schema import _MANAGED_OPS_BINDINGS
from ._db_boundary import BoundaryError
from .database import _Sql
from .workflow_artifacts import WorkflowArtifacts


def _require(ok):
    if not ok:
        raise BoundaryError('DELTA_V2_CROSS_EVIDENCE_MISMATCH')


@dataclass(frozen=True)
class _ArtifactEvidence:
    files: tuple
    directories: tuple
    digest: str


class _LiveArtifactRoot(pr._ArtifactRoot):
    def __init__(self, context):
        super().__init__(context.inventory)
        self._context = context

    def validate(self):
        self._context.check()


class _SnapshotArtifacts(WorkflowArtifacts):
    """Reuse the existing strict artifact verifier without a second DB snapshot."""
    def __init__(self, inv, sql, context=None):
        super().__init__(SimpleNamespace(_quarantine=False),
                         pr._ArtifactRoot(inv) if context is None else _LiveArtifactRoot(context))
        self._sql = sql

    def _run(self, action, *, write=False):
        _require(not write and self._sql._conn.in_transaction)
        return action(self._sql)


def _artifact_evidence(inv, sql, context=None, *, prefile=None, include_pending=False):
    reader = _SnapshotArtifacts(inv, sql, context)
    def plan():
        if prefile is None:
            _require(not include_pending)
            return reader.cleanup_plan()
        # Only the exact pre-file row in the independent expected map may be
        # unresolved. All existing STORED references and directory identities
        # remain subject to the original verifier. No pending file is allowed.
        from ._ledger_mutation import _inventory
        from ._ledger_fence import _artifact_prefile_row
        from .workflow_artifacts import validate_artifact_refs
        record,stage,expected_rows=prefile
        _require(_inventory(sql,inv.binding)==expected_rows)
        name,row=_artifact_prefile_row(record,inv.binding,stage,expected_rows)
        raw,logs=validate_artifact_refs(sql,allow_unresolved=True)
        target=raw if name=='request_attempts' else logs
        _require(row in target)
        if not include_pending:
            target.remove(row)
        else:
            _require(stage in ('RAW_PENDING','LOG_PENDING'))
        return reader._inventory_plan(reader._verify_refs(raw,logs))
    try:
        files, dirs = plan()
        rows = []
        for path, identity in sorted(files.items(), key=lambda item: item[0].relative_to(reader.root.path).as_posix().encode('utf-8')):
            ref = path.relative_to(reader.root.path).as_posix()
            body, actual = reader._read(ref)
            _require(actual == identity)
            rows.append((ref, tuple(identity), hashlib.sha256(body).hexdigest(), len(body)))
        # Reuse the strict content/ref check again after reading the exact bytes.
        # No filesystem inventory or directory identity may change in the scan.
        _require(plan() == (files, dirs))
        directory_rows = tuple(sorted((p.relative_to(reader.root.path).as_posix(), tuple(i)) for p, i in dirs.items()))
        value = [[ref, list(identity), digest, size] for ref, identity, digest, size in rows]
        return _ArtifactEvidence(tuple(rows), directory_rows, fmt._hash(['OPS_ARTIFACT_V2', value]))
    finally:
        if reader.runtime._quarantine:
            inv._quarantine = True


@dataclass(frozen=True,eq=False)
class _DiagnosticRead:
    inventory: object
    sql: object
    binding: object
    fd: int
    thread: object


def _cross_valid(inv,sql,call):
    from ._ledger_publication import _call_valid
    f=getattr(inv,'_live_fence',None)
    if type(call) is _DiagnosticRead:
        return (f is None and call.inventory is inv and call.sql is sql and call.binding is inv.binding and
                call.fd==inv.fd and call.thread is threading.current_thread() and sql._conn.in_transaction and
                sql.execute('PRAGMA query_only')[0]==[(1,)])
    if f is not None: return _call_valid(f,call)
    # Isolated profile1 component tests can observe the original bounded fixture.
    return inv.binding.input_limit_version==1 and type(call) in (float,int) and time.monotonic()<call


def _cross_evidence(inv, sql, *, expected_artifact, deadline, prior_artifacts=None, prefile=None, include_pending=False, rollover=None):
    """Observe MASTER and artifacts in the *same* caller-owned ops transaction.

    The artifact digest is an independent expected value (fence/P), never a
    digest derived from this observation. Directory comparison is additionally
    mandatory when the owner supplies a prior verified observation. This helper
    does not certify P provenance or the post-close fence/commit outcome.
    """
    _require(type(inv) is pr._AttachedInventory and inv.role == 'OPERATIONS' and
             type(inv.binding) in _MANAGED_OPS_BINDINGS and type(sql) is _Sql and
             sql._conn.in_transaction and _cross_valid(inv,sql,deadline))
    return _cross_snapshot(inv, sql, expected_artifact=expected_artifact, deadline=deadline,
                           prior_artifacts=prior_artifacts, prefile=prefile, include_pending=include_pending, rollover=rollover)


def _cross_live_evidence(context, *, expected_artifact, prior_artifacts, prefile=None):
    """Full cross-check after final mutation, through the exact live witness."""
    from ._ledger_publication import _LivePublication
    _require(type(context) is _LivePublication and context.active and not context.attempted
             and not context.witness._sealed and context.fence._context is context)
    return _cross_snapshot(context.inventory, context.witness, expected_artifact=expected_artifact,
                           deadline=context.deadline, prior_artifacts=prior_artifacts, context=context, prefile=prefile)


def _cross_snapshot(inv, sql, *, expected_artifact, deadline, prior_artifacts, context=None, prefile=None, include_pending=False, rollover=None):
    check = inv.validate if context is None else context.check
    check()
    # Tie the snapshot to the exact V2 binding and receipt (including scope).
    from ._persistent_schema import _verify_ops_v2_binding
    _verify_ops_v2_binding(sql, inv.binding)
    _require(sql.execute('SELECT receipt_sha256 FROM workflow_runtime_scope WHERE singleton=1')[0] == [(inv.binding.descriptor_sha256,)])
    # Existing nonblocking role lease, in the approved OPERATIONS -> MASTER order.
    with pr._hold_inventory(pr._AttachedInventory(inv.ref, 'MASTER')) as master_inv:
        owner = pr._attach_master(master_inv)
        fence = pf._Fence(master_inv, master_inv.binding)
        evidence = pp._good(owner._db._run(lambda master_sql: _verify_master_history(
            sql, _history_config(inv.descriptor), owner, master_sql,
            ops_binding=inv.binding, accounts=tuple(inv.descriptor['accounts']),rollover=rollover), read_only=True))
        fence.confirm_clean(pr._evidence(evidence.digest, evidence.revision))
        artifacts = _artifact_evidence(inv, sql, context, prefile=prefile, include_pending=include_pending)
        _require(artifacts.digest == expected_artifact and
                 (prior_artifacts is None or type(prior_artifacts) is _ArtifactEvidence and artifacts == prior_artifacts))
        fence.check(); master_inv.validate()
    check()
    _require(_cross_valid(inv,sql,deadline) and not inv._quarantine)
    return artifacts
