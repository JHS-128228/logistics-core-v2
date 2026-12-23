# 개발가이드 | 11번가 OPEN API

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=44&apiSeq=6700&apiSpecType=1`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  우편번호  주소 검색(신규) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 우편번호   

           
 
- 공통 API 
- 상품  
- 우편번호 
- 주소 검색(신규)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 도로명주소 추천검색 | 주소 검색(신규) |
| --- | --- |

     

## 1. Seller - 상품 - 주소 검색

11번가 주소 조회 서비스용 API 입니다. 검색어는 2글자 이상 입력하셔야 하며, 한글 검색은 UTF-8로 인코딩해야 합니다.

검색어 예)가로수길, 죽전로

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/commonservices/v2/searchAddr

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| RoadAddrSearchRequest |  | O | RoadAddrSearchRequest |  |
|  | searchRoadAddrKwd | String | O | 검색어 |
|  | fetchSize | String | O | 페이지 |
|  | pageNum | String | O | 페이지 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultMessage |  | O | ResultMessage |  |
|  | result_code | Enum | O | 결과코드 → E011 : 검색키워드 없음 → E012 : 잘못된 파라미터 값 → E013 : 검색키워드 길이 체크(4byte 이상 입력해야 함) → E014 : 파라미터가 NULL인 경우 → E099 : 기타 내부시스템 오류(재송신 필요) |
|  | result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.                 

             
-   공통 API  
-   물류 API    

API 검색

  검색   
 
- ALL 
-   ㄱ   
-   ㄴ   
-   ㄷ   
-   ㄹ   
-   ㅁ   
-   ㅂ   
-   ㅅ   
-   ㅇ   
-   ㅈ   
-   ㅊ   
-   ㅋ   
-   ㅌ   
-   ㅍ   
-   ㅎ   
-  A-Z  
- 0-9  
    
 
-   [상품조회]   다중상품조회     셀러상품조회     신규상품조회     [재고처리]   다중상품재고정보조회     상품재고수량변경처리     신규상품재고정보조회     [상품Q&A]   상품QnA답변처리     상품QnA목록조회     [판매중지]   판매중지처리     판매중지해제처리      
 
 
-    [배송]   반품/교환지 등록(신규)     반품/교환지 수정(신규)     반품/교환지조회     반품교환지주소조회     발송마감 템플릿 등록     발송마감 템플릿 수정     발송마감 템플릿 조회     방문수령지등록     방문수령지수정     방문수령지조회     배송지연 공지 등록     배송지연 공지 해제     출고지 등록(신규)     출고지 수정(신규)     출고지조건부배송비 입력/수정     출고지조건부배송비정책조회.     출고지조회     출고지주소조회     해외출고지 등록     해외출고지 수정     해외출고지 조회     [우편번호]   도로명주소 추천검색     주소 검색(신규)     [상품관리]   상품 옵션 수정     상품 추가 구성상품 조회     상품 추가구성상품 수정     상품 판매기간 연장     상품 판매기간 조회.     상품가격/즉시할인 수정     상품가격수정     상품등록/신규상품등록     상품상세설명 수정     상품상세설명 조회     상품수정/신규상품수정     실재고체크를 통한 옵션품절 리스트 조회     [결제완료]   결제대기 내역     발송기한경과 요청내역 (결제완료 목록조회)     발주확인할내역(기간별 결제완료_목록조회)     발주확인할내역(주문번호별 결제완료_목록조회)     배송지 입력대기 목록 요청     오늘발송 요청내역 (결제완료 목록조회)      
 
 
-    [발주처리]   발송기한경과 요청내역 (배송준비중 목록조회)     발송지연안내 처리     발송처리할_내역(배송준비중_목록조회)     발주확인처리     오늘발송 요청내역 (배송준비중 목록조회)     [발송처리]   SMS 재전송(11번가)API     SMS전송상품 배송완료     발송처리(배송중_처리)     방문배송완료 처리     부분발송처리     수량 분리발송처리     판매불가처리     [완료조회]   배송완료내역     배송중내역     상품미도착 조회     상품미도착 처리     판매완료내역     [예약판매]   예약판매목록조회     입고완료 처리      
 
 
-    [조회]   주문번호별 배송정보 조회     주문별 상태조회     [취소처리]   구매확정후직권취소목록조회     주문취소 거부처리(책임사유 오류)     취소거부처리     취소승인처리     취소신청목록조회     취소완료목록조회     취소철회완료목록조회     판매불가처리     [교환처리]   교환거부처리     교환승인처리     교환신청목록조회     교환완료목록조회     교환철회목록조회     [반품처리]   반품거부처리     반품보류 처리     반품송장입력     반품승인처리     반품신청 및 완료     반품신청목록조회     반품완료목록조회     반품완료보류 처리     반품철회목록조회      
 
 
-    [기획전조회관리]   셀러기획전그룹등록     셀러기획전그룹삭제     셀러기획전그룹수정     셀러기획전그룹조회     셀러기획전등록     셀러기획전목록조회     셀러기획전수정     셀러기획전취소     [알림조회관리]   긴급알리미 게시물분류코드목록 조회     긴급알리미조회_구분코드_주문번호별     긴급알리미조회_구분코드별     긴급알리미조회_기간별     긴급알리미확인답변처리_PUT     긴급알리미확인답변처리_내용순번별 (Deprecated)     [정산조회]   정산내역조회


========================================

# 본문내용으로 바로가기

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=44&apiSeq=6700`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  우편번호  주소 검색(신규) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 우편번호   

           
 
- 공통 API 
- 상품  
- 우편번호 
- 주소 검색(신규)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 도로명주소 추천검색 | 주소 검색(신규) |
| --- | --- |

     

## 1. Seller - 상품 - 주소 검색

11번가 주소 조회 서비스용 API 입니다. 검색어는 2글자 이상 입력하셔야 하며, 한글 검색은 UTF-8로 인코딩해야 합니다.

검색어 예)가로수길, 죽전로

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/commonservices/v2/searchAddr

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| RoadAddrSearchRequest |  | O | RoadAddrSearchRequest |  |
|  | searchRoadAddrKwd | String | O | 검색어 |
|  | fetchSize | String | O | 페이지 |
|  | pageNum | String | O | 페이지 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultMessage |  | O | ResultMessage |  |
|  | result_code | Enum | O | 결과코드 → E011 : 검색키워드 없음 → E012 : 잘못된 파라미터 값 → E013 : 검색키워드 길이 체크(4byte 이상 입력해야 함) → E014 : 파라미터가 NULL인 경우 → E099 : 기타 내부시스템 오류(재송신 필요) |
|  | result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 개발 가이드

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  카테고리 조회  전체카테고리조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 카테고리 조회   

           
 
- 공통 API 
- 상품  
- 카테고리 조회 
- 전체카테고리조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 전체카테고리조회 | 하위카테고리조회 |
| --- | --- |

     

## 1. Seller - 상품 - 전체 카테고리 조회

11번가의 전체 카테고리 정보를 조회 합니다. 웹상에서 Url 호출로 바로 확인이 가능합니다. API Key 값은 필요하지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

http://api.11st.co.kr/rest/cateservice/category

## 3. 출력 결과 예제 (Example Response Data)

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

## 4. 출력 결과 필드 (Response Data)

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

## 5. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=39`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품조회  다중상품조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품조회   

           
 
- 공통 API 
- 상품  
- 상품조회 
- 다중상품조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.              

| 다중상품조회 | 신규상품조회 | 셀러상품조회 |
| --- | --- | --- |

     

## 1. Seller - 상품 - 다중 상품 조회

11번가에 등록된 상품의 목록을 조회 합니다. 데이터 양이 많을 경우 정상 출력하지 못할수 있기 때문에 조회 조건 설정 부탁드립니다. limit는 가능한 작게 해주세요. (일괄 최대 500개 목록 조회 가능)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket

## 3. Request Parameter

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

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 재고처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=40`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  재고처리  다중상품재고정보조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 재고처리   

           
 
- 공통 API 
- 상품  
- 재고처리 
- 다중상품재고정보조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.              

| 다중상품재고정보조회 | 신규상품재고정보조회 | 상품재고수량변경처리 |
| --- | --- | --- |

     

## 1. Seller - 상품 - 다중 상품 재고 정보 조회

11번가에 등록된 다중상품의 재고정보를 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다. 많은 상품을 조회 할경우 응답시간이 느릴수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stocks

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductStocks |  | O | ProductStocks |  |
|  | ProductStock |  | O | ProductStock |
|  | prdNo | String | O | 상품번호 재고정보를 조회할 상품번호를 입력한다. |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품Q&A

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=41`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품Q&A  상품QnA목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품Q&A   

           
 
- 공통 API 
- 상품  
- 상품Q&A 
- 상품QnA목록조회   
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 상품QnA목록조회 | 상품QnA답변처리 |
| --- | --- |

     

## 1. Seller - 상품 - 상품 QnA 목록 조회

구매자가 문의한 상품 QnA 목록을 조회 합니다. 조회 기간은 최대 7일(1주일)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodqnaservices/prodqnalist/[startTime]/[endTime]/[answerStatus]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD 날짜포맷 : 년(4) 월(2) 일(2) |
| endTime | String | O | 검색종료일 YYYYMMDD 날짜포맷 : 년(4) 월(2) 일(2) |
| answerStatus | Enum | O | 처리여부 → 00 : 전체조회 → 01 : 답변완료조회 → 02 : 미답변조회 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:productQnas |  | O | ns2:productQnas |  |
|  | ns2:result_code | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 판매중지

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=42`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  판매중지  판매중지처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 판매중지   

           
 
- 공통 API 
- 상품  
- 판매중지 
- 판매중지처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 판매중지처리 | 판매중지해제처리 |
| --- | --- |

     

## 1. Seller - 상품 - 상품 전시중지 처리

11번가에서 판매 중인 상품의 전시를 일시적으로 중지합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodstatservice/stat/stopdisplay/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 결과 내용 |
|  | resultCode | Enum | O | 결과코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>판매상태가 수정되었습니다. [STAT : 105]</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | Enum | O | 결과 내용 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 107 : 판매강제종료 → 108 : 판매금지 → 109 : 승인거부 → 110 : 승인완료 → 201 : 승인전 → 202 : 진행예정 → 203 : 진행중 → 204 : 경매낙차종료 → 205 : 경매유찰종료 → 206 : 경매중지 → 207 : 경매강제종료 → 208 : 승인거부 → 209 : 승인완료 |
|  | resultCode | Enum | O | 결과코드 → 200 : 성공 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 배송

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  출고지주소조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 출고지주소조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 출고지 주소 조회

출고지 주소 목록 조회 및 주소지 순번을 조회 합니다. 11번가 Seller Office 에서 수정 및 등록이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/outboundarea

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 우편번호

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=44`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  우편번호  도로명주소 추천검색 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 우편번호   

           
 
- 공통 API 
- 상품  
- 우편번호 
- 도로명주소 추천검색  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 도로명주소 추천검색 | 주소 검색(신규) |
| --- | --- |

     

## 1. Seller - 상품 - 도로명주소 추천 검색

지번 주소로 11번가 도로명 추천 서비스용 API 입니다. 검색어는 2글자 이상 입력하셔야 하며, 한글 검색은 UTF-8로 인코딩해야 합니다.

검색어 예) 895-6

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/commonservices/roadAddrSuggest

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultMessage |  | O | ResultMessage |  |
|  | result_code | Enum | O | 결과코드 → E011 : 검색키워드 없음 → E012 : 잘못된 파라미터 값 → E013 : 검색키워드 길이 체크(4byte 이상 입력해야 함) → E014 : 파라미터가 NULL인 경우 → E099 : 기타 내부시스템 오류(재송신 필요) |
|  | result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품관리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품등록/신규상품등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품등록/신규상품등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품등록/신규상품등록

API 상품등록/신규상품 서비스입니다. 각각의 Element에 유의해서 상품등록을 해주세요. 초기 개발시에는 반드시 Seller Office 상품등록과 병행해서 개발진행해주세요.

상품등록은 Method Type 이 POST 타입입니다. 유의해주세요. API KEY 는 HttpHeaders 에서 읽어드립니다. 반드시 header에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요. XML 데이타는 InputStream 에서 읽어드립니다. 반드시 body에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/product

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 4. Request Parameter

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

## 5. 예제 (Sample Code)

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

## 6. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 7. Auth Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| AuthMessage |  | O | ` 2011년 4월 8일 부터 인증 실패시 |  |
|  | resultCode | Enum | O | 에러코드 → 100 : OpenAPI Key가 누락되었습니다. → 200 : OpenAPI Key 에 해당하는 사용자 정보가 존재하지 않습니다. → 300 : SellerAPI 사용이 불가합니다. SellerAPI 사용시 승인이 필요합니다. |
|  | resultMessage | String | O | 에러내용 |

## 8. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>상품등록이 정상적으로 진행 되었습니다. 상품번호 : 52844137</message>
  <productNo>52844137</productNo>
  <resultCode>200/210</resultCode>
</ClientMessage>
```

## 9. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 출력 결과 메시지 에러는 모두 메시지로 처리 됩니다. 메시지를 꼭 확인해 주세요. * 신규상품등록 했으나 일반상품으로 등록시 성공(code: 210) 처리됩니다. |
|  | productNo | String | O | 상품번호 상품등록시 11번가 상품코드가 발급됩니다. |
|  | resultCode | Enum | O | 결과코드 일반상품 성공 : 200 / 신규상품 성공 : 210 * 신규상품으로 등록했으나 정책에 위배시 일반상품으로 성공(200) 처리되는 부분 유의 → 200 : 성공 (일반상품등록) → 210 : 성공 (신규상품등록) → 400 : 상품 등록은 1일 500개 까지만 가능합니다. → 500 : 에러 상품등록실패 : 교환반품 안내는 반드시 입력하셔야 합니다. → 500 : 상품등록실패 : 1번째 옵션값1[Black Dandelion White/Mens 7]을 확인 하십시오. 특수 문자,[,&,;,",%,&,<,>,#,†,]는 입력할 수 없습니다. → 500 : 상품등록실패 : Image URL 의 소스의 Content-Type이 이미지가 아니거나, gif/jpg/jpeg 가 아닙니다. Header[Content-Type:text/html; charset=iso-8859-1] → 500 : 상품등록실패 : 상품홍보문구는 28바이트 초과하여 입력하실 수 없습니다. → 500 : 상품 등록 실패: 회원 상태가 일시정지 상태입니다. 11번가 판매자 고객센터에 문의하여 회원 상태를 정상으로 변경 후 상품 등록이 가능합니다 |

## 10. Links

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

## 11. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 결제완료

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  결제완료  발주확인할내역(주문번호별 결제완료_목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 결제완료   

           
 
- 공통 API 
- 주문  
- 결제완료 
- 발주확인할내역(주문번호별 결제완료_목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 발주확인할내역(주문번호별 결제완료_목록조회) | 결제대기 내역 | 배송지 입력대기 목록 요청 | 발주확인할내역(기간별 결제완료_목록조회) |
| --- | --- | --- | --- |
| 오늘발송 요청내역 (결제완료 목록조회) | 발송기한경과 요청내역 (결제완료 목록조회) |  |  |

     

## 1. Seller - 주문 - 주문번호별 상태조회

해당주문의 주문정보를 조회할수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/complete/[ordNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발주처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발주처리  발주확인처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발주처리   

           
 
- 공통 API 
- 주문  
- 발주처리 
- 발주확인처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 발주확인처리 | 발송처리할_내역(배송준비중_목록조회) | 발송지연안내 처리 | 오늘발송 요청내역 (배송준비중 목록조회) |
| --- | --- | --- | --- |
| 발송기한경과 요청내역 (배송준비중 목록조회) |  |  |  |

     

## 1. Seller - 주문 - 발주확인처리 (배송준비중 처리)

발주확인할 내역에서 읽어온 주문을 발주확인처리 할 수 있습니다. 상품재고, 묶음배송상품, 추가구성상품 등을 확인하시고 발송가능한 상품이면 [발주확인] 처리하십시오. [발주확인]된 주문에 대해서는 구매자가 임의로 주문을 취소하거나, 배송지정보를 변경할 수 없습니다. 단, [발주확인] 이후 주문취소는 구매자가 주문 취소요청을 하고 판매자의 취소승인을 통해 진행됩니다. ‘취소/반품/교환 > 취소관리’에서 취소요청 주문을 확인해주십시오. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다. 발주처리는 동일 배송번호(묶음배송)와 동일 상품번호 단위로 일괄 처리됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/reqpackaging/[ordNo]/[ordPrdSeq]/[addPrdYn]/[addPrdNo]/[dlvNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| addPrdYn | Enum | O | 추가 구성 상품 여부 → Y : 추가구성상품 있음 → N : 추가구성상품 없음 |
| addPrdNo | String | O | 추가 구성 상품 번호 null : 추가구성상품이 없을 경우 null 을 입력 |
| dlvNo | String | O | 배송번호 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3206 : 이미 발주 처리 되었거나 , 발주 처리할 건이 없습니다. 설명 - 발주처리를 요청한 상품 1건과 같이 추가 구매한 상품 1건을 함께 발주처리 된 경우, 추가 구성상품은 본상품과 같이 배송준비중 처리가 됩니다. 본상품만 배송준비중으로 처리 하여도 추가구성상품은 본상품과 같이 배송준비중으로 처리가 됩니다. → -3207 : 주문상품 상태 수정 오류 (추가상품 포함) 설명 - 시스템 장애 입니다. 우선 결제목록을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 배송준비중 으로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3210 : 전세계배송 주문건인 경우, SellerOffice에서 바코드를 출력한후, 발주확인이 가능합니다. 설명 - 발주확인시 "바코드출력 횟수가 1이상이어야만 발주확인 가능" 함. → -3211 : 주문취소된 주문건입니다. → -3214 : 취소처리중인 주문건입니다. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  부분발송처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- 부분발송처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

     

## 1. Seller - 주문 - 부분발송처리 (부분 배송중 처리)

발송처리할 내역에서 읽어온 주문 중 묶음 주문상품에 중 재고가 있는 일부 상품에 대하여 부분발송처리 할 수 있습니다. 기존 발송처리 API와 처리 로직은 동일하지만, 묶음 주문상품을 한번에 발송처리 하지 못할 경우에만 사용하셔야 합니다. 부분발송 API 사용시, 사전에 구매자의 동의를 얻은 후에 발송 처리를 할 수 있습니다. 추가구성 상품만 부분발송은 불가합니다. 배송주체가 "업체배송"인 주문만 해당 API를 이용하셔야 합니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]/[partDlvYn]/[ordNo]/[ordPrdSeq]

## 3. Path Parameter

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

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사코드가 다른 택배사 이거나, 송장번호가 잘못된 경우 입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해 주세요 → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요 → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3321 : 전세계배송 주문 중 중문11번가 주문건은 부분발송처리가 불가능합니다. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 완료조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  완료조회  판매완료내역 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 완료조회   

           
 
- 공통 API 
- 주문  
- 완료조회 
- 판매완료내역  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 판매완료내역 | 배송완료내역 | 상품미도착 조회 | 상품미도착 처리 |
| --- | --- | --- | --- |
| 배송중내역 |  |  |  |

     

## 1. Seller - 주문 - 판매완료 내역 (구매확정 목록조회)

조회 기간은 최대 7일(1주일)입니다. 구매확정 주문을 조회하실 수 있습니다.

- 구매확정 : 배송완료일 이후 구매자가 [나의11번가]에서 ‘구매확정’하거나, 배송완료 이후 7일이 경과하도록 고객불만이 접수되지 않아 8일째 새벽에 시스템에서 ‘구매확정’합니다. (영업일 기준) 구매확정까지 완료된 주문은 익일 정산되고, 정산 익일에 송금됩니다. (영업일 기준) 취소/반품/교환 요청이 접수되면 해당 처리가 완료된 후 구매확정이 진행됩니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/completed/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3902 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3903 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3904 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 예약판매

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=114`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  예약판매  예약판매목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 예약판매   

           
 
- 공통 API 
- 주문  
- 예약판매 
- 예약판매목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 예약판매목록조회 | 입고완료 처리 |
| --- | --- |

     

## 1. Seller - 주문 - 예약결제완료 목록조회

조회 기간은 최대 7일(1주일)입니다. 결제완료되어 입고완료를 기다리는 주문상품입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/reservatecomplete/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3203 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3204 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3205 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=115`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  조회  주문별 상태조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 조회   

           
 
- 공통 API 
- 주문  
- 조회 
- 주문별 상태조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 주문별 상태조회 | 주문번호별 배송정보 조회 |
| --- | --- |

     

## 1. Seller - 주문 - 주문번호별 배송정보 조회

주문번호별 배송정보 리스트를 불러 옵니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/claimservice/orderlistalladdr/[ordNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 여러개일 경우 쉼표로 구분(공백 있음 안됨) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 주문목록을 알 수 없습니다. → -28003 : 주문번호의 갯수는 최대 100개 까지만 가능 합니다. → -28005 : 올바른 판매자가 아닙니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  판매불가처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 판매불가처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 주문 - 판매불가처리 (판매거부처리)

발주확인할 내역과 발송처리할 내역에서의 판매불가처리를 하나로 합쳐졌습니다.

발주확인할 내역에서 읽어온 주문을 판매불가처리 할 수 있습니다. 다음 내용을 입력하시고 [판매불가 일괄 처리]를 클릭해주십시오. 선택한 주문에 대해, 아래 입력 내용이 일괄 반영됩니다. 판매불가처리는 이메일,전화통화 등으로 구매자의 동의를 얻은 후 진행해주세요. 구매자의 동의없이 판매불가처리를 하여 발생하는 구매자의 불만사항에 대해서는 11번가가 책임지지않습니다.

발송처리할 내역에서 읽어온 주문을 판매불가처리 할 수 있습니다. 구매자의 취소요청시 ‘고객변심’ 사유를 선택하면 신용점수 차감 없이 직접 취소처리를 할 수 있습니다. ‘배송지연예상, 품절 등’에 의한 판매자귀책 사유의 판매불가시 신용점수가 -1점 처리 됩니다. 구매자와 협의없이 악의적인 목적으로 취소처리가 되면 신용점수 -5점 처리되고, 고객센터로부터 제재를 받을 수 있습니다. 주문번호별로 처리하시려는 상품(옵션)의 수량 선택 후 판매불가처리 완료를 하시면 구매자에게 판매자대행의 처리결과가 e메일과 SMS로 즉시 안내됩니다. 취소완료시 구매자가 주문 시에 사용하신 제휴포인트는 포인트로 환불되고, 신용카드로 주문/결제하신 경우 카드사에 따라 취소 상품의 부분취소가 불가능할 수 있으니 이 경우에는 잔여상품에 대해 재결제를 하도록 반드시 안내해주시기 바랍니다. 묶음배송상품이 부분취소 되어 추가배송비가 발생하면 구매자 환불금액에서 배송비를 제외하고 환불하여 구매자에게 별도의 배송비를 받으실 필요가 없습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordCnRsnCd | Enum | O | 배송업체 → 06 : 배송 지연 예상 → 07 : 상품/가격 정보 잘못 입력 → 08 : 상품 품절(전체옵션) → 09 : 옵션 품절(해당옵션) → 10 : 고객변심 → 99 : 기타 |
| ordCnDtlsRsn | String | O | 사유 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문 상세번호를 알 수 없습니다. → -21004 : 판매불가 처리 가능한 주문이 아닙니다(1). → -21005 : 판매불가 처리 가능한 주문이 아닙니다(2) → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 교환처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  교환처리  교환신청목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 교환처리   

           
 
- 공통 API 
- 취소교환반품  
- 교환처리 
- 교환신청목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 교환신청목록조회 | 교환승인처리 | 교환거부처리 | 교환완료목록조회 |
| --- | --- | --- | --- |
| 교환철회목록조회 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 교환 요청 목록조회

구매자가 교환 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/exchangeorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품신청목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품신청목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품 요청 목록조회

구매자가 반품 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/returnorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 기획전조회관리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 셀러기획전 조회

사용자가 등록한 셀러기획전을 조회합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/exhibition

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ExhibitionSearchInfo |  | O | ExhibitionSearchInfo |  |
|  | plnDispNm | String | X | 기획전명 |
|  | plnDispNo | String | X | 기획전번호 |
|  | startDate | String | X | 기획전 시작일 |
|  | endDate | String | X | 기획전 종료일 |
|  | planDisplayProcessStatusCode | Enum | X | 기획전 진행상태 → 201 : 준비중 → 204 : 진행중 → 205 : 강제전시종료 → 206 : 정상종료 → 207 : 전시취소 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:sellerExhibitions |  | O | ns2:sellerExhibitions |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 알림조회관리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  알리미  알림조회관리  긴급알리미조회_기간별 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 알리미 > 알림조회관리   

           
 
- 공통 API 
- 알리미  
- 알림조회관리 
- 긴급알리미조회_기간별  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 긴급알리미조회_기간별 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | 긴급알리미조회_구분코드별 | 긴급알리미조회_구분코드_주문번호별 |
| --- | --- | --- | --- |
| 긴급알리미 게시물분류코드목록 조회 | 긴급알리미확인답변처리_PUT |  |  |

     

## 1. Seller - 긴급알리미 - 긴급알리미 조회

긴급알리미 조회API서비스입니다.  
 아래 조건에 해당하는 긴급알리미 내역을 조회 할 수 있습니다.  

- 기간:최대30일  

- 처리상태:전체,미확인,답변대기,답변완료,재답변요청,재답변완료,처리완료  
  
 출력 결과 필드 중 emerNtceCd, emerNtceDtlCd 항목이 emerNtceClfNo1, emerNtceClfNo2, emerNtceClfNo3 (emerNtceClfNm1, emerNtceClfNm2, emerNtceClfNm3) 으로 변경 되었습니다. emerNtceCd, emerNtceDtlCd 항목을 사용하고 있다면 변경하시기 바랍니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| emerNtceCrntCd | Enum | X | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
| orderNo | String | X | 주문번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -10001 : 조회시작일을 알 수 없습니다. 설명 - startTime 데이타가 없을경우입니다. → -10002 : 조회종료일을 알 수 없습니다. 설명 - endTime 데이타가 없을경우입니다. → -10003 : 처리상태값이 올바르지 않습니다. 설명 - 처리상태값이 01,02,03,04,05,06이 아닐경우입니다. → -10004 : 조회기간은 최대 30일단위로 가능합니다. 설명 - 조회기간이 30일을 초과했을경우 입니다.. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 정산조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=151`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  정산  정산조회  정산내역조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 정산 > 정산조회   

           
 
- 공통 API 
- 정산  
- 정산조회 
- 정산내역조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.            

| 정산내역조회 |
| --- |

     

## 1. 정산내역조회

기간별 정산내역을 조회할 수 있습니다. 조회기간은 최대 31일이며, 모든 정산대상과목이 조회됩니다. 조회데이터는 전일자 구매확정 기준, 정산예정금액으로 정산보류금액과 미수금이 반영되는 실제 송금금액과는 차이가 있을 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter, Query Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/settlement/settlementList/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포멧 : 년(4) 월(2) 일(2) |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포멧 : 년(4) 월(2) 일(2) |

## 4. Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |
|  | String | O |  |

## 5. 예제 (Sample Code)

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

## 6. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. → 2 : 최대 31일까지만 조회가능합니다. → 1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 7. 출력 결과 예제 (Example Response Data)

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

## 8. 출력 결과 필드 (Response Data)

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

## 9. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=63`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  물류 API  해외물류  상품  무게 포함 신규상품조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 물류 API > 해외물류 > 상품   

           
 
- 물류 API 
- 해외물류  
- 상품 
- 무게 포함 신규상품조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 무게 포함 신규상품조회 | 상품재고무게변경처리_PUT방식 |
| --- | --- |

     

## 1. 물류 - 해외물류 - 상품 정보 조회

11번가에 등록된 상품의 재고정보를 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/wght/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 상품등록시 받으실 수 있습니다. |

## 4. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:ProductStocks>
  <ns2:prdNm>싸이닉 정품을 하나 더!!! 1+1 특급이벤트!</ns2:prdNm>
  <ns2:prdNo>45597077</ns2:prdNo>
  <ns2:prdImgUrl>http://image.11st.co.kr/t/150/g/7/2/9/2/7/3/6729273_B.jpg</ns2:prdImgUrl>
  <ns2:prdWght>100</ns2:prdWght>
  <ns2:DispCtgrEngNm>clock</ns2:DispCtgrEngNm>
  <ns2:GlobalOutAddr>111 111, 111, state, zip United States</ns2:GlobalOutAddr>
  <ns2:GlobalInAddr>111 111, 111, state, zip United States</ns2:GlobalInAddr>
</ns2:ProductStocks>
```

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:ProductStocks |  | O | ns2:ProductStocks |  |
|  | ns2:prdNm | String | O | 상품이름 |
|  | ns2:prdNo | String | O | 상품번호 |
|  | ns2:prdImgUrl | String | O | 상품이미지 |
|  | ns2:prdWght | String | O | 상품무게 |
|  | ns2:DispCtgrEngNm | String | O | 영문분류명 |
|  | ns2:GlobalOutAddr | String | O | 판매자 출고지 |
|  | ns2:GlobalInAddr | String | O | 판매자 반품지 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발주발송

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=64`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  물류 API  해외물류  발주발송  해외배송상태처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 물류 API > 해외물류 > 발주발송   

           
 
- 물류 API 
- 해외물류  
- 발주발송 
- 해외배송상태처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 해외배송상태처리 | 해외현지 內 발송처리 | 발주확인처리(글로벌셀러) | 발송처리(KGL) |
| --- | --- | --- | --- |
| 상품준비중_목록_요청(해외쇼핑API) |  |  |  |

     

## 1. 물류 - 해외물류 - 해외배송상태처리

주문번호 및 순번 단위로 해외배송상태처리 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/reqordstat/[ordNo]/[ordPrdSeq]/[dlvNo]/[abrdOrdPrdStat]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| dlvNo | String | O | 배송번호 |
| abrdOrdPrdStat | Enum | O | 해외배송상태 → 310 : 재고확인중 (해당 status는 넘기지 마세요. 넘기면 오류) → 311 : 해외현지운송중 (해당 status는 넘기지 마세요. 넘기면 오류) → 312 : 현지물류센터입고 → 410 : 국제배송중 → 411 : 수입통관중 → 412 : 국내배송중 |

## 4. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ResultOrder>
  <openMallID>11ST</openMallID>
  <open_11st_mall/>
  <open_done_payment_interface/>
  <result_code>0</result_code>
  <result_text>전체 1건이 정상적으로 처리 되었습니다.</result_text>
</ResultOrder>
```

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요 → -3311 : 해외배송상태처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 해외배송상태처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소교환반품

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=65`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  물류 API  해외물류  취소교환반품  취소신청목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 물류 API > 해외물류 > 취소교환반품   

           
 
- 물류 API 
- 해외물류  
- 취소교환반품 
- 취소신청목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 취소신청목록조회 | 취소완료목록조회 | 반품신청목록조회 | 반품승인처리 |
| --- | --- | --- | --- |
| 반품거부처리 | 반품완료목록조회 |  |  |

     

## 1. Seller - 취소/반품/교환 - 주문취소 요청 목록조회

구매자가 주문 취소 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=67`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  물류 API  전세계배송  조회  전세계배송 주문리스트 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 물류 API > 전세계배송 > 조회   

           
 
- 물류 API 
- 전세계배송  
- 조회 
- 전세계배송 주문리스트  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                   

| 전세계배송 주문리스트 | 전세계배송 발송처리리스트 | 전세계배송 수취인주소조회 | [전세계배송]현재상태값요청 |
| --- | --- | --- | --- |
| [전세계배송]현재상태값요청-리스트형 | 전세계배송 주문확인 | 전세계배송 수취인주소조회 |  |

            Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상태처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=68`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
         

# 상품검색

     

상품검색

      
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
       

## 1. 상품검색

 

11번가의 상품검색 결과 API를 제공해 드립니다. 오픈마켓 11번가의 상품검색 결과를 여러분의 웹사이트에 응용해 보세요.

 

## 2. URL

 
 
- 기본정보조회http://openapi.11st.co.kr/openapi/OpenApiService.tmall?key=[key]&apiCode= ProductSearch&keyword =[keyword] 
- 카테고리검색요청http://openapi.11st.co.kr/openapi/OpenApiService.tmall?key=[key]&apiCode=ProductSearch&keyword=[keyword]&option=Categories 
 

## 3. Request parameter

    Request parameter 목록 - Request parameter목록으로 항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.                                                                       

| 항목 | 타입 | 필수여부 | 설명 |  |
| --- | --- | --- | --- | --- |
|  | key | String | O | OpenAPI 가입 시 발급받는 32자리 문자 Key |
|  | apiCode | String | O | OpenAPI 서비스 코드 → 상품검색 : ProductSearch |
|  | Keyword | String | O | 검색 요청 값 |
|  | pageNum | String | O | 페이지 넘버(Default 1) |
|  | pageSize | String | X | 한페이지에 출력되는 상품 수(Default 50, 최대 200) |
| sortCd | String | X | 정렬순서 / → CP : 인기도순 / → A : 누적판매순 / → G : 평가높은순 / → I : 후기/리뷰많은순 / → L : 낮은가격순 / → H : 높은가격순 / → N : 최근등록순 |  |
| option | String | X | Default로 제공되는 상품리스트 이외의 부가정보 요청 / 파라메터 입니다. / → Categories : 카테고리 검색 결과 요청 |  |
| targetSearchPrd | String | X | 상품 검색 대상(Default KOR) / → ENG : 영문상품 / → KOR : 국문상품 |  |

   

## 4. 예제 (Sample Code)

           0.141 sec    101 테스트 상품1 10000 http://image.11st.co.kr/101.gif test 0 http://www.11st.co.kr/product/SellerProductDetail.tmall?method=getSellerProductDetail&prdNo=101 99000 무료 0 0  1000 200 100 3      여성의류 http://www.11st.co.kr/browsing/DisplayCategory.tmall?method=getDisplayCategory1Depth&dispCtgrNo=1001311     

## 5. Error

    Error 목록 - Error목록으로 에러코드, 내용을 나타내는 테이블입니다.                                                             

| 에러코드 | 내용 |
| --- | --- |
| 001 invalidRequestType | 잘못된 Request 요청입니다. doPut(), doDelete(), multipart/form-data 요청은 처리하지 않습니다. |
| 002 invalidApiCode | 요청하신 OpenAPI 서비스를 찾을 수 없습니다. 요청하신 apiCode를 확인해 주세요. |
| 003 unregisteredKey | 등록되지 않은 OpenAPI Key입니다. key 파라메터를 확인해 주세요. |
| 004 overedTraffic | 하루 호출 가능 회수를 초과했습니다. |
| 005 accessDeny | OpenAPI 접근이 거부되었습니다. |
| 010 invalidCategoryCode | 잘못된 카테고리 코드입니다. categoryCode 파라메터를 확인해 주세요. |
| 011 invalidProductCode | 잘못된 상품 코드입니다. productCode 파라메터를 확인해 주세요. |
| 012 invalidKeyword | 잘못된 키워드입니다. keyword 파라메터를 확인해 주세요. |
| 013 invalidOpenApiKey | 잘못된 OpenAPI Key입니다. key 파라메터를 확인해 주세요. |
| 097 searchEngineError | 검색 엔진에 오류가 있습니다. 잠시 후 다시 시도해 주세요. |
| 098 databaseError | 데이터베이스에 오류가 있습니다. 잠시 후 다시 시도해 주세요. |
| 099 systemError | 시스템 내부에 오류가 있습니다. 잠시 후 다시 시도해 주세요. |

   

## 6. 출력 결과 필드

 

* 기본출력 결과필드 설명

    출력 결과 필드 목록 - 출력 결과 필드목록으로 field, 설명, 비고를 나타내는 테이블입니다.                                                                                                                                    

| field | 설명 | 비고 |  |
| --- | --- | --- | --- |
| <Request> | 공통 결과 항목으로 OpenAPI 요청에 대한 Parameter와 실행시간을 제공한다. |  |  |
| <Products> | 디폴트로 제공되는 항목으로 검색된 상품 리스트를 제공한다. |  |  |
|  | <Product> | 상품정보를 제공한다. | (O...N) |
|  | <ProductCode> | 상품코드 정보입니다. |  |
|  | <ProductName> | 상품명 정보입니다. |  |
|  | <ImageUrl> | 상품 이미지 정보입니다. |  |
|  | <ProductDetailUrl> | 상품 상세 정보 URL입니다. |  |
|  | <ProductPrice> | 상품 가격 정보입니다. |  |
|  | <Seller> | 판매자 정보입니다. |  |
|  | <Rating> | 상품평가점수 정보입니다. |  |
| 5점 척도로 제공한다. |  |  |  |
|  | <SalePrice> | 할인모음가 정보입니다. |  |
|  | <Delivery> | 배송 정보입니다. |  |
|  | <ReviewCount> | 상품평가개수 정보입니다. |  |
|  | <BuySatisfy> | 구매만족도 정보입니다. |  |
|  | <Benefit> | 고객혜택 정보입니다. |  |
|  | <Discount> | 할인금액 정보입니다. |  |
|  | <Bounus> | 보너스 포인트 정보입니다. |  |
|  | <Point> | 포인트(적립) 정보입니다. |  |
|  | <InFree> | 무이자 개월수 정보입니다. |  |

   

* 부가정보 출력 결과필드 설명

    출력 결과 필드 목록 - 출력 결과 필드목록으로 field, 설명, 비고를 나타내는 테이블입니다.                                       

| field | 설명 | 비고 |  |
| --- | --- | --- | --- |
| <Categories> | 카테고리 검색 결과를 제공한다. |  |  |
|  | <Category> | 카테고리 정보를 제공한다. | (O...N) |
|  | <CategoryName> | 카테고리명 |  |
|  | <CategoryUrl> | 카테고리 URL |  |


========================================

# 셀러상품조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=39&apiSeq=1621`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품조회  셀러상품조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품조회   

           
 
- 공통 API 
- 상품  
- 상품조회 
- 셀러상품조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.              

| 다중상품조회 | 신규상품조회 | 셀러상품조회 |
| --- | --- | --- |

     

## 1. Seller - 상품 - 셀러 상품 조회

11번가에 등록된 상품의 정보를 판매자 상품코드로 조회 합니다. 상품등록시 판매자 상품코드를 등록한 코드입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodmarketservice/sellerprodcode/[sellerprdcd]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sellerprdcd | String | O | 판매자상품코드 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 신규상품조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=39&apiSeq=1620`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품조회  신규상품조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품조회   

           
 
- 공통 API 
- 상품  
- 상품조회 
- 신규상품조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.              

| 다중상품조회 | 신규상품조회 | 셀러상품조회 |
| --- | --- | --- |

     

## 1. Seller - 상품 - 신규 상품 조회

11번가에 등록된 상품의 정보를 상품번호로 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 상품등록시 받으실 수 있습니다. |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품재고수량변경처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=40&apiSeq=1625`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  재고처리  상품재고수량변경처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 재고처리   

           
 
- 공통 API 
- 상품  
- 재고처리 
- 상품재고수량변경처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.              

| 다중상품재고정보조회 | 신규상품재고정보조회 | 상품재고수량변경처리 |
| --- | --- | --- |

     

## 1. Seller - 상품 - 상품 재고수량 변경처리

11번가에 등록된 상품의 재고수량을 수정합니다. 재고번호는 상품 재고정보 조회를 하시면 재고번호를 확인하실수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/stockqty/[prdStckNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdStckNo | String | O | 재고번호 |

## 4. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductStock |  | O | ProductStock |  |
|  | prdNo | String | O | 상품번호 |
|  | prdStckNo | String | O | 재고번호 |
|  | stckQty | String | O | 재고수량 |
|  | optWght | String | O | 상품무게 |

## 5. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품재고번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 400 : 잘못된 요청입니다. → 404 : 해당 상품/재고 번호 없음. → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

## 6. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>434450294</productNo>
  <message>옵션재고 번호 434450294(상품번호:47965658)의 수량이 업데이트 되었습니다. 변경된 수량 : 99</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 7. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품재고번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비지니스 성공 |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 신규상품재고정보조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=40&apiSeq=1623`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  재고처리  신규상품재고정보조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 재고처리   

           
 
- 공통 API 
- 상품  
- 재고처리 
- 신규상품재고정보조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.              

| 다중상품재고정보조회 | 신규상품재고정보조회 | 상품재고수량변경처리 |
| --- | --- | --- |

     

## 1. Seller - 상품 - 상품 재고정보 조회

11번가에 등록된 상품의 재고정보를 조회 합니다. 상품번호는 상품등록시 받으실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodmarketservice/prodmarket/stck/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품QnA답변처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=41&apiSeq=1885`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품Q&A  상품QnA답변처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품Q&A   

           
 
- 공통 API 
- 상품  
- 상품Q&A 
- 상품QnA답변처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 상품QnA목록조회 | 상품QnA답변처리 |
| --- | --- |

     

## 1. Seller - 상품 - 상품 QnA 답변 처리

구매자가 문의한 상품 QnA의 답변을 update 합니다. 답변처리가 완료 되면 문의자에게 E-Mail이 자동 발송됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodqnaservices/prodqnaanswer/[brdInfoNo]/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| brdInfoNo | String | O | Qna글번호 상품 Qna 목록 조회로 확인하실 수 있습니다. |
| prdNo | String | O | 상품번호 상품 Qna 목록 조회로 확인하실 수 있습니다. |

## 4. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductQna |  | O | ProductQna |  |
|  | answerCont | String | O | 답변내용 |

## 5. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | brdInfoNo | String | O | 상품 QnA 글 번호 |
|  | productNo | String | O | 상품 QnA 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

## 6. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <brdInfoNo>4917792</brdInfoNo>
  <productNo>123456</productNo>
  <message>상품 Qna 글 번호 : 4917792의 성공적으로 수정되었습니다. 업데이트 된 내용 :아주 맛있는 11번가표 꿀사과입니다.</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 7. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | brdInfoNo | String | O | 답변처리를 한 상품 QnA 원본 글번호 |
|  | productNo | String | O | 답변처리를 한 상품 QnA 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비지니스 성공 |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 판매중지해제처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=42&apiSeq=1632`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  판매중지  판매중지해제처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 판매중지   

           
 
- 공통 API 
- 상품  
- 판매중지 
- 판매중지해제처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 판매중지처리 | 판매중지해제처리 |
| --- | --- |

     

## 1. Seller - 상품 - 상품 전시중지해제 처리

전시가 중지된 상품을 다시 전시합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodstatservice/stat/restartdisplay/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 결과 내용 |
|  | resultCode | Enum | O | 결과코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>판매상태가 수정되었습니다. [STAT : 103]</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | Enum | O | 결과 내용 → 101 : 승인대기 → 102 : 승인전 → 103 : 판매중 → 104 : 품절 → 105 : 전시중지 → 106 : 판매정상종료 → 107 : 판매강제종료 → 108 : 판매금지 |
|  | resultCode | Enum | O | 결과코드 → 200 : 성공 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품/교환지 등록(신규)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6702`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  반품/교환지 등록(신규) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 반품/교환지 등록(신규)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 반품/교환지 등록

반품/교환지를 등록 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/v2/registerRtnAddress

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품/교환지 수정(신규)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6704`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  반품/교환지 수정(신규) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 반품/교환지 수정(신규)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 반품/교환지 수정

반품/교환지를 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/v2/updateRtnAddress

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품/교환지조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1692`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  반품/교환지조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 반품/교환지조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 반품/교환지 조회

반품/교환지를 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/getRtnAddressInfo/[addrSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소 순번 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품교환지주소조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1015`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  반품교환지주소조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 반품교환지주소조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 반품/교환지 주소 조회

반품/교환지 주소 목록 조회 및 주소 순번을 조회 합니다. 11번가 Seller Office 에서 수정 및 등록이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/inboundarea

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송마감 템플릿 등록

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6736`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  발송마감 템플릿 등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 발송마감 템플릿 등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 발송마감 템플릿 등록

발송마감 템플릿을 등록할 수 있습니다.

1. 일반발송 or 오늘발송 or 재고확인후 순차발송 중 택 1하여 코드로 입력
2. 평일 - 시간입력 (오늘발송에만 해당), 소요일자 입력 (일반발송, 재고확인후 순차발송에만 해당)
3. 토요일 - 발송여부 (Y/N) 및 시간입력(오늘발송에만 해당)

- 해외직구 상품은 재고확인 후 순차발송 3~14까지 입력가능 (일반상품은 1~7만 가능)
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/sendCloseTemplate

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 4. Request Parameter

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

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>발송마감 템플릿 등록 성공</message>
  <prdInfoTmpltNo>344842</prdInfoTmpltNo>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | prdInfoTmpltNo | Integer | O |  |
|  | resultCode | String | O |  |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송마감 템플릿 수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6737`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  발송마감 템플릿 수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 발송마감 템플릿 수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 발송마감 템플릿 수정

발송마감 템플릿 번호별 상세 내용을 수정할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/sendCloseTemplate/344801

## 3. Request Parameter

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

## 4. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>발송마감 템플릿 등록 성공</message>
  <prdInfoTmpltNo>344842</prdInfoTmpltNo>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | prdInfoTmpltNo | String | O |  |
|  | resultCode | String | O |  |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송마감 템플릿 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6735`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  발송마감 템플릿 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 발송마감 템플릿 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 발송마감 템플릿 조회

등록한 발송마감 템플릿번호와 상세내용을 모두 조회할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/sendCloseList

## 3. 연관 Parameter 설명 (Parameter Relation)

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 이름 / (Name) | 설명 / (Description) |
| --- | --- | --- |

,

## 4. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 방문수령지등록

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6760`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  방문수령지등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 방문수령지등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 방문수령지 등록

방문수령지를 등록 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/visit/registerVisitAddress

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 방문수령지수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6761`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  방문수령지수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 방문수령지수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 방문수령지 수정

방문수령지를 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/visit/updateVisitAddress

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 방문수령지조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6759`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  방문수령지조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 방문수령지조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 방문수령지 조회

방문수령지를 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/visit/getVisitAddress/{addrSeq}

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소 순번 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 배송지연 공지 등록

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6757`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  배송지연 공지 등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 배송지연 공지 등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 배송지연 공지등록

배송지연 공지등록을 통해 사전에 구매하는 고객에게 배송안내를 할수 있습니다. 배송지연 공지 시, 상품상세 아래 배송정보 영역문구에 등록한 지연사유와 발송일이 안내됩니다. 내일 결제 건부터 공지등록이 가능하며, 선택된 결제기간동안 자동 노출되고 기간이 지나면 공지는 자동으로 내려갑니다. 선택한 발송일까지 발송처리 해주시길 바라며, 미처리시 페널티가 부과될 수 있습니다. 결제기간 이전 주문건들은 반드시 사전에 등록한 발송일을 준수해주시기 바라며, 불가피하게 늦어질경우 고객에게 ‘발송지연안내’를 해주시길 바랍니다. 공지문구를 ‘판매자 휴가’로 등록할 경우는 Q&A상단에 답변이 늦어진다는 안내문구가 자동노출 됩니다,

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/deliveryDelay

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 4. Request Parameter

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

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>등록성공</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | resultCode | String | O |  |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 배송지연 공지 해제

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6758`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  배송지연 공지 해제 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 배송지연 공지 해제  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 배송지연 공지해제

배송지연 공지등록된 상품들을 해제처리 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/deliveryDelay

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 4. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| DeliveryDelay |  | O |  |  |
|  | delayForAllProducts | Enum | O | "배송 지연 공지 대상 → N : 일반상품 (상품단위 해제시) → Y : 셀러의 판매중인 모든상품 |
|  | DelayObject |  | X | delayForAllProducts가 N일 경우 필수 |
|  | number | String | O | 배송지연 대상 상품 번호 |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>해제성공</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O |  |  |
|  | message | String | O |  |
|  | resultCode | String | O |  |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 출고지 등록(신규)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6701`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  출고지 등록(신규) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 출고지 등록(신규)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 출고지 등록

출고지를 등록 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/v2/registerOutAddress

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 출고지 수정(신규)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6703`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  출고지 수정(신규) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 출고지 수정(신규)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 출고지 수정

출고지를 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/v2/updateOutAddress

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 출고지조건부배송비 입력/수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1078`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  출고지조건부배송비 입력/수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 출고지조건부배송비 입력/수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 출고지 배송비 정책 등록/수정

출고지 배송비 정책을 등록 및 수정 할 수 있습니다. Seller Office에서 등록 및 수정이 가능하며, 우편번호 순번 리스트는 다음 링크에서 다운로드 받으실 수 있습니다. http://openapi.11st.co.kr/download/%EC%9A%B0%ED%8E%B8%EB%B2%88%ED%98%B8.xls

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/addOutAddrBasiDlvCst

## 3. Request Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:addrBasiDlvCsts |  | O | ns2:addrBasiDlvCsts |
|  | dlvCst | String | O |  |
|  | ordBgnAmt | String | O |  |
|  | ordEndAmt | String | O |  |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 출고지조건부배송비정책조회.

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1694`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  출고지조건부배송비정책조회. 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 출고지조건부배송비정책조회.  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 출고지 배송비 정책 조회

출고지 배송비 정책 조회 합니다. 11번가 Seller Office 에서 수정 및 등록이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/getOutAddrBasiDlvCst/[addrSeq]/[mbAddrLocation]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소지 시퀀스 |
| mbAddrLocation | Enum | O | 국내외 구분 코드 → 01 : 국내 → 02 : 해외 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:addrBasiDlvCsts |  | O | ns2:addrBasiDlvCsts |
|  | dlvCst | String | O |  |
|  | ordBgnAmt | String | O |  |
|  | ordEndAmt | String | O |  |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 출고지조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=1691`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  출고지조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 출고지조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. Seller - 상품 - 출고지 조회

출고지를 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/getOutAddressInfo/[addrSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소지 시퀀스 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 해외출고지 등록

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6793`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  해외출고지 등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 해외출고지 등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 해외출고지등록

해외셀러의 해외출고지 등록을 위한 openapi

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/global/registerGlobalOutAddress

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O |  |  |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 수신자명 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대폰번호 |
|  | countryCd | String | O | 국가코드 |
|  | addr1 | String | O | Address1 |
|  | addr2 | String | O | Address2 |
|  | city | String | O | City |
|  | state | String | O | State |
|  | zipCode | String | O | 우편번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O |  |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddresss>
    <addr1>addr1 Text</addr1>
    <addr2>addr2 Text</addr2>
    <addrNm>test addrNm</addrNm>
    <addrSeq>3</addrSeq>
    <city>City Text</city>
    <countryCd>US</countryCd>
    <gnrlTlphnNo>111-2223-3333</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>test rcvrNm</rcvrNm>
    <state>State Text</state>
    <zipCode>09841234</zipCode>
    <ns2:result_message>SUCCESS</ns2:result_message>
  </ns2:inOutAddresss>
</ns2:inOutAddresss>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O |  |  |
|  | ns2:inOutAddresss |  | O |  |
|  | addr1 | String | O | Address1 |
|  | addr2 | String | O | Address2 |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소순번 조회시 사용 가능한 주소 시퀀스 |
|  | city | String | O | City |
|  | countryCd | String | O | 국가코드 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대폰번호 |
|  | rcvrNm | String | O | 수신인명 |
|  | state | String | O | State |
|  | zipCode | String | O | 우편번호 |
|  | ns2:result_message | String | O | SUCCESS 등록성공여부 메시지 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 해외출고지 수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6794`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  해외출고지 수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 해외출고지 수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 해외출고지수정

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/global/updateGlobalOutAddress

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| InOutAddress |  | O |  |  |
|  | addrNm | String | O | 주소명 |
|  | rcvrNm | String | O | 수신자명 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대폰번호 |
|  | countryCd | String | O | 국가코드 |
|  | addr1 | String | O | Address1 |
|  | addr2 | String | O | Address2 |
|  | city | String | O | City |
|  | state | String | O | State |
|  | zipCode | String | O | 우편번호 |
|  | addrSeq | String | O | 주소순번 수정시 필요한 key값 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O |  |  |
|  | ns2:result_message | String | O |  |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddress>
  <ns2:inOutAddress>
    <addr1>Address11</addr1>
    <addr2>Address22</addr2>
    <addrNm>oversea outaddress</addrNm>
    <addrSeq>1</addrSeq>
    <city>City mod</city>
    <countryCd>US</countryCd>
    <gnrlTlphnNo>[MASKED_PHONE]</gnrlTlphnNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>crewmate</rcvrNm>
    <state>State mod</state>
    <zipCode>22342a</zipCode>
    <ns2:result_message/>
  </ns2:inOutAddress>
</ns2:inOutAddress>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddress |  | O |  |  |
|  | ns2:inOutAddress |  | O |  |
|  | addr1 | String | O | Address1 |
|  | addr2 | String | O | Address2 |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소순번 |
|  | city | String | O | City |
|  | countryCd | String | O | 국가코드 |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | prtblTlphnNo | String | O | 휴대폰번호 |
|  | rcvrNm | String | O | 수신자명 |
|  | state | String | O | State |
|  | zipCode | String | O | 우편번호 |
|  | ns2:result_message | String | O | SUCCESS |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 해외출고지 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=43&apiSeq=6792`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  배송  해외출고지 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 배송   

           
 
- 공통 API 
- 상품  
- 배송 
- 해외출고지 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                                     

| 출고지주소조회 | 반품교환지주소조회 | 출고지조건부배송비 입력/수정 | 출고지조회 |
| --- | --- | --- | --- |
| 반품/교환지조회 | 출고지조건부배송비정책조회. | 출고지 등록(신규) | 반품/교환지 등록(신규) |
| 출고지 수정(신규) | 반품/교환지 수정(신규) | 발송마감 템플릿 조회 | 발송마감 템플릿 등록 |
| 발송마감 템플릿 수정 | 배송지연 공지 등록 | 배송지연 공지 해제 | 방문수령지조회 |
| 방문수령지등록 | 방문수령지수정 | 해외출고지 조회 | 해외출고지 등록 |
| 해외출고지 수정 |  |  |  |

     

## 1. 해외출고지조회

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/areaservice/global/getGlobalOutAddress/{addrSeq}

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| addrSeq | String | O | 주소시퀀스 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O |  |  |
|  | ns2:result_message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ns2:inOutAddresss>
  <ns2:inOutAddresss>
    <addr1>addr1 text</addr1>
    <addr2>addr2 text</addr2>
    <addrNm>oversea text</addrNm>
    <addrSeq>1</addrSeq>
    <city>city text</city>
    <gnrlTlphnNo>11112222</gnrlTlphnNo>
    <memNo>10000276</memNo>
    <prtblTlphnNo>[MASKED_PHONE]</prtblTlphnNo>
    <rcvrNm>rcvrNm text</rcvrNm>
    <state>state text</state>
    <zipCode>112341aaa</zipCode>
    <ns2:result_message>SUCCESS</ns2:result_message>
  </ns2:inOutAddresss>
</ns2:inOutAddresss>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:inOutAddresss |  | O | ns2:inOutAddresss |  |
|  | ns2:inOutAddresss |  | O | ns2:inOutAddresss |
|  | addr1 | String | O | Address1 |
|  | addr2 | String | O | Address2 |
|  | addrNm | String | O | 주소명 |
|  | addrSeq | String | O | 주소시퀀스 등록된 해외주소지를 찾는 key값 |
|  | city | String | O | City |
|  | gnrlTlphnNo | String | O | 일반전화번호 |
|  | memNo | String | O | 회원번호 |
|  | prtblTlphnNo | String | O | 휴대폰번호 |
|  | rcvrNm | String | O | 수신자명 수취인명 |
|  | state | String | O | State |
|  | zipCode | String | O | 우편번호 |
|  | ns2:result_message | String | O | SUCCESS result_message를 체크하여 주소시퀀스를 가져온다. |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품 옵션 수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1851`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품 옵션 수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품 옵션 수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 옵션 수정 / 표준옵션 수정

옵션/표준옵션을 수정할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/updateProductOption/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Request Parameter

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

## 5. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 OpenAPI Key 에 해당하는 유저가 없습니다. |

## 6. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
</>
```

## 7. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |
|  | String | O |  |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품 추가 구성상품 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1845`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품 추가 구성상품 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품 추가 구성상품 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 추가구성상품 조회

추가구성상품을 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/getProductComponent/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품 추가구성상품 수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1849`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품 추가구성상품 수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품 추가구성상품 수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 추가구성상품 수정

추가구성상품을 수정할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/updateProductComponent/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Request Parameter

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

## 5. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

## 6. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Product>
  <message>추가 구성 상품 내용이 수정되었습니다.</message>
</Product>
```

## 7. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Product |  | O | Product |  |
|  | message | String | O |  |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품 판매기간 연장

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1856`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품 판매기간 연장 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품 판매기간 연장  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품판매기간연장

고정가판매와 중고판매 상품의 판매기간을 수정할 경우 사용합니다. 기존에 등록된 상품 위에 수정된 데이터를 덮어쓰는 형태이므로, 기존의 데이터는 사라지고 수정되는 정보로 교체됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/sellterm/[prdNo]/[selPrdClfCd]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |
| selPrdClfCd | Enum | O | 판매기간 일자 최대 3년까지 등록 가능 → 0 : 설정안함 → 3 : 3일 → 5 : 5일 → 7 : 7일 → 15 : 15일 → 30 : 30일(1개월) → 60 : 60일(2개월) → 90 : 90일(3개월) → 120 : 120일(4개월) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>113214968</productNo>
  <message>판매기간이 연장되었습니다.</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비즈니스 성공 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품 판매기간 조회.

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1848`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품 판매기간 조회. 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품 판매기간 조회.  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품판매기간조회

상품의 판매기간을 조회할 경우 사용합니다. 조회일 기준 오늘 이후로 조회 가능하며 조회기간은 최대 7일(1주일) 입니다. 데이터 양이 많을 경우 출력 오류가 발생할 수 있으므로 limit는 가능한 작게 요청하시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/sellterm/

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| SearchProduct |  | O | SearchProduct |  |
|  | schBgnDt | String | O | 검색시작일 yyyyMMddHHmm. 날짜포맷: 년(4) 월(2) 일(2) 시(2) 분(2) |
|  | schEndDt | String | O | 검색종료일 yyyyMMddHHmm. 날짜포맷: 년(4) 월(2) 일(2) 시(2) 분(2) |
|  | limit | String | X | 목록갯수 데이터의 양이 많은 경우 출력하지 못할 수도 있습니다. |
|  | start | String | X | 검색된 목록의 가져올 시작 순번 |
|  | end | String | X | 검색된 목록의 가져올 마지막 순번 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| products |  | O | products |  |
|  | message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| products |  | O | products |  |
|  | message | String | O | 결과내용 |
|  | product |  | O | product |
|  | prdNo | String | O | 상품번호 |
|  | aplBgnDy | String | O | 판매시작일 |
|  | aplEndDy | String | O | 판매종료일 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품가격/즉시할인 수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1855`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품가격/즉시할인 수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품가격/즉시할인 수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품가격/즉시할인 수정

상품 정보 중 가격과 즉시할인 정보를 수정할 경우 사용합니다. 11번가와 협의하여 11번가의 쿠폰 또는 서비스이용료 조정이 적용된 상품의 경우, 판매자 기본즉시할인이 적용된 가격이 상향 되면 조정된 내용이 강제로 종료 됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/product/priceCoupon/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Request Parameter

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

## 5. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다 |

## 6. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>93322795</productNo>
  <message>상품 가격 및 기본즉시할인 정보가 정상적으로 수정 되었습니다. 상품번호 : 113214968</message>
  <resultCode>200</resultCode>
</ClientMessage>
```

## 7. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비즈니스 성공 |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품가격수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1752`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품가격수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품가격수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품 가격 수정

상품 정보 중 가격정보만 수정할 경우 사용합니다. 11번가와 협의하여 11번가의 쿠폰 또는 서비스이용료 조정이 적용된 상품의 경우, 판매자 기본즉시할인이 적용된 가격이 상향 되면 조정된 내용이 강제로 종료 됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/product/price/[prdNo]/[selPrc]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 수정할 상품번호 |
| selPrc | String | O | 상품가격 수정할 판매가격 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 에러내용 |
|  | resultCode | Enum | O | 에러코드 → 500 : 비지니스 Error → -1000 : 서버 점검중입니다. |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <productNo>113214968</productNo>
  <message>(상품번호:113214968)의 가격이 업데이트 되었습니다.</message>
  <resultCode>200</resultCode>
  <preSelPrc>4000</preSelPrc>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | productNo | String | O | 상품번호 |
|  | message | String | O | 결과내용 |
|  | resultCode | Enum | O | 결과코드 → 200 : 비즈니스 성공 |
|  | preSelPrc | String | O | 수정 전 판매가 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품상세설명 수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1850`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품상세설명 수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품상세설명 수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품상세 설명 수정

상품상세 설명을 수정 할수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/updateProductDetailCont/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductDetailCont |  | O | ProductDetailCont |  |
|  | prdDescContClob | String | O | 상품상세 컨텐츠 내용 |

## 5. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

## 6. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Product/>
```

## 7. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| Product | String | O | Product |
| message | String | O | 결과내용 |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품상세설명 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1846`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품상세설명 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품상세설명 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품상세 설명 조회

상품상세 설명을 조회할 수 있습니다. Seller Office에서 등록 및 수정이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/getProductDetailCont/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | 상품번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Products |  | O | Products |  |
|  | message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ProductDetailCont>
  <prdDescContClob>컨텐츠 수정</prdDescContClob>
</ProductDetailCont>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ProductDetailCont |  | O | ProductDetailCont |  |
|  | prdDescContClob | String | O | 상품상세 컨텐츠 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품수정/신규상품수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=1619`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  상품수정/신규상품수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 상품수정/신규상품수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. Seller - 상품 - 상품수정/신규상품수정

API 상품수정/신규상품수정 서비스입니다. 각각의 Element에 유의해서 상품수정을 해주세요. 초기 개발시에는 반드시 Seller Office 상품등록과 병행해서 개발진행해주세요.

상품수정은 기존에 등록된 상품위에 수정될 데이터를 덮어쓰는 형태입니다. 기존 데이터는 사라지고 수정되는 정보로 교체됩니다. 수정시에도 등록처럼 XML 전문을 입력하셔야합니다. 상품수정은 Method Type 이 PUT 타입입니다. 상품등록과 Method Type 이 다르니 유의해주세요. API KEY 는 HttpHeaders 에서 읽어드립니다. 반드시 header에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요. XML 데이타는 InputStream 에서 읽어드립니다. 반드시 body에 실어 주셔야합니다. 하단 샘플코드를 참조해주세요.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/prodservices/product/[prdNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| prdNo | String | O | product number |

## 4. Request Parameter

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

## 5. 예제 (Sample Code)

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

## 6. Auth Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| AuthMessage |  | O | ` 2011년 4월 8일 부터 인증 실패시 |  |
|  | resultCode | Enum | O | 에러코드 → 100 : OpenAPI Key가 누락되었습니다. → 200 : OpenAPI Key 에 해당하는 사용자 정보가 존재하지 않습니다. → 300 : SellerAPI 사용이 불가합니다. SellerAPI 사용시 승인이 필요합니다. |
|  | resultMessage | String | O | 에러내용 |

## 7. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <message>상품등록이 정상적으로 진행 되었습니다. 상품번호 : 52844137</message>
  <productNo>52844137</productNo>
  <resultCode>200/210</resultCode>
</ClientMessage>
```

## 8. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | message | String | O | 출력 결과 메시지 에러는 모두 메시지로 처리 됩니다. 메시지를 꼭 확인해 주세요. |
|  | productNo | String | O | 상품번호 상품등록시 11번가 상품코드가 발급됩니다. |
|  | resultCode | Enum | O | 결과코드 성공 - 일반상품 : 200 / 신규상품 : 210 * 11번가 신규상품 정책에 위배되는 수정 발생시 수정 오류 발생합니다. → 200 : 성공 → 500 : 에러 상품등록실패 : 교환반품 안내는 반드시 입력하셔야 합니다. 상품등록실패 : 1번째 옵션값1[Black Dandelion White/Men&#39;s 7]을 확인 하십시오. 특수 문자[&#39;,",%,&,<,>,#,†]는 입력할 수 없습니다. 상품등록실패 : Image URL 의 소스의 Content-Type이 이미지가 아니거나, gif/jpg/jpeg 가 아닙니다. Header[Content-Type:text/html; charset=iso-8859-1] 상품등록실패 : 상품홍보문구는 28바이트 초과하여 입력하실 수 없습니다. |

## 9. Links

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

## 10. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 실재고체크를 통한 옵션품절 리스트 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=81&apiSeq=6732`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  상품  상품관리  실재고체크를 통한 옵션품절 리스트 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 상품 > 상품관리   

           
 
- 공통 API 
- 상품  
- 상품관리 
- 실재고체크를 통한 옵션품절 리스트 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                          

| 상품등록/신규상품등록 | 상품수정/신규상품수정 | 상품가격수정 | 상품 추가 구성상품 조회 |
| --- | --- | --- | --- |
| 상품상세설명 조회 | 상품 판매기간 조회. | 상품 추가구성상품 수정 | 상품상세설명 수정 |
| 상품 옵션 수정 | 상품가격/즉시할인 수정 | 상품 판매기간 연장 | 실재고체크를 통한 옵션품절 리스트 조회 |

     

## 1. 실재고체크를 통한 옵션품절 리스트 조회

실시간재고체크 사용하는 셀러 대상 응답 결과를 통해 재고품절/주문가능수량부족으로 리턴되어 품절처리된 11번가 상품 옵션 리스트 조회

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

/rest/prodservices/getRealTimeCheckSoldOutOpt/{startDt}/{endDt}

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startDt | String | O | 조회 시작 일자 (ex: YYYYMMDDHH24MI / 최근 3개월치만 검색해 주세요) |
| endDt | String | O | 조회 종료 일자 (ex: YYYYMMDDHH24MI / 최근 3개월치만 검색해 주세요) |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 결제대기 내역

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=1728`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  결제완료  결제대기 내역 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 결제완료   

           
 
- 공통 API 
- 주문  
- 결제완료 
- 결제대기 내역  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 발주확인할내역(주문번호별 결제완료_목록조회) | 결제대기 내역 | 배송지 입력대기 목록 요청 | 발주확인할내역(기간별 결제완료_목록조회) |
| --- | --- | --- | --- |
| 오늘발송 요청내역 (결제완료 목록조회) | 발송기한경과 요청내역 (결제완료 목록조회) |  |  |

     

## 1. Seller - 주문 - 결제대기 내역 (입금대기 목록조회)

조회 기간은 최대 7일(1주일)입니다. 무통장 입금 주문이 완료되어 결제를 기다리는 주문상품입니다.(예약상품 무통장 입금 주문건 포함)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/standby/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3102 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3103 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송기한경과 요청내역 (결제완료 목록조회)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=6743`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  결제완료  발송기한경과 요청내역 (결제완료 목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 결제완료   

           
 
- 공통 API 
- 주문  
- 결제완료 
- 발송기한경과 요청내역 (결제완료 목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 발주확인할내역(주문번호별 결제완료_목록조회) | 결제대기 내역 | 배송지 입력대기 목록 요청 | 발주확인할내역(기간별 결제완료_목록조회) |
| --- | --- | --- | --- |
| 오늘발송 요청내역 (결제완료 목록조회) | 발송기한경과 요청내역 (결제완료 목록조회) |  |  |

     

## 1. 발송기한경과 요청내역 (결제완료 목록조회)

- 중요 : 발주확인할 내역 (기간별 결제완료 목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일기준 발송처리기한 경과된 주문건 모두 조회됩니다. 설정한 발송예정일 기준에 발송처리를 하지 못한 주문건입니다. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 최대한 빨리 발송처리를 진행해주시고 만약 빠른 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 품절취소를 진행해주세요. 발송기한 경과된 주문은 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/delaydelivery/completes

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3103 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3105 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발주확인할내역(기간별 결제완료_목록조회)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=1876`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  결제완료  발주확인할내역(기간별 결제완료_목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 결제완료   

           
 
- 공통 API 
- 주문  
- 결제완료 
- 발주확인할내역(기간별 결제완료_목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 발주확인할내역(주문번호별 결제완료_목록조회) | 결제대기 내역 | 배송지 입력대기 목록 요청 | 발주확인할내역(기간별 결제완료_목록조회) |
| --- | --- | --- | --- |
| 오늘발송 요청내역 (결제완료 목록조회) | 발송기한경과 요청내역 (결제완료 목록조회) |  |  |

     

## 1. Seller - 주문 - 발주확인할 내역 (결재완료 목록조회)

조회 기간은 최대 7일(1주일)입니다. 결제완료되어 발송을 기다리는 주문상품입니다. 상품재고, 묶음배송상품, 추가구성상품 등을 확인하시고 발송가능한 상품이면 [발주확인] 처리하십시오. [발주확인]된 주문에 대해서는 구매자가 임의로 주문을 취소하거나, 배송지정보를 변경할 수 없습니다. 단, [발주확인] 이후 주문취소는 구매자가 주문 취소요청을 하고 판매자의 취소승인을 통해 진행됩니다. ‘취소/반품/교환 > 취소관리’에서 취소요청 주문을 확인해주십시오. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다. 최대 3,000건까지 조회 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/complete/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3103 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3105 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 배송지 입력대기 목록 요청

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=1800`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  결제완료  배송지 입력대기 목록 요청 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 결제완료   

           
 
- 공통 API 
- 주문  
- 결제완료 
- 배송지 입력대기 목록 요청  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 발주확인할내역(주문번호별 결제완료_목록조회) | 결제대기 내역 | 배송지 입력대기 목록 요청 | 발주확인할내역(기간별 결제완료_목록조회) |
| --- | --- | --- | --- |
| 오늘발송 요청내역 (결제완료 목록조회) | 발송기한경과 요청내역 (결제완료 목록조회) |  |  |

     

## 1. Seller - 주문 - 배송지 입력대기 목록조회

조회 기간은 최대 7일(1주일)입니다. 선물하기 결제가 완료되어 배송지 입력을 기다리는 상품입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/delvplacestandby/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3102 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3103 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 오늘발송 요청내역 (결제완료 목록조회)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=110&apiSeq=6741`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  결제완료  오늘발송 요청내역 (결제완료 목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 결제완료   

           
 
- 공통 API 
- 주문  
- 결제완료 
- 오늘발송 요청내역 (결제완료 목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 발주확인할내역(주문번호별 결제완료_목록조회) | 결제대기 내역 | 배송지 입력대기 목록 요청 | 발주확인할내역(기간별 결제완료_목록조회) |
| --- | --- | --- | --- |
| 오늘발송 요청내역 (결제완료 목록조회) | 발송기한경과 요청내역 (결제완료 목록조회) |  |  |

     

## 1. 오늘발송 요청내역 (결제완료 목록조회)

- 중요 : 발주확인할 내역 (기간별 결제완료 목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일로 자동 셋팅됩니다. 오늘내로 반드시 발송처리 해야 할 주문상품입니다. 설정한 발송예정일 기준으로 오늘까지 발송처리가 안된 주문건이오니, 반드시 오늘내로 발송처리 해주세요. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 만약 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 고객안내 후 품절취소를 진행해주세요. 이를 위반할 경우 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/todaydelivery/completes

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3103 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3104 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3105 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송기한경과 요청내역 (배송준비중 목록조회)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=6744`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발주처리  발송기한경과 요청내역 (배송준비중 목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발주처리   

           
 
- 공통 API 
- 주문  
- 발주처리 
- 발송기한경과 요청내역 (배송준비중 목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 발주확인처리 | 발송처리할_내역(배송준비중_목록조회) | 발송지연안내 처리 | 오늘발송 요청내역 (배송준비중 목록조회) |
| --- | --- | --- | --- |
| 발송기한경과 요청내역 (배송준비중 목록조회) |  |  |  |

     

## 1. 발송기한경과 요청내역 (배송준비중 목록조회)

- 중요 : 발송처리할 내역 (배송준비중_목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일기준 발송처리기한 경과된 주문건 모두 조회되며, 설정한 발송예정일 기준에 발송처리를 하지 못한 주문건입니다. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 최대한 빨리 발송처리를 진행해주시고 만약 빠른 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 품절취소를 진행해주세요. 발송기한 경과된 주문은 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/delaydelivery/packagings

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3303 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3304 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3305 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송지연안내 처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=6728`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발주처리  발송지연안내 처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발주처리   

           
 
- 공통 API 
- 주문  
- 발주처리 
- 발송지연안내 처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 발주확인처리 | 발송처리할_내역(배송준비중_목록조회) | 발송지연안내 처리 | 오늘발송 요청내역 (배송준비중 목록조회) |
| --- | --- | --- | --- |
| 발송기한경과 요청내역 (배송준비중 목록조회) |  |  |  |

     

## 1. 발송지연안내 처리

발송지연안내는 결제완료, 배송준비중 상태일때만 발송 가능합니다. 발송지연 안내시 구매자에게 Email과 SMS로 안내가 됩니다. 예상발송일까지 발송지연에 따른 페널티는 부과되지 않습니다. 단, 예상발송일을 경과하게 되면 페널티가 부과될 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/deliveryDelayGuide

## 3. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| DeliveryDelayGuideRequest |  | O | DeliveryDelayGuideRequest |  |
|  | ordNo | String | O | 주문번호 |
|  | dlvNo | String | O | 배송번호 |
|  | delaySendDt | String | O | 예상발송일 |
|  | delaySendRsnCd | Enum | O | 발송지연사유 → 01 : 단기 재고 부족 → 02 : 주문폭주로 인한 작업지연 → 03 : 주문제작 시간이 필요 → 04 : 고객 요청 → 05 : 기타 |
|  | delaySendRsn | String | O | 상세사유 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -28001 : 판매자 번호를 알 수 없습니다. → -28301 : 주문번호가 올바르지 않습니다. → -28302 : 배송번호가 올바르지 않습니다. → -28303 : 예약발송일 값이 올바르지 않습니다 . → -28304 : 발송지연사유 값이 올바르지 않습니다. → -28305 : 상세사유 값이 올바르지 않습니다. → -28306 : 예약발송일은 최대 D+30일까지 가능합니다. → -28307 : 상세사유 값은 20~300Byte 사이로 입력해 주세요. → -28311 : 발송지연 요청 조건에 만족하지 않습니다. 요청 조건을 확인해 주세요. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송처리할_내역(배송준비중_목록조회)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=1635`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발주처리  발송처리할_내역(배송준비중_목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발주처리   

           
 
- 공통 API 
- 주문  
- 발주처리 
- 발송처리할_내역(배송준비중_목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 발주확인처리 | 발송처리할_내역(배송준비중_목록조회) | 발송지연안내 처리 | 오늘발송 요청내역 (배송준비중 목록조회) |
| --- | --- | --- | --- |
| 발송기한경과 요청내역 (배송준비중 목록조회) |  |  |  |

     

## 1. Seller - 주문 - 발송처리할 내역 (배송준비중 목록조회)

조회 기간은 최대 7일(1주일)입니다. 발주확인이 완료된 주문입니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

- 최대 3,000건까지 조회 가능합니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/packaging/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3303 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3304 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3305 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 오늘발송 요청내역 (배송준비중 목록조회)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=111&apiSeq=6742`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발주처리  오늘발송 요청내역 (배송준비중 목록조회) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발주처리   

           
 
- 공통 API 
- 주문  
- 발주처리 
- 오늘발송 요청내역 (배송준비중 목록조회)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 발주확인처리 | 발송처리할_내역(배송준비중_목록조회) | 발송지연안내 처리 | 오늘발송 요청내역 (배송준비중 목록조회) |
| --- | --- | --- | --- |
| 발송기한경과 요청내역 (배송준비중 목록조회) |  |  |  |

     

## 1. 오늘발송 요청내역 (배송준비중 목록조회)

- 중요 : 발송처리할 내역 (배송준비중_목록조회) API와 컬럼값이 동일합니다. 맨아래 2개 컬럼값 (dlvSndDue 발송마감일자, delaySendDt 발송예정일자)만 추가되었으니 개발하실때 참고부탁드립니다. 조회기간은 당일로 자동 셋팅되며, 오늘내로 반드시 발송처리 해야 할 주문상품입니다. 설정한 발송예정일 기준으로 오늘까지 발송처리가 안된 주문건이오니, 반드시 오늘내로 발송처리 해주세요. (발송예정일 미설정 상품은 일괄 주문 후 2일내 발송으로 인지) 만약 발송처리가 어렵다면 고객에게 발송지연안내를 해주시거나 고객안내 후 품절취소를 진행해주세요. 이를 위반할 경우 판매자 동의없이 고객직권 취소가 가능함을 안내드립니다.
다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/todaydelivery/packagings

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3303 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3304 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3305 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# SMS 재전송(11번가)API

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=2044`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  SMS 재전송(11번가)API 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- SMS 재전송(11번가)API  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

            Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# SMS전송상품 배송완료

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=2045`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  SMS전송상품 배송완료 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- SMS전송상품 배송완료  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

            Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 발송처리(배송중_처리)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=1888`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  발송처리(배송중_처리) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- 발송처리(배송중_처리)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

     

## 1. Seller - 주문 - 발송처리 (배송중 처리)

발송처리할 내역에서 읽어온 주문을 발송처리 할 수 있습니다. 배송주체가 "업체배송"인 주문만 해당 API를 이용하셔야 합니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/reqdelivery/[sendDt]/[dlvMthdCd]/[dlvEtprsCd]/[invcNo]/[dlvNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sendDt | String | O | 보낸일자 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 (배송업체와 송장번호는 null을 입력) |
| dlvEtprsCd | Enum | O | 배송업체 null : 배송방식이 05(배송없음)일 때 null을 입력 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 카카오T 당일배송 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 → 00131 : 큐브플로우 → 00133 : 딜리박스 → 00134 : 위니온로직스 → 00135 : 딜리래빗 → 00136 : 풀무원샘물 → 00137 : 티에스지로지스 → 00138 : 든든택배 → 00139 : 모든로지스 → 00140 : 에스더쉬핑 → 00141 : 제이더블유티엔엘 → 00142 : 벤더피아 → 00143 : 한샘 → 00144 : JCLS → 00145 : 지케이글로벌 → 00146 : 서림물류 → 00147 : 비알씨에이치 → 00148 : 신세계까사 → 00149 : 발렉스 → 00151 : 반얀로지스틱스 → 00152 : 컬리넥스트마일 |
| invcNo | String | O | 송장번호 null : 배송방식이 05(배송없음)일 때 null을 입력 |
| dlvNo | String | O | 배송번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사 코드가 다른 택배사이거나, 송장번호가 잘못된 경우입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 이미 다른 주문번호에 사용된 송장번호 입니다. 송장번호를 다시 한번 확인하시고 호출해주세요. 정상적인 송장번호인 경우에는 판매자 센터로 연락주세요. → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요. 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3313 : 해당 배송번호의 주문상태가 이미 변경 되었습니다. 변경된 상태 : (취소처리중, 취소완료, 반품완료, 배송중 등등) 설명 - 요청하신 배송번호의 해당 하는 상품들이 이미 다른 상태로 변경되어서 발송처리할 목록이 없는 상태 입니다. 해당 배송번호에 해당 하는 상품상태가 어떤 상태로 변경되 되었는지 표시 되니 참고 하시기 바랍니다. 해당 배송번호의 주문번호로 취소신청, 발송완료 내역, 반품관리 된 내역을 요청하셔서 비교해 보시고, 각 해당 메뉴 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 7. Links

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 이름 / (Name) | 링크 / (Link) |
| --- | --- |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 방문배송완료 처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=7052`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  방문배송완료 처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- 방문배송완료 처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

     

## 1. Seller - 주문 - 방문발송처리 (배송완료 처리)

방문수령주문에 대하여 발송처리와 배송완료처리를 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/visitdlvend/[dlvNo]/[ordNo]/[visitDlvCertCode]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| dlvNo | String | O | 배송번호 |
| ordNo | String | O | 주문번호 |
| visitDlvCertCode | String | O | 방문수령인증번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| n2:orders |  | O | n2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → -1001 : 방문수령인증코드가 유효하지 않습니다. 다시 한 번 확인해주세요. → -1002 : 방문수령인증코드가 유효하지 않습니다. 다시 한 번 확인해주세요. → -1 : 비지니스 Error |
|  | ns2:result_text | String | O | 결과메시지 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| n2:orders |  | O | n2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 1 : 성공 |
|  | ns2:result_text | String | O | 결과내용 |
|  | ns2:order |  | X | ns2:order |
|  | ordNo | String | X | 주문번호 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 수량 분리발송처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=6791`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  수량 분리발송처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- 수량 분리발송처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

     

## 1. 수량 분리발송처리 (1개의 주문상품 여러개 나눠서 송장등록 가능)

발송처리할 내역에서 읽어온 주문 중, 1개의 주문상품의 여러개의 송장으로 발송처리 해야할경우 해당API를 이용해주세요.

배송주체가 "업체배송"인 주문만 해당 API를 이용하셔야 합니다. 배송방법 및 송장번호를 입력하시고 [발송완료] 처리를 하시면 발송내용이 구매자에게 안내 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다. 품절 등 판매자 귀책사유로 인한 [판매불가] 처리시에는 ‘판매거부’로 간주되어 판매자의 신용점수가 1점 차감됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}/{dlvQty}/{ordNo}/{ordPrdSeq}/{invcAddData}

## 3. Path Parameter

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

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사코드가 다른 택배사 이거나, 송장번호가 잘못된 경우 입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해 주세요 → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3321 : 전세계배송 주문 중 중문11번가 주문건은 부분발송처리가 불가능합니다. → -3215 : 개인통관고유부호 미입력으로 처리가 불가합니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 판매불가처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=112&apiSeq=1638`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  발송처리  판매불가처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 발송처리   

           
 
- 공통 API 
- 주문  
- 발송처리 
- 판매불가처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 부분발송처리 | 판매불가처리 | 발송처리(배송중_처리) | SMS 재전송(11번가)API |
| --- | --- | --- | --- |
| SMS전송상품 배송완료 | e쿠폰 상태 변경 | 수량 분리발송처리 | 방문배송완료 처리 |

     

## 1. Seller - 주문 - 판매불가처리 (판매거부처리)

발주확인할 내역과 발송처리할 내역에서의 판매불가처리를 하나로 합쳐졌습니다.

발주확인할 내역에서 읽어온 주문을 판매불가처리 할 수 있습니다. 다음 내용을 입력하시고 [판매불가 일괄 처리]를 클릭해주십시오. 선택한 주문에 대해, 아래 입력 내용이 일괄 반영됩니다. 판매불가처리는 이메일,전화통화 등으로 구매자의 동의를 얻은 후 진행해주세요. 구매자의 동의없이 판매불가처리를 하여 발생하는 구매자의 불만사항에 대해서는 11번가가 책임지지않습니다.

발송처리할 내역에서 읽어온 주문을 판매불가처리 할 수 있습니다. 구매자의 취소요청시 ‘고객변심’ 사유를 선택하면 신용점수 차감 없이 직접 취소처리를 할 수 있습니다. ‘배송지연예상, 품절 등’에 의한 판매자귀책 사유의 판매불가시 신용점수가 -1점 처리 됩니다. 구매자와 협의없이 악의적인 목적으로 취소처리가 되면 신용점수 -5점 처리되고, 고객센터로부터 제재를 받을 수 있습니다. 주문번호별로 처리하시려는 상품(옵션)의 수량 선택 후 판매불가처리 완료를 하시면 구매자에게 판매자대행의 처리결과가 e메일과 SMS로 즉시 안내됩니다. 취소완료시 구매자가 주문 시에 사용하신 제휴포인트는 포인트로 환불되고, 신용카드로 주문/결제하신 경우 카드사에 따라 취소 상품의 부분취소가 불가능할 수 있으니 이 경우에는 잔여상품에 대해 재결제를 하도록 반드시 안내해주시기 바랍니다. 묶음배송상품이 부분취소 되어 추가배송비가 발생하면 구매자 환불금액에서 배송비를 제외하고 환불하여 구매자에게 별도의 배송비를 받으실 필요가 없습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/claimservice/reqrejectorder/[ordNo]/[ordPrdSeq]/[ordCnRsnCd]/[ordCnDtlsRsn]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordCnRsnCd | Enum | O | 배송업체 → 06 : 배송 지연 예상 → 07 : 상품/가격 정보 잘못 입력 → 08 : 상품 품절(전체옵션) → 09 : 옵션 품절(해당옵션) → 10 : 고객변심 → 99 : 기타 |
| ordCnDtlsRsn | String | O | 사유 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문 상세번호를 알 수 없습니다. → -21004 : 판매불가 처리 가능한 주문이 아닙니다(1). → -21005 : 판매불가 처리 가능한 주문이 아닙니다(2) → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 배송완료내역

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=1727`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  완료조회  배송완료내역 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 완료조회   

           
 
- 공통 API 
- 주문  
- 완료조회 
- 배송완료내역  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 판매완료내역 | 배송완료내역 | 상품미도착 조회 | 상품미도착 처리 |
| --- | --- | --- | --- |
| 배송중내역 |  |  |  |

     

## 1. Seller - 주문 - 배송완료 내역

조회 기간은 최대 7일(1주일)입니다. 배송완료 주문만을 조회하실 수 있습니다. 배송완료 상태에서 7일(영업일기준)이 경과할 때까지 수취확인이 되지 않을 경우, 시스템을 통해 자동수취확인이 이루어지며 그 이후엔 해당 API에는 데이터가 나타나지 않습니다. 배송완료 상태에서 구매자가 수취확인을 눌렀을 경우, 바로 수취확인이 이루어지며 그 이후엔 해당 API에는 데이터가 나타나지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/dlvcompleted/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3902 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3903 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3904 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 배송중내역

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=6897`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  완료조회  배송중내역 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 완료조회   

           
 
- 공통 API 
- 주문  
- 완료조회 
- 배송중내역  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 판매완료내역 | 배송완료내역 | 상품미도착 조회 | 상품미도착 처리 |
| --- | --- | --- | --- |
| 배송중내역 |  |  |  |

     

## 1. Seller - 주문 - 배송중 내역

조회 기간은 최대 7일(1주일)입니다. 배송중 주문만을 조회하실 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/shipping/{startTime}/{endTime}

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)주문/클레임 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3902 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - start_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3903 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24:MI&#39;)이 올바르지 않습니다. 설명 - end_dt 조회기간의 데이터 포멧 문제 예)201005041400 → -3904 : 최대 조회기간은 일주일 입니다. 설명 - end_dt - start_dt 의 값이 8일 이상일 경우 입니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품미도착 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=6733`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  완료조회  상품미도착 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 완료조회   

           
 
- 공통 API 
- 주문  
- 완료조회 
- 상품미도착 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 판매완료내역 | 배송완료내역 | 상품미도착 조회 | 상품미도착 처리 |
| --- | --- | --- | --- |
| 배송중내역 |  |  |  |

     

## 1. 상품미도착내역

상품 미도착 내역 조회

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter, Query Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/nondeliverys/nondeliverylist/[shDateType]/[shDateFrom]/[shDateTo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| shDateType | Enum | O | 검색 기간 구분 → 01 : 결제완료일 → 02 : 발주확인일 → 03 : 발송처리일 |
| shDateFrom | String | O | 검색 시작일 |
| shDateTo | String | O | 검색 종료일 |

## 4. Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| query | String | X | 검색 조건 -검색 조건 추가시 shBuyerType=02,shBuyerText=abcd,shNonDlvStat=101,shRsnCode=101 와 같은 포맷으로 값 설정 후 인코딩 하여 보냄 |
| limit | String | X | 목록 최대 갯수 |
| start | String | X | 이전 페이지 마지막 로우 값 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 상품미도착 처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=113&apiSeq=6734`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  완료조회  상품미도착 처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 완료조회   

           
 
- 공통 API 
- 주문  
- 완료조회 
- 상품미도착 처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 판매완료내역 | 배송완료내역 | 상품미도착 조회 | 상품미도착 처리 |
| --- | --- | --- | --- |
| 배송중내역 |  |  |  |

     

## 1. 상품미도착처리

상품미도착처리

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

## 2. URL

https://api.11st.co.kr/rest/nondeliverys/nondeliverystatus/[ordNo]/[ordPrdSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

## 4. Request Parameter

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

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<Result>
  <resultCode>0</resultCode>
  <resultMessage>상품미도착 처리 완료되었습니다.</resultMessage>
</Result>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| Result |  | O | Result |  |
|  | resultCode | Enum | O | 응답코드 → 0 : 상품 미도착 처리가 정상적으로 처리 되거나 이미 처리된 건에 대해서 재요청이 왔을때 → -1 : 시스템 오류 → 400 : 잘못된 요청정보 → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | resultMessage | String | O | 응답메세지 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 입고완료 처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=114&apiSeq=1773`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  예약판매  입고완료 처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 예약판매   

           
 
- 공통 API 
- 주문  
- 예약판매 
- 입고완료 처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 예약판매목록조회 | 입고완료 처리 |
| --- | --- |

     

## 1. Seller - 주문 - 입고완료처리

예약판매 내역에서 읽어온 주문을 입고완료처리 할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/ordservices/saleconfirm/[ordNo]/[ordPrdSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | → 0 : 성공 → -1 : 이미 입고완료 처리 되었거나 , 입고완료 처리할 건이 없습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O |  |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 주문번호별 배송정보 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=115&apiSeq=1774`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  주문  조회  주문번호별 배송정보 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 주문 > 조회   

           
 
- 공통 API 
- 주문  
- 조회 
- 주문번호별 배송정보 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.             

| 주문별 상태조회 | 주문번호별 배송정보 조회 |
| --- | --- |

     

## 1. Seller - 주문 - 주문번호별 주문상태 조회

주문번호별 주문상태 리스트를 불러 옵니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/orderlistall/[ordNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문버호 여러개일 경우 쉼표로 구분(공백 있음 안됨) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 주문목록을 알 수 없습니다. → -28003 : 주문번호의 갯수는 최대 100개 까지만 가능 합니다. → -28005 : 올바른 판매자가 아닙니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 구매확정후직권취소목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1726`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  구매확정후직권취소목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 구매확정후직권취소목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 구매확정후직권취소 목록조회

구매확정후직권취소한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/officecancellist/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 주문취소 거부처리(책임사유 오류)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1745`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  주문취소 거부처리(책임사유 오류) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 주문취소 거부처리(책임사유 오류)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 주문취소 거부처리(책임사유 오류)

접수된 취소요청 주문중 이미 배송하였거나 특별한 사유로 인하여 주문취소 처리가 불가한 경우 취소 거부 처리를 합니다. 해당 유형은 결제완료 상태에서 구매자가 판매자귀책으로 취소 신청을 하는 경우 취소 불가 처리 하는 기능 입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/cancelreqrejectNEW/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]/[ordCnRefsRsnCd]/[ordCnReqRsn]

## 3. Path Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -23001 : 판매자 번호를 알 수 없습니다. → -23002 : 주문취소 상세번호를 알 수 없습니다. → -23003 : 발송일을 알 수 없습니다. → -23004 : 배송방식 코드가 잘못되었습니다. → -23005 : 송장번호가 10자리 이하입니다. 다시 입력 해주세요. → -23006 : 택배업체를 알 수 없습니다. → -23007 : 취소신청 정보를 알 수 없습니다. → -23008 : 취소거부 처리시 오류가 발생 했습니다. → -23009 : 해외배송 상품은 취소거부할 수 없습니다. → -24001 : 취소요청 불가사유를 알 수 없습니다. → -24002 : 취소요청 불가상세사유를 알 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소거부처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1641`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  취소거부처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 취소거부처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 주문취소 거부처리

접수된 취소요청 주문중 이미 배송하였거나 특별한 사유로 인하여 주문취소 처리가 불가한 경우 취소 거부 처리를 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/cancelreqreject/[ordNo]/[ordPrdSeq]/[ordPrdCnSeq]/[dlvMthdCd]/[sendDt]/[dlvEtprsCd]/[invcNo]

## 3. Path Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -23001 : 판매자 번호를 알 수 없습니다. → -23002 : 주문취소 상세번호를 알 수 없습니다. → -23003 : 발송일을 알 수 없습니다. → -23004 : 배송방식 코드가 잘못되었습니다. → -23005 : 송장번호가 10자리 이하입니다. 다시 입력 해주세요. → -23006 : 택배업체를 알 수 없습니다. → -23007 : 취소신청 정보를 알 수 없습니다. → -23008 : 취소거부 처리시 오류가 발생 했습니다. → -23009 : 해외배송 상품은 취소거부할 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소승인처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1640`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  취소승인처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 취소승인처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 주문취소 승인처리

구매자의 주문 취소 요청을 승인 처리 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/cancelreqconf/[ordPrdCnSeq]/[ordNo]/[ordPrdSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordPrdCnSeq | String | O | 클레임번호 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -22001 : 판매자 번호를 알 수 없습니다. → -22002 : 주문 번호를 알 수 없습니다. → -22003 : 주문 상세번호를 알 수 없습니다. → -22004 : 주문취소 상세번호를 알 수 없습니다 → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소신청목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1639`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  취소신청목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 취소신청목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 주문취소 요청 목록조회

구매자가 주문 취소 요청한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/cancelorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소완료목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1642`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  취소완료목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 취소완료목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 주문취소 완료 목록조회

주문 취소 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/canceledorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 취소철회완료목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=48&apiSeq=1724`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  취소처리  취소철회완료목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 취소처리   

           
 
- 공통 API 
- 취소교환반품  
- 취소처리 
- 취소철회완료목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 판매불가처리 | 취소신청목록조회 | 취소승인처리 | 취소거부처리 |
| --- | --- | --- | --- |
| 취소완료목록조회 | 취소철회완료목록조회 | 구매확정후직권취소목록조회 | 주문취소 거부처리(책임사유 오류) |

     

## 1. Seller - 취소/반품/교환 - 주문취소철회 완료 목록조회

주문 취소철회 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -28001 : 판매자 번호를 알 수 없습니다. → -28002 : 취소목록을 알 수 없습니다. → -28003 : 조회시작일을 알 수 없습니다. → -28004 : 조회종료일을 알 수 없습니다. → -28005 : 올바른 판매자가 아닙니다. → -28006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -28008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 교환거부처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1650`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  교환처리  교환거부처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 교환처리   

           
 
- 공통 API 
- 취소교환반품  
- 교환처리 
- 교환거부처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 교환신청목록조회 | 교환승인처리 | 교환거부처리 | 교환완료목록조회 |
| --- | --- | --- | --- |
| 교환철회목록조회 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 교환 거부처리

구매자의 교환 요청을 거부 처리 합니다. 입력된 사유 내용은 고객에게 SMS, 이메일로 발송됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/exchangereqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqSeq | String | O | 클레임번호 |
| refsRsnCd | Enum | O | 사유코드 → 201 : 교환 상품 미입고 → 202 : 고객 교환신청 철회 대행 → 203 : 교환 불가 상품 → 204 : 기타 |
| refsRsn | String | O | 사유 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -26001 : 판매자 번호를 알 수 없습니다. → -26002 : 주문번호를 알 수 없습니다. → -26003 : 주문상세번호를 알 수 없습니다 → -26004 : 클레임 번호를 알 수 없습니다. → -26005 : 교환 정보를 찾을수 없습니다. → -26006 : 교환신청 상태가 아니어서 교환접수거부를 할 수 없습니다. → -26007 : 해외배송 상품은 교환접수거부를 할 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 교환승인처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1649`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  교환처리  교환승인처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 교환처리   

           
 
- 공통 API 
- 취소교환반품  
- 교환처리 
- 교환승인처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 교환신청목록조회 | 교환승인처리 | 교환거부처리 | 교환완료목록조회 |
| --- | --- | --- | --- |
| 교환철회목록조회 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 교환 승인처리

구매자의 교환 요청을 승인 처리 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/exchangereqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]/[dlvEtprsCd]/[invcNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| clmReqSeq | String | O | 클레임번호 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| dlvEtprsCd | Enum | O | 택배사 코드 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
| invcNo | String | O | 송장번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -27001 : 판매자 번호를 알 수 없습니다. → -27002 : 주문번호를 알 수 없습니다. → -27003 : 주문상세번호를 알 수 없습니다 → -27004 : 클레임 번호를 알 수 없습니다. → -27005 : 배송방식 코드가 잘못되었습니다. → -27006 : 택배업체를 알 수 없습니다. → -27007 : 교환 정보를 찾을수 없습니다. → -27008 : 교환신청 상태가 아니어서 교환완료를 할 수 없습니다. → -27009 : 해외배송 상품은 교환완료를 할 수 없습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 교환완료목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1651`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  교환처리  교환완료목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 교환처리   

           
 
- 공통 API 
- 취소교환반품  
- 교환처리 
- 교환완료목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 교환신청목록조회 | 교환승인처리 | 교환거부처리 | 교환완료목록조회 |
| --- | --- | --- | --- |
| 교환철회목록조회 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 교환 완료 목록조회

반품 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/exchangedorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 교환철회목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=49&apiSeq=1652`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  교환처리  교환철회목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 교환처리   

           
 
- 공통 API 
- 취소교환반품  
- 교환처리 
- 교환철회목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                 

| 교환신청목록조회 | 교환승인처리 | 교환거부처리 | 교환완료목록조회 |
| --- | --- | --- | --- |
| 교환철회목록조회 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 교환 철회 목록조회

구매자가 교환 요청을 한 상태에서 교환 요청을 취소한 교환철회 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/retractexcorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품거부처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1645`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품거부처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품거부처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품 거부처리

구매자의 반품 요청을 거부 처리 합니다. 입력된 사유 내용은 고객에게 SMS, 이메일로 발송됩니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/returnreqreject/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[refsRsnCd]/[refsRsn]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| ordPrdCnSeq | String | O | 클레임번호 |
| refsRsnCd | Enum | O | 사유코드 → 101 : 반품 상품 미입고 → 102 : 고객 반품신청 철회 대행 → 103 : 반품 불가 상품 → 104 : 기타 |
| refsRsn | String | O | 사유 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -25001 : 판매자 번호를 알 수 없습니다. → -25002 : 주문번호를 알 수 없습니다. → -25003 : 주문상세번호를 알 수 없습니다. → -25004 : 클레임 번호를 알 수 없습니다. → -25005 : 반품 정보를 찾을수 없습니다. → -25006 : 해외배송 상품은 반품사유가 구매자 귀책인 경우 통합아이디로 반품 완료 할 수 없습니다. → -25007 : 해외배송 상품은 반품사유가 판매자 귀책인 경우 통합아이디로만 반품 완료 할 수 있습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품보류 처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1654`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품보류 처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품보류 처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품보류 처리

반품상품의 수취확인이 지연되거나 구매자와의 협의가 더 필요할 경우 이용 할 수 있습니다. 반품보류 상태가 되도 일정 시간이 지나면 자동반품완료 처리가 되므로 구매자와 협의가 어려울 시 반품완료보류 처리를 하시기 바랍니다. (반품보류 상태시 : 반품의 배송완료정보 확인 후 10일째 또는 반품신청 후 20일째 자동반품완료 처리) 단, 반품완료보류 처리 후 반품완료가 장기간 미처리시 강제 환불 처리될 수 있습니다. 조회된 그리드 내에서 반품완료예정일 확인이 가능합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/returnclaimdefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqSeq | String | O | 클레임번호 반품신청번호 |
| deferRefsRsnCd | Enum | O | 보류사유코드 → 101 : 반품 상품 미입고 → 102 : 반품 배송비 미동봉 → 103 : 반품 상품 훼손 → 104 : 구매자 연락 두절 → 105 : 기타 |
| deferRefsRsn | String | O | 사유 한글 입력일 경우 url 인코딩을 해주세요. |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문순번을 알 수 없습니다. → -21004 : 클레임 신청번호를 알 수 없습니다. → -21005 : 보류사유 코드를 알 수 없습니다. → -21006 : 보류 상세 사유를 알 수 없습니다. → -21007 : 반품보류 신청할수 있는 목록이 없습니다. → -21008 : 반품보류 처리중 에러가 발생 했습니다. → -21009 : 반품보류 처리는 되었으나 반품완료보류 처리중 에러가 발생 했습니다. → -21010 : 해외배송 상품은 반품보류 할 수 없습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품송장입력

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=6747`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품송장입력 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품송장입력  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소교환반품 > 반품송장 입력

반품에 대한 반송장번호를 업데이트 할 수 있습니다. 배송방법 및 송장번호를 입력하시고 [반품송장입력] 처리를 하시면 입력 송장번호로 배송추적 조회가 서비스 됩니다. 택배/퀵/우편/등기/직접배송 등 상품의 배송수단과 운송장정보를 입력하셔야 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/claimservice/claimservice/returninvc/[sendDt]/[dlvNo]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| sendDt | String | O | 보낸일자 YYYYMMDDhhmm. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| dlvNo | String | O | 배송번호 |
| dlvEtprsCd | Enum | O | 배송업체 null : 배송방식이 05(배송없음)일 때 null을 입력 → 00034 : CJ대한통운 → 00012 : 롯데(현대)택배 → 00011 : 한진택배 → 00007 : 우체국택배/등기 → 00002 : 로젠택배 → 00116 : (주)팀프레시 → 00080 : ACE Express (해외) → 00023 : ACI → 00044 : APEX(ECMS Express) (해외) → 00123 : ARGO → 00045 : CJ대한통운 국제특송(해외) → 00061 : CU편의점택배 → 00060 : CVSnet편의점택배 → 00039 : DHL (해외) → 00046 : DHL Global Mail (해외) → 00058 : EMS (해외) → 00098 : Euro Parcel (해외) → 00047 : Fedex (해외) → 00056 : GPS LOGIX (해외) → 00048 : GSI익스프레스 (해외) → 00049 : GSM NtoN (국제특송) → 00114 : GTS로지스 → 00068 : HI택배 → 00126 : HY → 00050 : i-Parcel (해외) → 00090 : IK 물류 → 00072 : KGL 네트웍스 (국제특송) → 00038 : LG전자물류 → 00073 : LineExpress (해외) → 00096 : LOTOS CORPORATION → 00113 : LTL → 00111 : SB GLS → 00063 : SLX택배 → 00051 : TNT Express (해외) → 00052 : TPL → 00053 : UPS (해외) → 00054 : USPS (해외) → 00025 : WIZWA → 00092 : YJS글로벌(영국) → 00095 : YJS글로벌(월드) → 00079 : cway express (국제특송) → 00074 : 2fast익스프레스 (해외) → 00037 : 건영택배 → 00026 : 경동택배 → 00086 : 고려택배 → 00099 : 기타 → 00130 : 나은물류 → 00067 : 농협택배 → 00089 : 대림통운 → 00021 : 대신택배 → 00071 : 대운글로벌 (국제특송) → 00124 : 더바오 → 00119 : 두발히어로 → 00101 : 로지스밸리택배 → 00120 : 로지스파트너 → 00040 : 롯데글로벌 (해외) → 00112 : 롯데칠성 → 00041 : 범한판토스 (국제특송) → 00117 : 브릿지 로지스 → 00127 : 삼다수 가정배송 → 00036 : 삼성전자물류 → 00057 : 성원글로벌 (국제특송) → 00091 : 성훈 물류 → 00066 : 세방택배 → 00105 : 스마트로지스 → 00077 : 시알로지텍 (국제특송) → 00087 : 애니트랙 → 00042 : 에어보이익스프레스 (국제특송) → 00100 : 엘서비스 → 00109 : 오늘의픽업 → 00128 : 와이드테크 → 00065 : 용마로지스 → 00062 : 우리택배 → 00088 : 우리한방택배 → 00069 : 원더스퀵 → 00085 : 위니아딤채 본사설치 → 00094 : 은하쉬핑 → 00129 : 이스트라 → 00106 : 이투마스(ETOMARS) → 00022 : 일양로지스 → 00083 : 자이언트 → 00097 : 제니엘시스템 → 00104 : 제이로지스트 → 00027 : 천일택배 → 00107 : 큐런택배 → 00108 : 큐익스프레스 → 00121 : 투데이 → 00081 : 퍼레버택배 → 00103 : 풀앳홈 → 00102 : 프레시솔루션 → 00125 : 핑퐁 → 00118 : 하이브시티 → 00064 : 한의사랑택배 → 00035 : 합동택배 → 00122 : 현대글로비스 → 00082 : 홈이노베이션로지스 → 00115 : 홈픽 오늘도착 → 00070 : 홈픽택배 |
| invcNo | String | O | 송장번호 null : 배송방식이 05(배송없음)일 때 null을 입력 |
| dlvMthdCd | Enum | O | 배송방식 → 01 : 택배 → 02 : 우편(소포/등기) → 03 : 직접(화물배달) → 04 : 퀵서비스 → 05 : 배송없음 (배송업체와 송장번호는 null을 입력) |
| clmReqSeq | Integer | O | 클레임번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -3301 : 보낸일자가 유효하지 않습니다. 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) 입니다. → -3306 : 송장번호가 유효하지 않습니다. 다시한번 확인해주세요. 설명 - 택배사별로 송장번호 규칙이 있습니다. 위와 같은 에러가 발생한 사유는 택배사 코드가 다른 택배사이거나, 송장번호가 잘못된 경우입니다. 택배사와 송장번호를 한번 더 확인하시고 호출해주세요. → -3320 : 이미 사용된 송장번호 입니다. 송장번호를 확인해주세요. 설명 - 이미 다른 주문번호에 사용된 송장번호 입니다. 송장번호를 다시 한번 확인하시고 호출해주세요. 정상적인 송장번호인 경우에는 판매자 센터로 연락주세요. → -3307 : 택배사 코드가 유효하지 않습니다. 택배사 코드표를 모르시면 관리자에게 문의 주세요. 설명 - 택배사 코드 표를 참조해 주세요 → -3308 : 해당 배송번호는 이미 발송처리 되었습니다. 설명 - 11번가는 묶음 배송번호 기준으로 묶음배송번호가 같은 주문번호는 묶음 배송번호(dlv_no)를 한번만 호출 하여도 나머지 주문번호에 해당하는 주문상태가 모두 발송처리 됩니다. → -3309 : 해당 배송번호는 이미 배송완료 되었습니다. 설명 - 요청하신 배송번호의 주문상태가 이미 배송중인 상태 입니다. → -3310 : 해당 배송번호의 주문상태를 확인해 주세요 설명 - 요청하신 배송번호의 주문상태가 취소신청 되었을 가능성이 가장 큽니다. 해당 배송번호의 주문번호로 취소신청된 내역을 요청하셔서 비교해 보시고, 취소신청된 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -3311 : 발송처리중 에러가 발생했습니다. 관리자에게 문의해주세요. 설명 - 시스템 장애 입니다. 우선 배송준비중을 한번 더 조회해 보시고 해당 주문건이 노출되는지 확인 하신 후 한번 더 발송처리로 처리 하신 후 같은 에러가 발생하면 관리자에게 문의 주세요. → -3313 : 해당 배송번호의 주문상태가 이미 변경 되었습니다. 변경된 상태 : (취소처리중, 취소완료, 반품완료, 배송중 등등) 설명 - 요청하신 배송번호의 해당 하는 상품들이 이미 다른 상태로 변경되어서 발송처리할 목록이 없는 상태 입니다. 해당 배송번호에 해당 하는 상품상태가 어떤 상태로 변경되 되었는지 표시 되니 참고 하시기 바랍니다. 해당 배송번호의 주문번호로 취소신청, 발송완료 내역, 반품관리 된 내역을 요청하셔서 비교해 보시고, 각 해당 메뉴 내역이 존재하지 않고 배송준비중 내역에 있다면 관리자에게 문의 주세요. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 7. Links

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 이름 / (Name) | 링크 / (Link) |
| --- | --- |

## 8. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품승인처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1644`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품승인처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품승인처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품 승인처리

구매자의 반품 요청을 승인 처리 합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/returnreqconf/[clmReqSeq]/[ordNo]/[ordPrdSeq]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordPrdCnSeq | String | O | 클레임번호 |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -24001 : 판매자 번호를 알 수 없습니다. → -24002 : 주문번호를 알 수 없습니다. → -24003 : 주문상세번호를 알 수 없습니다. → -24004 : 클레임 번호를 알 수 없습니다. → -24005 : 반품 정보를 찾을수 없습니다. → -24006 : 반품 신청또는 접수 상태가 아니어서 반품을 완료 할 수 없습니다. → -24007 : 반품 신청또는 접수 상태가 아니어서 반품을 완료 할 수 없습니다. → -24008 : 해외배송 상품은 반품사유가 구매자 귀책인 경우 통합아이디로 반품 완료 할 수 없습니다. → -24009 : 해외배송 상품은 반품사유가 판매자 귀책인 경우 통합아이디로만 반품 완료 할 수 있습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품신청 및 완료

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1653`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품신청 및 완료 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품신청 및 완료  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품신청 및 완료

구매자를 대신하여 반품신청을 합니다. 이메일, 전화통화 등으로 구매자의 동의를 얻은 후 진행해주세요. 구매자의 동의 없이 판매불가처리를 하여 발생하는 구매자 불만사항 에 대해서는 11번가가 책임지지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/sellerclaimfix/[ordNo]/[ordPrdSeq]/[clmReqRsn]/[claimProcess]/[dlvEtprsCd]/[invcNo]/[dlvMthdCd]/[clmReqCont]/[clmDlvCstMthd]

## 3. Path Parameter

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

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : 프로세스내부 오류메세지 출력 → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문 상세번호를 알 수 없습니다. → -21004 : 반품신청 가능한 상태가 아닙니다. → -21005 : 반품완료 처리 할 수 없습니다. → -21006 : 판매자의 반품지 주소가 다릅니다. → -21007 : 반품신청 사유 코드가 잘못 되었습니다. → -21008 : 배송방식 코드가 잘못되었습니다. → -21009 : 택배업체를 알 수 없습니다. → -21010 : 반품배송비 전달방법 입력이 잘못되었습니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품완료목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1646`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품완료목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품완료목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품 완료 목록조회

반품 완료한 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다. 최대 조회건수는 3000건이므로 3000건 조회시 목록이 더 있을 수 있으니 기간을 단축하여 재조회해주시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/returnedorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -29001 : 판매자 번호를 알 수 없습니다. → -29002 : 취소목록을 알 수 없습니다. → -29003 : 조회시작일을 알 수 없습니다. → -29004 : 조회종료일을 알 수 없습니다. → -29005 : 올바른 판매자가 아닙니다. → -29006 : end_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29007 : start_dt의 조회 기간의 포멧(&#39;YYYYMMDDHH24&#39;)이 올바르지 않습니다. → -29008 : 조회기간은 최대 30(한달)일 단위로 가능합니다. → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품완료보류 처리

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1655`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품완료보류 처리 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품완료보류 처리  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품완료보류 처리

반품보류 상태에서 더이상 구매자와의 협의가 어려울 경우 [반품완료보류] 버튼을 누르시면 됩니다. 조회된 그리드 내에서 반품완료예정일 확인이 가능하여 예정일 이전에 처리하시면 자동으로 반품완료처리되지 않습니다. 단, 반품완료보류 처리 후 반품완료가 장기간 미처리시 강제 환불 처리될 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/returncompletedefer/[ordNo]/[ordPrdSeq]/[clmReqSeq]/[deferRefsRsnCd]/[deferRefsRsn]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| ordNo | String | O | 주문번호 |
| ordPrdSeq | String | O | 주문순번 |
| clmReqSeq | String | O | 클레임번호 반품신청번호 |
| deferRefsRsnCd | Enum | O | 보류사유코드 → 101 : 반품 상품 미입고 → 102 : 반품 배송비 미동봉 → 103 : 반품 상품 훼손 → 104 : 구매자 연락 두절 → 105 : 기타 |
| ordCnDtlsRsn | String | O | 사유 한글 입력일 경우 url 인코딩을 해주세요. |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface | String | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → -1 : ex)ERROR : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -21001 : 판매자 번호를 알 수 없습니다. → -21002 : 주문 번호를 알 수 없습니다. → -21003 : 주문순번을 알 수 없습니다. → -21004 : 클레임 신청번호를 알 수 없습니다. → -21005 : 보류사유 코드를 알 수 없습니다. → -21006 : 보류 상세 사유를 알 수 없습니다. → -21007 : 반품보류 신청할수 있는 목록이 없습니다. → -21008 : 반품보류 처리중 에러가 발생 했습니다. → -21009 : 반품보류 처리는 되었으나 반품완료보류 처리중 에러가 발생 했습니다. → -21010 : 해외배송 상품은 반품보류 할 수 없습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ResultOrder |  | O | ResultOrder |  |
|  | openMallID |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_11st_mall |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | open_done_payment_interface |  | O | 11번가 시스템 코드 무시 하셔도 됩니다. 11번가 시스템 코드 |
|  | result_code | Enum | O | 결과코드 → 0 : 성공 |
|  | result_text | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 반품철회목록조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=50&apiSeq=1647`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  취소교환반품  반품처리  반품철회목록조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 취소교환반품 > 반품처리   

           
 
- 공통 API 
- 취소교환반품  
- 반품처리 
- 반품철회목록조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                      

| 반품신청목록조회 | 반품승인처리 | 반품거부처리 | 반품완료목록조회 |
| --- | --- | --- | --- |
| 반품철회목록조회 | 반품신청 및 완료 | 반품보류 처리 | 반품완료보류 처리 |
| 반품송장입력 |  |  |  |

     

## 1. Seller - 취소/반품/교환 - 반품 철회 목록조회

구매자가 반품 요청을 한 상태에서 반품 요청을 취소한 반품철회 목록을 가져옵니다. 조회 기간은 최대 30일(1달)입니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/claimservice/retractretorders/[startTime]/[endTime]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |
| endTime | String | O | 검색종료일 YYYYMMDDhhmm 날짜포맷 : 년(4) 월(2) 일(2) 시(2) 분(2) |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:orders |  | O | ns2:orders |  |
|  | ns2:result_code | Enum | O | 에러코드 → -1 : 비지니스 Error → -1000 : 서버 점검중입니다. |
|  | ns2:result_text | String | O | 에러내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전그룹등록

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1782`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전그룹등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전그룹등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 그룹 등록

셀러기획전에 노출될 그룹정보를 입력하고 템플릿을 통해 페이지를 구성할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

## 4. Request Parameter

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

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <plnThemeNm>그룹 번호</plnThemeNm>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | plnThemeNm | String | O | 그룹 번호 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전그룹삭제

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1784`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전그룹삭제 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전그룹삭제  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 그룹 삭제

기획전에 등록되어있는 그룹을 삭제합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| DELETE | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |
| 그룹번호 | String | O | 그룹번호 |

## 4. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
</ClientMessage>
```

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전그룹수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1783`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전그룹수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전그룹수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 그룹 수정

셀러기획전에 등록 된 그룹 정보를 수정할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]/[그룹번호]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |
| 그룹번호 | String | O | 그룹번호 |

## 4. Request Parameter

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

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전그룹조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1781`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전그룹조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전그룹조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 그룹 조회

기획전에 등록된 그룹 목록을 조회합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/group/[기획전번호]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전등록

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1505`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전등록 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전등록  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 셀러기획전 등록

셀러기획전에 노출될 정보를 입력하고 템플릿을 통해 페이지를 구성할 수 있습니다. 기획전 내 전시할 대상(상품)을 추가합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| POST | Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/target

## 3. Request Parameter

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

## 4. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <plnDispNo>기획전 번호</plnDispNo>
</ClientMessage>
```

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -530 : 기획전 시작일로부터 최대 90일까지 설정하실 수 있습니다. → -540 : 기획전 고정배너사이즈인 720x360px 이미지만 등록 가능합니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | plnDispNo | String | O | 기획전 번호 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전수정

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1778`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전수정 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전수정  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 셀러기획전 수정

셀러기획전에 노출될 정보를 수정할 수 있습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Path Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

## 4. Request Parameter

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

## 5. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <plnDispNo>기획전 번호</plnDispNo>
</ClientMessage>
```

## 6. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -506 : 허용하지 않는 데이터 포멧입니다. → -508 : 특수문자를 사용할 수 없습니다. → -509 : 등록할 수 없는 데이터입니다. → -521 : 최대 허용 사이즈를 초과하였습니다. → -530 : 기획전 시작일로부터 최대 90일까지 설정하실 수 있습니다. → -540 : 기획전 고정배너사이즈인 720x360px 이미지만 등록 가능합니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | plnDispNo | String | O | 기획전 번호 |

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 셀러기획전취소

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=54&apiSeq=1780`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  셀러기획전  기획전조회관리  셀러기획전취소 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 셀러기획전 > 기획전조회관리   

           
 
- 공통 API 
- 셀러기획전  
- 기획전조회관리 
- 셀러기획전취소  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                     

| 셀러기획전목록조회 | 셀러기획전등록 | 셀러기획전수정 | 셀러기획전취소 |
| --- | --- | --- | --- |
| 셀러기획전그룹조회 | 셀러기획전그룹등록 | 셀러기획전그룹수정 | 셀러기획전그룹삭제 |

     

## 1. Seller - 셀러기획전 - 셀러기획전 취소

11번가에 노출되고 있는 셀러기획전을 비노출 처리 합니다. 한번 전시취소 처리한 셀러기획전은 다시 복구되지 않습니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| DELETE | Path Parameter |  | XML |

## 2. URL

http://api.11st.co.kr/rest/exhibitionservice/target/[기획전번호]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| 기획전번호 | String | O | 기획전번호 |

## 4. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<ClientMessage>
  <resultCode>0</resultCode>
  <message>성공했습니다.</message>
  <targetNo>123456</targetNo>
</ClientMessage>
```

## 5. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ClientMessage |  | O | ClientMessage |  |
|  | resultCode | Enum | O | 결과코드 → -100 : API 인증에 실패했습니다. 인증키를 확인해 주세요. → -501 : 필수파라미터가 부족합니다. → -505 : 존재하지 않는 대상번호 입니다. → -999 : API 실행에 실패했습니다. |
|  | message | String | O | 결과내용 |
|  | targetNo | String | O | 전시대상 번호 |

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 긴급알리미 게시물분류코드목록 조회

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=6738`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  알리미  알림조회관리  긴급알리미 게시물분류코드목록 조회 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 알리미 > 알림조회관리   

           
 
- 공통 API 
- 알리미  
- 알림조회관리 
- 긴급알리미 게시물분류코드목록 조회  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 긴급알리미조회_기간별 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | 긴급알리미조회_구분코드별 | 긴급알리미조회_구분코드_주문번호별 |
| --- | --- | --- | --- |
| 긴급알리미 게시물분류코드목록 조회 | 긴급알리미확인답변처리_PUT |  |  |

     

## 1. Seller - 긴급알리미 - 게시물분류코드목록조회

긴급알리미 게시물 분류 코드 목록을 조회합니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET |  |  | XML |

## 2. URL

https://api.11st.co.kr/rest/alimi/getalimiclflist

## 3. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O |  |  |
|  | ns2:result_code | Enum | O | → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |

## 4. 출력 결과 예제 (Example Response Data)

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

## 5. 출력 결과 필드 (Response Data)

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

## 6. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 긴급알리미조회_구분코드_주문번호별

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=1871`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  알리미  알림조회관리  긴급알리미조회_구분코드_주문번호별 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 알리미 > 알림조회관리   

           
 
- 공통 API 
- 알리미  
- 알림조회관리 
- 긴급알리미조회_구분코드_주문번호별  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 긴급알리미조회_기간별 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | 긴급알리미조회_구분코드별 | 긴급알리미조회_구분코드_주문번호별 |
| --- | --- | --- | --- |
| 긴급알리미 게시물분류코드목록 조회 | 긴급알리미확인답변처리_PUT |  |  |

     

## 1. Seller - 긴급알리미 - 긴급알리미조회_구분코드_주문번호별

긴급알리미 조회API서비스입니다.  
 아래 조건에 해당하는 긴급알리미 내역을 조회 할 수 있습니다.  
 -기간:최대30일  
 -처리상태:전체,미확인,답변대기,답변완료,재답변요청,재답변완료,처리완료  
  
 출력 결과 필드 중 emerNtceCd, emerNtceDtlCd 항목이 emerNtceClfNo1, emerNtceClfNo2, emerNtceClfNo3 (emerNtceClfNm1, emerNtceClfNm2, emerNtceClfNm3) 으로 변경 되었습니다. emerNtceCd, emerNtceDtlCd 항목을 사용하고 있다면 변경하시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| emerNtceCrntCd | Enum | X | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
| orderNo | String | X | 주문번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -10001 : 조회시작일을 알 수 없습니다. 설명 - startTime 데이타가 없을경우입니다. → -10002 : 조회종료일을 알 수 없습니다. 설명 - endTime 데이타가 없을경우입니다. → -10003 : 처리상태값이 올바르지 않습니다. 설명 - 처리상태값이 01,02,03,04,05,06이 아닐경우입니다. → -10004 : 조회기간은 최대 30일단위로 가능합니다. 설명 - 조회기간이 30일을 초과했을경우 입니다.. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 긴급알리미조회_구분코드별

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=1870`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  알리미  알림조회관리  긴급알리미조회_구분코드별 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 알리미 > 알림조회관리   

           
 
- 공통 API 
- 알리미  
- 알림조회관리 
- 긴급알리미조회_구분코드별  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 긴급알리미조회_기간별 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | 긴급알리미조회_구분코드별 | 긴급알리미조회_구분코드_주문번호별 |
| --- | --- | --- | --- |
| 긴급알리미 게시물분류코드목록 조회 | 긴급알리미확인답변처리_PUT |  |  |

     

## 1. Seller - 긴급알리미 - 긴급알리미조회_구분코드별

긴급알리미 조회API서비스입니다.  
 아래 조건에 해당하는 긴급알리미 내역을 조회 할 수 있습니다.  
 -기간:최대30일  
 -처리상태:전체,미확인,답변대기,답변완료,재답변요청,재답변완료,처리완료  
  
 출력 결과 필드 중 emerNtceCd, emerNtceDtlCd 항목이 emerNtceClfNo1, emerNtceClfNo2, emerNtceClfNo3 (emerNtceClfNm1, emerNtceClfNm2, emerNtceClfNm3) 으로 변경 되었습니다. emerNtceCd, emerNtceDtlCd 항목을 사용하고 있다면 변경하시기 바랍니다.

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter |  | XML |

## 2. URL

https://api.11st.co.kr/rest/alimi/getalimilist/[startTime]/[endTime]/[emerNtceCrntCd]/[orderNo]

## 3. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| startTime | String | O | 검색시작일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| endTime | String | O | 검색종료일 YYYYMMDD. 날짜포맷 : 년(4) 월(2) 일(2) ex)20140901 |
| emerNtceCrntCd | Enum | X | 처리상태 → 01 : 미확인 → 02 : 답변대기 → 03 : 답변완료 → 04 : 재답변요청 → 05 : 재답변완료 → 06 : 처리완료 |
| orderNo | String | X | 주문번호 |

## 4. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| ns2:alimi |  | O | ns2:alimi |  |
|  | ns2:result_code | Enum | O | 결과코드 → 0 : 조회된 결과가 없습니다. 설명 - 조회된 결과값이 없을 경우입니다. 에러가 아닙니다. → -1 : ex)알리미 조회 오류 MSG : OpenAPI Key 에 해당하는 유저가 없습니다. 비지니스 Error. 예외적으로 발생되는 모든 에러. 메시지는 일정하지 않습니다. → -10001 : 조회시작일을 알 수 없습니다. 설명 - startTime 데이타가 없을경우입니다. → -10002 : 조회종료일을 알 수 없습니다. 설명 - endTime 데이타가 없을경우입니다. → -10003 : 처리상태값이 올바르지 않습니다. 설명 - 처리상태값이 01,02,03,04,05,06이 아닐경우입니다. → -10004 : 조회기간은 최대 30일단위로 가능합니다. 설명 - 조회기간이 30일을 초과했을경우 입니다.. → -1000 : 서버 점검중입니다. 설명 - 매주 금요일 새벽은 정기점검일입니다. 서버 차단이 있을수 있습니다. |
|  | ns2:result_text | String | O | 결과내용 |

## 5. 출력 결과 예제 (Example Response Data)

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

## 6. 출력 결과 필드 (Response Data)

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

## 7. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 긴급알리미확인답변처리_PUT

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=6982`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  알리미  알림조회관리  긴급알리미확인답변처리_PUT 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 알리미 > 알림조회관리   

           
 
- 공통 API 
- 알리미  
- 알림조회관리 
- 긴급알리미확인답변처리_PUT  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 긴급알리미조회_기간별 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | 긴급알리미조회_구분코드별 | 긴급알리미조회_구분코드_주문번호별 |
| --- | --- | --- | --- |
| 긴급알리미 게시물분류코드목록 조회 | 긴급알리미확인답변처리_PUT |  |  |

     

## 1. Seller - 긴급알리미 - 긴급알리미 확인/답변처리 PUT

긴급알리미 내용 확인 및 답변처리 API입니다. (PUT)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| PUT | Query Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/alimi/alimianswer

## 3. 연관 Parameter 설명 (Parameter Relation)

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 이름 / (Name) | 설명 / (Description) |
| --- | --- | --- |

,

## 4. Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 5. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| request |  | O | request |  |
|  | confirmYn | String | O | 확인처리 (Y / N) |
|  | emerNtceSeq | String | O | 게시물일련번호 예시: 5590777 |
|  | answerCtnt | String | X | 답변내용 답변내용(답변처리건일경우 필수처리) |

## 6. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -10000 : 게시물일련번호에 대한 알리미내역이 존재하지 않습니다. → -10001 : 게시물일련번호를 알 수 없습니다. → -10002 : 확인처리여부를 알 수 없습니다. → -10003 : 확인처리값은 &#39;Y&#39; 또는 &#39;N&#39;으로 입력하셔야 합니다. → -10004 : 답변내용이 입력되어있지 않습니다. → -10005 : 이미 처리된 알리미입니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 7. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<alimiResult>
  <emerNtceSeq>11ST</emerNtceSeq>
  <ordNo/>
  <result_code>100</result_code>
  <result_text/>
</alimiResult>
```

## 8. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → 100 : 공지건에 대한 확인처리성공 → 200 : 답변건에 대한 확인처리성공 |
|  | result_text | String | O | 결과내용 확인처리 되었습니다. |

## 9. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.


========================================

# 긴급알리미확인답변처리_내용순번별 (Deprecated)

- Source: `https://openapi.11st.co.kr/openapi/OpenApiGuide.tmall?categoryNo=58&apiSeq=1869`

- 본문내용으로 바로가기 
- 주메뉴 바로가기 
            11번가   로그아웃          
 
-    로그아웃 로그아웃을 합니다.    
-    서비스소개 11번가에서 무료로 제공하는 API를 알아보세요.    
-    API 관리 API 서비스에 등록하고 API KEY를 발급받을 수 있습니다.    
-    개발 가이드 다양한 API를 직접 개발하고 테스트할 수 있습니다.    
-    고객센터 공지사항과 FAQ를 확인하거나 1:1문의를 할 수 있습니다.    
-    API 검색 원하는 API를 쉽게 찾을 수 있습니다.    
      개발 가이드        + 전체보기  
 
-   공통 API   
 
  -  

  상품   

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

  주문   

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

  취소교환반품   

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

  셀러기획전   

  
 
    -   기획전조회관리   
   
  -  

  알리미   

  
 
    -   알림조회관리   
   
  -  

  정산   

  
 
    -   정산조회   
   
   
-   물류 API   
 
  -  

  해외물류   

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

  전세계배송   

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
        

#  공통 API  알리미  알림조회관리  긴급알리미확인답변처리_내용순번별 (Deprecated) 

 
 
-  KOR  
-  ENG  
     

  개발가이드 > 공통 API > 알리미 > 알림조회관리   

           
 
- 공통 API 
- 알리미  
- 알림조회관리 
- 긴급알리미확인답변처리_내용순번별 (Deprecated)  
       
 
-  

 공통 API 

  
 
  -  

 상품 

  
 
    -   카테고리 조회   
    -   상품조회   
    -   재고처리   
    -   상품Q&A   
    -   판매중지   
    -   배송   
    -   우편번호   
    -   상품관리   
   
  -  

 주문 

  
 
    -   결제완료   
    -   발주처리   
    -   발송처리   
    -   완료조회   
    -   예약판매   
    -   조회   
   
  -  

 취소교환반품 

  
 
    -   취소처리   
    -   교환처리   
    -   반품처리   
   
  -  

 셀러기획전 

  
 
    -   기획전조회관리   
   
  -  

 알리미 

  
 
    -   알림조회관리   
   
  -  

 정산 

  
 
    -   정산조회   
   
   
-  

 물류 API 

  
 
  -  

 해외물류 

  
 
    -   상품   
    -   발주발송   
    -   취소교환반품   
   
  -  

 전세계배송 

  
 
    -   조회   
    -   상태처리   
    -   배송   
   
   
           개발가이드 탭 목록 - 개발가이드 탭목록으로 탭값을 나타내는 테이블입니다.                  

| 긴급알리미조회_기간별 | 긴급알리미확인답변처리_내용순번별 (Deprecated) | 긴급알리미조회_구분코드별 | 긴급알리미조회_구분코드_주문번호별 |
| --- | --- | --- | --- |
| 긴급알리미 게시물분류코드목록 조회 | 긴급알리미확인답변처리_PUT |  |  |

     

## 1. Seller - 긴급알리미 - 긴급알리미 확인/답변처리

긴급알리미 내용 확인 및 답변처리 API입니다. (해당 API는 2024/02/14 부로 사용이 중지되었습니다.)

다중상품조회 목록 - 다중상품조회목록으로 Method Type, Parameter, 전문형태, 리턴값를 나타내는 테이블입니다.

| Method Type | Parameter | 전문형태 / (Payload type) | 리턴값 / (Return Type) |
| --- | --- | --- | --- |
| GET | Path Parameter, Query Parameter, Request Parameter | XML | XML |

## 2. URL

http://api.11st.co.kr/rest/alimi/alimianswer/[emerNtceSeq]/[confimYn]/[answerCtnt]

## 3. 연관 Parameter 설명 (Parameter Relation)

연관 Parameter 설명 목록 - 연관 Parameter 설명목록으로 항목, 이름, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 이름 / (Name) | 설명 / (Description) |
| --- | --- | --- |

,

## 4. Path Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
| emerNtceSeq | String | O | 게시물일련번호 |
| confimYn | String | O | 확인처리 |
| answerCtnt | String | X | 답변처리 답변내용(답변처리건일경우 필수처리) *한글은 url인코딩을 해주세요. (특히 공백은 %20 으로 인코딩) * 답변 내용중에 / 나 ; 가 포함될 경우 문제가 발생 할 수 있으므로 replace 처리가 필요합니다. |

## 5. Query Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 6. Request Parameter

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |
| --- | --- | --- | --- |
|  | String | O |  |

## 7. Error

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → -1 : 비지니스 Error → -10000 : 게시물일련번호에 대한 알리미내역이 존재하지 않습니다. → -10001 : 게시물일련번호를 알 수 없습니다. → -10002 : 확인처리여부를 알 수 없습니다. → -10003 : 확인처리값은 &#39;Y&#39; 또는 &#39;N&#39;으로 입력하셔야 합니다. → -10004 : 답변내용이 입력되어있지 않습니다. → -10005 : 이미 처리된 알리미입니다. → -1000 : 서버 점검중입니다. |
|  | result_text | String | O | 결과내용 |

## 8. 출력 결과 예제 (Example Response Data)

```
<?xml version="1.0" encoding="euc-kr" standalone="yes"?>
<alimiResult>
  <emerNtceSeq>11ST</emerNtceSeq>
  <ordNo/>
  <result_code>100</result_code>
  <result_text>확인처리 되었습니다.</result_text>
</alimiResult>
```

## 9. 출력 결과 필드 (Response Data)

항목, 타입, 필수여부, 설명을 나타내는 테이블입니다.

| 항목 / (Parameter) | 타입 / (Type) | 필수여부 / (Required) | 설명 / (Description) |  |
| --- | --- | --- | --- | --- |
| alimiResult |  | O | alimiResult |  |
|  | emerNtceSeq | String | O | 게시물 고유 key값 |
|  | ordNo | String | O | 주문번호 |
|  | result_code | Enum | O | 결과코드 → 100 : 공지건에 대한 확인처리성공 → 200 : 답변건에 대한 답변처리성공 |
|  | result_text | String | O | 결과내용 |

## 10. API TEST

구현될 API를 간편하게 테스트할 수 있습니다. (You can test your api implementation.)

API TEST >       Content does not exist.  
 We apologize for the inconvenience.  콘텐츠가 존재하지 않습니다.  
 불편을 끼쳐 드려 죄송합니다.
