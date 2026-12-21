"""B2 local execution binding for an existing managed APPLY transition.

Not a security sandbox or general SQL API. No new durable state. The expected
adapter remains the source of mutation and selected-read expectations.
"""
import sqlite3
from . import _ledger_v2 as fmt
from ._ledger_mutation import _mutation_specs

_READ_PRAGMAS=frozenset(('encoding','integrity_check','foreign_key_check','quick_check','foreign_keys'))
_FUNCTIONS=frozenset(('count','max','min','sum','coalesce','json_extract','length','typeof','lower','upper','ifnull','abs','substr','hex','quote','total','group_concat','trim','instr','printf','json_valid'))


def _parameters(p):
    return type(p) is tuple and all(v is None or fmt._integer(v) or fmt._text(v) for v in p)


class _BusinessGate:
    def __init__(self,witness):
        self.witness=witness
        self._inserts,self._updates=_mutation_specs(witness._publication.binding) if witness._publication is not None else _mutation_specs()
        self.sql=witness._sql
        self.conn=witness._conn
        self.pending=None
        self.statement=None
        self.failed=False
        self.closed=False
        self._driver_abort=None

    def _fail(self):
        self.failed=True
        self.witness._failed=True

    def _set_authorizer(self,callback):
        self.conn.set_authorizer(callback)

    def _reset(self,callback,phase):
        try:
            self._set_authorizer(callback)
        except BaseException as exc:
            self._fail()
            self.sql._cleanup_errors.append('B2_AUTHORIZER_'+phase+':'+type(exc).__name__)
            raise

    def install(self):
        fmt._require(self.sql._business_gate is self and not self.closed)
        self._reset(self.authorize,'INSTALL')

    def authorize(self,op,a,b,db,source):
        s=self.statement
        allowed=False
        if s is not None and not self.failed and source is None:
            if op in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ):
                allowed=op==sqlite3.SQLITE_SELECT or db in ('main','temp')
            elif op==sqlite3.SQLITE_FUNCTION: allowed=b in _FUNCTIONS
            elif op==sqlite3.SQLITE_PRAGMA: allowed=a in _READ_PRAGMAS and b is None
            elif op==sqlite3.SQLITE_INSERT: allowed=s in self._inserts and a==self._inserts[s][0] and db=='main'
            elif op==sqlite3.SQLITE_UPDATE: allowed=s in self._updates and a==self._updates[s][0] and b in self._updates[s][3] and db=='main'
        if allowed: return sqlite3.SQLITE_OK
        self._fail()
        return sqlite3.SQLITE_DENY

    def run(self,s,p):
        """One exact execution requested by an explicit adapter read/write path."""
        try:
            fmt._require(not self.failed and not self.closed and not self.witness._failed
                         and self.pending is None and self.statement is None
                         and type(s) is str and _parameters(p) and s.count('?')==len(p),
                         'B2_EXECUTION_BLOCKED')
            self.pending=(s,p)
            result=self.witness.execute(s,p)
            fmt._require(self.pending is None and not self.failed and not self.witness._failed,
                         'B2_EXECUTION_UNCONFIRMED')
            return result
        except BaseException:
            self._fail()
            raise
        finally:
            self.pending=None

    def execute(self,s,p,on_executed,witness,driver):
        """Consume the exact permit at the existing SQL driver boundary."""
        try:
            fmt._require(not self.failed and not self.closed and not self.witness._failed
                         and self.statement is None and witness is self.witness
                         and on_executed is None and type(s) is str and _parameters(p)
                         and self.pending==(s,p),'B2_UNARMED_SQL')
            self.pending=None
            self.statement=s
            try:
                # Authorization is prepare-time; reinstall invalidates cached statements.
                self._reset(self.authorize,'ENTER')
                try:
                    return driver(s,p,on_executed=on_executed)
                except sqlite3.Error as exc:
                    code=getattr(exc,'sqlite_errorcode',None)
                    if (not self.failed and not self.witness._failed and
                            type(code) is int and (code & 255) in (sqlite3.SQLITE_ERROR,sqlite3.SQLITE_CONSTRAINT) and
                            not self.sql._cleanup_errors and s in (*self._inserts,*self._updates)):
                        self._driver_abort=exc
                    raise
            finally:
                self.statement=None
                self._reset(self.authorize,'EXIT')
        except BaseException:
            self._fail()
            raise

    def close(self):
        if self.closed: return
        self.statement=None
        self.pending=None
        self._reset(None,'REMOVE')
        self.closed=True
        self.sql._business_gate=None


class _VerifiedReads:
    """Private adapter's schema/inventory reads, not an unarmed witness API."""
    def __init__(self,gate): self.gate=gate
    def execute(self,statement,parameters=()): return self.gate.run(statement,parameters)
