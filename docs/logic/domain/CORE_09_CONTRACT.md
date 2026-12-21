# CORE-09 — Session·Run 및 영속 실행 관리 상세 계약
2026-11-30 | 사용자 QA-02 종결/CORE-09 진행 승인 | 구현 전 기술 설계안. 기존 업무 규칙 유지. 추가 정식 사전 감사 없음(QA02_R1_VERDICT); 중대한 안전성 변경은 예외 검토. 구현·테스트·PC 반영 미완료.

## 1. 목적과 범위
기존 DB_SESSION_RUN_CORE / DB_SESSION_RUN_EXECUTION, IDENTIFIER_POLICY, ORDER_STATE_CHANGE_REQUIREMENTS, CORE_06_DB_CONTRACT, CORE_07_CONTRACT, CORE_08_CONTRACT, DEVELOPMENT_POLICY 및 QA02_R1_FINDINGS를 적용한다. 운영 자료 없이 내부 상태/번호/복구 및 모의 판단 근거만 구현. 외부 주문 키·수량·취소/출고·이월 판정·API·실제 운영 DB 및 경로 연결은 DATA/Adapter 게이트 전 금지. 기존 프로그램 이관 없음. 업무 편의 및 정상 상태 변화 우선; 새 범용 프레임워크 없음.

## 2. 업무 규칙 및 경계
- 계정·KST 업무일당 Session 최대 1개, 계정당 OPEN 최대 1개. 최초 조회 Q01의 정상 DB 반영 근거 전 OPEN 생성/표시 금지. 초기 실패는 업무일/계정에 속한 실행만 남기며 동일 Q01을 이어간다. 0건 정상 조회도 초기 근거가 될 수 있다. 정상 Day Start가 선행 조회 조건 충족; 별도 Sync 강제 없음.
- Sync는 선택, 횟수 제한 없음. 부분마감도 선택. 같은 계정의 실제 실행은 동시에 하나만 수행. Run이 외부 결과 대기 중이면 실행이 끝나도 Run은 IN_PROGRESS일 수 있다. 새 마감은 차단. 추가조회는 실행 잠금이 풀렸고 기존 동결 근거·대상·출력·미해결 외부 요청을 변경하지 않는 범위에서만 허용; 실제 업무 연계는 DATA/Adapter에서 검증. 읽기/기존 자료 출력은 별도 API를 강제하지 않는다. 타 계정 독립 유지.
- P/F의 새 논리 실행에는 각 종류별 번호 할당. 최신 검증 결과에 따라 0건이면 실행 결과만 기록, 빈 Run 금지. P 완료 후 OPEN 유지. F는 최초 조회 및 최신 확인 근거, 모든 Run·미해결 상태 해소 확인 시만 CLOSED. F 대상 0건도 동일 조건; 이미 생성된 Run의 전부 취소는 이력 보존, 근거가 확정되면 종결 가능(실제 조건 DATA/CAN). 새 Run으로 불확실한 기존 Run을 우회하지 않는다.
- 다음 Day Start: 이전 OPEN을 먼저 대사. 기존 관측/이월 판정이 확정된 입력과 오늘 정상 초기 반영 증거가 함께 있으면 이전 Run/Session 종결 및 신규 OPEN을 원자적으로 반영. 대사 실패/미확인은 이전 OPEN 보존 및 오늘 정상 시작 표시 금지; 자동 강제 종료 없음. 같은 수집 결과를 재사용할 수 있는지는 조회 범위/신선도 검증 이후 결정; 불필요한 중복 조회 금지. 타 계정은 영향 없음.
- 동일일 CLOSED 후 자동 재개는 기존 문서의 보수적 제안대로 제공하지 않음. 실제 동일일 추가 주문 처리 정책은 업무 설계에서 확정. 내부 단계에서 안전한 동작이 확정되지 않은 경우 차단하고 이유를 반환하며 임의 주문 판단/사용자 승인 절차를 만들지 않는다.

## 3. 최소 내부 스키마 제안(격리 DB 전용)
| 테이블 | 핵심 키 및 제약 |
|---|---|
| business_days / seller_accounts | KST date unique, immutable account_code unique, 내부 PK; 합성 등록만 |
| work_sessions | account/date unique, session_code unique, partial unique OPEN/account; initial evidence 필수; 상태 OPEN/CLOSED와 종료 근거 분리 |
| work_executions | account/day/kind/sequence unique, work_code unique, nullable session/run 연결(초기 실패/0건), 결과 및 미해결 참조 |
| execution_attempts | work_id/E_no unique, execution_code unique, 시작/종료/단계/오류/증거; 한 작업 활성 시도 최대 1 |
| close_runs | session/run_no unique, work_id unique, partial unique IN_PROGRESS/session, 최초 동결 근거 불변, 종료 근거 |
| run_scope_revisions | run_id/revision unique; 최초/최신 유효 범위와 변경 이유·근거; 합성 opaque ref만, 실제 주문/배송 FK·수량 없음 |
| request_attempts | execution/REQ/A unique; 요청 논리 키·시도번호·저장 상태·예상 해시/길이·실제 ref; 원본 내용은 DB에 중복 저장 금지 |
| log_event_refs | execution/event_key unique; 이벤트 identity·payload digest·실제 JSONL seq/상태, DB는 로그 본문 복제하지 않음 |
| operation_registry / audit_trail / db_identity | 기존 구조 유지하되 내부 업무 전이 지원에 필요한 최소 스키마 확장; operation ID 및 감사 증거 보존 |
FK/소속 조건: 계정과 업무일/Session/Run 관계를 SQL 제약 및 트랜잭션에서 검증; 다른 계정 연결 불가. 테이블/컬럼명은 기술 제안이며 실제 운영 DDL 아님. 별도의 범용 이벤트 소싱 엔진/ORM/전체 주문 데이터 저장 구조는 추가하지 않는다. 참조 무결성, version compare 및 짧은 BEGIN IMMEDIATE. API/파일 I/O는 쓰기 txn 밖. 핵심 상태 변경·Audit Trail·반영 증거 한 txn. 내부 번호 발급 및 실행 intent도 실제 커밋 확인 후 반환. 자체 번호 발급을 다시 DB 작업번호로 무한 추적하는 구조는 금지: 기존 registry 등록과 같은 기술적 영속 intent/번호 할당 트랜잭션으로 분리하고 그 반영 근거를 확인한다.

## 4. 번호와 상태
- 기존 identifiers.py 정규 함수 재사용. Q01/P01/F01 종류별 독립, E01/E02 실제 재개, REQ001 논리 요청, A01/A02 해당 요청 실제 시도. D001 논리 DB 작업번호는 E와 독립, work_code+고정 step_key unique. 전체 마감 run_no는 실제 Run에만 부여. 실패 및 불확실한 이미 발급 번호 재사용 금지. 번호의 할당과 상태를 한 txn에서 확정하고, commit 응답 유실 시 같은 요청 키 조회로 대사; 신규 번호로 우회하지 않는다. 명시적 새 업무 의도와 재개를 구분. 외부 API 요청 키는 실제 필드 의미 검증 후 매핑.
- Session OPEN/CLOSED, Run IN_PROGRESS/COMPLETED/ROLLED_OVER(근거 있는 경우). 실행 READY/RUNNING/SUCCEEDED/PARTIAL/FAILED/INTERRUPTED/BLOCKED. 실행 실패는 Run/Session 종료 아님. 내부 상태를 외부 출고/물리 인계로 해석하지 않음. ROLLED_OVER는 모든 귀속의 확정 계획 근거 필요. 정상 Python 인터럽트와 OS 강제종료 구분. 실행 결과와 DB APPLIED/NOT_APPLIED/UNKNOWN, cleanup, log_error, 과거 증거 별도 유지; 복합 ok만으로 업무 성공 판정 금지.
- 동결 원본 불변. 최신 범위 revision은 직전 revision 검증 및 근거와 함께 원자 변경. 초기에는 합성 target ref의 eligible/held/excluded 판정 입력만 처리; 신규 주문 임의 편입·실제 부분 취소 수량 판정 없음. 이전 외부 성공 증거/출력 이력 유지. 상태 변경이 실제 출고 여부를 추론하지 않음.

## 5. 관리형 실행기 및 재시작(J08~10, T01/T02/T05/D03/R04)
현 소스 OperationStore는 SyntheticPlan 고정 SQL, __init__에서 새 DisposableDatabase 생성, process-local _cycles/_managed_results/_pending, generation=1 검사, _check의 integrity hold; submit_with_retry와 별도 submit/reconcile이 존재한다. 그대로 일반 workflow에 연결할 수 없다.
- 업무 공개 진입점은 관리형 실행 경로 하나. 기존 합성 단발 API는 기존 시험 호환용으로 남겨도 업무 코드에서는 호출 금지. 내부 대사 로직 재사용. 고정된 업무 전이 종류의 내부 검증/SQL/증거 처리만 추가; 외부 임의 SQL 콜백이나 범용 플러그인 불필요. 기존 427개 시험 유지. 관리형 전이의 audit/registry는 backup 적합성 검증에도 포함.
- 기존 AccountGate를 재사용하되 독립 프로세스가 동일 격리 scope에 attach할 수 있는 검증된 전달/소유 모델이 필요. 임의 DB 파일 경로를 열지 않는다. 기존 소유 경계, root identity/marker, ACL·link, DB identity/generation/schema를 검증하고 신뢰된 격리 scope의 동일 고정 DB/잠금에만 연결. scope owner가 종료 후 새 owner 인수하는 테스트는 동일 계정의 OS 잠금 및 workspace 독점 소유 확인 후 수행. 권한/identity/소유권 불명확하면 연결 전 중단. 운영 attach 및 restore 활성화 금지. DB/파일 연결 종료 명시, 미종료/UNKNOWN이면 자동 삭제·교체 차단(M01/M03). 프로세스 종료 자체는 작업 미반영 증거가 아니다.
- 자동 실행 사이클의 phase 번호와 예산 예약을 I/O 진입 전에 영속 기록한다. 기존 합성 최대 REGISTER/APPLY/OBSERVE 각 3, 합계 9, 공유 60초 한도 유지. 동일 자동 사이클의 재호출/대사/재시작에서 횟수/기한 초기화 금지(M02); 예약 후 실행 여부 불명확해도 사용한 것으로 보수적 계산. monotonic 시계의 재시작 연속성을 가정하지 않는다. 신뢰할 수 없는 남은 기한/예산에서는 자동 쓰기 보류, 명시적 읽기 전용 대사만 별도 추적(쓰기 재시도 권한 부여 아님). 실패번호 재사용 금지. 추가 업무 재개(E)로 미해결 D/외부 intent를 우회하지 않는다. SQL 강제중단 기능 없음.
- APPLIED historical result는 해당 operation ID, plan digest 및 원래 audit/result 검증 후 반환, 이후 상태 변화/다른 작업 UNKNOWN으로 새 쓰기가 막혀도 이전 증거 열람은 구분한다. 열람 허용은 안전한 read-only 경계 확인 필요, 연결 불가면 저장된 결과의 과거 관측임을 명시; 현재 값과 과거 변경 후 값을 동일해야 한다고 가정 금지. 캐시 조회로 현재 DB 무결성 확정 금지. J08~J10 신규 업무 경로에서 검증.
- REGISTERED 확정 미반영 작업은 현재 writer 종료, DB 식별·등록 계획·증거·업무 상태의 긍정적 검증 및 외부 미해결 없음이 성립할 때만 종료(예: ABANDONED, 기존 ID/사유/근거 보존). 단순 예외/레코드 부재/UNKNOWN은 미반영 근거 아님. 새 계획은 새 step_key 및 새 D, 이전 계획 덮어쓰기 금지. 과거 APPLIED의 재실행 금지. 예산 소진 이후 자동 쓰기 금지. 명시적 업무 재개라도 검증 근거 없이 외부 변경 재전송 금지. 실제 API의 GET 대사 및 쓰기 intent 연계는 Adapter 단계.

## 6. 원본·로그 영속성(R01/R02)
기존 raw_store.save_response의 stem별 claim과 EventLog의 JSONL 단일 writer를 유지. 번호/논리 event_key의 영속 등록 및 증거 대사만 보강. 동일 logical request/attempt의 suffix 차이는 새 식별자 아님. 저장 전 예정 해시·길이·disposition, 성공 후 실제 ref/해시를 기록; 파일 I/O와 DB가 원자적이지 않음을 명시. 저장 후 DB 결과 기록 전 종료 시 동일 승인 경로 내 정확한 파일 및 identity/hash/길이/유일성 검증; 확인된 파일은 재사용, 복수/누락/claim만 존재/권한 불명확은 보류하고 자동 삭제/덮어쓰기/새 API 요청 금지. 게시 확정 미발생과 writer 종료·소유권 증거가 있는 경우만 자기 claim 정리 허용. R03은 현재 격리 경계 유지, 실제 저장 경로 연동 전 해결 또는 동등 경계 검증.
로그 event_key는 동일 논리 사건에 안정적으로 할당(단순 event_code 전체 중복 제거 금지). 같은 키/같은 payload이면 기존 행 재사용, 다른 payload 충돌. append ACK 유실 시 같은 키의 완전한 행/seq/digest를 검증하고 기존 기록 확정; 잘린 행/복수/불확실이면 추가 append 중단. JSONL과 DB 등록 사이 crash gap 시험. Work Log는 동일 JSONL 기반. Audit Trail은 DB 변경과 같은 txn, 기술 로그 실패로 DB/APPLIED를 다시 실행하지 않는다. DB에는 로그 본문을 반복 저장하지 않음.

## 7. 백업 및 통합 완료 게이트
현재 backup._snapshot/_validate_recovery는 synthetic_item/registry/audit만 검사하며 모든 registry APPLIED를 요구. 새 Session/Run/실행/번호/참조/정상 미반영 종결 상태가 digest 및 최소 복구 적합성 검증에 포함되지 않으면 CORE-09 완료 금지. 미해결 작업/UNKNOWN/경계 불명확이면 기존 보수적 복구 적합성 정책 유지; 정상 OPEN 자체를 손상으로 오인하지 않음. 복원 후보는 활성화하지 않으며 외부 상태 복구 아님. 로그/raw 파일 자체는 DB 백업에 포함되지 않으므로 복구 시 참조 대사 필수. 운영 DB/CompanyData/API 변경 금지.

## 8. 구현과 인계
개발 단위는 CORE-09 하나의 완료 게이트. 내부 코딩 순서는 영속 업무 및 연결 → 관리형 복구/번호/원본·로그 → 통합/백업·회귀 검증. 세분화된 별도 감사/승인 요구 없음; 차단 결함/자료 부족 또는 실제 중대한 안전 계약 변경만 보고. 모든 기존 427개 시험 유지; 신규 시험은 CORE_09_TEST_PLAN.md. Windows 실제 프로세스 종료/재접속 및 1000회 연결 종료, 임시 파일 정리 검증. QA-03에서 독립 감사 및 현 Windows 신규 설치(D07), R01/R02/R04/D03/J08~10/T01/T02/T05 확인. R03/D02/V/CAN/DATA 게이트 기존 유지. DATA-01~04 일정 변경 없음. 코드 구현 전 세부 기술 제안 검토; 현 문서는 실행 증거가 아니다.

## 9. QA-03-R1/R2 현행 구현 계약 (2026-12-01)
- §5의 기존 합성 `OperationStore.submit_with_retry`의 REGISTER/APPLY/OBSERVE 각 최대 3회, 합계 9회, 공유 60초 기준은 유지한다. CORE-09의 별도 `WorkflowRuntime`/`_ManagedStore` 업무 상태 전이는 동일 command key당 등록 1회, 적용 1회, 같은 소유자의 COMMIT 불확실성 대사 최대 1회(기한 내)이며 자동 쓰기 재시도는 없다. 확정 미반영 종결 기록 및 명시적 read-only history는 적용 재시도가 아니다. 60초는 새 phase 진입 기준이며 실행 중 SQL 강제 종료를 보장하지 않는다. 재시작은 영속 예약을 다시 실행할 권한을 부여하지 않는다. 실제 API/다중 앱의 영속 예산은 별도 Adapter 계약에 따른다.
- §4의 READY/INTERRUPTED/BLOCKED는 현재 격리 구현에서 별도 영속 실행 enum이 아니다. READY: 시작 전/예약 단계의 개념으로, 미등록을 정상 준비 증거로 보지 않는다. INTERRUPTED: 실제 중단/응답 불확실성의 관찰로서 기존 영속 상태와 예약을 보존하며 중단만으로 FAILED를 확정하지 않는다. BLOCKED: guard/미해결/UNKNOWN 등 실행 차단 결과로 표현한다. 실제 `execution_attempts.state`는 RUNNING/SUCCEEDED/PARTIAL/FAILED. `work_executions.state`는 이에 ROLLED_OVER가 추가된다. 외부 업무 상태로 해석하지 않는다.
- §6 보완: 기존 RESERVED 요청의 수신 증거 저장은 RUNNING/PARTIAL/FAILED에서 가능하며 신규 요청 예약은 RUNNING에서만 가능하다. 영속 intent와 파일 증거 및 소유권 검증을 유지한다. 일반 REQUEST 역할의 API/RETRY 로그는 동일 execution/REQ/A 예약을 요구한다. 인증/갱신/LOCAL 역할은 기존 계약 유지. raw_ref가 있으면 해당 저장 증거와 일치해야 한다. 미응답 예약은 임의 종결하지 않는다.
- §5/§4의 명확화는 QA03-D01에 대한 현행 계약이다. 2026-12-01 사용자가 F04 수정·D01 계약 확정·D07 증거 확보의 통합 진행 제안에 “알겠어 그럼 수정가자”라고 승인한 것을 현행 정책 유지에 대한 동의로 해석하여 반영한다. 별도의 상한 변경이나 영속 상태 확대는 하지 않는다. 사용자가 이 해석을 정정할 수 있으며 독립 감사 판정은 별도이다.

## 10. QA-03-R2 F04 무결성 차단 경계
- 전체 이력 검증에서 명확한 DB/감사/dispatch/참조 ledger 무결성 오류가 확인되면 기존 scope 단위 `_integrity_hold`를 설정한다. 정상 미완료·미해결 intent·일시 오류를 그 자체로 손상으로 분류하지 않는다. 관리형 이력/명령/이월 검증, 백업의 명시적 무결성 오류, cleanup dispatch 검증 및 임시 read-only history에서 확인한 hold를 연결한다.
- 손상된 DB의 신규 예약·업무 전이·신규 증거 기록·삭제를 차단한다. 이미 확정 저장된 원본/로그의 기존 안전한 읽기 경로 및 파일은 보존한다. 실제 손상이 확인된 DB에서 늦게 수신한 증거의 신규 기록/확정은 기존 guard로 차단되며 임의로 우회하지 않는다. 정상 PARTIAL/FAILED 및 미해결 dispatch의 기존 예약 응답 보존과는 별개다.
- hold는 현재 scope 소유 인스턴스의 메모리 상태이며 재접속 시 기존 이력 검증으로 지속 손상을 다시 차단한다. 새 영속 상태나 운영 DB 복구·증거 격리 저장소는 추가하지 않는다. 정상 예약마다 전수 검사하지 않으며, 아직 관측되지 않은 손상 및 운영 경로 검증은 기존 제한을 유지한다.
