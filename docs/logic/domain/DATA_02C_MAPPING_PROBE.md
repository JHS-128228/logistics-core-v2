# DATA-02C 실제 상품 매핑 검증 도구 (잠금 후보)
기준일 2026-12-02. 사용자 승인: 구현 및 격리 자체 검증만. 실제 자료 읽기는 별도 승인 및 안전성 검증 이후. 운영용 매핑 Resolver 또는 Repository가 아니며 DB 스키마/포장 알고리즘 확정이 아니다.

## 입력 및 읽기 경계
- 기존 F13 검증기와 동일한 3 Run/5 폴더 및 126개 파일 승인 집계·marker·index/journal·원본 SHA256 확인. 동일 검증된 collection.index 및 loader 반환 객체를 사용하고 인덱스 변경을 검사한다. 조회용 원본 118개를 분석, 구조 불일치 8개는 검증하되 식별 관계에는 사용하지 않음. 요청 target 메타를 보존해 상세의 상품 문맥 확인. 저장소 전체에 대한 트랜잭션 스냅샷은 아니므로 모든 쓰기 중지 조건 유지.
- `../CompanyData/database/ProductsDB.db` 고정. 기존 private ACL/Windows NTFS 및 안전 읽기 핸들 재사용. 파일 자체를 sqlite3.connect에 전달하지 않고 검증한 원본 바이트를 메모리 DB에 deserialize; query_only 및 trusted_schema OFF, temp_store MEMORY, 실제 일반 products 테이블의 6개 고정 필드만 조회. rollback 형식만 허용, wal/shm/journal 존재 시 차단. 최대 32 MiB/20,000행, 원본 SQL 쓰기·임시 DB 파일·백업·DDL 복제 없음. 분석 중 DB/원본/Excel 작성 프로그램 종료 전제. Windows 네이티브 신규 경계 및 실제 sqlite3 deserialize 사용 가능 여부 미검증.
- 로컬 비교용 파일은 추후 사용자가 승인된 복사본을 `../CompanyData/data/data02_mapping_inputs/`에 기존 이름으로 준비. 기존 파일 이동/삭제 없음. 이름 4개 고정: `price_inventory_261201.xlsx`, `Coupang_detailinfo_261201.xlsx`, `Product_20261201_142840.csv`, `스마트스토어상품_20261201_142855.xlsx`. 지정은 개발 측 경로 제안(실제 PC 위치 미확인). 누락 파일은 FILE_MISSING, 폴더 부재/권한 실패는 BLOCKED. 파일 내용 및 실제 헤더는 이번에 읽지 않았음. 기존 채팅의 파일 구조 정보 기준의 후보 헤더만 사용. CP949/UTF-8 탭 CSV, XLSX read-only 및 data_only=False/keep_links=False, 압축/크기/행 상한 적용. 미지원/다중 헤더/시트는 미확인, 복수 옵션 셀/수식은 보류, 숫자 코드는 변환하지 않고 16자리 이상 Excel 숫자 식별번호는 보류. 네이버 등록 양식은 설명/예시 행이 있는 자료로 알려져 있어 헤더 호환성만 조사; 실제 판매 목록으로 취급하지 않는다. 실제 헤더가 다르면 추가 확인이 필요. Excel 후보 비교는 전수나 동시점 보장 아님. openpyxl 3.1.5로 합성 시험, Windows 설치 여부 미확인.

## 비교 기준
- 코드: 비어 있지 않은 정확 문자열, strip/casefold/숫자 변환 없음. ID: 양의 20자리 이하 10진 식별번호의 문자열/정수 정규화. 코드와 ID 별개.
- ProductsDB item_code 정확 일치, 누락, 비활성, 중복, 포장 필드 검증(양의 product_packs/full_box_packs, pack<=full, group/shipping_type 유효 후보), 활성 그룹별 full_box_packs 또는 동일 그룹/팩수 shipping_type 충돌 집계. 이 포장 기준은 검토 후보이며 실제 운영 제약 확정 아님. SQL 고정 필드 외 접근 안 함.
- 쿠팡: orderItems 판매자 코드→DB 후보, (sellerProductId,vendorItemId) 동일 문맥에서 상품 상세 externalVendorSku 비교. 타 상품 코드 우연 일치 불인정. 상품 상세 샘플 부족 분리.
- 네이버: 주문 sellerProductCode 및 optionManageCode→DB 후보 별도, (productId,originalProductId) 상품 목록 코드 비교; 원상품 상세 판매자코드, 원상품 내 optionCombinations 관리코드 및 ID 유일성 후보. 그룹상품은 groupProductId+originalProductId 및 표준 옵션 ID/valueName 서명 별도 비교. 채널 상세의 원상품 연결은 목록에서 유일한 관계가 있을 때만. 코드 후보 일치가 실제 옵션 선택의 정답이나 상품 매핑 확정은 아님. 다른 원상품/그룹/옵션의 코드 우연 일치 불인정. 옵션의 전체 종류 및 의미 미확정, 미확보 상세와 불일치 혼합 사례 별도 표시. 빈 옵션·잘못된 자료형 보류.
- 상품 Excel: 후보 헤더, 동일 상품/옵션 문맥 코드 및 DB 코드 비교. 복수값 셀 분해/순서 가정 금지, 네이버 Excel 옵션 ID의 API ID 도메인 동일성 미확정으로 별도 후보. 동일 식별자의 충돌/중복 표시. 행의 유효 ID 미확인 시 코드 비교 제외. 파일 누락/헤더 미확인/등록 양식은 성공 매핑으로 보지 않는다.
- API 주문 비교의 분모는 중복을 제거한 관측 상품·옵션·코드 문맥 튜플(주문 수 아님), 상세 분모는 관측 문맥과 코드의 조합; Excel은 판독한 행 기준. 개별 항목을 출력하지 않는다. 수량→포장 규칙/업무 상태 선택/배송묶음은 이번 단계 미구현. 후보의 집계만으로 자동 매핑/스키마 변경 금지.

## 출력과 승인
- 고정 key/enum과 집계 정수, Boolean만 stdout. 실제 상품코드·상품명·원본 값·동적 키·파일 경로·원본 해시·개별 연결표·예외 상세·파일/ZIP 생성 없음. 집계도 사업정보일 수 있으므로 독립검증 및 사용자 검토 전 공유 금지. F08/R01/R03 ZIP/D01 및 F12 기존 유보 그대로. 기존 활성화 RECOVERY_ENABLED=True는 이미 소진된 과거 승인, 추가 호출 및 marker 삭제 금지. 기존 제품 코드/잠금 변경 없음.
- `--plan`은 실제 자료 없이 실행 가능. `MAPPING_ENABLED=False` 상태에서는 확인 플래그를 모두 넣어도 차단. 별도 승인/감사 이후 실행 가능 상태로 변경. 실제 접근은 승인된 입력만, 별도 확인 플래그 및 쓰기 중지 조건 적용.

## 검증
Linux Python 3.13.5, openpyxl 3.1.5, 비특권 사용자 oai. 신규18/18 PASS(0.542초); 전체 기존133+신규18=151/151 PASS(7.258초), 과거 RECOVERY_ENABLED=False를 메모리에서 모의하고 실제 파일 변경 없음. 실제 활성화 상태 신규18/18 PASS. 계획 정상, 잠금 차단 확인. 기존 감사 소스 Python111/111 해시 일치 재구성(이전 감사 원본 및 문서 도구 포함). CORE 제품 소스 17개 및 기존 소스/시험 변경 없음. 전체 CORE 시험/기존 독립시험 별도 재실행 없음. 실제 자료, DB, 인증정보, API 및 사용자 PC 미접근. Windows 신규 시험, 실제 입력의 존재/헤더/버전, native 경계, 독립검증, Git 상태 미확인.
