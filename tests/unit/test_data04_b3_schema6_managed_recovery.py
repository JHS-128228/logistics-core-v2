"""Existing managed recovery and Strict Backup, isolated synthetic schema6 files."""
import hashlib
import multiprocessing as mp
import shutil
import signal
import sys
import unittest
from unittest.mock import patch
from logistics_core import (_persistent_runtime as pr, _persistent_backup as backup,
    _persistent_diagnosis as diag, _persistent_boundary as pb, _persistent_fence as pf,
    order_workflow as flow)
from logistics_core._db_boundary import BoundaryError
from logistics_core._ledger_terminal import _ClosedPublication
from logistics_core.database import _Sql
from logistics_core.identifiers import WorkKind
from test_order_resolution import newer
import test_data04_b3_schema6_managed_cross_day as base

DAY,NEXT=base.DAY,base.NEXT


def finish(r,execution,work,coverage,occurrence,target,key,number):
    return r.execute('finish_close_cycle',key,execution,'EVIDENCE_SYN',
        mock_boxes=(flow.MockBox('CP01',work,1,target,1,number),),
        resolutions={target:{'disposition':'MOCK_COMPLETED','occurrences':[list(occurrence)]}},coverage_execution=coverage)


def _child(config,pipe,mode,execution,work,coverage,occurrence,target):
    ref=pr._load_open_config(config)
    with pr._open_workflow(ref) as r:
        if mode=='idle':
            pipe.send(('IDLE',));pipe.recv();return
        original=_ClosedPublication.publish
        execute=_Sql._execute_cursor
        def terminal(pub):
            pending=pub.old['pending_intent']
            if (pending and pending['action']=='FINISH_CLOSE_CYCLE' and pending['stage']=='APPLY'
                    and pub.new['reason']=='COMMAND_TERMINAL'):
                pipe.send(('APPLY',pending['key']));pipe.recv()
            return original(pub)
        def journal(sql,statement,parameters,*,on_executed=None):
            result=execute(sql,statement,parameters,on_executed=on_executed)
            if statement.startswith('INSERT INTO mock_box_tracking'):
                pipe.send(('JOURNAL',));pipe.recv()
            return result
        with patch.object(_ClosedPublication,'publish',terminal),patch.object(_Sql,'_execute_cursor',journal if mode=='journal' else execute):
            result=finish(r,execution,work,coverage,occurrence,target,'CMD_CRASH_FINISH','000000000001')
        pipe.send(('UNEXPECTED_RETURN',str(result)))


def _child_i5(config,pipe,capture,groups):
    ref=pr._load_open_config(config)
    with pr._open_workflow(ref) as r:
        original=_ClosedPublication.publish
        def terminal(pub):
            pending=pub.old['pending_intent']
            if (pending and pending['action']=='RESUME' and pending['stage']=='APPLY'
                    and pub.new['reason']=='COMMAND_TERMINAL'):
                pipe.send(('RESUME_APPLY',pending['key']));pipe.recv()
            return original(pub)
        with patch.object(_ClosedPublication,'publish',terminal):
            result=r.day_start('CP01',NEXT,lambda *args:(capture,groups),as_of=capture.acquired_at+base.timedelta(minutes=1))
        pipe.send(('UNEXPECTED_RETURN',str(result)))


@unittest.skipUnless(sys.platform=='linux','Linux process-death and persistent lease fixture')
class ManagedRecoveryTests(unittest.TestCase):
    setUp=base.ManagedCrossDayTests.setUp
    good=base.ManagedCrossDayTests.good
    lines=base.ManagedCrossDayTests.lines
    capture=base.ManagedCrossDayTests.capture
    day_start=base.ManagedCrossDayTests.day_start
    query=base.ManagedCrossDayTests.query

    def hashes(self,path=None):
        path=path or self.ref.path
        return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob('*') if p.is_file()}

    def prepare(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            self.day_start(r,DAY,self.capture((a,b)),(g,h),())
            e=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))['history'][-1]
            targets=tuple(sorted(flow._target('CP01',x) for x in ('D','E')))
            start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,targets,e,'EVIDENCE_SYN'))
        return a,b,g,h,start['after']['attempts'][0][0],start['work'],e

    def stop(self,mode,e,w,c,a):
        ctx=mp.get_context('spawn');recv,send=ctx.Pipe()
        p=ctx.Process(target=_child,args=(pr._open_config(self.ref),send,mode,e,w,c,a.occurrence,flow._target('CP01','D')))
        p.start();send.close()
        try:
            self.assertTrue(recv.poll(60),mode)
            value=recv.recv();self.assertEqual(value[0],mode.upper(),value)
        finally:
            if p.is_alive():p.kill()
            p.join(10);recv.close()
        self.assertEqual(p.exitcode,-signal.SIGKILL);return value

    def finish_residual(self,r,b,w,c):
        resumed=self.good(r.execute('resume','CMD_RESIDUAL_RESUME',w));e=resumed['after']['attempts'][-1][0]
        end=self.good(finish(r,e,w,c,b.occurrence,flow._target('CP01','E'),'CMD_RESIDUAL_FINISH','000000000002'))
        self.assertEqual(end['after']['session'][0][3],'CLOSED')
        self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),2)

    def test_committed_partial_close_process_death_recover_and_finish(self):
        a,b,g,h,e,w,c=self.prepare();value=self.stop('apply',e,w,c,a)
        record=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
        self.assertEqual(record['state'],'DIRTY');self.assertEqual(record['pending_intent']['stage'],'APPLY')
        before=self.hashes();diagnosis=diag._diagnose_pending(self.ref,'OPERATIONS')
        self.assertFalse(diagnosis.authority);self.assertEqual((diagnosis.key,diagnosis.outcome),(value[1],'APPLIED_HISTORY'))
        self.assertEqual(self.hashes(),before)
        with self.assertRaises(BoundaryError):backup._capture_pair(self.ref)
        self.assertEqual(self.hashes(),before)
        with pr._open_workflow(pr._load_open_config(pr._open_config(self.ref))) as r:
            self.assertGreater(r._guard.fence.record['epoch'],record['epoch']);self.assertIsNone(r._guard.fence.record['pending_intent'])
            receipt=self.good(r.history(value[1]));self.assertEqual(receipt,diagnosis.evidence)
            self.assertEqual(receipt['after']['run'][0][3],'IN_PROGRESS')
            self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),1)
            self.finish_residual(r,b,w,c)
            final=self.good(r.order_view('CP01'))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.good(r.order_view('CP01')),final)

    def test_ordinary_running_process_death_protects_then_existing_pause_allows_reconcile(self):
        a,b,g,h,e,w,c=self.prepare();self.stop('idle',e,w,c,a)
        record=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
        self.assertEqual(record['state'],'DIRTY');self.assertIsNone(record['pending_intent'])
        with pr._open_workflow(self.ref) as r:
            a2=newer(a,status='SHIPPED',confirmation='YES');b2=newer(b)
            current=self.capture((a2,b2),('A','B'),NEXT)
            # Ordinary P/F (not automatic I5 rollover) is intentionally excluded
            # from auto release by the approved I5 contract. Do not equate
            # successful DB authority recovery with external effect clearance.
            held=r.day_start('CP01',NEXT,lambda *a:self.fail('ordinary RUNNING must not fetch'),as_of=current.acquired_at+base.timedelta(minutes=1))
            self.assertEqual((held.status,held.reason),('DEFERRED','DAY_START_RUNNING_CLOSE_REQUIRES_EXISTING_RECOVERY'))
            self.assertIn(w,held.pending_works)
            self.good(r.execute('pause','CMD_EXISTING_PAUSE',e,'EVIDENCE_SYN'))
            result=self.day_start(r,NEXT,current,(g,h),('A','B'))
            self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
            ships={s[3]:s for s in v['domain']['shipments']}
            self.assertEqual(ships['D'][5],'EXTERNAL_SHIPMENT_RECONCILED');self.assertEqual(ships['E'][4],'OPEN')
            self.assertFalse(v['domain']['mock_box_tracking'])
            t=flow._target('CP01','E');e2=v['history'][-1]
            start=self.good(r.execute('start_close','CMD_NEW_F','CP01',NEXT,WorkKind.F,(t,),e2,'EVIDENCE_SYN'))
            end=self.good(finish(r,start['after']['attempts'][0][0],start['work'],e2,b2.occurrence,t,'CMD_NEW_END','000000000009'))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),1)

    def test_i5_resume_commit_process_death_reenters_without_duplicate_capture(self):
        a,b,g,h,e,w,c=self.prepare()
        with pr._open_workflow(self.ref) as r:
            self.good(r.execute('pause','CMD_EXISTING_PAUSE',e,'EVIDENCE_SYN'))
        a2=newer(a,status='SHIPPED',confirmation='YES');b2=newer(b)
        current=self.capture((a2,b2),('A','B'),NEXT)
        ctx=mp.get_context('spawn');recv,send=ctx.Pipe()
        p=ctx.Process(target=_child_i5,args=(pr._open_config(self.ref),send,current,(g,h)))
        p.start();send.close()
        try:
            self.assertTrue(recv.poll(60));value=recv.recv();self.assertEqual(value[0],'RESUME_APPLY',value)
        finally:
            if p.is_alive():p.kill()
            p.join(10);recv.close()
        self.assertEqual(p.exitcode,-signal.SIGKILL)
        record=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
        self.assertEqual(record['pending_intent']['action'],'RESUME');self.assertEqual(record['pending_intent']['stage'],'APPLY')
        with pr._open_workflow(self.ref) as r:
            self.good(r.history(value[1]))
            result=r.day_start('CP01',NEXT,lambda *a:self.fail('duplicate capture'),as_of=current.acquired_at+base.timedelta(minutes=2))
            self.assertEqual(result.status,'OPENED',result);self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
            ships={s[3]:s for s in v['domain']['shipments']}
            self.assertEqual(ships['D'][5],'EXTERNAL_SHIPMENT_RECONCILED');self.assertEqual(ships['E'][4],'OPEN')
            self.assertFalse(v['domain']['mock_box_tracking'])
            t=flow._target('CP01','E');e2=v['history'][-1]
            start=self.good(r.execute('start_close','CMD_NEW_F','CP01',NEXT,WorkKind.F,(t,),e2,'EVIDENCE_SYN'))
            end=self.good(finish(r,start['after']['attempts'][0][0],start['work'],e2,b2.occurrence,t,'CMD_NEW_END','000000000009'))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),1)

    def test_mid_transaction_death_remains_protected(self):
        a,b,g,h,e,w,c=self.prepare();self.stop('journal',e,w,c,a)
        self.assertTrue(list(self.ref.path.glob('*-journal')))
        before=self.hashes()
        with self.assertRaises(BoundaryError):diag._diagnose_pending(self.ref,'OPERATIONS')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):self.fail('unconfirmed transaction opened')
        with self.assertRaises(BoundaryError):backup._capture_pair(self.ref)
        self.assertEqual(self.hashes(),before)

    def test_individual_backup_and_inactive_protection_with_unfinished_run(self):
        a,b,g,h,e,w,c=self.prepare();before=self.hashes()
        m=backup._capture_individual(self.ref,'MASTER');self.addCleanup(shutil.rmtree,m.path)
        o=backup._capture_individual(self.ref,'OPERATIONS');self.addCleanup(shutil.rmtree,o.path)
        pair=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,pair.path)
        manifest=backup._verify_capture(pair)
        master=backup._verify_individual_capture(m)
        ops=backup._verify_individual_capture(o,master_evidence=m)
        self.assertEqual(ops,backup._verify_individual_capture(o,master_evidence=pair))
        self.assertEqual(master['source_descriptor'],manifest['source_descriptor']);self.assertEqual(self.hashes(),before)
        candidate=backup._inactive_candidate(pair);self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['databases'],manifest['databases'])
        for ref in (m,o,pair,candidate):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(ref):self.fail('backup acquired authority')
        self.assertEqual(self.hashes(),before)
        saved=self.hashes(candidate.path)
        with pr._open_workflow(self.ref) as r:
            self.good(finish(r,e,w,c,a.occurrence,flow._target('CP01','D'),'CMD_FIRST_FINISH','000000000001'))
            self.finish_residual(r,b,w,c)
        self.assertEqual(self.hashes(candidate.path),saved)
        self.assertEqual(backup._verify_capture(candidate)['databases'],manifest['databases'])
