# 쿠팡 물류 변경 API 공식 명세 인덱스

확인일: 2026-12-01. 개발용 링크 목록이며 공식 원문 Markdown 사본은 아니다.

- [공식 API 전체 목록](https://developers.coupang.com/ko/api)
- [배송·환불 업무 흐름](https://developers.coupang.com/ko/workflows/shipmentrefund-api-workflow)

아래 API는 **문서 참고 전용**이다. DATA-02 실제 호출 금지. 본문 접근 실패 항목은 추후 원문을 확인하기 전까지 상세 명세 미검증으로 관리한다.

| 분류 | API | HTTP | 원문 확인 상태 |
|---|---|---|---|
| 배송 / 주문 | [상품준비중 처리](https://developers.coupang.com/ko/api/shipments/changing-the-status-to-product-in-preparation) | PATCH | 본문 확인 |
| 배송 / 주문 | [송장업로드 처리](https://developers.coupang.com/ko/api/shipments/uploading-waybills) | POST | 본문 확인 |
| 배송 / 주문 | [송장업데이트 처리](https://developers.coupang.com/ko/api/shipments/updating-waybills?market=KR) | POST | 공식 목록 확인; 본문 403 |
| 배송 / 주문 | [이미출고 처리](https://developers.coupang.com/ko/api/shipments/processing-already-released?market=KR) | PATCH | 공식 목록 확인; 본문 403 |
| 배송 / 주문 | [출고중지완료 처리](https://developers.coupang.com/ko/api/shipments/processing-release-stop?market=KR) | PATCH | 본문 확인 |
| 배송 / 주문 | [주문 상품 취소 처리](https://developers.coupang.com/ko/api/shipments/cancel-an-order?market=KR) | POST | 공식 목록 확인; 본문 403 |
| 배송 / 주문 | [장기미배송 배송완료 처리](https://developers.coupang.com/ko/api/shipments/process-orders-long-past-their-promised-delivery-date-as-delivery-completed?market=KR) | POST | 검색 결과 확인 |
| 반품 | [반품상품 입고 확인처리](https://developers.coupang.com/ko/api/returns/return-product-receipt-confirmation?market=KR) | PATCH | 본문 확인 |
| 반품 | [반품요청 승인 처리](https://developers.coupang.com/ko/api/returns/approve-request-for-return?market=KR) | PATCH | 공식 목록 확인; 본문 403 |
| 반품 | [회수 송장 등록](https://developers.coupang.com/ko/api/returns/upload-a-pickup-waybill?market=KR) | POST | 본문 확인 |
| 교환 | [교환상품 송장 업로드 처리](https://developers.coupang.com/ko/api/exchanges/upload-a-waybill-for-exchange-product?market=KR) | POST | 공식 목록 확인; 본문 403 |
| 교환 | [교환요청 거부 처리](https://developers.coupang.com/ko/api/exchanges/reject-an-exchange-request?market=KR) | PATCH | 본문 확인 |
| 교환 | [교환요청상품 입고 확인처리](https://developers.coupang.com/ko/api/exchanges/check-the-receipt-of-exchange-requested-product?market=KR) | PATCH | 본문 확인 |

## 문서 보관 기준

공식 Markdown 배포 경로는 이번 확인에서 찾지 못했다. HTML 원문을 사용자 PC에서 보관하거나 Markdown으로 변환하는 경우 원문 URL, 확인일, 원문 버전, 변환 여부를 함께 기록한다. 필드 정의·예시·오류 및 조건은 원문과 대조한다. 변환본을 공식 원본으로 표시하지 않는다.
