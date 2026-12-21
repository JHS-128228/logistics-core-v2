"""Managed isolated workflow entry and durable command reservations.

A trusted local test launcher retains a JSON receipt. It is not a credential or
an untrusted-input interface. The only attachable files have fixed names in
validated, previously created synthetic roots. Never use for operating DBs.
"""
from contextlib import contextmanager
from dataclasses import dataclass, fields
import json
import os
from pathlib import Path
import re
import time

from ._db_boundary import BoundaryError, OwnedRoot, _platform, _identity
from .account_gate import AccountGate
from .database import DbResult, DbState
from .identifiers import IdentifierKind, parse_identifier
from .operation_store import _canonical, _digest, _now
from .workflow_recovery import _attach_owned, _validate_history, _hold_confirmed_integrity, _COMMANDS, _LEASE
from .workflow_store import WorkflowStore, WorkflowReconciliation, _token

_SCOPE_DDL = "CREATE TABLE workflow_runtime_scope(singleton INTEGER PRIMARY KEY CHECK(singleton=1), receipt_sha256 TEXT NOT NULL) STRICT"

_DISPATCH_DDL = """CREATE TABLE workflow_dispatches(
    command_key TEXT PRIMARY KEY, account TEXT NOT NULL,
    plan_sha256 TEXT NOT NULL, reserved_at TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('RESERVED','NOT_APPLIED')),
    failure_code TEXT,
    CHECK((state='RESERVED' AND failure_code IS NULL) OR
          (state='NOT_APPLIED' AND failure_code IS NOT NULL))) STRICT"""



def _initialize_runtime_schema(sql, receipt_digest, *, order_mode):
    """One existing managed schema initializer, also used by DATA-04."""
    sql.execute(_SCOPE_DDL)
    sql.execute(_DISPATCH_DDL)
    from .workflow_artifacts import ARTIFACT_DDL
    for ddl in ARTIFACT_DDL: sql.execute(ddl)
    if order_mode:
        from .order_workflow import ORDER_DDL
        for ddl in ORDER_DDL: sql.execute(ddl)
    sql.execute('INSERT INTO workflow_runtime_scope VALUES(1,?)',(receipt_digest,))

def _root_receipt(root):
    root.validate()
    return {'name':root.path.name,
            'envelope':root._envelope.name if root._envelope else None,
            'chain':[list(i) for _,i in root._chain],
            'root_id':list(root._root_id),'marker_id':list(root._marker_id),
            'db_id':list(root._db_id),'marker':root._marker_value.decode('ascii'),
            'data_id':list(root._data_id) if getattr(root,'_data_id',None) is not None else None}


def _pair(value):
    if type(value) is not list or len(value)!=2 or any(type(i) is not int or i<0 for i in value) or value[1]==0:
        raise BoundaryError('INVALID_SCOPE_RECEIPT')
    return tuple(value)


def _root_from_receipt(ref, *, lock=False, artifacts=False):
    if type(ref) is not dict or set(ref)!={'name','envelope','chain','root_id','marker_id','db_id','marker','data_id'}:
        raise BoundaryError('INVALID_SCOPE_RECEIPT')
    name,env,marker=ref['name'],ref['envelope'],ref['marker']
    if (type(name) is not str or not re.fullmatch(r'logistics-core06-[a-z0-9_]{8}',name) or
            type(marker) is not str or not re.fullmatch(r'[0-9a-f]{32}',marker)):
        raise BoundaryError('INVALID_SCOPE_RECEIPT')
    root=object.__new__(OwnedRoot)
    root._win=_platform()
    if root._win:
        if env is not None:
            raise BoundaryError('INVALID_SCOPE_RECEIPT')
        root.parent=root._win.parent(); root._envelope=None
    else:
        if type(env) is not str or not re.fullmatch(r'logistics-core06-parent-[a-z0-9_]{8}',env):
            raise BoundaryError('INVALID_SCOPE_RECEIPT')
        root.parent=Path('/tmp')/env; root._envelope=root.parent
    root.path=root.parent/name
    root.marker=root.path/'owner.marker'
    root.db=root.path/('core07-account.lock' if lock else 'core06-test.sqlite3')
    root.manifest=None; root._manifest_id=None
    parents=(*reversed(root.parent.parents),root.parent)
    if type(ref['chain']) is not list or len(ref['chain'])!=len(parents):
        raise BoundaryError('INVALID_SCOPE_RECEIPT')
    root._chain=tuple((p,_pair(i)) for p,i in zip(parents,ref['chain']))
    root._root_id=_pair(ref['root_id']); root._marker_id=_pair(ref['marker_id']); root._db_id=_pair(ref['db_id'])
    root._marker_value=marker.encode('ascii')
    if artifacts:
        root._data_id=_pair(ref['data_id'])
    elif ref['data_id'] is not None:
        raise BoundaryError('INVALID_SCOPE_RECEIPT')
    root.validate()
    return root


def _account(args):
    value=args.get('account',args.get('execution',args.get('work')))
    return parse_identifier(value).account_code


def _validate_dispatches(sql, *, allow_unresolved):
    scope=sql.execute('SELECT singleton,receipt_sha256 FROM workflow_runtime_scope')[0]
    if len(scope)!=1 or scope[0][0]!=1 or not re.fullmatch(r'[0-9a-f]{64}',scope[0][1]):
        raise BoundaryError('RUNTIME_SCOPE_EVIDENCE_INVALID')
    rows=sql.execute('SELECT * FROM workflow_dispatches ORDER BY command_key')[0]
    entries={r[0]:r for r in rows}
    registry=sql.execute("SELECT step_key,work_code,plan_sha256 FROM operation_registry WHERE operation_kind='WORKFLOW_TRANSITION'")[0]
    found={r[0]:r for r in registry}
    for key,account,digest,stamp,state,reason in rows:
        try:
            _token(key,'CMD_')
            if (parse_identifier(account).kind is not IdentifierKind.ACCOUNT or not re.fullmatch(r'[0-9a-f]{64}',digest)
                    or not stamp or state not in ('RESERVED','NOT_APPLIED') or (state=='NOT_APPLIED')!=bool(reason)):
                raise ValueError
            if state=='NOT_APPLIED':
                evidence=json.loads(reason)
                if (set(evidence)!={'state','nonapply_confirmed','failure_stage','error','sqlite_code'} or
                    evidence['state']!='NOT_APPLIED' or evidence['nonapply_confirmed'] is not True or
                    evidence['failure_stage'] not in ('CONNECT','SETUP','BEGIN','WORK','COMMIT') or
                    (evidence['failure_stage']=='COMMIT' and evidence['error']!='COMMIT_NOT_APPLIED_VERIFIED') or
                    not isinstance(evidence['error'],str) or not evidence['error'] or
                    (evidence['sqlite_code'] is not None and type(evidence['sqlite_code']) is not int) or _canonical(evidence)!=reason):
                    raise ValueError
            if key in found:
                if state!='RESERVED' or parse_identifier(found[key][1]).account_code!=account or found[key][2]!=digest:
                    raise ValueError
            elif state=='RESERVED' and not allow_unresolved:
                raise BoundaryError('UNRESOLVED_DISPATCH')
        except (ValueError,TypeError,AttributeError) as exc:
            raise BoundaryError('DISPATCH_EVIDENCE_MISMATCH') from exc
    if set(found)-set(entries):
        raise BoundaryError('DISPATCH_EVIDENCE_MISSING')
    return [scope,rows]


@dataclass(frozen=True)
class RuntimeResult(DbResult):
    # A historical result is not a new write or permission for external I/O.
    existing: bool = False
    observation_only: bool = False
    reconciliation: WorkflowReconciliation | None = None


def _runtime_result(result,*,existing=False,observation_only=False,reconciliation=None):
    return RuntimeResult(**{f.name:getattr(result,f.name) for f in fields(DbResult)},
                         existing=existing,observation_only=observation_only,reconciliation=reconciliation)


def _inspect_dispatch(sql,key,account,digest,action_name,history):
    """Shared reservation/duplicate policy; caller validates history in this snapshot."""
    rows=sql.execute('SELECT account,plan_sha256,state FROM workflow_dispatches WHERE command_key=?',(key,))[0]
    historical=history()
    if rows:
        if rows[0][:2]!=(account,digest):
            raise BoundaryError('WORKFLOW_COMMAND_CONFLICT')
        if historical is not None:
            return ('EXISTING',historical[1])
        raise BoundaryError('DISPATCH_ALREADY_RESERVED' if rows[0][2]=='RESERVED' else 'DISPATCH_NOT_APPLIED_TERMINAL')
    if historical is not None:
        raise BoundaryError('DISPATCH_EVIDENCE_MISSING')
    pending=sql.execute("""SELECT d.command_key FROM workflow_dispatches d WHERE d.account=? AND d.state='RESERVED'
         AND NOT EXISTS(SELECT 1 FROM operation_registry o WHERE o.step_key=d.command_key AND o.operation_kind='WORKFLOW_TRANSITION')""",(account,))[0]
    if pending:
        raise BoundaryError('UNRESOLVED_DISPATCH')
    # A received response whose evidence is not yet settled cannot
    # be bypassed by a new work/finish command. Failure pause is
    # allowed; technical log failures never invalidate DB success.
    if action_name!='PAUSE' and sql.execute("""SELECT 1 FROM request_attempts a JOIN execution_attempts e ON e.execution=a.execution
            JOIN work_executions w ON w.work=e.work WHERE w.account=? AND a.state!='STORED'""",(account,))[0]:
        raise BoundaryError('UNRESOLVED_RAW_REFERENCE')
    return ('NEW',None)


class _ManagedStore(WorkflowStore):
    def _check(self,sql):
        if getattr(self,'_order_config',None) is not None:
            from .order_workflow import validate_schema
            try:
                binding=getattr(self,'_persistent_binding',None)
                if binding is None:
                    validate_schema(sql)
                else:
                    validate_schema(sql,binding=binding)
            except BoundaryError as exc:
                _hold_confirmed_integrity(self,str(exc))
                raise
        super()._check(sql)
        if sql.execute('SELECT receipt_sha256 FROM workflow_runtime_scope WHERE singleton=1')[0]!=[(self._receipt_digest,)]:
            self._integrity_hold=True
            raise BoundaryError('RUNTIME_RECEIPT_MISMATCH')

    def _ledger_owner(self):
        from ._persistent_schema import _MANAGED_OPS_BINDINGS
        ledger=getattr(self,'_ledger_command_guard',None)
        if ledger is None and type(getattr(self,'_persistent_binding',None)) not in _MANAGED_OPS_BINDINGS:
            return None
        from ._ledger_managed import _LedgerWorkOwner
        if type(ledger) is not _LedgerWorkOwner or ledger.store is not self:
            raise BoundaryError('DELTA_V2_MANAGED_OWNER_REQUIRED')
        return ledger

    def history(self,key):
        self._guard(); _token(key,'CMD_')
        ledger=self._ledger_owner()
        return super().history(key) if ledger is None else ledger.history(key)

    def _command(self,key,action_name,args,transition,*,verify_final=None,legacy_query=False):
        self._guard(); _token(key,'CMD_')
        ledger=self._ledger_owner()
        if ledger is not None:
            return ledger.execute(key,action_name,args,transition,verify_final=verify_final,**({'legacy_query':True} if legacy_query else {}))
        account=_account(args)
        guard=getattr(self,'_persistent_command_guard',None)
        if guard is not None:
            guard.validate(action_name,args)
        text=_canonical({'action':action_name,'args':args}); digest=_digest(text)
        with self._gate.hold(account):
            start=time.monotonic()
            def inspect(sql):
                _validate_history(self,sql)
                return _inspect_dispatch(sql,key,account,digest,action_name,lambda:self._historical(sql,key))
            check=self._db._run(inspect,read_only=True)
            if not check.ok:
                _hold_confirmed_integrity(self, check.error)
                if check.nonapply_confirmed and check.error in ('WORKFLOW_COMMAND_CONFLICT','DISPATCH_NOT_APPLIED_TERMINAL','UNRESOLVED_RAW_REFERENCE'):
                    return check
                # Read-only success/close failure is not business application.
                return DbResult(DbState.UNKNOWN,error=check.error or 'DISPATCH_CHECK_FAILED',
                                cleanup_errors=check.cleanup_errors,rollback_error=check.rollback_error)
            if check.value[0]=='EXISTING':
                return RuntimeResult(DbState.APPLIED,check.value[1],existing=True,observation_only=True)
            if action_name!='PAUSE':
                # Previously stored raw files must still match the registered
                # evidence before a new business transition; a log defect is
                # deliberately not a reason to repeat a completed DB action.
                try:
                    self._artifacts.verify_account_raw(account)
                except BoundaryError as exc:
                    return DbResult(DbState.UNKNOWN,error=str(exc))
            if time.monotonic()-start>=60:
                return DbResult(DbState.NOT_APPLIED,error='DISPATCH_DEADLINE')
            def reserve(sql):
                self._check(sql)
                sql.execute("INSERT INTO workflow_dispatches VALUES(?,?,?,?,'RESERVED',NULL)",(key,account,digest,_now()))
            guard=getattr(self,'_persistent_command_guard',None)
            if guard is not None:
                guard.before(key,action_name,account,text)
            registered=self._db._run(reserve)
            if not registered.ok:
                return DbResult(DbState.UNKNOWN,error=registered.error or 'DISPATCH_RESERVATION_UNCERTAIN',
                                cleanup_errors=registered.cleanup_errors,rollback_error=registered.rollback_error)
            # Durable one-shot reservation precedes any workflow write. No
            # restart or new execution number grants another automatic try.
            if time.monotonic()-start>=60:
                return DbResult(DbState.UNKNOWN,error='DISPATCH_DEADLINE_RESERVED')
            result=super()._command(key,action_name,args,transition,verify_final=verify_final)
            observation=None
            if (result.state is DbState.UNKNOWN and self._pending_command is not None
                    and time.monotonic()-start<60):
                # Existing same-owner, single-use COMMIT observation. No
                # second application, no reset of the reserved command.
                observation=self.reconcile_command(key)
                if observation.state is DbState.APPLIED:
                    return RuntimeResult(DbState.APPLIED,observation.value,observation_only=True,reconciliation=observation)
                if observation.state is DbState.NOT_APPLIED:
                    result=DbResult(DbState.NOT_APPLIED,failure_stage='COMMIT',error='COMMIT_NOT_APPLIED_VERIFIED',nonapply_confirmed=True)
                else:
                    return _runtime_result(result,reconciliation=observation)
            if (result.state is DbState.NOT_APPLIED and result.nonapply_confirmed and
                    not self.cleanup_blocked and time.monotonic()-start<60):
                # Only positively rolled-back/pre-BEGIN failures may terminate
                # a reservation. No retry of its key, no inferred non-apply.
                def terminal(sql):
                    self._check(sql)
                    if self._historical(sql,key) is not None:
                        raise BoundaryError('DISPATCH_EVIDENCE_MISMATCH')
                    if sql.execute("UPDATE workflow_dispatches SET state='NOT_APPLIED',failure_code=? WHERE command_key=? AND state='RESERVED'",
                                   (_canonical({'state':'NOT_APPLIED','nonapply_confirmed':True,
                                     'failure_stage':result.failure_stage,'error':result.error,
                                     'sqlite_code':result.sqlite_code}),key))[1]!=1:
                        raise BoundaryError('DISPATCH_EVIDENCE_MISMATCH')
                marked=self._db._run(terminal)
                if not marked.ok:
                    self._integrity_hold=True
                    from dataclasses import replace
                    result=replace(result,error='DISPATCH_TERMINATION_UNCERTAIN',
                                   cleanup_errors=result.cleanup_errors+marked.cleanup_errors)
            return _runtime_result(result,reconciliation=observation)


class WorkflowRuntime:
    """One app owner of a synthetic scope. Account gates protect commands.

    The receipt must remain in trusted local storage. No automatic root search,
    pickle deserialization, real path attachment or replay of unknown intent.
    """
    def __init__(self):
        raise TypeError('USE_CREATE_OR_OPEN')

    @classmethod
    @contextmanager
    def create(cls, accounts=('NV01','CP01'), *, order_config=None):
        accounts=tuple(accounts)
        if not accounts or len(accounts)!=len(set(accounts)) or any(
                parse_identifier(a).kind is not IdentifierKind.ACCOUNT or a==_LEASE for a in accounts):
            raise ValueError('INVALID_ACCOUNTS')
        if order_config is not None:
            from .order_workflow import OrderConfig
            from .product_master import ProductMasterRepository
            if type(order_config) is not OrderConfig or type(order_config.repository) is not ProductMasterRepository or any(parse_identifier(a).prefix!='NV' for a in accounts):
                raise ValueError('SYNTHETIC_ORDER_CONFIG_REQUIRED')
        store=WorkflowStore(); init=store.initialize()
        if not init.ok:
            raise BoundaryError(init.error or 'WORKFLOW_INIT_FAILED')
        gate=AccountGate((_LEASE,*accounts))
        artifacts=OwnedRoot(lock_file=True)
        (artifacts.path/'data').mkdir(mode=0o700)
        artifacts._data_id=_identity(artifacts._check(artifacts.path/'data',True,private=True))
        receipt={'version':2 if order_config is not None else 1,'identity':store._identity,'database':_root_receipt(store._db._root),
                 'artifacts':_root_receipt(artifacts),
                 'locks':{a:_root_receipt(root) for a,root in gate._roots.items()}}
        created=store._db._run(lambda sql: _initialize_runtime_schema(
            sql, _digest(_canonical(receipt)), order_mode=order_config is not None))
        if not created.ok:
            raise BoundaryError(created.error or 'DISPATCH_INIT_FAILED')
        with cls._open(receipt,order_config=order_config) as runtime:
            yield runtime

    @classmethod
    def open(cls, receipt):
        return cls._open(receipt)

    @classmethod
    @contextmanager
    def _open(cls, receipt, *, order_config=None):
        if (type(receipt) is not dict or set(receipt)!={'version','identity','database','locks','artifacts'} or
                type(receipt['version']) is not int or receipt['version']!=(2 if order_config is not None else 1) or
                type(receipt['identity']) is not str or not re.fullmatch(r'[a-f0-9]{32}',receipt['identity']) or
                type(receipt['locks']) is not dict or _LEASE not in receipt['locks'] or len(receipt['locks'])<2):
            raise BoundaryError('INVALID_SCOPE_RECEIPT')
        gate=object.__new__(AccountGate); gate._owner=os.getpid(); gate._local_init()
        gate._roots={}
        for account,ref in receipt['locks'].items():
            if parse_identifier(account).kind is not IdentifierKind.ACCOUNT:
                raise BoundaryError('INVALID_SCOPE_RECEIPT')
            gate._roots[account]=_root_from_receipt(ref,lock=True)
        root=_root_from_receipt(receipt['database'])
        artifacts=_root_from_receipt(receipt['artifacts'],lock=True,artifacts=True)
        if len({r.path for r in (*gate._roots.values(),root,artifacts)})!=len(gate._roots)+2:
            raise BoundaryError('INVALID_SCOPE_RECEIPT')
        obj=object.__new__(cls); obj._receipt=json.loads(json.dumps(receipt)); obj._closed=False
        obj._cleaned=False; obj._gate=gate; obj._owner_pid=os.getpid(); obj._quarantine=False
        try:
            with gate.hold(_LEASE,_retain_on=obj._lease_must_remain):
                ref={k:v for k,v in vars(root).items() if k!='_win'}
                store=_attach_owned(ref,receipt['identity'],store_type=_ManagedStore); store._gate=gate
                store._receipt_digest=_digest(_canonical(receipt))
                store._order_config=order_config
                obj._store=store
                from .workflow_artifacts import WorkflowArtifacts
                obj._artifacts=WorkflowArtifacts(obj,artifacts)
                store._artifacts=obj._artifacts
                def validate(sql):
                    from .order_workflow import schema_present
                    if schema_present(sql)!=(order_config is not None):
                        raise BoundaryError('ORDER_REOPEN_UNSUPPORTED')
                    _validate_history(store,sql)
                    if any(a not in gate._roots or a==_LEASE for a, in sql.execute('SELECT DISTINCT account FROM workflow_dispatches')[0]):
                        raise BoundaryError('DISPATCH_ACCOUNT_UNREGISTERED')
                check=store._db._run(validate,read_only=True)
                if not check.ok:
                    raise BoundaryError(check.error or 'RESTART_HISTORY_BLOCKED')
                yield obj
        finally:
            obj._closed=True
        if obj._cleaned:
            gate.cleanup()

    def _eligible_closed_commit(self):
        store=self._store; db=store._db; last=db.last_result
        return (not db._busy and not store._integrity_hold and last is not None and
                last.state is DbState.UNKNOWN and last.failure_stage=='COMMIT' and
                not last.cleanup_errors and not last.rollback_error)

    def _lease_must_remain(self):
        store=getattr(self,'_store',None)
        if self._quarantine or self._gate._blocked:
            return True
        if store is None or self._cleaned:
            return False
        db=store._db
        return (db._busy or
                bool(db.last_result and db.last_result.cleanup_errors) or
                (db.cleanup_blocked and not self._eligible_closed_commit()))

    @property
    def receipt(self):
        return json.loads(json.dumps(self._receipt))

    @property
    def path(self):
        return self._store.path

    def _check(self):
        if self._closed or self._cleaned or self._owner_pid!=os.getpid():
            raise BoundaryError('RUNTIME_CLOSED')
        if self._quarantine:
            raise BoundaryError('RUNTIME_RESOURCE_CLOSE_UNCONFIRMED')
        import threading
        if self._store._db._thread!=threading.get_ident():
            raise BoundaryError('RUNTIME_OWNER_REQUIRED')

    def execute(self,name,*args,**kwargs):
        self._check()
        if name not in _COMMANDS:
            raise ValueError('INVALID_RUNTIME_COMMAND')
        if getattr(self._store,'_order_config',None) is not None and name in ('begin_rollover','finish_rollover'):
            raise BoundaryError('ORDER_ROLLOVER_UNSUPPORTED')
        result=getattr(self._store,name)(*args,**kwargs)
        return result if isinstance(result,RuntimeResult) else _runtime_result(result)

    def history(self,key):
        self._check(); _token(key,'CMD_')
        # A fresh read-only connection does not grant permission to write.
        store=self._store
        if store._ledger_owner() is not None:
            result=store.history(key)
            if result.ok and result.value is None:
                return RuntimeResult(DbState.UNKNOWN,error='COMMAND_EVIDENCE_NOT_FOUND',observation_only=True)
            return _runtime_result(result,existing=result.ok,observation_only=True)
        if store._db.cleanup_blocked or store._integrity_hold:
            if not self._eligible_closed_commit():
                raise BoundaryError('RUNTIME_REOPEN_REQUIRED')
            # The original DB remains blocked. Only read from a separately
            # closed, validated connection while the owner lease is retained.
            ref={k:v for k,v in vars(store._db._root).items() if k!='_win'}
            store=_attach_owned(ref,store._identity,store_type=_ManagedStore)
            store._receipt_digest=self._store._receipt_digest
        def observe(sql):
            _validate_history(store,sql)
            found=store._historical(sql,key)
            return None if found is None else found[1]
        try:
            result=store._db._run(observe,read_only=True)
        finally:
            if store is not self._store:
                if store._integrity_hold:
                    self._store._integrity_hold=True
                if store._db.cleanup_blocked:
                    self._quarantine=True
        if result.ok and result.value is None:
            return RuntimeResult(DbState.UNKNOWN,error='COMMAND_EVIDENCE_NOT_FOUND',observation_only=True)
        return _runtime_result(result,existing=result.ok and result.value is not None,observation_only=True)

    def order_view(self,account):
        self._check(); self._store._guard()
        if getattr(self._store,'_order_config',None) is None:
            raise BoundaryError('ORDER_CONFIG_REQUIRED')
        ledger=self._store._ledger_owner()
        if ledger is not None:
            return ledger.order_view(account)
        from .order_workflow import projection
        with self._gate.hold(account):
            def read(sql):
                _validate_history(self._store,sql)
                return projection(sql,account)
            return self._store._db._run(read,read_only=True)

    def rollover_view(self,account):
        self._check()
        with self._gate.hold(account):
            validated=self._store._db._run(lambda sql:_validate_history(self._store,sql),read_only=True)
            if not validated.ok:return validated
            return self._store.rollover_view(account)

    def reserve_attempt(self,execution,request_key,attempt_key,*,provenance=None):
        self._check()
        return self._artifacts.reserve_attempt(execution,request_key,attempt_key,provenance=provenance)

    def save_raw(self,attempt,received_at,body,disposition,*,purpose):
        self._check()
        return self._artifacts.save_raw(attempt,received_at,body,disposition,purpose=purpose)

    def recover_raw(self,attempt):
        self._check()
        return self._artifacts.recover_raw(attempt)

    def recover_log(self,execution,event_key):
        self._check()
        return self._artifacts.recover_log(execution,event_key)

    def log(self,execution,event_key,method,*args,**kwargs):
        self._check()
        from .event_log import LogError
        try:
            return self._artifacts.log(execution,event_key,method,*args,**kwargs)
        except LogError as exc:
            if exc.code=='LOG_CLOSE_UNCERTAIN':self._quarantine=True
            raise

    def backup(self):
        self._check()
        if getattr(self._store,'_order_config',None) is not None:
            raise BoundaryError('ORDER_BACKUP_UNSUPPORTED')
        from .backup import _create_snapshot
        self._store._guard()
        if self._store.cleanup_blocked:
            raise BoundaryError('BACKUP_SOURCE_BLOCKED')
        try:
            self._artifacts.cleanup_plan()  # verification only, no deletion
            return _create_snapshot(self._store._db,(self._store._identity,1))
        except BoundaryError as exc:
            _hold_confirmed_integrity(self._store, str(exc))
            raise

    def cleanup(self):
        self._check()
        result=self._store._db._run(lambda sql: _validate_dispatches(sql,allow_unresolved=False),read_only=True)
        if not result.ok:
            _hold_confirmed_integrity(self._store, result.error)
            raise BoundaryError(result.error or 'RUNTIME_CLEANUP_BLOCKED')
        plan=self._artifacts.cleanup_plan()
        self._store.cleanup()
        self._artifacts.cleanup(plan)
        self._cleaned=True
