# 11번가 공통 API — 01. 상품

- 문서번호 범위: **`ST-01-01` ~ `ST-01-43`** (총 43개, 11번가 공식 메뉴·탭 순서 기준)
- 원본: `_ALL_MERGED.md` (물류 API `categoryNo=63~68` 제외, 보일러플레이트 제거)

## 목차

| 문서번호 | 전체순번 | 소분류 | API명 | Method | Endpoint URL | 원본 cat / seq |
|---|---|---|---|---|---|---|
| `ST-01-01` | 001 | 카테고리 조회 | 전체카테고리조회 | `GET` | `http://api.11st.co.kr/rest/cateservice/category` | `- (기본탭)` |
| `ST-01-02` | 002 | 상품조회 | 다중상품조회 | `POST` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket` | `39 (기본탭)` |
| `ST-01-03` | 003 | 상품조회 | 신규상품조회 | `GET` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/[prdNo]` | `39 / 1620` |
| `ST-01-04` | 004 | 상품조회 | 셀러상품조회 | `GET` | `http://api.11st.co.kr/rest/prodmarketservice/sellerprodcode/[sellerprdcd]` | `39 / 1621` |
| `ST-01-05` | 005 | 재고처리 | 다중상품재고정보조회 | `POST` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stocks` | `40 (기본탭)` |
| `ST-01-06` | 006 | 재고처리 | 신규상품재고정보조회 | `GET` | `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stck/[prdNo]` | `40 / 1623` |
| `ST-01-07` | 007 | 재고처리 | 상품재고수량변경처리 | `PUT` | `http://api.11st.co.kr/rest/prodservices/stockqty/[prdStckNo]` | `40 / 1625` |
| `ST-01-08` | 008 | 상품Q&A | 상품QnA목록조회 | `GET` | `http://api.11st.co.kr/rest/prodqnaservices/prodqnalist/[startTime]/[endTime]/[answerStatus]` | `41 (기본탭)` |
| `ST-01-09` | 009 | 상품Q&A | 상품QnA답변처리 | `PUT` | `http://api.11st.co.kr/rest/prodqnaservices/prodqnaanswer/[brdInfoNo]/[prdNo]` | `41 / 1885` |
| `ST-01-10` | 010 | 판매중지 | 판매중지처리 | `PUT` | `http://api.11st.co.kr/rest/prodstatservice/stat/stopdisplay/[prdNo]` | `42 (기본탭)` |
| `ST-01-11` | 011 | 판매중지 | 판매중지해제처리 | `PUT` | `http://api.11st.co.kr/rest/prodstatservice/stat/restartdisplay/[prdNo]` | `42 / 1632` |
| `ST-01-12` | 012 | 배송 | 출고지주소조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/outboundarea` | `43 (기본탭)` |
| `ST-01-13` | 013 | 배송 | 반품교환지주소조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/inboundarea` | `43 / 1015` |
| `ST-01-14` | 014 | 배송 | 출고지조건부배송비 입력/수정 | `POST` | `http://api.11st.co.kr/rest/areaservice/addOutAddrBasiDlvCst` | `43 / 1078` |
| `ST-01-15` | 015 | 배송 | 출고지조회 | `POST` | `http://api.11st.co.kr/rest/areaservice/getOutAddressInfo/[addrSeq]` | `43 / 1691` |
| `ST-01-16` | 016 | 배송 | 반품/교환지조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/getRtnAddressInfo/[addrSeq]` | `43 / 1692` |
| `ST-01-17` | 017 | 배송 | 출고지조건부배송비정책조회. | `GET` | `http://api.11st.co.kr/rest/areaservice/getOutAddrBasiDlvCst/[addrSeq]/[mbAddrLocation]` | `43 / 1694` |
| `ST-01-18` | 018 | 배송 | 출고지 등록(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/registerOutAddress` | `43 / 6701` |
| `ST-01-19` | 019 | 배송 | 반품/교환지 등록(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/registerRtnAddress` | `43 / 6702` |
| `ST-01-20` | 020 | 배송 | 출고지 수정(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/updateOutAddress` | `43 / 6703` |
| `ST-01-21` | 021 | 배송 | 반품/교환지 수정(신규) | `POST` | `http://api.11st.co.kr/rest/areaservice/v2/updateRtnAddress` | `43 / 6704` |
| `ST-01-22` | 022 | 배송 | 발송마감 템플릿 조회 | `GET` | `http://api.11st.co.kr/rest/prodservices/sendCloseList` | `43 / 6735` |
| `ST-01-23` | 023 | 배송 | 발송마감 템플릿 등록 | `POST` | `http://api.11st.co.kr/rest/prodservices/sendCloseTemplate` | `43 / 6736` |
| `ST-01-24` | 024 | 배송 | 발송마감 템플릿 수정 | `PUT` | `http://api.11st.co.kr/rest/prodservices/sendCloseTemplate/344801` | `43 / 6737` |
| `ST-01-25` | 025 | 배송 | 배송지연 공지 등록 | `POST` | `http://api.11st.co.kr/rest/prodservices/deliveryDelay` | `43 / 6757` |
| `ST-01-26` | 026 | 배송 | 배송지연 공지 해제 | `POST` | `http://api.11st.co.kr/rest/prodservices/deliveryDelay` | `43 / 6758` |
| `ST-01-27` | 027 | 배송 | 방문수령지조회 | `GET` | `http://api.11st.co.kr/rest/areaservice/visit/getVisitAddress/{addrSeq}` | `43 / 6759` |
| `ST-01-28` | 028 | 배송 | 방문수령지등록 | `POST` | `http://api.11st.co.kr/rest/areaservice/visit/registerVisitAddress` | `43 / 6760` |
| `ST-01-29` | 029 | 배송 | 방문수령지수정 | `POST` | `http://api.11st.co.kr/rest/areaservice/visit/updateVisitAddress` | `43 / 6761` |
| `ST-01-30` | 030 | 우편번호 | 도로명주소 추천검색 | `POST` | `http://api.11st.co.kr/rest/commonservices/roadAddrSuggest` | `44 (기본탭)` |
| `ST-01-31` | 031 | 우편번호 | 주소 검색(신규) | `POST` | `http://api.11st.co.kr/rest/commonservices/v2/searchAddr` | `44 / 6700` |
| `ST-01-32` | 032 | 상품관리 | 상품등록/신규상품등록 | `POST` | `http://api.11st.co.kr/rest/prodservices/product` | `81 (기본탭)` |
| `ST-01-33` | 033 | 상품관리 | 상품수정/신규상품수정 | `PUT` | `http://api.11st.co.kr/rest/prodservices/product/[prdNo]` | `81 / 1619` |
| `ST-01-34` | 034 | 상품관리 | 상품가격수정 | `GET` | `http://api.11st.co.kr/rest/prodservices/product/price/[prdNo]/[selPrc]` | `81 / 1752` |
| `ST-01-35` | 035 | 상품관리 | 상품 추가 구성상품 조회 | `GET` | `http://api.11st.co.kr/rest/prodservices/getProductComponent/[prdNo]` | `81 / 1845` |
| `ST-01-36` | 036 | 상품관리 | 상품상세설명 조회 | `GET` | `http://api.11st.co.kr/rest/prodservices/getProductDetailCont/[prdNo]` | `81 / 1846` |
| `ST-01-37` | 037 | 상품관리 | 상품 판매기간 조회. | `POST` | `http://api.11st.co.kr/rest/prodservices/sellterm/` | `81 / 1848` |
| `ST-01-38` | 038 | 상품관리 | 상품 추가구성상품 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/updateProductComponent/[prdNo]` | `81 / 1849` |
| `ST-01-39` | 039 | 상품관리 | 상품상세설명 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/updateProductDetailCont/[prdNo]` | `81 / 1850` |
| `ST-01-40` | 040 | 상품관리 | 상품 옵션 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/updateProductOption/[prdNo]` | `81 / 1851` |
| `ST-01-41` | 041 | 상품관리 | 상품가격/즉시할인 수정 | `POST` | `http://api.11st.co.kr/rest/prodservices/product/priceCoupon/[prdNo]` | `81 / 1855` |
| `ST-01-42` | 042 | 상품관리 | 상품 판매기간 연장 | `PUT` | `http://api.11st.co.kr/rest/prodservices/sellterm/[prdNo]/[selPrdClfCd]` | `81 / 1856` |
| `ST-01-43` | 043 | 상품관리 | 실재고체크를 통한 옵션품절 리스트 조회 | `GET` | `/rest/prodservices/getRealTimeCheckSoldOutOpt/{startDt}/{endDt}` | `81 / 6732` |

---
## [카테고리 조회] (categoryNo=-)

### [ST-01-01] 전체카테고리조회
- **전체순번**: `001` / **경로**: `공통 API > 상품 > 카테고리 조회 > 전체카테고리조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/cateservice/category`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall`

#### Seller - 상품 - 전체 카테고리 조회

11번가의 전체 카테고리 정보를 조회 합니다. 웹상에서 Url 호출로 바로 확인이 가능합니다. API Key 값은 필요하지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

http://api.11st.co.kr/rest/cateservice/category

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:categorys>
  <ns2:category>
    <depth>1</depth>
    <dispNm>주방/이미용/생활가전</dispNm>
    <dispNo>1033</dispNo>
    <parentDispNo>0</parentDispNo>
    <gblDlvYn>Y</gblDlvYn>
    <engDispYn>Y</engDispYn>
    <leafYn>N</leafYn>
  </ns2:category>
</ns2:categorys>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:categorys |  | O | ns2:categorys |  |
|  | ns2:category |  | O | ns2:category |
|  | depth | String | O | 트리 구조의 깊이 11번가 전체 카테고리를 조회하기에 1 : 대카테고리. 2 : 중카테고리. 3 : 소카테고리. 4 : 세카테고리 로 보셔도 무방합니다. 단, 하위카테고리 조회는 예외입니다. |
|  | dispNm | String | O | 카테고리 이름 |
|  | dispNo | String | O | 카테고리 번호 |
|  | parentDispNo | String | O | 상위 카테고리 번호 0 번은 트리 구조상 최상위로 대카테고리를 의미합니다. |
|  | gblDlvYn | Enum | O | 전세계배송가능여부 → Y : 가능 → N : 불가능 |
|  | engDispYn | Enum | O | 영문11번가노출여부 → Y : 가능 → N : 불가능 |
|  | leafYn | Enum | O | 하위 카테고리 여부 → Y : 하위 카테고리 → N : 하위 카테고리가 아님 |

---
## [상품조회] (categoryNo=39)

### [ST-01-02] 다중상품조회
- **전체순번**: `002` / **경로**: `공통 API > 상품 > 상품조회 > 다중상품조회`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodmarketservice/prodmarket`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=39`

#### Seller - 상품 - 다중 상품 조회

11번가에 등록된 상품의 목록을 조회 합니다. 데이터 양이 많을 경우 정상 출력하지 못할수 있기 때문에 조회 조건 설정 부탁드립니다. limit는 가능한 작게 해주세요. (일괄 최대 500개 목록 조회 가능)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| SearchProduct |  | O | SearchProduct |  |
|  | category1 | String | X | 대카테고리 |
|  | category2 | String | X | 중카테고리 |
|  | category3 | String | X | 소카테고리 |
|  | category4 | String | X | 세카테고리 |
|  | prdNo | String | X | 상품번호 |
|  | prdNm | String | X | 상품명 |
|  | selStatCd | Enum | X | 판매상태 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 108 : 판매금지 |
|  | selMthdCd | Enum | X | 판매형태 → 01 : 고정가판매 → 02 : 공동구매 |
|  | schDateType | Enum | X | 조회일자 타입 → 1 : 상품생성일 기준 조회 → 2 : 상품판매일 기준 조회 → 3 : 판매종료일 기준 조회 → 4 : 상품수정일 기준 조회 |
|  | schBgnDt | String | X | 검색시작일 반드시 조회일자 타입과 동반되어야함. |
|  | schEndDt | String | X | 검색종료일 반드시 조회일자 타입과 동반되어야함. |
|  | limit | String | O | 목록갯수 데이터의 양이 많은 경우 출력하지 못할 수도 있습니다. |
|  | start | String | X | 검색된 목록의 가져올 시작 순번 |
|  | end | String | X | 검색된 목록의 가져올 마지막 순번 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:products>
  <ns2:product>
    <cuponcheck>N</cuponcheck>
    <dispCtgrNo>19021</dispCtgrNo>
    <exchDlvCst>0</exchDlvCst>
    <imageKindChk>01</imageKindChk>
    <prdNm>판매자 상품코드 테스트(구매불가)</prdNm>
    <prdNo>45705741</prdNo>
    <proxyYn>N</proxyYn>
    <rootCtgrNo>0</rootCtgrNo>
    <rtngdDlvCst>0</rtngdDlvCst>
    <selPrc>100000000</selPrc>
    <selStatCd>103</selStatCd>
    <selStatNm>판매중</selStatNm>
    <sellerPrdCd>ctr555</sellerPrdCd>
    <validateMsg/>
    <prdWght/>
    <gblDlvYn>N</gblDlvYn>
    <gblHsCode/>
    <aplBgnDy>2013-01-01 00:00:00</aplBgnDy>
    <aplEndDy>2013-02-01 23:59:59</aplEndDy>
    <stdPrdYn>Y/N</stdPrdYn>
    <ProductTag>
      <tagName/>
    </ProductTag>
  </ns2:product>
</ns2:products>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:products |  | O | ns2:products |  |
|  | ns2:product |  | O | ns2:product |
|  | cuponcheck | Enum | O | 즉시할인쿠폰 적용여부 → Y : 적용함 → N : 적용안함 |
|  | dispCtgrNo | String | O | 카테고리 번호 |
|  | exchDlvCst | String | O | 교환배송비 |
|  | imageKindChk |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | String | O | 상품번호 |
|  | proxyYn | Enum | O | 대행업체여부 → Y : 대행업체 → N : 대행업체아님 |
|  | rootCtgrNo |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | rtngdDlvCst | String | O | 반품배송비 |
|  | selPrc | String | O | 판매가 |
|  | selStatCd | Enum | O | 판매자상태 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 107 : 판매강제종료 → 108 : 판매금지 |
|  | selStatNm | String | O | 판매자상태 이름 |
|  | sellerPrdCd | String | O | 판매자상품코드 상품등록시 등록한 판매자상품코드입니다. |
|  | validateMsg |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | prdWght | String | O | 상품무게 "전세계배송 상품" 인경우 설정되는 상품무게입니다. 조합형 옵션의 경우 일괄 상품무게 추가. 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | gblDlvYn | Enum | O | 전세계배송 이용여부 → Y : 이용 → N : 이용안함 |
|  | gblHsCode | String | O | 전세계배송 HSCode 해외현지 통관용으로 신고되는 HSCode 입니다.(http://soffice.11st.co.kr/download/product/gblHscodeList.xls) 참조 |
|  | aplBgnDy | String | O | 판매시작일 |
|  | aplEndDy | String | O | 판매종료일 |
|  | stdPrdYn | String | O | 단일상품여부 11번가 단일상품 여부 |
|  | ProductTag |  | X | 태그 목록 |
|  | tagName | String | X | 태그 |

### [ST-01-03] 신규상품조회
- **전체순번**: `003` / **경로**: `공통 API > 상품 > 상품조회 > 신규상품조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=39&apiSeq=1620`

#### Seller - 상품 - 신규 상품 조회

11번가에 등록된 상품의 정보를 상품번호로 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 상품등록시 받으실 수 있습니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Product>
  <asDetail>.</asDetail>
  <bndlDlvCnYn>N</bndlDlvCnYn>
  <cuponcheck>N</cuponcheck>
  <dispCtgrNo>4212</dispCtgrNo>
  <dispCtgrStatCd>03</dispCtgrStatCd>
  <exchDlvCst>2500</exchDlvCst>
  <htmlDetail>..&lt;table cellspacing="0" cellpadding="0" width="780" border="0"&gt; &lt;tbody&gt; &lt;tr&gt;&lt;td style="font-weight: bold; font-size: 14px;"&gt;상품 기본 설명&lt;/td&gt;&lt;/tr&gt; &lt;tr&gt; &lt;td&gt;&lt;img src="http://image. . . . . . .&lt;/td&gt; &lt;/tr&gt; &lt;/tbody&gt;&lt;/table&gt;&lt;br&gt;&lt;br&gt;&lt;br&gt;</htmlDetail>
  <imageKindChk>01</imageKindChk>
  <message>[45597077] 상품 정보가 정상적으로 조회되었습니다.</message>
  <optionAllAddPrc>0</optionAllAddPrc>
  <optionAllQty>0</optionAllQty>
  <outsideYnIn>N</outsideYnIn>
  <outsideYnOut>N</outsideYnOut>
  <prdNm>싸이닉 정품을 하나 더!!! 1+1 특급이벤트!</prdNm>
  <prdNo>45597077</prdNo>
  <prcDscCmpExpYn>Y</prcDscCmpExpYn>
  <proxyYn>N</proxyYn>
  <rootCtgrNo>0</rootCtgrNo>
  <rtngdDlvCst>2300</rtngdDlvCst>
  <selPrc>12000</selPrc>
  <selPrdClfCd/>
  <dscAmtPercnt>100</dscAmtPercnt>
  <cupnDscMthdCd>01</cupnDscMthdCd>
  <selStatCd>103</selStatCd>
  <selStatNm>판매중</selStatNm>
  <selTermUseYn>Y</selTermUseYn>
  <sellerItemEventYn>N</sellerItemEventYn>
  <sellerPrdCd>crt555</sellerPrdCd>
  <dlvClf>02</dlvClf>
  <abrdCnDlvCst/>
  <abrdInCd/>
  <prdWght/>
  <validateMsg/>
  <gftPackTypCd>01</gftPackTypCd>
  <gblDlvYn>N</gblDlvYn>
  <ntNo/>
  <gblHsCode/>
  <aplBgnDy>2013-01-01 00:00:00</aplBgnDy>
  <aplEndDy>2013-02-01 23:59:59</aplEndDy>
  <shopNo/>
  <ntShortNm/>
  <preSelPrc/>
  <hopeShpPntRt/>
  <hopeShpPnt/>
  <hopeShpWyCd/>
  <selMnbdNckNm/>
  <stdPrdYn>Y/N</stdPrdYn>
  <nResult/>
  <cupnUseLmtDyYn/>
  <cupnIssEndDy/>
  <ProductTag>
    <tagName/>
  </ProductTag>
</Product>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | asDetail | String | O | AS안내정보 |
|  | bndlDlvCnYn | Enum | O | 묶음배송여부 → Y : 묶음배송 → N : 묶음배송아님 |
|  | cuponcheck | Enum | O | 즉시할인쿠폰 적용여부 → Y : 적용함 → N : 적용안함 |
|  | dispCtgrNo | String | O | 카테고리 번호 |
|  | dispCtgrStatCd | Enum | O | 카테고리 상태코드 11번가 시스템 코드입니다. → 03 : 카테고리번호가 전시중인 상태 → 04 : 카테고리번호가 전시안함 상태 |
|  | exchDlvCst | String | O | 교환배송비 |
|  | htmlDetail | String | O | 상품상세정보 상품등록시 작성하신 상품상세정보 HTML |
|  | imageKindChk |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | message | String | O | 처리결과 메시지 |
|  | optionAllAddPrc | String | O | 조합형 옵션의 경우 일괄 옵션가 상품등록시 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | optionAllQty | String | O | 조합형 옵션의 경우 일괄 재고수량 상품등록시 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | outsideYnIn | Enum | O | 해외 반품/교환지 주소 여부 → Y : 반품/교환지가 해외 → N : 반품/교환지가 국내 |
|  | outsideYnOut | Enum | O | 해외 출고지 주소 → Y : 출고지가 해외 → N : 출고지가 국내 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | String | O | 상품번호 |
|  | prcDscCmpExpYn | Enum | O | 가격비교 사이트 할인 적용 여부 → Y : 가격비교 사이트 할인 적용함 → N : 가격비교 사이트 할인 적용안함 |
|  | proxyYn | Enum | O | 대행업체여부 → Y : 대행업체 → N : 대행업체아님 |
|  | rootCtgrNo |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | rtngdDlvCst | String | O | 반품배송비 |
|  | selPrc | String | O | 판매가 |
|  | selPrdClfCd | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | dscAmtPercnt | String | O | 할인수치 기본즉시할인 설정한 경우에만 노출 |
|  | cupnDscMthdCd | Enum | O | 할인단위 기본즉시할인 설정한 경우에만 노출 → 01 : 원 → 02 : % |
|  | selStatCd | Enum | O | 판매자상태 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 108 : 판매금지 |
|  | selStatNm | String | O | 판매상태 |
|  | selTermUseYn |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | sellerItemEventYn | Enum | O | 포인트 적립 여부 → Y : 포인트 적립함 → N : 포인트 적립안함 |
|  | sellerPrdCd | String | O | 판매자상품코드 상품등록시 등록한 판매자상품코드입니다. |
|  | dlvClf | Enum | O | 배송주체(배송유형). 일반적으로 업체배송이고, 11번가 통합 출고지를 사용하는 경우 11번가 배송, 11번가 해외 통합 출고지를 사용하는 경우 11번가 해외배송이 됩니다. → 01 : 11번가 배송 → 02 : 업체배송 → 03 : 11번가 해외 배송 |
|  | abrdCnDlvCst | String | O | 해외 취소 배송비 배송주체(유형) dlvClf이 03(11번가해외배송)인 경우, 설정되는 해외 취소 배송비입니다. |
|  | abrdInCd | Enum | O | 해외 입고 유형 → 01 : 무료픽업 → 02 : 판매자발송 → 03 : 구매대행 |
|  | prdWght | String | O | 상품무게 배송주체(유형) dlvClf이 03(11번가해외배송)인 경우 또는 "전세계배송 상품" 인경우 설정되는 상품무게입니다. 조합형 옵션의 경우 일괄 상품무게 추가. 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | validateMsg |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | gftPackTypCd | Enum | X | 선물포장 유형코드 → 01 : 불가 → 02 : 선물포장 → 03 : 포장재동봉 → 04 : 선물포장+포장재동봉 |
|  | gblDlvYn | Enum | O | 전세계배송 이용여부 → Y : 이용 → N : 이용안함 |
|  | ntNo | String | O | 생산지국가코드(통관용) http://soffice.11st.co.kr/download/product/nationList.xls 참초 |
|  | gblHsCode | String | O | 전세계배송 HSCode 해외현지 통관용으로 신고되는 HSCode 입니다.(http://soffice.11st.co.kr/download/product/gblHscodeList.xls) 참조 |
|  | aplBgnDy | String | O | 판매시작일 |
|  | aplEndDy | String | O | 판매종료일 |
|  | shopNo | String | O | 상점번호 |
|  | ntShortNm | String | O | 원산지 국가 번호 |
|  | preSelPrc | String | O | 수정 전 판매가 |
|  | hopeShpPntRt | String | O | 희망후원 설정율 |
|  | hopeShpPnt | String | O | 희망후원 설정액 |
|  | hopeShpWyCd | Enum | O | 적립단위 코드 → 01 : % → 02 : 원 |
|  | selMnbdNckNm |  | O | 닉네임 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | stdPrdYn | String | O | 신규상품여부 11번가 신규상품 여부를 Y/N으로 내려드립니다. |
|  | nResult | String | O | 11번가 시스템 코드 |
|  | cupnUseLmtDyYn | Enum | X | 할인 적용기간 설정여부 "기본즉시할인"을 설정 하는 경우 → Y : 설정함 → N : 설정안함 |
|  | cupnIssEndDy | String | X | 할인적용기간 종료일 |
|  | ProductTag |  | O | 태그 목록 |
|  | tagName | String | X | 태그 |

### [ST-01-04] 셀러상품조회
- **전체순번**: `004` / **경로**: `공통 API > 상품 > 상품조회 > 셀러상품조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodmarketservice/sellerprodcode/[sellerprdcd]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=39&apiSeq=1621`

#### Seller - 상품 - 셀러 상품 조회

11번가에 등록된 상품의 정보를 판매자 상품코드로 조회 합니다. 상품등록시 판매자 상품코드를 등록한 코드입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodmarketservice/sellerprodcode/[sellerprdcd]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sellerprdcd | String | O | 판매자상품코드 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:products>
  <ns2:product>
    <bndlDlvCnYn>N</bndlDlvCnYn>
    <cuponcheck>N</cuponcheck>
    <dispCtgrNo>19021</dispCtgrNo>
    <dispCtgrStatCd>03</dispCtgrStatCd>
    <exchDlvCst>0</exchDlvCst>
    <imageKindChk>01</imageKindChk>
    <optionAllAddPrc>0</optionAllAddPrc>
    <optionAllQty>0</optionAllQty>
    <outsideYnIn>N</outsideYnIn>
    <outsideYnOut>N</outsideYnOut>
    <prdNm>판매자 상품코드 테스트(구매불가)</prdNm>
    <prdNo>45705741</prdNo>
    <prcDscCmpExpYn>Y</prcDscCmpExpYn>
    <proxyYn>N</proxyYn>
    <rootCtgrNo>0</rootCtgrNo>
    <rtngdDlvCst>0</rtngdDlvCst>
    <selPrc>100000000</selPrc>
    <selPrdClfCd/>
    <selStatCd>103</selStatCd>
    <selStatNm>판매중</selStatNm>
    <selTermUseYn>Y</selTermUseYn>
    <sellerItemEventYn>N</sellerItemEventYn>
    <sellerPrdCd>ctr555</sellerPrdCd>
    <validateMsg/>
    <gftPackTypCd/>
    <prdWght/>
    <gblDlvYn>N</gblDlvYn>
    <ntNo/>
    <gblHsCode/>
    <aplBgnDy>2013-01-01 00:00:00</aplBgnDy>
    <aplEndDy>2013-02-01 23:59:59</aplEndDy>
    <stdPrdYn>Y/N</stdPrdYn>
  </ns2:product>
</ns2:products>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:products |  | O | ns2:products |  |
|  | ns2:product |  | O | ns2:product |
|  | bndlDlvCnYn | Enum | O | 묶음배송여부 → Y : 묶음배송 → N : 묶음배송아님 |
|  | cuponcheck | Enum | O | 즉시할인쿠폰 적용여부 → Y : 적용함 → N : 적용안함 |
|  | dispCtgrNo | String | O | 카테고리 번호 |
|  | dispCtgrStatCd | Enum | O | 카테고리 상태코드 11번가 시스템 코드입니다. → 03 : 카테고리번호가 전시중인 상태 → 04 : 카테고리번호가 전시안함 상태 |
|  | exchDlvCst | String | O | 교환배송비 |
|  | imageKindChk |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | optionAllAddPrc | String | O | 조합형 옵션의 경우 일괄 옵션가. 상품등록시 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | optionAllQty | String | O | 조합형 옵션의 경우 일괄 재고수량 상품등록시 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | outsideYnIn | Enum | O | 해외 반품/교환지 주소 여부 → Y : 반품/교환지가 해외 → N : 반품/교환지가 국내 |
|  | outsideYnOut | Enum | O | 해외 출고지 주소 → Y : 출고지가 해외 → N : 출고지가 국내 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | String | O | 상품번호 |
|  | prcDscCmpExpYn | Enum | O | 가격비교 사이트 할인 적용 여부 → Y : 가격비교 사이트 할인 적용함 → N : 가격비교 사이트 할인 적용안함 |
|  | proxyYn | Enum | O | 대행업체여부 → Y : 대행업체 → N : 대행업체아님 |
|  | rootCtgrNo |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | rtngdDlvCst | String | O | 반품배송비 |
|  | selPrc | String | O | 판매가 |
|  | selPrdClfCd | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | selStatCd | Enum | O | 판매자상태 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 108 : 판매금지 |
|  | selStatNm | String | O | 판매자상태 이름 |
|  | selTermUseYn |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | sellerItemEventYn | Enum | O | 포인트 적립 여부 → Y : 포인트 적립함 → N : 포인트 적립안함 |
|  | sellerPrdCd | String | O | 판매자상품코드 상품등록시 등록한 판매자상품코드입니다. |
|  | validateMsg |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | gftPackTypCd | Enum | X | 선물포장 유형코드 → 01 : 불가 → 02 : 선물포장 → 03 : 포장재동봉 → 04 : 선물포장+포장재동봉 |
|  | prdWght | String | O | 상품무게 "전세계배송 상품" 인경우 설정되는 상품무게입니다. 조합형 옵션의 경우 일괄 상품무게 추가. 옵션설정을 안하셨다면 무시하셔도 됩니다. |
|  | gblDlvYn | Enum | O | 전세계배송 이용여부 → Y : 이용 → N : 이용안함 |
|  | ntNo | String | O | 생산지국가코드(통관용) (http://soffice.11st.co.kr/download/product/nationList.xls) 참조 |
|  | gblHsCode | String | O | 전세계배송 HSCode 해외현지 통관용으로 신고되는 HSCode 입니다.(http://soffice.11st.co.kr/download/product/gblHscodeList.xls) 참조 |
|  | aplBgnDy | String | O | 판매시작일 |
|  | aplEndDy | String | O | 판매종료일 |
|  | stdPrdYn | String | O | 신규상품여부 11번가 신규상품 여부입니다. |

---
## [재고처리] (categoryNo=40)

### [ST-01-05] 다중상품재고정보조회
- **전체순번**: `005` / **경로**: `공통 API > 상품 > 재고처리 > 다중상품재고정보조회`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stocks`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=40`

#### Seller - 상품 - 다중 상품 재고 정보 조회

11번가에 등록된 다중상품의 재고정보를 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다. 많은 상품을 조회 할경우 응답시간이 느릴수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stocks

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductStocks |  | O | ProductStocks |  |
|  | ProductStock |  | O | ProductStock |
|  | prdNo | String | O | 상품번호 재고정보를 조회할 상품번호를 입력한다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:ProductStocks>
  <ns2:message>2 건을 조회했습니다.</ns2:message>
  <ns2:ProductStocks>
    <ns2:prdNm>기본 스타일 심플 브이넥 티(VT25614)</ns2:prdNm>
    <ns2:prdNo>1847999</ns2:prdNo>
    <ns2:sellerPrdCd/>
    <ns2:ProductStock>
      <addPrc>0</addPrc>
      <mixDtlOptNm>one,와인</mixDtlOptNm>
      <mixOptNm>사이즈,색상</mixOptNm>
      <mixOptNo>1,2</mixOptNo>
      <prdNo>1847999</prdNo>
      <prdStckNo>9053248</prdStckNo>
      <prdStckStatCd>01</prdStckStatCd>
      <selQty>0</selQty>
      <stckQty>500</stckQty>
      <optWght>11</optWght>
      <sellerStockCd>CD00101</sellerStockCd>
    </ns2:ProductStock>
  </ns2:ProductStocks>
  <ns2:productComponents>
    <productComponent>
      <addCompPrc>100</addCompPrc>
      <addPrdGrpNm>추가</addPrdGrpNm>
      <addPrdWght>10</addPrdWght>
      <addUseYn>Y</addUseYn>
      <compPrdNm>추가구성상품</compPrdNm>
      <compPrdQty>5</compPrdQty>
      <sellerAddPrdCd>93367282</sellerAddPrdCd>
    </productComponent>
  </ns2:productComponents>
</ns2:ProductStocks>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:ProductStocks |  | O | ns2:ProductStocks |  |
|  | ns2:message | String | O | 결과내용 |
|  | ns2:ProductStocks |  | O | 상품번호별 재고집합 |
|  | ns2:prdNm | String | O | 상품이름 |
|  | ns2:prdNo | String | O | 상품번호 |
|  | ns2:sellerPrdCd | String | O | 판매자상품코드 |
|  | ns2:ProductStock |  | O | 옵션별 재고번호 집합 |
|  | addPrc | String | O | 옵션가격 |
|  | mixDtlOptNm | String | O | 상세옵션명 |
|  | mixOptNm | String | O | 옵션명 |
|  | mixOptNo | String | O | 옵션번호 |
|  | prdNo | String | O | 상품번호 |
|  | prdStckNo | String | O | 재고번호 재고번호로 재고수량 변경가능합니다.(추가구성상품에 대한 조회/변경은 API에서 지원하지 않습니다.) |
|  | prdStckStatCd | Enum | O | 재고상태 → 01 : 사용 → 02 : 품절 |
|  | selQty | String | O | 판매수량 |
|  | stckQty | String | O | 재고수량 |
|  | optWght | String | O | 추가무게 |
|  | sellerStockCd | String | O | 셀러재고번호 |
|  | ns2:productComponents |  | O | ns2:productComponents |
|  | productComponent |  | O | productComponent |
|  | addCompPrc | String | O | 추가 구성가격 |
|  | addPrdGrpNm | String | O | 추가상품명 |
|  | addPrdWght | String | O | 추가 구성 무게 |
|  | addUseYn | String | O | 상태 |
|  | compPrdNm | String | O | 추가상품값 |
|  | compPrdQty | String | O | 판매수량 |
|  | sellerAddPrdCd | String | O | 판매자추가상품번호 |

### [ST-01-06] 신규상품재고정보조회
- **전체순번**: `006` / **경로**: `공통 API > 상품 > 재고처리 > 신규상품재고정보조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stck/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=40&apiSeq=1623`

#### Seller - 상품 - 상품 재고정보 조회

11번가에 등록된 상품의 재고정보를 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stck/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:ProductStocks>
  <ns2:ProductStock>
    <addPrc>0</addPrc>
    <mixDtlOptNm>정품을 하나 더!!! 1+1 특급이벤트!&lt;&lt;001&gt;&gt;</mixDtlOptNm>
    <mixOptNm/>
    <mixOptNo/>
    <prdNo>45597077</prdNo>
    <prdStckNo>440634790</prdStckNo>
    <prdStckStatCd>01</prdStckStatCd>
    <selQty>39</selQty>
    <stckQty>62</stckQty>
    <optWght>3</optWght>
    <sellerStockCd>CD01101</sellerStockCd>
  </ns2:ProductStock>
  <ns2:prdNm>싸이닉 정품을 하나 더!!! 1+1 특급이벤트!</ns2:prdNm>
  <ns2:prdNo>45597077</ns2:prdNo>
  <ns2:sellerPrdCd>MYCODE758634</ns2:sellerPrdCd>
  <productComponents>
    <productComponent>
      <addCompPrc>100</addCompPrc>
      <addPrdGrpNm>추가</addPrdGrpNm>
      <addPrdWght>10</addPrdWght>
      <addUseYn>Y</addUseYn>
      <compPrdNm>추가구성상품</compPrdNm>
      <compPrdQty>5</compPrdQty>
      <sellerAddPrdCd>93367282</sellerAddPrdCd>
    </productComponent>
  </productComponents>
</ns2:ProductStocks>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:ProductStocks |  | O | ns2:ProductStocks |  |
|  | ns2:ProductStock |  | O | ns2:ProductStock |
|  | addPrc | String | O | 옵션가격 |
|  | mixDtlOptNm | String | O | 상세옵션명 |
|  | mixOptNm | String | O | 옵션명 |
|  | mixOptNo | String | O | 옵션번호 |
|  | prdNo | String | O | 상품번호 |
|  | prdStckNo | String | O | 재고번호 재고번호로 재고수량 변경가능합니다.(추가구성상품에 대한 조회/변경은 API에서 지원하지 않습니다.) |
|  | prdStckStatCd | Enum | O | 재고상태 → 01 : 사용 → 02 : 품절 |
|  | selQty | String | O | 판매수량 |
|  | stckQty | String | O | 재고수량 |
|  | optWght | String | O | 추가무게 |
|  | sellerStockCd | String | O | 셀러재고번호 |
|  | ns2:prdNm | String | O | 상품이름 |
|  | ns2:prdNo | String | O | 상품번호 |
|  | ns2:sellerPrdCd | String | O | 판매자상품코드 |
|  | productComponents |  | O | productComponents |
|  | productComponent |  | O | productComponent |
|  | addCompPrc | String | O | 추가 구성가격 |
|  | addPrdGrpNm | String | O | 추가상품명 |
|  | addPrdWght | String | O | 추가 구성 무게 |
|  | addUseYn | String | O | 상태 |
|  | compPrdNm | String | O | 추가상품값 |
|  | compPrdQty | String | O | 판매수량 |
|  | sellerAddPrdCd | String | O | 판매자추가상품번호 |

### [ST-01-07] 상품재고수량변경처리
- **전체순번**: `007` / **경로**: `공통 API > 상품 > 재고처리 > 상품재고수량변경처리`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodservices/stockqty/[prdStckNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=40&apiSeq=1625`

#### Seller - 상품 - 상품 재고수량 변경처리

11번가에 등록된 상품의 재고수량을 수정합니다. 재고번호는 상품 재고정보 조회를 하시면 재고번호를 확인하실수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/stockqty/[prdStckNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdStckNo | String | O | 재고번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductStock |  | O | ProductStock |  |
|  | prdNo | String | O | 상품번호 |
|  | prdStckNo | String | O | 재고번호 |
|  | stckQty | String | O | 재고수량 |
|  | optWght | String | O | 상품무게 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품재고번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 400 : 잘못된 요청입니다. → 404 : 해당 상품/재고 번호 없음. → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>434450294</productNo>
  <message>옵션재고 번호 434450294(상품번호:47965658)의 수량이 업데이트 되었습니다. 변경된 수량 : 99</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품재고번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비지니스 성공 |

---
## [상품Q&A] (categoryNo=41)

### [ST-01-08] 상품QnA목록조회
- **전체순번**: `008` / **경로**: `공통 API > 상품 > 상품Q&A > 상품QnA목록조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodqnaservices/prodqnalist/[startTime]/[endTime]/[answerStatus]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=41`

#### Seller - 상품 - 상품 QnA 목록 조회

구매자가 문의한 상품 QnA 목록을 조회 합니다. 조회 기간은 최대 7일(1주일)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodqnaservices/prodqnalist/[startTime]/[endTime]/[answerStatus]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD 날짜포맷 : 년(4) 월(2) 일(2) |
| endTime | String | O | 검색종료일 YYYYMMDD 날짜포맷 : 년(4) 월(2) 일(2) |
| answerStatus | Enum | O | 처리여부 → 00 : 전체조회 → 01 : 답변완료조회 → 02 : 미답변조회 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:productQnas |  | O | ns2:productQnas |  |
|  | ns2:result_code | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:productQnas>
  <ns2:productQna>
    <answerCont>아주 맛있는 11번가표 꿀사과입니다.</answerCont>
    <answerDt>2010/01/19</answerDt>
    <answerYn>Y</answerYn>
    <brdInfoClfNo>48073872</brdInfoClfNo>
    <brdInfoCont>사과 맛있나요?</brdInfoCont>
    <brdInfoNo>4881274</brdInfoNo>
    <brdInfoSbjct>질문이요</brdInfoSbjct>
    <buyYn>Y</buyYn>
    <createDt>2010-01-19 12:47:02.0</createDt>
    <dispYn>Y</dispYn>
    <memID>ssssssss</memID>
    <memNM>김김김</memNM>
    <prdNm>사과</prdNm>
    <qnaDtlsCd>01</qnaDtlsCd>
    <qnaDtlsCdNm>상품</qnaDtlsCdNm>
    <ordNoDe>201510309348419</ordNoDe>
    <ordStlEndDt>2015-10-30 18:26:44</ordStlEndDt>
  </ns2:productQna>
</ns2:productQnas>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:productQnas |  | O | ns2:productQnas |  |
|  | ns2:productQna |  | O | ns2:productQna |
|  | answerCont | String | O | 답변내용 |
|  | answerDt | String | O | 처리일자 답변을 update 한 날짜입니다. |
|  | answerYn | Enum | O | 처리상태 → Y : 답변을 완료한 상태입니다 → N : 미답변 상태입니다. |
|  | brdInfoClfNo | String | O | 상품번호 |
|  | brdInfoCont | String | O | 질문내용 |
|  | brdInfoNo | String | O | QnA 글번호 답변을 update 하실 경우 필요합니다. |
|  | brdInfoSbjct | String | O | 제목 |
|  | buyYn | Enum | O | 구매여부 → Y : 질문자가 상품을 구매한 상태 → N : 구매자가 상품을 구매안한 상태 |
|  | createDt | String | O | 문의일자 |
|  | dispYn | Enum | O | 전시상태 → Y : 전시 → N : 전시안함 |
|  | memID | String | O | 고객ID |
|  | memNM | String | O | 고객이름 |
|  | prdNm | String | O | 상품명 |
|  | qnaDtlsCd | Enum | O | 문의유형코드 → 01 : 상품 → 02 : 배송 → 03 : 반품/환불/취소 → 04 : 교환/변경 → 05 : 기타 |
|  | qnaDtlsCdNm | String | O | 문의유형 |
|  | ordNoDe | String | O | 주문번호 구매여부가 'Y'인 경우 노출 |
|  | ordStlEndDt | String | O | 결제일시 구매여부가 'Y'인 경우 노출 |

### [ST-01-09] 상품QnA답변처리
- **전체순번**: `009` / **경로**: `공통 API > 상품 > 상품Q&A > 상품QnA답변처리`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodqnaservices/prodqnaanswer/[brdInfoNo]/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=41&apiSeq=1885`

#### Seller - 상품 - 상품 QnA 답변 처리

구매자가 문의한 상품 QnA의 답변을 update 합니다. 답변처리가 완료 되면 문의자에게 E-Mail이 자동 발송됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodqnaservices/prodqnaanswer/[brdInfoNo]/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| brdInfoNo | String | O | Qna글번호 상품 Qna 목록 조회로 확인하실 수 있습니다. |
| prdNo | String | O | 상품번호 상품 Qna 목록 조회로 확인하실 수 있습니다. |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductQna |  | O | ProductQna |  |
|  | answerCont | String | O | 답변내용 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | brdInfoNo | String | O | 상품 QnA 글 번호 |
|  | productNo | String | O | 상품 QnA 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <brdInfoNo>4917792</brdInfoNo>
  <productNo>123456</productNo>
  <message>상품 Qna 글 번호 : 4917792의 성공적으로 수정되었습니다. 업데이트 된 내용 :아주 맛있는 11번가표 꿀사과입니다.</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | brdInfoNo | String | O | 답변처리를 한 상품 QnA 원본 글번호 |
|  | productNo | String | O | 답변처리를 한 상품 QnA 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비지니스 성공 |

---
## [판매중지] (categoryNo=42)

### [ST-01-10] 판매중지처리
- **전체순번**: `010` / **경로**: `공통 API > 상품 > 판매중지 > 판매중지처리`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodstatservice/stat/stopdisplay/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=42`

#### Seller - 상품 - 상품 전시중지 처리

11번가에서 판매 중인 상품의 전시를 일시적으로 중지합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodstatservice/stat/stopdisplay/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 결과 내용 |
|  | resultCode | Enum | O | 결과코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>판매상태가 수정되었습니다. [STAT : 105]</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | Enum | O | 결과 내용 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 107 : 판매강제종료 → 108 : 판매금지 → 109 : 승인거부 → 110 : 승인완료 → 201 : 승인전 → 202 : 진행예정 → 203 : 진행중 → 204 : 경매낙차종료 → 205 : 경매유찰종료 → 206 : 경매중지 → 207 : 경매강제종료 → 208 : 승인거부 → 209 : 승인완료 |
|  | resultCode | Enum | O | 결과코드 → 200 : 성공 |

### [ST-01-11] 판매중지해제처리
- **전체순번**: `011` / **경로**: `공통 API > 상품 > 판매중지 > 판매중지해제처리`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodstatservice/stat/restartdisplay/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=42&apiSeq=1632`

#### Seller - 상품 - 상품 전시중지해제 처리

전시가 중지된 상품을 다시 전시합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodstatservice/stat/restartdisplay/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 결과 내용 |
|  | resultCode | Enum | O | 결과코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>판매상태가 수정되었습니다. [STAT : 103]</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | Enum | O | 결과 내용 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 107 : 판매강제종료 → 108 : 판매금지 |
|  | resultCode | Enum | O | 결과코드 → 200 : 성공 |

---
## [배송] (categoryNo=43)

### [ST-01-12] 출고지주소조회
- **전체순번**: `012` / **경로**: `공통 API > 상품 > 배송 > 출고지주소조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/areaservice/outboundarea`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43`

#### Seller - 상품 - 출고지 주소 조회

출고지 주소 목록 조회 및 주소지 순번을 조회 합니다. 11번가 Seller Office 에서 수정 및 등록이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/outboundarea

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addr>서울 중구 을지로1가 111</addr>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <gnrlTlphnNo>02-1111-2222</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>본사</rcvrNm>
    <memNo>10000000</memNo>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addr | String | O | 주소 |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지,반품/교환지를 정하실수 있습니다. |
|  | gnrlTlphnNo | String | O | 연락처1 |
|  | prtblTlphnNo | String | O | 연락처2 |
|  | rcvrNm | String | O | 이름 |
|  | memNo | String | O | 회원번호 해외 통합 배송일경우는 통합셀러 회원번호를 필수로 넣어주셔야 합니다. |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-13] 반품교환지주소조회
- **전체순번**: `013` / **경로**: `공통 API > 상품 > 배송 > 반품교환지주소조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/areaservice/inboundarea`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1015`

#### Seller - 상품 - 반품/교환지 주소 조회

반품/교환지 주소 목록 조회 및 주소 순번을 조회 합니다. 11번가 Seller Office 에서 수정 및 등록이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/inboundarea

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addr>서울 중구 을지로1가 111</addr>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <gnrlTlphnNo>02-1111-2222</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>본사</rcvrNm>
    <memNo>10000000</memNo>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addr | String | O | 주소 |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지,반품/교환지를 정하실수 있습니다. |
|  | gnrlTlphnNo | String | O | 연락처1 |
|  | prtblTlphnNo | String | O | 연락처2 |
|  | rcvrNm | String | O | 이름 |
|  | memNo | String | O | 회원번호 해외 통합 배송일경우는 통합셀러 회원번호를 필수로 넣어주셔야 합니다. |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-14] 출고지조건부배송비 입력/수정
- **전체순번**: `014` / **경로**: `공통 API > 상품 > 배송 > 출고지조건부배송비 입력/수정`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/addOutAddrBasiDlvCst`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1078`

#### Seller - 상품 - 출고지 배송비 정책 등록/수정

출고지 배송비 정책을 등록 및 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능하며, 우편번호 순번 리스트는 다음 링크에서 다운로드 받으실 수 있습니다. http://openapi.11st.co.kr/download/%EC%9A%B0%ED%8E%B8%EB%B2%88%ED%98%B8.xls

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/addOutAddrBasiDlvCst

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | memNo | String | O | 회원번호 해외 통합 배송일경우는 통합셀러 회원번호를 필수로 넣어주셔야 합니다. |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지,반품/교환지를 정하실수 있습니다. |
|  | addrBasiDlvCst |  | O | addrBasiDlvCst 2개이상 필수등록 |
|  | dlvCst | String | O | 배송비 |
|  | ordBgnAmt | String | O | 주문시작금액 이상금액 |
|  | ordEndAmt | String | O | 주문종료금액 미만금액 |
|  | mbAddrLocation | Enum | O | 국내외 구분 코드 → 01 : 국내 → 02 : 해외 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:addrBasiDlvCsts>
    <dlvCst>2000</dlvCst>
    <ordBgnAmt>0</ordBgnAmt>
    <ordEndAmt>10000</ordEndAmt>
  </ns2:addrBasiDlvCsts>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:addrBasiDlvCsts |  | O | ns2:addrBasiDlvCsts |
|  | dlvCst | String | O |  |
|  | ordBgnAmt | String | O |  |
|  | ordEndAmt | String | O |  |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-15] 출고지조회
- **전체순번**: `015` / **경로**: `공통 API > 상품 > 배송 > 출고지조회`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/getOutAddressInfo/[addrSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1691`

#### Seller - 상품 - 출고지 조회

출고지를 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/getOutAddressInfo/[addrSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소지 시퀀스 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <baseAddrYN>N</baseAddrYN>
    <dtlsAddr>111</dtlsAddr>
    <gnrlTlphnNo>020-7894-1234</gnrlTlphnNo>
    <mailNO>626812</mailNO>
    <mailNOSeq>011</mailNOSeq>
    <buildMngNO>1174010200101530007017336</buildMngNO>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>본사</rcvrNm>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지,반품/교환지를 정하실수 있습니다. |
|  | baseAddrYN | String | O | 기본 주소 여부 API로 유입되는 부분은 모두 N으로 처리함 |
|  | dtlsAddr | String | O | 상세주소 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | mailNO | String | O | 우편번호 |
|  | mailNOSeq | String | O | 우편번호 순번 우편번호가 5자리인경우 빈값 |
|  | buildMngNO | String | O | 건물관리번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | rcvrNm | String | O | 이름 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-16] 반품/교환지조회
- **전체순번**: `016` / **경로**: `공통 API > 상품 > 배송 > 반품/교환지조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/areaservice/getRtnAddressInfo/[addrSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1692`

#### Seller - 상품 - 반품/교환지 조회

반품/교환지를 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/getRtnAddressInfo/[addrSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소 순번 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <baseAddrYN>N</baseAddrYN>
    <dtlsAddr>111</dtlsAddr>
    <gnrlTlphnNo>020-7894-1234</gnrlTlphnNo>
    <mailNO>626812</mailNO>
    <mailNOSeq>011</mailNOSeq>
    <buildMngNO>1174010200101530007017336</buildMngNO>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>본사</rcvrNm>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지,반품/교환지를 정하실수 있습니다. |
|  | baseAddrYN | String | O | 기본 주소 여부 API로 유입되는 부분은 모두 N으로 처리함 |
|  | dtlsAddr | String | O | 상세주소 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | mailNO | String | O | 우편번호 |
|  | mailNOSeq | String | O | 우편번호 순번 우편번호가 5자리인경우 빈값 |
|  | buildMngNO | String | O | 건물관리번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | rcvrNm | String | O | 이름 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-17] 출고지조건부배송비정책조회.
- **전체순번**: `017` / **경로**: `공통 API > 상품 > 배송 > 출고지조건부배송비정책조회.`
- **호출**: `GET` `http://api.11st.co.kr/rest/areaservice/getOutAddrBasiDlvCst/[addrSeq]/[mbAddrLocation]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1694`

#### Seller - 상품 - 출고지 배송비 정책 조회

출고지 배송비 정책 조회 합니다. 11번가 Seller Office 에서 수정 및 등록이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/getOutAddrBasiDlvCst/[addrSeq]/[mbAddrLocation]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소지 시퀀스 |
| mbAddrLocation | Enum | O | 국내외 구분 코드 → 01 : 국내 → 02 : 해외 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:addrBasiDlvCsts>
    <dlvCst>2000</dlvCst>
    <ordBgnAmt>0</ordBgnAmt>
    <ordEndAmt>10000</ordEndAmt>
  </ns2:addrBasiDlvCsts>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:addrBasiDlvCsts |  | O | ns2:addrBasiDlvCsts |
|  | dlvCst | String | O |  |
|  | ordBgnAmt | String | O |  |
|  | ordEndAmt | String | O |  |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-18] 출고지 등록(신규)
- **전체순번**: `018` / **경로**: `공통 API > 상품 > 배송 > 출고지 등록(신규)`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/v2/registerOutAddress`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6701`

#### Seller - 상품 - 출고지 등록

출고지를 등록 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/v2/registerOutAddress

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 입력형식 예시) 02-000-0000 |
|  | prtblTlphnNo | String | O | 휴대전화번호 입력형식 예시) [MASKED_PHONE] |
|  | buildMngNO | String | X | 건물관리번호 건물관리번호 또는 관련 지번 순번 둘중에 하나는 필수 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 입력시 건물관리번호 빈값 |
|  | dtlsAddr | String | O | 상세주소 최대 한글 100자 영/숫자 200자 |
|  | addrClfCd | String | X | 주소 구분 기본값은 도로명. 도로명인 경우 01, 지번인 경우 02 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <rcvrNm>홍길동</rcvrNm>
    <gnrlTlphnNo>02-0000-0000</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <lnmAddrSeq>1776801</lnmAddrSeq>
    <dtlsAddr>101호</dtlsAddr>
    <addrClfCd>01</addrClfCd>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지, 반품/교환지를 정하실 수 있습니다. |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | buildMngNO | String | X | 건물관리번호 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 |
|  | dtlsAddr | String | O | 상세주소 |
|  | addrClfCd | String | O | 주소 구분 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소 순번을 가져온다. |

### [ST-01-19] 반품/교환지 등록(신규)
- **전체순번**: `019` / **경로**: `공통 API > 상품 > 배송 > 반품/교환지 등록(신규)`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/v2/registerRtnAddress`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6702`

#### Seller - 상품 - 반품/교환지 등록

반품/교환지를 등록 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/v2/registerRtnAddress

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 입력형식 예시) 02-000-0000 |
|  | prtblTlphnNo | String | O | 휴대전화번호 입력형식 예시) [MASKED_PHONE] |
|  | buildMngNO | String | X | 건물관리번호 건물관리번호 또는 관련 지번 순번 둘중에 하나는 필수 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 입력시 건물관리번호 빈값 |
|  | dtlsAddr | String | O | 상세주소 최대 한글 100자 영/숫자 200자 |
|  | addrClfCd | String | X | 주소 구분 기본값은 도로명. 도로명인 경우 01, 지번인 경우 02 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <rcvrNm>홍길동</rcvrNm>
    <gnrlTlphnNo>02-0000-0000</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <lnmAddrSeq>1776801</lnmAddrSeq>
    <dtlsAddr>101호</dtlsAddr>
    <addrClfCd>01</addrClfCd>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지, 반품/교환지를 정하실 수 있습니다. |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | buildMngNO | String | X | 건물관리번호 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 |
|  | dtlsAddr | String | O | 상세주소 |
|  | addrClfCd | String | O | 주소 구분 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소 순번을 가져온다. |

### [ST-01-20] 출고지 수정(신규)
- **전체순번**: `020` / **경로**: `공통 API > 상품 > 배송 > 출고지 수정(신규)`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/v2/updateOutAddress`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6703`

#### Seller - 상품 - 출고지 수정

출고지를 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/v2/updateOutAddress

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지, 반품/교환지를 정하실 수 있습니다. |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 입력형식 예시) 02-000-0000 |
|  | prtblTlphnNo | String | O | 휴대전화번호 입력형식 예시) [MASKED_PHONE] |
|  | buildMngNO | String | X | 건물관리번호 건물관리번호 또는 관련 지번 순번 둘중에 하나는 필수 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 입력시 건물관리번호 빈값 |
|  | dtlsAddr | String | O | 상세주소 최대 한글 100자 영/숫자 200자 |
|  | addrClfCd | String | X | 주소 구분 기본값은 도로명. 도로명인 경우 01, 지번인 경우 02 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:intOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <rcvrNm>홍길동</rcvrNm>
    <gnrlTlphnNo>02-000-0000</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <lnmAddrSeq>1776801</lnmAddrSeq>
    <dtlsAddr>101호</dtlsAddr>
    <addrClfCd>01</addrClfCd>
  </ns2:intOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:intOutAddresss |  |
|  | ns2:intOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지, 반품/교환지를 정하실 수 있습니다. |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | buildMngNO | String | X | 건물관리번호 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 |
|  | dtlsAddr | String | O | 상세주소 |
|  | addrClfCd | String | O | 주소 구분 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소 순번을 가져온다. |

### [ST-01-21] 반품/교환지 수정(신규)
- **전체순번**: `021` / **경로**: `공통 API > 상품 > 배송 > 반품/교환지 수정(신규)`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/v2/updateRtnAddress`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6704`

#### Seller - 상품 - 반품/교환지 수정

반품/교환지를 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/v2/updateRtnAddress

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지, 반품/교환지를 정하실 수 있습니다. |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 입력형식 예시) 02-000-0000 |
|  | prtblTlphnNo | String | O | 휴대전화번호 입력형식 예시) [MASKED_PHONE] |
|  | buildMngNO | String | X | 건물관리번호 건물관리번호 또는 관련 지번 순번 둘중에 하나는 필수 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 입력시 건물관리번호 빈값 |
|  | dtlsAddr | String | O | 상세주소 최대 한글 100자 영/숫자 200자 |
|  | addrClfCd | String | X | 주소 구분 기본값은 도로명. 도로명인 경우 01, 지번인 경우 02 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:intOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <rcvrNm>홍길동</rcvrNm>
    <gnrlTlphnNo>02-000-0000</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <lnmAddrSeq>1776801</lnmAddrSeq>
    <dtlsAddr>101호</dtlsAddr>
    <addrClfCd>01</addrClfCd>
  </ns2:intOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:intOutAddresss |  |
|  | ns2:intOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 출고지, 반품/교환지를 정하실 수 있습니다. |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | buildMngNO | String | X | 건물관리번호 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 |
|  | dtlsAddr | String | O | 상세주소 |
|  | addrClfCd | String | O | 주소 구분 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소 순번을 가져온다. |

### [ST-01-22] 발송마감 템플릿 조회
- **전체순번**: `022` / **경로**: `공통 API > 상품 > 배송 > 발송마감 템플릿 조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodservices/sendCloseList`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6735`

#### 발송마감 템플릿 조회

등록한 발송마감 템플릿번호와 상세내용을 모두 조회할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/sendCloseList

#### 연관 Parameter 설명 (Parameter Relation)

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 이름 / (Name) | 설명 / (Description) |
| --- | --- | --- |

,

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<productInformationTemplateList>
  <templateBOList>
    <memNo>10000276</memNo>
    <prdInfoTmpltNm>오전 9시까지, 토요일 오전 9시까지 주문완료 건 당일 발송처리</prdInfoTmpltNm>
    <prdInfoTmpltClfCd>07</prdInfoTmpltClfCd>
    <prdInfoTmpltNo>344836</prdInfoTmpltNo>
    <repCloseTimeYn>Y</repCloseTimeYn>
    <satPayCmplHm>0900</satPayCmplHm>
    <satSendYn>Y</satSendYn>
    <sendClfCd>02</sendClfCd>
    <sendCmplTerm>0</sendCmplTerm>
    <wkdayPayCmplHm>0900</wkdayPayCmplHm>
    <result_message>성공</result_message>
  </templateBOList>
</productInformationTemplateList>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| productInformationTemplateList |  | O |  |  |
|  | templateBOList |  | O |  |
|  | memNo | String | O | 회원번호 |
|  | prdInfoTmpltNm | String | O | 템플릿명 |
|  | prdInfoTmpltClfCd | String | O | 템플릿 구분코드 |
|  | prdInfoTmpltNo | String | O | 템플릿번호 |
|  | repCloseTimeYn | String | O | 대표마감시간 설정 유무 |
|  | satPayCmplHm | String | O | 토요일 발송마감 시간 |
|  | satSendYn | String | O | 토요일 발송 유무 |
|  | sendClfCd | String | O | 발송방법(01:일반발송, 02:오늘발송, 03:재고확인 후 순차발송(소량재고/주문제작)) |
|  | sendCmplTerm | String | O | 일반발송(1 ~ 2), 재고확인 후 순차발송 (3 ~ 7) * 해외직구 상품은 최대 14일까지 조회가능 |
|  | wkdayPayCmplHm | String | O | 발송마감 시간 |
|  | result_message | String | O | 결과 |

### [ST-01-23] 발송마감 템플릿 등록
- **전체순번**: `023` / **경로**: `공통 API > 상품 > 배송 > 발송마감 템플릿 등록`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/sendCloseTemplate`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6736`

#### 발송마감 템플릿 등록

발송마감 템플릿을 등록할 수 있습니다.

1. 일반발송 or 오늘발송 or 재고확인후 순차발송 중 택 1하여 코드로 입력
2. 평일 - 시간입력 (오늘발송에만 해당), 소요일자 입력 (일반발송, 재고확인후 순차발송에만 해당)
3. 토요일 - 발송여부 (Y/N) 및 시간입력(오늘발송에만 해당)

- 해외직구 상품은 재고확인 후 순차발송 3~14까지 입력가능 (일반상품은 1~7만 가능)
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/sendCloseTemplate

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| SendCloseTmplt |  | O |  |  |
|  | sendClfCd | String | O | 발송방법(01:일반발송, 02:오늘발송, 03:재고확인 후 순차발송(소량재고/주문제작)) |
|  | satSendYn | String | O | 토요일 발송여부(Y,N) |
|  | sendCmplTerm | Enum | O | 일반발송 (1 ~ 2), 재고확인 후 순차발송 (3 ~ 7) * 해외직구 상품은 최대 14일까지 설정할 수있음 → 1 : 1 → 2 : 2 → 3 : 3 → 4 : 4 → 5 : 5 → 6 : 6 → 7 : 7 → 8 : 8 → 9 : 9 → 10 : 10 → 11 : 11 → 12 : 12 → 13 : 13 → 14 : 14 |
|  | wkdayPayCmplHm | Enum | O | 오늘발송인경우 당일 주문마감시간 입력필요(ex:0900,2000) → 0900 : 0900 → 1000 : 1000 → 1100 : 1100 → 1200 : 1200 → 1300 : 1300 → 1400 : 1400 → 1500 : 1500 → 1600 : 1600 → 1700 : 1700 → 1800 : 1800 → 1900 : 1900 → 2000 : 2000 |
|  | satPayCmplHm | Enum | O | 토요일 주문마감시간 입력필요(ex:0900,2000) → 0900 : 0900 → 1000 : 1000 → 1100 : 1100 → 1200 : 1200 → 1300 : 1300 → 1400 : 1400 → 1500 : 1500 → 1600 : 1600 → 1700 : 1700 → 1800 : 1800 → 1900 : 1900 → 2000 : 2000 |
|  | repCloseTimeYn | String | O | 대표 마감시간으로 설정(Y,N) |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>발송마감 템플릿 등록 성공</message>
  <prdInfoTmpltNo>344842</prdInfoTmpltNo>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | prdInfoTmpltNo | Integer | O |  |
|  | resultCode | String | O |  |

### [ST-01-24] 발송마감 템플릿 수정
- **전체순번**: `024` / **경로**: `공통 API > 상품 > 배송 > 발송마감 템플릿 수정`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodservices/sendCloseTemplate/344801`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6737`

#### 발송마감 템플릿 수정

발송마감 템플릿 번호별 상세 내용을 수정할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/sendCloseTemplate/344801

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| SendCloseTmplt |  | O |  |  |
|  | sendClfCd | String | O | 발송방법(01:일반발송, 02:오늘발송, 03:재고확인 후 순차발송(소량재고/주문제작)) |
|  | satSendYn | String | O | 토요일 발송여부(Y,N) |
|  | sendCmplTerm | Enum | O | 일반발송(1 ~ 2), 재고확인 후 순차발송 (3 ~ 7) * 해외직구상품은 최대 14일까지 선택가능 → 1 : 1 → 2 : 2 → 3 : 3 → 4 : 4 → 5 : 5 → 6 : 6 → 7 : 7 → 8 : 8 → 9 : 9 → 10 : 10 → 11 : 11 → 12 : 12 → 13 : 13 → 14 : 14 |
|  | wkdayPayCmplHm | Enum | O | 오늘발송 선택시 주문마감시간 시간 필수입력(ex:0900,2000) → 0900 : 0900 → 1000 : 1000 → 1100 : 1100 → 1200 : 1200 → 1300 : 1300 → 1400 : 1400 → 1500 : 1500 → 1600 : 1600 → 1700 : 1700 → 1800 : 1800 → 1900 : 1900 → 2000 : 2000 |
|  | satPayCmplHm | Enum | O | 토요일 주문마감시간(ex:0900,2000) → 0900 : 0900 → 1000 : 1000 → 1100 : 1100 → 1200 : 1200 → 1300 : 1300 → 1400 : 1400 → 1500 : 1500 → 1600 : 1600 → 1700 : 1700 → 1800 : 1800 → 1900 : 1900 → 2000 : 2000 |
|  | repCloseTimeYn | String | O | 대표 마감시간으로 설정(Y,N) |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>발송마감 템플릿 등록 성공</message>
  <prdInfoTmpltNo>344842</prdInfoTmpltNo>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | prdInfoTmpltNo | String | O |  |
|  | resultCode | String | O |  |

### [ST-01-25] 배송지연 공지 등록
- **전체순번**: `025` / **경로**: `공통 API > 상품 > 배송 > 배송지연 공지 등록`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/deliveryDelay`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6757`

#### 배송지연 공지등록

배송지연 공지등록을 통해 사전에 구매하는 고객에게 배송안내를 할수 있습니다. 배송지연 공지 시, 상품상세 아래 배송정보 영역문구에 등록한 지연사유와 발송일이 안내됩니다. 내일 결제 건부터 공지등록이 가능하며, 선택된 결제기간동안 자동 노출되고 기간이 지나면 공지는 자동으로 내려갑니다. 선택한 발송일까지 발송처리 해주시길 바라며, 미처리시 페널티가 부과될 수 있습니다. 결제기간 이전 주문건들은 반드시 사전에 등록한 발송일을 준수해주시기 바라며, 불가피하게 늦어질경우 고객에게 ‘발송지연안내’를 해주시길 바랍니다. 공지문구를 ‘판매자 휴가’로 등록할 경우는 Q&A상단에 답변이 늦어진다는 안내문구가 자동노출 됩니다,

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/deliveryDelay

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| DeliveryDelay |  | O |  |  |
|  | delayForAllProducts | Enum | O | "배송 지연 공지 대상 → N : 일반상품 (상품단위로 등록할시) → Y : 셀러의 판매중인 모든상품 |
|  | statement | Enum | O | "배송 지연 공지 사유 → 01 : "주문 폭주로 배송이 지연될 예정입니다" → 02 : "판매자 사정으로 배송이 지연될 예정입니다." → 03 : "입고지연으로 배송이 지연될 예정입니다." → 04 : "주문제작 지연으로 배송이 지연될 예정입니다." → 05 : "택배사 파업으로 배송이 지연될 예정입니다." → 06 : "물류창고 이전으로 배송이 지연될 예정입니다." → 07 : "판매자 휴가로 인해 배송이 지연될 예정입니다." |
|  | dlvDelayPayBgnDt | String | O | 결제 시작일(yyyy/MM/dd로 입력. 배송 지연 공지가 시작되는 날짜, 내일부터 등록 가능) |
|  | dlvDelayPayEndDt | String | O | 결제 마감일(yyyy/MM/dd로 입력. 배송 지연 공지가 마감되는 날짜) |
|  | dlvBgnDt | String | O | 배송 시작일(yyyy/MM/dd로 입력. 결제 마감일 다음날부터 등록 가능) |
|  | DelayObject |  | X | delayForAllProducts가 N일 경우 필수 |
|  | number | String | O | 배송지연 대상 상품 번호 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>등록성공</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | resultCode | String | O |  |

### [ST-01-26] 배송지연 공지 해제
- **전체순번**: `026` / **경로**: `공통 API > 상품 > 배송 > 배송지연 공지 해제`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/deliveryDelay`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6758`

#### 배송지연 공지해제

배송지연 공지등록된 상품들을 해제처리 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/deliveryDelay

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| DeliveryDelay |  | O |  |  |
|  | delayForAllProducts | Enum | O | "배송 지연 공지 대상 → N : 일반상품 (상품단위 해제시) → Y : 셀러의 판매중인 모든상품 |
|  | DelayObject |  | X | delayForAllProducts가 N일 경우 필수 |
|  | number | String | O | 배송지연 대상 상품 번호 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>해제성공</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | resultCode | String | O |  |

### [ST-01-27] 방문수령지조회
- **전체순번**: `027` / **경로**: `공통 API > 상품 > 배송 > 방문수령지조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/areaservice/visit/getVisitAddress/{addrSeq}`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6759`

#### Seller - 상품 - 방문수령지 조회

방문수령지를 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/visit/getVisitAddress/{addrSeq}

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소 순번 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <baseAddrYN>N</baseAddrYN>
    <dtlsAddr>111</dtlsAddr>
    <gnrlTlphnNo>020-7894-1234</gnrlTlphnNo>
    <mailNO>626812</mailNO>
    <mailNOSeq>011</mailNOSeq>
    <buildMngNO>1174010200101530007017336</buildMngNO>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>본사</rcvrNm>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 방문수령지를 정하실수 있습니다. |
|  | baseAddrYN | String | O | 기본 주소 여부 API로 유입되는 부분은 모두 N으로 처리함 |
|  | dtlsAddr | String | O | 상세주소 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | mailNO | String | O | 우편번호 |
|  | mailNOSeq | String | O | 우편번호 순번 우편번호가 5자리인경우 빈값 |
|  | buildMngNO | String | O | 건물관리번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | rcvrNm | String | O | 이름 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

### [ST-01-28] 방문수령지등록
- **전체순번**: `028` / **경로**: `공통 API > 상품 > 배송 > 방문수령지등록`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/visit/registerVisitAddress`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6760`

#### Seller - 상품 - 방문수령지 등록

방문수령지를 등록 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/visit/registerVisitAddress

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 입력형식 예시) 02-000-0000 |
|  | prtblTlphnNo | String | O | 휴대전화번호 입력형식 예시) [MASKED_PHONE] |
|  | buildMngNO | String | X | 건물관리번호 건물관리번호 또는 관련 지번 순번 둘중에 하나는 필수 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 입력시 건물관리번호 빈값 |
|  | dtlsAddr | String | O | 상세주소 최대 한글 100자 영/숫자 200자 |
|  | addrClfCd | String | X | 주소 구분 기본값은 도로명. 도로명인 경우 01, 지번인 경우 02 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <rcvrNm>홍길동</rcvrNm>
    <gnrlTlphnNo>02-0000-0000</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <lnmAddrSeq>1776801</lnmAddrSeq>
    <dtlsAddr>101호</dtlsAddr>
    <addrClfCd>01</addrClfCd>
  </ns2:inOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 방문수령지를 정하실 수 있습니다. |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | buildMngNO | String | X | 건물관리번호 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 |
|  | dtlsAddr | String | O | 상세주소 |
|  | addrClfCd | String | O | 주소 구분 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소 순번을 가져온다. |

### [ST-01-29] 방문수령지수정
- **전체순번**: `029` / **경로**: `공통 API > 상품 > 배송 > 방문수령지수정`
- **호출**: `POST` `http://api.11st.co.kr/rest/areaservice/visit/updateVisitAddress`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6761`

#### Seller - 상품 - 방문수령지 수정

방문수령지를 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/areaservice/visit/updateVisitAddress

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O | InOutAddress |  |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 방문수령지를 정하실 수 있습니다. |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 입력형식 예시) 02-000-0000 |
|  | prtblTlphnNo | String | O | 휴대전화번호 력형식 예시) [MASKED_PHONE] |
|  | buildMngNO | String | X | 건물관리번호 건물관리번호 또는 관련 지번 순번 둘중에 하나는 필수 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 입력시 건물관리번호 빈값 |
|  | dtlsAddr | String | O | 상세주소 최대 한글 100자 영/숫자 200자 |
|  | addrClfCd | String | O | 주소 구분 기본값은 도로명. 도로명인 경우 01, 지번인 경우 02 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:intOutAddress>
    <addrNm>본사</addrNm>
    <addrSeq>14</addrSeq>
    <rcvrNm>홍길동</rcvrNm>
    <gnrlTlphnNo>02-000-0000</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <lnmAddrSeq>1776801</lnmAddrSeq>
    <dtlsAddr>101호</dtlsAddr>
    <addrClfCd>01</addrClfCd>
  </ns2:intOutAddress>
  <ns2:result_message>SUCCESS</ns2:result_message>
</ns2:inOutAddresss>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:intOutAddresss |  |
|  | ns2:intOutAddress |  | O | ns2:inOutAddress |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소 순번 상품등록시 주소 순번으로 방문수령지를 정하실 수 있습니다. |
|  | rcvrNm | String | O | 이름 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대전화번호 |
|  | buildMngNO | String | X | 건물관리번호 |
|  | lnmAddrSeq | String | X | 관련 지번 순번 |
|  | dtlsAddr | String | O | 상세주소 |
|  | addrClfCd | String | O | 주소 구분 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소 순번을 가져온다. |

---
## [우편번호] (categoryNo=44)

### [ST-01-30] 도로명주소 추천검색
- **전체순번**: `030` / **경로**: `공통 API > 상품 > 우편번호 > 도로명주소 추천검색`
- **호출**: `POST` `http://api.11st.co.kr/rest/commonservices/roadAddrSuggest`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=44`

#### Seller - 상품 - 도로명주소 추천 검색

지번 주소로 11번가 도로명 추천 서비스용 API 입니다. 검색어는 2글자 이상 입력하셔야 하며, 한글 검색은 UTF-8로 인코딩해야 합니다.

검색어 예) 895-6

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/commonservices/roadAddrSuggest

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| RoadAddrSearchRequest |  | O | RoadAddrSearchRequest |  |
|  | searchRoadAddrKwd | String | O | 검색어 |
|  | sido | String | O | 시도명 |
|  | sigungu | String | O | 시군구명 |
|  | ueupmyon | String | O | 읍면동 |
|  | fetchSize | String | O | 페이지 번호컨텐츠수 |
|  | pageNum | String | O | 페이지 번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultMessage |  | O | ResultMessage |  |
|  | result_code | Enum | O | 결과코드 → E011 : 검색키워드 없음 → E012 : 잘못된 파라미터 값 → E013 : 검색키워드 길이 체크(4byte 이상 입력해야 함) → E014 : 파라미터가 NULL인 경우 → E099 : 기타 내부시스템 오류(재송신 필요) |
|  | result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<RoadAddrList>
  <roadAddrInfo>
    <buildMngNo>1168010100108380001026116</buildMngNo>
    <mailAddr>서울특별시 강남구 역삼1동 푸르덴셜타워</mailAddr>
    <mailNo>135982</mailNo>
    <mailNoSeq>003</mailNoSeq>
    <areaNo>12345</areaNo>
    <roadAddr>강남대로 298 (역삼동,푸르덴셜타워)</roadAddr>
    <roadNm>강남대로</roadNm>
    <sidoNm>서울특별시</sidoNm>
    <sigunguNm>강남구</sigunguNm>
    <ueupmyonNm/>
  </roadAddrInfo>
</RoadAddrList>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| RoadAddrList |  | O | RoadAddrList |  |
|  | roadAddrInfo |  | O | roadAddrInfo |
|  | buildMngNo | String | O | 건물관리번호 |
|  | mailAddr | String | O | 우편번호 주소 |
|  | mailNo | String | O | 우편번호 |
|  | mailNoSeq | String | O | 시퀀스 |
|  | areaNo | String | O | 지역번호 |
|  | roadAddr | String | O | 도로명 주소 |
|  | roadNm | String | O | 도로명 |
|  | sidoNm | String | O | 시도명 |
|  | sigunguNm | String | O | 시군구명 |
|  | ueupmyonNm | String | O | 읍면동명 |

### [ST-01-31] 주소 검색(신규)
- **전체순번**: `031` / **경로**: `공통 API > 상품 > 우편번호 > 주소 검색(신규)`
- **호출**: `POST` `http://api.11st.co.kr/rest/commonservices/v2/searchAddr`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=44&apiSeq=6700&apiSpecType=1`

#### Seller - 상품 - 주소 검색

11번가 주소 조회 서비스용 API 입니다. 검색어는 2글자 이상 입력하셔야 하며, 한글 검색은 UTF-8로 인코딩해야 합니다.

검색어 예)가로수길, 죽전로

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/commonservices/v2/searchAddr

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| RoadAddrSearchRequest |  | O | RoadAddrSearchRequest |  |
|  | searchRoadAddrKwd | String | O | 검색어 |
|  | fetchSize | String | O | 페이지 |
|  | pageNum | String | O | 페이지 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultMessage |  | O | ResultMessage |  |
|  | result_code | Enum | O | 결과코드 → E011 : 검색키워드 없음 → E012 : 잘못된 파라미터 값 → E013 : 검색키워드 길이 체크(4byte 이상 입력해야 함) → E014 : 파라미터가 NULL인 경우 → E099 : 기타 내부시스템 오류(재송신 필요) |
|  | result_message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<RoadAddrList>
  <roadAddrInfo>
    <buildMngNO>1168010100108380001026116</buildMngNO>
    <mailAddr>서울특별시 강남구 역삼1동 푸르덴셜타워</mailAddr>
    <mailNo>12345</mailNo>
    <roadAddr>강남대로 298 (역삼동,푸르덴셜타워)</roadAddr>
    <roadNm>강남대로</roadNm>
    <sidoNm>서울특별시</sidoNm>
    <sigunguNm>강남구</sigunguNm>
    <ueupmyonNm>기장읍</ueupmyonNm>
    <rhyeeNm>만화리</rhyeeNm>
    <lawDongNm>역삼동</lawDongNm>
    <buildMainNo>298</buildMainNo>
    <buildSubNo>0</buildSubNo>
    <mainBunji>838</mainBunji>
    <subBunji>1</subBunji>
    <lnmAddrSeq>1776801</lnmAddrSeq>
  </roadAddrInfo>
</RoadAddrList>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| RoadAddrList |  | O | RoadAddrList |  |
|  | roadAddrInfo |  | O | roadAddrInfo |
|  | buildMngNO | String | O | 건물관리번호 |
|  | mailAddr | String | O | 지번 주소 |
|  | mailNo | String | O | 우편번호 |
|  | roadAddr | String | O | 도로명 주소 |
|  | roadNm | String | O | 도로명 |
|  | sidoNm | String | O | 시도명 |
|  | sigunguNm | String | O | 시군구명 |
|  | ueupmyonNm | String | O | 읍면동명 |
|  | rhyeeNm | String | O | 리명 |
|  | lawDongNm | String | O | 법정동명 |
|  | buildMainNo | String | O | 건물번호 본번 |
|  | buildSubNo | String | O | 건물번호 부번 |
|  | mainBunji | String | O | 지번 본번 |
|  | subBunji | String | O | 지번 부번 |
|  | lnmAddrSeq | String | O | 관련 지번 순번 |

---
## [상품관리] (categoryNo=81)

### [ST-01-32] 상품등록/신규상품등록
- **전체순번**: `032` / **경로**: `공통 API > 상품 > 상품관리 > 상품등록/신규상품등록`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/product`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81`

#### Seller - 상품 - 상품등록/신규상품등록

API 상품등록/신규상품 서비스입니다. 각각의 Element에 유의해서 상품등록을 해주세요. 초기 개발시에는 반드시 Seller Office 상품등록과 병행해서 개발진행해주세요.

상품등록은 Method Type 이 POST 타입입니다. 유의해주세요. API KEY 는 HttpHeaders 에서 읽어드립니다. 반드시 header에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요. XML 데이타는 InputStream 에서 읽어드립니다. 반드시 body에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/product

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | abrdBuyPlace | Enum | X | 해외상품코드 SellerOffice 가입시에 글로벌셀러로 가입하셔야만 사용가능한 Element 입니다.. 해외 셀러 여부를 선택하셨다면 해외상품코드는 반드시 입력하셔야 합니다. 해당 사항이 없을 경우. 즉, 국내 셀러일 경우 생략해주세요. 11번가 담당MD와 상담해 주세요. → A : 해당 브랜드 정식 도매 → B : 해당 브랜드 직영 온,오프라인 매장(백화점포함) → C : 오프라인 아울렛 → D : 현지 온라인 쇼핑몰 → E : A~D에 해당되지 않는 구입처(경매 등) |
|  | abrdSizetableDispYn | Enum | X | 해외사이즈 조견표 노출여부 해외셀러에만 해당하는 부분이며, ‘Y’: 노출함, ‘N’: 노출 안함 으로 구분됩니다. 해당 필드는 선택사항이고, 입력하지 않을 시에는 디폴트 값인 노출함으로 등록됩니다. 기존 해외쇼핑상품의 경우 옵션 있는 경우 무조건 사이즈 조견표가 노출되었는데, 셀러가 상품의 사이즈 조견표 노출여부를 직접 설정할 수 있도록 추가 되었습니다. → Y : 노출 → N : 노출안함 |
|  | selMnbdNckNm | String | X | 닉네임 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 닉네임을 입력하지 않으면 대표 닉네임이 자동으로 등록됩니다. |
|  | selMthdCd | Enum | O | 판매방식 "판매방식"은 반드시 입력해주셔야 합니다. 현재 api 서비스에서는 "고정가판매"와 "예약판매", "중고판매"만 제공합니다. → 01 : 고정가판매 → 02 : 사용안함 → 03 : 사용안함 → 04 : 예약판매 → 05 : 중고판매 |
|  | dispCtgrNo | String | O | 카테고리번호 최하위 카테고리만 입력가능합니다. 세카테고리를 입력하셔야 하며 세카테고리가 없는 경우 소카테고리를 입력하셔야 합니다. 카테고리번호 조회 서비스를 이용하여 실시간 조회가 가능합니다. 카테고리 수정은 세카테고리 (혹은 소카테고리) 까지만 가능합니다. 대카테고리, 중카테고리를 변경하고자 할 경우 상품을 새로 등록해주세요. |
|  | PartnerCategory |  | X | 제휴사 카테고리 제휴사 카테고리를 입력해 주세요. 카테고리가 오매핑 되어도 입력 정보를 통해 카테고리 매핑을 강화하여 검색 노출에 도움이 될 수 있습니다. |
|  | leafCategoryYn | Enum | X | 리프카테고리 여부(최하위 카테고리) 입력한 제휴카테고리가 리프카테고리(최하위 카테고리)인지 여부를 입력해주세요. → Y : 리프카테고리 Yes → N : 리프카테고리 No |
|  | categoryName1 | String | X | 대분류명 제휴사 카테고리 대분류명 |
|  | categoryName2 | String | X | 중분류명 제휴사 카테고리 중분류명 |
|  | categoryName3 | String | X | 소분류명 제휴사 카테고리 소분류명 |
|  | categoryName4 | String | X | 세분류명 제휴사 카테고리 세분류명 |
|  | lastCategoryNo | String | X | 마지막노드 카테고리번호 제휴사 마지막노드 카테고리번호 |
|  | prdTypCd | Enum | O | 서비스 상품 코드 상품 유형을 구분하는 코드입니다. 특별한 사유가 없는 한 01(일반배송상품)으로 등록합니다. 여행/제휴 상품은 여행 상품등록처리 API를 이용해 주시기 바랍니다.(담당 MD 사전 권한 필수) → 01 : 일반배송상품 → 10 : SMS 전송상품(배송없이 메시지로 전송되는 상품) |
|  | hsCode | String | O | H.S Code 대한민국 관세청에 신고되는 HSCode 입니다. dlvCstInstBasiCd 유형이 (10)11번가해외배송조건부배송비 (11번가 해외 배송을 사용하는 경우)일 때 필수입니다. SO 혹은 PO의 상품등록 카테고리에서 기본 HSCode를 확인 하실 수 있습니다. 상품별 성격에 맞는 HSCode를 선택하셔야 하며, 잘못 등록하여 문제가 발생할 경우 셀러분께서 해결하셔야 합니다. 아래 첨부파일을 참조 부탁 드립니다. |
|  | prdNm | String | O | 상품명 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 100자로 제한됩니다. 입력이 불가한 특수문자가 포함될 경우, 해당 문자는 상품명에서 자동 공백 처리 됩니다. 빈번한 수정이 필요한 부분은 홍보상품명 영역을 활용해주세요. 클린 상품명은 검색 노출에 도움이 될 수 있습니다. |
|  | prdNmEng | String | X | 영문 상품명 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 100Byte 로 제한됩니다. 영문/숫자 100자 이내로 입력해 주십시오. 입력이 불가한 특수문자가 포함될 경우, 해당 문자는 상품명에서 자동 미노출처리 됩니다. [자세히보기] |
|  | advrtStmt | String | X | 상품홍보문구 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 28Byte로 제한됩니다. 한글 14자, 영문/숫자 28자 이내로 입력을 권장합니다. 클린 홍보문구는 검색 노출에 도움이 될 수 있습니다. |
|  | brand | String | O | 브랜드 브랜드를 정확히 입력하면 해당 상품의 검색 노출이 더 많아집니다. 브랜드는 텍스트 형태로만 입력 브랜드 관련 서비스에 전시를 위해서는 브랜드명을 정확히 입력해 주셔야 합니다. 특히 스펠링에 유의해주세요. *브랜드가 없을 시, &#39;알수없음&#39;을 입력해 주십시오. *아래 브랜드 코드를 입력 시, 브랜드 값을 입력하지 않아도 됩니다. |
|  | apiPrdAttrBrandCd | String | X | 브랜드코드 관리 브랜드 코드를 입력해주세요. 브랜드 코드 직접 입력시, 위의 brand 입력 값보다 우선해서 적용됩니다. |
|  | rmaterialTypCd | Enum | O | 원재료 유형 코드 → 01 : 농산물 → 02 : 수산물 → 03 : 가공품 → 04 : 원산지 의무 표시대상 아님 → 05 : 상품별 원산지는 상세설명 참조 |
|  | orgnTypCd | Enum | O | 원산지 코드 → 01 : 국내. 국내원산지 코드를 같이 입력해야 합니다. → 02 : 해외. 해외원산지 코드를 같이 입력해야 합니다. → 03 : 기타. 원산지명을 입력해야합니다. |
|  | orgnDifferentYn | String | X | 원산지가 다른 상품 같이 등록 원산지가 한 군데 이상인 경우 입력해주세요. |
|  | orgnTypDtlsCd | String | X | 원산지 지역 코드 원산지 코드가 "국내", "해외"일 경우 원산지 지역 코드 값을 입력하셔야 합니다. |
|  | orgnNmVal | String | X | 원산지명 원산지 코드가 "기타"일 경우 원산지명을 입력하셔야 합니다. |
|  | ProductRmaterial |  | X | 원재료 정보 원재료 유형이 가공품(03)일 경우 원재료 정보를 입력하셔야 합니다. 상품은 최대 10개, 상품의 원재료 성분 정보는 최대 5개까지 등록 가능합니다. |
|  | rmaterialNm | String | O | 원재료 상품명 |
|  | ingredNm | String | O | 원료명 |
|  | orgnCountry | String | O | 원산지 |
|  | content | String | O | 함량 |
|  | beefTraceStat | Enum | O | 축산물 이력번호 식품> 축산 > 수입쇠고기 카테고리 선택 시 축산물 이력번호는 필수 입력 사항입니다. → 01 : 이력번호 표시대상 제품 → 02 : 이력번호 표시대상 아님 → 03 : 상세설명 참조 |
|  | beefTraceNo | String | X | 이력번호 표시대상 제품 01 : 이력번호 표시대상제품 선택시 이력번호 표시대상 제품(xxxx)에 들어갈 내용을 입력합니다. 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 20Byte 로 제한됩니다. 한글 10자, 영문/숫자 20자 이내로 입력해 주십시오. |
|  | sellerPrdCd | String | X | 판매자 상품코드 중복이 가능하며 본 코드값으로 11번가 상품 조회 등이 가능합니다. 필수값이 아니며 생략 가능합니다. |
|  | suplDtyfrPrdClfCd | Enum | O | 부가세/면세상품코드 면세상품 선택시, 세무/법률적 책임은 판매자님께 있습니다. → 01 : 과세상품 → 02 : 면세상품 → 03 : 영세상품 |
|  | yearEndTaxYn | Enum | X | 연말정산 소득공제 여부 도서/음반, 티켓/공연, ebook, 쇼킹티켓 (단, 도서/음반 카테고리 중 음반, DVD, 잡지는 소득공제 제외) 상품에 한하여 연말정산 소득 공제여부를 설정해주세요. Y(환급가능) 외 공백(null값) 또는 다른 문자열 등록 시 N(환급불가)으로 자동 설정됩니다. → Y : 환급 가능 → N : 환급 불가 |
|  | forAbrdBuyClf | Enum | O | 해외구매대행상품 여부 SellerOffice 가입 시에 글로벌셀러로 가입한 경우에만 사용할 수 있습니다. 일반 셀러인 경우 생략해주세요. 해외거주 글로벌셀러는 일반판매상품(01)로만 등록가능합니다. 문의사항이 있으시면 11번가 담당MD와 상담해 주세요. → 01 : 일반판매상품 → 02 : 해외판매대행상품 |
|  | importFeeCd | Enum | X | 관부가세 포함 여부 해외 구매대행상품에 대해서 관부가세 포함 여부를 설정합니다. → 01 : 포함 → 02 : 미포함 → 03 : 표시하지 않음 |
|  | prdStatCd | Enum | O | 상품상태 상품상태 주문제작상품으로 등록하시면 구매자의 취소/반품/교환이 불가능하여 클레임이 발생할 수 있으니 신중하게 등록해주시기 바랍니다. Open API로 주문제작상품 등록 시, 판매자가 위 내용에 대해 숙지한 후 동의한 것으로 간주됩니다. *신규상품의 경우 08(반품상품), 09(스크래치상품) 사용이 불가능합니다. → 01 : 새상품 → 02 : 중고상품 (판매방식이 "중고판매"인 경우만 선택가능합니다.) → 03 : 재고상품 → 04 : 리퍼상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 05 : 진열상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 07 : 희귀소장품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 08 : 반품상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 09 : 스크래치상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 10 : 주문제작상품 |
|  | useMon | String | X | 사용개월수 판매방식이 중고판매인 경우 반드시 입력해 주셔야 합니다. 사용개월수는 1개월 이상을 입력하셔야 합니다. 사용개월수를 알 수 없을 경우 99999을 입력하세요. |
|  | gradeRefur | Enum | X | 리퍼 상품 등급 판매 방식이 05 : 중고판매, 상품상태를 02: 중고상품, 04: 리퍼상품, 05 : 전시(진열)상품로 선택했을 경우 반드시 입력해야 합니다. 아래의 코드 중 하나를 선택하여 입력해주세요. *선택하지 않을 경우 상품 등급이 A로 자동 입력됩니다. *신규 상품에만 해당됩니다. → 01 : S+ 단순 변심 반품 또는 포장만 개봉된 미사용 새상품 → 02 : S 전문인력의 품질향상 공정을 통한 새상품 수준의 상품 → 03 : A+ 미세 스크래치가 있으나, 대체적으로 깨끗한 상품 → 04 : A 스크래치나 사용감이 있으나, 사용상에 문제가 없는 상품 |
|  | paidSelPrc | String | X | 구입당시 판매가 판매방식이 중고판매인 경우 반드시 입력해 주셔야 합니다. ,없이 숫자만 입력하세요. 50,000(X) 50000(O) |
|  | exteriorSpecialNote | String | X | 외관/기능상 특이사항 판매방식이 중고판매인 경우 반드시 입력해 주셔야 합니다. <![CDATA[ ]]> 로 내용을 묶어 주세요. |
|  | minorSelCnYn | Enum | O | 미성년자 구매가능 미성년자 구매불가를 선택하시면, 미성년자 회원에게 상품이미지가 노출되지 않으며 &#39;19금&#39;으로 표시됩니다. 구매불가 상품을 구매가능으로 표시한 경우, 판매금지 처리 될 수 있습니다. → Y : 가능 → N : 불가능 |
|  | prdImage01 | String | O | 대표 이미지 URL 이미지는 11번가 서버가 다운로드하여 600 x 600 사이즈로 리사이징 한뒤 11번가 이미지서버에 저장 됩니다. 이미지 확장자는 jpg, jpeg, png, webp 만 사용가능합니다. 이미지 url 호출시 "Content-Type" 이 정의가 되어있지 않으면 이미지 다운로드가 이루어 지지 않습니다. 클린 이미지는 검색 노출에 도움이 될 수 있습니다. |
|  | prdImage02 | String | X | 추가 이미지 1 URL |
|  | prdImage03 | String | X | 추가 이미지 2 URL |
|  | prdImage04 | String | X | 추가 이미지 3 URL |
|  | prdImage09 | String | X | 카드뷰 이미지2 쇼킹딜/카드뷰 이미지 사이즈: [2:1비율] |
|  | htmlDetail | String | O | 상세설명 iframe 사용은 가능하지만 권장하지 않습니다. html 을 입력하실 경우 <![CDATA[ ]]> 로 묶어 주세요. 외부로의 링크는 제한되며 자세한 사항은 상세설명 물음표를 참조해 주세요. html을 입력하는 경우 일부 스크립트 및 스타일 태그는 제한되니 SellerOffice 상품등록에서 상세설명 html 미리보기를 반드시 테스트해 주세요. html guide를 준수하여 입력하면, 구매 고객이 옵션 찾기가 편리해집니다. Guide를 이용하여 상세설명을 등록해 보세요. |
|  | ProductCertGroup |  | O | 인증정보그룹 |
|  | crtfGrpTypCd | Enum | O | 인증정보그룹번호 인증정보그룹번호가 존재하지 않는 식품 인증의 경우, 해당 값을 입력하지 않습니다. 전기용품/생활용품, 어린이제품, 방송통신기자재, 생활화학 및및 살생물제품에 대한 인증정보 입력이 필수인 카테고리일 경우 01, 02, 03, 04의 인증정보를 모두 입력해주세요. → 01 : 전기용품/생활용품 KC인증 → 02 : 어린이제품 KC인증 → 03 : 방송통신기자재 KC인증 → 04 : 생활화학 및 살생물제품 |
|  | crtfGrpObjClfCd | Enum | O | KC인증대상여부 인증정보그룹번호가 01, 02, 03, 04인 경우 인증대상여부 값을 필수 입력해야 합니다. (인증정보그룹번호 01 : 인증대상여부 01, 02, 03 택 1 사용 가능 / 인증정보그룹번호 02 : 인증대상여부 01, 03 택 1 사용 가능 / 인증정보그룹번호 03 : 인증대상여부 01, 03 택 1 사용 가능 / 인증정보그룹번호 04 : 인증대상여부 04, 05 택 1 사용 가능) → 01 : KC인증대상 → 02 : KC면제대상 → 03 : KC인증대상 아님 → 04 : 생활화학 및 살생물제품 대상 → 05 : 생활화학 및 살생물제품 대상 아님 |
|  | crtfGrpExptTypCd | Enum | O | KC면제유형 KC인증대상여부가 02인 경우 KC면제유형 값을 필수 입력해야 합니다. → 02 : 구매대행면제대상 → 03 : 병행수입면제대상 |
|  | ProductCert |  | O | 인증정보 인증정보는 최대 100개 까지만 제공합니다. |
|  | certTypeCd | Enum | O | 인증유형 → 108 : 유기농산물 → 109 : 무농약농산물 → 110 : 저농약농산물 → 111 : 유기축산물 → 112 : 무항생제축산물 → 113 : 친환경수산물 → 114 : 위해요소 중점관리(HACCP) → 115 : 농산물 우수관리인증(GAP) → 116 : 가공식품 표준화인증(KS) → 117 : 유기가공식품 인증 → 118 : 수산물 품질인증 → 119 : 수산특산물 품질인증 → 120 : 수산전통식품 품질인증 → 122 : 건강기능식품 광고심의 → 101 : [생활용품] 안전인증 → 103 : [생활용품] 안전확인 → 124 : [생활용품] 공급자적합성확인 → 123 : [생활용품] 어린이보호포장 → 102 : [전기용품] 안전인증 → 104 : [전기용품] 안전확인 → 127 : [전기용품] 공급자적합성확인 → 132 : [전기용품/생활용품] 상품상세설명 참조 → 128 : [어린이제품] 안전인증 → 129 : [어린이제품] 안전확인 → 130 : [어린이제품] 공급자적합성확인 → 134 : [어린이제품] 상품상세설명 참조 → 105 : [방송통신기자재] 적합성평가 (적합인증, 적합등록) → 135 : [방송통신기자재] 상품상세설명 참조 → 133 : [생활화학 및 살생물제품] 자가검사번호 → 136 : [생활화학 및 살생물제품] 상품상세설명 참조 → 131 : 해당없음(대상이 아닌 경우) |
|  | certKey | String | O | 인증번호 |
|  | ProductMedical |  | X | 의료기기 품목허가 의료기기품목허가번호 등록 예제 - http://openapi.11st.co.kr/example/medicalDeviceItemApprovalNum.txt |
|  | medNum1 | String | O | 의료기기 품목허가번호 |
|  | medNum2 | String | O | 의료기기 판매업신고 기관 및 번호 |
|  | medNum3 | String | O | 의료기기사전광고심의번호 |
|  | reviewDispYn | String | X | 상품리뷰/후기 전시여부 |
|  | reviewOptDispYn | String | X | 상품리뷰/후기 옵션 노출여부 |
|  | selPrdClfCd | Enum | X | 판매기간코드/예약기간코드 예약기간 등록예제 - http://openapi.11st.co.kr/example/reservationPeriod.txt → 0:100 : 판매기간 직접입력. 판매방식 - "고정가판매" 일 경우만 사용가능 → 3:101 : 3일 → 5:102 : 5일 → 7:103 : 7일 → 15:104 : 15일 → 30:105 : 30일(1개월) → 60:106 : 60일(2개월) → 90:107 : 90일(3개월) → 120:108 : 120일(4개월) → 1y:109 : 1년 → 3y:110 : 3년 → 3:401 : 3일 → 5:402 : 5일 → 7:403 : 7일 → 15:404 : 15일 → 30:405 : 30일(1개월) → 60:406 : 60일(2개월) → 90:407 : 90일(3개월) → 0:400 : 예약기간 직접입력 |
|  | aplBgnDy | String | X | 판매 시작일/예약 시작일 |
|  | aplEndDy | String | X | 판매 종료일/예약 종료일 2999/12/31 들어오면 최대3년으로 처리 |
|  | setFpSelTermYn | Enum | X | 예약판매 상품의 고정가 판매기간 설정 → Y : 설정함. 판매기간설정이가능합니다. → N : 설정안함. (고정가판매의 경우만) 설정날짜로부터 3년으로 설정됩니다. |
|  | selTermUseYn | Enum | X | 판매기간 → Y : (항목삭제)설정함. 판매기간 설정이 가능합니다. → N : 설정안함(고정가판매의 경우만). 즉시 영구판매가이루어 집니다. |
|  | selPrdClfFpCd | Enum | X | 판매기간코드 예약판매 후 고정가판매 인 경우, 고정가 판매기간 설정 - Y인 경우만 사용가능. → 0:100 : 설정안함 → 3:101 : 3일 → 5:102 : 5일 → 7:103 : 7일 → 15:104 : 15일 → 30:105 : 30일(1개월) → 60:106 : 60일(2개월) → 90:107 : 90일(3개월) → 120:108 : 120일(4개월) → 1y:109 : 1년 → 3y:110 : 3년 |
|  | wrhsPlnDy | String | X | 입고예정일 입고예정일은 판매종료일과 같은 날, 혹은 그 이후로 설정해 주셔야 하며, 주문처리 시, 최대 15일에 한해서 1회 연장할 수 있습니다. 입력하신 입고예정일은 상품상세 페이지에 안내되며, 입고예정일 지연 시, 신용점수가 차감되오니, 유의해 주십시오. |
|  | contractCd | Enum | X | 약정코드 휴대폰 카테고리에 상품 등록시 필수로 설정하셔야 합니다. → 01 : 일반 약정 단말기 → 02 : 요금제 약정 단말기 |
|  | chargeCd | String | X | 요금제 코드 요금제 약정 단말기인 경우 반드시 입력하셔야 합니다. |
|  | periodCd | Enum | X | 약정기간 코드 → 01 : 무약정 → 02 : 12개월 → 03 : 18개월 → 04 : 24개월 → 05 : 30개월 → 06 : 36개월 |
|  | phonePrc | String | X | 단말기 출고 가격 ,없이 숫자만 입력하세요. 60,000(X) 60000(O) |
|  | maktPrc | String | X | 정가 카테고리가 도서인 경우 반드시 입력해 주셔야 합니다.(음반, DVD/블루레이제외) 도서 정가제 관련 규정을 준수하여 등록하셔야 합니다. 도서정가제 규정을 위반하거나 정가를 허위로 등록할 경우 법적 책임은 판매자에게 있으며, 판매중지 등의 불이익을 받을 수 있습니다. 도서 정가제: 18개월 미만의 신간도서의 경우 정가의 10% 이내 할인, 적립율은 판매가의 최대 10% 이내 적용 가능합니다.(마일리지 등 합산 적립) |
|  | recommendRetailPrice | String | X | 권장소비자가 상품상세에서 권장소비자가(정가) 기준으로 할인율을 표기하기 위해 입력합니다. (상품상세에서 해당 할인율 표기 예정으로 아직 미서비스 중입니다.) |
|  | selPrc | String | O | 판매가 판매가는 10원 단위로, 최대 10억 원 미만으로 입력 가능합니다. 판매가 정보 수정 시, 최대 50% 인상/80% 인하까지 수정하실 수 있습니다. 서비스이용료는 카테고리/판매가에 따라 다르게 적용될 수 있습니다. |
|  | cuponcheck | Enum | X | 기본즉시할인 설정여부 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. S : 기존값 유지(상품수정) 는 상품수정시에만 입력가능합니다. 쿠폰에 대한 수정이 일어나지 않습니다. → Y : 설정함 → N : 설정안함 → S : 기존값 유지(상품수정) |
|  | dscAmtPercnt | String | X | 할인수치 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 판매가에서(xxxx)에 들어갈 수치를 입력합니다. |
|  | cupnDscMthdCd | Enum | X | 할인단위 코드 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : 원 → 02 : % |
|  | cupnUseLmtDyYn | Enum | X | 할인 적용기간 설정여부 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. → Y : 설정함 → N : 설정안함 |
|  | cupnIssEndDy | String | X | 할인적용기간 종료일 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. |
|  | pay11YN | Enum | X | 11pay 포인트 지급 설정여부 "11pay 포인트 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | pay11Value | String | X | 적립수치 "11pay 포인트 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 판매가에서(xxxx) 에 들어갈 수치를 입력합니다. |
|  | pay11WyCd | Enum | X | 적립단위 코드 "11 pay 포인트 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | intFreeYN | Enum | X | 무이자 할부 제공 설정여부 "무이자 할부 제공"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | intfreeMonClfCd | Enum | X | 개월수 "무이자 할부 제공"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 05 : 2개월 → 01 : 3개월 → 06 : 4개월 → 07 : 5개월 → 02 : 6개월 → 08 : 7개월 → 09 : 8개월 → 03 : 10개월 → 10 : 9개월월 → 11 : 11개월 → 04 : 12개월 |
|  | pluYN | Enum | X | 복수구매할인 설정 여부 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | pluDscCd | Enum | X | 복수구매할인 설정 기준 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : 수량기준 → 02 : 금액기준 |
|  | pluDscBasis | String | X | 복수구매할인 기준 금액 및 수량 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | pluDscAmtPercnt | String | X | 복수구매할인 금액/율 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | pluDscMthdCd | Enum | X | 복수구매할인 구분코드 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | pluUseLmtDyYn | Enum | X | 복수구매할인 적용기간 설정 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | pluIssStartDy | String | X | 복수구매할인 적용기간 시작일 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. |
|  | pluIssEndDy | String | X | 복수구매할인 적용기간 종료일 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. |
|  | hopeShpYn | Enum | X | 희망후원 지급 설정 여부 "희망후원"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | hopeShpPnt | String | X | 적립수치 "희망후원"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | hopeShpWyCd | Enum | X | 적립단위 코드 "희망후원"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | optSelectYn | String | X | 선택형 옵션 여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | txtColCnt | String | X | 고정값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 옵션을 등록하실 경우 1 고정값을 주셔야 합니다. |
|  | optionAllQty | String | X | 멀티옵션 일괄재고수량 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 재고 수량 설정이 api 에서는 불가합니다. 일괄설정만 가능. 멀티옵션 등록예제 - http://openapi.11st.co.kr/example/multiOption1-1.txt http://openapi.11st.co.kr/example/multiOption2-1.txt http://openapi.11st.co.kr/example/multiOption3.txt 싱글옵션 등록예제 - http://openapi.11st.co.kr/example/singleOption1.txt |
|  | optionAllAddPrc | String | X | 멀티옵션 옵션가 0원 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 옵션가 설정이 api 에서는 불가합니다. 0원만 입력 가능. |
|  | optionAllAddWght | String | O | 멀티옵션 일괄옵션추가무게 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 옵션무게 설정이 api 에서는 불가합니다. 일괄설정만 가능. |
|  | prdExposeClfCd | Enum | X | 상품상세 옵션값 노출 방식 선택 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 00 : 등록순 → 01 : 옵션값 가나다순 → 02 : 옵션값 가나다 역순 → 03 : 옵션가격 낮은 순 → 04 : 옵션가격 높은 순 |
|  | optMixYn | Enum | X | 전체옵션 조합여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 정의한 전체 옵션값이 조합되어 멀티옵션으로 등록 → N : 옵션 매핑Key에 존재하는(선택 된) 값으로만 멀티 옵션 등록 |
|  | ProductOption |  | X | ProductOption "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | useYn | Enum | O | 옵션상태 멀티옵션일 경우는 지원하지 않는 기능입니다. → Y : 사용함 → N : 품절 |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colValue0 | String | O | 옵션값 한글 25자/영문(숫자)50자 까지만 입력가능하며 특수 문자,[,&,#,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. 한 상품안에서 옵션값은 중복이 될수 없습니다. * 11번가 신규상품의 경우 옵션 값 30자까지 지정 가능합니다. |
|  | colCount | String | O | 옵션재고수량 멀티옵션일 경우는 일괄설정이 되므로 입력하시면 안됩니다. 옵션상태(useYn)가 N일 때만 0 입력 가능합니다. |
|  | colSellerStockCd | String | O | 셀러재고번호 셀러가 사용하는 재고번호 |
|  | optionImage | String | X | 옵션이미지 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductRootOption |  | X | ProductRootOption "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | colTitle | String | O | 옵션명 최대 공백포함 25자까지 입력가능하며 일반상품의 경우 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. |
|  | ProductOption |  | O | ProductOption |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colValue0 | String | O | 옵션값 한글 25자/영문(숫자)50자 까지만 입력가능하며 특수 문자,[,&,;,",%,&,<,>,#,†,\|,]는 입력할 수 없습니다. 한 상품안에서 옵션값은 중복이 될수 없습니다. * 11번가 신규상품의 경우 옵션 값 30자까지 지정 가능합니다. |
|  | optionImage | String | X | 옵션이미지 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductOptionExt |  | X | ProductOptionExt "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | ProductOption |  | O | ProductOption |
|  | useYn | Enum | O | 옵션상태 멀티옵션일 경우는 지원하지 않는 기능입니다. → Y : 사용함 → N : 품절 |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colOptCount | String | O | 선택형 멀티옵션 재고수량 옵션 조합여부 구분 값을 N으로 사용하는 경우, 해당 컬럼을 이용하여 재고수량의 입력이 가능합니다. |
|  | colCount | String | O | 옵션재고수량 멀티옵션일 경우는 일괄설정이 되므로 입력하시면 안됩니다. 옵션상태(useYn)가 N일 때만 0 입력 가능합니다. |
|  | optWght | String | O | 옵션추가무게 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 옵션 등록시 필수입니다. 단위 g |
|  | colSellerStockCd | String | O | 셀러재고번호 셀러가 사용하는 재고번호 |
|  | optionMappingKey | String | O | 옵션매핑Key 멀티옵션의 조합된 옵션을 매핑하기 위한 Key(예: 옵션명1:옵션값1†옵션명2:옵션값2) |
|  | optionImage | String | X | 옵션이미지 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductCustOption |  | X | 옵션등록 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 구매자작성형 옵션의 등록은 최대 5개까지 등록 가능합니다. 구매자작성형 옵션예제 - http://openapi.11st.co.kr/example/buyerCreatedOptions1.txt |
|  | colOptName | String | O | 구매자 작성형 옵션명 최대 공백포함 25자까지 입력가능하며 일반상품의 경우 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. |
|  | colOptUseYn | Enum | O | 옵션 사용 여부 → Y : 사용함 → N : 사용안함 |
|  | useOptCalc | String | X | 계산형옵션 설정여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 등록 : 계산형 옵션 정보 입력 시 사용, 미입력 사용안함 수정 : Y : 사용, N : 삭제 계산형 옵션은 가구/수납가구/학생가구, 침구/커튼/카페트, 홈/인테리어/DIY 카테고리에서만 사용 가능합니다. 계산형 옵션은 조합형 옵션을 최소 1개 이상 함께 등록해야 사용 가능합니다. 계산형 옵션은 작성형 옵션과 동시에 사용할 수 없습니다. 독립형 옵션을 사용하면 계산형 옵션을 사용할 수 없습니다. 판매최소값, 판매최대값, 단가기준값, 판매단위-숫자는 숫자로 입력하세요. 초기 개발시에는 옵션등록과 SellerOffice 상품등록과 반드시 병행하시면서 개발해주셔야 합니다. 계산형 옵션예제 - http://openapi.11st.co.kr/example/calculatedOption.txt * 11번가 신규상품의 경우 해당 기능 사용이 불가능합니다. |
|  | optCalcTranType | Enum | X | 계산형 옵션 타입설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → reg : 등록 → upd : 수정 |
|  | optTypCd | String | X | 계산형옵션구분값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | optItem1Nm | String | X | 첫번째 계산형 옵션명 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 최대 20byte, 초과 내용은 삭제 |
|  | optItem1MinValue | String | X | 첫번째 계산형 옵션 판매최소값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optItem1MaxValue | String | X | 첫번째 계산형 옵션 판매최대값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optItem2Nm | String | X | 두번째 계산형 옵션명 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 최대 20byte, 초과 내용은 삭제 |
|  | optItem2MinValue | String | X | 두번째 계산형 옵션 판매최소값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optItem2MaxValue | String | X | 두번째 계산형 옵션 판매최대값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optUnitPrc | String | X | 단가기준값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 0.001~1,000,000 |
|  | optUnitCd | Enum | X | 기준 단위코드 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : mm → 02 : cm → 03 : m |
|  | optSelUnit | String | X | 판매단위-숫자 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | ProductComponent |  | X | 추가구성상품 "추가구성상품등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 추가구성상품 등록예제 - http://i.011st.com/product/manual/safetyCertificationInformation1_0701.txt |
|  | addPrdGrpNm | String | O | 추가상품명 추가 구성상품에 그룹핑이 가능합니다. 같은 그룹네임끼리 묶어집니다. |
|  | compPrdNm | String | O | 추가상품값 공백 포함 40자까지만 입력가능하며 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. |
|  | sellerAddPrdCd | String | O | 판매자추가상품번호 중복이 가능합니다. 필수값이 아니며 생략 가능합니다. |
|  | addCompPrc | String | O | 추가구성 가격 |
|  | compPrdQty | String | O | 판매수량 |
|  | compPrdVatCd | Enum | O | 부가세 → 01 : 과세상품 → 02 : 면세상품 → 03 : 영세상품 |
|  | addUseYn | Enum | O | 상태 → Y : 사용함 → N : 사용안함 |
|  | addPrdWght | String | O | 추가 구성 무게 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 추가구성 등록시 필수입니다. 단위 g |
|  | prdSelQty | String | X | 재고수량 재고 수량은 반드시 입력하셔야 하며 옵션이 있을 경우 입력값과 상관없이 옵션수량의 총합으로 자동계산 되어 반영됩니다. 재고는 0으로 입력할 수 없습니다. 상품 판매 중단을 원하시면 판매중지 처리하시기 바랍니다. |
|  | selMinLimitTypCd | Enum | X | 최소구매수량 설정코드 "최소구매수량" 서비스를 이용하지 않으신다면 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. 구매 제한 해당 제한 기간은 한달(30일)입니다. → 00 : 제한 안함 → 01 : 1회 제한 |
|  | selMinLimitQty | String | X | 최소구매수량 개수 "최소구매수량" 서비스를 이용하지 않으신다면 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. |
|  | selLimitTypCd | Enum | X | 최대구매수량 설정코드 "최대구매수량" 서비스를 이용하지 않으신다면 "설정코드"와 상관없이 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. → 00 : 제한 안함 → 01 : 1회 제한 → 02 : 기간 제한 |
|  | selLimitQty | String | X | 최대구매수량 개수 "최대구매수량" 서비스를 이용하지 않으신다면 "설정코드"와 상관없이 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. |
|  | townSelLmtDy | String | X | 최대구매수량 재구매기간 "최대구매수량" 서비스를 이용하지 않으신다면 "설정코드"와 상관없이 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. |
|  | useGiftYn | Enum | X | 사은품 정보 사용여부 → Y : 사용함 → N : 사용안함 |
|  | ProductGift |  | X | ProductGift |
|  | giftInfo | String | O | 사은품 정보 특수문자 등이 포함되어 있을 경우, <![CDATA[]]>로 묶어주세요. 글자수는 200byte로 제한됩니다. 한글100자, 영문/숫자 200자 이내로 입력해 주십시오. |
|  | giftNm | String | O | 사은품명 입력 특수문자 등이 포함되어 있을 경우, <![CDATA[]]>로 묶어주세요. 글자수는 30byte로 제한됩니다. 한글15자, 영문/숫자 30자 이내로 입력해 주십시오. |
|  | aplBgnDt | String | O | 사은품 지급 시작일 |
|  | aplEndDt | String | O | 사은품 지급 종료일 |
|  | gftPackTypCd | Enum | X | 선물포장 유형코드 선물포장 유형코드 → 01 : 불가 → 02 : 선물포장 → 03 : 포장재동봉 → 04 : 선물포장 + 포장재동봉 |
|  | dlvCnAreaCd | Enum | O | 배송가능지역 코드 → 01 : 전국 → 02 : 전국(제주/도서산간제외) |
|  | dlvWyCd | Enum | O | 배송방법 → 01 : 택배 → 03 : 직접전달(화물배달) → 04 : 퀵서비스 → 05 : 배송필요없음 |
|  | dlvEtprsCd | Enum | X | 발송택배사 → 00034 : CJ대한통운 → 00012 : 롯데택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송 (해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY(한국야쿠르트) → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자 본사설치 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00099 : 기타 → 00130 : 나은물류 → 00131 : 큐브플로우 → 00132 : (주)국제 → 00133 : 딜리박스 → 00134 : 위니온로지스 → 00135 : 딜리래빗 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 로지스 → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자 본사설치 → 00057 : 성원글로벌카고 → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 카카오T 당일배송 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 → 00136 : 풀무원샘물 → 00137 : 티에스지로지스 → 00138 : 든든택배 → 00139 : 모든로지스 → 00140 : 에스더쉬핑 → 00141 : 제이더블유티엔엘 → 00142 : 벤더피아 → 00143 : 한샘 → 00144 : JCLS → 00145 : 지케이글로벌 → 00146 : 서림물류 → 00147 : 비알씨에이치 → 00148 : 신세계까사 → 00149 : 발렉스 → 00151 : 반얀로지스틱스 → 00152 : 컬리넥스트마일 |
|  | dlvSendCloseTmpltNo | String | O | 발송마감 템플릿번호 발송마감 템플릿번호 (오늘발송, 일반발송,재고확인 후 순차발송(소량재고/제작상품) ) 1개 등록 가능하며 선택입력 정보입니다. 기본적으로 배송방법이 택배인 상품에 한하여 유효하며 해외직구 상품, 예약판매상품, 주문제작상품, 셀러위탁배송 상품은 반영 대상에서 제외됩니다. |
|  | dlvCstInstBasiCd | Enum | O | 배송비 종류 → 01 : 무료 → 02 : 고정 배송비 → 03 : 상품 조건부 무료 → 04 : 수량별 차등, 수량별 차등은 조건추가에 따라 배송비를 최대 10개까지 설정 가능, 수량별차등 배송비는 dlvCnt1, dlvCnt2, dlvCst3 정보가 세트로 움직이고 1개 이상의 경우 [^]로 구분합니다. <dlvCstInstBasiCd>04</dlvCstInstBasiCd><dlvCst3>5000^1000^0</dlvCst3><dlvCnt1>1^10^100</dlvCnt1><dlvCnt2>9^99</dlvCnt2> → 05 : 1개당 배송비 → 07 : 판매자 조건부 배송비, 셀러오피스 > 회원정보 > 판매정보설정 메뉴에서 판매자 조건부 배송비 설정 후 아래의 코드로 등록하시면 됩니다. <dlvCstInstBasiCd>07</dlvCstInstBasiCd> → 08 : 출고지 조건부 배송비 2010.10.08 추가 → 09 : 11번가 통합 출고지 배송비 → 10 : 11번가해외배송조건부배송비 (11번가 해외 배송을 사용하는 경우) |
|  | dlvCst1 | String | X | 배송비 상품 조건부 무료(03), 고정 배송비(02) |
|  | dlvCst3 | String | X | 배송비 수량별 차등(04) |
|  | dlvCst4 | String | X | 배송비 1개당 배송비(05) |
|  | dlvCstInfoCd | Enum | X | 배송비 고정 배송비(02) 배송비 추가 안내 적용조건 : 선결제불가(02) → 01 : (상품상세참고) → 02 : (상품별 차등 적용) → 03 : (지역별 차등 적용) → 04 : (상품/지역별 차등) → 06 : (서울/경기 무료, 이외 추가비용) |
|  | PrdFrDlvBasiAmt | String | O | 상품조건부 무료 상품기준금액 상품조건부 무료(03) |
|  | dlvCnt1 | String | O | 수량별 차등 기준 ~이상 수량 수량별 차등(04) "수량별 차등"은 조건추가에 따라 기준 수량를 최대 10개까지 설정 가능 |
|  | dlvCnt2 | String | O | 수량별 차등 기준 ~이하 수량 수량별 차등(04) "수량별 차등"은 조건추가에 따라 기준 수량를 최대 9개까지 설정 가능 |
|  | bndlDlvCnYn | Enum | O | 묶음배송 여부 → Y : 가능 → N : 불가 |
|  | dlvCstPayTypCd | Enum | O | 결제방법 → 01 : 선결제/착불 가능 → 02 : 착불 → 03 : 선결제 |
|  | jejuDlvCst | String | O | 제주 제주 추가 배송비 |
|  | islandDlvCst | String | O | 도서산간 도서산간 추가 배송비 |
|  | addrSeqOut | String | O | 출고지 주소 코드 우선 SellerOffice 상품등록에서 출고지 주소가 등록이 되어있어야 합니다. 등록된 출고지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 출고지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 만일 출고지 주소를 생략하실 경우 기본주소로 자동 설정이 됩니다. 하여 상품수정을 하실경우 수정당시의 기본주소로 재설정이 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 출고지 코드 입력을 권장합니다. |
|  | outsideYnOut | Enum | X | 출고지 주소 해외 여부 "출고지 주소 해외 여부"는 출고지 주소가 해외일 경우에만 입력하시고 국내일 경우는 생략해 주세요. → Y : 출고지 해외 → N : 출고지 국내 |
|  | visitDlvYn | String | X | 방문수령추가 방문수령을 사용할 경우 Y |
|  | visitAddrSeq | String | X | 방문수령 주소 코드 방문수령 주소 시퀀스 코드를 입력 해주세요 |
|  | addrSeqOutMemNo | String | X | 통합 ID 회원 번호 출고지용 "통합 ID 회원 번호 (출고지용)"는 통합 출고지 사용하는 경우에만 입력해 주세요. |
|  | addrSeqIn | String | O | 반품/교환지 주소 코드 우선 SellerOffice 상품등록에서 반품/교환지 주소가 등록이 되어있어야 합니다. 등록된 반품/교환지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 반품/교환지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 만일 반품/교환지 주소를 생략하실 경우 기본주소로 자동 설정이 됩니다. 하여 상품수정을 하실 경우 수정당시의 기본주소로 재설정이 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 출고지 코드 입력을 권장합니다. |
|  | outsideYnIn | Enum | X | 반품/교환지 주소 해외 여부 "반품/교환지 주소 해외 여부"는 반품/교환지 주소가 해외일 경우에만 입력하시고 국내일 경우는 생략해 주세요. → Y : 반품/교환지 해외 → N : 반품/교환지 국내 |
|  | addrSeqInMemNo | String | X | 통합 ID 회원 번호 반품지용 "통합 ID 회원 번호 (반품지용)"는 통합 반품지 사용하는 경우에만 입력해 주세요. |
|  | abrdCnDlvCst | String | X | 해외취소 배송비 배송비는 10원단위로 입력하셔야 합니다. 3000(O), 2999(X), 2,900(X) 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. |
|  | rtngdDlvCst | String | O | 반품 배송비 배송비는 10원단위로 입력하셔야 합니다. 3000(O), 2999(X), 2,900(X) |
|  | exchDlvCst | String | O | 교환 배송비(왕복) 배송비는 10원단위로 입력하셔야 합니다. 3000(O), 2999(X), 2,900(X) |
|  | rtngdDlvCd | Enum | X | 초기배송비 무료시 부과방법 초기배송비 무료 시 부과방법 구분코드를 입력하지 않을 경우 편도반품배송비가 교환배송비보다 크거나 같은 경우에는 ’02’ 편도, 편도반품배송비가 교환배송비보다 작은 경우에는 ’01’왕복 코드가 자동 등록됩니다. → 01 : 왕복(편도x2) → 02 : 편도 |
|  | asDetail | String | O | A/S 안내 반드시 입력하셔야 하며 입력할 내용이 없으시면 . 이라도 입력해주셔야 합니다. 공백은 안됩니다. 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 최대 4,000 bytes 까지 입력 가능합니다. |
|  | rtngExchDetail | String | O | 반품/교환 안내 상품상세 페이지에 안내되는 내용으로, 반품/교환 문의를 줄이실 수 있습니다. 반드시 입력하셔야 하며 입력할 내용이 없으시면 . 이라도 입력해주셔야 합니다. 공백은 안됩니다. 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 최대 4,000 bytes 까지 입력 가능합니다. |
|  | dlvClf | Enum | O | 배송 주체 출고지에 따라 결정이 됩니다. 상품의 출고지가 판매자 출고지 인 경우: 업체 배송, 11번가 통합 ID의 출고지인 경우: 11번가 배송, 11번가 해외 통합 출고지인 경우: 11번가 해외배송 → 01 : 11번가 배송 (통합 ID의 출고지를 사용하는 경우) → 02 : 업체배송 (셀러가 배송을 처리하는 경우) → 03 : 11번가 해외 배송 (11번가 해외 통합 출고지를 사용하는 경우) 지정하지 않는 경우 default로 02(업체배송)으로 처리됩니다. |
|  | abrdInCd | Enum | O | 11번가 해외 입고 유형 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 상품의 출고지가 11번가 무료 픽업 가능 지역인 경우: 11번가 무료 픽업, 판매자 직접 발송인 경우: 판매자발송, 구매 대행인 경우: 구매 대행 → 01 : 11번가 무료 픽업 → 02 : 판매자발송 → 03 : 구매 대행 |
|  | prdWght | String | O | 상품 무게 g 단위로 입력 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. |
|  | ntShortNm | String | O | 생산지국가(통관용) 대표상품의 생산지국가를 선택하시면 됩니다. 아래 첨부파일을 참조 부탁 드립니다. |
|  | globalOutAddrSeq | String | O | 판매자 해외 출고지 주소 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 우선 SellerOffice 상품등록에서 출고지 주소(해외)가 등록이 되어있어야 합니다. 등록된 출고지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 출고지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 출고지 코드 입력을 권장합니다. |
|  | mbAddrLocation05 | Enum | O | 판매자 해외 출고지 지역 정보 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 해외 코드로 입력하시기 바랍니다. → 01 : 국내 → 02 : 해외 |
|  | globalInAddrSeq | String | O | 판매자 반품/교환지 주소 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 우선 SellerOffice 상품등록에서 반품/교환지 주소(해외)가 등록이 되어있어야 합니다. 등록된 반품/교환지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 반품/교환지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 반품/교환지 코드 입력을 권장합니다. |
|  | mbAddrLocation06 | Enum | O | 판매자 반품/교환지 지역 정보 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. → 01 : 국내 → 02 : 해외 |
|  | mnfcDy | String | X | 제조일자 |
|  | eftvDy | String | X | 유효일자 |
|  | ProductNotification |  | O | 상품정보제공고시 아래 첨부파일을 참조 부탁 드립니다. |
|  | type | String | O | 유형코드 |
|  | item |  | O | 항목정보 유형에 해당하는 항목정보 |
|  | code | String | O | 항목코드 |
|  | name | String | O | 항목값 날짜입력 방식은 YYYY/MM/DD (년/월/일) 형식으로 입력해야 합니다. |
|  | company | String | X | 제조사/수입사 제조사 or 수입사는 텍스트 형태로만 입력합니다. 제조사/수입사 모두 없을 시 "없음"으로 입력합니다. |
|  | modelNm | String | X | 모델명 모델명은 텍스트 형태로만 입력하며 모델명이 없을 시 "없음"으로 입력합니다. (예시 모델명 : 기본 라인 셔츠 SQBAB9401) |
|  | modelCd | String | X | 모델코드 등록하실 상품 모델의 고유한 식별정보로, 영문+숫자, 숫자, 영문 등으로 조합된 모델번호를 입력해주십시오. (예시 모델코드 : SQBAB9401) |
|  | mnfcDy | String | X | 출판/출시일자 카테고리가 도서/음반/DVD인 경우 입력해 주셔야 합니다. 출판일자를 허위로 기재할경우, 도서문화진흥법에 의해 처벌 받을 수 있습니다. |
|  | isbn13Cd | String | X | 도서 ISBN-13 코드 도서 카테고리 전용 |
|  | isbn10Cd | String | X | 도서 ISBN-10 코드 도서 카테고리 전용 |
|  | authorInfo | String | X | 저자 정보 도서 저자명 입력. (일반상품 등록 시에만 유효) |
|  | transInfo | String | X | 역자 정보 도서 역자(번역가) 정보 입력. (일반상품 등록 시에만 유효) |
|  | picInfo | String | X | 그림 정보 도서 삽화가/그림 작가 정보 입력. (일반상품 등록 시에만 유효) |
|  | mainTitle | String | X | 원제 카테고리가 도서인 경우 선택하여 입력하실 수 있습니다. 원제명은 한글50자, 영문/숫자 100자 이내로 입력해 주십시오. |
|  | artist | String | X | 아티스트/감독(배우) 카테고리가 음반/DVD인 경우 반드시 입력해 주셔야 합니다.(음반,음반(TAPE),DVD/비디오) 아티스트/감독(배우)명은 한글 50자,영문/숫자 100자 이내로 입력해 주십시오. |
|  | mudvdLabel | String | X | 음반 라벨 카테고리가 도서/음반/DVD>음반, 음반[TAPE]인 경우 선택하여 입력하실 수 있습니다. 레이블은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | maker | String | X | 제조사 카테고리가 도서/음반/DVD>음반, 음반[TAPE],DVD 인 경우 반드시 입력 하셔야 합니다.(음반,음반(TAPE),DVD/비디오) 레이블은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | albumNm | String | X | 앨범명 카테고리가 도서/음반/DVD>음반, 음반[TAPE] 인 경우 반드시 입력 하셔야 합니다.(음반,음반(TAPE)) 앨범명은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | dvdTitle | String | X | DVD 타이틀 카테고리가 도서/음반/DVD>DVD 인 경우 반드시 입력 하셔야 합니다.(DVD/비디오) DVD 타이틀은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | bcktExYn | String | X | 장바구니 담기 제한 장바구니 담기 제한은 Y/N으로 입력 됩니다. |
|  | prcCmpExpYn | Enum | X | 가격비교 사이트 노출 여부 가격비교사이트 노출은 선택사항이며 "노출함"을 권장합니다. → Y : 노출함 → N : 노출안함 |
|  | prcDscCmpExpYn | Enum | X | 가격비교 사이트 할인 적용 가격비교사이트 할인적용은 선택사항이며 "적용"을 권장합니다. → Y : 적용 → N : 적용안함 |
|  | martCPSAgreeYn | Enum | X | 통합마트 CPS 동의 여부 동의하시면 통합마트 전문관 및 특정 컬렉션에 노출될 수 있으며, 결제시 제휴수수료가 발생됩니다. → Y : 동의 → N : 미동의 |
|  | stdPrdYn | String | X | 신규상품여부 11번가 신규상품인경우, 값 Y로 등록 필수 미입력 시 상품유형이 일반배송상품인 경우 신규상품으로 등록됩니다. |
|  | ProductTag |  | X | 태그 목록 로드샵셀러와 아울렛셀러만 해당 항목을 사용할 수 있습니다. |
|  | tagName | String | X | 태그 로드샵셀러와 아울렛셀러만 해당 항목을 사용할 수 있습니다. |
|  | ProductLuxury |  | X | 우아(OOAh)서비스 상품 항목 ProductLuxury 우아(OOAh)서비스 상품 항목인 경우에만 입력바랍니다. 설정 하지 않을시에는 Element를 모두 삭제해 주세요. *우아 서비스는 신규상품으로만 생성 가능합니다. |
|  | grade | Enum | X | 우아(OOAh)서비스 상품 등급 우아(OOAh)서비스 상품 등급 우아서비스 상품상태가 중고상품인 경우 반드시 입력해야 합니다. 아래의 코드중 하나를 선택하여 입력해주세요. → 01 : S+ 미사용 새상품 (모든 부속품 포함, 구매 했을때와 동일한 상태) → 02 : S 새 상품 수준의 컨디션(택, 박스, 더스트백 등 보유, 일부 부속 품 없을 수 있음) → 03 : A+ 가벼운 사용흔적이 있으나 대체적으로 깨끗한 상품 → 04 : A 사용한 흔적이 존재하며 스크래치 및 얼룩이 다수 존재 → 05 : B 사용 흔적이 많은 컨디션 → 06 : 선택 안 함 *실제 상품 컨디션과 다르게 기입할 경우 불이익을 받을 수 있습니다. |
|  | Item |  | X | 구성품 항목 |
|  | code | Enum | X | 구성품 코드 구성품 코드 우아(OOAh)서비스 상품일 경우 구성품 입력이 가능합니다. 아래 항목들의 구성품이 존재하는 경우 해당 코드를 입력해주세요. (복수선택가능) → 457060438 : 인보이스/구매영수증 → 457060560 : 인보이스 홀더 → 457062067 : 개런티카드(보증서) → 457062244 : 더스트백(dust bag) → 457062563 : 택(tag) → 457062827 : 박스(box) → 1325006 : 쇼핑백(통합) → 1325006 : 북렛 → 88865761 : 선물패키지 |

#### 예제 (Sample Code)

- JAVA
- PHP
- ASP

```
import * **.HttpClient;
import * **.PostMethod;
import * **.RequestEntity;
import * **.StringRequestEntity;
public class test_api_product { //상품 등록
	public static void main(String[] args) {
		PostMethod post = new PostMethod("http://api.11st.co.kr/rest/prodservices/product");
		post.setRequestHeader("openapikey", "gty457h547rtyd456h78gy7456h758r5"); //SampleKey 사용불가
		StringBuffer buffer = new StringBuffer("<?xml version=\"1.0\" encoding=\"EUC-KR\"?>");
		buffer.append("<Product>");
		buffer.append(ProductData()); //너무 많아서 생략
		buffer.append("</Product>");
		HttpClient httpclient = new HttpClient();
		try {
			RequestEntity entity = new StringRequestEntity(buffer.toString(), "text/xml", "EUC-KR");
			post.setRequestEntity(entity);
			httpclient.executeMethod(post);
			System.out.println("[MSG] StatusCode : " + post.getStatusCode());
			System.out.println("[MSG] Result -Xml : " + post.getResponseBodyAsString());
		} catch(Exception e) {
			e.printStackTrace();
		} finally {
			post.releaseConnection();
		}
	}
}
```

```
<?php
//상품 등록
$data = <<<_EOT_
<?xml version="1.0" encoding="euc-kr" ?>
<Product>
//생략
</Product>
_EOT_;
//_EOT_ 앞에 어떠한 공백도 있으면 안됨
$ch = curl_init();
$headers = array("Content-type: text/xml;charset=EUC-KR", "openapikey:[MASKED_API_KEY]"); //SampleKey 사용불가
curl_setopt($ch, CURLOPT_URL, "http://api.11st.co.kr/rest/prodservices/product");
curl_setopt($ch, CURLOPT_HEADER, true);
curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POST, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, $data);
$return=curl_exec($ch);
echo "[MSG] Result -Xml : \n";
echo $return;
?>
```

```
<%
&#39;상품 등록
xmldata = "<?xml version=&#39;1.0&#39; encoding=&#39;euc-kr&#39; ?>"
xmldata = xmldata & "<Product>"
xmldata = xmldata & "<selMthdCd>01</selMthdCd> ...생략...<prcCmpExpYn>Y</prcCmpExpYn>"
xmldata = xmldata & "<Product>"

set api = createobject("msxml2.serverXmlhttp")
api.open "POST", "http://api.11st.co.kr/rest/prodservices/product", false
api.setRequestHeader "content-type","text/xml; charset=euc-kr"
api.setRequestHeader "openapikey","gty457h547rtyd456h78gy7456h758r5" &#39;SampleKey 사용불가
api.send xmldata

&#39;response.write "[statusCode : "&api.status&"]"
Response.Write api.responseText

set api = nothing
response.end
%>
```

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Auth Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| AuthMessage |  | O | ` 2011년 4월 8일 부터 인증 실패시 |  |
|  | resultCode | Enum | O | 에러코드 → 100 : OpenAPI Key가 누락되었습니다. → 200 : OpenAPI Key 에 해당하는 사용자 정보가 존재하지 않습니다. → 300 : SellerAPI 사용이 불가합니다. SellerAPI 사용시 승인이 필요합니다. |
|  | resultMessage | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>상품등록이 정상적으로 진행 되었습니다. 상품번호 : 52844137</message>
  <productNo>52844137</productNo>
  <resultCode>200/210</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 출력 결과 메시지 에러는 모두 메시지로 처리 됩니다. 메시지를 꼭 확인해 주세요. * 신규상품등록 했으나 일반상품으로 등록시 성공(code: 210) 처리됩니다. |
|  | productNo | String | O | 상품번호 상품등록시 11번가 상품코드가 발급됩니다. |
|  | resultCode | Enum | O | 결과코드 일반상품 성공 : 200 / 신규상품 성공 : 210 * 신규상품으로 등록했으나 정책에 위배시 일반상품으로 성공(200) 처리되는 부분 유의 → 200 : 성공 (일반상품등록) → 210 : 성공 (신규상품등록) → 400 : 상품 등록은 1일 500개 까지만 가능합니다. → 500 : 에러 상품등록실패 : 교환반품 안내는 반드시 입력하셔야 합니다. → 500 : 상품등록실패 : 1번째 옵션값1[Black Dandelion White/Mens 7]을 확인 하십시오. 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. → 500 : 상품등록실패 : Image URL 의 소스의 Content-Type이 이미지가 아니거나, gif/jpg/jpeg 가 아닙니다. Header[Content-Type:text/html; charset=iso-8859-1] → 500 : 상품등록실패 : 상품홍보문구는 28바이트 초과하여 입력하실 수 없습니다. → 500 : 상품 등록 실패: 회원 상태가 일시정지 상태입니다. 11번가 판매자 고객센터에 문의하여 회원 상태를 정상으로 변경 후 상품 등록이 가능합니다 |

#### Links

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 이름 / (Name) | 링크 / (Link) |
| --- | --- |
| 상품등록 예제샘플모음 | https://openapi.11st.co.kr/example/ProductExample1705.zip각 항목별 예제샘플모음 |
| 셀러오피스 매뉴얼(상품관리편) | https://i.011st.com/ui_img/seller/pdf/prod.pdf |
| certTypeCd | https://cdn.011st.com/upload/selleroffice/download/product/cert/Product_Cert_20250826_update.xlsx인증유형 등록항목 보기 |
| GBL hsCode | https://soffice.11st.co.kr/product/ProductAjax.tmall?method=getGlobalHsCodeManagerExcel |
| ntShortNm | https://soffice.11st.co.kr/product/ProductAjax.tmall?method=getNationExcel생산국가코드 엑셀 다운받기 |
| ProductNotification | https://soffice.11st.co.kr/product/BulkProductReg.tmall?method=goProductNotiPop공지사항 게시물 - [공지] 상품정보제공고시 개정에 따른 상품등록 항목 변경 건 참조 |
| orgnTypDtlsCd | https://i.011st.com/openapi/area.xlsx원산지지역코드 항목 보기 |
| 관리 브랜드 코드 | 공지사항 참조 |
| hscode | https://i.011st.com/openapi/hscode.xlsx |

### [ST-01-33] 상품수정/신규상품수정
- **전체순번**: `033` / **경로**: `공통 API > 상품 > 상품관리 > 상품수정/신규상품수정`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodservices/product/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1619`

#### Seller - 상품 - 상품수정/신규상품수정

API 상품수정/신규상품수정 서비스입니다. 각각의 Element에 유의해서 상품수정을 해주세요. 초기 개발시에는 반드시 Seller Office 상품등록과 병행해서 개발진행해주세요.

상품수정은 기존에 등록된 상품위에 수정될 데이터를 덮어쓰는 형태입니다. 기존 데이터는 사라지고 수정되는 정보로 교체됩니다. 수정시에도 등록처럼 XML 전문을 입력하셔야합니다. 상품수정은 Method Type 이 PUT 타입입니다. 상품등록과 Method Type 이 다르니 유의해주세요. API KEY 는 HttpHeaders 에서 읽어드립니다. 반드시 header에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요. XML 데이타는 InputStream 에서 읽어드립니다. 반드시 body에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/product/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | product number |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | abrdBuyPlace | Enum | X | 해외상품코드 SellerOffice 가입시에 글로벌셀러로 가입하셔야만 사용가능한 Element 입니다.. 해외 셀러 여부를 선택하셨다면 해외상품코드는 반드시 입력하셔야 합니다. 해당 사항이 없을 경우. 즉, 국내 셀러일 경우 생략해주세요. 11번가 담당MD와 상담해 주세요. → A : 해당 브랜드 정식 도매 → B : 해당 브랜드 직영 온,오프라인 매장(백화점포함) → C : 오프라인 아울렛 → D : 현지 온라인 쇼핑몰 → E : A~D에 해당되지 않는 구입처(경매 등) |
|  | abrdSizetableDispYn | Enum | X | 해외사이즈 조견표 노출여부 해외셀러에만 해당하는 부분이며, ‘Y’: 노출함, ‘N’: 노출 안함 으로 구분됩니다. 해당 필드는 선택사항이고, 입력하지 않을 시에는 디폴트 값인 노출함으로 등록됩니다. 기존 해외쇼핑상품의 경우 옵션 있는 경우 무조건 사이즈 조견표가 노출되었는데, 셀러가 상품의 사이즈 조견표 노출여부를 직접 설정할 수 있도록 추가 되었습니다. → Y : 노출 → N : 노출안함 |
|  | selMnbdNckNm | String | X | 닉네임 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 닉네임을 입력하지 않으면 대표 닉네임이 자동으로 등록됩니다. |
|  | selMthdCd | Enum | O | 판매방식 "판매방식"은 반드시 입력해주셔야 합니다. 현재 api 서비스에서는 "고정가판매"와 "예약판매", "중고판매"만 제공합니다. → 01 : 고정가판매 → 02 : 사용안함 → 03 : 사용안함 → 04 : 예약판매 → 05 : 중고판매 |
|  | dispCtgrNo | String | O | 카테고리번호 최하위 카테고리만 입력가능합니다. 세카테고리를 입력하셔야 하며 세카테고리가 없는 경우 소카테고리를 입력하셔야 합니다. 카테고리번호 조회 서비스를 이용하여 실시간 조회가 가능합니다. 카테고리 수정은 세카테고리 (혹은 소카테고리) 까지만 가능합니다. 대카테고리, 중카테고리를 변경하고자 할 경우 상품을 새로 등록해주세요. 신규상품은 카테고리 수정이 불가합니다. |
|  | PartnerCategory |  | X | 제휴사 카테고리 제휴사 카테고리를 입력해 주세요. 카테고리가 오매핑 되어도 입력 정보를 통해 카테고리 매핑을 강화하여 검색 노출에 도움이 될 수 있습니다. |
|  | leafCategoryYn | Enum | X | 리프카테고리 여부(최하위 카테고리) 입력한 제휴카테고리가 리프카테고리(최하위 카테고리)인지 여부를 입력해주세요. → Y : 리프카테고리 Yes → N : 리프카테고리 No |
|  | categoryName1 | String | X | 대분류명 제휴사 카테고리 대분류명 |
|  | categoryName2 | String | X | 중분류명 제휴사 카테고리 중분류명 |
|  | categoryName3 | String | X | 소분류명 제휴사 카테고리 소분류명 |
|  | categoryName4 | String | X | 세분류명 제휴사 카테고리 세분류명 |
|  | lastCategoryNo | String | X | 마지막노드 카테고리번호 제휴사 마지막노드 카테고리번호 |
|  | originDispCtgrNo | String | O | 카테고리 번호 수정 고정 값이 1이면 범주 수정이 수행됩니다. 범주 번호 편집 제품 등록 중에는 요소를 포함하지 않아야합니다. 다른 수정과 달리 범주 번호를 편집하려면 범주 번호 편집 요소가 있어야합니다. 범주 번호 편집 요소가 없으면 범주 번호는 편집되지 않습니다. 신규상품은 카테고리 수정이 불가합니다. |
|  | prdTypCd | Enum | O | 서비스 상품 코드 상품 유형을 구분하는 코드입니다. 특별한 사유가 없는 한 01(일반배송상품)으로 등록합니다. 여행/제휴 상품은 여행 상품등록처리 API를 이용해 주시기 바랍니다.(담당 MD 사전 권한 필수) → 01 : 일반배송상품 → 10 : SMS 전송상품(배송없이 메시지로 전송되는 상품) |
|  | hsCode | String | O | H.S Code 대한민국 관세청에 신고되는 HSCode 입니다. 해외쇼핑 통합배송 상품과, 이태리직배송상품인 경우에만 필수 설정합니다. SO 혹은 PO의 상품등록 카테고리에서 기본 HSCode를 확인 하실 수 있습니다. 상품별 성격에 맞는 HSCode를 선택하셔야 하며, 잘못 등록하여 문제가 발생할 경우 셀러분께서 해결하셔야 합니다. 아래 첨부파일을 참조 부탁 드립니다. |
|  | prdNm | String | O | 상품명 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 100자로 제한됩니다. 입력이 불가한 특수문자가 포함될 경우, 해당 문자는 상품명에서 자동 미노출처리 됩니다 *클린 상품명은 검색 노출에 도움이 될 수 있습니다. |
|  | prdNmEng | String | X | 영문 상품명 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 100Byte 로 제한됩니다. 영문/숫자 100자 이내로 입력해 주십시오. 입력이 불가한 특수문자가 포함될 경우, 해당 문자는 상품명에서 자동 미노출처리 됩니다. [자세히보기] |
|  | advrtStmt | String | X | 상품홍보문구 홍보문구 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 28Byte로 제한됩니다. 한글 14자, 영문/숫자 28자 이내로 입력을 권장합니다. 클린 홍보문구는 검색 노출에 도움이 될 수 있습니다. |
|  | brand | String | O | 브랜드 브랜드를 정확히 입력하면 해당 상품의 검색 노출이 더 많아집니다. 브랜드는 텍스트 형태로만 입력 브랜드 관련 서비스에 전시를 위해서는 브랜드명을 정확히 입력해 주셔야 합니다. 특히 스펠링에 유의해주세요. *브랜드가 없을 시, &#39;알수없음&#39;을 입력해 주십시오. *아래 브랜드 코드를 입력 시, 브랜드 값을 입력하지 않아도 됩니다. |
|  | apiPrdAttrBrandCd | String | X | 관리 브랜드 코드 관리 브랜드 코드를 입력해주세요. 코드 리스트는 공지사항 별도 참조. 브랜드 코드 직접 입력시, 위의 brand 입력 값보다 우선해서 적용됩니다. |
|  | rmaterialTypCd | Enum | O | 원재료 유형 코드 → 01 : 농산물 → 02 : 수산물 → 03 : 가공품 → 04 : 원산지 의무 표시대상 아님 → 05 : 상품별 원산지는 상세설명 참조 |
|  | orgnTypCd | Enum | X | 원산지 코드 → 01 : 국내. 국내원산지 코드를 같이 입력해야 합니다. → 02 : 해외. 해외원산지 코드를 같이 입력해야 합니다. → 03 : 기타. 원산지명을 입력해야합니다. |
|  | orgnDifferentYn | String | X | 원산지가 다른 상품 같이 등록 원산지가 한 군데 이상인 경우 &#39;Y&#39;입력해주세요. |
|  | orgnTypDtlsCd | String | X | 원산지 지역 코드 원산지 코드가 "국내", "해외"일 경우 원산지 지역 코드 값을 입력하셔야 합니다. |
|  | orgnNmVal | String | X | 원산지명 원산지 코드가 "기타"일 경우 원산지명을 입력하셔야 합니다. |
|  | ProductRmaterial |  | X | 원재료 정보 원재료 유형이 가공품(03)일 경우 원재료 정보를 입력하셔야 합니다. 상품은 최대 10개, 상품의 원재료 성분 정보는 최대 5개까지 등록 가능합니다. |
|  | rmaterialNm | String | O | 원재료 상품명 |
|  | ingredNm | String | O | 원료명 |
|  | orgnCountry | String | O | 원산지 |
|  | content | String | O | 함량 |
|  | beefTraceStat | Enum | O | 축산물 이력번호 → 01 : 이력번호 표시대상 제품 → 02 : 이력번호 표시대상 아님 → 03 : 상세설명 참조 |
|  | beefTraceNo | String | X | 이력번호 표시대상 제품 01 : 이력번호 표시대상제품 선택시 이력번호 표시대상 제품(xxxx)에 들어갈 내용을 입력합니다. 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 글자수는 20Byte 로 제한됩니다. 한글 10자, 영문/숫자 20자 이내로 입력해 주십시오. |
|  | sellerPrdCd | String | X | 판매자 상품코드 중복이 가능하며 본 코드값으로 11번가 상품 조회 등이 가능합니다. 필수값이 아니며 생략 가능합니다. |
|  | suplDtyfrPrdClfCd | Enum | O | 부가세/면세상품코드 면세상품 선택시, 세무/법률적 책임은 판매자님께 있습니다. → 01 : 과세상품 → 02 : 면세상품 → 03 : 영세상품 |
|  | yearEndTaxYn | Enum | O | 연말정산 소득공제 여부 도서/음반, 티켓/공연, ebook, 쇼킹티켓 (단, 도서/음반 카테고리 중 음반, DVD, 잡지는 소득공제 제외) 상품에 한하여 연말정산 소득 공제여부를 설정해주세요. Y(환급가능) 외 공백(null값) 또는 다른 문자열 등록 시 N(환급불가)으로 자동 설정됩니다. → Y : 환급 가능 → N : 환급 불가 |
|  | forAbrdBuyClf | Enum | O | 해외구매대행상품 여부 SellerOffice 가입 시에 글로벌셀러로 가입한 경우에만 사용할 수 있습니다. 일반 셀러인 경우 생략해주세요. 해외거주 글로벌셀러는 일반판매상품(01)로만 등록가능합니다. 문의사항이 있으시면 11번가 담당MD와 상담해 주세요. → 01 : 일반판매상품 → 02 : 해외판매대행상품 |
|  | importFeeCd | Enum | X | 관부가세 포함 여부 해외 구매대행상품에 대해서 관부가세 포함 여부를 설정합니다. → 01 : 포함 → 02 : 미포함 → 03 : 표시하지 않음 |
|  | prdStatCd | Enum | X | 상품상태 상품상태 주문제작상품으로 등록하시면 구매자의 취소/반품/교환이 불가능하여 클레임이 발생할 수 있으니 신중하게 등록해주시기 바랍니다. Open API로 주문제작상품 등록 시, 판매자가 위 내용에 대해 숙지한 후 동의한 것으로 간주됩니다. *신규상품의 경우 08(반품상품), 09(스크래치상품) 사용이 불가능합니다. → 01 : 새상품 → 02 : 중고상품 (판매방식이 "중고판매"인 경우만 선택가능합니다.) → 03 : 재고상품 → 04 : 리퍼상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 05 : 진열상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 07 : 희귀소장품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 08 : 반품상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 09 : 스크래치상품(판매방식이 "중고판매"인 경우만 선택가능합니다.) → 10 : 주문제작상품 |
|  | useMon | String | X | 사용개월수 사용개월수 판매방식이 중고판매인 경우 반드시 입력해 주셔야 합니다. 사용개월수는 1개월 이상을 입력하셔야 합니다. 사용개월수를 알 수 없을 경우 99999을 입력하세요. |
|  | gradeRefur | Enum | X | 리퍼 상품 등급 판매 방식이 05 : 중고판매, 상품상태를 02: 중고상품, 04: 리퍼상품, 05 : 전시(진열)상품로 선택했을 경우 반드시 입력해야 합니다. 아래의 코드 중 하나를 선택하여 입력해주세요. *선택하지 않을 경우 상품 등급이 A로 자동 입력됩니다. *신규 상품에만 해당됩니다. → 01 : S+ 단순 변심 반품 또는 포장만 개봉된 미사용 새상품 → 02 : S 전문인력의 품질향상 공정을 통한 새상품 수준의 상품 → 03 : A+ 미세 스크래치가 있으나, 대체적으로 깨끗한 상품 → 04 : A 스크래치나 사용감이 있으나, 사용상에 문제가 없는 상품 |
|  | paidSelPrc | String | X | 구입당시 판매가 판매방식이 중고판매인 경우 반드시 입력해 주셔야 합니다. ,없이 숫자만 입력하세요. 50,000(X) 50000(O) |
|  | exteriorSpecialNote | String | X | 외관/기능상 특이사항 판매방식이 중고판매인 경우 반드시 입력해 주셔야 합니다. <![CDATA[ ]]> 로 내용을 묶어 주세요. |
|  | minorSelCnYn | Enum | O | 미성년자 구매가능 미성년자 구매불가를 선택하시면, 미성년자 회원에게 상품이미지가 노출되지 않으며 &#39;19금&#39;으로 표시됩니다. 구매불가 상품을 구매가능으로 표시한 경우, 판매금지 처리 될 수 있습니다. → Y : 가능 → N : 불가능 |
|  | prdImage01 | String | O | 대표 이미지 URL 이미지는 11번가 서버가 다운로드하여 600 x 600 사이즈로 리사이징 한뒤 11번가 이미지서버에 저장 됩니다. 이미지 확장자는 jpg, jpeg, png, webp 만 사용가능합니다. 이미지 url 호출시 "Content-Type" 이 정의가 되어있지 않으면 이미지 다운로드가 이루어 지지 않습니다. 클린 이미지는 검색 노출에 도움이 될 수 있습니다. |
|  | prdImage02 | String | X | 추가 이미지 1 URL 등록된 추가이미지1을 삭제하려면 <prdImage02></prdImage02>와 같이 element 내용을 삭제해 주세요. |
|  | prdImage03 | String | X | 추가 이미지 2 URL 등록된 추가이미지2를 삭제하려면 <prdImage03></prdImage03>와 같이 element 내용을 삭제해 주세요. |
|  | prdImage04 | String | X | 추가 이미지 3 URL 등록된 추가이미지3을 삭제하려면 <prdImage04></prdImage04>와 같이 element 내용을 삭제해 주세요. |
|  | prdImage09 | String | X | 카드뷰 이미지2 쇼킹딜/카드뷰 이미지 사이즈: [2:1비율] |
|  | htmlDetail | String | O | 상세설명 iframe 사용은 가능합니다. html 을 입력하실 경우 <![CDATA[ ]]> 로 묶어 주세요. 외부로의 링크는 제한되며 자세한 사항은 상세설명 물음표를 참조해 주세요. html을 입력하는 경우 일부 스크립트 및 스타일 태그는 제한되니 SellerOffice 상품등록에서 상세설명 html 미리보기를 반드시 테스트해 주세요. html guide를 준수하여 입력하면, 구매 고객이 옵션 찾기가 편리해집니다. Guide를 이용하여 상세설명을 등록해 보세요. |
|  | ProductCertGroup |  | O | 인증정보그룹 |
|  | crtfGrpTypCd | Enum | O | 인증정보그룹번호 인증정보그룹번호가 존재하지 않는 식품 인증의 경우, 해당 값을 입력하지 않습니다. 전기용품/생활용품, 어린이제품, 방송통신기자재, 생활화학 및 살생물제품에 대한 인증정보 입력이 필수인 카테고리일 경우 01, 02, 03, 04의 인증정보를 모두 입력해주세요. (식품 인증은 인증구분, 인증여부, 인증면제 사유 입력이 불필요합니다.) → 01 : 전기용품/생활용품 KC인증 → 02 : 어린이제품 KC인증 → 03 : 방송통신기자재 KC인증 → 04 : 생활화학 및 살생물제품 |
|  | crtfGrpObjClfCd | Enum | O | 인증대상여부 인증정보그룹번호가 01, 02, 03, 04인 경우 인증대상여부 값을 필수 입력해야 합니다. (인증정보그룹번호 01 : 인증대상여부 01, 02, 03 택 1 사용 가능 / 인증정보그룹번호 02 : 인증대상여부 01, 03 택 1 사용 가능 / 인증정보그룹번호 03 : 인증대상여부 01, 03 택 1 사용 가능 / 인증정보그룹번호 04 : 인증대상여부 04, 05 택 1 사용 가능) → 01 : KC인증대상 → 02 : KC면제대상 → 03 : KC인증대상 아님 → 04 : 생활화학 및 살생물제품 대상 → 05 : 생활화학 및 살생물제품 대상 아님 |
|  | crtfGrpExptTypCd | Enum | O | KC인증면제유형 인증대상여부가 02인 경우 KC인증면제유형 값을 필수 입력해야 합니다. → 02 : 구매대행면제대상 → 03 : 병행수입면제대상 |
|  | ProductCert |  | O | 인증정보 인증정보는 최대 100개 까지만 제공합니다. |
|  | certTypeCd | Enum | O | 인증유형 → 108 : 유기농산물 → 109 : 무농약농산물 → 110 : 저농약농산물 → 111 : 유기축산물 → 112 : 무항생제축산물 → 113 : 친환경수산물 → 114 : 위해요소 중점관리(HACCP) → 115 : 농산물 우수관리인증(GAP) → 116 : 가공식품 표준화인증(KS) → 117 : 유기가공식품 인증 → 118 : 수산물 품질인증 → 119 : 수산특산물 품질인증 → 120 : 수산전통식품 품질인증 → 122 : 건강기능식품 광고심의 → 101 : [생활용품] 안전인증 → 103 : [생활용품] 안전확인 → 124 : [생활용품] 공급자적합성확인 → 123 : [생활용품] 어린이보호포장 → 102 : [전기용품] 안전인증 → 104 : [전기용품] 안전확인 → 127 : [전기용품] 공급자적합성확인 → 132 : [전기용품/생활용품] 상품상세설명 참조 → 128 : [어린이제품] 안전인증 → 129 : [어린이제품] 안전확인 → 130 : [어린이제품] 공급자적합성확인 → 134 : [어린이제품] 상품상세설명 참조 → 105 : [방송통신기자재] 적합성평가 (적합인증, 적합등록) → 131 : 해당없음(대상이 아닌 경우) → 135 : [방송통신기자재] 상품상세설명 참조 → 133 : [생활화학 및 살생물제품] 자가검사번호 → 136 : [생활화학 및 살생물제품] 상품상세설명 참조 |
|  | certKey | String | O | 인증번호 |
|  | ProductMedical |  | X | 의료기기 품목허가 |
|  | medNum1 | String | O | 의료기기 품목허가번호 |
|  | medNum2 | String | O | 의료기기 판매업신고 기관 및 번호 |
|  | medNum3 | String | O | 의료기기사전광고심의번호 |
|  | reviewDispYn | String | X | 상품리뷰/후기 전시여부 |
|  | reviewOptDispYn | String | X | 상품리뷰/후기 옵션 노출여부 |
|  | selTermUseYn | Enum | X | 판매기간 → Y : (항목삭제)설정함. 판매기간 설정이 가능합니다. → N : 설정안함. (고정가판매의 경우만) 설정날짜로부터 3년으로 설정됩니다. |
|  | selPrdClfCd | Enum | X | 판매기간코드/예약기간코드 예약기간 등록예제 - http://openapi.11st.co.kr/example/reservationPeriod.txt → 0:100 : 판매기간 직접입력. 판매방식 - "고정가판매" 일 경우만 사용가능 → 3:101 : 3일 → 5:102 : 5일 → 7:103 : 7일 → 15:104 : 15일 → 30:105 : 30일(1개월) → 60:106 : 60일(2개월) → 90:107 : 90일(3개월) → 120:108 : 120일(4개월) → 1y:109 : 1년 → 3y:110 : 3년 → 3:401 : 3일 → 5:402 : 5일 → 7:403 : 7일 → 15:404 : 15일 → 30:405 : 30일(1개월) → 60:406 : 60일(2개월) → 90:407 : 90일(3개월) → 0:400 : 예약기간 직접입력 |
|  | aplBgnDy | String | X | 판매 시작일/예약 시작일 |
|  | aplEndDy | String | X | 판매 종료일/예약 종료일 2999/12/31 들어오면 최대3년으로 처리 |
|  | setFpSelTermYn | Enum | X | 예약판매 상품의 고정가 판매기간 설정 → Y : 설정함 → N : 설정안함 |
|  | selPrdClfFpCd | Enum | X | 판매기간코드 판매기간코드 예약판매 후 고정가판매 인 경우, 고정가 판매기간 설정 - Y인 경우만 사용가능. → 0:100 : 설정안함 → 3:101 : 3일 → 5:102 : 5일 → 7:103 : 7일 → 15:104 : 15일 → 30:105 : 30일(1개월) → 60:106 : 60일(2개월) → 90:107 : 90일(3개월) → 120:108 : 120일(4개월) → 1y:109 : 1년 → 3y:110 : 3년 |
|  | wrhsPlnDy | String | X | 입고예정일 입고예정일은 판매종료일과 같은 날, 혹은 그 이후로 설정해 주셔야 하며, 주문처리 시, 최대 15일에 한해서 1회 연장할 수 있습니다. 입력하신 입고예정일은 상품상세 페이지에 안내되며, 입고예정일 지연 시, 신용점수가 차감되오니, 유의해 주십시오. |
|  | contractCd | Enum | X | 약정코드 휴대폰 카테고리에 상품 등록시 필수로 설정하셔야 합니다. → 01 : 일반 약정 단말기 → 02 : 요금제 약정 단말기 |
|  | chargeCd | String | X | 요금제 코드 요금제 약정 단말기인 경우 반드시 입력하셔야 합니다. |
|  | periodCd | Enum | X | 약정기간 코드 → 01 : 무약정 → 02 : 12개월 → 03 : 18개월 → 04 : 24개월 → 05 : 30개월 → 06 : 36개월 |
|  | phonePrc | String | X | 단말기 출고 가격 ,없이 숫자만 입력하세요. 60,000(X) 60000(O) |
|  | maktPrc | String | X | 정가 카테고리가 도서인 경우 반드시 입력해 주셔야 합니다.(음반, DVD/블루레이제외) 도서 정가제 관련 규정을 준수하여 등록하셔야 합니다. 도서정가제 규정을 위반하거나 정가를 허위로 등록할 경우 법적 책임은 판매자에게 있으며, 판매중지 등의 불이익을 받을 수 있습니다. 도서 정가제: 18개월 미만의 신간도서의 경우 정가의 10% 이내 할인, 적립율은 판매가의 최대 10% 이내 적용 가능합니다.(마일리지 등 합산 적립) |
|  | recommendRetailPrice | String | X | 권장소비자가 상품상세에서 권장소비자가(정가) 기준으로 할인율을 표기하기 위해 입력합니다. (상품상세에서 해당 할인율 표기 예정으로 아직 미서비스 중입니다.) |
|  | selPrc | String | O | 판매가 판매가는 10원 단위로, 최대 10억 원 미만으로 입력 가능합니다. 판매가 정보 수정 시, 최대 50% 인상/80% 인하까지 수정하실 수 있습니다. 서비스이용료는 카테고리/판매가에 따라 다르게 적용될 수 있습니다. |
|  | cuponcheck | Enum | X | 기본즉시할인 설정여부 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. S : 기존값 유지(상품수정) 는 상품수정시에만 입력가능합니다. 쿠폰에 대한 수정이 일어나지 않습니다. → Y : 설정함 → N : 설정안함 → S : 기존값 유지(상품수정) |
|  | dscAmtPercnt | String | X | 할인수치 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 판매가에서(xxxx)에 들어갈 수치를 입력합니다. |
|  | cupnDscMthdCd | Enum | X | 할인단위 코드 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : 원 → 02 : % |
|  | cupnUseLmtDyYn | Enum | X | 할인 적용기간 설정여부 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. → Y : 설정함 → N : 설정안함 |
|  | cupnIssEndDy | String | X | 할인적용기간 종료일 "기본즉시할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. |
|  | pay11YN | Enum | X | 11Pay Point 지급 설정여부 "11Pay Point 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | pay11Value | String | X | 적립수치 "11Pay Point 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 판매가에서(xxxx) 에 들어갈 수치를 입력합니다. |
|  | pay11WyCd | Enum | X | 적립단위 코드 11pay Point 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | mileageYN | Enum | X | 마일리지 지급 설정여부 "마일리지 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | mileageValue | String | X | 적립수치 "마일리지 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 판매가에서(xxxx) 에 들어갈 수치를 입력합니다. |
|  | mileageWyCd | Enum | X | 적립단위 코드 "마일리지 지급"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | intFreeYN | Enum | X | 무이자 할부 제공 설정여부 "무이자 할부 제공"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | intfreeMonClfCd | Enum | X | 개월수 "무이자 할부 제공"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 05 : 2개월 → 01 : 3개월 → 06 : 4개월 → 07 : 5개월 → 02 : 6개월 → 08 : 7개월 → 09 : 8개월 → 03 : 9개월 → 10 : 10개월 → 11 : 11개월 → 04 : 12개월 |
|  | pluYN | Enum | X | 복수구매할인 설정 여부 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | pluDscCd | Enum | X | 복수구매할인 설정 기준 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : 수량기준 → 02 : 금액기준 |
|  | pluDscBasis | String | X | 복수구매할인 기준 금액 및 수량 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | pluDscAmtPercnt | String | X | 복수구매할인 금액/율 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | pluDscMthdCd | Enum | X | 복수구매할인 구분코드 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | pluUseLmtDyYn | Enum | X | 복수구매할인 적용기간 설정 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | pluIssStartDy | String | X | 복수구매할인 적용기간 시작일 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. |
|  | pluIssEndDy | String | X | 복수구매할인 적용기간 종료일 "복수 구매할인"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "할인 적용기간 설정"을 하실 경우에만 Element를 입력해 주세요. |
|  | hopeShpYn | Enum | X | 희망후원 지급 설정 여부 "희망후원"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 설정함 → N : 설정안함 |
|  | hopeShpPnt | String | X | 적립수치 "희망후원"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | hopeShpWyCd | Enum | X | 적립단위 코드 "희망후원"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : % → 02 : 원 |
|  | optSelectYn | String | X | 선택형 옵션 여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | txtColCnt | String | X | 고정값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 옵션을 등록하실 경우 1 고정값을 주셔야 합니다. |
|  | optionAllQty | String | X | 멀티옵션 일괄재고수량 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 재고 수량 설정이 api 에서는 불가합니다. 일괄설정만 가능. |
|  | optionAllAddPrc | String | X | 멀티옵션 옵션가 0원 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 옵션가 설정이 api 에서는 불가합니다. 0원만 입력 가능. |
|  | optionAllAddWght | String | O | 멀티옵션 일괄옵션추가무게 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 옵션무게 설정이 api 에서는 불가합니다. 일괄설정만 가능. |
|  | prdExposeClfCd | Enum | X | 상품상세 옵션값 노출 방식 선택 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 00 : 등록순 → 01 : 옵션값 가나다순 → 02 : 옵션값 가나다 역순 → 03 : 옵션가격 낮은 순 → 04 : 옵션가격 높은 순 |
|  | optMixYn | Enum | X | 전체옵션 조합여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 정의한 전체 옵션값이 조합되어 멀티옵션으로 등록 → N : 옵션 매핑Key에 존재하는(선택 된) 값으로만 멀티 옵션 등록 |
|  | ProductOption |  | X | ProductOption "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | useYn | Enum | O | 옵션상태 멀티옵션일 경우는 지원하지 않는 기능입니다. → Y : 사용함 → N : 품절 |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colValue0 | String | O | 옵션값 한글 25자/영문(숫자)50자 까지만 입력가능하며 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. 한 상품안에서 옵션값은 중복이 될수 없습니다. |
|  | colCount | String | O | 옵션재고수량 멀티옵션일 경우는 일괄설정이 되므로 입력하시면 안됩니다. 옵션상태(useYn)가 N일 때만 0 입력 가능합니다. |
|  | colSellerStockCd | String | O | 셀러재고번호 셀러가 사용하는 재고번호 |
|  | optionImage | String | X | 옵션이미지 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductRootOption |  | X | ProductRootOption "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | colTitle | String | O | 옵션명 최대 공백포함 25자까지만 입력가능하며 일반상품의 경우 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. |
|  | ProductOption |  | O | ProductOption |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colValue0 | String | O | 옵션값 한글 25자/영문(숫자)50자 까지만 입력가능하며 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. 한 상품안에서 옵션값은 중복이 될수 없습니다. |
|  | optionImage | String | X | 옵션이미지 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductOptionExt |  | X | ProductOptionExt "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | ProductOption |  | O | ProductOption |
|  | useYn | Enum | O | 옵션상태 멀티옵션일 경우는 지원하지 않는 기능입니다. → Y : 사용함 → N : 품절 |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colOptCount | String | O | 선택형 멀티옵션 재고수량 옵션 조합여부 구분 값을 N으로 사용하는 경우, 해당 컬럼을 이용하여 재고수량의 입력이 가능합니다. |
|  | colCount | String | O | 옵션재고수량 멀티옵션일 경우는 일괄설정이 되므로 입력하시면 안됩니다. 옵션상태(useYn)가 N일 때만 0 입력 가능합니다. |
|  | optWght | String | O | 옵션추가무게 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 옵션 등록시 필수입니다. 단위 g |
|  | colSellerStockCd | String | O | 셀러재고번호 셀러가 사용하는 재고번호 |
|  | optionMappingKey | String | O | 옵션매핑Key 멀티옵션의 조합된 옵션을 매핑하기 위한 Key(예: 옵션명1:옵션값1†옵션명2:옵션값2) |
|  | optionImage | String | X | 옵션이미지 optionIm옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductCustOption |  | X | 옵션등록 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 구매자작성형 옵션은 5개까지 등록 가능합니다. |
|  | colOptName | String | O | 구매자 작성형 옵션명 최대 공백포함 25자까지 입력가능하며 일반상품의 경우 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. |
|  | colOptUseYn | Enum | O | 옵션 사용 여부 → Y : 사용함 → N : 사용안함 |
|  | optUpdateYn | Enum | O | 옵션 수정여부 상품등록시가 아닌 상품 수정시에만 입력해 주세요. 상품 수정시 옵션(구매자 작성형 동일) 정보 수정이 없을 시에는 "N"으로 값을 넘겨 주세요. 수정 처리가 좀 더 빠르게 이루어 집니다. 옵션 수정이 있을 경우는 "Y"으로 넘겨 주세요. 기존 상품 수정과 동일하게 전체 상품 수정으로 이루어 집니다. 해당 element를 생락하실 경우는 Defalt 값으로 "N"으로 인식하여 옵션 정보는 수정이 이루어 지지 않습니다. → Y : 옵션 정보 수정 → N : 옵션 정보 수정하지 않음 |
|  | useOptCalc | String | X | 계산형옵션 설정여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 등록 : 계산형 옵션 정보 입력 시 사용, 미입력 사용안함 수정 : Y : 사용, N : 삭제 계산형 옵션은 가구/수납가구/학생가구, 침구/커튼/카페트, 홈/인테리어/DIY 카테고리에서만 사용 가능합니다. 계산형 옵션은 조합형 옵션을 최소 1개 이상 함께 등록해야 사용 가능합니다. 계산형 옵션은 작성형 옵션과 동시에 사용할 수 없습니다. 독립형 옵션을 사용하면 계산형 옵션을 사용할 수 없습니다. 판매최소값, 판매최대값, 단가기준값, 판매단위-숫자는 숫자로 입력하세요. 초기 개발시에는 옵션등록과 SellerOffice 상품등록과 반드시 병행하시면서 개발해주셔야 합니다. * 11번가 상품의 경우 해당 옵션 지정이 불가능합니다. |
|  | optCalcTranType | Enum | X | 계산형 옵션 타입설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → reg : 등록 → upd : 수정 |
|  | optTypCd | String | X | 계산형옵션구분값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | optItem1Nm | String | X | 첫번째 계산형 옵션명 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 최대 20byte, 초과 내용은 삭제 |
|  | optItem1MinValue | String | X | 첫번째 계산형 옵션 판매최소값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optItem1MaxValue | String | X | 첫번째 계산형 옵션 판매최대값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optItem2Nm | String | X | 두번째 계산형 옵션명 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 최대 20byte, 초과 내용은 삭제 |
|  | optItem2MinValue | String | X | 두번째 계산형 옵션 판매최소값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optItem2MaxValue | String | X | 두번째 계산형 옵션 판매최대값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | optUnitPrc | String | X | 단가기준값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 0.001~1,000,000 |
|  | optUnitCd | Enum | X | 기준 단위코드 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 01 : mm → 02 : cm → 03 : m |
|  | optSelUnit | String | X | 판매단위-숫자 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 입력 숫자 범위 1~1,000,000 |
|  | ProductComponent |  | X | 추가구성상품 "추가구성상품등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. http://i.011st.com/product/manual/safetyCertificationInformation1_0701.txt |
|  | addPrdGrpNm | String | O | 추가상품명 추가 구성상품에 그룹핑이 가능합니다. 같은 그룹네임끼리 묶어집니다. |
|  | compPrdNm | String | O | 추가상품값 공백 포함 40자 까지만 입력가능하며 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. |
|  | sellerAddPrdCd | String | O | 판매자추가상품번호 중복이 가능합니다. 필수값이 아니며 생략 가능합니다. |
|  | addCompPrc | String | O | 추가구성 가격 |
|  | compPrdQty | String | O | 판매수량 |
|  | compPrdVatCd | Enum | O | 부가세 → 01 : 과세상품 → 02 : 면세상품 → 03 : 영세상품 |
|  | addUseYn | Enum | O | 상태 → Y : 사용함 → N : 사용안함 |
|  | addPrdWght | String | O | 추가 구성 무게 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 추가구성 등록시 필수입니다. 단위 g |
|  | prdSelQty | String | X | 재고수량 재고 수량은 반드시 입력하셔야 하며 옵션이 있을 경우 입력값과 상관없이 옵션수량의 총합으로 자동계산 되어 반영됩니다. 재고는 0으로 입력할 수 없습니다. 상품 판매 중단을 원하시면 판매중지 처리하시기 바랍니다. |
|  | selMinLimitTypCd | Enum | X | 최소구매수량 설정코드 "최소구매수량" 서비스를 이용하지 않으신다면 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. 구매 제한 해당 제한 기간은 한달(30일)입니다. → 00 : 제한 안함 → 01 : 1회 제한 |
|  | selMinLimitQty | String | X | 최소구매수량 개수 "최소구매수량" 서비스를 이용하지 않으신다면 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. |
|  | selLimitTypCd | Enum | X | 최대구매수량 설정코드 "최대구매수량" 서비스를 이용하지 않으신다면 "설정코드"와 상관없이 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. → 00 : 제한 안함 → 01 : 1회 제한 → 02 : 기간 제한 |
|  | selLimitQty | String | X | 최대구매수량 개수 "최대구매수량" 서비스를 이용하지 않으신다면 "설정코드"와 상관없이 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. |
|  | townSelLmtDy | String | X | 최대구매수량 재구매기간 "최대구매수량" 서비스를 이용하지 않으신다면 "설정코드"와 상관없이 Element를 생략해 주세요. 자동 "제한 안한(00)"으로 설정됩니다. |
|  | useGiftYn | Enum | X | 사은품 정보 사용여부 → Y : 사용함 → N : 사용안함 |
|  | ProductGift |  | X | ProductGift |
|  | giftInfo | String | O | 사은품 정보 특수문자 등이 포함되어 있을 경우, <![CDATA[]]>로 묶어주세요. 글자수는 200byte로 제한됩니다. 한글100자, 영문/숫자 200자 이내로 입력해 주십시오. |
|  | giftNm | String | O | 사은품명 입력 특수문자 등이 포함되어 있을 경우, <![CDATA[]]>로 묶어주세요. 글자수는 30byte로 제한됩니다. 한글15자, 영문/숫자 30자 이내로 입력해 주십시오. |
|  | aplBgnDt | String | O | 사은품 지급 시작일 |
|  | aplEndDt | String | O | 사은품 지급 종료일 |
|  | gftPackTypCd | Enum | X | 선물포장 유형코드 선물포장 유형코드 → 01 : 불가 → 02 : 선물포장 → 03 : 포장재동봉 → 04 : 선물포장 + 포장재동봉 |
|  | dlvCnAreaCd | Enum | O | 배송가능지역 코드 → 01 : 전국 → 02 : 전국(제주/도서산간제외) |
|  | dlvWyCd | Enum | O | 배송방법 → 01 : 택배 → 03 : 직접전달(화물배달) → 04 : 퀵서비스 → 05 : 배송필요없음 |
|  | dlvEtprsCd | Enum | O | 발송택배사 → 00034 : CJ대한통운 → 00012 : 롯데택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (인로스) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY(한국야쿠르트) → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자 본사설치 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00099 : 기타 → 00130 : 나은물류 → 00131 : 큐브플로우 → 00132 : (주)국제 → 00133 : 딜리박스 → 00134 : 위니온로지스 → 00135 : 딜리래빗 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 로지스 → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자 본사설치 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 카카오T 당일배송 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
|  | dlvSendCloseTmpltNo | String | O | 발송마감 템플릿번호 발송마감 템플릿번호 (오늘발송, 일반발송,재고확인 후 순차발송(소량재고/제작상품) ) 1개 등록 가능하며 선택입력 정보입니다. 기본적으로 배송방법이 택배인 상품에 한하여 유효하며 해외직구 상품, 예약판매상품, 주문제작상품, 셀러위탁배송 상품은 반영 대상에서 제외됩니다. |
|  | dlvCstInstBasiCd | Enum | O | 배송비 종류 → 01 : 무료 → 02 : 고정 배송비 → 03 : 상품 조건부 무료 → 04 : 수량별 차등 → 05 : 1개당 배송비 → 07 : 판매자 조건부 배송비 2010.08.20 06->07 로 변경 → 08 : 출고지 조건부 배송비 2010.10.08 추가 → 09 : 11번가 통합 출고지 배송비 → 10 : 11번가해외배송조건부배송비 (11번가 해외 배송을 사용하는 경우) |
|  | dlvCst1 | String | X | 배송비 상품 조건부 무료(03), 고정 배송비(02) |
|  | dlvCst4 | String | X | 배송비 1개당 배송비(05) |
|  | dlvCst3 | String | X | 배송비 수량별 차등(04) "수량별 차등"은 조건추가에 따라 배송비를 최대 10개까지 설정 가능 |
|  | dlvCstInfoCd | Enum | X | 배송비 고정 배송비(02) 배송비 추가 안내 적용조건 : 선결제불가(02) → 01 : (상품상세참고) → 02 : (상품별 차등 적용) → 03 : (지역별 차등 적용) → 04 : (상품/지역별 차등) → 06 : (서울/경기 무료, 이외 추가비용) |
|  | PrdFrDlvBasiAmt | String | O | 상품조건부 무료 상품기준금액 상품조건부 무료(03) |
|  | dlvCnt1 | String | O | 수량별 차등 기준 ~이상 수량 수량별 차등(04) "수량별 차등"은 조건추가에 따라 기준 수량를 최대 10개까지 설정 가능 |
|  | dlvCnt2 | String | O | 수량별 차등 기준 ~이하 수량 수량별 차등(04) "수량별 차등"은 조건추가에 따라 기준 수량를 최대 9개까지 설정 가능 |
|  | bndlDlvCnYn | Enum | O | 묶음배송 여부 → Y : 가능 → N : 불가 |
|  | dlvCstPayTypCd | Enum | O | 결제방법 → 01 : 선결제/착불 가능 → 02 : 착불 → 03 : 선결제 |
|  | jejuDlvCst | String | O | 제주 제주 추가 배송비 |
|  | islandDlvCst | String | O | 도서산간 도서산간 추가 배송비 |
|  | addrSeqOut | String | O | 출고지 주소 코드 우선 SellerOffice 상품등록에서 출고지 주소가 등록이 되어있어야 합니다. 등록된 출고지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 출고지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 만일 출고지 주소를 생략하실 경우 기본주소로 자동 설정이 됩니다. 하여 상품수정을 하실경우 수정당시의 기본주소로 재설정이 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 출고지 코드 입력을 권장합니다. |
|  | outsideYnOut | Enum | X | 출고지 주소 해외 여부 "출고지 주소 해외 여부"는 출고지 주소가 해외일 경우에만 입력하시고 국내일 경우는 생략해 주세요. → Y : 출고지 해외 → N : 출고지 국내 |
|  | visitDlvYn | String | X | 방문수령추가 방문수령을 사용할 경우 Y |
|  | visitAddrSeq | String | X | 방문수령 주소 코드 방문수령 주소 시퀀스 코드를 입력 해주세요 |
|  | addrSeqOutMemNo | String | X | 통합 ID 회원 번호 출고지용 "통합 ID 회원 번호 (출고지용)"는 통합 출고지 사용하는 경우에만 입력해 주세요. |
|  | addrSeqIn | String | O | 반품/교환지 주소 코드 우선 SellerOffice 상품등록에서 반품/교환지 주소가 등록이 되어있어야 합니다. 등록된 반품/교환지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 반품/교환지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 만일 반품/교환지 주소를 생략하실 경우 기본주소로 자동 설정이 됩니다. 하여 상품수정을 하실 경우 수정당시의 기본주소로 재설정이 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 출고지 코드 입력을 권장합니다. |
|  | outsideYnIn | Enum | X | 반품/교환지 주소 해외 여부 "반품/교환지 주소 해외 여부"는 반품/교환지 주소가 해외일 경우에만 입력하시고 국내일 경우는 생략해 주세요. → Y : 반품/교환지 해외 → N : 반품/교환지 국내 |
|  | addrSeqInMemNo | String | X | 통합 ID 회원 번호 반품지용 "통합 ID 회원 번호 (반품지용)"는 통합 반품지 사용하는 경우에만 입력해 주세요. |
|  | abrdCnDlvCst | String | X | 해외취소 배송비 배송비는 10원단위로 입력하셔야 합니다. 3000(O), 2999(X), 2,900(X) 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. |
|  | rtngdDlvCst | String | O | 반품 배송비 배송비는 10원단위로 입력하셔야 합니다. 3000(O), 2999(X), 2,900(X) |
|  | exchDlvCst | String | O | 교환 배송비(왕복) 배송비는 10원단위로 입력하셔야 합니다. 3000(O), 2999(X), 2,900(X) |
|  | rtngdDlvCd | Enum | X | 초기배송비 무료시 부과방법 초기배송비 무료 시 부과방법 구분코드를 입력하지 않을 경우 편도반품배송비가 교환배송비보다 크거나 같은 경우에는 ’02’ 편도, 편도반품배송비가 교환배송비보다 작은 경우에는 ’01’왕복 코드가 자동 등록됩니다. → 01 : 왕복(편도x2) → 02 : 편도 |
|  | asDetail | String | O | A/S 안내 반드시 입력하셔야 하며 입력할 내용이 없으시면 . 이라도 입력해주셔야 합니다. 공백은 안됩니다. 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 최대 4,000 bytes 까지 입력 가능합니다. |
|  | rtngExchDetail | String | O | 반품/교환 안내 상품상세 페이지에 안내되는 내용으로, 반품/교환 문의를 줄이실 수 있습니다. 반드시 입력하셔야 하며 입력할 내용이 없으시면 . 이라도 입력해주셔야 합니다. 공백은 안됩니다. 특수문자 등이 포함되어 있을 경우 <![CDATA[ ]]> 로 묶어 주세요. 최대 4,000 bytes 까지 입력 가능합니다. |
|  | dlvClf | Enum | O | 배송 주체 출고지에 따라 결정이 됩니다. 상품의 출고지가 판매자 출고지 인 경우: 업체 배송, 11번가 통합 ID의 출고지인 경우: 11번가 배송, 11번가 해외 통합 출고지인 경우: 11번가 해외배송 → 01 : 11번가 배송 (통합 ID의 출고지를 사용하는 경우) → 02 : 업체배송 (셀러가 배송을 처리하는 경우) → 03 : 11번가 해외 배송 (11번가 해외 통합 출고지를 사용하는 경우) 지정하지 않는 경우 default로 02(업체배송)으로 처리됩니다. |
|  | abrdInCd | Enum | O | 11번가 해외 입고 유형 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 상품의 출고지가 11번가 무료 픽업 가능 지역인 경우: 11번가 무료 픽업, 판매자 직접 발송인 경우: 판매자발송, 구매 대행인 경우: 구매 대행 → 01 : 11번가 무료 픽업 → 02 : 판매자발송 → 03 : 구매 대행 |
|  | prdWghtUpdateYn | String | X | 상품 무게 변경 여부 상품무게를 변경하는 경우 Y로 입력하셔야합니다. |
|  | prdWght | String | O | 상품 무게 g 단위로 입력 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. |
|  | ntShortNm | String | O | 생산지국가(통관용) 대표상품의 생산지국가를 선택하시면 됩니다. 아래 첨부파일을 참조 부탁 드립니다. |
|  | globalOutAddrSeq | String | O | 판매자 해외 출고지 주소 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 우선 SellerOffice 상품등록에서 출고지 주소(해외)가 등록이 되어있어야 합니다. 등록된 출고지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 출고지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 출고지 코드 입력을 권장합니다. |
|  | mbAddrLocation05 | Enum | O | 판매자 해외 출고지 지역 정보 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 해외 코드로 입력하시기 바랍니다. → 01 : 국내 → 02 : 해외 |
|  | globalInAddrSeq | String | O | 판매자 반품/교환지 주소 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. 우선 SellerOffice 상품등록에서 반품/교환지 주소(해외)가 등록이 되어있어야 합니다. 등록된 반품/교환지 주소를 Api 조회 서비스를 통해 주소 시퀀스코드를 조회합니다. 반품/교환지 주소조회에서 조회한 시퀀스코드를 입력하시면 됩니다. 상품수정시 기본주소 변동으로 인한 이슈사항을 줄이기 위해 반품/교환지 코드 입력을 권장합니다. |
|  | mbAddrLocation06 | Enum | O | 판매자 반품/교환지 지역 정보 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 필수입니다. → 01 : 국내 → 02 : 해외 |
|  | mnfcDy | String | X | 제조일자 |
|  | eftvDy | String | X | 유효일자 |
|  | ProductNotification |  | O | 상품정보제공고시 아래 첨부파일을 참조 부탁 드립니다. |
|  | type | String | O | 유형코드 |
|  | item |  | O | 항목정보 유형에 해당하는 항목정보 |
|  | code | String | O | 항목코드 |
|  | name | String | O | 항목값 날짜입력 방식은 YYYY/MM/DD (년/월/일) 형식으로 입력해야 합니다. |
|  | company | String | X | 제조사/수입사 제조사 or 수입사는 텍스트 형태로만 입력합니다. 제조사/수입사 모두 없을 시 "없음"으로 입력합니다. |
|  | modelNm | String | X | 모델명 모델명은 텍스트 형태로만 입력하며 모델명이 없을 시 "없음"으로 입력합니다. (예시 모델명 : 기본 라인 셔츠 SQBAB9401) |
|  | modelCd | String | X | 모델코드 등록하실 상품 모델의 고유한 식별정보로, 영문+숫자, 숫자, 영문 등으로 조합된 모델번호를 입력해주십시오. (예시 모델코드 : SQBAB9401) |
|  | mnfcDy | String | X | 출판/출시일자 카테고리가 도서/음반/DVD인 경우 입력해 주셔야 합니다. 출판일자를 허위로 기재할경우, 도서문화진흥법에 의해 처벌 받을 수 있습니다. |
|  | isbn13Cd | String | X | 도서 ISBN-13 코드 도서 카테고리 전용 |
|  | isbn10Cd | String | X | 도서 ISBN-10 코드 도서 카테고리 전용 |
|  | authorInfo | String | X | 저자 정보 도서 저자명 입력 |
|  | transInfo | String | X | 역자 정보 도서 역자(번역가) 정보 입력 |
|  | picInfo | String | X | 그림 정보 도서 삽화가/그림 작가 정보 입력 |
|  | mainTitle | String | X | 원제 카테고리가 도서인 경우 선택하여 입력하실 수 있습니다. 원제명은 한글50자, 영문/숫자 100자 이내로 입력해 주십시오. |
|  | artist | String | X | 아티스트/감독(배우) 카테고리가 음반/DVD인 경우 반드시 입력해 주셔야 합니다.(음반,음반(TAPE),DVD/비디오) 아티스트/감독(배우)명은 한글 50자,영문/숫자 100자 이내로 입력해 주십시오. |
|  | mudvdLabel | String | X | 음반 라벨 카테고리가 도서/음반/DVD>음반, 음반[TAPE]인 경우 선택하여 입력하실 수 있습니다. 레이블은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | maker | String | X | 제조사 카테고리가 도서/음반/DVD>음반, 음반[TAPE],DVD 인 경우 반드시 입력 하셔야 합니다.(음반,음반(TAPE),DVD/비디오) 레이블은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | albumNm | String | X | 앨범명 카테고리가 도서/음반/DVD>음반, 음반[TAPE] 인 경우 반드시 입력 하셔야 합니다.(음반,음반(TAPE)) 앨범명은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | dvdTitle | String | X | DVD 타이틀 카테고리가 도서/음반/DVD>DVD 인 경우 반드시 입력 하셔야 합니다.(DVD/비디오) DVD 타이틀은 한글 100자,영문/숫자 200자 이내로 입력해 주십시오. |
|  | bcktExYn | String | X | 장바구니 담기 제한 장바구니 담기 제한은 Y/N으로 입력 됩니다. |
|  | prcCmpExpYn | Enum | X | 가격비교 사이트 노출 여부 가격비교사이트 노출은 선택사항이며 "노출함"을 권장합니다. → Y : 노출함 → N : 노출안함 |
|  | prcDscCmpExpYn | Enum | X | 가격비교 사이트 할인 적용 가격비교사이트 할인적용은 선택사항이며 "적용"을 권장합니다. → Y : 적용 → N : 적용안함 |
|  | martCPSAgreeYn | Enum | X | 통합마트 CPS 동의 여부 동의하시면 통합마트 전문관 및 특정 컬렉션에 노출될 수 있으며, 결제시 제휴수수료가 발생됩니다. → Y : 동의 → N : 미동의 |
|  | ProductTag |  | X | 태그 목록 로드샵셀러와 아울렛셀러만 해당 항목을 사용할 수 있습니다. |
|  | tagName | String | X | 태그 로드샵셀러와 아울렛셀러만 해당 항목을 사용할 수 있습니다. |
|  | ProductLuxury |  | X | ProductLuxury ProductLuxury 우아(OOAh)서비스 상품 항목인 경우에만 입력바랍니다. 설정 하지 않을시에는 Element를 모두 삭제해 주세요. *우아 서비스는 신규상품으로만 생성 가능합니다. |
|  | grade | Enum | X | 우아(OOAh)서비스 상품 등급 우아(OOAh)서비스 상품 등급 우아서비스 상품상태가 중고상품인 경우 반드시 입력해야 합니다. 아래의 코드중 하나를 선택하여 입력해주세요. → 01 : S+ 미사용 새상품 (모든 부속품 포함, 구매 했을때와 동일한 상태) → 02 : S 새 상품 수준의 컨디션(택, 박스, 더스트백 등 보유, 일부 부속 품 없을 수 있음) → 03 : A+ 가벼운 사용흔적이 있으나 대체적으로 깨끗한 상품 → 04 : A 사용한 흔적이 존재하며 스크래치 및 얼룩이 다수 존재 → 05 : B 사용 흔적이 많은 컨디션 → 06 : 선택 안 함 *실제 상품 컨디션과 다르게 기입할 경우 불이익을 받을 수 있습니다. |
|  | Item |  | X | 구성품 항목 Item 구성품 항목 |
|  | code | Enum | X | 구성품 코드 구성품 코드 우아(OOAh)서비스 상품일 경우 구성품 입력이 가능합니다. 아래 항목들의 구성품이 존재하는 경우 해당 코드를 입력해주세요. (복수선택가능) → 457060438 : 인보이스/구매영수증 → 457060560 : 인보이스 홀더 → 457062067 : 개런티카드(보증서) → 457062244 : 더스트백(dust bag) → 457062563 : 택(tag) → 457062827 : 박스(box) → 1325006 : 쇼핑백(통합) → 457306631 : 북렛 → 88865761 : 선물패키지 |
|  |  | String | O |  |
|  |  | String | O |  |

#### 예제 (Sample Code)

- JAVA
- PHP
- ASP

```
import * **.HttpClient;
import * **.PostMethod;
import * **.RequestEntity;
import * **.StringRequestEntity;
public class test_api_product { //상품 등록
	public static void main(String[] args) {
		PostMethod post = new PostMethod("http://api.11st.co.kr/rest/prodservices/product");
		post.setRequestHeader("openapikey", "gty457h547rtyd456h78gy7456h758r5"); //SampleKey 사용불가
		StringBuffer buffer = new StringBuffer("<?xml version=\"1.0\" encoding=\"EUC-KR\"?>");
		buffer.append("<Product>");
		buffer.append(ProductData()); //너무 많아서 생략
		buffer.append("</Product>");
		HttpClient httpclient = new HttpClient();
		try {
			RequestEntity entity = new StringRequestEntity(buffer.toString(), "text/xml", "EUC-KR");
			post.setRequestEntity(entity);
			httpclient.executeMethod(post);
			System.out.println("[MSG] StatusCode : " + post.getStatusCode());
			System.out.println("[MSG] Result -Xml : " + post.getResponseBodyAsString());
		} catch(Exception e) {
			e.printStackTrace();
		} finally {
			post.releaseConnection();
		}
	}
}
```

```
<?php
//상품 등록
$data = <<<_EOT_
<?xml version="1.0" encoding="euc-kr" ?>
<Product>
//생략
</Product>
_EOT_;
//_EOT_ 앞에 어떠한 공백도 있으면 안됨
$ch = curl_init();
$headers = array("Content-type: text/xml;charset=EUC-KR", "openapikey:[MASKED_API_KEY]"); //SampleKey 사용불가
curl_setopt($ch, CURLOPT_URL, "http://api.11st.co.kr/rest/prodservices/product");
curl_setopt($ch, CURLOPT_HEADER, true);
curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POST, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, $data);
$return=curl_exec($ch);
echo "[MSG] Result -Xml : \n";
echo $return;
?>
```

```
<%
&#39;상품 등록
xmldata = "<?xml version=&#39;1.0&#39; encoding=&#39;euc-kr&#39; ?>"
xmldata = xmldata & "<Product>"
xmldata = xmldata & "<selMthdCd>01</selMthdCd> ...생략...<prcCmpExpYn>Y</prcCmpExpYn>"
xmldata = xmldata & "<Product>"

set api = createobject("msxml2.serverXmlhttp")
api.open "POST", "http://api.11st.co.kr/rest/prodservices/product", false
api.setRequestHeader "content-type","text/xml; charset=euc-kr"
api.setRequestHeader "openapikey","gty457h547rtyd456h78gy7456h758r5" &#39;SampleKey 사용불가
api.send xmldata

&#39;response.write "[statusCode : "&api.status&"]"
Response.Write api.responseText

set api = nothing
response.end
%>
```

#### Auth Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| AuthMessage |  | O | ` 2011년 4월 8일 부터 인증 실패시 |  |
|  | resultCode | Enum | O | 에러코드 → 100 : OpenAPI Key가 누락되었습니다. → 200 : OpenAPI Key 에 해당하는 사용자 정보가 존재하지 않습니다. → 300 : SellerAPI 사용이 불가합니다. SellerAPI 사용시 승인이 필요합니다. |
|  | resultMessage | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>상품등록이 정상적으로 진행 되었습니다. 상품번호 : 52844137</message>
  <productNo>52844137</productNo>
  <resultCode>200/210</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 출력 결과 메시지 에러는 모두 메시지로 처리 됩니다. 메시지를 꼭 확인해 주세요. |
|  | productNo | String | O | 상품번호 상품등록시 11번가 상품코드가 발급됩니다. |
|  | resultCode | Enum | O | 결과코드 성공 - 일반상품 : 200 / 신규상품 : 210 * 11번가 신규상품 정책에 위배되는 수정 발생시 수정 오류 발생합니다. → 200 : 성공 → 500 : 에러 상품등록실패 : 교환반품 안내는 반드시 입력하셔야 합니다. 상품등록실패 : 1번째 옵션값1[Black Dandelion White/Men&#39;s 7]을 확인 하십시오. 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. 상품등록실패 : Image URL 의 소스의 Content-Type이 이미지가 아니거나, gif/jpg/jpeg 가 아닙니다. Header[Content-Type:text/html; charset=iso-8859-1] 상품등록실패 : 상품홍보문구는 28바이트 초과하여 입력하실 수 없습니다. |

#### Links

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 이름 / (Name) | 링크 / (Link) |
| --- | --- |
| 셀러오피스 매뉴얼(상품관리편) | http://i.011st.com/ui_img/seller/pdf/prod.pdf |
| certTypeCd | https://cdn.011st.com/upload/selleroffice/download/product/cert/Product_Cert_20250826_update.xlsx인증유형 등록항목 보기 |
| GBL hsCode | http://soffice.11st.co.kr/product/ProductAjax.tmall?method=getGlobalHsCodeManagerExcel |
| ntShortNm | http://soffice.11st.co.kr/product/ProductAjax.tmall?method=getNationExcel생산국가코드 엑셀 다운받기 |
| ProductNotification | http://soffice.11st.co.kr/product/BulkProductReg.tmall?method=goProductNotiPop상품유형별 등록항목 보기 |
| orgnTypDtlsCd | http://i.011st.com/openapi/area.xlsx원산지지역코드 항목 보기 |
| hscode | http://i.011st.com/openapi/hscode.xlsx |

### [ST-01-34] 상품가격수정
- **전체순번**: `034` / **경로**: `공통 API > 상품 > 상품관리 > 상품가격수정`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodservices/product/price/[prdNo]/[selPrc]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1752`

#### Seller - 상품 - 상품 가격 수정

상품 정보 중 가격정보만 수정할 경우 사용합니다. 11번가와 협의하여 11번가의 쿠폰 또는 서비스이용료 조정이 적용된 상품의 경우, 판매자 기본즉시할인이 적용된 가격이 상향 되면 조정된 내용이 강제로 종료 됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/product/price/[prdNo]/[selPrc]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 수정할 상품번호 |
| selPrc | String | O | 상품가격 수정할 판매가격 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>113214968</productNo>
  <message>(상품번호:113214968)의 가격이 업데이트 되었습니다.</message>
  <resultCode>200</resultCode>
  <preSelPrc>4000</preSelPrc>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비즈니스 성공 |
|  | preSelPrc | String | O | 수정 전 판매가 |

### [ST-01-35] 상품 추가 구성상품 조회
- **전체순번**: `035` / **경로**: `공통 API > 상품 > 상품관리 > 상품 추가 구성상품 조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodservices/getProductComponent/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1845`

#### Seller - 상품 - 추가구성상품 조회

추가구성상품을 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/getProductComponent/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ProductComponents>
  <productComponent>
    <addCompPrc>100</addCompPrc>
    <addPrdGrpNm>추가</addPrdGrpNm>
    <addPrdWght>10</addPrdWght>
    <addUseYn>Y</addUseYn>
    <compPrdNm>추가구성상품</compPrdNm>
    <compPrdQty>5</compPrdQty>
    <sellerAddPrdCd>93367282</sellerAddPrdCd>
  </productComponent>
</ProductComponents>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductComponents |  | O | Product |  |
|  | productComponent |  | O | productComponent |
|  | addCompPrc | String | O | 추가 구성가격 |
|  | addPrdGrpNm | String | O | 추가상품명 |
|  | addPrdWght | String | O | 추가 구성 무게 |
|  | addUseYn | String | O | 상태 |
|  | compPrdNm | String | O | 추가상품값 |
|  | compPrdQty | String | O | 판매수량 |
|  | sellerAddPrdCd | String | O | 판매자추가상품번호 |

### [ST-01-36] 상품상세설명 조회
- **전체순번**: `036` / **경로**: `공통 API > 상품 > 상품관리 > 상품상세설명 조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/prodservices/getProductDetailCont/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1846`

#### Seller - 상품 - 상품상세 설명 조회

상품상세 설명을 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/getProductDetailCont/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ProductDetailCont>
  <prdDescContClob>컨텐츠 수정</prdDescContClob>
</ProductDetailCont>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductDetailCont |  | O | ProductDetailCont |  |
|  | prdDescContClob | String | O | 상품상세 컨텐츠 |

### [ST-01-37] 상품 판매기간 조회.
- **전체순번**: `037` / **경로**: `공통 API > 상품 > 상품관리 > 상품 판매기간 조회.`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/sellterm/`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1848`

#### Seller - 상품 - 상품판매기간조회

상품의 판매기간을 조회할 경우 사용합니다. 조회일 기준 오늘 이후로 조회 가능하며 조회기간은 최대 7일(1주일) 입니다. 데이터 양이 많을 경우 출력 오류가 발생할 수 있으므로 limit는 가능한 작게 요청하시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/sellterm/

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| SearchProduct |  | O | SearchProduct |  |
|  | schBgnDt | String | O | 검색시작일 yyyyMMddHHmm. 날짜포맷: 년(4) 월(2) 일(2) 시(2) 분(2) |
|  | schEndDt | String | O | 검색종료일 yyyyMMddHHmm. 날짜포맷: 년(4) 월(2) 일(2) 시(2) 분(2) |
|  | limit | String | X | 목록갯수 데이터의 양이 많은 경우 출력하지 못할 수도 있습니다. |
|  | start | String | X | 검색된 목록의 가져올 시작 순번 |
|  | end | String | X | 검색된 목록의 가져올 마지막 순번 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| products |  | O | products |  |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<products>
  <message>성공적으로 조회 되었습니다.</message>
  <product>
    <prdNo>48190488</prdNo>
    <aplBgnDy>2013-02-01 00:00:00</aplBgnDy>
    <aplEndDy>2013-02-05 23:59:59</aplEndDy>
  </product>
</products>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| products |  | O | products |  |
|  | message | String | O | 결과내용 |
|  | product |  | O | product |
|  | prdNo | String | O | 상품번호 |
|  | aplBgnDy | String | O | 판매시작일 |
|  | aplEndDy | String | O | 판매종료일 |

### [ST-01-38] 상품 추가구성상품 수정
- **전체순번**: `038` / **경로**: `공통 API > 상품 > 상품관리 > 상품 추가구성상품 수정`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/updateProductComponent/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1849`

#### Seller - 상품 - 추가구성상품 수정

추가구성상품을 수정할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/updateProductComponent/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | ProductComponent |  | O | ProductComponent |
|  | addCompPrc | String | O | 추가 구성가격 |
|  | addPrdGrpNm | String | O | 추가상품명 |
|  | addPrdWght | String | O | 추가 구성 무게 |
|  | addUseYn | String | O | 상태 |
|  | compPrdNm | String | O | 추가상품값 |
|  | compPrdQty | String | O | 판매수량 |
|  | compPrdVatCd | String | O | 상품번호 |
|  | sellerAddPrdCd | String | O | 판매자추가상품번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Product>
  <message>추가 구성 상품 내용이 수정되었습니다.</message>
</Product>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | message | String | O |  |

### [ST-01-39] 상품상세설명 수정
- **전체순번**: `039` / **경로**: `공통 API > 상품 > 상품관리 > 상품상세설명 수정`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/updateProductDetailCont/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1850`

#### Seller - 상품 - 상품상세 설명 수정

상품상세 설명을 수정 할수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/updateProductDetailCont/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductDetailCont |  | O | ProductDetailCont |  |
|  | prdDescContClob | String | O | 상품상세 컨텐츠 내용 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Product/>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| Product | String | O | Product |
| message | String | O | 결과내용 |

### [ST-01-40] 상품 옵션 수정
- **전체순번**: `040` / **경로**: `공통 API > 상품 > 상품관리 > 상품 옵션 수정`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/updateProductOption/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1851`

#### Seller - 상품 - 옵션 수정 / 표준옵션 수정

옵션/표준옵션을 수정할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/updateProductOption/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | optSelectYn | String | X | 선택형 옵션 여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | txtColCnt | String | X | 고정값 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. 옵션을 등록하실 경우 1 고정값을 주셔야 합니다. |
|  | optionAllQty | String | X | 멀티옵션 일괄재고수량 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 재고 수량 설정이 api 에서는 불가합니다. 일괄설정만 가능. |
|  | optionAllAddPrc | String | X | 멀티옵션 옵션가 0원 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 옵션가 설정이 api 에서는 불가합니다. 0원만 입력 가능. |
|  | optionAllAddWght | String | O | 멀티옵션 일괄옵션추가무게 설정 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. "상품상세 옵션값 노출 방식 선택"을 생략하실 경우 등록순 옵션이 노출됩니다. "멀티옵션" 방식이 아닌 "싱글옵션" 방식 일 경우는 Element는 생략해주셔야 합니다. 멀티옵션은 옵션별 옵션무게 설정이 api 에서는 불가합니다. 일괄설정만 가능. |
|  | prdExposeClfCd | Enum | X | 상품상세 옵션값 노출 방식 선택 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → 00 : 등록순 → 01 : 옵션값 가나다순 → 02 : 옵션값 가나다 역순 → 03 : 옵션가격 낮은 순 → 04 : 옵션가격 높은 순 |
|  | optMixYn | Enum | X | 전체옵션 조합여부 "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. → Y : 정의한 전체 옵션값이 조합되어 멀티옵션으로 등록 → N : 옵션 매핑Key에 존재하는(선택 된) 값으로만 멀티 옵션 등록 |
|  | ProductOption |  | X | ProductOption "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | useYn | Enum | O | 옵션상태 멀티옵션일 경우는 지원하지 않는 기능입니다. → Y : 사용함 → N : 품절 |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colValue0 | String | O | 옵션값 50Byte 까지만 입력가능하며 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. 한 상품안에서 옵션값은 중복이 될수 없습니다. * 11번가 신규상품의 경우 옵션 값 30자까지 지정 가능합니다. |
|  | colCount | String | O | 옵션재고수량 멀티옵션일 경우는 일괄설정이 되므로 입력하시면 안됩니다. 옵션상태(useYn)가 N일 때만 0 입력 가능합니다. |
|  | colSellerStockCd | String | O | 셀러재고번호 셀러가 사용하는 재고번호 |
|  | optionImage | String | X | 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductRootOption |  | X | ProductRootOption "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | colTitle | String | O | 옵션명 최대 공백포함 25자까지 입력가능하며 일반상품의 경우 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. |
|  | ProductOption |  | O | ProductOption |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colValue0 | String | O | 옵션값 50Byte 까지만 입력가능하며 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. 한 상품안에서 옵션값은 중복이 될수 없습니다. * 11번가 신규상품의 경우 옵션 값 30자까지 지정 가능합니다. |
|  | optionImage | String | X | 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |
|  | ProductOptionExt |  | X | ProductOptionExt "옵션등록"을 설정 하지 않을시에는 Element를 모두 삭제해 주세요. |
|  | ProductOption |  | O | ProductOption |
|  | useYn | Enum | O | 옵션상태 멀티옵션일 경우는 지원하지 않는 기능입니다. → Y : 사용함 → N : 품절 |
|  | colOptPrice | String | O | 옵션가 기본 판매가의 +100%/-50%까지 설정하실 수 있습니다. 옵션가격이 0원인 상품이 반드시 1개 이상 있어야 합니다. |
|  | colOptCount | String | O | 선택형 멀티옵션 재고수량 옵션 조합여부 구분 값을 N으로 사용하는 경우, 해당 컬럼을 이용하여 재고수량의 입력이 가능합니다. |
|  | colCount | String | O | 옵션재고수량 멀티옵션일 경우는 일괄설정이 되므로 입력하시면 안됩니다. 옵션상태(useYn)가 N일 때만 0 입력 가능합니다. |
|  | optWght | String | O | 옵션추가무게 배송 주체(dlvClf) 코드가 03(11번가 해외 배송)인 경우 또는 "전세계배송 상품" 인경우 옵션 등록시 필수입니다. 단위 g |
|  | colSellerStockCd | String | O | 셀러재고번호 셀러가 사용하는 재고번호 |
|  | optionMappingKey | String | O | 옵션매핑Key 멀티옵션의 조합된 옵션을 매핑하기 위한 Key(예: 옵션명1:옵션값1†옵션명2:옵션값2) |
|  | optionImage | String | X | 옵션이미지 옵션이미지 우아(OOAh)서비스 상품일 경우 옵션이미지 등록이 가능합니다. 이미지 등록은 URL로 입력해 주셔야 합니다. *옵션이미지의 경우 첫번째 옵션에 해당하는 항목들 기준으로만 등록이 가능합니다. ex) RED - S, RED-M, RED-L / BLUE-S, BLUE-M, BLUE-L => RED, BLUE시에만 옵션이미지 등록 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 OpenAPI Key 에 해당하는 유저가 없습니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
</>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |
|  | String | O |  |

### [ST-01-41] 상품가격/즉시할인 수정
- **전체순번**: `041` / **경로**: `공통 API > 상품 > 상품관리 > 상품가격/즉시할인 수정`
- **호출**: `POST` `http://api.11st.co.kr/rest/prodservices/product/priceCoupon/[prdNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1855`

#### Seller - 상품 - 상품가격/즉시할인 수정

상품 정보 중 가격과 즉시할인 정보를 수정할 경우 사용합니다. 11번가와 협의하여 11번가의 쿠폰 또는 서비스이용료 조정이 적용된 상품의 경우, 판매자 기본즉시할인이 적용된 가격이 상향 되면 조정된 내용이 강제로 종료 됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/product/priceCoupon/[prdNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | selPrc | String | O | 판매가 콤마(,) 없이 숫자만 입력하세요. 50,000(X) 50000(O) |
|  | cuponcheck | Enum | O | 쿠폰 사용 여부 설정안함 N 입력시 할인수치, 단위코드, 할인 적용기간 등은 입력하지 않아도 됩니다 → Y : 설정함 → N : 설정안함 |
|  | dscAmtPercnt | String | X | 할인수치 판매가에서 할인될 정율/정액 수치를 입력하세요. |
|  | cupnDscMthdCd | Enum | X | 할인 단위코드 정율/정액 중 선택할 할인단위를 입력하세요. → 01 : 할인액(원) → 02 : 할인율(%) |
|  | cupnUseLmtDyYn | Enum | X | 할인 적용기간 설정 할인쿠폰 지급기간을 설정합니다. → Y : 설정함 → N : 설정안함 |
|  | cupnIssEndDy | String | X | 할인적용기간 종료일 할인 적용기간 시작일은 입력 불가능하며, 종료일만 입력 가능합니다. 할인적용기간 설정 N 일경우 입력하지 않아도 됩니다 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>93322795</productNo>
  <message>상품 가격 및 기본즉시할인 정보가 정상적으로 수정 되었습니다. 상품번호 : 113214968</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비즈니스 성공 |

### [ST-01-42] 상품 판매기간 연장
- **전체순번**: `042` / **경로**: `공통 API > 상품 > 상품관리 > 상품 판매기간 연장`
- **호출**: `PUT` `http://api.11st.co.kr/rest/prodservices/sellterm/[prdNo]/[selPrdClfCd]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1856`

#### Seller - 상품 - 상품판매기간연장

고정가판매와 중고판매 상품의 판매기간을 수정할 경우 사용합니다. 기존에 등록된 상품 위에 수정된 데이터를 덮어쓰는 형태이므로, 기존의 데이터는 사라지고 수정되는 정보로 교체됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/prodservices/sellterm/[prdNo]/[selPrdClfCd]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |
| selPrdClfCd | Enum | O | 판매기간 일자 최대 3년까지 등록 가능 → 0 : 설정안함 → 3 : 3일 → 5 : 5일 → 7 : 7일 → 15 : 15일 → 30 : 30일(1개월) → 60 : 60일(2개월) → 90 : 90일(3개월) → 120 : 120일(4개월) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>113214968</productNo>
  <message>판매기간이 연장되었습니다.</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비즈니스 성공 |

### [ST-01-43] 실재고체크를 통한 옵션품절 리스트 조회
- **전체순번**: `043` / **경로**: `공통 API > 상품 > 상품관리 > 실재고체크를 통한 옵션품절 리스트 조회`
- **호출**: `GET` `/rest/prodservices/getRealTimeCheckSoldOutOpt/{startDt}/{endDt}`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=6732`

#### 실재고체크를 통한 옵션품절 리스트 조회

실시간재고체크 사용하는 셀러 대상 응답 결과를 통해 재고품절/주문가능수량부족으로 리턴되어 품절처리된 11번가 상품 옵션 리스트 조회

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

/rest/prodservices/getRealTimeCheckSoldOutOpt/{startDt}/{endDt}

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startDt | String | O | 조회 시작 일자 (ex: YYYYMMDDHH24MI / 최근 3개월치만 검색해 주세요) |
| endDt | String | O | 조회 종료 일자 (ex: YYYYMMDDHH24MI / 최근 3개월치만 검색해 주세요) |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<soldoutList>
  <solditem>
    <prdNo>1234567890</prdNo>
    <stockNo>1236456</stockNo>
    <createDt>2018-12-03 13:13:48.0</createDt>
  </solditem>
  <resultCode>200</resultCode>
  <resultText>정상 조회 되었습니다.</resultText>
</soldoutList>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| soldoutList |  | O |  |  |
|  | solditem |  | O |  |
|  | prdNo | Integer | O | 상품번호 |
|  | stockNo | Integer | O | 옵션번호 |
|  | createDt | String | O | 생성일 |
|  | resultCode | Enum | O | 응답코드 → 200 : 성공 → 500 : 실패 및 예외발생 |
|  | resultText | String | O | 응답메시지 |
