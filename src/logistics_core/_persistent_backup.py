"""Strict synthetic pair capture and inactive copies, no active restore.

Private trusted handles and validated synthetic scratch only; no arbitrary path input.
Referenced raw/log bytes and their historical source identities are verified
and captured. No deletion/retry on partial capture or active restore.
"""
from dataclasses import dataclass
import os
import hashlib
from types import SimpleNamespace
import re
from pathlib import Path
import tempfile
import uuid

from . import _persistent_boundary as pb, _persistent_pair as pp
from . import _persistent_runtime as pr, _persistent_fence as pf
from ._db_boundary import BoundaryError
from .backup import _copy, _hash, _observe, _snapshot
from ._persistent_history import _verify_master_history, _history_config
from .product_master import _full_authority
from .workflow_artifacts import validate_artifact_refs, WorkflowArtifacts, _file_id

_NAMES=(pp._MASTER,pp._OPS)
_MANIFEST='manifest.json'
_COMPLETE='complete.json'
_INDIVIDUAL={'MASTER_BACKUP':pp._MASTER,'OPERATIONS_BACKUP':pp._OPS}


class _CaptureInventory:
    """A fixed new private destination; no authority or deletion capability."""
    def __init__(self):
        self.parents=pb._parent()
        self.path=Path(tempfile.mkdtemp(prefix='logistics-core04-capture-',dir=pb._parent_path()))
        self.root_id=pb._check(self.path,True,private=True)
        pb._fsync_dir(self.path.parent,self.parents[-1])
        self.files={}; self.dirs={}; self._quarantine=False

    def validate(self):
        if (self._quarantine or type(self.path) is not type(Path()) or
                self.path.parent!=pb._parent_path() or
                not re.fullmatch(r'logistics-core04-capture-[a-z0-9_]{8}',self.path.name) or
                pb._parent()!=self.parents or
                pb._check(self.path,True,private=True)!=self.root_id):
            raise BoundaryError('PERSISTENT_CAPTURE_BOUNDARY_CHANGED')
        # Exact inventory, including the nested artifact tree. No symlink
        # descent: directory type, private permissions and ID checked first.
        def scan(path,prefix=''):
            for child in path.iterdir():
                name=prefix+child.name
                if name in self.dirs:
                    if pb._check(child,True,private=True)!=self.dirs[name]:
                        raise BoundaryError('PERSISTENT_CAPTURE_DIRECTORY_CHANGED')
                    seen_dirs.add(name); scan(child,name+'/')
                elif name in self.files:
                    if pb._check(child,False,private=True)!=self.files[name]:
                        raise BoundaryError('PERSISTENT_CAPTURE_FILE_CHANGED')
                    seen_files.add(name)
                else: raise BoundaryError('PERSISTENT_CAPTURE_BOUNDARY_CHANGED')
        seen_files=set();seen_dirs=set();scan(self.path)
        if seen_files!=set(self.files) or seen_dirs!=set(self.dirs):
            raise BoundaryError('PERSISTENT_CAPTURE_BOUNDARY_CHANGED')

    def add_artifact(self,ref,body):
        parts=ref.split('/')
        if (len(parts)<2 or parts[0]!='data' or any(p in ('.','..') or
                not re.fullmatch(r'[a-zA-Z0-9_.-]+',p) for p in parts)):
            raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_REF_INVALID')
        self.validate()
        names=[pp._ARTIFACTS,*parts]
        for i in range(1,len(names)):
            name='/'.join(names[:i]); path=self.path/name
            if name not in self.dirs:
                path.mkdir(mode=0o700);self.dirs[name]=pb._check(path,True,private=True)
                parent='/'.join(names[:i-1]);pb._fsync_dir(path.parent,self.dirs[parent] if parent else self.root_id)
                self.validate()
        name='/'.join(names);path=self.path/name
        if name in self.files: raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_DUPLICATE')
        self.files[name]=pb._new_file(path,body)
        pb._fsync_dir(path.parent,self.dirs['/'.join(names[:-1])]);self.validate()
        return self.files[name]

    def blank(self,name):
        self.validate()
        if name not in _NAMES or name in self.files:
            raise BoundaryError('PERSISTENT_CAPTURE_NAME_INVALID')
        self.files[name]=pb._new_file(self.path/name,b'')
        pb._fsync_dir(self.path,self.root_id)
        self.validate()

    def publish(self,name,value):
        self.validate()
        if name not in (_MANIFEST,_COMPLETE) or name in self.files:
            raise BoundaryError('PERSISTENT_CAPTURE_NAME_INVALID')
        # No concurrent writer API exists for this fresh private destination.
        # Validate the root identity during staging, full inventory after.
        def check():
            if pb._parent()!=self.parents or pb._check(self.path,True,private=True)!=self.root_id:
                raise BoundaryError('PERSISTENT_CAPTURE_BOUNDARY_CHANGED')
        self.files[name]=pf._publish(self.path/name,value,root_id=self.root_id,check=check,
                                     limit=None if name==_MANIFEST else pb._MAX_BYTES)
        self.validate()


@dataclass(frozen=True)
class _Capture:
    path: Path
    root_id: tuple
    parents: tuple
    file_ids: tuple
    manifest_sha256: str
    kind: str
    dir_ids: tuple=()
    version: int=1


def _inventory(handle, *, individual=False):
    if (type(handle) is not _Capture or type(handle.kind) is not str or
            handle.kind not in (_INDIVIDUAL if individual else ('BACKUP','INACTIVE')) or
            type(handle.version) is not int or handle.version not in ((2,) if individual else (1,2))):
        raise BoundaryError('PERSISTENT_CAPTURE_HANDLE_REQUIRED')
    inv=object.__new__(_CaptureInventory)
    inv.path=handle.path; inv.root_id=handle.root_id; inv.parents=handle.parents
    inv.files=dict(handle.file_ids); inv.dirs=dict(handle.dir_ids); inv._quarantine=False
    names=(_INDIVIDUAL[handle.kind],) if individual else _NAMES
    if (not (set(names)|{_MANIFEST,_COMPLETE})<=set(inv.files) or
            set(inv.files)&set(_NAMES)!=set(names) or
            len(inv.files)!=len(handle.file_ids) or len(inv.dirs)!=len(handle.dir_ids)):
        raise BoundaryError('PERSISTENT_CAPTURE_INCOMPLETE')
    inv.validate()
    return inv


def _source_fence_digest(record,binding):
    from ._ledger_fence import _fence_limit
    return pf._digest(record,limit=_fence_limit(binding))


def _capture_bindings(desc,digest):
    """Explicit capture descriptor mapping; never probe or upgrade a DB."""
    from ._persistent_schema import _Binding,_ops_binding
    if type(desc) is not dict or type(desc.get('descriptor_version')) is not int:
        raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH')
    # Profile is bound to the verified source descriptor, not inferred from limits.
    try:
        from .order_resolution import PlanningLimits
        if (type(desc['input_limit_version']) is not int or
                desc['input_limit_version'] not in ((1,2) if desc['descriptor_version']==2 else (1,))):
            raise ValueError
        accounts=tuple(desc['accounts'])
        if pp._validate_config(accounts,desc['contract_id'],PlanningLimits(**desc['limits']),
                               input_limit_version=desc['input_limit_version'],operations_schema_version=desc['operations']['business_schema_version'])!=accounts:
            raise ValueError
    except (KeyError,TypeError,ValueError) as exc:
        raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH') from exc
    if desc['descriptor_version']==1:
        if desc['master']['business_schema_version']!=3 or desc['operations']['business_schema_version']!=2 or any('digest_format' in desc[k] for k in ('master','operations')):
            raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH')
        return pp._bindings(desc,digest)
    if desc['descriptor_version']!=2:
        raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH')
    operations=desc.get('operations')
    schema_version=operations.get('business_schema_version') if type(operations) is dict else None
    if type(schema_version) is not int or schema_version not in (4,5,6,7):
        raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH')
    for key,schema,fmt in (('master',3,'MASTER_SCHEMA3_V1'),('operations',schema_version,'OPS_DELTA_V2')):
        row=desc.get(key)
        if (type(row) is not dict or set(row)!={'name','identity','generation','kind','business_schema_version','digest_format'} or
                type(row['business_schema_version']) is not int or row['business_schema_version']!=schema or
                type(row['generation']) is not int or row['generation']!=1 or row['digest_format']!=fmt or
                row['name']!=(_NAMES[0] if key=='master' else _NAMES[1]) or
                row['kind']!=('SYNTHETIC_PERSISTENT_MASTER' if key=='master' else 'SYNTHETIC_PERSISTENT_ORDER')):
            raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH')
    return (_Binding('MASTER',desc['pair_id'],digest,desc['master']['identity'],3,desc['input_limit_version']),
            _ops_binding(desc['pair_id'],digest,desc['operations']['identity'],desc['input_limit_version'],schema_version))


def _backup_allows_unfinished(binding):
    """Approved schema5/profile2 capture policy; never relax unresolved refs."""
    from ._persistent_schema import _MANAGED_OPS_BINDINGS
    return (type(binding) in _MANAGED_OPS_BINDINGS and
            binding.business_schema_version in (5,6,7) and binding.input_limit_version == 2)


def _validators(desc,digest,master):
    mb,ob=_capture_bindings(desc,digest)
    def mv(sql):
        a=_full_authority(master,sql,binding=mb)
        return mb.logical_identity,1,a.digest,(a.revision,)
    def ov(sql):
        if desc['descriptor_version']==2:
            from ._ledger_replay import _full_replay
            return _full_replay(sql,ob,tuple(desc['accounts']),allow_unresolved_workflow=_backup_allows_unfinished(ob),
                                allow_unresolved_refs=False)[0]
        result=_snapshot(sql,persistent_binding=ob,allow_unresolved_workflow=False,allow_unresolved_refs=False)
        validate_artifact_refs(sql,allow_unresolved=False)
        if any(a not in desc['accounts'] for a, in sql.execute('SELECT account FROM seller_accounts')[0]):
            raise BoundaryError('PERSISTENT_ACCOUNT_MISMATCH')
        if sql.execute('SELECT receipt_sha256 FROM workflow_runtime_scope')[0]!=[(digest,)]:
            raise BoundaryError('PERSISTENT_CAPTURE_SCOPE_MISMATCH')
        return result
    return mv,ov


def _master(inv,desc,digest):
    mb,_=_capture_bindings(desc,digest)
    owner=pp._master(inv,mb.logical_identity,ready=True)
    owner._persistent_binding=mb
    return owner


def _cross(master,ops,desc,digest):
    config=_history_config(desc)
    kwargs=({'ops_binding':_capture_bindings(desc,digest)[1],'accounts':tuple(desc['accounts'])}
            if desc['descriptor_version']==2 else {})
    return pp._good(ops._run(lambda osql:pp._good(master._db._run(
        lambda msql:_verify_master_history(osql,config,master,msql,**kwargs),read_only=True)),read_only=True))


def _observe_pair(inv,desc,digest):
    master=_master(inv,desc,digest); ops=pp._database(inv,pp._OPS)
    mv,ov=_validators(desc,digest,master)
    snaps=(_observe(master._db,validator=mv),_observe(ops,validator=ov))
    cross=_cross(master,ops,desc,digest)
    if (cross.digest,cross.revision)!=(snaps[0][2],snaps[0][3][0]):
        raise BoundaryError('PERSISTENT_CAPTURE_CROSS_MISMATCH')
    return (master._db,ops),snaps


def _records(dbs,snaps,desc,*,names=_NAMES):
    if (names not in (_NAMES,(pp._MASTER,),(pp._OPS,)) or
            len(dbs)!=len(snaps) or len(dbs)!=len(names) or
            tuple(db.path.name for db in dbs)!=names):
        raise BoundaryError('PERSISTENT_CAPTURE_CONTENT_MISMATCH')
    rows=[]
    for name,db,snap in zip(names,dbs,snaps):
        digest,length=_hash(db)
        rows.append(dict(name=name,identity=snap[0],generation=snap[1],content_sha256=snap[2],
                         counts=list(snap[3]),sha256=digest,byte_count=length))
        if desc['descriptor_version']==2:
            rows[-1]['digest_format']=desc['master' if name==pp._MASTER else 'operations']['digest_format']
    return rows


def _reader(inv,db,identity,root,*,captured=None):
    store=pp._operations(inv,identity);store._db=db
    runtime=SimpleNamespace(_store=store,_quarantine=False)
    if captured is None: return WorkflowArtifacts(runtime,root)
    return _CaptureArtifactReader(runtime,root,captured)


class _CaptureArtifactRoot:
    def __init__(self,inv): self.inv=inv;self.path=inv.path/pp._ARTIFACTS
    def validate(self): self.inv.validate()
    def _check(self,path,directory,*,private=False,ancestor=False):
        from ._db_boundary import _stat
        info=_stat(path,directory);pb._check(path,directory,private=True);return info


class _CaptureArtifactReader(WorkflowArtifacts):
    """Read-only proof of historical source ID and actual copy ID, not a writer."""
    def __init__(self,runtime,root,records):
        super().__init__(runtime,root);self.records=records
    def _run(self,action,*,write=False):
        if write: raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_READ_ONLY')
        return super()._run(action,write=False)
    def _matches_recorded_identity(self,ref,recorded,actual):
        row=self.records.get(ref)
        return row is not None and _file_id(recorded)==tuple(row['source_id']) and actual==tuple(row['destination_id'])


def _source_artifacts(inv,db):
    reader=_reader(inv,db,inv.binding.logical_identity,pr._ArtifactRoot(inv))
    try: files,_=reader.cleanup_plan()
    except BoundaryError as exc:
        if str(exc)=='UNEXPECTED_ARTIFACT_ENTRY':
            raise BoundaryError('PERSISTENT_CAPTURE_NONEMPTY_ARTIFACT_UNREFERENCED') from exc
        raise
    result=[]
    for path,identity in sorted(files.items()):
        ref=path.relative_to(reader.root.path).as_posix();body,actual=reader._read(ref)
        if actual!=identity:raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_CHANGED')
        result.append((ref,identity,hashlib.sha256(body).hexdigest(),len(body)))
    return result


def _source_artifact_bytes(inv,db,rows):
    reader=_reader(inv,db,inv.binding.logical_identity,pr._ArtifactRoot(inv))
    for ref,identity,digest,length in rows:
        body,actual=reader._read(ref)
        if actual!=identity or len(body)!=length or hashlib.sha256(body).hexdigest()!=digest:
            raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_CHANGED')
        yield ref,identity,body


def _copy_artifacts(inv,rows):
    result=[]
    for ref,source_id,body in rows:
        dest_id=inv.add_artifact(ref,body)
        result.append(dict(ref=ref,source_id=list(source_id),destination_id=list(dest_id),
                           sha256=hashlib.sha256(body).hexdigest(),byte_count=len(body)))
    return result


def _capture_artifact_bytes(inv,rows):
    for row in rows:
        path=inv.path/pp._ARTIFACTS/row['ref'];inv.validate()
        with path.open('rb') as stream:
            if pb._identity(os.fstat(stream.fileno()))!=tuple(row['destination_id']):
                raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_CHANGED')
            body=stream.read()
        inv.validate()
        if len(body)!=row['byte_count'] or hashlib.sha256(body).hexdigest()!=row['sha256']:
            raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_CHANGED')
        yield row['ref'],tuple(row['source_id']),body


def _verify_artifacts(inv,desc,rows):
    if type(rows) is not list:raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_MANIFEST_INVALID')
    records={};expected_files=set();expected_dirs=set()
    for row in rows:
        if (type(row) is not dict or set(row)!={'ref','source_id','destination_id','sha256','byte_count'} or
                type(row['ref']) is not str or row['ref'] in records or not pf._valid_digest(row['sha256']) or
                type(row['byte_count']) is not int or row['byte_count']<0 or
                any(type(row[k]) is not list or len(row[k])!=2 or any(type(i) is not int or i<0 for i in row[k]) or not row[k][1] for k in ('source_id','destination_id'))):
            raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_MANIFEST_INVALID')
        parts=row['ref'].split('/')
        if len(parts)<2 or parts[0]!='data' or any(p in ('.','..') or not re.fullmatch(r'[a-zA-Z0-9_.-]+',p) for p in parts):
            raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_REF_INVALID')
        names=[pp._ARTIFACTS,*parts];name='/'.join(names)
        if inv.files.get(name)!=tuple(row['destination_id']):raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_CHANGED')
        expected_files.add(name);expected_dirs.update('/'.join(names[:i]) for i in range(1,len(names)))
        records[row['ref']]=row
    if set(inv.dirs)!=expected_dirs or set(inv.files)-set(_NAMES)-{_MANIFEST,_COMPLETE}!=expected_files:
        raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_INVENTORY_MISMATCH')
    db=pp._database(inv,pp._OPS)
    raw,logs=pp._good(db._run(lambda sql:validate_artifact_refs(sql,allow_unresolved=False),read_only=True))
    if {r[10] for r in raw}|{r[5] for r in logs}!=set(records):
        raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_LEDGER_MISMATCH')
    if records:
        reader=_reader(inv,db,desc['operations']['identity'],_CaptureArtifactRoot(inv),captured=records)
        reader.cleanup_plan()
        for _ in _capture_artifact_bytes(inv,rows): pass
    inv.validate()


def _check_v2_terminal(db,desc,digest,record,artifacts,*,manifest_rows=False):
    from . import _ledger_fence as lf,_ledger_v2 as fmt
    from ._ledger_replay import _full_replay
    from ._ledger_mutation import _inventory as sql_inventory
    _,binding=_capture_bindings(desc,digest)
    lf._check_record(record,binding)
    rows=([[r['ref'],r['source_id'],r['sha256'],r['byte_count']] for r in artifacts]
          if manifest_rows else [[ref,list(identity),sha,size] for ref,identity,sha,size in artifacts])
    if (record['state']!='CLEAN' or rows!=sorted(rows,key=lambda r:r[0].encode('utf-8')) or
            record['last_terminal']['artifact_sha256']!=fmt._hash(['OPS_ARTIFACT_V2',rows])):
        raise BoundaryError('PERSISTENT_CAPTURE_FENCE_MISMATCH')
    def verify(sql):
        physical,_=_full_replay(sql,binding,tuple(desc['accounts']),allow_unresolved_workflow=_backup_allows_unfinished(binding),allow_unresolved_refs=False)
        lf._verify_terminal_rows(record,sql_inventory(sql,binding),physical,accounts=tuple(desc['accounts']),
                              initial_digest=fmt._empty_snapshot(binding)[2],initial_artifact_digest=lf._EMPTY_ARTIFACT,business_schema_version=binding.business_schema_version)
    pp._good(db._run(verify,read_only=True))


def _finish(inv,manifest,*,live_master=None):
    expected=pb._canonical(manifest,limit=None)
    inv.publish(_MANIFEST,manifest)
    raw=pb._read_bytes(inv.path/_MANIFEST,limit=None,expected=inv.files[_MANIFEST])
    if raw!=expected or pb._parse(raw,limit=None)!=manifest:
        raise BoundaryError('PERSISTENT_CAPTURE_MANIFEST_MISMATCH')
    digest=pp._digest(raw)
    inv.publish(_COMPLETE,dict(version=manifest['version'],kind=manifest['kind'],manifest_sha256=digest))
    handle=_Capture(inv.path,inv.root_id,inv.parents,tuple(sorted(inv.files.items())),digest,manifest['kind'],tuple(sorted(inv.dirs.items())),manifest['version'])
    if handle.kind in _INDIVIDUAL:
        _verify_individual(handle,live_master=live_master)
    else:
        _verify_capture(handle)
    return handle


def _read_manifest(handle,inv,names):
    raw=pb._read_bytes(inv.path/_MANIFEST,limit=None,expected=inv.files[_MANIFEST])
    manifest=pb._parse(raw,limit=None)
    if (set(manifest)!={'version','kind','capture_id','source_descriptor','descriptor_sha256',
                         'source_databases','source_fences','databases','artifacts','parent_sha256',
                         'destination_root_id','destination_db_ids'} or
            type(manifest['version']) is not int or manifest['version']!=handle.version or
            type(manifest['capture_id']) is not str or not re.fullmatch(r'[a-f0-9]{32}',manifest['capture_id']) or
            (manifest['parent_sha256'] is not None if handle.kind!='INACTIVE' else not pf._valid_digest(manifest['parent_sha256'])) or
            pp._digest(raw)!=handle.manifest_sha256 or
            manifest.get('kind')!=handle.kind or
            pb._canonical(manifest.get('destination_root_id'))!=pb._canonical(list(inv.root_id)) or
            pb._canonical(manifest.get('destination_db_ids'))!=pb._canonical({n:list(inv.files[n]) for n in names}) or
            pb._canonical(pb._read_file(inv.path/_COMPLETE))!=pb._canonical(dict(version=handle.version,kind=handle.kind,manifest_sha256=handle.manifest_sha256))):
        raise BoundaryError('PERSISTENT_CAPTURE_MANIFEST_MISMATCH')
    desc=manifest['source_descriptor']; digest=manifest['descriptor_sha256']
    if type(desc) is not dict or pp._digest(pb._canonical(desc))!=digest or type(desc.get('descriptor_version')) is not int or desc['descriptor_version']!=handle.version:
        raise BoundaryError('PERSISTENT_CAPTURE_DESCRIPTOR_MISMATCH')
    return manifest


def _verify_capture(handle):
    inv=_inventory(handle)
    manifest=_read_manifest(handle,inv,_NAMES)
    desc=manifest['source_descriptor']; digest=manifest['descriptor_sha256']
    dbs,snaps=_observe_pair(inv,desc,digest)
    if _records(dbs,snaps,desc)!=manifest['databases']:
        raise BoundaryError('PERSISTENT_CAPTURE_CONTENT_MISMATCH')
    _verify_artifacts(inv,desc,manifest['artifacts'])
    if (type(manifest['source_databases']) is not list or len(manifest['source_databases'])!=2 or
            type(manifest['source_fences']) is not list or len(manifest['source_fences'])!=2):
        raise BoundaryError('PERSISTENT_CAPTURE_MANIFEST_MISMATCH')
    for source,target in zip(manifest['source_databases'],manifest['databases']):
        if (type(source) is not dict or set(source)!=set(target) or
                any(source[k]!=target[k] for k in set(target)-{'sha256','byte_count'}) or
                not pf._valid_digest(source['sha256']) or type(source['byte_count']) is not int or source['byte_count']<=0):
            raise BoundaryError('PERSISTENT_CAPTURE_SOURCE_MISMATCH')
    for index,(binding,snap,fence) in enumerate(zip(_capture_bindings(desc,digest),snaps,manifest['source_fences'])):
        if type(fence) is not dict or set(fence)!={'record','sha256'}:
            raise BoundaryError('PERSISTENT_CAPTURE_FENCE_MISMATCH')
        record=fence['record']
        if handle.version==2 and index==1:
            _check_v2_terminal(dbs[1],desc,digest,record,manifest['artifacts'],manifest_rows=True)
        else:
            pf._check_record(record,binding)
        count=snap[3][0] if index==0 else snap[3][1]
        if (record['state']!='CLEAN' or fence['sha256']!=_source_fence_digest(record,binding) or
                record['last_terminal']['content_sha256']!=snap[2] or record['last_terminal']['revision_or_count']!=count):
            raise BoundaryError('PERSISTENT_CAPTURE_FENCE_MISMATCH')
    inv.validate()
    return manifest


def _capture_pair(ref):
    """Quiescent strict capture in existing OPERATIONS -> MASTER lease order."""
    return _capture_selected(ref,'BACKUP')


def _capture_individual(ref,role):
    if type(role) is not str or role not in ('MASTER','OPERATIONS'):
        raise BoundaryError('PERSISTENT_CAPTURE_ROLE_INVALID')
    return _capture_selected(ref,role+'_BACKUP')


def _capture_selected(ref,kind):
    if type(ref) is not pr._ReadyPair:
        raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')
    v2=type(ref.prepared) is pp._PreparedPairV2
    if not v2 and type(ref.prepared) is not pp._PreparedPair:
        raise BoundaryError('PERSISTENT_READY_REF_REQUIRED')
    if kind!='BACKUP' and (kind not in _INDIVIDUAL or not v2):
        raise BoundaryError('PERSISTENT_CAPTURE_ROLE_INVALID')
    names=_NAMES if kind=='BACKUP' else (_INDIVIDUAL[kind],)
    indexes=tuple(_NAMES.index(n) for n in names)
    def hold(role):
        return pr._hold_inventory(pr._AttachedInventory(ref,role)) if v2 else pr._hold_role(ref,role)
    with hold('OPERATIONS') as oi, hold('MASTER') as mi:
        desc=oi.descriptor; digest=ref.prepared.descriptor_sha256
        if mi.descriptor!=desc:
            raise BoundaryError('PERSISTENT_CAPTURE_PAIR_MISMATCH')
        mf=pf._Fence(mi,mi.binding)
        if v2:
            oi._clean_marker()
            from ._ledger_publication import _LiveFence
            from . import _ledger_fence as lf
            path=oi.path/pf._NAMES['OPERATIONS']
            identity=pb._check(path,False,private=True)
            of=_LiveFence(oi,pb._read_file(path,limit=lf._fence_limit(oi.binding)),identity,_clean=True)
        else:
            of=pf._Fence(oi,oi.binding)
        master=pr._attach_master(mi); ops=pp._database(oi,pp._OPS)
        mv,ov=_validators(desc,digest,master)
        src=(master._db,ops)
        def observe_source():
            mi.validate(); oi.validate()
            snaps=(_observe(src[0],validator=mv),_observe(src[1],validator=ov))
            cross=_cross(master,ops,desc,digest)
            if (cross.digest,cross.revision)!=(snaps[0][2],snaps[0][3][0]):
                raise BoundaryError('PERSISTENT_CAPTURE_CROSS_MISMATCH')
            mf.confirm_clean(pr._evidence(snaps[0][2],snaps[0][3][0]))
            artifacts=_source_artifacts(oi,ops)
            if v2:
                of._check_record(of.record,of.file_id)
                _check_v2_terminal(ops,desc,digest,of.record,artifacts)
                of._check_record(of.record,of.file_id)
            else:
                of.confirm_clean(pr._evidence(snaps[1][2],snaps[1][3][1]))
            mi.validate();oi.validate();mf.check()
            return snaps,_records(src,snaps,desc),artifacts
        snaps,before,source_artifacts=observe_source()
        inv=_CaptureInventory()
        try:
            for name in names: inv.blank(name)
            targets=tuple(pp._database(inv,n) for n in names)
            for i,target in zip(indexes,targets):
                source,snap,validator=src[i],snaps[i],(mv,ov)[i]
                if _copy(source,target,snap[:2],validator=validator)!=snap:
                    raise BoundaryError('PERSISTENT_CAPTURE_CONTENT_MISMATCH')
                # SQLite backup closes first; flush the actual destination bytes.
                with target.path.open('r+b') as f:
                    if pb._identity(os.fstat(f.fileno()))!=inv.files[target.path.name]:
                        raise BoundaryError('PERSISTENT_CAPTURE_FILE_CHANGED')
                    os.fsync(f.fileno())
            if kind=='BACKUP':
                target_dbs,target_snaps=_observe_pair(inv,desc,digest)
            else:
                target_db,target_snap=_observe_individual(inv,desc,digest,names[0],master,before[0])
                target_dbs,target_snaps=(target_db,),(target_snap,)
            artifacts=[]
            if pp._OPS in names:
                artifacts=_copy_artifacts(inv,_source_artifact_bytes(oi,ops,source_artifacts))
                _verify_artifacts(inv,desc,artifacts)
                if kind!='BACKUP':
                    _check_v2_terminal(target_dbs[0],desc,digest,of.record,artifacts,manifest_rows=True)
            if target_snaps!=tuple(snaps[i] for i in indexes) or observe_source()!=(snaps,before,source_artifacts):
                raise BoundaryError('PERSISTENT_CAPTURE_SOURCE_CHANGED')
            manifest=dict(version=desc['descriptor_version'],kind=kind,capture_id=uuid.uuid4().hex,
                source_descriptor=desc,descriptor_sha256=digest,source_databases=before,
                source_fences=[dict(record=f.record,sha256=_source_fence_digest(f.record,f.binding)) for f in (mf,of)],
                databases=_records(target_dbs,target_snaps,desc,names=names),artifacts=artifacts,parent_sha256=None,
                destination_root_id=list(inv.root_id),destination_db_ids={n:list(inv.files[n]) for n in names})
            if kind=='BACKUP':
                return _finish(inv,manifest)
            handle=_finish(inv,manifest,live_master=master if pp._OPS in names else None)
            if observe_source()!=(snaps,before,source_artifacts):
                raise BoundaryError('PERSISTENT_CAPTURE_SOURCE_CHANGED')
            return handle
        except BaseException as exc:
            exc.add_note('Preserved incomplete synthetic capture: '+str(inv.path))
            raise


def _individual_source(manifest,desc,digest):
    """Both recorded source roles, including the one not copied."""
    from . import _ledger_fence as lf, _ledger_v2 as fmt
    rows=manifest['source_databases']; fences=manifest['source_fences']
    if type(rows) is not list or len(rows)!=2 or type(fences) is not list or len(fences)!=2:
        raise BoundaryError('PERSISTENT_CAPTURE_MANIFEST_MISMATCH')
    for i,(row,fence,binding,key) in enumerate(zip(rows,fences,_capture_bindings(desc,digest),('master','operations'))):
        if (type(row) is not dict or set(row)!={'name','identity','generation','content_sha256','counts','sha256','byte_count','digest_format'} or
                row['name']!=_NAMES[i] or row['identity']!=binding.logical_identity or
                type(row['generation']) is not int or row['generation']!=1 or row['digest_format']!=desc[key]['digest_format'] or
                not pf._valid_digest(row['sha256']) or not pf._valid_digest(row['content_sha256']) or
                type(row['byte_count']) is not int or row['byte_count']<=0 or type(row['counts']) is not list or
                len(row['counts'])!=(1 if i==0 else len(fmt._COUNT_NAMES)) or
                any(type(c) is not int or c<0 for c in row['counts'])):
            raise BoundaryError('PERSISTENT_CAPTURE_SOURCE_MISMATCH')
        if type(fence) is not dict or set(fence)!={'record','sha256'}:
            raise BoundaryError('PERSISTENT_CAPTURE_FENCE_MISMATCH')
        record=fence['record']
        (pf._check_record if i==0 else lf._check_record)(record,binding)
        terminal=record['last_terminal']
        if (record['state']!='CLEAN' or fence['sha256']!=_source_fence_digest(record,binding) or
                terminal['content_sha256']!=row['content_sha256'] or terminal['revision_or_count']!=row['counts'][i]):
            raise BoundaryError('PERSISTENT_CAPTURE_FENCE_MISMATCH')
    return rows


def _logical_record(row):
    return {k:v for k,v in row.items() if k not in ('sha256','byte_count')}


def _observe_individual(inv,desc,digest,name,master,source_master):
    """Observe the selected DB; OPS requires the actual exact MASTER snapshot."""
    if name==pp._MASTER:
        master=_master(inv,desc,digest)
        mv,_=_validators(desc,digest,master)
        return master._db,_observe(master._db,validator=mv)
    db=pp._database(inv,name)
    mv,ov=_validators(desc,digest,master)
    snap=_observe(db,validator=ov)
    msnap=_observe(master._db,validator=mv)
    if _logical_record(_records((master._db,),(msnap,),desc,names=(pp._MASTER,))[0])!=_logical_record(source_master):
        raise BoundaryError('PERSISTENT_CAPTURE_MASTER_EVIDENCE_MISMATCH')
    cross=_cross(master,db,desc,digest)
    if (cross.digest,cross.revision)!=(source_master['content_sha256'],source_master['counts'][0]):
        raise BoundaryError('PERSISTENT_CAPTURE_CROSS_MISMATCH')
    if _observe(master._db,validator=mv)!=msnap:
        raise BoundaryError('PERSISTENT_CAPTURE_MASTER_EVIDENCE_MISMATCH')
    return db,snap


def _verify_individual_capture(handle,*,master_evidence=None):
    """Verify archived evidence only, never issue a live authority."""
    return _verify_individual(handle,master_evidence=master_evidence)


def _verify_individual(handle,*,master_evidence=None,live_master=None):
    inv=_inventory(handle,individual=True)
    name=_INDIVIDUAL[handle.kind]; i=_NAMES.index(name)
    manifest=_read_manifest(handle,inv,(name,))
    desc=manifest['source_descriptor']; digest=manifest['descriptor_sha256']
    rows=_individual_source(manifest,desc,digest)
    if i==0:
        if master_evidence is not None or live_master is not None:
            raise BoundaryError('PERSISTENT_CAPTURE_MASTER_EVIDENCE_UNEXPECTED')
        master=None
        if manifest['artifacts']!=[] or inv.dirs or set(inv.files)!={name,_MANIFEST,_COMPLETE}:
            raise BoundaryError('PERSISTENT_CAPTURE_ARTIFACT_INVENTORY_MISMATCH')
    else:
        proof=None
        if live_master is not None and master_evidence is None:
            master=live_master
        elif live_master is None and type(master_evidence) is _Capture and master_evidence.kind in ('MASTER_BACKUP','BACKUP'):
            verify=_verify_individual_capture if master_evidence.kind=='MASTER_BACKUP' else _verify_capture
            proof=verify(master_evidence)
            if (proof['version']!=2 or proof['source_descriptor']!=desc or proof['descriptor_sha256']!=digest or
                    _logical_record(proof['databases'][0])!=_logical_record(rows[0])):
                raise BoundaryError('PERSISTENT_CAPTURE_MASTER_EVIDENCE_MISMATCH')
            master=_master(_inventory(master_evidence,individual=master_evidence.kind=='MASTER_BACKUP'),desc,digest)
        else:
            raise BoundaryError('PERSISTENT_CAPTURE_MASTER_EVIDENCE_REQUIRED')
    db,snap=_observe_individual(inv,desc,digest,name,master,rows[0])
    target=_records((db,),(snap,),desc,names=(name,))
    if (pb._canonical(target)!=pb._canonical(manifest['databases']) or
            _logical_record(target[0])!=_logical_record(rows[i])):
        raise BoundaryError('PERSISTENT_CAPTURE_CONTENT_MISMATCH')
    if i==1:
        _verify_artifacts(inv,desc,manifest['artifacts'])
        _check_v2_terminal(db,desc,digest,manifest['source_fences'][1]['record'],manifest['artifacts'],manifest_rows=True)
        if proof is not None and verify(master_evidence)!=proof:
            raise BoundaryError('PERSISTENT_CAPTURE_MASTER_EVIDENCE_MISMATCH')
    if i==1:
        # No further MASTER cross read after the proof's post-verification.
        # Recheck the OPS bytes and references after that proof verification.
        final_db=db
        final_snap=_observe(db,validator=_validators(desc,digest,master)[1])
        _verify_artifacts(inv,desc,manifest['artifacts'])
    else:
        final_db,final_snap=_observe_individual(inv,desc,digest,name,master,rows[0])
    if (final_snap!=snap or _records((final_db,),(final_snap,),desc,names=(name,))!=target or
            _read_manifest(handle,inv,(name,))!=manifest):
        raise BoundaryError('PERSISTENT_CAPTURE_CONTENT_MISMATCH')
    inv.validate()
    return manifest


def _inactive_candidate(handle):
    if type(handle) is not _Capture or handle.kind!='BACKUP':
        raise BoundaryError('PERSISTENT_CAPTURE_BACKUP_REQUIRED')
    manifest=_verify_capture(handle); source=_inventory(handle)
    inv=_CaptureInventory()
    try:
        for name in _NAMES:
            inv.blank(name); source.validate(); inv.validate()
            with (source.path/name).open('rb') as src,(inv.path/name).open('r+b') as dst:
                if pb._identity(os.fstat(src.fileno()))!=source.files[name] or pb._identity(os.fstat(dst.fileno()))!=inv.files[name]:
                    raise BoundaryError('PERSISTENT_CAPTURE_FILE_CHANGED')
                while block:=src.read(1024*1024):
                    if dst.write(block)!=len(block): raise BoundaryError('PERSISTENT_CAPTURE_SHORT_WRITE')
                dst.flush(); os.fsync(dst.fileno())
        artifacts=_copy_artifacts(inv,_capture_artifact_bytes(source,manifest['artifacts']))
        _verify_artifacts(inv,manifest['source_descriptor'],artifacts)
        dbs,snaps=_observe_pair(inv,manifest['source_descriptor'],manifest['descriptor_sha256'])
        if _records(dbs,snaps,manifest['source_descriptor'])!=manifest['databases'] or _verify_capture(handle)!=manifest:
            raise BoundaryError('PERSISTENT_CAPTURE_CONTENT_MISMATCH')
        return _finish(inv,dict(manifest,kind='INACTIVE',capture_id=uuid.uuid4().hex,artifacts=artifacts,
            parent_sha256=handle.manifest_sha256,destination_root_id=list(inv.root_id),
            destination_db_ids={n:list(inv.files[n]) for n in _NAMES}))
    except BaseException as exc:
        exc.add_note('Preserved incomplete synthetic candidate: '+str(inv.path))
        raise
