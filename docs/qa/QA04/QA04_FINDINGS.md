# QA-04 결함 및 잔존 위험 등록부
대상: logistics_core_project_QA4.zip (SHA-256: eb725ac2e26ff8d811a8f5fd795c40219ef116adef100b8bc5d7aae9eb3c3424).
모든 F 항목은 OPEN. 심각도와 차단 범위는 독립 판단이며 실제 개인정보 유출, 외부 변경, 계정 차단은 발생하지 않았다. 아래 파일은 모두 scripts/prepare_data02.py.

| ID | 심각도 | 유형 | 차단 |
|---|---|---|---|
| QA04-F01 | HIGH | 설계·구현: 전역 이름 기반 반출 승인 | 외부 반출 |
| QA04-F02 | MEDIUM | 구현: 수집 및 replay 응답 검증 부족 | 수집 활성화 및 분석용 반출 |
| QA04-F03 | MEDIUM | 설계·구현: 요청 provenance 및 index 검증 부족 | 수집 활성화 및 자료 확정 |
| QA04-F04 | MEDIUM | 설계: 429 이후 연속 호출 | 수집 활성화 |
| QA04-F05 | MEDIUM | 설계·구현: 비정상 원본과 부분 배치 증거 미보존 | 수집 활성화 |
| QA04-F06 | MEDIUM | 구현: 공식 변경 이벤트의 치환과 집계 누락 | 의미 분석/반출 |
| QA04-D01 | 검증 의존성 | 공식 정상 응답 전체 스키마 미확정 | 외부 반출 |
| QA04-R01 | MEDIUM 위험 | 숫자 일치, 구조·날짜·빈도 재식별 | 외부 반출 검토 |
| 기존 R03 | HIGH 위험 | 경로 검사/사용 경합 | 실제 경로 연결 전 |

## F01 — path/type 승인 부재
- 코드: walk_keys 483–491, Synth.convert 558–566, Synth.scalar 532–557, export_run 626–643.
- 조건: 공개 키의 이름과 동적 키가 동일하거나 정해진 scalar 자리에 객체가 들어오는 경우. 네이버 상품 응답처럼 주문 문맥이 아닌 곳에 productOrder가 중첩되는 경우.
- 독립 재현: A05, A16. receiver.name에 {"orderId":"SYNTH_VALUE"}를 넣고 ZIP 생성 요청. 정상 이름 문자열이 아니며 orderId는 이 문맥에서 승인된 필드가 아니다. A16은 n_origin의 예상하지 않은 productOrder 구조.
- 기대: 해당 경로·자료형이 확인되기 전 외부 반출 차단, 또는 사전에 확정한 구조 투영만 수행. 실제: ZIP 생성 성공. 원래 키가 그대로 출력되고, 문맥 검증 없는 alias 적용 가능. 합성 시험에서 실제 개인 식별값의 원문 유출이 발견된 것은 아님.
- 영향: 동적 키, 자료형 및 문맥 검증 안전성 계약 미충족; false join 및 개인·사업정보의 구조적 노출 위험.
- 수정: API별로 필요한 필드의 경로와 type, 배열 원소 및 enum을 작게 규정; 예상 밖 경로/객체는 기본 차단 또는 승인된 투영에서 제외. 임의 사전 키는 반출하지 않음. 전체 공식 스키마를 복제하는 범용 시스템 불필요. 인증 관련 경로는 제거/차단; 자유문장 등은 생성값.
- 재검증: A05/A16, 정상 구조, 알려진 키와 같은 동적 키, 타입 변경, 민감 경로, 계정·채널별 ID 관계, ZIP 사후 검사.

## F02 — 정상/비정상 응답 구분 실패
- 코드: Collection.get 299–342, load_collection 569–616.
- 공식 n_order_ids는 data 문자열 배열(공식 문서 https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-order-ids-pay-order-seller). n_conditional/n_changed는 각 특정 객체, n_details는 상세 배열.
- A07: HTTP200 {"data":{"name":"not_an_id_list"}}를 n_order_ids에 제공. 기대 UNEXPECTED_ENVELOPE, 실제 RECEIVED.
- A08: 동일 비정상 payload와 일치하는 raw hash/index로 replay. 기대 정상 반출 제외/차단, 실제 정상 ZIP.
- 영향: 조회 결과 없는 경우와 잘못된 응답을 구분하지 못하고 잘못된 데이터로 업무 관계를 분석할 수 있음. load_collection은 index 결과를 신뢰하고 정상 응답 계약을 재검사하지 않음.
- 수정: route별 최소 봉투·필수 자료형·목록 원소 검증 함수를 수집과 replay에서 공유. 기존 오류/부분 응답 분류 유지. 잘못된 응답은 로컬 진단용으로 별도 보존.
- 재검증: A07/A08, 공식 예시 형태(완전한 실제 응답이 아닌 공개 구조 기준), 빈 목록, 잘못된 data type, 실패/권한 오류, replay 일치.

## F03 — 요청 provenance 및 index 일관성 부족
- 코드: Collection.get 284–307, collect 451, load_collection 569–616.
- A09: c_daily에 날짜 창, 상태, maxPerPage, nextToken을 지정. 기대 로컬 index에서 전체 요청 식별 가능. 실제 route, variant, 결과, 파일명, SHA만 존재. 날짜/페이지/커서 미기록.
- A18: 응답 1건에 calls=0인 index를 구성. 기대 모순 차단; 실제 ZIP 생성 성공.
- 영향: 표본·페이지·실패 원인을 확인할 근거 부족, 어느 요청을 재수집할지 불명확. raw 해시는 index 자체의 의미적 완전성을 보장하지 못함.
- 수정: 로컬 전용 요청 메타데이터(정규화된 route/params/target/body, 요청 순서, 결과와 hash), 인증/민감 메타는 외부 미반출. 호출 수/완료 표지/누락 목록 검증. 인증 호출·차단된 미호출은 별도 집계. 서명 인프라나 별도 DB는 필요 없음.
- 재검증: A09/A18, 페이지별 식별, 호출 누락/부분 배치/실패 기록, 변조 탐지 및 원본 재사용.

## F04 — 429 이후 계속 호출
- 코드: Client._send 221–229, Collection.get 284–346, collect 365–397.
- A10: 모든 모의 요청에 429. 기대 해당 채널 중지 또는 명시적 대기 후 재승인(독립 안전성 기준); 실제 20개 호출, 첫 오류 이후 19개 추가. 600은 상한이지 이 시험 호출 수가 아님.
- 양 채널 공식 rate limit 있음(쿠팡 https://developers.coupang.com/ko/notices/introduction-of-open-api-rate-limit-policy ; 네이버 https://apicenter.commerce.naver.com/docs/restriction). 쿠팡은 다수 오류 요청에 의한 IP 일시 차단도 명시(https://developers.coupang.com/ko/faq/how-to-resolve-sorry-access-denied-http-403-error-when-calling-coupang-openapi?market=KR).
- 영향: 운영 계정/공유 IP의 업무 조회에 영향을 줄 위험. 실제 계정 차단이나 외부 상태 변경 관측 없음.
- 수정: 429는 해당 채널 수집 중단, 인증 무효 401도 즉시 정지, 403은 endpoint별 권한 문제와 공통 접근 실패 구분, 반복 오류/timeout에 유한한 중단 기준. 다른 채널과 기존 성공 원본 보존. 자동 재시도 프레임워크 불필요. 정상 호출 0.3초 간격은 계정 전체 rate limit 보장 아님.
- 재검증: A10, 401/403/429, 반복 5xx, 예산 소진, 첫 실패 이후 미호출 표시, 원본 보존.

## F05 — 비정상 원본 및 부분 배치의 회수 한계
- 코드: Collection.get 297–303, collect 399/451, run_live 679–682, export_run 622–624.
- A12: HTTP200 유효 JSON 배열이 n_order_ids의 정상 봉투가 아님. 기대 진단용 원본과 실패 상태 로컬 보존. 실제 원본 파일 없음.
- A20: 쿠팡 수집 완료 후 네이버 authenticate가 HTTP_401을 반환하도록 주입. 기대 인증 실패의 안전한 완료/중단 checkpoint. 실제 네이버 index 없음; 현재 export_run은 두 index 모두 필요.
- 기존 문서는 비파싱 원본 미보존 및 중단 배치 자동 재개 미지원이라고 명시. 따라서 본 항목은 고의 설계와 감사 목적 사이의 차이도 포함하는 설계 보완 요구이며 자동 재호출 결함으로 주장하지 않는다. 유효 JSON의 비정상 봉투는 원본 확보 목적에 특히 중요하다.
- 영향: 유효한 비정상 응답의 구조 분석 불가, 이미 성공한 채널을 다시 수집할 유인. 자동 재호출은 관측하지 않음.
- 수정: 필요한 HTTP200 원본(크기 제한 및 인증 응답 제외)을 원본 bytes로 보존하고 상태를 별도 기록. 민감한 오류 본문·토큰·비정상 대용량 응답을 무조건 저장하지 않는다. 각 채널별 최소 checkpoint/중단 표지, 승인된 원본 재사용/부분 자료 회수. collect와 export 분리. 새 run 자동 재시도 금지.
- 재검증: A12/A20, 파일 쓰기 실패·프로세스 중단·한 채널 실패 후 기존 raw 회수, 토큰 미저장.

## F06 — 변경 이벤트 의미 및 집계 누락
- 코드: FIELDS 456–472, ENUMS/ENUM_KEYS 478–479, Synth.scalar 532–536, summary 644.
- 공식 네이버 lastChangedType의 CLAIM_REQUESTED, DISPATCHED 등은 업무 의미가 다른 코드(https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-last-changed-status-pay-order-seller).
- A19: {"lastChangedType":"CLAIM_REQUESTED","productOrderStatus":"PAYED"}의 변환. 기대 해당 경로의 공개 enum 의미 유지. 실제 lastChangedType이 TEST_...으로 대체. ENUM_KEYS에는 lastChangeType만 있고 lastChangedType이 없음. 따라서 누락된 enum 치환 집계에도 반영되지 않음.
- 영향: 클레임 요청/철회/재배송 등의 사례 구분 불가능. 단순 값 치환은 개인정보 보호 관점 안전하나 업무 구조 분석 품질에는 결함.
- 수정: route/path별 공식 enum 정의. 공개 상태와 자유문장 구분. 미등록 값은 치환 및 정확히 집계. 모든 값 자동 승인 금지.
- 재검증: A19, 클레임·발송·변경·택배사 상태, 알 수 없는 상태와 잘못된 위치의 enum.

## D01 — 공식 스키마 반출 준비도
A06: 공개 네이버 n_details 구조 중 currentClaim.return 조각을 합성해 export 실행. UNCLASSIFIED_FIELDS_LOCAL_REVIEW_REQUIRED. 공개 정상 구조가 아직 표현되지 못함. 이 조각은 전체 필수 필드를 갖춘 완전한 실응답이 아니다. 공식 문서상 currentClaim, order/payLocationType, productOrder/initialProductDiscountAmount 등 미등록. 쿠팡 분단위 응답에 ordererNumber, shippingPrice, extraProperties 등 미등록; 개인통관고유부호/OTP는 특히 민감하므로 자동 허용 금지. 네이버 반품 택배사 구조의 id도 미등록. 미분류 차단 자체는 적정. 결함 수에 중복 합산하지 않음. 필요한 경로만 투영하고 로컬 승인, 실제 안전성 시험 후 외부 반출.

## R01 — 수치/구조 재식별 위험
A11: RNG 허용 범위 안에서 quantity=7이 7로 그대로 출력되도록 결정론적 주입. 실제 일치 확인. 설계에 우연 일치 및 산술 불일치가 명시되어 있으므로 별도 구현 결함 아님. 날짜 간격, array 길이, public enum, null/bool/빈 문자열, 응답 건수·상태별 coverage가 유지된다. 이 특성이 실제 희귀 주문/사업량의 식별 단서가 될 수 있음. 원본 데이터가 없는 본 감사로 실제 재식별 가능성 산정 불가. 데이터 최소화, 필요하지 않은 수량/금액/일자 범위 제거 또는 일반화, 합성 fixture 명시, 독립적인 로컬 반출 검사. 동일 수치가 모두 바뀌면 익명화가 보장된다고 가정하지 않는다.

## 기존 R03 — 파일시스템 경합
A14 정적 symlink 차단 통과. A17: checked(parent) 성공 직후 합성 임시 경로를 다른 디렉터리를 가리키는 링크로 바꾸는 모의 경합. write_new에서 승인된 부모 외부 임시 디렉터리에 파일이 생성됨. 코드 checked 110–120, write_new 133–136, read_safe 139–143, export_run 647–660. 문서에 이미 알려진 R03; 신규 결함으로 중복 집계하지 않음. 실제 CompanyData/NTFS 미접근. Windows 사용자 권한/ACL, reparse/junction, 신뢰 부모와 전용 경로 소유권 확인 및 실사용 전 검사 필요. hostile 동일 사용자/관리자 완전 방어까지 일반 스크립트에 요구하지 않음. 신뢰 경계 불확실 시 중단. 파일 모드/ACL 및 임시 파일·hardlink 발행 경계 검증.
