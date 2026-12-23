# 11번가 공통 API — 03. 취소교환반품

- 문서번호 범위: **`ST-03-01` ~ `ST-03-22`** (총 22개, 11번가 공식 메뉴·탭 순서 기준)
- 원본: `_ALL_MERGED.md` (물류 API `categoryNo=63~68` 제외, 보일러플레이트 제거)

## 목차

| 문서번호 | 전체순번 | 소분류 | API명 | Method | Endpoint URL | 원본 cat / seq |
|---|---|---|---|---|---|---|
| `ST-03-01` | 071 | 취소처리 | 판매불가처리 | `GET` | `https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]` | `48 (기본탭)` |
| `ST-03-02` | 072 | 취소처리 | 취소신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]` | `48 / 1639` |
| `ST-03-03` | 073 | 취소처리 | 취소승인처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelreqconf/[ordPrdCnSeq]/[ordNo]/[ordPrdSeq]` | `48 / 1640` |
| `ST-03-04` | 074 | 취소처리 | 취소거부처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelreqreject/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]` | `48 / 1641` |
| `ST-03-05` | 075 | 취소처리 | 취소완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/canceledorders/[startTime]/[endTime]` | `48 / 1642` |
| `ST-03-06` | 076 | 취소처리 | 취소철회완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/[startTime]/[endTime]` | `48 / 1724` |
| `ST-03-07` | 077 | 취소처리 | 구매확정후직권취소목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/officecancellist/[startTime]/[endTime]` | `48 / 1726` |
| `ST-03-08` | 078 | 취소처리 | 주문취소 거부처리(책임사유 오류) | `GET` | `http://api.11st.co.kr/rest/claimservice/cancelreqrejectNEW/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]/[ordCnRefsRsnCd]/[ordCnReqRsn]` | `48 / 1745` |
| `ST-03-09` | 079 | 교환처리 | 교환신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangeorders/[startTime]/[endTime]` | `49 (기본탭)` |
| `ST-03-10` | 080 | 교환처리 | 교환승인처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangereqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]/[dlvEtprsCd]/[invcNo]` | `49 / 1649` |
| `ST-03-11` | 081 | 교환처리 | 교환거부처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangereqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]` | `49 / 1650` |
| `ST-03-12` | 082 | 교환처리 | 교환완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/exchangedorders/[startTime]/[endTime]` | `49 / 1651` |
| `ST-03-13` | 083 | 교환처리 | 교환철회목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/retractexcorders/[startTime]/[endTime]` | `49 / 1652` |
| `ST-03-14` | 084 | 반품처리 | 반품신청목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnorders/[startTime]/[endTime]` | `50 (기본탭)` |
| `ST-03-15` | 085 | 반품처리 | 반품승인처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnreqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]` | `50 / 1644` |
| `ST-03-16` | 086 | 반품처리 | 반품거부처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnreqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]` | `50 / 1645` |
| `ST-03-17` | 087 | 반품처리 | 반품완료목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnedorders/[startTime]/[endTime]` | `50 / 1646` |
| `ST-03-18` | 088 | 반품처리 | 반품철회목록조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/retractretorders/[startTime]/[endTime]` | `50 / 1647` |
| `ST-03-19` | 089 | 반품처리 | 반품신청 및 완료 | `GET` | `http://api.11st.co.kr/rest/claimservice/sellerclaimfix/[ordNo]/[ordPrdSeq]/[clmReqRsn]/[claimProcess]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqCont]/[clmDlvCstMthd]` | `50 / 1653` |
| `ST-03-20` | 090 | 반품처리 | 반품보류 처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returnclaimdefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]` | `50 / 1654` |
| `ST-03-21` | 091 | 반품처리 | 반품완료보류 처리 | `GET` | `http://api.11st.co.kr/rest/claimservice/returncompletedefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]` | `50 / 1655` |
| `ST-03-22` | 092 | 반품처리 | 반품송장입력 | `GET` | `https://api.11st.co.kr/rest/claimservice/claimservice/returninvc/[sendDt]/[dlvNo]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqSeq]` | `50 / 6747` |

---
## [취소처리] (categoryNo=48)

### [ST-03-01] 판매불가처리
- **전체순번**: `071` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 판매불가처리`
- **호출**: `GET` `https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48`

#### Seller - 주문 - 판매불가처리 (판매거부처리)

발주확인할 내역과 발송처리할 내역에서의 판매불가처리를 하나로 합쳐졌습니다.

발주확인할 내역에서 읽어온 주문을 판매불가처리 할 수 있습니다. 다음 내용을 입력하시고 [판매불가 일괄 처리]를 클릭해주십시오. 선택한 주문에 대해, 아래 입력 내용이 일괄 반영됩니다. 판매불가처리는 이메일,전화통화 등으로 구매자의 동의를 얻은 후 진행해주세요. 구매자의 동의없이 판매불가처리를 하여 발생하는 구매자의 불만사항에 대해서는 11번가가 책임지지않습니다.

발송처리할 내역에서 읽어온 주문을 판매불가처리 할 수 있습니다. 구매자의 취소요청시 ‘고객변심’ 사유를 선택하면 신용점수 차감 없이 직접 취소처리를 할 수 있습니다. ‘배송지연예상, 품절 등’에 의한 판매자귀책 사유의 판매불가시 신용점수가 -1점 처리 됩니다. 구매자와 협의없이 악의적인 목적으로 취소처리가 되면 신용점수 -5점 처리되고, 고객센터로부터 제재를 받을 수 있습니다. 주문번호별로 처리하시려는 상품(옵션)의 수량 선택 후 판매불가처리 완료를 하시면 구매자에게 판매자대행의 처리결과가 e메일과 SMS로 즉시 안내됩니다. 취소완료시 구매자가 주문 시에 사용하신 제휴포인트는 포인트로 환불되고, 신용카드로 주문/결제하신 경우 카드사에 따라 취소 상품의 부분취소가 불가능할 수 있으니 이 경우에는 잔여상품에 대해 재결제를 하도록 반드시 안내해주시기 바랍니다. 묶음배송상품이 부분취소 되어 추가배송비가 발생하면 구매자 환불금액에서 배송비를 제외하고 환불하여 구매자에게 별도의 배송비를 받으실 필요가 없습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordCnRsnCd | Enum | O | 배송업체 → 06 : 배송 지연 예상 → 07 : 상품/가격 정보 잘못 입력 → 08 : 상품 품절(전체옵션) → 09 : 옵션 품절(해당옵션) → 10 : 고객변심 → 99 : 기타 |
| ordCnDtlsRsn | String | O | 사유 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 발송처리가 되었습니다.</result_text>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문 상세번호를 알 수 없습니다. → -21004 : 판매불가 처리 가능한 주문이 아닙니다(1). → -21005 : 판매불가 처리 가능한 주문이 아닙니다(2) → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

### [ST-03-02] 취소신청목록조회
- **전체순번**: `072` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 취소신청목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1639`

#### Seller - 취소/반품/교환 - 주문취소 요청 목록조회

구매자가 주문 취소 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<s2:orders>
  <ns2:order>
    <createDt>2010-01-19 13:50:05</createDt>
    <dlvNo>56565334343</dlvNo>
    <ordCnDtlsRsn>다음에 구매하겠습니다.</ordCnDtlsRsn>
    <ordCnQty>1</ordCnQty>
    <ordCnMnbdCd>01</ordCnMnbdCd>
    <ordCnRsnCd>09</ordCnRsnCd>
    <ordCnStatCd>01</ordCnStatCd>
    <ordNo>201001198151936</ordNo>
    <ordPrdCnSeq>8192583</ordPrdCnSeq>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41613972</prdNo>
    <slctPrdOptNm>1개</slctPrdOptNm>
    <referSeq>455221113</referSeq>
  </ns2:order>
</s2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| s2:orders |  | O | s2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | createDt | String | O | 클레임 요청 일시 |
|  | dlvNo | String | O | 배송번호 |
|  | ordCnDtlsRsn | String | O | 사유코드에 대한 상세내역 |
|  | ordCnQty | Integer | O | 클레임 수량 |
|  | ordCnMnbdCd | Enum | O | 클레임 등록주체 → 01 : 구매자 → 02 : 판매자 |
|  | ordCnRsnCd | Enum | O | 클레임 사유코드 → 00 : 등록주체 구매자 : 무통장 미입금 취소 → 04 : 등록주체 구매자 : 판매자의 배송 처리가 늦음 → 06 : 등록주체 구매자 : 판매자의 상품 정보가 잘못됨 등록주체 판매자 : 배송 지연 예상 → 07 : 등록주체 구매자 : 동일 상품 재주문(주문정보수정) 등록주체 판매자 : 상품/가격 정보 잘못 입력 → 08 : 등록주체 구매자 : 주문상품의 품절/재고없음 등록주체 판매자 : 상품 품절(전체옵션) → 09 : 등록주체 구매자 : 11번가 내 다른 상품으로 재주문 등록주체 판매자 : 옵션 품절(해당옵션) → 10 : 등록주체 구매자 : 타사이트 상품 주문 등록주체 판매자 : 고객변심 → 11 : 등록주체 구매자 : 상품에 이상없으나 구매 의사 없어짐 → 12 : 등록주체 구매자 : 기타(구매자 책임사유) → 13 : 등록주체 구매자 : 기타(판매자 책임사유) → 99 : 등록주체 구매자 : 기타 → 14 : 등록주체 구매자 : 구매의사 없어짐 → 15 : 등록주체 구매자 : 색상/사이즈/주문정보 변경 → 16 : 등록주체 구매자 : 다른 상품 잘못 주문 → 17 : 등록주체 판매자 : 배송지연으로 취소 → 18 : 등록주체 판매자 : 상품품절, 재고없음 |
|  | ordCnStatCd | Enum | O | 클레임 상태 → 01 : 취소요청 → 02 : 취소완료 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdCnSeq | Integer | O | 외부몰 클레임 번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | slctPrdOptNm | String | O | 클레임 옵션명 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |

### [ST-03-03] 취소승인처리
- **전체순번**: `073` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 취소승인처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/cancelreqconf/[ordPrdCnSeq]/[ordNo]/[ordPrdSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1640`

#### Seller - 취소/반품/교환 - 주문취소 승인처리

구매자의 주문 취소 요청을 승인 처리 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/cancelreqconf/[ordPrdCnSeq]/[ordNo]/[ordPrdSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordPrdCnSeq | String | O | 클레임번호 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -22001 : 판매자 번호를 알 수 없습니다. → -22002 : 주문 번호를 알 수 없습니다. → -22003 : 주문 상세번호를 알 수 없습니다. → -22004 : 주문취소 상세번호를 알 수 없습니다 → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 취소처리가 되었습니다.</result_text>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-04] 취소거부처리
- **전체순번**: `074` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 취소거부처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/cancelreqreject/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1641`

#### Seller - 취소/반품/교환 - 주문취소 거부처리

접수된 취소요청 주문중 이미 배송하였거나 특별한 사유로 인하여 주문취소 처리가 불가한 경우 취소 거부 처리를 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/cancelreqreject/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordPrdCnSeq | String | O | 취소클레임번호 |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 02 : 우편(소포/등기) → 03 : 접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 |
| sendDt | String | O | 보낸일자 YYYYMMDD 양식 |
| dlvEtprsCd | Enum | O | 택배사코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
| invcNo | String | O | 송장번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -23001 : 판매자 번호를 알 수 없습니다. → -23002 : 주문취소 상세번호를 알 수 없습니다. → -23003 : 발송일을 알 수 없습니다. → -23004 : 배송방식 코드가 잘못되었습니다. → -23005 : 송장번호가 10자리 이하입니다. 다시 입력 해주세요. → -23006 : 택배업체를 알 수 없습니다. → -23007 : 취소신청 정보를 알 수 없습니다. → -23008 : 취소거부 처리시 오류가 발생 했습니다. → -23009 : 해외배송 상품은 취소거부할 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 취소처리가 되었습니다.</result_text>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-05] 취소완료목록조회
- **전체순번**: `075` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 취소완료목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/canceledorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1642`

#### Seller - 취소/반품/교환 - 주문취소 완료 목록조회

주문 취소 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/canceledorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<s2:orders>
  <ns2:order>
    <createDt>2010-01-19 13:50:05</createDt>
    <dlvNo>56565334343</dlvNo>
    <ordCnDtlsRsn>다음에 구매하겠습니다.</ordCnDtlsRsn>
    <ordCnQty>1</ordCnQty>
    <ordCnMnbdCd>01</ordCnMnbdCd>
    <ordCnRsnCd>09</ordCnRsnCd>
    <ordCnStatCd>01</ordCnStatCd>
    <ordNo>201001198151936</ordNo>
    <ordPrdCnSeq>8192583</ordPrdCnSeq>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41613972</prdNo>
    <slctPrdOptNm>1개</slctPrdOptNm>
    <cnTrtEndDt>2009-10-01 16:58:53</cnTrtEndDt>
    <addDlvCst>2000</addDlvCst>
    <dlvCstRespnClf>01</dlvCstRespnClf>
    <referSeq>455221113</referSeq>
    <ordCnTypCd>02</ordCnTypCd>
  </ns2:order>
</s2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| s2:orders |  | O | s2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | createDt | String | O | 클레임 요청 일시 |
|  | dlvNo | String | O | 배송번호 |
|  | ordCnDtlsRsn | String | O | 사유코드에 대한 상세내역 |
|  | ordCnQty | Integer | O | 클레임 수량 |
|  | ordCnMnbdCd | Enum | O | 클레임 등록주체 → 01 : 구매자 → 02 : 판매자 |
|  | ordCnRsnCd | Enum | O | 클레임 사유코드 → 00 : 등록주체 구매자 : 무통장 미입금 취소 → 01 : 고객변심 → 02 : 설치불가지역 → 03 : 포장불량 → 04 : 등록주체 구매자 : 판매자의 배송 처리가 늦음 → 05 : 서비스 및 상품 불만족 → 06 : 등록주체 구매자 : 판매자의 상품 정보가 잘못됨 등록주체 판매자 : 배송 지연 예상 → 07 : 등록주체 구매자 : 동일 상품 재주문(주문정보수정) 등록주체 판매자 : 상품/가격 정보 잘못 입력 → 08 : 등록주체 구매자 : 주문상품의 품절/재고없음 등록주체 판매자 : 상품 품절(전체옵션) → 09 : 등록주체 구매자 : 11번가 내 다른 상품으로 재주문 등록주체 판매자 : 옵션 품절(해당옵션) → 10 : 등록주체 구매자 : 타사이트 상품 주문 등록주체 판매자 : 고객변심 → 11 : 등록주체 구매자 : 상품에 이상없으나 구매 의사 없어짐 → 12 : 등록주체 구매자 : 기타(구매자 책임사유) → 13 : 등록주체 구매자 : 기타(판매자 책임사유) → 14 : 구매의사 없어짐 → 15 : 색상/사이즈/주문정보 변경 → 16 : 다른 상품 잘못 주문 → 17 : 배송지연으로 취소 → 18 : 상품품절, 재고 없음 → 19 : 예약구매 주문 미결제 취소 → 20 : e쿠폰/PIN번호를 잘못 구매했거나 사용의사가 없음 → 21 : e쿠폰/PIN번호가 오지 않음 → 22 : e쿠폰 취소사유 기타 (판매자 귀책 /콜센터 전용) → 97 : 선물 배송지 미입력으로 취소된 주문 → 98 : 선물 받기를 거절하여 취소된 주문 → 99 : 등록주체 구매자 : 기타 → 100 : 패밀리결제 거절 → 101 : 패밀리결제 기간만료 자동 취소 |
|  | ordCnStatCd | Enum | O | 클레임 상태 → 01 : 취소요？ → 02 : 취소완료 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdCnSeq | Integer | O | 외부몰 클레임 번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | slctPrdOptNm | String | O | 클레임 옵션명 |
|  | cnTrtEndDt | String | O | 취소 완료 일시 |
|  | addDlvCst | Integer | O | 추가배송비 |
|  | dlvCstRespnClf | Enum | O | 배송비 부담여부 → 01 : 구매자 → 02 : 판매자 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | ordCnTypCd | String | O | 고객직권취소여부 01:일반취소 02:발송지연직권취소 |

### [ST-03-06] 취소철회완료목록조회
- **전체순번**: `076` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 취소철회완료목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1724`

#### Seller - 취소/반품/교환 - 주문취소철회 완료 목록조회

주문 취소철회 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<s2:orders>
  <ns2:order>
    <createDt>2010-01-19 13:50:05</createDt>
    <dlvNo>56565334343</dlvNo>
    <ordCnDtlsRsn>다음에 구매하겠습니다.</ordCnDtlsRsn>
    <ordCnQty>1</ordCnQty>
    <ordCnRsnCd>09</ordCnRsnCd>
    <ordCnStatCd>01</ordCnStatCd>
    <ordNo>201001198151936</ordNo>
    <ordPrdCnSeq>8192583</ordPrdCnSeq>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41613972</prdNo>
    <slctPrdOptNm>1개</slctPrdOptNm>
    <referSeq>455221113</referSeq>
  </ns2:order>
</s2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| s2:orders |  | O | s2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | createDt | String | O | 클레임 요청 일시 |
|  | dlvNo | String | O | 배송번호 |
|  | ordCnDtlsRsn | String | O | 사유코드에 대한 상세내역 |
|  | ordCnQty | Integer | O | 클레임 수량 |
|  | ordCnRsnCd | Enum | O | 클레임 사유코드 → 06 : 배송 지연 예상 → 07 : 상품/가격 정보 잘못 입력 → 08 : 상품 품절(전체옵션) → 09 : 옵션 품절(해당옵션) → 10 : 고객변심 → 14 : 구매의사 없어짐 → 15 : 색상/사이즈/주문정보 변경 → 16 : 다른 상품 잘못 주문 → 17 : 배송지연으로 취소 → 18 : 상품품절, 재고없음 → 99 : 기타 |
|  | ordCnStatCd | Enum | O | 클레임 상태 → 01 : 취소요청 → 02 : 취소완료 → 05 : 취소신청취소(철회완료) |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdCnSeq | Integer | O | 외부몰 클레임 번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | slctPrdOptNm | String | O | 클레임 옵션명 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |

### [ST-03-07] 구매확정후직권취소목록조회
- **전체순번**: `077` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 구매확정후직권취소목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/officecancellist/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1726`

#### Seller - 취소/반품/교환 - 구매확정후직권취소 목록조회

구매확정후직권취소한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/officecancellist/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료반품 여부 → 0 : 무료반품 → 1 : 일반반품(유료) |
|  | clmReqCont | String | O | 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 클레임 사유코드 → 101 : 고객변심 → 102 : 포장불량 → 103 : 서비스 및 상품불만족 → 104 : 상품하자 → 105 : 상품정보상이 → 106 : 상품파손 → 107 : 수취거부 → 108 : 오배송 → 109 : 반송 → 110 : 사이즈, 색상 등을 잘못 선택함 → 111 : 배송된 상품의 파손/하자/포장 불량 → 112 : 상품이 도착하고 있지 않음 → 113 : 기타(구매자 책임사유) → 114 : 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 귀책으로 교환을 반품으로 전환 → 116 : 기타(판매자 책임사유) → 119 : 고객센터 수취확인후 취소 → 201 : 고객변심 → 202 : 포장불량 → 203 : 서비스 및 상품불만족 → 204 : 상품하자 → 205 : 상품파손 → 206 : 사이즈 또는 색상 등을 잘못 선택함 → 207 : 배송된 상품의 파손/하자/포장 불량 → 208 : 다른 상품이 잘못 배송됨 → 209 : 품절 등의 사유로 판매자 협의 후 교환 → 210 : 상품이 상품상세 정보와 틀림 → 211 : 기타(구매자 책임사유) → 212 : 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 귀책으로 반품을 교환으로 전환 → 214 : 기타(판매자 책임사유) → 301 : 배송누락 → 302 : 상품분실 → 303 : 수취거부 |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 → 302 : 재배송완료 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |

### [ST-03-08] 주문취소 거부처리(책임사유 오류)
- **전체순번**: `078` / **경로**: `공통 API > 취소교환반품 > 취소처리 > 주문취소 거부처리(책임사유 오류)`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/cancelreqrejectNEW/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]/[ordCnRefsRsnCd]/[ordCnReqRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1745`

#### Seller - 취소/반품/교환 - 주문취소 거부처리(책임사유 오류)

접수된 취소요청 주문중 이미 배송하였거나 특별한 사유로 인하여 주문취소 처리가 불가한 경우 취소 거부 처리를 합니다. 해당 유형은 결제완료 상태에서 구매자가 판매자귀책으로 취소 신청을 하는 경우 취소 불가 처리 하는 기능 입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/cancelreqrejectNEW/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]/[ordCnRefsRsnCd]/[ordCnReqRsn]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordPrdCnSeq | String | O | 취소클레임번호 |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 02 : 우편(소포/등기) → 03 : 접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 |
| sendDt | String | O | 보낸일자 YYYYMMDD 양식 |
| dlvEtprsCd | Enum | O | 택배사코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
| invcNo | String | O | 송장번호 |
| ordCnRefsRsnCd | Enum | O | 취소요청불가코드 → 01 : 취소책임사유 입력 오류 → 02 : 상품 발송처리 완료 |
| ordCnReqRsn | String | O | 취소요청불가사유 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -23001 : 판매자 번호를 알 수 없습니다. → -23002 : 주문취소 상세번호를 알 수 없습니다. → -23003 : 발송일을 알 수 없습니다. → -23004 : 배송방식 코드가 잘못되었습니다. → -23005 : 송장번호가 10자리 이하입니다. 다시 입력 해주세요. → -23006 : 택배업체를 알 수 없습니다. → -23007 : 취소신청 정보를 알 수 없습니다. → -23008 : 취소거부 처리시 오류가 발생 했습니다. → -23009 : 해외배송 상품은 취소거부할 수 없습니다. → -24001 : 취소요청 불가사유를 알 수 없습니다. → -24002 : 취소요청 불가상세사유를 알 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 취소처리가 되었습니다.</result_text>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

---
## [교환처리] (categoryNo=49)

### [ST-03-09] 교환신청목록조회
- **전체순번**: `079` / **경로**: `공통 API > 취소교환반품 > 교환처리 > 교환신청목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/exchangeorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49`

#### Seller - 취소/반품/교환 - 교환 요청 목록조회

구매자가 교환 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/exchangeorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
    <ordNm>김아무개</ordNm>
    <ordTlphnNo>02-3434-9494</ordTlphnNo>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <rcvrMailNo>123-456</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrBaseAddr>서울시 동작구 신대방동</rcvrBaseAddr>
    <rcvrDtlsAddr>보라매 아파트 201호</rcvrDtlsAddr>
    <rcvrTypeAdd>02</rcvrTypeAdd>
    <rcvrTypeBilNo>4215034022006810000044661</rcvrTypeBilNo>
    <twMthd>02</twMthd>
    <exchNm>김아무개</exchNm>
    <exchTlphnNo>02-1111-2222</exchTlphnNo>
    <exchPrtblTel>[MASKED_PHONE]</exchPrtblTel>
    <exchMailNo>123567</exchMailNo>
    <exchMailNoSeq>011</exchMailNoSeq>
    <exchBaseAddr>서울시 동작구 신대방동</exchBaseAddr>
    <exchDtlsAddr>보라매 아파트 201호</exchDtlsAddr>
    <exchTypeAdd>01</exchTypeAdd>
    <exchTypeBilNo>4215034022006810000044661</exchTypeBilNo>
    <clmLstDlvCst>6,000</clmLstDlvCst>
    <appmtDlvCst>2,500</appmtDlvCst>
    <clmDlvCstMthd>04</clmDlvCstMthd>
    <twPrdInvcNo>608393450166</twPrdInvcNo>
    <dlvEtprsCd>00034</dlvEtprsCd>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료교환 여부 현재 미사용 필드 → 0 : 무료교환 → 1 : 일반교환(유료) |
|  | clmReqCont | String | O | 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 클레임 사유코드 → 101 : 구매자 - 상품에 이상 없으나 구매 의사 없어짐 → 105 : 판매자 - 상품이 상품상세 정보와 틀림 → 108 : 판매자 - 다른 상품이 잘못 배송됨 → 110 : 구매자 - 사이즈, 색상 등을 잘못 선택함 → 111 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 112 : 판매자 - 상품이 도착하고 있지 않음 → 113 : 구매자 - 기타(구매자 책임사유) → 114 : 구매자 - 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 - 판매자 귀책으로 교환을 반품으로 전환 → 116 : 판매자 - 기타(판매자 책임사유) → 117 : 판매자 - 전세계배송 국내통관 거부 → 118 : 판매자 - 전세계배송 30kg 초과 → 119 : 구매자 - 전세계배송(추가 해외배송비 미결제) → 198 : 판매자 - 수취확인후 직권취소(판매자 책임) → 199 : 구매자 - 수취확인후 직권취소(구매자 책임) → 206 : 구매자 - 사이즈 또는 색상 등을 잘못 선택함 → 207 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 208 : 판매자 - 다른 상품이 잘못 배송됨 → 209 : 판매자 - 품절 등의 사유로 판매자 협의 후 교환 → 210 : 판매자 - 상품이 상품상세 정보와 틀림 → 212 : 구매자 - 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 - 판매자 귀책으로 반품을 교환으로 전환 → 211 : 구매자 - 기타(구매자 책임사유) → 214 : 판매자 - 기타(판매자 책임사유) → 215 : 구매자 - 사이즈/색상/상품 오선택 → 216 : 판매자 - 상품불량/파손/오배송 → 217 : 판매자 - 품절사유로 판매자 협의 후 교환 → 218 : 판매자 - 누락 구성품 추가 배송 요청 |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |
|  | ordNm | String | O | 수거지 이름 |
|  | ordTlphnNo | String | O | 수거지 전화번호 |
|  | ordPrtblTel | String | O | 수거지 휴대폰번호 |
|  | rcvrMailNo | String | O | 수거지 우편번호 |
|  | rcvrMailNoSeq | String | O | 수거지 우편번호 순번 |
|  | rcvrBaseAddr | String | O | 수거지 기본주소 |
|  | rcvrDtlsAddr | String | O | 수거지 상세주소 |
|  | rcvrTypeAdd | Enum | O | 수거지 주소 유형 → 01 : 지번명 → 02 : 도로명 |
|  | rcvrTypeBilNo | String | O | 수거지 건물관리번호 |
|  | twMthd | Enum | O | 교환상품 발송방법 → 02 : 직접발송 → 06 : 11번가 지정반품택배 → 07 : 판매자 지정반품택배 → 09 : 판매처 수거 → 13 : 수거없음 |
|  | exchNm | String | O | 교환상품 수령지 이름 |
|  | exchTlphnNo | String | O | 교환상품 수령지 전화번호 |
|  | exchPrtblTel | String | O | 교환상품 수령지 휴대폰번호 |
|  | exchMailNo | String | O | 교환상품 수령지 우편번호 |
|  | exchMailNoSeq | String | O | 교환상품 수령지 우편번호 순번 |
|  | exchBaseAddr | String | O | 교환상품 수령지 기본주소 |
|  | exchDtlsAddr | String | O | 교환상품 수령지 상세주소 |
|  | exchTypeAdd | Enum | O | 교환상품 수령지 주소 유형 → 01 : 지번명 → 02 : 도로명 |
|  | exchTypeBilNo | String | O | 교환상품 수령지 건물관리번호 |
|  | clmLstDlvCst | Integer | O | 교환배송비 |
|  | appmtDlvCst | Integer | O | 11번가 지정반품 택배비 |
|  | clmDlvCstMthd | Enum | O | 결제방법 → 01 : 신용카드 → 02 : 포인트 → 03 : 박스에 동봉 → 04 : 판매자에게 직접송금 → null : 클레임 사유가 판매자일 경우 |
|  | twPrdInvcNo | String | O | 수거송장번호 |
|  | dlvEtprsCd | Enum | O | 수거택배사코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |

### [ST-03-10] 교환승인처리
- **전체순번**: `080` / **경로**: `공통 API > 취소교환반품 > 교환처리 > 교환승인처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/exchangereqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]/[dlvEtprsCd]/[invcNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1649`

#### Seller - 취소/반품/교환 - 교환 승인처리

구매자의 교환 요청을 승인 처리 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/exchangereqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]/[dlvEtprsCd]/[invcNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| clmReqSeq | String | O | 클레임번호 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| dlvEtprsCd | Enum | O | 택배사 코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
| invcNo | String | O | 송장번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -27001 : 판매자 번호를 알 수 없습니다. → -27002 : 주문번호를 알 수 없습니다. → -27003 : 주문상세번호를 알 수 없습니다 → -27004 : 클레임 번호를 알 수 없습니다. → -27005 : 배송방식 코드가 잘못되었습니다. → -27006 : 택배업체를 알 수 없습니다. → -27007 : 교환 정보를 찾을수 없습니다. → -27008 : 교환신청 상태가 아니어서 교환완료를 할 수 없습니다. → -27009 : 해외배송 상품은 교환완료를 할 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-11] 교환거부처리
- **전체순번**: `081` / **경로**: `공통 API > 취소교환반품 > 교환처리 > 교환거부처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/exchangereqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1650`

#### Seller - 취소/반품/교환 - 교환 거부처리

구매자의 교환 요청을 거부 처리 합니다. 입력된 사유 내용은 고객에게 SMS, 이메일로 발송됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/exchangereqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqSeq | String | O | 클레임번호 |
| refsRsnCd | Enum | O | 사유코드 → 201 : 교환 상품 미입고 → 202 : 고객 교환신청 철회 대행 → 203 : 교환 불가 상품 → 204 : 기타 |
| refsRsn | String | O | 사유 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -26001 : 판매자 번호를 알 수 없습니다. → -26002 : 주문번호를 알 수 없습니다. → -26003 : 주문상세번호를 알 수 없습니다 → -26004 : 클레임 번호를 알 수 없습니다. → -26005 : 교환 정보를 찾을수 없습니다. → -26006 : 교환신청 상태가 아니어서 교환접수거부를 할 수 없습니다. → -26007 : 해외배송 상품은 교환접수거부를 할 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-12] 교환완료목록조회
- **전체순번**: `082` / **경로**: `공통 API > 취소교환반품 > 교환처리 > 교환완료목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/exchangedorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1651`

#### Seller - 취소/반품/교환 - 교환 완료 목록조회

반품 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/exchangedorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
    <trtEndDt>2010-01-06 15:16:37</trtEndDt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료교환 여부 → 0 : 무료교환 → 1 : 일반교환(유료) |
|  | clmReqCont | String | O | 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 클레임 사유코드 → 101 : 구매자 - 상품에 이상 없으나 구매 의사 없어짐 → 105 : 판매자 - 상품이 상품상세 정보와 틀림 → 108 : 판매자 - 다른 상품이 잘못 배송됨 → 110 : 구매자 - 사이즈, 색상 등을 잘못 선택함 → 111 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 112 : 판매자 - 상품이 도착하고 있지 않음 → 113 : 구매자 - 기타(구매자 책임사유) → 114 : 구매자 - 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 - 판매자 귀책으로 교환을 반품으로 전환 → 116 : 판매자 - 기타(판매자 책임사유) → 117 : 판매자 - 전세계배송 국내통관 거부 → 118 : 판매자 - 전세계배송 30kg 초과 → 119 : 구매자 - 전세계배송(추가 해외배송비 미결제) → 198 : 판매자 - 수취확인후 직권취소(판매자 책임) → 199 : 구매자 - 수취확인후 직권취소(구매자 책임) → 206 : 구매자 - 사이즈 또는 색상 등을 잘못 선택함 → 207 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 208 : 판매자 - 다른 상품이 잘못 배송됨 → 209 : 판매자 - 품절 등의 사유로 판매자 협의 후 교환 → 210 : 판매자 - 상품이 상품상세 정보와 틀림 → 212 : 구매자 - 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 - 판매자 귀책으로 반품을 교환으로 전환 → 211 : 구매자 - 기타(구매자 책임사유) → 214 : 판매자 - 기타(판매자 책임사유) → 215 : 구매자 - 사이즈/색상/상품 오선택 → 216 : 판매자 - 상품불량/파손/오배송 → 217 : 판매자 - 품절사유로 판매자 협의 후 교환 |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 → 302 : 재배송완료 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |
|  | trtEndDt | String | O | 클레임 완료 일시 |

### [ST-03-13] 교환철회목록조회
- **전체순번**: `083` / **경로**: `공통 API > 취소교환반품 > 교환처리 > 교환철회목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/retractexcorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1652`

#### Seller - 취소/반품/교환 - 교환 철회 목록조회

구매자가 교환 요청을 한 상태에서 교환 요청을 취소한 교환철회 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/retractexcorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료교환 여부 → 0 : 무료교환 → 1 : 일반교환(유료) |
|  | clmReqCont | String | O | 반품 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 반품 수량 → 101 : 구매자 - 상품에 이상 없으나 구매 의사 없어짐 → 105 : 판매자 - 상품이 상품상세 정보와 틀림 → 108 : 판매자 - 다른 상품이 잘못 배송됨 → 110 : 구매자 - 사이즈, 색상 등을 잘못 선택함 → 111 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 112 : 판매자 - 상품이 도착하고 있지 않음 → 113 : 구매자 - 기타(구매자 책임사유) → 114 : 구매자 - 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 - 판매자 귀책으로 교환을 반품으로 전환 → 116 : 판매자 - 기타(판매자 책임사유) → 117 : 판매자 - 전세계배송 국내통관 거부 → 118 : 판매자 - 전세계배송 30kg 초과 → 119 : 구매자 - 전세계배송(추가 해외배송비 미결제) → 198 : 판매자 - 구매확정후 직권취소(판매자 책임) → 199 : 구매자 - 구매확정후 직권취소(구매자 책임) → 206 : 구매자 - 사이즈 또는 색상 등을 잘못 선택함 → 207 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 208 : 판매자 - 다른 상품이 잘못 배송됨 → 209 : 판매자 - 품절 등의 사유로 판매자 협의 후 교환 → 210 : 판매자 - 상품이 상품상세 정보와 틀림 → 212 : 구매자 - 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 - 판매자 귀책으로 반품을 교환으로 전환 → 211 : 구매자 - 기타(구매자 책임사유) → 214 : 판매자 - 기타(판매자 책임사유) → 215 : 구매자 - 사이즈/색상/상품 오선택 → 216 : 판매자 - 상품불량/파손/오배송 → 217 : 판매자 - 품절사유로 판매자 협의 후 교환 |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 → 302 : 재배송완료 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |

---
## [반품처리] (categoryNo=50)

### [ST-03-14] 반품신청목록조회
- **전체순번**: `084` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품신청목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/returnorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50`

#### Seller - 취소/반품/교환 - 반품 요청 목록조회

구매자가 반품 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/returnorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
    <ordNm>김아무개</ordNm>
    <ordTlphnNo>02-3434-9494</ordTlphnNo>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <rcvrMailNo>123-456</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrBaseAddr>서울시 동작구 신대방동</rcvrBaseAddr>
    <rcvrDtlsAddr>보라매 아파트 201호</rcvrDtlsAddr>
    <rcvrTypeAdd>02</rcvrTypeAdd>
    <rcvrTypeBilNo>4215034022006810000044661</rcvrTypeBilNo>
    <kglUseYn>N</kglUseYn>
    <twMthd>02</twMthd>
    <clmLstDlvCst>6,000</clmLstDlvCst>
    <appmtDlvCst>2,500</appmtDlvCst>
    <clmDlvCstMthd>04</clmDlvCstMthd>
    <twPrdInvcNo>608393450166</twPrdInvcNo>
    <dlvEtprsCd>00034</dlvEtprsCd>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료반품 여부 현재 미사용 필드 → 0 : 무료반품 → 1 : 일반반품(유료) |
|  | clmReqCont | String | O | 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 클레임 사유코드 → 101 : 구매자 - 상품에 이상 없으나 구매 의사 없어짐 → 105 : 판매자 - 상품이 상품상세 정보와 틀림 → 108 : 판매자 - 다른 상품이 잘못 배송됨 → 110 : 구매자 - 사이즈, 색상 등을 잘못 선택함 → 111 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 112 : 판매자 - 상품이 도착하고 있지 않음 → 113 : 구매자 - 기타(구매자 책임사유) → 114 : 구매자 - 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 - 판매자 귀책으로 교환을 반품으로 전환 → 116 : 판매자 - 기타(판매자 책임사유) → 117 : 판매자 - 전세계배송 국내통관 거부 → 118 : 판매자 - 전세계배송 30kg 초과 → 119 : 구매자 - 전세계배송(추가 해외배송비 미결제) → 198 : 판매자 - 수취확인후 직권취소(판매자 책임) → 199 : 구매자 - 수취확인후 직권취소(구매자 책임) → 206 : 구매자 - 사이즈 또는 색상 등을 잘못 선택함 → 207 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 208 : 판매자 - 다른 상품이 잘못 배송됨 → 209 : 판매자 - 품절 등의 사유로 판매자 협의 후 교환 → 210 : 판매자 - 상품이 상품상세 정보와 틀림 → 212 : 구매자 - 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 - 판매자 귀책으로 반품을 교환으로 전환 → 211 : 구매자 - 기타(구매자 책임사유) → 214 : 판매자 - 기타(판매자 책임사유) → 121 : 구매자 - 구매하고 싶지않거나 색상/사이즈 잘못 선택 → 122 : 판매자 - 배송된 상품 파손/하자/불량 → 123 : 판매자 - 배송지연, 상품 품질 문제 등 → 125 : 상품 구성 중 일부가 배송되지 않음 → 126 : 품절 안내를 받음 |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 → 302 : 재배송완료 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |
|  | ordNm | String | O | 수거지 이름 |
|  | ordTlphnNo | String | O | 수거지 전화번호 |
|  | ordPrtblTel | String | O | 수거지 휴대폰번호 |
|  | rcvrMailNo | String | O | 수거지 우편번호 |
|  | rcvrMailNoSeq | String | O | 수거지 우편번호 순번 |
|  | rcvrBaseAddr | String | O | 수거지 기본주소 |
|  | rcvrDtlsAddr | String | O | 수거지 상세주소 |
|  | rcvrTypeAdd | Enum | O | 수거지 주소 유형 → 01 : 지번명 → 02 : 도로명 |
|  | rcvrTypeBilNo | String | O | 수거지 건물관리번호 |
|  | kglUseYn | String | O | KGL(해외배송) 택배사용유무 기본값 &#39;N&#39; 해외배송 상품만 해당됨 |
|  | twMthd | Enum | O | 반품상품 발송방법 → 02 : 직접발송 → 06 : 11번가 지정반품택배 → 07 : 판매자 지정반품택배 → 09 : 판매처 수거 → 10 : CU편의점 택배 → 13 : 수거없음 |
|  | clmLstDlvCst | String | O | 반품배송비 |
|  | appmtDlvCst | Integer | O | 11번가 지정반품 택배비 |
|  | clmDlvCstMthd | Enum | O | 결제방법 → 01 : 신용카드 → 02 : 포인트 → 03 : 박스에 동봉 → 04 : 판매자에게 직접송금 → 09 : 환불금액에서 차감 → null : 클레임 사유가 판매자일 경우 |
|  | twPrdInvcNo | String | O | 수거송장번호 |
|  | dlvEtprsCd | Enum | O | 수거택배사코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |

### [ST-03-15] 반품승인처리
- **전체순번**: `085` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품승인처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/returnreqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1644`

#### Seller - 취소/반품/교환 - 반품 승인처리

구매자의 반품 요청을 승인 처리 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/returnreqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordPrdCnSeq | String | O | 클레임번호 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -24001 : 판매자 번호를 알 수 없습니다. → -24002 : 주문번호를 알 수 없습니다. → -24003 : 주문상세번호를 알 수 없습니다. → -24004 : 클레임 번호를 알 수 없습니다. → -24005 : 반품 정보를 찾을수 없습니다. → -24006 : 반품 신청또는 접수 상태가 아니어서 반품을 완료 할 수 없습니다. → -24007 : 반품 신청또는 접수 상태가 아니어서 반품을 완료 할 수 없습니다. → -24008 : 해외배송 상품은 반품사유가 구매자 귀책인 경우 통합아이디로 반품 완료 할 수 없습니다. → -24009 : 해외배송 상품은 반품사유가 판매자 귀책인 경우 통합아이디로만 반품 완료 할 수 있습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-16] 반품거부처리
- **전체순번**: `086` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품거부처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/returnreqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1645`

#### Seller - 취소/반품/교환 - 반품 거부처리

구매자의 반품 요청을 거부 처리 합니다. 입력된 사유 내용은 고객에게 SMS, 이메일로 발송됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/returnreqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordPrdCnSeq | String | O | 클레임번호 |
| refsRsnCd | Enum | O | 사유코드 → 101 : 반품 상품 미입고 → 102 : 고객 반품신청 철회 대행 → 103 : 반품 불가 상품 → 104 : 기타 |
| refsRsn | String | O | 사유 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -25001 : 판매자 번호를 알 수 없습니다. → -25002 : 주문번호를 알 수 없습니다. → -25003 : 주문상세번호를 알 수 없습니다. → -25004 : 클레임 번호를 알 수 없습니다. → -25005 : 반품 정보를 찾을수 없습니다. → -25006 : 해외배송 상품은 반품사유가 구매자 귀책인 경우 통합아이디로 반품 완료 할 수 없습니다. → -25007 : 해외배송 상품은 반품사유가 판매자 귀책인 경우 통합아이디로만 반품 완료 할 수 있습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-17] 반품완료목록조회
- **전체순번**: `087` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품완료목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/returnedorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1646`

#### Seller - 취소/반품/교환 - 반품 완료 목록조회

반품 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/returnedorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
    <trtEndDt>2010-01-06 15:16:37</trtEndDt>
    <addDlvCst>2000</addDlvCst>
    <dlvCstRespnClf>01</dlvCstRespnClf>
    <stlDlvCst>2500</stlDlvCst>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료반품 여부 현재 미사용 필드 → 0 : 무료반품 → 1 : 일반반품(유료) |
|  | clmReqCont | String | O | 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 클레임 사유코드 → 101 : 구매자 - 상품에 이상 없으나 구매 의사 없어짐 → 105 : 판매자 - 상품이 상품상세 정보와 틀림 → 108 : 판매자 - 다른 상품이 잘못 배송됨 → 110 : 구매자 - 사이즈, 색상 등을 잘못 선택함 → 111 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 112 : 판매자 - 상품이 도착하고 있지 않음 → 113 : 구매자 - 기타(구매자 책임사유) → 114 : 구매자 - 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 - 판매자 귀책으로 교환을 반품으로 전환 → 116 : 판매자 - 기타(판매자 책임사유) → 117 : 판매자 - 전세계배송 국내통관 거부 → 118 : 판매자 - 전세계배송 30kg 초과 → 119 : 구매자 - 전세계배송(추가 해외배송비 미결제) → 198 : 판매자 - 수취확인후 직권취소(판매자 책임) → 199 : 구매자 - 수취확인후 직권취소(구매자 책임) → 206 : 구매자 - 사이즈 또는 색상 등을 잘못 선택함 → 207 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 208 : 판매자 - 다른 상품이 잘못 배송됨 → 209 : 판매자 - 품절 등의 사유로 판매자 협의 후 교환 → 210 : 판매자 - 상품이 상품상세 정보와 틀림 → 212 : 구매자 - 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 - 판매자 귀책으로 반품을 교환으로 전환 → 211 : 구매자 - 기타(구매자 책임사유) → 214 : 판매자 - 기타(판매자 책임사유) → 121 : 구매자 - 구매하고 싶지 않거나 색상/사이즈 잘못 선택 → 122 : 판매자 - 배송된 상품 파손/하자/불량 → 123 : 판매자 - 배송지연, 상품 품질 문제 등 → 125 : 상품 구성 중 일부가 배송되지 않음 → 126 : 품절 안내를 받음 → 190 : 구매확정 후 직권취소(판매자 책임-기타(부정거래등)) → 192 : 구매확정 후 직권취소(구매자 책임-위조품보상제) → 193 : 구매확정 후 직권취소(구매자 책임-부정거래) → 194 : 구매확정 후 직권취소(구매자 책임-관리자) → 195 : 구매확정 후 직권취소(판매자 책임-위조품보상제) → 196 : 구매확정 후 직권취소(판매자 책임-부정거래) → 197 : 구매확정 후 직권취소(판매자 책임-관리자) → 198 : 구매확정 후 직권취소(판매자 책임사유) → 199 : 구매확정 후 직권취소(구매자 책임사유) |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 → 302 : 재배송완료 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |
|  | trtEndDt | String | O | 클레임 완료 일시 |
|  | addDlvCst | Integer | O | 추가배송비 |
|  | dlvCstRespnClf | Enum | O | 배송비 부담여부 → 01 : 구매자 → 02 : 판매자 |
|  | stlDlvCst | Integer | O | 구매자 차감배송비 |

### [ST-03-18] 반품철회목록조회
- **전체순번**: `088` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품철회목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/retractretorders/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1647`

#### Seller - 취소/반품/교환 - 반품 철회 목록조회

구매자가 반품 요청을 한 상태에서 반품 요청을 취소한 반품철회 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/retractretorders/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <affliateBndlDlvSeq>0</affliateBndlDlvSeq>
    <clmReqCont>상세내역</clmReqCont>
    <clmReqQty>1</clmReqQty>
    <clmReqRsn>101</clmReqRsn>
    <clmReqSeq>2400330</clmReqSeq>
    <clmStat>105</clmStat>
    <optName>1개</optName>
    <ordNo>201001068151292</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <prdNo>41601209</prdNo>
    <reqDt>2010-01-06 15:16:37</reqDt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | affliateBndlDlvSeq | Enum | O | 무료반품 여부 현재 미사용 필드 → 0 : 무료반품 → 1 : 일반반품(유료) |
|  | clmReqCont | String | O | 사유코드에 대한 상세내역 |
|  | clmReqQty | Integer | O | 클레임 수량 |
|  | clmReqRsn | Enum | O | 클레임 사유코드 → 101 : 구매자 - 상품에 이상 없으나 구매 의사 없어짐 → 105 : 판매자 - 상품이 상품상세 정보와 틀림 → 108 : 판매자 - 다른 상품이 잘못 배송됨 → 110 : 구매자 - 사이즈, 색상 등을 잘못 선택함 → 111 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 112 : 판매자 - 상품이 도착하고 있지 않음 → 113 : 구매자 - 기타(구매자 책임사유) → 114 : 구매자 - 구매자 귀책으로 교환을 반품으로 전환 → 115 : 판매자 - 판매자 귀책으로 교환을 반품으로 전환 → 116 : 판매자 - 기타(판매자 책임사유) → 117 : 판매자 - 전세계배송 국내통관 거부 → 118 : 판매자 - 전세계배송 30kg 초과 → 119 : 구매자 - 전세계배송(추가 해외배송비 미결제) → 198 : 판매자 - 수취확인후 직권취소(판매자 책임) → 199 : 구매자 - 수취확인후 직권취소(구매자 책임) → 206 : 구매자 - 사이즈 또는 색상 등을 잘못 선택함 → 207 : 판매자 - 배송된 상품의 파손/하자/포장 불량 → 208 : 판매자 - 다른 상품이 잘못 배송됨 → 209 : 판매자 - 품절 등의 사유로 판매자 협의 후 교환 → 210 : 판매자 - 상품이 상품상세 정보와 틀림 → 212 : 구매자 - 구매자 귀책으로 반품을 교환으로 전환 → 213 : 판매자 - 판매자 귀책으로 반품을 교환으로 전환 → 211 : 구매자 - 기타(구매자 책임사유) → 214 : 판매자 - 기타(판매자 책임사유) → 121 : 구매자 -구매하고 싶지 않거나 색상/사이즈 잘못 선택 → 122 : 판매자 - 배송된 상품 파손/하자/불량 → 123 : 판매자 - 배송지연, 상품 품질 문제 등 → 125 : 상품 구성 중 일부가 배송되지 않음 → 126 : 품절 안내를 받음 |
|  | clmReqSeq | Integer | O | 외부몰 클레임 번호 |
|  | clmStat | Enum | O | 클레임 상태 → 103 : 재결제대기중 → 104 : 반품보류 → 105 : 반품신청 → 106 : 반품완료 → 107 : 반품거부 → 108 : 반품철회 → 109 : 반품완료보류 → 201 : 교환신청 → 212 : 교환승인 → 214 : 교환보류 → 221 : 교환발송완료 → 232 : 교환거부 → 233 : 교환철회 → 301 : 재배송접수 → 302 : 재배송완료 |
|  | optName | String | O | 옵션명 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | prdNo | Integer | O | 상품번호 |
|  | reqDt | String | O | 클레임 요청 일시 |

### [ST-03-19] 반품신청 및 완료
- **전체순번**: `089` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품신청 및 완료`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/sellerclaimfix/[ordNo]/[ordPrdSeq]/[clmReqRsn]/[claimProcess]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqCont]/[clmDlvCstMthd]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1653`

#### Seller - 취소/반품/교환 - 반품신청 및 완료

구매자를 대신하여 반품신청을 합니다. 이메일, 전화통화 등으로 구매자의 동의를 얻은 후 진행해주세요. 구매자의 동의 없이 판매불가처리를 하여 발생하는 구매자 불만사항 에 대해서는 11번가가 책임지지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/sellerclaimfix/[ordNo]/[ordPrdSeq]/[clmReqRsn]/[claimProcess]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqCont]/[clmDlvCstMthd]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqRsn | Enum | O | 반품신청사유 → 101 : 상품에 이상 없으나 구매 의사 없어짐 → 105 : 상품이 상품상세 정보와 틀림 → 108 : 다른 상품이 잘못 배송됨 → 110 : 사이즈, 색상 등을 잘못 선택함 → 111 : 배송된 상품의 파손/하자/포장 불량 → 112 : 상품이 도착하고 있지 않음 → 113 : 기타(구매자 책임사유) → 116 : 기타(판매자 책임사유) → 121 : 구매하고 싶지 않거나 색상/사이즈 잘못 선택 → 122 : 배송된 상품 파손/하자/불량 → 123 : 배송지연, 상품 품질 문제 등 → 125 : 상품 구성 중 일부가 배송되지 않음 → 126 : 품절 안내를 받음 |
| claimProcess | Enum | O | 반품신청, 완료 구분 코드 → 01 : 반품신청 → 02 : 반품신청 후 자동 반품완료 |
| dlvEtprsCd | Enum | O | 택배사 코드 택배사 코드를 입력하지 않을 경우 null을 입력. 단, 배송방법이 택배로 선택시 코드값 필수 입력 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 → null : 입력 값이 없을 경우 |
| invcNo | String | O | 송장번호 송장번호를 입력하지 않을 경우 null을 입력. |
| dlvMthdCd | Enum | O | 배송방식 배송방식을 입력하지 않을 경우 null을 입력. → 01 : 택배 → 02 : 우편(소포/등기) → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 → null : 입력 값이 없을 경우 |
| clmReqCont | String | O | 사유 |
| clmDlvCstMthd | Enum | O | 반품배송비 전달방법 → 03 : 박스에 동봉 → 04 : 판매자에게 직접송금 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 프로세스내부 오류메세지 출력 → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문 상세번호를 알 수 없습니다. → -21004 : 반품신청 가능한 상태가 아닙니다. → -21005 : 반품완료 처리 할 수 없습니다. → -21006 : 판매자의 반품지 주소가 다릅니다. → -21007 : 반품신청 사유 코드가 잘못 되었습니다. → -21008 : 배송방식 코드가 잘못되었습니다. → -21009 : 택배업체를 알 수 없습니다. → -21010 : 반품배송비 전달방법 입력이 잘못되었습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-20] 반품보류 처리
- **전체순번**: `090` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품보류 처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/returnclaimdefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1654`

#### Seller - 취소/반품/교환 - 반품보류 처리

반품상품의 수취확인이 지연되거나 구매자와의 협의가 더 필요할 경우 이용 할 수 있습니다. 반품보류 상태가 되도 일정 시간이 지나면 자동반품완료 처리가 되므로 구매자와 협의가 어려울 시 반품완료보류 처리를 하시기 바랍니다. (반품보류 상태시 : 반품의 배송완료정보 확인 후 10일째 또는 반품신청 후 20일째 자동반품완료 처리) 단, 반품완료보류 처리 후 반품완료가 장기간 미처리시 강제 환불 처리될 수 있습니다. 조회된 그리드 내에서 반품완료예정일 확인이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/returnclaimdefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqSeq | String | O | 클레임번호 반품신청번호 |
| deferRefsRsnCd | Enum | O | 보류사유코드 → 101 : 반품 상품 미입고 → 102 : 반품 배송비 미동봉 → 103 : 반품 상품 훼손 → 104 : 구매자 연락 두절 → 105 : 기타 |
| deferRefsRsn | String | O | 사유 한글 입력일 경우 url 인코딩을 해주세요. |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문순번을 알 수 없습니다. → -21004 : 클레임 신청번호를 알 수 없습니다. → -21005 : 보류사유 코드를 알 수 없습니다. → -21006 : 보류 상세 사유를 알 수 없습니다. → -21007 : 반품보류 신청할수 있는 목록이 없습니다. → -21008 : 반품보류 처리중 에러가 발생 했습니다. → -21009 : 반품보류 처리는 되었으나 반품완료보류 처리중 에러가 발생 했습니다. → -21010 : 해외배송 상품은 반품보류 할 수 없습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-21] 반품완료보류 처리
- **전체순번**: `091` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품완료보류 처리`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/returncompletedefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1655`

#### Seller - 취소/반품/교환 - 반품완료보류 처리

반품보류 상태에서 더이상 구매자와의 협의가 어려울 경우 [반품완료보류] 버튼을 누르시면 됩니다. 조회된 그리드 내에서 반품완료예정일 확인이 가능하여 예정일 이전에 처리하시면 자동으로 반품완료처리되지 않습니다. 단, 반품완료보류 처리 후 반품완료가 장기간 미처리시 강제 환불 처리될 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/returncompletedefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqSeq | String | O | 클레임번호 반품신청번호 |
| deferRefsRsnCd | Enum | O | 보류사유코드 → 101 : 반품 상품 미입고 → 102 : 반품 배송비 미동봉 → 103 : 반품 상품 훼손 → 104 : 구매자 연락 두절 → 105 : 기타 |
| ordCnDtlsRsn | String | O | 사유 한글 입력일 경우 url 인코딩을 해주세요. |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문순번을 알 수 없습니다. → -21004 : 클레임 신청번호를 알 수 없습니다. → -21005 : 보류사유 코드를 알 수 없습니다. → -21006 : 보류 상세 사유를 알 수 없습니다. → -21007 : 반품보류 신청할수 있는 목록이 없습니다. → -21008 : 반품보류 처리중 에러가 발생 했습니다. → -21009 : 반품보류 처리는 되었으나 반품완료보류 처리중 에러가 발생 했습니다. → -21010 : 해외배송 상품은 반품보류 할 수 없습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text/>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

### [ST-03-22] 반품송장입력
- **전체순번**: `092` / **경로**: `공통 API > 취소교환반품 > 반품처리 > 반품송장입력`
- **호출**: `GET` `https://api.11st.co.kr/rest/claimservice/claimservice/returninvc/[sendDt]/[dlvNo]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=6747`

#### Seller - 취소교환반품 > 반품송장 입력

반품에 대한 반송장번호를 업데이트 할 수 있습니다. 배송방법 및 송장번호를 입력하시고 [반품송장입력] 처리를 하시면 입력 송장번호로 배송추적 조회가 서비스 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/claimservice/claimservice/returninvc/[sendDt]/[dlvNo]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sendDt | String | O | 보낸일자 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| dlvNo | String | O | 배송번호 |
| dlvEtprsCd | Enum | O | 배송업체 null : 배송방식이 05(배송없음)일 때 null을 입력 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
| invcNo | String | O | 송장번호 null : 배송방식이 05(배송없음)일 때 null을 입력 |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 02 : 우편(소포/등기) → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 (배송업체와 송장번호는 null을 입력) |
| clmReqSeq | Integer | O | 클레임번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 발송처리가 되었습니다.</result_text>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사 코드가 다른 택배사이거나, 송장번호가 잘못된 경우입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 이미 다른 주문번호에 사용된 송장번호 입니다. 송장번호를 다시 한번 확인하시고 호출해주세요. 정상적인 송장번호인 경우에는 판매자 센터로 연락주세요. → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요. 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3313 : 해당 배송번호의 주문상태가 이미 변경 되었습니다. 변경된 상태 : (취소처리중, 취소완료, 반품완료, 배송중 등등) 설명 - 요청하신 배송번호의 해당 하는 상품들이 이미 다른 상태로 변경되어서 발송처리할 목록이 없는 상태 입니다. 해당 배송번호에 해당 하는 상품상태가 어떤 상태로 변경되 되었는지 표시 되니 참고 하시기 바랍니다. 해당 배송번호의 주문번호로 취소신청, 발송완료 내역, 반품관리 된 내역을 요청하셔서 비교해 보시고, 각 해당 메뉴 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

#### Links

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 이름 / (Name) | 링크 / (Link) |
| --- | --- |
