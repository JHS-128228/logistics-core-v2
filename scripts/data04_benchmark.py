"""Linux-only synthetic performance pilot; no CompanyData or external I/O.

Use the exact R3 src on PYTHONPATH for --mode legacy, and the D2 src for
--mode persistent. Each invocation is one independent cold workload; redirect
JSON lines to a log. No internal time/size guard is bypassed. Use a supervisor
with a time budget; an interrupted log is NOT a completed measurement.
"""
import argparse
from contextlib import ExitStack
from datetime import date
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import sys
import time

from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import Observation, PlanningLimits
from logistics_core.order_workflow import OrderConfig, QueryBatch, MockBox
from logistics_core.product_master import SyntheticProductMaster
from logistics_core.workflow_runtime import WorkflowRuntime

DAY=date(2026,12,3)
LIMITS=PlanningLimits(256,4096,4096)

def emit(**record):
    print(json.dumps(record,sort_keys=True),flush=True)

def good(r):
    if not r.ok:
        raise RuntimeError(f'{r.state}: {r.error}')
    return r.value

def measure(label,fn):
    t=time.perf_counter()
    try:
        result=fn()
    except BaseException as exc:
        emit(event='failure',operation=label,seconds=time.perf_counter()-t,error=type(exc).__name__+': '+str(exc))
        raise
    emit(event='operation',operation=label,seconds=time.perf_counter()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return result

def metrics(path):
    # Separate read-only diagnostic on the already committed synthetic file.
    with ExitStack() as stack:
        con=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
        stack.callback(con.close)
        return {'db_bytes':path.stat().st_size, 'ledger_bytes':con.execute('SELECT COALESCE(SUM(length(plan_json)+length(result_json)),0) FROM operation_registry').fetchone()[0], 'audit_bytes':con.execute('SELECT COALESCE(SUM(length(before_json)+length(after_json)),0) FROM audit_trail').fetchone()[0], 'deliveries':con.execute('SELECT COUNT(*) FROM shipments').fetchone()[0]}

def workload(args):
    accounts=tuple(f'NV{i:02d}' for i in range(1,args.accounts+1))
    persistent=args.mode=='persistent'
    with ExitStack() as stack:
        if persistent:
            from logistics_core import _persistent_runtime as pr
            ref=measure('pair_create',lambda:pr._create_pair(accounts,contract_id=1,limits=LIMITS))
            stack.callback(shutil.rmtree,ref.path)
            manager=pr._PersistentMasterManager(ref)
            invoke=manager.execute
            path=ref.path/'LogisticsOperations.db'
        else:
            master=SyntheticProductMaster();stack.callback(master.cleanup)
            good(measure('master_initialize',master.initialize))
            invoke=lambda name,**kw:getattr(master,name)(**kw)
        def register(name,n,**kw):
            return good(measure(name,lambda:invoke(name,change_id=f'BENCH-{n}',actor_ref='BENCH',reason='SYNTHETIC',**kw)))
        item=register('register_item',1,item_name='SYN ITEM',base_unit='팩',manufacturer_box_qty=4).entity_id
        register('register_product',2,product_name='SYN SALE',code='SYN-ONE',components=((item,1),))
        register('register_contract',3,carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('S',600),('C',1200),('E',1600)))
        def commands(r,path):
            positions=dict.fromkeys(accounts,0); closed=set(); total=0
            for n,start in enumerate(range(0,args.deliveries,args.batch)):
                a=accounts[n%len(accounts)]; count=min(args.batch,args.deliveries-start)
                items=tuple(Observation(a,f'ORDER{i:06d}',f'ITEM{i:06d}',f'RESPONSE{n}',f'ITEM{i:06d}',1,'PAID','NO','NONE',1,1,'SYN-ONE','DEST') for i in range(start,start+count))
                def cmd(name,key,*a_,**kw):return good(measure(name,lambda:r.execute(name,key,*a_,**kw)))
                q=cmd('begin',f'CMD_Q{n}',a,DAY,WorkKind.Q);e=q['after']['attempts'][-1][0]
                pos=positions[a];cmd('finish_query',f'CMD_QUERY{n}',e,'EVIDENCE_QUERY',count,batch=QueryBatch(pos,pos+1,tuple(o.item_key for o in items),items));positions[a]+=1
                total+=count;emit(event='batch',phase='query',batch=n,**metrics(path))
                # Close this cohort, never freeze the entire history.
                kind=WorkKind.F if start+args.batch*len(accounts)>=args.deliveries else WorkKind.P
                c=cmd('begin',f'CMD_C{n}',a,DAY,kind); w=c['work'];e=c['after']['attempts'][-1][0]
                item_keys={o.item_key for o in items}; rows=good(measure('order_view',lambda:r.order_view(a)))['shipments']
                targets=tuple(s[1] for s in rows if s[2] in item_keys);assert len(targets)==count
                cmd('freeze',f'CMD_FREEZE{n}',e,targets,'EVIDENCE_FREEZE')
                boxes=tuple(MockBox(a,w,1,target,1,f'{start+j+1:010d}') for j,target in enumerate(targets))
                cmd('finish_close',f'CMD_FINISH{n}',e,'EVIDENCE_MOCK',mock_boxes=boxes)
                if kind is WorkKind.F: closed.add(a)
                emit(event='batch',phase='close',batch=n,**metrics(path))
            assert total==args.deliveries and closed=={a for a,p in positions.items() if p}
        if persistent:
            t=time.perf_counter()
            with pr._open_workflow(ref) as r: commands(r,path)
            emit(event='owner_interval',seconds=time.perf_counter()-t)
            t=time.perf_counter()
            with pr._open_workflow(pr._load_open_config(pr._open_config(ref))) as r:
                for a in accounts:good(r.order_view(a))
            emit(event='reopen_and_views',seconds=time.perf_counter()-t)
            from logistics_core import _persistent_backup as b
            capture=measure('capture_pair',lambda:b._capture_pair(ref));stack.callback(shutil.rmtree,capture.path)
            measure('verify_capture',lambda:b._verify_capture(capture))
        else:
            with WorkflowRuntime.create(accounts,order_config=OrderConfig(master.repository(),1,LIMITS)) as r:
                commands(r,r._store.path);r.cleanup()
    emit(event='complete',deliveries=args.deliveries,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('legacy','persistent'),required=True);p.add_argument('--deliveries',type=int,choices=(10,250,1000,5000),required=True);p.add_argument('--accounts',type=int,choices=(1,4),default=1);p.add_argument('--batch',type=int,default=250);args=p.parse_args()
    if sys.platform!='linux' or not 1<=args.batch<=256: p.error('Linux and bounded batch required')
    emit(event='start',mode=args.mode,deliveries=args.deliveries,accounts=args.accounts,batch=args.batch,python=sys.version.split()[0],sqlite=sqlite3.sqlite_version)
    workload(args)
