# DATA-02C 업무 구조 분석 및 출력 안전성 제한 독립검증

## 대상과 범위
- 대상: logistics_core_project (4).zip, SHA-256 e650fb84ddd755635f19d013509516c05cf787e68bbe801b14bdcd8af6d989f2.
- DATA_02C_BUSINESS_PROBE_SHA256.json 5/5, 기존 DATA_02_NAVER_RECOVERY_ACTIVATION_SHA256.json 14/14 일치. 직전 복구 후보 (3).zip 대비 기존 CORE Python 모듈 17/17 동일, prepare_data02.py 동일. 기존 followup의 단일 변경은 이미 승인한 RECOVERY_ENABLED=False→True. 소스/시험/문서 중 선별한 512개 파일(이전 480개)의 해시 모두 검사 전후 동일; 32개 추가, 2개 변경, 0개 삭제. 기존 테스트 불변. 전체 ZIP은 1720개 엔트리, 중복 이름 0. 가상환경 등 비대상 파일은 추출하지 않았으며 전체 ZIP 전수 CRC 검사는 하지 않았다. 선별한 파일은 정상 읽기 완료. Git 및 실제 PC 해시 미확인.
- 신규 structure_probe/business_probe 및 load_collection, recovery_prior, Windows guard/ACL, 고정 출력 경계 검토. 이전 CORE 전수 회귀나 API 26개 전체 명세 전수 검증은 범위 밖. 실제 원본, CompanyData, API, DB, 인증정보는 열지 않음. 합성 fixture와 전송 금지/모의 호출을 사용했다.

## 판정
CONDITIONAL_PASS. 실제 로컬 분석과 값 없는 고정 출력의 제한 공유는 조건부 허용. 실제 원본·유래 합성 JSON/ZIP 반출은 FAIL 유지. 신규 MEDIUM F13 1건(검증 직후 index 변경시 분석 대상 중복); 안정된 신뢰 저장소에서 동시 변경 없는 분석의 비차단 결함, 수정 전 무조건 합격 및 업무 매핑 확정 금지. F08/F12, R01, R03 ZIP, D01 유지.

## 검증 결과
| 항목 | 결과 |
|---|---|
| 원본 읽기 전용, 파일/DB/인증/API 부수효과 차단 | 합성 126개 통합 시험 PASS, Windows guard/ACL 모의 |
| 고정 후보 경로 643개 및 7개 자료형 | 경로별 합성 sentinel 시험 PASS; 전수 공식 스키마 검증 아님 |
| 동적 키 및 실제 값 출력 | 발견되지 않음, 모든 출력 라벨/값 어휘 제한 |
| 식별 관계 후보 6종 | 5개 분류, 비교 정확성, 대소문자/숫자 형식/문맥/빈값 독립 시험 PASS |
| 정적 원본 변조, journal 불일치, 심볼릭 링크 | 차단 확인 |
| 검증 대상 index와 분석 대상 index 동일성 | F13 확인 |
| 실제 Windows native, 실제 원본 126개, Git/PC 버전 | 직접 미검증 |
| 실제 유래 합성 JSON/ZIP 반출 | 미승인 |

## F13 재현 및 영향
business_probe.verified_rows() 119–140행. load_collection이 journal/index/파일을 검증한 후 별도 read_safe로 index를 읽고, 이미 확인한 eligible을 버린 뒤 새 index의 event를 따라 원본을 다시 읽는다. Q10에서 recovery 51개 index 중 n_origin 이벤트 하나를 이미 존재하는 n_origin 이벤트의 복사로 교체(검증 반환 직후). 원본 파일 자체는 전부 불변. check_recovery는 route별 개수와 eligible 수가 같아 통과. 결과 DATA02_BUSINESS_PROBE_OK/126 verified, 실제 분석 대상의 고유 파일 125개. 새로운 load_collection은 INVALID_INDEX. 동일 권한의 쓰기 가능 주체가 분석 중 변경하는 상황이며 실제 Windows 적대적 경합 또는 운영 원본 손상 관측 아님. 읽기만 하므로 원본 데이터 손실/값 유출 결함이 아님. 신규 분석 경계의 일관성 문제. 검증한 index 스냅샷/이벤트 또는 검증된 rows를 그대로 사용하고, 진단 원본도 동일 검증 스냅샷에 결합할 것. 동일 route 수량만 재확인하는 방식은 충분하지 않음. 상세 FINDINGS.md 참조.

## 분석 범위와 공개 명세 검토
- 26 route/643 경로/6 후보는 계획 범위이며 26종 확보를 의미하지 않는다. 사용자 제출 집계는 원본 126(쿠팡64/네이버62), 정상 또는 빈118, 구조 불일치8(c_history3,n_standard5), 원본 관측25종, 정상 또는 빈23종. n_bundle 미확보. 실제 원본 검사 안 함.
- 쿠팡 발주서 shipmentBoxId 단건은 data object, orderId 단건은 data 배열; 공개 명세 확인. 네이버 주문 productId/originalProductId/groupProductId와 상품 목록의 channelProductNo/originProductNo/groupProductNo는 후보 연결로 타당. sellerProductCode ↔ sellerManagementCode는 값 집합 비교만, 의미적 일치 확정 불가. 공식 명세 후보 선정 일부 검증이며 643개 전체 검증 아님.
- c_history의 공식 표와 JSON 예시는 다르며, 사용자 제출 data.details 관측에 맞춘 현재 후보는 합리적. 다른 공식 예시의 경로가 포함되지 않을 수 있으므로 전체 스키마가 아니다.
- 네이버 표준 옵션 공식 2.90.1의 optionSetRequired는 standardOptionCategoryGroups 배열 요소 아래. 새 후보 경로는 적절. 기존 response_state의 UNEXPECTED_ENVELOPE 기록은 유지하며 정상 재분류 하지 않음. 실제 5개의 빈 객체 여부 미확인.
- ALL_OBSERVED_SOURCE_MATCH는 유효 비중복 비교값 집합 A가 B에 포함됨을 뜻함. 결측값·부적격값 제외, 일대일/커버리지/유일성/옵션별 실제 관계 증명 아님. 빈 배열의 요소 경로 미관측, null은 관측 자료형, 타입 집합은 레코드별 공존을 뜻하지 않음. 값/개수/식별번호 미출력이 구조/표본 상태/업무 관계 자체의 기밀성을 없애지 않음.

공개 명세 근거(선별):
- https://developers.coupang.com/ko/api/shipments/single-po-query-using-shipmentboxid
- https://developers.coupang.com/ko/api/shipments/single-po-query-using-orderid
- https://developers.coupang.com/ko/api/shipments/searching-delivery-status-change-history
- https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-pay-order-seller
- https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product
- https://apicenter.commerce.naver.com/docs/commerce-api/2.90.1/get-standard-option-by-category-product (직접 open cache miss, 검색 결과의 공식 스키마 확인)

## 운영 조건과 제한 공유
1. 현지 후보 5개 및 CORE 경계 3개 해시 일치 확인, 이전 WINFIX 신뢰 비공유/비동기화 저장소 조건 유지. 실제 저장소 파일 및 index/journal에 쓰는 모든 작업 중지, 실행 중 원본·marker 변경 금지. F13 수정 전에는 이 전제하에 탐색적 분석만 허용. 실제 분석에서 BLOCKED면 재수집하지 말고 고정 stage만 전달.
2. `python -B -X utf8 scripts\data02_business_probe.py --confirm-private-storage` (프로젝트 루트, 사용자가 승인한 실제 PC에서만). 이 감사에서는 실제 실행하지 않았음. --plan은 독립 실행함. 실제 복구 플래그 True이지만 단일 승인은 소진됐으며 marker 삭제/재실행 금지. 이 분석기에 필요한 기존 활성화 파일 해시 유지. 재잠금은 별도 변경과 해시 갱신 필요, 현재 audit가 기존 복구 실행 권한을 재발급하지 않음.
3. 상세 stdout 공유는 사용자가 사업정보 공개 범위를 검토·승인하고 고정 status/counts/route/path/type/후보 범주만 포함하는 단일 JSON인지 확인한 경우에만. 실제 값, 원본, index/journal, 인증, 파일경로, stack trace, 기존 구조보고서, 합성 ZIP 공유 금지. F13의 불변 조건이 확보되지 않으면 분석 결과 공유를 보류. 별도 파일 저장 기능 개발 불필요.
4. 실제 분석 결과는 탐색적 업무 설계 참고용. ProductsDB/Excel 값 조인, 식별 관계의 최종 확정, DB 설계와 운영 배포는 이번 승인 범위가 아님. 추가 수집 불필요. D01 전체 스키마 미검증 및 F08/F12/R01/R03 ZIP 유지.

## 한계 및 독립 판단
Linux 비특권 Python 3.13.5. 개발 시험 활성화 파일 기준 125/126(잠금 전제 1 실패), 메모리에서 RECOVERY_ENABLED=False 적용한 정책 시험 126/126. 신규 독립 9/10. 기존 fixture 생성 도구를 일부 재사용했지만 추가 합성 값/기대 결과/경합 조건은 독립 정의. 643개 경로 기계적 검증은 고정 경로 선택 자체의 업무적 타당성 전수 검증이 아니다. Windows 8/8은 제출 요약만 확인. 실제 Windows/NTFS, 실제 원본 분석 결과, 실제 재식별 가능성, 현지 Git/해시, 운영 규모 성능 직접 미검증. 기존 전체 회귀 및 실제 API 호출 없음. F13은 동시 변경 금지 전제와 구분하여 MEDIUM/OPEN, 비차단(불변 입력 조건)으로 판단. 이행 조건 미충족 시 로컬 분석 및 공유 보류. 전체 재감사는 요구하지 않음.
