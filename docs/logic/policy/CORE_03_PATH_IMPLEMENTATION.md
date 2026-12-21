# CORE-03 중앙 경로 관리 — 상세 구현 명세

기준일: 2026-11-30. 상태: 사용자 구현 진행 승인 / 자체 구현 및 Linux 테스트 완료 / Windows·운영 연결 검증 대기. CORE-02 Windows 79개 PASS는 사용자 제공 실행 결과 기준. 이 문서는 신규 경로 연결 또는 디렉터리 생성 승인이 아니다.

## 1. 근거와 범위
- DEVELOPMENT_ENVIRONMENT.md §3~5: 명시적 루트, CWD 독립, 테스트 격리, 누락 오류, 운영 DB/인증 파일 임의 생성 금지.
- COMPANYDATA_LAYOUT.md의 기존 구조/목표 구조 구분, DB_LAYOUT.md §7의 신규 공통 백업/출력 목표. ProductsDB.db와 LogisticsOperations.db 명칭은 기존 합의. 실제 존재 및 접근 권한 미확인.
- DATA_HANDLING.md, LOGGING.md, IDENTIFIER_POLICY.md 및 CORE-02 식별자 계약을 유지한다. V07은 미해소 상태이며 실제 경로 전환은 차단한다.
- 신규 src/logistics_core/paths.py 및 tests/unit/test_core_paths.py만 구현 예정. 표준 pathlib, enum, dataclass 및 기존 identifiers 사용. 기존 모듈, Naver/Coupang 코드 변경 없음.

## 2. 경로 계약 (제안)
`PathLayout` 불변 객체에 절대 경로인 데이터 루트와 모드(TEST 또는 LIVE 계획용)를 필수로 전달한다. 상대 경로/빈 경로/암묵적 현재 디렉터리/환경 변수 추측/홈 디렉터리 자동 탐색 금지. 모드에는 기본값 없음. 루트가 없더라도 순수 경로 계산은 가능하나 실제 접근 전 별도 검증 필요. LIVE 경로 계산은 운영 접근 허가가 아니다. 별도 승인 및 V07 확인 전 실제 운영 연결 코드를 작성하지 않는다. TEST는 테스트 호출자가 생성한 임시 디렉터리만 전달하며 운영 경로와 자동 대체하지 않는다. 테스트 계약에는 운영 데이터 루트 또는 인증정보를 전달하지 않는다. 모드 문자열 자체는 보안 경계가 아니다.

개발용 기본 경로 계산이 필요할 때만 실행 계층이 명시적인 절대 project_root로부터 project_root.parent / 'CompanyData'를 계산한다. 패키지 __file__, 설치 경로, CWD에 의존하지 않는다. EXE 배포 환경은 보류.

| API 후보 | 결과(루트 기준) |
|---|---|
| database_dir | database/ |
| products_db | database/ProductsDB.db |
| operations_db | database/LogisticsOperations.db |
| inputs_dir | data/logistics/inputs/ |
| outputs_dir | data/logistics/outputs/ |
| logs_dir | data/logistics/logs/ |
| backup_dir(kind) | backup/logistics/<kind>/ |
| raw_dir(channel, execution_code) | data/<channel>/raw/logistics_core/<account>/<YYYYMMDD>/<Q/P/F회차>/<E회차>/ |

백업 kind는 기존 설계의 day_start, sync, partial_close, final_close, invoice, recovery, manual, legacy, manifests 허용 목록으로 제한. 백업 생성/복원 및 명세는 CORE-08. raw의 logistics_core namespace와 짧은 하위 경로 형식은 신규 제안; 기존 경로와 분리하기 위한 것이며 실재 확인 아님. 예: data/naver/raw/logistics_core/NV01/20261130/Q02/E01/. 파일명은 CORE-04에서 확정(기존 full identifier 원칙 유지). channel은 계정 코드에서 추측하지 않고 호출자가 검증된 등록 정보를 전달; 안전한 소문자 ASCII 디렉터리명만 허용. 실행 코드는 CORE-02 parse_identifier로 EXECUTION 단계 확인. 채널-계정 실제 매핑 검증은 후속 등록 계층 책임. 경로 구성에는 외부 주문번호/고객정보/비밀값 사용 금지. 인증 파일 위치/계정별 credential_ref 해석은 Adapter와 V07 검증 이후 설계하며 지금은 제공하지 않는다.

## 3. 검증과 오류 처리
- 계산 함수는 파일 I/O, mkdir, 삭제, 이동, 생성, 환경변수 읽기, DB open, API 호출을 하지 않는다. 파일 존재 여부와 경로 계산 성공을 구분한다.
- 임시 환경에서만 접근 전 검사 API 후보 `require_directory`, `require_file`을 검증한다. 누락/잘못된 타입/루트 이탈/링크에 따른 이탈/접근 오류를 구분하며 자동 생성 및 다른 경로 대체 금지. 경로의 정규화·실제 해석은 검사 시 수행하고 루트 내부 여부를 확인. 경로 구성 단계에서 `..`, 절대 자식, 구분자, Windows 예약 장치명, 끝 점/공백, 제어문자 등 위험 입력 거부. 심볼릭 링크/Windows junction 검사 및 권한은 Windows 실제 검증이 필요한 부분. 검사와 실제 파일 열기 사이 경합(TOCTOU)까지 보장하지 않으며 I/O 계층에서 재검증할 책임이 있다. 경로 검사만으로 쓰기 가능/SQLite 읽기 전용 보장하지 않는다.
- 경로 길이는 CORE-04/05 실제 파일 저장 시 Windows에서 검증한다. 임의 자르기, 이름 해시 치환, 긴 경로 접두사 자동 사용 금지. 오류 발생 시 표준 오류 코드 및 안전한 진단, 실제 OS 오류 처리는 파일 I/O 계층에서 담당. 새 재시도 루프 없음.

## 4. 실제 운영 전 확인(V07)
실제 연결 전에 개발 담당자가 사용자에게 필요한 고정 경로의 존재/파일·디렉터리 유형/링크 여부/권한 및 최신 경로 설정 코드만 요청한다. 기존 네이버 output 단수, 신규 logistics outputs 복수의 차이를 유지한다. CompanyData 전체 목록이나 원본, DB 내용, 인증정보는 요청하지 않는다. 필요한 자료 미확보 시 실제 운영 연결 및 전환 차단. ProductsDB DDL은 상품 매핑 시 V02/V07 별도 요청. 새 운영 DB/백업/폴더 생성 정책 및 마이그레이션은 별도 승인. 이 단계의 임시 경로 테스트에는 실제 자료 불필요.

## 5. 완료 조건
사용자 명세 승인 후 모듈 구현, CORE_03_TEST_PLAN.md 기대 결과 검증, 기존 79개 회귀 테스트, Windows 자체 테스트. CORE-01~05 통합 독립검증 별도. 실제 운영 경로 검증과 혼동 금지.

## 6. 구현 계약 (2026-11-30)
- `PathLayout(root, mode)`는 불변 dataclass. `PathMode.TEST`, `PathMode.LIVE` enum을 명시적으로 전달한다. `company_data_root(project_root)`는 명시적 절대 프로젝트 루트의 형제 경로를 계산할 뿐 접근하지 않는다.
- LIVE는 계획용 계산만 허용한다. `require_directory`/`require_file`은 LIVE에서 파일시스템 접근 전 `LIVE_ACCESS_NOT_ENABLED`로 중단한다. TEST는 호출자가 지정한 격리 루트에만 사용한다. TEST라는 표시 자체가 운영 데이터 접근 방지 보안 경계는 아니다.
- `PathError.code`는 경로값을 포함하지 않는 오류 코드. 절대 경로 오류, 예약명/위험 구성요소, 잘못된 모드/백업 유형/채널/실행번호, 루트 외부, 누락, 유형 불일치, 접근 오류 구분. 자동 생성/대체/재시도 없음.
- 검사 API는 성공 시 해석된 절대 경로를 반환한다. 명시적 루트의 실제 해석 결과를 기준점으로 삼고, 각 하위 경로 해석 결과가 루트 내부인지 검사한다. 명시적 루트 자체의 링크/권한 검증은 V07에서 확인한다. 링크 검사와 실제 open 사이의 경합, 링크 체인의 모든 중간 경유, 하드링크, 접근권한 및 쓰기 가능성까지 보증하지 않는다. Windows junction/ACL 및 실제 경로 길이 별도 검증 필수.
- `raw_dir`의 채널은 `[a-z][a-z0-9_]*` 규칙과 Windows 예약명 제한을 적용한다. 실제 계정과 채널 등록 관계는 검증된 호출자 입력에 의존하며 이 모듈은 이를 추측하지 않는다. 식별자 길이는 절단하지 않는다.
- Python 표준 라이브러리 및 CORE-02 identifiers만 사용. `Path.is_relative_to` 사용으로 이 모듈은 Python 3.9 이상 필요(전체 프로젝트 최소 버전은 아직 미확정).
- 채널별 원본, 통합 출력 경로를 제공하지만 통합/구분 집계와 출력 기능은 구현하지 않는다. REPORT_SCOPE_REQUIREMENTS.md 보존.

## 7. CORE-03 Windows 결과 및 실제 경로 연결 시점 (2026-11-30)
- Windows 110개 PASS(사용자 보고). 실제 운영 연결 완료가 아니다.
- 기존 §4의 사전 검증은 CORE-03A에서 필수 실행한다. CORE-04 착수 전에 CORE_03A_LIVE_PATH_GATE.md의 완료 조건을 충족해야 한다. 경로 계산만 되는 현재 LIVE 구현은 유지하며 승인 및 환경 검증 이후 별도 변경한다.
- CORE-04/05에서 실제 신규 디렉터리에 대한 각 저장 모듈의 I/O와 길이 검증, CORE-06/08에서 DB/백업 기술 검증을 실시한다. 운영 DB 생성 및 이전은 별도 승인 및 스키마 검증 이후에만 수행한다.
