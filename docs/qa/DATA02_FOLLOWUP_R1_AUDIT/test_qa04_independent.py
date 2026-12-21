"""QA-04 independent acceptance tests. Only synthetic objects, temp paths, mocked transport.
Run: QA04_PROJECT=/path/to/extracted/project python -m unittest discover -s /path/to/QA04 -p test_qa04_independent.py -v
"""
import contextlib, hashlib, importlib.util, io, json, os, pathlib, tempfile, unittest, zipfile
from datetime import datetime
from unittest.mock import patch

ROOT=pathlib.Path(os.environ["QA04_PROJECT"])
spec=importlib.util.spec_from_file_location("qa04_candidate",ROOT/"scripts"/"prepare_data02.py")
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class Independent(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name).resolve()
        self.project=self.root/"test_project"; self.project.mkdir()
        self.company=self.root/"synthetic_private"; self.company.mkdir()
        self.run="b"*32
        self.folders={ch:m.mkdir_chain(self.company,"data",ch,"raw","data02",self.run) for ch in ("coupang","naver")}
        # Fail rather than perform a network operation if any path accidentally uses urllib.
        guard=patch.object(m.request.OpenerDirector,"open",side_effect=AssertionError("network forbidden"))
        guard.start(); self.addCleanup(guard.stop)
    def put(self,ch,route,obj,extra=None,state="RECEIVED",calls=1):
        raw=m.json_bytes(obj); f="001_"+route+".json"
        (self.folders[ch]/f).write_bytes(raw)
        event={"route":route,"result":state,"file":f,"sha256":hashlib.sha256(raw).hexdigest(),**(extra or {})}
        (self.folders[ch]/"index.json").write_bytes(m.json_bytes({"channel":ch,"calls":calls,"events":[event]}))
    def pair(self,c=None,n=None,route="n_order_ids",extra=None):
        self.put("coupang","c_daily",c if c is not None else {"code":200,"data":[{"orderId":1234}]})
        self.put("naver",route,n if n is not None else {"data":["5678"]},extra if extra is not None else {"target":"4567"})
    def export(self):
        result=m.export_run(self.company,self.project,self.run)
        with zipfile.ZipFile(self.project/"data"/"synthetic"/result["export"]) as a:
            return {n:json.loads(a.read(n)) for n in a.namelist()}
    def client(self,ch,obj):
        calls=[]
        def send(method,url,headers,body):
            calls.append((method,url,body))
            return (200,m.json_bytes(obj))
        creds={"COUPANG_ACCESS_KEY":"DUMMY","COUPANG_SECRET_KEY":"DUMMY","COUPANG_VENDOR_ID":"TEST"} if ch=="coupang" else {}
        c=m.Client(ch,creds,send,False); c.token="DUMMY"; return c,calls
    def test_A01_locked_cli_no_credential_access(self):
        with patch.object(m,"credentials",side_effect=AssertionError),patch.object(m,"run_live",side_effect=AssertionError),patch.object(m,"export_run",side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(m.main(["--collect","--allow-live-read","--qa04-reviewed"]),2)
            self.assertEqual(m.main(["--replay",self.run,"--qa04-reviewed"]),2)
            self.assertEqual(m.main(["--plan"]),0)
    def test_A02_route_restrictions(self):
        for bad in ["../dispatch","2?x=1","5%2Fdispatch","1#frag","a/b"]:
            with self.assertRaises(m.Stop): m.route_request("n_origin",target=bad)
        with self.assertRaises(m.Stop): m.route_request("n_bundle_list")
        with self.assertRaises(m.Stop): m.route_request("n_details",body={"productOrderIds":["12"],"dispatch":True})
        self.assertEqual({k for k,v in m.ROUTES.items() if v[1]=="POST"},{"n_details","n_products","c_withdraw_ids"})
    def test_A03_raw_bytes_reuse_and_zip_entries(self):
        self.pair(c={"code":200,"data":[{"orderId":1234,"receiver":{"name":"SYNTH_CANARY_PRIVATE_987654"}}]})
        before={p:p.read_bytes() for f in self.folders.values() for p in f.iterdir()}
        (self.project/"data").mkdir(); (self.project/"data"/"not_for_export.json").write_text("LOCAL_CANARY")
        with patch.object(m,"credentials",side_effect=AssertionError),patch.object(m,"transport",side_effect=AssertionError):
            out=self.export()
        self.assertEqual(before,{p:p.read_bytes() for p in before})
        self.assertEqual(set(out),{"coupang/c_daily/001.json","naver/n_order_ids/002.json","summary.json"})
        self.assertNotIn("SYNTH_CANARY_PRIVATE_987654",json.dumps(out))
        self.assertNotIn("LOCAL_CANARY",json.dumps(out))
    def test_A04_unknown_secret_fields_fail_closed(self):
        self.pair(c={"code":200,"data":[{"access_token":"SYNTHETIC_SECRET"}]})
        with self.assertRaisesRegex(m.Stop,"UNCLASSIFIED"): self.export()
    def test_A05_known_word_as_dynamic_key_must_not_export(self):
        # A synthetic merchant-defined map key coincides with a public field name.
        self.pair(c={"code":200,"data":[{"receiver":{"name":{"orderId":"SYNTH_VALUE"}}}]})
        # 'receiver.name' is scalar, not a map. A global vocabulary is insufficient.
        with self.assertRaises(m.Stop): self.export()
    def test_A06_official_claim_object_export(self):
        # Minimal synthetic fragment, not a full official response example.
        self.pair(n={"traceId":"DUMMY_TRACE","data":[{"productOrder":{"productOrderId":"5678","productId":"1234"},"currentClaim":{"return":{"claimId":"8765","claimStatus":"RETURN_REQUEST"}}}]},route="n_details",extra={"target_ids":["5678"]})
        out=self.export()
        self.assertIn("currentClaim",out["naver/n_details/002.json"]["response"]["data"][0])
    def test_A07_wrong_envelope_is_not_success(self):
        c,_=self.client("naver",{"data":{"name":"not_an_id_list"}})
        coll=m.Collection(c,self.folders["naver"])
        coll.get("n_order_ids",target="4567")
        self.assertEqual(coll.events[0]["result"],"UNEXPECTED_ENVELOPE")
    def test_A08_replay_checks_envelope_again(self):
        self.pair(n={"data":{"name":"NOT_ID_LIST"}})
        with self.assertRaises(m.Stop): self.export()
    def test_A09_request_context_for_collection_provenance(self):
        c,_=self.client("coupang",{"code":200,"data":[]})
        coll=m.Collection(c,self.folders["coupang"])
        params={"createdAtFrom":"2026-11-25+09:00","createdAtTo":"2026-12-01+09:00","status":"ACCEPT","maxPerPage":50,"nextToken":"SYNTH_CURSOR"}
        coll.get("c_daily",params=params)
        # Request identity should be privately recoverable; actual keys/encoding may vary.
        self.assertIn(params,coll.events[0].values())
    def test_A10_rate_limit_stops_channel_sweep(self):
        calls=[]
        def send(*args):
            calls.append(args); return 429,b""
        c=m.Client("coupang",{"COUPANG_ACCESS_KEY":"DUMMY","COUPANG_SECRET_KEY":"DUMMY","COUPANG_VENDOR_ID":"TEST"},send,False)
        coll=m.Collection(c,self.folders["coupang"])
        try: coll.collect(datetime(2026,12,1,12,tzinfo=m.KST))
        except m.Stop: pass
        self.assertEqual(len(calls),1,"rate limit should halt or defer this sample sweep")
    def test_A11_positive_numeric_private_collision(self):
        self.pair(c={"code":200,"data":[{"quantity":7}]})
        # Force an admissible RNG draw, not a replacement of the transform.
        from itertools import count
        seq=count(123)
        with patch.object(m.secrets,"randbelow",side_effect=lambda n: 6 if n==99 else next(seq)):
            out=self.export()
        self.assertNotEqual(out["coupang/c_daily/001.json"]["response"]["data"][0]["quantity"],7)
    def test_A12_raw_nonobject_valid_json_retained_privately(self):
        c,_=self.client("naver",["UNEXPECTED_SYNTHETIC_RESPONSE"])
        coll=m.Collection(c,self.folders["naver"])
        coll.get("n_order_ids",target="4567")
        self.assertTrue(any(p.suffix==".json" for p in self.folders["naver"].iterdir()))
    def test_A13_id_relation_for_official_naver_order_fields(self):
        self.pair(n={"data":[{"productOrder":{"productOrderId":"5678","productId":"1234","originalProductId":"9876","groupProductId":555}}]},route="n_details",extra={"target_ids":["5678"]})
        out=self.export()["naver/n_details/002.json"]
        self.assertEqual(out["request_identity"]["productOrderIds"][0],out["response"]["data"][0]["productOrder"]["productOrderId"])
        vals=out["response"]["data"][0]["productOrder"]
        self.assertNotEqual(vals["productId"],vals["originalProductId"])
    def test_A14_path_symlink_refused(self):
        self.pair()
        f=self.folders["coupang"]/"001_c_daily.json"
        target=self.root/"untrusted_file"; f.rename(target); f.symlink_to(target)
        with self.assertRaisesRegex(m.Stop,"UNSAFE_PATH"): self.export()
    def test_A15_business_failure_and_http_error_not_success(self):
        c,_=self.client("coupang",{"code":"ERROR","data":[]})
        coll=m.Collection(c,self.folders["coupang"])
        coll.get("c_daily",params={"status":"ACCEPT"})
        self.assertEqual(coll.events[0]["result"],"BUSINESS_ERROR")
        c.send=lambda *args:(403,b"PRIVATE")
        coll.get("c_daily",params={"status":"INSTRUCT"})
        self.assertEqual(coll.events[1]["error"],"HTTP_403")
    def test_A16_no_misleading_alias_for_non_order_context(self):
        # Context key by itself is insufficient to apply a confirmed order-domain alias.
        n={"originProduct":{"productOrder":{"productId":"1234"}}}
        self.pair(n=n,route="n_origin",extra={"target":"1234"})
        with self.assertRaises(m.Stop): self.export()

    def test_A17_path_swap_between_check_and_write(self):
        parent=self.root/"checked_parent"; parent.mkdir()
        outside=self.root/"other_directory"; outside.mkdir()
        original=m.checked
        def swapped(path,kind="dir"):
            r=original(path,kind)
            if path==parent:
                parent.rename(self.root/"moved_parent")
                parent.symlink_to(outside,target_is_directory=True)
            return r
        with patch.object(m,"checked",side_effect=swapped):
            try: m.write_new(parent/"sample.json",b"synthetic")
            except (m.Stop,OSError): pass
        self.assertFalse((outside/"sample.json").exists())
    def test_A18_index_counter_consistency(self):
        # A supposedly complete batch cannot claim zero calls with a recorded response.
        self.put("coupang","c_daily",{"code":200,"data":[{"orderId":1234}]},calls=0)
        self.put("naver","n_order_ids",{"data":["5678"]},{"target":"4567"})
        with self.assertRaises(m.Stop): self.export()
    def test_A19_valid_published_status_retained(self):
        obj={"lastChangedType":"CLAIM_REQUESTED","productOrderStatus":"PAYED"}
        # The official lastChangedType describes a distinct change event.
        transformed=m.Synth([("naver",obj)]).convert(obj,"naver")
        self.assertEqual(transformed["lastChangedType"],"CLAIM_REQUESTED")
    def test_A20_no_reacquisition_after_naver_auth_failure(self):
        # Collection is already completed for Coupang; Naver auth fails before its index exists.
        c,_=self.client("coupang",{"code":200,"data":[]})
        m.Collection(c,self.folders["coupang"]).collect(datetime(2026,12,1,12,tzinfo=m.KST))
        n,_=self.client("naver",{"data":[]})
        with patch.object(n,"authenticate",side_effect=m.Stop("HTTP_401")):
            with self.assertRaises(m.Stop):
                m.Collection(n,self.folders["naver"]).collect(datetime(2026,12,1,12,tzinfo=m.KST))
        # Require a durable, explicit failure checkpoint (not a fake success).
        self.assertTrue((self.folders["naver"]/"index.json").exists())

if __name__=="__main__": unittest.main(verbosity=2)
