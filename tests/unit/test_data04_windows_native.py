"""D2 native Windows execution gates; all inputs and DBs are synthetic.

Shared business scenarios use the existing Linux-tested test methods rather
than redefining their expectations. Existing Linux tests remain unchanged.
"""
import os
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
import test_data04_persistent_runtime as rt
import test_data04_open_config as cfg
import test_data04_artifact_capture as art

WINDOWS = os.name == 'nt' and sys.platform == 'win32'


@unittest.skipUnless(WINDOWS,'native Windows execution required')
class NativePublicationTests(unittest.TestCase):
    def setUp(self):
        self.ref=pb._create_bootstrap()
        self.addCleanup(shutil.rmtree,self.ref.path)

    def test_no_clobber_and_replace_identity(self):
        # These are the product publication functions, not the external probe.
        with pb._hold_bootstrap(self.ref) as lease:
            path=self.ref.path/'synthetic.json'
            stage=self.ref.path/'.synthetic.stage'
            first=pb._new_file(stage,b'ONE')
            pb._move_stage(stage,path,first)
            pb._fsync_dir(self.ref.path,self.ref.root_id)
            self.assertEqual(path.read_bytes(),b'ONE')
            self.assertEqual(pb._check(path,False,private=True),first)
            second=pb._new_file(stage,b'TWO')
            with self.assertRaisesRegex(BoundaryError,'NATIVE_MOVE_FAILED'):
                pb._move_stage(stage,path,second)
            self.assertEqual(path.read_bytes(),b'ONE')
            self.assertEqual(stage.read_bytes(),b'TWO')
            pb._move_stage(stage,path,second,old_id=first)
            pb._fsync_dir(self.ref.path,self.ref.root_id)
            self.assertEqual(pb._check(path,False,private=True),second)
            self.assertEqual(path.read_bytes(),b'TWO')
            self.assertFalse(stage.exists())

    def test_directory_identity_mismatch_refused(self):
        from logistics_core._persistent_windows import flush_directory
        wrong=(self.ref.root_id[0],self.ref.root_id[1]+1)
        with self.assertRaisesRegex(BoundaryError,'DIRECTORY_CHANGED'):
            flush_directory(self.ref.path,wrong)

    def test_failed_native_publication_preserves_initialization_stage(self):
        # Failure during initial publication must not promote the partial root.
        original=pb.tempfile.mkdtemp
        def track(*a,**kw):
            from pathlib import Path
            path=original(*a,**kw)
            self.addCleanup(shutil.rmtree,Path(path))
            return path
        with patch.object(pb.tempfile,'mkdtemp',side_effect=track), patch(
            'logistics_core._persistent_windows.move_file',side_effect=BoundaryError('SYNTHETIC_NATIVE_MOVE_FAILURE')):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_NATIVE_MOVE_FAILURE') as cm:
                pb._create_bootstrap()
        # Inspect the preserved scratch root without granting any DB authority.
        from pathlib import Path
        root=Path(cm.exception.__notes__[-1].split(': ',1)[1])
        self.assertEqual({p.name for p in root.iterdir()},{pb._LOCK,pb._STAGE})
        self.assertFalse((root/pb._INITIAL).exists())


@unittest.skipUnless(WINDOWS,'native Windows execution required')
class NativeWorkflowTests(unittest.TestCase):
    setUp=rt.PersistentRuntimeTests.setUp
    args=rt.PersistentRuntimeTests.args
    seed=rt.PersistentRuntimeTests.seed
    launch=rt.PersistentRuntimeTests.launch
    stop=staticmethod(rt.PersistentRuntimeTests.stop)
    fence=rt.PersistentRuntimeTests.fence
    test_actual_partial_close_restart_final_close=rt.PersistentRuntimeTests.test_actual_partial_close_restart_final_close
    test_lock_competition_and_dirty_restart=rt.PersistentRuntimeTests.test_lock_competition_and_dirty_restart
    test_master_commit_then_process_death=rt.PersistentRuntimeTests.test_master_commit_then_process_death
    test_ops_commit_then_process_death=rt.PersistentRuntimeTests.test_ops_commit_then_process_death
    test_real_journal_preserved=rt.PersistentRuntimeTests.test_real_journal_preserved


@unittest.skipUnless(WINDOWS,'native Windows execution required')
class NativeOpenConfigTests(unittest.TestCase):
    setUp=cfg.OpenConfigTests.setUp
    test_fresh_interpreter_reopens_and_reuses_history=cfg.OpenConfigTests.test_fresh_interpreter_reopens_and_reuses_history


@unittest.skipUnless(WINDOWS,'native Windows execution required')
class NativeCaptureTests(unittest.TestCase):
    setUp=art.ArtifactCaptureTests.setUp
    args=art.ArtifactCaptureTests.args
    capture=art.ArtifactCaptureTests.capture
    hashes=art.ArtifactCaptureTests.hashes
    test_raw_log_bytes_and_historical_identity=art.ArtifactCaptureTests.test_raw_log_bytes_and_historical_identity
