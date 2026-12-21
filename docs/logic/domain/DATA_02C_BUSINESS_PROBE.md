# DATA-02C 업무 구조 및 식별 관계 후보 진단

2026-12-02. 대상은 이미 수집한 3개 Run의 5개 채널별 폴더, 총 126개 응답이다. 추가 API 수집은 승인되지 않았으며 소진된 marker 및 기존 원본을 그대로 보존한다. 기존 수집기·CORE·반출 코드 변경 없음. 기존 진단에서 원본 126개 검증 및 8개 구조 불일치가 확인되었다(사용자 제출 출력). 현재 변경은 분석 준비이며 상품 매핑 및 DB 설계 확정이 아니다.

## 범위 및 출력 계약

- `scripts/data02_business_probe.py`는 기존 `data02_structure_probe.inspect()`로 3개 Run/marker/저장 집계를 검사하고, 각 폴더의 `load_collection()` 및 원본 SHA256, 경로/자료형 검증을 다시 수행한다. 정상/빈 118개와 불일치 8개를 모두 검사한다. `P`는 26개 route에 대한 고정 후보 경로 643개, `JOINS`는 식별 관계 후보 6개다. 26개 응답을 확보했다는 뜻이 아니다. n_bundle은 미확보로 기록된다.
- 출력 `routes.<route>.observed`는 해당 route의 저장 원본을 관측했는지, `types`는 각 공개 후보 경로에서 관측된 자료형의 합집합이다. 미관측 경로는 생략한다. 배열이 비어 있을 때 요소 경로는 미관측이다. 자료형/경로 부재는 필수 여부, 레코드별 공존 또는 모든 레코드의 완전성을 뜻하지 않는다. 임의 raw key 및 값은 출력하지 않는다. 대상 경로는 공식 문서와 기존 코드에서 선택한 후보이며 전수 스키마가 아니다.
- 로컬 후보 비교: 쿠팡 주문 vendorItemId ↔ 상품 상세 vendorItemId, 주문 externalVendorSkuCode ↔ 상품 상세 externalVendorSku; 네이버 주문 productId/originalProductId/groupProductId ↔ 상품 목록 channelProductNo/originProductNo/groupProductNo, 주문 sellerProductCode ↔ 목록 채널상품 sellerManagementCode 후보. ID는 양의 정수형 값 또는 숫자 문자열의 정확한 문자열 일치, 판매자 코드는 비어 있지 않은 문자열의 정확한 일치만 비교한다. 공백 제거·대소문자 변환·코드 숫자 변환 없음. 후보 결과 NO_SOURCE, NO_TARGET, NO_MATCH, SOME_MATCH, ALL_OBSERVED_SOURCE_MATCH는 표본의 비어 있지 않은 유효 비교값 집합에서의 교집합 여부/포함 관계이며 일대일 매핑·유일성·동일 상품·전체 주문의 커버리지 증명이 아니다. 미수집 상세나 빈 값·부적격 값은 포함되지 않는다. 실제 값, 개수, 해시, 순서, 관계 그래프는 출력하지 않는다.
- n_standard의 빈 최상위 객체 관측 여부, 비어 있지 않은 객체 관측 여부 및 공식 문서상 올바른 후보 경로를 검사한다. 기존 UNEXPECTED_ENVELOPE 분류는 변경하지 않는다.
- 실제 DB/Excel의 값 연결 검사는 이번 범위 밖이다. 운영 DB를 읽지 않는다. 이미 확보한 상품관리 파일과 ProductsDB의 스키마 비교 및 합성 표본 작성은 분석 결과 확인 후 수행한다. 테스트용 합성 예시는 실제 원본을 복제하지 않고 독립적으로 작성하였다.

## 공식 명세 근거 (2026-12-02 검색 확인)

- 쿠팡 주문: https://developers.coupang.com/ko/api/shipments/po-list-query-by-minute , https://developers.coupang.com/ko/api/shipments/single-po-query-using-shipmentboxid , https://developers.coupang.com/ko/api/shipments/single-po-query-using-orderid . 주문 옵션 vendorItemId, shippingCount, externalVendorSkuCode. 상품 상세 https://developers.coupang.com/ko/api/products/querying-product 의 items[].vendorItemId 및 items[].externalVendorSku. 두 판매자 코드의 연결은 공개 문서에 근거한 후보로 실제 DB 매핑 확정 아님.
- 네이버 주문: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-pay-order-seller , https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-with-conditions-pay-order-seller . 상품 목록 https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product , 원상품 https://apicenter.commerce.naver.com/docs/commerce-api/current/read-origin-product-product , 채널 https://apicenter.commerce.naver.com/docs/commerce-api/current/read-channel-product-1-product , 그룹상품 https://apicenter.commerce.naver.com/docs/commerce-api/current/read-product-product . 상품 코드·옵션 경로는 후보로 점검한다.
- 표준형 옵션 https://apicenter.commerce.naver.com/docs/commerce-api/2.90.1/get-standard-option-by-category-product : useStandardOption 및 standardOptionCategoryGroups 배열, 그룹 하위 optionSetRequired. 기존 수집기 최상위 optionSetRequired 검사와 다르다. 실제 5개 응답의 해당 경로 관측은 미확인. 판매 옵션 https://apicenter.commerce.naver.com/docs/commerce-api/current/get-option-guides-by-category-id-product .

## 안전성 및 승인 경계

- 기존 126개 진단의 고정 경로/Windows guard/ACL/read_safe 및 코드 해시 검증을 재사용한다. 신규 명령은 신뢰된 비공유·비동기화 PC 경계에서만 실행하며 임의 Run/경로를 받지 않는다. 실제 API, 인증, 운영 DB 및 쓰기·ZIP 생성 기능을 호출하지 않는다. 모든 예외는 고정 stage와 BLOCKED로 출력한다. 기존 marker나 활성화 스위치를 변경하지 않는다. 신뢰된 저장소에서의 관측이며 동일 권한 공격자나 악성 Python 환경을 방어한다고 주장하지 않는다.
- 기존 F08 보고서 저장 ACL, R03 ZIP 경합, R01 재식별 및 D01 전체 스키마 검증은 OPEN, 기존 반출 FAIL 유지. 신규 도구는 파일 보고서를 작성하지 않으므로 F08 경로를 사용하지 않으며 F08을 해결한 것으로 표시하지 않는다. 실제 자료에서 생성한 합성 JSON은 아직 작성/승인하지 않았다. 출력은 원본 값이 없는 제한 집계라도 사업정보가 될 수 있다. **상세 출력 공유 전 변경 범위 제한 독립 검증 및 사용자 검토 필요**. 원본, 실제 식별값, 인덱스·저널, 인증 및 보고서 파일 외부 전달 금지.

## 실행 및 완료 기준

- 실제 활성화 버전에서 신규 시험만: `python -B -X utf8 -m unittest discover -s tests\unit -p "test_data02_business_probe.py" -v` (8개). `--plan`은 파일 접근 없이 범위를 확인한다.
- 제한 독립검증 전에는 실제 자료 상세 출력을 공유하지 않는다. 현지 로컬 분석 명령: `python -B -X utf8 scripts\data02_business_probe.py --confirm-private-storage`. 실행 자체는 읽기 전용이지만 상세 출력은 승인 전 로컬 유지. BLOCKED 시 stage만 제출.
- Linux 비특권 Python 3.13.5에서 잠금 기준 126/126(118 기존+8 신규), 기존 활성화 코드에서 신규 8/8 통과. Windows 신규 시험과 실제 자료 관측 및 독립 검증은 미실시. CORE 전체 시험은 재실행하지 않았다.
- 이후 출력 결과 검토 → 필요한 필드의 합성 예시 및 실제 업무 규칙 비교 → ProductsDB/상품 Excel 비교 → DATA-03 설계. 미확인 경로를 임의로 매핑하지 않는다. 추가 실제 호출 불필요, 사용자가 별도 승인하지 않음.
