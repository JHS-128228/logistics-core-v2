"""Profile2 synthetic business contract; unchanged production code."""
import shutil
import unittest
import sqlite3
from contextlib import closing
from logistics_core import _persistent_runtime as pr
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs

class CommonCloseContinuityTests(unittest.TestCase):
    def create(self):
        ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(None,None,None),input_limit_version=2)
        self.addCleanup(shutil.rmtree,ref.path)
        m=pr._PersistentMasterManager(ref)
        def write(action,n,**kw):
            return good(m.execute(action,change_id=f'CC-{n}',actor_ref='TEST',reason='SYNTHETIC',**kw))
        i=write('register_item',1,item_name='SYN ITEM',base_unit='PACK',manufacturer_box_qty=4).entity_id
        write('register_product',2,product_name='SYN SALE',components=((i,1),),code='SYN-ONE')
        write('register_contract',3,carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code='C',bands=(('C',257),))
        return ref
    def query(self,r,label,items,pos):
        _,e=begin(r,WorkKind.Q,'CMD_Q_'+label)
        q=good(r.execute('finish_query_cycle','CMD_QE_'+label,e,'EVIDENCE_QUERY',len(items),batch=QueryBatch(pos,pos+1,tuple(o.item_key for o in items),items)))
        self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
        return e
    def close(self,r,label,kind,items,e,number):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        c=good(r.execute('start_close','CMD_START_'+label,'NV01',DAY,kind,tuple(targets[o.item_key] for o in items),e,'EVIDENCE_START'))
        self.assertEqual(c['after']['session'][0][3],'OPEN')
        w=c['work']; x=c['after']['attempts'][-1][0]; boxes=[]
        for o in items:
            for ordinal in range(1,(o.remaining_quantity+3)//4+1):
                number+=1; boxes.append(MockBox('NV01',w,1,targets[o.item_key],ordinal,f'{number:010d}'))
        res={targets[o.item_key]:{'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)} for o in items}
        key='CMD_END_'+label
        f=good(r.execute('finish_close_cycle',key,x,'EVIDENCE_END',mock_boxes=tuple(boxes),resolutions=res,coverage_execution=e))
        self.assertEqual(f['after']['session'][0][3],'OPEN' if kind is WorkKind.P else 'CLOSED')
        self.assertEqual(f['after']['run'][0][3],'COMPLETED')
        self.assertEqual(good(r.history(key)),f)
        return f,number
    def test_two_partial_then_final_new_orders_and_reopen(self):
        ref=self.create(); receipts={}; number=0
        a=obs('A',initial_quantity=4,remaining_quantity=4)
        b=obs('B',initial_quantity=9,remaining_quantity=9)
        c=obs('C',initial_quantity=5,remaining_quantity=5)
        with pr._open_workflow(ref) as r:
            e=self.query(r,'ONE',(a,b),0)
            f,number=self.close(r,'ONE',WorkKind.P,(a,),e,number); receipts['ONE']=f
            self.assertEqual({s[2]:s[3] for s in good(r.order_view('NV01'))['shipments']},{'A':'MOCK_COMPLETED','B':'OPEN'})
            f,number=self.close(r,'TWO',WorkKind.P,(b,),e,number); receipts['TWO']=f
            self.assertEqual(number,4)
        with pr._open_workflow(ref) as r:
            for label,f in receipts.items(): self.assertEqual(good(r.history('CMD_END_'+label)),f)
            e=self.query(r,'THREE',(c,),1)
            f,number=self.close(r,'THREE',WorkKind.F,(c,),e,number); receipts['THREE']=f
            self.assertEqual(number,6)
        with pr._open_workflow(ref) as r:
            v=good(r.order_view('NV01'))
            self.assertEqual({s[2]:s[3] for s in v['shipments']},{k:'MOCK_COMPLETED' for k in ('A','B','C')})
            self.assertEqual(len(v['mock_box_tracking']),6)
            self.assertEqual({b[5] for b in v['mock_box_tracking']},{f'{i:010d}' for i in range(1,7)})
            for label,f in receipts.items(): self.assertEqual(good(r.history('CMD_END_'+label)),f)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(con.execute('SELECT state FROM work_sessions').fetchall(),[('CLOSED',)])
            self.assertEqual(con.execute('SELECT state FROM close_runs').fetchall(),[('COMPLETED',)]*3)
    def test_same_single_order_p_f_business_result(self):
        a=obs('A',initial_quantity=9,remaining_quantity=9); results=[]
        for kind in (WorkKind.P,WorkKind.F):
            ref=self.create()
            with pr._open_workflow(ref) as r:
                e=self.query(r,'ONE',(a,),0)
                f,n=self.close(r,'ONE',kind,(a,),e,0); self.assertEqual(n,3)
                v=good(r.order_view('NV01')); s=v['shipments'][0]
                results.append((s[2:5],s[8],v['shipment_items'][0][3],[(b[4],b[5],b[6]) for b in v['mock_box_tracking']]))
        self.assertEqual(results[0],results[1])
        self.assertEqual(results[0],(('A','MOCK_COMPLETED','MOCK_RESULT_ONLY'),'0000000003',9,[(i,f'{i:010d}',str(i)) for i in range(1,4)]))
