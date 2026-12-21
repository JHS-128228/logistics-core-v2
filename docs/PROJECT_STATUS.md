# 통합 물류 CORE — 단일 개발 기준 (D0 승인)

**기준일:** 2026-12-16 KST  
**기준 버전:** `rebuild/practical-core` / CP0 `a8f9655091557fb4223d8b0b5a795335f1543ea2` / `cp0-legacy-baseline`  
**상태:** R2 전체 설계 방향 PASS; D0 제한 독립검토 CONDITIONAL_PASS, 2026-12-16 사용자 승인으로 조건 해소. D0 설계 승인 완료, Git 등록 대기. CP1 미착수(이전 CP1.1 후보 채택 보류).

이 문서 하나를 신규 C안의 요구사항·설계·검증 기준·진행 상태로 사용한다. R1/R2, 별도 교정안, 중복 지침·추적표·검토 요청서는 신규 개발의 별도 적용 문서로 사용하지 않는다. 기존 사용자 확정 업무 규칙을 폐기하지 않는다. 과거 원문·감사 원본·소스·테스트는 기존 CP0 및 누적 ZIP/Git 이력에서 보존한다. 과거 자료와 이 문서가 충돌할 때 최신 사용자 승인 및 최신 승인 계약을 대조하고, 확인되지 않은 사항을 임의 확정하지 않는다. 공통 개발환경과 타 프로젝트 정책은 변경하지 않는다.

## 1. 제품 목적과 전체 구조

모든 쇼핑몰의 주문조회, 주문상태조회, 발주확인, 포장 체크리스트 출력, 택배 송장 발행 양식 출력, 송장번호 일괄등록을 하나의 프로그램에서 처리한다. 수신한 모든 API 업무 정보를 DB에 축적·갱신하고, 향후 어떤 데이터 분석·리포트든 저장 자료의 범위에서 작성할 수 있게 한다. 월간 리포트 및 주요 상품 출고수량은 예시다. 최초 쿠팡·네이버/한진, 추가 채널은 통신 및 채널별 상태 규칙만 연결한다. 실제 택배 송장 발행은 택배사 시스템에서 진행한다.

```
직원 GUI / 관리자 데이터 조회·추출
       ↓
공통 업무 서비스 (Day Start, Q, P/F, 송장 가져오기·등록)
       ├─ 채널별 API 어댑터 / 택배사 양식·결과 파서
       ├─ 순수 주문 판단·상품 매핑·포장 알고리즘
       └─ LogisticsOperations.db ← 읽기 전용 ProductMaster.db
```

SQLite 표준 기능을 우선 사용한다. 별도 원장 엔진, 전체 Replay, 다중 권위 관리, 통계 DB, 최신 주문 전용 DB, 반복 ACL 전수 검사, 관리용 서비스는 도입하지 않는다. 초기 Windows 로컬 단일 업무 프로세스를 기준으로 하며, 네트워크 공유 DB/다중 PC 동시 쓰기는 범위 외다. 기존 운영 프로그램과 DB는 그대로 유지하고, 신규 DB 전용으로 개발한다. 자동 합포장, 판매자 의도 분리배송, 교환·재배송 자동화, 신규 상품등록 프로그램, 미승인 직접배송은 별도 범위다.

## 2. 전체 업무 흐름 및 식별번호

| 업무 | 처리 및 종료 기준 |
|---|---|
| Day Start | 계정별 당일/이전 Session 확인 → 필요한 이전 외부 출고·취소·미출고 대사 및 안전 이월 → 당일 최초 조회·영속 반영. 이전 미해결 범위와 독립 정상 범위 구분. 정상 반영 근거 없이 시작 성공 표시 금지. |
| Q | 현재 주문·상태·변경 조회 → 적격 배송 판단 → 매핑·포장 수요 갱신. Day Start 최초 정상 조회로 사전 조회 충족; 추가 Q 선택적 반복. |
| 체크리스트 | 당일 누적/회차 추가/마감 확정 수요를 구분하고 동일 물품·포장단위로 통합 또는 계정별 출력. 종이에 완료 표시, 전산 포장완료 입력 없음. |
| P/F | 공통 알고리즘으로 최신 필요한 범위 확인·대상 동결·Run 생성(대상 있을 때만)·발주확인·한진 양식 출력. P는 Session 유지, F는 종료 적격 판단 추가. |
| 송장 가져오기·등록 | Run·박스·실제 결과 대사 → 전체 박스 송장 보존 → 대표 송장 선택 → 채널별 일괄 등록 및 실제 결과 검증. 부분 실패 동일 Run 재개. |
| 종료·재개·이월 | 배송 결과·Run 완료·Session 종료 각각 판단. 이전 OPEN과 오늘 OPEN 공존 허용. 미해결 범위만 제한, 실제 공통 DB 위험은 필요한 범위 차단. |
| 데이터 조회·분석 | 같은 DB의 전체 문서 및 업무 이력을 읽기 전용 추출. 필터·기존 출력 재출력에 API 재조회나 쓰기 불필요. |

### 2.1 확정 식별번호 규격

근거: H `policy/IDENTIFIER_POLICY.md` §1~5, `policy/CORE_02_IDENTIFIER_IMPLEMENTATION.md` §2~4, `domain/DB_CHANNEL_ACCOUNT_MAPPING.md`, `domain/DB_SESSION_RUN_EXECUTION.md` §2. 번호 문자열 생성기의 기존 구현은 재사용 후보이며 DB 영속 할당은 신규 구현 대상이다.

| 단계 | 정규 형식 | 예시 |
|---|---|---|
| 판매 계정 | 채널 접두어 + 계정번호 | CP01, NV01 |
| Session | account-YYYYMMDD | CP01-20261216 |
| 논리 업무 | session-Q/P/F회차 | CP01-20261216-P01 |
| 실행 시도 | work-E회차 | CP01-20261216-P01-E02 |
| HTTP 요청 | execution-REQ회차 | CP01-20261216-P01-E02-REQ001 |
| HTTP 시도 | request-A회차 | CP01-20261216-P01-E02-REQ001-A01 |

- 계정 코드는 전역 고유·불변. 표시명/인증 갱신 시 유지, 기존 이력 있는 계정은 비활성화, 삭제·다른 판매자 재할당·비활성 코드 재사용 금지. 접두어는 두 자리 ASCII 대문자이며 신규 채널을 하드코딩하지 않는다. 등록된 계정·권한은 별도 검증한다.
- 업무일은 명시적으로 전달하는 KST 업무일(date); 실행 날짜와 구분. 과거 복구는 원 업무일 코드. 잘못된 달력 날짜/타입/부모 계층/정규 형식은 거절. Q/P/F/E/A·계정 번호는 양의 정수 최소 두 자리, REQ 최소 세 자리. 99/999 초과 자리수 확장, 순환·절단·임의 선행0 금지. bool/float/문자열 자동 변환, 소문자·공백·유니코드 숫자·경로 구분자 등 비정규 형식 거절.
- Session은 계정·업무일마다 하나. Q/P/F 회차는 계정·업무일·종류별 독립 증가. Run 번호는 해당 Session의 실제 전체 마감 순서이며 P/F 표시 회차와 구별. 신규 업무일은 각 업무 회차와 Run 순서를 새로 시작. 내부 PK가 증가해도 표시번호에 사용하지 않는다.
- Day Start 최초 조회와 독립 Q만 Q 번호 할당. 마감 내부 조회, 페이지, HTTP 재시도에 새 Q 금지. 0건 마감은 P/F 실행코드만 남기고 빈 Run을 만들지 않는다. 실패한 논리 번호는 다른 업무에 재사용하지 않는다.
- 복구는 같은 Q/P/F 및 해당 Run, 새 E; 같은 요청 재시도는 같은 REQ, 새 A; 다른 페이지/배치는 별도 REQ. 인증 갱신은 별도 요청 식별 또는 인증 추적 영역으로 구분하여 A01 충돌 금지. 토큰·비밀값 저장 금지.
- 번호 할당은 DB 거래와 고유 제약으로 보장한다. 코드 생성기나 코드 파싱 자체는 영속 발급·권한·외부 효과·종료 증거가 아니다. 실제 외부 주문/배송 ID를 변경하지 않는다. 통합 실행에는 상위 실행 ID와 계정별 코드 목록을 연결한다. 직원은 업무코드까지, 복구/기술 추적은 E/REQ/A까지 표시하는 방향. 개별 JSON 파일 생성을 이 번호 규격의 요구로 해석하지 않는다.

예: 12월 16일 Q01→Q02→P01(Run 1)→P02(Run 2)→F01(Run 3); 12월 17일은 새로운 Session의 Q01, P01(Run 1). 전날 P02 복구는 `CP01-20261216-P02` 유지. F01 실패 재개는 F02가 아니다. 동일일 CLOSED 이후 새 주문 처리/신규 F 허용 정책은 미확정으로 유지한다.

수용조건: 두 계정/날짜별 번호 독립, 동일일 중복 시작 0, 계정명 변경/비활성화 후 코드 불변, 실패 번호 미재사용, 0건 Run 0, P/F와 전체 Run 순서 분리, E/REQ/A·인증 충돌 0, 99/999 초과 정상, 과거 복구 원 날짜 유지, 통합 실행에서 계정별 추적 가능. 기존 `test_core_identifiers.py` 회귀와 실제 DB 번호 동시 할당 시험을 별도로 수행한다.

## 3. 데이터 및 DB 논리 설계

내부 정수 PK와 외부 TEXT 식별자(정밀 손실 금지), 계정/부모 FK, 업무일 KST 및 실제 시각/원본 시각 구분. SQLite 제약·짧은 거래·필요 인덱스 중심. 아래는 논리 관계이며 실제 테이블 개수를 강제하지 않는다.

| 관계 | 책임 및 제약 |
|---|---|
| channels/accounts | 채널/계정 고유 불변 코드, 외부 판매자 확인 및 계정 활성 상태, 인증 참조만 저장. |
| business_days/sessions | 공통 업무일 UNIQUE, 계정+업무일 UNIQUE. OPEN/CLOSED 및 최초 정상 반영·종료 근거. 이전/오늘 OPEN 공존 가능. |
| executions/attempts | 계정·업무일·작업 종류별 고유 표시 회차, nullable Session/Run 참조, E/REQ/A 추적 및 실제 결과. 실패해도 업무번호 이력 유지. |
| orders/order_items | 계정+외부 주문·상품 키 및 부모, 전체 최신 주문 문서 1개, 필요한 정규화 필드·현재 관측 시점/출처. |
| query_coverage/checkpoints | 계정/stream별 필수 범위·수신·반영·완료·오류·미반영 발견. 정상 완전 반영에만 checkpoint 전진. |
| api_business_results/change_events | 주문에 귀속 못 하는 업무 응답 정보, 배치 결과 및 필요한 복구 근거, 의미 있는 변경 이력. 동일 전체 응답의 반복 저장 금지. |
| shipments/shipment_items | 계정/주문/외부 배송 식별, 현재 구성·유효 잔량·상태/보류. 상품행 활성 배송 배정 하나, 실제 확인되지 않은 수량 분할 금지. |
| session_deliveries | 현재 배송 귀속과 과거 이월 이력 구분. 활성 업무 소유권 중복 금지. |
| delivery_plans | 현재 적격 포장계획 및 당시 기준정보 스냅샷, 회차/변경·취소·보류 연결. |
| close_runs/run_deliveries | Session+run_no UNIQUE, P/F 업무와 연결, 원 동결 범위·유효 처분·잔여·종료 근거. 단일 활성 Run의 포괄 제약 금지, 같은 배송 중복 동결 금지. |
| frozen_lines/components/boxes | 당시 주문상품·실제 물품 수량 및 단위·포장·운임·출력명, Run 배송+박스 순서, 변경 시 이전 사실 보존. |
| exports/invoice_results | Run/유효 revision/양식/박스·행 매칭, 실제 출력 파일 경계, 박스별 유효/이전 송장, 중복 검증. |
| external_actions | 외부 효과 논리키·의도·실제 요청·결과·사후 확인 및 미확정, 중복 전송 방지. |
| shipment_facts/shipped_components | 출고 사실·수량·시각·근거·당시 상품 구성, 실제 인계/외부 관측/자체 등록 구분. 동일 출고 중복 귀속 금지. |
| ProductMaster (별도 읽기 전용) | 공통 물품, 판매상품·코드·구성, 외부 연결, 포장 규칙·운임·출력명. 물류에서 등록/수정하지 않으며 Ops에는 당시 적용값 스냅샷만 기록. |

CP 일반 배송키는 계정+shipmentBoxId, NV는 계정+productOrderId. CP line 후보 [orderId,shipmentBoxId,sequenceNo]의 안정성은 실제 검증된 관계에 한정. vendorItemId는 옵션 ID, NV packageNumber는 배송비 정보이며 자동 병합 기준이 아니다. 주소·이름·송장·상품코드로 배송 합치지 않는다. CP 배송키 변경은 이전 line/송장/효과와 현재 상위 주문 상세를 대사한다. 외부 상태/발주/클레임 단계, 잔량(NULL 미확인, 0 확정 없음), 내부 진행, 보류, 출고 관측, 실제 인계를 별도 축으로 유지한다. 실패 및 보류는 완료 상태가 아니다.

### 3.1 저장·갱신·분석 계약
1. `LogisticsOperations.db`가 운영 및 분석용 업무 데이터의 주 저장소다. 계정과 채널별 확정 외부 주문키를 기준으로 전체 최신 통합 주문 문서를 1개 유지한다. 쿠팡 기존 `order_latest_store.py`의 압축 JSON 저장/갱신은 참고 구현이며 타 채널 식별·배열 의미를 그대로 복사하지 않는다. 전체 문서는 SQLite JSON TEXT 또는 압축 BLOB 후보 중 실제 용량·추출 편의·성능을 확인해 선택한다. 별도 최신 주문 DB 및 분석 전용 DB를 만들지 않는다.
2. 목록·상세·상태·취소·반품·클레임·발주확인·송장등록·사후조회에서 **실제 수신한 전체 업무 필드**를 보존한다. 현재 미사용 필드와 새 필드도 보존한다. 상품/배송/클레임의 개별 식별과 API별 구조 및 출처를 유지한다. 모든 필드를 즉시 개별 SQL 컬럼으로 펼칠 필요는 없다. 업무와 검색에 필요한 정규화 값은 같은 DB에 유지한다.
3. 재조회는 신규 주문만 INSERT, 기존 주문은 식별 관계와 최신성에 따라 UPSERT한다. 동일 의미의 데이터이면 전체 문서를 다시 저장하거나 변경 이력을 만들지 않는다. 누락 필드는 삭제가 아니며 명시적 null, 빈 배열, 정상 삭제/종결을 API 의미에 따라 구분한다. 오래된 관측이 최신값을 덮지 않게 한다. 수령인·주소·연락처 등 일관성 그룹을 임의 혼합하지 않는다. 신규 응답에 없는 이전 필드와 확정 과거 구성·출고 사실은 유지한다. 배열은 식별키와 완전성 계약에 따라 병합/갱신한다. 배열 위치나 수신 시각만으로 최신성을 확정하지 않는다.
4. 조회 API envelope, 주문키 없는 응답/오류, 복수 주문의 일괄 처리 결과도 버리지 않는다. 실제 계정/operation/대상/범위 및 논리 실행과 연계하여 필요한 전체 업무 정보와 예외 근거를 DB에 보존한다. 주문에 소속되지 않는 정보는 임의의 주문에 귀속시키지 않는다. 동일 payload 전체의 반복 복제나 매 호출 개별 JSON 파일 생성은 금지한다. 호출 결과·페이지 완료·실패·필수 범위는 필요한 최소 메타데이터로 기록하고, 서로 다른 업무 변화와 미반영 발견 정보는 구분한다. 해당 관계 및 병합 계약은 실제 API 구조에 맞게 CP별 확정한다.
5. 상태·수량·취소·반품·송장·출고·동결·Session/Run 등 업무상 필요한 변경 및 실제 외부 효과의 근거를 이력으로 저장한다. 이미 발행/출고된 수량이나 당시 상품 구성은 최신 주문으로 덮지 않는다. 같은 사실의 반복 관측은 새 출고/변경이 아니다. 과거 임의 필드의 모든 버전 및 HTTP body 바이트 전체를 언제든 재현한다는 보장은 없다. 실제 수집하지 않은 값·확인 불가 시점·확정되지 않은 수량은 보고서에서 구분한다. 미래 분석에 필요한 의미 있는 변경은 필드별/업무별 이력 정책에서 검토하며 원본 누적 엔진을 새로 만들지 않는다.
6. 동일 수신 RAM 응답을 저장·정규화·판단에 재사용한다. API 수신과 DB 반영 성공은 별개다. 조회가 실패하거나 아직 DB에 반영되지 않은 범위를 0건/성공으로 기록하지 않는다. 성공한 페이지에서 얻은 정보를 손실시키지 않도록 적용 단위를 실제 조회 계약과 함께 결정한다. 정상 checkpoint는 필요한 완전한 범위가 영속 반영되었을 때만 전진한다. 필요한 변경 이력과 해당 업무 반영은 명시적 SQLite 거래 내 원자성을 유지한다.
7. 저장 실패 시 RAM 응답이 있으면 기존 로컬 저장 재시도 계약을 사용하고 API 전체 재호출을 하지 않는다. COMMIT 결과 불명은 논리 키와 실제 DB 현재 상태로 대사한다. 프로세스 종료로 RAM 데이터가 소실된 경우 해당 조회/발견 의무와 최신 적격 범위를 재대사한다. 원본 파일을 복구 근거로 사용하던 기존 계약의 대체 방법(특히 응답 수신 후 DB commit 전 발견 대상, 주문키 없는 응답, 더 이상 조회되지 않는 정보)은 CP1 필수 검증으로 명시한다. 단순 재조회 가능 가정으로 데이터 손실 또는 미반영 의무를 숨기지 않는다. 외부 쓰기는 intent와 확인된 결과를 보존하고 미확정 효과를 현재 외부 상태로 대사한다. 자동 재전송 금지 등 기존 승인 정책을 유지한다. 안전하지 않은 범위만 제한하고 공통 DB/권위 위험은 필요한 범위 차단한다.
8. 동일 DB의 전체 업무 문서와 정규화 업무 이력을 읽기 전용 추출하여 범용 분석에 사용한다. 특정 보고서용 컬럼만 저장하거나 월 집계값만 남기는 방식 금지. 보고서 작성 자체에 API 호출/외부 쓰기를 요구하지 않는다. 원본 업무 데이터·개인정보는 로컬 `CompanyData` 경계 유지, 인증정보 제외, Git/AI/독립검증 반출 금지. 보존기간, 자동 삭제, 저장용량 상한, 운영 백업/복원 및 권한 변경은 임의 확정하지 않는다.

## 4. 구현에 적용할 업무 계약 및 수용조건

각 행은 이전 조사에서 식별한 요구사항을 현재 적용 기준으로 정리한 것이다. 원본 근거는 기존 누적 자료에서 확인한다. 아래 96개 항목과 §2.1의 식별번호 세부 규격을 적용하며 기존 상세 CAN01~16, CS01~12, R07, 필수 조회 범위 및 이월 계약을 대체하지 않는다. 구형 기술 방식은 강제하지 않는다. 수용조건은 미실행 기대값이다.

근거 약칭: H = `logistics_core_project.zip!/docs/logic/`; L = `CORE_P2_S1_S2_FULL(1).zip!/latest/logistics_core_project/`; V = `logistics_v2_project (21).zip!/logistics_v2/`; N = `naver_api_project.zip!/docs/logic/`; U = 사용자 결정.

### 4.1 제품 범위

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| P01 | 모든 쇼핑몰 통합 주문·상태조회, 발주확인, 체크리스트, 택배 양식, 일괄 송장등록 | U 12-16; H domain/COLLECTION_EXTENSION_REQUIREMENTS.md | CP1~3 전 기능 연결 |
| P02 | 모든 수신 업무 정보 축적 및 다양한 분석; 월간/상품별 출고는 예시 | U 12-16; H domain/REPORT_SCOPE_REQUIREMENTS.md | CP1~5 임의 미사용 필드 추출 |
| P03 | 공통 상품·포장·마감, 채널별 어댑터; 웹 추출 우선/Excel 비상수단은 후속 | H domain/COLLECTION_EXTENSION_REQUIREMENTS.md; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | 추가 모의 채널; 초기 범위 확대 금지 |
| P04 | 직원 조작 최소화, 종이 포장표 유지, 별도 포장완료 입력·승인 없음 | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP1~5 불필요 조작 0 |
| P05 | 기존 운영 프로그램·DB 유지, 신규 DB 독립, 상품관리와 물류 책임 분리 | H policy/NEW_ENGINE_SCOPE.md; domain/DB_LAYOUT.md; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP1~6 기존 운영 변경 0 |
| P06 | 기존 업무 코드 재사용, 표준 SQLite, 과잉 기술 제거, 합성/실환경 구분 | U C안 승인 및 R2 독립검토 통보; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | 각 CP 업무 시험과 처리시간 |

### 4.2 데이터 보존·갱신·분석

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| D01 | 계정·외부 주문키별 전체 최신 통합 JSON/문서 1개를 단일 Operations DB에 갱신. 모든 수신 업무 필드 보존, 동일 내용의 전체 문서/변경 이벤트 중복 금지. | U 11-10 쿠팡 및 12-16 재확인; V order_latest_store.py:106~114,175~233 | CP1 동일 주문 100회 문서 수 동일 |
| D02 | 이전 호출별 원본 파일 영구 누적 정책은 신규 C안에서 대체한다. 호출마다 새 JSON 파일을 생성하지 않으며, 전체 업무 정보와 복구에 필요한 미반영 발견·효과 근거는 DB에서 보존한다. 본 데이터 보존 정책 교체는 2026-12-16 제한 독립검토 및 사용자 승인 완료. 이후 별도 보호 정책 변경은 기존 승인 절차 준수. | H policy/DATA_HANDLING.md; domain/ORDER_QUERY.md §9; domain/DB_LAYOUT.md §3; domain/DB_ORDER_OBSERVATIONS.md §5 | CP1 데이터 중복/누락·실패·복구 검증 |
| D03 | 별도 LatestOrders DB·분석 DB 없이 단일 Ops DB에 최신 전체 문서, 정규화 필드, 현재 외부 관측, 내부 업무 및 이력을 구분 저장. | H domain/DB_LAYOUT.md §7; domain/DB_ORDER_OBSERVATIONS.md §1 | CP1 단일 Ops DB 및 추출 가능 |
| D04 | 누락 필드 유지, null/빈값/실제 삭제 구분, 최신성은 수신순서만으로 판단하지 않음 | H domain/DB_ORDER_OBSERVATIONS.md §3; V order_latest_store.py:60~73,182~184 | CP1 부분·역순·신규 필드 보존 |
| D05 | 수령인·주소·연락처 일관성 그룹; 주소 변경 신호는 기존 주소의 최신성을 보장하지 않음 | H domain/DB_ORDER_OBSERVATIONS.md §3 | CP1/2 변경 신호 후 부족 대상만 조회 |
| D06 | 주문 내 다배송·상품·클레임 식별 구분, 반품도 주문 통합 정보에 반영 | V order_latest_store.py:191~196,245~292; H domain/DB_ORDER_OBSERVATIONS.md §2 | CP1/4 복수 배송·반품 및 배열 경계 |
| D07 | 상태/송장/출고 및 유의미한 변경 이력은 별도 보존, 같은 내용 반복은 변화 이벤트 아님 | V order_latest_store.py:201~217; H domain/DB_ORDER_OBSERVATIONS.md §2 | CP1~3 동일 이벤트 중복 0 |
| D08 | 주문키 없는 envelope/배치 결과/오류의 전체 업무 정보, 실제 쓰기 효과, 미반영 발견 및 필수 조회 범위는 실제 대상·논리 실행과 연결하여 DB에 보존. 미수신과 미반영을 구분. 반복 payload 복제 금지. 프로세스 중단에서 사라질 수 있는 발견 정보의 영속화/복구 계약 확인 전 안전한 재조회 가능을 가정하지 않음. | H policy/DATA_HANDLING.md; L docs/qa/phase_b3_5f01_b2_verified_intake/CURRENT_OBSERVATION_CONTRACT.md | CP1~4 실패·중단 후 안전 재개 |
| D09 | 동일 RAM 응답 재사용, 저장 실패로 전체 API 재호출 금지 | H policy/DATA_HANDLING.md; policy/RETRY.md | CP1 수신 성공→저장 재시도 API 0 |
| D10 | 인증정보 비밀값 제외, 로컬 전용, 외부 공유는 합성만 | H policy/DATA_HANDLING.md; DEVELOPMENT_ENVIRONMENT.md; L docs/qa/retry_reentry_impl_audit_intake/USER_LOG_POLICY.md | 각 CP 반출 검사 |
| D11 | 보존기간·자동삭제·저장 형식(TEXT/압축 BLOB)·용량 한도 미확정. 임의 삭제/무기한 보존 확정 금지. 실제 용량·추출 편의·성능으로 저장 형식 선정. | H policy/DATA_HANDLING.md 후속 확정 | CP1/6 규모별 DB/백업 측정 |
| D12 | 주문·취소·유효 잔량·실제 출고·물품 단위·박스 단위와 실제 날짜 의미 구분 | U 12-16; H domain/ORDER_RESOLUTION.md; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP3/5 복합 세트·반품·외부 출고 |
| D13 | 과거 확정 수량·상품 구성·송장·출고 이력 최신값으로 덮지 않음 | H domain/DATA_03A_IDENTITY_DESIGN.md §A06; domain/DB_ORDER_OBSERVATIONS.md §1 | CP1~5 기준 변경 후 과거 집계 유지 |
| D14 | 보고서/필터/과거 출력은 DB 읽기; 새 API 호출이나 외부 쓰기 없음 | H domain/REPORT_SCOPE_REQUIREMENTS.md; U 12-16 | CP5 처음 미사용한 필드 추출 |

### 4.3 Session·Run 및 업무 흐름

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| S01 | 공통 KST 업무일, 계정별 Session, Session별 Run, 동일일 중복 생성 금지 | H domain/DB_SESSION_RUN_CORE.md §1,6 | CP1 계정/날짜 격리 |
| S02 | 계정·업무일당 Session 하나. 이전 OPEN과 오늘 OPEN 공존 가능. 과거 미해결만으로 오늘의 독립 정상 업무를 차단하지 않음. | L docs/qa/i5_design/CONTRACT_R2.md §3.2~3.5,6; src/logistics_core/_ledger_v2.py:136~145 | CP1/4 이전 Run 보류+오늘 정상 Q |
| S03 | 같은 계정의 실제 상태변경 실행은 직렬화. 보류/정지 Run과 실제 실행 구분. 계정당 OPEN 하나/Session당 활성 Run 하나의 포괄 제약 금지. 동일 배송 활성 소유권 중복 금지; 안전한 독립 업무 허용. | L src/logistics_core/workflow_store.py:76~122,360~365; docs/qa/i4b_a/I4B_CURRENT_CLOSE_CONTRACT_R2.md | CP1~4 동일 배송 중복 동결 0, 정상 독립 진행 |
| S04 | Day Start 한 번으로 이전 업무 대사·이월·오늘 조회; Run 유무와 무관 | U 11-24,11-25; H domain/DB_SESSION_RUN_CORE.md §2; L docs/qa/i5_design/CONTRACT_R2.md | CP1/4 Run 없는 경우와 있는 경우 |
| S05 | Day Start 최초 정상 조회가 마감 사전조회 조건, 추가 Q 의무 없음 | U 11-16; H domain/DB_SESSION_RUN_CORE.md §2 | CP1~2 최초 조회만으로 정상 F |
| S06 | Q/P는 선택·반복 가능, 순서는 자유; P/F 동일 알고리즘, P는 Session 유지 | U 11-16/17; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP1~3 Q0/P0 및 반복 조합 |
| S07 | 정상 배송 결과, Run 완료, Session 종료는 각각 판단 | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP2/3 P 완료 후 OPEN |
| S08 | 대상 0건은 빈 Run/외부 쓰기 없이 업무 기록; F는 적격성 별도 확인 | H domain/DB_SESSION_RUN_CORE.md §2; domain/DB_SESSION_RUN_EXECUTION.md | CP2 F0 및 미해결 F0 |
| S09 | 실패는 Session/Run 종료가 아님. 동일 논리 업무/Run 재개. E와 HTTP A 분리; 번호 재사용 금지. 아래 식별번호 계약을 그대로 적용. | H policy/IDENTIFIER_POLICY.md; domain/DB_SESSION_RUN_EXECUTION.md §2 | CP1~4 재개 같은 ID, 시도 증가 |
| S10 | 이전 실패 Q 인계, 오늘 Q 적용으로만 해당 checkpoint 전진; 과거 Session 허위 생성 금지 | L docs/qa/i5_design/CONTRACT_R2.md §3.2,3.3,3.5 | CP1/4 이전 raw-free/저장 후 중단 |
| S11 | 이월 안전 미출고는 당일 공통 P/F에서 실제 처리, 이전 취소/출고는 중복 없음 | L docs/qa/i5_design/CONTRACT_R2.md §4 | CP2~4 이월→동결→등록 정상 |
| S12 | 오늘 CLOSED 이후 이전 Run 안전 해제 시 다음 업무일 인수; 자동 재개방 금지 | L docs/qa/i4b_a/I4B_CURRENT_CLOSE_CONTRACT_R2.md post-close; R2 §3의 미확정 조건 | CP4 오늘 F 종료 이후 해제 |
| S13 | 동일일 CLOSED 이후 신규 주문/재진입은 승인 계약 확인 전 임의 OPEN 금지 (세부 적용 범위 미확정) | H domain/DB_SESSION_RUN_CORE.md §2; L docs/qa/i5_design/CONTRACT_R2.md §6 | CP4 신규 업무 계약 확인 |

### 4.4 조회·상태·실패

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| Q01 | Day Start/Q/P/F 동일 읽기 계약, 업무 목적별 범위 차이, 읽기 단계 외부 쓰기 금지 | H domain/ORDER_QUERY.md §1~6 | CP1/2 외부 쓰기 0인 조회 |
| Q02 | 쿠팡 기존 목적별 상태·기간 계약을 재사용하되 최신 승인 범위 확인. Day Start 10개 달력일 6상태, Sync 최근 기준 2상태, P/F 6상태는 과거 기준안이며 모든 Q에 강제하지 않음. 실제 최신 적용 범위 미확정. | N adapter/COUPANG_QUERY.md §1; L docs/qa/phase_b2_r2/CONTRACT_R2_DELTA.md | CP1 목적별 실제 호출/페이지 |
| Q03 | 네이버 CHANGED/CONDITIONAL 독립 checkpoint, 10일/5분 overlap, cutoff, 24h 분할, PAYED_DATETIME 및 기본 상태 미지정 | N adapter/NAVER_QUERY.md §1~3 | CP1 경계·두 stream·재개 |
| Q04 | NV 페이지/limit/detail 최대300, more/hasNext 종료 계약, ORDER_IDS 예외, DETAILS POST 읽기 전용 | N adapter/NAVER_QUERY.md §1~4; L docs/qa/phase_b2_r2/CONTRACT_R2_DELTA.md | CP1 301개·반복 cursor·누락 ID |
| Q05 | 과거 미처리 Day Start 확인, 이미 충분한 응답 재사용; Q/P/F 정기 전수 재조회 금지 | H domain/ORDER_QUERY.md §3~6; U 11-24 | CP1 추가 조회 최소, 과거 미처리 확인 |
| Q06 | 정상 상태변동/중복은 오류 아님, 관측 부재는 취소/출고 근거 아님 | H domain/ORDER_QUERY.md §4~7 | CP1 정상 전이/빈 응답/누락 |
| Q07 | SUCCESS/PARTIAL/FAILED/BLOCKED 구분; 실패는 0건 아님; 목록 자체를 expected 우주로 사용 금지 | H domain/ORDER_QUERY.md §7; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP1 실패 페이지와 독립 정상 처리 |
| Q08 | 선언된 필수 범위와 미반영 발견 대상 구분; 현재 충분한 관측으로 발견 의무 해소 가능 | L docs/qa/phase_b3_5f01_b2_verified_intake/CURRENT_OBSERVATION_CONTRACT.md | CP1 실패 상세 이후 충분 목록 추가 GET0 |
| Q09 | 선택 subset으로 필수 범위 지우지 않음; ALL/EMPTY 구분, 범위는 실제 동등성 기준 | L docs/qa/phase_b2_r5_audit_intake/CONTRACT_ADDENDUM.md C03 | CP1 미선택 필수 범위 유지 |
| Q10 | 전체 배송 구성 확인, 양수 line 모두 반영; 0 line 이력 보존; 불완전 배송만 보류 | L docs/qa/phase_b2_r5_audit_intake/CONTRACT_ADDENDUM.md C02 | CP1 다품목 일부 응답·다른 배송 정상 |
| Q11 | 읽기/상세/취소/반품 최대2(최초 포함), 인증 최대3, 검증 최대5, 파일/DB/출력 최대3, mutation intent당1 | H policy/RETRY.md §1,4 | CP1~4 오류 주입, 중첩 횟수 곱셈 0 |
| Q12 | 429 Retry-After 60초 초과 보류, 401 만료 확인·갱신 1회, 400/403 등 무의미 반복 금지 | H policy/RETRY.md §2,3 | CP1 응답별 예산·종료 |
| Q13 | 파일·DB 저장 실패는 동일 응답/작업만 재시도; COMMIT 불명은 현재 반영 대사 | H policy/RETRY.md §2,3; policy/ERROR_HANDLING.md | CP1/4 디스크·잠금·ACK 유실 |
| Q14 | 좁게 승인된 자동 내부 정리 SQL 확정 미적용 재시도와 정상 후속 Day Start 추가 1회; 불명 외부 쓰기 금지 | L docs/qa/retry_reentry_impl/USER_APPROVAL.md; retry_reentry_r2_impl/USER_APPROVAL.md; i5_c01_f01_impl/USER_APPROVAL.md | CP4 상한 소진/정상 재개/불명 보호 |

### 4.5 상품 매핑·포장·운임

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| M01 | 신규 중앙 ProductMaster, 물류 읽기 전용, 상품관리 등록/정정 책임 | H domain/DATA_02D_MASTER_DESIGN_DIRECTION.md; DATA_03A_IDENTITY_DESIGN.md A07 | CP1 물류 기준정보 쓰기0 |
| M02 | CP externalVendorSkuCode; NV optionManageCode 실제 누락만 sellerProductCode 대체 | H domain/DATA_03A_IDENTITY_DESIGN.md A05 | CP1 결측/미등록/비정상 분리 |
| M03 | 원문 정확 일치: 공백/대소문자/기호/선행0, 유사도/강제 변환 금지 | H domain/DATA_03A_IDENTITY_DESIGN.md A08 | CP1 정확 일치 및 불일치 안내 |
| M04 | A08 사용자 안내 화면·오류·매뉴얼 필수, 원문·필드·원인·정정 위치 표시 | H domain/DATA_03A_IDENTITY_DESIGN.md A08 명시 요구 | CP1/5 오류 안내; 상품관리 UI는 별도 |
| M05 | 외부 키 선택 등록; 유효 코드+외부 미등록 정상, 확인된 충돌만 해당 배송 보류, 코드 누락 외부 ID 단독 대체 금지 | H domain/DATA_03A_IDENTITY_DESIGN.md A03~05,A09 | CP1 동일 코드 여러 키/충돌 |
| M06 | 같은 물품·같은 판매 구성 재사용; 구성 변경 신규 판매상품 ID와 새 코드; 과거 코드 타 구성 재사용 금지 | H domain/DATA_03A_IDENTITY_DESIGN.md A06,A07 | CP1 과거 구성 유지; 관리 측 계약 |
| M07 | 이전 코드 기본 비활성, 동일 구성만 명시적 활성 별칭, 자동 활성/자동 매핑 금지 | H domain/DATA_03A_IDENTITY_DESIGN.md A06,A07 | CP1 비활성/별칭 정확 구분 |
| M08 | 외부 키는 계정/채널/종류/필요 부모; 실제 채널별 유일성 미확정 | H domain/DATA_03A_IDENTITY_DESIGN.md A09 | CP1 부모 불일치/다른 계정 |
| M09 | 실제 물품 수량=판매 구성×유효 주문수량; 동일 배송 동일 물품만 합산, 이종/다른 배송 합산 금지 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §1 | CP1 동일 물품 복합 세트 |
| M10 | 제조사 완박스 최대 우선; 없는 물품은 관리자 지정 최대, 최대 우선+잔량; 완박스 없는 포장에 완박스 표기 금지 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §1 R7 | CP1 제조사/관리자/잔량 |
| M11 | 최대 미등록 시 실제 유효 포장규격 최대→없으면 배송 내 물품 전체 1포장; 오류와 누락 구별 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §8 R9 | CP1 10→6+4 또는 10 |
| M12 | 기본 물품 규격과 실제 수량별 포장규격 구분; 기본×수량으로 실제 규격 확정 금지 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §2 | CP1 실제 규격 없는 포장 처리 |
| M13 | 추천 포장재 선택정보, 미등록 출고 차단 없음, 추천≠실제 사용/재고 차감 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §2 | CP1 추천 없음 정상, 재고변경0 |
| M14 | 한진 회사 규칙 세 변 합-10cm, S/A/B/C/D/E 실제 상한70/90/110/130/150/170 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §3 | CP1 경계값 및 170 초과 |
| M15 | MANUAL/AUTO 선택, 둘의 불일치만으로 유효 선택 운임 출고 차단 금지 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §3 | CP1 불일치 안내와 정상 출고 |
| M16 | 정확 수량→최소 상위 등록 수량, 정상 결정 불가 기본 C; 오류 AUTO를 미등록으로 우회 금지 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §3,7 | CP1 ceiling 및 fallback 사유 |
| M17 | 실제 운송 한도 초과 출고 금지; 규격/중량 미등록만으로 보류·추가 측정 강제 금지 (세부 적용 범위 미확정) | H domain/DATA_02D_PACKING_REQUIREMENTS.md §7 R11 | CP1/2 171cm, 미등록 정상 |
| M18 | 용도별 수량별 출력명→용도별 기본명+실제 수량/단위→내부명+실제 수량/단위 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §5 R10 | CP1/2 운임 참조량 사용 금지 |
| M19 | 표시 순서, 분류, 위치 선택 정보; 미등록 차단 금지, 창고 동선/재고 별도 범위 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §6 | CP1/5 분류 없는 출력 |
| M20 | 상품 오류는 배송 단위 보류 및 정정 후 재검증, 운임 예외는 별개 | H domain/DATA_02D_PACKING_REQUIREMENTS.md §7,8; DATA_03A_IDENTITY_DESIGN.md | CP1 다른 배송 정상 처리 |

### 4.6 마감·배송·클레임·출력

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| C01 | 계정별 주문/상품주문/배송/박스/송장 구분; CP shipmentBoxId, NV productOrderId 일반 배송 단위 | L docs/qa/phase_b2_r2/CONTRACT_R2_DELTA.md C02 | CP1/2 같은 상위 주문 복수 배송 |
| C02 | CP 배송번호 변경 대사, 임의 신규 출고 금지; line 안정성·정확 외부 키 미확정 | L docs/qa/phase_b2_r5_audit_intake/CONTRACT_ADDENDUM.md C02 | CP1/3 기존 효과/식별 확인 |
| C03 | 분리배송은 판매자가 원래 한 박스로 출고할 여러 상품주문을 의도적으로 분리. 복수 물리 박스/독립 배송/배송비 그룹과 다름 | L docs/COMMON_DELIVERY_TERMINOLOGY.md | CP2/3 복수 박스에 split API0 |
| C04 | 자동 이종 합포장/임의 분리배송/교환 재배송/네이버 직접배송 등 미승인 범위 확대 금지; CP DIRECT 별도 | L docs/COMMON_DELIVERY_TERMINOLOGY.md; docs/qa/phase_b2_r2/CONTRACT_R2_DELTA.md; phase_b2_r5_audit_intake/CONTRACT_ADDENDUM.md | CP2/3 미지원 명시 |
| C05 | P/F 같은 동결/확인/출고 알고리즘; 실제 발행 전 취소 변경은 같은 Run 범위 정정 | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP2/3 취소 이후 동일 Run |
| C06 | 결제대기/미결제 취소 포장 제외; 발주 전 정상 클레임 요청·진행 보류, 확정 잔량 재계산 | H domain/ORDER_RESOLUTION.md §3~4.1 | CP1/2 취소 철회·부분취소 |
| C07 | 발주 후 미출고 클레임 해당 배송 보류 및 중요 일괄 통지; 이미 외부 출고 후 클레임 일반 기록 | H domain/ORDER_RESOLUTION.md §4.1 R01~08 | CP1~4 발주/출고/클레임 순서 |
| C08 | 이미 출고 이후 과거 출고/송장/박스 이력 삭제·차감 금지, 새 출고 안 함 | H domain/ORDER_RESOLUTION.md §4.1 | CP3/5 반복 반품 관측 |
| C09 | NV 단계 및 잔량 근거 분리, 현재 충분 응답이면 과거 전수 복원 불필요, 발주 재확인으로 단계 위장 금지, R07 필요한 조회 최대2 | L docs/qa/phase_b3_5_claim_stage_r2_completion/USER_APPROVAL_SUPPLEMENT.md; phase_b3_5_claim_stage_audit_intake/CLAIM_STAGE_CONTRACT_R2.md | CP1~4 현재 충분 0회/부족 1~2회 |
| C10 | 통합 종이 체크리스트와 계정별 구분 출력; 조회회차별 추가분/당일 누적/마감 확정량 구분, 미조회/실패 계정 표시 | H domain/REPORT_SCOPE_REQUIREMENTS.md; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP1/2 반복 Q/P 동일 수요 중복0 |
| C11 | 한진 실제 기존 양식·필수 열·안심번호 우선, 없으면 receiverNumber; 양식 출력은 실제 발행 아님 | V close_exports.py, hanjin_results.py; U 기존 한진 업무 규칙; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP2 실제 양식 대응 |
| C12 | 모든 물리 박스 송장 내부 보존, 일반 배송 대표 하나: 숫자 최대 원문, 10/12 ASCII 및 중복 검사 | L docs/qa/phase_b2_r2/CONTRACT_R2_DELTA.md | CP3 전 박스 매칭 및 대표 선정 |
| C13 | 송장 가져오기 시 대상 Run/출력/박스·행 일치, 행 순서만 가정 금지; 실제 외부 등록과 실물 인계 구분 | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md; V hanjin_v3_import_652.py, hanjin_results.py | CP3 중복/누락/타 Run/부분 실패 |
| C14 | 외부 쓰기 결과 불명 시 GET 대사, 무조건 재전송 금지, 확인 성공과 외부 수동출고 구분 | H policy/RETRY.md §4; L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md | CP2/3 요청 전후 장애, ACK 유실 |
| C15 | 쿠팡 NONE_TRACKING은 배송완료 증거 아님; 기존 사용자 확인 범위 별도 유지 (세부 적용 범위 미확정) | N adapter/COUPANG_QUERY.md §3; U 기존 쿠팡 결정 | CP3/5 자동 허위 완료 금지 |
| C16 | 실제 CP/NV 발주/송장 요청 단위, API 배치·시간·검증 계약, 한진 필수 열 최신 확인 필요 (세부 적용 범위 미확정) | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md; V 기존 통신/출력 소스 | CP2/3 실제 명세/승인된 검증 |

### 4.7 운영·로그·복구·검증

| ID | 적용 규칙 | 근거 | 단계 / 수용조건 |
|---|---|---|---|
| O01 | 업무 화면에 진행 중 한국어 로그, 시작/이전이력/실패/재시도/종료, 종료 후 일괄 표시만 금지 | L docs/qa/retry_reentry_impl/USER_APPROVAL.md | CP1/5 실시간 표시 |
| O02 | Work Log/Technical Log 동일 사건, 별도 중복 파일 금지, DB Audit Trail은 업무 변화와 동일 거래 | H policy/LOGGING.md 11-30 승인 | CP1~5 동일 사건 재사용/rollback |
| O03 | 로컬 고객정보·계정·인증 상태 업무 필요 시 허용; API 키·토큰 등 비밀값 제외; 외부 반출 금지 | L docs/qa/retry_reentry_impl_audit_intake/USER_LOG_POLICY.md | CP5 업무 가능·비밀 미노출 |
| O04 | 실행·API·DB반영·외부 변경 성공 구분, 오류는 원인/다음조치, 일반 요약과 중요 통지 분리 | H policy/LOGGING.md; policy/ERROR_HANDLING.md; domain/ORDER_RESOLUTION.md | CP1~5 실패 성공 오표시0 |
| O05 | 정상 업무 영향만 최소 차단; 공유 DB 손상/권위/잠금 실제 위험은 차단 | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md; docs/qa/authority_impl/USER_APPROVAL.md | CP1~4 정상 변화와 손상 구분 |
| O06 | SQLite 표준 제약·트랜잭션·잠금 우선. 실제 활성 owner 탈취 금지. 자체 원장/전체 Replay 제거. 기존 권위·잠금·백업·외부 쓰기 보호 교체는 세부 계약과 필요한 제한 독립검토 및 사용자 승인 후 적용. | U C안 승인 및 R2 독립검토 통보; L docs/qa/authority_impl/USER_APPROVAL.md | CP1/4 경쟁·프로세스 종료·commit 불명 |
| O07 | FAILED/PARTIAL/HOLD/기록상 RUNNING 자체는 백업 단독 거부 사유 아님; 실제 owner/미확정/손상 보호 | L docs/qa/strict_backup_impl/USER_APPROVAL.md; strict_backup_design_audit_intake/CONTRACT_ADDENDUM.md | CP4 정상 미완료 백업과 실제 위험 차단 |
| O08 | 백업·검증된 비활성 복원 후보와 활성 전환 구분, 실제 운영 복원/자동 삭제 미승인 | L docs/qa/strict_backup_impl/USER_APPROVAL.md; H domain/DB_LAYOUT.md §5 | CP4/6 실패 백업을 유효로 표시0 |
| O09 | 기존 로그/원본 경계 유지, 운영 DB/인증정보 로컬; Git 및 검증 공유 합성만 | DEVELOPMENT_ENVIRONMENT.md; DEVELOPMENT_INSTRUCTIONS.md; H policy/DATA_HANDLING.md | 각 CP 배포·공유 검사 |
| O10 | 기존 실제 운영 쓰기/운영 DB 변경/Git Push/배포 승인 별도; 읽기 범위 준수 | L docs/PHASE_B_DEVELOPMENT_PRINCIPLES.md; U 12-16 R2 검토 통보 | 각 CP 승인 외 외부 변경0 |
| O11 | 신규 DB 전용, 과거 개발 schema 호환 및 기존 운영 DB 이관 제외; 기존 감사 미검증을 자동 VERIFIED 금지 | L docs/PROJECT_STATUS.md 12-15 F02 판정; U C안 방향 | CP6 이전 운영 DB 변경0 |
| O12 | 업무 성능 및 저장 증가량을 실제 계측, 기존 다른 범위의 P2 수치와 직접 비교 금지 | CORE_BC_DECISION_REPORT_20261216.md; U 12-16 용량 문제 | CP1~6 Windows/합성 구분 |
| O13 | DummiFyle 합성 자료 도구, 런타임 의존 없음; 기존 시험 자산 보존 및 실제 업무 수용조건 연결 | U R2 독립검토 통보; DEVELOPMENT_INSTRUCTIONS.md | CP1~6 실행한 시험만 보고 |

## 5. 구현 경계와 재사용

공통 조회는 채널별 인증·조회·정규화·발주확인·송장등록·사후 검증의 실제 계약을 사용한다. 네이버 CHANGED/CONDITIONAL 독립 stream 및 필요한 DETAILS, 10일 초기/5분 overlap/24시간 분할, 고정 cutoff 및 최대 300건 요청·페이지 종료 계약을 유지한다. 쿠팡 최신 목적별 범위, 실제 외부 ID·클레임 상태·쓰기 요청 계약은 기존 소스/공식 명세에서 확인한다. 페이지 실패를 정상 빈 목록으로 해석하지 않는다. 현재 충분한 관측으로 해결된 발견 의무는 추가 조회하지 않는다. 같은 응답의 RAM 객체로 저장·정규화·판단한다.

매핑은 공통 정확 코드와 실제 물품 구성으로 처리. 배송별 유효 판매 수량×구성 수량으로 계산하여 동일 물품만 합산한다. 최대 포장 수량 우선 분할+잔량. 정확 운임→ceiling→정상 결정 불가 기본 C. 실제 한도 초과는 보류하고 미등록 규격만으로 차단하지 않는다. 한진 세 변 합-10cm 계산 및 S/A/B/C/D/E 실제 상한은 §4 M14. Q는 현재 유효 계획과 이미 마감 확정 수요를 구분, 스냅샷 반복 합산 금지. 기존 출력은 동일 자료 재출력 가능.

P/F는 최신 충분한 관측으로 전체 유효 배송 구성을 확인한 후 원 동결 범위와 Run을 한 거래에서 생성(0건 제외). 필요한 발주확인 의도를 DB에 저장 후 외부 호출은 거래 밖, 결과/사후 조회로 효과 확인. 실제 발행 전 취소는 동일 Run 유효 범위 정정, 원 범위 유지. 한진 양식은 기존 실제 열/안심번호 규칙, 임시 파일 완성 후 공개, 실패 성공 오표시 금지. 실제 결과는 모든 박스를 정확히 대사한 후 대표 송장 등록. 정상 독립 배송 계속 처리. 실제 운송사 인계, 채널 상태, 등록 성공을 혼동하지 않는다. 사후 검증 불명 외부 효과를 무조건 재전송하지 않는다.

리포트는 특정 지표에 제한하지 않는다. 주문·취소·유효 잔량·판매상품 출고·물품 단위 출고·포장량·박스 수 및 날짜를 구분한다. 세트 구성/당시 이름·단위·수량을 보존하고 과거 출고 후 반품은 과거 총출고에서 소급 차감하지 않는다. 예: 3세트(A 2팩+B 1개) 중 1세트 출고 전 취소, 2세트 출고 확인 시 판매상품 2/A 4팩/B 2개, 박스 수와 무관. 실제 출고일 불명은 관측일로 위조하지 않는다. 새로운 분석 필드는 저장된 전체 문서에서 추가 API 없이 추출하며 수집하지 않은 정보 및 확인되지 않은 시점은 명시한다.

| 소스·함수 | 채택 방향 |
|---|---|
| CORE `channel_reads.py` CoupangReads/NaverReads; `channel_transport.py` CoupangReadTransport/NaverReadTransport | 직접 재사용 후보. read 모듈은 상대 import 없음, transport는 read 의존. 인증/실제 연결, raw 저장 책임 확인 |
| `_channel_capture_v3.py` _raw_facts/_nv_completed_cancel/_select 및 `channel_observations.py` select_candidates/delivery_compositions | 사실 추출·현재 관측/구성 판단 선별 이식. 원장 검증/직렬화 wrapper 전체 승계 금지 |
| `_channel_acquisition.py` _plan/_dynamic_details/_nv_stage_next_details/_cp_next_details, `_claim_stage_context.py` 단계 근거 | 요청 계획·필수 범위 및 현재 충분한 관측/클레임 규칙 이식. managed raw/replay 및 DB 결합을 분리해야 함 |
| `order_resolution.py` resolve_observation/_resolve_observation/_group_decisions/plan_cohort/representative_tracking_number | 업무 판단/대표송장 선별 재사용. `_db_boundary`, `_persistent_runtime`, claim context 결합 있어 모듈 통째 재사용 불가 |
| `product_master.py` ProductMasterRepository.read_codes/_read_codes_snapshot/_read_packing | 읽기/정확 코드/구성/운임 조회 재사용 후보; master 관리·권위 guard와 결합된 부분 분리. 기존 master DB 운영 이관 없음 |
| `product_packing.py` plan_delivery/_freight/_limit_exceeded | 핵심 순수 계산 직접 재사용 후보(타입/마스터 의존 확인), 기존 회귀 기대값 유지 |
| `order_workflow.py` apply_query/freeze_orders/revise_orders/_session_close_eligible/_residual_scope, `_day_start_control.py` _day_start/_day_start_i5, `workflow_store.py` | 기존 업무 알고리즘·상태 전이·잔여/이월 계약을 가져오되 DB 쓰기/제어 경로 새로 구현. 전체 모듈 이식 금지 |
| `identifiers.py` make_session_code/make_work_code 등; `retry.py` execute; `paths.py` PathLayout; `raw_store.py` save_response (기존 복구 계약 참고만, 호출별 영구 파일 방식 미이식) | 독립/낮은 의존 기능 재사용 후보; 기존 승인 재시도 및 데이터 경계 검증. `event_log.py`는 operation_store 결합 있어 선별 |
| `account_gate.py`, `backup.py`, `workflow_runtime.py`, `workflow_recovery.py`, `_db_*`, `_persistent_*`, `_ledger_*` | 업무 보호 목적/테스트만 승계, 복잡한 제어 및 권위 전체 이식 금지. 아래 보호 목적 교체 승인 대상 |
| 기존 CP `coupang_orders.py` CoupangOrdersClient; `v3_live_shipping_653.py` PacedCoupangHTTP/create_hanjin_production/execute_invoice_batch_production/reconcile_invoice_get_only | 인증·호출·발주/송장 실제 운영 경로 중 외부 통신 부분 검토 후 이식. 운영 DB/제어 결합 재사용 금지 |
| 기존 CP `close_exports.py` _export_rows/_hanjin_bytes/close_checklist_sheets; `xlsx_writer.py` workbook_bytes; `hanjin_results.py` read_hanjin_file/_parse_rows; `hanjin_v3_import_652.py` _import_hanjin_core | 출력/파싱/매칭 계약 선별 재사용; 기존 DB 조회 및 Run 제어에 결합된 함수 전체 승계 금지 |
| 기존 NV `src/naver_api/auth.py`, `order_collect.py` | 인증/읽기 요청 참고; 실제 쓰기 구현 완료 근거 없음, 공식 명세 및 합성 계약부터 확인 |

## 6. 안전·운영 경계

- FK ON, 고유/양수/부모 제약, 거래 내 현재값·변경 이력 반영. API/파일 I/O 동안 DB 쓰기 잠금 유지 금지. SQLite WAL/동기화·busy timeout·OS 잠금 세부 설정은 실제 Windows 환경으로 검증한다. 기록상 RUNNING/오래된 시각만으로 실제 소유권 상실을 판단하지 않는다.
- 동일 RAM 응답 저장 재시도, COMMIT 불명은 논리키 및 현재 DB 재대사. 프로세스 종료로 사라질 수 있는 미반영 발견의 영속화/복구는 CP1-a의 필수 계약. 기존 복구 가능성을 무근거로 낮추지 않는다. 미확정 외부 쓰기는 현재 신뢰 가능한 외부 상태 대사, 무조건 재전송 금지.
- 운영/테스트 루트 분리, 명시 경로·DB 식별/스키마·필요 OS 접근권한 확인. 실제 잘못된 DB/교체/공통 손상/잠금 위험은 필요한 범위 차단. 정상 상태 변화·독립 업무는 일률 차단 금지. 과거 거래 전수 Replay는 일상 업무 조건 아님.
- SQLite online backup 및 필요한 관련 산출물의 일관된 백업, 유효 사본과 비활성 복원 후보 구분. 실패/보류 기록만으로 정상 백업 금지하지 않음. 운영 활성 복원·덮어쓰기·자동삭제 승인 별도. 기존 승인 보호 목적 교체는 제한 독립검토 및 사용자 승인 대상.
- 직원용 한국어 진행 로그 실시간 표시, 업무/기술 로그 동일 사건 재사용, DB 업무 변경 이력 거래 내 기록. 원인/다음 조치/중요 통지와 일반 요약 구분. 고객정보와 원본 업무 데이터는 로컬만, 인증 비밀 제외, Git/AI/독립검증에 합성 자료만 공유. 별도 불필요한 승인·재입력·포장완료 버튼 금지.

## 7. 누적 개발 및 검증

| 단계 | 누적 결과 및 완료 기준 |
|---|---|
| CP0 | 기존 소스 56개·단위시험 195개 및 당시 문서 보존. Git 로컬/원격 등록 완료. 제품 승인 아님. |
| D0 | 제한 독립검토 CONDITIONAL_PASS의 유일한 조건(데이터 저장 정책 변경 사용자 승인) 해소. 설계 승인 완료. 이 문서 및 감사 원문을 포함한 누적 커밋/태그 등록 대기. |
| CP1-a | CP1 실제 업무에 필요한 최소 DB 관계, Session/번호 할당 및 Run 연결 규격, 전체 업무 정보 갱신·저장 실패/재개 기본 계약. 미래 기능의 모든 테이블·보호 구조 선행 구현 금지. 실제 Run 마감 업무 실행은 CP2. |
| CP1-b | 기존 채널 수집기 선별 재사용, Day Start·이전 대사/안전 이월·Q·현재 상태/실패 범위·한국어 로그. |
| CP1-c/d | 정확 상품 매핑·포장·운임, 통합/계정별 누적 체크리스트, 데이터 추출. Day Start→Q→매핑→포장→출력 종단시험·성능·저장량. CP1 독립검증. |
| CP2 | CP1 + 공통 P/F, Run, 발주확인, 한진 양식; 0건 Run 금지, 변경/부분 실패 재개 및 종료 조건. |
| CP3 | CP2 + 실제 결과 가져오기, 전 박스 매칭/대표 송장, 일괄등록 및 사후 대사, 출고 이력·수량. |
| CP4 | CP3 + 전체 예외·복구·이월·백업·권위·동시성. CAN/CS 등 실질 업무 반례 검증. 보호는 관련 초기 단계부터 구현. |
| CP5 | CP4 + 직원 GUI·범용 데이터 조회/추출 및 리포트 기능. 구체 리포트 종류/UI는 별도 요구가 생길 때 정의. |
| CP6 | CP5 + Windows 실환경·실제 양식·공식 API 계약·성능·설치/백업·독립 최종 검증, 사용자 배포 승인. |

GitHub private 저장소 `JHS-128228/logistics_core_project`의 `rebuild/practical-core`를 개발 원본으로 한다. main/CP0 보존. 세부 단계는 커밋으로, 주요 CP는 이전 구현 회귀·실제 업무 종단시험·위험에 비례한 독립검증 이후 사용자 승인에 따른 Git Push 및 태그로 보존한다. FULL ZIP은 주요 체크포인트의 보조 전달·보관 수단이며 매 세부 패치마다 만들 필요 없다. 최신 체크포인트만으로 개발과 시험을 재개할 수 있게 필요한 비민감 코드·API 명세·합성 시험 자료를 포함한다. 운영 인증·DB·실제 데이터는 제외한다. 별도 지침 파일을 추가하지 않고 이 문서의 진행 상태·변경·시험 결과를 갱신한다. 독립감사 결과 원문은 변경 없이 이 문서의 이력에 첨부하거나 기존 감사 저장소의 불변 원본/커밋을 참조한다. DummiFyle은 별도 합성 데이터 도구(참조 스냅샷 `DummiFyle_Stage4_10c150f.zip`), 런타임 의존성 없음. CP1 조회/갱신/매핑/포장·번호·DB 증가량, CP2 마감, CP3 송장/출고, CP4 예외/복구, CP5 통계, CP6 회귀 및 성능에 기존 고정 합성 데이터와 함께 활용한다. 실제 생성 가능 범위와 연동은 관련 CP에서 검증하고 부족한 기능은 DummiFyle 프로젝트에서 별도 개발한다. 실제 운영 API·DB·배포·Git Push는 기존 승인 범위 준수.

기술 자산: CP0 Git 트리에서 `docs/reference/api/`의 쿠팡·네이버 참고자료 총 7개, `data/synthetic/`의 ProductsDB 스키마 1개, 시험 코드와 합성 생성 스크립트 존재를 확인했다(2026-12-16). API 자료의 현재 유효성 및 개별 파일의 전체 민감정보 검사는 별도 구현 단계에서 확인한다. `docs/qa/phase_b2_r5/ORDER_DDL_SCHEMA6_PROPOSAL.sql`, `docs/qa/ledger_v0_2/GOLDEN_VECTORS.json`, `docs/qa/ledger_v0_2/OPS_SCHEMA4_PROPOSED.sql`, `docs/qa/ledger_terminal_anchor_proposal/TERMINAL_ANCHOR_VECTORS.json` 등 기존 테스트가 읽는 기술 자산은 지침서와 구분하여 유지한다. 원래 입력 매핑 자료를 합성 자료로 간주하거나 자동 업로드하지 않는다. 중복 지침은 더 이상 적용하지 않으며, 이전 계약 원문은 CP0 Git 이력 및 기존 누적본에 보존한다. 구형 문서의 실제 삭제는 참조 의존 확인 후 진행하며 이번 문서 변경으로는 삭제하지 않는다.

CP1 필수 종단·규모 시험: 계정별/통합 조회와 종이 출력, 동일일 중복 Day Start, 이전 OPEN과 오늘 정상 업무 공존, 실제 충돌 배송만 보류, 번호 경계 및 실패 재개, 동일 주문 100회 반복(전체 문서 추가 0, 동일 변경 이벤트 0), 부분/역순/새 필드/배열/주문키 없는 업무 정보 보존, 필수 범위 실패·저장 실패·프로세스 중단, 실제 DB/WAL 및 checkpoint 후 크기, 1,000/5,000건 처리시간·데이터 추출. API 네트워크와 내부 시간 구분, 정상 변경 이벤트/경량 실행 기록의 증가량 구분. 합성 Linux와 실제 Windows 별도 보고. 이전 P2 수치와 업무 범위가 다르면 직접 배수 비교 금지. 기존 시험을 임의 삭제/완화하지 않고, 이전 기술 구조 전용 검증을 새 구현의 필수 구조로 강제하지 않는다.

## 8. 승인·감사 및 현재 상태

사용자 전달 독립검토 결과(2026-12-16): R2 전체 제품 설계 방향 PASS. 전체 API 업무 응답 보존 및 범용 데이터 활용 설계 적절, 전체 재작성 차단 결함 없음. 실제 CP1 구현 결과를 다음 본 검증 대상으로 하고 표준 SQLite·기존 업무 자산 재사용·과잉 보호 계층 금지를 적용. 이 판정은 제품 구현/배포 승인이나 이후 교정 사항의 PASS가 아니다.

### D0 독립검토 원문 (사용자 전달, 2026-12-16)

> D0 단일 개발 기준 독립검토 결과
>
> 판정: CONDITIONAL_PASS
>
> 현재 PROJECT_STATUS.md를 신규 C안의 단일 개발 기준 문서로 채택하는 방향에 동의한다.
>
> 기존 업무 식별번호, Session·Run 교정, 독립 정상 업무의 계속 처리 및 전체 최신 주문 정보의 단일 DB 관리 방향은 적절하다.
>
> 전체 설계 재작성이나 추가 종합 설계감사는 요구하지 않는다.
>
> 다만 기존 DATA_HANDLING의 호출별 원본 파일 보존 정책을 대체하는 사항은 사용자 승인을 받아야 한다.
>
> 변경의 핵심은 모든 수신 업무 필드를 포함하는 최신 주문 문서와 필요한 업무 이력을 DB에 보존하되, 동일 응답의 전체 복제 및 모든 과거 HTTP 응답의 영구 보존은 요구하지 않는 것이다.
>
> 이 변경이 승인되면 D0를 종료하고 CP1 개발에 착수할 것을 권고한다.
>
> 개발 적용 기준
>
> - 기존 확정 업무 규칙 및 필수 보호 목적 유지.
> - 동일 주문 및 동일 응답의 불필요한 중복 저장 금지.
> - 신규 필드, 부분 응답, 최신성, 배열, 주문키 없는 업무 정보의 정확한 저장.
> - 저장 실패 및 프로세스 종료에 따른 미반영 데이터의 안전한 복구.
> - 이전 미해결 업무 때문에 독립 정상 업무를 일률적으로 차단하지 않음.
> - 실제 업무 기능과 연결되는 DB 구조부터 구현.
> - CP1-a에서 미래 단계의 모든 저장 기능이나 보호 구조를 선행 완성하지 않음.
> - 기존 원장·다중 권위·반복 Replay 등 불필요한 자체 보호 구조 미승계.
> - 실제 업무 처리시간 및 DB 증가량 확인.
> - 기존 운영 DB, 실제 API 쓰기 및 배포에 대한 승인 정책 유지.
>
> 다음 독립검증은 실제 CP1 구현 결과를 대상으로 수행한다.
>
> 이번 판정은 개발 기준의 적절성에 한정되며 신규 제품의 구현 완료나 운영 배포 승인이 아니다.

**사용자 승인 기록(2026-12-16):** 기존 호출별 원본 파일 누적 보존 정책을 폐기하고 모든 API 업무 정보를 DB에 저장·갱신하며 필요한 변경 이력만 누적하는 변경에 대한 명시적 승인 질문에 사용자가 “좋아”라고 답변. D0 CONDITIONAL_PASS의 조건 해소 및 설계 승인 종료. 감사 원판정은 변경하지 않으며 추가 종합 설계감사는 요구하지 않는다. 다음 독립검증은 실제 CP1 구현 결과 대상. GitHub 중심 누적 방식에도 사용자가 동의했다. 개별 Git Push/운영 쓰기/배포 승인 정책은 변경하지 않는다.

미확정: 같은 날 CLOSED 뒤 신규 주문/재진입 및 새 F, 채널별 최신 실제 조회범위/외부 ID·쓰기 배치·클레임 계약, 실제 한진 파일 필수열/매칭 및 중량 상한, DB 물리 저장 형식·미반영 발견 영속화·복구 및 권위/잠금/백업 상세 교체, 보존기간/자동삭제/접근권한, 구체 리포트 출력/UI/성능 SLA. 기존 계약/명세에서 확인 가능한 사항은 개발팀이 해결하고 실제 업무 결정만 사용자에게 질문한다.

조사 한계: 이전 조사에서 5,205개 고유 텍스트 자동 검색 및 주요 업무 계약 대조를 수행했으나 모든 원문 조항·감사 반례의 전수 의미 대조는 완료되지 않았다. 이번 통합은 실제 기존 R2·교정안·96개 추적표와 번호 정책/CORE-02 원문을 직접 읽어 작성하였다. 기존 자료 미검증 항목을 PASS로 승격하지 않는다. 이전 CP1.1은 전체 설계 미반영으로 보류. 신규 제품 구현/실행시험/독립검증/운영 DB/API/Git 변경 0. 이번 D0 승인본은 문서 갱신만 수행했다. CP0 원격 Git 트리 조회는 완료했으나 D0의 사용자 PC/원격 반영, 커밋/태그 및 기존 파일 삭제는 미실시. CP1 구현/시험 및 DummiFyle 연동은 미실시.
## 9. Option C (`practical_core`) CP1~CP6 준비 구현 및 합성 검증 이력 (2026-12-16)

신규 C안(`rebuild/practical-core`)의 실용 코어 패키지를 기존 레거시 소스 무수정·외부 런타임 의존성 0개(Python 표준 라이브러리 전용)·DummiFyle 런타임 의존성 0개 원칙으로 격리 구현하고, Linux 합성 환경에서 CP1~CP6 준비 단계 단위·종단·규모 시험을 완료했다.

### 9.1 구현 모듈 (`src/logistics_core/practical_core/`, 17개 파일)

- **CP1 (저장·번호·수집·포장·체크리스트)**: `schema.py` (Schema v3), `db.py` (`OperationsDB`), `allocator.py` (`IdentifierAllocator`), `order_store.py` (`OrderDocumentStore`), `work_log.py` (`WorkLogger`, 인라인 비밀값 마스킹 포함), `sync_service.py` (`ChannelSyncService`), `packing_service.py` (`plan_deliveries_for_orders`, 기존 `product_packing.plan_delivery` 재사용), `checklist.py` (`build_checklist`, `render_checklist_text`)
- **CP2 (공통 P/F 마감·발주확인·한진 양식)**: `close_service.py` (`CloseService`, 0건 Run 금지 `S08`, 중복 동결 방지 `S03`, 잠금 밖 외부 확인·GET 대사 `C14`, 동일 `work_code` `E02` 재개 `S09`, 출고 전 취소 동일 Run 정정 `C05`), `hanjin_export.py` (`export_hanjin_csv`, 안심번호 우선 `C11`, 임시 파일→원자적 공개)
- **CP3 (송장 가져오기·대표송장·일괄등록·불변 출고이력)**: `invoice_service.py` (`InvoiceService`, 10/12 ASCII 숫자·중복 검사 및 숫자 최대 원문 대표송장 `C12`, `(run_id, revision_no, delivery_key, box_seq)` 엄격 대사 `C13`, 미완성 다박스 보류와 독립 배송 진행, `BATCH_REGISTERED` vs `EXTERNAL_MANUAL` 대사 `C14`, `NONE_TRACKING` 완료 위장 차단 `C15`, 사후 반품 시 과거 출고 이력·수량 불변 보존 `C08`/`§5`)
- **CP4 (운영 안전·동시성·백업·복원·재시도)**: `ops_safety.py` (`RuntimeOwnerLock` `fcntl`/`msvcrt` `O06`, `verify_sqlite_db_integrity`, SQLite 온라인 백업+SHA-256 매니페스트 `O07`, 비활성 복원 후보 검증 스테이징 `O08`, `execute_bounded_http` 재시도 예산 `Q11`/`Q12`/`Q14`)
- **CP5 (다지표 리포트·범용 필드 추출·로컬 직원 UI)**: `reporting.py` (`build_operational_report`, `extract_orders_rows`, `export_extracted_orders_csv` `[UNCOLLECTED]` 표기), `staff_ui.py` (`StaffAppServer`, `127.0.0.1` 전용, 실시간 한국어 `GENERAL` 로그·`IMPORTANT_NOTICE` 분리, `/api/overview`, `/api/extract`)
- **CP6 준비 (무의존 CLI 및 종단/규모 검증)**: `cli.py`, `__main__.py` (`python -m logistics_core.practical_core` — `serve`, `report`, `extract`, `backup`, `benchmark`)

### 9.2 Linux 합성 환경 검증 결과 (2026-12-16, Python 3.11.2)

- **단위·종단·회귀 시험**: 총 **57/57 PASS** (`5.569s`)
  - 기존 회귀: `test_core_identifiers.py` (27/27 PASS, 변경 0)
  - 신규 시험: `test_practical_core_cp1a.py` (8), `test_practical_core_cp1b.py` (5), `test_practical_core_cp1cd.py` (2), `test_practical_core_cp2.py` (4), `test_practical_core_cp3.py` (3), `test_practical_core_cp4.py` (4), `test_practical_core_cp5.py` (2), `test_practical_core_cp6_readiness.py` (2)
- **합성 규모 계측 (Linux VM, Schema v3, `O12` 기준 별도 보고)**:
  - **1,000건 업서트**: `0.635s` | checkpoint 전 `DB 888,832 B / WAL 4,148,872 B` → `PRAGMA wal_checkpoint(TRUNCATE)` 후 `DB 946,176 B (~924 KB) / WAL 0 B`
  - **5,000건 업서트**: `3.351s` (`1,492.1 orders/s`) | checkpoint 전 `DB 4,816,896 B / WAL 4,140,632 B` → checkpoint 후 `DB 4,894,720 B (~4.67 MB) / WAL 0 B`

### 9.3 Windows PC 실환경 CP6 최종 완료 체크리스트 (미완료 · 사용자 PC 수행 필요)

아래 항목은 Linux 합성 환경에서 대체할 수 없으며, 실제 Windows PC 환경 및 사용자 승인 절차에서 직접 확인해야 한다(`O10`, `O12`, `O13`).

1. **Windows 환경 회귀 및 파일 잠금 검증**: Windows PowerShell에서 `python -m unittest` 57개 전체 통과 및 `msvcrt` 기반 `RuntimeOwnerLock`·SQLite WAL/busy_timeout 실동작 확인
2. **Windows 실환경 5,000건 계측**: `python -m logistics_core.practical_core benchmark --orders 5000` 실행 후 Windows NTFS 기준 처리시간 및 checkpoint 후 DB/WAL 크기 기록
3. **실제 한진 양식·채널 API 계약 대조 (`C11`, `C16`)**: 현행 쿠팡/네이버 공식 명세·실제 한진 업로드/결과 파일 필수 열·중량 상한·클레임 상태 매핑 최종 확인
4. **로컬 직원 UI 및 백업/복원 스테이징 점검**: `python -m logistics_core.practical_core serve --db <local_test.db>`로 브라우저 실동작, 한국어 실시간 로그, CSV 추출, 온라인 백업 확인
5. **실제 운영 DB 반영·실API 쓰기·Git Push**: 위 항목 확인 및 제한 독립검증 완료 후 사용자 별도 승인 하에 진행 (현재 시점 운영 DB 변경 0, 실API 쓰기 0, Git Push 0)
### 9.4 독립검토 R3 결함 수정 (F01~F05, 2026-12-16)

독립검토에서 재현된 업무 결함 5건(F01~F05)을 과잉 보호 계층 없이 일반 업무 조건 검사·정확한 식별 병합·SQLite 조회로 수정하고, 5건 각각의 반례 회귀 시험(`tests/unit/test_practical_core_r3_fixes.py`)을 추가했다.

- **F01 (HIGH) — 타 계정 송장등록·마감 재개 차단**: `invoice_service.py`(`register_invoices_for_run`, `resume_invoice_registration`) 및 `close_service.py`(`resume_close_run`)에서 `close_runs -> sessions -> accounts/business_days`의 소유 계정 및 업무일을 검증하여 불일치 시 외부 호출 0회로 즉시 거부(`RUN_ACCOUNT_MISMATCH` / `RUN_WORK_DATE_MISMATCH`).
- **F02 (HIGH) — `confirm_fn=None` 가짜 발주확인 성공 제거**: `close_service.py`에서 `confirm_fn` 미전달 시 `SENT_CONFIRMED`/`COMPLETED` 기록 금지(`CONFIRM_CALLER_REQUIRED` 즉시 예외, Run/외부이력 생성 0). 합성 시험은 명시적 Mock 콜러를 전달하도록 통일.
- **F03 (HIGH) — DB 잔여 미처리 배송 기반 최종마감(F) 판정**: `close_service.py` `_evaluate_and_close_session_if_eligible`에서 호출자 전달 목록뿐 아니라 `orders` 테이블의 실제 미동결·비제외 배송 잔여 여부를 직접 조회하여 미처리 배송이 남아 있으면 빈 목록(`[]`) 호출 시에도 `CLOSED` 차단(`UNCLOSED_DB_DELIVERIES_N`).
- **F04 (HIGH) — 네이버 동일 `orderId` 복수 `productOrderId` 보존**: `sync_service.py`에서 `orderId`와 `productOrderId`가 함께 존재하는 네이버 응답(평면/중첩 `order`+`productOrder` 모두)을 `productOrders` 배열(`productOrderId` 키 병합)로 구조화하고 `packing_service.py`가 `productOrders` 각 항목을 독립 배송으로 계획하도록 수정. 실제 `NaverReads` 결합 시험으로 `orderId=123` 하위 `456`(수량 2)·`789`(수량 3) 모두 보존 확인.
- **F05 (MEDIUM) — UTC 정규화 시각 비교 및 수취인 주소·연락처 그룹 원자 갱신**: `order_store.py` `_is_newer_or_equal`을 `datetime.fromisoformat` UTC 정규화 비교로 변경하고, 신규 수취인 주소/연락처 갱신 시 수취인 그룹(`DEFAULT_RECEIVER_GROUP_KEYS`)을 원자 교체하여 구 연락처가 신 주소에 잔존하지 않도록 수정.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-16)**: 총 **62/62 PASS** (`5.756s` — 기존 식별번호 27 + CP1~CP6 30 + R3 반례 5) | 5,000건 합성 저장 `3.388s` (`1,475.8 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실제 운영 완성 과제 (미완료 명시)**: 실제 쿠팡/네이버 HTTP·인증 어댑터 연결, 실제 한진 양식 호환 검증, 직원 실행형 GUI(조회·마감·송장등록 버튼 워크플로우), Windows 실환경 종단시험 및 사용자 승인 후 운영 반영/Git Push.

### 9.5 쿠팡·네이버 실어댑터 및 실행형 로컬 직원 워크스테이션 구현 (2026-12-16)

독립검토에서 지적된 남은 실무 연결 과제 중 **실제 쿠팡·네이버 채널 어댑터**와 **실행형 직원 워크스테이션 GUI**를 무의존(Python 표준 라이브러리 전용) 구조로 구현하고 합성 HTTP 종단시험으로 검증했다.

- **실제 쿠팡·네이버 채널 어댑터 (`channel_adapters.py`)**:
  - **쿠팡 (`CoupangChannelAdapter`)**: 표준 라이브러리 `hmac`/`hashlib` 기반 공식 CEA 서명(`sign_coupang_cea_header`), 기존 `CoupangReads` 기반 주문 조회·`shipment()` GET 대사, 공식 발주확인(`PATCH /v2/providers/openapi/apis/api/v4/vendors/{vendorId}/ordersheets/acknowledgement`) 및 송장등록(`POST /v2/providers/openapi/apis/api/v4/vendors/{vendorId}/orders/invoices`) 어댑터 연결.
  - **네이버 (`NaverChannelAdapter`)**: Bearer 토큰 인증, 기존 `NaverReads` 기반 주문 조회·`details()` POST 조회 대사, 공식 발주확인(`POST /v1/pay-order/seller/product-orders/confirm`, 30건 단위 청크) 및 발송처리(`POST /v1/pay-order/seller/product-orders/dispatch`, 30건 단위 청크) 어댑터 연결.
  - **안전장치 및 재시도 (`O10`, `Q11`, `Q12`, `Q14`)**: `allow_live_writes=False` 기본 강제(`LiveWriteNotApprovedError`로 실외부 쓰기 원천 차단, 승인 후 명시적 활성화 필요), 유한 HTTP 재시도 예산(`ops_safety.py`) 적용, UNKNOWN 응답 시 재전송 대신 GET/DETAILS 대사 우선.
- **실행형 로컬 직원 워크스테이션 GUI (`staff_ui.py`)**:
  - 기존 조회 전용 대시보드에 `StaffWorkflowController` 및 실행형 HTTP 엔드포인트 7종 추가:
    - `POST /api/actions/day_start` (당일 시작 / 주문조회 `Q`)
    - `POST /api/actions/checklist` (상품 매핑·포장 계획·체크리스트 생성)
    - `POST /api/actions/close` (부분마감 `P` / 최종마감 `F` + 발주확인)
    - `GET /api/actions/hanjin_csv` (한진택배 CSV 즉시 다운로드)
    - `POST /api/actions/import_hanjin` (한진 결과 송장 CSV/JSON 가져오기)
    - `POST /api/actions/register_invoices` (채널 송장등록 배치 실행)
    - `POST /api/actions/backup` (SQLite 온라인 백업 실행)
  - 로컬 전용(`127.0.0.1` / `localhost` 바인딩 강제), 한국어 5단계 운영 툴바 + 실시간 일반 로그/중요 알림 분리 패널 유지.
- **검증 결과 (Linux Python 3.11.2, 2026-12-16)**:
  - **전체 시험**: **65/65 PASS** (`6.259s` — 기존 식별번호 27 + CP1~CP6 30 + R3 반례 5 + 어댑터/실행형 GUI 종단시험 3)
  - **합성 규모 계측**: 1,000건 `0.654s` (`DB 946,176 B / WAL 0 B`), 5,000건 `3.371s` (`1,483.3 orders/s`, `DB 4,894,720 B / WAL 0 B`)
- **남은 실환경 확인 범위 (미완료 명시 — Windows PC·실계정 필요)**:
  - 실제 쿠팡·네이버 운영 API 키/토큰 실통신 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 최종 검증 (`C11`)
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작) 검증 (`O12`, `O13`)

### 9.6 독립검토 R4 결함 수정 (F05 잔여, F06~F08) 및 실행 경로·복구 연결 (2026-12-16)

독립검토 R4에서 재현된 결함 4건(F06, F07, F08, F05 잔여)과 핵심 업무 연결 공백을 과잉 보호 계층 없이 수정하고, 반례 회귀 시험(`tests/unit/test_practical_core_r4_fixes.py`, 5건)을 추가했다.

- **F06 (HIGH) — CLI 실제 실행 경로에 업무 컨트롤러·ProductMaster·어댑터 연결**: `cli.py`에 `ConfigProductMasterRepo` 및 `build_staff_server_from_cli()`를 추가하여 `python -m logistics_core.practical_core serve --db ... [--config ...]` 실행 시 항상 `StaffWorkflowController`를 연결(`workflow_enabled=True`, HTTP 503 `WORKFLOW_NOT_ATTACHED` 제거). `--allow-live-writes` 미지정 시 `allow_live_writes=False` 유지(`O10`).
- **F07 (HIGH) — 반복 주문조회(`Q`) 함수명 불일치 수정 및 마감 전 최신 상태 조회 연결**: `staff_ui.py`의 `run_query_sync` 오타를 `run_query_q`로 수정하여 반복 조회 `Q` 정상 실행. 또한 `execute_close(..., refresh_before_close=True)`에서 마감·발주확인 직전 최신 채널 조회 `Q`를 자동 수행하도록 연결.
- **F08 (HIGH) — 외부 API HTTP 200 업무 실패 오판 제거**: `channel_adapters.py`에 `_parse_coupang_mutation_response()`와 `_parse_naver_mutation_response()`를 추가하여 HTTP 200이라도 쿠팡 `responseList[].succeed == False` / `responseCode != 0`, 네이버 `failProductOrderInfos` / `successProductOrderIds` 누락 시 `FAILED`로 판정하고, 모호한 200 응답은 `UNKNOWN`으로 처리하여 사후 대사로 넘기도록 수정.
- **F05 잔여 (MEDIUM) — 중첩 수취인/배송지 객체 일관성 및 이력 보존**: `order_store.py`에서 `receiver`, `shippingAddress`, `deliveryAddress`, `overseaShippingInfoDto` 등 중첩 객체 및 배열 내부 객체 병합 시에도 수취인 그룹 원자 교체 규칙을 적용하여 구 연락처가 신 주소에 혼합되지 않도록 수정. 교체된 구 연락처는 `order_change_events` 불변 이력에 보존.
- **핵심 업무 연결 보강**: 쿠팡 다중 상태·클레임 조회(`fetch_orders_by_statuses`, `fetch_claims`), 네이버 변경분 조회(`fetch_changed_orders`), GUI 미확정 복구 엔드포인트(`POST /api/actions/reconcile_close`, `POST /api/actions/reconcile_invoices`) 연결.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-16)**: 총 **70/70 PASS** (`7.972s` — 기존 식별번호 27 + CP1~CP6 30 + R3 반례 5 + 어댑터/GUI 3 + R4 반례 5) | 1,000건 `0.666s`, 5,000건 `3.466s` (`1,442.6 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실환경 확인 범위 (미완료 명시 — Windows PC·실계정 필요)**: 실계정 API 키/토큰 실통신 및 `allow_live_writes=True` 승인 쓰기, 실제 한진 N-Focus 업로드/결과 파일 열 호환, Windows PC 실환경(`msvcrt` 잠금·NTFS 성능·브라우저 실동작).

### 9.7 독립검토 R5 결함 수정 (F08 잔여, F09~F12, 2026-12-16)

독립검토 R5에서 재현된 결함 5건(F08 잔여, F09, F10, F11, F12)을 과잉 보호 계층 없이 일반 업무 조건 검사 및 3-값 대사 상태 구분으로 수정하고, 반례 회귀 시험(`tests/unit/test_practical_core_r5_fixes.py`, 5건)을 추가했다.

- **F08 잔여 (HIGH) — 타 배송번호 성공 응답 및 업무 결과 없는 `code=200` 오판 제거**: `channel_adapters.py`에서 요청 `shipmentBoxId`와 다른 응답 항목을 사용하는 단일 항목 폴백과, `data` 업무 결과 없는 단순 `{"code": 200}` 성공 폴백을 제거하여 요청 대상과 공식 성공 근거가 정확히 일치할 때만 `CONFIRMED`/`REGISTERED` 확정(불일치·누락 시 `UNKNOWN`).
- **F09 (HIGH) — 마감 전 최신 상태 조회 실패 반영**: `staff_ui.py` `execute_close()`에서 마감 전 조회 `Q`가 `FAILED`이면 발주확인 0회로 즉시 `HELD` 보류(`PRE_CLOSE_REFRESH_FAILED`), `PARTIAL`이면 이번 `Q`에서 최신 확인된 주문만 진행하고 미검증 주문은 보류.
- **F10 (HIGH) — 외부 대사 조회 실패 시 미확정 상태 유지(재전송 금지)**: `channel_adapters.py`, `close_service.py`, `invoice_service.py`의 대사 결과를 `적용 확인(True / CONFIRMED_OUR_INVOICE / EXTERNAL_MANUAL_DISPATCH)` · `미적용 확인(False / NOT_REGISTERED)` · `확인 불가(None / UNVERIFIABLE)` 3단계로 명확히 분리. 외부 대사 조회 실패(503/타임아웃/오류) 시 `UNKNOWN_PENDING_RECONCILE`를 그대로 유지하여 재개 시 중복 발주확인·송장등록을 원천 차단.
- **F11 (HIGH) — 대사 및 DB 변경 전 Run 소유 계정·업무일 선검증**: `close_service.py`(`reconcile_unknown_confirmations`) 및 `invoice_service.py`(`reconcile_unknown_invoices`)에 `expected_account_code`/`expected_work_date` 선검증을 추가하고 `staff_ui.py`에서 전달하여, 타 계정 복구 요청 시 외부 조회 0회·DB 변경 0건으로 즉시 거부(`RUN_ACCOUNT_MISMATCH`).
- **F12 (HIGH) — 설정 계정코드와 DB 계정코드·외부 판매자 ID 정확 일치**: `cli.py` `_ensure_account()`에서 `parse_identifier()`로 확정된 `account_no`를 추출해 정확한 `account_code`(예: 신규 DB에 `CP02` 설정 시 `CP01`이 아닌 `CP02`)로 등록하고 `external_seller_id`를 바인딩(기존 계정에 다른 판매자 ID 연결 시 `ACCOUNT_SELLER_MISMATCH` 거부).
- **추가 안정화**: `StaffAppServer.stop()`에서 백그라운드 스레드 미기동 시 `shutdown()` 데드락 방지.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-16)**: 총 **75/75 PASS** (`7.968s` — 기존 식별번호 27 + CP1~CP6 30 + R3 반례 5 + 어댑터/GUI 3 + R4 반례 5 + R5 반례 5) | 1,000건 `0.663s`, 5,000건 `3.359s` (`1,488.3 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실운영 완성 과제 (미완료 명시)**: 확정된 쿠팡 다중 상태·클레임 및 네이버 CHANGED/CONDITIONAL 전체 조회 계약의 GUI/Day Start 연결, 중앙 ProductMaster DB 실연계(현재 JSON 설정 어댑터), 네이버 토큰 자동 발급·갱신, 실제 한진 N-Focus 양식 호환 및 Windows PC 실환경 검증(`O10`, `O12`, `O13`).
### 9.8 네이버 토큰 자동 발급·채널 전체 조회 계약·중앙 ProductMaster.db 실연계 완료 (2026-12-16)

9.7에 남아 있던 소프트웨어 통합 공백 3종(네이버 OAuth2 토큰 자동 발급·갱신, 쿠팡·네이버 전체 조회 계약 GUI/Day Start 연결, 중앙 SQLite `ProductMaster.db` 실연계)을 구현하고 종단 시험(`tests/unit/test_practical_core_full_integration.py`, 3건)을 추가해 검증했다.

- **네이버 OAuth2 토큰 자동 발급·캐시·401 갱신 (`channel_adapters.py`)**: `sign_naver_oauth_secret()` 및 `NaverTokenManager`를 추가하여 `POST /v1/oauth2/token`(`client_credentials`, `type=SELF`)으로 토큰을 자동 발급·캐시(만료 60초 전 선제 갱신)하고, `NaverChannelAdapter`의 HTTP 401 응답 시 `token_manager.invalidate()` 후 1회 재발급·재시도하도록 연결. 테스트용 `signer_fn` 주입 지원 및 Windows 실환경 `bcrypt` 서명 호환.
- **쿠팡·네이버 전체 조회 계약 GUI/Day Start 연결 (`channel_adapters.py`, `staff_ui.py`)**:
  - `CoupangChannelAdapter.fetch_full_orders()`: 6대 발주 상태(`six_states`) + `CANCEL` 클레임 + `RETURN` 4상태(`RU`, `UC`, `CC`, `PR`) 총 11개 스트림 순차 수집.
  - `NaverChannelAdapter.fetch_full_orders()`: §8 표준 순서(`NV_CHANGED -> NV_DETAILS -> NV_CONDITIONAL`) 순차 수집.
  - `StaffWorkflowController.run_day_start_or_sync(..., scope="STANDARD"|"FULL")` 및 `POST /api/actions/day_start`에서 `scope="FULL"` 실행 지원.
- **중앙 SQLite `ProductMaster.db` 실연계 (`master_db.py`, `cli.py`)**: WAL 모드 `SqliteProductMasterRepo`(`pm_meta`, `pm_freight_contracts`, `pm_items`, `pm_pack_specs`, `pm_sales_products`, `pm_sales_components`, `pm_channel_sku_mappings`)를 신설하고, `cli.py --master-db`(미지정 시 `--db` 인접 `ProductMaster.db` 자동 탐지)로 `StaffWorkflowController`의 포장·체크리스트·마감 경로에 직접 연결.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-16)**: 총 **78/78 PASS** (`9.397s` — 기존 식별번호 27 + CP1~CP6 30 + R3 반례 5 + 어댑터/GUI 3 + R4 반례 5 + R5 반례 5 + 통합 계약 3) | 1,000건 `1.009s`, 5,000건 `3.331s` (`1,501.0 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실환경 확인 범위 (미완료 명시 — Windows PC·실계정 필요)**:
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 최종 검증 (`C11`)
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작) 검증 (`O12`, `O13`)
### 9.9 독립검토 R6 결함 수정 (F10 잔여, F13, F14, F15, 2026-12-17)

전체 통합 패치 독립 재검증에서 지적된 결함 4건(F10 잔여, F13, F14, F15)을 기존 Reader, 업무 서비스, SQLite 표준 읽기 전용 모드 및 확정 식별번호 체계를 활용해 수정하고 반례 회귀 시험(`tests/unit/test_practical_core_r6_fixes.py`, 3건)을 추가해 검증했다.

- **F10 잔여 (HIGH) — 쿠팡 상세조회 대사 시 Reader 검증 실패·대상 불일치·빈/실패 응답 차단 (`channel_adapters.py`)**: `_extract_verified_shipment_data()`를 도입하여 `rr.issues`의 치명적 검증 실패(`SHIPMENT_ID_MISMATCH`, `ORDER_ID_MISMATCH`, `INVALID_RESPONSE_SHAPE`, `API_*`/`HTTP_*`/`JSON_*`), `att.error`, 비-200 응답, `succeed=False` / `responseCode != 0`, 빈 `data`, 그리고 `shipmentBoxId` 누락·불일치 응답을 전부 무시하고 `None`/`UNVERIFIABLE`을 반환하도록 수정.
- **F13 (HIGH) — 직원 기본 실행 경로에 목적별 조회 계약 연결 (`channel_adapters.py`, `staff_ui.py`)**: `run_day_start_or_sync(..., scope="AUTO")` 기본값을 도입하여 `DAY_START`는 `FULL`(쿠팡 11스트림 / 네이버 `CHANGED->DETAILS->CONDITIONAL`), 반복 `Q`는 `INCREMENTAL`(쿠팡 `ACCEPT+INSTRUCT+CANCEL+RETURN_RU` / 네이버 `CHANGED->DETAILS`), 마감 전 조회(`execute_close`)는 `PRE_CLOSE`(쿠팡 `ACCEPT+CANCEL+RETURN_RU` / 네이버 `CHANGED->DETAILS`)를 실행하도록 연결(불필요한 전수 재조회 방지).
- **F14 (HIGH) — 중앙 `ProductMaster.db` SQLite 읽기 전용 강제 (`master_db.py`, `cli.py`)**: `SqliteProductMasterRepo(..., read_only=True)`에서 SQLite `file:...?mode=ro` (`uri=True`) + `PRAGMA query_only=ON`을 강제하고 쓰기 메서드 호출 시 `PermissionError("PRODUCT_MASTER_READ_ONLY")`를 발생시키도록 수정. `cli.py`에서 기존 중앙 `ProductMaster.db`가 존재할 때 JSON config로 덮어쓰지 않고 읽기 전용으로만 연결.
- **F15 (MEDIUM) — 다중 스트림 조회 시 단일 논리 `Q` 업무번호 및 `REQ001..REQnnn` 구분 (`sync_service.py`, `staff_ui.py`)**: `ChannelSyncService.run_multi_stream_sync()`를 추가해 1회의 `Day Start`/`Q`/`PRE_CLOSE` 실행당 논리 `Q` 업무번호는 1개만 발급하고 각 스트림/API 요청을 `allocate_request()`(`REQ001..REQnnn`)로 구분. `http_requests.status` CHECK 제약(`PENDING|SUCCESS|FAILED|UNKNOWN`) 준수.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-17)**: 총 **81/81 PASS** (`8.224s` — 기존 식별번호 27 + CP1~CP6 30 + R3 5 + 어댑터/GUI 3 + R4 5 + R5 5 + 통합 계약 3 + R6 반례 3) | 1,000건 `0.785s`, 5,000건 `2.423s` (`2,063.2 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실환경 확인 범위 (미완료 명시 — Windows PC·실계정 필요)**:
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 최종 검증 (`C11`)
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작) 검증 (`O12`, `O13`)
### 9.10 독립검토 R7 결함 수정 (F09 잔여, F10 잔여, F13 잔여, F15 잔여, F16, 2026-12-17)

R6 독립 재검증에서 지적된 잔여 결함 4건(F09, F10, F13, F15)과 신규 결함 1건(F16)을 기존 업무 서비스·Reader·SQLite 표준 기능만으로 수정하고 반례 회귀 시험(`tests/unit/test_practical_core_r7_fixes.py`, 4건)을 추가해 검증했다.

- **F09 잔여 (HIGH) — 마감 전 조회 `SUCCESS` 시에도 미관측 배송 선별 상세검증 (`staff_ui.py`, `channel_adapters.py`, `sync_service.py`)**: `execute_close()`에서 마감 전 조회가 `SUCCESS`더라도 이번 조회 `observed_order_ids`에 포함되지 않은 미동결 후보 배송만 골라 대상 상세조회(`CP_PRE_CLOSE_DETAIL` / `NV_PRE_CLOSE_DETAIL`)를 수행. 상세조회에서도 확인되지 않으면 해당 배송만 `HELD` 보류(`held_unverified_orders`)하고 최신 확인된 독립 정상 배송은 계속 발주확인 진행.
- **F10 잔여 (HIGH) — 송장 필드 미수신·출고 상태 송장 누락 시 `UNVERIFIABLE` 유지 (`channel_adapters.py`)**: `CoupangChannelAdapter.make_invoice_reconcile_fn()`에서 `invoiceNumber` 필드가 아예 없거나, 이미 출고 단계(`DEPARTURE`/`DELIVERING`/`FINAL_DELIVERY`)인데 송장이 비어 있는 경우 `NOT_REGISTERED`로 단정하지 않고 `UNVERIFIABLE`을 반환해 중복 송장등록을 차단(`ACCEPT`/`INSTRUCT`/`PAYMENT_COMPLETE` + 명시적 빈 송장일 때만 `NOT_REGISTERED`).
- **F13 잔여 (HIGH) — KST 업무일·고정 cutoff·checkpoint·5분 overlap·네이버 초기 10일 조회 연결 (`order_store.py`, `channel_adapters.py`, `staff_ui.py`)**: `order_store.get_checkpoint()`를 읽어 `compute_kst_cutoff()` 고정 KST cutoff 기준으로 네이버 최초 Day Start는 10일(24시간 청크 분할), 후속 `Q`/마감 전 조회는 `checkpoint - 5분 overlap` ~ `cutoff` 구간으로 조회하고 성공 시에만 `checkpoint_cursor` 전진. 쿠팡도 KST 업무일·checkpoint 날짜 범위 연계.
- **F15 잔여 (MEDIUM) — 마감 내부 조회의 단일 `P`/`F` 소속화 및 실제 HTTP `REQ`/`A` 추적 (`sync_service.py`, `close_service.py`, `staff_ui.py`)**: `execute_close()`가 마감 `P`/`F` 업무번호 1개만 먼저 발급해 내부 마감 전 조회·상세조회·발주확인을 모두 동일 `P`/`F` 업무 아래 실행(별도 `Q` 번호 미발급). `run_multi_stream_sync()`에서 실제 `ReadResult.attempts`마다 `allocate_request()`(`REQxxx`) + `allocate_http_attempt()`(`Axx`)를 기록하고 상태·HTTP 코드·오류 코드를 갱신.
- **F16 (HIGH) — 다중 스트림 조회 시 기타 API 업무 정보(`envelopes`) 보존 복원 (`sync_service.py`)**: `run_multi_stream_sync()`에서 누락됐던 `self.order_store.record_api_business_result()` 호출을 복원해 주문키 없는 응답 및 메타 정보를 전부 `api_business_results`에 저장.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-17)**: 총 **85/85 PASS** (`8.120s` — 기존 식별번호 27 + CP1~CP6 30 + R3 5 + 어댑터/GUI 3 + R4 5 + R5 5 + 통합 계약 3 + R6 반례 3 + R7 반례 4) | 1,000건 `0.460s`, 5,000건 `2.355s` (`2,123.3 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실환경 확인 범위 (미완료 명시 — Windows PC·실계정 필요)**:
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 최종 검증 (`C11`)
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작) 검증 (`O12`, `O13`)
### 9.11 독립검토 R8 결함 수정 (F09, F13, F15, F16, 2026-12-17)

R7 독립 재검증에서 F10은 최종 해소 확인되었고, 남은 반례 결함 4건(F09, F13, F15, F16)을 기존 업무 서비스·Reader·표준 SQLite 구조만으로 수정하고 반례 회귀 시험(`tests/unit/test_practical_core_r8_fixes.py`, 4건)을 추가해 검증했다.

- **F09 (HIGH) — 동일 주문 복수 배송(shipmentBoxId / productOrderId) 개별 최신 검증 (`sync_service.py`, `staff_ui.py`)**: `SyncOutcome`에 실제 배송 식별자 집합 `observed_delivery_keys`를 추가하고, `execute_close()`가 부모 `external_order_id`가 아닌 개별 `delivery_key` 단위로 마감 전 관측 여부를 판정하도록 수정. 동일 `orderId`의 배송 A·B 중 B만 목록 조회에서 관측된 경우 미관측 배송 A만 상세조회하며, 확인된 배송 B만 발주확인하고 미확인 배송 A는 `held_unverified_orders`로 보류.
- **F13 (HIGH) — 다중 청크 스트림 전체 성공 시에만 checkpoint 전진 + 스트림별 독립 checkpoint (`order_store.py`, `channel_adapters.py`, `sync_service.py`, `staff_ui.py`)**: `run_multi_stream_sync()`에서 청크 루프 도중 `update_checkpoint()`를 덮어쓰지 않고 스트림별로 모든 청크 결과를 집계해 **전체 청크가 `OK`일 때만** `checkpoint_cursor`를 전진(1번 청크 실패 + 2~10번 청크 성공 시 `PARTIAL` 유지, 커서 미전진). `order_store.list_checkpoints()`로 `NV_CHANGED`/`NV_CONDITIONAL` 및 쿠팡 각 스트림의 checkpoint를 독립 전달.
- **F15 (MEDIUM) — 실제 HTTP 재시도 시도(`A01`, `A02`, ...) 전수 기록 (`ops_safety.py`, `channel_adapters.py`, `sync_service.py`, `staff_ui.py`)**: `BoundedRetryResult.attempt_logs`에 각 시도별 `(attempt_no, status_code, outcome, error_code)`를 기록하고 어댑터 `_read_transport()` -> `consume_http_traces()` -> `run_multi_stream_sync()`로 전달해 503 후 200 재시도 성공 시 단일 `REQxxx` 아래 `A01(503, RETRYABLE_ERROR)`과 `A02(200, SUCCESS)`가 모두 `http_attempts`에 남도록 수정.
- **F16 (HIGH) — API 응답 최상위 미사용 배열 필드 보존 (`sync_service.py`)**: `_extract_orders_from_read_result()`에서 `not isinstance(v, list)` 일괄 필터를 제거하고 실제 주문 행으로 추출한 키(`data` 또는 `data.<list_key>` 등)만 제외한 나머지 최상위·중첩 필드(배열 포함)를 모두 `api_business_results`에 보존.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-17)**: 총 **89/89 PASS** (`8.530s` — 기존 식별번호 27 + CP1~CP6 30 + R3 5 + 어댑터/GUI 3 + R4 5 + R5 5 + 통합 계약 3 + R6 반례 3 + R7 반례 4 + R8 반례 4) | 1,000건 `0.477s`, 5,000건 `2.467s` (`2,027.1 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실환경 확인 범위 (미완료 명시 — Windows PC·실계정 필요)**:
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 최종 검증 (`C11`)
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작) 검증 (`O12`, `O13`)
### 9.12 독립검토 R9 결함 수정 (F09, F13, F16 원칙 완결, 2026-12-17)

R8 독립 재검증에서 F15까지 종결(F10·F14·F15 VERIFIED)되었고, 남은 3가지 핵심 업무 원칙(F09 마감 정보 충분성, F13 실패 구간 실질 복구, F16 배열 내부 미귀속 업무 정보 보존)을 새 테이블·원장·보호 계층 없이 기존 `query_checkpoints`·`api_business_results`·Reader·업무 서비스만으로 완결하고 반례 회귀 시험(`tests/unit/test_practical_core_r9_fixes.py`, 3건)을 추가해 검증했다.

- **F13 (HIGH) — 조회 실패 구간의 영속 보존 및 후속 `Q`/마감 전 조회 자동 복구 (`order_store.py`, `channel_adapters.py`, `sync_service.py`, `staff_ui.py`)**: `run_multi_stream_sync()`에서 각 청크의 실제 조회 기간을 추출해 미완료 실패 구간을 기존 `query_checkpoints.required_scope_json`의 `pending_failed_ranges`에 영속 저장하고, 해당 실패 구간이 성공 조회로 해소되기 전에는 스트림을 `OK`/`SUCCESS`로 처리하거나 커서를 전진시키지 않도록 수정. `staff_ui.py`가 `DAY_START`, 일반 `Q`, `PRE_CLOSE` 모두에서 `pending_failed_ranges`를 어댑터에 전달해 이미 성공한 중간 날짜를 중복 재조회하지 않고 **누락된 실패 구간 + 최신 증분 구간만** 정확히 복구.
- **F09 (HIGH) — 배송번호 관측과 마감 충분성(최신 상품 구성·상태 완결) 구분 (`sync_service.py`, `staff_ui.py`)**: `_is_close_sufficient_delivery()`를 도입해 단순 배송번호 존재(`observed_delivery_keys`)와 마감 가능 최신 정보 확보(`verified_delivery_keys`: 쿠팡 비어 있지 않은 `orderItems`+SKU+양수 수량+상태 / 네이버 `productOrderStatus`+품목+양수 수량 및 무결성 이슈 없음)를 분리. `execute_close()`가 `verified_delivery_keys` 기준으로 미확인·불완전 배송을 선별 상세조회하고, 상세조회에서도 확인되지 않으면 기존 DB 정보로 발주확인하지 않고 `HELD` 보류.
- **F16 (HIGH) — 주문키 없는 배열 내부 업무 정보 전수 보존 (`sync_service.py`)**: `_extract_orders_from_read_result()`에서 `rows` 배열 중 주문/배송 식별자가 없거나 비딕셔너리인 원소를 버리지 않고 `unattributed_rows`로 모아 기존 `api_business_results`에 저장(주문 문서 귀속 행 + `unattributed_rows` + `meta`로 수신 업무 정보 100% 보존).
- **재검증 결과 (Linux Python 3.11.2, 2026-12-17)**: 총 **92/92 PASS** (`8.536s` — 기존 식별번호 27 + CP1~CP6 30 + R3 5 + 어댑터/GUI 3 + R4 5 + R5 5 + 통합 계약 3 + R6 반례 3 + R7 반례 4 + R8 반례 4 + R9 반례 3) | 1,000건 `0.457s`, 5,000건 `2.357s` (`2,121.2 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **남은 실환경 검증 범위 (다음 단계 — Windows PC·실계정·한진 실파일 필요)**:
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 최종 검증 (`C11`)
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작) 검증 (`O12`, `O13`)
### 9.13 독립검토 R10 최종 결함 수정 (F13 조회 복구 전체 업무 계약 완결, 2026-12-17)

R9 독립 재검증에서 F09·F16이 종결(`VERIFIED`)되어 유일하게 남아 있던 F13(조회 복구 전체 업무 계약)을 새 테이블·원장·복구 엔진 없이 기존 `query_checkpoints`, `pending_failed_ranges`, `pending_discoveries`, Reader만으로 완결하고 회귀 시험(`tests/unit/test_practical_core_r10_fixes.py`, 3건)을 추가해 검증했다.

- **F13-① (유효 checkpoint 임의 절단 제거 — `channel_adapters.py`)**: `NaverChannelAdapter._resolve_nv_window()`에서 유효한 이전 `checkpoint_iso`가 있을 때 `default_lookback_days`(1일)로 강제 절단하던 로직을 제거해 3일 경과 후 일반 `Q`에서도 `checkpoint - 5분 overlap`부터 현재 `cutoff`까지 누락 구간 없이 24시간 청크로 전 구간을 조회.
- **F13-② (전체 스트림 미완료 실패 구간 복구 — `channel_adapters.py`)**: 일반 `Q` 및 `PRE_CLOSE`에서 `NV_CHANGED`뿐 아니라 `NV_CONDITIONAL`과 쿠팡 기타 스트림(`CP_LIST_*`, `CP_CLAIM_*`)의 `pending_failed_ranges`도 **실패한 정확 구간만** 선별 복구(이미 성공한 구간이나 실패 없는 스트림은 불필요하게 재조회하지 않음).
- **F13-③ (`pending_discoveries` 기반 미반영 상세조회 복구 — `channel_adapters.py`, `sync_service.py`, `staff_ui.py`)**: `run_day_start_or_sync()`가 열린 `pending_discoveries`를 읽어 어댑터에 전달하고, 네이버는 `NV_DETAILS` 배치에 자동 합류(쿠팡은 이미 관측된 건을 제외하고 `CP_RECOVERY_DETAIL` 호출). 상세조회 계열 discovery는 실제 충분한 상세 응답(`verified_delivery_keys`)으로 확인된 경우에만 `APPLIED` 처리.
- **F13-④·⑤ (실행 성공 vs 전체 필수 범위 완료 구분 및 독립 정상 업무 비차단 — `sync_service.py`, `staff_ui.py`)**: `SyncOutcome` 및 UI 응답에 `scope_complete`와 `remaining_pending_discoveries`를 노출하고, 계정에 미해소 실패 구간이나 미반영 발견이 남아 있으면 `SUCCESS` 대신 `PARTIAL`을 유지하되 확인된 독립 정상 배송의 마감·발주확인은 차단하지 않음.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-17)**: 총 **95/95 PASS** (`8.812s` — 기존 식별번호 27 + C안 65 + R10 F13 완결 3) | 1,000건 `0.468s`, 5,000건 `2.349s` (`2,128.4 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **다음 단계 (실환경 검증 — Windows PC·실계정·한진 실파일 필요)**:
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작, `O12`·`O13`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 검증 (`C11`)
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)
### 9.14 독립검토 R11 최종 잔여 결함 수정 (F13 스트림별 실제 성공 범위 기준 checkpoint 전진, 2026-12-17)

R10 독립 재검증에서 기존 F13 복구 반례 3건이 모두 `VERIFIED` 되었고, 마지막 1건의 잔여 결함(과거 실패 구간 복구 시 해당 스트림의 checkpoint가 현재 업무 전체 cutoff까지 과전진하는 문제)을 새 테이블·원장·엔진 없이 `sync_service.py` 1개 모듈 수정만으로 종결하고 회귀 시험(`tests/unit/test_practical_core_r11_fixes.py`, 2건)을 추가해 검증했다.

- **F13 최종 잔여 (HIGH) — 스트림별 실제 연속 성공 종료 시점까지만 checkpoint 전진 (`sync_service.py`)**: `_resolve_stream_checkpoint_cursor()`를 추가하고 `query_checkpoints.required_scope_json`에 스트림별 `max_succeeded_end`를 유지해, 과거 실패 구간만 복구한 스트림(예: 최초 Day Start 10:00 종료 후 12:00 일반 Q에서 과거 `NV_CONDITIONAL` 1번 청크만 복구, 또는 익일 Q에서 전일 쿠팡 `CP_LIST_FINAL_DELIVERY` 실패 구간만 복구)의 `checkpoint_cursor`가 현재 업무 cutoff(12:00 / 익일)로 과전진하지 않고 **실제 성공한 최대 종료 시점(10:00 / 전일)까지만** 전진하도록 수정. 다음 Day Start 시 `10:00 - 5분(09:55)`부터 누락 없이 조회.
- **재검증 결과 (Linux Python 3.11.2, 2026-12-17)**: 총 **97/97 PASS** (`8.970s` — 기존 식별번호 27 + C안 68 + R11 반례 2) | 1,000건 `0.463s`, 5,000건 `2.362s` (`2,116.7 orders/s`), checkpoint 후 `DB 4,894,720 B / WAL 0 B`.
- **다음 단계 (실환경 검증 — Windows PC·실계정·한진 실파일 필요)**:
  - Windows PC 실환경(`msvcrt` 잠금, NTFS 5,000건 성능, 브라우저 실동작, `O12`·`O13`)
  - 실제 한진택배 N-Focus 업로드/결과 파일 열 호환성 검증 (`C11`)
  - 실제 쿠팡·네이버 운영 API 키/시크릿 실통신(`bcrypt` 설치 포함) 및 `allow_live_writes=True` 승인 쓰기 검증 (`O10`)

### 9.15 R11-O01 실시간 한국어 진행 로그 및 재실행 후 작업 이력 조회 보강

- **변경 목적 (O01)**: 기존 `WorkLogger`, `OperationsDB`(`work_executions`, `execution_attempts`), `StaffAppServer` 구조를 그대로 재사용하여 별도 로그 DB·엔진·중복 파일 없이 실시간 업무 진행 표시와 재실행 후 이력 조회를 보강함.
- **수정 모듈 (4개)**:
  1. `src/logistics_core/practical_core/work_log.py`: `ThreadingHTTPServer` 작업 스레드와 `/api/overview` 조회 스레드 간 동시성 안전을 위한 `threading.Lock` 및 `snapshot()` 추가.
  2. `src/logistics_core/practical_core/channel_adapters.py`: 쿠팡·네이버 전체 스트림 한국어 라벨(`_STREAM_KO_LABELS`), 선택적 `logger` 연동, `_read_transport()` 내 페이지 수신 건수(`(N건)`), 통신 지연/오류 재시도(`재시도 중 (N회차)`), 조회 실패(`IMPORTANT_NOTICE`) 실시간 출력 추가.
  3. `src/logistics_core/practical_core/sync_service.py`: `run_multi_stream_sync()` 내 DB 반영 시작 및 완료 요약(소요 시간 `초`, 반영/실패/미반영 건수, `GENERAL` vs `IMPORTANT_NOTICE` 분리) 추가.
  4. `src/logistics_core/practical_core/staff_ui.py`:
     - `StaffWorkflowController` 초기화 시 어댑터 `logger` 자동 바인딩.
     - 주문조회 시작·자동복구 포함, 포장·체크리스트 생성 및 보류 통지, 마감(P/F) 시작·미확인 배송 상세조회, 한진 CSV 생성 및 송장결과 반영·반려 통지 로그 추가.
     - `build_overview_payload()`에서 기존 `work_executions`·`execution_attempts` 테이블을 조회해 `logs.persisted_history` 반환(신규 테이블 0개).
     - `DASHBOARD_HTML`에 KST(`HH:MM:SS`) 시각 표시, 자동 스크롤, 작업 실행 중 1초 / 대기 시 3초 폴링, 재실행 직후 인메모리 로그가 비어 있을 때 DB 최근 작업 이력 표시 적용.
- **신규 단위 테스트**: `tests/unit/test_practical_core_o01_live_logs.py` (실시간 콜백 스트리밍, 503→200 재시도, 포장/보류, 마감, 한진 CSV/결과반영, 비밀값 마스킹, 재실행 후 DB 이력 조회, `/api/overview`·HTML 폴링 훅 검증).
- **검증 결과 (Linux Python 3.11.2, 합성 데이터 기준)**:
  - 전체 회귀시험: **99/99 PASS** (`test_core_identifiers.py` 27건 + `test_practical_core_*.py` 72건, 9.624초).
  - 합성 주문 저장 성능: 1,000건 `0.492초`, 5,000건 `2.294초` (`2,179.6 orders/s`, DB `4,894,720 B` / WAL `0 B`) — 성능 저하 없음.
  - 미검증 범위(동일): Windows PC 실환경 실행, 실 쿠팡/네이버 API, 실 한진 N-Focus 연동은 별도 현장 검증 필요.

### 9.16 R11-O01 잔여 2건 보완 (O01-01 송장등록·복구 진행 로그 / O01-02 이전 DB 이력 상시 표시)

- **수정 모듈 (2개, 신규 로그 DB·엔진·테이블 없음)**:
  1. `src/logistics_core/practical_core/invoice_service.py` (O01-01):
     - `_execute_invoice_intents()` 시작 즉시 `송장등록 시작`(또는 `송장등록 재개 시작`) 로그를 출력하고, 외부 호출 진행 중 1건·10건 단위(10건 이하 매 건) 진행 현황과 실패/미확정 즉시 `IMPORTANT_NOTICE`, 완료 요약(소요 시간 `초`)을 출력.
     - `reconcile_unknown_invoices()`에 미확정 송장 재확인 시작/완료 로그 추가.
  2. `src/logistics_core/practical_core/staff_ui.py` (O01-01, O01-02):
     - `reconcile_and_resume_close()` 및 `reconcile_and_resume_invoices()`에 복구·재개 시작/완료 로그 추가.
     - `DASHBOARD_HTML`에 별도의 상시 표시 영역(`#historyLogs`, `최근 DB 작업 이력 (프로그램 재실행 전후 유지)`)을 분리하여 신규 실시간 로그가 발생한 이후에도 이전 DB 작업 이력이 사라지지 않고 함께 유지되도록 수정.
- **검증 보강 (`tests/unit/test_practical_core_o01_live_logs.py`)**:
  - 외부 송장등록 호출이 차단(진행 중)된 상태에서 `/api/overview` 실시간 폴링으로 `송장등록 시작` 로그 수신 및 `persisted_history` 동시 유지 검증, 실패 후 `resume_invoice_registration` 재개 진행 로그 검증 추가.
- **검증 결과 (Linux Python 3.11.2, 합성 데이터 기준)**:
  - 전체 회귀시험: **100/100 PASS** (`test_core_identifiers.py` 27건 + `test_practical_core_*.py` 73건, 10.195초).
  - 합성 주문 저장 성능: 1,000건 `0.469초`, 5,000건 `2.378초` (`2,102.2 orders/s`, DB `4,894,720 B` / WAL `0 B`).
  - 미검증 범위(동일): Windows PC 실환경 화면 렌더링, 실 쿠팡/네이버 API, 실 한진 N-Focus 연동은 현장 검증 단계에서 확인 필요.

### 9.17 R11-O04 직원용 오류 로그 가독성 및 후속 조치 안내 보완

- **변경 목적 (O04)**: 별도의 오류 관리 시스템이나 신규 DB 없이 기존 `WorkLogger`(`message_ko`, `next_action_ko`, `details`)와 직원 화면(`DASHBOARD_HTML`)을 보강하여, 직원이 오류 원인·발생 계정·대상 업무·프로그램 처리 결과·권장 조치를 한국어로 즉시 이해하고 기술 정보와 구분할 수 있도록 개선함.
- **수정 모듈 (5개)**:
  1. `src/logistics_core/practical_core/work_log.py`: `STATUS_KO_MAP`, `status_label_ko()`, `explain_error_ko()` 추가 (인증 실패, 요청 제한 429, 통신/서버 오류 5xx, 상품 미등록/포장 불가, 한진 파일/반려, DB 저장/백업, 마감 전 미확인, 송장 미확정 등 주요 오류의 한국어 원인·권장 조치·자동 복구 가능 여부 반환).
  2. `src/logistics_core/practical_core/channel_adapters.py`: 조회 실패 `IMPORTANT_NOTICE`에 한국어 원인·자동 복구 기록 안내·`next_action_ko`·기술 `details` 분리 적용.
  3. `src/logistics_core/practical_core/sync_service.py`: `PARTIAL`/`FAILED` 요약을 한국어 상태(`부분 완료`/`실패`)와 기술 `details`로 분리.
  4. `src/logistics_core/practical_core/invoice_service.py`: 송장등록 `UNKNOWN`/`FAILED` 시 한국어 원인·보류 안내·`next_action_ko`·기술 `details`(배송번호·기술 상세) 분리 및 요약 로그 한국어 상태 적용.
  5. `src/logistics_core/practical_core/staff_ui.py`:
     - 체크리스트 보류 `guidance_ko`를 중요 통지 `next_action_ko`와 화면 배너에 직접 표시하고, 마감·한진·복구·백업·DB 이력 오류에도 `next_action_ko`와 `details` 연결.
     - `DASHBOARD_HTML` 중요 통지를 카드 형태로 개편하여 발생 계정·업무·시각·`자동 복구 대상`/`직원 조치 필요` 배지·`권장 조치`·접이식 `기술 정보 보기`로 구분 표시.
     - `runAction()`·`runChecklist()` 결과 배너에서 raw JSON 원문 기본 출력을 제거하고, HTTP 200 여부와 실제 업무 상태(`완료`/`부분 완료`/`보류`/`실패`)를 구분한 한국어 요약 + 접이식 `기술 응답 보기`로 전환.
- **검증 결과 (Linux Python 3.11.2, 합성 데이터 기준)**:
  - 전체 회귀시험: **101/101 PASS** (`test_core_identifiers.py` 27건 + `test_practical_core_*.py` 74건, 10.244초).
  - 합성 주문 저장 성능: 1,000건 `0.475초`, 5,000건 `2.468초` (`2,025.8 orders/s`, DB `4,894,720 B` / WAL `0 B`).
  - 미검증 범위(동일): Windows PC 실환경 브라우저 화면 렌더링 및 실 운영 API 오류 상황 확인은 현장 검증에서 확인 필요.

### 9.18 R11-O04 잔여 3건 보완 (O04-01 공통 예외 안내 / O04-02 REJECTED·통신단절 / O04-03 복구·재개 버튼 연결)

- **수정 모듈 (2개, 신규 DB·오류 프레임워크 없음)**:
  1. `src/logistics_core/practical_core/work_log.py`: `STATUS_KO_MAP`에 `REJECTED -> 반려` 추가, `explain_error_ko()`에 어댑터 미연결(`NO_ADAPTER_CONFIGURED`), 알 수 없는 계정(`UNKNOWN_ACCOUNT_CODE`), 상품 마스터 미연결(`PRODUCT_MASTER_NOT_CONFIGURED`), 실운영 쓰기 승인 비활성화(`LIVE_WRITE`) 안내 추가.
  2. `src/logistics_core/practical_core/staff_ui.py`:
     - **O04-01**: `do_POST` 및 `do_GET /api/actions/hanjin_csv` 공통 예외 처리에 `explain_error_ko()`를 적용해 한국어 `error_ko`·`next_action_ko`를 응답에 포함하고, `WorkLogger`에 `IMPORTANT_NOTICE`를 함께 기록.
     - **O04-02**: `DASHBOARD_HTML` 결과 배너에서 `REJECTED`를 오류(`st-err`, 한국어 `반려`)로 분류하고, 로컬 서버 통신 단절(`catch`) 시 `'실행 중...'` 상태로 남지 않고 임의 재전송 금지·상태 재확인 안내를 표시.
     - **O04-03**: `recent_runs`에 `account_code`를 포함하고 `#runsTable` 각 Run 행에 `마감 재확인·재개`(`/api/actions/reconcile_close`) 및 `송장 재확인·재개`(`/api/actions/reconcile_invoices`) 버튼을 직접 연결.
- **검증 결과 (Linux Python 3.11.2, 합성 데이터 기준)**:
  - 전체 회귀시험: **102/102 PASS** (`test_core_identifiers.py` 27건 + `test_practical_core_*.py` 75건, 11.037초).
  - 합성 주문 저장 성능: 1,000건 `0.518초`, 5,000건 `2.526초` (`1,979.5 orders/s`, DB `4,894,720 B` / WAL `0 B`).
  - 미검증 범위(동일): Windows PC 실환경 브라우저 화면 및 실 운영 API 오류·복구 동작은 현장 검증 단계에서 확인 필요.

### 9.19 Windows 실환경 첫 시험에서 확인된 SQLite 파일 핸들 해제 수정

- **원인**: `src/logistics_core/practical_core/db.py`의 `__init__`, `verify_schema_version`, `checkpoint_wal`에서 `with self.connect(...) as conn:`을 사용해 Python `sqlite3` 특성상 커밋만 수행되고 `conn.close()`가 호출되지 않았음. Linux에서는 열린 파일 삭제가 허용되어 드러나지 않았으나, Windows에서는 `PermissionError: [WinError 32]` 파일 잠금이 발생함.
- **수정 (2개 모듈)**:
  1. `src/logistics_core/practical_core/db.py`: `__init__`·`checkpoint_wal`에 `try/finally: conn.close()` 명시, `verify_schema_version`이 `read_connection()` 사용, `PRAGMA journal_mode = WAL`은 초기화 시 1회 설정으로 정리(매 연결 시 불필요한 헤더 잠금 제거), 읽기 전용 URI를 `as_uri()`로 Windows 경로 안전화.
  2. `src/logistics_core/practical_core/ops_safety.py`: 무결성 검증 읽기 전용 URI를 `as_uri()`로 Windows 경로 안전화.
- **검증**: Linux 전체 회귀시험 102/102 PASS, 연결 종료 후 WAL 자동 정리(`wal=0B`) 확인. Windows PC에서 재검증 진행.

### 9.20 Windows 실환경 SQLite WAL 재사용(`keep_open`) 성능 개선 및 마지막 테스트 핸들 수정

- **원인**:
  1. `tests/unit/test_practical_core_cp1a.py:73`에서 `with self.db.connect() as conn:` 사용으로 1건의 `WinError 32` 잔존.
  2. 매 `upsert_order()`마다 단일 SQLite 연결을 열고 닫으면서 마지막 연결 종료 시마다 Windows NTFS에서 `-wal`/`-shm` 파일 생성·삭제 및 전체 체크포인트가 5,000회 반복되어 5,000건 기준 `109.167초` 소요.
- **수정**:
  1. `src/logistics_core/practical_core/db.py`: 스레드 로컬 기반 `keep_open()` 컨텍스트 매니저 추가 — 배치 처리 동안 단일 쓰기 연결을 재사용(트랜잭션 ACID/재시도 동작 동일)하고 블록 종료 시 반드시 `close()`.
  2. `src/logistics_core/practical_core/cli.py`, `tests/unit/test_practical_core_cp1a.py`: 대량 업서트 루프에 `keep_open()` 적용 및 테스트 73행 `write_transaction()` 전환.
- **검증 (Linux)**: 전체 회귀시험 **102/102 PASS** (`9.162초`), 1,000건 `0.055초`, 5,000건 `0.284초` (`17,596.3 orders/s`, `wal=0B`).

### 9.21 Live Polish + Single `.env` Auto-Load & Company Display Name
- **Live Naver pacing & log UX**: Added live-only `0.55s` (`1.1s` on retry) pacing in `NaverChannelAdapter` to avoid HTTP 429 bursts during 10-day Day Start; added diff-checked DOM updates (preserving text selection & scroll) and a 1-click `로그 복사` button in `staff_ui.py`.
- **Single `.env` auto-loading (`cli.py`)**: Pure-Python `.env` loader (`--env-file` or auto-detecting `.env`, DB sibling `.env`, or `../CompanyData/env/allenv.env`), supporting `COMPANY_NAME`, `COUPANG_DISPLAY_NAME`, `NAVER_DISPLAY_NAME`, and numbered multi-account keys (`CP02_*`, `NV02_*`) in one file.
- **Staff-friendly account label (`cli.py` + `staff_ui.py`)**: Formats `쿠팡01 회사상호명` / `네이버01 회사상호명` into `accounts.display_name` (refreshing existing DB rows on restart while keeping immutable `CP01`/`NV01` codes intact), displayed as `쿠팡01 회사상호명 [CP01]` in the workstation dropdown. Included `.env.example`.
- **Local Stored Orders Viewer (`staff_ui.py`)**: Added read-only `GET /api/orders` (account/status/search/pagination) and `GET /api/orders/detail` (parsed receiver/address/items + raw API JSON) with interactive dashboard table and detail panel (0 external API calls).
- **Live Naver KST Cutoff & Future-Checkpoint Self-Heal (`staff_ui.py`, `channel_adapters.py`, `sync_service.py`)**: Passed `now_kst=datetime.now(KST)` to `compute_kst_cutoff()` so same-day live queries never send future `23:59:59` `lastChangedFrom` (fixing live Naver HTTP 400 on incremental Q), and added automatic self-healing for any previously stored future checkpoint / `pending_failed_ranges`.
- **Naver 0-Row HTTP 200 Normalization (`channel_adapters.py`)**: Normalized Naver Commerce API's official 0-row HTTP 200 envelope (omitted/null `data`) and included `response_snippet` in HTTP error notices.
- **Legacy `ProductsDB.db` Read-Only Auto-Adapter (`master_db.py`, `cli.py`) & UI Clear Notices (`work_log.py`, `staff_ui.py`)**: Auto-detects `../CompanyData/database/ProductsDB.db` read-only (`?mode=ro`), mapping `item_code`, `item_alias`, `product_packs`, `full_box_packs`, `shipping_type` (`S`~`E`, default `C`), and `packing_group` directly into packing & checklist generation; added 1-click `통지 비우기` (`POST /api/notices/clear`).
- **Verification**: `107/107 PASS` (`80` practical_core + `27` identifiers).


### 9.22 R12 독립검증 필수 수정 (R12-F01~F03, keep_open) 및 체크리스트 알고리즘 전면 교정
- **R12-F01 (HIGH / M07)**: `LegacyProductsDbRepo`가 `is_active != 1` 비활성 상품을 정상 매핑하지 않고 `INACTIVE`로 반환해 보류(`HELD`) 처리하도록 교정 (`master_db.py`).
- **R12-F02 (HIGH / M11)**: `LegacyProductsDbRepo`에서 미등록 규격(`200×150×100mm`, `500g`, `PackSpec(1개)`) 임의 생성을 전면 제거하여 M11 기본 규칙(미등록 시 전체 수량 1박스)을 복원하고, 한진 계약 규격(`max_size_mm=1700`, `deduction_mm=100`, `default_band_code='C'`, `S~E` 구간)을 확정 규칙대로 일치시킴 (`master_db.py`).
- **R12-F03 (HIGH)**: 손상된 미래 체크포인트(`23:59:59`) 자동 교정 시 `cutoff - 5분`으로 단순 보정하지 않고, `work_executions`에서 `cutoff` 이하의 마지막 정상 완료(`SUCCESS`) `Q` 시각을 복구 기준으로 사용(없으면 채널 기본 lookback 전체 조회)하도록 수정 (`channel_adapters.py`, `staff_ui.py`).
- **SQLite 연결 재사용 실업무 경로 연결**: `sync_service.py`의 단일/멀티스트림 주문 저장 루프(HTTP 완료 후 DB 반영 구간)에 `with self.db.keep_open():` 적용.
- **포장 체크리스트 알고리즘 전면 교정 (10개 항목)**:
  1. 쿠팡·네이버 전체 활성 계정 통합 집계 기본 지원 (`account_code="ALL"`), 동일 계산 근거로 통합·채널별(`by_channel_rows`)·계정별(`by_account_rows`) 동시 산출 (`checklist.py`, `staff_ui.py`).
  2. 업무일(`work_date`) 기준 4종 유형 엄격 분리: `DAILY_CUMULATIVE`(당일 활성 마감 Run + 미마감 잔여), `UNCLOSED_REMAINING`(미마감 잔여 전용), `INCREMENTAL`(`(account_code, delivery_key)` + 품목/팩 버킷 단위 정확한 증감·감소/취소 계산, 동일 재조회 시 0박스, 타 계정 동일 배송번호 독립 처리), `FROZEN_CLOSE`(`run_deliveries.plan_snapshot_json` 기반 마감 확정 재출력, `REVISED_CANCELLED` 제외).
  3. 당일 미조회·실패·미반영/실패구간 잔존 계정을 `failed_or_missing_accounts`에 실제 연결하여 경고 표시.
  4. `packing_service.py`에 `ELIGIBLE_CP_STATUSES` / `ELIGIBLE_NV_STATUSES` 허용 목록 검증을 적용해 비허용·미확인 상태 주문을 `HELD` 처리.
  5. UI에 체크리스트 범위(전체 통합/선택 계정), 유형(당일 누적/회차별 증감/미마감 잔여/마감 확정), 마감 Run별 `확정 체크리스트` 재출력 버튼 추가.
- **검증 결과**: `test_practical_core_*.py` 86/86 PASS + `test_*identifier*.py` 27/27 PASS = 총 **113/113 PASS**. (누적 패치 ZIP은 기존 F02 기준 소스 위 적용용 패치이며, 단독 실행 전체본이 아님을 명시)


### 9.23 R12 2차 독립검증 잔여 3건 전면 교정 (순수 DB 기반 회차 증감 · 스트림별 10일 복구 · M03 원문 일치)
- **체크리스트 회차별 증감량 순수 DB 기반 재구성 (메모리 캐시 전면 제거)**:
  - `staff_ui.py`의 `_checklist_snapshots` 메모리 변수를 완전히 제거하여 체크리스트 생성·출력이 어떤 내부 상태도 변경하지 않는 순수 읽기 전용 연산이 되도록 교정.
  - `order_store.py`의 keyed-array 변경 diff에 `"old": old_val`을 함께 기록하여 `order_change_events`만으로 각 계정의 최신 `Q` 업무번호(`work_executions.work_id`) 실행 직전 주문 문서를 정확히 역산(`_build_prior_q_snapshot`)하고, `cr.work_id < latest_q_work_id` 마감 Run 스냅샷과 합산해 정확한 회차별 증감량을 산출.
  - 동일 Q 회차 재출력, 프로그램 재시작, `DAILY_CUMULATIVE` 선조회, `CP01`→`ALL` 범위 전환 모두 동일한 회차별 증감량을 일관되게 보장.
- **R12-F03 잔여 — 스트림별 정상 반영 범위 복구 및 10일 초기 계약 적용**:
  - 계정 전체 `work_executions` 조회를 제거하고, `query_checkpoints.required_scope_json.max_succeeded_end` 및 해당 스트림(`operation_name = s_name`)의 `api_business_results(ENVELOPE)` 기록 중 `cutoff` 이하의 정상 완료 시각만 독립 복구 (`staff_ui.py`).
  - 해당 스트림에 신뢰 가능한 정상 반영 근거가 없으면 1일 증분 Q로 성공 처리하지 않고 `FULL` 초기 조회 계약(네이버 `NV_CHANGED`/`NV_CONDITIONAL` 10일, 정상 커서가 있는 타 스트림은 기존 커서 유지)으로 복구.
- **M03 상품코드 원문 정확 일치 교정**:
  - `master_db.py`의 `LegacyProductsDbRepo`에서 `item_code` 및 조회 코드의 `.strip()` 정규화를 제거해 `" SKU "`와 `"SKU"` 불일치 시 보류(`HELD / NOT_FOUND`) 처리.
- **검증 결과**: `test_practical_core_*.py` **87/87 PASS** + `test_*identifier*.py` **27/27 PASS** = 총 **114/114 PASS**. (누적 패치 ZIP은 기존 F02 기준 소스 위 적용용 패치이며 단독 실행 전체본이 아님)


### 9.24 R12 v2 잔여 2건 종결 (Q 경계 엄격 분리 · recorded_at_utc 복구 금지)
- **체크리스트 Q 회차 경계 엄격 분리 (`staff_ui.py`)**:
  - `INCREMENTAL` 계산 시 비교 대상을 현재 최신 주문이 아니라 해당 계정의 최신 `Q` 완료 시점 상태(`work_id > latest_q_work_id` 제외, `cr.work_id <= latest_q_work_id`)와 직전 상태(`work_id >= latest_q_work_id` 제외, `cr.work_id < latest_q_work_id`)로 엄격 분리 (`_build_q_cutoff_state`).
  - `Q01(2박스)` → `Q02(3박스)` 이후 `P01` 마감 내부 조회에서 4박스로 변경되더라도 동일 `Q02` 체크리스트 재출력은 항상 `1박스`를 유지하고, `DAILY_CUMULATIVE`는 최신 `4박스`를 정확히 반영.
- **R12-F03 잔여 — 응답 저장 시각(`recorded_at_utc`) 복구 기준 사용 전면 금지 (`staff_ui.py`)**:
  - `_recover_trustworthy_stream_cursor`에서 `api_business_results.recorded_at_utc` fallback을 완전 제거.
  - 스트림별 명시적 조회 종료 범위(`max_succeeded_end`, `lastChangedTo`/`to`/`endDateTime`)가 `<= cutoff`로 확인되지 않으면 저장 지연 시각(예: 11:00)을 복구 기준으로 쓰지 않고 확정 초기 조회 계약(`FULL`, 네이버 10일)으로 안전 복구.
- **검증 결과**: `test_practical_core_*.py` **89/89 PASS** + `test_*identifier*.py` **27/27 PASS** = 총 **116/116 PASS**.


### 9.25 R12 v3 잔여 1건 종결 — Q 회차 완료 시점 체크리스트 결과 불변 저장
- **Q 회차 체크리스트 계산 결과 불변 저장 (`staff_ui.py`)**:
  - 신규 테이블·별도 엔진·전체 주문 중복 저장 없이 기존 `api_business_results` (`operation_name='CHECKLIST_Q_SNAPSHOT'`, `result_kind='BATCH_RESULT'`, `work_id`)에 각 Q 회차의 포장수요 요약 및 증감 버킷을 저장 (`_capture_q_checklist_snapshot`).
  - `run_day_start_or_sync`에서 Q 완료 직후 즉시 스냅샷을 저장하고, 동일 Q 회차의 `INCREMENTAL` 재출력 시에는 저장된 계산 결과만 그대로 사용 (`_build_saved_incremental_checklist`).
  - 별도 상품관리 작업에서 `ProductsDB.db`의 `full_box_packs` 등 포장 기준정보가 변경되더라도 완료된 과거 Q 회차(예: `Q02` 1팩×2박스)의 재출력 결과는 절대 변하지 않으며, 현재 작업량(`DAILY_CUMULATIVE` / `UNCLOSED_REMAINING`)은 변경된 최신 상품 기준정보로 정상 재계산되어 과거 재출력과 현재 작업량 재계산이 명확히 구분됨.
- **검증 결과**: `test_practical_core_*.py` **90/90 PASS** + `test_*identifier*.py` **27/27 PASS** = 총 **117/117 PASS**.


### 9.26 R12 v4 잔여 1건 종결 — Q 체크리스트 스냅샷 저장 실패 은폐 제거
- **체크리스트 스냅샷 저장 실패 은폐(`except Exception: pass`) 제거 (`staff_ui.py`)**:
  - `run_day_start_or_sync`에서 `_capture_q_checklist_snapshot` 실패 시 예외를 무시하지 않고:
    1. 이미 성공한 주문조회·DB 반영 결과와 체크포인트는 그대로 유지(외부 API 재호출 불필요).
    2. `work_executions.error_summary`에 `CHECKLIST_SNAPSHOT_FAILED` 마커를 영구 기록하고, `IMPORTANT_NOTICE` 중요 통지로 직원에게 명확히 경고.
    3. 응답에 `status='PARTIAL'`, `orders_sync_status=out.status`, `checklist_snapshot_saved=False`, `checklist_snapshot_error`를 명시 반환.
  - `_build_saved_incremental_checklist`에서 저장 실패 마커(`CHECKLIST_SNAPSHOT_FAILED`)가 기록된 Q 회차는 이후 변경된 상품 마스터로 임의 재계산하지 않고 `failed_or_missing_accounts` 경고로 안내하며, 현재 작업량 확인은 `DAILY_CUMULATIVE` / `UNCLOSED_REMAINING`으로 안전하게 제공.
- **검증 결과**: `test_practical_core_*.py` **91/91 PASS** + `test_*identifier*.py` **27/27 PASS** = 총 **118/118 PASS**.


### 9.27 R12 v5 잔여 1건 종결 — 출력 시점 과거 체크리스트 재계산 분기 및 실패 기록 의존 제거
- **출력 시점 재계산 분기 및 실패 기록 의존 전면 제거 (`staff_ui.py`)**:
  - `_build_saved_incremental_checklist`에서 저장된 `CHECKLIST_Q_SNAPSHOT`이 없으면 실패 마커 유무와 관계없이 출력 시점 재계산·저장을 일절 수행하지 않고, `failed_or_missing_accounts`에 `회차 체크리스트 저장 결과 없음 — 당일 누적 확인 필요` 경고만 명확히 표시.
  - `run_day_start_or_sync`의 불필요한 `work_executions.error_summary` 추가 쓰기도 제거하여 디스크 풀·DB 쓰기 장애로 실패 기록마저 저장되지 못한 채 재시작하더라도 과거 회차를 현재 상품 마스터로 임의 재계산하지 않음.
  - 정상 저장된 Q 회차 재출력, `DAILY_CUMULATIVE` / `UNCLOSED_REMAINING` 현재 작업량 계산, `FROZEN_CLOSE` Run 스냅샷 재출력은 모두 그대로 유지.
- **검증 결과**: `test_practical_core_*.py` **91/91 PASS** + `test_*identifier*.py` **27/27 PASS** = 총 **118/118 PASS**.
