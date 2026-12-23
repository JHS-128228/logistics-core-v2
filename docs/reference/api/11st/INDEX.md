# 11번가 Open API 공식 문서 통합 인덱스 (문서번호 `ST-01-01` ~ `ST-06-01`)

- **정렬·채번 기준**: 11번가 공식 개발가이드 좌측 메뉴 순서 + 각 소분류 공식 탭 순서 그대로 통일 채번
- **수록 API**: 공통 API **107개** (`001` ~ `107`, 중복 1건 제거)
- **제외 항목**: 물류 API(해외물류 · 전세계배송, `categoryNo=63~68`) 및 공통 API 내 해외/전세계 관련 항목 **8건** 전부 제외
- **사용자 확정 택배사 코드**: 한진택배 `dlvEtprsCd = 00011`

## 1. 파일별 문서번호 범위

| 파일 | 대분류 | 문서번호 범위 | 전체순번 | API 수 | 비고 |
|---|---|---|---|---:|---|
| [01_product.md](./01_product.md) | **01. 상품** | `ST-01-01` ~ `ST-01-43` | `001`~`043` | 43개 | 카테고리 · 상품조회 · 재고 · Q&A · 판매중지 · 배송 · 우편번호 · 상품관리 |
| [02_order.md](./02_order.md) | **02. 주문** | `ST-02-01` ~ `ST-02-27` | `044`~`070` | 27개 | **물류 CORE 2단계 핵심** — 결제완료 · 발주확인 · 발송처리 · 완료조회 · 예약 · 상태조회 |
| [03_claims.md](./03_claims.md) | **03. 취소교환반품** | `ST-03-01` ~ `ST-03-22` | `071`~`092` | 22개 | **물류 CORE 2단계 핵심** — 취소 · 교환 · 반품 조회 및 처리 |
| [04_promotion.md](./04_promotion.md) | **04. 셀러기획전** | `ST-04-01` ~ `ST-04-08` | `093`~`100` | 8개 | 기획전 조회 · 관리 |
| [05_alarm.md](./05_alarm.md) | **05. 알리미** | `ST-05-01` ~ `ST-05-06` | `101`~`106` | 6개 | 긴급알리미 조회 · 답변 |
| [06_settlement.md](./06_settlement.md) | **06. 정산** | `ST-06-01` ~ `ST-06-01` | `107`~`107` | 1개 | 정산내역 조회 |

## 2. 물류 CORE 2단계 연동 핵심 API 빠른 참조

| 문서번호 | 용도 | 분류 | API명 | Method | Endpoint URL |
|---|---|---|---|---|---|
| `ST-02-04` | 결제완료 조회(기간) | 주문 > 결제완료 | 발주확인할내역(기간별 결제완료_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/complete/[startTime]/[endTime]` |
| `ST-02-01` | 결제완료 조회(주문별) | 주문 > 결제완료 | 발주확인할내역(주문번호별 결제완료_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/complete/[ordNo]` |
| `ST-02-07` | 발주확인 (쓰기) | 주문 > 발주처리 | 발주확인처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqpackaging/[ordNo]/[ordPrdSeq]/[addPrdYn]/[addPrdNo]/[dlvNo]` |
| `ST-02-08` | 배송준비중 목록조회 | 주문 > 발주처리 | 발송처리할_내역(배송준비중_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/packaging/[startTime]/[endTime]` |
| `ST-02-14` | 발송처리/송장등록 (쓰기) | 주문 > 발송처리 | 발송처리(배송중_처리) | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]` |
| `ST-02-12` | 부분발송처리 (쓰기) | 주문 > 발송처리 | 부분발송처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]/[partDlvYn]/[ordNo]/[ordPrdSeq]` |
| `ST-02-17` | 수량 분리발송 (쓰기) | 주문 > 발송처리 | 수량 분리발송처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}/{dlvQty}/{ordNo}/{ordPrdSeq}/{invcAddData}` |
| `ST-02-23` | 배송중 조회 (대사) | 주문 > 완료조회 | 배송중내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/shipping/{startTime}/{endTime}` |
| `ST-02-20` | 배송완료 조회 (대사) | 주문 > 완료조회 | 배송완료내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/dlvcompleted/[startTime]/[endTime]` |
| `ST-02-19` | 구매확정 조회 | 주문 > 완료조회 | 판매완료내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/completed/[startTime]/[endTime]` |
| `ST-02-26` | 주문별 상태조회 (대사) | 주문 > 조회 | 주문별 상태조회 | `GET` | `https://api.11st.co.kr/rest/claimservice/orderlistalladdr/[ordNo]` |
| `ST-02-27` | 주문번호별 배송정보 (대사) | 주문 > 조회 | 주문번호별 배송정보 조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/orderlistall/[ordNo]` |
| `ST-03-02` | 취소신청 목록조회 | 취소교환반품 > 취소처리 | 취소신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]` |
| `ST-03-05` | 취소완료 목록조회 | 취소교환반품 > 취소처리 | 취소완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/canceledorders/[startTime]/[endTime]` |
| `ST-03-06` | 취소철회 목록조회 | 취소교환반품 > 취소처리 | 취소철회완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/[startTime]/[endTime]` |
| `ST-03-14` | 반품신청 목록조회 | 취소교환반품 > 반품처리 | 반품신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnorders/[startTime]/[endTime]` |
| `ST-03-17` | 반품완료 목록조회 | 취소교환반품 > 반품처리 | 반품완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnedorders/[startTime]/[endTime]` |
| `ST-03-18` | 반품철회 목록조회 | 취소교환반품 > 반품처리 | 반품철회목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/retractretorders/[startTime]/[endTime]` |
| `ST-03-09` | 교환신청 목록조회 | 취소교환반품 > 교환처리 | 교환신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangeorders/[startTime]/[endTime]` |
| `ST-03-12` | 교환완료 목록조회 | 취소교환반품 > 교환처리 | 교환완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangedorders/[startTime]/[endTime]` |
| `ST-03-13` | 교환철회 목록조회 | 취소교환반품 > 교환처리 | 교환철회목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/retractexcorders/[startTime]/[endTime]` |

## 3. 전체 API 문서번호 일람 (001 ~ 110)

| 순번 | 문서번호 | 파일 | 소분류 | API명 | Method | Endpoint URL |
|---|---|---|---|---|---|---|
| 001 | `ST-01-01` | [01_product.md](./01_product.md) | 카테고리 조회 | 전체카테고리조회 | `GET` | `http://api.11st.co.kr/rest/cateservice/category` |
| 002 | `ST-01-02` | [01_product.md](./01_product.md) | 상품조회 | 다중상품조회 | `POST` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket` |
| 003 | `ST-01-03` | [01_product.md](./01_product.md) | 상품조회 | 신규상품조회 | `GET` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/[prdNo]` |
| 004 | `ST-01-04` | [01_product.md](./01_product.md) | 상품조회 | 셀러상품조회 | `GET` | `http://api.11st.co.kr/rest/prodmarketservice/sellerprodcode/[sellerprdcd]` |
| 005 | `ST-01-05` | [01_product.md](./01_product.md) | 재고처리 | 다중상품재고정보조회 | `POST` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stocks` |
| 006 | `ST-01-06` | [01_product.md](./01_product.md) | 재고처리 | 신규상품재고정보조회 | `GET` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stck/[prdNo]` |
| 007 | `ST-01-07` | [01_product.md](./01_product.md) | 재고처리 | 상품재고수량변경처리 | `PUT` | `http://api.11st.co.kr/rest/prodservices/stockqty/[prdStckNo]` |
| 008 | `ST-01-08` | [01_product.md](./01_product.md) | 상품Q&A | 상품QnA목록조회 | `GET` | `http://api.11st.co.kr/rest/prodqnaservices/prodqnalist/[startTime]/[endTime]/[answerStatus]` |
| 009 | `ST-01-09` | [01_product.md](./01_product.md) | 상품Q&A | 상품QnA답변처리 | `PUT` | `http://api.11st.co.kr/rest/prodqnaservices/prodqnaanswer/[brdInfoNo]/[prdNo]` |
| 010 | `ST-01-10` | [01_product.md](./01_product.md) | 판매중지 | 판매중지처리 | `PUT` | `http://api.11st.co.kr/rest/prodstatservice/stat/stopdisplay/[prdNo]` |
| 011 | `ST-01-11` | [01_product.md](./01_product.md) | 판매중지 | 판매중지해제처리 | `PUT` | `http://api.11st.co.kr/rest/prodstatservice/stat/restartdisplay/[prdNo]` |
| 012 | `ST-01-12` | [01_product.md](./01_product.md) | 배송 | 출고지주소조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/outboundarea` |
| 013 | `ST-01-13` | [01_product.md](./01_product.md) | 배송 | 반품교환지주소조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/inboundarea` |
| 014 | `ST-01-14` | [01_product.md](./01_product.md) | 배송 | 출고지조건부배송비 입력/수정 | `POST` | `http://api.11st.co.kr/rest/areaservice/addOutAddrBasiDlvCst` |
| 015 | `ST-01-15` | [01_product.md](./01_product.md) | 배송 | 출고지조회 | `POST` | `http://api.11st.co.kr/rest/areaservice/getOutAddressInfo/[addrSeq]` |
| 016 | `ST-01-16` | [01_product.md](./01_product.md) | 배송 | 반품/교환지조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/getRtnAddressInfo/[addrSeq]` |
| 017 | `ST-01-17` | [01_product.md](./01_product.md) | 배송 | 출고지조건부배송비정책조회. | `GET` | `http://api.11st.co.kr/rest/areaservice/getOutAddrBasiDlvCst/[addrSeq]/[mbAddrLocation]` |
| 018 | `ST-01-18` | [01_product.md](./01_product.md) | 배송 | 출고지 등록(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/registerOutAddress` |
| 019 | `ST-01-19` | [01_product.md](./01_product.md) | 배송 | 반품/교환지 등록(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/registerRtnAddress` |
| 020 | `ST-01-20` | [01_product.md](./01_product.md) | 배송 | 출고지 수정(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/updateOutAddress` |
| 021 | `ST-01-21` | [01_product.md](./01_product.md) | 배송 | 반품/교환지 수정(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/updateRtnAddress` |
| 022 | `ST-01-22` | [01_product.md](./01_product.md) | 배송 | 발송마감 템플릿 조회 | `GET` | `http://api.11st.co.kr/rest/prodservices/sendCloseList` |
| 023 | `ST-01-23` | [01_product.md](./01_product.md) | 배송 | 발송마감 템플릿 등록 | `POST` | `http://api.11st.co.kr/rest/prodservices/sendCloseTemplate` |
| 024 | `ST-01-24` | [01_product.md](./01_product.md) | 배송 | 발송마감 템플릿 수정 | `PUT` | `http://api.11st.co.kr/rest/prodservices/sendCloseTemplate/344801` |
| 025 | `ST-01-25` | [01_product.md](./01_product.md) | 배송 | 배송지연 공지 등록 | `POST` | `http://api.11st.co.kr/rest/prodservices/deliveryDelay` |
| 026 | `ST-01-26` | [01_product.md](./01_product.md) | 배송 | 배송지연 공지 해제 | `POST` | `http://api.11st.co.kr/rest/prodservices/deliveryDelay` |
| 027 | `ST-01-27` | [01_product.md](./01_product.md) | 배송 | 방문수령지조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/visit/getVisitAddress/{addrSeq}` |
| 028 | `ST-01-28` | [01_product.md](./01_product.md) | 배송 | 방문수령지등록 | `POST` | `http://api.11st.co.kr/rest/areaservice/visit/registerVisitAddress` |
| 029 | `ST-01-29` | [01_product.md](./01_product.md) | 배송 | 방문수령지수정 | `POST` | `http://api.11st.co.kr/rest/areaservice/visit/updateVisitAddress` |
| 030 | `ST-01-30` | [01_product.md](./01_product.md) | 우편번호 | 도로명주소 추천검색 | `POST` | `http://api.11st.co.kr/rest/commonservices/roadAddrSuggest` |
| 031 | `ST-01-31` | [01_product.md](./01_product.md) | 우편번호 | 주소 검색(신규) | `POST` | `http://api.11st.co.kr/rest/commonservices/v2/searchAddr` |
| 032 | `ST-01-32` | [01_product.md](./01_product.md) | 상품관리 | 상품등록/신규상품등록 | `POST` | `http://api.11st.co.kr/rest/prodservices/product` |
| 033 | `ST-01-33` | [01_product.md](./01_product.md) | 상품관리 | 상품수정/신규상품수정 | `PUT` | `http://api.11st.co.kr/rest/prodservices/product/[prdNo]` |
| 034 | `ST-01-34` | [01_product.md](./01_product.md) | 상품관리 | 상품가격수정 | `GET` | `http://api.11st.co.kr/rest/prodservices/product/price/[prdNo]/[selPrc]` |
| 035 | `ST-01-35` | [01_product.md](./01_product.md) | 상품관리 | 상품 추가 구성상품 조회 | `GET` | `http://api.11st.co.kr/rest/prodservices/getProductComponent/[prdNo]` |
| 036 | `ST-01-36` | [01_product.md](./01_product.md) | 상품관리 | 상품상세설명 조회 | `GET` | `http://api.11st.co.kr/rest/prodservices/getProductDetailCont/[prdNo]` |
| 037 | `ST-01-37` | [01_product.md](./01_product.md) | 상품관리 | 상품 판매기간 조회. | `POST` | `http://api.11st.co.kr/rest/prodservices/sellterm/` |
| 038 | `ST-01-38` | [01_product.md](./01_product.md) | 상품관리 | 상품 추가구성상품 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/updateProductComponent/[prdNo]` |
| 039 | `ST-01-39` | [01_product.md](./01_product.md) | 상품관리 | 상품상세설명 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/updateProductDetailCont/[prdNo]` |
| 040 | `ST-01-40` | [01_product.md](./01_product.md) | 상품관리 | 상품 옵션 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/updateProductOption/[prdNo]` |
| 041 | `ST-01-41` | [01_product.md](./01_product.md) | 상품관리 | 상품가격/즉시할인 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/product/priceCoupon/[prdNo]` |
| 042 | `ST-01-42` | [01_product.md](./01_product.md) | 상품관리 | 상품 판매기간 연장 | `PUT` | `http://api.11st.co.kr/rest/prodservices/sellterm/[prdNo]/[selPrdClfCd]` |
| 043 | `ST-01-43` | [01_product.md](./01_product.md) | 상품관리 | 실재고체크를 통한 옵션품절 리스트 조회 | `GET` | `/rest/prodservices/getRealTimeCheckSoldOutOpt/{startDt}/{endDt}` |
| 044 | `ST-02-01` | [02_order.md](./02_order.md) | 결제완료 | 발주확인할내역(주문번호별 결제완료_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/complete/[ordNo]` |
| 045 | `ST-02-02` | [02_order.md](./02_order.md) | 결제완료 | 결제대기 내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/standby/[startTime]/[endTime]` |
| 046 | `ST-02-03` | [02_order.md](./02_order.md) | 결제완료 | 배송지 입력대기 목록 요청 | `GET` | `https://api.11st.co.kr/rest/ordservices/delvplacestandby/[startTime]/[endTime]` |
| 047 | `ST-02-04` | [02_order.md](./02_order.md) | 결제완료 | 발주확인할내역(기간별 결제완료_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/complete/[startTime]/[endTime]` |
| 048 | `ST-02-05` | [02_order.md](./02_order.md) | 결제완료 | 오늘발송 요청내역 (결제완료 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/todaydelivery/completes` |
| 049 | `ST-02-06` | [02_order.md](./02_order.md) | 결제완료 | 발송기한경과 요청내역 (결제완료 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/delaydelivery/completes` |
| 050 | `ST-02-07` | [02_order.md](./02_order.md) | 발주처리 | 발주확인처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqpackaging/[ordNo]/[ordPrdSeq]/[addPrdYn]/[addPrdNo]/[dlvNo]` |
| 051 | `ST-02-08` | [02_order.md](./02_order.md) | 발주처리 | 발송처리할_내역(배송준비중_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/packaging/[startTime]/[endTime]` |
| 052 | `ST-02-09` | [02_order.md](./02_order.md) | 발주처리 | 발송지연안내 처리 | `POST` | `https://api.11st.co.kr/rest/ordservices/deliveryDelayGuide` |
| 053 | `ST-02-10` | [02_order.md](./02_order.md) | 발주처리 | 오늘발송 요청내역 (배송준비중 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/todaydelivery/packagings` |
| 054 | `ST-02-11` | [02_order.md](./02_order.md) | 발주처리 | 발송기한경과 요청내역 (배송준비중 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/delaydelivery/packagings` |
| 055 | `ST-02-12` | [02_order.md](./02_order.md) | 발송처리 | 부분발송처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]/[partDlvYn]/[ordNo]/[ordPrdSeq]` |
| 056 | `ST-02-13` | [02_order.md](./02_order.md) | 발송처리 | 판매불가처리 | `GET` | `https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]` |
| 057 | `ST-02-14` | [02_order.md](./02_order.md) | 발송처리 | 발송처리(배송중_처리) | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]` |
| 058 | `ST-02-15` | [02_order.md](./02_order.md) | 발송처리 | SMS 재전송(11번가)API | `-` | `-` |
| 059 | `ST-02-16` | [02_order.md](./02_order.md) | 발송처리 | SMS전송상품 배송완료 | `-` | `-` |
| 060 | `ST-02-17` | [02_order.md](./02_order.md) | 발송처리 | 수량 분리발송처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}/{dlvQty}/{ordNo}/{ordPrdSeq}/{invcAddData}` |
| 061 | `ST-02-18` | [02_order.md](./02_order.md) | 발송처리 | 방문배송완료 처리 | `POST` | `https://api.11st.co.kr/rest/ordservices/visitdlvend/[dlvNo]/[ordNo]/[visitDlvCertCode]` |
| 062 | `ST-02-19` | [02_order.md](./02_order.md) | 완료조회 | 판매완료내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/completed/[startTime]/[endTime]` |
| 063 | `ST-02-20` | [02_order.md](./02_order.md) | 완료조회 | 배송완료내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/dlvcompleted/[startTime]/[endTime]` |
| 064 | `ST-02-21` | [02_order.md](./02_order.md) | 완료조회 | 상품미도착 조회 | `GET` | `https://api.11st.co.kr/rest/nondeliverys/nondeliverylist/[shDateType]/[shDateFrom]/[shDateTo]` |
| 065 | `ST-02-22` | [02_order.md](./02_order.md) | 완료조회 | 상품미도착 처리 | `PUT` | `https://api.11st.co.kr/rest/nondeliverys/nondeliverystatus/[ordNo]/[ordPrdSeq]` |
| 066 | `ST-02-23` | [02_order.md](./02_order.md) | 완료조회 | 배송중내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/shipping/{startTime}/{endTime}` |
| 067 | `ST-02-24` | [02_order.md](./02_order.md) | 예약판매 | 예약판매목록조회 | `GET` | `https://api.11st.co.kr/rest/ordservices/reservatecomplete/[startTime]/[endTime]` |
| 068 | `ST-02-25` | [02_order.md](./02_order.md) | 예약판매 | 입고완료 처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/saleconfirm/[ordNo]/[ordPrdSeq]` |
| 069 | `ST-02-26` | [02_order.md](./02_order.md) | 조회 | 주문별 상태조회 | `GET` | `https://api.11st.co.kr/rest/claimservice/orderlistalladdr/[ordNo]` |
| 070 | `ST-02-27` | [02_order.md](./02_order.md) | 조회 | 주문번호별 배송정보 조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/orderlistall/[ordNo]` |
| 071 | `ST-03-01` | [03_claims.md](./03_claims.md) | 취소처리 | 판매불가처리 | `GET` | `https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]` |
| 072 | `ST-03-02` | [03_claims.md](./03_claims.md) | 취소처리 | 취소신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]` |
| 073 | `ST-03-03` | [03_claims.md](./03_claims.md) | 취소처리 | 취소승인처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelreqconf/[ordPrdCnSeq]/[ordNo]/[ordPrdSeq]` |
| 074 | `ST-03-04` | [03_claims.md](./03_claims.md) | 취소처리 | 취소거부처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelreqreject/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]` |
| 075 | `ST-03-05` | [03_claims.md](./03_claims.md) | 취소처리 | 취소완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/canceledorders/[startTime]/[endTime]` |
| 076 | `ST-03-06` | [03_claims.md](./03_claims.md) | 취소처리 | 취소철회완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/[startTime]/[endTime]` |
| 077 | `ST-03-07` | [03_claims.md](./03_claims.md) | 취소처리 | 구매확정후직권취소목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/officecancellist/[startTime]/[endTime]` |
| 078 | `ST-03-08` | [03_claims.md](./03_claims.md) | 취소처리 | 주문취소 거부처리(책임사유 오류) | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelreqrejectNEW/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]/[ordCnRefsRsnCd]/[ordCnReqRsn]` |
| 079 | `ST-03-09` | [03_claims.md](./03_claims.md) | 교환처리 | 교환신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangeorders/[startTime]/[endTime]` |
| 080 | `ST-03-10` | [03_claims.md](./03_claims.md) | 교환처리 | 교환승인처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangereqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]/[dlvEtprsCd]/[invcNo]` |
| 081 | `ST-03-11` | [03_claims.md](./03_claims.md) | 교환처리 | 교환거부처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangereqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]` |
| 082 | `ST-03-12` | [03_claims.md](./03_claims.md) | 교환처리 | 교환완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangedorders/[startTime]/[endTime]` |
| 083 | `ST-03-13` | [03_claims.md](./03_claims.md) | 교환처리 | 교환철회목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/retractexcorders/[startTime]/[endTime]` |
| 084 | `ST-03-14` | [03_claims.md](./03_claims.md) | 반품처리 | 반품신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnorders/[startTime]/[endTime]` |
| 085 | `ST-03-15` | [03_claims.md](./03_claims.md) | 반품처리 | 반품승인처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnreqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]` |
| 086 | `ST-03-16` | [03_claims.md](./03_claims.md) | 반품처리 | 반품거부처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnreqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]` |
| 087 | `ST-03-17` | [03_claims.md](./03_claims.md) | 반품처리 | 반품완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnedorders/[startTime]/[endTime]` |
| 088 | `ST-03-18` | [03_claims.md](./03_claims.md) | 반품처리 | 반품철회목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/retractretorders/[startTime]/[endTime]` |
| 089 | `ST-03-19` | [03_claims.md](./03_claims.md) | 반품처리 | 반품신청 및 완료 | `GET` | `http://api.11st.co.kr/rest/claimservice/sellerclaimfix/[ordNo]/[ordPrdSeq]/[clmReqRsn]/[claimProcess]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqCont]/[clmDlvCstMthd]` |
| 090 | `ST-03-20` | [03_claims.md](./03_claims.md) | 반품처리 | 반품보류 처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnclaimdefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]` |
| 091 | `ST-03-21` | [03_claims.md](./03_claims.md) | 반품처리 | 반품완료보류 처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returncompletedefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]` |
| 092 | `ST-03-22` | [03_claims.md](./03_claims.md) | 반품처리 | 반품송장입력 | `GET` | `https://api.11st.co.kr/rest/claimservice/claimservice/returninvc/[sendDt]/[dlvNo]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqSeq]` |
| 093 | `ST-04-01` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전목록조회 | `POST` | `http://api.11st.co.kr/rest/exhibitionservice/exhibition` |
| 094 | `ST-04-02` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전등록 | `POST` | `http://api.11st.co.kr/rest/exhibitionservice/target` |
| 095 | `ST-04-03` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전수정 | `PUT` | `http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]` |
| 096 | `ST-04-04` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전취소 | `DELETE` | `http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]` |
| 097 | `ST-04-05` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전그룹조회 | `GET` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]` |
| 098 | `ST-04-06` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전그룹등록 | `POST` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]` |
| 099 | `ST-04-07` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전그룹수정 | `PUT` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]` |
| 100 | `ST-04-08` | [04_promotion.md](./04_promotion.md) | 기획전조회관리 | 셀러기획전그룹삭제 | `DELETE` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]` |
| 101 | `ST-05-01` | [05_alarm.md](./05_alarm.md) | 알림조회관리 | 긴급알리미조회_기간별 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]` |
| 102 | `ST-05-02` | [05_alarm.md](./05_alarm.md) | 알림조회관리 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | `GET` | `http://api.11st.co.kr/rest/alimi/alimianswer/[emerNtceSeq]/[confimYn]/[answerCtnt]` |
| 103 | `ST-05-03` | [05_alarm.md](./05_alarm.md) | 알림조회관리 | 긴급알리미조회_구분코드별 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]` |
| 104 | `ST-05-04` | [05_alarm.md](./05_alarm.md) | 알림조회관리 | 긴급알리미조회_구분코드_주문번호별 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]` |
| 105 | `ST-05-05` | [05_alarm.md](./05_alarm.md) | 알림조회관리 | 긴급알리미 게시물분류코드목록 조회 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimiclflist` |
| 106 | `ST-05-06` | [05_alarm.md](./05_alarm.md) | 알림조회관리 | 긴급알리미확인답변처리_PUT | `PUT` | `http://api.11st.co.kr/rest/alimi/alimianswer` |
| 107 | `ST-06-01` | [06_settlement.md](./06_settlement.md) | 정산조회 | 정산내역조회 | `GET` | `https://api.11st.co.kr/rest/settlement/settlementList/[startTime]/[endTime]` |

## 4. 제외된 페이지 (물류 API · 해외/전세계 관련 항목)

| 원본 페이지 | categoryNo | 경로/제목 | 원본 URL |
|---|---|---|---|
| #23 | `63` | 물류 API > 해외물류 > 상품 > 무게 포함 신규상품조회 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=63` |
| #24 | `64` | 물류 API > 해외물류 > 발주발송 > 해외배송상태처리 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=64` |
| #25 | `65` | 물류 API > 해외물류 > 취소교환반품 > 취소신청목록조회 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=65` |
| #26 | `67` | 물류 API > 전세계배송 > 조회 > 전세계배송 주문리스트 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=67` |
| #27 | `68` | 상태처리 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=68` |
| #51 | `43` | 공통 API > 상품 > 배송 > 해외출고지 등록 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6793` |
| #52 | `43` | 공통 API > 상품 > 배송 > 해외출고지 수정 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6794` |
| #53 | `43` | 공통 API > 상품 > 배송 > 해외출고지 조회 | `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6792` |

## 5. 중복 제거된 페이지

- 원본 #2: `공통 API > 상품 > 우편번호 > 주소 검색(신규)` (`https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=44&apiSeq=6700`)
