"""R4-C2b1: native journal witness and approved SQL observation primitive.

Not an inventory exception, publication permit, or authority entry point.
The managed V2 owner must still bind this to its lease/fence/deadline and
_run lifecycle. No existing strict boundary is relaxed by this module.
"""
import os
import stat
import threading
from . import _persistent_boundary as pb
from ._db_boundary import BoundaryError, _identity
from ._persistent_schema import _verify_ops_v2_binding
from ._ledger_mutation import _mutation_specs, _ARTIFACT_STAGES, _RAW_RESERVE7
from .database import _Sql


def _native_journal_id(path):
    expected=pb._check(path,False,private=True)
    if os.name=='nt':
        from ._persistent_windows import journal_identity
        journal_identity(path,expected)
    else:
        fd=os.open(path,os.O_RDONLY|pb._file_flags())
        try:
            info=os.fstat(fd)
            if (_identity(info)!=expected or not stat.S_ISREG(info.st_mode) or
                    info.st_nlink!=1 or info.st_uid!=os.geteuid() or info.st_mode&0o077):
                raise BoundaryError('PERSISTENT_JOURNAL_CHANGED')
        finally:
            os.close(fd)
    if pb._check(path,False,private=True)!=expected:
        raise BoundaryError('PERSISTENT_JOURNAL_CHANGED')
    return expected


class _JournalWitness:
    """One SQL handle, one transaction; not a permission to bypass inventory.

    Construct only after the enclosing strict boundary and BEGIN IMMEDIATE.
    The existing executor revokes the witness before COMMIT/ROLLBACK.
    """
    def __init__(self,db,sql,binding):
        if type(sql) is not _Sql or db._active_write_sql is not sql or sql._live_journal is not None:
            raise BoundaryError("PERSISTENT_JOURNAL_CONTEXT_BLOCKED")
        self._db=db; self._sql=sql; self._conn=sql._conn
        self._inserts,self._updates=_mutation_specs(binding)
        self._artifact_stages=dict(_ARTIFACT_STAGES)
        if binding.business_schema_version==7: self._artifact_stages['RAW_RESERVE']=_RAW_RESERVE7
        self._pid=os.getpid(); self._thread=threading.get_ident()
        self._active=True; self._failed=False; self._sealed=False
        self._journal=None
        self._publication=None
        self._path=db.path.with_name(db.path.name+'-journal')
        self._root_id=pb._check(db.path.parent,True,private=True)
        self._db_id=pb._check(db.path,False,private=True)
        self._check()
        if self._present():
            raise BoundaryError('PERSISTENT_JOURNAL_PREEXISTING')
        if sql.execute('PRAGMA query_only')[0]!=[(0,)]:
            raise BoundaryError('PERSISTENT_JOURNAL_READ_ONLY')
        _verify_ops_v2_binding(sql,binding)
        self.observe()
        sql._live_journal=self

    def _check(self):
        if (not self._active or self._failed or type(self._sql) is not _Sql or
                self._sql._conn is not self._conn or self._sql._cleanup_errors or
                self._thread!=threading.get_ident() or self._pid!=os.getpid() or
                self._db._thread!=self._thread or not self._db._busy or
                self._db._active_write_sql is not self._sql or
                not self._conn.in_transaction):
            raise BoundaryError('PERSISTENT_JOURNAL_CONTEXT_BLOCKED')
        if (pb._check(self._db.path.parent,True,private=True)!=self._root_id or
                pb._check(self._db.path,False,private=True)!=self._db_id):
            raise BoundaryError('PERSISTENT_JOURNAL_ANCHOR_CHANGED')

    def _present(self):
        try: self._path.lstat()
        except FileNotFoundError: return False
        return True

    def _observe(self,*,after_write=False):
        self._check()
        actual=_native_journal_id(self._path) if self._present() else None
        if actual!=self._journal:
            if self._journal is not None or actual is None or not after_write:
                raise BoundaryError('PERSISTENT_JOURNAL_CHANGED')
            self._journal=actual
        return actual

    def observe(self):
        try: return self._observe()
        except BaseException:
            self._failed=True
            raise

    def execute(self,statement,parameters=()):
        try:
            self._check()
            if self._sealed:
                raise BoundaryError('PERSISTENT_JOURNAL_SQL_SEALED')
            write=statement in self._inserts or statement in self._updates
            if statement in self._artifact_stages.values():
                # Only the registered stage SQL for this exact live fence
                # predecessor is enabled. The expected-row adapter still
                # enforces one reference mutation and exact values.
                from ._ledger_fence import _PREFILE, _STORED
                pending=None if self._publication is None else self._publication.old['pending_intent']
                write=(pending is not None and any(
                    statement==self._artifact_stages[stage] and
                    (pending['action'],pending['stage'])==predecessor
                    for stage,predecessor in {**_PREFILE,**_STORED}.items()))
            if not write and not (statement.lstrip().upper().startswith('SELECT ') or statement in (
                    'PRAGMA encoding','PRAGMA integrity_check','PRAGMA foreign_key_check',
                    'PRAGMA quick_check','PRAGMA foreign_keys')):
                raise BoundaryError('PERSISTENT_JOURNAL_SQL_UNREGISTERED')
            self._observe()
            if write and self._publication is not None:
                self._publication.check()
            result=self._sql.execute(statement,parameters,_witness=self)
            self._observe(after_write=write)
            if write and self._publication is not None:
                self._publication.check()
            return result
        except BaseException:
            self._failed=True
            raise

    def seal(self):
        self.observe()
        self._sealed=True

    def _before_commit(self):
        self.observe()
        if not self._sealed:
            raise BoundaryError("PERSISTENT_JOURNAL_SQL_UNSEALED")
        if self._publication is not None:
            self._publication.before_commit()

    def _revoke(self):
        self._active=False
        if self._publication is not None:
            self._publication.revoke()
