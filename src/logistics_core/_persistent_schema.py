"""Immutable DATA-04 binding shared by both existing schema validators.

The inner business schema is unchanged. The explicit outer binding marks the
persistent synthetic mode; ordinary disposable validators reject this table.
No opening/creation authority is conveyed by a binding value.
"""
from dataclasses import dataclass, astuple
import re

from ._db_boundary import BoundaryError

BINDING_TABLE = 'persistent_binding'
BINDING_DDL = (
    """CREATE TABLE persistent_binding(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        lifecycle_version INTEGER NOT NULL CHECK(lifecycle_version=1),
        mode TEXT NOT NULL CHECK(mode='SYNTHETIC_PERSISTENT'),
        role TEXT NOT NULL CHECK(role IN ('MASTER','OPERATIONS')),
        pair_id TEXT NOT NULL, descriptor_sha256 TEXT NOT NULL,
        logical_identity TEXT NOT NULL, generation INTEGER NOT NULL CHECK(generation=1),
        business_schema_version INTEGER NOT NULL CHECK(business_schema_version IN (2,3))) STRICT""",
    "CREATE TRIGGER persistent_binding_no_update BEFORE UPDATE ON persistent_binding BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BINDING'); END",
    "CREATE TRIGGER persistent_binding_no_delete BEFORE DELETE ON persistent_binding BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BINDING'); END",
    "CREATE TRIGGER persistent_binding_no_replace BEFORE INSERT ON persistent_binding WHEN EXISTS(SELECT 1 FROM persistent_binding) BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BINDING'); END",
)


@dataclass(frozen=True, slots=True)
class _Binding:
    role: str
    pair_id: str
    descriptor_sha256: str
    logical_identity: str
    business_schema_version: int
    # Derived from verified descriptor; the existing binding row is unchanged.
    input_limit_version: int = 1

    def __post_init__(self):
        if (self.role not in ('MASTER','OPERATIONS') or
                type(self.input_limit_version) is not int or self.input_limit_version not in (1,2) or
                (self.input_limit_version==2 and self.role!='MASTER') or
                type(self.business_schema_version) is not int or
                self.business_schema_version != (3 if self.role == 'MASTER' else 2) or
                any(type(v) is not str or not re.fullmatch(r'[a-f0-9]{32}',v)
                    for v in (self.pair_id,self.logical_identity)) or
                type(self.descriptor_sha256) is not str or not re.fullmatch(r'[a-f0-9]{64}',self.descriptor_sha256)):
            raise BoundaryError('PERSISTENT_BINDING_INVALID')

    @property
    def row(self):
        return (1,1,'SYNTHETIC_PERSISTENT',self.role,self.pair_id,self.descriptor_sha256,
                self.logical_identity,1,self.business_schema_version)


def _install_binding(sql, binding):
    if type(binding) is not _Binding:
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    for ddl in BINDING_DDL:
        sql.execute(ddl)
    sql.execute('INSERT INTO persistent_binding VALUES(?,?,?,?,?,?,?,?,?)', binding.row)
    _verify_binding(sql,binding,binding.role)


def _verify_binding(sql, binding, role):
    if type(binding) is not _Binding or binding.role != role:
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    if (sql.execute('SELECT * FROM persistent_binding')[0] != [binding.row] or
            sql.execute('SELECT singleton,identity,generation FROM db_identity')[0] != [(1,binding.logical_identity,1)]):
        raise BoundaryError('PERSISTENT_BINDING_MISMATCH')


# Separate exact type: legacy binding installers and validators still reject V2.
@dataclass(frozen=True, slots=True)
class _OpsBindingV2:
    pair_id: str
    descriptor_sha256: str
    logical_identity: str
    # In-memory policy, derived only from the verified descriptor at admission.
    # The persisted row binds the explicit operations schema.
    input_limit_version: int = 1
    business_schema_version: int = 4

    def __post_init__(self):
        if (type(self.business_schema_version) is not int or self.business_schema_version not in (4,5) or
                (self.business_schema_version==5 and self.input_limit_version!=2) or
                type(self.input_limit_version) is not int or self.input_limit_version not in (1,2) or
                any(type(v) is not str or not re.fullmatch(r'[a-f0-9]{32}',v)
                for v in (self.pair_id,self.logical_identity)) or
                type(self.descriptor_sha256) is not str or
                not re.fullmatch(r'[a-f0-9]{64}',self.descriptor_sha256)):
            raise BoundaryError('PERSISTENT_BINDING_INVALID')

    @property
    def row(self):
        return (1,1,'SYNTHETIC_PERSISTENT','OPERATIONS',self.pair_id,
                self.descriptor_sha256,self.logical_identity,1,self.business_schema_version)


OPS_V2_BINDING_DDL = (BINDING_DDL[0].replace("role IN ('MASTER','OPERATIONS')", "role='OPERATIONS'")
                       .replace('business_schema_version IN (2,3)', 'business_schema_version=4'),
                       *BINDING_DDL[1:])


OPS_SCHEMA5_BINDING_DDL = (OPS_V2_BINDING_DDL[0].replace('business_schema_version=4', 'business_schema_version=5'),
                           *OPS_V2_BINDING_DDL[1:])

# The candidate is deliberately a distinct exact type. Existing runtime,
# descriptor, lease and backup entry points must not admit it as schema5.
@dataclass(frozen=True, slots=True)
class _OpsBindingSchema6Candidate(_OpsBindingV2):
    input_limit_version: int = 2
    business_schema_version: int = 6

    def __post_init__(self):
        if (type(self.business_schema_version) is not int or self.business_schema_version != 6
                or type(self.input_limit_version) is not int or self.input_limit_version != 2):
            raise BoundaryError('PERSISTENT_BINDING_INVALID')
        _OpsBindingV2(self.pair_id,self.descriptor_sha256,self.logical_identity,2,5)


@dataclass(frozen=True, slots=True)
class _OpsBindingSchema6(_OpsBindingSchema6Candidate):
    """Explicit managed format. All existing lease and evidence checks still apply."""


@dataclass(frozen=True, slots=True)
class _OpsBindingSchema7Candidate(_OpsBindingV2):
    """Fresh physical format for durable request provenance; no owner admission."""
    input_limit_version: int = 2
    business_schema_version: int = 7

    def __post_init__(self):
        if (type(self.business_schema_version) is not int or self.business_schema_version != 7
                or type(self.input_limit_version) is not int or self.input_limit_version != 2):
            raise BoundaryError('PERSISTENT_BINDING_INVALID')
        _OpsBindingV2(self.pair_id,self.descriptor_sha256,self.logical_identity,2,5)


@dataclass(frozen=True, slots=True)
class _OpsBindingSchema7(_OpsBindingSchema7Candidate):
    """Explicit fresh managed format; no migration and no RAW recovery change."""


_MANAGED_OPS_BINDINGS = (_OpsBindingV2, _OpsBindingSchema6, _OpsBindingSchema7)


def _ops_binding(pair_id, descriptor_sha256, logical_identity, input_limit_version, business_schema_version):
    cls = {6:_OpsBindingSchema6,7:_OpsBindingSchema7}.get(business_schema_version,_OpsBindingV2)
    return cls(pair_id, descriptor_sha256, logical_identity, input_limit_version, business_schema_version)


OPS_SCHEMA6_BINDING_DDL = (OPS_SCHEMA5_BINDING_DDL[0].replace('business_schema_version=5', 'business_schema_version=6'),
                           *OPS_SCHEMA5_BINDING_DDL[1:])


def _verify_ops_v2_binding(sql, binding):
    if type(binding) not in _MANAGED_OPS_BINDINGS:
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    _verify_ops_binding_rows(sql,binding)


def _verify_ops_schema6_binding(sql,binding):
    if type(binding) not in (_OpsBindingSchema6,_OpsBindingSchema6Candidate,_OpsBindingSchema7) or binding.business_schema_version not in (6,7):
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    _verify_ops_binding_rows(sql,binding)


def _verify_ops_schema6_candidate(sql,binding):
    if type(binding) is not _OpsBindingSchema6Candidate:
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    _verify_ops_binding_rows(sql,binding)


def _verify_ops_binding_rows(sql,binding):
    scope=sql.execute('SELECT * FROM workflow_runtime_scope')[0]
    if (sql.execute('SELECT * FROM persistent_binding')[0] != [binding.row] or
            sql.execute('SELECT singleton,identity,generation FROM db_identity')[0] != [(1,binding.logical_identity,1)] or
            len(scope)!=1 or len(scope[0])!=3 or scope[0][:2]!=(1,binding.descriptor_sha256)):
        raise BoundaryError('PERSISTENT_BINDING_MISMATCH')
    from ._ledger_fence import _parse_effect
    _parse_effect(scope[0][2])


OPS_SCHEMA7_BINDING_DDL = (OPS_SCHEMA6_BINDING_DDL[0].replace('business_schema_version=6', 'business_schema_version=7'),
                           *OPS_SCHEMA6_BINDING_DDL[1:])


def _verify_ops_schema7_candidate(sql,binding):
    if type(binding) is not _OpsBindingSchema7Candidate:
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    _verify_ops_binding_rows(sql,binding)
