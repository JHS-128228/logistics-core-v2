# DATA-02C 다음 작업: 실제 상품 매핑 검증 계획 (제안)

확보한 API 원본 126개 및 기존 DATA-01 구조·채널 상품 Excel을 재사용한다. DB 설계 및 기존 쿠팡 운영 프로그램 변경 전 실제 로컬 검증이 필요하다. 이번 F13 수정에는 DB/Excel 값 비교 구현 및 실행을 포함하지 않는다.

## 입력 및 범위
- 기존 `CompanyData/database/ProductsDB.db` (DATA-01의 고정 경로), `products.item_code` 및 필요 시 is_active / packing_group / product_packs / full_box_packs / shipping_type. ERP 독립, DB 쓰기·마이그레이션 금지. read-only 연결, 쓰기 중단, 실제 DB 접근 별도 승인. 원본 DB 미업로드.
- 쿠팡 주문 orderItems[].externalVendorSkuCode / vendorItemId ↔ 상품 items[].externalVendorSku / vendorItemId 및 sellerProductId. 현행 운영 프로그램이 주문 코드→item_code 직접 조회하는 사실과 신규 데이터 표본 검증을 구분.
- 네이버 일반상품: 주문 sellerProductCode / optionManageCode / productId / originalProductId ↔ 상품 목록 channelProductNo / originProductNo / sellerManagementCode, 상세 sellerCodeInfo.sellerManagementCode 및 optionInfo.optionCombinations[].sellerManagerCode / id. 상품 단위 및 옵션 단위 코드를 별도로 비교.
- 네이버 그룹상품: 주문 groupProductId, standardPurchaseOptions[].optionId/valueName ↔ groupProduct.specificProducts[].originProductNo, sellerCodeInfo.sellerManagementCode, standardPurchaseOptions[].optionId/valueName. 그룹번호만으로 개별 포장물품을 정하지 않는다.
- 상품 Excel/CSV: 기존 쿠팡 옵션 행, 네이버 상품/옵션의 행 또는 한 셀 복수 옵션 구조를 구분. 실제 헤더 및 원본 파일의 동일 시점/버전 확인 후 비교. 자료 미확보 또는 표본 부족 별도 분류.

## 확인 항목
1. 유효한 주문 상품코드/옵션 관리코드와 item_code의 정확 일치 및 미일치, 빈 값/자료형 이상, 활성/비활성. 판매자 코드는 임의 대소문자 변환·숫자 변환 금지. 외부 번호의 문자열/정수 비교와 구분.
2. 주문별 상품·옵션 식별번호가 동일 상품 상세에 실제 결합되는지, 동일 코드가 다른 포장 규칙을 가리키는지, 코드 중복 또는 일대다/다대일 관계가 있는지. 단순 값 집합 교집합과 구분.
3. 기존 Excel의 상품/옵션별 코드와 API 응답 동일성. 불일치는 버전 차이, 상세 표본 제한, 코드 누락, 상품 상태 등 구분 가능한 범위에서만 분류.
4. 집계 출력은 고정 항목과 승인된 집계만. 실제 코드/상품명/주문별 관계/원본/동적 키/해시 외부 공유 금지. F13 재검증 및 로컬 검증의 출력 안전성 검토 선행.

## 결정 보류
직접 매핑 유지, 별도 매핑 테이블 필요 여부, 옵션/그룹 처리, 수량→포장수요 변환, 배송 묶음, Repository/DB 계약은 실제 검증 후 사용자와 협의하여 확정한다. 미확인 필드를 추정하여 구현하지 않는다. 추가 API 호출 미승인, 합성 ZIP 반출 잠금 유지. 별도 범용 프로그램/DB 신설 없음.
