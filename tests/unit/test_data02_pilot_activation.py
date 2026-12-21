"""Collection-only activation contract. No actual API or local business data."""
import contextlib, importlib.util, io, json, unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('data02_activation', Path(__file__).resolve().parents[2] / 'scripts' / 'prepare_data02.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class PilotActivation(unittest.TestCase):
    def setUp(self):
        # Historical activation contract, explicitly simulate the old enabled state.
        gate = patch.object(m, 'LIVE_ENABLED', True)
        gate.start(); self.addCleanup(gate.stop)
        for name in ('transport', 'credentials'):
            p = patch.object(m, name, side_effect=AssertionError('live access forbidden in test'))
            p.start(); self.addCleanup(p.stop)

    def cli(self, args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = m.main(args)
        return rc, json.loads(out.getvalue())

    def test_plan_only_activation(self):
        with patch.object(m, 'run_live', side_effect=AssertionError) as run:
            rc, plan = self.cli(['--plan'])
        self.assertEqual(rc, 0)
        self.assertIs(plan['collection_enabled'], True)
        self.assertIs(plan['export_enabled'], False)
        self.assertEqual(plan['live_calls'], 0)
        self.assertEqual(plan['limits']['initial_live_calls_per_channel'], 10)
        self.assertEqual(len(plan['routes']), 26)
        run.assert_not_called()

    def test_report_and_export_denied_before_path_access(self):
        for mode in ('--local-review', '--replay'):
            with self.subTest(mode=mode), patch.object(m, 'checked') as checked, patch.object(m, 'local_structure_review') as review, patch.object(m, 'export_run') as export, patch.object(m, 'run_live') as run:
                rc, result = self.cli([mode, 'a'*32, '--qa04-reviewed', '--allow-live-read', '--confirm-private-storage'])
                self.assertEqual(rc, 2); self.assertEqual(result['status'], 'BLOCKED')
                for mocked in (checked, review, export, run): mocked.assert_not_called()

    def test_collect_requires_explicit_approvals(self):
        for args in (['--collect'], ['--collect','--qa04-reviewed'], ['--collect','--allow-live-read']):
            with self.subTest(args=args), patch.object(m, 'checked') as checked, patch.object(m, 'run_live') as run:
                rc, result = self.cli(args)
                self.assertEqual(rc, 2); self.assertEqual(result['status'], 'BLOCKED')
                checked.assert_not_called(); run.assert_not_called()
        with patch.object(m, 'checked'), patch.object(m, 'preflight') as preflight:
            rc, result = self.cli(['--collect','--qa04-reviewed','--allow-live-read'])
            self.assertEqual(rc, 2); self.assertEqual(result['reason'], 'PRIVATE_STORAGE_CONFIRMATION_REQUIRED')
            preflight.assert_not_called()

    def test_approved_cli_only_calls_collector_once(self):
        with patch.object(m, 'checked'), patch.object(m, 'run_live', return_value='a'*32) as run, patch.object(m, 'export_run') as export, patch.object(m, 'local_structure_review') as review:
            rc, result = self.cli(['--collect','--qa04-reviewed','--allow-live-read','--confirm-private-storage'])
            self.assertEqual(rc, 0); self.assertIs(result['export_created'], False)
            run.assert_called_once(); self.assertEqual(run.call_args.kwargs, {'private_storage_confirmed':True})
            export.assert_not_called(); review.assert_not_called()

if __name__ == '__main__': unittest.main()
