"""Private DATA-04 synthetic persistent pair, native publication candidate.

No caller-chosen paths, existing database import, operational activation or
recovery. Only trusted local creation configuration may be opened. This module
is not a sandbox for arbitrary Python code. Synthetic raw/log records are
managed through existing artifact storage under a durable intent.
"""
from contextlib import contextmanager
from dataclasses import dataclass, fields, is_dataclass
import hashlib
from datetime import date, datetime
from enum import Enum
import json
import os
import threading
from pathlib import Path

from . import _persistent_boundary as pb
from . import _persistent_pair as pp
from . import _persistent_fence as pf
from ._db_boundary import BoundaryError, _identity
from .account_gate import AccountGate, _lock, _unlock
from .backup import _snapshot
from .database import DbState
from .identifiers import parse_identifier, IdentifierKind
from .operation_store import _canonical, _digest
from .order_resolution import PlanningLimits
from .product_master import _full_authority, ProductMasterRepository
from .workflow_runtime import WorkflowRuntime, _ManagedStore, _LEASE
from .workflow_artifacts import WorkflowArtifacts, _execution, _METHODS
from .workflow_recovery import _COMMANDS

_RETAINED_LOCKS=[]  # cleanup uncertainty: keep native lease until process exit
_READY='ready.json'
_ROLES={'MASTER':pp._MASTER_LOCK,'OPERATIONS':pp._OPS_LOCK}
_DBS={'MASTER':pp._MASTER,'OPERATIONS':pp._OPS}


def _evidence(digest,count,terminal='INITIALIZED'):
    return dict(content_sha256=digest,revision_or_count=count,terminal=terminal)


@dataclass(frozen=True, slots=True)
class _ReadyPair:
    """Trusted local creation receipt; no arbitrary deserialization entry."""
    prepared: pp._PreparedPair | pp._PreparedPairV2
    descriptor_id: tuple
    ready_id: tuple

    @property
    def path(self):
        return self.prepared.bootstrap.path


def _ready_record(prepared):
    if type(prepared) is pp._PreparedPairV2:
        return dict(version=2,mode=pb._MODE,pair_id=prepared.bootstrap.pair_id,
                    descriptor_sha256=prepared.descriptor_sha256,
                    initial_master_sha256=prepared.master_digest,
                    initial_operations_sha256=prepared.operations_digest,state='READY',
                    master_digest_format='MASTER_SCHEMA3_V1',operations_digest_format='OPS_DELTA_V2',
                    initial_artifact_sha256=prepared.initial_artifact_sha256)
    if type(prepared) is not pp._PreparedPair:
        raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')
    return dict(version=1,mode=pb._MODE,pair_id=prepared.bootstrap.pair_id,
                descriptor_sha256=prepared.descriptor_sha256,
                initial_master_sha256=prepared.master_digest,
                initial_operations_sha256=prepared.operations_digest,state='READY')


def _finish_initial(inv,prepared,descriptor,mb,ob,ma,oa):
    # INITIALIZING is retained. Only this initial creation lease can publish
    # the initial clean fences and READY, never a subsequent partial reopen.
    master_record=pf._initial_record(mb,_evidence(ma.digest,ma.revision))
    if type(prepared) is pp._PreparedPairV2:
        from ._ledger_fence import _initial_record as initial_v2
        ops_record=initial_v2(ob,prepared.operations_digest)
    else:
        ops_record=pf._initial_record(ob,_evidence(oa[2],0))
    for role,record in (('MASTER',master_record),('OPERATIONS',ops_record)):
        name=pf._NAMES[role]
        inv.validate()
        inv.files[name]=pf._publish(inv.path/name,record,
                                    root_id=inv.lease._ref.root_id,check=inv.lease._check)
    inv.validate()
    if type(prepared) is pp._PreparedPairV2:
        for name in _ROLES.values():
            fd=os.open(inv.path/name,os.O_RDWR|pb._file_flags())
            locked=False
            try:
                _lock(fd); locked=True
                pb._role_marker(fd,inv.path/name,inv.files[name],b'\x00',flush=True)
            finally:
                try:
                    if locked: _unlock(fd)
                finally:
                    os.close(fd)
        inv.validate()
    record=_ready_record(prepared)
    inv.files[_READY]=pf._publish(inv.path/_READY,record,root_id=inv.lease._ref.root_id,check=inv.lease._check)
    inv.validate()
    return _ReadyPair(prepared,inv.files[pp._DESCRIPTOR],inv.files[_READY])


def _create_pair(accounts, *, contract_id, limits):
    return pp._initialize_pair(accounts,contract_id=contract_id,limits=limits,_finish=_finish_initial)


def _create_pair_v2(accounts, *, contract_id, limits,input_limit_version=1):
    """Explicit fresh synthetic Schema 4 creation; never a migration or OPEN."""
    return pp._initialize_pair(accounts,contract_id=contract_id,limits=limits,
                               _finish=_finish_initial,_schema=4,input_limit_version=input_limit_version)


def _create_pair_schema5(accounts, *, contract_id, limits):
    """Explicit fresh synthetic schema5 creation; no migration or new admission."""
    return pp._initialize_pair(accounts,contract_id=contract_id,limits=limits,
                               _finish=_finish_initial,_schema=5,input_limit_version=2)


def _create_pair_schema7(accounts, *, contract_id, limits):
    """Explicit fresh isolated synthetic format; never upgrades an existing pair."""
    return pp._initialize_pair(accounts,contract_id=contract_id,limits=limits,
                               _finish=_finish_initial,_schema=7,input_limit_version=2,_allow_schema7=True)


def _create_pair_schema6(accounts, *, contract_id, limits):
    """Explicit fresh synthetic managed schema6; no existing DB migration."""
    return pp._initialize_pair(accounts,contract_id=contract_id,limits=limits,
                               _finish=_finish_initial,_schema=6,input_limit_version=2)


# A launch configuration is trusted local configuration, not an external
# credential or proof of current database authority. No path search, pickle,
# arbitrary filesystem path, or creation fallback is permitted.
_OPEN_CONFIG_LIMIT = 8192


def _open_config(ref):
    if type(ref) is not _ReadyPair or type(ref.prepared) not in (pp._PreparedPair,pp._PreparedPairV2):
        raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')
    b = ref.prepared.bootstrap
    b._validate()
    v2=type(ref.prepared) is pp._PreparedPairV2
    value=dict(version=2 if v2 else 1, mode=pb._MODE, root_name=b.path.name,
        pair_id=b.pair_id, creation_intent=b.creation_intent,
        parent_ids=[list(x) for x in b.parent_ids], root_id=list(b.root_id),
        lock_id=list(b.lock_id), descriptor_id=list(ref.descriptor_id),
        ready_id=list(ref.ready_id), descriptor_sha256=ref.prepared.descriptor_sha256,
        master_digest=ref.prepared.master_digest,
        operations_digest=ref.prepared.operations_digest)
    if v2:
        value.update(descriptor_version=ref.prepared.descriptor_version,
                     operations_schema_version=ref.prepared.operations_schema_version,
                     operations_digest_format=ref.prepared.operations_digest_format,
                     initial_artifact_sha256=ref.prepared.initial_artifact_sha256)
    return pb._canonical(value,limit=_OPEN_CONFIG_LIMIT)


def _load_open_config(raw):
    """Reconstruct a *reference*, not an owner, from trusted local JSON.

    The caller supplies the previously saved creation configuration explicitly.
    Never discover a pair by searching scratch or trust a descriptor's own
    current digest. Role entry points still acquire their fixed leases and
    validate current fences, history and file identity before granting access.
    """
    import re
    value = pb._parse(raw, limit=_OPEN_CONFIG_LIMIT)
    expected = {'version','mode','root_name','pair_id','creation_intent',
        'parent_ids','root_id','lock_id','descriptor_id','ready_id',
        'descriptor_sha256','master_digest','operations_digest'}
    version=value.get('version')
    if type(version) is not int or version not in (1,2):
        raise BoundaryError('PERSISTENT_OPEN_CONFIG_INVALID')
    if version==2:
        expected.update(('descriptor_version','operations_schema_version',
                         'operations_digest_format','initial_artifact_sha256'))
    def identity(v):
        if (type(v) is not list or len(v)!=2 or
                any(type(i) is not int or i<0 for i in v) or not v[1]):
            raise BoundaryError('PERSISTENT_OPEN_CONFIG_INVALID')
        return tuple(v)
    if (set(value)!=expected or
            value['mode']!=pb._MODE or type(value['root_name']) is not str or
            not re.fullmatch(pb._PREFIX+r'[a-z0-9_]{8}',value['root_name']) or
            any(type(value[k]) is not str or not pb._TOKEN.fullmatch(value[k])
                for k in ('pair_id','creation_intent')) or
            any(not pf._valid_digest(value[k]) for k in
                ('descriptor_sha256','master_digest','operations_digest')) or
            type(value['parent_ids']) is not list or len(value['parent_ids'])!=len(pb._parent_path().parents)+1):
        raise BoundaryError('PERSISTENT_OPEN_CONFIG_INVALID')
    b=pb._BootstrapRef(pb._parent_path()/value['root_name'],
        tuple(identity(i) for i in value['parent_ids']),identity(value['root_id']),
        identity(value['lock_id']),value['pair_id'],value['creation_intent'])
    fields=(b,value['descriptor_sha256'],value['master_digest'],value['operations_digest'])
    if version==2:
        p=pp._PreparedPairV2(*fields,value['descriptor_version'],value['operations_schema_version'],
                             value['operations_digest_format'],value['initial_artifact_sha256'])
    else:
        p=pp._PreparedPair(*fields)
    ref=_ReadyPair(p,identity(value['descriptor_id']),identity(value['ready_id']))
    # Reuse the stable bootstrap anchor and the actual descriptor validator.
    # No SQL or owner fence mutation in this phase, including DIRTY pairs.
    with pb._hold_bootstrap(b):
        _AttachedInventory(ref,'OPERATIONS')
    return ref


class _AttachedInventory:
    """Fixed root and identities. A single role's native lease owns SQL access.

    Sibling DELETE-journal may exist during a nested master read. Never open
    a DB with its own pre-existing journal. No sidecar deletion or promotion.
    """
    def __init__(self,ref,role):
        if (type(ref) is not _ReadyPair or type(ref.prepared) not in (pp._PreparedPair,pp._PreparedPairV2)
                or role not in _ROLES):
            raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')
        self.ref=ref; self.role=role; self.path=ref.path
        self.root_id=ref.prepared.bootstrap.root_id
        self.fd=None; self._quarantine=False; self._marker_expected=None; self._marker_failed=False; self.thread=threading.get_ident(); self.pid=os.getpid()
        self.descriptor=self._read_descriptor()
        self.files={name:tuple(value) for name,value in self.descriptor['files'].items()}
        self.files[pp._DESCRIPTOR]=ref.descriptor_id; self.files[_READY]=ref.ready_id
        self.lock_id=self.files[_ROLES[role]]
        if type(ref.prepared) is pp._PreparedPairV2:
            from ._persistent_schema import _Binding, _ops_binding
            d=self.descriptor; digest=ref.prepared.descriptor_sha256
            self.binding=(_ops_binding(d['pair_id'],digest,d['operations']['identity'],d['input_limit_version'],d['operations']['business_schema_version']) if role=='OPERATIONS'
                          else _Binding('MASTER',d['pair_id'],digest,d['master']['identity'],3,d['input_limit_version']))
        else:
            self.binding=pp._bindings(self.descriptor,ref.prepared.descriptor_sha256)[0 if role=='MASTER' else 1]

    def _read_descriptor(self):
        ref=self.ref; bootstrap=ref.prepared.bootstrap
        bootstrap._validate()
        if (pb._check(self.path/pp._DESCRIPTOR,False,private=True)!=ref.descriptor_id or
                pb._check(self.path/_READY,False,private=True)!=ref.ready_id):
            raise BoundaryError('PERSISTENT_DESCRIPTOR_FILE_CHANGED')
        desc=pb._read_file(self.path/pp._DESCRIPTOR)
        v2=type(ref.prepared) is pp._PreparedPairV2
        ready=pb._read_file(self.path/_READY)
        expected_ready=_ready_record(ref.prepared)
        if (pp._digest(pb._canonical(desc))!=ref.prepared.descriptor_sha256 or
                (pb._canonical(ready)!=pb._canonical(expected_ready) if v2 else ready!=expected_ready) or
                pb._read_file(self.path/pb._INITIAL)!=bootstrap._initial_record()):
            raise BoundaryError('PERSISTENT_READY_BINDING_MISMATCH')
        # The digest comes from the trusted creation receipt. Also constrain
        # all names independently: no path chosen by descriptor input.
        if (set(desc)!={'descriptor_version','mode','pair_id','creation_intent','lifecycle_version','input_limit_version','root_id','parent_ids','files','artifacts','master','operations','accounts','contract_id','limits'} or
                desc['mode']!=pb._MODE or (v2 and any(type(desc[k]) is not int for k in ('descriptor_version','lifecycle_version','input_limit_version'))) or desc['descriptor_version']!=(2 if v2 else 1) or desc['lifecycle_version']!=1 or type(desc['input_limit_version']) is not int or desc['input_limit_version'] not in ((1,2) if v2 else (1,)) or
                desc['pair_id']!=bootstrap.pair_id or desc['creation_intent']!=bootstrap.creation_intent or
                desc['root_id']!=list(bootstrap.root_id) or desc['parent_ids']!=[list(i) for i in bootstrap.parent_ids]):
            raise BoundaryError('PERSISTENT_DESCRIPTOR_INVALID')
        try:
            accounts=tuple(desc['accounts']); limits=PlanningLimits(**desc['limits'])
            if pp._validate_config(accounts,desc['contract_id'],limits,input_limit_version=desc['input_limit_version'],operations_schema_version=ref.prepared.operations_schema_version if v2 else 2)!=accounts:
                raise ValueError
            if set(desc['files'])!={pb._LOCK,pb._INITIAL,pp._MASTER,pp._OPS,pp._MASTER_LOCK,pp._OPS_LOCK,*map(pp._account_name,accounts)}:
                raise ValueError
            if desc['files'][pb._LOCK]!=list(bootstrap.lock_id):
                raise ValueError
            for key,role,kind,ver in (('master','MASTER','SYNTHETIC_PERSISTENT_MASTER',3),('operations','OPERATIONS','SYNTHETIC_PERSISTENT_ORDER',ref.prepared.operations_schema_version if v2 else 2)):
                body=desc[key]
                fields={'name','identity','generation','kind','business_schema_version'}
                if v2: fields.add('digest_format')
                if v2 and (type(body.get('identity')) is not str or not pb._TOKEN.fullmatch(body['identity'])):
                    raise ValueError
                if (set(body)!=fields or body['name']!=_DBS[role] or (v2 and type(body['generation']) is not int) or body['generation']!=1
                        or body['kind']!=kind or (v2 and type(body['business_schema_version']) is not int) or body['business_schema_version']!=ver
                        or (v2 and body['digest_format']!=('MASTER_SCHEMA3_V1' if role=='MASTER' else 'OPS_DELTA_V2'))):
                    raise ValueError
            if set(desc['artifacts'])!={'name','root_id','data_id','lock_id'} or desc['artifacts']['name']!=pp._ARTIFACTS:
                raise ValueError
            identities=[*desc['files'].values(),desc['artifacts']['root_id'],desc['artifacts']['data_id'],desc['artifacts']['lock_id']]
            if any(type(v) is not list or len(v)!=2 or any(type(i) is not int or i<0 for i in v) or not v[1] for v in identities) or len({tuple(v) for v in identities})!=len(identities):
                raise ValueError
        except (TypeError,ValueError,KeyError) as exc:
            raise BoundaryError('PERSISTENT_DESCRIPTOR_INVALID') from exc
        return desc

    def check_lease(self):
        if self.fd is None or self.thread!=threading.get_ident() or self.pid!=os.getpid():
            raise BoundaryError('PERSISTENT_OWNER_LEASE_REQUIRED')
        self.ref.prepared.bootstrap._validate()
        lock=self.path/_ROLES[self.role]
        if pb._check(lock,False,private=True)!=self.lock_id or _identity(os.fstat(self.fd))!=self.lock_id:
            raise BoundaryError('PERSISTENT_OWNER_ANCHOR_CHANGED')

        if self._marker_failed:
            raise BoundaryError('PERSISTENT_CLOSE_BARRIER_UNCONFIRMED')
        if self._marker_expected is not None:
            try:
                pb._role_marker(self.fd,lock,self.lock_id,self._marker_expected)
            except BaseException:
                self._marker_failed=True
                raise

    def _marker_change(self, expected, *, update=None):
        # A lease alone is not authority (diagnosis also takes leases).
        # Only the existing lifecycle/fence owner invokes these transitions.
        if type(self.ref.prepared) is not pp._PreparedPairV2:
            return
        try:
            self.validate()
            if self._marker_expected not in (None,expected) or (update is not None and self._marker_expected!=expected):
                raise BoundaryError('PERSISTENT_CLOSE_BARRIER_PHASE')
            pb._role_marker(self.fd,self.path/_ROLES[self.role],self.lock_id,expected,update=update,flush=True)
            self._marker_expected=expected if update is None else update
            self.validate()
        except BaseException:
            self._marker_failed=True
            raise

    def _clean_marker(self):
        self._marker_change(b'\x00')

    def _activate_marker(self):
        self._marker_change(b'\x00',update=b'\x01')

    def _clear_marker(self):
        self._marker_change(b'\x01',update=b'\x00')

    def validate(self):
        self._validate_entries()

    def _validate_live(self, context):
        # No public journal or stage flag; the exact private transaction
        # context supplies the checked identities, never a caller path.
        from ._ledger_publication import _LivePublication
        if type(context) is not _LivePublication or context.inventory is not self:
            raise BoundaryError('PERSISTENT_LIVE_CONTEXT_REQUIRED')
        self._validate_entries(context)

    def _validate_closed_publication(self, context):
        from ._ledger_terminal import _ClosedPublication
        if type(context) is not _ClosedPublication or context.inventory is not self:
            raise BoundaryError('PERSISTENT_CLOSED_PUBLICATION_REQUIRED')
        self._validate_entries(context)

    def _validate_entries(self, context=None):
        closed_context=False
        if context is not None:
            from ._ledger_publication import _LivePublication
            from ._ledger_terminal import _ClosedPublication
            closed_context=type(context) is _ClosedPublication
            if type(context) not in (_LivePublication, _ClosedPublication) or context.inventory is not self:
                raise BoundaryError('PERSISTENT_LIVE_CONTEXT_REQUIRED')
        self.check_lease()
        if self._read_descriptor()!=self.descriptor:
            raise BoundaryError('PERSISTENT_DESCRIPTOR_CHANGED')
        expected=set(self.files)|set(pf._NAMES.values())|{pp._ARTIFACTS}
        actual={p.name for p in self.path.iterdir()}
        own=_DBS[self.role]+'-journal'
        other=_DBS['MASTER' if self.role=='OPERATIONS' else 'OPERATIONS']+'-journal'
        if context is None or closed_context:
            if own in actual:
                raise BoundaryError('PERSISTENT_RECOVERY_REQUIRED')
        if context is not None:
            extras=context._inventory_entries()
            expected.update(extras)
            for name,identity in extras.items():
                if pb._check(self.path/name,False,private=True)!=identity:
                    raise BoundaryError('PERSISTENT_LIVE_ENTRY_CHANGED')
        if other in actual:
            # We do not open, remove or recover the sibling DB. A nested read
            # can occur while the existing ops transaction has a live journal.
            pb._check(self.path/other,False,private=True)
            actual.remove(other)
        if actual!=expected:
            raise BoundaryError('PERSISTENT_PAIR_UNEXPECTED_ENTRY')
        for name,identity in self.files.items():
            if pb._check(self.path/name,False,private=True)!=identity:
                raise BoundaryError('PERSISTENT_PAIR_FILE_CHANGED')
        for name in pf._NAMES.values():
            pb._check(self.path/name,False,private=True)
        art=self.descriptor['artifacts']; base=self.path/pp._ARTIFACTS
        if (pb._check(base,True,private=True)!=tuple(art['root_id']) or
                pb._check(base/pp._DATA,True,private=True)!=tuple(art['data_id']) or
                pb._check(base/pp._ARTIFACT_LOCK,False,private=True)!=tuple(art['lock_id']) or
                {p.name for p in base.iterdir()}!={pp._DATA,pp._ARTIFACT_LOCK}):
            raise BoundaryError('PERSISTENT_ARTIFACT_BOUNDARY_CHANGED')
        self.check_lease()


@contextmanager
def _hold_role(ref,role):
    # V2 general authority remains disabled until the integrated owner exists.
    if type(ref) is not _ReadyPair or type(ref.prepared) is not pp._PreparedPair:
        raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')
    with _hold_inventory(_AttachedInventory(ref,role)) as inv:
        yield inv


@contextmanager
def _hold_inventory(inv):
    if type(inv) is not _AttachedInventory:
        raise BoundaryError('PERSISTENT_OWNER_LEASE_REQUIRED')
    # The trusted creation receipt identifies the approved Anchor format even
    # for a MASTER-only lease, without opening or locking sibling OPERATIONS.
    # Reference loading stays SQL-free and does not grant authority.
    if type(inv.ref.prepared) is pp._PreparedPairV2:
        from ._persistent_schema import _ops_binding
        from ._ledger_v2 import _empty_snapshot
        p=inv.ref.prepared
        binding=_ops_binding(inv.descriptor['pair_id'],p.descriptor_sha256,
                              inv.descriptor['operations']['identity'],inv.descriptor['input_limit_version'],
                              inv.descriptor['operations']['business_schema_version'])
        if _empty_snapshot(binding)[2]!=p.operations_digest:
            raise BoundaryError('DELTA_V2_CREATION_FORMAT_MISMATCH')
    role=inv.role
    fd=os.open(inv.path/_ROLES[role],os.O_RDWR|pb._file_flags())
    locked=False
    try:
        if _identity(os.fstat(fd))!=inv.lock_id:
            raise BoundaryError('PERSISTENT_OWNER_ANCHOR_CHANGED')
        _lock(fd); locked=True; inv.fd=fd
        inv.validate()
        yield inv
    finally:
        inv.fd=None
        if inv._quarantine:
            _RETAINED_LOCKS.append(fd)
        else:
            try:
                if locked: _unlock(fd)
            except BaseException:
                _RETAINED_LOCKS.append(fd)
                raise
            else:
                os.close(fd)


class _FixedAnchor:
    def __init__(self,inv,name):
        self.inv=inv; self.db=inv.path/name; self._db_id=inv.files[name]
    def validate(self):
        self.inv.validate()
        if pb._check(self.db,False,private=True)!=self._db_id:
            raise BoundaryError('PERSISTENT_ACCOUNT_ANCHOR_CHANGED')
    def cleanup(self):
        raise BoundaryError('PERSISTENT_CLEANUP_FORBIDDEN')


class _ArtifactRoot:
    def __init__(self,inv):
        self.inv=inv; self.path=inv.path/pp._ARTIFACTS
    def validate(self):
        self.inv.validate()
    def _check(self,path,directory,*,private=False,ancestor=False):
        return pb._checked_stat(path,directory,private=private,ancestor=ancestor)
    def cleanup(self):
        raise BoundaryError('PERSISTENT_CLEANUP_FORBIDDEN')


def _master_evidence(owner):
    a=pp._good(owner._db._run(lambda sql:_full_authority(owner,sql,binding=owner._persistent_binding),read_only=True))
    return _evidence(a.digest,a.revision)


def _attach_master(inv):
    owner=pp._master(inv,inv.binding.logical_identity,ready=True)
    owner._persistent_binding=inv.binding
    return owner


class _MasterWriteGuard:
    def __init__(self,owner,fence):
        self.owner=owner; self.fence=fence; self.expected=None
    def validate(self,plan):
        _validate_payload(plan,limit=_workload_limit(self.fence.binding))
        for key in ('key','actor'):
            if len(plan[key].encode('utf-8'))>1024:
                raise ValueError('PERSISTENT_IDENTIFIER_LIMIT')
    def check_prior(self,authority):
        prior=self.fence.record['last_terminal']
        if (authority.digest,authority.revision)!=(prior['content_sha256'],prior['revision_or_count']):
            raise BoundaryError('PERSISTENT_PRIOR_EVIDENCE_MISMATCH')
    def before(self,plan,text):
        # Prevalidate canonical intent before any DIRTY publication.
        limit=_workload_limit(self.fence.binding)
        _validate_payload(plan,limit=limit)
        if limit is not None and len(text.encode('utf-8'))>limit:
            raise ValueError('PERSISTENT_COMMAND_INPUT_LIMIT')
        self.fence.confirm_clean(_master_evidence(self.owner))
        self.fence.open_owner()
        self.fence.intent(plan['key'],plan['kind'],'MASTER',text)
    def after(self,result):
        if (self.owner._integrity_hold or self.owner._db.cleanup_blocked or
                not (result.ok or result.nonapply_confirmed)):
            raise BoundaryError('PERSISTENT_MASTER_COMMAND_UNCONFIRMED')
        ev=_master_evidence(self.owner)
        if result.ok and (self.expected is None or (self.expected.digest,self.expected.revision)!=(ev['content_sha256'],ev['revision_or_count'])):
            raise BoundaryError('PERSISTENT_MASTER_FINAL_EVIDENCE_MISMATCH')
        if not result.ok and ev['content_sha256']!=self.fence.record['last_terminal']['content_sha256']:
            raise BoundaryError('PERSISTENT_NONAPPLY_MISMATCH')
        ev['terminal']='APPLIED' if result.ok else 'NOT_APPLIED'
        self.fence.terminal(ev); self.fence.close(ev)


def _validate_payload(value,depth=0,*,limit=pf._INTENT_LIMIT):
    """Bound traversal and canonical byte size before allocating the full JSON.

    The existing domain validators still decide legal types, identifiers and
    commands. Size accounting follows the ASCII JSON encoding used by the
    command ledger; dates/enums/dataclasses represent their internal fields.
    The final normalized command is checked again by the existing guard.
    """
    from .order_resolution import Observation
    if limit is not None and (type(limit) is not int or limit<=0):
        raise ValueError('INVALID_PAYLOAD_LIMIT')
    used=0
    def spend(n):
        nonlocal used
        used+=n
        if limit is not None and used>limit:
            raise ValueError('PERSISTENT_COMMAND_INPUT_LIMIT')
    def visit(v,d):
        if d>24:
            raise ValueError('PERSISTENT_INPUT_DEPTH')
        if type(v) is str:
            if len(v)>4096 or len(v.encode('utf-8',errors='strict'))>4096:
                raise ValueError('PERSISTENT_STRING_LIMIT')
            spend(len(_canonical(v)))
        elif type(v) is dict:
            if limit is not None and len(v)>256: raise ValueError('PERSISTENT_INPUT_COUNT')
            spend(2+max(0,len(v)-1)+len(v))
            for k,item in v.items():
                if type(k) is not str: raise ValueError('PERSISTENT_INPUT_TYPE')
                visit(k,d+1); visit(item,d+1)
        elif type(v) in (list,tuple):
            if limit is not None and len(v)>4096: raise ValueError('PERSISTENT_INPUT_COUNT')
            spend(2+max(0,len(v)-1))
            for item in v: visit(item,d+1)
        elif type(v) is int:
            if not -2**63<=v<2**63: raise ValueError('PERSISTENT_INTEGER_LIMIT')
            spend(len(str(v)))
        elif type(v) is date:
            visit(v.isoformat(),d)
        elif isinstance(v,Enum):
            visit(v.value,d+1)
        elif is_dataclass(v) and not isinstance(v,type):
            before=used
            members=fields(v)
            spend(2+max(0,len(members)-1)+len(members))
            for f in members:
                visit(f.name,d+1); visit(getattr(v,f.name),d+1)
            if type(v) is Observation and used-before>32*1024:
                raise ValueError('PERSISTENT_OBSERVATION_LIMIT')
        elif v is None or type(v) is bool:
            spend(len(_canonical(v)))
        else:
            raise ValueError('PERSISTENT_INPUT_TYPE')
    visit(value,depth)
    return used


_MASTER_COMMANDS=frozenset(('register_item','register_packing_group','register_material','register_pack_spec','register_contract','register_freight_rule','register_product','edit'))


class _PersistentMasterManager:
    """Management role, command-level lease. No public SQL or cleanup."""
    def __init__(self,ref):
        self._ref=ref
    def _scope(self):
        if type(self._ref) is _ReadyPair and type(self._ref.prepared) is pp._PreparedPairV2:
            return _hold_inventory(_AttachedInventory(self._ref,'MASTER'))
        return _hold_role(self._ref,'MASTER')
    def execute(self,name,**kwargs):
        if name not in _MASTER_COMMANDS:
            raise ValueError('PERSISTENT_MASTER_COMMAND_REQUIRED')
        for key in ('change_id','actor_ref'):
            if type(kwargs.get(key)) is str and len(kwargs[key].encode('utf-8'))>1024:
                raise ValueError('PERSISTENT_IDENTIFIER_LIMIT')
        with self._scope() as inv:
            limit=_workload_limit(inv.binding)
            _validate_payload(kwargs,limit=limit)
            if limit is not None:
                for name_ in ('edits','code_changes','components','bands'):
                    if name_ in kwargs and len(kwargs[name_])>256:
                        raise ValueError('PERSISTENT_MASTER_INPUT_COUNT')
            owner=_attach_master(inv); fence=pf._Fence(inv,inv.binding)
            fence.confirm_clean(_master_evidence(owner))
            owner._persistent_write_guard=_MasterWriteGuard(owner,fence)
            return getattr(owner,name)(**kwargs)
    def read_management(self,targets):
        with self._scope() as inv:
            owner=_attach_master(inv); fence=pf._Fence(inv,inv.binding)
            fence.confirm_clean(_master_evidence(owner))
            owner._persistent_read_evidence=(fence.record['last_terminal']['content_sha256'],fence.record['last_terminal']['revision_or_count'])
            result=owner.repository().read_management(targets)
            fence.check(); inv.validate()
            return result


class _PersistentReadRepository:
    """Narrow read-only capability. Each snapshot uses a fresh master lease.

    V2 is available only to the existing managed operations owner, and only
    for its live business APPLY. General role OPEN stays V1-only.
    """
    def __init__(self,ref,*,_ledger_owner=None):
        self._ref=ref
        self._ledger_owner=_ledger_owner
        with self._master_scope(initial=True) as inv:
            owner=_attach_master(inv); fence=pf._Fence(inv,inv.binding)
            fence.confirm_clean(_master_evidence(owner))
            self._identity=inv.binding.logical_identity
            self._contract_id=inv.descriptor['contract_id']
            self._input_limit_version=inv.binding.input_limit_version
            fence.check(); inv.validate()
    @contextmanager
    def _master_scope(self,*,initial=False):
        if type(self._ref) is _ReadyPair and type(self._ref.prepared) is pp._PreparedPairV2:
            from ._ledger_managed import _LedgerWorkOwner
            o=getattr(self,'_ledger_owner',None)
            if (type(o) is not _LedgerWorkOwner or o.inv.ref is not self._ref or
                    getattr(o.store,'_ledger_command_guard',None) is not o or o.failed or o.fence.failed):
                raise BoundaryError('DELTA_V2_MASTER_OWNER_REQUIRED')
            if initial:
                o._check()
                check=o._check
            else:
                c=o.fence._context
                p=o.fence.record['pending_intent']
                if (c is None or not c.active or c.attempted or c.witness._sealed or
                        c.inventory is not o.inv or c.fence is not o.fence or
                        c.witness._db is not o.db or o.db._active_write_sql is not c.witness._sql or
                        not o.db._busy or p is None or p['stage']!='RESERVE' or
                        p['action'] not in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH','FREEZE','FINISH_CLOSE','FINISH_CLOSE_CYCLE','START_CLOSE')):
                    raise BoundaryError('DELTA_V2_MASTER_APPLY_REQUIRED')
                check=c.check
            check()
            with _hold_inventory(_AttachedInventory(self._ref,'MASTER')) as inv:
                check()
                yield inv
                check()
            check()
        else:
            if getattr(self,'_ledger_owner',None) is not None:
                raise BoundaryError('DELTA_V2_MASTER_OWNER_REQUIRED')
            with _hold_role(self._ref,'MASTER') as inv:
                yield inv
    def _authority_identity(self):
        return self._identity
    def read_codes(self,codes,*,contract_id=None):
        if contract_id!=self._contract_id:
            raise BoundaryError('PERSISTENT_CONTRACT_MISMATCH')
        with self._master_scope() as inv:
            if inv.binding.input_limit_version!=self._input_limit_version:
                raise BoundaryError('PERSISTENT_PROFILE_MISMATCH')
            _validate_payload(codes,limit=_workload_limit(inv.binding))
            owner=_attach_master(inv); fence=pf._Fence(inv,inv.binding)
            if inv.binding.logical_identity!=self._identity:
                raise BoundaryError('PERSISTENT_MASTER_IDENTITY_MISMATCH')
            fence.confirm_clean(_master_evidence(owner))
            owner._persistent_read_evidence=(fence.record['last_terminal']['content_sha256'],fence.record['last_terminal']['revision_or_count'])
            result=owner.repository().read_codes(codes,contract_id=contract_id)
            fence.check(); inv.validate()
            return result


def _ops_evidence(store,*,strict=False):
    def verify(sql):
        store._check(sql)
        result=_snapshot(sql,persistent_binding=store._persistent_binding,
                         allow_unresolved_workflow=not strict,allow_unresolved_refs=False)
        # Under the existing operations transaction and lease, acquire the
        # master read lease in the approved order. Never take ops from master.
        from ._persistent_history import _verify_master_history
        ref=store._order_config.repository._ref
        with _hold_role(ref,'MASTER') as master_inv:
            owner=_attach_master(master_inv); fence=pf._Fence(master_inv,master_inv.binding)
            evidence=pp._good(owner._db._run(lambda master_sql:_verify_master_history(
                    sql,store._order_config,owner,master_sql),read_only=True))
            fence.confirm_clean(_evidence(evidence.digest,evidence.revision))
        accounts=sql.execute('SELECT account FROM seller_accounts')[0]
        if any(a not in store._persistent_accounts for a, in accounts):
            raise BoundaryError('PERSISTENT_ACCOUNT_MISMATCH')
        return _evidence(result[2],result[3][1])
    return pp._good(store._db._run(verify,read_only=True))


def _workload_limit(binding):
    return pf._intent_limit(binding)


class _OpsGuard:
    def __init__(self,store,fence):
        self.store=store; self.fence=fence
    def validate(self,action,args):
        plan={'action':action,'args':args}
        from ._persistent_schema import _MANAGED_OPS_BINDINGS
        if type(self.fence.binding) in _MANAGED_OPS_BINDINGS:
            from ._ledger_replay import _validate_plan_fields
            _validate_plan_fields(plan,self.fence.binding.input_limit_version,business_schema_version=self.fence.binding.business_schema_version)
        limit=_workload_limit(self.fence.binding)
        _validate_payload(plan,limit=limit)
        text=_canonical(plan)
        if limit is not None and len(text.encode('utf-8'))>limit:
            raise ValueError('PERSISTENT_COMMAND_INPUT_LIMIT')
        if action in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
            for obs in plan['args']['batch']['observations']:
                if len(_canonical(obs).encode('utf-8'))>32*1024:
                    raise ValueError('PERSISTENT_OBSERVATION_LIMIT')
    def check_current(self):
        evidence=_ops_evidence(self.store)
        if any(evidence[k]!=self.fence.record['last_terminal'][k] for k in ('content_sha256','revision_or_count')):
            raise BoundaryError('PERSISTENT_PRIOR_EVIDENCE_MISMATCH')
    def before(self,key,action,account,text):
        self.check_current()
        self.fence.intent(key,action,account,text)
    def after(self,result):
        if self.fence.record['pending_intent'] is None:
            if result.state is DbState.UNKNOWN or self.store.cleanup_blocked:
                raise BoundaryError('PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED')
            return
        if self.store.cleanup_blocked or not (result.ok or result.nonapply_confirmed):
            raise BoundaryError('PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED')
        ev=_ops_evidence(self.store)
        ev['terminal']='APPLIED' if result.ok else 'NOT_APPLIED'
        self.fence.terminal(ev)


class _PersistentWorkflow:
    """Narrow workflow owner. Reuse the actual managed runtime command path."""
    def __init__(self,runtime,guard):
        self._runtime=runtime; self._guard=guard; self._failed=False
        # The managed owner has already acquired the exclusive lease and
        # validated replay, terminal and actual artifact state at OPEN. Record
        # only attempts inherited from that earlier owner, never a currently
        # running acquisition started by this wrapper. No durable state added.
        self._inherited_running_queries=frozenset()
        if runtime._store._managed_schema6() and runtime._store._ledger_owner() is guard:
            self._inherited_running_queries=frozenset(r[0] for r in guard.rows['execution_attempts'].values()
                if r[3]=='RUNNING' and parse_identifier(r[0]).work_kind.value=='Q')
    def _check(self):
        if self._failed:
            raise BoundaryError('PERSISTENT_OPERATIONS_HELD')
        self._runtime._check()
        if self._runtime._store._ledger_owner() is not None:
            self._guard._check()
        else:
            self._guard.fence.check()
        if self._guard.fence.record['pending_intent'] is not None:
            raise BoundaryError('PERSISTENT_PENDING_COMMAND')
    def execute(self,name,*args,**kwargs):
        self._check()
        if name not in _COMMANDS or name in ('begin_rollover','finish_rollover'):
            raise ValueError('PERSISTENT_WORKFLOW_COMMAND_REQUIRED')
        if self._guard.fence.binding.business_schema_version in (6,7) and name not in ('begin','finish_query_cycle','resume','start_close','finish_close_cycle','pause','handoff_query_scope','close_prior_session'):
            raise ValueError('SCHEMA6_COMMAND_NOT_INTEGRATED')
        _validate_payload({"args":args,"kwargs":kwargs},limit=_workload_limit(self._guard.fence.binding))
        try:
            if self._runtime._store._ledger_owner() is not None:
                result=self._runtime.execute(name,*args,**kwargs)
                if self._guard.failed or result.state is DbState.UNKNOWN or self._runtime._store.cleanup_blocked:
                    raise BoundaryError('PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED')
                return result
            self._guard.check_current()
            result=self._runtime.execute(name,*args,**kwargs)
            try:
                self._guard.after(result)
            except BaseException as exc:
                self._failed=True
                exc.add_note(f'Existing managed command result: {result.state.value}')
                raise
            return result
        except BaseException:
            # A validation-only error before reservation may not require a
            # hold, but once intent is durable this owner must stop.
            if self._guard.fence.record['pending_intent'] is not None or self._guard.fence.failed or self._runtime._store.cleanup_blocked:
                self._failed=True
            raise
    def _artifact(self, action, key, account, plan, perform):
        self._check()
        if self._guard.fence.binding.business_schema_version in (6,7):
            # Only existing managed RAW storage for a declared Q is integrated.
            # LOG, P/F artifacts, production acquisition and dirty recovery are
            # not made eligible by this change.
            if (action!='ARTIFACT_RAW' or _execution(plan['execution']).work_kind.value!='Q' or
                    self._runtime._store._ledger_owner() is None):
                raise ValueError('SCHEMA6_ARTIFACT_NOT_INTEGRATED')
        if self._runtime._store._ledger_owner() is not None:
            _validate_payload(dict(action=action,args=plan))
            try:
                return self._guard.execute_artifact(action,key,account,plan,perform)
            except BaseException:
                if self._guard.failed or self._guard.fence.failed or self._runtime._store.cleanup_blocked:
                    self._failed=True
                raise
        self._guard.check_current()
        artifacts=self._runtime._artifacts
        artifacts.cleanup_plan()
        _validate_payload(dict(action=action,args=plan))
        text=_canonical(dict(action=action,args=plan))
        self._guard.fence.intent(key,action,account,text)
        try:
            result=perform()
            files,dirs=artifacts.cleanup_plan()
            # Existing raw/event stores flush actual file bytes. Ensure all
            # newly published directory entries are durable before terminal.
            for directory,identity in sorted(dirs.items(),key=lambda row:-len(row[0].parts)):
                pb._fsync_dir(directory,identity)
            inv=artifacts.root.inv
            pb._fsync_dir(artifacts.root.path,tuple(inv.descriptor['artifacts']['root_id']))
            if artifacts.cleanup_plan()!=(files,dirs) or self._runtime._quarantine:
                raise BoundaryError('PERSISTENT_ARTIFACT_UNCONFIRMED')
            ev=_ops_evidence(self._runtime._store); ev['terminal']='APPLIED'
            self._guard.fence.terminal(ev)
            return result
        except BaseException:
            self._failed=True
            raise

    def record_synthetic_response(self,execution,request_key,attempt_key,received_at,body,disposition,*,purpose,provenance=None):
        """One bounded synthetic evidence operation; never calls an API.

        Reserve and store under one durable external intent. Failure between
        reservation and storage is a dirty hold, not a second request.
        """
        from .raw_store import ContentDisposition,ResponsePurpose
        from .workflow_store import _token
        p=_execution(execution); _token(request_key,'REQ_'); _token(attempt_key,'TRY_')
        limit=_workload_limit(self._guard.fence.binding)
        if (type(body) is not bytes or (limit is not None and len(body)>limit) or
                len(body)>=2**63 or
                type(received_at) is not datetime or received_at.utcoffset() is None or
                disposition not in (ContentDisposition.ORIGINAL,ContentDisposition.REDACTED) or
                type(disposition) is not ContentDisposition or purpose is not ResponsePurpose.ORDER_RESPONSE):
            raise ValueError('INVALID_PERSISTENT_SYNTHETIC_RESPONSE')
        plan=dict(execution=execution,request_key=request_key,attempt_key=attempt_key,
                  received_at=received_at.isoformat(),body_sha256=hashlib.sha256(body).hexdigest(),
                  byte_count=len(body),disposition=disposition.value,purpose=purpose.value)
        if self._guard.fence.binding.business_schema_version==7:
            from ._channel_provenance import _decode,validate_provenance_row
            d,_,_= _decode(provenance)
            if (d['received_at']!=plan['received_at'] or disposition is not ContentDisposition.ORIGINAL):
                raise ValueError('CHANNEL_PROVENANCE_MISMATCH')
            validate_provenance_row((execution,request_key,attempt_key,1,1,'', 'PENDING',plan['body_sha256'],len(body),disposition.value,None,None,provenance))
            plan['provenance']=d
        elif provenance is not None:
            raise ValueError('CHANNEL_PROVENANCE_FORMAT_REQUIRED')
        def perform():
            reservation=self._runtime.reserve_attempt(execution,request_key,attempt_key,provenance=provenance)
            return self._runtime.save_raw(reservation['attempt_code'],received_at,body,disposition,purpose=purpose)
        return self._artifact('ARTIFACT_RAW',execution+':'+request_key+':'+attempt_key,p.account_code,plan,perform)

    def record_synthetic_log(self,execution,event_key,method,*args,**kwargs):
        from .workflow_store import _token
        p=_execution(execution); _token(event_key,'EVT_')
        if method not in _METHODS: raise ValueError('INVALID_MANAGED_LOG_METHOD')
        _validate_payload({"args":args,"kwargs":kwargs})
        plan=dict(execution=execution,event_key=event_key,method=method,args=args,kwargs=kwargs)
        return self._artifact('ARTIFACT_LOG',execution+':'+event_key,p.account_code,plan,
                              lambda:self._runtime.log(execution,event_key,method,*args,**kwargs))

    def history(self,key):
        self._check()
        if self._runtime._store._ledger_owner() is None: self._guard.check_current()
        return self._runtime.history(key)
    def order_view(self,account):
        self._check()
        if self._runtime._store._ledger_owner() is None: self._guard.check_current()
        return self._runtime.order_view(account)
    def _day_start_view(self,account,*,capture_context=False,i5_context=False):
        self._check()
        owner=self._runtime._store._ledger_owner()
        if owner is None or self._runtime._store._order_config.input_limit_version != 2:
            raise BoundaryError('DAY_START_PROFILE2_REQUIRED')
        return owner._day_start_view(account,capture_context=capture_context,i5_context=i5_context)

    def _acquire_channel_reads(self,account,work_date,scopes,transport,*,query_cutoff,clock,vendor_id=None,apply=False,nv_ordinary=True):
        """Isolated managed reader acquisition; not an applied Day Start."""
        self._check()
        from ._channel_acquisition import _collect
        return _collect(self,account,work_date,scopes,transport,query_cutoff=query_cutoff,
                        clock=clock,vendor_id=vendor_id,apply=apply,nv_ordinary=nv_ordinary)

    def _day_start_channel_reads(self,account,work_date,scopes,transport,*,query_cutoff,clock,vendor_id=None,progress=None):
        """Development-only real reader provider via existing I5 Day Start."""
        from ._channel_acquisition import _ManagedChannelProvider
        if not self._runtime._store._managed_schema6(): raise ValueError('SCHEMA6_REQUIRED')
        if not callable(transport) or not callable(clock): raise ValueError('CHANNEL_CALLBACK_REQUIRED')
        return self.day_start(account,work_date,_ManagedChannelProvider(scopes,transport,clock,vendor_id),as_of=query_cutoff,progress=progress)

    def day_start(self,account,work_date,provider,*,as_of,progress=None,verification_clock=None):
        """Profile2 orchestration. Optional Korean progress observer.

        The observer receives plain text, never an order payload or exception
        text. It must enqueue/return promptly and must not invoke business
        operations. Ordinary observer exceptions do not change outcomes.
        """
        from ._day_start_control import _day_start, _day_start_i5
        if progress is not None and not callable(progress): raise ValueError('DAY_START_PROGRESS_INVALID')
        if verification_clock is not None and (not callable(verification_clock) or not self._runtime._store._managed_schema6()):
            raise ValueError('DAY_START_VERIFICATION_CLOCK_INVALID')
        def notify(message):
            if progress is not None:
                try: progress(message)
                except Exception: pass
        notify('업무 시작')
        try:
            self._check()
            control=_day_start_i5 if (self._runtime._store._same_day_continuity() or self._runtime._store._managed_schema6()) else _day_start
            result=control(self,account,work_date,provider,as_of=as_of,notify=notify,verification_clock=verification_clock) if control is _day_start_i5 else control(self,account,work_date,provider,as_of=as_of)
        except Exception:
            notify('업무 시작 실패 - 안전 상태 확인 필요')
            raise
        messages={'OPENED':'업무 시작 완료','ALREADY_OPEN':'업무 시작 확인 완료 (기존 업무일 유지)',
                  'ALREADY_CLOSED':'이미 종료된 업무일','OPEN_PARTIAL':'업무 시작 - 일부 조회 미완료',
                  'DEFERRED':'업무 시작 보류 - 미해결 업무 또는 보호 조건 존재'}
        notify(messages.get(result.status,'업무 시작 결과 확인 필요'))
        return result


@contextmanager
def _open_workflow(ref):
    from .order_workflow import OrderConfig
    v2=type(ref) is _ReadyPair and type(ref.prepared) is pp._PreparedPairV2
    scope=_hold_inventory(_AttachedInventory(ref,'OPERATIONS')) if v2 else _hold_role(ref,'OPERATIONS')
    with scope as inv:
        # The existing account gate uses the descriptor's stable anchors,
        # rather than creating a different lock per process.
        gate=object.__new__(AccountGate); gate._owner=os.getpid(); gate._local_init()
        gate._roots={a:_FixedAnchor(inv,pp._account_name(a)) for a in inv.descriptor['accounts']}
        runtime=object.__new__(WorkflowRuntime)
        runtime._receipt=None; runtime._closed=False; runtime._cleaned=False
        runtime._gate=gate; runtime._owner_pid=os.getpid(); runtime._quarantine=False
        store=object.__new__(_ManagedStore)
        store._db=pp._database(inv,pp._OPS); store._identity=inv.binding.logical_identity
        store._ready=store._init_attempted=True; store._integrity_hold=False; store._pending_command=None
        store._gate=gate; store._receipt_digest=inv.binding.descriptor_sha256
        store._persistent_binding=inv.binding; store._persistent_accounts=tuple(inv.descriptor['accounts'])
        runtime._store=store; runtime._artifacts=WorkflowArtifacts(runtime,_ArtifactRoot(inv)); store._artifacts=runtime._artifacts
        if v2:
            from ._ledger_managed import _LedgerWorkOwner
            try:
                store._order_config=None
                guard=_LedgerWorkOwner(store,inv)
                guard._bind_order_config()
                wrapper=_PersistentWorkflow(runtime,guard)
                yield wrapper
                wrapper._check()
                guard.close()
            finally:
                runtime._closed=True
            return
        repo=_PersistentReadRepository(ref)
        store._order_config=OrderConfig(repo,inv.descriptor['contract_id'],PlanningLimits(**inv.descriptor['limits']))
        fence=pf._Fence(inv,inv.binding)
        fence.confirm_clean(_ops_evidence(store))
        runtime._artifacts.cleanup_plan()  # read-only verification of actual referenced bytes and absence of extras
        fence.open_owner()
        guard=_OpsGuard(store,fence); store._persistent_command_guard=guard
        wrapper=_PersistentWorkflow(runtime,guard)
        try:
            yield wrapper
            wrapper._check()
            if gate._blocked or runtime._quarantine or store.cleanup_blocked:
                raise BoundaryError('PERSISTENT_CLOSE_UNCONFIRMED')
            runtime._artifacts.cleanup_plan()
            ev=_ops_evidence(store); ev['terminal']='NORMAL_CLOSE'
            fence.close(ev)
        finally:
            runtime._closed=True
