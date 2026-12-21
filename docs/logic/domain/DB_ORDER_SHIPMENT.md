# 05-B-2 주문·상품주문·배송 관계 (검토안)

**PROVISIONAL (2026-11-29):** 실제 외부 데이터 의미 및 식별 규칙 확인 전 임시 설계. [VERIFICATION_DEPENDENCIES.md](VERIFICATION_DEPENDENCIES.md)의 관련 검증 항목을 해소하기 전 최종 DDL·채널 필드 매핑·실제 업무 반영 코드의 확정 근거로 사용하지 않는다. 사용자와 합의한 업무 규칙은 유지한다.


기준일 2026-11-29. 신규 공통 OB 엔진 대상. 기존 쿠팡 운영 DB 변경 없음.

## 책임과 관계

| 테이블 | 주요 컬럼/제약 후보 |
|---|---|
| orders | order_id INTEGER PK, seller_account_id FK, external_order_id TEXT NOT NULL, UNIQUE(seller_account_id, external_order_id) |
| order_items | order_item_id INTEGER PK, order_id FK, external_item_key TEXT(채널별 확정 필요), ordered_quantity; 최신 잔량/상태는 05-B-3과 정합화 |
| shipments | shipment_id INTEGER PK, seller_account_id FK, external_shipment_key TEXT(채널별 의미 검증 후), 내부 업무 상태; 외부 묶음 키는 계정 범위에서 관리하되 유일성과 변경 가능성 검증 필요 |
| shipment_items | shipment_item_id INTEGER PK, shipment_id FK, order_item_id FK, allocated_quantity; 동일 계정 관계만 허용, 수량 중복 배정 금지, 현재 관계와 과거 이력 구분 |

orders 1:N order_items, shipments 1:N shipment_items, order_items 1:N shipment_items(표현 가능성). 초기에는 한 상품주문을 여러 배송 묶음으로 자동 분할하는 기능을 구현하지 않는다. 여러 외부 배송번호가 관측되는 경우 각각 독립 처리하되, 번호가 여러 개라는 이유만으로 분리배송 기능이 실행되었다고 판단하지 않는다. 수량 분할 관계가 불명확하면 보류. 박스/송장은 05-B-5/6. 고객별 주문/배송은 유지하고 동일 packing_group 및 실제 pack_size의 물리적 작업량만 통합 집계한다.

## 채널별 식별 규칙

- 네이버 orderId 및 productOrderId는 계정 범위에서 저장. packageNumber는 배송 묶음 관련 근거. 실제 합배송 범위/배송지 일치/번호 유일성/변경 가능성은 사용자 로컬 실제 값 및 공식 명세로 확인 후 확정. 동일 orderId나 주소만으로 합배송하지 않는다. 발송처리는 productOrderId 단위.
- 쿠팡 orderId와 shipmentBoxId 분리. vendorItemId는 옵션 식별자이며 전역 주문행 ID가 아니다. 주문행에는 내부 PK 사용. 배송 묶음 범위의 확정된 행 식별 규칙 및 분리배송 후 연결 방법은 쿠팡 어댑터 설계에서 검증. 배열 순서/상품코드만으로 기존 주문행 동일성을 단정하지 않는다. 실제 외부 식별자 문자열 보존. 기존 V3는 동일 shipmentBoxId 대표 송장 방식이며 혼합 부분 수동/자동 발송은 미지원. 신규 엔진에서도 지원 검증 전 임의 자동 처리 금지.
- 배송 묶음 변경 시 원본 외부 키 및 관계 이력을 보존. 동결/발급/출고 전 검증된 변경만 반영; 이후는 대사 또는 보류. 배송지 필드는 배송 단위에 적용되는 현재 관측 및 동결 당시 값 보존(상세 컬럼 05-B-3/5). 같은 계정이라도 동일 수령인/주소만으로 병합 금지. 다른 계정/채널 간 배송 관계 병합 금지.

## 용어 정정 및 업무 규칙 (사용자 정정, 2026-11-29)

용어의 기준은 [GLOSSARY.md](../../GLOSSARY.md)이다. 본 절 및 후속 설계는 이 기준을 따른다.

- 분리배송: 원래 한 박스로 함께 발송할 상품을 상품별로 나누어 발송하는 별도 배송 처리. 단순히 외부 배송번호가 복수인 경우 또는 물리적 박스가 복수인 경우와 동일시하지 않는다. 쇼핑몰별 분리배송 기능과 식별자 변경 규칙, 신규 엔진 지원 범위는 별도 확정.
- 일반 출고: 사용자가 설계한 박스 구성 및 대표 송장 알고리즘. 물리적 포장 규격에 따라 복수 박스가 생성되어도 일반 출고이며, 별도의 배송 유형으로 분류하지 않는다. 기존 쿠팡은 전체 박스 송장을 보존하고 대표 송장 하나를 외부 배송 단위에 등록한다. 네이버 대표 송장 적용 가능성은 미확정.
- 동일 물리 상품 팩 수 합산: 동일한 허용 배송 묶음 내 동일 packing_group의 상품별 주문수량×product_packs를 합산하여 full_box_packs 기준으로 완박스와 잔여 포장을 산출하는 일반 출고 알고리즘이다. 합포장 상품과 구분한다.
- 합포장 상품: 서로 다른 종류 ID의 상품을 한 물리 박스에 함께 넣는 사용자 자체 포장 방식. 현재 회사에는 없으며 향후 추가 가능성이 높다. 초기 혼합 포장 알고리즘은 구현하지 않고 05-B-5에서 박스와 복수 구성품 관계의 확장 가능성만 검토한다.
- 합배송: 일반 용어와 각 쇼핑몰의 실제 기능/데이터 의미를 구분하며, 업무 정의와 자동 적용 범위는 미확정. packageNumber 등 외부 키만으로 합배송 또는 분리배송 기능이 실행되었다고 단정하지 않는다.
- 네 개의 주문/배송 관계 테이블은 유지하는 검토안이다. 물리 박스 수만으로 외부 배송 단위를 생성하거나 변경하지 않는다. 별도 배송 유형 컬럼 또는 합배송/분리배송 기능 구현은 현재 확정하지 않는다.

## 초기 검증 후보

1. 동일 계정 orderId 한 개에 복수 상품주문이 같은 검증된 배송 묶음에 연결.
2. 한 orderId에 복수 배송 묶음이 있으면 별도 포장/송장 관리.
3. 하나의 배송 묶음에 여러 물리 박스가 발생해도 주문 수량 중복 증가 없음.
4. 다른 계정의 동일 외부 번호는 독립 주문/배송으로 관리.
5. 반복 관측으로 중복 배정 없음. 배송 묶음 변경 후 이전 동결 이력 보존.
6. 식별 불일치/불명확한 분할은 해당 묶음 보류 및 사용자 통지. 다른 주문 처리.

## 근거 및 한계

COUPANG_V3_LOGIC_REFERENCE.md 47–48, 112, 134, 199, 266행; 사용자 전달 쿠팡 DB 검토 의견; 네이버 값 없는 구조 요약; 네이버 공식 발송 처리 https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-dispatch-product-orders-pay-order-seller ; 쿠팡 공식 주문 단건 조회 https://developers.coupang.com/ko/api/shipments/single-po-query-using-shipmentboxid . 쿠팡의 분리배송 기능에서 배송번호 변경 가능성은 공식 송장업로드 명세 참고. 구체적인 API 지원 범위는 별도 검증 대상이다. 실제 네이버 묶음 값/클레임/최신 PC 소스와 ProductsDB 스키마 미확인. 배송 키 유일성, 주문행 식별, 부분 배정/변경 이력의 최종 제약은 후속 설계. 본 문서는 검토안이며 실제 DDL/DB 생성/코드 수정/테스트 없음.

## DATA-03 잔여 D1 — IMP-03 R3 이후 주문·배송 연결 설계 (2026-12-03)

상기 05-B-2 임시안을 보완한다. 기존 ProductsDB/packing_group 집계 표현은 확정 R11/R12의 신규 ProductMaster와 동일 실제 item_id 집계 원칙으로 대체하여 해석한다. 기존 승인 원문과 이력은 수정하지 않는다. 네이버 최초 적용, 쿠팡 후속 Adapter. 이번 절은 설계 후보 및 증거 확보 계획으로 실제 운영 키/DDL의 확정이 아니다.

### 1. 업무 단위 분리 및 연결

| 단위 | 역할 | 범위/후속 조건 |
|---|---|---|
| 주문 orders | 고객의 주문 식별/조회 관계 | 내부 PK, 계정+외부 orderId 후보 |
| 상품주문 order_items | 판매상품·수량·상태의 관측 대상 | 네이버 productOrderId 후보, 쿠팡 주문행 계약 별도. 판매상품 ID와 분리 |
| 배송 shipments | 실제 업무의 배송 대상 | 계정 범위, 외부 packageNumber 또는 shipmentBoxId 관계는 검증 후 채택. 물리 박스 아님 |
| 배송 구성 shipment_items | 상품주문과 배송의 수량 배정 | 같은 계정 내 참조; 현재 유효 배정 중복 금지, 수량 보존 및 변경 이력. 실제 부분 배정은 별도 검증 후 허용 |
| 물리 포장 및 송장 | 실제 완박스/잔량 계획 및 결과 | 기존 plan_delivery 직접 호출, 후속 박스/송장 테이블(05-B-5/6) 연결. 대표 송장 지원은 V05 검증 후 |

신규 정규화 DTO는 계정, 원본 응답 참조/객체 위치, 관측 시각, 원본 외부 ID와 필드 존재 상태, 상태축 및 수량 근거를 담는 후보. 업무 결정과 API 호출 분리. 상품주문 번호가 같아도 다른 계정이면 별개. 같은 orderId나 주소, 품목, 배열 순서로 배송 병합/행 동일성 확정 금지. packageNumber가 비어 있거나 변경·충돌한 경우 임의 생성/기존값 대체/자동 합배송 금지; 관계가 미확인인 영향 단위의 처리만 보류한다. 단순 미등록 외부 *상품* 키는 R12 정상 코드 처리 규칙과 구별한다. 서로 다른 판매채널/계정 또는 배송 단위 물품은 한 박스에 합치지 않음. 종이 체크리스트의 동일 물품/실제 pack_size 작업량은 독립 집계 가능. 이미 발급·전송·완료된 업무의 동결값은 변경하지 않는다. F02 권위 시점 및 V05 선행 계약 유지.

### 2. 실제 코드 연결과 중복 금지

| 확인한 책임/호출부 | 판단 |
|---|---|
| naver_api_project/src/naver_api/order_collect.py:48~79 request_spec, 100~145 collect | 기존 조회용 요청 구성과 수집 참고. 현 코드 단회 조회/검증 도구이며 운영 Adapter 아님. 이미 수신한 JSON을 파싱, 기존 CORE 재시도/저장 경계 활용; HTTP 호출/인증/저장 로직 중복 금지. 실제 신규 Adapter 계약은 후속 검증 |
| logistics_v2/coupang_ingest.py:116~124 _string_id, 160~211 prepare_order | 구 코드에는 str/strip 변환 및 packing_group 단위 박스 배열 생성. R12 정확 코드와 R11 item_id/압축 포장에 불일치. 직접 이식하지 않고 기존 운영본 변경 금지. API 구조 참고만 |
| logistics_core/product_master.py:594 read_codes / product_packing.py:130 plan_delivery | 직접 재사용 및 외부 링크 확인의 같은 거래 확장. DTO를 통해 검증된 배송별 lines=(code,qty) 전달, 수량 환산/포장/운임을 별도 재구현하지 않음 |
| identifiers.py make_account_code / account_gate.py AccountGate.hold | 계정 내부 식별 및 기존 실행 범위 잠금 재사용. 외부 계정/인증 검증은 미확정 |
| raw_store.py save_response / workflow_store.py:163 _command, 293 finish_query, 345 freeze, 360 revise | 원본 저장·명령·조회/동결/재개 책임 유지. 현재 WorkflowStore는 합성 대상 토큰/개수 계약만 지원, 실제 주문 FK 및 동결 스냅샷 연결은 확장 필요. 새 Session/Run 관리기를 만들지 않음. 직접 호출 및 종단 회귀가 완료 조건 |
| 기존 data02_mapping_probe.api_snapshot 및 api_indexes | 검증된 동일 메모리 응답을 소비하는 로더 경로 재사용 후보. 상품 문맥 집계와 주문별 관계/시점 집계는 다른 목적. 기존 로더/잠금/원본 검증 우회 금지 |

실행 흐름 후보: 기존 수집/원본 저장 → Adapter 정규화(존재/자료형/관계 증거 보존) → ORDER_RESOLUTION의 순수 판단 및 DB Apply(새 주문 도메인 책임) → 검증된 배송별 ProductMasterRepository.read_codes 확장 → plan_delivery → WorkflowStore 기존 동결 경로 확장. 조회/업무 상태·원본 근거/출고 사실·물리 박스 구분. 현재는 실제 진입점 미구현; 도식만으로 통합 완료를 주장하지 않는다.

### 3. 필요한 최소 로컬 확인 (새 범위 승인 전 실행 금지)

이미 저장된 DATA-02 원본만 사용한다. 이전 126/118 검증 집계는 사용자 보고이며 새 실행 결과가 아니다. 기존 `api_snapshot`의 검증/선택 결과를 그대로 사용하고, 기존 승인된 수집 폴더만 참조하도록 검토한다. API/인증 호출, 새 수집, 원본/DB/marker 변경, 기존 승인 재사용, 실제 ID/코드/주소/개별 관계·시간 출력, 임의 파일 반출 금지. 로컬 PC에서만 메모리 처리; 고정 범주 집계/불충분 상태만 표시, 소수 조합 등 재식별 우려 집계는 공유 제한 및 사전 검토. 기존 F08/F12/R01/R03/D01/F13 위험 및 반출 FAIL 유지. 승인되지 않은 원본/보고서 공유 금지. 자료 부족 시 0건=부재 또는 유일성 증명으로 해석하지 않는다.

| 집계 목적 | 필요한 입력/관계(로컬 내부) | 승인 후 검증 출력 후보 |
|---|---|---|
| 네이버 배송 관계 V01 | n_conditional, n_details: order.orderId, productOrder.productOrderId, packageNumber; 응답 내 관계 및 관측 시점, 필요 시 동일 배송지 여부 로컬 비교만 | 필드 존재/결측/자료형 분류, 한 주문의 복수 상품주문/배송번호, 배송번호의 복수 주문 관계, 반복 관측/변경/충돌, 비교 가능한 사례 유무 |
| G01/V02 코드 결측 | 같은 상세 경로의 productClass, itemNo, optionManageCode, sellerProductCode, groupProductId, standardPurchaseOptions | 부재/null/빈 문자열/공백만/문자열/부적합 타입 분리, 일반·옵션·추가·그룹 후보와 관계. 기존 12/14의 의미 분리(동일 집계 단위 비교 여부도 명시) |
| G01/V02 ID 대응 | n_products/n_origin/n_channel/n_group의 기존 승인 표본과 주문 원상품/채널상품/그룹 번호 및 itemNo/조합 ID/옵션 항목·값 | 동일 부모 문맥에서 일치·불일치·상세 미관측·모호성 건수; itemNo는 후보이며 일치만으로 동일 키 확정하지 않음 |
| V03 수량·클레임 | 동일 상품주문의 quantity/initialQuantity/remainQuantity/claimType/claimStatus 및 claimId와 관련 응답의 requestQuantity, compatibility 요청 기록 | 존재/자료형, 상태별 관계 및 비교 가능한 전후 사례 유무(개인·거래값 출력 금지); 수량 공식 확정하지 않음 |
| V04/V06 후속 | CHANGED·CONDITIONAL·DETAILS의 동일 상품주문, 변경시각/배송지 변경 신호 및 페이지·커서 증거 | 동일 대상 비교 가능 여부 및 필요한 미확보 사례. 전체 수집 완전성 주장 금지 |

초기 도구 설계: 고정 로더를 한번 호출하여 126/118 및 입력 정합성 확인; 필요한 네이버 응답만 기존 메모리 객체에서 읽어 관계 집계. 쿠팡은 후속 채널에서 별도 확정; 기존 로더가 양 채널 승인 원본을 검증하는 경우라도 신규 출력 범위는 네이버. `itemNo`, 코드 결측 분류 및 배송 관계 집계만 추가하는 것이 우선이며 운영 파서를 탐색 도구 안에 구현하지 않는다. 데이터 입력/출력 제한 및 안전한 승인·검토 방식 먼저 확정하고 필요한 최소 코드 변경/합성 테스트 후 별도 승인된 로컬 읽기만 실행. 새로운 자료 수집은 기존 자료로 확인할 수 없는 사례가 명확해진 뒤 별도 승인으로 제한한다.

### 4. 구현 전 합성 기대 결과 (미실행)

| 사례 | 기대 결과 |
|---|---|
| 두 상품주문, 검증된 동일 배송, 동일 실제 물품 | 코드 조회+구성 환산+plan_delivery 한 번의 배송 계산, 수량 보존 |
| 동일 주문 내 다른 배송/다른 계정의 동일 ID | 분리 계획, 교차 배정 금지 |
| 2팩 판매상품×2 및 동일 배송 1팩×1, 완박스 4팩 | 4팩 한 박스+1팩 잔량, 다른 배송의 동일 물품 제외 |
| 같은 원본 재반영/같은 관측 반복 | 중복 상품주문·배정·신규 포장 수요 없음 |
| 옵션코드 실제 결측 확인 vs 존재하지만 미등록 | 전자만 sellerProductCode 선택, 후자는 배송 보류 |
| 정상 코드+외부 상품 ID 미등록 vs 확인된 충돌 | 전자 정상, 후자 해당 배송 보류; 코드 누락은 외부 ID로 대체 금지 |
| packageNumber 미확인/관계 변경/배정수량 모순 | 영향 배송 보류/검증된 관계만 반영, 완료 이력 유지 |
| 취소 요청/잔량 미확인 또는 늦은 관측 | 출고 가능 수량 임의 계산/취소 단정 금지, 기존 판단 계약 유지 |
| Repository UNKNOWN/공통 무결성 장애 | 영향 범위 중단; 정상 DTO로 가장하지 않음 |

이번에 독립 검토 의뢰/제품 코드 구현/테스트 실행 없음. V01~06/G01~06, F02/F04, R3-P01 및 운영 차단 유지. 다음: 최소 로컬 읽기 검증 범위 승인 및 도구 후보 확인 → 증거 확보/부족 사례 분리 → 외부 링크·주문/배송 스키마/연결 계약 통합 설계 및 독립 검토 → 승인된 격리 구현. 모든 미확정 외부 계약 해소를 기다리지 않고 증거가 충족된 내부 영역부터 진행할 수 있으나 임시안을 최종 스키마로 확정하지 않는다.

## 사용자 확인 — 네이버 일반 출고 단위 (2026-12-03)

확정 범위: 사용자 실제 업무 설명. API 원본 관측이나 묶음배송 기능의 실제 시험 결과는 아니다.
- 여러 상품을 장바구니에서 한 번에 결제하면 한 orderId 아래 각각의 productOrderId와 수량이 존재한다. 각각 결제하면 별도 orderId와 productOrderId가 발생한다.
- 일반 출고는 productOrderId별로 독립 포장 및 송장 등록(상품주문번호마다 송장 하나 등록). 동일 orderId/수령인/주소/실제 물품이라도 다른 productOrderId의 수량을 포장 목적으로 합산하지 않는다. 별도 결제 주문도 동일하다. 합포장은 예외이며 초기 자동 적용 미확정. 사용자는 packageNumber의 배송비 묶음그룹을 합포장 관련으로 이해하지만 실제 합포장 경험은 없음. packageNumber 일치만으로 자동 합포장하지 않고, 누락 자체만으로 일반 독립 출고를 차단하지 않는 방향을 제안한다(실제 필수 배송정보/상태 계약 검증 별도).
- 하나의 상품주문에서 발생하는 복수 물리 박스의 실제 송장 발급/대표 송장 선택 방식은 아직 사용자 확인 필요. 상품주문당 외부 등록 송장 하나라는 규칙과 물리 박스 수를 동일시하지 않는다. V05 유지. 합포장 예외의 지원 여부 및 조건, packageNumber의 실제 관계/변경 및 식별자 유일성, 취소 잔량, itemNo 대응/코드 결측 검증 미완료. G01/V01~06 및 F02/F04 등 기존 게이트 유지.
- 이전 D1의 동일 배송 내 물품 합산 예시는 명시적으로 허용된 배송 단위에 한정한다. 네이버 일반 출고에서는 각 productOrderId별로 한 번씩 기존 ProductMasterRepository.read_codes와 plan_delivery를 연결하는 설계(한 스냅샷의 일괄 조회도 가능). 실제 확인한 product_packing.py의 plan_delivery는 호출자가 공급한 lines를 item_id별로 합산하므로 호출부가 범위를 분리해야 하며 계산기 변경/복제 불필요. 상품주문 내부의 실제 물품 합산 및 복합 구성, 완박스/잔량 규칙은 기존 R11 유지. 공통 종이 체크리스트는 배송을 섞지 않고 계산된 동일 포장 작업량만 합산한다. 
- 합성 수용 예(미실행): 같은 주문의 상품주문 A=2팩 판매상품×1, B=1팩 판매상품×2, 제조사 최대 4팩 → 각각 2팩 포장 한 개, 송장 등록 대상 각각 하나. 체크리스트 2팩 포장×2; 4팩 포장×1 금지. 별도 주문도 같은 결과. 한 상품주문에서 1팩 판매상품×4 → 4팩 포장 한 개. 동일 packageNumber라도 일반 출고에서는 자동 병합하지 않음. 물리 박스 여러 개 및 합포장 예외의 송장 규칙은 미확정이며 추후 검증.
- 사용자 직접 확인을 우선 활용하고 공식 계약/로컬 증거가 필요한 사항만 추가 검증한다. 실제 원본 읽기/API 호출/운영 DB 접근/반출 승인 없음. 코드·DDL·DB·테스트·공통 정책 변경 및 시험 실행 없음. 사용자 PC/Git/문서 반영 미확인.

## 사용자 확인 — 네이버 다중 박스 및 대표 송장 (2026-12-03)

이 절은 위의 대표 송장 방식 미확정 표기를 업무 규칙 범위에서 대체한다.

사용자 확정(2026-12-03): 네이버 일반 출고는 productOrderId마다 별도 포장한다. 한 상품주문에서 N개 물리 박스가 산출되면 N개 실제 송장을 발행하고 각 박스에 해당 송장을 부착한다. 마지막으로 발행된 송장 하나만 해당 productOrderId의 네이버 송장으로 등록한다. 내부에는 전체 박스·송장 관계와 대표 송장 및 등록 결과를 보존한다. 예: orderId=01, productOrderId=0001, 1팩 판매상품×10, 최대 4팩 → 4/4/2팩, 실제 송장 3개, 세 박스에 각각 부착, 세 번째 발행 송장만 네이버 등록. 다중 박스는 일반 출고이며 합포장·분리배송과 동일시하지 않는다. 다른 상품주문과 자동 합포장하지 않는다.

실제 소스 대조: IMP-03 R3 `product_packing.py::plan_delivery`는 호출자 지정 배송의 item_id별 압축 포장계획을 반환하며 송장 발급이나 대표 선택을 하지 않는다. 그대로 재사용한다. 기존 쿠팡 `logistics_v2/coupang_phase6.py:197 representative_tracking_number`는 모든 박스의 유효한 10/12자리 한진 송장 존재 및 숫자값 중복 여부를 검사하고 원문을 보존한 숫자 최댓값을 반환한다. 발행 순서 자체를 검사하는 구현은 아니다. 네이버에서 마지막 발행과 숫자 최댓값이 항상 동일하다는 증거가 없으므로 동일 알고리즘 채택은 보류한다. 기존 쿠팡 규칙 변경 금지. 향후 실제 발행 순서의 신뢰 가능한 증거, 전체 박스 매칭, 누락·중복·재발행·순서 불일치 및 등록 결과 대사 계약을 확인한 뒤 공통 검증/선택 기능의 재사용·확장 범위를 확정한다. 파일 행 순서/정렬 순서/숫자값을 발행 순서로 무근거 대체하지 않는다. 증거가 부족할 때의 자동 등록 차단은 안전 설계 후보이며 최종 예외 계약은 후속 검토한다. 실제 발행·부착·등록 완료는 각각 구분하고 Excel 출력만으로 발행되었다고 기록하지 않는다.

합성 수용 사례(미실행): 10팩→4/4/2, 실제 송장 3개 모두 보존, 마지막 발행 송장 1개만 네이버 등록. 1박스인 경우 해당 송장 자체가 대표. 동일 orderId의 다른 productOrderId는 별도 계획·송장. 발행 순서와 숫자 최댓값이 다른 사례는 후속 계약 검증에서 구분한다. 전체 박스 송장 누락/중복, 관측 순서 모호, 응답 유실 및 재발급은 별도 검증한다.

이번 확인은 사용자 업무 규칙의 확정이다. 실제 네이버 API 발송 요청/응답, 한진 발행 순서, 다중 박스 종단 시험, 합포장 예외 및 V05 전체는 검증되지 않았다. F02/F04, G01~06, V01~06 및 R3-P01의 기존 차단 유지. 운영 원본/DB/API 접근 없음. 코드·DDL·DB·테스트·공통 정책 변경 없음, 실행 시험 및 독립검증 없음. 사용자 PC 적용/Git 미확인. 다음 D2는 외부 상품 식별·코드 결측·잔여 수량의 근거 확인이며 사용자 직접 확인을 우선한다.


## D2 — 사용자 확인사항 통합 (앞선 미확정 업무 표기 보완)

### 공통 업무 계승 및 네이버 차이 (사용자 확인, 2026-12-03)

- 공통 물류 엔진의 개발 목적은 기존 쿠팡의 확정 업무를 계승하는 것이다. Day Start, 반복 주문조회, 누적 종이 포장 체크리스트, 부분마감(선택), 최종마감, 대상별 마감 직전 발주확인, 취소·출고중지 재검증, 한진 Excel 출력, 송장 결과 가져오기, 대표 송장 선택, 등록 결과 대사 및 장애 복구는 채널별 별도 업무 엔진으로 재정의하지 않는다. 사용자에게 이미 확정한 공통 규칙을 다시 묻지 않는다. 실제 기존 요구사항·호출부와 통합 진입점의 확인은 구현 단계에서 수행하며, 기존 CORE가 이 업무 전체를 이미 구현했다는 의미는 아니다.
- 네이버는 택배만 사용한다. 직접배송은 현 네이버 업무 범위에서 제외하되 쿠팡의 기존 직접배송 계약에는 영향이 없다. API 요청/응답, 상태 및 식별자 해석, 채널별 지원 능력은 Adapter 책임이다. 공통 업무 제어는 Adapter가 중복 보유하지 않는다.
- 네이버 일반 배송은 (channel, account, productOrderId) 문맥으로 독립 포장·대표 송장 등록한다. orderId는 결제 관계를 보존한다. 같은 orderId/주소/상품/packageNumber만으로 다른 상품주문과 자동 합포장하지 않는다. packageNumber는 배송비 그룹 관련 참고 정보이며 사용자 합포장 경험은 없다. 합포장 예외와 외부 키의 재사용/유일성 등 API 계약은 미확정이다. 한 상품주문 내 실제 물품 합산 및 전체 체크리스트 작업량 합산은 기존 R11 적용.
- 박스마다 송장을 발행·부착하고 모든 송장 및 박스 관계를 보존한다. 상품주문번호에는 대표 송장 하나만 등록한다. 사용자는 마지막 발행 송장이 보통 숫자값 최댓값이라고 설명했고, 기존 쿠팡 최대 번호 방식의 공통화 방향에 동의했다. 따라서 대표 선택은 쿠팡의 기존 숫자 최댓값 계약을 공통 기능으로 재사용하는 방향으로 확정한다. 이는 실제 발행 순서와 숫자값이 언제나 같다는 API/운송사 증명이 아니다. 앞선 §17.4/대표 송장 절의 알고리즘 채택 보류는 이 업무 결정으로 대체한다. 예외가 실제 확인되면 계약을 재검토한다. 별도의 발행 순서 추적 기능을 지금 도입하지 않는다. 전체 박스의 유효한 송장 매칭·누락·중복·재발행 및 등록 대사 검증은 유지. 실제 송장 발행과 Excel 출력은 구분.
- 사용자 판매자센터 확인: 독립 상품페이지와 옵션형 상품페이지를 혼용한다. 상품/사이즈별 기본 코드, 무접미사 최대 구성, a=1팩, b=2팩, h=절반, q=1/4의 현 코드 관행을 설명했다. 이는 식별 관행이며 코드 문자열에서 수량/상품 의미를 계산하는 계약이 아니다. 예: 판매자 상품코드 C-10, 옵션 C-10h 및 C-10; 확인한 옵션형 상품에는 빈 옵션 관리코드가 없었다. 모든 상품·옵션에 대한 전수 검증은 아니다. 기존 R12의 정확 일치 및 등록된 판매 구성 사용을 유지한다. optionManageCode 우선, 실제 미등록의 API 표현이 확인된 때에만 sellerProductCode 대체. 존재하는 오류 코드/미등록/비활성은 대체 금지. 외부 키는 확인된 충돌 검증 용도이며 코드 누락을 대신하지 않는다. 물류 자동 등록 금지.
- 사용자 부분취소 경험 없음. 드물지만 발생 가능한 예외로 취급한다. 마감 직전 발주확인으로 취소 위험을 줄이는 공통 절차 유지. 발주확인을 취소 불가능의 보장으로 사용하지 않는다. 발주확인·최신 조회·취소/출고중지 재검증의 기존 공통 규칙을 적용하며 네이버 API의 최초/잔여 수량 및 상태의 실제 의미를 검증하기 전 출고 수량을 임의 산출하지 않는다. 확인된 유효 잔여 수량만 기존 포장계산에 전달하는 방향이며 별도 부분취소 포장계산기 불필요. 이미 발행된 송장/완료 업무의 증거는 보존하고 불확실한 결과의 자동 재발행·중복 전송 금지.

### 실제 소스 재사용 근거 및 후속 수용 조건

기준: 제공된 IMP-03 R3 재검증 패키지 및 기존 쿠팡/네이버 ZIP. `product_master.py:594 read_codes`는 정확 코드와 구성·활성 상태 및 기준정보를 읽는 실제 함수이며, `product_packing.py:130 plan_delivery`는 호출자가 주는 배송 단위의 lines를 item_id별로 합산하는 함수다. 네이버 일반 배송별 호출 경계를 유지하여 기존 계산을 직접 연결한다. `logistics_v2/coupang_phase6.py:197 representative_tracking_number`는 숫자 10/12자리 한진 송장 원문 보존·숫자값 중복 차단·최댓값 선택을 구현하고 `invoice_plan`(217행)에서 완전한 송장 가져오기 및 대표 선택을 처리한다. 현재 신규 CORE에 대표 선택 이식/공통화 코드를 추가하지 않았으며 실제 호출 계약 및 관련 시험을 확인한 후 업무 도메인에 한 번만 구현/이식한다. 기존 운영 쿠팡 수정 없음. `workflow_store.py:345 freeze`, `:360 revise`, `:380 finish_close`와 `workflow_runtime.py:354 execute`는 공통 업무 연결 후보이며 실제 네이버 주문/발주확인/송장 업무 통합 완료가 아니다. `order_collect.py:55 request_spec`의 기존 details 요청(75–77행)에는 quantityClaimCompatibility가 없으므로 기존 수집본의 잔량 의미를 가정하지 않는다.

미실행 수용 사례: 동일 주문의 다른 상품주문은 별도 계획; 10팩/최대4 → 4/4/2, 완전한 서로 다른 송장 3개를 모두 보존하고 숫자 최댓값 1개만 대표 등록(원문 보존), 누락/중복은 대표 선택 차단; 독립 1팩 상품과 옵션 1팩 상품의 동일 코드 → 동일 판매 구성, 다른 구성 코드 → 별도 판매 구성, 실제 결측 확인 전 fallback 금지; 정상/취소/불확실한 상태별 계획 입력과 기존 공통 마감 경로 연결 검증. 실제 주문 상태와 API 계약 검증이 선행되어야 하며 여기서 상태 매핑이나 최종 DDL을 확정하지 않는다.

남은 범위: G01/V01–06 외부 식별자·API 결측/수량·상태/배송 및 송장 계약, F02/F04, G02~06 운영 조건과 R3-P01 유지. 사용자 직접 확인이 가능한 사실은 우선 확인 요청하고 대량 관계는 필요한 최소 증거만 기존 도구로 확인할 계획이다. 이미 확인한 판매 방식/출고 규칙은 반복 질문하지 않는다. 실제 원본 읽기·반출·API 호출·운영 DB 접근은 추가 승인 없음. 기존 승인 marker/반출 제한 유지. 신규 제품 코드, DDL, DB, 테스트, 공통 정책 변경 없음. 실행 시험·독립검토 미실시. 사용자 PC 최신 파일/Git/문서 반영 미확인.

## D3 — 주문·배송 통합 연결 계약 (제안, 2026-12-03)

기준: D2 사용자 확인사항, R11/R12 확정본, IMP-03 R3 독립 PASS, 기존 05-B-1~4 및 ORDER_RESOLUTION/DB_LAYOUT. D2의 실제 API 근거 부족은 그대로 유지한다. 본 설계는 외부 계약 독립 부분의 구현 범위와 나머지 차단 조건을 분리하기 위한 제안이다. 최종 DDL 또는 운영 적용 승인이 아니다.

### 1. 단일 책임과 저장 경계

- ProductMaster.db: 기존 schema 3, 실제 물품/판매 구성/코드/포장/운임/관리 요청 및 이력. 물류는 read-only Repository만 사용. 신규 운영 DB는 LogisticsOperations.db 한 개; 기존 `ProductsDB.db`, 쿠팡 운영 DB, 네이버 개발 DB는 변경/이관하지 않는다. DB_LAYOUT/DB_CHANNEL_ACCOUNT_MAPPING의 과거 ProductsDB 참조는 이후 사용자 확정 신규 ProductMaster 기준으로 읽는다.
- 기존 05-B-1 `sales_channels`, `seller_accounts` 책임 유지. 실제 CORE의 `seller_accounts(account TEXT PRIMARY KEY)` 및 `identifiers.make_account_code`를 기준으로 account 표시키와 향후 내부 PK의 연결을 확장 검토한다. 계정 등록부를 별도로 중복 생성하지 않는다. 초기 격리에서는 기존 account 코드 FK를 사용하고 실제 외부 계정 대응/활성화는 G01/G02/V07 조건 후. 모든 조회/반영/Run/송장 증거는 계정 범위 일치. 인증값 저장 금지.
- 주문/배송 4개 테이블 후보를 유지한다. orders(id, account, external_order_id), order_items(id, order_id, account, external_item_key, 최초 수량/최신 유효 잔량 및 출처), shipments(id, account, external_shipment_key, 현재 업무/관측 참조), shipment_items(shipment_id, order_item_id, account, allocated_quantity). 내부 PK 불변. 외부 키는 검증된 문자열 계약에 따라 원문 보존, BINARY 비교; 채널별 의미/정규화/유일성 검증 전 실제 external UNIQUE/DDL 확정 금지. 격리 합성 계약에서만 UNIQUE(account,external_order_id), UNIQUE(account,external_item_key), UNIQUE(account,external_shipment_key)와 복합 FK 계정 일치 검증 후보. 주문행 키의 범위가 다른 채널은 별도 Adapter 계약 확인 후 동일 모델에 연결. shipment_items의 중복 배정은 PK 및 한 거래 내 합계 검증(초기 네이버 일반은 한 상품주문에 하나의 배송, 다른 상품주문 합치기 금지). 물리 박스 수로 배송 row를 분할하지 않는다. 취소·이월은 ID를 새로 발급하는 근거가 아니다. 삭제 대신 최신 관측/관계와 역사 보존. 업무상 관계 변경/분리/합포장에 대한 실제 계약 미검증이므로 초기 지원 제외.
- 05-B-3의 api_response_records/order_observations/latest_observation_refs/order_change_events/order_claims의 책임을 그대로 유지한다. 최신 값은 기존 주문·상품주문·배송 row 및 근거 참조에 저장; 별도 LatestOrders DB나 복제 JSON 마스터 금지. 동일 raw response+객체 위치/대상 재처리 idempotent. 실제 다른 응답의 동일 값은 관측은 보존하되 새 업무 변경/포장수요를 만들지 않는다. 원본 파일 참조(상대경로+해시+시도/응답 위치)와 DB 적용 결과를 구분. 필드 부재/null/빈 값/정상 값 구분; 신뢰 가능한 최신성 및 일관된 배송지 그룹, 순서 모순은 해당 배송 보류. 조회 누락=취소 금지. 필요한 상세가 이미 동일 실행에서 확보되면 재조회하지 않는다. 개별 미해결은 영속 보류·재처리 근거와 함께; 목록 불완전/영속 누락은 checkpoint 전진 금지(V04/V06 유지). 전체 수집 저장 및 API 상세 계약은 별도 검증 후 연결.

### 2. Adapter와 공통 업무 연결

Adapter는 (account, 외부 식별자 문맥, 원본 참조, 필드 존재/자료형, 외부 주문/발주/클레임 관측, 최초/잔여 수량, 배송지 그룹, 필요 시 verified external product key) 제공. 합성 검증에서는 외부 의미가 이미 검증된 내부 입력을 명시적으로 주입한다. 실제 API 자료를 검증 없이 이 입력으로 승격하지 않는다. 네이버 일반 상품주문 ID 하나가 하나의 독립 배송; orderId는 결제 관계, packageNumber는 배송비 그룹 참고. 자동 합포장/분리배송/직접배송 제외. 쿠팡 shipmentBoxId는 별도 외부 단위, vendorItemId 단독 주문행 식별 금지. 일반 출고의 다중 박스는 배송 유형 변경 아님.

공통 판단은 기존 ORDER_RESOLUTION §1~4.2를 구현할 신규 도메인 책임(아직 실제 공통 함수 없음). 외부 상태를 정규화한 결과와 기존 DB 증거로 등록/갱신/유지/제외/보류/외부출고 대사 계획을 반환. 최신성 근거, 클레임/출고 단계 및 동결/발급/전송 상태를 독립 축으로 유지. 발주확인 후에도 취소 가능성 고려. 발주확인 전 취소 완료는 제외, 부분취소 완료의 검증된 잔량은 안전한 미동결/미발급/미전송 범위에서만 반영; 미확인 수량/상태/주소는 보류. 이미 출고된 주문의 클레임은 이력 유지; 외부출고 관측과 자체 등록 성공 및 실제 택배 인계 구별. API 요청/retry 자체를 판단 함수에 넣지 않는다. 기존 retry/errors/account_gate, 원본 저장 및 WorkflowRuntime을 업무 실행 기반으로 사용. 계정별 실패 독립, 공통 DB/마스터 확정 무결성 장애는 해당 공통 범위 중단.

공통 업무 순서: 기존 Day Start 및 이전 Session 자동 대사·이월 → 반복 Sync 및 누적 종이 체크리스트 → 선택적 부분마감 또는 최종마감 → 최신 주문/취소 관측과 대상 동결 → 마감 직전 발주확인 및 확인 GET → 필요 시 영향 배송 보류/동결 개정 → 한진 출력 → 실제 발행 결과 가져오기 → 대표 송장 등록 → 결과 GET/대사 → 마감. 정확한 호출/트랜잭션 경계는 기존 승인 업무 및 최신 운영 소스 대조 후 확정; 이미 결정된 공통 규칙 재질문 금지. 이전 DB_SESSION_RUN_CORE §2의 Day Start로 조회 요구 충족 표현은 당시 검토 후보이며 기존 쿠팡의 실제 최종마감 사전 조회 규칙을 확인하기 전 최종 적용하지 않는다. 종이 체크리스트는 물리 포장 완료 추적 아님. 동일 계획의 반복 조회로 수요 중복 합산 금지; 완료 Run과 현재 잔여를 구분. 상품별 작업량 집계는 계획된 실제 물품/수량의 작업 동일성에 한해 수행; 배송/송장 병합 아님. 변경된 미확정 계획은 최신 기준으로 대체하되 과거 완료 작업 삭제/중복 금지.

### 3. 기존 소스 실제 재사용/확장 결정

| 소스 및 실제 호출 | 판단 |
|---|---|
| `product_master.py:594 ProductMasterRepository.read_codes` → `_run(read_only=True)` 및 `_read_packing` | 직접 재사용, 외부 링크가 실제 검증된 후 같은 거래 검사 확장. 결과는 DbResult.ok 및 개별 status 확인. owner hold 후 과거 DTO 업무 채택 금지. |
| `product_packing.py:130 plan_delivery` | 기존 MasterSnapshot/lines/max_boxes 직접 호출; 별도 포장/운임 계산 금지. 1배송당 호출. 합성 batch/box 한도와 실제 운영 한도 구분. |
| `database.py:105 DisposableDatabase._run` / `:226 _accept_reconciliation` | 기존 격리 거래 및 결과 관측 직접 사용. 운영 경계 확장 전 실제 파일 접근 금지. |
| `workflow_runtime.py:354 execute`, `:396 reserve_attempt`, `:400 save_raw`, `workflow_store.py:163 _command`, `:198 reconcile_command`, `:293 finish_query`, `:345 freeze`, `:360 revise`, `:380 finish_close`, `:447 finish_rollover` | 기존 명령/거래/정체성/이력 구조 확장. 현재 TARGET_/EVIDENCE_ 합성 토큰 및 finish_close의 HELD 검사만으로 실제 외부 완료를 증명할 수 없음. 같은 Ops 거래 내 도메인 반영/증거/receipt 연결이 필요. 별도 lifecycle/registry/lock/재시도 엔진 금지. 기존 공개 호출 및 CORE 시험 호환 유지. |
| 기존 쿠팡 `services/production_day_start.py:1115 start_production_day_once`, `services/unified_final_close.py:428 capture_and_freeze/:687 continue_frozen_final`, `v3_live_shipping_653.py:185 create_hanjin_production/:249 import_real_hanjin/:294 execute_invoice_batch_production` | 실제 기존 업무 경로와 안전 계약 참조. 기존 DB/CLI 승인·계정 전용 코드 전체 이식 금지. 확정 업무 규칙과 실패·대사 사례 계승, 사용자 조작 추가 금지. 최신 PC 커밋 미확인. |
| 기존 `coupang_phase6.py:197 representative_tracking_number` → `:217 invoice_plan`(256행 호출) | 사용자 승인 숫자 최댓값 선택 계약을 신규 공통 배송 도메인에 한 번 이식/적응. 기존 유효한 한진 숫자 10/12자리/원문 보존/숫자값 중복 차단 유지. 기존 쿠팡 운영 소스는 그대로. |
| `naver_api/order_collect.py:55 request_spec` | 기존 조회 요청 구조 참고/채널 차이만 적응. 기존 DETAILS 요청에 quantityClaimCompatibility 없음. 실제 수량 계약 및 호출 권한 미검증. |

신규 도메인 SQL은 기존 Ops 경계/거래 내에 위치. 실제 `finish_query`는 관측 수와 토큰만 저장하므로 주문 반영/체크포인트까지 원자적으로 연결하는 제한 확장 필요. `freeze`/`revise`와 실제 배송 FK, 포장계획 버전 및 작업 결과를 동일 Ops 명령 거래에 연결하는 수용 조건. `revise`는 기존 대상 집합 변경 금지; 초기 대상 추가 대신 영향 대상 상태 변경, 새 주문은 다음 Run; 정확한 기존 업무 계약 검증. `finish_close`는 확인된 출고·취소·이월/미해결 및 외부 변경 결과 검사 후에만 호출 가능하도록 실제 연결부 검증. 빈 마감은 조회/대사 근거가 충분할 때만. 기존 backup/복구는 합성 고정 스키마 제약이 있으므로 실제 확장 검증 후 사용; 새 backup 엔진 금지. 실제 운영 DB/다중 프로세스 및 재시작 계약은 범위 밖.

### 4. 기준정보, 송장 및 실패 처리의 경계

- 포장 계획 입력: 정확한 code 및 검증된 유효 수량. read_codes의 동일 revision batch를 재사용하고 각 shipment만의 lines로 계산. 코드 오류/확인된 외부 키 충돌/수량 불명은 해당 배송만 보류. 서로 다른 계정/배송은 작업량 집계 외 합산 금지. 현재 _TEST_BATCH=256 및 max_boxes는 합성 계약이며 운영값 아님. 전체 출력 작업량 사전 검증 후 박스별 행 생성; 큰 수량 객체를 먼저 생성하지 않는다(F04 OPEN).
- 동결 후보: 기존 R5 적용 Snapshot에 identity/generation/schema/revision, 주문 관측 근거, code/판매 ID/구성, 적용 포장/운임 결과, 배송 및 Run/scope revision 참조를 보존. 계산 결과와 업무 동결을 한 Ops 거래에서 일치시킨다. ProductMaster와 Ops의 거래는 별개; 분산 원자성 주장 금지. F02/G05 해결 후보는 마감 대상의 승인된 master snapshot을 기준으로 동결하되 실제 외부 변경 직전 관련 기준정보와 최신 주문 상태 및 owner 무결성 재검증. 변경 발견 시 미발행/미전송만 재계산·개정, 이미 발행/결과 불확실이면 증거 보존·대사. 이 후보는 조회 후 변경 경쟁을 완전 제거하는 계약이 아니며 권위 시점 및 변경 허용 범위의 사용자 승인/독립 검토가 필요. F02 관련 실제 출고 연결 차단 유지. 실제 master 변경을 막는 광역 잠금이나 직원 확인 절차는 현 단계 추가하지 않는다.
- 박스/송장/외부 등록 상태는 별개. 기존 논리 영역의 박스·송장/변경 의도 및 artifact 책임을 계승하며 별도 상품/Run 테이블 중복 금지. 계획된 압축 수량을 bounded materialize할 때 Run+scope revision+배송+box ordinal(내부 ID) 고정. 동일 발행 결과 재가져오기 idempotent; 모든 박스 유효 송장 매칭과 중복/누락/충돌 검증 전 대표 선택 금지. 송장 번호 원문 보존, 숫자값 최댓값 하나를 대표로 선택(사용자 확정), 실제 발행 순서 입증으로 표현하지 않는다. 한진 XLSX 출력·실제 발행 증거·외부 등록 검증·실제 인계 구분. 미발행과 이미 발행된 변경/불확실 결과를 구분; 자동 재발행 금지. 기존 artifact publication 및 명령 결과 대사 계약 재사용. 외부 변경 intent 영속 저장 후 API 호출, 사후 관측/결과 저장 분리. 불확실 응답이면 기존 공통 경로 중단·대사, 이미 성공한 작업 재전송 금지. 단순 HTTP 성공만으로 완료 금지. 네이버 실제 발송 파라미터/성공·실패·조회 근거 V05 미검증, 실제 전송 금지.

### 5. 남은 외부 계약 및 사용자 확인 비용 최소화

공식 공개 근거(2026-12-03 열람): https://github.com/commerce-api-naver/commerce-api/discussions/3595 (2026-07-06 공지, 07-22 optionCode 지원 종료, itemNo는 조합/표준 옵션 ID, 추가상품 ID, 단순형/단일 채널상품번호). https://github.com/commerce-api-naver/commerce-api/discussions/2797 (2025-08-22 추가상품 관리코드 등록은 과거 주문에 소급되지 않음). 공식 상품주문 구조체(§17.1 URL)에서 quantity/initialQuantity 최초 수량, remainQuantity 잔여 수량을 재확인. 현재 문서 및 기술지원은 실제 표본의 필드 결측 표현, 유일성, 현재 계정의 적용 범위, 부분취소 잔량 공식/옵션 및 상태 관계를 입증하지 않는다. 두 상세 API의 quantityClaimCompatibility 상세 의미는 이번 열람에서 충분히 확보하지 못했으며 D2 차단 유지. 현재 optionCode 의존 신규 구현 금지. itemNo를 단독 전역 외부 키로 사용 금지.

외부 링크는 R12 기준: 코드가 정상일 때만 식별, 확인된 외부 링크 충돌은 해당 배송 보류, 미등록 링크만으로 보류하지 않음. API 실제 결측만 sellerProductCode 대체 가능. 현재 등록된 옵션코드가 과거에 있었음을 가정 금지. 자료형/공백/미등록/비활성/누락의 구분을 Adapter가 계약 확인 후 전달. 실제 결측 계약 및 외부 key의 부모·종류/재사용 근거 없이는 schema 3에 external_product_links 추가하지 않음. 기존 _write/read_codes/관리 버전/이력 확장 후보 유지. 새 매핑 엔진 없음.

사용자가 확인한 판매 방식 및 대표 송장 규칙은 재질문하지 않는다. 향후 필요한 증거는 기존 저장 자료의 값 없는 집계 또는 사용자 직접 확인(필드 부재/null/빈문자/정상 유형 구분, no-option/option별 코드·itemNo 문맥 관계, 동일 계정 주문/상품주문 관계, 실제 수량 필드 관계 및 발주 상태). 실제 부분취소 주문을 생성할 필요 없음; 기존 사례 없으면 미관측으로 기록, 합성 시험 및 운영 활성화 전 검증 유지. 실제 원본 로더/승인 marker 변경·재실행/API 호출 미승인; 별도 도구는 수작업 검증이 어려울 때만 기존 도구 확장/승인. 현재 자료 126/118 적격, 26/26 네이버 코드 문맥 일치는 기존 사용자 보고 범위이며 최종 계약 확인이 아니다.

### 6. D4 독립 설계 검토 / D5 수용 범위

D3는 설계 제안 작성 완료, D2의 실제 API 미확정 조건은 종료 처리하지 않는다. D4는 외부 필드에 의존하지 않는 주문/배송·관측 반영과 기존 상품/업무 엔진 통합 계약의 제한적 구현 가능 범위를 검토한다. 최종 DDL/실제 필드 매핑은 관련 게이트 해소 및 사용자 승인 이후. D5 후보: 신규 격리 Operations DB의 기존 workflow 스키마 확장, 명시적으로 검증됐다고 가정한 합성 내부 관측으로 주문/배송 반영 → read_codes → plan_delivery → 기존 freeze/revise 및 증거 연계, 대표 송장 순수 선택 및 결과 모의 처리. 실제 API Adapter/실제 외부 변경, 실제 운영 DB, 외부 링크 DDL, 합포장/분리배송, 실제 Excel/실제 송장 발행, 실제 완료 판정 및 복구는 관련 계약 미해결 범위 제외. F02/F04와 G01~06/V01~06/R3-P01, 이전 DATA02C 반출 및 복구 제한 유지. G03 기존 동일 owner 격리 판정만 유지. 최종 범위는 독립 검토 및 사용자 승인 후 확정. 공통 CORE 파일 변경이 필요하면 기존 테스트 및 관련 감사 사례 회귀, 실제 업무 호출 추적 및 Windows 시험. 현재 테스트 미실행.

| 사전 정의 합성 수용 사례 | 기대값 |
|---|---|
| 동일 결제 내 2팩×1, 1팩×2 상품주문 | 배송 2개, 2팩 포장 각각 1개; 체크리스트 2팩×2 |
| 상품주문 1팩×10/최대4 | 4/4/2, 3개 박스, 대표 숫자 최댓값 원문 유지 |
| 동일 외부 번호 다른 계정 | 별개 주문·배송, cross-account FK 거부 |
| 반복 응답/동일 응답 재처리/일부 필드 부재 | 중복 주문·수요·이력 없음; 기존 확인값 보존, 최신성 추정 금지 |
| 완전 취소/검증된 잔량7/불확실 수량 | 제외/4+3/해당 배송 보류(미동결 조건) |
| 완료 배송 재등장 및 출고 후 클레임 | 신규 포장 없음, 기존 송장과 완료 이력 보존 |
| 잘못된 코드/정상 별도 배송 | 오류 배송만 보류, 정상 배송 계획 유지 |
| 거래 실패/계정 불일치/동일 command 재실행 | 전체 해당 반영 롤백/차단/기존 결과, checkpoint 및 scope 일치 |
| 동결 후 변경/발행 결과 누락·중복/UNKNOWN | 기존 동결 보존, 허위 완료 및 재발행 없음; 실제 권위 시점 미확정은 운영 차단 |
| 합성 한도 초과 및 기존 F01/F05/F06/F07 회귀 | 압축 계산 후 안전 보류, 기존 마스터 관리·포장 계약 유지 |

## D4 — 독립 설계 검토 수용조건 및 D5 구현 경계 (2026-12-03)

기준: DATA03-ORDER-IDENTITY-DESIGN-QA-01 D3 독립 결과의 VERDICT/FINDINGS/AUDIT_REPORT. D3 방향 CONDITIONAL_PASS; 신규 제품 결함 0(미구현). C01~C04는 구현 수용조건이며 VERIFIED 처리하지 않는다. 아래 계약은 사용자 승인 대기인 D5 합성 범위의 보완안이다. 이전 D2의 확정 업무 규칙, R11/R12, 공통 정책 및 운영 차단은 변경하지 않는다.

### C01 (HIGH) — 관계와 Run 귀속
- 초기 일반 네이버 합성 업무만 account+productOrderId에 대응하는 하나의 item과 하나의 shipment를 양방향으로 강제한다. 단순 pair PK 및 수량 합계뿐 아니라 같은 item의 복수 배송, 같은 배송의 복수 item, 다른 계정 및 부모 order 재귀속을 차단한다. 유효 배정 수량은 확인된 유효 주문수량과 일치해야 한다. 다른 채널/합포장/분리배송까지 전역 UNIQUE로 고정하지 않는다. 실제 외부 유일성·변경 계약 V01은 미확정.
- 현 배송의 업무 소유권과 관측 버전을 Ops 명령 거래 안에서 조건부 검사하고 freeze와 함께 기록한다. 완료/발행/전송/UNKNOWN 또는 다른 활성 Run의 대상은 재동결·재발행 금지. 미발행 보류의 해제/이월은 별도 승인된 계약·증거가 마련되기 전 자동 수행하지 않는다. revise는 기존 scope의 revision 비교와 대상 제한을 유지하고 과거 이력을 보존한다. EXCLUDED로 미해결 업무를 숨겨 완료하지 않는다. 빈 마감에도 확정 조회 범위와 미해결 대상 부재의 증거가 필요하다. D5에서는 mock으로만 검증하며 실제 완료/복구/이월 권한은 없다.

### C02 (HIGH) — 기존 관리형 명령 및 검증기 연결
- `WorkflowStore._command()`의 canonical intent, before/after, 기존 operation_registry 및 audit_trail 저장을 확장한다. `WorkflowRuntime.execute()`와 `_ManagedStore._command()`의 계정 gate, dispatch 선행 예약, `_validate_history()` 검사를 유지한다. 계정/업무/관측 occurrence 및 coverage, 대상 및 관측 버전, 적용 master identity/generation/schema/revision/contract, scope revision, 계획/결과의 불변 참조와 hash를 intent 및 전후 증거에 연결한다. 같은 key 다른 payload는 거부, 같은 key 동일 payload는 역사 결과 반환만 허용하며 새 외부 실행 권한이 아니다.
- 주문·배송 현재값, 관측/업무 이력, 보류, 합성 checkpoint, 동결과 명령 receipt는 해당 업무 명령의 동일 Ops 거래로 반영한다. 실패 시 함께 롤백. 기존 raw 저장/dispatch 예약은 별도 경계 유지. `_validate_history()` → `backup._snapshot()` → `_validate_workflow_recovery()`의 현재 정확 스키마 및 ledger 검증을 신규 합성 도메인에 필요한 범위로 확장하고 전후 증거와 실제 관계/현재값을 양방향 대조한다. 단순 테이블 이름 whitelist 추가, validator 생략, 별도 lifecycle/registry/backup/retry 엔진 금지. 기존 `_run`/`_accept_reconciliation`, 명령 대사 및 cleanup 경로에도 동일 증거 검사 적용. 기존 스키마/호출 호환 회귀, 미지원 신규 backup/restore/attach/reopen은 안전하게 차단. 해당 관리형 검증기까지 확장할 수 없으면 순수 resolution 및 배송/포장 연결 시험까지만 수행하고 통합 완료를 주장하지 않는다.
- 원본 저장은 기존 request_attempts 및 reserve_attempt/save_raw를 재사용한다. response_records가 필요할 때 HTTP/업무 해석 의미와 attempt_code 참조만 추가하고 저장/파일 ID/재시도 장부를 중복 관리하지 않는다. STORED는 보존 증거이지 Apply 성공이 아니다. 외부 원본은 읽지 않는다.

### C03 (MEDIUM) — 관측 occurrence 및 coverage
- 동일 합성 응답 식별자+객체 경로+subject kind/정규화 역할의 occurrence는 하나의 안정적인 target 및 의도에 결합한다. 다른 target/의도 재할당은 충돌 보류. 역할이 다르면 명시적으로 구분한다. 동일 응답의 재실행은 멱등, 새 응답의 동일값은 관측 근거만 보존하고 업무 변경 이벤트·수요는 증가시키지 않는다. 관측 부재/null/empty/정상 및 last-confirmed/freshness를 분리. 동일 시각 충돌·순서 불명은 보류하며 수신순서/상태 서열로 최신성 추정 금지. 주소 변경 후 불완전 그룹 병합 금지.
- D5는 실제 API cursor가 아닌 명시적인 합성 coverage만 사용한다. 기대 범위, 페이지/대상의 확인 결과, 처리·보류 및 재처리 증거를 동일 Apply 거래에 저장한다. 합성 checkpoint는 연속적으로 확인되고 반영된 범위까지만 전진; 안전한 보류 전진 허용은 V06 미확정이므로 D5 기본 후보에서는 gap/FAILED/UNKNOWN/미해결 보류가 있으면 그 범위를 넘지 않는다. SUCCESS/PARTIAL/FAILED 구분을 보존하며 기존 SUCCEEDED token으로 부분 실패를 숨기지 않는다. 주문 변경 및 checkpoint 장애 주입 시 함께 롤백 검증. 실제 수집 완료 판정 및 상태 매핑은 보류.

### C04 (HIGH) — 박스 대응 후 대표 선택
- 기존 쿠팡 대표 함수의 10/12자리 ASCII 숫자, 숫자값 중복 거부, 원문 보존, numeric max 계약을 신규 공통 도메인에 한 번 이식한다. 번호 크기가 실제 발행 순서와 언제나 같다는 증명은 아니다. 순수 함수의 검증과 배송 연결 검증은 구분한다.
- 모의 결과 연결 전에 Run+scope revision+shipment+box ordinal의 기대 집합과 실제 모의 결과의 일대일 대응, 계정/배송/발행 세대/불변 증거, 다른 박스·배송의 숫자값 중복을 확인. 누락·초과·귀속 오류·중복·변경 payload는 대표 선택 및 완료 차단. 동일 결과 replay는 역사 결과로 처리한다. 파일행 순서나 단순 수량 일치만으로 매칭하지 않는다. 전체 검증 성공 후 대표 선택. 실제 Excel 출력, 발행, 부착, API 등록 및 인계 증거와 mock은 서로 다른 의미. V05 재발행·무효화·번호 재사용 계약은 미확정이며 실제 수행 금지.

### D5 합성 한도 및 적용 snapshot 후보
- 한 합성 cohort는 동일 master identity/generation/schema/revision/contract의 성공한 read_codes 결과를 사용한다. 기존 _TEST_BATCH=256 및 내부 구성/물품/규격 조회 제한을 유지하고 임의 분할로 다른 revision을 섞지 않는다. 구현 시 기존 입력 제한을 소스에서 재확인한 후 배송 수/입력 건수/코드·구성·규격/배송별 박스/배치 총 박스/출력행의 명시적 합성 상한을 기존 테스트 계획에 수치와 근거로 기록한다. 기존 256 이하 코드/입력 제약 이외에 운영 숫자를 확정하지 않는다. D5 호출은 배치 및 배송별 한도를 명시하고 상한 누락은 실행 거부한다. 선검사 → 동일 snapshot 조회 → 배송별 압축 plan_delivery → 전체 합산 한도 확인 → bounded mock 결과 순서; 상한 초과 시 큰 객체를 먼저 만들지 않는다. 배치 초과의 영향 범위는 합성 거래 계약에서 명시하며 정상 배송의 독립 계산 및 이력은 보존한다. 실제 출력 행 생성은 제외.
- F02: 합성 snapshot 권위 경계만 제안한다. 성공한 최신 해당 cohort 조회의 증거를 계획 및 scope와 연결하고 Ops 관측 버전 CAS를 동일 거래에서 검사. master owner 보류/UNKNOWN 후 과거 DTO를 새 업무에 채택 금지. 실제 두 DB 간 시간차 및 권위 시점은 미해결이며 단순 재조회가 분산 원자성을 보장하지 않는다. 변경 확인 시 미발행 범위만 재계획/개정 가능하다는 방향, 발행·전송·UNKNOWN 증거 보존 및 대사 원칙 유지. 실제 권위 시점/재계획 정책 사용자 승인 전 운영 출고 차단.
- F04 및 R3-P01 OPEN/위험 유지. 기존 Workflow 전체 ledger 검증의 성능도 운영 활성화 전에 측정한다. 신규 캐시/이력 엔진은 현 단계 불필요.

### D5 실행 및 완료 조건 (승인 후)
기존 OwnedRoot/DisposableDatabase 및 관리형 Workflow를 확장하는 제한적 합성 구현 후보. 명시적 내부 관측→4관계/현재값/이력/보류/coverage Apply→실제 기존 read_codes→배송별 plan_delivery→조건부 freeze/revise→합성 박스 매칭/대표 선택·mock evidence를 하나의 업무 경로로 검증한다. C01~C03 선행, C04 연결 전 충족. 실제 외부 키 DDL, 옵션 fallback, API 잔량/상태/배송키, 실제 cursor·완료, 발주확인/외부 쓰기, Excel/실제 발행/등록/복구, 운영 경로/자료 접근·반출 제외. 기존 CORE를 변경하면 영향 범위 명시 및 기존 CORE 521건 회귀, 관련 기존 상품 시험 및 독립 사례, 신규 정상/충돌/롤백/대사/모의 완료 검증, Windows 시험 및 독립 구현 감사 수행. 기존 시험 삭제·완화 금지. 실제 업무 진입점 미연결이면 단독 완료로만 기록한다. G01~06/V01~06/V07-B, F02/F04/R3-P01, QA04 F08/F12, GOV-01 및 반출 제한 유지. G03 동일 owner 격리 판정 및 F01/F03/F05/F06/F07 VERIFIED 유지.

## D5-A — 합성 주문 판단·상품/포장 연결 구현 (2026-12-03)

사용자 D5 승인: 이번 대화의 “그래 다음가자”. D4 C02의 명시된 fallback 범위 적용. 기존 `_ManagedStore._command()`의 `_validate_history()`가 `backup._snapshot()`에서 정확한 테이블 집합과 `_validate_workflow_recovery()`의 명령 ledger를 검사하는 실제 호출 경로를 확인했다. 신규 주문 테이블만 추가하거나 기존 검증을 우회하는 방식은 채택하지 않는다. 이번 증분에서는 순수 도메인 판단 및 실제 기존 조회/포장 연결까지만 구현했다. 전체 D5 통합 완료, DB 적용 및 Run 동결/마감 완료가 아니다. D5-B라는 나머지 통합 작업 구분은 개발 측 선택이며 공통 정책/확정 업무 규칙 변경이 아니다.

### 실제 재사용 및 구현 계약

- 신규 `src/logistics_core/order_resolution.py`: `Observation`, `PriorDelivery`, `Decision`, `resolve_observation()`, `PlanningLimits`, `DeliveryCandidate`, `CohortPlan`, `plan_cohort()`, `representative_tracking_number()`. 네이버 일반 배송의 합성 입력 한 건은 (account,item_key)로 구분한다. order_key는 결제 관계. `identifiers.parse_identifier()` 및 기존 `_int`, `_text` 검증 재사용. `Observation.version`은 이미 신뢰할 수 있다고 가정한 합성 관측 순서이며 API timestamp/수신 순서 아님. status/confirmation/claim은 외부 상태의 실제 매핑이 아닌 내부 시험값. destination_ref는 합성 참조이며 실제 주소를 다루지 않는다. selected code 원문 보존, 상품코드 fallback 및 외부 링크 검증 없음.
- `resolve_observation()`은 등록/갱신/유지/제외/보류/대사 후보/이력 판단만 반환. 동결/발급/전송/불확실 이전 업무는 보류, 완료는 이력만, 외부 출고 관측은 대사 후보(자체 성공 또는 실제 인계 아님). 발주확인 후 미출고 클레임은 중요 보류, 확인 전 정상 취소는 제외/보류/검증된 잔량 재계획 후보. 철회·재배송·재활성화·미발행 Run 해제는 권한 미확정으로 자동 재개하지 않는다. 필수 정보 불충분/충돌은 보류하며 이전 확인 정보를 실제 갱신하지 않는다. 과거 부모/ID/occurrence 및 순서 비교는 공급한 prior에 한함. 문법/형식상 잘못된 정규화 입력은 호출 계약 위반, 배치 거부. 실제 원본 오류를 배송별 보류로 정규화하는 Adapter는 미구현.
- `plan_cohort()`는 기존 실제 `ProductMasterRepository` 객체만 받고 `read_codes(codes,contract_id=...)` 한 번 호출, 실패/UNKNOWN/닫기 실패 결과의 snapshot 채택 금지, 성공한 `MasterSnapshot`을 반환 및 배송별 기존 `plan_delivery()`에 직접 전달. 별도 DB 연결/조회/포장·운임/상품 식별 구현 없음. 모든 대상이 제외되어도 실제 master/contract 확인. 같은 계정의 명시적 관측 집합 한정: 동일 관측 재입력은 1회 계산, 동일 occurrence를 다른 target/내용에 연결하거나 한 target의 다른 관측을 한 cohort에 함께 전달하면 배치 거부(이력 순서 적용 및 coverage 아님). 다른 계정의 cohort는 별도로 계산, 미관측 주문을 취소로 처리하지 않는다. 현재 관측으로 계산한 후보만 반환하며 미조회 대상·완료 Run 포함 전체 누적 체크리스트 생성 기능은 아님. KEEP의 수량은 현재 계획 후보이지 신규 수요 또는 delta가 아니다.
- 합성 한도: 호출자는 deliveries(1~기존 `_TEST_BATCH=256`), boxes_per_delivery, boxes_per_cohort(각 양의 64bit 정수)를 모두 명시. 입력 관측 최대 deliveries, prior 최대 256, 고유 코드 최대 256, 일반 상품주문당 한 line. 기존 `_read_packing()`의 고유 물품/물품별 규격 및 규칙 최대 256 유지, 분할 조회/다른 revision 혼합 금지. 배송별 압축 계산 후 배치 총 박스 검사; 전체 초과 시 `HELD_COHORT_LIMIT`, 체크리스트 없음, 개별 압축 결과는 진단용 보존. 배송별 초과/코드 오류는 해당 계산 결과만 HELD, 다른 정상 배송 후보 유지. 실제 박스/출력 행 생성 없음. 운영 한도/자원 계약 아님.
- `representative_tracking_number()`는 기존 쿠팡 `coupang_phase6.py:197–214`의 숫자 최댓값, ASCII 10/12자리, 숫자값 중복 차단, 원문 보존 계약을 신규 공통 도메인에 한 번 이식(합성 tuple 입력/ValueError). C04의 순수 선택만 해당. 실제 Run/scope/박스 매칭, 타 배송의 송장 중복, 모의 importer 및 발행/등록/완료 처리 연결은 미구현이며 이 함수를 송장 등록 가능 판정으로 사용하지 않는다.

### 완료 및 미완료 조건

신규 시험 `tests/unit/test_order_resolution.py` 18/18, 기존 `test_product*.py` 72/72, Linux 비root Python 3.13.5 SQLite 3.46.1. 정상 경로에서 실제 read_codes 1회, 2팩 배송 2건을 독립 계산/동일 포장 수요 2박스 집계, 10팩 4/4/2, 잔량7 4/3, 다른 계정 동일 키 구분, 변경된 물품 최대 2팩에 따른 5박스 재계획, 기존 snapshot 보존, 양의 64bit 최대값 압축 한도 보류, 동일 응답 반복/충돌 및 실패 조회 검증. 초기 시험의 출고 관측 fixture가 같은 occurrence를 변경하여 예상대로 충돌했으므로 새 occurrence 및 순서를 부여해 정상 출고 대사 시험을 바로잡았고 별도 충돌 시험은 유지했다. 기존 시험 변경 없음. 기존 CORE 521건 및 이전 독립 감사 재실행은 이번에 생략(기존 코드/시험 무변경, 실제 Workflow 통합 때 수행). 개발 증거는 `qa/DATA03_ORDER_IDENTITY_D5A_TEST_RESULT.txt` 참조.

D5-B: 기존 관리형 명령과 실제 주문·배송 DB Apply, 양방향 관계/FK/소유권, 영속 occurrence/coverage 및 rollback/COMMIT 관측, 기존 validator의 실제 projection 및 ledger 확장, freeze/revise/finish_close의 실제 업무 증거, 박스 매칭·대표 선택·모의 마감 통합을 구현해야 한다. D5-A 후보를 직접 실제 명령에 연결하기 전 C01~C04 전체를 충족하고 실제 호출 회귀를 검증한다. 신규 lifecycle/registry/DB/backup/retry 엔진 금지. 이 증분의 API는 운영 권한 없음. D6 통합 독립 감사 전까지 C01~C04 종결 금지. F02/F04 OPEN, R3-P01 및 G01~06/V01~06/V07-B, QA04/GOV-01/반출 제한 유지. F01/F03/F05/F06/F07 기존 검증 범위 유지. 실제 운영 DB/외부 API/원본 접근 없음, 사용자 PC/Git/Windows 미확인.


## D5-B R1 — 합성 주문·배송 관리형 Workflow 통합 (2026-12-03)
- 작업 중간본의 신규 order_workflow.py/test_order_workflow.py는 남아 있었으나 기존 CORE 연결 파일 4개는 D5-A 원본으로 돌아가 있었다. 원인 경위 미확인. 이전 PASS 로그는 최종 소스 증거로 사용하지 않고 기존 파일 연결을 재구현 후 전 시험 재실행하였다. 19건 중 18건 PASS/재개방 오류 1건을 수정한 뒤 최종 주문 37/37, 상품 72/72, CORE 521/521 PASS (Linux 비root Python 3.13.5, SQLite 3.46.1), 총 630/630. Windows 미실시.
- 신규 order_workflow: ORDERS 7개 테이블(orders/order_items/shipments/shipment_items/order_observations/order_coverage/mock_box_tracking)과 기존 work 계정 인덱스, 계정별 일대일 일반 네이버 합성 배송 및 관측 occurrence/coverage, 기존 order_resolution.resolve_observation/plan_cohort, 기존 ProductMasterRepository.read_codes/plan_delivery 직접 활용. 배송별 및 배치 한도 호출자 지정(최대 256 배송, 4096 mock 박스), 실제 운영값 아님.
- 기존 WorkflowStore._snapshot/_command/finish_query/freeze/revise/finish_close 및 begin 확장: 계정별 order projection을 기존 명령 전후 증거에 포함, 조회 반영과 checkpoint 동일 거래, 부분 실패 구분, 보류된 조회 중 정상 배송의 부분마감 허용, Run 귀속과 scope revision, 전체 모의 박스 검증 후 기존 대표 선택. 기존 database/operation_store 및 registry/audit/dispatch/gate/관측 기능 그대로 사용. workflow_runtime.create(order_config=...) 신규 합성 모드, order_view(), 기존 실행 경로 연결. 기존 workflow_recovery/backup validator 확장: 현재 관계 및 ledger projection 연속성/명령 delta 검증, 기존 무결성 보류/cleanup 경계 유지. 기존 스키마 모드는 기존 계약 유지. 별도 lifecycle/DB/registry 엔진 없음. 기존 쿠팡 프로젝트 의존 및 변경 없음.
- 구현 경계: mock 모드 receipt v2, 공개 재개방/backup/rollover 금지, 실제 외부 API/발주확인/송장 발행·등록/출력·합포장·운영 DB/외부 링크/재시작·복원 미구현. frozen hold 해제/재동결/이월 미구현. close는 동일 owner 최신 master 조회 결과와 기존 freeze snapshot 일치 확인, 분산 원자성은 보장하지 않음. 현재 ledger 및 이력 검증 성능 미측정. 별도 이전 독립 감사 시험 재실행 없음. D6에서 C01~C04 및 경계 검증 필요. F02/F04 OPEN, R3-P01 및 G01~06/V01~06/V07-B/QA04/GOV-01/반출 제한 유지. F01/F03/F05/F06/F07 기존 검증 범위 유지.


## D5-B R2 — D6-F01 무결성 보완 (2026-12-04)

- `workflow_store.py`: `_workflow_ddl()`로 기존 초기화 DDL 조합을 추출(정의 동일). `_command()`의 order_config 모드에서 기존 `_validate_history()`를 실제 쓰기 거래의 전/후에 호출한다. 최종 검사는 기존 operation_registry/audit_trail INSERT 후 COMMIT 전 수행하여 전체 계정의 현재 projection을 기존 ledger의 replay와 대조한다. 다른 계정의 미기록 변경 및 현재 상태 불일치는 동일 업무 거래 롤백. 기존 `_hold_confirmed_integrity`로 확인된 무결성 오류만 owner 보류. `reconcile_command()`에서도 기존 history 검증 연결. 기존 별도 dispatch 예약의 일회성 계약 유지; 보류 시 기존 예약을 삭제하거나 강제 정리하지 않는다. 기존 non-order 모드 초기화와 실행 계약 보존.
- `workflow_runtime.py`: `_ManagedStore._check()`의 order_config 모드에서 `validate_schema()` 실행(정체성 조회 전). 예상 밖 schema object를 preflight/dispatch 예약/실제 업무 명령 및 기존 검증 호출에서 차단. 기존 `_hold_confirmed_integrity` 재사용. preflight 읽기 실패는 기존 UNKNOWN 반환 계약 유지; 사전 주입된 스키마 객체나 별도 선행 예약을 강제로 되돌리지 않는다.
- `order_workflow.py`: `_expected_schema()`는 기존 DDL 원문을 임시 in-memory SQLite에 한 번 컴파일하고 현재 SQLite가 생성하는 자동 인덱스까지 포함한 type/name/tbl_name/sql 목록을 기준으로 사용(프로세스 cache). 사업 DB 연결 엔진 아님, 실제 파일 없음. `validate_schema()`를 기존 `validate_projection()`에도 연결; 추가/변경/누락 schema object 및 temp schema object 거부. `apply_query()`의 기존 변경 SQL에 의도된 배송·수량을 기록하여 최종 DB 값 및 coverage와 정확히 대조. `_validate_query_outcomes()`를 기존 `validate_transition()`에 연결, 당시 before/after의 PLANNED/EXCLUDED/HISTORY/FROZEN_UNCHANGED/HOLD/MISSING과 state/reason/quantity/plan 계약 검증. 예외 HOLD/MISSING에서 보호 상태/이전 관측 보존 조건 유지. 역사 결과를 오늘 상태와 강제 비교하지 않는다. 별도 상품 조회/포장/운임/업무 엔진 없음.
- `tests/unit/test_order_workflow.py`: 기존 19건 변경 없이 신규 6건 추가. R1의 37개 주문 시험은 43개로 증가. 추가 schema 객체 4종, 두 감사 변조 시나리오, 동일 거래의 상태/수량/계획 변경 fault injection, 다른 계정 변경 fault injection, coverage와 최종 상태 불일치, 예약 후 스키마 변경, rollback/owner hold/후속 조회·cleanup 차단을 검증.
- `scripts/d6_r2_test_evidence.py`: Windows 증거 수집용 시험 실행 래퍼. 기존 unittest 그룹을 실행하며 소스/시험 파일 53개 해시를 전후 기록, package import 경로 확인, 원시 로그/환경/종료코드/시험 수를 임시 ZIP에 보존. Linux에서 주문 그룹만으로 래퍼 smoke 실행 성공(43건). 전체 Windows 실행 미실시. 운영 파일 또는 자동 업로드 없음. 공유 전 사용자 검토.
- `backup.py`, `workflow_recovery.py` 및 다른 기존 소스/시험은 수정하지 않았다. 기존 validator 호출을 사용하므로 스키마 변경이나 이관 없음. 감사 제출 53개 소스/시험 중 4개 변경, 49개 동일. 이전 R11/R12 및 공통 개발 정책/환경 지침 불변. 기존 쿠팡 운영 소스 및 DB 변경/의존 없음.


R1 독립 FAIL, R2 개발 자체 검증 643건, 독립 재검증 대기. D6-R01/R02 및 F02/F04/R3-P01, 기존 운영/반출 게이트 유지. 실제 API 및 운영 활성화 미승인. 상세 개발 검토: `qa/DATA03_ORDER_IDENTITY_D6_QA01_R1_DEVELOPMENT_REVIEW.md`.


## D5-B R3 — D6-F01 역사적 reason/plan 일치성 (2026-12-04)

R2 독립 재검증에서 R1 스키마·계정간 변조는 방어되나 R2-A HOLD reason 및 R2-B PLANNED plan의 변경이 apply_query 내부 후조건 이후 발생하면 동일 거래에서 APPLIED로 기록되는 문제 확인. D6-F01 HIGH REOPENED 수용. 실제 공개 입력에서 동일 공격 가능 여부는 미입증.

기존 `apply_query()`의 기대 배송/배정 행을 재사용한다. `_delivery_digest()`는 계정 내 배송 및 배정 전체 행을 (account,target) 순으로 정렬한 정규 JSON의 SHA-256으로 계산한다. reason, 정확한 plan_json, 수량, Run/대표 참조까지 포함. 기대값은 SQL 결과를 다시 읽어 도출하지 않고 기존 결정 경로에서 생성한 기대 행을 사용한다. 기존 coverage detail_json에 `delivery_digest`를 저장하고, 기존 국소 정확 일치 검사 이후 frozen `_QueryEvidence(success,coverage,delivery_digest)`를 반환한다. `_ManagedStore._command()`에서 기존 `WorkflowStore._command()`로 선택적 내부 verify_final 콜백을 전달, 기존 전역 검증과 ledger 저장 후 동일 쓰기 거래 마지막에 원래의 immutable evidence와 실제 coverage/배송/배정 대조. 별도 거래, 저장소, registry, 상품 조회, 계산 엔진 없음. 기존 validate_transition()은 FINISH_QUERY의 당시 after order_domain을 digest와 대조; 기존 HOLD/MISSING/동결/완료 보호 규칙을 유지. 동일 과거 요청은 기존 history 사전 검증을 거쳐 결과 반환. 다른 계정 검사 및 기존 무결성 보류/UNKNOWN 계약 유지.

이 변경은 합성 신규 DB의 증거 계약 강화이며 DDL 변경은 없다. digest 없는 R2 과거 query receipt를 자동 승인/이관하지 않는다. 일관되게 모든 저장 증거와 digest를 다시 작성하는 공격에 대한 외부 서명 또는 독립 신뢰 앵커는 아님. 실제 운영 DB/권한/복원/재시작/출고 및 성능 검증 미승인. 기존 freeze/revise/close 명령의 별도 포장 판단을 재개발하지 않으며 정상 통합 회귀로 검증. 전역 이력 검증에 추가 정규화/해시 비용이 있으므로 D6-R02 미해결. F02/F04, R3-P01, G01~06/V01~06 및 기존 차단 유지.

개발 측 Linux 비root: 제품 47+72+521=640/640, R2 원본 독립 클래스 17/17 재실행 총657/657. 신규 회귀 4건(기대 사유/출력명/운임 변경, 일치하도록 변조한 coverage digest와 실제 결과, 최종 replay 이후 변경, 과거 영수증 digest 누락/불일치). 이전 감사 시험 원본 수정 없음. Windows R3 실행 대기, 독립 재검증 대기. 상세 QA 검토·재검증 요청 참조.
