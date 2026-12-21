"""F13 independent extension. Synthetic fixtures only; no operational resources.
Run from extracted candidate with PYTHONPATH=src:scripts:tests/unit:<audit-dir>.
Fixture generation reused from developer; expectations and interleavings independent.
"""
import contextlib, hashlib, io, json, unittest
from unittest.mock import patch
import data02_business_probe as b
import data02_structure_probe as p
import data02_followup as f
import prepare_data02 as d
import test_business_independent as prior
from test_business_independent import snapshot

class F13Independent(unittest.TestCase):
    def setUp(self):
        helper=prior.BusinessIndependent(); self.addCleanup(helper.doCleanups)
        self.helper, self.company, self.folder=helper.full_fixture()
        self.stack=contextlib.ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(helper.guarded())
    def folders(self):
        return [(ch,run,self.company/'data'/ch/'raw'/'data02'/run) for ch,run in b.FOLDERS]
    def test_R01_exact_verified_rows_all_five_folders(self):
        # Compare all 126 objects to independently decoded raw files, not just counts.
        expected=[]
        for ch,run,folder in self.folders():
            index=json.loads((folder/'index.json').read_bytes())
            result=d.load_collection(folder,ch)
            self.assertEqual(result.index,index)
            self.assertEqual(result.index_sha256,hashlib.sha256((folder/'index.json').read_bytes()).hexdigest())
            rows,counts,limited=result
            self.assertEqual(len(result),3)
            e=[]
            for event in index['events']:
                if 'file' not in event: continue
                obj=json.loads((folder/event['file']).read_bytes())
                expected.append((event['route'],obj))
                if event['result'] in ('RECEIVED','EMPTY'): e.append((ch,event['route'],obj))
            self.assertEqual([r[:3] for r in rows],e)
        before=snapshot(self.company)
        self.assertEqual(list(b.verified_rows(self.company)),expected)
        self.assertEqual(len(expected),126); self.assertEqual(snapshot(self.company),before)
    def test_R02_normal_raw_replaced_after_validation_snapshot_used(self):
        # A same-shape replacement must not enter the result after validation.
        target=next(self.folder.glob('*_n_origin.json')); before=target.read_bytes()
        new=json.loads(before); new['originProduct']['name']='SYNTH_CHANGED_AFTER_VALIDATION'
        oldread=d.load_collection
        hits=0
        def load(folder,ch):
            nonlocal hits
            result=oldread(folder,ch)
            if folder==self.folder:
                hits+=1; target.write_bytes(d.json_bytes(new))
            return result
        try:
            with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'load_collection',side_effect=load):
                rows=list(b.verified_rows(self.company))
            self.assertEqual(hits,1)
            self.assertNotIn('SYNTH_CHANGED_AFTER_VALIDATION',json.dumps(rows)); self.assertEqual(len(rows),126)
        finally: target.write_bytes(before)
    def test_R03_diagnostic_same_class_replacement_both_channels_blocked(self):
        # Preserve classification, change bytes only. Digest, not shape, must reject.
        for ch,run,folder in self.folders():
            route='c_history' if ch=='coupang' and run==f.APPROVED_FOLLOWUP else 'n_standard' if run==p.RECOVERY_RUN else None
            if route is None: continue
            with self.subTest(route=route):
                target=next(folder.glob(f'*_{route}.json')); old=target.read_bytes(); changed=old+b' '
                self.assertEqual(d.response_state(route,json.loads(changed)),'UNEXPECTED_ENVELOPE')
                original=d.load_collection
                def load(path,channel):
                    result=original(path,channel)
                    if path==folder: target.write_bytes(changed)
                    return result
                try:
                    with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'load_collection',side_effect=load):
                        with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): b.inspect(self.company)
                finally: target.write_bytes(old)
    def test_R04_valid_loader_but_unapproved_index_rejected(self):
        # Generic validation accepts other stop reasons; actual analysis must not.
        folder=self.folders()[0][2]; target=folder/'index.json'; old=target.read_bytes()
        index=json.loads(old); index['stop_reason']='CONSECUTIVE_FAILURES'; target.write_bytes(d.json_bytes(index))
        try:
            d.load_collection(folder,'coupang')
            with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}):
                with self.assertRaisesRegex(d.Stop,'PILOT_APPROVED_COUNTS_MISMATCH'): b.inspect(self.company)
        finally: target.write_bytes(old)
    def test_R05_late_index_change_no_partial_cli_output(self):
        target=self.folder/'index.json'; before=target.read_bytes(); original=b.verified_rows
        def interleave(company):
            for route,obj in original(company):
                if route=='n_standard': target.write_bytes(before+b' ')
                yield route,obj
        try:
            real=b.inspect
            with patch.object(b,'verify_code'),patch.object(b,'inspect',side_effect=lambda _:real(self.company)),patch.object(b,'verified_rows',side_effect=interleave),contextlib.redirect_stdout(io.StringIO()) as out,contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(b.main(['--confirm-private-storage']),2)
            self.assertEqual(json.loads(out.getvalue()),{'status':'BLOCKED','stage':'LOCAL_BUSINESS_PROBE','live_calls':0,'export_created':False,'report_written':False})
            self.assertEqual(err.getvalue(),'')
        finally: target.write_bytes(before)
    def test_R06_cross_folder_change_after_consumption_diagnostic(self):
        # Deliberately demonstrate documented non-global snapshot boundary.
        # This is NOT a safety pass for concurrent writers; old in-memory rows
        # must remain consistent, but completed folders are not revalidated.
        first=self.folders()[0][2]/'index.json'; before=first.read_bytes(); original=d.load_collection
        expected=b.inspect(self.company)
        def load(path,ch):
            result=original(path,ch)
            if path==self.folder: first.write_bytes(before+b' ')
            return result
        try:
            with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'load_collection',side_effect=load):
                result=b.inspect(self.company)
            self.assertEqual(result,expected)
            self.assertNotEqual(first.read_bytes(),before)
        finally: first.write_bytes(before)

if __name__=='__main__': unittest.main()
