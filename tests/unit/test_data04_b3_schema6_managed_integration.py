"""Actual existing managed owner, real file transactions, synthetic Q/P/F only."""
import json
import shutil
import unittest
from datetime import date
from logistics_core import _persistent_runtime as pr, _persistent_boundary as pb, _persistent_fence as pf, order_workflow as flow
from logistics_core.order_resolution import PlanningLimits, DeliveryComposition
from logistics_core.identifiers import WorkKind
from test_order_resolution import obs
import test_data04_b3_capture_v2 as cap

DAY=date(2026,12,11)
class ManagedSchema6Tests(unittest.TestCase):
    def good(self,result):
        self.assertTrue(result.ok,result);return result.value
    def setUp(self):
        self.ref=pr._create_pair_schema6(('CP01','NV01'),contract_id=1,limits=PlanningLimits(None,None,None))
        self.addCleanup(shutil.rmtree,self.ref.path)
        m=pr._PersistentMasterManager(self.ref)
        def write(action,n,**kw):
            return self.good(m.execute(action,change_id=f'S6-{n}',actor_ref='TEST',reason='SYNTHETIC',**kw))
        i=write('register_item',1,item_name='SYN ITEM',base_unit='PACK',manufacturer_box_qty=4).entity_id
        write('register_product',2,product_name='SYN SALE',components=((i,1),),code='SYN-ONE')
        write('register_contract',3,carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code='C',bands=(('C',257),))
    def test_actual_q_p_f_close_reopen(self):
        a,b,c=(obs(k,account='CP01',order_key=o,initial_quantity=q,remaining_quantity=q) for k,o,q in [('A','01',4),('B','01',4),('C','02',2)])
        p=cap.partition('p1',cap.scope())
        capture=cap.build((p,),(cap.result(p,(cap.page(a,b,c),)),),(a,b,c))
        groups=(DeliveryComposition('CP01','01','D',('A','B'),True,'HANJIN'),DeliveryComposition('CP01','02','E',('C',),True,'HANJIN'))
        with pr._open_workflow(self.ref) as r:
            q=self.good(r.execute('begin','CMD_Q','CP01',DAY,WorkKind.Q));e=q['after']['attempts'][0][0]
            self.good(r.execute('finish_query_cycle','CMD_QEND',e,'EVIDENCE_SYN',3,batch=capture.batch_for(('p1',),0),capture_v2=json.loads(capture.canonical),capture_sha256=capture.sha256,groups=groups))
            view=self.good(r.order_view('CP01')); self.assertEqual(len(view['shipments']),2); self.assertEqual(len(view['shipment_items']),3)
            for kind,k,nums,lines in [(WorkKind.P,'D',('9999999999','000000000010'),(a,b)),(WorkKind.F,'E',('000000000011',),(c,))]:
                t=flow._target('CP01',k);start=self.good(r.execute('start_close','CMD_START'+k,'CP01',DAY,kind,(t,),e,'EVIDENCE_SYN'))
                w=start['work'];execution=start['after']['attempts'][0][0]
                boxes=tuple(flow.MockBox('CP01',w,1,t,i,n) for i,n in enumerate(nums,1))
                resolutions={t:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence) for o in lines])}
                end=self.good(r.execute('finish_close_cycle','CMD_END'+k,execution,'EVIDENCE_SYN',mock_boxes=boxes,resolutions=resolutions,coverage_execution=e))
                self.assertEqual(end['after']['session'][0][3],'OPEN' if kind is WorkKind.P else 'CLOSED')
            last=self.good(r.order_view('CP01'));self.assertEqual(len(last['mock_box_tracking']),3)
        self.assertEqual(pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])['state'],'CLEAN')
        with pr._open_workflow(pr._load_open_config(pr._open_config(self.ref))) as r:
            self.assertEqual(self.good(r.order_view('CP01')),last)
            self.assertEqual(self.good(r.history('CMD_ENDE')),end)

    def query(self,r,key,execution,capture,groups,selected=('p1',),position=0):
        batch=capture.batch_for(selected,position)
        return self.good(r.execute('finish_query_cycle',key,execution,'EVIDENCE_SYN',len(batch['observations']),batch=batch,capture_v2=json.loads(capture.canonical),capture_sha256=capture.sha256,groups=groups))

    def lines(self):
        a,b=(obs(k,account='CP01',order_key=o,initial_quantity=2,remaining_quantity=2) for k,o in [('A','01'),('B','02')])
        return a,b,DeliveryComposition('CP01','01','D',('A',),True,'HANJIN'),DeliveryComposition('CP01','02','E',('B',),True,'HANJIN')

    def test_partial_query_run_resume_ack_loss(self):
        import sqlite3
        from unittest.mock import patch
        from logistics_core.database import _Sql,DbState
        a,b,g,h=self.lines();p,t=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        capture=cap.build((p,t),(cap.result(p,(cap.page(a),)),cap.result(t,(cap.page(b),))),(a,b))
        with pr._open_workflow(self.ref) as r:
            q=self.good(r.execute('begin','CMD_Q','CP01',DAY,WorkKind.Q));e=q['after']['attempts'][0][0]
            partial=self.query(r,'CMD_Q1',e,capture,(g,)); self.assertEqual(partial['after']['work'][0][6],'PARTIAL')
            resumed=self.good(r.execute('resume','CMD_RQ',q['work']));e2=resumed['after']['attempts'][-1][0]
            complete=self.query(r,'CMD_Q2',e2,capture,(h,),('p2',));self.assertEqual(complete['after']['work'][0][6],'SUCCEEDED')
            targets=[flow._target('CP01',k) for k in ('D','E')]
            run=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,targets,e2,'EVIDENCE_SYN'))
            w=run['work']; execution=run['after']['attempts'][0][0]
            def finish(key,execution,idx,line,number):
                target=targets[idx];return self.good(r.execute('finish_close_cycle',key,execution,'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',w,1,target,1,number),),resolutions={target:{'disposition':'MOCK_COMPLETED','occurrences':[list(line.occurrence)]}},coverage_execution=e2))
            partial=finish('CMD_F1',execution,0,a,'000000000001');self.assertEqual(partial['after']['run'][0][3],'IN_PROGRESS')
            owner=r._guard; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kwargs):
                c=owner.fence._context; p=owner.fence.record['pending_intent']
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and p['stage']=='APPLY' and p['action']=='RESUME' and not hits:
                    hits.append(True);original(sql,stmt,*args,**kwargs);raise sqlite3.OperationalError('synthetic ACK loss')
                return original(sql,stmt,*args,**kwargs)
            with patch.object(_Sql,'execute',execute): result=r.execute('resume','CMD_RF',w)
            self.assertEqual(hits,[True]);self.assertTrue(result.ok,result);self.assertTrue(result.observation_only);self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(self.good(r.history('CMD_RF')),result.value)
            end=finish('CMD_F2',result.value['after']['attempts'][-1][0],1,b,'000000000002')
            self.assertEqual(end['after']['session'][0][3],'CLOSED');self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),2)

    def test_strict_backup_unfinished_and_inactive_copy(self):
        import hashlib
        from logistics_core import _persistent_backup as backup
        from logistics_core._db_boundary import BoundaryError
        a,b,g,h=self.lines();p=cap.partition('p1',cap.scope());capture=cap.build((p,),(cap.result(p,(cap.page(a,b),)),),(a,b))
        with pr._open_workflow(self.ref) as r:
            q=self.good(r.execute('begin','CMD_Q','CP01',DAY,WorkKind.Q));e=q['after']['attempts'][0][0]
            self.query(r,'CMD_QEND',e,capture,(g,h))
            run=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,(flow._target('CP01','D'),),e,'EVIDENCE_SYN'))
            domain=self.good(r.order_view('CP01'))
        def hashes():return {str(p.relative_to(self.ref.path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in self.ref.path.rglob('*') if p.is_file()}
        before=hashes(); h=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path)
        manifest=backup._verify_capture(h);self.assertEqual(manifest['source_descriptor']['operations']['business_schema_version'],6)
        c=backup._inactive_candidate(h);self.addCleanup(shutil.rmtree,c.path)
        self.assertEqual(backup._verify_capture(c)['databases'],manifest['databases']);self.assertEqual(hashes(),before)
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(c):pass
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.good(r.order_view('CP01')),domain)

    def test_dirty_owner_recovery_and_duplicate(self):
        with self.assertRaisesRegex(RuntimeError,'synthetic interruption'):
            with pr._open_workflow(self.ref) as r:
                q=self.good(r.execute('begin','CMD_Q','CP01',DAY,WorkKind.Q))
                raise RuntimeError('synthetic interruption')
        self.assertEqual(pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])['state'],'DIRTY')
        with pr._open_workflow(pr._load_open_config(pr._open_config(self.ref))) as r:
            result=r.execute('begin','CMD_Q','CP01',DAY,WorkKind.Q)
            self.assertTrue(result.ok and result.existing,result);self.assertEqual(result.value,q)
            a,b,g,h=self.lines();p=cap.partition('p1',cap.scope());capture=cap.build((p,),(cap.result(p,(cap.page(a,b),)),),(a,b))
            self.query(r,'CMD_QEND',q['after']['attempts'][0][0],capture,(g,h));self.assertEqual(len(self.good(r.order_view('CP01'))['shipments']),2)
        self.assertEqual(pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])['state'],'CLEAN')
