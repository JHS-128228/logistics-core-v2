"""Synthetic test-only helpers for the public V2 common close path."""
import json
from logistics_core.order_workflow import MockBox
from test_data04_persistent_runtime import good, DAY

def close(r,kind,key,item,tracking_start,*,day=DAY):
    view=good(r.order_view('NV01'))
    # Tests calling this helper use sequential successful queries only.
    coverage=max(view['order_coverage'],key=lambda c:c[4])[1]
    sh=next(s for s in view['shipments'] if s[2]==item)
    target=sh[1]; o=json.loads(sh[5])['observation']
    started=good(r.execute('start_close',key+'_BEGIN','NV01',day,kind,(target,),coverage,'EVIDENCE_FREEZE'))
    w=started['work']; e=started['after']['attempts'][-1][0]
    boxes=tuple(MockBox('NV01',w,1,target,i,f'{tracking_start+i:010d}') for i in range(1,4))
    return good(r.execute('finish_close_cycle',key+'_FINISH',e,'EVIDENCE_MOCK',mock_boxes=boxes,
        resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':[o['account'],o['response_ref'],o['object_ref']]}},coverage_execution=coverage))
