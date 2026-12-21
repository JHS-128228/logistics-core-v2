# CORE-09 — 격리 worker 종료 후 역사적 반영 증거 대사
2026-11-30 | Linux 자체 검증 PASS | Windows 사용자 실행 PASS | CORE-09 미완료

## 기준선 및 구현
- 기준: 사용자 갱신 logistics_core_project.zip 이후 CORE-09 설계·lifecycle·rollover 및 Windows 상태 갱신을 반영한 재구성본. 실제 이전 37개 기준 해시 모두 일치. 기존 사용자 제출 Windows 456/456 PASS(74.250초, Python 3.12.10)는 이전 버전 증거로 보존. Git/최신 PC 전체/새 패치 반영 미확인.
- `workflow_recovery.py`: `WorkflowRecoveryScope`는 격리 시험의 신뢰된 상위 coordinator가 생성한 OwnedRoot/DB identity를 multiprocessing spawn 작업자에게 전달. 임의 경로/파일 검색/역직렬화 공개 API 없음. 기존 AccountGate의 OS 잠금을 scope 전용으로 재사용하며 실제 판매 계정별 동시 실행 통합은 아님. `run`은 고정 lifecycle 명령 배치만 허용하고 기존 command key의 재발행을 차단한다. 작업자 종료 및 ACK를 확인하지 못하면 해당 scope의 신규 자동 쓰기와 파일 정리를 금지한다. 시작 자체가 불확실하거나 종료 미확인이면 관측도 금지한다. 과거 결과는 `observe`의 신규 읽기 전용 연결에서 DB 식별/경계/ledger/audit/projection을 검증해 반환하며 레코드 부재는 UNKNOWN으로 보존한다. 정상 경로에서는 DB/잠금 파일의 명시적 정리를 확인했다. 비정상 경로의 시험 root는 의도적으로 보존한다. 기존 계약의 신뢰된 동일 사용자/관리자 모델 유지. worker/부모 양측이 죽는 전체 앱 재시작 지원이나 실제 프로그램의 multiprocessing 구조 확정 아님.
- `database.py`: 기존 초기 상태 설정을 `_local_init`으로 분리하여 검증된 동일 root를 전달받은 작업자의 연결 객체에 재사용. 기존 연결/commit/rollback/close 경로 변경 없음.
- `backup.py`: 기존 `_validate_workflow_recovery` 및 `_snapshot`에 읽기 전용 역사 증거 검증을 위한 내부 opt-in만 추가. 미해결 workflow도 내부 이력의 무결성을 점검할 수 있도록 허용하며 실제 백업/복원 적합성의 기본 미해결 차단은 변경하지 않음. 전체 ledger가 손상된 경우 개별 성공도 확정하지 않음.
- 신규 `test_core_workflow_recovery.py` 12개. 실제 spawn worker os._exit(Commit 전/후) 및 lease 경쟁, identity/marker/audit 손상, spawn 실패, 기존 성공 결과 조회, 정상 cleanup 확인. 프로세스 종료가 실제 업무/외부 상태 미반영 증거는 아님.

## 실제 시험
- Linux Python 3.13.5 `python scripts/core09_recovery_check.py`: 기존 456 + 신규 12 = 468개 PASS, 17.871초, 실패/오류/skip 0. 기존 1000회 연결/종료 시험 포함. 전체 출력 `CORE_09_RECOVERY_CHECK_LINUX.txt`.
- 신규 12개 단독 Linux 관리자 환경 9.765초 PASS, 일반 사용자(oai) 환경 10.167초 PASS. 출력 `CORE_09_RECOVERY_TEST_LINUX.txt`, `CORE_09_RECOVERY_NONROOT_LINUX.txt`.
- 이전 manifest 37개 중 기존 모듈 2개만 변경, 나머지 35개 유지. 신규 39개 해시. 기존 테스트 수정 없음. 운영 DB/CompanyData/API 접근 없음. Windows 신규 실행 및 독립검증 미실시. 기존 QA-01/02 독립 테스트 원본은 이번에 재실행하지 않음.

## 완료 범위와 다음 게이트
- S09-20 일부: 살아 있는 coordinator가 신뢰된 worker 종료를 확인한 후 별도 프로세스의 기존 DB에서 읽기 전용 역사 증거 확인. 전체 앱 종료/재시작, crash 후 hot journal 안전 복구, 영속 소유권 전달, M02 phase 예약/시간 예산 복구 미완료. 불확실한 scope에서는 쓰기 재개/삭제 모두 차단. read-only 관측은 쓰기 권한이 아님.
- J08/J09/T01: 업무 실행기 일원화/기존 OperationStore 관리형 실행기 통합은 미완료. J10: 이 격리 coordinator의 이전 성공 증거 열람은 구현·검증했으나 전체 업무 진입점에 연결되지 않음.
- R04: 격리 scope 전용 lease의 공유만 확인. 실제 계정별 실행 gate 및 공유 자동 실행 예산 연계 미완료.
- R01/R02/S09-26~29: 영속 요청/시도/event_key 등록 및 파일 게시·append ACK 대사 미구현. 추가 API 호출/원본·로그 삭제나 덮어쓰기를 허용하지 않는다. 이후 구현 시 registry와 파일의 원자성 차이, 파일별 hash/seq, 동일 사건 충돌 및 crash gap을 검증하고 백업 검증에 참조 테이블을 포함한다.
- 다음 구현 우선순위: (1) 전체 재시작에도 확인 가능한 격리 소유권/작업 intent/예산과 관리형 업무 진입점, 안전한 읽기·재개 근거 (2) 영속 원본 요청/로그 사건 참조 및 crash gap 확인 (3) 백업 참조 및 통합 경합/재시작 검증. S09-20~30, J08~10, R01/R02/R04 및 기존 D/V/CAN/T 의무를 유지. CORE-09 완료 및 QA-03 착수 불가. 실제 주문/취소/포장 판단은 DATA 단계 전 구현 금지. 별도 중간 정식 감사 추가 없음.

## PC 적용
기존 development 폴더에 패치 해제 후 `python scripts\core09_recovery_check.py`. 예상 CORE09_RECOVERY_EVIDENCE_WINDOWS_VERIFIED, source_files_checked=39, tests=468, worker_exit_history_verified=true, worker_exit_write_block_verified=true. restart_recovery_verified/raw_log_durable_dedup_verified/core09_complete=false 유지. 실제 Windows 결과 접수 후 별도 기록. 비정상 종료 시험은 보존 root를 남기며 강제 삭제하지 않는다.

## Windows 검증 접수 (2026-11-30)
- 사용자 제출 `CORE09_RECOVERY_EVIDENCE_WINDOWS_VERIFIED`, Python 3.12.10, 468개 PASS / 148.368초, 기준 해시 39개 일치, 실제 연결 종료 1000회. `CORE_09_RECOVERY_WINDOWS_EVIDENCE.txt` 참조. 개발 측 직접 Windows 실행 아님.
- worker 종료 후 역사 조회와 쓰기 차단 검증 PASS. restart_recovery_verified/raw_log_durable_dedup_verified/core09_complete=false 유지. 운영 접근/API 0.
- 검증 대상 재구성본의 기준 SHA-256 39/39 및 구현 ZIP 12/12 바이트 일치, CRC 정상. 이번 문서 갱신에서는 코드 변경/시험 재실행 없음. 최신 PC 전체/Git 및 문서 반영 미확인.
