# 11번가 공통 API — 04. 셀러기획전

- 문서번호 범위: **`ST-04-01` ~ `ST-04-08`** (총 8개, 11번가 공식 메뉴·탭 순서 기준)
- 원본: `_ALL_MERGED.md` (물류 API `categoryNo=63~68` 제외, 보일러플레이트 제거)

## 목차

| 문서번호 | 전체순번 | 소분류 | API명 | Method | Endpoint URL | 원본 cat / seq |
|---|---|---|---|---|---|---|
| `ST-04-01` | 093 | 기획전조회관리 | 셀러기획전목록조회 | `POST` | `http://api.11st.co.kr/rest/exhibitionservice/exhibition` | `54 (기본탭)` |
| `ST-04-02` | 094 | 기획전조회관리 | 셀러기획전등록 | `POST` | `http://api.11st.co.kr/rest/exhibitionservice/target` | `54 / 1505` |
| `ST-04-03` | 095 | 기획전조회관리 | 셀러기획전수정 | `PUT` | `http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]` | `54 / 1778` |
| `ST-04-04` | 096 | 기획전조회관리 | 셀러기획전취소 | `DELETE` | `http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]` | `54 / 1780` |
| `ST-04-05` | 097 | 기획전조회관리 | 셀러기획전그룹조회 | `GET` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]` | `54 / 1781` |
| `ST-04-06` | 098 | 기획전조회관리 | 셀러기획전그룹등록 | `POST` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]` | `54 / 1782` |
| `ST-04-07` | 099 | 기획전조회관리 | 셀러기획전그룹수정 | `PUT` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]` | `54 / 1783` |
| `ST-04-08` | 100 | 기획전조회관리 | 셀러기획전그룹삭제 | `DELETE` | `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]` | `54 / 1784` |

---
## [기획전조회관리] (categoryNo=54)

### [ST-04-01] 셀러기획전목록조회
- **전체순번**: `093` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전목록조회`
- **호출**: `POST` `http://api.11st.co.kr/rest/exhibitionservice/exhibition`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54`

#### Seller - 셀러기획전 - 셀러기획전 조회

사용자가 등록한 셀러기획전을 조회합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/exhibition

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ExhibitionSearchInfo |  | O | ExhibitionSearchInfo |  |
|  | plnDispNm | String | X | 기획전명 |
|  | plnDispNo | String | X | 기획전번호 |
|  | startDate | String | X | 기획전 시작일 |
|  | endDate | String | X | 기획전 종료일 |
|  | planDisplayProcessStatusCode | Enum | X | 기획전 진행상태 → 201 : 준비중 → 204 : 진행중 → 205 : 강제전시종료 → 206 : 정상종료 → 207 : 전시취소 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:sellerExhibitions |  | O | ns2:sellerExhibitions |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:sellerExhibitions>
  <ns2:sellerExhibition>
    <plnDispNo>123456</plnDispNo>
    <plnDispNm>테스트기획전명</plnDispNm>
    <createDt>2014/07/01</createDt>
    <planDisplayProcessStatusCode>206</planDisplayProcessStatusCode>
    <regPrdQty>3</regPrdQty>
    <plnDispBgnDt>2014/07/01</plnDispBgnDt>
    <plnDispEndDt>2014/08/01</plnDispEndDt>
    <planDisplayUrl>http://www.11st.co.kr/browsing/...</planDisplayUrl>
  </ns2:sellerExhibition>
</ns2:sellerExhibitions>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:sellerExhibitions |  | O | ns2:sellerExhibitions |  |
|  | ns2:sellerExhibition |  | O | ns2:sellerExhibition |
|  | plnDispNo | String | O | 기획전번호 |
|  | plnDispNm | String | O | 기획전명 |
|  | createDt | String | O | 기획전 등록일 |
|  | planDisplayProcessStatusCode | String | O | 기획전 진행상태 |
|  | regPrdQty | String | O | 등록상품수 |
|  | plnDispBgnDt | String | O | 기획전 시작일 |
|  | plnDispEndDt | String | O | 기획전 종료일 |
|  | planDisplayUrl | String | O | 기획전 URL |

### [ST-04-02] 셀러기획전등록
- **전체순번**: `094` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전등록`
- **호출**: `POST` `http://api.11st.co.kr/rest/exhibitionservice/target`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1505`

#### Seller - 셀러기획전 - 셀러기획전 등록

셀러기획전에 노출될 정보를 입력하고 템플릿을 통해 페이지를 구성할 수 있습니다. 기획전 내 전시할 대상(상품)을 추가합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/target

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ExhibitionInfo |  | O | ExhibitionInfo |  |
|  | plnDispNm | String | O | 기획전명 기획전명은 최대 100byte까지 입력 가능합니다. |
|  | plnDispTagNm | String | X | 기획전 태그 총 5개까지 입력 가능하며 태그란의 텍스트가 한글기준 15자를 초과할 경우, 더 이상 입력 불가하며 각각의 태그는 콤마(,)로 구분합니다. |
|  | plnDispBgnDt | String | O | 기획전 시작일 |
|  | plnDispEndDt | String | O | 기획전 종료일 |
|  | plnNewBnrImg | String | O | 신규기본배너이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다.(720 X 360px) |
|  | plnDispTitlTypCd | Enum | O | 기획전 타이틀 타입코드 → 2 : 이미지직접등록 → 3 : HTML사용 |
|  | plnDispTitlData | String | O | 기획전 타이틀 데이터 이미지직접등록 : 이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다. HTML사용 : <![CDATA[ ]]> 로 묶어 주세요. |
|  | plnMBnrImg | String | O | 모바일배너이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다.(300 X 140px) |
|  | plnDispMYn | Enum | O | 모바일 이미지 사용여부 → Y : 사용 → N : 사용안함 |
|  | plnDispMHtml | String | O | 모바일 셀러기획전 HTM <![CDATA[ ]]> 로 묶어 주세요. |
|  | ctgrInsertList | String | O | 노출 카테고리 지정 카테고리번호(복수개일경우 ,로 구분) ex) 123456,123123 |
|  | mallTypeCd | String | X | 전문관코드 노출전문관 지정안할경우 빈값 |
|  | dispCtgrNo | String | X | 전문관카테고리번호 노출전문관 지정안할경우 빈값 |
|  | benefitInfo | Enum | O | 혜택 복수개일경우 ,로 구분 ex) 01,02 → 01 : 상품제안 → 02 : 쿠폰 → 03 : 세일/특가전/무이자행사 → 04 : 사은품 → 05 : 무료배송 → 06 : 마감임박 |
|  | repPrdNo | String | O | 대표상품번호 |
|  | socialUseYn | Enum | O | 소셜댓글 사용여부 → Y : 사용 → N : 사용안함 |
|  | dispPosCd | Enum | O | 소셜댓글 노출위치 소셜댓글 사용여부 N일경우 빈값 → 01 : 최하단 → 02 : 타이틀과 주제 사이 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <plnDispNo>기획전 번호</plnDispNo>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -530 : 기획전 시작일로부터 최대 90일까지 설정하실 수 있습니다. → -540 : 기획전 고정배너사이즈인 720x360px 이미지만 등록 가능합니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | plnDispNo | String | O | 기획전 번호 |

### [ST-04-03] 셀러기획전수정
- **전체순번**: `095` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전수정`
- **호출**: `PUT` `http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1778`

#### Seller - 셀러기획전 - 셀러기획전 수정

셀러기획전에 노출될 정보를 수정할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ExhibitionInfo |  | O | ExhibitionInfo |  |
|  | plnDispNm | String | O | 기획전명 기획전명은 최대 100byte까지 입력 가능합니다. |
|  | plnDispTagNm | String | X | 기획전 태그 총 5개까지 입력 가능하며 태그란의 텍스트가 한글기준 15자를 초과할 경우, 더 이상 입력 불가하며 각각의 태그는 콤마(,)로 구분합니다. |
|  | plnDispBgnDt | String | O | 기획전 시작일 |
|  | plnDispEndDt | String | O | 기획전 종료일 |
|  | plnNewBnrImg | String | O | 신규기본배너이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다.(720 X 360px) |
|  | plnDispTitlTypCd | Enum | O | 기획전 타이틀 타입코드 → 2 : 이미지직접등록 → 3 : HTML사용 |
|  | plnDispTitlData | String | O | 기획전 타이틀 데이터 이미지직접등록 : 이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다. HTML사용 : <![CDATA[ ]]> 로 묶어 주세요. |
|  | plnMBnrImg | String | O | 모바일배너이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다.(300 X 140px) |
|  | plnDispMYn | Enum | O | 모바일 이미지 사용여부 → Y : 사용 → N : 사용안함 |
|  | plnDispMHtml | String | O | 모바일 셀러기획전 HTM <![CDATA[ ]]> 로 묶어 주세요. |
|  | ctgrInsertList | String | O | 노출 카테고리 지정 카테고리번호(복수개일경우 ,로 구분) ex) 123456,123123 |
|  | mallTypeCd | String | X | 전문관코드 노출전문관 지정안할경우 빈값 |
|  | dispCtgrNo | String | X | 전문관카테고리번호 노출전문관 지정안할경우 빈값 |
|  | benefitInfo | Enum | O | 혜택 복수개일경우 ,로 구분 ex) 01,02 → 01 : 상품제안 → 02 : 쿠폰 → 03 : 세일/특가전/무이자행사 → 04 : 사은품 → 05 : 무료배송 → 06 : 마감임박 |
|  | repPrdNo | String | O | 대표상품번호 |
|  | socialUseYn | Enum | O | 소셜댓글 사용여부 → Y : 사용 → N : 사용안함 |
|  | dispPosCd | Enum | O | 소셜댓글 노출위치 소셜댓글 사용여부 N일경우 빈값 → 01 : 최하단 → 02 : 타이틀과 주제 사이 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <plnDispNo>기획전 번호</plnDispNo>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -530 : 기획전 시작일로부터 최대 90일까지 설정하실 수 있습니다. → -540 : 기획전 고정배너사이즈인 720x360px 이미지만 등록 가능합니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | plnDispNo | String | O | 기획전 번호 |

### [ST-04-04] 셀러기획전취소
- **전체순번**: `096` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전취소`
- **호출**: `DELETE` `http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1780`

#### Seller - 셀러기획전 - 셀러기획전 취소

11번가에 노출되고 있는 셀러기획전을 비노출 처리 합니다. 한번 전시취소 처리한 셀러기획전은 다시 복구되지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| DELETE | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <targetNo>123456</targetNo>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | targetNo | String | O | 전시대상 번호 |

### [ST-04-05] 셀러기획전그룹조회
- **전체순번**: `097` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전그룹조회`
- **호출**: `GET` `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1781`

#### Seller - 셀러기획전 - 그룹 조회

기획전에 등록된 그룹 목록을 조회합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:exhibitionGroups>
  <ns2:exhibitionGroup>
    <plnThemeNo/>
    <plnThemeNm/>
    <plnThemeRnk/>
    <themeTitlTypCd/>
    <themeTitlData/>
    <moreBtnYn/>
    <moreLinkValue/>
    <dispTmpltCnt/>
    <dispTemplateNo/>
    <themePrdInsertList/>
    <prdSortCd/>
  </ns2:exhibitionGroup>
</ns2:exhibitionGroups>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:exhibitionGroups |  | O | ns2:exhibitionGroups |  |
|  | ns2:exhibitionGroup |  | O | ns2:exhibitionGroup |
|  | plnThemeNo | String | O | 그룹번호 |
|  | plnThemeNm | String | O | 그룹명 |
|  | plnThemeRnk | String | O | 그룹 전시 우선순위 |
|  | themeTitlTypCd | Enum | O | 그룹 타이틀 타입코드 → 01 : 제공 템플릿 사용 → 02 : 이미지 직접등록 → 03 : HTML 사용 |
|  | themeTitlData | String | O | 그룹 타이틀 데이터 제공 템플릿 : 템플릿(a,b,c,d,e) + 색상(1~14) 조합 ex)b12 : b템플릿+12번색상 이미지직접등록 : 이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다. HTML사용 : <![CDATA[ ]]> 로 묶어 주세요. |
|  | moreBtnYn | Enum | O | 더보기버튼 사용여부 → Y : 사용 → N : 사용안함 |
|  | moreLinkValue | String | O | 더보기버튼 링크 더보기버튼 사용여부 N일경우 빈값 |
|  | dispTmpltCnt | String | O | 상품전시 SET 1~10 ex)5단 2SET지정시 상품 20개 전시 |
|  | dispTemplateNo | Enum | O | 상품전시템플릿 → 101 : 5단 → 104 : 3단 정사각형 → 105 : 4단 테두리 → 106 : 2단 상품명 템플릿 → 109 : 6단 템플릿 → 112 : 4단 직사각형 → 113 : 5단 직사각형 → 114 : 4단 정사각형 → 115 : 복합템플릿 |
|  | themePrdInsertList | String | O | 상품선정 (상품번호1\|우선순위99),(상품번호2\|우선순위100),... |
|  | prdSortCd | Enum | O | 상품정렬 순서지정 → 1 : 인기도순 → 3 : 평가 높은순 → 4 : 최신 등록순 → 5 : 후기 많은순 → 6 : 누적 판매순 → 8 : 선정한 우선순위대로 정렬 |

### [ST-04-06] 셀러기획전그룹등록
- **전체순번**: `098` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전그룹등록`
- **호출**: `POST` `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1782`

#### Seller - 셀러기획전 - 그룹 등록

셀러기획전에 노출될 그룹정보를 입력하고 템플릿을 통해 페이지를 구성할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ExhibitionGroup |  | O | ExhibitionGroup |  |
|  | plnThemeNm | String | O | 그룹명 |
|  | plnThemeRnk | String | O | 그룹 전시 우선순위 |
|  | themeTitlTypCd | Enum | O | 그룹 타이틀 타입코드 → 01 : 제공 템플릿 사용 → 02 : 이미지 직접등록 → 03 : HTML 사용 |
|  | themeTitlData | String | O | 그룹 타이틀 데이터 제공 템플릿 : 템플릿(a,b,c,d,e) + 색상(1~14) 조합 ex)b12 : b템플릿+12번색상 이미지직접등록 : 이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다. HTML사용 : <![CDATA[ ]]> 로 묶어 주세요. |
|  | moreBtnYn | Enum | O | 더보기버튼 사용여부 → Y : 사용 → N : 사용안함 |
|  | moreLinkValue | String | O | 더보기버튼 링크 더보기버튼 사용여부 N일경우 빈값 |
|  | dispTmpltCnt | String | O | 상품전시 SET 1~10 ex)5단 2SET지정시 상품 20개 전시 |
|  | dispTemplateNo | Enum | O | 상품전시템플릿 → 101 : 5단 → 104 : 3단 정사각형 → 105 : 4단 테두리 → 106 : 2단 상품명 템플릿 → 109 : 6단 템플릿 → 112 : 4단 직사각형 → 113 : 5단 직사각형 → 114 : 4단 정사각형 → 115 : 복합템플릿 |
|  | themePrdInsertList | String | O | 상품선정 (상품번호1\|우선순위99),(상품번호2\|우선순위100),... |
|  | prdSortCd | Enum | O | 상품정렬 순서지정 → 1 : 인기도순 → 3 : 평가 높은순 → 4 : 최신 등록순 → 5 : 후기 많은순 → 6 : 누적 판매순 → 7 : 선정한 우선순위대로 정렬 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <plnThemeNm>그룹 번호</plnThemeNm>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | plnThemeNm | String | O | 그룹 번호 |

### [ST-04-07] 셀러기획전그룹수정
- **전체순번**: `099` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전그룹수정`
- **호출**: `PUT` `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1783`

#### Seller - 셀러기획전 - 그룹 수정

셀러기획전에 등록 된 그룹 정보를 수정할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |
| 그룹번호 | String | O | 그룹번호 |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ExhibitionGroup |  | O | ExhibitionGroup |  |
|  | plnThemeNm | String | O | 그룹명 |
|  | plnThemeRnk | String | O | 그룹 전시 우선순위 |
|  | themeTitlTypCd | Enum | O | 그룹 타이틀 타입코드 → 01 : 제공 템플릿 사용 → 02 : 이미지 직접등록 → 03 : HTML 사용 |
|  | themeTitlData | String | O | 그룹 타이틀 데이터 제공 템플릿 : 템플릿(a,b,c,d,e) + 색상(1~14) 조합 ex)b12 : b템플릿+12번색상 이미지직접등록 : 이미지 URL 반드시 웹상에서 접근 가능한 URL이여야 합니다. HTML사용 : <![CDATA[ ]]> 로 묶어 주세요. |
|  | moreBtnYn | Enum | O | 더보기버튼 사용여부 → Y : 사용 → N : 사용안함 |
|  | moreLinkValue | String | O | 더보기버튼 링크 더보기버튼 사용여부 N일경우 빈값 |
|  | dispTmpltCnt | String | O | 상품전시 SET 1~10 ex)5단 2SET지정시 상품 20개 전시 |
|  | dispTemplateNo | Enum | O | 상품전시템플릿 → 101 : 5단 → 104 : 3단 정사각형 → 105 : 4단 테두리 → 106 : 2단 상품명 템플릿 → 109 : 6단 템플릿 → 112 : 4단 직사각형 → 113 : 5단 직사각형 → 114 : 4단 정사각형 → 115 : 복합템플릿 |
|  | themePrdInsertList | String | O | 상품선정 (상품번호1\|우선순위99),(상품번호2\|우선순위100),... |
|  | prdSortCd | Enum | O | 상품정렬 순서지정 → 1 : 인기도순 → 3 : 평가 높은순 → 4 : 최신 등록순 → 5 : 후기 많은순 → 6 : 누적 판매순 → 7 : 선정한 우선순위대로 정렬 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

### [ST-04-08] 셀러기획전그룹삭제
- **전체순번**: `100` / **경로**: `공통 API > 셀러기획전 > 기획전조회관리 > 셀러기획전그룹삭제`
- **호출**: `DELETE` `http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1784`

#### Seller - 셀러기획전 - 그룹 삭제

기획전에 등록되어있는 그룹을 삭제합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| DELETE | Path Parameter |  | XML |

#### URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |
| 그룹번호 | String | O | 그룹번호 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
</ClientMessage>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
