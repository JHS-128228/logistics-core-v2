# CORE-06B1 — 영속 작업 등록 및 원자적 감사 기록

2026-11-30 | Linux 자체 검증 완료 / Windows 사용자 실행 PASS / CORE-06 전체 미완료. 기준: CORE-06A OWNER_RIGHTS 수정 및 Windows 상태 문서 적용 재구성본, `CORE_06A_SOURCE_SHA256.json` 25/25 일치. 사용자 PC는 293개 테스트와 1000회 연결 종료 성공 보고. 최신 PC 전체 ZIP 및 Git 커밋 미확인. M01~M04 보완 계약과 DB01~44 시험 계획 유지.

## 변경 범위와 기술 결정
- 신규 `src/logistics_core/operation_store.py` (`SyntheticPlan`, `OperationStore`, `AppliedEvidence`, `OperationResult`, `OperationStatus`). 기존 모듈(특히 database.py 및 ACL)과 기존 테스트는 수정하지 않았다. `DisposableDatabase` 소유권/경계/명시적 close/BEGIN IMMEDIATE 및 _run 결과 계약을 내부에서 재사용한다. Python 일반 코드의 private 속성은 보안 샌드박스가 아니다.
- `initialize`는 새로 소유한 합성 DB에 `db_identity`, `operation_registry`, `synthetic_item`, `audit_trail`의 네 STRICT 테이블을 생성. 임의 경로/기존 DB 연결/실제 주문/ProductsDB/CompanyData/API 연동 없음. DB identity 임의 UUID + generation=1; 복원 세대는 CORE-08. 운영 DDL로 확정하지 않는다.
- `submit`: stable step key와 업무코드의 UNIQUE 및 work/sequence UNIQUE, 별도 등록 트랜잭션으로 D001부터 순차 배정. plan canonical JSON v1 및 SHA256 저장. 합성 참조와 int만 허용, 동결 계획 재구성 후 실제 적용. 동일 stable key의 내용 변경 차단. 실제 step key 발급/계획 재생성은 CORE-09.
- 적용 시 등록/DB identity 및 최신 대상 버전 확인. 합성 값 생성/갱신, 실제 before/after Audit Trail, APPLIED 결과 증거와 digest를 한 트랜잭션으로 기록. rowcount와 실제 저장된 증거를 확인. 같은 값에 대한 no-op 성공은 감사 변경 행을 만들지 않는다. 과거 적용 증거는 이후 다른 작업의 값 변경과 독립. `inspect`는 동일 plan 및 audit/evidence의 읽기 전용 확인. 이미 적용된 동일 요청 재호출은 읽기만 수행. 알려진 등록 누락/증거 불일치/상태 되돌림/identity 불일치에서 UNKNOWN 및 hold. 등록 누락 자체를 일반적 미반영 확정으로 사용하지 않는다.
- 등록과 적용 각각 1회만 허용하는 **중간 증분**. 미반영이어도 자동 재실행 없음. 같은 key 재호출로 쓰기 시도 초기화하지 않음, 기존 실패 결과 유지. 명시적으로 수행하는 독립 읽기 조회는 자동 대사 사이클이 아니다. 이미 REGISTERED인 작업은 보류; 새로운 ID 발급으로 동일 key 회피하지 않음. 다른 key로 같은 업무를 만드는 신뢰된 호출자의 잘못된 계획 생성은 CORE-09 계약 검증 필요. 등록/적용 DbResult 분리, commit 불확실 및 close 실패에서 기존 database.py 차단 유지. 실제 반영과 cleanup 오류 분리. 미해결 REGISTERED 있으면 일반 cleanup 금지. 강제 종료 후 재접속/복원/대사/재시도 경로 미제공. 테스트 전용 fixture disposal은 제품 복구 기능이 아니다.
- `OperationResult.ok`는 APPLIED + 오류 없는 DB 결과를 의미하며 업무 전체 완료가 아니다. `HELD`는 등록/보류, `CONFLICT`는 plan 충돌 등 실행 상태이며 DB의 APPLIED/NOT_APPLIED/UNKNOWN은 각 DbResult로 구분한다.
- `CORE_06B1_EXPECTATIONS.md` 구현 전 기대 결과, 신규 `test_core_operation_store.py` 25개. `core06b1_check.py`는 정확한 source/test/pyproject manifest 검사, 실제 synthetic 적용/중복/no-op/정리 preflight 및 전체 테스트 실행. 이전 버전 검사 스크립트/manifest/wheel은 과거 증거로 유지.

## 실제 검증
- Linux Python 3.13.5: `PYTHONDONTWRITEBYTECODE=1 python scripts/core06b1_check.py` 실행, 318/318 PASS, 실패/오류/skip 0. 기존 293개 + 신규 25개. 27개 기준 파일 SHA-256 확인. preflight 실제 원자적 적용, 기존 결과, no-op, 정리 성공. 기존 실연결 1000회 유지. 로그 `CORE_06B1_CHECK_LINUX.txt`.
- Linux 비관리자(nobody): `runuser -u nobody -- env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src /opt/pyvenv/bin/python -m unittest discover -s tests/unit -p 'test_core_operation_store.py' -v` 신규 25/25 PASS, 실패/오류/skip 0. 로그 `CORE_06B1_NONROOT_TESTS.txt`.
- 실제 SQLite 테이블과 증거를 독립 연결로 읽어 대조. 감사/증거 write 오류, 실제 FK 제약 실패, 잠금, 등록 및 적용 commit 응답 유실, close 오류, 데이터 손상 상황을 합성 시험. 장애 발생 fixture의 정리는 제품 차단 및 실제 상태 검증 후 시험 코드가 명시적으로 수행. 일부 오류는 주입, 실제 프로세스 강제 종료는 아직 미실행.

## 기존 시험 계획 대비
| 계획 | 이번 증거 / 잔여 |
|---|---|
| DB01~06 | 합성 업무 원자성, audit/증거/FK 실패 rollback, no-op, 최신 값 및 실제 저장 상태 확인. 일반 업무/실제 주문 모델 아님. |
| DB07~18,36~41 | 기존 CORE-06A 회귀 유지; 신규 등록 close 실패 및 적용 commit 확인 후 cursor 오류 주입에서 보존. Windows 이번 패치 실행 필요. |
| DB19~24 | durable D 번호, 동일 key/plan, 충돌, 이전 증거, stale version, 실제 두 연결의 잠금 중 미반영 차단. DB22의 재시작 복구 및 DB23 두 독립 실행자의 동일 작업 성공 경쟁은 미검증. |
| DB25~35/M02 | commit 유실에서 보존 및 쓰기 차단, 등록/적용 각각 최초 1회만. 대사/공유 deadline 및 최대 3회 정책 연계/로그 오류 경계는 B2에서 구현. |
| DB42 | 고정 내부 SQL만 제공, 호출자 임의 SQL/경로 인터페이스 없음. 실제 외부 작업 연동 전 계약 재검증 필요. |
| DB43 | raw logical key 계약 유지; DB 제약/파일 경합 및 복구 검증 미완료. |
| DB44 | 기존 293개 포함 전체 318개 Linux PASS. |

## 다음 및 미완료 조건
- 사용자 Windows `python scripts\core06b1_check.py` 실행, 예상 `CORE06B1_WINDOWS_VERIFIED`, 318개, 27개 해시. 이번 신규 코드 Windows 미실행. 전체 PC/Git/설치본 미확인. 이전 실패 루트 재사용/삭제 없음.
- CORE-06B2: 이전 writer 종료 및 identity/세대/최신 증거 확인 조건의 대사, M02 단일 예산(등록/적용/대사 각 최대 3, 공유 deadline 및 local budget), 기존 retry.py/event_log.py 연계, 원자성/대사/경쟁 회귀 및 DB01~44 잔여. 동일 작업을 새 budget으로 자동 재실행 금지. CORE-06 완료로 표시하지 않는다. CORE-07 다중 소유권/경합, CORE-08 백업 및 M04 실제 신규 경로 별도 승인, QA-02 통합 감사 유지. R/D/V 및 DATA 일정 유지. 취소 요구 CAN-01~16은 별도 후속 업무 설계 조건.
- QA-01 PASS는 기존 범위, 이번 B1 독립검증 없음. 중대한 계약 변경 또는 차단 결함 발견 시 기존 절차 적용. 운영 DB/API/CompanyData 접근 없음.


## Windows 추가 검증 — 2026-11-30
사용자 실행 결과 `CORE06B1_WINDOWS_VERIFIED`, Python 3.12.10, 318/318, 22.327초, 27/27 해시 일치. 실제 합성 적용/중복/no-op preflight 및 기존 연결 종료 1000회 회귀 통과 보고. 원문 전사는 `CORE_06B1_WINDOWS_EVIDENCE.txt`. 위 Windows 대기 문구는 과거 기록으로 보존한다. B1 자체 검증 완료, B2 및 CORE-06 전체 미완료. 전체 PC/Git/전체 verbose 로그 미확인. 이번 문서 갱신에서 추가 테스트/코드 변경 없음.
