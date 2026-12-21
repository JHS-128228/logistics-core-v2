"""DATA-04 D2 private pair initialization, before READY.

Fixed fresh private synthetic scratch only. Reuse existing SQL executor and both business
schema initializers. This increment does not permit authority OPEN, business
commands, repair, deletion, or READY publication. A prepared pair remains
INITIALIZING even if all current initialization checks pass.
"""
from dataclasses import dataclass, asdict
import hashlib
import os
from pathlib import Path
import uuid

from . import _persistent_boundary as pb
from ._db_boundary import BoundaryError
from .database import DisposableDatabase
from .identifiers import IdentifierKind, parse_identifier
from .product_master import SyntheticProductMaster, _full_authority, _empty_authority, _int
from .workflow_store import WorkflowStore
from .workflow_runtime import _initialize_runtime_schema
from .order_resolution import PlanningLimits, _validate_limit_contract
from .backup import _snapshot
from ._persistent_schema import _Binding, _ops_binding, _install_binding

_MASTER = 'ProductMaster.db'
_OPS = 'LogisticsOperations.db'
_DESCRIPTOR = 'descriptor.json'
_DESCRIPTOR_STAGE = '.descriptor.stage'
_MASTER_LOCK = 'master.lock'
_OPS_LOCK = 'operations.lock'
_ARTIFACTS = 'artifacts'
_ARTIFACT_LOCK = 'artifact.lock'
_DATA = 'data'


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _account_name(account):
    return 'account-' + account + '.lock'


def _validate_config(accounts, contract_id, limits, *, input_limit_version=1, operations_schema_version=4):
    if (type(accounts) is not tuple or not 1 <= len(accounts) <= 64 or
            any(type(a) is not str or len(a)>128 or
                parse_identifier(a).kind is not IdentifierKind.ACCOUNT or
                parse_identifier(a).prefix not in (('CP','NV') if operations_schema_version in (6,7) else ('NV',)) for a in accounts) or
            len(set(accounts)) != len(accounts)):
        raise ValueError('INVALID_PERSISTENT_ACCOUNTS')
    _int(contract_id)
    _validate_limit_contract(limits,input_limit_version)
    return tuple(sorted(accounts))


class _Inventory:
    """Fixed entry identities under the original bootstrap lease.

    Only initialization uses this adapter. There is no arbitrary path input or
    deletion contract. Both DBs must have no sidecars at every connection
    boundary; an interrupted publication/SQLite journal is preserved.
    """
    def __init__(self, lease):
        self.lease=lease
        self.path=lease._ref.path
        self.files={pb._LOCK:lease._ref.lock_id,
                    pb._INITIAL:pb._check(self.path/pb._INITIAL,False,private=True)}
        self.dirs={}

    def validate(self):
        self.lease._check()
        expected=set(self.files)|set(self.dirs)
        actual={p.name for p in self.path.iterdir()}
        if any(name+'-journal' in actual for name in (_MASTER,_OPS)):
            raise BoundaryError('PERSISTENT_RECOVERY_REQUIRED')
        if actual!=expected:
            raise BoundaryError('PERSISTENT_PAIR_UNEXPECTED_ENTRY')
        if pb._read_file(self.path/pb._INITIAL)!=self.lease._ref._initial_record():
            raise BoundaryError('PERSISTENT_BOOTSTRAP_BINDING_MISMATCH')
        for name, identity in self.files.items():
            if pb._check(self.path/name,False,private=True)!=identity:
                raise BoundaryError('PERSISTENT_PAIR_FILE_CHANGED')
        for name, identity in self.dirs.items():
            if pb._check(self.path/name,True,private=True)!=identity:
                raise BoundaryError('PERSISTENT_PAIR_DIRECTORY_CHANGED')
        if _ARTIFACTS in self.dirs:
            base=self.path/_ARTIFACTS
            if {p.name for p in base.iterdir()}!={_DATA,_ARTIFACT_LOCK}:
                raise BoundaryError('PERSISTENT_ARTIFACT_INIT_CHANGED')
            if (pb._check(base/_DATA,True,private=True)!=self.data_id or
                    pb._check(base/_ARTIFACT_LOCK,False,private=True)!=self.artifact_lock_id or
                    any((base/_DATA).iterdir())):
                raise BoundaryError('PERSISTENT_ARTIFACT_INIT_CHANGED')
        self.lease._check()

    def add_file(self,name,raw):
        self.validate()
        if name in self.files or name in self.dirs:
            raise BoundaryError('PERSISTENT_PAIR_ALREADY_CREATED')
        self.files[name]=pb._new_file(self.path/name,raw)
        pb._fsync_dir(self.path,self.lease._ref.root_id)
        self.validate()

    def add_artifacts(self):
        self.validate()
        base=self.path/_ARTIFACTS
        base.mkdir(mode=0o700)
        self.dirs[_ARTIFACTS]=pb._check(base,True,private=True)
        (base/_DATA).mkdir(mode=0o700)
        self.data_id=pb._check(base/_DATA,True,private=True)
        self.artifact_lock_id=pb._new_file(base/_ARTIFACT_LOCK,b'\x00')
        pb._fsync_dir(base,self.dirs[_ARTIFACTS]); pb._fsync_dir(self.path,self.lease._ref.root_id)
        self.validate()

    def publish_descriptor(self,value):
        self.validate()
        raw=pb._canonical(value)
        stage=self.path/_DESCRIPTOR_STAGE
        stage_id=pb._new_file(stage,raw)
        self.lease._check()
        if pb._check(stage,False,private=True)!=stage_id:
            raise BoundaryError('PERSISTENT_STAGE_CHANGED')
        pb._move_stage(stage,self.path/_DESCRIPTOR,stage_id)
        pb._fsync_dir(self.path,self.lease._ref.root_id)
        self.files[_DESCRIPTOR]=stage_id
        self.validate()
        if pb._read_file(self.path/_DESCRIPTOR)!=value:
            raise BoundaryError('PERSISTENT_DESCRIPTOR_CHANGED')
        return _digest(raw)


class _PairFile:
    """Private file adapter for the *existing* DisposableDatabase executor."""
    _persistent_file=True
    def __init__(self, inventory, name):
        if name not in (_MASTER,_OPS) or name not in inventory.files:
            raise BoundaryError('PERSISTENT_FILE_NOT_REGISTERED')
        self.inventory=inventory
        self.db=inventory.path/name
        self._db_id=inventory.files[name]

    def validate(self):
        self.inventory.validate()
        if pb._check(self.db,False,private=True)!=self._db_id:
            raise BoundaryError('PERSISTENT_DB_CHANGED')

    def quarantine(self):
        self.inventory._quarantine=True

    def cleanup(self):
        raise BoundaryError('PERSISTENT_CLEANUP_FORBIDDEN')


def _database(inventory,name):
    root=_PairFile(inventory,name)
    root.validate()
    db=object.__new__(DisposableDatabase)
    db._root=root; db._local_init()
    return db


def _master(inventory, identity, *, ready):
    owner=object.__new__(SyntheticProductMaster)
    owner._db=_database(inventory,_MASTER)
    owner._identity=identity
    owner._init_attempted=owner._ready=ready
    owner._integrity_hold=False; owner._pending=None
    return owner


def _operations(inventory,identity):
    owner=object.__new__(WorkflowStore)
    owner._db=_database(inventory,_OPS)
    owner._identity=identity
    owner._ready=owner._init_attempted=False
    owner._integrity_hold=False; owner._pending_command=None
    return owner


def _good(result):
    if not result.ok:
        raise BoundaryError(result.error or 'PERSISTENT_INIT_TRANSACTION_UNCONFIRMED')
    return result.value


@dataclass(frozen=True, slots=True)
class _PreparedPair:
    """Trusted internal receipt; never a READY descriptor or opening capability."""
    bootstrap: pb._BootstrapRef
    descriptor_sha256: str
    master_digest: str
    operations_digest: str


@dataclass(frozen=True, slots=True)
class _PreparedPairV2:
    """Exact trusted creation receipt for an explicitly selected V2 format."""
    bootstrap: pb._BootstrapRef
    descriptor_sha256: str
    master_digest: str
    operations_digest: str
    descriptor_version: int
    operations_schema_version: int
    operations_digest_format: str
    initial_artifact_sha256: str

    def __post_init__(self):
        from ._ledger_fence import _EMPTY_ARTIFACT
        from ._persistent_fence import _valid_digest
        if (type(self.bootstrap) is not pb._BootstrapRef or
                type(self.descriptor_version) is not int or self.descriptor_version!=2 or
                type(self.operations_schema_version) is not int or self.operations_schema_version not in (4,5,6,7) or
                type(self.operations_digest_format) is not str or self.operations_digest_format!='OPS_DELTA_V2' or
                type(self.initial_artifact_sha256) is not str or self.initial_artifact_sha256!=_EMPTY_ARTIFACT or
                not all(_valid_digest(v) for v in (self.descriptor_sha256,self.master_digest,self.operations_digest))):
            raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')


def _descriptor(inventory,accounts,contract_id,limits,master_identity,ops_identity,*,input_limit_version=1):
    ref=inventory.lease._ref
    return dict(descriptor_version=1,mode=pb._MODE,pair_id=ref.pair_id,
                creation_intent=ref.creation_intent,lifecycle_version=1,input_limit_version=input_limit_version,
                root_id=list(ref.root_id),parent_ids=[list(i) for i in ref.parent_ids],
                files={k:list(v) for k,v in sorted(inventory.files.items())},
                artifacts=dict(name=_ARTIFACTS,root_id=list(inventory.dirs[_ARTIFACTS]),
                               data_id=list(inventory.data_id),lock_id=list(inventory.artifact_lock_id)),
                master=dict(name=_MASTER,identity=master_identity,generation=1,kind='SYNTHETIC_PERSISTENT_MASTER',business_schema_version=3),
                operations=dict(name=_OPS,identity=ops_identity,generation=1,kind='SYNTHETIC_PERSISTENT_ORDER',business_schema_version=2),
                accounts=list(accounts),contract_id=contract_id,limits=asdict(limits))


def _bindings(descriptor,digest):
    return tuple(_Binding(role,descriptor['pair_id'],digest,descriptor[key]['identity'],descriptor[key]['business_schema_version'])
                 for role,key in (('MASTER','master'),('OPERATIONS','operations')))


def _initialize_pair(accounts, *, contract_id, limits, _finish, _schema=2,input_limit_version=1,_allow_schema7=False):
    """One private creation path. The finish step executes under the original lease."""
    if not callable(_finish) or type(_schema) is not int or _schema not in (2,4,5,6,7) or (_schema==7 and _allow_schema7 is not True):
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    if (_schema in (5,6,7) and input_limit_version!=2) or (input_limit_version==2 and _schema not in (4,5,6,7)):
        raise ValueError('INVALID_PERSISTENT_LIMITS')
    accounts=_validate_config(accounts,contract_id,limits,input_limit_version=input_limit_version,operations_schema_version=_schema)
    ref=pb._create_bootstrap()
    try:
        with pb._hold_bootstrap(ref) as lease:
            lease._inspect()
            inv=_Inventory(lease)
            inv.add_file(_MASTER,b'')
            master=_master(inv,uuid.uuid4().hex,ready=False)
            _good(master.initialize())
            inv.add_file(_OPS,b'')
            ops=_operations(inv,uuid.uuid4().hex)
            if _schema==2:
                _good(ops.initialize())
            for name in (_MASTER_LOCK,_OPS_LOCK,*map(_account_name,accounts)):
                inv.add_file(name,b'\x00')
            inv.add_artifacts()
            descriptor=_descriptor(inv,accounts,contract_id,limits,master._identity,ops._identity,input_limit_version=input_limit_version)
            if _schema in (4,5,6,7):
                descriptor['descriptor_version']=2
                descriptor['master']['digest_format']='MASTER_SCHEMA3_V1'
                descriptor['operations'].update(business_schema_version=_schema,digest_format='OPS_DELTA_V2')
            digest=_digest(pb._canonical(descriptor))
            if _schema in (4,5,6,7):
                mb=_Binding('MASTER',ref.pair_id,digest,master._identity,3,input_limit_version)
                ob=_ops_binding(ref.pair_id,digest,ops._identity,descriptor['input_limit_version'],_schema)
            else:
                mb,ob=_bindings(descriptor,digest)
            # Bind each DB in its own existing transaction. A crash after the
            # first DB is not an atomic pair success; READY remains absent.
            _good(master._db._run(lambda sql:_install_binding(sql,mb)))
            if _schema in (4,5,6,7):
                from . import _ledger_v2 as fmt, _ledger_replay as replay
                from ._ledger_fence import _EMPTY_ARTIFACT
                # Expected empty rows are specified by the approved schema,
                # not learned from the just-written SQL database.
                expected_ops=fmt._empty_snapshot(ob)
                expected_master=_empty_authority(mb)
                _good(ops._db._run(lambda sql:fmt._initialize_empty(sql,ob)))
            else:
                def bind_ops(sql):
                    _initialize_runtime_schema(sql,digest,order_mode=True)
                    _install_binding(sql,ob)
                _good(ops._db._run(bind_ops))
            ma=_good(master._db._run(lambda sql:_full_authority(master,sql,binding=mb),read_only=True))
            if _schema in (4,5,6,7):
                oa,_=_good(ops._db._run(lambda sql:replay._full_replay(sql,ob,accounts,
                             allow_unresolved_workflow=False,allow_unresolved_refs=False),read_only=True))
                if ma!=expected_master or oa!=expected_ops:
                    raise BoundaryError('PERSISTENT_EMPTY_AUTHORITY_MISMATCH')
            else:
                oa=_good(ops._db._run(lambda sql:_snapshot(sql,persistent_binding=ob,
                             allow_unresolved_workflow=False,allow_unresolved_refs=False),read_only=True))
            # 3 base + 7 workflow + scope/dispatch + raw/log + 7 order + binding.
            expected_counts=(0,)*10+(1,0,0,0)+(0,)*7+(1,)
            if ma.revision!=0 or oa[:2]!=(ops._identity,1) or oa[3]!=expected_counts:
                raise BoundaryError('PERSISTENT_EMPTY_AUTHORITY_MISMATCH')
            if inv.publish_descriptor(descriptor)!=digest:
                raise BoundaryError('PERSISTENT_DESCRIPTOR_CHANGED')
            prepared=(_PreparedPairV2(ref,digest,expected_master.digest,expected_ops[2],2,_schema,
                       'OPS_DELTA_V2',_EMPTY_ARTIFACT) if _schema in (4,5,6,7) else
                      _PreparedPair(ref,digest,ma.digest,oa[2]))
            return _finish(inv,prepared,descriptor,mb,ob,ma,oa)
    except BaseException as exc:
        exc.add_note(f'Preserved synthetic pair initialization root: {ref.path}')
        raise


def _prepare_pair(accounts, *, contract_id, limits):
    """Non-authoritative diagnostic initialization; cannot promote later."""
    return _initialize_pair(accounts,contract_id=contract_id,limits=limits,
                            _finish=lambda inv,prepared,*_: prepared)
