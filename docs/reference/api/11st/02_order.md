# 11번가 공통 API — 02. 주문

- 문서번호 범위: **`ST-02-01` ~ `ST-02-27`** (총 27개, 11번가 공식 메뉴·탭 순서 기준)
- 원본: `_ALL_MERGED.md` (물류 API `categoryNo=63~68` 제외, 보일러플레이트 제거)

## 목차

| 문서번호 | 전체순번 | 소분류 | API명 | Method | Endpoint URL | 원본 cat / seq |
|---|---|---|---|---|---|---|
| `ST-02-01` | 044 | 결제완료 | 발주확인할내역(주문번호별 결제완료_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/complete/[ordNo]` | `110 (기본탭)` |
| `ST-02-02` | 045 | 결제완료 | 결제대기 내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/standby/[startTime]/[endTime]` | `110 / 1728` |
| `ST-02-03` | 046 | 결제완료 | 배송지 입력대기 목록 요청 | `GET` | `https://api.11st.co.kr/rest/ordservices/delvplacestandby/[startTime]/[endTime]` | `110 / 1800` |
| `ST-02-04` | 047 | 결제완료 | 발주확인할내역(기간별 결제완료_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/complete/[startTime]/[endTime]` | `110 / 1876` |
| `ST-02-05` | 048 | 결제완료 | 오늘발송 요청내역 (결제완료 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/todaydelivery/completes` | `110 / 6741` |
| `ST-02-06` | 049 | 결제완료 | 발송기한경과 요청내역 (결제완료 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/delaydelivery/completes` | `110 / 6743` |
| `ST-02-07` | 050 | 발주처리 | 발주확인처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqpackaging/[ordNo]/[ordPrdSeq]/[addPrdYn]/[addPrdNo]/[dlvNo]` | `111 (기본탭)` |
| `ST-02-08` | 051 | 발주처리 | 발송처리할_내역(배송준비중_목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/packaging/[startTime]/[endTime]` | `111 / 1635` |
| `ST-02-09` | 052 | 발주처리 | 발송지연안내 처리 | `POST` | `https://api.11st.co.kr/rest/ordservices/deliveryDelayGuide` | `111 / 6728` |
| `ST-02-10` | 053 | 발주처리 | 오늘발송 요청내역 (배송준비중 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/todaydelivery/packagings` | `111 / 6742` |
| `ST-02-11` | 054 | 발주처리 | 발송기한경과 요청내역 (배송준비중 목록조회) | `GET` | `https://api.11st.co.kr/rest/ordservices/delaydelivery/packagings` | `111 / 6744` |
| `ST-02-12` | 055 | 발송처리 | 부분발송처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]/[partDlvYn]/[ordNo]/[ordPrdSeq]` | `112 (기본탭)` |
| `ST-02-13` | 056 | 발송처리 | 판매불가처리 | `GET` | `https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]` | `112 / 1638` |
| `ST-02-14` | 057 | 발송처리 | 발송처리(배송중_처리) | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]` | `112 / 1888` |
| `ST-02-15` | 058 | 발송처리 | SMS 재전송(11번가)API | `-` | `-` | `112 / 2044` |
| `ST-02-16` | 059 | 발송처리 | SMS전송상품 배송완료 | `-` | `-` | `112 / 2045` |
| `ST-02-17` | 060 | 발송처리 | 수량 분리발송처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}/{dlvQty}/{ordNo}/{ordPrdSeq}/{invcAddData}` | `112 / 6791` |
| `ST-02-18` | 061 | 발송처리 | 방문배송완료 처리 | `POST` | `https://api.11st.co.kr/rest/ordservices/visitdlvend/[dlvNo]/[ordNo]/[visitDlvCertCode]` | `112 / 7052` |
| `ST-02-19` | 062 | 완료조회 | 판매완료내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/completed/[startTime]/[endTime]` | `113 (기본탭)` |
| `ST-02-20` | 063 | 완료조회 | 배송완료내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/dlvcompleted/[startTime]/[endTime]` | `113 / 1727` |
| `ST-02-21` | 064 | 완료조회 | 상품미도착 조회 | `GET` | `https://api.11st.co.kr/rest/nondeliverys/nondeliverylist/[shDateType]/[shDateFrom]/[shDateTo]` | `113 / 6733` |
| `ST-02-22` | 065 | 완료조회 | 상품미도착 처리 | `PUT` | `https://api.11st.co.kr/rest/nondeliverys/nondeliverystatus/[ordNo]/[ordPrdSeq]` | `113 / 6734` |
| `ST-02-23` | 066 | 완료조회 | 배송중내역 | `GET` | `https://api.11st.co.kr/rest/ordservices/shipping/{startTime}/{endTime}` | `113 / 6897` |
| `ST-02-24` | 067 | 예약판매 | 예약판매목록조회 | `GET` | `https://api.11st.co.kr/rest/ordservices/reservatecomplete/[startTime]/[endTime]` | `114 (기본탭)` |
| `ST-02-25` | 068 | 예약판매 | 입고완료 처리 | `GET` | `https://api.11st.co.kr/rest/ordservices/saleconfirm/[ordNo]/[ordPrdSeq]` | `114 / 1773` |
| `ST-02-26` | 069 | 조회 | 주문별 상태조회 | `GET` | `https://api.11st.co.kr/rest/claimservice/orderlistalladdr/[ordNo]` | `115 (기본탭)` |
| `ST-02-27` | 070 | 조회 | 주문번호별 배송정보 조회 | `GET` | `http://api.11st.co.kr/rest/claimservice/orderlistall/[ordNo]` | `115 / 1774` |

---
## [결제완료] (categoryNo=110)

### [ST-02-01] 발주확인할내역(주문번호별 결제완료_목록조회)
- **전체순번**: `044` / **경로**: `공통 API > 주문 > 결제완료 > 발주확인할내역(주문번호별 결제완료_목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/complete/[ordNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110`

#### Seller - 주문 - 주문번호별 상태조회

해당주문의 주문정보를 조회할수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/complete/[ordNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <lstDlvCst>0</lstDlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordPayAmtPerSeq>19000</ordPayAmtPerSeq>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <plcodrCnfDt>null</plcodrCnfDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerDscPrcPerSeq>2280</sellerDscPrcPerSeq>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <tmallDscPrcPerSeq>410</tmallDscPrcPerSeq>
    <stlPlnAmt>19000</stlPlnAmt>
    <gifeser>1</gifeser>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <ordCnQty>0</ordCnQty>
    <dlvMthdCd>01</dlvMthdCd>
    <dlvEtprsCd>00007</dlvEtprsCd>
    <invcNo>1234567890</invcNo>
    <sndEndDt>2015-01-12 16:36:14</sndEndDt>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <engNm>CHULSU KIM</engNm>
    <psnCscUniqNo>P000000000000</psnCscUniqNo>
    <cscOtpNo/>
    <visitDlvYn/>
    <sendGiftYn>Y</sendGiftYn>
    <moCpnDscSellerDfrmAmt>0</moCpnDscSellerDfrmAmt>
    <basicDscSellerDfrmAmt>0</basicDscSellerDfrmAmt>
    <prdUrl/>
    <dispCtgr1Nm/>
    <dispCtgr2Nm/>
    <dispCtgr3Nm/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | lstDlvCst | String | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordPayAmtPerSeq | Integer | X | 순번별 결제금액 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | plcodrCnfDt | String | O | 발주확인일시 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerDscPrcPerSeq | Integer | X | 순번별 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | tmallDscPrcPerSeq | Integer | X | 순번별 11번가 할인금액 |
|  | stlPlnAmt | String | O | 정산예정금액 |
|  | gifeser | Enum | O | 선물포장 → 0 : 요청 없음 → 1 : 선물포장 요청 → 2 : 포장재 동봉 요청 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | ordCnQty | Integer | O | 취소신청수량 |
|  | dlvMthdCd | Enum | O | 배송방식 2015/03/20(금)부터 신규제공 → 01 : 택배 → 04 : 우편(소포/등기) → 05 : 직접전달(화물배달) → 06 : 퀵서비스 → 99 : 배송없음 |
|  | dlvEtprsCd | Enum | O | 택배사 코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
|  | invcNo | String | O | 송장번호 2015/03/20(금)부터 신규제공 |
|  | sndEndDt | String | O | 발송처리일 2015/03/20(금)부터 신규제공 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | engNm | String | X | 영문명 2019/3/28 부터 신규제공 |
|  | psnCscUniqNo | String | X | 개인통관고유부호 2019/3/28 부터 신규제공 |
|  | cscOtpNo | String | X | 관세청 일회용 인증번호 관세청 신규 시스템 오픈(2026/09/07) 이후 주문부터 제공, 이전 주문은 빈 문자열("")로 반환 |
|  | visitDlvYn | String | O | 방문수령여부 2019/07/15 부터신규제공 (방문수령 주문건인지 확인가능) |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인가능) |
|  | moCpnDscSellerDfrmAmt | String | O | 판매자분담 쿠폰할인액, 11번가가 발행한 쿠폰에서 판매자가 분담한 할인금액 2026/08/05부터 신규제공 |
|  | basicDscSellerDfrmAmt | String | O | 상품에 설정한 기본즉시할인 2026/08/05부터 신규제공 |
|  | prdUrl | String | X | 상품 url 2026/09/30부터 신규제공 |
|  | dispCtgr1Nm | String | X | 상품 대카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr2Nm | String | X | 상품 중카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr3Nm | String | X | 상품 소카테고리명 2026/09/30부터 신규제공 |

### [ST-02-02] 결제대기 내역
- **전체순번**: `045` / **경로**: `공통 API > 주문 > 결제완료 > 결제대기 내역`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/standby/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=1728`

#### Seller - 주문 - 결제대기 내역 (입금대기 목록조회)

조회 기간은 최대 7일(1주일)입니다. 무통장 입금 주문이 완료되어 결제를 기다리는 주문상품입니다.(예약상품 무통장 입금 주문건 포함)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/standby/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3102 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3103 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <dlvNo>40860365</dlvNo>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrdStat>102</ordPrdStat>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <bmDlvCst>0</bmDlvCst>
    <bmDlvCstType>01</bmDlvCstType>
    <dlvEtprsCd>00007</dlvEtprsCd>
    <dlvMthdCd>01</dlvMthdCd>
    <freeGiftNo/>
    <freeGiftQty/>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <invcNo/>
    <lstDlvCst>2800</lstDlvCst>
    <ordStlEndDt>2015-01-13 16:52:24</ordStlEndDt>
    <plcodrCnfDt>2015-01-13 17:02:57</plcodrCnfDt>
    <sndEndDt>2015-01-13 17:05:22</sndEndDt>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <sendGiftYn>Y</sendGiftYn>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | dlvNo | String | O | 배송번호 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrdStat | String | O | 주문상태코드 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | bmDlvCst | Integer | O | 도서산간배송비 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvEtprsCd | String | O | 배송업체코드 |
|  | dlvMthdCd | Enum | O | 배송방식 2015/03/20(금)부터 신규제공 → 01 : 택배 → 04 : 우편(소포/등기) → 05 : 직접전달(화물배달) → 06 : 퀵서비스 → 99 : 배송없음 |
|  | freeGiftNo | Integer | O | 사은품번호 |
|  | freeGiftQty | Integer | O | 사은품수량 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | - api 사용유저는 해당사항 없음 |
|  | invcNo | String | O | 송장번호 2015/03/20(금)부터 신규제공 |
|  | lstDlvCst | Integer | O | 배송비 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | plcodrCnfDt | String | O | 발주확인일시 |
|  | sndEndDt | String | O | 발송처리일 2015/03/20(금)부터 신규제공 |
|  | typeAdd | Enum | O | 주소 유형 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인가능) |

### [ST-02-03] 배송지 입력대기 목록 요청
- **전체순번**: `046` / **경로**: `공통 API > 주문 > 결제완료 > 배송지 입력대기 목록 요청`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/delvplacestandby/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=1800`

#### Seller - 주문 - 배송지 입력대기 목록조회

조회 기간은 최대 7일(1주일)입니다. 선물하기 결제가 완료되어 배송지 입력을 기다리는 상품입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/delvplacestandby/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3102 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3103 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <dlvNo>40860365</dlvNo>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <typeBilNo/>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <sendGiftYn>Y</sendGiftYn>
    <moCpnDscSellerDfrmAmt>0</moCpnDscSellerDfrmAmt>
    <basicDscSellerDfrmAmt>0</basicDscSellerDfrmAmt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | dlvNo | String | O | 배송번호 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인 |
|  | moCpnDscSellerDfrmAmt | String | O | 판매자분담 쿠폰할인액, 11번가가 발행한 쿠폰에서 판매자가 분담한 할인금액 2026/08/05부터 신규제공 |
|  | basicDscSellerDfrmAmt | String | O | 상품에 설정한 기본즉시할인 2026/08/05부터 신규제공 |

### [ST-02-04] 발주확인할내역(기간별 결제완료_목록조회)
- **전체순번**: `047` / **경로**: `공통 API > 주문 > 결제완료 > 발주확인할내역(기간별 결제완료_목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/complete/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=1876`

#### Seller - 주문 - 발주확인할 내역 (결재완료 목록조회)

조회 기간은 최대 7일(1주일)입니다. 결제완료되어 발송을 기다리는 주문상품입니다. 상품재고, 묶음배송상품, 추가구성상품 등을 확인하시고 발송가능한 상품이면 [발주확인] 처리하십시오. [발주확인]된 주문에 대해서는 구매자가 임의로 주문을 취소하거나, 배송지정보를 변경할 수 없습니다. 단, [발주확인] 이후 주문취소는 구매자가 주문 취소요청을 하고 판매자의 취소승인을 통해 진행됩니다. ‘취소/반품/교환 > 취소관리’에서 취소요청 주문을 확인해주십시오. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다. 최대 3,000건까지 조회 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/complete/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3103 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3105 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <gifeser>1</gifeser>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <engNm>CHULSU KIM</engNm>
    <psnCscUniqNo>P000000000000</psnCscUniqNo>
    <cscOtpNo/>
    <dlvSndDue>2019-05-30 04:07:11</dlvSndDue>
    <delaySendDt>2019-05-30 04:07:11</delaySendDt>
    <visitDlvYn/>
    <sendGiftYn>Y</sendGiftYn>
    <sendClfCd>Y</sendClfCd>
    <use11stRetailYn/>
    <moCpnDscSellerDfrmAmt>0</moCpnDscSellerDfrmAmt>
    <basicDscSellerDfrmAmt>0</basicDscSellerDfrmAmt>
    <prdUrl/>
    <dispCtgr1Nm/>
    <dispCtgr2Nm/>
    <dispCtgr3Nm/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | gifeser | Enum | O | 선물포장 → 0 : 요청 없음 → 1 : 선물포장 요청 → 2 : 포장재 동봉 요청 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | engNm | String | X | 영문명 2019/3/28 부터 신규제공 |
|  | psnCscUniqNo | String | X | 개인통관고유부호 2019/3/28 부터 신규제공 |
|  | cscOtpNo | String | X | 관세청 일회용 인증번호 관세청 신규 시스템 오픈(2026/09/07) 이후 주문부터 제공, 이전 주문은 빈 문자열("")로 반환 |
|  | dlvSndDue | String | O | 발송마감일자 2019/05/30 부터 신규제공 (주문시 발송약속한 마감일자) |
|  | delaySendDt | String | O | 발송예정일자 2019/05/30 부터 신규제공 (발송지연안내 한 일자) |
|  | visitDlvYn | String | O | 방문수령여부 2019/07/15 부터신규제공 (방문수령 주문건인지 확인가능) |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인가능) |
|  | sendClfCd | String | O | 오늘발송 설정 상품 여부 2021/08/26 부터 신규제공(Y/N) |
|  | use11stRetailYn | String | X | 11번가 물류센터 이용 여부 |
|  | moCpnDscSellerDfrmAmt | String | O | 판매자분담 쿠폰할인액, 11번가가 발행한 쿠폰에서 판매자가 분담한 할인금액 2026/08/05부터 신규제공 |
|  | basicDscSellerDfrmAmt | String | O | 상품에 설정한 기본즉시할인 2026/08/05부터 신규제공 |
|  | prdUrl | String | X | 상품 url 2026/09/30부터 신규제공 |
|  | dispCtgr1Nm | String | X | 상품 대카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr2Nm | String | X | 상품 중카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr3Nm | String | X | 상품 소카테고리명 2026/09/30부터 신규제공 |

### [ST-02-05] 오늘발송 요청내역 (결제완료 목록조회)
- **전체순번**: `048` / **경로**: `공통 API > 주문 > 결제완료 > 오늘발송 요청내역 (결제완료 목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/todaydelivery/completes`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=6741`

#### 오늘발송 요청내역 (결제완료 목록조회)

- 중요 : 발주확인할 내역 (기간별 결제완료 목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일로 자동 셋팅됩니다. 오늘내로 반드시 발송처리 해야 할 주문상품입니다. 설정한 발송예정일 기준으로 오늘까지 발송처리가 안된 주문건이오니, 반드시 오늘내로 발송처리 해주세요. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 만약 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 고객안내 후 품절취소를 진행해주세요. 이를 위반할 경우 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/todaydelivery/completes

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3103 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3105 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <gifeser>1</gifeser>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <engNm>CHULSU KIM</engNm>
    <psnCscUniqNo>P000000000000</psnCscUniqNo>
    <cscOtpNo/>
    <dlvSndDue>2019-05-20 00:00:00</dlvSndDue>
    <delaySendDt>2019-05-20 00:00:00</delaySendDt>
    <sendGiftYn>Y</sendGiftYn>
    <prdUrl/>
    <dispCtgr1Nm/>
    <dispCtgr2Nm/>
    <dispCtgr3Nm/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 03 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | gifeser | Enum | O | 선물포장 → 0 : 요청 없음 → 1 : 선물포장 요청 → 2 : 포장재 동봉 요청 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | engNm | String | X | 영문명 2019/3/28 부터 신규제공 |
|  | psnCscUniqNo | String | X | 개인통관고유부호 2019/3/28 부터 신규제공 |
|  | cscOtpNo | String | X | 관세청 일회용 인증번호 관세청 신규 시스템 오픈(2026/09/07) 이후 주문부터 제공, 이전 주문은 빈 문자열("")로 반환 |
|  | dlvSndDue | String | O | 발송마감일자 2019/05/20부터 신규제공 |
|  | delaySendDt | String | O | 예상발송일 2019/05/20부터 신규제공 |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인가능) |
|  | prdUrl | String | X | 상품 url 2026/09/30부터 신규제공 |
|  | dispCtgr1Nm | String | X | 상품 대카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr2Nm | String | X | 상품 중카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr3Nm | String | X | 상품 소카테고리명 2026/09/30부터 신규제공 |

### [ST-02-06] 발송기한경과 요청내역 (결제완료 목록조회)
- **전체순번**: `049` / **경로**: `공통 API > 주문 > 결제완료 > 발송기한경과 요청내역 (결제완료 목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/delaydelivery/completes`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=6743`

#### 발송기한경과 요청내역 (결제완료 목록조회)

- 중요 : 발주확인할 내역 (기간별 결제완료 목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일기준 발송처리기한 경과된 주문건 모두 조회됩니다. 설정한 발송예정일 기준에 발송처리를 하지 못한 주문건입니다. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 최대한 빨리 발송처리를 진행해주시고 만약 빠른 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 품절취소를 진행해주세요. 발송기한 경과된 주문은 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/delaydelivery/completes

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3103 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3105 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <gifeser>1</gifeser>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <engNm>CHULSU KIM</engNm>
    <psnCscUniqNo>P000000000000</psnCscUniqNo>
    <cscOtpNo/>
    <dlvSndDue>2019-05-20 00:00:00</dlvSndDue>
    <delaySendDt>2019-05-20 00:00:00</delaySendDt>
    <sendGiftYn>Y</sendGiftYn>
    <prdUrl/>
    <dispCtgr1Nm/>
    <dispCtgr2Nm/>
    <dispCtgr3Nm/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | gifeser | Enum | O | 선물포장 → 0 : 요청 없음 → 1 : 선물포장 요청 → 2 : 포장재 동봉 요청 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | engNm | String | X | 영문명 2019/3/28 부터 신규제공 |
|  | psnCscUniqNo | String | X | 개인통관고유부호 2019/3/28 부터 신규제공 |
|  | cscOtpNo | String | X | 관세청 일회용 인증번호 관세청 신규 시스템 오픈(2026/09/07) 이후 주문부터 제공, 이전 주문은 빈 문자열("")로 반환 |
|  | dlvSndDue | String | O | 발송마감일자 2019/05/20부터 신규제공 |
|  | delaySendDt | String | O | 예상발송일 2019/05/20부터 신규제공 |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인가능) |
|  | prdUrl | String | X | 상품 url 2026/09/30부터 신규제공 |
|  | dispCtgr1Nm | String | X | 상품 대카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr2Nm | String | X | 상품 중카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr3Nm | String | X | 상품 소카테고리명 2026/09/30부터 신규제공 |

---
## [발주처리] (categoryNo=111)

### [ST-02-07] 발주확인처리
- **전체순번**: `050` / **경로**: `공통 API > 주문 > 발주처리 > 발주확인처리`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/reqpackaging/[ordNo]/[ordPrdSeq]/[addPrdYn]/[addPrdNo]/[dlvNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111`

#### Seller - 주문 - 발주확인처리 (배송준비중 처리)

발주확인할 내역에서 읽어온 주문을 발주확인처리 할 수 있습니다. 상품재고, 묶음배송상품, 추가구성상품 등을 확인하시고 발송가능한 상품이면 [발주확인] 처리하십시오. [발주확인]된 주문에 대해서는 구매자가 임의로 주문을 취소하거나, 배송지정보를 변경할 수 없습니다. 단, [발주확인] 이후 주문취소는 구매자가 주문 취소요청을 하고 판매자의 취소승인을 통해 진행됩니다. ‘취소/반품/교환 > 취소관리’에서 취소요청 주문을 확인해주십시오. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다. 발주처리는 동일 배송번호(묶음배송)와 동일 상품번호 단위로 일괄 처리됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/reqpackaging/[ordNo]/[ordPrdSeq]/[addPrdYn]/[addPrdNo]/[dlvNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| addPrdYn | Enum | O | 추가 구성 상품 여부 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
| addPrdNo | String | O | 추가 구성 상품 번호 null : 추가구성상품이 없을 경우 null 을 입력 |
| dlvNo | String | O | 배송번호 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 발주처리가 되었습니다.</result_text>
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
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3206 : 이미 발주 처리 되었거나 , 발주 처리할 건이 없습니다. 설명 - 발주처리를 요청한 상품 1건과 같이 추가 구매한 상품 1건을 함께 발주처리 된 경우, 추가 구성상품은 본상품과 같이 배송준비중 처리가 됩니다. 본상품만 배송준비중으로 처리 하여도 추가구성상품은 본상품과 같이 배송준비중으로 처리가 됩니다. → -3207 : 주문상품 상태 수정 오류 (추가상품 포함) 설명 - 시스템 장애 입니다. 우선 결제목록을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 배송준비중 으로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3210 : 전세계배송 주문건인 경우, SellerOffice에서 바코드를 출력한후, 발주확인이 가능합니다. 설명 - 발주확인시 "바코드출력 횟수가 1이상이어야만 발주확인 가능" 함. → -3211 : 주문취소된 주문건입니다. → -3214 : 취소처리중인 주문건입니다. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

### [ST-02-08] 발송처리할_내역(배송준비중_목록조회)
- **전체순번**: `051` / **경로**: `공통 API > 주문 > 발주처리 > 발송처리할_내역(배송준비중_목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/packaging/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=1635`

#### Seller - 주문 - 발송처리할 내역 (배송준비중 목록조회)

조회 기간은 최대 7일(1주일)입니다. 발주확인이 완료된 주문입니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

- 최대 3,000건까지 조회 가능합니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/packaging/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3303 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3304 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3305 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <plcodrCnfDt>null</plcodrCnfDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <stlPlnAmt>19000</stlPlnAmt>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <dlvSndDue/>
    <delaySendDt/>
    <sendGiftYn>Y</sendGiftYn>
    <sendClfCd>Y</sendClfCd>
    <tmallDscPrcPerSeq>0</tmallDscPrcPerSeq>
    <sellerDscPrcPerSeq>0</sellerDscPrcPerSeq>
    <ordPayAmtPerSeq>0</ordPayAmtPerSeq>
    <visitDlvYn>N</visitDlvYn>
    <psnCscUniqNo/>
    <cscOtpNo/>
    <use11stRetailYn/>
    <prdUrl/>
    <dispCtgr1Nm/>
    <dispCtgr2Nm/>
    <dispCtgr3Nm/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | plcodrCnfDt | String | O | 발주확인일시 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | stlPlnAmt | String | O | 정산예정금액 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | dlvSndDue | String | O | 발송마감일자 발송마감일자 2019/05/30 부터 신규제공 (주문시 발송약속한 마감일자) |
|  | delaySendDt | String | O | 발송예정일자 발송예정일자 2019/05/30 부터 신규제공 (발송지연안내 한 일자) |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인) |
|  | sendClfCd | String | O | 오늘발송 설정 상품 여부 2021/08/26 부터 신규제공(Y/N) |
|  | tmallDscPrcPerSeq | Integer | O | 순번별 11번가 할인금액 |
|  | sellerDscPrcPerSeq | Integer | O | 순번별 판매자 할인금액 |
|  | ordPayAmtPerSeq | Integer | O | 순번별 결제금액 |
|  | visitDlvYn | String | X | 방문수령여부 |
|  | psnCscUniqNo | String | X | 개인통관고유부호 |
|  | cscOtpNo | String | X | 관세청 일회용 인증번호 관세청 신규 시스템 오픈(2026/09/07) 이후 주문부터 제공, 이전 주문은 빈 문자열("")로 반환 |
|  | use11stRetailYn | String | X | 11번가 물류센터 이용 여부 |
|  | prdUrl | String | X | 상품 url 2026/09/30부터 신규제공 |
|  | dispCtgr1Nm | String | X | 상품 대카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr2Nm | String | X | 상품 중카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr3Nm | String | X | 상품 소카테고리명 2026/09/30부터 신규제공 |

### [ST-02-09] 발송지연안내 처리
- **전체순번**: `052` / **경로**: `공통 API > 주문 > 발주처리 > 발송지연안내 처리`
- **호출**: `POST` `https://api.11st.co.kr/rest/ordservices/deliveryDelayGuide`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=6728`

#### 발송지연안내 처리

발송지연안내는 결제완료, 배송준비중 상태일때만 발송 가능합니다. 발송지연 안내시 구매자에게 Email과 SMS로 안내가 됩니다. 예상발송일까지 발송지연에 따른 페널티는 부과되지 않습니다. 단, 예상발송일을 경과하게 되면 페널티가 부과될 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/deliveryDelayGuide

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| DeliveryDelayGuideRequest |  | O | DeliveryDelayGuideRequest |  |
|  | ordNo | String | O | 주문번호 |
|  | dlvNo | String | O | 배송번호 |
|  | delaySendDt | String | O | 예상발송일 |
|  | delaySendRsnCd | Enum | O | 발송지연사유 → 01 : 단기 재고 부족 → 02 : 주문폭주로 인한 작업지연 → 03 : 주문제작 시간이 필요 → 04 : 고객 요청 → 05 : 기타 |
|  | delaySendRsn | String | O | 상세사유 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 2 건이 발송지연 처리 되었습니다.</result_text>
</ResultOrder>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -28001 : 판매자 번호를 알 수 없습니다. → -28301 : 주문번호가 올바르지 않습니다. → -28302 : 배송번호가 올바르지 않습니다. → -28303 : 예약발송일 값이 올바르지 않습니다 . → -28304 : 발송지연사유 값이 올바르지 않습니다. → -28305 : 상세사유 값이 올바르지 않습니다. → -28306 : 예약발송일은 최대 D+30일까지 가능합니다. → -28307 : 상세사유 값은 20~300Byte 사이로 입력해 주세요. → -28311 : 발송지연 요청 조건에 만족하지 않습니다. 요청 조건을 확인해 주세요. |
|  | result_text | String | O | 결과내용 |

### [ST-02-10] 오늘발송 요청내역 (배송준비중 목록조회)
- **전체순번**: `053` / **경로**: `공통 API > 주문 > 발주처리 > 오늘발송 요청내역 (배송준비중 목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/todaydelivery/packagings`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=6742`

#### 오늘발송 요청내역 (배송준비중 목록조회)

- 중요 : 발송처리할 내역 (배송준비중_목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일로 자동 셋팅되며, 오늘내로 반드시 발송처리 해야 할 주문상품입니다. 설정한 발송예정일 기준으로 오늘까지 발송처리가 안된 주문건이오니, 반드시 오늘내로 발송처리 해주세요. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 만약 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 고객안내 후 품절취소를 진행해주세요. 이를 위반할 경우 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/todaydelivery/packagings

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3303 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3304 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3305 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo/>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <plcodrCnfDt>null</plcodrCnfDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <dlvSndDue>2019-05-20 00:00:00</dlvSndDue>
    <delaySendDt>2019-05-20 00:00:00</delaySendDt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | plcodrCnfDt | String | O | 발주확인일시 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 희망일배송 모델코드 2017/04/20 부터 신규제공 |
|  | dlvSndDue | String | O | 발송마감일자 2019/05/20부터 신규제공 |
|  | delaySendDt | String | O | 발송예정일자 2019/05/20부터 신규제공 |

### [ST-02-11] 발송기한경과 요청내역 (배송준비중 목록조회)
- **전체순번**: `054` / **경로**: `공통 API > 주문 > 발주처리 > 발송기한경과 요청내역 (배송준비중 목록조회)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/delaydelivery/packagings`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=6744`

#### 발송기한경과 요청내역 (배송준비중 목록조회)

- 중요 : 발송처리할 내역 (배송준비중_목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일기준 발송처리기한 경과된 주문건 모두 조회되며, 설정한 발송예정일 기준에 발송처리를 하지 못한 주문건입니다. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 최대한 빨리 발송처리를 진행해주시고 만약 빠른 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 품절취소를 진행해주세요. 발송기한 경과된 주문은 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/delaydelivery/packagings

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3303 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3304 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3305 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo/>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm/>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvNo>40860365</dlvNo>
    <gblDlvYn>N</gblDlvYn>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <plcodrCnfDt>null</plcodrCnfDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <typeAdd>01</typeAdd>
    <typeBilNo/>
    <lstTmallDscPrc>0</lstTmallDscPrc>
    <lstSellerDscPrc>0</lstSellerDscPrc>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <appmtDdDlvDy>20170420</appmtDdDlvDy>
    <appmtEltRefuseYn/>
    <appmtselStockCd/>
    <dlvSndDue>2019-05-20 00:00:00</dlvSndDue>
    <delaySendDt>2019-05-20 00:00:00</delaySendDt>
    <psnCscUniqNo/>
    <cscOtpNo/>
    <prdUrl/>
    <dispCtgr1Nm/>
    <dispCtgr2Nm/>
    <dispCtgr3Nm/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvNo | String | O | 배송번호 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | plcodrCnfDt | String | O | 발주확인일시 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | typeAdd | Enum | O | 주소 유형 2013/11/29(금) 주문건부터 신규제공 → 01 : 지번명 → 02 : 도로명 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | lstTmallDscPrc | Integer | O | 11번가 할인금액-각상품별 |
|  | lstSellerDscPrc | Integer | O | 판매자 할인금액-각상품별 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | appmtDdDlvDy | String | O | 희망배송일자(대형가전/가구) 2017/04/20 부터 신규제공 |
|  | appmtEltRefuseYn | Enum | O | 폐가전수거여부 2017/04/20 부터 신규제공 → Y : 폐가전 수거요청함 → N : 폐가전 수거요청안함 |
|  | appmtselStockCd | String | O | 발송마감일자 2017/04/20 부터 신규제공 |
|  | dlvSndDue | String | O | 발송마감일자 2019/05/20부터 신규제공 |
|  | delaySendDt | String | O | 발송예정일자 2019/05/20부터 신규제공 |
|  | psnCscUniqNo | String | X | 개인통관고유부호 |
|  | cscOtpNo | String | X | 관세청 일회용 인증번호 관세청 신규 시스템 오픈(2026/09/07) 이후 주문부터 제공, 이전 주문은 빈 문자열("")로 반환 |
|  | prdUrl | String | X | 상품 url 2026/09/30부터 신규제공 |
|  | dispCtgr1Nm | String | X | 상품 대카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr2Nm | String | X | 상품 중카테고리명 2026/09/30부터 신규제공 |
|  | dispCtgr3Nm | String | X | 상품 소카테고리명 2026/09/30부터 신규제공 |

---
## [발송처리] (categoryNo=112)

### [ST-02-12] 부분발송처리
- **전체순번**: `055` / **경로**: `공통 API > 주문 > 발송처리 > 부분발송처리`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]/[partDlvYn]/[ordNo]/[ordPrdSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112`

#### Seller - 주문 - 부분발송처리 (부분 배송중 처리)

발송처리할 내역에서 읽어온 주문 중 묶음 주문상품에 중 재고가 있는 일부 상품에 대하여 부분발송처리 할 수 있습니다. 기존 발송처리 API와 처리 로직은 동일하지만, 묶음 주문상품을 한번에 발송처리 하지 못할 경우에만 사용하셔야 합니다. 부분발송 API 사용시, 사전에 구매자의 동의를 얻은 후에 발송 처리를 할 수 있습니다. 추가구성 상품만 부분발송은 불가합니다. 배송주체가 "업체배송"인 주문만 해당 API를 이용하셔야 합니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]/[partDlvYn]/[ordNo]/[ordPrdSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sendDt | String | O | 보낸일자 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 |
| dlvEtprsCd | Enum | O | 배송업체 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL (해외) → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00070 : 홈픽택배 → 00131 : 큐브플로우 → 00133 : 딜리박스 → 00134 : 위니온로직스 → 00135 : 딜리래빗 → 00136 : 풀무원샘물 → 00137 : 티에스지로지스 → 00138 : 든든택배 → 00139 : 모든로지스 → 00140 : 에스더쉬핑 → 00141 : 제이더블유티엔엘 → 00142 : 벤더피아 → 00143 : 한샘 → 00144 : JCLS → 00145 : 지케이글로벌 → 00146 : 서림물류 → 00147 : 비알씨에이치 → 00148 : 신세계까사 → 00149 : 발렉스 → 00151 : 반얀로지스틱스 → 00152 : 컬리넥스트마일 |
| invcNo | String | O | 송장번호 |
| dlvNo | String | O | 배송번호 |
| partDlvYn | String | O | 부분발송여부 Y : 부분발송 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문상품순번 복수개일 경우 ,로 구분하여 나열 ex) 1,2 |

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
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사코드가 다른 택배사 이거나, 송장번호가 잘못된 경우 입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해 주세요 → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요 → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3321 : 전세계배송 주문 중 중문11번가 주문건은 부분발송처리가 불가능합니다. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

### [ST-02-13] 판매불가처리
- **전체순번**: `056` / **경로**: `공통 API > 주문 > 발송처리 > 판매불가처리`
- **호출**: `GET` `https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=1638`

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

### [ST-02-14] 발송처리(배송중_처리)
- **전체순번**: `057` / **경로**: `공통 API > 주문 > 발송처리 > 발송처리(배송중_처리)`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=1888`

#### Seller - 주문 - 발송처리 (배송중 처리)

발송처리할 내역에서 읽어온 주문을 발송처리 할 수 있습니다. 배송주체가 "업체배송"인 주문만 해당 API를 이용하셔야 합니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sendDt | String | O | 보낸일자 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 (배송업체와 송장번호는 null을 입력) |
| dlvEtprsCd | Enum | O | 배송업체 null : 배송방식이 05(배송없음)일 때 null을 입력 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 카카오T 당일배송 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 → 00131 : 큐브플로우 → 00133 : 딜리박스 → 00134 : 위니온로직스 → 00135 : 딜리래빗 → 00136 : 풀무원샘물 → 00137 : 티에스지로지스 → 00138 : 든든택배 → 00139 : 모든로지스 → 00140 : 에스더쉬핑 → 00141 : 제이더블유티엔엘 → 00142 : 벤더피아 → 00143 : 한샘 → 00144 : JCLS → 00145 : 지케이글로벌 → 00146 : 서림물류 → 00147 : 비알씨에이치 → 00148 : 신세계까사 → 00149 : 발렉스 → 00151 : 반얀로지스틱스 → 00152 : 컬리넥스트마일 |
| invcNo | String | O | 송장번호 null : 배송방식이 05(배송없음)일 때 null을 입력 |
| dlvNo | String | O | 배송번호 |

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
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사 코드가 다른 택배사이거나, 송장번호가 잘못된 경우입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 이미 다른 주문번호에 사용된 송장번호 입니다. 송장번호를 다시 한번 확인하시고 호출해주세요. 정상적인 송장번호인 경우에는 판매자 센터로 연락주세요. → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요. 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3313 : 해당 배송번호의 주문상태가 이미 변경 되었습니다. 변경된 상태 : (취소처리중, 취소완료, 반품완료, 배송중 등등) 설명 - 요청하신 배송번호의 해당 하는 상품들이 이미 다른 상태로 변경되어서 발송처리할 목록이 없는 상태 입니다. 해당 배송번호에 해당 하는 상품상태가 어떤 상태로 변경되 되었는지 표시 되니 참고 하시기 바랍니다. 해당 배송번호의 주문번호로 취소신청, 발송완료 내역, 반품관리 된 내역을 요청하셔서 비교해 보시고, 각 해당 메뉴 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

#### Links

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 이름 / (Name) | 링크 / (Link) |
| --- | --- |

### [ST-02-15] SMS 재전송(11번가)API
- **전체순번**: `058` / **경로**: `공통 API > 주문 > 발송처리 > SMS 재전송(11번가)API`
- **호출**: `-` `-`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=2044`

> *(11번가 Open API 포털 원문 미제공: 콘텐츠가 존재하지 않습니다)*

### [ST-02-16] SMS전송상품 배송완료
- **전체순번**: `059` / **경로**: `공통 API > 주문 > 발송처리 > SMS전송상품 배송완료`
- **호출**: `-` `-`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=2045`

> *(11번가 Open API 포털 원문 미제공: 콘텐츠가 존재하지 않습니다)*

### [ST-02-17] 수량 분리발송처리
- **전체순번**: `060` / **경로**: `공통 API > 주문 > 발송처리 > 수량 분리발송처리`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}/{dlvQty}/{ordNo}/{ordPrdSeq}/{invcAddData}`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=6791`

#### 수량 분리발송처리 (1개의 주문상품 여러개 나눠서 송장등록 가능)

발송처리할 내역에서 읽어온 주문 중, 1개의 주문상품의 여러개의 송장으로 발송처리 해야할경우 해당API를 이용해주세요.

배송주체가 "업체배송"인 주문만 해당 API를 이용하셔야 합니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}/{dlvQty}/{ordNo}/{ordPrdSeq}/{invcAddData}

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sendDt | String | O | 보낸일자 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 |
| dlvEtprsCd | Enum | O | 배송업체 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00061 : CU편의점택배 → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 → 00131 : 큐브플로우 → 00133 : 딜리박스 → 00134 : 위니온로직스 → 00135 : 딜리래빗 → 00136 : 풀무원샘물 → 00137 : 티에스지로지스 → 00138 : 든든택배 → 00139 : 모든로지스 → 00140 : 에스더쉬핑 → 00141 : 제이더블유티엔엘 → 00142 : 벤더피아 → 00143 : 한샘 → 00144 : JCLS → 00145 : 지케이글로벌 → 00146 : 서림물류 → 00147 : 비알씨에이치 → 00148 : 신세계까사 → 00149 : 발렉스 → 00151 : 반얀로지스틱스 → 00152 : 컬리넥스트마일 |
| invcNo | String | O | 첫번째 송장번호 ★첫번째★ 분리될 송장번호를 입력하세요. |
| dlvNo | String | O | 배송번호 |
| dlvQty | String | O | 첫번째 주문수량 ★첫번째★ 분리될 주문수량을 입력하세요. |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문상품순번 복수개일 경우 ,로 구분하여 나열 ex) 1,2 |
| invcAddData | String | O | 두번째부터 분리될 송장번호,수량 ★두번째부터★ 분리될 송장번호와 수량을 예시된 형식으로 입력하세요. : 송장번호@갯수^송장번호@갯수 (2234566471@2^2234566472@3) |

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
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사코드가 다른 택배사 이거나, 송장번호가 잘못된 경우 입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해 주세요 → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3321 : 전세계배송 주문 중 중문11번가 주문건은 부분발송처리가 불가능합니다. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

### [ST-02-18] 방문배송완료 처리
- **전체순번**: `061` / **경로**: `공통 API > 주문 > 발송처리 > 방문배송완료 처리`
- **호출**: `POST` `https://api.11st.co.kr/rest/ordservices/visitdlvend/[dlvNo]/[ordNo]/[visitDlvCertCode]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=7052`

#### Seller - 주문 - 방문발송처리 (배송완료 처리)

방문수령주문에 대하여 발송처리와 배송완료처리를 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/visitdlvend/[dlvNo]/[ordNo]/[visitDlvCertCode]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| dlvNo | String | O | 배송번호 |
| ordNo | String | O | 주문번호 |
| visitDlvCertCode | String | O | 방문수령인증번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| n2:orders |  | O | n2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → -1001 : 방문수령인증코드가 유효하지 않습니다. 다시 한 번 확인해주세요. → -1002 : 방문수령인증코드가 유효하지 않습니다. 다시 한 번 확인해주세요. → -1 : 비지니스 Error |
|  | ns2:result_text | String | O | 결과메시지 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<n2:orders>
  <ns2:result_code/>
  <ns2:result_text/>
  <ns2:order>
    <ordNo/>
  </ns2:order>
</n2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| n2:orders |  | O | n2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 1 : 성공 |
|  | ns2:result_text | String | O | 결과내용 |
|  | ns2:order |  | X | ns2:order |
|  | ordNo | String | X | 주문번호 |

---
## [완료조회] (categoryNo=113)

### [ST-02-19] 판매완료내역
- **전체순번**: `062` / **경로**: `공통 API > 주문 > 완료조회 > 판매완료내역`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/completed/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113`

#### Seller - 주문 - 판매완료 내역 (구매확정 목록조회)

조회 기간은 최대 7일(1주일)입니다. 구매확정 주문을 조회하실 수 있습니다.

- 구매확정 : 배송완료일 이후 구매자가 [나의11번가]에서 ‘구매확정’하거나, 배송완료 이후 7일이 경과하도록 고객불만이 접수되지 않아 8일째 새벽에 시스템에서 ‘구매확정’합니다. (영업일 기준) 구매확정까지 완료된 주문은 익일 정산되고, 정산 익일에 송금됩니다. (영업일 기준) 취소/반품/교환 요청이 접수되면 해당 처리가 완료된 후 구매확정이 진행됩니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/completed/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3902 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3903 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3904 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <atmtBuyCnfrmYN>Y</atmtBuyCnfrmYN>
    <dlvCst>25000</dlvCst>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordNo>200912308151041</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <ordQty>1</ordQty>
    <pocnfrmDt>2010-01-15 15:58:18</pocnfrmDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <gblDlvYn>N</gblDlvYn>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <prdNo>29370295</prdNo>
    <ordPayAmt>16310</ordPayAmt>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
    <sendGiftYn>Y</sendGiftYn>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | atmtBuyCnfrmYN | Enum | O | 자동구매 확정여부 → Y : 시스템 자동수취 확인(배송완료 후 7일, 미 배송완료 데이터 중 발송처리일 21일 후) → N : 사용자 자동수취 확인 |
|  | dlvCst | Integer | O | 배송비 |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordQty | Integer | O | 수량 |
|  | pocnfrmDt | String | O | 수취확인일 |
|  | prdNm | String | O | 상품명 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | gblDlvYn | String | O | 전세계배송여부 2012/09/25(화)부터 신규제공 |
|  | ordDt | String | O | 주문일시 2013/01/17(금)부터 신규제공 |
|  | prdNo | String | O | 11번가상품번호 2013/01/17(금)부터 신규제공 |
|  | ordPayAmt | String | O | 결제금액 2013/01/17(금)부터 신규제공 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |
|  | sendGiftYn | String | X | 선물하기여부 2021/03/04 부터 신규제공 (선물 주문건인지 확인가능) |

### [ST-02-20] 배송완료내역
- **전체순번**: `063` / **경로**: `공통 API > 주문 > 완료조회 > 배송완료내역`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/dlvcompleted/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=1727`

#### Seller - 주문 - 배송완료 내역

조회 기간은 최대 7일(1주일)입니다. 배송완료 주문만을 조회하실 수 있습니다. 배송완료 상태에서 7일(영업일기준)이 경과할 때까지 수취확인이 되지 않을 경우, 시스템을 통해 자동수취확인이 이루어지며 그 이후엔 해당 API에는 데이터가 나타나지 않습니다. 배송완료 상태에서 구매자가 수취확인을 눌렀을 경우, 바로 수취확인이 이루어지며 그 이후엔 해당 API에는 데이터가 나타나지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/dlvcompleted/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3902 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3903 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3904 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <dlvCst>25000</dlvCst>
    <dlvCstType>03</dlvCstType>
    <bmDlvCst>4500</bmDlvCst>
    <bmDlvCstType>04</bmDlvCstType>
    <dlvEndDt>2010-01-15 15:58:18</dlvEndDt>
    <dlvNo>12345</dlvNo>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordId>test11st</ordId>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <gblDlvYn>N</gblDlvYn>
    <dlvMthdCd>01</dlvMthdCd>
    <dlvEtprsCd>00007</dlvEtprsCd>
    <invcNo>1234567890</invcNo>
    <sndEndDt>2015-01-12 16:36:14</sndEndDt>
    <typeBilNo/>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | bmDlvCst | Integer | O | 도서산간배송비 2014/12/19(금) 주문건부터 신규제공 |
|  | bmDlvCstType | Enum | O | 도서산간배송비 착불 여부 2014/12/19(금) 주문건부터 신규제공 → 01 : 선불 → 02 : 착불 → 04 : 도서산간배송비 청구 필요 (선물하기 주문) |
|  | dlvEndDt | String | O | 배송완료일 |
|  | dlvNo | String | O | 배송번호 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordId | String | O | 구매자ID |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | gblDlvYn | String | O | 전세계배송여부 2012/09/25(화)부터 신규제공 |
|  | dlvMthdCd | Enum | O | 배송방식 2015/03/20(금)부터 신규제공 → 01 : 택배 → 05 : 직접전달(화물배달) → 06 : 퀵서비스 → 99 : 배송없음 |
|  | dlvEtprsCd | Enum | O | 택배사 코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
|  | invcNo | String | O | 송장번호 2015/03/20(금)부터 신규제공 |
|  | sndEndDt | String | O | 발송처리일 2015/03/20(금)부터 신규제공 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |

### [ST-02-21] 상품미도착 조회
- **전체순번**: `064` / **경로**: `공통 API > 주문 > 완료조회 > 상품미도착 조회`
- **호출**: `GET` `https://api.11st.co.kr/rest/nondeliverys/nondeliverylist/[shDateType]/[shDateFrom]/[shDateTo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=6733`

#### 상품미도착내역

상품 미도착 내역 조회

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter, Query Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/nondeliverys/nondeliverylist/[shDateType]/[shDateFrom]/[shDateTo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| shDateType | Enum | O | 검색 기간 구분 → 01 : 결제완료일 → 02 : 발주확인일 → 03 : 발송처리일 |
| shDateFrom | String | O | 검색 시작일 |
| shDateTo | String | O | 검색 종료일 |

#### Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| query | String | X | 검색 조건 -검색 조건 추가시 shBuyerType=02,shBuyerText=abcd,shNonDlvStat=101,shRsnCode=101 와 같은 포맷으로 값 설정 후 인코딩 하여 보냄 |
| limit | String | X | 목록 최대 갯수 |
| start | String | X | 이전 페이지 마지막 로우 값 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns0:nonDeliverys>
  <ns0:nonDelivery>
    <no>1</no>
    <dlvNo>435792890</dlvNo>
    <ordNo>201812115736995</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrdStat>401</ordPrdStat>
    <ordPrdStatNm>배송중</ordPrdStatNm>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <optNm>색상:미스티레이크-2개</optNm>
    <sndEndDt>2018/12/11 13:27:37</sndEndDt>
    <plcodrCnfDt>2018/12/11 13:27:37</plcodrCnfDt>
    <prdNo>2147560356</prdNo>
    <ordQty>1</ordQty>
    <ordNm>홍길동</ordNm>
    <rcvrMailNo>04637</rcvrMailNo>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrBaseAddr>서울특별시 중구 한강대로 416 (남대문로5가,서울스퀘어)  1-1</rcvrBaseAddr>
    <ordStlEndDt>2018/12/11 13:27:37</ordStlEndDt>
    <dlvKdCdName>일반배송</dlvKdCdName>
    <rcvrNm>홍길동</rcvrNm>
    <dlvMthdCdNm>택배</dlvMthdCdNm>
    <invcNo>11111111</invcNo>
    <dlvEtprsNm>CJ대한통운</dlvEtprsNm>
    <dlvClf>업체배송</dlvClf>
    <partDlvYn>N</partDlvYn>
    <nonDlvSeq>970539</nonDlvSeq>
    <nonDlvStatNm>미도착처리중</nonDlvStatNm>
    <nonDlvReqDt>2018/12/11 13:27:37</nonDlvReqDt>
    <orderAmt>110,000</orderAmt>
    <addPrdNo>0</addPrdNo>
    <updateDt>2018/12/14 17:57:15</updateDt>
    <sellerDtlsRsn>재발송하였습니다</sellerDtlsRsn>
    <resendDlvMthdCdNm>택배</resendDlvMthdCdNm>
    <resendDlvEtprsCdNm>로젠택배</resendDlvEtprsCdNm>
    <resendInvcNo>11111111</resendInvcNo>
  </ns0:nonDelivery>
  <ns0:resultCode>0</ns0:resultCode>
  <ns0:resultMessage>OK</ns0:resultMessage>
</ns0:nonDeliverys>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns0:nonDeliverys |  | O | ns0:nonDeliverys |  |
|  | ns0:nonDelivery |  | O | ns0:nonDelivery |
|  | no | String | O | 순번 |
|  | dlvNo | String | O | 배송번호 |
|  | ordNo | String | O | 주문번호 |
|  | ordPrdSeq | String | O | 주문순번 |
|  | ordPrdStat | String | O | 주문상태코드 |
|  | ordPrdStatNm | String | O | 주문상태명 |
|  | prdNm | String | O | 상품명 |
|  | optNm | String | O | 옵션 |
|  | sndEndDt | String | O | 발송처리일 |
|  | plcodrCnfDt | String | O | 발주확인일 |
|  | prdNo | String | O | 상품번호 |
|  | ordQty | String | O | 수량 |
|  | ordNm | String | O | 구매자 |
|  | rcvrMailNo | String | O | 우편번호 |
|  | rcvrPrtblNo | String | O | 휴대폰번호 |
|  | rcvrBaseAddr | String | O | 주소 |
|  | ordStlEndDt | String | O | 결제일시 |
|  | dlvKdCdName | String | O | 묶음여부 |
|  | rcvrNm | String | O | 수취인 |
|  | dlvMthdCdNm | String | O | 배송방법 |
|  | invcNo | String | O | 송장번호 |
|  | dlvEtprsNm | String | O | 택배사 |
|  | dlvClf | String | O | 배송주체 |
|  | partDlvYn | String | O | 부분발송 |
|  | nonDlvSeq | String | O | 미도착접수번호 |
|  | nonDlvStatNm | String | O | 처리상태 |
|  | nonDlvReqDt | String | O | 미도착접수일 |
|  | orderAmt | String | O | 주문금액 |
|  | addPrdNo | String | O | 추가상품번호 |
|  | updateDt | String | O | 처리일시 |
|  | sellerDtlsRsn | String | O | 처리사유 |
|  | resendDlvMthdCdNm | String | O | 재발송 배송방법 |
|  | resendDlvEtprsCdNm | String | O | 재발송 택배사 |
|  | resendInvcNo | String | O | 재발송 송장번호 |
|  | ns0:resultCode | Enum | O | 응답코드 → 0 : OK → -1 : 시스템 오류 → 400 : 잘못된 요청 정보 → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns0:resultMessage | String | O | 응답메세지 |

### [ST-02-22] 상품미도착 처리
- **전체순번**: `065` / **경로**: `공통 API > 주문 > 완료조회 > 상품미도착 처리`
- **호출**: `PUT` `https://api.11st.co.kr/rest/nondeliverys/nondeliverystatus/[ordNo]/[ordPrdSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=6734`

#### 상품미도착처리

상품미도착처리

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

#### URL

https://api.11st.co.kr/rest/nondeliverys/nondeliverystatus/[ordNo]/[ordPrdSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| NonDelivery |  | O | NonDelivery |  |
|  | nonDlvSeq | String | O | 미도착접수번호 |
|  | sellerDtlsRsn | Enum | O | 사유구분값 → 101 : 구매자와 연락하여 협의하였습니다. → 102 : 재발송하였습니다. → 103 : 반품처리 하겠습니다. → 104 : 택배를 수령하시는 곳에서 다시 확인해 주세요. |
|  | sellerDtlsCont | String | O | 상세사유 |
|  | dlvMthdCd | Enum | X | 배송방법 (사유구분값이 102일 경우 필수값) → 01 : 택배 → 03 : 직접전달(화물배달) → 04 : 퀵서비스 → 05 : 배송필요없음 → 08 : 상담예약 |
|  | dlvEtprsCd | Enum | X | 택배사코드 (배송방법값이 01일 경우 필수값) → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
|  | invcNo | String | X | 송장번호 (배송방법값이 01일 경우 필수값) |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Result>
  <resultCode>0</resultCode>
  <resultMessage>상품미도착 처리 완료되었습니다.</resultMessage>
</Result>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Result |  | O | Result |  |
|  | resultCode | Enum | O | 응답코드 → 0 : 상품 미도착 처리가 정상적으로 처리 되거나 이미 처리된 건에 대해서 재요청이 왔을때 → -1 : 시스템 오류 → 400 : 잘못된 요청정보 → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | resultMessage | String | O | 응답메세지 |

### [ST-02-23] 배송중내역
- **전체순번**: `066` / **경로**: `공통 API > 주문 > 완료조회 > 배송중내역`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/shipping/{startTime}/{endTime}`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=6897`

#### Seller - 주문 - 배송중 내역

조회 기간은 최대 7일(1주일)입니다. 배송중 주문만을 조회하실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/shipping/{startTime}/{endTime}

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3902 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3903 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3904 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <dlvEtprsCd/>
    <invcNo>1234567890</invcNo>
    <ordNo>201001108318120</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <sndEndDt>2015-01-12 16:36:14</sndEndDt>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | dlvEtprsCd | Enum | O | 택배사 코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
|  | invcNo | String | O | 송장번호 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | sndEndDt | String | O | 발송처리일 |

---
## [예약판매] (categoryNo=114)

### [ST-02-24] 예약판매목록조회
- **전체순번**: `067` / **경로**: `공통 API > 주문 > 예약판매 > 예약판매목록조회`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/reservatecomplete/[startTime]/[endTime]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=114`

#### Seller - 주문 - 예약결제완료 목록조회

조회 기간은 최대 7일(1주일)입니다. 결제완료되어 입고완료를 기다리는 주문상품입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/reservatecomplete/[startTime]/[endTime]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3203 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3204 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3205 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <addPrdNo>0</addPrdNo>
    <addPrdYn>N</addPrdYn>
    <bndlDlvSeq>4506571</bndlDlvSeq>
    <bndlDlvYN>Y</bndlDlvYN>
    <custGrdNm>일반고객</custGrdNm>
    <dlvCst>0</dlvCst>
    <dlvCstType>03</dlvCstType>
    <dlvNo>40860365</dlvNo>
    <giftCd/>
    <memID>test11st</memID>
    <memNo>1111111</memNo>
    <ordAmt>19000</ordAmt>
    <ordBaseAddr>충북 청주시 상당구 용암동</ordBaseAddr>
    <ordDlvReqCont>null</ordDlvReqCont>
    <ordDt>2010-01-10 04:07:11</ordDt>
    <ordDtlsAddr>00번지</ordDtlsAddr>
    <ordMailNo>360100</ordMailNo>
    <ordNm>홍길동</ordNm>
    <ordNo>201001108318120</ordNo>
    <ordOptWonStl>0</ordOptWonStl>
    <ordPayAmt>16310</ordPayAmt>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrtblTel>[MASKED_PHONE]</ordPrtblTel>
    <ordQty>1</ordQty>
    <ordStlEndDt>2010-01-12 16:20:59</ordStlEndDt>
    <ordTlphnNo>070-9999-9999</ordTlphnNo>
    <plcodrCnfDt>null</plcodrCnfDt>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <prdStckNo>999999999</prdStckNo>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <selPrc>19000</selPrc>
    <sellerDscPrc>2280</sellerDscPrc>
    <sellerPrdCd>000000000133275</sellerPrdCd>
    <slctPrdOptNm>사이즈/색상:사이즈 - S(66)/색상 - 아이보리 [0000346774]-1개</slctPrdOptNm>
    <tmallDscPrc>410</tmallDscPrc>
    <gblDlvYn>N</gblDlvYn>
    <typeBilNo/>
    <referSeq>455221112</referSeq>
    <sellerStockCd>43434232</sellerStockCd>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | addPrdNo | Enum | O | 추가구성상품의 원상품번호 → 0 : 추가구성상품 아님 → 0이 아닐경우 : 추가구성상품의 원상품번호 |
|  | addPrdYn | Enum | O | 추가 구성 상품 유무 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
|  | bndlDlvSeq | Integer | O | 묶음배송일련번호 |
|  | bndlDlvYN | Enum | O | 묶음 배송 유무 → Y : 묶음 배송 → N : 개별 배송 |
|  | custGrdNm | Enum | O | 고객등급 → 우수고객 : 우수고객 → 일반고객 : 일반고객 |
|  | dlvCst | Integer | O | 배송비 |
|  | dlvCstType | Enum | O | 배송비 착불 여부 → 01 : 선불 → 02 : 착불 → 03 : 무료 |
|  | dlvNo | String | O | 배송번호 |
|  | giftCd |  | O | api 사용유저는 해당사항 없음 |
|  | memID | String | O | 회원ID |
|  | memNo | Integer | O | 회원번호 |
|  | ordAmt | Integer | O | 주문총액 판매단가*수량(주문 -취소 -반품)+옵션가 |
|  | ordBaseAddr | String | O | 주문자 기본주소 |
|  | ordDlvReqCont | String | O | 배송시 요청사항 |
|  | ordDt | String | O | 주문일시 |
|  | ordDtlsAddr | String | O | 구매자 상세주소 |
|  | ordMailNo | String | O | 구매자 우편번호 |
|  | ordNm | String | O | 구매자 이름 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordOptWonStl | Integer | O | 주문상품옵션결제금액 |
|  | ordPayAmt | Integer | O | 결제금액 주문금액 + 배송비 - 판매자 할인금액 - mo쿠폰 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrtblTel | String | O | 구매자 휴대폰번호 |
|  | ordQty | Integer | O | 수량 |
|  | ordStlEndDt | String | O | 결제완료일시 |
|  | ordTlphnNo | String | O | 주문자전화번호 |
|  | plcodrCnfDt | String | O | 발주확인일시 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | prdStckNo | Integer | O | 주문상품옵션코드 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | selPrc | Integer | O | 판매가 객단가 |
|  | sellerDscPrc | Integer | O | 판매자 할인금액 |
|  | sellerPrdCd | String | O | 판매자상품번호 |
|  | slctPrdOptNm | String | O | 주문상품옵션명 |
|  | tmallDscPrc | Integer | O | 11번가 할인금액 |
|  | gblDlvYn | String | O | 전세계배송여부 |
|  | typeBilNo | String | O | 건물관리번호 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | String | O | 판매자 재고번호 2016/03/25(금)부터 신규제공 |

### [ST-02-25] 입고완료 처리
- **전체순번**: `068` / **경로**: `공통 API > 주문 > 예약판매 > 입고완료 처리`
- **호출**: `GET` `https://api.11st.co.kr/rest/ordservices/saleconfirm/[ordNo]/[ordPrdSeq]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=114&apiSeq=1773`

#### Seller - 주문 - 입고완료처리

예약판매 내역에서 읽어온 주문을 입고완료처리 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/ordservices/saleconfirm/[ordNo]/[ordPrdSeq]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 입고완료처리가 되었습니다.</result_text>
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
|  | result_code | Enum | O | → 0 : 성공 → -1 : 이미 입고완료 처리 되었거나 , 입고완료 처리할 건이 없습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O |  |

---
## [조회] (categoryNo=115)

### [ST-02-26] 주문별 상태조회
- **전체순번**: `069` / **경로**: `공통 API > 주문 > 조회 > 주문별 상태조회`
- **호출**: `GET` `https://api.11st.co.kr/rest/claimservice/orderlistalladdr/[ordNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=115`

#### Seller - 주문 - 주문번호별 배송정보 조회

주문번호별 배송정보 리스트를 불러 옵니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/claimservice/orderlistalladdr/[ordNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 여러개일 경우 쉼표로 구분(공백 있음 안됨) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 주문목록을 알 수 없습니다. → -28003 : 주문번호의 갯수는 최대 100개 까지만 가능 합니다. → -28005 : 올바른 판매자가 아닙니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <dlvNo>12345</dlvNo>
    <ordCnQty>0</ordCnQty>
    <ordNo>201001108318120</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrdStatNm>결제완료</ordPrdStatNm>
    <ordPrdStat>202</ordPrdStat>
    <ordQty>1</ordQty>
    <prdNm>셔링 브이넥 니트 티셔츠</prdNm>
    <prdNo>29370295</prdNo>
    <sellerID>crewmate</sellerID>
    <rcvrBaseAddr>충북 청주시 상당구 용암동</rcvrBaseAddr>
    <rcvrDtlsAddr>00번지 8809호</rcvrDtlsAddr>
    <rcvrMailNo>360100</rcvrMailNo>
    <rcvrMailNoSeq>011</rcvrMailNoSeq>
    <rcvrNm>홍길동</rcvrNm>
    <rcvrPrtblNo>[MASKED_PHONE]</rcvrPrtblNo>
    <rcvrTlphn>070-9999-9999</rcvrTlphn>
    <dlvMthdCd>01</dlvMthdCd>
    <dlvEtprsCd>00007</dlvEtprsCd>
    <invcNo>1234567890</invcNo>
    <sndEndDt>2015-01-12 16:36:14</sndEndDt>
    <typeBilNo/>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | dlvNo | String | O | 배송번호 |
|  | ordCnQty | Integer | O | 취소수량 취소요청 수량도 포함 |
|  | ordNo | Integer | O | 11번가 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrdStatNm | String | O | 주문상태 배송중, 배송준비중, 반품신청, 취소신청... |
|  | ordPrdStat | Enum | O | 주문상태코드 → 101 : 주문완료 → 102 : 입금대기 → 103 : 예약대기 → 200 : 배송지입력대기 → 201 : 예약결제완료 → 202 : 결제완료 → 301 : 발주확인 → 401 : 발송완료 → 501 : 배송완료 → 601 : 클레임진행중 → 701 : 취소처리중 → 801 : 재승인대기중 → 901 : 수취확인 → A01 : 반품완료 → B01 : 주문취소 → C01 : 수취확인후주문취소 |
|  | ordQty | Integer | O | 수량 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 11번가상품번호 |
|  | sellerID | String | O | 판매자아이디 |
|  | rcvrBaseAddr | String | O | 배송기본주소 |
|  | rcvrDtlsAddr | String | O | 배송상세주소 |
|  | rcvrMailNo | String | O | 배송지우편번호 |
|  | rcvrMailNoSeq | String | O | 배송지우편번호순번 |
|  | rcvrNm | String | O | 수령자명 |
|  | rcvrPrtblNo | String | O | 수령자핸드폰번호 |
|  | rcvrTlphn | String | O | 수령자전화번호 |
|  | dlvMthdCd | Enum | O | 배송방식 2015/03/20(금)부터 신규제공 → 01 : 택배 → 05 : 직접전달(화물배달) → 06 : 퀵서비스 → 99 : 배송없음 |
|  | dlvEtprsCd | Enum | O | 택배사 코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
|  | invcNo | String | O | 송장번호 2015/03/20(금)부터 신규제공 |
|  | sndEndDt | String | O | 발송처리일 2015/03/20(금)부터 신규제공 |
|  | typeBilNo | String | O | 건물관리번호 |

### [ST-02-27] 주문번호별 배송정보 조회
- **전체순번**: `070` / **경로**: `공통 API > 주문 > 조회 > 주문번호별 배송정보 조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/claimservice/orderlistall/[ordNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=115&apiSeq=1774`

#### Seller - 주문 - 주문번호별 주문상태 조회

주문번호별 주문상태 리스트를 불러 옵니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/claimservice/orderlistall/[ordNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문버호 여러개일 경우 쉼표로 구분(공백 있음 안됨) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 주문목록을 알 수 없습니다. → -28003 : 주문번호의 갯수는 최대 100개 까지만 가능 합니다. → -28005 : 올바른 판매자가 아닙니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:orders>
  <ns2:order>
    <dlvNo>75347773</dlvNo>
    <ordCnQty>0</ordCnQty>
    <ordNo>201107059748920</ordNo>
    <ordPrdSeq>1</ordPrdSeq>
    <ordPrdStatNm>결제완료</ordPrdStatNm>
    <ordPrdStat>202</ordPrdStat>
    <ordQty>1</ordQty>
    <prdNm>모바일_배송비테스트_수량차등</prdNm>
    <prdNo>93261420</prdNo>
    <sellerID>crewmate</sellerID>
    <referSeq>455221113</referSeq>
    <sellerStockCd>34323255</sellerStockCd>
  </ns2:order>
</ns2:orders>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:order |  | O | ns2:order |
|  | dlvNo | String | O | 배송번호 |
|  | ordCnQty | Integer | O | 취소수량 취소요청 수량도 포함 |
|  | ordNo | Integer | O | 주문번호 |
|  | ordPrdSeq | Integer | O | 주문순번 |
|  | ordPrdStatNm | String | O | 주문상태 배송중, 배송준비중, 반품신청, 취소신청... |
|  | ordPrdStat | String | O | 주문상태코드 |
|  | ordQty | Integer | O | 최초주문수량 |
|  | prdNm | String | O | 상품명 |
|  | prdNo | Integer | O | 상품번호 |
|  | sellerID | String | O | 판매자아이디 |
|  | referSeq | Integer | O | 원클릭체크아웃 주문코드 |
|  | sellerStockCd | Integer | O | 판매자 재고번호 |
