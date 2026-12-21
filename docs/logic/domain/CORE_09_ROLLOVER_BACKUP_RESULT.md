# CORE-09 — 이전 업무일 이월·동일 소유자 대사·백업 연계

2026-11-30 | 개발 측 Linux 자체 검증 PASS | 사용자 제출 Windows 자체 검증 PASS | 전체 CORE-09 완료 대기

## 기준과 변경
- 사용자 제공 최신 logistics_core_project.zip과 CORE-09 설계/내부 상태 구현/Windows 상태 패치를 별도 작업 디렉터리에 반영했다. 기존 CORE_09_LIFECYCLE_SOURCE_SHA256.json 기준 36개 해시 전부 일치 확인 후 작업. 기존 사용자 Windows 442/442 PASS(58.059초, Python 3.12.10) 증거를 보존한다. Git 커밋과 이후 PC 변경은 미확인.
- `workflow_store.py`: begin_rollover/rollover_view/finish_rollover, 이전 업무일 snapshot, 명령별 commit 관측(reconcile_command), 이전 날짜 역행 차단. 새 격리 DB의 work/run 상태에 ROLLED_OVER 추가. 기존 DB 변경·마이그레이션 없음. 과거 시도의 FAILED/PARTIAL 상태를 성공으로 덮어쓰지 않는다. 기존 _command의 원자적 registry/audit 저장 재사용. 이전 업무일의 전체 작업별 증거와 오늘의 조회 증거를 같은 commit에 보존. 누락된 작업/대상, 이전 scope digest 불일치, 이전 RUNNING은 차단. 기존 정규 begin은 전날 OPEN에 대해 기존 차단 계약 유지. 호출자가 검증된 합성 결과를 제공하는 별도 이월 경로이며 실제 Day Start 오케스트레이션이나 API 판단이 아님.
- `reconcile_command`: 기존 DisposableDatabase의 단일 사용 commit ticket을 재사용. 동일 소유자 스레드, 정확한 명령 키, 이전 연결 종료, commit 불확실 단계에서만 허용. 별도 연결에서 DB identity/integrity/FK, 명령 digest, audit, 현재 snapshot을 확인하고 APPLIED 또는 긍정적 rollback 근거가 있는 경우 NOT_APPLIED 반환. 기존 결과 요청의 역사적 증거와 신규 적용 증거를 구분. 불확실 또는 실패 관측 시 기존 hold 유지. 자동 쓰기 재시도는 제공하지 않음. 프로세스 재시작 뒤 ticket 복원/영속 예산/인터럽트 전 과정 증거 보존은 미완료.
- `backup.py`: 기존 create_backup(OperationStore) 계약 유지. 신규 명시적 create_workflow_backup(WorkflowStore). 7개 workflow 테이블의 행과 기존 3개 데이터 테이블을 digest에 포함, 감사 기록의 before/after 연결 및 최종 테이블 투영 일치 확인. 누락 감사/불일치/미해결 업무 차단. 원본과 복원 후보의 일관성 확인. 기존 합성 OperationStore의 counts 3개 유지, workflow는 counts 10개. 임의 DB attach/복원 활성화 없음. 역사적 감사 snapshot의 일관성 검증이지 악의적 동시 변경에 대한 완전한 검증이나 실제 외부 근거의 진위 검증이 아니다. 성능은 실제 규모에서 미검증.
- 기존 테스트 442개 변경 없음. 신규 `test_core_workflow_rollover.py` 14개. `scripts/core09_rollover_backup_check.py`는 신규 manifest 37개 파일과 동적 테스트 건수 및 핵심 시험의 통과를 확인. 기존 단계 검증기의 해시 목록은 과거 버전용으로 그대로 보존한다.

## 실제 시험
Linux Python 3.13.5, `python scripts/core09_rollover_backup_check.py` 직접 실행: 456개 PASS(기존 442 + 신규 14), 실패/오류/skip 0, 7.771초. 출력 원문 CORE_09_ROLLOVER_BACKUP_CHECK_LINUX.txt. 기존 1000회 실제 연결 종료 시험 포함. 신규 14개 단독 실행 PASS. 기준 36개 중 제품 파일 2개만 변경되었으며 나머지 34개 일치, 신규 기준 해시 37개. Windows 새 코드, 일반 사용자 별도 시험 및 독립시험 재실행 미실시. 사용자 PC 반영 미확인. 실제 운영 DB/CompanyData/API 접근 없음.

## 계약 대비 진척 / 차단
- S09-10~11: 같은 프로세스에서 확인된 합성 근거에 따른 이전 OPEN 종료/오늘 OPEN 생성, 실패 및 재개, 이전 범위 누락/변경 차단 검증. 실제 외부 대사 자동 호출, 전날 실행 중 프로세스 사망 후 복구, 실제 이월 판단은 미구현.
- S09-18: 동일 소유자 commit 응답 유실 대사의 일부 구현 및 검증. S09-20~25 영속 재접속·예산·관리형 진입점 통합(J08~J10)·미반영 작업 종결은 아직 미완료. 과거 결과와 현재 UNKNOWN의 분리 조회(J10)는 미완료. R04 실제 동일 scope의 프로세스 공유 및 작업 경합 검증 미완료.
- S09-26~30/R01/R02: 원본 요청/시도 번호 영속 등록, raw 게시 및 log append crash gap 대사와 중복 방지 미구현.
- S09-31~32: 현재 7개 workflow 테이블과 기존 3개 데이터 테이블 백업 포함 및 복원 후보 검증. 아직 존재하지 않는 request_attempts/log_event_refs 및 미래 영속 복구 기록 포함은 완료 후 검증 필요. 복원 활성화 금지 유지.
- S09-33~35: Windows 새 코드 및 전체 통합 미완료. 기존 35개 계획, R/D/V/CAN/J/T 위험 및 DATA 로드맵 유지. QA-01/QA-02 PASS 유지, CORE-09 전체 완료 및 QA-03 착수 금지. 실제 외부 업무를 판단할 자료는 DATA 단계에서 확보. 별도 중간 정식 감사 추가 없음.

## 적용
기존 development 폴더에 패치 해제 후 `python scripts\core09_rollover_backup_check.py`. 예상 status CORE09_ROLLOVER_BACKUP_WINDOWS_VERIFIED, tests 456, source_files_checked 37, rollover/same_owner_commit_reconciliation/workflow_backup=true, restart_recovery/raw_log_durable_dedup/core09_complete=false. Windows 결과를 보고된 증거로 별도 기록할 것.

## Windows 검증 접수 (2026-11-30)
사용자 제출 결과: Python 3.12.10, 456/456 PASS(74.250초), 해시 37/37, 실제 연결 종료 1000회, 이월/동일 소유자 대사/업무 백업 PASS. 운영 DB/CompanyData/API 0. 실행 원문 CORE_09_ROLLOVER_BACKUP_WINDOWS_EVIDENCE.txt. 기존 Linux 시험 및 미검증 기록은 실행 당시의 이력으로 보존한다. 개발 측 직접 Windows 시험 아님. 기존 구현 ZIP 8/8 및 재구성 기준 37/37 해시 일치. 이번 코드 변경/시험 재실행 없음. 전체 PC/Git/문서 반영 미확인. 재시작 복구 및 원본·로그 영속 중복 방지는 false이며 전체 CORE-09 완료 및 QA-03 착수 조건은 아직 미충족.
