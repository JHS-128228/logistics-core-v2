# 05-B-4A 업무일·Session·Run 내부 관리 계약 (검토안)

기준일: 2026-11-29. 05-B-4 중 외부 API 필드와 무관한 부분만 선행 설계한다. 참조: DB_LAYOUT.md, DB_CHANNEL_ACCOUNT_MAPPING.md, ERROR_HANDLING.md, RETRY.md, GLOSSARY.md, VERIFICATION_DEPENDENCIES.md, COUPANG_V3_LOGIC_REFERENCE.md §1.1~2.4, §6.1, §10.2. 기존 구현/DDL 복사 없음. 업무 규칙은 기존 인계 문서 및 사용자 합의 참고. 아래 세부 테이블/상태는 제안이며 코드 및 DDL 미확정.

## 1. 내부 관리 단위
| 테이블 후보 | 역할 및 최소 컬럼 후보 |
|---|---|
| business_days | business_day_id PK, work_date(KST 업무일, UNIQUE), created_at |
| work_sessions | session_id PK, business_day_id FK, seller_account_id FK, status, opened_at, initial_applied_at(최초 정상 반영 근거), closed_at, close_reason |
| close_runs | run_id PK, session_id FK, run_no, run_kind(PARTIAL/FINAL), status, created_at, completed_at, end_reason |

업무일은 공통 달력 식별자이며 모든 계정의 조회/마감을 강제하는 잠금 또는 종료 조건이 아니다. 계정별 Session, Session별 Run. UNIQUE(seller_account_id,business_day_id), UNIQUE(session_id,run_no) 후보. 계정당 활성 Session 최대 1개, Session당 활성 Run 최대 1개를 권장. 활성 범위 및 제약은 05-B-8에서 전체 DDL과 정합화. 공통 업무일에 별도의 회사 전체 완료 상태가 필요한지 후속 결정. 상위/하위 관계에서 다른 계정 귀속을 연결하지 않는다. 계정/날짜/회차는 생성 후 불변. API ID는 이 세 테이블의 키가 아니다.

## 2. 수명주기 및 업무 흐름
- Day Start: 기존 동일 업무일 Session 및 이전 활성 Session 확인. 최초 주문 수집/반영 및 초기 증거 확보. 최초 조회 실패를 정상 시작으로 표기하지 않는다. 동일일 중복 실행은 기존 작업을 이어갈지 확인하고 중복 Session 생성 금지. 새 Session 활성화 시점과 실패 실행 이력은 05-C/05-B-7에서 확정.
- Sync: 최초 정상 반영 후 선택적으로 반복. 성공한 계정만 정상 반영. 다른 계정 API 호출 금지. 진행 중 부분마감과 Sync의 병행 허용 범위는 후속 설계; 동결 범위를 변경하지 않는다.
- Partial: 선택적 마감. 최신 관측 결과로 확정할 대상이 있으면 Run 생성 후보, 동결 성공 후에만 변경 작업 진행. 완료 후 Session OPEN 유지. 대상 0건이면 빈 출고 Run을 생성하지 않는 방향.
- Final: 잔여 출고 대상 처리 후 Session 종료. 잔여 0건이라도 조회/대사/미해결 확인이 성공한 경우에만 무출고 종료 증거 기록. 빈 출고 Run이나 API 변경 요청을 만들지 않는다. 미해결 출고 대상/변경 요청/활성 Run이 있으면 Session 완료 금지. 동일일 종료 후 재개 규칙은 후속 업무 설계에서 확정.
- 다음 Day Start: 전날 OPEN이면 해당 계정에 대해 자동 대사 및 이월/종료 시도. 신규 세션의 생성 및 이전 세션 종료는 모순 없는 계획이 확정될 때 일관되게 반영. 미해결은 완료/이월로 임의 확정하지 않는다. 실제 주문 이월 테이블·상태 조건은 05-B-4B/06 검증 의존.
- Day Start의 정상 초기조회로 최초 조회 요구를 충족; 별도 Sync 1회를 마감 필수 조건으로 강제하지 않는다(인계 문서 §1.1, §6.1). 신규 엔진의 이 조건은 사용자 검토 대상.

## 3. 상태 후보
Session: OPEN → CLOSED. 시작/조회 실패는 실행 기록의 결과와 구분하며 CLOSED로 처리하지 않는다. Run: IN_PROGRESS → COMPLETED 또는 근거가 있는 종료(예: 이월/대사에 따른 종료; 최종 enum 후속). 오류/보류는 성공 종결과 분리. 중단 시 동일 Run 및 기록된 범위에서 재개, 새 Run으로 동일 범위 재실행 금지. 실제 외부 변경 성공이나 물품 인계를 내부 상태 이름만으로 추정하지 않는다.

## 4. 독립 실행 및 완료 계약
계정 A와 B의 조회/마감/종료는 서로 독립. 채널/전체 실행은 선택한 계정 업무들의 조합이며 각각의 결과를 보존한다. 공통 DB 자체 장애는 해당 공통 작업 중단. 사용자에게 전체 성공/부분 성공/실패와 미해결 대상 통지. 마감 완료 판단에는 외부 증거가 검증된 결과를 명시적으로 입력받도록 설계한다. 미확인 값을 완료로 취급하는 기본값 금지. 동결 범위, 주문 귀속·이월·박스/송장 검증, 변경 의도, 실행 기록의 최종 FK와 원자적 반영은 05-B-4B/5/6/7/8 및 05-C/06/08에서 확정한다. 계정 단위 독립성과 실제 동시 쓰기 허용은 별개이며 잠금·경합 정책 후속 검증.

## 5. 구현 전 합성 테스트 기대값 (미실행)
| 사례 | 기대값 |
|---|---|
| 두 계정, 같은 업무일 | 공통 업무일 1개, 계정별 Session 2개 |
| A의 Day Start 반복 | 동일일 중복 Session 0개 |
| A 최초 조회 실패 | 최초 정상 반영/시작 성공 표시 금지 |
| A의 Sync/Partial 실행 | B API 호출 0, B Session/Run 변경 0 |
| A 부분마감 2회 완료 | A Session OPEN 유지, Run 번호 독립 |
| A Run 처리 도중 중단 후 재개 | 동일 Run 사용, 중복 외부 변경 없음(모의 작업 기준) |
| A 최종마감 대상 0, 완료 근거 충족 | Session 종료; 빈 출고 Run/변경 요청 0 |
| A 최종마감 미해결 대상 존재 | Session 종료 금지; B는 독립 처리 |
| 이전 A Session OPEN, 이월 근거 미확인 | 허위 종료/이월/중복 활성 Session 금지 |
| 동시 Session/Run 생성 | 제약/트랜잭션으로 중복 방지 |

테스트는 외부 주문 필드 대신 명시적인 합성 내부 판단 결과를 입력한다. 실제 주문의 이월/출고가 검증된 것으로 해석하지 않는다. 독립 검토 후 격리 환경에서 내부 계약 구현과 테스트. 운영 DB 생성/수정, API 호출 없음.

## 6. 사람이 읽기 쉬운 업무 식별자 (사용자 합의)

`../policy/IDENTIFIER_POLICY.md`를 따른다. 내부 정수 PK와 별도의 고정 판매 계정 코드·Session 코드·Q/P/F 표시 회차를 사용한다. 예: CP01-20261129, CP01-20261129-Q02, CP01-20261129-P01, CP01-20261129-F01. 재시도·복구는 동일 논리 업무 코드를 유지한다. 내부 run_no와 종류별 표시 회차는 구분한다. 실제 번호 할당 및 실행 이력 관계는 후속 설계에서 확정하며, 빈 출고 Run 생성 금지 등 기존 규칙을 변경하지 않는다.
