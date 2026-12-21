# QA-04 공식 공개 API 문서 대조
확인일: 2026-12-01. 공개 개발자 문서 검색/열기만 수행, 실제 운영 API 또는 인증 호출 없음. 코드 route_request와 collect 정적 대조. 공개 문서의 검색 결과 및 열기 결과 버전/상세 노출이 일부 다름. 전체 응답 스키마·모든 계정 조건·서버 부수 효과의 실증으로 해석 금지.

| route | 방법 | 독립 공개 문서 근거 |
|---|---|---|
| c_daily | GET | https://developers.coupang.com/ko/api/shipments/po-list-query-paging-by-day |
| c_minute | GET | https://developers.coupang.com/ko/api/shipments/po-list-query-by-minute |
| c_shipment | GET | https://developers.coupang.com/ko/api/shipments/single-po-query-using-shipmentboxid |
| c_order | GET | https://developers.coupang.com/ko/api/shipments/single-po-query-using-orderid |
| c_history | GET | https://developers.coupang.com/ko/api/shipments/searching-delivery-status-change-history |
| c_returns | GET | https://developers.coupang.com/ko/api/returns/return-cancellation-request-list-query |
| c_return | GET | https://developers.coupang.com/ko/api/returns/query-one-return-request |
| c_withdraw | GET | https://developers.coupang.com/en/api/returns/query-return-return-withdrawal-history-by-date-range |
| c_withdraw_ids | POST | https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-receiptid |
| c_exchange | GET | https://developers.coupang.com/ko/api/exchanges/query-a-list-of-exchange-requests |
| c_products | GET | https://developers.coupang.com/ko/api/products/product-list-paging-query |
| c_product | GET | https://developers.coupang.com/ko/api/products/querying-product |
| c_partial | GET | https://developers.coupang.com/ko/api/products/querying-product-approval-not-required?market=KR |
| c_summary | GET | https://developers.coupang.com/ko/api/products/query-a-summary-of-product-info |
| n_conditional | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-with-conditions-pay-order-seller |
| n_changed | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-last-changed-status-pay-order-seller |
| n_order_ids | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-order-ids-pay-order-seller |
| n_details | POST | https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-pay-order-seller |
| n_products | POST | https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product |
| n_origin | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/read-origin-product-product |
| n_channel | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/read-channel-product-1-product |
| n_group | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/read-product-product |
| n_bundle | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/get-delivery-bundle-group-product |
| n_guides | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/get-option-guides-by-category-id-product |
| n_standard | GET | https://apicenter.commerce.naver.com/docs/commerce-api/current/get-standard-option-by-category-product |
| n_carriers | GET | https://apicenter.commerce.naver.com/docs/commerce-api/2.90.1/get-return-delivery-company-list-product (버전 상세 일부; 현 current 전체 봉투 미확인) |

- 3개 조회 POST의 업무 목적은 조회. c_withdraw_ids cancelIds 최대50 정수, n_details productOrderIds 최대300 문자열, n_products page/size 기반 조회. token POST 별도(인증 효과 있음, 상품·주문 변경 아님).
- n_bundle_list 제외 적정: https://apicenter.commerce.naver.com/docs/commerce-api/current/get-delivery-bundle-group-list-product 에 신규 판매자 일부 조건에서 기본 묶음배송 그룹 생성이 명시. 단건 조회는 별도.
- c_partial은 GET 조회이며 동일 경로의 변경 API와 HTTP method 구분 필수.
- 날짜/커서: c_daily 일자 +09:00, c_minute timeFrame 및 동일 날짜 24시간 내, c_withdraw pageIndex 1부터, c_exchange 최대7일, n_changed moreFrom/moreSequence. 정상 collect의 기본 구성은 검토된 문서 방향과 대체로 일치. route_request 197–213은 키만 확인하고 일반 GET 값의 type/range/required를 검증하지 않음(직접 함수로 잘못된 날짜, status, maxPerPage=999999 허용을 확인). 기본 collect 경로는 고정 값을 사용; arbitrary GET 값으로 실제 변경 API 진입이 관측된 것은 아님. 후속 간단한 필수 값 검증 권고.
- 인증: 쿠팡 https://developers.coupang.com/ko/getting-started/creating-hmac-signature 및 https://developers.coupang.com/ko/getting-started/python-example 의 UTC timestamp+method+path+query HMAC 방식과 코드 방향 일치. 네이버 https://apicenter.commerce.naver.com/docs/auth 의 bcrypt SELF 발급 구조와 일치. 실제 키/토큰/권한/시계 동기화/인증 호환성 및 Windows bcrypt 설치 미검증. 기존 fixture가 실제 인증을 증명하지 않음.
- TLS: 표준 SSL default context, 환경 proxy 차단, redirect handler 거부. 실제 TLS handshake, 시스템 CA 및 환경 신뢰성은 미시험. 신뢰된 로컬 환경을 전제. CLI gate는 실수 방지이지 임의 Python 코드 실행에 대한 보안 경계 아님.
- rate limit: https://developers.coupang.com/ko/notices/introduction-of-open-api-rate-limit-policy , https://developers.coupang.com/ko/notices/optimization-and-adjustment-of-open-api-rate-limiteffective-march-17th2026?market=KR , https://apicenter.commerce.naver.com/docs/restriction . 쿠팡 2026년 일부 API 5rps 제한 공지; 0.3초 직렬 간격 자체가 위반이라고 판단하지 않음. 다른 운영 앱의 요청과 공유 가능성; 429 발생시 중지 필요.
- 공식 응답 구조: n_order_ids data string[], n_changed data.lastChangeStatuses, lastChangedType, n_details data[].currentClaim 등. 현재 허용 목록 미등록 예: currentClaim, initialProductDiscountAmount, ordererNumber, shippingPrice, originalShipmentBoxId, naverShoppingSearchInfo, id. 공개 응답의 경로별 type/enum 확인이 필요. 쿠팡 분단위 주문 공식 본문은 통관 정보(개인통관부호 및 일회용 검증값)도 포함할 수 있다고 명시. 수집 범위 최소화 및 현지 접근 제한 필수; 자동 whitelist 추가 금지.
- 범위: 주문/클레임/상품 중심 26유형 표본은 목적에 합리적. 주소록·희망일배송·가격/재고 전용·외부 상태 변경 제외가 과소 범위인지 여부는 실제 물류 요구사항·샘플 결손에 따라 별도 확인. 전수 확보/실제 관계 보장 아님. 채널당 600회, 128MiB, 건당 8MiB, 자동 재시도 없음. 합계 1200회/256MiB 상한은 이론상이며 실제 보장/권장량 아님; JSON 파싱과 재변환의 메모리 증폭 별도. 처음 실제 수집은 적은 표본 및 제한된 route로 검증 후 확대.
