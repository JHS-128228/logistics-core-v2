# 05-B-4B Session·Run 상태 전이 및 실행 관리 (검토안)

- 기준일: 2026-11-29. 신규 OB 공통 엔진. 사용자 검토 전 기술 설계안, DDL 미확정.
- 직접 확인: DEVELOPMENT_INSTRUCTIONS.md, DEVELOPMENT_ENVIRONMENT.md, NAVER_IDENTIFIER_POLICY_UPDATE.zip의 IDENTIFIER_POLICY/DB_SESSION_RUN_CORE/DB_CHANNEL_ACCOUNT_MAPPING/PROJECT_STATUS, NAVER_DESIGN_05B4A_SAFE_CORE.zip의 VERIFICATION_DEPENDENCIES, NAVER_DESIGN_02_03.zip의 ERROR_HANDLING/RETRY, COUPANG_V3_LOGIC_REFERENCE.md §1.1~2.4, §6~7. 기존 쿠팡의 업무 계약 참고, 구현 복사 없음.
- 범위: 데이터 독립 내부 관리 계약. 실제 외부 주문의 귀속, 동결 대상, 완료/이월 증거, 배송 키, 송장 API, 실제 DB DDL 및 운영 경로 적용은 검증 의존성에 따라 보류한다.

## 1. 상태 축

| 대상 | 상태 후보 | 책임 |
|---|---|---|
| work_sessions | OPEN, CLOSED | 계정별 업무일의 개시·종료 |
| close_runs | IN_PROGRESS, COMPLETED, ROLLED_OVER | 실제 동결된 마감 대상의 처리 |
| work_executions | READY, RUNNING, SUCCEEDED, PARTIAL, FAILED, INTERRUPTED, BLOCKED | 논리 업무의 현재 실행 결과 |
| execution_attempts | READY, RUNNING, SUCCEEDED, PARTIAL, FAILED, INTERRUPTED, BLOCKED | 개별 재개 시도 결과 및 이력 |

실행 실패는 Session/Run의 종료가 아니다. 기존 Session/Run을 유지하고 미해결 정보를 기록한다. Session 종료 사유 후보 NORMAL/ZERO_WORK/ROLLOVER/RECONCILED는 별도 컬럼이며 혼합 사유의 상세 근거는 감사 기록으로 보존한다. ROLLED_OVER는 검증된 이월이 확정된 경우만 허용하며 모든 대상의 업무 귀속이 해소되어야 한다. 단순 실패나 오류를 이월로 종결하지 않는다. 외부 출고 관측과 실제 물리 인계는 별개다.

## 2. 관리 구조 후보

| 테이블 | 최소 관리 정보 |
|---|---|
| business_days | business_day_id, work_date(KST, UNIQUE), created_at |
| work_sessions | session_id, seller_account_id, business_day_id, session_code, status, initial_applied_at, opened_at, closed_at, close_reason |
| close_runs | run_id, session_id, run_no, run_kind, status, created_at, completed_at, end_reason, freeze evidence reference |
| work_executions | execution_id, seller_account_id, business_day_id, nullable session_id, nullable run_id, operation_kind, operation_code, current_result, created_at, updated_at |
| execution_attempts | attempt_id, execution_id, attempt_no, started_at, ended_at, result, last_durable_step, error_code, recovery_reference |

초기 조회가 실패하거나 0건 마감이면 실행 기록은 존재해도 Session 또는 Run이 없을 수 있다. 업무일/계정은 실행 기록에 독립 참조. Run은 동결 근거와 대상이 함께 확정된 시점에만 생성. FK는 동일 계정/업무일 소속을 검증한다. 번호는 IDENTIFIER_POLICY에 따르며 Q/P/F 회차는 내부 run_no와 분리. 재개는 동일 execution_id와 operation_code, 새 E 시도 번호를 사용한다. HTTP 요청 재시도 A와 업무 재개 E는 별개. 실제 API 페이지 호출은 새 Q가 아니다. 번호는 트랜잭션에서 할당하고 실패번호를 재사용하지 않는다. 0건 마감은 P/F 실행번호만 남긴다. F01 재개는 F01; 재개와 별도 신규 최종마감 허용 여부는 후속 설계. 실패한 신규 Q와 재개 Q의 구별 기준은 재개 계약으로 확정한다.

## 3. 업무 상태 전이

| 작업 | 조건 및 결과 |
|---|---|
| Day Start | 계정/업무일 확인, 동일일 정상 OPEN이면 중복 시작 금지. 최초 수집 및 DB 반영 근거와 초기 상태를 원자적으로 확정한 후 OPEN. 실패 시 실행 이력만 남기고 시작 성공 표기 금지. |
| Sync | OPEN 및 최초 정상 반영 필요. 선택적 실행. 정상 데이터와 보류 대상 처리 결과 기록. Run 동결 범위를 변경하지 않음. |
| 부분마감 | OPEN 및 최초 정상 반영, 다른 활성 Run 없음. 최신 조회/판단 후 동결 근거가 확정되면 IN_PROGRESS 생성. 대상 0이면 실행 결과만. 완료 근거가 확보되면 COMPLETED, Session OPEN 유지. |
| 최종마감 | 부분과 동일 공통 흐름, 미해결 업무가 없다는 검증된 증거까지 확보 시 CLOSED. 0건이면 검증된 종료 증거만 기록, 빈 Run/변경 요청 금지. |
| 중단/실패 | 기존 Run 유지; 복구 가능 오류 자동 재시도 후 미해결 시 통지. 다음 실행은 마지막 영속화 단계와 실제 반영 여부 확인 후 동일 논리 업무 재개. |
| 다음 Day Start | 이전 OPEN 확인 및 자동 대사/이월 계획. 미해결 귀속이 안전하게 처리되고 이전 종료/오늘 시작 근거가 성립할 때 한 트랜잭션에서 확정. 미확인 상태에서 강제 종료/이월/새 활성 Session 생성 금지. 다른 계정 독립 처리. |

동일일 CLOSED 후 재개/추가 주문 처리 정책은 08에서 결정. 초기 구현에서는 자동 재개 금지 방향(제안). 기존 정상 Day Start 최초 조회로 마감의 최초 조회 조건 충족; 별도 Sync 강제 없음(사용자 검토 기준). 완료 근거는 외부 검증 결과를 입력받는 계약으로만 정의하며 실제 판정 알고리즘은 임시 설계 유지.

## 4. 동시 실행 및 잠금 (제안)

- 계정당 상태를 변경하는 업무 실행 최대 1개. 중복 버튼/프로세스 요청은 새 업무 번호 및 API 호출 생성 없이 기존 실행 상태 안내. 계정 A의 정상 진행은 B의 조회·마감을 강제하지 않는다.
- 다른 계정은 독립 실행 가능하게 설계하되 SQLite 쓰기는 짧은 트랜잭션으로 직렬화한다. 전체 업무 동안 공통 DB 쓰기 잠금을 보유하지 않는다. API 조회/파일 I/O는 쓰기 트랜잭션 밖. 적용 전 해당 계정 DB 상태/버전 재검증.
- 실제 프로세스 간 계정 잠금의 구현/소유권 확인 및 DB 고유 제약은 후속 검토. 기존 RUNNING 행 또는 오래된 heartbeat만으로 실행 중/종료를 확정하지 않는다. 실행 소유권이 해제되었음이 확인된 후에만 INTERRUPTED 처리 및 재개. 프로세스 살아있으면 중복 복구 금지. 공유 DB 장애는 관련 전체 업무 중단.
- Run IN_PROGRESS인 동안에도 실제 실행이 종료되어 있을 수 있다(한진 결과 대기 등). 다른 신규 마감 금지. 추가조회 병행 허용 범위는 08에서 확정. 보수적 기본안: 실행 중 같은 계정 상태 변경 작업은 중복 실행하지 않고, 대기 중 Run에 대한 추가조회는 동결 불변성을 보장할 때만 허용. 현황/체크리스트 읽기 및 동일 자료 출력은 별도 API 조회를 요구하지 않는다.

## 5. 재개 및 완료 계약

1. 실행 소유권 확인 → 기존 업무번호 및 영속 기록 확인 → 실제 DB commit 및 파일 저장 성공 여부 확인.
2. 마지막 완료 단계와 다음 미완료 단계 결정. 원본 파일이 존재하더라도 반영 완료를 자동 추정하지 않는다. 성공한 API 수집의 재사용은 근거/조회 범위/신선도 유효성 확인 후 허용한다. 유효하지 않은 커서는 복구 정책 대상.
3. 외부 변경 intent가 존재하거나 전송 여부 불확실 시 GET 등 읽기 전용 검증만 수행. NO_REPLAY 유지. 아직 전송하지 않은 새 대상의 허용 조건은 05-B-6/08/09 검토 대상.
4. 정상 범위 처리 및 미해결 통지. 미해결 업무가 남으면 전체 성공/Session 종료 금지. 조회 성공, 동결 성공, Excel 생성 성공, API 등록 성공은 서로 다른 완료 증거.

## 6. 합성 테스트 기대 결과 (미실행)

| 사례 | 기대값 |
|---|---|
| 동일 계정 두 프로세스 Day Start | Session 최대 1개, 중복 호출 금지(모의 API) |
| 최초 조회 실패 후 재개 | 동일 Q01, E02, 첫 실패 이력 유지; 성공 전 정상 OPEN 표시 없음 |
| 부분마감 출력 실패 | P01 및 Run 유지, 동일 자료 출력 재시도 |
| 송장 결과 대기 | Run IN_PROGRESS, 실행은 종료 가능; 신규 Run 차단 |
| 발주확인 전송 후 중단 | 기존 intent 확인, 자동 재전송 0 |
| A 실패, B 성공 | B 정상 결과 유지, 통합 성공 아님 |
| 최종마감 0건 + 검증 근거 충족 | F01 이력, 빈 Run 0, Session CLOSED |
| 최종마감 미해결 | CLOSED 금지 |
| 전날 미해결 대사 실패 | 강제 이월/종료 및 중복 활성 Session 0 |
| 활성 프로세스의 실행 기록 | 중단으로 오판하거나 강제 재개 금지 |
| 이전 업무 재개 | 기존 업무일 코드, 새 시도 기록 |

실제 DB·API 및 외부 상태 전이는 검증하지 않음. 독립검증 전 구현 없음. 사용자 승인 및 V01~V07 해소에 따라 임시 설계 수정. 실제 운영 경로의 output/outputs 등 차이는 기존 환경 문서 정합화 필요.
