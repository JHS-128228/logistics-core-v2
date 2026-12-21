"""Check existing logical replay against tampered I4a2 prefix, synthetic only."""
import json, shutil, sqlite3, unittest
from contextlib import closing
from datetime import timedelta
from logistics_core import _persistent_runtime as pr
from logistics_core.backup import _WORKFLOW_TABLES, _validate_workflow_recovery
from logistics_core._ledger_replay import _logical_records
from logistics_core._db_boundary import BoundaryError
from logistics_core.operation_store import _canonical, _digest
from logistics_core.identifiers import WorkKind
from test_data04_ds_s02_retirement_f01 import create, good, apply, obs, DAY

class PrefixTests(unittest.TestCase):
    def test_marker_removal_successor_forgery_and_ordering(self):
        ref=create(); self.addCleanup(shutil.rmtree,ref.path)
        with pr._open_workflow(ref) as r:
            e=good(r.execute('begin','CMD_OLD','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
            old=good(apply(r,'OLD',e,['A'],[],['A'],0))
            e=good(r.execute('begin','CMD_NEW','NV01',DAY+timedelta(days=1),WorkKind.Q))['after']['attempts'][-1][0]
            new=good(apply(r,'NEW',e,['A'],[obs('A',5)],['A'],0,1))
            h=good(r.execute('handoff_query_scope','CMD_HANDOFF',old['work'],'CMD_Q_NEW'))
            binding=r._guard.fence.binding
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            reg=c.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall()
            aud=c.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
            wf=[c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
            raw=c.execute('SELECT * FROM request_attempts').fetchall()
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        kw=dict(allow_unresolved=True,order_domain=h['after']['order_domain'],business_schema_version=5,request_rows=raw)
        _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(records),**kw)
        for key,field,value in [('CMD_NEW','continuity_contract',None),('CMD_NEW','continuity_contract',2),('CMD_HANDOFF','successor_command','CMD_Q_OLD'),('CMD_HANDOFF','successor_command','CMD_MISSING')]:
            with self.subTest(key=key,field=field,value=value):
                altered=list(records); i=next(i for i,(row,_) in enumerate(records) if row[2]==key)
                row,audit=records[i]; plan=json.loads(row[6])
                if value is None: plan['args'].pop(field)
                else: plan['args'][field]=value
                text=_canonical(plan); altered[i]=((*row[:6],text,_digest(text),*row[8:]),audit)
                with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
                    _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(altered),**kw)
        altered=list(records); i=next(i for i,(row,_) in enumerate(records) if row[2]=='CMD_Q_NEW'); j=next(i for i,(row,_) in enumerate(records) if row[2]=='CMD_HANDOFF')
        altered[i],altered[j]=altered[j],altered[i]
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(altered),**kw)

if __name__=='__main__': unittest.main(verbosity=2)
