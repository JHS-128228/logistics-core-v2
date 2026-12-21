# DATA-02A/B 조회 범위 개정 — QA-04 후보 2

> 최신 변경: QA04-R1 후보는 `docs/qa/QA04_R1_REMEDIATION_RESULT.md` 우선. 기존 26종 범위 유지, 수집/반출 별도 잠금. 실제 Windows/독립 재검증 및 자료 반출 미승인.
기준일 2026-12-01. 사용자 승인: 물류 관련 조회 API의 누락을 최소화하되, 실제 외부 상태를 변경하는 API는 호출하지 않는다. 별도 프로젝트/GUI 및 상품관리·회계·마케팅 확장 금지. 이전 전체 쇼핑몰 API 확대 문서(DATA02_SCOPE_EXPANSION_20261201.zip)는 적용하지 않는 것으로 대체한다. 실제 응답 수집 전이며 `LIVE_ENABLED=False` 유지.

## 1. 호출 대상 (26유형, 인증 제외)
| 키 | 메서드 | 설명 |
|---|---|---|
| c_daily | GET | 주문 일단위 목록, 6상태 |
| c_minute | GET | 주문 분단위 목록, 6상태 |
| c_shipment | GET | 배송번호 상세 |
| c_order | GET | 주문번호 상세 |
| c_history | GET | 배송 상태 이력 |
| c_returns | GET | 취소·반품 목록 (CANCEL, RU/UC/CC/PR) |
| c_return | GET | 반품 접수번호 상세 |
| c_withdraw | GET | 기간별 반품철회 |
| c_withdraw_ids | POST | 접수번호별 반품철회 조회, 50개 이내 양의 정수 ID 배열만 허용 |
| c_exchange | GET | 교환 목록 |
| c_products | GET | 상품 목록 |
| c_product | GET | 등록상품 상세 |
| c_partial | GET | 상품 상세(승인불필요), 조회만 허용 |
| c_summary | GET | 업체상품코드로 요약 조회 |
| n_conditional | GET | 조건형 상품주문 상세 |
| n_changed | GET | 변경 상품주문 내역 |
| n_order_ids | GET | 주문 내 상품주문번호 |
| n_details | POST | 상품주문 상세조회 |
| n_products | POST | 상품 목록 조회 |
| n_origin | GET | 원상품 상세 |
| n_channel | GET | 채널상품 상세 |
| n_group | GET | 그룹상품 상세 |
| n_bundle | GET | 이미 확인된 묶음배송 그룹 ID 단건 조회 |
| n_guides | GET | 판매 옵션 정보(등록상품 관련 카테고리 ID) |
| n_standard | GET | 표준형 옵션 정보(등록상품 관련 카테고리 ID) |
| n_carriers | GET | 반품/교환 택배사 코드 목록 |

쿠팡 HMAC, 네이버 SELF 토큰 발급 유지. 26유형 중 POST는 세 조회 경로만 허용(인증 POST 별도). 변경 API URL/메서드 등록 없음. 실제 HTTP 허용 경로와 입력 제약은 `ROUTES`, `route_request()` 참조. 공개 명세에서 조회 목적 확인; 전체 요청·응답의 버전별 실제 호환 및 세부 필수 조건은 아직 독립검증 전. 네이버 반품 택배사 응답 봉투(배열 또는 후보 wrapper)의 전체 스키마는 특히 추가 확인 필요. 확인되지 않는 봉투는 성공으로 간주하지 않고 원본 로컬 기록에서 확인한다.

## 2. 보류·제외 명시
- `c_inventory`: 가격·수량·상태 전용 API, 물류 목적 외. 기존 후보에서 제거. 상품 응답에 포함된 가격·재고 필드는 구조 분석 대상에 남는다.
- `c_product_time_frame`: 상품 목록 중복 조회 방식으로 현재 별도 호출 제외. 페이징 목록이 충분하지 않은 경우 재검토한다.
- `c_outbound`, `c_return_centers`, `c_return_center`: 주소록 조회 필요성 미확정(이전 사용자 협의의 보류 유지). 현재 미호출. 출고/반품지 관리 API를 자동 포함하지 않는다.
- `n_bundle_list`: 공식 명세상 특정 신규 판매자 조건에서 기본 묶음배송 그룹 자동 등록. 사용자 조건에서 신규 생성이 불가능하다는 증거가 없으므로 호출하지 않는다. 그룹 단건만 선행 자료의 실제 ID로 조회한다.
- `n_hope_list`, `n_hope_detail`: 희망일배송 사용 여부와 조회 조건 미확정. 별도 사용 확인 후 검토, 현재 미호출.
- `n_seller_logistics`: 별도 물류사 연동/특수 서비스는 범위 외.
- 카탈로그 매칭, 브랜드, 제조사, 카테고리·일반 상품 속성, 상품 등록/검수/상태 변경 이력, 고시/공지, 정산/매출, 문의, 프로모션/쿠폰, Rocket Growth/N배송/외부 특수 솔루션은 제외. 단 판매 옵션/표준 옵션 조회만 상품 식별 구조 분석 목적에 제한하여 포함.
- 모든 외부 상태 변경(상품준비중, 송장 업로드/갱신, 출고중지·이미출고 처리, 취소·반품·교환 처리, 상품/배송정책 등록 수정 삭제 등) 호출 제외. API 명세의 링크/스키마/예시로 분석한다.

## 3. 수집량 및 실패 증거
기존 5개 표본/5페이지/100회에서 확대하되 전수 수집 보장하지 않는다. 최근 7일(쿠팡 분단위 주문은 당일 최대 1시간), 주문/취소·반품/철회/교환 및 네이버 조건·변경 조회 최대 3페이지(지원되는 커서/페이지 전달), 상품 최대 20페이지×100건, 상품 상세 유형별 최대 100개, 주문 대표 상세 및 관련 카테고리 후보 각각 15개, 네이버 상세 상품주문번호 최대 20개, 반품철회 ID 최대 50개씩 묶음. 채널당 전체 호출(인증 포함) 최대 600회, 응답당 8 MiB, 합계 128 MiB 유지, 요청 간 0.3초, 자동 재시도 없음. 일부 ID는 형식 제약으로 제외될 수 있음. 네이버 주문 상세 수량클레임 호환 옵션의 의미 및 필요성은 후속 검토(현재 임의로 true 설정하지 않음).
- 조회 결과와 커서에 근거해 다음 요청을 생성하며 동일 요청은 중복하지 않는다. 목록/상세의 실제 전수 수집 및 각 상태 사례 확보는 보장하지 않는다. 개별 호출 성공/실패/정상 빈 응답/비정상 봉투/업무 오류 및 미호출을 구분. 401/403은 인증 또는 권한 오류, 429는 요청 제한 오류로 추가 집계. 관측된 표본/페이지/호출 제한 `bounded_limit_observed`를 기록하고, 제외·보류 목록 `excluded_or_pending`을 계획 및 합성 요약에 포함한다. 정확한 모든 미조회 원인 자동 분류까지 구현한 것은 아니다. 상한에 도달할 경우 원본을 재사용해 부족한 사례를 다음 승인된 배치에서 확보할 수 있다(완전한 배치 replay만 지원, 중단 배치 자동 재개는 미지원).

## 4. 합성 반출 경계 및 관계
- `cancelIds`/`cancelId`/`receiptId` 관계, 신규 상세 요청 대상 ID와 응답 관계, 등록상품 관련 categoryId/leafCategoryId, 네이버 productOrder 내부 productId=channelProductNo, originalProductId=originProductNo, groupProductId=groupProductNo(공식 스키마 기준) 치환 연결. 마지막 세 alias는 productOrder 객체에 한정한다. 다른 문맥의 productId나 판매자 상품코드 일치 여부는 추정하지 않는다. DB/Excel 조인은 아직 구현하지 않는다.
- 신규 필드명은 확인한 일부 공개 스키마 후보만 추가, 미분류 키/인증 키 차단 및 원본·합성 분리 유지. 실제 전체 스키마/타입/enum 및 수치 정합성 미확인. 완전 익명화 보장 아님. 개인정보·동적 키·실제 저장 경로 경합 및 기존 R/D 위험은 감사 대상으로 남긴다. 신규 반환 구조의 모든 필드를 자동 허용하지 않는다. 실제 값 반출·운영 DB 접근 금지.
- 사용자가 승인한 데이터 확보 단계는 향후 QA-04와 별도 활성화 이후에만 수행. 제품/기존 프로그램/DB 변경 없음.

## 5. 공식 본문 근거 (확인일 2026-12-01)
아래는 출처 링크 및 확인 내용을 정리한 자체 Markdown이며 공식 원문 전체 다운로드본이 아니다. 요청/응답 예시의 전체 로컬 보관은 별도 작업, 기존 `docs/reference/api/` 문서와 함께 사용한다.
- 쿠팡 전체 목록: https://developers.coupang.com/ko/api
- 쿠팡 반품철회 접수번호 조회: https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-receiptid — POST 조회, cancelIds 정수 최대 50개.
- 기간별 철회: https://developers.coupang.com/ko/api/returns/query-return-return-withdrawal-history-by-date-range?market=KR — nextPageIndex 및 최대 기간.
- 취소/반품 목록: https://developers.coupang.com/ko/api/returns/return-cancellation-request-list-query — 상태/CANCEL 구분.
- 상품 조회(승인불필요): https://developers.coupang.com/ko/api/products/querying-product-approval-not-required?market=KR — GET /partial.
- 출고지: https://developers.coupang.com/ko/api/logistics/query-a-shipping-location?market=KR — 일부 개별 본문 열기 403, 현재 보류.
- 교환 목록: https://developers.coupang.com/ko/api/exchanges/query-a-list-of-exchange-requests — 검색 결과 및 전체 목록 확인, 직접 열기 403; 최신 세부 필수 파라미터 추가 검증 필요.
- 네이버 전체 명세: https://apicenter.commerce.naver.com/docs/commerce-api/current/ (2.91.0)
- 그룹상품: https://apicenter.commerce.naver.com/docs/commerce-api/current/read-product-product
- 묶음배송 그룹 단건: https://apicenter.commerce.naver.com/docs/commerce-api/current/get-delivery-bundle-group-product
- 묶음배송 그룹 목록(제외 근거): https://apicenter.commerce.naver.com/docs/commerce-api/current/get-delivery-bundle-group-list-product
- 판매 옵션: https://apicenter.commerce.naver.com/docs/commerce-api/current/get-option-guides-by-category-id-product
- 표준형 옵션: https://apicenter.commerce.naver.com/docs/commerce-api/current/get-standard-option-by-category-product
- 반품/교환 택배사: https://apicenter.commerce.naver.com/docs/commerce-api/current/get-return-delivery-company-list-product — GET, 요청 목적/경로 확인, 세부 응답 봉투 검증 필요.
- 상품 목록: https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product
- 상품주문 상세: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-pay-order-seller — 상품주문 안 채널/원상품/그룹 식별번호의 명세 정의 확인.
- 변경 내역: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-last-changed-status-pay-order-seller — moreFrom/moreSequence 이어서 조회.
- 공식 Markdown 인덱스: https://apicenter.commerce.naver.com/llms/llms.txt

## 6. 검증 상태
기준 DATA-02 ZIP manifest 2/2 일치. 기존 CORE R2 기준 ZIP+R1/R2 재구성 49/49 일치. 개발 테스트 39개(기존 25개 중 범위 변경에 해당하는 fixture/허용 목록/모의 응답 및 alias 시험 수정, 신규 14개), DATA-01 기존 10개: Linux Python 3.13.5 49/49 PASS. 실제 API/운영 DB/실제 CompanyData 접근 없음. 테스트는 모의 응답 및 임시 디렉터리만 사용. Windows/실계정 인증/실제 응답/현재 PC 파일 및 Git 미확인, 기존 CORE 541개 재실행 없음. QA-04 미완료. LIVE/REPLAY CLI 잠금 유지. 추가 수정 및 독립검증 결과에 따라 활성화 여부를 결정한다.
