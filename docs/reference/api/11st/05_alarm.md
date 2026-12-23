# 11번가 공통 API — 05. 알리미

- 문서번호 범위: **`ST-05-01` ~ `ST-05-06`** (총 6개, 11번가 공식 메뉴·탭 순서 기준)
- 원본: `_ALL_MERGED.md` (물류 API `categoryNo=63~68` 제외, 보일러플레이트 제거)

## 목차

| 문서번호 | 전체순번 | 소분류 | API명 | Method | Endpoint URL | 원본 cat / seq |
|---|---|---|---|---|---|---|
| `ST-05-01` | 101 | 알림조회관리 | 긴급알리미조회_기간별 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]` | `58 (기본탭)` |
| `ST-05-02` | 102 | 알림조회관리 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | `GET` | `http://api.11st.co.kr/rest/alimi/alimianswer/[emerNtceSeq]/[confimYn]/[answerCtnt]` | `58 / 1869` |
| `ST-05-03` | 103 | 알림조회관리 | 긴급알리미조회_구분코드별 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]` | `58 / 1870` |
| `ST-05-04` | 104 | 알림조회관리 | 긴급알리미조회_구분코드_주문번호별 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]` | `58 / 1871` |
| `ST-05-05` | 105 | 알림조회관리 | 긴급알리미 게시물분류코드목록 조회 | `GET` | `https://api.11st.co.kr/rest/alimi/getalimiclflist` | `58 / 6738` |
| `ST-05-06` | 106 | 알림조회관리 | 긴급알리미확인답변처리_PUT | `PUT` | `http://api.11st.co.kr/rest/alimi/alimianswer` | `58 / 6982` |

---
## [알림조회관리] (categoryNo=58)

### [ST-05-01] 긴급알리미조회_기간별
- **전체순번**: `101` / **경로**: `공통 API > 알리미 > 알림조회관리 > 긴급알리미조회_기간별`
- **호출**: `GET` `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58`

#### Seller - 긴급알리미 - 긴급알리미 조회

긴급알리미 조회API서비스입니다.
 아래 조건에 해당하는 긴급알리미 내역을 조회 할 수 있습니다.

- 기간:최대30일

- 처리상태:전체,미확인,답변대기,답변완료,재답변요청,재답변완료,처리완료

 출력 결과 필드 중 emerNtceCd, emerNtceDtlCd 항목이 emerNtceClfNo1, emerNtceClfNo2, emerNtceClfNo3 (emerNtceClfNm1, emerNtceClfNm2, emerNtceClfNm3) 으로 변경 되었습니다. emerNtceCd, emerNtceDtlCd 항목을 사용하고 있다면 변경하시기 바랍니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| emerNtceCrntCd | Enum | X | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
| orderNo | String | X | 주문번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -10001 : 조회시작일을 알 수 없습니다. 설명 - startTime 데이타가 없을경우입니다. → -10002 : 조회종료일을 알 수 없습니다. 설명 - endTime 데이타가 없을경우입니다. → -10003 : 처리상태값이 올바르지 않습니다. 설명 - 처리상태값이 01,02,03,04,05,06이 아닐경우입니다. → -10004 : 조회기간은 최대 30일단위로 가능합니다. 설명 - 조회기간이 30일을 초과했을경우 입니다.. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:alimi>
  <ns2:alimListInfo>
    <emerNtceSeq>5590778</emerNtceSeq>
    <emerCtntSeq>1</emerCtntSeq>
    <emerTypeCd>01</emerTypeCd>
    <emerNtceCd>04</emerNtceCd>
    <emerNtceDtlCd/>
    <emerNtceSubject>알리미 테스트</emerNtceSubject>
    <createDt>20140929</createDt>
    <createTm>12:30:30</createTm>
    <emerReplyDt>20141013</emerReplyDt>
    <emerNtceCrntCd>06</emerNtceCrntCd>
    <prdNm/>
    <ordNo/>
    <ordPrdSeq/>
    <memId/>
    <memNm/>
    <deptNm>프로모션</deptNm>
    <empNm>STAGE_ADMIN1</empNm>
    <emerCtnt>배송문의</emerCtnt>
    <emerNtceClfNo1>10</emerNtceClfNo1>
    <emerNtceClfNm1>긴급알림</emerNtceClfNm1>
    <emerNtceClfNo2>21</emerNtceClfNo2>
    <emerNtceClfNm2>구매</emerNtceClfNm2>
    <emerNtceClfNo3>36</emerNtceClfNo3>
    <emerNtceClfNm3>기타</emerNtceClfNm3>
    <emerReplyList>
      <emerReplyCtnt>답변1</emerReplyCtnt>
    </emerReplyList>
  </ns2:alimListInfo>
</ns2:alimi>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:alimListInfo |  | O | ns2:alimListInfo |
|  | emerNtceSeq | Integer | O | 게시물일련번호 |
|  | emerCtntSeq | Integer | O | 문의알림번호 문의에 대한 순번만 제공됩니다.(답변은 제공되지 않음) |
|  | emerTypeCd | Enum | O | 알리미 유형 구버전, emerNtceClfNo1 으로 대체 → 01 : 답변요청 → 02 : 공지 |
|  | emerNtceCd | Enum | O | 게시물대분류 → 01 : 판매 → 02 : 안전거래 → 03 : 기획전공지 → 04 : 프로모션 연장 → 05 : 송장번호오류 → 06 : 상품모니터링타입 |
|  | emerNtceDtlCd | Enum | O | 게시물소분류 → 01 : 배송 → 02 : 반품 → 03 : 교환/취소 → 04 : 환불 → 05 : 기타 |
|  | emerNtceSubject | String | O | 제목 |
|  | createDt | String | O | 알림일시(등록일) |
|  | createTm | String | O | 알림시간(등록일) |
|  | emerReplyDt | String | O | 회신기한 |
|  | emerNtceCrntCd | Enum | O | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
|  | prdNm | String | O | 상품명 |
|  | ordNo | Integer | O | 주문번호 |
|  | ordPrdSeq | Integer | X | 주문상품순번 |
|  | memId | String | O | 구매자ID |
|  | memNm | String | O | 구매자명 |
|  | deptNm | String | O | 작성자부서명 |
|  | empNm | String | O | 작성자명 |
|  | emerCtnt | String | O | 알림내용 |
|  | emerNtceClfNo1 | Enum | O | 게시물분류번호 1단계 → 10 : 긴급문의 → 11 : 긴급알림 |
|  | emerNtceClfNm1 | String | O | 게시물분류명 1단계 |
|  | emerNtceClfNo2 | Integer | O | 게시물분류번호 2단계 |
|  | emerNtceClfNm2 | String | O | 게시물분류명 2단계 |
|  | emerNtceClfNo3 | Integer | O | 게시물분류번호 3단계 |
|  | emerNtceClfNm3 | String | O | 게시물분류명 3단계 |
|  | emerReplyList |  | O | 답변내용리스트 |
|  | emerReplyCtnt | String | O | 답변내용 |

### [ST-05-02] 긴급알리미확인답변처리_내용순번별 (Deprecated)
- **전체순번**: `102` / **경로**: `공통 API > 알리미 > 알림조회관리 > 긴급알리미확인답변처리_내용순번별 (Deprecated)`
- **호출**: `GET` `http://api.11st.co.kr/rest/alimi/alimianswer/[emerNtceSeq]/[confimYn]/[answerCtnt]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=1869`

#### Seller - 긴급알리미 - 긴급알리미 확인/답변처리

긴급알리미 내용 확인 및 답변처리 API입니다. (해당 API는 2024/02/14 부로 사용이 중지되었습니다.)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter, Query Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/alimi/alimianswer/[emerNtceSeq]/[confimYn]/[answerCtnt]

#### 연관 Parameter 설명 (Parameter Relation)

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 이름 / (Name) | 설명 / (Description) |
| --- | --- | --- |

,

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| emerNtceSeq | String | O | 게시물일련번호 |
| confimYn | String | O | 확인처리 |
| answerCtnt | String | X | 답변처리 답변내용(답변처리건일경우 필수처리) *한글은 url인코딩을 해주세요. (특히 공백은 %20 으로 인코딩) * 답변 내용중에 / 나 ; 가 포함될 경우 문제가 발생 할 수 있으므로 replace 처리가 필요합니다. |

#### Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -10000 : 게시물일련번호에 대한 알리미내역이 존재하지 않습니다. → -10001 : 게시물일련번호를 알 수 없습니다. → -10002 : 확인처리여부를 알 수 없습니다. → -10003 : 확인처리값은 &#39;Y&#39; 또는 &#39;N&#39;으로 입력하셔야 합니다. → -10004 : 답변내용이 입력되어있지 않습니다. → -10005 : 이미 처리된 알리미입니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<alimiResult>
  <emerNtceSeq>11ST</emerNtceSeq>
  <ordNo/>
  <result_code>100</result_code>
  <result_text>확인처리 되었습니다.</result_text>
</alimiResult>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → 100 : 공지건에 대한 확인처리성공 → 200 : 답변건에 대한 답변처리성공 |
|  | result_text | String | O | 결과내용 |

### [ST-05-03] 긴급알리미조회_구분코드별
- **전체순번**: `103` / **경로**: `공통 API > 알리미 > 알림조회관리 > 긴급알리미조회_구분코드별`
- **호출**: `GET` `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=1870`

#### Seller - 긴급알리미 - 긴급알리미조회_구분코드별

긴급알리미 조회API서비스입니다.
 아래 조건에 해당하는 긴급알리미 내역을 조회 할 수 있습니다.
 -기간:최대30일
 -처리상태:전체,미확인,답변대기,답변완료,재답변요청,재답변완료,처리완료

 출력 결과 필드 중 emerNtceCd, emerNtceDtlCd 항목이 emerNtceClfNo1, emerNtceClfNo2, emerNtceClfNo3 (emerNtceClfNm1, emerNtceClfNm2, emerNtceClfNm3) 으로 변경 되었습니다. emerNtceCd, emerNtceDtlCd 항목을 사용하고 있다면 변경하시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| emerNtceCrntCd | Enum | X | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
| orderNo | String | X | 주문번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -10001 : 조회시작일을 알 수 없습니다. 설명 - startTime 데이타가 없을경우입니다. → -10002 : 조회종료일을 알 수 없습니다. 설명 - endTime 데이타가 없을경우입니다. → -10003 : 처리상태값이 올바르지 않습니다. 설명 - 처리상태값이 01,02,03,04,05,06이 아닐경우입니다. → -10004 : 조회기간은 최대 30일단위로 가능합니다. 설명 - 조회기간이 30일을 초과했을경우 입니다.. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:alimi>
  <ns2:alimListInfo>
    <emerNtceSeq>5590778</emerNtceSeq>
    <emerCtntSeq>1</emerCtntSeq>
    <emerTypeCd>01</emerTypeCd>
    <emerNtceCd>04</emerNtceCd>
    <emerNtceDtlCd/>
    <emerNtceSubject>알리미 테스트</emerNtceSubject>
    <createDt>20140929</createDt>
    <createTm>12:30:30</createTm>
    <emerReplyDt>20141013</emerReplyDt>
    <emerNtceCrntCd>06</emerNtceCrntCd>
    <prdNm/>
    <ordNo/>
    <ordPrdSeq/>
    <memId/>
    <memNm/>
    <deptNm>프로모션</deptNm>
    <empNm>STAGE_ADMIN1</empNm>
    <emerCtnt>배송문의</emerCtnt>
    <emerNtceClfNo1>10</emerNtceClfNo1>
    <emerNtceClfNm1>긴급알림톡</emerNtceClfNm1>
    <emerNtceClfNo2>21</emerNtceClfNo2>
    <emerNtceClfNm2>구매</emerNtceClfNm2>
    <emerNtceClfNo3>36</emerNtceClfNo3>
    <emerNtceClfNm3>기타</emerNtceClfNm3>
    <emerReplyList>
      <emerReplyCtnt>답변1</emerReplyCtnt>
    </emerReplyList>
  </ns2:alimListInfo>
</ns2:alimi>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:alimListInfo |  | O | ns2:alimListInfo |
|  | emerNtceSeq | Integer | O | 게시물일련번호 |
|  | emerCtntSeq | Integer | O | 문의알림번호 문의에 대한 순번만 제공됩니다.(답변은 제공되지 않음) |
|  | emerTypeCd | Enum | O | 알리미 유형 → 01 : 답변요청 → 02 : 공지 |
|  | emerNtceCd | Enum | O | 게시물대분류 → 01 : 판매 → 02 : 안전거래 → 03 : 기획전공지 → 04 : 프로모션 연장 → 05 : 송장번호오류 → 06 : 상품모니터링타입 |
|  | emerNtceDtlCd | Enum | O | 게시물소분류 → 01 : 배송 → 02 : 반품 → 03 : 교환/취소 → 04 : 환불 → 05 : 기타 |
|  | emerNtceSubject | String | O | 제목 |
|  | createDt | String | O | 알림일시(등록일) |
|  | createTm | String | O | 알림시간(등록일) |
|  | emerReplyDt | String | O | 회신기한 |
|  | emerNtceCrntCd | Enum | O | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
|  | prdNm | String | O | 상품명 |
|  | ordNo | Integer | O | 주문번호 |
|  | ordPrdSeq | Integer | X | 주문상품순번 |
|  | memId | String | O | 구매자ID |
|  | memNm | String | O | 구매자명 |
|  | deptNm | String | O | 작성자부서명 |
|  | empNm | String | O | 작성자명 |
|  | emerCtnt | String | O | 알림내용 |
|  | emerNtceClfNo1 | Integer | O | 게시물분류번호 1단계 |
|  | emerNtceClfNm1 | String | O | 게시물분류명 1단계 |
|  | emerNtceClfNo2 | Integer | O | 게시물분류번호 2단계 |
|  | emerNtceClfNm2 | String | O | 게시물분류명 2단계 |
|  | emerNtceClfNo3 | Integer | O | 게시물분류번호 3단계 |
|  | emerNtceClfNm3 | String | O | 게시물분류명 3단계 |
|  | emerReplyList |  | O | 답변내용리스트 |
|  | emerReplyCtnt | String | O | 답변내용 |

### [ST-05-04] 긴급알리미조회_구분코드_주문번호별
- **전체순번**: `104` / **경로**: `공통 API > 알리미 > 알림조회관리 > 긴급알리미조회_구분코드_주문번호별`
- **호출**: `GET` `https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=1871`

#### Seller - 긴급알리미 - 긴급알리미조회_구분코드_주문번호별

긴급알리미 조회API서비스입니다.
 아래 조건에 해당하는 긴급알리미 내역을 조회 할 수 있습니다.
 -기간:최대30일
 -처리상태:전체,미확인,답변대기,답변완료,재답변요청,재답변완료,처리완료

 출력 결과 필드 중 emerNtceCd, emerNtceDtlCd 항목이 emerNtceClfNo1, emerNtceClfNo2, emerNtceClfNo3 (emerNtceClfNm1, emerNtceClfNm2, emerNtceClfNm3) 으로 변경 되었습니다. emerNtceCd, emerNtceDtlCd 항목을 사용하고 있다면 변경하시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

#### URL

https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]

#### Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| emerNtceCrntCd | Enum | X | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
| orderNo | String | X | 주문번호 |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -10001 : 조회시작일을 알 수 없습니다. 설명 - startTime 데이타가 없을경우입니다. → -10002 : 조회종료일을 알 수 없습니다. 설명 - endTime 데이타가 없을경우입니다. → -10003 : 처리상태값이 올바르지 않습니다. 설명 - 처리상태값이 01,02,03,04,05,06이 아닐경우입니다. → -10004 : 조회기간은 최대 30일단위로 가능합니다. 설명 - 조회기간이 30일을 초과했을경우 입니다.. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:alimi>
  <ns2:alimListInfo>
    <emerNtceSeq>5590778</emerNtceSeq>
    <emerCtntSeq>1</emerCtntSeq>
    <emerTypeCd>01</emerTypeCd>
    <emerNtceCd>04</emerNtceCd>
    <emerNtceDtlCd/>
    <emerNtceSubject>알리미 테스트</emerNtceSubject>
    <createDt>20140929</createDt>
    <createTm>12:30:30</createTm>
    <emerReplyDt>20141013</emerReplyDt>
    <emerNtceCrntCd>06</emerNtceCrntCd>
    <prdNm/>
    <ordNo/>
    <ordPrdSeq/>
    <memId/>
    <memNm/>
    <deptNm>프로모션</deptNm>
    <empNm>STAGE_ADMIN1</empNm>
    <emerCtnt>배송문의</emerCtnt>
    <emerNtceClfNo1>10</emerNtceClfNo1>
    <emerNtceClfNm1>긴급알림톡</emerNtceClfNm1>
    <emerNtceClfNo2>21</emerNtceClfNo2>
    <emerNtceClfNm2>구매</emerNtceClfNm2>
    <emerNtceClfNo3>36</emerNtceClfNo3>
    <emerNtceClfNm3>기타</emerNtceClfNm3>
    <emerReplyList>
      <emerReplyCtnt>답변1</emerReplyCtnt>
    </emerReplyList>
  </ns2:alimListInfo>
</ns2:alimi>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:alimListInfo |  | O | ns2:alimListInfo |
|  | emerNtceSeq | Integer | O | 게시물일련번호 |
|  | emerCtntSeq | Integer | O | 문의알림번호 문의에 대한 순번만 제공됩니다.(답변은 제공되지 않음) |
|  | emerTypeCd | Enum | O | 알리미 유형 → 01 : 답변요청 → 02 : 공지 |
|  | emerNtceCd | Enum | O | 게시물대분류 → 01 : 판매 → 02 : 안전거래 → 03 : 기획전공지 → 04 : 프로모션 연장 → 05 : 송장번호오류 → 06 : 상품모니터링타입 |
|  | emerNtceDtlCd | Enum | O | 게시물소분류 → 01 : 배송 → 02 : 반품 → 03 : 교환/취소 → 04 : 환불 → 05 : 기타 |
|  | emerNtceSubject | String | O | 제목 |
|  | createDt | String | O | 알림일시(등록일) |
|  | createTm | String | O | 알림시간(등록일) |
|  | emerReplyDt | String | O | 회신기한 |
|  | emerNtceCrntCd | Enum | O | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
|  | prdNm | String | O | 상품명 |
|  | ordNo | Integer | O | 주문번호 |
|  | ordPrdSeq | Integer | X | 주문상품순번 |
|  | memId | String | O | 구매자ID |
|  | memNm | String | O | 구매자명 |
|  | deptNm | String | O | 작성자부서명 |
|  | empNm | String | O | 작성자명 |
|  | emerCtnt | String | O | 알림내용 |
|  | emerNtceClfNo1 | Integer | O | 게시물분류번호 1단계 |
|  | emerNtceClfNm1 | String | O | 게시물분류명 1단계 |
|  | emerNtceClfNo2 | Integer | O | 게시물분류번호 2단계 |
|  | emerNtceClfNm2 | String | O | 게시물분류명 2단계 |
|  | emerNtceClfNo3 | Integer | O | 게시물분류번호 3단계 |
|  | emerNtceClfNm3 | String | O | 게시물분류명 3단계 |
|  | emerReplyList |  | O | 답변내용리스트 |
|  | emerReplyCtnt | String | O | 답변내용 |

### [ST-05-05] 긴급알리미 게시물분류코드목록 조회
- **전체순번**: `105` / **경로**: `공통 API > 알리미 > 알림조회관리 > 긴급알리미 게시물분류코드목록 조회`
- **호출**: `GET` `https://api.11st.co.kr/rest/alimi/getalimiclflist`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=6738`

#### Seller - 긴급알리미 - 게시물분류코드목록조회

긴급알리미 게시물 분류 코드 목록을 조회합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

#### URL

https://api.11st.co.kr/rest/alimi/getalimiclflist

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O |  |  |
|  | ns2:result_code | Enum | O | → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:alimi>
  <ns2:alimClfInfo>
    <emerNtceClfNo1>10</emerNtceClfNo1>
    <emerNtceClfNm1>긴급문의</emerNtceClfNm1>
    <emerNtceClfNo2>21</emerNtceClfNo2>
    <emerNtceClfNm2>구매</emerNtceClfNm2>
    <emerNtceClfNo3>31</emerNtceClfNo3>
    <emerNtceClfNm3>상품</emerNtceClfNm3>
    <useYn>Y</useYn>
  </ns2:alimClfInfo>
</ns2:alimi>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O |  |  |
|  | ns2:alimClfInfo |  | O | 긴급알리미구분목록 |
|  | emerNtceClfNo1 | Integer | O | 게시물분류번호 1단계 |
|  | emerNtceClfNm1 | String | O | 게시물분류명 1단계 |
|  | emerNtceClfNo2 | Integer | O | 게시물분류번호 2단계 |
|  | emerNtceClfNm2 | String | O | 게시물분류명 2단계 |
|  | emerNtceClfNo3 | Integer | O | 게시물분류번호 3단계 |
|  | emerNtceClfNm3 | String | O | 게시물분류명 3단계 |
|  | useYn | String | O | 사용여부 |

### [ST-05-06] 긴급알리미확인답변처리_PUT
- **전체순번**: `106` / **경로**: `공통 API > 알리미 > 알림조회관리 > 긴급알리미확인답변처리_PUT`
- **호출**: `PUT` `http://api.11st.co.kr/rest/alimi/alimianswer`
- **문서 원문**: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=6982`

#### Seller - 긴급알리미 - 긴급알리미 확인/답변처리 PUT

긴급알리미 내용 확인 및 답변처리 API입니다. (PUT)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Query Parameter, Request Parameter | XML | XML |

#### URL

http://api.11st.co.kr/rest/alimi/alimianswer

#### 연관 Parameter 설명 (Parameter Relation)

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 이름 / (Name) | 설명 / (Description) |
| --- | --- | --- |

,

#### Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

#### Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| request |  | O | request |  |
|  | confirmYn | String | O | 확인처리 (Y / N) |
|  | emerNtceSeq | String | O | 게시물일련번호 예시: 5590777 |
|  | answerCtnt | String | X | 답변내용 답변내용(답변처리건일경우 필수처리) |

#### Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -10000 : 게시물일련번호에 대한 알리미내역이 존재하지 않습니다. → -10001 : 게시물일련번호를 알 수 없습니다. → -10002 : 확인처리여부를 알 수 없습니다. → -10003 : 확인처리값은 &#39;Y&#39; 또는 &#39;N&#39;으로 입력하셔야 합니다. → -10004 : 답변내용이 입력되어있지 않습니다. → -10005 : 이미 처리된 알리미입니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

#### 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<alimiResult>
  <emerNtceSeq>11ST</emerNtceSeq>
  <ordNo/>
  <result_code>100</result_code>
  <result_text/>
</alimiResult>
```

#### 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → 100 : 공지건에 대한 확인처리성공 → 200 : 답변건에 대한 확인처리성공 |
|  | result_text | String | O | 결과내용 확인처리 되었습니다. |
