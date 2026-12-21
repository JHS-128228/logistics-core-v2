"""F01 regression adapted from submitted independent synthetic counterexample."""
import json, shutil, sqlite3, unittest, sys
from datetime import date, datetime, timedelta, timezone
from contextlib import closing
from dataclasses import replace
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.order_resolution import Observation, PlanningLimits
from logistics_core.order_workflow import MockBox
from logistics_core.identifiers import WorkKind
DAY=date(2026,11,17)
BASE=datetime(2026,11,17,9,tzinfo=timezone(timedelta(hours=9)))
def good(r):
    assert r.ok, r
    return r.value

def create():
    ref=pr._create_pair_schema5(('NV01','NV02'),contract_id=1,limits=PlanningLimits(None,None,None))
    m=pr._PersistentMasterManager(ref)
    def write(a,n,**kw): return good(m.execute(a,change_id=f'AUD-{n}',actor_ref='AUDIT',reason='SYNTHETIC',**kw))
    i=write('register_item',1,item_name='AUDIT ITEM',base_unit='PACK',manufacturer_box_qty=5).entity_id
    write('register_product',2,product_name='AUDIT PRODUCT',components=((i,1),),code='SYN-ONE')
    write('register_contract',3,carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code='C',bands=(('C',257),))
    return ref

def obs(k,n=7,account='NV01',**kw):
    return Observation(**(dict(account=account,order_key='ORDER_'+k,item_key=k,response_ref='RESPONSE_'+k,object_ref='ITEM_'+k,version=1,status='PAID',confirmation='NO',claim='NONE',initial_quantity=n,remaining_quantity=n,code='SYN-ONE',destination_ref='DEST_'+k)|kw))

def begin(r,k,account='NV01'):
    q=good(r.execute('begin','CMD_B_'+k,account,DAY,WorkKind.Q))
    return q['after']['attempts'][-1][0]
def resume(r,k,q): return good(r.execute('resume','CMD_R_'+k,q['work']))['after']['attempts'][-1][0]
def apply(r,k,e,source,observations,expected,pos,offset=0,account='NV01',retire=True,prior=False):
    c=_make_capture(account,'AUD_CAPTURE_'+k,BASE+timedelta(days=offset),tuple(source),tuple(observations))
    b=c.batch_for(tuple(expected),pos)
    args=dict(batch=b,capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),expand_scope=True,prior_scope=prior)
    if retire: args['retire_scope']=True
    return r.execute('finish_day_start_query','CMD_Q_'+k,e,'EVIDENCE_'+k,len(b.observations),**args)
def detail(q):
    ex=q['after']['attempts'][-1][0]
    row=next(x for x in q['after']['order_domain']['order_coverage'] if x[1]==ex)
    return json.loads(row[7])['outcomes'],row[4],row[5]
def close(r,k,o,q,account='NV01',start=500):
    target=next(s[1] for s in good(r.order_view(account))['shipments'] if s[2]==o.item_key)
    run=good(r.execute('start_close','CMD_S_'+k,account,DAY,WorkKind.P,(target,),q,'EVIDENCE_START'))
    boxes=tuple(MockBox(account,run['work'],1,target,i,f'{start+i:010d}') for i in range(1,(o.remaining_quantity+4)//5+1))
    done=good(r.execute('finish_close_cycle','CMD_F_'+k,run['after']['attempts'][-1][0],'EVIDENCE_FINISH',mock_boxes=boxes,resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)}},coverage_execution=q))
    return done

class ObligationTests(unittest.TestCase):
    def pair(self):
        ref=create(); self.addCleanup(shutil.rmtree,ref.path); return ref

    def test_resolved_source_only_not_reintroduced(self):
        ref=self.pair(); a=obs('LATE',8); u=obs('UNPAID',5,status='UNPAID')
        with pr._open_workflow(ref) as r:
            e=begin(r,'FIRST'); first=good(apply(r,'FIRST',e,['LATE'],[],['LATE'],0,retire=False))
            e=resume(r,'DEFER',first); deferred=good(apply(r,'DEFER',e,['LATE','UNPAID'],[a,u],['LATE'],0,1,retire=False,prior=True))
            self.assertEqual(detail(deferred),({'LATE':'PLANNED'},1,'SUCCESS'))
            e=begin(r,'RESOLVED'); resolved=good(apply(r,'RESOLVED',e,['LATE','UNPAID'],[a,u],['LATE','UNPAID'],1,1))
            self.assertEqual(detail(resolved),({'LATE':'PLANNED','UNPAID':'EXCLUDED'},2,'SUCCESS'))
            e=begin(r,'NEXT'); done=good(apply(r,'ONLY_LATE',e,['LATE'],[a],['LATE'],2,2))
            self.assertEqual(detail(done),({'LATE':'PLANNED'},3,'SUCCESS'))
            self.assertEqual(good(r.history('CMD_Q_RESOLVED')),resolved)
            self.assertEqual(good(r.history('CMD_Q_DEFER')),deferred)
            repeat=apply(r,'ONLY_LATE',e,['LATE'],[a],['LATE'],2,2)
            self.assertTrue(repeat.existing); self.assertEqual(good(repeat),done)
            e=begin(r,'NEW_PAID'); paid=replace(u,status='PAID',version=2,response_ref='NEW_PAID')
            rejected=apply(r,'DROP_NEW',e,['LATE','UNPAID'],[a,paid],['LATE'],3,3)
            self.assertTrue(rejected.nonapply_confirmed); self.assertEqual(rejected.error,'CAPTURE_SCOPE_CONFLICT')
            new=good(apply(r,'NEW_PAID',e,['LATE','UNPAID'],[a,paid],['LATE','UNPAID'],3,3))
            self.assertEqual(detail(new),({'LATE':'PLANNED','UNPAID':'PLANNED'},4,'SUCCESS'))
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_ONLY_LATE')),done)
            self.assertEqual(good(r.history('CMD_Q_NEW_PAID')),new)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path); self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_chronological_deferral_and_resolution(self):
        from logistics_core._day_start_capture import _deferred_retirement_items
        def row(e,state,items):
            return ['NV01',e,0,1,1 if state=='SUCCESS' else 0,state,'E',json.dumps({'expected':list(items),'outcomes':items})]
        rows={
            'E1':row('E1','SUCCESS',{'A':'PLANNED'}),
            'E2':row('E2','PARTIAL',{'U':'EXCLUDED','G':'MISSING'}),
            'E3':row('E3','SUCCESS',{'U':'EXCLUDED','G':'EXCLUDED'}),
            'E4':row('E4','SUCCESS',{'A':'PLANNED'}),
            'E5':row('E5','PARTIAL',{'U':'HOLD'}),
            'E6':row('E6','SUCCESS',{'U':'EXCLUDED'}),
        }
        def source(tag,items,account='NV01'):
            return _make_capture(account,tag,BASE,tuple(items),())
        roots={'D4':(source('D4',['A','U','V']),'E4'),
               'OTHER':(source('OTHER',['OTHER'],'NV02'),'OTHER_EXEC'),
               'D1':(source('D1',['A','U','G']),'E1')}
        def obligations(history,contract=2):
            prefix={k:rows[k] for k in history}
            active={k:v for k,v in roots.items() if v[1] in prefix or v[0].account!='NV01'}
            return _deferred_retirement_items('NV01',prefix,history,active,contract=contract)
        self.assertEqual(obligations(['E1']),{'U','G'})
        self.assertEqual(obligations(['E1','E2']),{'U','G'})
        self.assertEqual(obligations(['E1','E2','E3']),set())
        self.assertEqual(obligations(['E1','E2','E3','E4']),{'U','V'})
        self.assertEqual(obligations(['E1','E2','E3','E4','E5']),{'U','V'})
        self.assertEqual(obligations(list(rows)),{'V'})
        self.assertEqual(obligations(list(rows),1),{'G','U','V'})

if __name__=='__main__': unittest.main(verbosity=2)
