# DATA-02A/B — 주문·상품 자료 수집 및 합성 반출 도구 후보

> 최신 변경: QA04-R1 후보는 `docs/qa/QA04_R1_REMEDIATION_RESULT.md` 우선. 기존 26종 범위 유지, 수집/반출 별도 잠금. 실제 Windows/독립 재검증 및 자료 반출 미승인.

> 이 문서는 최초 20유형 구현의 역사 기록이다. 현재 범위/상한/합성 변경 및 검증 상태는 `DATA_02_READ_SCOPE.md`가 우선한다. 이전 명령의 잠금 조건은 유지.

기준일: 2026-12-01. 상태: 모의 응답 자체 검증 완료, QA-04 독립감사 대기. 실제 호출 잠금.

## 목적과 범위
- 사용자 확정: 별도 프로젝트/GUI 없이 scripts에서 쿠팡·네이버 조회 및 합성 반출을 자동화한다. 원본은 로컬 CompanyData에만 저장한다. 상품·주문 식별 근거를 실제로 확인한 뒤 매핑과 DB 요구사항을 협의한다.
- 기존 CORE-09 및 다른 프로그램의 제품 소스와 운영 DB를 변경하지 않는다. ProductsDB는 ERP와 독립된 쇼핑몰 상품 마스터이다.
- DATA-01 구조 확보는 완료된 범위만 기록한다. Repository 및 상품 매핑/DB 추가 필드는 DATA-02C/D 이후에 확정한다.
- 데이터 수집/합성 도구이며 운영용 Adapter, 업무 실행기, 상품관리 프로그램이 아니다.

## 구현 파일
`script/`가 아니라 `scripts/prepare_data02.py` 단일 진입점. `tests/unit/test_data02_prepare.py` 격리 시험.
- `ROUTES`, `route_request`: 채널·메서드·호스트·경로·요청 키의 고정 후보 목록, 읽기 POST 바디 검증, 경로 ID 제한.
- `Client`: 기존 쿠팡 `CoupangOrdersClient._headers` HMAC 방식 및 네이버 `auth.py` SELF bcrypt 방식에 맞춘 제한 구현. 기존 운영 클래스 import/DB 저장 경로 호출 없음. 기존 인증 코드를 직접 import하지 않고 전송 경계를 작게 유지하는 개발 판단이다.
- `transport`: urllib 표준 HTTPS TLS 검증, 리디렉션 및 환경 프록시 차단, HTTP200만 처리. 네이버 실인증 시 bcrypt 추가 의존성(현재 CORE venv 설치 여부 미확인). 기존 .env 파일에만 접근; 원본 환경변수 자동 fallback 없음. 기존 dotenv 전체 문법 지원 아님.
- `Collection`: 모의/실제 공통 수집 계획, URL 인젝션 방지, 고정 호출 수 상한, 응답 크기 제한, 자동 재시도 없음. 응답이 발견한 ID를 후보로 제한 후 상세 조회. 비정상 상태는 비정상으로 보고. 원본 JSON bytes 및 로컬 index/해시 보존. HTTP 오류 본문·토큰 응답 및 파싱 불가능한 원본은 저장하지 않음.
- `load_collection`, `export_run`, `Synth`: 동일 배치에서 저장된 응답을 재사용, 원본 해시 확인, 필드명 후보 목록 검사, 미분류 필드/인증 필드가 포함된 정상 응답은 ZIP 차단, 로컬 전용 검토 보고서 생성. 새로운 문자열/식별자/수치 생성, 공통 날짜 이동, 공개 enum 후보 및 boolean/null/빈 문자열 보존. 채널별 동일 ID 도메인 매핑. 임의 문자열은 그대로 복사하지 않는다. 검증된 파일명 및 생성 바이트만 ZIP에 포함. 원본/인증/로컬 index/원본 해시/대응표를 넣지 않는다. ZIP CRC 및 내용 확인 후 배타적 발행.

## 수집 범위 (표본; 전수 수집 아님)
쿠팡 13 조회 유형: c_daily/c_minute(상태 6종, 최근 7개 달력일/당일 최근 1시간), c_shipment/c_order/c_history(각 대표 식별값 최대 5), c_returns(최근 7일 CANCEL 및 RU/UC/CC/PR), c_return(반품 접수번호 최대 5), c_withdraw/c_exchange(최근 7일, 첫 페이지), c_products(최대 5페이지, 100/페이지), c_product/c_inventory/c_summary(각 최대 5). 주문/클레임 목록은 첫 페이지만 샘플, 상품 목록도 상한까지. 분단위 조회는 자정 직후 생략될 수 있음. 범위·권한·식별자 문법·데이터 부재에 따라 미호출/실패 가능.
네이버 7 조회 유형: n_conditional/n_changed(최근 7일의 24시간 창, 각 첫 페이지 최대 100), n_order_ids(최대 5), n_details(최대 20개 상품주문번호), n_products(최대 5페이지 100/페이지), n_origin/n_channel(각 최대 5). 가격/재고/옵션은 상품 응답에서 확인하며 별도 변경 API를 사용하지 않음. 취소/반품/교환은 주문 조회의 응답 및 변경 내역에서 관측; 실제 사례 확보 여부는 별도. 인증 토큰 요청 1회. 수집 범위는 구조 파악을 위한 개발 판단, 모든 상태·옵션 조합이 확보됐다는 의미 아님.
채널당 최대 100회(인증 포함), 응답당 8 MiB, 합계 128 MiB, 요청 간 0.3초, 전송 timeout 60초(전체 실행시간 보장 아님). 응답 미확보/페이지 상한은 향후 필요 시 범위 재검토. 자동 재조회/재시도 없음. 완전한 배치 index 없는 경우 재변환 차단. 원본 유실/손상 또는 추가 파일 발견 시 차단.

## 공식 명세 확인 근거
쿠팡: https://developers.coupang.com/ko/api
- https://developers.coupang.com/ko/api/shipments/searching-delivery-status-change-history
- https://developers.coupang.com/ko/api/returns/return-cancellation-request-list-query
- https://developers.coupang.com/ko/api/returns/query-one-return-request
- https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-date-range
- https://developers.coupang.com/ko/api/exchanges/query-a-list-of-exchange-requests
- https://developers.coupang.com/ko/api/products/product-list-paging-query
- https://developers.coupang.com/ko/api/products/querying-product
- https://developers.coupang.com/ko/api/products/query-quantitypricestatus-by-product-items
- https://developers.coupang.com/ko/api/products/query-a-summary-of-product-info
기존 주문 목록/상세 및 인증 명세는 `docs/reference/api/coupang/` 참조. 네이버: https://apicenter.commerce.naver.com/docs/commerce-api/current/
- https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product (읽기 POST)
- https://apicenter.commerce.naver.com/docs/commerce-api/current/read-origin-product-product
- https://apicenter.commerce.naver.com/docs/commerce-api/current/read-channel-product-1-product
기존 인증·주문 4종은 `docs/reference/api/naver/` 참조. 공식 웹 문서 검색 결과와 기존 첨부 소스를 기준으로 작성했으며 라이브 계정/API 버전/권한 미확인. 일부 세부 응답 규격의 검색 및 열기 결과 버전이 달랐으므로 감사에서 현재 적용 명세 재확인 필요. 네이버 원상품/채널 상세에 가격/재고/옵션 구조가 포함됨. API 메서드 자체와 업무상 부수 효과를 구분한다.

## 반출 정책 및 한계
- 고정 필드명 목록은 공식 문서·기존 소스·검토 후보를 혼합한 초기 목록이며, 모든 키의 의미/경로/타입에 대한 공식 검증은 미완료이다. 미확인 키의 자동 승인 금지. 알려진 이름이 동적 키로 사용되는 특수 경우까지 검증된 것은 아니다. 로컬 보고서의 미분류 키 이름 자체에도 개인정보가 들어갈 수 있으므로 보고서 원본을 외부 전달하지 않는다.
- 이름, 주소, 연락처, URL, 상세설명 및 자유 문장은 임의 생성 문자열로 대체한다. 실제 사용 가능한 주소/전화번호 형식을 보장하지 않는다. 인증 응답은 원본 저장·반출에서 제외. 인증 필드 발견 시 정상 응답의 ZIP 전체 차단.
- 구조, 중첩, 배열 길이, bool/null/빈 문자열 및 일부 공개 상태값을 보존한다. 미등록 enum은 치환하고 개수를 표시한다. 이런 구조적 특성과 상대 날짜 차이에도 재식별 위험이 남을 수 있다. 자동 반출은 완전한 익명화 보장이 아니다.
- 수량/가격의 원본 일치가 우연히 발생할 수 있으며, 금액·수량 합계/곱셈/제약의 정합성은 아직 보장하지 않는다. 생성 자료는 구조 및 식별 관계 분석용이며 업무 알고리즘 정답 fixture가 아니다. 날짜 형식/정밀도 및 모든 상대 시각 의미 검증도 후속 과제이다.
- ID alias는 동일 채널에서 제한된 후보만 적용. 네이버 주문 productId와 원상품/채널 번호의 동일성을 추정하지 않는다. ProductsDB/Excel과의 실제 조인 및 양 채널 공통 물리 상품 관계는 이번 코드 미구현; DB·원본 Excel 접근 없이 실제 응답을 확보한 뒤 DATA-02C에서 로컬 관계 분석 방법 확정. 기존 DATA-01 합성 DB와 독립적으로 난수화하므로 두 산출물의 임의 코드 직접 비교 금지.
- 원본과 ZIP 경로는 고정 프로젝트 형제 CompanyData, 기존 채널 raw 및 신규 data02/<run> 아래로 제한. 경로 구성요소 reparse/symlink 및 파일 hardlink 검사, 배타 파일 생성, 원본 읽기·출력 분리. Windows ACL 및 적대적 경로 교체 경합(TOCTOU)까지 증명된 것은 아님. R03 관련 독립검증 전 실제 사용 금지. 불완전 배치 재수집은 새 승인 하 새 run이며, 완성 배치는 API 없이 replay 가능. 프로세스 강제종료 후의 부분 배치 자동 재개는 미구현.

## 사용법
QA-04 전에는 `LIVE_ENABLED=False`로 수집/재변환 CLI 잠금. 플래그만으로 해제 불가. `--qa04-reviewed`는 인간 확인 표시에 불과하며 독립검증 증명 수단 아님.
- 지금: `python -X utf8 scripts\prepare_data02.py --plan` 및 `python -X utf8 -m unittest discover -s tests\unit -p "test_data02_prepare.py" -v`.
- 감사 통과 및 사용자 승인 후 별도 활성화 패치로 제공할 예정인 명령: `python -X utf8 scripts\prepare_data02.py --collect --allow-live-read --qa04-reviewed`. 완성된 raw batch 재변환: `python -X utf8 scripts\prepare_data02.py --replay <run_id> --qa04-reviewed`.
- 원본: `../CompanyData/data/{coupang,naver}/raw/data02/<run_id>/` (현지 기존 raw 루트 필수). 로컬 검토 파일: `../CompanyData/data/data02_private_review/` (외부 전달 금지).
- 합성 ZIP: `data/synthetic/DATA02_EXPORT_<uuid>.zip`. 성공 상태는 `DATA02_EXPORT_LOCAL_REVIEW_REQUIRED`, 모든 API의 완전 수집이 아님. 사용자 로컬 검토 후 반출. 원본 JSON·인증정보·운영 DB 및 로컬 검토 파일은 전달하지 않는다.

## 검증 상태
Linux Python 3.13.5, 모의 응답/임시 가상 경로만 사용: 신규 25/25, DATA-01 기존 10/10 PASS. 원문 `DATA_02_LINUX_TEST_EVIDENCE.txt`. CORE-09 R2 manifest 49/49 기준 ZIP+패치 재구성 대조. 기존 CORE 회귀 541개 이번 재실행 없음(제품 모듈 변경 없음). 실제 Windows 실행, 인증/서버 호출, 사용자 PC 최신 파일/Git, 실제 데이터 특성, 독립감사 미완료. 실제 API·CompanyData·운영 DB 접근 0. 추가 개발 및 독립감사에서 발견되는 안전 결함은 수정 후 검증한다.

## QA-04-R2 제한 수집 보완 (2026-12-01)
최신 계약은 docs/qa/QA04_R2_REMEDIATION_RESULT.md 참조. 일반 모의 sweep 한도 600과 최초 실제 실행 상한 10/채널(인증 포함)을 구분. F07 preflight_rejected 기록 및 검증, private ACL/읽기 핸들, --preflight, 두 잠금 false. 전체 26종 수집 및 실제 스키마 확인은 후속 승인 범위. 기존 반출 결함과 재식별 위험은 이번 수정에서 해결 완료로 간주하지 않는다.
