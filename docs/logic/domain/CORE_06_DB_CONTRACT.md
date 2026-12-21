# CORE-06 — DB 기반 선행 계약 및 상세 설계

기준일: 2026-11-30. 상태: 사용자 격리 개발 승인(최소 독립검토 CONDITIONAL_PASS, M01~M04 반영), CORE-06A 부분 구현. 사용자 확정: SQLite Connection 명시적 종료, 기존 프로그램 이관 금지, 실제 자료 확인 전 외부 데이터 의존 구현 금지. QA-01 PASS는 CORE-00~05 범위에 한정한다. 이 문서는 `docs/qa/CORE_06_PREREQUISITE_CONTRACT_DRAFT.md`를 상세화한다. M01~M04 반영 계약의 사용자 승인 전 코드/DDL 구현 금지.

## 1. 근거와 범위
- QA01_R3_CORE06_GATE.md / QA01_R3_VERDICT.md, 기존 DB_LAYOUT, IDENTIFIER_POLICY, RETRY, LOGGING, NEW_ENGINE_SCOPE, VERIFICATION_DEPENDENCIES 및 현재 패치 소스에 근거한다.
- 감사 manifest에서 제품 Python 모듈 7개와 pyproject.toml SHA-256을 제공 ZIP/패치와 대조하여 8/8 일치 확인. 전체 최신 PC/Git/감사 ZIP 동일성 및 문서 적용 미확인. 재테스트 없음.
- 이번 단계는 독점 임시 테스트 DB의 연결/트랜잭션/작업 등록/원자적 반영 증거/Audit Trail 기반만 개발한다. 외부 호출, 실제 주문 스키마, 실제 ProductsDB 접근, 기존 DB 재사용 및 운영 DB 생성 제외.
- 신규 모듈 제안: `src/logistics_core/database.py`; 단위/통합 테스트 `tests/unit/test_core_database.py`, 실제 Windows 폐기 DB 검증 `scripts/core06_check_database.py`. 한 모듈로 시작; 불필요한 ORM 및 의존성 도입 없음.

## 2. 연결 수명 및 SQLite 설정 제안
- Python 3.12 이상 지원 범위에서 sqlite3.LEGACY_TRANSACTION_CONTROL + isolation_level=None을 명시하고 SQL BEGIN IMMEDIATE/COMMIT/ROLLBACK으로 경계를 관리한다. 설정을 기본값에 맡기지 않는다. Python 3.12/3.13 검증. `with sqlite3.connect(...)`만 사용하여 Connection을 관리하지 않는다.
- 연결 1개를 단일 실행 스레드가 소유, 연결 풀/스레드 공유 금지. 연결을 연 직후부터 try/finally로 관리하며 설정 실패/BEGIN 실패도 닫는다. 쿼리 Cursor를 명시적으로 닫고, 반환값은 materialized data만 허용한다. 커서 종료 실패에도 connection.close 시도. BaseException(KeyboardInterrupt/SystemExit 등)에서도 finally 실행; 예외를 성공으로 변환하지 않는다. 강제 프로세스 종료/전원 차단은 finally 실행 보장 불가, 별도 복구 시험.
- foreign_keys=ON을 각 연결에서 설정/검증. 초기 폐기 DB는 rollback journal(DELETE) 제안. WAL/SHM은 경로 경계 검사 대상으로 포함하되 실제 운영 journal_mode/synchronous 및 동시성 성능은 CORE-07/08에서 결정. SQLite timeout/busy_timeout은 남은 실행 예산을 넘지 않도록 상한 설정; 구체 기본값은 구현 전 검토(초안: 0 또는 매우 짧은 대기, 기존 DB_RETRY가 1/2초 대기 담당). 숨은 무제한 재시도 금지.
- 일반 연결은 mode=rw(없으면 오류), 읽기 전용은 mode=ro, 새 테스트 DB 생성은 전용 초기화 진입점만 허용. URI는 안전하게 생성, 사용자 SQL/URI 직접 연결 금지. 임의 ATTACH, 트랜잭션 제어 SQL, executescript, PRAGMA 변경, 외부 호출, 파일 I/O를 업무 콜백이 수행하지 않는다. 실행기는 제한된 DB 내부 작업 인터페이스를 제공하며 일반 콜백을 보안 샌드박스로 오인하지 않는다.
- Connection 종료 오류는 `cleanup_status`로 분리하고 최초 오류 보존. commit 확인된 상태를 미반영으로 바꾸지 않는다. 미종료/불확실 연결은 재실행 및 해당 DB 정리·교체 차단, 작업 중지 후 진단. 연결을 닫았다는 사실만으로 rollback 확정 금지. close 재시도 정책은 무한 반복 금지; GC 의존 금지.

## 3. 논리 DB operation ID(D03)
- 제안: 업무코드 + D회차 (`NV01-20261130-Q01-D001`). E/REQ/A와 달리 논리 DB 변경을 식별. D 회차는 업무 단위로 증가(최소 3자리), 재실행 및 다음날 복구 시 동일 번호 유지. DB 내부 PK와 별개. 기존 CORE-02 정규 identifier 문법 변경 없이 DB 전용 파서/생성기를 두는 방향; 화면 기본 표시에는 업무코드만 사용.
- 단순 메모리 카운터/매 시도 새 UUID 금지. 임시 DB에서 `work_code + stable_step_key`를 UNIQUE로 등록하고 D 번호를 원자적으로 할당한다. stable_step_key는 재시작 후에도 재현 가능한 논리 작업 참조이며 실행 시도·현재 시각·임의 UUID로 만들지 않는다. 실제 업무에서 step key 및 영속적인 작업 계획의 생성/복구 책임은 CORE-09 및 해당 Workflow에서 결정. 이번에는 내부 합성 키만 사용한다.
- `operation_registry`(명칭 제안): operation_id PK, work_code, stable_step_key, operation_kind, plan_version, plan_sha256, state(REGISTERED/APPLIED), registered_at, applied_at, result_ref/작업 결과의 최소 재현 근거. UNIQUE(work_code, stable_step_key), UNIQUE(work_code, D회차). 등록 자체를 별도 짧은 트랜잭션으로 영속화하고 확인한 뒤 업무 변경 시도. 등록 commit 불확실이면 동일 stable_step_key와 plan을 대사; 임의 새 ID 발급 금지. registry는 초기화 시 생성한 DB 식별자와 결합하여 다른 DB/복원본에서의 잘못된 대사 차단.
- 동일 ID + 동일 적용 내용: 이미 APPLIED면 기존 결과 반환, 업무 변경 없음. REGISTERED면 전용 대사/실행 조건 충족 시 진행. 동일 ID + 다른 내용 또는 같은 stable_step_key의 내용 변경: 충돌/중단, 기존 등록 덮어쓰기 금지. 계획 변경은 기존 작업의 종료/미반영 및 후속 업무 규칙 확인 후 별도 논리 작업으로 관리(업무 알고리즘 단계).
- 내용 식별은 versioned canonical bytes로 계산한 SHA-256, 실제 적용할 동결된 계획과 일치해야 한다. 정렬/자료형/수량/대상/기대 버전/근거/작업 종류를 포함하는 정규화 계약을 구현 전에 테스트로 고정한다. 임의 객체 repr, float의 모호한 정규화, 호출 중 mutable 객체 변경 금지. 전체 업무별 payload 구조는 데이터 검증 전 확정하지 않는다. 이번 테스트는 타입이 제한된 합성 계획만. 비밀/고객정보를 ID/일반 로그에 포함하지 않는다.

## 4. 원자적 작업 반영
1. DB/작업 소유권 및 등록 확인; SQL BEGIN IMMEDIATE. 최신 registry와 대상 상태/버전 확인(이전 읽기 스냅샷을 사용하지 않는다).
2. 이미 APPLIED: 동일 내용/증거 확인 후 변경 없이 기존 결과 반환. ID 충돌/등록 누락/버전 충돌은 중단. 미해결 이전 실행의 writer 생존 여부가 불명확하면 차단.
3. 합성 업무 변경, 실제 변경 전후 Audit Trail, operation_registry APPLIED 및 결과 증거를 동일 트랜잭션에 저장. 변경이 없는 성공도 해당 작업의 결과 증거는 저장하되 허위 변경 이력 금지. 기대 rowcount/제약 검사 실패 시 전체 rollback. commit 이전에 성공 알림 금지.
4. commit → Cursor/Connection 정리 → 기술 로그/업무 표시. 기술 로그 실패, cleanup 실패는 DB 상태와 독립. DB가 반영됐으면 일반 업무 재실행 금지. API/파일 저장/Excel 생성은 트랜잭션 외부. DB rollback은 외부 API 변경을 취소하지 않는다.
- Audit Trail 공통 테이블 제안: audit_id PK, operation_id FK, event_no, 대상 종류/내부 참조, 이전/이후의 필요한 변경 정보, 이유 코드, 관측 근거 참조, UTC 기록시각; UNIQUE(operation_id,event_no). 저장 실패 시 업무 변경 및 APPLIED 증거 rollback. 실제 고객 필드/업무 상태는 검증 후 설계. 기록 수정/삭제 경로 미제공; 운영 보존/권한 정책 별도. 일반 JSONL 로그는 DB 증거가 아니다.

## 5. 결과 계약 및 불확실 대사
- DB 상태: APPLIED(확인된 commit/기반 증거), NOT_APPLIED(확인된 미반영), UNKNOWN(확인 불가). 실행/정리/로그 상태 별도. operation_id, plan digest, 기존/신규 반영 구분, 결과 근거, 최초 오류/rollback/close/최종 중단 사유 및 시도 수 보존. 성공 commit 후 로그 실패는 APPLIED + log failure이며 retry.py의 COMMIT_CHECK_REQUIRED가 반환되더라도 업무 결과를 보존하고 대사만 수행한다.
- DB_RETRY 기존 최대 3회(1,2초 간격), 같은 논리 작업/기존 예산 사용. DB_BUSY 등 일시적 오류와 확실한 미반영 근거가 동시에 있을 때만 replay_safe=True. DB layer가 이 사실을 결정하고 임의 호출자 bool을 신뢰하지 않는다. `in_transaction=False`, 예외 유형, 파일 존재, close 성공만으로 미반영 판단 금지. 오류 분류/예산/취소 기존 retry.py 재사용. 중첩 execute 금지. UNKNOWN은 COMMIT_CHECK_REQUIRED로 반환; 자동 재실행 금지.
- commit 호출 이후 오류/응답 유실: 이전 writer가 종료되고 동일 DB identity·generation(복원 후 세대 계약은 CORE-08)과 안전 경로, 최신 일관성 읽기가 확인된 경우에만 대사. 새로운 연결에서 BEGIN IMMEDIATE로 쓰기 직렬화 후 등록/plan/APPLIED/증거 검사. APPLIED + 일치 증거 → 기존 결과. REGISTERED + 일치 내용 + 반영 증거 없음(원자성 및 무결성 확인) → 미반영 증거; 같은 ID/계획과 남은 재시도 예산으로만 재실행 가능. 등록 자체 불명확 시 stable_step_key 등록부터 별도 대사; 적용 작업에서 등록 누락은 미반영 근거가 아님. 읽기 잠금/오류/불일치/DB 손상/이전 writer 미종료/다른 세대 → UNKNOWN 유지. 대사 연결도 종료. 대사 조회 자체는 업무 변경이 아니나 bounded budget으로 관리, 별도 실행 상한/재시도 중첩 방지.
- 동일 operation의 두 연결 경쟁은 고유 제약과 BEGIN IMMEDIATE 안의 재확인으로 보호. CORE-06에서 두 독립 연결의 경쟁을 시험한다. 다중 프로세스 소유권, cross-thread retry, 복구 후 계획 재생성은 CORE-07/09 게이트. 이전 writer가 살아 있는 경우 단순 timeout만으로 미반영 확정 금지.

## 6. 격리 및 경로 계약(D02/R03)
- 테스트 진입점이 M01 검증 부모 아래 mkdtemp 등으로 새 독점 루트를 생성하고 소유. 무조건 정리하는 TemporaryDirectory/finalizer는 금지(M03). 호출자 임의 path/TEST 문자열/실제 CompanyData를 DB 권한 근거로 사용하지 않는다. 고정 basename의 폐기 DB, 생성 표지 및 DB identity를 내부에서 발급하고 실제 디렉터리 identity를 확인. 임의 기존 파일/폴더 또는 `ProductsDB.db`, `OperationsV3.db`, `LogisticsOperations.db`를 테스트 DB로 받아들이지 않는다. 운영 파일 접근 없이 합성 미끼 경로로 차단 테스트 수행.
- 실제 open/초기화/대사/정리 전 루트와 모든 하위 경로, DB/sidecar(-journal/-wal/-shm) 위치·파일 종류·링크/reparse point·예상치 못한 hardlink·디렉터리 교체 여부를 확인. 새 파일과 기존 열기를 구분; 삭제는 이번 실행이 소유한 파일/루트만, 연결 전부 종료 후. 기존 파일을 지우며 성공 처리하지 않는다. NTFS junction, 이름 변경 및 경로 교체 시험. `paths.py`의 LIVE 연결은 DB를 허용하지 않으며 그대로 유지.
- Python sqlite3의 pathname open + 사전 lstat만으로 악의적 동시 경로 교체를 완전히 막는다고 주장하지 않는다. 신뢰된 임시 부모, 독점 소유 루트, 권한 경계로 위협 범위를 제한하고 안전 경계 증거 부족 시 차단한다. M01의 구체 안전 경계를 적용하고 플랫폼별 증거 부족 시 접근 전 차단한다. 구현 및 경합 검증은 CORE-06/07에서 수행한다. 동일 OS 사용자/관리자에 의한 악의적 교체를 일반 라이브러리가 완전히 차단할 수 없다는 한계 기록. CORE-06은 운영 I/O 금지; R03 파일/로그 전반과 실제 운영 ACL/junction은 CORE-07 및 운영 연결 게이트에서 검증.

## 7. 일정과 의존성
- R01 계약: raw 요청 시도의 논리 키는 계정/업무/E/REQ/A로 고정, 확장자나 redacted 표시는 별도 메타데이터이고 새 요청 ID가 아니다. 동일 요청에서 여러 합법적 산출물 필요 시 명시 역할 구분 및 제약을 먼저 설계한다. R01의 DB 고유성 계약을 CORE-06에서 검토하고 실제 파일 경합 CORE-07, 영속 번호 및 재시작 복구 CORE-09에서 검증. DB 트랜잭션만으로 파일 게시가 원자적이라고 가정하지 않는다. R02 CORE-09, R04 CORE-07 그대로.
- CORE-06 종료: 격리 DB 구현/독립 연결 경쟁/rollback 및 commit 불확실 대사/감사 원자성/Windows 삭제 및 반복 종료 검증. CORE-07 종료 전 경로 교체/스레드 및 프로세스 잠금, CORE-08 종료 전 SQLite 일관 백업 및 신규 백업 경로 합성 실증(M04 별도 승인 후에만 실제 경로 I/O). QA-02는 CORE-06~08 통합 독립검증. CORE-09: 영속 업무 계획/번호/복구 및 감사 연동. 운영 DB 연결 게이트(CORE-09 이후, 최초 실제 DB 생성/업무 Adapter DB 연동 전 반드시 수행): 실제 데이터 의존 V01~V07-B 검증, 초기 운영 스키마/경로 및 권한/sidecar/복원 세대/중복 방지 검증, 별도 사용자 승인, 신규 빈 DB 생성 및 실제 경로 확인. 기존 DB 이관 없음. 자료 부족 시 해당 운영 연동 차단, 독립 기능만 진행. ProductsDB는 V02 및 읽기 전용 계약 검증 전 접근 금지.
- 현 단계 D02/D03은 최소 독립검토 조건부 통과 및 보완안 작성이며 구현/테스트 완료가 아니다. 업무 데이터 필요 없음. 핵심 안전성 계약 최소 독립검토 + 필수 지적 해결 + 사용자 승인 후만 구현. 모든 기존 QA-01 후속 게이트 및 자료 요청 규칙 유지.


## 8. 확정 개발 일정 보충
사용자가 승인한 `DATA_DEVELOPMENT_ROADMAP.md`를 적용한다. 실제 ProductsDB 연결은 DATA-01, 네이버 자료 검증은 DATA-02, 주문·배송 스키마는 DATA-03, 신규 운영 DB 생성은 DATA-04에서 진행한다. CORE-09 이후 QA-03을 거친다. 이 일정의 승인은 상세 DB 계약의 모든 기술 선택을 승인하거나 독립 검토를 대체하지 않는다.

## 9. 검증 절차 조정
`docs/qa/CORE_06_MINIMUM_SAFETY_CONTRACT.md`와 `CORE_06_08_REVIEW_PROCEDURE.md`의 최신 착수 조건을 적용한다. 별도 정식 설계 감사는 최소 독립검토로 대체하고 QA-02에서 통합 감사한다. 상세 설계/시험 요구는 유지한다.

## 10. 최소 독립검토 보완 적용
`docs/qa/CORE_06_MINIMUM_SAFETY_CONTRACT.md`의 M01~M04가 본문보다 구체적인 우선 계약이다. 예산·정리·경로 경계에서 상충하는 일반 표현은 이 보완 계약으로 해석한다. 사용자 승인 후 격리 CORE-06~08 연속 개발. 추가 정식 설계 감사 없음(중대한 변경 등 예외 제외).

## 11. 구현 착수 및 분할
사용자 승인으로 격리 구현 착수. 기존 승인 대기 표현은 과거 이력이며 운영 승인 없음. CORE-06A에서 폐기 DB 경계·자원 종료 및 결과 보존을 먼저 구현. CORE-06B에서 영속 작업 등록·내용 identity·업무 변경/Audit Trail/반영 증거·대사/공유 예산 구현 예정. CORE-06 전체 완료 조건 및 DB01~44는 유지. `ORDER_STATE_CHANGE_REQUIREMENTS.md`는 이후 업무 설계의 필수 요구로 추가하되 현재 DB 계약/업무 테이블 범위 변경 없음.

## 12. CORE-06B1 증분
기존 계약 유지. B1에서 동결 합성 계획과 DB 작업번호·감사·반영 증거를 실제 격리 SQLite로 구현. 등록 및 적용 각 1회만 허용, 재실행 기능 없음. B2에서 M02 공유 예산, 불확실 대사 및 로그 연계를 연결한다. 운영 DDL/재시작 복구/복원 세대는 미확정. `CORE_06B1_RESULT.md` 참조.

## CORE-06B2A 구현 범위
단일-use Commit 대사 및 합성 공유 Budget(60초, 총 3진입, 등록/적용/대사 각 1회)만 구현. 실제 쓰기 재시도 및 로그 연계 B2B 미완료. 승인된 M02 최대 3회 정책은 변경하지 않으며 B2A에서 더 보수적으로 제한한다. 상세 CORE_06B2A_RESULT.md 참조.


## CORE-06B2B 구현 계약 (격리 합성 범위)
`submit_with_retry`는 기존 단일 실행 `submit`/`reconcile`을 유지하고 등록/적용 SQL 및 증거 대사를 재사용한다. 한 자동 사이클에 등록·적용·대사 각각 최대 3진입 및 합계 9진입, 최초 진입 전 60초 monotonic deadline(합성용), network 0. 각 쓰기 단계의 대기는 기존 DB_RETRY와 공유하는 1·2초; 대사 후에도 단계 번호와 전체 예산을 유지한다. DB 진입 전 취소/예산 확인; 대기 중 취소 지원. 실행 중인 SQL 강제 중단은 제공하지 않는다. SQLite BUSY/LOCKED 숫자 코드와 DB 계층의 명시적 미반영 근거가 동시 충족되고 종료/경계 정상일 때만 쓰기 재시도. COMMIT UNKNOWN은 기존 단일-use 증거 대사를 통해 판단하고, 등록이 확인되면 동일 ID의 첫 적용만 진행; 적용 미반영 확인 및 일시적 오류 시 같은 ID/계획으로 남은 횟수만 재실행. 대사 잠금/오류/등록 누락은 보수적 보류(같은 불확실성에 대한 관측 재시도 없음). 같은 owner의 재호출은 기존 결과를 반환하고 새 쓰기·로그를 수행하지 않는다. 기존 결과 반환은 새 DB 관측이 아니며 현재 증거의 명시적 재검증은 inspect가 담당한다. DB 상태와 시도 이력/중단 사유/log_error를 분리. DB 전용 JSONL 요약 및 한국어 view, audit trail과 구분. 별도 신뢰된 합성 TEST 로그 경로의 기존 EventLog에만 연계하며 실제 운영 로그 경로는 미연동. 로그는 DB 트랜잭션 종료 후 단일 시도, 실패해도 DB 재실행/자동 로그 재전송 없음. 프로세스 재시작 후 attach/영속 예산, 동시 실행자, 운영 전환은 여전히 후속 게이트. 상세 CORE_06B2B_RESULT.md 참조.


## QA-02 F01/F02 관리형 실행 결과 보완 (개발 측 수정·독립 재검증 대기)
`submit_with_retry`는 REGISTER/APPLY/OBSERVE 각 호출에서 확인된 결과를 보존하고, `cancel_event.is_set()`의 일반 예외는 `CANCEL_DEPENDENCY_ERROR`로 반환한다. 정상 Python BaseException 전파 시 해당 DB 호출의 새 `last_result` 및 확인된 등록 ID/반영 증거/시도 이력을 보존하고 재전파한다. 새 DB 진입이 없으면 이전 `last_result`를 현재 시도로 기록하지 않는다. 확인되지 않은 등록 ID는 추정하지 않는다. 새 COMMIT 불확실성의 observation/reconciled는 즉시 초기화하며 과거 이력은 attempts에 보존한다. 대사 SQL 완료와 대사 승인 완료를 구분하고, 확인되지 않은 상태/연결 종료 오류는 기존 보류 및 정리 차단을 유지한다. fatal 전파 후 재호출은 캐시 조회만 가능하고 자동 로그 재시도/새 예산/새 쓰기/새 대사 권한 없음. 기존 단발 submit/reconcile의 인터럽트 보존 보장은 확대하지 않는다. CORE-09에서 관리형 단일 진입점 및 영속 복구 설계/검증 유지. 프로세스 강제 종료·임의 명령어 경계의 비동기 인터럽트 내구성까지 검증한 것은 아니다.
