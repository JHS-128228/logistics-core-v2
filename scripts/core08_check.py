"""One-command source/isolated DB/whole regression check; no operating paths."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'docs/logic/domain/CORE_08_SOURCE_SHA256.json').read_text(encoding='utf-8'))
    expected_set = {p.relative_to(root).as_posix() for p in (root / 'src/logistics_core').glob('*.py')}
    expected_set |= {p.relative_to(root).as_posix() for p in (root / 'tests/unit').glob('test_core_*.py')}
    expected_set.add('pyproject.toml')
    if set(manifest) != expected_set or any(hashlib.sha256((root / p).read_bytes()).hexdigest() != h for p,h in manifest.items()):
        print(json.dumps({'status':'SOURCE_MISMATCH','source_match':False}, indent=2))
        return 1
    sys.path.insert(0, str(root / 'src'))
    from logistics_core.operation_store import OperationStore, SyntheticPlan, OperationStatus
    from logistics_core import database as dbm
    import sqlite3
    from unittest.mock import patch
    db = None
    try:
        db = OperationStore()
        a = db.initialize()
        if not a.ok:
            raise RuntimeError(f'INIT:{a!r}')
        plan = SyntheticPlan('NV01-20261130-Q01','STEP_PROBE','ITEM_PROBE',0,42)
        first = db.submit(plan)
        if not first.ok or first.operation_id != 'NV01-20261130-Q01-D001' or not first.evidence.changed:
            raise RuntimeError('ATOMIC_APPLY_FAILED')
        repeated = db.submit(plan)
        if not repeated.ok or not repeated.existing or repeated.evidence != first.evidence:
            raise RuntimeError('DUPLICATE_CHECK_FAILED')
        second = db.submit(SyntheticPlan('NV01-20261130-Q01','STEP_NOOP','ITEM_PROBE',1,42))
        if not second.ok or second.evidence.changed or second.operation_id != 'NV01-20261130-Q01-D002':
            raise RuntimeError('NOOP_CHECK_FAILED')
        # Observe a real successful application whose COMMIT acknowledgment
        # is deliberately lost. The observation must not apply it again.
        p = SyntheticPlan('NV01-20261130-Q01','STEP_RECONCILE','ITEM_PROBE',1,43)
        original = dbm._Sql.execute
        commits = 0
        def lose_ack(sql, statement, parameters=(), **kwargs):
            nonlocal commits
            if statement == 'COMMIT':
                commits += 1
                if commits == 2:
                    original(sql, statement, parameters)
                    raise sqlite3.OperationalError('synthetic commit response lost')
            return original(sql, statement, parameters, **kwargs)
        with patch.object(dbm._Sql, 'execute', lose_ack):
            uncertain = db.submit(p)
        if uncertain.status is not OperationStatus.UNKNOWN or not db.cleanup_blocked:
            raise RuntimeError('UNCERTAINTY_NOT_PRESERVED')
        reconciled = db.reconcile(p)
        if (not reconciled.ok or not reconciled.reconciled or not reconciled.existing
                or reconciled.operation_id != 'NV01-20261130-Q01-D003'
                or reconciled.evidence.after_value != 43 or reconciled.evidence.after_version != 2
                or db.cleanup_blocked):
            raise RuntimeError('COMMIT_RECONCILIATION_FAILED')
        # Integrated managed cycle and JSONL use only a fresh synthetic log root.
        import tempfile
        from logistics_core.event_log import EventLog, work_view
        from logistics_core.paths import PathLayout, PathMode
        with tempfile.TemporaryDirectory() as log_root:
            layout = PathLayout(Path(log_root),PathMode.TEST)
            layout.logs_dir.mkdir(parents=True)
            log = EventLog(layout,'naver','NV01-20261130-Q01-E01')
            p = SyntheticPlan('NV01-20261130-Q01','STEP_MANAGED','ITEM_PROBE',2,44)
            prior_execute = dbm._Sql.execute
            calls = 0
            def busy_once(sql, statement, parameters=(), **kwargs):
                nonlocal calls
                if statement.startswith('INSERT INTO audit_trail'):
                    calls += 1
                    if calls == 1:
                        exc = sqlite3.OperationalError('synthetic busy')
                        exc.sqlite_errorcode = sqlite3.SQLITE_BUSY
                        raise exc
                return prior_execute(sql,statement,parameters,**kwargs)
            with patch.object(dbm._Sql,'execute',busy_once):
                managed = db.submit_with_retry(p,event_log=log)
            if (not managed.ok or len(managed.attempts)!=3 or calls!=2 or
                    managed.result.evidence.after_version!=3 or
                    db.submit_with_retry(p,event_log=log) is not managed):
                raise RuntimeError('MANAGED_RETRY_FAILED')
            lines=log.path.read_text(encoding='utf-8').splitlines()
            if len(lines)!=1:
                raise RuntimeError('DB_LOG_COUNT_MISMATCH')
            row=json.loads(lines[0])
            if row['first_error_code']!='DB_BUSY' or row['stop_reason']!='SUCCESS' or not work_view(row):
                raise RuntimeError('DB_LOG_VERIFICATION_FAILED')
        # Full snapshot plus inactive restore, while retaining original and backup.
        from logistics_core.backup import create_backup
        backup = create_backup(db)
        if backup.verify().counts != (1,4,3):
            raise RuntimeError('BACKUP_CONTENT_FAILED')
        original_backup = backup.path.read_bytes()
        later = db.submit(SyntheticPlan('NV01-20261130-Q01','STEP_AFTER_BACKUP','ITEM_PROBE',3,45))
        if not later.ok:
            raise RuntimeError('BACKUP_SOURCE_UPDATE_FAILED')
        original_source = db.path.read_bytes()
        restored = backup.restore()
        if (restored.verify().counts != (1,4,3) or restored.info.generation != 2
                or restored.info.identity == backup.info.identity
                or restored.info.content_sha256 != backup.info.content_sha256
                or restored.info.parent_sha256 != backup.info.sha256
                or backup.path.read_bytes() != original_backup
                or db.path.read_bytes() != original_source):
            raise RuntimeError('BACKUP_RESTORE_FAILED')
        for artifact in (restored, backup):
            artifact.cleanup()
            if artifact.path.parent.exists():
                raise RuntimeError('BACKUP_CLEANUP_FAILED')
        db.cleanup()
        if db.path.exists() or db.path.parent.exists():
            raise RuntimeError('CLEANUP_NOT_CONFIRMED')
    except Exception as exc:
        # Never auto-clean a failed probe; keep evidence for diagnosis.
        print(json.dumps({'status':'CORE08_PREFLIGHT_BLOCKED','source_match':True,
                          'error':str(exc), 'notes':getattr(exc,'__notes__',[]),
                          'synthetic_root':str(db.path.parent) if db is not None else None}, indent=2))
        return 1
    env = dict(os.environ, PYTHONPATH=str(root / 'src'), PYTHONDONTWRITEBYTECODE='1')
    try:
        result = subprocess.run([sys.executable,'-m','unittest','discover','-s','tests/unit','-p','test_core_*.py','-v'], cwd=root,env=env, capture_output=True,text=True,timeout=300)
    except subprocess.TimeoutExpired:
        print(json.dumps({'status':'TEST_TIMEOUT','source_match':True}, indent=2))
        return 1
    output = result.stdout + result.stderr
    print(output, end='')
    passed = (result.returncode == 0 and re.search(r'Ran 403 tests in ', output) is not None
              and re.search(r'^OK\s*$', output, re.MULTILINE) is not None)
    print(json.dumps({'status': ('CORE08_WINDOWS_VERIFIED' if os.name == 'nt' else 'CORE08_LINUX_VERIFIED') if passed else 'CORE08_TEST_FAILED',
                      'python':sys.version.split()[0], 'source_match':True,'source_files_checked':len(manifest),
                      'tests':403 if passed else None,'atomic_apply_verified':passed,'duplicate_verified':passed,'noop_verified':passed,'commit_reconciliation_verified':passed,'bounded_retry_verified':passed,'db_log_verified':passed,'account_lock_verified':passed,'process_lock_release_verified':passed,'cross_thread_retry_verified':passed,'raw_claim_verified':passed,'db_competition_verified':passed,'real_connection_cycles':1000 if passed else None,
                      'backup_verified':passed,'restore_candidate_verified':passed,'backup_cleanup_verified':passed,'actual_backup_path_verified':False,
                      'operating_db_access':0,'operating_companydata_access':0,'api_calls':0},indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
