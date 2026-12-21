"""DATA-03-IMP-03: internal product master, disposable synthetic scope only.

No path/connection input, external IDs, retry or operational attach.
Trusted internal SQL uses the existing database executor; only this registration
service owns writes. The repository exposes materialized read-only DTOs.
"""
from dataclasses import dataclass, replace
from functools import lru_cache as _lru_cache
import sqlite3 as _sqlite3
import json
from uuid import uuid4

from .database import DisposableDatabase, DbState, DbResult
from .operation_store import _canonical, _digest, _now
from ._db_boundary import BoundaryError
from .product_packing import (PackSpec, FreightRule, FreightContract, ItemPacking, PackingSnapshot)

_MAX = 2**63 - 1
# Synthetic test batch bound, NOT an approved operational workload limit.
_TEST_BATCH = 256
_SCHEMA_VERSION = 3
_CODE_GUIDANCE = '상품코드는 대소문자, 공백, 기호, 앞자리 0을 포함해 정확히 일치해야 합니다.'

_SCHEMA = (
    """CREATE TABLE db_identity(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        identity TEXT NOT NULL, generation INTEGER NOT NULL CHECK(generation=1),
        schema_version INTEGER NOT NULL CHECK(schema_version=3),
        kind TEXT NOT NULL CHECK(kind='SYNTHETIC_PRODUCT_MASTER')) STRICT""",
    """CREATE TABLE packing_groups(packing_group_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(packing_group_id>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), group_name TEXT NOT NULL CHECK(length(trim(group_name))>0), is_active INTEGER NOT NULL CHECK(is_active IN (0,1))) STRICT""",
    """CREATE TABLE physical_items(item_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(item_id>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), item_name TEXT NOT NULL CHECK(length(trim(item_name))>0),
        base_unit TEXT NOT NULL CHECK(length(trim(base_unit))>0),
        display_order INTEGER NOT NULL CHECK(display_order>=0),
        is_active INTEGER NOT NULL CHECK(is_active IN (0,1)),
        packing_group_id INTEGER REFERENCES packing_groups(packing_group_id),
        manufacturer_box_qty INTEGER CHECK(manufacturer_box_qty>0), max_pack_qty INTEGER CHECK(max_pack_qty>0),
        width_mm INTEGER CHECK(width_mm>0), length_mm INTEGER CHECK(length_mm>0), height_mm INTEGER CHECK(height_mm>0),
        weight_g INTEGER CHECK(weight_g>0), invoice_name TEXT, checklist_name TEXT, category TEXT, storage_location TEXT) STRICT""",
    """CREATE TABLE sales_products(sales_product_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(sales_product_id>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), product_name TEXT NOT NULL CHECK(length(trim(product_name))>0),
        is_active INTEGER NOT NULL CHECK(is_active IN (0,1)),
        is_sealed INTEGER NOT NULL CHECK(is_sealed IN (0,1))) STRICT""",
    """CREATE TABLE sales_product_components(sales_product_id INTEGER NOT NULL REFERENCES sales_products(sales_product_id),
        item_id INTEGER NOT NULL REFERENCES physical_items(item_id),
        quantity INTEGER NOT NULL CHECK(quantity>0), PRIMARY KEY(sales_product_id,item_id)) STRICT, WITHOUT ROWID""",
    """CREATE TABLE product_codes(code TEXT COLLATE BINARY NOT NULL PRIMARY KEY CHECK(length(trim(code))>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), sales_product_id INTEGER NOT NULL REFERENCES sales_products(sales_product_id),
        is_active INTEGER NOT NULL CHECK(is_active IN (0,1))) STRICT, WITHOUT ROWID""",
    """CREATE TABLE master_revisions(revision_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(revision_id>0),
        change_id TEXT NOT NULL UNIQUE, recorded_at TEXT NOT NULL, actor_ref TEXT NOT NULL,
        reason TEXT NOT NULL, changes_json TEXT NOT NULL CHECK(json_valid(changes_json)),
        format_version INTEGER NOT NULL CHECK(format_version=1)) STRICT""",
    """CREATE TABLE packaging_materials(material_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(material_id>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), material_name TEXT NOT NULL CHECK(length(trim(material_name))>0), material_type TEXT NOT NULL CHECK(length(trim(material_type))>0),
        width_mm INTEGER CHECK(width_mm>0), length_mm INTEGER CHECK(length_mm>0), height_mm INTEGER CHECK(height_mm>0),
        unit_cost_won INTEGER CHECK(unit_cost_won>=0), is_active INTEGER NOT NULL CHECK(is_active IN (0,1))) STRICT""",
    """CREATE TABLE packing_specs(item_id INTEGER NOT NULL REFERENCES physical_items(item_id), pack_qty INTEGER NOT NULL CHECK(pack_qty>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), is_packable INTEGER NOT NULL CHECK(is_packable IN (0,1)), width_mm INTEGER CHECK(width_mm>0), length_mm INTEGER CHECK(length_mm>0),
        height_mm INTEGER CHECK(height_mm>0), weight_g INTEGER CHECK(weight_g>0), invoice_name TEXT, checklist_name TEXT,
        recommended_material_id INTEGER REFERENCES packaging_materials(material_id), PRIMARY KEY(item_id,pack_qty)) STRICT, WITHOUT ROWID""",
    """CREATE TABLE freight_contracts(contract_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(contract_id>0),
        carrier_code TEXT NOT NULL CHECK(length(trim(carrier_code))>0), size_deduction_mm INTEGER NOT NULL CHECK(size_deduction_mm>=0),
        max_size_mm INTEGER NOT NULL CHECK(max_size_mm>size_deduction_mm), max_weight_g INTEGER CHECK(max_weight_g>0),
        default_band_code TEXT NOT NULL, is_sealed INTEGER NOT NULL CHECK(is_sealed IN (0,1)),
        FOREIGN KEY(contract_id,default_band_code) REFERENCES freight_bands(contract_id,band_code) DEFERRABLE INITIALLY DEFERRED) STRICT""",
    """CREATE TABLE freight_bands(contract_id INTEGER NOT NULL REFERENCES freight_contracts(contract_id), band_code TEXT NOT NULL,
        upper_adjusted_mm INTEGER NOT NULL CHECK(upper_adjusted_mm>0), PRIMARY KEY(contract_id,band_code),
        UNIQUE(contract_id,upper_adjusted_mm)) STRICT, WITHOUT ROWID""",
    """CREATE TABLE freight_rules(contract_id INTEGER NOT NULL REFERENCES freight_contracts(contract_id),
        item_id INTEGER NOT NULL REFERENCES physical_items(item_id), pack_qty INTEGER NOT NULL CHECK(pack_qty>0),
        row_version INTEGER NOT NULL DEFAULT 1 CHECK(row_version>0), calculation_mode TEXT NOT NULL CHECK(calculation_mode IN ('MANUAL','AUTO')), manual_band_code TEXT,
        CHECK(calculation_mode<>'MANUAL' OR manual_band_code IS NOT NULL),
        FOREIGN KEY(contract_id,manual_band_code) REFERENCES freight_bands(contract_id,band_code),
        PRIMARY KEY(contract_id,item_id,pack_qty)) STRICT, WITHOUT ROWID""",
    """CREATE TABLE operation_registry(request_key TEXT COLLATE BINARY PRIMARY KEY NOT NULL,
        plan_version INTEGER NOT NULL CHECK(plan_version=1), plan_json TEXT NOT NULL CHECK(json_valid(plan_json)),
        plan_sha256 TEXT NOT NULL, result_json TEXT NOT NULL CHECK(json_valid(result_json)), result_sha256 TEXT NOT NULL,
        recorded_at TEXT NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('CHANGED','NOOP','REJECTED')),
        changed_revision_id INTEGER UNIQUE REFERENCES master_revisions(revision_id),
        CHECK((outcome='CHANGED')=(changed_revision_id IS NOT NULL))) STRICT, WITHOUT ROWID""",
    'CREATE INDEX component_item_idx ON sales_product_components(item_id,sales_product_id)',
    'CREATE INDEX code_product_idx ON product_codes(sales_product_id)',
    # Explicit collision guards also work when recursive_triggers is OFF.
    # No update/delete APIs in this increment: reject all edits except sealing.
    """CREATE TRIGGER contract_initial_state BEFORE INSERT ON freight_contracts
        WHEN NEW.is_sealed<>0 BEGIN SELECT RAISE(ABORT,'CONTRACT_MUST_START_UNSEALED'); END""",
    """CREATE TRIGGER contract_seal_only BEFORE UPDATE ON freight_contracts
        WHEN OLD.is_sealed<>0 OR NEW.is_sealed<>1 OR NEW.contract_id<>OLD.contract_id
          OR NEW.carrier_code<>OLD.carrier_code OR NEW.size_deduction_mm<>OLD.size_deduction_mm
          OR NEW.max_size_mm<>OLD.max_size_mm OR NEW.max_weight_g IS NOT OLD.max_weight_g
          OR NEW.default_band_code<>OLD.default_band_code
          OR NOT EXISTS(SELECT 1 FROM freight_bands WHERE contract_id=OLD.contract_id AND band_code=OLD.default_band_code)
          OR (SELECT MAX(upper_adjusted_mm) FROM freight_bands WHERE contract_id=OLD.contract_id)<>OLD.max_size_mm-OLD.size_deduction_mm
        BEGIN SELECT RAISE(ABORT,'INVALID_CONTRACT_SEAL'); END""",
    """CREATE TRIGGER band_requires_open_contract BEFORE INSERT ON freight_bands
        WHEN NOT EXISTS(SELECT 1 FROM freight_contracts WHERE contract_id=NEW.contract_id AND is_sealed=0)
        BEGIN SELECT RAISE(ABORT,'CONTRACT_NOT_OPEN'); END""",
    """CREATE TRIGGER rule_requires_sealed_contract BEFORE INSERT ON freight_rules
        WHEN NOT EXISTS(SELECT 1 FROM freight_contracts WHERE contract_id=NEW.contract_id AND is_sealed=1)
        BEGIN SELECT RAISE(ABORT,'CONTRACT_NOT_SEALED'); END""",
    """CREATE TRIGGER product_initial_state BEFORE INSERT ON sales_products
        WHEN NEW.is_sealed<>0 BEGIN SELECT RAISE(ABORT,'PRODUCT_MUST_START_UNSEALED'); END""",
    """CREATE TRIGGER component_insert_sealed BEFORE INSERT ON sales_product_components
        WHEN NOT EXISTS(SELECT 1 FROM sales_products WHERE sales_product_id=NEW.sales_product_id AND is_sealed=0)
        BEGIN SELECT RAISE(ABORT,'COMPONENT_PARENT_NOT_OPEN'); END""",
    """CREATE TRIGGER code_requires_seal BEFORE INSERT ON product_codes
        WHEN NOT EXISTS(SELECT 1 FROM sales_products WHERE sales_product_id=NEW.sales_product_id AND is_sealed=1)
        BEGIN SELECT RAISE(ABORT,'CODE_REQUIRES_SEAL'); END""",
)


def _schema_statements():
    yield from _SCHEMA
    for table, predicate in (
        ('db_identity', 'singleton=NEW.singleton'),
        ('packing_groups', 'packing_group_id=NEW.packing_group_id'),
        ('packaging_materials', 'material_id=NEW.material_id'),
        ('packing_specs', 'item_id=NEW.item_id AND pack_qty=NEW.pack_qty'),
        ('freight_contracts', 'contract_id=NEW.contract_id'),
        ('freight_bands', 'contract_id=NEW.contract_id AND (band_code=NEW.band_code OR upper_adjusted_mm=NEW.upper_adjusted_mm)'),
        ('freight_rules', 'contract_id=NEW.contract_id AND item_id=NEW.item_id AND pack_qty=NEW.pack_qty'),
        ('physical_items', 'item_id=NEW.item_id'),
        ('sales_products', 'sales_product_id=NEW.sales_product_id'),
        ('sales_product_components', 'sales_product_id=NEW.sales_product_id AND item_id=NEW.item_id'),
        ('product_codes', 'code=NEW.code'),
        ('master_revisions', 'revision_id=NEW.revision_id OR change_id=NEW.change_id'),
        ('operation_registry', 'request_key=NEW.request_key OR changed_revision_id=NEW.changed_revision_id'),
    ):
        yield f"CREATE TRIGGER {table}_no_replace BEFORE INSERT ON {table} WHEN EXISTS(SELECT 1 FROM {table} WHERE {predicate}) BEGIN SELECT RAISE(ABORT,'RESERVED_KEY'); END"
        yield f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table} BEGIN SELECT RAISE(ABORT,'DELETE_NOT_ALLOWED'); END"
        if table in _EDIT_FIELDS:
            yield from _edit_triggers(table)
        elif table != 'freight_contracts':
            yield f"CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table} BEGIN SELECT RAISE(ABORT,'UPDATE_NOT_ALLOWED'); END"


def _text(value):
    if type(value) is not str or not value.strip() or '\x00' in value:
        raise ValueError('INVALID_TEXT')
    # Reject strings that cannot round-trip through SQLite UTF-8.
    value.encode('utf-8', errors='strict')
    return value


def _code(value):
    return _text(value)  # Never normalize or coerce, including leading spaces.


def _int(value, minimum=1):
    if type(value) is not int or not minimum <= value <= _MAX:
        raise ValueError('INVALID_INTEGER')
    return value


def _flag(value):
    if type(value) is not bool:
        raise ValueError('INVALID_FLAG')
    return int(value)


def _optional(value, validate):
    return None if value is None else validate(value)


def _dimensions(values):
    if type(values) is not tuple or len(values) != 3:
        raise ValueError('INVALID_DIMENSIONS')
    return tuple(_optional(v, _int) for v in values)


def _bands(values, default, deduction, maximum, *, bounded=True):
    if type(bounded) is not bool or type(values) is not tuple or not values or (bounded and len(values)>_TEST_BATCH):
        raise ValueError('INVALID_SYNTHETIC_BANDS')
    if any(type(v) is not tuple or len(v)!=2 for v in values):
        raise ValueError('INVALID_BAND')
    bands = tuple(sorted(((_text(c),_int(n)) for c,n in values),key=lambda x:x[1]))
    if len({c for c,n in bands})!=len(bands) or len({n for c,n in bands})!=len(bands) or default not in {c for c,n in bands} or bands[-1][1]+deduction!=maximum:
        raise ValueError('INVALID_CONTRACT_BANDS')
    return bands


def _insert_record(sql, table, fields, auto_key=None):
    # Only internal constant table/column names, bound values. Reuse _one.
    columns = ','.join(fields)
    markers = ','.join('?' for _ in fields)
    _one(sql,f'INSERT INTO {table}({columns}) VALUES({markers})',tuple(fields.values()))
    if auto_key:
        entity_id = sql.execute('SELECT last_insert_rowid()')[0][0][0]
        record = {auto_key:entity_id, **fields}
        rows = sql.execute(f'SELECT {",".join(record)} FROM {table} WHERE {auto_key}=?',(entity_id,))[0]
    else:
        record = fields
        entity_id = fields.get('item_id',fields.get('contract_id'))
        # New row exact-value check; key collisions are separately prevented.
        rows = sql.execute(f'SELECT {columns} FROM {table} WHERE '+ ' AND '.join(f'{c} IS ?' for c in fields),tuple(fields.values()))[0]
    if rows != [tuple(record.values())]:
        raise BoundaryError('NEW_RECORD_POST_STATE_MISMATCH')
    return entity_id, {'table':table,'before':None,'after':record}


def _bounded_master(owner):
    from ._persistent_schema import _Binding
    binding=getattr(owner,'_persistent_binding',None)
    return not (type(binding) is _Binding and binding.role=='MASTER' and binding.input_limit_version==2)


def _components(values,*,bounded=True):
    if type(bounded) is not bool or type(values) is not tuple or not values or (bounded and len(values)>_TEST_BATCH):
        raise ValueError('INVALID_SYNTHETIC_COMPONENTS')
    result = []
    for pair in values:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError('INVALID_COMPONENT')
        result.append((_int(pair[0]), _int(pair[1])))
    if len({i for i, _ in result}) != len(result):
        raise ValueError('DUPLICATE_COMPONENT_ITEM')
    return tuple(sorted(result))


def _one(sql, statement, args=()):
    rows, count = sql.execute(statement, args)
    if count != 1:
        raise BoundaryError('UNEXPECTED_ROWCOUNT')
    return rows


def _identity(sql, identity):
    if sql.execute('SELECT singleton,identity,generation,schema_version,kind FROM db_identity')[0] != [(1,identity,1,_SCHEMA_VERSION,'SYNTHETIC_PRODUCT_MASTER')]:
        raise BoundaryError('MASTER_IDENTITY_MISMATCH')


def _revision(sql):
    return sql.execute('SELECT COALESCE(MAX(revision_id),0) FROM master_revisions')[0][0][0]


def _composition(sql, product_id):
    return tuple(sql.execute('SELECT item_id,quantity FROM sales_product_components WHERE sales_product_id=? ORDER BY item_id',(product_id,))[0])


def _matching_products(sql,composition):
    candidates=sql.execute('SELECT sales_product_id FROM sales_product_components WHERE item_id=?',(composition[0][0],))[0]
    return [p for (p,) in candidates if _composition(sql,p)==composition]


def _no_unsealed(sql):
    if sql.execute('SELECT 1 FROM sales_products WHERE is_sealed<>1 LIMIT 1')[0]:
        raise BoundaryError('UNSEALED_PRODUCT')
    if sql.execute('SELECT 1 FROM freight_contracts WHERE is_sealed<>1 LIMIT 1')[0]:
        raise BoundaryError('UNSEALED_CONTRACT')


@dataclass(frozen=True, slots=True)
class Registration:
    entity_id: int
    revision_id: int
    changed: bool


@dataclass(frozen=True, slots=True)
class Component:
    item_id: int
    item_name: str
    base_unit: str
    quantity: int
    display_order: int


@dataclass(frozen=True, slots=True)
class CodeLookup:
    code: str | None
    status: str
    sales_product_id: int | None = None
    product_name: str | None = None
    components: tuple[Component, ...] = ()
    guidance: str = ''


@dataclass(frozen=True, slots=True)
class MasterSnapshot:
    identity: str
    generation: int
    schema_version: int
    revision_id: int
    results: tuple[CodeLookup, ...]
    packing: PackingSnapshot | None = None


class SyntheticProductMaster:
    """Trusted fixture owner and new-registration service; never an operational API."""
    def __init__(self):
        self._db = DisposableDatabase()
        self._identity = uuid4().hex
        self._init_attempted = self._ready = False
        self._integrity_hold = False
        self._pending = None

    def initialize(self):
        self._db._check_owner()
        if self._init_attempted:
            raise BoundaryError('INITIALIZATION_ALREADY_ATTEMPTED')
        self._init_attempted = True
        def create(sql):
            for ddl in _schema_statements():
                sql.execute(ddl)
            _one(sql, 'INSERT INTO db_identity VALUES(1,?,1,?,\'SYNTHETIC_PRODUCT_MASTER\')', (self._identity,_SCHEMA_VERSION))
            _identity(sql, self._identity)
        result = self._db._run(create)
        self._ready = result.ok
        return result

    def _check(self):
        self._db._check_owner()
        if self._integrity_hold:
            raise BoundaryError('MASTER_INTEGRITY_HELD')
        if not self._ready:
            raise BoundaryError('MASTER_NOT_READY')

    def _fail_integrity(self, reason):
        self._integrity_hold = True
        raise BoundaryError(reason)

    def _guard_sql(self, sql):
        try:
            _identity(sql,self._identity)
            _no_unsealed(sql)
        except BoundaryError as exc:
            self._fail_integrity(str(exc))

    def _write(self, change_id, actor_ref, reason, action, *, intent=None, management=False, origin=None):
        self._check()
        change_id, actor_ref, reason = map(_text, (change_id,actor_ref,reason))
        plan = dict(identity=self._identity if not management else origin[0],
                    generation=1 if not management else origin[1],
                    schema_version=_SCHEMA_VERSION if not management else origin[2],
                    key=change_id,actor=actor_ref,reason=reason,kind='edit' if management else 'register',intent=intent)
        persistent_guard=getattr(self,'_persistent_write_guard',None)
        if persistent_guard is not None:
            persistent_guard.validate(plan)
        text = _canonical(plan)
        binding=getattr(self,'_persistent_binding',None)
        if persistent_guard is not None:
            persistent_guard.before(plan,text)
        pending = None
        def work(sql):
            nonlocal pending
            sql.execute('PRAGMA recursive_triggers=ON')
            if sql.execute('PRAGMA recursive_triggers')[0] != [(1,)]:
                raise BoundaryError('RECURSIVE_TRIGGERS_DISABLED')
            self._guard_sql(sql)
            if binding is not None:
                authority=_full_authority(self,sql,binding=binding)
                if persistent_guard is not None:
                    persistent_guard.check_prior(authority)
            if (plan['identity'],plan['generation'],plan['schema_version']) != (self._identity,1,_SCHEMA_VERSION):
                raise BoundaryError('MASTER_EXPECTED_IDENTITY_MISMATCH')
            old = _receipt(self,sql,change_id)
            if old is not None:
                if not management:
                    raise BoundaryError('CHANGE_ID_ALREADY_USED')
                if old[0]!=text:
                    raise BoundaryError('PLAN_CONFLICT')
                pending=(text,old[1],True,None,None)
                if persistent_guard is not None:
                    persistent_guard.expected=authority
                return _management_result(old[1])
            revision_before = _revision(sql)
            register_before = None if management or intent is None else _registration_context(sql,intent)
            if management:
                outcome, message, before, after, changes = action(sql)
                entity_id=None
            else:
                entity_id,changes = action(sql)
                _no_unsealed(sql)
                outcome,message = ('CHANGED' if changes else 'NOOP'),None
                before,after = _registration_evidence(sql,intent,entity_id,changes)
            _no_unsealed(sql)
            recorded_at = _now()
            if changes:
                payload = _canonical(changes)
                _one(sql, 'INSERT INTO master_revisions(change_id,recorded_at,actor_ref,reason,changes_json,format_version) VALUES(?,?,?,?,?,1)', (change_id,recorded_at,actor_ref,reason,payload))
            revision_after = _revision(sql)
            body = dict(outcome=outcome,message=message,entity_id=entity_id,revision_before=revision_before,
                        revision_id=revision_after,before=before,after=after,changes=changes,recorded_at=recorded_at)
            encoded=_canonical(body)
            _one(sql, 'INSERT INTO operation_registry VALUES(?,1,?,?,?,?,?,?,?)',
                 (change_id,text,_digest(text),encoded,_digest(encoded),recorded_at,outcome,revision_after if changes else None))
            if _canonical(_receipt(self,sql,change_id))!=_canonical((text,json.loads(encoded))):
                self._fail_integrity('RECEIPT_POST_STATE_MISMATCH')
            if binding is not None:
                authority=_full_authority(self,sql,binding=binding)
                if persistent_guard is not None:
                    persistent_guard.expected=authority
            register_after=None if management else _registration_context(sql,intent)
            pending=(text,json.loads(encoded),False,register_before,register_after)
            return _management_result(body) if management else Registration(entity_id,revision_after,bool(changes))
        result = self._db._run(work)
        if result.state is DbState.UNKNOWN and self._db._commit_ticket is not None and pending is not None:
            self._pending=(change_id,self._db._commit_ticket,pending)
        if persistent_guard is not None:
            persistent_guard.after(result)
        return result if result.ok or result.value is None else replace(result,value=None)

    def edit(self, *, origin, edits=(), code_changes=(), change_id, actor_ref, reason):
        """Fixed domain edit command; no caller SQL, no retry or operational path."""
        origin=_origin(origin)
        intent=_edit_intent(edits,code_changes,bounded=_bounded_master(self))
        def action(sql):
            before=_edit_snapshot(sql,intent)
            try:
                outcome,message,after,changes=_evaluate_edit(intent,before)
            except (ValueError,TypeError,KeyError,IndexError):
                self._fail_integrity('MANAGEMENT_ROW_EVIDENCE_MISMATCH')
            if outcome=='CHANGED':
                _apply_edits(sql,before,after)
                if _canonical(_edit_snapshot(sql,intent))!=_canonical(after):
                    self._fail_integrity('EDIT_POST_STATE_MISMATCH')
            return outcome,message,before,after,changes
        return self._write(change_id,actor_ref,reason,action,intent=intent,management=True,origin=origin)

    def reconcile_request(self, change_id):
        """Single observation on existing CORE ticket, no replay."""
        _text(change_id)
        pending=self._pending
        if self._integrity_hold or pending is None or pending[0]!=change_id or pending[1] is not self._db._commit_ticket:
            raise BoundaryError('MASTER_RECONCILIATION_BLOCKED')
        _,ticket,(text,body,historical,registration_before,registration_after)=pending
        prior,_,rolled_back=ticket
        def observe(sql):
            self._guard_sql(sql)
            _check_integrity(self,sql)
            found=_receipt(self,sql,change_id)
            plan=json.loads(text)
            def snapshot(which):
                if _revision(sql)!=body['revision_id' if which=='after' else 'revision_before']:
                    return False
                if plan['kind']=='edit':
                    actual=_edit_snapshot(sql,plan['intent'])
                else:
                    # Auto-issued keys were proven absent by the original INSERT
                    # and collision guard. Also compare the observed allocation /
                    # composition context captured before and after the write.
                    context=registration_after if which=='after' else registration_before
                    if _canonical(_registration_context(sql,plan['intent']))!=_canonical(context): return False
                    actual=[dict(e,row=_read_row(sql,e['table'],e['key'])) for e in body[which]]
                return _canonical(actual)==_canonical(body[which])
            if _canonical(found)==_canonical((text,body)) and (historical or (not rolled_back and snapshot('after'))):
                value=_management_result(body) if plan['kind']=='edit' else Registration(body['entity_id'],body['revision_id'],body['outcome']=='CHANGED')
                return ('APPLIED',value)
            if found is None and rolled_back and not historical and snapshot('before'):
                return ('NOT_APPLIED',None)
            self._fail_integrity('RECONCILIATION_EVIDENCE_UNCONFIRMED')
        observation=self._db._run(observe,_reconcile_ticket=ticket)
        self._pending=None
        if not observation.ok:
            return MasterReconciliation(DbState.UNKNOWN,prior,observation)
        state,value=observation.value
        try:
            self._db._accept_reconciliation(observation)
        except Exception:
            self._integrity_hold=True
            return MasterReconciliation(DbState.UNKNOWN,prior,observation)
        return MasterReconciliation(DbState(state),prior,observation,value)

    def _register_new(self, table, fields, auto_key, change_id, actor_ref, reason):
        def action(sql):
            entity_id, change = _insert_record(sql,table,fields,auto_key)
            return entity_id,[change]
        return self._write(change_id,actor_ref,reason,action,intent=dict(table=table,fields=fields))

    def register_item(self, *, item_name, base_unit, change_id, actor_ref, reason, display_order=0, is_active=True,
                      packing_group_id=None, manufacturer_box_qty=None, max_pack_qty=None, dimensions_mm=(None,None,None),
                      weight_g=None, invoice_name=None, checklist_name=None, category=None, storage_location=None):
        w,l,h = _dimensions(dimensions_mm)
        fields = dict(item_name=_text(item_name),base_unit=_text(base_unit),display_order=_int(display_order,0),is_active=_flag(is_active),
            packing_group_id=_optional(packing_group_id,_int),manufacturer_box_qty=_optional(manufacturer_box_qty,_int),
            max_pack_qty=_optional(max_pack_qty,_int),width_mm=w,length_mm=l,height_mm=h,weight_g=_optional(weight_g,_int),
            invoice_name=_optional(invoice_name,_text),checklist_name=_optional(checklist_name,_text),category=_optional(category,_text),
            storage_location=_optional(storage_location,_text))
        return self._register_new('physical_items',fields,'item_id',change_id,actor_ref,reason)

    def register_packing_group(self, *, group_name, change_id, actor_ref, reason, is_active=True):
        return self._register_new('packing_groups',dict(group_name=_text(group_name),is_active=_flag(is_active)),
            'packing_group_id',change_id,actor_ref,reason)

    def register_material(self, *, material_name, material_type, change_id, actor_ref, reason,
                          dimensions_mm=(None,None,None), unit_cost_won=None, is_active=True):
        w,l,h = _dimensions(dimensions_mm)
        fields = dict(material_name=_text(material_name),material_type=_text(material_type),width_mm=w,length_mm=l,height_mm=h,
            unit_cost_won=_optional(unit_cost_won,lambda v:_int(v,0)),is_active=_flag(is_active))
        return self._register_new('packaging_materials',fields,'material_id',change_id,actor_ref,reason)

    def register_pack_spec(self, *, item_id, pack_qty, is_packable, change_id, actor_ref, reason,
                           dimensions_mm=(None,None,None), weight_g=None, invoice_name=None, checklist_name=None, recommended_material_id=None):
        w,l,h = _dimensions(dimensions_mm)
        fields = dict(item_id=_int(item_id),pack_qty=_int(pack_qty),is_packable=_flag(is_packable),width_mm=w,length_mm=l,height_mm=h,
            weight_g=_optional(weight_g,_int),invoice_name=_optional(invoice_name,_text),checklist_name=_optional(checklist_name,_text),
            recommended_material_id=_optional(recommended_material_id,_int))
        return self._register_new('packing_specs',fields,None,change_id,actor_ref,reason)

    def register_contract(self, *, carrier_code, size_deduction_mm, max_size_mm, default_band_code, bands,
                          change_id, actor_ref, reason, max_weight_g=None):
        # Explicit synthetic contract only. No dates or production auto-selection.
        fields = dict(carrier_code=_text(carrier_code),size_deduction_mm=_int(size_deduction_mm,0),max_size_mm=_int(max_size_mm),
            max_weight_g=_optional(max_weight_g,_int),default_band_code=_text(default_band_code),is_sealed=0)
        canonical = _bands(bands,fields['default_band_code'],fields['size_deduction_mm'],fields['max_size_mm'],bounded=_bounded_master(self))
        def action(sql):
            cid, change = _insert_record(sql,'freight_contracts',fields,'contract_id')
            changes = [change]
            for code,upper in canonical:
                _, change = _insert_record(sql,'freight_bands',dict(contract_id=cid,band_code=code,upper_adjusted_mm=upper))
                changes.append(change)
            _one(sql,'UPDATE freight_contracts SET is_sealed=1 WHERE contract_id=? AND is_sealed=0',(cid,))
            if sql.execute('SELECT is_sealed FROM freight_contracts WHERE contract_id=?',(cid,))[0]!=[(1,)]:
                raise BoundaryError('CONTRACT_POST_STATE_MISMATCH')
            changes[0]['after']['is_sealed']=1
            return cid,changes
        return self._write(change_id,actor_ref,reason,action,intent=dict(table="freight_contracts",fields=fields,bands=canonical))

    def register_freight_rule(self, *, contract_id, item_id, pack_qty, calculation_mode, change_id, actor_ref, reason,
                              manual_band_code=None):
        if type(calculation_mode) is not str or calculation_mode not in ('MANUAL','AUTO') or (calculation_mode=='MANUAL' and manual_band_code is None):
            raise ValueError('INVALID_FREIGHT_MODE')
        fields = dict(contract_id=_int(contract_id),item_id=_int(item_id),pack_qty=_int(pack_qty),calculation_mode=calculation_mode,
            manual_band_code=_optional(manual_band_code,_text))
        return self._register_new('freight_rules',fields,None,change_id,actor_ref,reason)

    def register_product(self, *, product_name, components, code, change_id, actor_ref, reason, is_active=True, code_active=True):
        name, composition, code = _text(product_name), _components(components,bounded=_bounded_master(self)), _code(code)
        active, c_active = _flag(is_active), _flag(code_active)
        def action(sql):
            for item_id,_ in composition:
                if not sql.execute('SELECT 1 FROM physical_items WHERE item_id=?',(item_id,))[0]:
                    raise BoundaryError('ITEM_NOT_FOUND')
            matches = _matching_products(sql,composition)
            if len(matches)>1:
                self._fail_integrity('AMBIGUOUS_EXISTING_COMPOSITION')
            existing_code = sql.execute('SELECT sales_product_id,is_active FROM product_codes WHERE code=?',(code,))[0]
            changes = []
            if matches:
                product_id = matches[0]
                rows = sql.execute('SELECT is_sealed,is_active FROM sales_products WHERE sales_product_id=?',(product_id,))[0]
                if len(rows)!=1 or rows[0][0]!=1:
                    raise BoundaryError('INVALID_EXISTING_PRODUCT')
                # No implicit reactivation, edit or rename of reused product.
                if rows[0][1]!=active:
                    raise BoundaryError('EXISTING_PRODUCT_STATE_CONFLICT')
            else:
                if existing_code:
                    raise BoundaryError('CODE_RESERVED')
                _one(sql,'INSERT INTO sales_products(product_name,is_active,is_sealed) VALUES(?,?,0)',(name,active))
                product_id = sql.execute('SELECT last_insert_rowid()')[0][0][0]
                for item_id,qty in composition:
                    _one(sql,'INSERT INTO sales_product_components VALUES(?,?,?)',(product_id,item_id,qty))
                if _composition(sql,product_id)!=composition:
                    raise BoundaryError('COMPOSITION_POST_STATE_MISMATCH')
                _one(sql,'UPDATE sales_products SET is_sealed=1 WHERE sales_product_id=? AND is_sealed=0',(product_id,))
                if sql.execute('SELECT product_name,is_active,is_sealed FROM sales_products WHERE sales_product_id=?',(product_id,))[0] != [(name,active,1)]:
                    raise BoundaryError('PRODUCT_POST_STATE_MISMATCH')
                changes.append({'table':'sales_products','before':None,'after':dict(sales_product_id=product_id,product_name=name,is_active=active,is_sealed=1,components=composition)})
            if existing_code:
                if existing_code!=[(product_id,c_active)]:
                    raise BoundaryError('CODE_RESERVED_OR_STATE_CONFLICT')
            else:
                _one(sql,'INSERT INTO product_codes(code,sales_product_id,is_active) VALUES(?,?,?)',(code,product_id,c_active))
                if sql.execute('SELECT sales_product_id,is_active FROM product_codes WHERE code=?',(code,))[0]!=[(product_id,c_active)]:
                    raise BoundaryError('CODE_POST_STATE_MISMATCH')
                changes.append({'table':'product_codes','before':None,'after':dict(code=code,sales_product_id=product_id,is_active=c_active)})
            return product_id,changes
        return self._write(change_id,actor_ref,reason,action,intent=dict(table="sales_products",fields=dict(product_name=name,is_active=active,code=code,code_active=c_active,components=composition)))

    def repository(self):
        self._check()
        return ProductMasterRepository(self)

    def cleanup(self):
        # Allow cleanup of an unsuccessful initialization as before; normal ready
        # masters require intact receipt/revision evidence before deletion.
        if self._ready:
            self._check()
            def verify(sql):
                self._guard_sql(sql)
                _check_integrity(self,sql)
                for (key,) in sql.execute('SELECT request_key FROM operation_registry UNION SELECT change_id FROM master_revisions')[0]:
                    _receipt(self,sql,key)
            result=self._db._run(verify,read_only=True)
            if not result.ok:
                raise BoundaryError(result.error or 'MASTER_CLEANUP_EVIDENCE_UNCONFIRMED')
        self._db.cleanup()


class ProductMasterRepository:
    """Internal-only code lookup. Not a dispatch eligibility or external-ID API."""
    def __init__(self, owner):
        if type(owner) is not SyntheticProductMaster:
            raise TypeError('SYNTHETIC_MASTER_REQUIRED')
        owner._check()
        self._owner = owner

    def read_management(self, targets):
        self._owner._check()
        if type(targets) is not tuple or not targets or (_bounded_master(self._owner) and len(targets)>_TEST_BATCH):
            raise ValueError('INVALID_MANAGEMENT_TARGETS')
        keys=tuple(_target(t) for t in targets)
        if len(set(keys))!=len(keys):
            raise ValueError('DUPLICATE_TARGET')
        def read(sql):
            self._owner._guard_sql(sql)
            binding=getattr(self._owner,'_persistent_binding',None)
            if binding is not None:
                authority=_full_authority(self._owner,sql,binding=binding)
                expected=getattr(self._owner,'_persistent_read_evidence',None)
                if expected is not None and (authority.digest,authority.revision)!=expected:
                    self._owner._fail_integrity('PERSISTENT_MASTER_READ_EVIDENCE_MISMATCH')
            rows=[]
            for table,key in keys:
                row=_read_row(sql,table,key)
                try: _validate_edit_row(table,list(key),row)
                except (ValueError,TypeError,KeyError,IndexError): self._owner._fail_integrity('MANAGEMENT_ROW_EVIDENCE_MISMATCH')
                rows.append(ManagementRow(table,key,None if row is None else tuple(sorted(row.items()))))
            rows=tuple(rows)
            return ManagementSnapshot((self._owner._identity,1,_SCHEMA_VERSION),_revision(sql),rows)
        result=self._owner._db._run(read,read_only=True)
        return result if result.ok or result.value is None else replace(result,value=None)

    def read_codes(self, codes, *, contract_id=None):
        self._owner._check()
        if type(codes) is not tuple or (_bounded_master(self._owner) and len(codes)>_TEST_BATCH):
            raise ValueError('INVALID_SYNTHETIC_BATCH')
        contract_id = _optional(contract_id,_int)
        def read(sql):
            self._owner._guard_sql(sql)
            binding=getattr(self._owner,'_persistent_binding',None)
            if binding is not None:
                authority=_full_authority(self._owner,sql,binding=binding)
                expected=getattr(self._owner,'_persistent_read_evidence',None)
                if expected is not None and (authority.digest,authority.revision)!=expected:
                    self._owner._fail_integrity('PERSISTENT_MASTER_READ_EVIDENCE_MISMATCH')
            return _read_codes_snapshot(sql,self._owner._identity,codes,contract_id,bounded=_bounded_master(self._owner))
        result = self._owner._db._run(read,read_only=True)
        # Never expose an apparently usable snapshot after a cleanup failure.
        if not result.ok and result.value is not None:
            return replace(result,value=None)
        return result



def _key_chunks(sql, keys, *, fixed=0):
    """Technical SQLite parameter capacity, not a business batch limit."""
    if not keys:
        return
    usable=sql._variable_limit()-fixed
    if usable<1:
        raise BoundaryError('MASTER_SQL_VARIABLE_LIMIT')
    for start in range(0,len(keys),usable):
        yield tuple(keys[start:start+usable])


def _read_codes_snapshot(sql,identity,codes,contract_id,*,revision=None,bounded=True):
    """Shared existing exact-code and packing query, including history checks."""
    if type(bounded) is not bool:
        raise ValueError('INVALID_MASTER_READ_POLICY')
    # preserve valid exact text, reject malformed types; never coerce.
    keys = []
    for code in codes:
        try:
            keys.append((_code(code),None))
        except (ValueError,UnicodeError):
            status = 'MISSING_CODE' if code is None or (type(code) is str and not code.strip()) else 'INVALID_CODE'
            keys.append((code if type(code) is str else None,status))
    unique = tuple(dict.fromkeys(code for code,status in keys if status is None))
    rev = _revision(sql) if revision is None else revision
    groups = {}
    for chunk in _key_chunks(sql,unique):
        placeholders = ','.join('?' for _ in chunk)
        rows = sql.execute(f'''SELECT c.code,c.is_active,c.sales_product_id,p.product_name,p.is_active,p.is_sealed,
                s.item_id,s.quantity,i.item_id,i.item_name,i.base_unit,i.display_order,i.is_active
            FROM product_codes c LEFT JOIN sales_products p ON p.sales_product_id=c.sales_product_id
            LEFT JOIN sales_product_components s ON s.sales_product_id=p.sales_product_id
            LEFT JOIN physical_items i ON i.item_id=s.item_id
            WHERE c.code IN ({placeholders}) ORDER BY c.code,s.item_id''', chunk)[0]
        for row in rows:
            groups.setdefault(row[0],[]).append(row)
    results = []
    for code,status in keys:
        if status:
            results.append(CodeLookup(code,status,guidance=_CODE_GUIDANCE)); continue
        rows = groups.get(code)
        if not rows:
            results.append(CodeLookup(code,'UNREGISTERED_CODE',guidance=_CODE_GUIDANCE)); continue
        _,ca,pid,name,pa,sealed,*_ = rows[0]
        components = []
        if ca!=1: status='INACTIVE_CODE'
        elif sealed!=1: status='INVALID_PRODUCT'
        elif pa!=1: status='INACTIVE_PRODUCT'
        else:
            seen=set()
            for row in rows:
                _,_,_,_,_,_,sid,qty,iid,iname,unit,order,ia=row
                try:
                    if sid!=iid or sid in seen: raise ValueError('INVALID_COMPONENT')
                    _int(iid); _int(qty); _text(iname); _text(unit); _int(order,0)
                    _text(name); _int(pid)
                    if ia not in (0,1): raise ValueError('INVALID_ACTIVE')
                except (ValueError,UnicodeError):
                    status='INVALID_COMPOSITION'; break
                if ia==0: status='INACTIVE_ITEM'; break
                seen.add(sid)
                components.append(Component(iid,iname,unit,qty,order))
        results.append(CodeLookup(code,status or 'FOUND',pid,name,tuple(components) if not status else ()))
    packing = None if contract_id is None else _read_packing(sql, contract_id, results, bounded=bounded)
    return MasterSnapshot(identity,1,_SCHEMA_VERSION,rev,tuple(results),packing)

def _read_packing(sql, contract_id, results, *, bounded=True):
    if type(bounded) is not bool:
        raise ValueError('INVALID_MASTER_READ_POLICY')
    rows = sql.execute('SELECT carrier_code,size_deduction_mm,max_size_mm,max_weight_g,default_band_code FROM freight_contracts WHERE contract_id=? AND is_sealed=1',(contract_id,))[0]
    if len(rows)!=1:
        raise BoundaryError('SYNTHETIC_CONTRACT_NOT_FOUND')
    carrier,deduction,maximum,weight,default = rows[0]
    suffix=' LIMIT ?' if bounded else ''
    band_args=(contract_id,_TEST_BATCH+1) if bounded else (contract_id,)
    bands = _bands(tuple(sql.execute('SELECT band_code,upper_adjusted_mm FROM freight_bands WHERE contract_id=? ORDER BY upper_adjusted_mm'+suffix,band_args)[0]),default,deduction,maximum,bounded=bounded)
    contract = FreightContract(contract_id,carrier,deduction,maximum,weight,default,bands)
    item_ids = sorted({c.item_id for r in results if r.status=='FOUND' for c in r.components})
    if bounded and len(item_ids)>_TEST_BATCH:
        raise BoundaryError('SYNTHETIC_ITEM_BATCH_LIMIT')
    if not item_ids:
        return PackingSnapshot(contract,())
    bases, raw_specs, raw_rules = [], [], []
    for chunk in _key_chunks(sql,item_ids):
        placeholders = ','.join('?' for _ in chunk)
        bases.extend(sql.execute(f"""SELECT item_id,manufacturer_box_qty,max_pack_qty,invoice_name,checklist_name,
            packing_group_id,width_mm,length_mm,height_mm,weight_g,category,storage_location FROM physical_items
            WHERE item_id IN ({placeholders}) ORDER BY item_id""",chunk)[0])
    if [r[0] for r in bases]!=item_ids:
        raise BoundaryError('PACKING_ITEM_SET_MISMATCH')
    # Both policies use the same SQL snapshot and exact ordered keys. Only
    # the explicitly bounded fixture mode applies a row/count cap.
    for chunk in _key_chunks(sql,item_ids,fixed=1 if bounded else 0):
        placeholders = ','.join('?' for _ in chunk)
        row_limit = len(chunk)*_TEST_BATCH+1
        args=(*chunk,row_limit) if bounded else chunk
        rows = sql.execute(f"""SELECT s.item_id,s.pack_qty,s.is_packable,s.width_mm,s.length_mm,s.height_mm,s.weight_g,s.invoice_name,s.checklist_name,
            m.material_id,m.material_name FROM packing_specs s LEFT JOIN packaging_materials m ON m.material_id=s.recommended_material_id AND m.is_active=1
            WHERE s.item_id IN ({placeholders}) ORDER BY s.item_id,s.pack_qty"""+suffix,args)[0]
        if bounded and len(rows)>=row_limit:
            raise BoundaryError('SYNTHETIC_RULE_BATCH_LIMIT')
        raw_specs.extend(rows)
    for chunk in _key_chunks(sql,item_ids,fixed=2 if bounded else 1):
        placeholders = ','.join('?' for _ in chunk)
        row_limit = len(chunk)*_TEST_BATCH+1
        args=(contract_id,*chunk,row_limit) if bounded else (contract_id,*chunk)
        rows = sql.execute(f"""SELECT item_id,pack_qty,calculation_mode,manual_band_code FROM freight_rules
            WHERE contract_id=? AND item_id IN ({placeholders}) ORDER BY item_id,pack_qty"""+suffix,args)[0]
        if bounded and len(rows)>=row_limit:
            raise BoundaryError('SYNTHETIC_RULE_BATCH_LIMIT')
        raw_rules.extend(rows)
    specs, rules = {}, {}
    for iid,q,p,w,l,h,g,inv,check,mid,mname in raw_specs:
        bucket = specs.setdefault(iid,[])
        if bounded and len(bucket)>=_TEST_BATCH:
            raise BoundaryError('SYNTHETIC_RULE_BATCH_LIMIT')
        bucket.append(PackSpec(q,bool(p),(w,l,h),g,inv,check,mid,mname))
    for iid,q,mode,manual in raw_rules:
        bucket = rules.setdefault(iid,[])
        if bounded and len(bucket)>=_TEST_BATCH:
            raise BoundaryError('SYNTHETIC_RULE_BATCH_LIMIT')
        bucket.append(FreightRule(q,mode,manual))
    items = tuple(ItemPacking(iid,manufacturer,managed,inv,check,tuple(specs.get(iid,())),tuple(rules.get(iid,())),
        group,(w,l,h),weight,category,location) for iid,manufacturer,managed,inv,check,group,w,l,h,weight,category,location in bases)
    return PackingSnapshot(contract,items)

# Management command contract. Table names and columns are fixed internally;
# callers submit only one of the supported domain targets and validated values.
_EDIT_FIELDS = {
    'physical_items': (('item_id',), dict(item_name=_text, display_order=lambda v:_int(v,0), is_active=_flag,
        packing_group_id=lambda v:_optional(v,_int), manufacturer_box_qty=lambda v:_optional(v,_int),
        max_pack_qty=lambda v:_optional(v,_int), width_mm=lambda v:_optional(v,_int), length_mm=lambda v:_optional(v,_int),
        height_mm=lambda v:_optional(v,_int), weight_g=lambda v:_optional(v,_int), invoice_name=lambda v:_optional(v,_text),
        checklist_name=lambda v:_optional(v,_text), category=lambda v:_optional(v,_text), storage_location=lambda v:_optional(v,_text))),
    'sales_products': (('sales_product_id',), dict(product_name=_text,is_active=_flag)),
    'product_codes': (('code',), dict(is_active=_flag)),
    'packing_groups': (('packing_group_id',), dict(group_name=_text,is_active=_flag)),
    'packaging_materials': (('material_id',), dict(material_name=_text,material_type=_text,
        width_mm=lambda v:_optional(v,_int),length_mm=lambda v:_optional(v,_int),height_mm=lambda v:_optional(v,_int),
        unit_cost_won=lambda v:_optional(v,lambda x:_int(x,0)),is_active=_flag)),
    'packing_specs': (('item_id','pack_qty'), dict(is_packable=_flag,width_mm=lambda v:_optional(v,_int),
        length_mm=lambda v:_optional(v,_int),height_mm=lambda v:_optional(v,_int),weight_g=lambda v:_optional(v,_int),
        invoice_name=lambda v:_optional(v,_text),checklist_name=lambda v:_optional(v,_text),recommended_material_id=lambda v:_optional(v,_int))),
    'freight_rules': (('contract_id','item_id','pack_qty'),dict(calculation_mode=lambda v:_mode(v),manual_band_code=lambda v:_optional(v,_text))),
}
_IMMUTABLE = {'physical_items':('base_unit',),'sales_products':('is_sealed',),'product_codes':('sales_product_id',)}
_EXTRA_KEYS={'freight_contracts':('contract_id',),'freight_bands':('contract_id','band_code')}
_FLAGS={'is_active','is_packable'}


def _mode(value):
    if type(value) is not str or value not in ('MANUAL','AUTO'):
        raise ValueError('INVALID_FREIGHT_MODE')
    return value


def _edit_triggers(table):
    keys,fields=_EDIT_FIELDS[table]
    yield f"CREATE TRIGGER {table}_initial_version BEFORE INSERT ON {table} WHEN NEW.row_version<>1 BEGIN SELECT RAISE(ABORT,'INVALID_INITIAL_VERSION'); END"
    same=' AND '.join(f'NEW.{c} IS OLD.{c}' for c in (*keys,*_IMMUTABLE.get(table,())))
    changed=' OR '.join(f'NEW.{c} IS NOT OLD.{c}' for c in fields)
    normal=f'({same} AND OLD.row_version<{_MAX} AND NEW.row_version=OLD.row_version+1 AND ({changed}))'
    if table=='sales_products':
        normal=f"(({normal} AND OLD.is_sealed=1) OR (OLD.is_sealed=0 AND NEW.is_sealed=1 AND NEW.sales_product_id=OLD.sales_product_id AND NEW.row_version=OLD.row_version AND NEW.product_name IS OLD.product_name AND NEW.is_active IS OLD.is_active AND EXISTS(SELECT 1 FROM sales_product_components WHERE sales_product_id=OLD.sales_product_id)))"
    yield f"CREATE TRIGGER {table}_edit_guard BEFORE UPDATE ON {table} WHEN NOT ({normal}) BEGIN SELECT RAISE(ABORT,'INVALID_EDIT_TRANSITION'); END"


@dataclass(frozen=True, slots=True)
class ManagementRow:
    table: str
    key: tuple
    fields: tuple | None

    @property
    def row_version(self):
        return None if self.fields is None else dict(self.fields)['row_version']


@dataclass(frozen=True, slots=True)
class ManagementSnapshot:
    origin: tuple
    revision_id: int
    rows: tuple[ManagementRow,...]


@dataclass(frozen=True, slots=True)
class ManagementEdit:
    table: str
    key: tuple
    expected_version: int
    fields: tuple  # tuple of (field, value), flags are bool, explicit None means NULL


@dataclass(frozen=True, slots=True)
class CodeChange:
    old_code: str
    expected_version: int
    new_code: str
    keep_old: bool = False


@dataclass(frozen=True, slots=True)
class ManagementResult:
    outcome: str
    message: str | None
    revision_id: int
    evidence_json: str  # immutable historical evidence, not a current snapshot


@dataclass(frozen=True, slots=True)
class MasterReconciliation:
    state: DbState
    prior: DbResult
    observation: DbResult
    value: ManagementResult | Registration | None = None


def _management_result(body):
    return ManagementResult(body['outcome'],body['message'],body['revision_id'],_canonical(body))


def _origin(value):
    if type(value) is not tuple or len(value)!=3:
        raise ValueError('INVALID_EXPECTED_IDENTITY')
    return (_text(value[0]),_int(value[1]),_int(value[2]))


def _target(value):
    if type(value) is not tuple or len(value)!=2:
        raise ValueError('INVALID_TARGET')
    table,key=value
    if type(table) is not str or table not in _EDIT_FIELDS or type(key) is not tuple or len(key)!=len(_EDIT_FIELDS[table][0]):
        raise ValueError('INVALID_TARGET')
    return table,tuple(_code(v) if table=='product_codes' else _int(v) for v in key)


def _edit_intent(edits,code_changes,*,bounded=True):
    if (type(bounded) is not bool or type(edits) is not tuple or type(code_changes) is not tuple or
            not len(edits)+len(code_changes) or (bounded and len(edits)+len(code_changes)>_TEST_BATCH)):
        raise ValueError('INVALID_MANAGEMENT_BATCH')
    requests=[]; seen=set()
    def add(table,key,version,fields,new_code=None,keep_old=False):
        targets=[(table,key)]
        if new_code is not None:
            targets.append(('product_codes',(new_code,)))
        if len(set(targets))!=len(targets) or any(t in seen for t in targets):
            raise ValueError('DUPLICATE_TARGET')
        seen.update(targets)
        requests.append(dict(table=table,key=list(key),version=_int(version),fields=fields,new_code=new_code,keep_old=keep_old))
    for edit in edits:
        if type(edit) is not ManagementEdit: raise ValueError('INVALID_EDIT')
        table,key=_target((edit.table,edit.key))
        if type(edit.fields) is not tuple or not edit.fields: raise ValueError('INVALID_FIELDS')
        fields={}
        for field in edit.fields:
            if type(field) is not tuple or len(field)!=2 or type(field[0]) is not str or field[0] not in _EDIT_FIELDS[table][1] or field[0] in fields:
                raise ValueError('INVALID_EDIT_FIELD')
            k,v=field
            fields[k]=_EDIT_FIELDS[table][1][k](v)
        add(table,key,edit.expected_version,fields)
    for edit in code_changes:
        if type(edit) is not CodeChange: raise ValueError('INVALID_CODE_CHANGE')
        _flag(edit.keep_old)
        add('product_codes',(_code(edit.old_code),),edit.expected_version,{},_code(edit.new_code),edit.keep_old)
    return requests


def _validate_intent(intent,*,bounded=True):
    if type(intent) is not list: raise ValueError('INVALID_INTENT')
    edits=[]; codes=[]
    # Preserve submitted order for canonical comparison; generated plans place ordinary edits first.
    for r in intent:
        if r['new_code'] is not None:
            codes.append(CodeChange(r['key'][0],r['version'],r['new_code'],r['keep_old']))
        else:
            fields=[]
            for k,v in r['fields'].items():
                if k in _FLAGS:
                    if type(v) is not int or v not in (0,1): raise ValueError('INVALID_STORED_FLAG')
                    v=bool(v)
                fields.append((k,v))
            edits.append(ManagementEdit(r['table'],tuple(r['key']),r['version'],tuple(fields)))
    if _canonical(_edit_intent(tuple(edits),tuple(codes),bounded=bounded))!=_canonical(intent): raise ValueError('INVALID_INTENT')


def _read_row(sql,table,key):
    keys=_EDIT_FIELDS[table][0] if table in _EDIT_FIELDS else _EXTRA_KEYS[table]
    if table in _EDIT_FIELDS:
        columns=(*keys,*_EDIT_FIELDS[table][1],*_IMMUTABLE.get(table,()),'row_version')
    elif table=='freight_contracts':
        columns=(*keys,'carrier_code','size_deduction_mm','max_size_mm','max_weight_g','default_band_code','is_sealed')
    else: columns=(*keys,'upper_adjusted_mm')
    rows=sql.execute(f'SELECT {",".join(columns)} FROM {table} WHERE '+ ' AND '.join(f'{c}=?' for c in keys),tuple(key))[0]
    if not rows: return None
    if len(rows)!=1: raise BoundaryError('MASTER_ROW_NOT_UNIQUE')
    return dict(zip(columns,rows[0]))


def _row_keys(table,row):
    return [row[k] for k in (_EDIT_FIELDS[table][0] if table in _EDIT_FIELDS else _EXTRA_KEYS[table])]


def _validate_edit_row(table,key,row):
    if row is None: return
    keys,fields=_EDIT_FIELDS[table]
    if type(row) is not dict or set(row)!=set((*keys,*fields,*_IMMUTABLE.get(table,()),'row_version')): raise ValueError('INVALID_EVIDENCE_ROW')
    if _canonical(_row_keys(table,row))!=_canonical(key): raise ValueError('WRONG_EVIDENCE_KEY')
    _target((table,tuple(key))); _int(row['row_version'])
    for k,validate in fields.items():
        v=row[k]
        if k in _FLAGS:
            if type(v) is not int or v not in (0,1): raise ValueError('INVALID_EVIDENCE_FLAG')
        elif _canonical(validate(v))!=_canonical(v): raise ValueError('INVALID_EVIDENCE_VALUE')
    if table=='physical_items': _text(row['base_unit'])
    if table=='sales_products' and (type(row['is_sealed']) is not int or row['is_sealed']!=1): raise ValueError('UNSEALED_EVIDENCE')
    if table=='product_codes': _int(row['sales_product_id'])
    if table=='freight_rules' and row['calculation_mode']=='MANUAL' and row['manual_band_code'] is None: raise ValueError('INVALID_MANUAL')


def _edit_snapshot(sql,intent):
    entries=[]
    for r in intent:
        table,key=r['table'],r['key']
        row=_read_row(sql,table,key)
        entries.append(dict(table=table,key=key,row=row))
        if r['new_code'] is not None:
            key=[r['new_code']]
            entries.append(dict(table='product_codes',key=key,row=_read_row(sql,'product_codes',key)))
    for table,key in _reference_keys(intent,entries):
        entries.append(dict(table=table,key=key,row=_read_row(sql,table,key)))
    return entries


def _reference_keys(intent,entries):
    keys=[]; seen={(e['table'],tuple(e['key'])) for e in entries}
    def add(table,key):
        t=(table,tuple(key))
        if t not in seen:
            seen.add(t);keys.append((table,key))
    pos=0
    for r in intent:
        row=entries[pos]['row'];pos+=1
        if r['new_code'] is not None:
            pos+=1
            if row is not None: add('sales_products',[row['sales_product_id']])
        if row is None: continue
        fields=r['fields']; table=r['table']
        if table=='physical_items' and fields.get('packing_group_id') is not None:
            add('packing_groups',[fields['packing_group_id']])
        if table=='packing_specs' and fields.get('recommended_material_id') is not None:
            add('packaging_materials',[fields['recommended_material_id']])
        if table=='freight_rules':
            band=fields.get('manual_band_code',row['manual_band_code'])
            if band is not None: add('freight_bands',[row['contract_id'],band])
    return keys


def _evaluate_edit(intent,before):
    """Deterministic transition from validated historical input, also used for receipt checks."""
    expected=[]
    for r in intent:
        expected.append((r['table'],r['key']))
        if r['new_code'] is not None: expected.append(('product_codes',[r['new_code']]))
    if type(before) is not list or len(before)<len(expected): raise ValueError('INVALID_BEFORE_SET')
    target_count=len(expected)
    expected.extend(_reference_keys(intent,before[:target_count]))
    if len(before)!=len(expected): raise ValueError('INVALID_REFERENCE_SET')
    for entry,(table,key) in zip(before,expected):
        if set(entry)!= {'table','key','row'} or entry['table']!=table or _canonical(entry['key'])!=_canonical(key): raise ValueError('INVALID_BEFORE_TARGET')
        if table in _EDIT_FIELDS:
            _validate_edit_row(table,key,entry['row'])
        elif entry['row'] is not None:
            row=entry['row']
            if set(row)!={'contract_id','band_code','upper_adjusted_mm'} or _canonical(_row_keys(table,row))!=_canonical(key): raise ValueError('INVALID_REFERENCE_ROW')
            _int(row['contract_id']); _text(row['band_code']); _int(row['upper_adjusted_mm'])
    after=[]; changes=[]; pos=0
    for r in intent:
        entry=before[pos];pos+=1; row=entry['row']; table=r['table']
        if row is None: return 'REJECTED','TARGET_NOT_FOUND',before,[]
        if row['row_version']!=r['version']: return 'REJECTED','STALE_VERSION',before,[]
        new=dict(row,**r['fields']); alias=None
        if r['new_code'] is not None:
            alias=before[pos];pos+=1
            if alias['row'] is not None: return 'REJECTED','CODE_RESERVED',before,[]
            if not r['keep_old']: new['is_active']=0
        if table=='freight_rules' and new['calculation_mode']=='MANUAL' and new['manual_band_code'] is None:
            return 'REJECTED','INVALID_MANUAL_RULE',before,[]
        if new!=row:
            if row['row_version']==_MAX: return 'REJECTED','VERSION_EXHAUSTED',before,[]
            new['row_version']+=1
            changes.append(dict(table=table,before=row,after=new))
        after.append(dict(entry,row=new))
        if alias is not None:
            created=dict(code=alias['key'][0],sales_product_id=row['sales_product_id'],is_active=1,row_version=1)
            after.append(dict(alias,row=created))
            changes.append(dict(table='product_codes',before=None,after=created))
    if any(e['row'] is None for e in before[target_count:]):
        return 'REJECTED','REFERENCE_NOT_FOUND',before,[]
    after.extend(before[target_count:])
    return ('CHANGED' if changes else 'NOOP'),None,after,changes


def _apply_edits(sql,before,after):
    # All target checks were completed before any UPDATE. Foreign references are
    # rechecked by SQLite in the same writer transaction; failure rolls all back.
    for old,new in zip(before,after):
        a,b=old['row'],new['row']; table=old['table']
        if a==b: continue
        if a is None:
            _insert_record(sql,table,b)
            continue
        columns=tuple(k for k in b if b[k]!=a[k]); keys=_EDIT_FIELDS[table][0]
        _one(sql,f'UPDATE {table} SET '+','.join(f'{c}=?' for c in columns)+' WHERE '+ ' AND '.join(f'{c}=?' for c in keys)+' AND row_version=?',
             tuple(b[c] for c in columns)+tuple(old['key'])+(a['row_version'],))


def _check_integrity(owner,sql):
    if sql.execute('PRAGMA quick_check')[0]!=[('ok',)] or sql.execute('PRAGMA foreign_key_check')[0]:
        owner._fail_integrity('MASTER_DB_INTEGRITY_FAILED')


def _receipt(owner,sql,key):
    rows=sql.execute('SELECT plan_version,plan_json,plan_sha256,result_json,result_sha256,recorded_at,outcome,changed_revision_id FROM operation_registry WHERE request_key=?',(key,))[0]
    rev=sql.execute('SELECT revision_id,recorded_at,actor_ref,reason,changes_json,format_version FROM master_revisions WHERE change_id=?',(key,))[0]
    if not rows:
        if rev: owner._fail_integrity('REVISION_WITHOUT_RECEIPT')
        return None
    try:
        if len(rows)!=1: raise ValueError
        version,text,ph,encoded,rh,at,outcome,rid=rows[0]
        if version!=1 or _digest(text)!=ph or _digest(encoded)!=rh: raise ValueError
        plan=json.loads(text); body=json.loads(encoded)
        if _canonical(plan)!=text or _canonical(body)!=encoded: raise ValueError
        if set(plan)!= {'identity','generation','schema_version','key','actor','reason','kind','intent'} or _origin((plan['identity'],plan['generation'],plan['schema_version']))!=(owner._identity,1,_SCHEMA_VERSION) or plan['key']!=key: raise ValueError
        _text(plan['actor']); _text(plan['reason']); _text(key)
        if set(body)!= {'outcome','message','entity_id','revision_before','revision_id','before','after','changes','recorded_at'} or body['outcome']!=outcome or body['recorded_at']!=at: raise ValueError
        from datetime import datetime, timezone
        if datetime.fromisoformat(at).utcoffset()!=timezone.utc.utcoffset(None): raise ValueError
        rb,ra=_int(body['revision_before'],0),_int(body['revision_id'],0)
        if ra>_revision(sql) or rb>ra: raise ValueError
        if rb and not sql.execute('SELECT 1 FROM master_revisions WHERE revision_id=?',(rb,))[0]: raise ValueError
        if ra and not sql.execute('SELECT 1 FROM master_revisions WHERE revision_id=?',(ra,))[0]: raise ValueError
        if outcome=='CHANGED':
            if rid!=ra or ra<=rb or sql.execute('SELECT COALESCE(MAX(revision_id),0) FROM master_revisions WHERE revision_id<?',(ra,))[0]!=[(rb,)] or not body['changes'] or rev!=[(ra,at,plan['actor'],plan['reason'],_canonical(body['changes']),1)]: raise ValueError
        elif outcome in ('NOOP','REJECTED'):
            if rid is not None or rev or body['changes']!=[] or ra!=rb: raise ValueError
        else: raise ValueError
        if plan['kind']=='edit':
            if body['entity_id'] is not None: raise ValueError
            _validate_intent(plan['intent'],bounded=_bounded_master(owner))
            evaluated=_evaluate_edit(plan['intent'],body['before'])
            if _canonical(evaluated)!=_canonical((outcome,body['message'],body['after'],body['changes'])): raise ValueError
            _validate_current_rows(sql,body['after'])
        elif plan['kind']=='register':
            _validate_registration(sql,plan['intent'],body,bounded=_bounded_master(owner))
        else: raise ValueError
        _validate_revision_rows(sql,body['before'],rb)
        if ra!=rb:
            _validate_revision_rows(sql,body['after'],ra)
        return text,body
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
        owner._fail_integrity('MASTER_RECEIPT_EVIDENCE_MISMATCH')


def _registration_context(sql,intent):
    table=intent['table']; fields=intent['fields']
    if table=='sales_products':
        composition=tuple(tuple(pair) for pair in fields['components'])
        matches=_matching_products(sql,composition)
        return dict(matches=sorted(matches),code=_read_row(sql,'product_codes',[fields['code']]),
                    products=[_read_row(sql,'sales_products',[p]) for p in sorted(matches)],
                    sequence=sql.execute("SELECT seq FROM sqlite_sequence WHERE name='sales_products'")[0])
    if table in ('packing_specs','freight_rules'):
        return _read_row(sql,table,_row_keys(table,fields))
    if table not in ('physical_items','packing_groups','packaging_materials','freight_contracts'):
        raise BoundaryError('INVALID_REGISTRATION_TARGET')
    key=(_EDIT_FIELDS[table][0] if table in _EDIT_FIELDS else _EXTRA_KEYS[table])[0]
    return dict(sequence=sql.execute('SELECT seq FROM sqlite_sequence WHERE name=?',(table,))[0],
                maximum=sql.execute(f'SELECT MAX({key}) FROM {table}')[0][0][0])


def _registration_evidence(sql,intent,entity,changes):
    if intent is None: raise BoundaryError('REGISTRATION_INTENT_REQUIRED')
    entries=[]
    if intent['table']=='sales_products':
        targets=[('sales_products',[entity]),('product_codes',[intent['fields']['code']])]
    else:
        targets=[(c['table'],_row_keys(c['table'],c['after'])) for c in changes]
    inserted={(c['table'],tuple(_row_keys(c['table'],c['after']))) for c in changes}
    for table,key in targets:
        row=_read_row(sql,table,key)
        if row is None: raise BoundaryError('REGISTRATION_POST_STATE_MISMATCH')
        entries.append(dict(table=table,key=key,row=row))
    before=[dict(e,row=None) if (e['table'],tuple(e['key'])) in inserted else e for e in entries]
    return before,entries


def _validate_registration(sql,intent,body,*,bounded=True):
    # Registration retains its historical return contract; validate its plan and
    # recorded changes (including immutable composition) without demanding that
    # subsequently editable values still equal the original values.
    if body['outcome'] not in ('CHANGED','NOOP') or body['message'] is not None: raise ValueError
    entity=_int(body['entity_id']); table=intent['table']; fields=intent['fields']; changes=body['changes']
    if table=='sales_products':
        if set(intent)!= {'table','fields'} or set(fields)!= {'product_name','is_active','code','code_active','components'}: raise ValueError
        _text(fields['product_name']);_code(fields['code'])
        for k in ('is_active','code_active'):
            if type(fields[k]) is not int or fields[k] not in (0,1): raise ValueError
        components=_components(tuple(tuple(p) for p in fields['components']),bounded=bounded)
        if _canonical(components)!=_canonical(fields['components']): raise ValueError
        code_change=dict(table='product_codes',before=None,after=dict(code=fields['code'],sales_product_id=entity,is_active=fields['code_active']))
        product_change=dict(table='sales_products',before=None,after=dict(sales_product_id=entity,product_name=fields['product_name'],is_active=fields['is_active'],is_sealed=1,components=components))
        allowed=[[],[code_change],[product_change,code_change]]
        if _canonical(changes) not in [_canonical(x) for x in allowed]: raise ValueError
        # Immutable identity remains verifiable after later editable changes.
        if _composition(sql,entity)!=components or sql.execute('SELECT sales_product_id FROM product_codes WHERE code=?',(fields['code'],))[0]!=[(entity,)]: raise ValueError
        expected_targets=[('sales_products',[entity]),('product_codes',[fields['code']])]
    elif table=='freight_contracts':
        if set(intent)!= {'table','fields','bands'} or set(fields)!= {'carrier_code','size_deduction_mm','max_size_mm','max_weight_g','default_band_code','is_sealed'}: raise ValueError
        _text(fields['carrier_code']);_text(fields['default_band_code']);_optional(fields['max_weight_g'],_int)
        if type(fields['is_sealed']) is not int or fields['is_sealed']!=0: raise ValueError
        bands=_bands(tuple(tuple(x) for x in intent['bands']),fields['default_band_code'],_int(fields['size_deduction_mm'],0),_int(fields['max_size_mm']),bounded=bounded)
        expected=[dict(table=table,before=None,after=dict(fields,contract_id=entity,is_sealed=1))]+[dict(table='freight_bands',before=None,after=dict(contract_id=entity,band_code=c,upper_adjusted_mm=n)) for c,n in bands]
        if _canonical(expected)!=_canonical(changes): raise ValueError
        expected_targets=[(c['table'],_row_keys(c['table'],c['after'])) for c in changes]
    elif table in ('physical_items','packing_groups','packaging_materials','packing_specs','freight_rules'):
        if set(intent)!= {'table','fields'}: raise ValueError
        keys=_EDIT_FIELDS[table][0]
        record=dict(fields)
        if len(keys)==1: record[keys[0]]=entity
        elif record.get('item_id')!=entity: raise ValueError
        _validate_edit_row(table,_row_keys(table,record),dict(record,row_version=1))
        if _canonical(changes)!=_canonical([dict(table=table,before=None,after=record)]): raise ValueError
        expected_targets=[(table,_row_keys(table,record))]
    else: raise ValueError
    before,after=body['before'],body['after']
    if type(before) is not list or type(after) is not list or len(before)!=len(expected_targets) or len(after)!=len(expected_targets): raise ValueError
    changes_by_key={(c['table'],tuple(_row_keys(c['table'],c['after']))):c['after'] for c in changes}
    for a,b,(t,key) in zip(before,after,expected_targets):
        for e in (a,b):
            if set(e)!= {'table','key','row'} or e['table']!=t or _canonical(e['key'])!=_canonical(key): raise ValueError
        row=b['row']
        if row is None: raise ValueError
        if t in _EDIT_FIELDS: _validate_edit_row(t,key,row)
        inserted=changes_by_key.get((t,tuple(key)))
        if inserted is not None:
            expected=dict(inserted); expected.pop('components',None)
            if t in _EDIT_FIELDS: expected['row_version']=1
            if a['row'] is not None or _canonical(expected)!=_canonical(row): raise ValueError
        elif _canonical(a)!=_canonical(b): raise ValueError
        if t=='sales_products' and row['is_active']!=fields['is_active']: raise ValueError
        if t=='product_codes' and (row['sales_product_id']!=entity or row['is_active']!=fields['code_active']): raise ValueError
    _validate_current_rows(sql,after)


def _validate_current_rows(sql,entries):
    # History is not a fresh read. A later version may differ, but IDs/keys,
    # immutable values and the monotone version contract must remain intact.
    for e in entries:
        row=e['row']; table=e['table']; key=e['key']
        if row is None: continue  # an absent historical row may be registered later
        current=_read_row(sql,table,key)
        if current is None: raise ValueError('HISTORICAL_TARGET_MISSING')
        if table in _EDIT_FIELDS:
            _validate_edit_row(table,key,current)
            if current['row_version']<row['row_version'] or any(current[k]!=row[k] for k in _IMMUTABLE.get(table,())): raise ValueError('HISTORICAL_IDENTITY_MISMATCH')
            if current['row_version']==row['row_version'] and _canonical(current)!=_canonical(row): raise ValueError('HISTORICAL_ROW_MISMATCH')
        elif _canonical(current)!=_canonical(row): raise ValueError('HISTORICAL_CONTRACT_MISMATCH')


def _validate_revision_rows(sql,entries,revision):
    """Compare evidence with the last change at the recorded revision.

    Parse each stored JSON array once per evidence set. SQLite json_each.value
    can be a plain SQL string, not a JSON object; never reparse such elements.
    Confirmed structural errors raise ValueError for _receipt's existing hold
    path. SQL execution failures retain the CORE transaction error contract.
    """
    targets={(e['table'],_canonical(e['key'])):e['row'] for e in entries}
    if not targets:
        return
    latest={}
    records=sql.execute('SELECT changes_json FROM master_revisions WHERE revision_id<=? ORDER BY revision_id',(revision,))[0]
    for (encoded,) in records:
        try:
            changes=json.loads(encoded)
        except RecursionError as exc:
            raise ValueError('INVALID_HISTORY_STRUCTURE') from exc
        if type(changes) is not list or not changes:
            raise ValueError('INVALID_HISTORY_STRUCTURE')
        seen=set()
        for change in changes:
            if type(change) is not dict or set(change)!= {'table','before','after'}:
                raise ValueError('INVALID_HISTORY_CHANGE')
            table,before,after=change['table'],change['before'],change['after']
            if type(table) is not str or (table not in _EDIT_FIELDS and table not in _EXTRA_KEYS):
                raise ValueError('INVALID_HISTORY_TABLE')
            if type(after) is not dict or (before is not None and type(before) is not dict):
                raise ValueError('INVALID_HISTORY_ROW')
            key=_row_keys(table,after)
            if table in _EDIT_FIELDS:
                _target((table,tuple(key)))
            else:
                _int(key[0])
                if table=='freight_bands':
                    _text(key[1])
            identity=(table,_canonical(key))
            if identity in seen:
                raise ValueError('DUPLICATE_HISTORY_TARGET')
            seen.add(identity)
            if identity not in targets:
                continue
            historical=dict(after)
            if table=='sales_products':
                historical.pop('components',None)
            if table in _EDIT_FIELDS and before is None:
                historical.setdefault('row_version',1)
            latest[identity]=historical
    for identity,row in targets.items():
        if _canonical(latest.get(identity))!=_canonical(row):
            raise ValueError('HISTORICAL_REVISION_ROW_MISMATCH')


# DATA-04 D2: schema-3 authority verifier foundation. Existing disposable
# entrypoints deliberately retain their verified semantics. The persistent
# binding and its transaction call sites will be connected separately.
_MASTER_SCHEMA_OBJECTS_SQL = 'SELECT type,name,tbl_name,sql FROM main.sqlite_master ORDER BY type,name'
_MASTER_ALLOCATIONS = {
    'packing_groups': 'packing_group_id', 'physical_items': 'item_id',
    'sales_products': 'sales_product_id', 'packaging_materials': 'material_id',
    'freight_contracts': 'contract_id', 'master_revisions': 'revision_id',
}


@_lru_cache(maxsize=2)
def _expected_master_schema(persistent=False):
    # Same approach as order_workflow._expected_schema: compile the actual
    # trusted DDL, including SQLite-generated indexes. No business DB or
    # schema copy maintained independently of the existing definition.
    conn = _sqlite3.connect(':memory:')
    try:
        for ddl in _schema_statements():
            conn.execute(ddl).close()
        if persistent:
            from ._persistent_schema import BINDING_DDL
            for ddl in BINDING_DDL:
                conn.execute(ddl).close()
        cursor = conn.execute(_MASTER_SCHEMA_OBJECTS_SQL)
        try:
            return tuple(cursor.fetchall())
        finally:
            cursor.close()
    finally:
        conn.close()


@dataclass(frozen=True, slots=True)
class _MasterAuthorityEvidence:
    revision: int
    digest: str
    prior_digest: str | None = None


def _authority_digest(identity, binding, revision, rows, components, revisions, receipts, sequence):
    """Shared digest framing for expected and observed MASTER authority."""
    payload = dict(identity=identity, generation=1, schema_version=_SCHEMA_VERSION,
                   schema=_expected_master_schema(binding is not None), binding=None if binding is None else binding.row,
                   revision=revision, rows=rows, components=components,
                   revisions=revisions, receipts=receipts, sequence=sequence)
    return _digest(_canonical(payload))


def _empty_authority(binding):
    """Expected initial authority from immutable schema and binding, not SQL."""
    from ._persistent_schema import _Binding
    if type(binding) is not _Binding or binding.role != 'MASTER':
        raise BoundaryError('PERSISTENT_BINDING_INVALID')
    tables = set(_EXTRA_KEYS) | set(_EDIT_FIELDS)
    return _MasterAuthorityEvidence(0, _authority_digest(binding.logical_identity, binding, 0,
                                    {name: [] for name in tables}, [], [], [], []))


def _full_authority(owner, sql, *, binding=None, visit_revision=None, prior_receipt_key=None):
    """Validate the entire schema-3 authority in the caller's transaction.

    Internal function, not an attach or SQL entrypoint. Reuse _receipt for
    canonical plan/outcome/registration/edit validation. Replay all changes
    from empty authority, then compare complete current rows, compositions and
    allocation evidence. Returns evidence only; the caller must still confirm
    close, lifecycle/descriptor binding and lease before granting authority.
    """
    try:
        if (tuple(sql.execute(_MASTER_SCHEMA_OBJECTS_SQL)[0]) != _expected_master_schema(binding is not None)
                or sql.execute('SELECT name FROM sqlite_temp_master')[0]):
            raise ValueError('MASTER_SCHEMA_OBJECT_MISMATCH')
        owner._guard_sql(sql)
        if binding is not None:
            from ._persistent_schema import _verify_binding
            _verify_binding(sql,binding,'MASTER')
        if sql.execute('PRAGMA integrity_check')[0] != [('ok',)] or sql.execute('PRAGMA foreign_key_check')[0]:
            raise ValueError('MASTER_DB_INTEGRITY_FAILED')
        tables = dict(_EXTRA_KEYS)
        tables.update({table: fields[0] for table, fields in _EDIT_FIELDS.items()})
        projection = {table: {} for table in tables}
        components = {}
        allocated = {}
        revisions = sql.execute('SELECT revision_id,change_id,recorded_at,actor_ref,reason,changes_json,format_version FROM master_revisions ORDER BY revision_id')[0]
        receipts = sql.execute('SELECT * FROM operation_registry ORDER BY request_key COLLATE BINARY')[0]
        receipt_keys = {row[0] for row in receipts}
        revision_keys = {row[1] for row in revisions}
        if not revision_keys <= receipt_keys:
            raise ValueError('REVISION_WITHOUT_RECEIPT')
        # Existing receipt validator handles the semantic contract for BOTH
        # registration and edits, including NOOP/REJECTED at historical rev.
        prior_revision = None
        other_receipt_revision = 0
        for key in sorted(receipt_keys):
            found = _receipt(owner, sql, key)
            if found is None:
                raise ValueError('MASTER_RECEIPT_MISSING')
            if prior_receipt_key is not None:
                if key == prior_receipt_key:
                    prior_revision = found[1]['revision_before']
                else:
                    other_receipt_revision = max(other_receipt_revision, found[1]['revision_id'])

        prior_digest = None
        def capture_prior(revision):
            # Reconstruct the pre-insert snapshot using the SAME verified
            # replay, excluding exactly the pending receipt. The receipt
            # set (including NOOP/REJECTED) and allocation sequence matter.
            # If another receipt belongs to a later revision, this cannot
            # have been the immediately preceding snapshot.
            nonlocal prior_digest
            if revision != prior_revision or other_receipt_revision > revision:
                return
            prior_digest = _authority_digest(owner._identity, binding, revision,
                {table: [row for _, row in sorted(entries.items())]
                 for table, entries in projection.items()},
                sorted((pid, item, qty) for pid, composition in components.items() for item, qty in composition),
                [r for r in revisions if r[0] <= revision],
                [r for r in receipts if r[0] != prior_receipt_key],
                sorted(allocated.items()))

        def allocation(table, value):
            # This schema has no deletion or explicit ID allocation path.
            # Count actual successful creation evidence, not MAX(current id).
            expected = allocated.get(table, 0) + 1
            if type(value) is not int or value != expected:
                raise ValueError('MASTER_ALLOCATION_HISTORY_MISMATCH')
            allocated[table] = expected

        if prior_receipt_key is not None:
            capture_prior(0)
        if visit_revision is not None:
            visit_revision(0,projection,components)
        for revision, key, at, actor, reason, encoded, fmt in revisions:
            allocation('master_revisions', revision)
            changes = json.loads(encoded)
            if type(changes) is not list or not changes or _canonical(changes) != encoded:
                raise ValueError('MASTER_HISTORY_STRUCTURE_INVALID')
            seen = set()
            for change in changes:
                if type(change) is not dict or set(change) != {'table','before','after'}:
                    raise ValueError('MASTER_HISTORY_STRUCTURE_INVALID')
                table, before, after = change['table'], change['before'], change['after']
                if table not in tables or type(after) is not dict:
                    raise ValueError('MASTER_HISTORY_STRUCTURE_INVALID')
                identity = tuple(_row_keys(table, after))
                marker = (table, identity)
                if marker in seen:
                    raise ValueError('MASTER_HISTORY_DUPLICATE_TARGET')
                seen.add(marker)
                previous = projection[table].get(identity)
                if _canonical(previous) != _canonical(before):
                    raise ValueError('MASTER_HISTORY_BEFORE_MISMATCH')
                row = dict(after)
                if before is None:
                    if table in _MASTER_ALLOCATIONS:
                        allocation(table, row[_MASTER_ALLOCATIONS[table]])
                    if table == 'sales_products':
                        composition = _components(tuple(tuple(pair) for pair in row.pop('components')),bounded=_bounded_master(owner))
                        if composition in components.values():
                            raise ValueError('MASTER_DUPLICATE_COMPOSITION')
                        components[identity[0]] = composition
                    if table in _EDIT_FIELDS:
                        row.setdefault('row_version', 1)
                        if row['row_version'] != 1:
                            raise ValueError('MASTER_INITIAL_ROW_VERSION_MISMATCH')
                else:
                    if (table not in _EDIT_FIELDS or row.get('row_version') != before['row_version'] + 1
                            or any(row[k] != before[k] for k in (*tables[table], *_IMMUTABLE.get(table, ())))):
                        raise ValueError('MASTER_HISTORY_EDIT_MISMATCH')
                if table in _EDIT_FIELDS:
                    _validate_edit_row(table, list(identity), row)
                projection[table][identity] = row
            if prior_receipt_key is not None:
                capture_prior(revision)
            if visit_revision is not None:
                visit_revision(revision,projection,components)

        actual_projection = {}
        for table, keys in tables.items():
            actual = {}
            for key in sql.execute(f'SELECT {",".join(keys)} FROM {table}')[0]:
                actual[key] = _read_row(sql, table, key)
            if set(actual) != set(projection[table]) or any(
                    _canonical(row) != _canonical(projection[table][key]) for key, row in actual.items()):
                raise ValueError('MASTER_FULL_CURRENT_PROJECTION_MISMATCH')
            actual_projection[table] = [row for key, row in sorted(actual.items())]
        expected_components = sorted((pid, item, qty) for pid, composition in components.items() for item, qty in composition)
        current_components = sql.execute('SELECT sales_product_id,item_id,quantity FROM sales_product_components ORDER BY sales_product_id,item_id')[0]
        if current_components != expected_components:
            raise ValueError('MASTER_FULL_COMPOSITION_MISMATCH')
        seq = sql.execute('SELECT name,seq FROM sqlite_sequence ORDER BY name')[0]
        if seq != sorted(allocated.items()):
            raise ValueError('MASTER_ALLOCATION_SEQUENCE_MISMATCH')
        revision = allocated.get('master_revisions', 0)
        return _MasterAuthorityEvidence(revision, _authority_digest(owner._identity, binding,
                        revision, actual_projection, current_components, revisions, receipts, seq), prior_digest)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError) as exc:
        owner._fail_integrity('MASTER_FULL_AUTHORITY_MISMATCH:' + str(exc))
