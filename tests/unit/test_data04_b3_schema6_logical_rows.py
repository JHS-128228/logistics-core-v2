"""Schema6 row replay fixtures, not semantic workflow or restore authority."""
import hashlib
import json
import sqlite3
import unittest

from logistics_core import _ledger_v2 as fmt, _ledger_replay as replay
from logistics_core._persistent_schema import _OpsBindingSchema6Candidate, _OpsBindingV2
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql
from logistics_core.order_workflow import all_projection, projection

B = _OpsBindingSchema6Candidate('1'*32, '3'*64, '2'*32)
OLD = _OpsBindingV2('1'*32, '3'*64, '2'*32, 2, 5)
ACCOUNTS = ('CP01', 'NV01')
NAMES = ('orders','order_items','shipments','shipment_items','order_observations','order_coverage','mock_box_tracking')

def text(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)

def digest(value):
    return hashlib.sha256(text(value).encode()).hexdigest()

def domain(account, quantities=None):
    d = {n: [] for n in NAMES}
    if quantities is not None:
        d['orders'] = [[account,'O1']]
        d['order_items'] = [[account,i,'O1','{}',None] for i in ('A','B')]
        d['shipments'] = [[account,'D1','O1','001','HELD','SYN',None,None,None,None]]
        d['shipment_items'] = [[account,'D1',i,q,'O1'] for i,q in zip(('A','B'), quantities)]
    return d

# Explicit expected snapshots and changes. Lifecycle data is a representation
# fixture, intentionally NOT proof that a FINISH_QUERY applied these rows.
def records():
    reg, audits, bodies = [], [], []
    head = digest(['GENESIS','OPS_DELTA_V2',B.pair_id,B.descriptor_sha256,B.logical_identity,1,6])
    life = {k: [] for k in ('session','work','attempts','run','revisions')}
    for ordinal,(account,before,after) in enumerate((
            ('CP01',None,(2,None)), ('NV01',None,(9,4)),
            ('CP01',(2,None),(2,0)), ('CP01',(2,0),(1,0))),1):
        work = account+'-20261204-Q01'; op = f'{work}-D{ordinal:03d}'; key=f'CMD_TEST{ordinal}'
        plan = {'action':'FINISH_QUERY','args':{'execution':work+'-E01','evidence':'EVIDENCE_SYN','observed_count':0,
                 'batch':{'observations':[]},'config':{'identity':'1'*32,'contract_id':1,
                 'limits':{'deliveries':None,'boxes_per_delivery':None,'boxes_per_cohort':None}}}}
        old,new=domain(account,before),domain(account,after)
        changes=[]
        if before is None:
            for name in NAMES:
                for row in new[name]:
                    k=row[:3] if name=='shipment_items' else row[:2]
                    changes.append(dict(table=name,key=k,before=None,after=row))
        else:
            for a,b in zip(old['shipment_items'],new['shipment_items']):
                if a!=b: changes.append(dict(table='shipment_items',key=a[:3],before=a,after=b))
        body=dict(operation_id=op,work=work,before=dict(life,order_domain=old),after=dict(life,order_domain=new))
        event=dict(format=2,ordinal=ordinal,operation_id=op,work=work,account=account,command_key=key,
                   plan_sha256=digest(plan),prev_event_sha256=head,lifecycle_before=life,lifecycle_after=life,
                   changes=changes,logical_result_sha256=digest(body))
        head=digest(event); stamp='SYN_STAMP'
        reg.append((op,work,key,ordinal,'WORKFLOW_TRANSITION',1,text(plan),digest(plan),'APPLIED',stamp,stamp,text(event),head))
        def ref(side):
            return text(dict(format=2,ordinal=ordinal,side=side.upper(),event_sha256=head,
                             logical_snapshot_sha256=digest(body[side])))
        audits.append((ordinal,op,1,'WORKFLOW',work,ref('before'),ref('after'),'FINISH_QUERY',key,stamp))
        bodies.append(body)
    return reg,audits,bodies

class Schema6LogicalRowsTests(unittest.TestCase):
    def test_reconstruct_multiline_interleaved_accounts(self):
        reg,aud,bodies=records()
        got=list(replay._logical_records(reg,aud,B,ACCOUNTS))
        self.assertEqual([json.loads(r[11]) for r,_ in got],bodies)
        self.assertEqual([r[12] for r,_ in got],[digest(b) for b in bodies])
        self.assertEqual(json.loads(got[-1][0][11])['after']['order_domain']['shipment_items'],
                         [['CP01','D1','A',1,'O1'],['CP01','D1','B',0,'O1']])

    def test_schema_mixing_rejected(self):
        reg,aud,_=records()
        with self.assertRaises(BoundaryError): list(replay._logical_records(reg,aud,OLD,ACCOUNTS))

    def test_wrong_before_even_if_rehashed(self):
        reg,aud,_=records(); row=list(reg[-1]); e=json.loads(row[11]); e['changes'][0]['before'][3]=999
        row[11]=text(e); row[12]=digest(e); reg[-1]=tuple(row)
        with self.assertRaisesRegex(BoundaryError,'BEFORE_MISMATCH'): list(replay._logical_records(reg,aud,B,ACCOUNTS))

    def test_audit_ref_tamper(self):
        reg,aud,_=records(); a=list(aud[-1]); a[5]=a[6]; aud[-1]=tuple(a)
        with self.assertRaisesRegex(BoundaryError,'AUDIT_MISMATCH'): list(replay._logical_records(reg,aud,B,ACCOUNTS))

    def test_plan_bytes_mismatch(self):
        reg,aud,_=records(); row=list(reg[-1]); p=json.loads(row[6]); p['args']['observed_count']=9; row[6]=text(p); reg[-1]=tuple(row)
        with self.assertRaisesRegex(BoundaryError,'PLAN_DIGEST_MISMATCH'): list(replay._logical_records(reg,aud,B,ACCOUNTS))

    def test_schema6_projection_and_sqlite_copy(self):
        with sqlite3.connect(':memory:') as source, sqlite3.connect(':memory:') as dest:
            self.addCleanup(source.close); self.addCleanup(dest.close)
            source.execute('PRAGMA foreign_keys=ON'); source.execute('BEGIN'); sql=_Sql(source,[])
            fmt._initialize_empty(sql,B)
            for a in ACCOUNTS:
                source.execute('INSERT INTO seller_accounts VALUES (?)',(a,))
                d=domain(a,(1,0))
                for n in NAMES:
                    for row in reversed(d[n]): source.execute('INSERT INTO '+n+' VALUES ('+','.join('?' for _ in row)+')',row)
            source.commit(); before=fmt._physical_snapshot(sql,B)
            source.backup(dest); copied=_Sql(dest,[])
            self.assertEqual(fmt._physical_snapshot(copied,B),before)
            expected={k:[tuple(row) for a in ACCOUNTS for row in domain(a,(1,0))[k]] for k in NAMES}
            self.assertEqual(all_projection(copied,schema_version=6),expected)
            self.assertEqual(projection(copied,'CP01',schema_version=6),{k:[tuple(r) for r in v] for k,v in domain('CP01',(1,0)).items()})
            with self.assertRaisesRegex(BoundaryError,'REPLAY_BINDING_UNSUPPORTED'):
                replay._full_replay(copied,B,ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True)

    def test_copied_ledger_reconstructs_final_rows(self):
        source=sqlite3.connect(':memory:'); dest=sqlite3.connect(':memory:')
        self.addCleanup(source.close); self.addCleanup(dest.close)
        source.execute('PRAGMA foreign_keys=ON'); source.execute('BEGIN'); sql=_Sql(source,[])
        fmt._initialize_empty(sql,B)
        reg,aud,bodies=records()
        for account,quantities in (('CP01',(1,0)),('NV01',(9,4))):
            source.execute('INSERT INTO seller_accounts VALUES (?)',(account,))
            for name,rows in domain(account,quantities).items():
                for row in rows:
                    source.execute('INSERT INTO '+name+' VALUES ('+','.join('?' for _ in row)+')',row)
        for name,rows in (('operation_registry',reg),('audit_trail',aud)):
            for row in rows: source.execute('INSERT INTO '+name+' VALUES ('+','.join('?' for _ in row)+')',row)
        source.commit(); source.backup(dest)
        copied=_Sql(dest,[])
        self.assertEqual(fmt._physical_snapshot(copied,B),fmt._physical_snapshot(sql,B))
        rr,aa=replay._read_records(copied)
        rebuilt={}
        for row,_ in replay._logical_records(rr,aa,B,ACCOUNTS):
            body=json.loads(row[11]); rebuilt[body['work'].split('-')[0]]=body['after']['order_domain']
        for account,expected in (('CP01',(1,0)),('NV01',(9,4))):
            self.assertEqual(rebuilt[account],domain(account,expected))
            self.assertEqual(rebuilt[account],{k:[list(r) for r in v] for k,v in projection(copied,account,schema_version=6).items()})
        # The fixture proves copying and representation, not permission to restore.
        with self.assertRaisesRegex(BoundaryError,'REPLAY_BINDING_UNSUPPORTED'):
            replay._full_replay(copied,B,ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True)

    def test_account_not_in_allowlist(self):
        reg,aud,_=records()
        with self.assertRaisesRegex(BoundaryError,'ACCOUNT_MISMATCH'):
            list(replay._logical_records(reg,aud,B,('CP01',)))

    def test_bad_projection_version(self):
        for version in (True,7,None):
            with self.subTest(version=version),self.assertRaises(BoundaryError): all_projection(None,schema_version=version)

if __name__=='__main__': unittest.main()
