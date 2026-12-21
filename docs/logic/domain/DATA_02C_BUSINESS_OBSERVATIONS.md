# DATA-02C — 실제 업무 구조 탐색 분석 결과

2026-12-02. 사용자 PC stdout 제출 근거. 원본 데이터 직접 접근 없음. 감사 조건부 허용 범위의 탐색 분석이며 최종 매핑/DB 설계 승인 아님.

## 관측 결과
- DATA02_BUSINESS_PROBE_OK, 원본 126개 검증 보고, 기존 정상/빈 응답 118개, 기존 구조 불일치 8개 유지. 26 route 중 25 관측, 643 후보 경로 중 309 route별 경로 관측. 동일 경로가 여러 route에서 나타날 수 있으므로 309는 고유 업무 필드 수가 아님. 미관측 경로는 실제 부재 확정 아님.
- live_calls=0, export_created=false, report_written=false. stdout의 제한 공유는 실시. 독립 hash_check 출력 미제출(사용자 승인 UI 확인과 구분). F13 조건부 분석, 입력 불변성의 독립 실증 없음.

## 주문 및 상품 구조
- 쿠팡: orderId / shipmentBoxId / orderItems[]; vendorItemId, externalVendorSkuCode, shippingCount, holdCountForCancel, cancelCount 관측. 일/분 목록 및 주문번호 조회는 data 배열, 배송번호 단건은 data 객체. 배송 이력은 data.shipmentBoxId 및 data.details[]의 deliveryStatus, deliveryStatusDesc, updatedAt 관측. 반품 단건은 data 배열. 철회 목록은 빈 배열 관측, 상세 필드 미확인.
- 네이버: order.orderId / productOrder.productOrderId / productOrder.packageNumber, productOrderStatus 및 placeOrderStatus, quantity, claimType/claimStatus 관측. 조건형은 data.contents[].content, 단건 묶음 상세는 data[]; 주문 식별번호·원상품번호·채널상품번호는 문자열, groupProductId는 정수로 관측. 상품 목록 대응 번호는 정수. 옵션은 주문 optionManageCode 및 standardPurchaseOptions[].optionId/valueName; 상품은 detailAttribute.optionInfo.optionCombinations[].id/sellerManagerCode, 그룹상품 specificProducts[].standardPurchaseOptions[].optionId/valueName 및 sellerCodeInfo.sellerManagementCode 관측. 코드와 식별자 비교는 유형별 정규화 필요하나 판매자 코드를 임의로 숫자 변환하지 않는다.
- n_standard는 nonempty object 관측, useStandardOption boolean 경로 관측. 실제 Boolean 값, 전체 응답의 필수 필드 여부, 카테고리별 표준형 옵션 사용 여부 미확인. n_bundle 미관측. deliveryBundleGroupUsable boolean 관측은 그룹 사용 여부를 확정하지 못함.

## 관계 비교 (코드 JOINS/summarize 확인)
- `c_order_option_to_product_option`: `SOME_MATCH`
- `c_order_sku_to_product_sku`: `SOME_MATCH`
- `n_order_channel_to_product_list`: `ALL_OBSERVED_SOURCE_MATCH`
- `n_order_origin_to_product_list`: `ALL_OBSERVED_SOURCE_MATCH`
- `n_order_group_to_product_list`: `ALL_OBSERVED_SOURCE_MATCH`
- `n_order_seller_code_to_list_management_code_candidate`: `ALL_OBSERVED_SOURCE_MATCH`

비교는 채널/필드별 고유 값 집합의 교집합/포함관계만 확인한다. 빈 문자열 및 잘못된 ID는 대상에서 제외한다. 주문별 정확한 연결, 완전성, 중복/유일성, 옵션 단위 일치, ProductsDB item_code 일치 또는 업무상 의미를 증명하지 않는다. 쿠팡 SOME_MATCH의 원인은 표본 부족 가능성이 있지만 확정 불가.

## 다음 작업(제안, 미승인 설계)
1. 기존 F13을 검증된 목록/원본 재사용 방식으로 제한 수정, 원본 독립 Q10 및 회귀 확인 후 필요한 제한 재검증. 탐색 분석은 완료했으나 최종 업무 매핑 확정 전에 해결한다.
2. DATA-01 기존 ProductsDB 구조 및 채널별 상품 Excel과 API 필드 계약 비교. 실제 로컬 DB item_code와 주문·상품·옵션별 판매자 코드의 정확한 대응/유일성/빈 값/불일치/옵션 구성 확인. 실제 값·건별 연결 정보 없이 승인된 집계만 공유하는 최소 로컬 검증을 검토. 입력/필드/경계와 승인 조건 먼저 명시. 기존 쿠팡 직접 매핑은 이전 코드의 관측 사실이며 신규 네이버 적용 확정 아님.
3. 수량 및 배송/클레임 의미와 업무 규칙 협의. 매핑 테이블 필요성 및 Repository 계약은 검증 이후 결정. 자료 확보 필요성 확인 전 추가 API 호출 금지. DATA-02D 요구사항 확정 후 DATA-03 설계.

F08/F12/F13/R01/R03 ZIP/D01 및 실제 유래 합성 반출 FAIL 유지. 기존 원본과 marker 보존, 소진된 복구 수집 재실행 금지. 제품/시험/실행 잠금 변경 없음. 이번에 시험 실행 없음. 사용자 PC 반영/Git 상태 및 실제 원본 직접 확인 없음.
