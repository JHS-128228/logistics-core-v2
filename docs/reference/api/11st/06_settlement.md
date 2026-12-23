# 11번가 공통 API — 06. 정산

- 문서번호 범위: **`ST-06-01` ~ `ST-06-01`** (총 1개, 11번가 공식 메뉴·탭 순서 기준)
- 원본: `_ALL_MERGED.md` (물류 API `categoryNo=63~68` 제외, 보일러플레이트 제거)

## 목차

| 문서번호 | 전체순번 | 소분류 | API명 | Method | Endpoint URL | 원본 cat / seq |
|---|---|---|---|---|---|---|
| `ST-06-01` | 107 | 정산조회 | 정산내역조회 | `GET` | `https://api.11st.co.kr/rest/settlement/settlementList/[startTime]/[endTime]` | `151 (기본탭)` |

---
## [정산조회] (categoryNo=151)

### [ST-06-01] 정산내역조회
- **전체순번**: `107` / **경로**: `공통 API > 정산 > 정산조회 > 정산내역조회`
- **호출**: `GET` `https://api.11st.co.kr/rest/settlement/settlementList/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=151`

#### 정산내역조회

기간별 정산내역을 조회할 수 있습니다. 조회기간은 최대 31일이며, 모든 정산대상과목이 조회됩니다. 조회데이터는 전일자 구매확정 기준, 정산예정금액으로 정산보류금액과 미수금이 반영되는 실제 송금금액과는 차이가 있을 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter, Query Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/settlement/settlementList/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포멧 : 년(4) 월(2) 일(2) |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포멧 : 년(4) 월(2) 일(2) |

#### Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |
|  | String | O |  |

#### 예제 (Sample Code)

- JAVA
- PHP
- ASP

```
import ***.HttpClient;
import ***.GetMethod;
public class test_api_get { //결제대기 내역
    public static void main(String[] args) {
        GetMethod Get = new GetMethod("https://api.11st.co.kr/ rest/settlement/settlementList/20131001/20131031");
        Get.setRequestHeader("openapikey", "gty457h547rtyd456h78gy7456h758r5"); //SampleKey 사용불가
        HttpClient httpclient = new HttpClient();
        try {
            httpclient.executeMethod(Get);
            System.out.println( "[MSG] StatusCode : " + Get.getStatusCode() );
            System.out.println( "[MSG] Result -Xml : " + Get.getResponseBodyAsString() );
        } catch (Exception e) {
            e.printStackTrace();
        } finally {
            Get.releaseConnection();
        }
    }
}
```

```
<?php
    $ch = curl_init();
    $headers = array("Content-type: text/xml;charset=EUC-KR", "openapikey:[MASKED_API_KEY]")); //SampleKey 사용불가
    curl_setopt($ch, CURLOPT_URL, "https://api.11st.co.kr/ rest/settlement/settlementList/20131001/20131031");
    curl_setopt($ch, CURLOPT_HEADER, true);
    curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    $return=curl_exec($ch);
    echo "[MSG] Result -Xml : \n";
    echo $return;
?>
```

```
<%
    &#39;결제대기 내역
    set api = createobject("msxml2.serverXmlhttp")
    api.open "GET", "https://api.11st.co.kr/ rest/settlement/settlementList/20131001/20131031", false
    api.setRequestHeader "openapikey","gty457h547rtyd456h78gy7456h758r5" &#39;SampleKey 사용불가
    api.send

    &#39;response.write "[statusCode : "&api.status&"]"
    Response.Write api.responseText

    set api = nothing
    response.end
%>
```

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. → 2 : 최대 31일까지만 조회가능합니다. → 1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:seStlDtlList>
  <abrdCnDlvCst/>
  <addClmDlvCst/>
  <bmClmFstDlvCst/>
  <bmStlDlvCst/>
  <cardDscSellerDfrmAmt/>
  <clmDlvCst/>
  <clmFstDlvCst/>
  <clmReqSeq/>
  <cupnAmt/>
  <debaGtnStlAmt/>
  <deductAmt/>
  <dlvAmt/>
  <dlvNo/>
  <feeTypeNm/>
  <memId/>
  <memNm/>
  <optAmt/>
  <ordNo/>
  <ordPrdSeq/>
  <ordPrdSeq/>
  <ordQty/>
  <ordStlEndDt/>
  <pocnfrmDt/>
  <prdNm/>
  <prdNo/>
  <sbdscFlctnStlAmt/>
  <sbdscSellerDfrmAmtSum/>
  <selFee/>
  <selFixedFee/>
  <selPrc/>
  <selPrcAmt/>
  <sellerCupnAmt/>
  <sellerDfrmAppDlvAmt/>
  <sellerDfrmDeferredAdFee/>
  <sellerDfrmGblCnDlvCst/>
  <sellerDfrmGblDlvFee/>
  <sellerDfrmIntfreeFee/>
  <sellerDfrmMultiDscCst/>
  <sellerDfrmOcbAmt/>
  <sellerDfrmPntPrd/>
  <sellerPrdNo/>
  <seqNo/>
  <slctPrdOptNm/>
  <sndEndDt/>
  <stlAmt/>
  <stlDy/>
  <stlPlnDy/>
  <tmallApplyDscAmt/>
  <tmallOverDscAmt/>
  <trtEndDt/>
  <totalCount/>
</ns2:seStlDtlList>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:seStlDtlList |  | O | ns2:seStlDtlList |  |
|  | abrdCnDlvCst | String | O | 해외취소배송비 |
|  | addClmDlvCst | String | O | 반품추가배송비 |
|  | bmClmFstDlvCst | String | O | 도서산간초도배송비 |
|  | bmStlDlvCst | String | O | 도서산간배송비 |
|  | cardDscSellerDfrmAmt | String | O | 판매자부담 카드추가할인 |
|  | clmDlvCst | String | O | 반품/교환 배송비 |
|  | clmFstDlvCst | String | O | 초도배송비 |
|  | clmReqSeq | String | O | 클레임번호 |
|  | cupnAmt | String | O | 판매자할인쿠폰 |
|  | debaGtnStlAmt | String | O | 알비백 보증금 |
|  | deductAmt | String | O | 공제금액 |
|  | dlvAmt | String | O | 선결제배송비 |
|  | dlvNo | String | O | 배송번호 |
|  | feeTypeNm | String | O | 서비스이용료 동의/미동의/별도계약/고정 |
|  | memId | String | O | 회원ID |
|  | memNm | String | O | 회원명 |
|  | optAmt | String | O | 옵션가 |
|  | ordNo | String | O | 주문번호 |
|  | ordPrdSeq | String | O | 주문순번 |
|  | ordPrdSeq | String | O | 주문순번 |
|  | ordQty | String | O | 주문수량 |
|  | ordStlEndDt | String | O | 결제완료일 YYYYMMDD. 날짜포멧 : 년(4) 월(2) 일(2) |
|  | pocnfrmDt | String | O | 구매확정일 YYYYMMDD. 날짜포멧 : 년(4) 월(2) 일(2) |
|  | prdNm | String | O | 상품명 |
|  | prdNo | String | O | 상품번호 |
|  | sbdscFlctnStlAmt | String | O | [정산]스토어묶음할인 |
|  | sbdscSellerDfrmAmtSum | String | O | [공제]스토어묶음할인 (스토어묶음할인공제+변동할인공제) |
|  | selFee | String | O | 수수료 |
|  | selFixedFee | String | O | 기본서비스이용료율 (0.00%) |
|  | selPrc | String | O | 판매가 (판매단가*(주문수량-취소수량)) |
|  | selPrcAmt | String | O | 판매금액합계 (판매가+옵션가+배송비+해외취소배송비+반품배송비) |
|  | sellerCupnAmt | String | O | 판매자기본할인금액 |
|  | sellerDfrmAppDlvAmt | String | O | 지정택배이용료 |
|  | sellerDfrmDeferredAdFee | String | O | 후불광고비 |
|  | sellerDfrmGblCnDlvCst | String | O | 전세계배송 판매자책임반품 |
|  | sellerDfrmGblDlvFee | String | O | 수출대행수수료 |
|  | sellerDfrmIntfreeFee | String | O | 무이자할부수수료 |
|  | sellerDfrmMultiDscCst | String | O | 복수구매할인금액 |
|  | sellerDfrmOcbAmt | String | O | ocb공제금액 |
|  | sellerDfrmPntPrd | String | O | 포인트공제금액 |
|  | sellerPrdNo | String | O | 판매자상품코드 |
|  | seqNo | String | O | NO |
|  | slctPrdOptNm | String | O | 옵션명 |
|  | sndEndDt | String | O | 발송완료일 (YYYY/MM/DD) |
|  | stlAmt | String | O | 정산금액 (정산금액 - 공제금액) |
|  | stlDy | String | O | 정산일 (YYYY/MM/DD) |
|  | stlPlnDy | String | O | 송금예정일 (YYYY/MM/DD) |
|  | tmallApplyDscAmt | String | O | 판매자추가할인 |
|  | tmallOverDscAmt | String | O | 11번가추가할인 |
|  | trtEndDt | String | O | 반품완료일자 (YYYY/MM/DD) |
|  | totalCount | String | O | 총갯수 |
