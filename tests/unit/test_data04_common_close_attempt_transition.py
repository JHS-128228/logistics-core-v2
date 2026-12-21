"""CC144-S02: exact existing lifecycle delta, no new workflow policy."""
import json
import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy

from logistics_core import _persistent_runtime as pr
from logistics_core._ledger_replay import _logical_records
from logistics_core.backup import _validate_workflow_recovery, _WORKFLOW_TABLES
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind, make_execution_code
from logistics_core.operation_store import _canonical, _digest
from logistics_core.order_workflow import validate_transition
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs
import test_data04_common_close_continuity as fixture


def states(kind='F', count=1):
    work=f'NV01-20261203-{kind}01'
    session='NV01-20261203'
    before={'session':[[session,'NV01','2026-12-03','OPEN','EVIDENCE_INIT',None]],
            'work':[[work,'NV01','2026-12-03',kind,1,session,'PARTIAL','EVIDENCE_PAUSE']],
            'attempts':[[make_execution_code(work,n),work,n,'PARTIAL','EVIDENCE_PAUSE'] for n in range(1,count+1)],
            'run':[[work,session,1,'IN_PROGRESS','EVIDENCE_START',None]],
            'revisions':[[work,1,'{}','EVIDENCE_START']],
            'order_domain':{}}
    if kind=='Q':
        before.update(session=[],run=[],revisions=[]); before['work'][0][5]=None
    after=deepcopy(before); after['work'][0][6:]=['RUNNING',None]
    after['attempts'].append([make_execution_code(work,count+1),work,count+1,'RUNNING',None])
    from logistics_core.order_workflow import ORDER_NAMES
    before['order_domain']={k:[] for k in ORDER_NAMES}; after['order_domain']=deepcopy(before['order_domain'])
    return work,before,after


class AttemptTransitionTests(unittest.TestCase):
    def test_common_resume_preserves_session_scope_prior_attempts(self):
        for kind in ('Q','P','F'):
            with self.subTest(kind=kind):
                w,b,a=states(kind)
                validate_transition({'action':'RESUME','args':{'work':w}},b,a,w)
    def test_resume_rejects_drift(self):
        w,b,a=states(); plan={'action':'RESUME','args':{'work':w}}
        mutations=[lambda x:x['session'][0].__setitem__(slice(3,6),['CLOSED','EVIDENCE_INIT','EVIDENCE_FAKE']),
                   lambda x:x['run'][0].__setitem__(3,'COMPLETED'),
                   lambda x:x['revisions'][0].__setitem__(1,2),
                   lambda x:x['attempts'][0].__setitem__(4,'EVIDENCE_FAKE'),
                   lambda x:x['attempts'][-1].__setitem__(2,3),
                   lambda x:x['attempts'].append(x['attempts'][-1][:]),
                   lambda x:x['work'][0].__setitem__(5,None),
                   lambda x:x['work'][0].__setitem__(7,'EVIDENCE_FAKE')]
        for n,mutate in enumerate(mutations):
            with self.subTest(n=n):
                x=deepcopy(a); mutate(x)
                with self.assertRaises(ValueError): validate_transition(plan,b,x,w)
    def test_pause_only_finishes_current_attempt(self):
        w,b,a=states('P'); running=a
        for failed,state in ((False,'PARTIAL'),(True,'FAILED')):
            plan={'action':'PAUSE','args':{'execution':running['attempts'][-1][0],'evidence':'EVIDENCE_STOP','failed':failed}}
            stopped=deepcopy(running); stopped['work'][0][6:]=[state,'EVIDENCE_STOP']; stopped['attempts'][-1][3:]=[state,'EVIDENCE_STOP']
            validate_transition(plan,running,stopped,w)
            stopped['session'][0][3]='CLOSED'; stopped['session'][0][5]='EVIDENCE_STOP'
            with self.assertRaises(ValueError): validate_transition(plan,running,stopped,w)
    def test_no_attempt_count_cap_or_lexicographic_error(self):
        w,b,a=states(count=99)
        a['attempts'].sort(key=lambda x:x[0])
        validate_transition({'action':'RESUME','args':{'work':w}},b,a,w)
    def test_real_f_pause_resume_and_correlated_logical_replay(self):
        ref=fixture.CommonCloseContinuityTests.create(self)
        a=obs('A',initial_quantity=4,remaining_quantity=4)
        with pr._open_workflow(ref) as r:
            e=fixture.CommonCloseContinuityTests.query(self,r,'ONE',(a,),0)
            t=good(r.order_view('NV01'))['shipments'][0][1]
            p=good(r.execute('start_close','CMD_START_F','NV01',DAY,WorkKind.F,(t,),e,'EVIDENCE_START'))
            good(r.execute('pause','CMD_PAUSE',p['after']['attempts'][0][0],'EVIDENCE_PAUSE'))
            receipt=good(r.execute('resume','CMD_RESUME',p['work']))
            self.assertEqual(receipt['after']['session'][0][3],'OPEN')
            self.assertEqual(receipt['after']['run'][0][3],'IN_PROGRESS')
            self.assertEqual(receipt['after']['attempts'][-1][2],2)
            binding=r._guard.fence.binding
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_RESUME')),receipt)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            reg=c.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall()
            aud=c.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
            wf=[c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        domain=receipt['after']['order_domain']
        _validate_workflow_recovery([[],reg,aud],wf,allow_unresolved=True,order_domain=domain,logical_records=iter(records))
        row,audit=records[-1]; plan=json.loads(row[6]); body=json.loads(row[11]); self.assertEqual(plan['action'],'RESUME')
        body['after']['session'][0][3]='CLOSED'; body['after']['session'][0][5]='EVIDENCE_FAKE'
        with self.assertRaises(ValueError): validate_transition(plan,body['before'],body['after'],body['work'])
        text=_canonical(body); altered=(*row[:11],text,_digest(text)); aa=(*audit[:6],_canonical(body['after']),*audit[7:]); altered_wf=deepcopy(wf); altered_wf[2]=[tuple(body['after']['session'][0])]
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            _validate_workflow_recovery([[],reg,aud],altered_wf,allow_unresolved=True,order_domain=domain,logical_records=iter([*records[:-1],(altered,aa)]))
