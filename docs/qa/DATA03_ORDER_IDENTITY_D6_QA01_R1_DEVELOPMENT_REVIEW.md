# DATA03-ORDER-IDENTITY-D6-QA-01 R1 독립 감사 대응 — D5-B R2

## 기준 및 판정
- 접수 원본: `D6_AUDIT_RESULT.zip` (SHA-256 `2f4acdff49ba131cc4da999dc8d34ff8ac8413c94d6921722386f5c2e0bf6456`). 원본 보존.
- 감사 대상 `DATA03_ORDER_IDENTITY_D6_QA01_AUDIT_PACKAGE.zip` SHA-256 `896e6e446e8ba9ed16c21bd41842fb6fec42500df66f10cdcc389fb87cd07962`로 감사 원문과 일치; manifest 86/86, ZIP CRC 정상. R1 배포본/Windows 상태 패치도 원본 보존. 사용자 PC/Git 커밋 미확인.
- 독립 R1 FAIL: 기존 주문 37, 상품 72, CORE 521, 독립 신규 7 모두 통과(637건); 별도 변조 2건 재현. 혼합 discovery 420초 타임아웃은 PASS에 포함하지 않음. C01/C03 CONDITIONAL_PASS, C02 FAIL, C04 mock 범위 PASS. 기존 Windows 630건은 사용자 보고이며 원시 로그/소스 해시 없음. 원본 제출 상태 문서는 Windows 시험 전 버전. 이를 감사팀 오류로 보지 않음. R2 Windows source-bound 증거 필수.

## 결함별 개발 측 판단
| ID | 판단 | 근거 및 대응 |
|---|---|---|
| D6-F01 HIGH | 수용 | R1 원본에서 auditor probe 2건 직접 재현. order_workflow.validate_projection은 기존 신규 선언 일부만 확인; workflow_store._snapshot은 현재 계정, _command의 COMMIT 전에 전역 이력 검사가 없음. FINISH_QUERY의 결과와 저장된 배송·할당이 일치하지 않아도 승인 가능. R2 국소 수정. |
| D6-R01 MEDIUM 위험 | 수용·후속 관리 | batch_payload/observation은 개수 제한이나 문자열별 UTF-8 byte/전체 batch byte 상한 없음. 독립 원본 시험 1 MiB response_ref 허용 재확인. 외부 Adapter 입력 전에 실제 API/업무 계약에 근거한 문자열·개별 관측·전체 batch 상한과 경계 시험 필요. 운영 숫자 임의 설정 금지. |
| D6-R02 MEDIUM 위험 | 수용·후속 관리 | R1 256건 합성 2,969,600 bytes DB, registry result_json 872,048 bytes, audit after 871,622 bytes, 적용 약 0.17초(감사팀 측정). R2는 기존 global replay를 동일 쓰기 거래 전후에 추가하므로 지연/잠금 증가 가능. 1k/5k/예상 규모의 저장량, 지연, 잠금, 메모리 및 재검증 비용 측정과 기존 ledger에서 delta/digest 단순화 가능성 평가를 운영 활성화 전에 실시. 안전성 검증 제거 금지. R3-P01/F04 유지. |

## R2 수정 및 실제 재사용
- `workflow_store.py`: `_workflow_ddl()`로 기존 초기화 DDL 조합을 추출(정의 동일). `_command()`의 order_config 모드에서 기존 `_validate_history()`를 실제 쓰기 거래의 전/후에 호출한다. 최종 검사는 기존 operation_registry/audit_trail INSERT 후 COMMIT 전 수행하여 전체 계정의 현재 projection을 기존 ledger의 replay와 대조한다. 다른 계정의 미기록 변경 및 현재 상태 불일치는 동일 업무 거래 롤백. 기존 `_hold_confirmed_integrity`로 확인된 무결성 오류만 owner 보류. `reconcile_command()`에서도 기존 history 검증 연결. 기존 별도 dispatch 예약의 일회성 계약 유지; 보류 시 기존 예약을 삭제하거나 강제 정리하지 않는다. 기존 non-order 모드 초기화와 실행 계약 보존.
- `workflow_runtime.py`: `_ManagedStore._check()`의 order_config 모드에서 `validate_schema()` 실행(정체성 조회 전). 예상 밖 schema object를 preflight/dispatch 예약/실제 업무 명령 및 기존 검증 호출에서 차단. 기존 `_hold_confirmed_integrity` 재사용. preflight 읽기 실패는 기존 UNKNOWN 반환 계약 유지; 사전 주입된 스키마 객체나 별도 선행 예약을 강제로 되돌리지 않는다.
- `order_workflow.py`: `_expected_schema()`는 기존 DDL 원문을 임시 in-memory SQLite에 한 번 컴파일하고 현재 SQLite가 생성하는 자동 인덱스까지 포함한 type/name/tbl_name/sql 목록을 기준으로 사용(프로세스 cache). 사업 DB 연결 엔진 아님, 실제 파일 없음. `validate_schema()`를 기존 `validate_projection()`에도 연결; 추가/변경/누락 schema object 및 temp schema object 거부. `apply_query()`의 기존 변경 SQL에 의도된 배송·수량을 기록하여 최종 DB 값 및 coverage와 정확히 대조. `_validate_query_outcomes()`를 기존 `validate_transition()`에 연결, 당시 before/after의 PLANNED/EXCLUDED/HISTORY/FROZEN_UNCHANGED/HOLD/MISSING과 state/reason/quantity/plan 계약 검증. 예외 HOLD/MISSING에서 보호 상태/이전 관측 보존 조건 유지. 역사 결과를 오늘 상태와 강제 비교하지 않는다. 별도 상품 조회/포장/운임/업무 엔진 없음.
- `tests/unit/test_order_workflow.py`: 기존 19건 변경 없이 신규 6건 추가. R1의 37개 주문 시험은 43개로 증가. 추가 schema 객체 4종, 두 감사 변조 시나리오, 동일 거래의 상태/수량/계획 변경 fault injection, 다른 계정 변경 fault injection, coverage와 최종 상태 불일치, 예약 후 스키마 변경, rollback/owner hold/후속 조회·cleanup 차단을 검증.
- `scripts/d6_r2_test_evidence.py`: Windows 증거 수집용 시험 실행 래퍼. 기존 unittest 그룹을 실행하며 소스/시험 파일 53개 해시를 전후 기록, package import 경로 확인, 원시 로그/환경/종료코드/시험 수를 임시 ZIP에 보존. Linux에서 주문 그룹만으로 래퍼 smoke 실행 성공(43건). 전체 Windows 실행 미실시. 운영 파일 또는 자동 업로드 없음. 공유 전 사용자 검토.
- `backup.py`, `workflow_recovery.py` 및 다른 기존 소스/시험은 수정하지 않았다. 기존 validator 호출을 사용하므로 스키마 변경이나 이관 없음. 감사 제출 53개 소스/시험 중 4개 변경, 49개 동일. 이전 R11/R12 및 공통 개발 정책/환경 지침 불변. 기존 쿠팡 운영 소스 및 DB 변경/의존 없음.

## 자체 시험
Linux Python 3.13.5, SQLite 3.46.1, 비root nobody. R1 원본 probe 2건 직접 재현 후 R2 신규/기존 주문 43/43(6.915초), product 72/72(5.986초), CORE 521/521(50.627초) 통과; 감사팀 원본 독립 7/7(1.920초) 개발 측 재실행 PASS. 합계 643건(제품 636 + 감사 회귀 7), 실패/skip 0. 3개 그룹 별도 프로세스. 원본 probe는 R1 취약 동작을 assert하므로 R2의 방어 시험은 새 회귀 시험에서 기대값을 반대로 독립 설정. 원본 probe 파일과 실제 R1 재현 로그 보존. 개발 측 결과이지 독립 재검증이 아니다. Windows R2 소스 결합 시험 및 독립 재검증 미실시.

## 차단 및 재개
D6-F01: FIXED_UNVERIFIED(공식 OPEN, 독립 재검증 전 통합 종결 금지). D6-R01/R02 OPEN 위험. F01/F03/F05/F06/F07 이전 범위 VERIFIED, F02/F04 OPEN, R3-P01, G01~06/V01~06/V07-B/QA04/GOV-01 및 반출 제한 유지. 실제 API, 운영 DB, 실제 발행·등록/출력, 운영 복원·재시작 재개 미승인. 현재 Windows R2 증거 수령 → D6-F01 제한 독립 재검증 → 통과 시 다음 개발 범위 사용자 승인. 실제 운영 규모 성능/문자열 상한/분산 원자성 미검증. 본 수정이 임의 DB 파일 변조 또는 임의 코드 실행 모두를 방어한다는 주장이 아니다.
