"""One-command source and regression check. Only synthetic test paths."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    root=Path(__file__).resolve().parents[1]
    manifest=json.loads((root/'docs/logic/domain/CORE_09_INTEGRATED_SOURCE_SHA256.json').read_text(encoding='utf-8'))
    files={p.relative_to(root).as_posix() for d,pattern in [('src/logistics_core','*.py'),('tests/unit','test_core_*.py')] for p in (root/d).glob(pattern)}|{'pyproject.toml'}
    if set(manifest)!=files or any(hashlib.sha256((root/p).read_bytes()).hexdigest()!=h for p,h in manifest.items()):
        print(json.dumps({'status':'SOURCE_MISMATCH','source_match':False},indent=2))
        return 1
    env=dict(os.environ,PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8')
    try:
        result=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests/unit','-p','test_core_*.py','-v'],
                              cwd=root,env=env,capture_output=True,encoding='utf-8',errors='replace',timeout=900)
    except subprocess.TimeoutExpired:
        print(json.dumps({'status':'TEST_TIMEOUT','source_match':True},indent=2))
        return 1
    output=result.stdout+result.stderr
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(errors='backslashreplace')
    print(output,end='')
    count=re.search(r'^Ran (\d+) tests? in ',output,re.MULTILINE)
    # No historical hardcoded total. Exact manifest and required regression
    # cases prevent a mismatched version or absent key suite being accepted.
    required=('test_1000_real_connections_and_rename_delete',
              'test_initial_failure_resume_no_open_until_success',
              'test_resume_keeps_run_and_scope_revisions',
              'test_independent_query_during_paused_run_keeps_frozen_scope',
              'test_audit_failure_rolls_back_numbers_and_work',
              'test_registry_failure_rolls_back_session_open',
              'test_commit_ack_lost_preserves_root_and_blocks_automatic_write',
              'test_sql_rejects_cross_account_session_binding',
              'test_rollover_prior_scope_and_atomic_next_session',
              'test_rollover_initial_failure_keeps_prior_open_and_same_q01',
              'test_rollover_rejects_missing_target_and_missing_work',
              'test_rollover_audit_failure_rolls_back_both_days',
              'test_rollover_ack_loss_reconciles_without_replay',
              'test_rollover_commit_rollback_positive_evidence',
              'test_workflow_backup_and_restore_include_prior_scope',
              'test_workflow_backup_rejects_missing_audit',
              'test_workflow_backup_rejects_current_state_without_audit',
              'test_workflow_backup_rejects_unresolved',
              'test_wrong_thread_does_not_consume_commit_observation',
              'test_fresh_worker_historical_result_without_replay',
              'test_worker_exit_after_commit_observes_applied_no_replay',
              'test_worker_exit_before_commit_never_guesses_nonapply',
              'test_previous_success_readable_after_later_worker_death',
              'test_marker_mismatch_blocks_before_sqlite_connect',
              'test_failed_spawn_blocks_future_observation_and_cleanup',
              'test_command_keys_not_redispatched',
              'test_live_lease_blocks_observation',
              'test_whole_app_clean_restart_preserves_work_and_no_replay',
              'test_whole_app_exit_after_commit_recovers_same_operation',
              'test_whole_app_exit_after_reserve_blocks_same_account_and_cleanup',
              'test_whole_app_exit_before_commit_preserves_uncertain_database',
              'test_live_owner_cannot_be_replaced',
              'test_duplicate_key_changed_plan_rejected',
              'test_positive_nonapplication_terminal_not_reused',
              'test_receipt_path_injection_rejected',
              'test_other_scope_locks_not_valid_for_database',
              'test_historical_success_readable_after_later_unresolved_reservation',
              'test_creator_process_exit_and_receipt_file_recovery',
              'test_connection_close_uncertainty_retains_native_owner_lease',
              'test_same_owner_unknown_commit_keeps_prior_history',
              'test_managed_single_reconciliation_after_commit_response_lost',
              'test_managed_confirmed_commit_rollback_preserves_terminal_evidence',
              'test_managed_rollover_scope_and_independent_account',
              'test_backup_snapshot_includes_dispatches_and_rejects_missing_evidence',
              'test_cleanup_refuses_unresolved_reservation_even_if_work_succeeded',
              'test_request_numbers_stable_after_reopen_and_duplicate_raw',
              'test_raw_publication_ack_gap_recovered_without_body_or_write',
              'test_raw_missing_after_intent_never_republished',
              'test_raw_second_suffix_or_corruption_blocks_recovery',
              'test_corrupted_raw_blocks_new_transition_not_old_db_evidence',
              'test_retained_claim_not_deleted',
              'test_log_event_key_reuse_and_different_keys_same_event_code',
              'test_log_append_ack_gap_recovered_without_payload_or_append',
              'test_torn_log_never_reappends_and_does_not_reverse_db_success',
              'test_log_duplicate_line_or_modified_prior_row_blocks_append',
              'test_raw_ref_in_log_must_be_confirmed',
              'test_backup_restore_carries_reference_ledger_not_files',
              'test_unknown_extra_artifact_prevents_any_cleanup')
    passed=(result.returncode==0 and count is not None and
            re.search(r'^OK\s*$',output,re.MULTILINE) is not None and
            all(re.search(r'^'+name+r' \(.*\) \.\.\. ok$',output,re.MULTILINE) for name in required))
    print(json.dumps({'status':('CORE09_INTEGRATED_WINDOWS_VERIFIED' if os.name=='nt' else 'CORE09_INTEGRATED_LINUX_VERIFIED') if passed else 'CORE09_INTEGRATED_TEST_FAILED',
                      'python':sys.version.split()[0],'source_match':True,'source_files_checked':len(manifest),
                      'tests':int(count.group(1)) if count else None,
                      'lifecycle_verified':bool(passed),'scope_revision_verified':bool(passed),
                      'atomic_transition_verified':bool(passed),'commit_uncertainty_block_verified':bool(passed),
                      'rollover_verified':bool(passed),'same_owner_commit_reconciliation_verified':bool(passed),
                      'workflow_backup_verified':bool(passed),'worker_exit_history_verified':bool(passed),
                      'worker_exit_write_block_verified':bool(passed),'restart_recovery_verified':bool(passed),
                      'managed_execution_verified':bool(passed),'account_gate_verified':bool(passed),
                      'raw_log_durable_dedup_verified':bool(passed),'resource_close_lease_verified':bool(passed),
                      'core09_implementation_candidate':bool(passed),'core09_complete':False,'real_connection_cycles':1000 if passed else None,
                      'operating_db_access':0,'operating_companydata_access':0,'api_calls':0},indent=2))
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
