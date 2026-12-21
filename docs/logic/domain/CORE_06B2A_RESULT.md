# CORE-06B2A 구현 및 자체 검증 결과

2026-11-30 | Linux Python 3.13.5 PASS | Windows 대기 | CORE-06 전체 미완료 | 패키지 0.1.0 | Git 미확인.

## 기준 및 변경 결정
B1 Windows 사용자 보고 318개 및 기준 해시 27개 일치. 개발 측 재구성본 기준 manifest 27/27 일치. 현재 전체 ZIP 단독 기준 23/27: `_db_windows_boundary.py` 이전 버전, `test_core_windows_acl.py`, `operation_store.py`, `test_core_operation_store.py` 누락. OWNER_RIGHTS 및 B1 패치를 반영한 기준본에서 개발. B1 Windows 상태 문서 갱신본 적용. 최신 PC 전체 및 Git 미확인. 기존 B2_EXPECTATIONS, DB 계약, M01~04, DB01~44, DATA 및 CAN 요구사항 유지. 개발 측에서 B2를 대사 기반(B2A)과 안전한 자동 쓰기 재시도/로그(B2B)로 분리. 기존 B1 submit의 불확실 시 차단 계약 유지.

## 변경 파일 및 기능
- `database.py`: `_run` 내부 단일-use 대사 capability, 이전 COMMIT 결과/작업 반환 증거/확인된 rollback을 내부 보존. COMMIT 시도 후 UNKNOWN이고 rollback 오류/close 오류 없음, 정상적으로 연결 종료, 동일 owner thread 조건에서만 사용. 대사에서 새 연결 BEGIN IMMEDIATE 후 query_only=ON 확인, 업무 쓰기 금지. `_accept_reconciliation`은 해당 대사 결과와 성공·경계 재검증 일치 시에만 차단 해제. 기존 연결 종료 구현 유지.
- `operation_store.py`: `OperationResult.reconciled`, `OperationStore._consume`, `submit`, `_submit_once`, 신규 `reconcile(plan)`. 최초 등록 진입부터 단일 Budget 60초, local 3, network 0(합성 검증 전용), 등록/적용/대사 각각 최대 1회. 동일 계획에 한해 단일 관측 capability 사용. 다른 thread/계획/재진입은 차단. 기한·clock 오류 보존. `reconcile`은 재실행이 아니다. 원래 registration/application DbResult와 observation을 분리 보존. 성공 대사의 APPLIED는 기존 증거 반환; 실패 대사의 결과는 원래 UNKNOWN 유지. `inspect`는 별도 명시 조회이며 자동 쓰기 budget을 재설정하지 않는다.
- 신규 `tests/unit/test_core_commit_reconcile.py` 25개; 기존 318개 변경 없음. `scripts/core06b2a_check.py` 한 번 실행하면 28개 manifest 대조, 합성 preflight와 전체 회귀 수행. 기존 검증 스크립트는 이전 manifest 버전용으로 유지.

## 판단 계약
| 사례 | 결과 |
|---|---|
| 실제 적용 Commit 후 응답 유실 | 동일 ID/동결 내용/기대 증거/감사/업무 post-state 검증 후 APPLIED; 재적용 없음 |
| 등록 Commit 후 응답 유실 | 동일 등록 ID 확인, HELD; 적용하지 않음 |
| 적용 Commit 전 실패 및 실제 rollback 성공 | 일치 REGISTERED, audit 없음, 기존 업무 상태 일치 시 NOT_APPLIED; 재실행 없음 |
| 등록 누락, 다른 DB identity, 변경 증거 불일치 | UNKNOWN, 보류 및 정리 금지 |
| 잠금, 관측 Commit 오류, 연결 종료/경계 오류 | UNKNOWN, 보류 및 정리 금지 |
| 모든 증거와 종료, 경계, 미해결 작업 없음 확인 | 명시 정리 허용 |

## 자체 테스트
- `PYTHONDONTWRITEBYTECODE=1 python scripts/core06b2a_check.py`: Linux Python 3.13.5, 343/343 PASS, 오류/실패/skip 0. 실제 합성 preflight(원자적 반영/중복/no-op/실제 COMMIT 응답 유실 후 대사/정리) 및 전체 회귀. 1,000회 연결 종료 회귀 포함. manifest 28/28 일치. 실제 결과 `CORE_06B2A_CHECK_LINUX.txt`.
- Linux 일반 사용자(nobody) `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests/unit -p test_core_commit_reconcile.py -v`: 신규 25/25 PASS, 원문 `CORE_06B2A_NONROOT_TESTS.txt`.
- 신규 시험은 actual SQLite와 제한된 오류 주입을 사용. 적용/등록 COMMIT 응답 유실, rollback, 무변경, audit/identity/registry/post-state 손상, 한 번만 대사, 원래/대사 연결 종료 오류, 실제 두 연결 잠금, deadline/clock/공유 예산, 다른 thread/plan, 경계 재검증 및 query_only DML 차단. 오류주입 후 보류 확인 뒤 시험 전용 명시적 teardown만 수행; 운영 자동 정리 경로 아님.

## 남은 범위
B2A는 단일 관측만 허용하며 정상 등록 대사 후 업무 적용 재개, transient DB_BUSY/LOCKED 실제 코드 기반 분류 및 기존 DB_RETRY 최대 3회/1·2초 대기, 단계별 누적 상한과 취소/공유 예산 완성, DB 전용 기술/업무 로그와 오류 기록은 B2B 미구현. 60초는 합성 진입 제한으로 실행 중 SQL을 강제 중지하지 않음. 등록 누락은 보수적 UNKNOWN. 프로세스 재시작 후 attach/영속 budget 복구, 실제 운영 DB, 동시 실행자/경합, backup/restore 세대는 후속 검증 대상. 기존 DB01~44 전체 완료 아님. QA-01 PASS 유지, QA-02에서 통합 독립감사. Windows native 권한 및 실제 파일 삭제 회귀는 사용자 실행 대기. 운영 DB/CompanyData/API/인증정보 접근 없음. M04 실제 경로 승인 분리. 기존 보존 루트 삭제/재사용 없음.

## Windows 실행
`python scripts\core06b2a_check.py` → 예상 `CORE06B2A_WINDOWS_VERIFIED`, source_match=true, 28 files, tests=343, commit_reconciliation_verified=true, real_connection_cycles=1000. 전체 PC 적용 미확인.


## Windows 결과 갱신
사용자 제공 실행 결과 CORE06B2A_WINDOWS_VERIFIED, 343/343 PASS, 31.345초, Python 3.12.10, 기준 28/28 및 실제 연결 종료 1000회. 상세 `CORE_06B2A_WINDOWS_EVIDENCE.txt`. 이 결과는 사용자 보고이며 개발 측 Windows 직접 실행 아님. 이전 Windows 대기 표기는 역사적 기록이다.
