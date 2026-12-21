import json
import unittest
from datetime import date, datetime, timedelta, timezone
from logistics_core.channel_reads import (CoupangReads,NaverReads,Response,TransportError,ReadError,CP_STATES)

DAY=date(2026,12,1)
START=datetime(2026,12,1,tzinfo=timezone.utc)
END=START+timedelta(hours=24)
RECEIVED=END+timedelta(seconds=10)

def cp(data,token=''):
    return {'code':200,'data':data,'nextToken':token}
def sheet(ship='1001',order='9001',seqs=('001','002'),state='ACCEPT'):
    return {'shipmentBoxId':ship,'orderId':order,'status':state,'orderItems':[{'sequenceNo':s} for s in seqs]}
def nv(k='101',order='901'):
    return {'order':{'orderId':order},'productOrder':{'productOrderId':k}}
def changed(ids=(),more=None,*,stamp=START):
    d={'count':len(ids),'lastChangeStatuses':[{'productOrderId':i,'orderId':'901','lastChangedDate':stamp.isoformat(timespec='milliseconds')} for i in ids]}
    if more is not None: d['more']=more
    return {'data':d}
def cursor(t=START,seq='102'):
    return {'moreFrom':t.isoformat(timespec='milliseconds'),'moreSequence':seq}
def conditional(page,more,ids=()):
    return {'data':{'contents':[{'content':nv(i)} for i in ids],'pagination':{'page':page,'hasNext':more}}}
class Fake:
    def __init__(self,*out): self.out=list(out); self.requests=[]
    def __call__(self,r):
        self.requests.append(r)
        if not self.out: raise AssertionError('unexpected request')
        a=self.out.pop(0)
        if isinstance(a,Exception): raise a
        if isinstance(a,Response): return a
        return Response(200,json.dumps(a).encode(),RECEIVED)

def src(result,kind): return [s.id for s in result.sources if s.kind==kind]

class CPTests(unittest.TestCase):
    def get(self,*out,**opts):
        f=Fake(*out); return CoupangReads('CP01','SYNTHETIC',f,**opts),f
    def test_six_independent_streams(self):
        a,f=self.get(*(cp([]) for _ in CP_STATES)); r=a.six_states(DAY,DAY)
        self.assertEqual(tuple(r),CP_STATES); self.assertTrue(all(x.collection_complete for x in r.values()))
        self.assertEqual([dict(x.params)['status'] for x in f.requests],list(CP_STATES))
    def test_pages_preserve_duplicates_and_paths(self):
        a,f=self.get(cp([sheet()],'T1'),cp([sheet(state='INSTRUCT')]))
        r=a.orders(DAY,DAY,'ACCEPT'); self.assertTrue(r.collection_complete)
        self.assertEqual(src(r,'CP_SHIPMENT'),['1001','1001']); self.assertEqual([s.attempt_index for s in r.sources if s.kind=='CP_SHIPMENT'],[0,1])
        self.assertEqual(dict(f.requests[1].params)['nextToken'],'T1')
        self.assertNotEqual(r.attempts[0].digest,r.attempts[1].digest)
    def test_partial_network(self):
        a,_=self.get(cp([sheet()],'T1'),TransportError('private')); r=a.orders(DAY,DAY,'ACCEPT')
        self.assertFalse(r.collection_complete); self.assertEqual(src(r,'CP_SHIPMENT'),['1001']); self.assertEqual(r.attempts[-1].error,'TRANSPORT_ERROR')
    def test_empty_terminal(self):
        a,_=self.get(cp([])); self.assertTrue(a.orders(DAY,DAY,'ACCEPT').collection_complete)
    def test_missing_token(self):
        a,_=self.get({'code':200,'data':[]}); self.assertFalse(a.orders(DAY,DAY,'ACCEPT').collection_complete)
    def test_null_token(self):
        a,_=self.get(cp([],None)); self.assertFalse(a.orders(DAY,DAY,'ACCEPT').collection_complete)
    def test_repeated_token(self):
        a,_=self.get(cp([],'T1'),cp([],'T1')); self.assertFalse(a.orders(DAY,DAY,'ACCEPT').terminal)
    def test_page_limit(self):
        a,f=self.get(cp([],'T1'),max_pages=1); self.assertIn('PAGE_LIMIT',a.orders(DAY,DAY,'ACCEPT').issues); self.assertEqual(len(f.requests),1)
    def test_window_31(self):
        a,f=self.get(cp([])); a.orders(DAY,DAY+timedelta(days=30),'ACCEPT'); self.assertEqual(dict(f.requests[0].params)['maxPerPage'],50)
    def test_window_32_rejected(self):
        a,f=self.get(); self.assertRaises(ReadError,a.orders,DAY,DAY+timedelta(days=31),'ACCEPT'); self.assertFalse(f.requests)
    def test_split_order(self):
        a,f=self.get(cp([sheet('1001'),sheet('1002')])); r=a.order('9001'); self.assertTrue(r.collection_complete); self.assertEqual(src(r,'CP_SHIPMENT'),['1001','1002']); self.assertTrue(f.requests[0].url.endswith('/9001/ordersheets'))
    def test_order_id_mismatch_retained(self):
        a,_=self.get(cp([sheet(order='9002')])); r=a.order('9001'); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'CP_ORDER'),['9002'])
    def test_shipment_multiple_items(self):
        a,f=self.get(cp(sheet())); r=a.shipment('1001'); self.assertTrue(r.collection_complete); self.assertEqual(src(r,'CP_LINE_SEQUENCE'),['001','002']); self.assertTrue(f.requests[0].url.endswith('/ordersheets/1001'))
    def test_shipment_id_mismatch(self):
        a,_=self.get(cp(sheet('1002'))); r=a.shipment('1001'); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'CP_SHIPMENT'),['1002'])
    def test_claim_namespace(self):
        claim={'receiptId':1001,'orderId':9001,'returnItems':[{'shipmentBoxId':1001}]}
        a,f=self.get(cp([claim],'A'),cp([claim])); r=a.claims(DAY,DAY,'CANCEL'); self.assertTrue(r.collection_complete)
        self.assertEqual(src(r,'CP_CLAIM_RECEIPT'),['1001','1001']); self.assertEqual(src(r,'CP_SHIPMENT'),['1001','1001']); self.assertEqual(dict(f.requests[0].params)['cancelType'],'CANCEL'); self.assertNotIn('status',dict(f.requests[0].params))
    def test_return_request(self):
        a,f=self.get(cp([])); self.assertTrue(a.claims(DAY,DAY,'RETURN',return_status='RU').collection_complete); self.assertTrue(f.requests[0].url.endswith('/returnRequests')); self.assertEqual(dict(f.requests[0].params)['status'],'RU')
    def test_return_status_required(self):
        a,f=self.get(); self.assertRaises(ReadError,a.claims,DAY,DAY,'RETURN'); self.assertFalse(f.requests)
    def test_cancel_rejects_status(self):
        a,f=self.get(); self.assertRaises(ReadError,a.claims,DAY,DAY,'CANCEL',return_status='RU'); self.assertFalse(f.requests)
    def test_http_error_bytes_retained(self):
        a,_=self.get(Response(429,b'private synthetic',RECEIVED)); r=a.orders(DAY,DAY,'ACCEPT'); self.assertFalse(r.collection_complete); self.assertEqual(r.attempts[0].response.body,b'private synthetic'); self.assertNotIn('private synthetic',repr(r))
    def test_bad_json(self):
        a,_=self.get(Response(200,b'{',RECEIVED)); self.assertEqual(a.orders(DAY,DAY,'ACCEPT').attempts[0].error,'INVALID_JSON')
    def test_invalid_id_and_valid_neighbor(self):
        a,_=self.get(cp([sheet(ship=True),sheet('1002')])); r=a.orders(DAY,DAY,'ACCEPT'); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'CP_SHIPMENT'),['1002'])
    def test_application_error(self):
        a,_=self.get({'code':400,'data':[],'nextToken':''}); self.assertEqual(a.orders(DAY,DAY,'ACCEPT').attempts[0].error,'API_ERROR')

class NVTests(unittest.TestCase):
    def get(self,*out,**opts):
        f=Fake(*out); return NaverReads('NV01',f,**opts),f
    def test_changed_cursor_fixed_end(self):
        a,f=self.get(changed(['101'],cursor()),changed(['102'])); r=a.changed(START,END); self.assertTrue(r.collection_complete)
        p,q=map(lambda r:dict(r.params),f.requests); self.assertEqual(p['lastChangedTo'],q['lastChangedTo']); self.assertEqual(q['moreSequence'],'102'); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101','102'])
    def test_cursor_at_end(self):
        a,f=self.get(changed([],cursor(END)),changed(['102'],stamp=END)); self.assertTrue(a.changed(START,END).collection_complete); p=dict(f.requests[1].params); self.assertEqual(p['lastChangedFrom'],p['lastChangedTo'])
    def test_same_timestamp_forward(self):
        a,_=self.get(changed(['101'],cursor(START,'102')),changed(['102'],cursor(START,'103')),changed(['103'])); self.assertTrue(a.changed(START,END).collection_complete)
    def test_repeat_cursor(self):
        a,_=self.get(changed([],cursor()),changed([],cursor())); self.assertFalse(a.changed(START,END).collection_complete)
    def test_cursor_regression(self):
        a,_=self.get(changed([],cursor(START+timedelta(hours=1))),changed([],cursor(START))); self.assertFalse(a.changed(START,END).collection_complete)
    def test_count_mismatch(self):
        a,_=self.get({'data':{'count':1,'lastChangeStatuses':[]}}); self.assertFalse(a.changed(START,END).collection_complete)
    def test_late_response_not_rejected(self):
        a,_=self.get(changed([])); r=a.changed(START,END); self.assertTrue(r.collection_complete); self.assertGreater(r.attempts[0].response.received_at,END)
    def test_changed_partial_http(self):
        a,_=self.get(changed(['101'],cursor()),Response(503,b'{}',RECEIVED)); r=a.changed(START,END); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101'])
    def test_null_more_unconfirmed(self):
        a,_=self.get({'data':{'count':0,'lastChangeStatuses':[],'more':None}}); self.assertFalse(a.changed(START,END).collection_complete)
    def test_conditional_pages(self):
        a,f=self.get(conditional(1,True,['101']),conditional(2,False,['102'])); r=a.conditional(START,END); self.assertTrue(r.collection_complete); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101','102']); self.assertEqual([dict(x.params)['page'] for x in f.requests],[1,2]); self.assertEqual(dict(f.requests[0].params)['to'],dict(f.requests[1].params)['to'])
    def test_unconfirmed_page(self):
        a,_=self.get(conditional(0,False,['101'])); r=a.conditional(START,END); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101'])
    def test_conditional_partial(self):
        a,_=self.get(conditional(1,True,['101']),TransportError()); r=a.conditional(START,END); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101'])
    def test_details_301(self):
        ids=[str(i) for i in range(1,302)]; a,f=self.get({'data':[nv(i) for i in ids[:300]]},{'data':[nv(ids[-1])]}); r=a.details(ids); self.assertTrue(r.collection_complete); self.assertEqual([len(x.json_body()['productOrderIds']) for x in f.requests],[300,1]); self.assertTrue(all(x.method=='POST' and x.url.endswith('/query') for x in f.requests))
    def test_details_dedup_input(self):
        a,f=self.get({'data':[nv('101')]}); self.assertTrue(a.details(['101','101']).collection_complete); self.assertEqual(f.requests[0].ids,('101',))
    def test_details_missing_and_unexpected(self):
        a,_=self.get({'data':[nv('101'),nv('999')]}); r=a.details(['101','102']); self.assertFalse(r.collection_complete); self.assertEqual(r.missing_ids,('102',)); self.assertEqual(r.unexpected_ids,('999',)); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101','999'])
    def test_details_duplicate_returned(self):
        a,_=self.get({'data':[nv(),nv()]}); r=a.details(['101']); self.assertFalse(r.collection_complete); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['101','101'])
    def test_independent_detail_chunks(self):
        ids=[str(i) for i in range(1,302)]; a,f=self.get(TransportError(),{'data':[nv('301')]}); r=a.details(ids); self.assertFalse(r.collection_complete); self.assertEqual(len(r.missing_ids),300); self.assertEqual(src(r,'NV_PRODUCT_ORDER'),['301']); self.assertEqual(len(f.requests),2)
    def test_no_details_no_call(self):
        a,f=self.get(); self.assertTrue(a.details([]).collection_complete); self.assertFalse(f.requests)
    def test_bad_window(self):
        a,f=self.get(); self.assertRaises(ReadError,a.changed,START,END+timedelta(seconds=1)); self.assertFalse(f.requests)
    def test_naive_time(self):
        a,f=self.get(); self.assertRaises(ReadError,a.changed,START.replace(tzinfo=None),END); self.assertFalse(f.requests)
    def test_bad_id_before_request(self):
        a,f=self.get(); self.assertRaises(ReadError,a.details,['101',123]); self.assertFalse(f.requests)
    def test_quantity_compatibility_not_enabled(self):
        a,f=self.get({'data':[nv()]}); a.details(['101']); self.assertEqual(f.requests[0].json_body(),{'productOrderIds':['101']})
    def test_json_duplicate_keys_rejected(self):
        a,_=self.get(Response(200,b'{"data":[],"data":[]}',RECEIVED)); self.assertFalse(a.details(['101']).collection_complete)
    def test_raw_path(self):
        a,_=self.get(conditional(1,False,['101'])); r=a.conditional(START,END); s=next(s for s in r.sources if s.kind=='NV_PRODUCT_ORDER'); obj=json.loads(r.attempts[s.attempt_index].response.body)
        for k in s.object_path: obj=obj[k]
        self.assertEqual(obj['productOrderId'],s.id)

if __name__=='__main__': unittest.main()
