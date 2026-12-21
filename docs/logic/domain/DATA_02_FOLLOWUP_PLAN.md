# DATA-02 후속 수집 계획 (구현 범위 승인 / 실제 실행 미승인)
2026-12-01. 기준: 활성화 소스 f24262e74e82b09d57eb8882d5a13aa79fed1b0c52b649f55d73979e3bff4ead, 사용자 제출 PILOT_COUNTS_VERIFIED, QA04_R2_WINFIX_CONFIRMATION_REPORT.md. 이전 원본 수집 승인은 소진. 전체 반출 FAIL, F08/R01/R03 ZIP/D01 미해결.

## 목적 및 범위
기존 18개 원본을 읽기 전용으로 재검증하고 미호출 22종을 먼저 확인한다. 26종 허용 목록 불변. 기존 4종의 기간 전체 수집은 이번 목표가 아니다. 실제 운영 DB, 상태 변경 API, 구조 보고서 저장, 외부 반출 금지. 현재 계정 및 저장소 신뢰 조건의 지속을 확인해야 한다. 쿠팡 vendor 일치 확인; 네이버 pilot의 계정 식별은 저장된 index만으로 증명되지 않으므로 사용자 동일 계정 확인 필요. 식별자는 검증된 응답의 확인된 문맥에서만 추출하고 임의 생성 금지. 기존 순차 sweep 반복 금지.

## 제안 예산 (실행당 최대, 인증 포함)
| 채널 | 구역 | 상한 |
|---|---|---:|
| 쿠팡 | 주문 상세 c_shipment/c_order/c_history | 9 |
| 쿠팡 | 클레임 c_returns/c_return/c_withdraw/c_withdraw_ids/c_exchange | 16 |
| 쿠팡 | 상품 c_products/c_product/c_partial/c_summary | 35 |
| 네이버 | 인증 + n_order_ids/n_details | 9 |
| 네이버 | 상품 n_products/n_origin/n_channel/n_group | 40 |
| 네이버 | 정책 및 옵션 n_bundle/n_guides/n_standard/n_carriers | 11 |
합계 채널별 60, 전체 120. 상한은 목표 호출량이 아니다. 구역별 예산 독립, 미사용 예산 자동 전용 없음. 최초 각 route 1회 우선(필수 선행 목록 제외), 이후 잔여 예산에서 상품 상세 대표 사례 확대. 상품 목록 최대 20페이지 기존 상한 유지하되 대표 상세 조회 예산 예약. 상품 상세 전체 전수 확보는 이번 상한으로 보장하지 않는다. 클레임 날짜 범위 기존 최근 7일 이하. 선행 ID 없는 route는 MISSING_PREREQUISITE, 예산 초과는 LIMIT_REACHED, 권한/응답 오류와 빈 결과 분리. 그룹/묶음 미사용은 근거 확인 전 NOT_APPLICABLE로 단정 금지. 기존 실패 1건은 index/result의 허용된 고정 오류 코드만 확인, HTTP 오류 본문은 기존 transport가 저장하지 않아 세부 사유 확인 불가할 수 있음. 실패 요청 자동 재시도 금지.

## 구현 전 계약 및 시험 계획
기존 run_live, Client, Collection, route_request, load_collection, windows_parent_guard와 사전검증 재사용. 새 후속 모드 분리, 과거 pilot 재실행 차단, 새 모드는 검증 전 잠금. 원본 수정 금지, 별도 새 run 저장. 검증된 기존 요청과 동일한 성공/빈 요청은 재호출하지 않으며 실패/불명확 요청은 별도 기록하고 자동 재시도하지 않는다. ID 및 요청값은 로컬 유지. 기존 401/429 즉시 중단, 연속 실패 3회 중단, timeout/응답크기 제한 유지. 채널/구역 예산, 인증 포함 계산, 선행 ID 없음, 잘못된 ID/계정 불일치, 원본 변조, 중복 및 429/401 차단, 중단 후 원본 보존, 모든 쓰기/반출 차단을 합성/모의 시험으로 검증. 기존 82개 개발 회귀 시험 유지. Windows 활성화 버전 82개 결과 미제출. 변경 위험에 비례한 제한 독립 검증 필요(기존 WINFIX 판정은 10회 pilot에 한정). 실제 실행은 검증 및 별도 사용자 승인 이후 단일 실행만. 동일 계정, 비공유·비동기화 저장소, 운영 업무와 호출량 경합 재확인.

## 상태
사용자 후속 구현 및 60회/채널 예산 승인, 실제 API 실행은 검증 후 별도 승인. 아래 구현 결과 참조.

## 구현 결과 — FOLLOWUP 후보
- 별도 `scripts/data02_followup.py`에서 기존 `Collection`, `Client`, `route_request`, `load_collection`, `preflight`, `windows_parent_guard`, `write_new` 재사용. 기존 26 route 정의/HTTP transport/응답 계약 불변. 후속 모드 허용 범위는 미수집 22종. 기존 --collect는 LIVE_ENABLED=False로 재잠금. 신규 FOLLOWUP_ENABLED=False, 기존 EXPORT_ENABLED=False 및 --local-review 차단 유지.
- `--inspect-pilot <RUN> --confirm-private-storage`: 로컬 읽기 검증 전용. 양 채널 format_version=2, 기존 상한/호출 10, 응답 파일 각각 9, 이전 4 route 범위, index/journal/hash/응답 상태 검증 및 중복 검사. 고정 오류코드만 출력. 이 모드는 네이버 동일 계정이나 쿠팡 현재 인증 vendor 일치 확인이 아님(인증정보 접근하지 않음). 실행 때 쿠팡 vendor 비교 및 사용자 동일 계정 확인 조건 별도. 기존 pilot_check는 이전 활성화 SHA 고정이므로 이번 relock 후 재사용하지 말 것.
- `Followup.get`: 구역별 예산, 전체 Client 60회 제한, 인증 1회 orders에 포함. 동일 요청은 target/쿼리/배치 순서를 정규화해 로컬에서 차단. 기존 401/429 및 연속 실패 중단, 저널/원본 보존 유지. 신규 run과 exclusive followup marker는 원본 run 외부에 생성하며 같은 pilot에서 중복 실행 차단. 중단/실패 시 marker 임의 삭제 금지. 다른 pilot이나 기존 운영 프로그램과 전역 상호배제는 보장하지 않음.
- `norders`는 공식 조건형 응답의 contents[].content.order / productOrder, 상품주문 상세의 data[].order / productOrder, 변경 내역의 lastChangeStatuses[].orderId / productOrderId를 이용. `nproducts`는 contents[].channelProducts 및 원상품/그룹상품과 deliveryInfo 사용. 임의 재귀 식별자 검색 없음. 공식 명세 링크: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-with-conditions-pay-order-seller ; https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-pay-order-seller ; https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-last-changed-status-pay-order-seller ; https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product ; https://apicenter.commerce.naver.com/docs/commerce-api/current/read-origin-product-product . 실제 스키마 및 예외는 아직 미검증.
- 영역별 우선 첫 조회 후 상품 페이지 최대 20 및 대표 상세 확대; 미사용 예산 다른 영역 전용 금지. 호출하지 못한 route와 실패/빈 응답 구분. 일부 클레임 기간·페이지, 주문 세부 사례 및 상품 상세 전수 수집은 보장하지 않음. stdout 집계는 고정 route/state/code 및 숫자만, 원본/식별자/인증/요청값 없음. 신규 index+journal 무결성 확인 후 결과 출력. 미호출 사유는 stdout 요약이며 별도 구조 보고서 파일은 생성하지 않음.
- Linux 98/98 PASS(기존 82, 신규 16), 비특권 nobody. 활성화 역사 시험은 기존 enabled 상태를 mock으로 명시하여 기대값 유지, 신규 시험은 현재 잠금 확인. 기준 manifest 10/10 및 CORE 17/17 확인. 실제 API 호출/CompanyData/인증/운영 DB 접근 없음. Windows 및 독립 제한 검증 미실시. F08/R01/R03 ZIP/D01 보류 및 반출 FAIL 유지.


## R1 제한 수정
F09~F11 수정 내용과 검증 근거는 docs/qa/DATA02_FOLLOWUP_R1_REMEDIATION_RESULT.md 참조. 실제 수집은 여전히 HOLD. 승인된 pilot만 CLI 허용, 양 채널 9개 적격 및 기존 제출 route별 집계/오류/종료 상태 일치 요구. 취소·반품 유형 분리, 반복 커서 부분 표시. 22종/60회·구역 상한/반출 잠금 불변.
