# logistics_core_project — PROJECT_STATUS

기준일: 2026-12-02 | CORE-00~09 / QA-01~03 종결 | DATA-02 수집 종료 | DATA-02C F13~F18 VERIFIED | Mapping R3 독립 재검증 PASS / Windows native 합성 읽기 경계 PASS(사용자 보고) | 실제 입력 준비 및 로컬 읽기 승인(사용자 확인) | R3 읽기 활성화 패치 제공 / PC 활성화 해시 PASS / 실제 API·ProductsDB 비교 완료(사용자 보고) / Excel·CSV 식별 비교 미완료(기제공 수정본의 식별값 제거 및 헤더 계약 불일치) / R4 수정본 호환성 Windows44/44 PASS 및 해시 일치(사용자 보고), 제한 독립검증 PASS, 실제 수정본 재실행 사용자 승인 완료, R4 읽기 활성화 PC 해시 27/27 PASS 및 수정본 실제 재분석 성공(사용자 보고) / DATA-02C 탐색 비교 종료 / DATA-02D 핵심 업무 규칙 합의 완료 / DATA-03A-01 정수형 자동 발급 ID 승인 / DATA-03A-02 공통 상품코드 A안 승인 / DATA-03A-03 외부 ID 선택 등록 A안 승인 / DATA-03A-04 매핑 충돌 B안 승인 / DATA-03A-05 코드 예외 A안 승인 / DATA-03A-06 코드 재사용 금지 A안 승인 / DATA-03A-07 신규 등록 A안 승인 및 입고/상품관리 책임 재확인 / DATA-03A-08 원문 정확 일치 A안 승인 및 사용자 안내 명시 필수 / DATA-03A-09 채널별 복합 식별키 A안 승인(개별 API 키 계약 미검증) / 네이버 코드 우선순위 확정 / 복합 판매상품 구성 지원 및 상품관리 책임·비활성/미등록 시 업무 보류 확정 / DATA-02D-03 동일 물품 포장·완박스/관리자 지정 최대 수량·추천 포장재·규격·한진 운임·MANUAL/AUTO·ceiling·기본 C·출력명·선택 분류 합의(R10), 출력명 누락 대체 순서 확정 / 개별 필수 정보 오류 해당 배송 단위 보류 B안 확정 / 최대 포장 수량 미등록 C안→A안 확정 / 실제 운송 한도 초과 출고 불가 확정(R11), 세부 측정/중량 한도 수치·최종 매핑 미확정 | 신규 통합 ProductsDB 중앙 상품 마스터·내부 식별/외부 코드 분리 방향 합의(스키마·이관 미확정) | 추가 수집·DB 쓰기·반출 금지 | 0.1.0

상단 상태 및 마지막 갱신 기록이 현재 기준이며, 이전 단계의 판정·차단·테스트 기록은 역사적 이력이다.

## 확정 방향
- 사용자 승인: 기존 쿠팡 V3 코드에 의존하지 않는 신규 OB 공통 엔진을 독립 프로젝트로 구축. 네이버를 최초 적용 채널로 하고 쿠팡 Adapter는 향후 신규 기능으로 개발한다. 기존 프로그램의 통합·이전·전환·마이그레이션은 개발 범위에서 제외한다.
- 공통 DB/상품 마스터/계정별 업무 독립성, 원본 저장, 필수 통지, 재시도 정책은 기존 합의 유지. 실제 데이터 의존 설계는 임시안으로 유지. ProductsDB 읽기 전용; 상품 매핑 수동 관리는 상품관리 측 책임.
- 공통 문서 기준선은 이 프로젝트의 docs에서 관리. 네이버 채널 명세와 이전 역사 문서는 네이버 프로젝트에 유지. 옮긴 문서의 원래 검토안 표기는 기술 확정으로 변경하지 않는다. 최신 합의는 ARCHITECTURE §8, 이 상태 문서 및 GLOSSARY를 함께 적용한다.

- 2026-11-30 사용자 최종 확정: 신규 독립 사용 원칙은 `docs/logic/policy/NEW_ENGINE_SCOPE.md`를 우선 적용한다. 과거 문서의 기존 프로그램 전환·이관 관련 계획은 효력을 상실하며, 당시 기록으로만 보존한다. 신규 엔진 내부의 채널 통합 집계·구분 조회 및 출력은 유지한다.

## 제공 범위와 현재 상태
- 독립 패키지 골격 및 CORE-01 errors.py/retry.py, 단위 테스트 2개 구현. CORE-01 Linux 52개 PASS(기존 기록), Windows 52개 PASS(사용자 보고). 이번 단계 테스트 재실행 없음.
- 제공 `logistics_core_project.zip`의 두 모듈/두 테스트 파일이 CORE-01 구현 패치와 바이트 동일함을 재확인했다. ZIP CRC 정상. PC 최신 Git 커밋과 이후 로컬 변경 여부는 미확인.
- CORE-02 identifiers.py 및 신규 단위 테스트 27개 구현. Linux 전체 79개 PASS(기존 52개 포함). Windows 전체 79개 PASS(사용자 제공 결과). 운영 데이터, 인증정보, DB 및 API 접근 없음.
- 이전 ZIP의 ARCHITECTURE §8 및 과거 문서에는 골격만 제공한다는 당시 기록이 남아 있다. 현재 구현 현황은 본 상태 문서가 우선한다. 이전 별도 검증 게이트 갱신본을 기준으로 유지한다(PC 적용 미확인).

## 개발 순서
1. CORE-01 구현/자체 테스트 완료(사용자 PC 결과 포함); 독립검증은 CORE-01~05 통합 시점.
2. CORE-02 식별번호 및 CORE-03 경로 관리 Windows 자체 테스트 완료 → **CORE-03A 운영 경로 연결 필수 게이트** → CORE-04 원본 JSON → CORE-05 로그 → 통합 독립검증.
3. CORE-06 DB 트랜잭션 → CORE-07 동시 실행 → CORE-08 백업 → CORE-09 Session/Run 내부 관리.
4. 외부 데이터 검증(V01~V07) 이후 주문/배송/관측/클레임/포장/송장 연동. 자료 요청·검증 선행 조건은 유지. 전체 운영 DDL과 외부 변경은 별도 승인 전 금지.

## 미확정 사항
Python 3.12.10 사용자 PC 확인; 패키지 설치 도구 호환 세부 사항, 실제 계정별 인증 경로, 신규 outputs 경로 LIVE 연결 Windows 검증(기존 output 유지), 실제 API 필드 매핑/상태와 전체 스키마, 보존 기간/실행 예산, 잠금 및 복구 기술 세부 설계. 기존 NaverWork.db 및 백업의 삭제 여부 미확인. 독립 검토 프로젝트 전달 전 확정 명세 및 테스트 기대값 정리 필요.


## 2026-11-30 — 누적 자료 재구성
- 기존 제공 ZIP을 순서대로 병합하고 CORE-00 제공본으로 최신 공통 설계 및 상태 문서를 반영한 재구성본이다. 사용자 PC 최신 소스/Git 및 실제 반영은 확인하지 못했다.
- 기존 코드 변경, 실제 API 호출, 운영 DB 접근/변경, 코드 테스트 재실행 및 독립검증 없음. 이번 작업은 파일 재정리와 ZIP 검사만 수행.
- 공통 설계의 기준은 logistics_core_project/docs이며 네이버에 남은 공통 문서는 과거 기록이다. 외부 데이터 의존 설계는 임시안 유지. 다음 작업은 CORE-01 오류 분류·재시도 상세 명세 확정 및 독립검증 후 구현.

## 2026-11-30 — CORE-00 설치 보고 / CORE-01 상세 명세
- 사용자 PC에서 안내한 `import logistics_core` 명령 정상 출력 보고. import 확인은 사용자 보고 기준 PASS. 전체 설치 로그/실제 출력 원문/Python 버전/Git/최신 PC 소스는 직접 확인하지 못했다.
- 누적 ZIP 내 core 상태/설계/정책/초기 소스 및 pyproject, Naver 요구사항과 환경 문서를 열어 확인. 기존 CORE-00 기록의 미확인 설치 상태는 위 사용자 보고로 한정하여 갱신.
- `docs/logic/policy/CORE_01_RETRY_IMPLEMENTATION.md`, `CORE_01_TEST_PLAN.md` 신규 제공. 사용자 검토 및 독립 설계 검토 대기. 구체 인터페이스/예산 적용은 제안; 운영 전체 시간/호출 상한, timeout 수치, 검증 배치 및 복구는 미확정.
- 소스/테스트/운영 DB/API/인증/경로 변경 없음. 새 테스트 실행 0건. PC 문서 반영/독립검증 미확인. 다음: 명세 검토 및 독립검증 후 errors.py/retry.py 및 단위 테스트 구현.

## 2026-11-30 — CORE-01 구현 및 자체 테스트
- 사용자 상세 명세 승인 및 독립검증의 단계별 묶음 수행 합의. 이번 CORE-01의 별도 구현 전 독립검증은 생략하고 CORE-01~05 구현 후 통합 독립검증으로 이관. 이는 이번 단계에 대한 합의이며 외부 API 변경/핵심 업무 설계의 사전 검증 원칙을 일반적으로 폐지하지 않는다.
- 기준선: LOGISTICS_NAVER_CUMULATIVE_20261130.zip의 core 파일 + LOGISTICS_CORE_01_SPEC_20261130.zip. 실제 사용자 PC 최신 core 전체 파일과 Git 커밋은 직접 확인하지 못했다. CORE-00 import 성공은 사용자 보고 기준.
- 신규 src/logistics_core/errors.py, retry.py, tests/unit/test_core_errors.py, test_core_retry.py. 상세 명세 및 테스트 계획에 구현 결과/경계 추가. CORE_01_RESULT.md에 사용 계약과 검증 결과 기록. 기존 초기 패키지 __init__.py 및 pyproject.toml, 네이버/쿠팡 코드, 기존 운영 DB와 CompanyData 경로는 변경하지 않음.
- 실행 환경 Linux Python 3.13.5, `PYTHONPATH=src python -m unittest discover -s tests/unit -p "test_core_*.py" -v`: 52개 테스트 통과, 실패 0, skip 0. 테스트 로그 CORE_01_TEST_RESULT.txt. 가짜 clock, mock, 합성 오류 및 데이터만 사용. T31~34는 모의 경계 확인만 수행; 실제 Workflow/Adapter/저장/통지 통합 검증 미실시.
- 실제 운영 전체 deadline/호출 수/timeout은 미확정. Budget은 순차 실행 단위의 콜백 호출 수를 제한하며 실제 다중 HTTP 요청의 제한, 동시 실행 공유, durable intent, 계정 잠금 및 영속적 감사기록은 후속 구현. 외부 호출을 강제로 종료하거나 콜백 내부의 HTTP 중복 호출을 감지하지 않음. 재시도 모듈의 성공은 업무 전체 완료 또는 실제 외부 반영 검증을 뜻하지 않음.
- 사용자 PC 패치 반영/Windows 자체 테스트/독립검증 미실시. 운영 API 호출/운영 DB 접근 없음. 다음 단계: 사용자 PC 테스트 → CORE-02 식별번호 설계·구현; CORE-01~05 통합 독립검증 예정.

## 2026-11-30 — Windows 결과 및 자료 확보 선행 조건 확정
- 사용자 Windows 결과: `Ran 52 tests in 0.029s` / `OK`. 사용자 제공 실행 결과 기준 PASS. 전체 실행 로그, Python 버전 및 Git 커밋은 미확인.
- 추가 제공 `logistics_core_project.zip` 직접 확인: ZIP CRC 정상, errors.py/retry.py 및 두 단위 테스트 파일은 CORE-01 제공 패치와 바이트 동일. ZIP 내 기존 상태 문서는 Windows 결과 반영 전 상태였다. 이전 이력은 보존한다.
- 사용자 확정: 외부 데이터 의존 기능은 필요한 자료를 확보하고 검증한 뒤에만 상세 설계 확정 및 구현한다. 필요한 시점에 개발 담당자가 자료를 구체적으로 요청한다. 자료 없이 임의의 필드 의미, 수량, 관계, 상태 또는 기본값으로 구현하지 않는다. 미확인 범위는 차단하고 독립 기능만 진행한다.
- `VERIFICATION_DEPENDENCIES.md`에 요청·검증·차단 절차와 자료 목록을 추가. 원본 운영 자료 및 인증정보는 전달 금지. 이 변경은 문서만 수정하며 코드·DB·API 변경 또는 추가 테스트 실행 없음. PC 문서 반영 미확인.
- 다음: CORE-02 업무 식별번호 상세 설계. 내부 코드 생성·검사만 대상이며 외부 식별값이나 DB 영속 할당은 범위 밖. CORE-01~05 통합 독립검증 예정.

## 2026-11-30 — CORE-02 상세 설계
- 기존 정책/계정/Session·Run 문서, CORE-01 실제 인터페이스 확인. 식별번호 생성·파싱·유효성 검사에 한정하여 설계한다. 새 접미사 E 포함 REQ/A 계층, 정규 형식, 함수 계약은 사용자 검토 대기. 기존 식별번호 정책 자체는 변경하지 않는다.
- CORE_02_IDENTIFIER_IMPLEMENTATION.md 및 CORE_02_TEST_PLAN.md 신규. 기대 결과 28개(기존 회귀 테스트 항목 포함); 실행하지 않음. DB 영속 할당/고유성, 파일 충돌 실제 방지, 외부 계정 검증은 보류. CORE-01 인증 갱신이 request_ref를 공유하므로 별도 추적 영역 검증을 후속 단계에 명시.
- 기준 ZIP CRC 및 CORE-01 네 파일 바이트 동일 확인. 실제 코드 수정·추가 테스트·운영 API/DB 접근 없음. PC 문서 적용 미확인. V01~V07 자료 확보 선행 규칙 유지. 다음: CORE-02 명세 검토 후 구현 및 자체 테스트.

## 2026-11-30 — CORE-02 구현 및 자체 테스트
- 사용자 상세 명세 수락. 식별자 길이 우려에 대응해 직원 화면은 업무번호까지만, 개발/복구 화면은 E까지, 원본 파일/상세 로그는 REQ/A까지 표시하는 방향을 제안한다. GUI 및 로그 실제 구현은 후속 단계이며 이번 코드 변경 범위 밖이다.
- 기준: 실제 제공 logistics_core_project.zip에서 src/logistics_core, tests/unit, docs 및 패키지 설정만 선별하고 최신 CORE-02 명세 ZIP의 네 문서를 적용. CORE-01 네 파일은 기존 구현 ZIP과 바이트 동일. 현재 사용자 PC에서 이후 수정한 파일/Git 커밋 및 명세 ZIP 적용 여부는 미확인.
- 신규 identifiers.py 및 test_core_identifiers.py. 6단계 정규 식별자 생성, 파싱, 날짜/회차/부모 단계 검사. WorkKind(Q/P/F), IdentifierKind, 불변 IdentifierParts. 번호 생성은 순수 함수이며 등록, 카운터, 영속 할당, 실제 파일 생성 없음. 기존 CORE-01과 패키지 설정 변경 없음.
- Linux Python 3.13.5, PYTHONPATH=src python -m unittest discover -s tests/unit -p "test_core_*.py" -v: 79개 PASS(신규 27 + 기존 52), 실패 0, skip 0. 결과 CORE_02_TEST_RESULT.txt. 실제 Windows 신규 테스트, 독립검증, 운영 연동 미실시.
- 한계: 형식은 실제 등록/권한/유일성 보증이 아니다. 번호 99/999 이후 확장 가능하나 Python 정수 문자열 변환 한계 및 실제 DB/파일 경로 길이는 별도 고려 필요. 인증 갱신과 일반 요청의 추적키 구분, DB 회차 할당 및 실제 파일 충돌 방지는 후속 구현. 외부 데이터 의존성 V01~V07 차단 유지.
- 다음: 사용자 PC 79개 회귀 테스트 확인 → CORE-03 경로 관리 상세 설계. 경로의 실제 존재와 운영 경로 전환은 V07 자료 확인 전 확정하지 않는다.

## 2026-11-30 — CORE-02 Windows 결과 및 CORE-03 상세 설계
- 사용자 제공 결과: `Ran 79 tests in 0.052s` / `OK`. 전체 79개 통과 보고. 실행 환경 세부 버전, Git 커밋 및 개별 결과는 미확인.
- 기준: 제공 logistics_core_project.zip(CORE-01까지 포함) 및 이후 CORE-02 구현 패치. 두 ZIP CRC 정상. 이후 PC 변경은 확인하지 못했다. 기존 DEVELOPMENT_ENVIRONMENT.md, DEVELOPMENT_INSTRUCTIONS.md, COMPANYDATA_LAYOUT.md, DB_LAYOUT.md, ARCHITECTURE.md, DATA_HANDLING.md, LOGGING.md, VERIFICATION_DEPENDENCIES.md 및 식별자 소스를 확인. 이전 이력 보존.
- CORE-03은 명시적 루트를 받는 경로 계산 및 격리 테스트용 검증만 제안한다. 운영 연결/경로 전환/DB 생성/인증정보 읽기/기존 파일 변경은 하지 않는다. V07 미해소. 신규 raw namespace 및 세부 함수 계약은 제안 상태.
- 신규 상세 명세/테스트 계획 제공. 소스 변경 및 테스트 실행 0건. 실제 운영 경로 목록은 확보 필요 시 요청(고정 경로 존재 여부와 유형, 접근 권한/링크 여부 및 최신 경로 코드만; 원본 파일·인증정보 금지). 기존 output/outputs 차이 유지.
- 다음: 사용자 명세 검토 후 paths.py 및 격리 단위 테스트 구현, 기존 79개 회귀 테스트. 이후 CORE-04/05, 통합 독립검증.

## 2026-11-30 — 통합 및 구분 조회·출력 요구사항 추가
- 사용자 요청: 포장작업자는 통합 출력물을 사용하고, 출력 담당자는 채널·계정 구분 내역을 조회·출력할 수 있어야 한다. `docs/logic/domain/REPORT_SCOPE_REQUIREMENTS.md`에 기록. 업무일/회차 필터, 기준시각/스냅샷 표시 및 구분 양식은 후속 상세 설계 제안. 역할별 접근권한 및 한진 통합 출력은 미확정.
- 근거 확인: 제공 logistics_core_project.zip의 ARCHITECTURE, DB_LAYOUT, DB_SESSION_RUN_CORE, ORDER_QUERY, COMPANYDATA_LAYOUT 및 CORE-03 명세 ZIP의 상태/경로 문서. 최신 PC 전체는 미확인(업로드본 CORE-01, CORE-02는 제공 패치).
- CORE-03 경로 설계 범위 변경 없음. 출력/집계/GUI 구현은 후속 단계이며 외부 데이터 검증 선행 규칙 유지. 문서만 추가/갱신; 소스/DB/API 변경 및 테스트 실행 없음. 사용자 PC 반영 및 독립검증 미확인. 다음: CORE-03 상세 명세 승인 후 경로 모듈 구현.

## 2026-11-30 — CORE-03 구현 및 자체 테스트
- 사용자 진행 승인. 기준: 실제 `logistics_core_project.zip`(CORE-01까지) 및 CORE-02 구현, CORE-03 명세, REPORT_SCOPE 갱신 패치. CORE-01 소스/테스트 4개 기존 제공본과 바이트 동일 확인. 이후 PC 별도 변경/Git 미확인.
- 신규 paths.py 및 test_core_paths.py. 명시적 절대 루트 및 모드, 공통 DB·입출력·로그·백업과 채널별 원본 경로 계산, TEST 경로 존재/유형/경계 검사. LIVE 검사 접근은 차단. 기존 코드 및 테스트 무변경. 운영 DB/API/인증정보 접근 또는 경로 생성/전환 없음.
- Linux Python 3.13.5: 기존 79개 사전 회귀 PASS. 전체 110개 PASS(신규 31 + 기존 79), 실패 0, skip 0. 최초 테스트 인덱스 오류 수정 후 전체 재실행. 상세 결과 CORE_03_RESULT.md, CORE_03_TEST_RESULT.txt. Windows 자체 테스트 미실시. 링크 생성 불가 환경에서는 해당 테스트 skip 가능.
- REPORT_SCOPE_REQUIREMENTS.md의 통합/구분 조회 및 출력 요구 유지. 포장 체크리스트 기존 규칙의 세부 재확인 및 구현은 실제 상품·주문 검증 후 진행. CORE-03은 경로만 담당.
- V07 및 실제 운영 경로 권한/링크/길이 미확인. 자료 요청과 검증 전 운영 연결 금지. TEST 루트 자체의 신뢰 및 검사-열기 경합은 후속 I/O 검증. 실제 PC 반영, 독립검증 미확인. 다음: Windows 110개 테스트 확인 → CORE-04 원본 JSON 저장 상세 설계.

## 2026-11-30 — CORE-03 Windows 결과 및 CORE-03A 필수 게이트
- 사용자 제공 결과: `Ran 110 tests in 2.162s` / `OK`. Windows 전체 PASS(사용자 보고); Python 버전, 개별 실행 로그 및 최신 Git 커밋은 미확인. 이번 문서 작업에서 테스트를 재실행하지 않았다.
- 사용자 요구: 실제 운영 경로 연결 시점을 명확히 명시하고 무기한 미루지 않는다. 이에 개발 순서 변경안으로 CORE-03A를 CORE-04 앞의 필수 게이트로 지정한다. 세부 신규 경로 생성 및 쓰기 검증은 명시 승인 후 실시.
- 현재 paths.py의 LIVE는 계산만 허용하며 require_file/require_directory는 LIVE_ACCESS_NOT_ENABLED로 차단한다. 이 문서 변경으로 LIVE가 활성화되지 않는다.
- CORE_03A_LIVE_PATH_GATE.md에 자료 요청, 확인 항목, 연결 범위, 종료 기준 및 후속 실제 사용 검증 시점을 명시. V07을 환경/경로(V07-A)와 스키마/잠금/업무 연동(V07-B)으로 분리 추적하되 원래 V07 전체 검증을 면제하지 않는다.
- 기준: 실제 제공 logistics_core_project.zip, CORE-02 구현 패치의 검증 의존성 문서, CORE-03 구현 ZIP의 상태/경로 명세 및 paths.py, DEVELOPMENT_ENVIRONMENT.md, DEVELOPMENT_INSTRUCTIONS.md. 최신 PC 전체 소스/로컬 문서 변경 미확인.
- 현재 상태: CORE-03A BLOCKED(로컬 환경 증거 및 연결 구현/검증 미완료). CORE-04 착수 전 해소. 기존 출력물 구분 요구 유지. 문서 변경만 수행. 실제 운영 파일/DB/인증정보 접근, API 호출, 경로 생성/변경, 소스 수정, 독립검증 없음. PC 반영 미확인.

## 2026-11-30 — CORE-03A 초기 경로 진단 및 준비 도구 제공
- 사용자 PC Python 3.12.10 확인(사용자 제공 CMD 결과). CompanyData, database, ProductsDB.db(파일), data, data/naver, data/naver/raw, data/naver/output, data/coupang, backup 존재, 보고된 항목 reparse=False. 신규 LogisticsOperations.db와 신규 raw namespace, data/logistics 및 backup/logistics 미존재. 운영 DB 내용과 실제 권한은 미확인.
- 제공 쿠팡 runtime_paths.py 및 네이버 paths.py를 직접 대조: 기존 네이버 output 단수 및 raw, 쿠팡 outputs/inputs/logs/backup/coupang과 신규 전용 경로는 설정상 직접 충돌하지 않는다. 최신 PC 소스와 전체 경로 사용처는 미확인.
- 신규 scripts/core03a_prepare_paths.py: 명시 루트, 기존 경로/상위 링크 검사, 신규 경로 미존재 확인, 대표 경로 길이 검사. --apply 명시 실행 시 지정 17개 폴더 생성, 14개 신규 대상의 고유 합성 파일 생성/읽기/삭제 및 raw 2곳의 계층 생성 검증. 기존 파일 변경 금지. 실패시 생성된 폴더 유지 및 결과 출력, 자동 재실행 금지. 파일 시스템 경합까지 보장하지 않으므로 최초 준비 작업은 다른 신규 엔진 프로세스 미실행 상태에서 수행.
- Linux 임시 합성 경로에서 READY, APPLY, 정리, 더미 DB 유지, 중복 실행 차단, 링크 충돌 차단, 권한 오류 모의 차단 확인. Windows 실경로 검증, 실제 ACL 정책 검토, LIVE 연결 구현, 110개 회귀 재실행 및 독립검증은 하지 않았다.
- CORE-03A는 여전히 BLOCKED. 다음: 사용자 Windows 준비 도구 결과 PATHS_PREPARED 확인 → LIVE 신규 전용 경로 검사/연결 구현 → Windows 회귀 및 연결 검증 → CORE-03A 종료 → CORE-04. 운영 API/DB/인증 파일 사용 금지 유지.

## 2026-11-30 — 신규 엔진 독립 사용 범위 확정
- 사용자 확정: 기존 쿠팡 프로그램과 신규 엔진을 통합하거나 전환할 필요가 없다. 기존 프로그램은 정상 운영 중(사용자 보고). 신규 엔진은 독립적으로 새롭게 사용한다. 기존 운영 DB·이력·출력·백업을 복사/변환/이전하거나 신규 DB에 합치는 작업은 제외한다. 기존 프로그램의 종료·전환 절차를 개발 일정에 두지 않는다.
- 신규 LogisticsOperations.db는 확정 스키마 및 승인 이후 신규 생성한다. ProductsDB는 기존 합의대로 읽기 전용 참조하며, 실제 스키마 검증 전 연동하지 않는다. 기존 소스 및 업무 규칙은 설계 참고용이다. 신규 엔진 자체의 채널·계정 통합 집계 및 구분 출력 요구사항은 유지한다.
- CORE-03A는 신규 전용 경로 준비 및 연결만 담당한다. 기존 쿠팡의 경로 재설정·자료 이관 및 전환 검증은 하지 않는다. 초기 경로 진단은 확인됐으며 준비 도구 실행 결과, LIVE 연결, Windows 검증은 아직 미확인. CORE-04 착수 전 CORE-03A 완료 조건 유지.
- 기준: 직전 제공 PATH_PREPARE ZIP의 상태/게이트 문서 및 준비 스크립트, 업로드 core ZIP의 ARCHITECTURE/DB_LAYOUT/COMPANYDATA_LAYOUT. 과거 문서 내 전환·이관 문구는 신규 정책으로 대체한다. 이번 패치는 신규 정책, 상태 문서, 게이트 문서만 포함한다. 최신 사용자 PC의 추가 수정은 미확인. 소스 수정·테스트·운영 DB/API 접근·디렉터리 변경 없음. PC 적용 미확인.


## 2026-11-30 — CORE-03A 디렉터리 준비 결과 및 LIVE 연결 구현
- 사용자 제공 Windows 결과: Python 3.12.10, READY → PATHS_PREPARED. 17개 신규 디렉터리 생성, 14개 합성 파일 생성/읽기/삭제 검증, raw 계층 2개 검증, 대표 경로 136 UTF-16 단위, API 호출/DB 내용 조회/DB 쓰기 각각 0. 이 결과는 사용자 실행 보고 기준이며 실제 PC 파일을 직접 확인하지 않았다. 준비 도구는 재실행하지 않는다.
- 기존 프로그램과 DB의 통합·이전·전환·마이그레이션 및 동기화는 제외. 신규 엔진은 신규 DB에서 시작하며 자체 수집한 데이터의 통합/구분 조회 및 출력만 유지. NEW_ENGINE_SCOPE.md 우선 적용.
- 변경: paths.py에 명시적 PathLayout.connect_live(root) 추가. 준비된 14개 신규 leaf의 경로 메타데이터를 확인하고 해당 영역의 후손만 require_file/require_directory 허용. 기본 LIVE 생성은 계속 계산 전용. 기존 DB/인증/출력 경로 검사 차단, 모든 상위 경로의 symlink/reparse 검사, 자동 생성/대체/내용 열기 없음. 실제 파일 쓰기 기능은 CORE-04/05에서 구현한다.
- 신규 tests/unit/test_core_live_paths.py, scripts/core03a_check_connection.py. 기준: 제공 logistics_core_project.zip(CORE-01)과 CORE-02/03 구현 패치, CORE-03A gate/prepare 및 독립 범위 갱신 ZIP. 최신 PC 전체/Git 및 별도 변경 미확인. 기존 테스트 변경 없음.
- Linux Python 3.13.5, PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v: 121개 PASS(기존 110 + 신규 11), 실패 0, skip 0. 실제 Windows 신규 코드 검증은 미실시. 독립검증 미실시. 운영 파일/DB/인증/API 접근 없음. 실제 로컬 진단은 Windows에서 실행해야 한다.
- 제한: connect_live는 경로 메타데이터 연결이며 실제 과거 쓰기 검증 증명, 모든 ACL/경합 안전, 임의 길이 파일명 또는 모든 향후 채널을 보장하지 않는다. 각 I/O 단계에서 경계와 길이 재검증 필요. DB 경로는 계산만 가능, 내용 접근/생성 금지. Windows 연결 진단 LIVE_PATHS_CONNECTED(14개) 및 회귀 테스트 결과 확인 전 CORE-03A 완료 및 CORE-04 착수 금지. V07-B 및 V01~06 검증 선행 조건 유지.

## 2026-11-30 — CORE-03A 종료 / CORE-04 상세 설계
- 사용자 제공 Windows 결과: Python 3.12.10, `Ran 121 tests in 0.985s`, `OK`; `core03a_check_connection.py` 결과 LIVE_PATHS_CONNECTED, 승인된 신규 leaf 14개, API/DB content reads/DB writes/files_created 각각 0. 이전 PATHS_PREPARED 17개 생성, 14개 I/O 및 raw 2개 검증과 합쳐 CORE-03A 범위 PASS(사용자 보고). V07-A 경로 연결 완료. ACL 전체 감사, 동시 경합, 모든 길이/파일명 및 각 실제 I/O는 보장하지 않는다. V07-B 및 V01~06 유지.
- CORE-04 원본 응답 저장 상세 설계와 테스트 계획 제공. 기존 DATA_HANDLING/RETRY/IDENTIFIER_POLICY와 CORE-03A paths.py 기준. 제안: 짧은 leaf 파일명, 바이트 보존/해시, 원자적 비덮어쓰기 게시, 명시적인 비밀정보 판정 입력 및 실패 분류. 승인 대기이며 코드/테스트 신규 실행 없음.
- CORE-04 종료 필수: 격리 자체 테스트/기존 회귀, Windows 테스트, 승인된 신규 raw 경로에서 합성 바이트 저장·충돌·길이·실패 복구 검증. CORE-05 이전 완료. 실제 주문/인증/API/운영 DB 불필요, 미검증 외부 응답 분류는 Adapter 구현 전 자료 요청 및 검증. 기존 프로그램 이전·전환·DB 이관 없음.
- 현재 기준은 제공 core ZIP 및 이후 제공 패치/사용자 결과. 최신 PC 전체/Git과 별도 수정 미확인. 문서 갱신본 PC 반영 미확인. 독립검증 CORE-01~05 이후.

## 2026-11-30 — CORE-04 구현 및 향후 수집 방식 확정
- 사용자 승인: 공식 API(JSON) 우선, API 미제공 채널은 페이지 직접 추출 우선, 불가 시 Excel 첨부 비상 수단. 웹/Excel 수집 구현은 신규 통합 프로그램 완성 후. COLLECTION_EXTENSION_REQUIREMENTS.md 신규. CORE-04는 형식 독립적인 원본 bytes 보존만 담당.
- 실제 제공 core ZIP 및 후속 패치로 재구성한 소스 확인, CORE-04 상세 명세 및 기존 정책 확인. 사전 회귀 121 PASS. 신규 raw_store.py, test_core_raw_store.py, core04_check_raw_storage.py. 기존 코드 및 테스트 변경 없음. 기존 프로그램/운영 DB/API/인증정보 접근 없음.
- 원본 bytes/길이/SHA-256, JSON/.bin, 비덮어쓰기 hard link 게시, 안전한 저장 전 실패 재시도, 실패 후 이미 게시된 참조 보존. 제거본 파일명 표지, 필수 purpose 입력, 안전한 메타데이터는 CORE-05에서 확정하는 구현 결정 기록. 실제 민감값 판정은 미검증. CORE_04_RESULT.md 참조.
- Linux Python 3.13.5 전체 160개 PASS(121+39), 실패 0, skip 0. Linux 임시 CompanyData 신규 14 leaf 기반 두 채널 probe 함수 모두 PASS; 실제 Windows 권한/하드링크/경로는 미검증. PC에서 Windows 회귀 및 실제 신규 raw 경로 합성 probe `RAW_STORAGE_VERIFIED` 두 채널 통과까지 CORE-04 종료 금지 및 CORE-05 차단. 실패 주입은 모의 fsync EBUSY.
- 실제 주문 저장 전 보존/ACL/민감정보 판정 자료 확보 필수. 경합/영속 번호와 감사 연계는 CORE-05/07/09 명시 검증. 기존 프로그램 이전·통합·전환 없음. 최신 PC 전체 및 Git, 패치 반영, 독립검증 미확인. 독립검증은 CORE-01~05 통합 시점.

## 2026-11-30 — CORE-04 Windows 종료 및 CORE-05 상세 설계
- 사용자 결과: Ran 160 tests in 5.281s / OK; RAW_STORAGE_VERIFIED, Python 3.12.10, naver/coupang stored/collision_blocked/retry_verified/cleanup 모두 true, 대표 길이 122/124 UTF-16 단위, API/DB 조회/쓰기 0, 합성 fsync EBUSY 각 1회. CORE-04 종료 조건 충족(사용자 실행 보고).
- 사용자 확정: 실제 주문 개인정보 자동 판별/마스킹 구현 제외. 원본 보존, 인증 목적 응답 제외, 비밀값 노출 방지, 로컬 자료 보호 및 보존 정책 유지. Adapter의 응답별 저장 적격성 판단은 실제 자료 확인 후 구현한다.
- 기준: CORE-00~04 제공 ZIP 및 중간 패치를 재구성. 실제 LOGGING/DATA_HANDLING/RETRY/IDENTIFIER_POLICY, retry.py/raw_store.py/paths.py/identifiers.py/errors.py 및 검증 의존성 확인. Linux Python 3.13.5에서 PYTHONPATH=src python -m unittest discover -s tests/unit -p test_core_*.py (pattern quoted) 실행: 160 PASS, 실패 0, skip 0, 0.138초. 최신 PC 전체 소스/Git 및 로컬 변경은 미확인.
- CORE-05 상세 명세/32개 검증 항목 신규 제공. 실행별 JSONL, 명시적 사건별 필드, 역할 구분, 기록 실패/재시도 경계는 신규 설계 제안. 기존 코드/테스트 수정 없음. 신규 로그 테스트 실행 0. 실제 운영 파일/DB/API/인증 접근 없음.
- 완료 필수: Linux/Windows 회귀 및 신규 테스트, 실제 승인 logs 경로 합성 검증 LOG_STORAGE_VERIFIED. 이후 최신 소스 ZIP 요청 및 QA-01 통합 독립검증; 중요 결함 해결/재검증 후 CORE-06. 기존 프로그램 이전/전환 없음.

## 2026-11-30 — CORE-05 구현 및 자체 테스트
- 사용자 승인: Work Log / Technical Log / Audit Trail. Work Log는 동일 기술 JSONL을 기반으로 한국어 표시; DB 감사 기록은 CORE-06 및 CORE-09/실제 업무 구현. 신규 event_log.py, test_core_event_log.py, core05_check_logging.py. 기존 소스/테스트 변경 없음.
- 실제 제공 core ZIP과 후속 패치를 재구성, 기존 160 PASS, Linux Python 3.13.5 전체 198 PASS(신규 38), 실패 0, skip 0. 임시 CompanyData에서 실제 합성 probe 함수 성공. 실제 운영 경로 및 Windows 결과 미확인. CORE_05_RESULT.md 및 CORE_05_TEST_RESULT.txt 참고.
- 기술 구현 결정: 배타 생성, 단일 writer, 명시 budget에서 안전한 open 실패만 재시도, 불확실 append 차단, 기존 저장 경로 헬퍼 재사용. 로그의 업무용 표시와 상세 기록은 동일 사건에서 생성. 감사 진단은 실제 감사 DB가 아님. 원본 고객정보 자동 판별/마스킹 미구현. 기존 프로그램 통합/전환/이전 없음.
- 다음 필수: Windows 198개 회귀 테스트 + LOG_STORAGE_VERIFIED 실제 승인 경로 합성 검사 → 최신 사용자 PC 안전 ZIP 요청 → QA-01 독립검증 → 중요 결함 해결 및 재검증 후 CORE-06. V01~06/V07-B와 운영 전 보존/ACL 및 실제 데이터 자료 요청 선행 조건 유지. 최신 PC 전체/Git 및 반영 미확인. 운영 API/DB/인증정보 접근 없음.

## 2026-11-30 — CORE-05 Windows 검증 완료 / QA-01 착수 준비
- 사용자 제공 실행 결과: `Ran 198 tests in 11.726s` / `OK`. Windows Python 3.12.10, `core05_check_logging.py` 결과 `LOG_STORAGE_VERIFIED`. 업무용 표시, 원본 참조, 충돌 차단, 재시도, 순서, 불확실 append 차단, 정리 모두 true. 대표 경로 길이 102 UTF-16 단위. 실패 주입은 synthetic open EBUSY 및 fsync EBUSY. API 호출, DB 내용 조회, DB 쓰기 각각 0(사용자 출력 기준).
- CORE-05 자체 검증 종료 조건 충족(사용자 보고 기준). 실제 주문 데이터 연동, 다중 프로세스 및 중단 후 복구, DB 감사 기록, 독립검증은 미완료. 실제 PC 최신 소스 및 Git 커밋은 미확인. 이번 문서 갱신은 CORE-05 구현 ZIP 내부 상태 문서를 기준으로 하며 별도 코드 변경이나 테스트 재실행 없음.
- 다음 필수 단계 QA-01: 사용자 PC 최신 logistics_core_project 안전 ZIP 확보, 기준 버전 고정, 독립 검토 프로젝트에 CORE-01~05 및 03A 소스/요구사항/테스트 기록 제공. 독립적인 합성 시나리오와 경계 테스트, 모듈 간 계약, 재전송/중첩 재시도/저장 충돌/로그 실패 처리, 경로 분리, 과잉 설계 검토. 중요 결함 해결 및 재검증 후 CORE-06 착수. 운영 데이터·인증정보·실제 로그·운영 DB·CompanyData는 공유 금지. 외부 데이터 의존성 검증 및 운영 전 보존/접근 정책 게이트 유지.


## 2026-11-30 — QA-01 독립감사 FAIL / 수정 단계 진입 대기
- 감사 대상 ZIP SHA-256 `95cb5592c305bba66883ee90b8b72b9f1195c28080af616058599d45e47baf1d`과 현재 제공 logistics_core_project.zip 일치. Git 및 ZIP 이후 PC 변경 미확인.
- 독립감사: 기존 198 PASS; 독립 38 중 25 PASS, 12 FAIL, 1 ERROR. 현재 결함 HIGH 4(F01~F04), MEDIUM 3(F05~F07), CRITICAL 확정 0. 후속 위험 R01~R04, 설계 위험/제안 D01~D09. 감사 판정 FAIL.
- 개발 측 Linux Python 3.13.5 격리 재현: 기존 198 PASS(0.199초); 독립 38 중 25 PASS/12 FAIL/1 ERROR(0.079초), 동일 실패 목록. 소스 및 감사 테스트만 사용, 운영 API/DB/CompanyData 접근 없음. 수정 후 테스트 및 독립 재검증 미실시.
- `docs/qa/QA01_REMEDIATION_PLAN.md`에 결함별 수정 방향, 후속 위험의 필수 게이트, 재검증 및 CORE-06 착수 기준 작성. 사용자 승인 전 수정 계획 제안 상태. 현재 코드 변경 없음. 실제 PC 문서 반영 미확인.
- CORE-06 구현 차단. QA-01 F01~F07 수정, CORE-06 DB 계약 설계 확정, Windows 격리 검증 및 독립 재검증, 사용자 결정 이후 착수. 후속 위험을 현재 완료 처리하지 않는다. 운영 자료/인증정보 업로드 금지 유지.

## 2026-11-30 — QA-01-R1 개발 측 수정
- 감사 ZIP SHA-256 일치. F01~F03 수용, retry.py/errors.py 변경. 기존 test_T21_db_unsafe 기대값 안전 계약 강화 및 test_core_qa01_r1.py 신규 13개. 원본/로그/경로 코드 유지.
- Linux Python 3.13.5 전체 211 PASS, 실패 0, skip 0. 감사 원본 38개 재실행 29 PASS/9 FAIL/0 ERROR, R08/F18/R04/R09 통과. 남은 실패는 F04~F07 및 후속 R01~04. QA01_R1_RESULT.md와 실행 로그 참조.
- Windows 적용/실행 미확인. CORE-06 차단 및 감사 FAIL 유지. R2 → R3 → R4 Windows 통합 검증 → R5 독립 재검증. 실제 API, 운영 DB, CompanyData 접근 없음. 기존 프로그램 이관/전환/통합 없음. 실제 데이터 의존성 게이트 유지.


## 2026-11-30 — QA-01-R1 Windows 검증 / QA-01-R2 F04 수정
- R1 사용자 PC 결과: `Ran 211 tests in 9.654s` / `OK` (사용자 제공). R1 Windows 회귀 PASS. 기준은 감사 원본 ZIP 및 제공 R1 패치 재구성; 별도 PC 변경/Git 미확인.
- R2: F04 수용. `raw_store.py` save_response/StorageResult/PublicationState, `errors.py` classify, `retry.py` _run, `event_log.py` record_attempt/storage 변경. 새 게시 상태 NOT_PUBLISHED/PUBLISHED/UNCERTAIN; 불확실 BLOCKED/PUBLISH_UNCERTAIN, 자동 재게시 없음; 최초 저장 오류와 정리 오류 분리; 대상 참조/기대 해시/크기, 남은 임시 파일 참조 반환. 기술 로그에는 확정 원본 참조와 후보 참조를 분리. 기존 재시도 횟수, 파일 형식, 경로, 원본 보존 유지. F05~F07 로그 개선은 R3.
- Linux Python 3.13.5: 기존 211 + 신규 10 = 221 PASS, 실패/skip 0. 감사 원본 38개: 31 PASS, 7 FAIL, ERROR/skip 0. F04/F20 재현 통과; F03/F10도 유지. 남은 실패 F12/F13/F14(F05~07), F06/F16/F19/R14(R01~04). 격리된 합성 LIVE형 임시 트리에서 기존 CORE-04 양 채널 및 CORE-05 probe 함수 통과. 실제 PC 환경/운영 데이터 검증 아님.
- R2 Windows 적용 및 검증 대기. 독립감사 FAIL 및 CORE-06 착수 차단 유지. R3 F05~F07 → R4 Windows 통합 검증 및 CORE-06 선행 계약 확정 → R5 독립 재검증 및 사용자 결정. R01~04/D01~09/V01~06/V07-B 게이트 유지. 운영 DB, 인증정보, API 및 실제 CompanyData 접근 없음. 기존 프로그램 통합/이전/전환 없음.


## 2026-11-30 — QA-01-R2 Windows 검증 / R3 F05~F07 수정
- R2 사용자 PC 결과: `Ran 221 tests in 7.771s` / `OK`. Windows PASS는 사용자 제공 결과이며 PC 전체 소스/커밋은 미확인.
- 기준: 감사 대상 logistics_core_project.zip + R1/R2 제공 패치; 실제 모듈·요구사항·감사 재현 코드 확인. F05~F07 수용. `retry.py` OperationContext/execute/_run, `event_log.py` LogError/_emit/record_attempt/work_view 변경. 기존 정책 및 저장/경로 코드 유지.
- F05: 정해진 오류코드 기반 한국어 원인/조치, 원인 미확인 명시, 게시 불확실·기록 실패 시 자동 재호출 금지. 권한/용량의 구체 원인이 알려지지 않으면 추정하지 않음. F06: 독립 AUTH와 AUTH_REFRESH 및 부모 요청 분리; 실제 Adapter 호출 식별자 할당은 후속 계약. F07: 예산/횟수/기한/취소 중단 사유와 최초/최종 I/O 코드, 시도 횟수, retry_status, append_uncertain 보존. 결정적인 I/O 실패의 code 유지, 제어 중단은 code에 중단 사유 반환. 기존 예외 문자열에는 마지막 I/O 코드도 유지.
- Linux Python 3.13.5: 기존 221 + 신규 15 = 236 PASS, 실패/skip 0. 테스트 오류 주입 범위가 공유 os.fsync에 영향을 주는 테스트 문제를 수정 후 재실행. 기존 테스트 변경 없음. 감사 원본 38개 재실행 34 PASS/4 FAIL/0 ERROR, F12/F13/F14 통과. 남은 F06/F16/F19/R14는 감사의 R01~R04이며 미해결. 임시 TEST 경로 CORE-05 probe 통과. 실제 운영 경로 재검증 아님.
- R3 Windows 적용 및 테스트 미실시. 독립감사 FAIL 및 CORE-06 착수 차단 유지. 다음 R4: Windows 전체 236개 및 합성 원본/로그 경계 통합 확인, 최신 안전 ZIP 확보, CORE-06 선행 계약 검토. R5 독립 재검증과 사용자 결정 전 CORE-06 구현 금지. R01~04/D01~09/V01~06/V07-B 게이트 유지. 운영 API/DB/실제 CompanyData 접근 없음. 기존 프로그램 통합/이전/전환 없음.

## 2026-11-30 — QA-01-R3 Windows 결과 / R4 통합 검증
- 사용자 제공 `Ran 236 tests in 12.450s` / `OK`. Windows R3 회귀 PASS(사용자 보고). PC 파일 동일성/커밋 미확인.
- 감사 대상 원본 ZIP 및 R1~R3 패치의 기록된 변경 전후 SHA-256 모두 대조 일치. 재구성 기준 Linux Python 3.13.5: 236/236 PASS, skip 0; 변경하지 않은 감사 원본 38개는 34 PASS/4 FAIL/0 ERROR. 실패는 F06/F16/F19/R14 테스트(후속 위험 R01~R04). 독립 재검증 아님.
- 격리 임시 CompanyData 모형에서 기존 CORE-04/05 probe 통합 통과. 신규 `scripts/qa01_r4_check.py`는 기존 소스·테스트·스크립트와 패키지 설정 22개 해시 확인 및 임시 디렉터리에서 동일 검증 수행. 실제 운영 경로 접근/DB/API 없음. 기존 제품 코드 변경 없음.
- D08: ARCHITECTURE 및 DATA_HANDLING의 구 경로/전환 표현 정정. NEW_ENGINE_SCOPE 우선 유지. CORE-06 선행 계약 검토안 신규 작성(D02/D03/R03 및 F02 관련), 사용자 승인 및 독립검증 전 확정/구현 금지. 실제 데이터 의존 스키마 미확정. D07 깨끗한 설치 및 지원 Python 범위 검증은 재검증 전/CORE-06 착수 전 별도 확인.
- R4 Windows 통합 검증과 최신 안전 ZIP 해시 확정 및 CORE-06 선행 계약 승인 대기. R5 독립 재검증 판정과 사용자 결정까지 CORE-06 구현 차단. 기존 FAIL 유지.

## 2026-11-30 — QA-01-R4 Windows 통합 검증 완료
- 사용자 제공 실행: `python scripts\qa01_r4_check.py`, Windows Python 3.12.10, `R4_INTEGRATION_VERIFIED`, `source_match=true`, `source_files_checked=22`. 검사 대상 22개만 기준 해시와 일치하며 전체 PC ZIP/Git 동일성은 아직 미확인.
- 양 채널 합성 raw: stored/collision_blocked/retry_verified/cleanup 모두 true; 경로 UTF-16 단위 naver 158, coupang 160. 로그: work_view/raw_reference/collision_blocked/retry_verified/sequence_verified/uncertain_append_blocked/cleanup 모두 true; 경로 138.
- 사용자 출력 기준 API 호출, 운영 DB 접근, 운영 CompanyData 접근 각각 0. 기존 Windows 236 PASS(12.450s)와 함께 R4 PC 통합 확인 통과. 실제 운영 데이터 및 전체 ACL/경합 검증은 아님.
- 이번 갱신은 R4 제공 문서를 기반으로 사용자 실행 결과만 추가. 제품 코드/테스트 변경 및 추가 테스트 실행 없음. PC 문서 반영 미확인.
- R5 준비: 최신 안전 ZIP 및 SHA-256 확정, 깨끗한 설치 검증(D07), CORE-06 선행 계약 사용자 검토 및 독립 검토. F01~F07 개발 측 수정 검증 완료, R01~R04 기존 재현 실패와 단계별 차단 유지. 독립감사 FAIL은 독립 재검증 판정 전까지 유지, CORE-06 구현 착수 차단.

## 2026-11-30 — QA-01 독립 재감사 결과 및 개발 측 검토
- 감사 식별: QA-01-R1(감사 회차 명칭; 개발 패치 R1~R4 누적). 감사 대상 logistics_core_project_QA01_R1.zip SHA-256 `a62239467ca4c3fa80660029c87328181a932764128426a6a2cd24d45a4cfcb1`은 감사 보고서 기재값. 해당 ZIP 자체는 현 개발 환경에 미제공. 기존 원본 ZIP 및 R1~R4 패치/Windows 상태 갱신본 재구성 후 감사 manifest 97개 중 93개 바이트 일치(제품/테스트/스크립트 23개 포함); 제외된 생성형 egg-info 4개 미비교. 전체 ZIP 동일성 주장 금지.
- 감사 판정 CONDITIONAL_PASS, 최초 F01~F07 VERIFIED, F08/F09 MEDIUM OPEN, QA-01 최종 종결 보류. 개발 측도 F08/F09 소스 및 독립 테스트 재현 확인하여 두 건 수용(아직 미수정).
- Linux Python 3.13.5 격리 재실행: 개발 236 PASS(0.371s), 최초 독립 38개 중 34 PASS/4 FAIL(0.075s; R01~04), 신규 14개 메서드 중 12 PASS/1 FAIL/1 ERROR 메서드(두 subtest 오류, 0.044s). 독립 재검증 자체를 대체하지 않음.
- CORE-06 상세 설계 및 시험 설계 가능. 구현은 사용자 승인된 선행 계약(D02/D03/R03 포함) 및 Windows 증거 조건 충족 후 폐기 DB에 한정. F08/F09는 감사 측 판단상 병행 가능하나 개발 측은 수정·관련 재검증 우선 진행을 제안. 사용자 결정 전 구현 차단 유지.
- Windows 사용자 원문은 채팅에서 236 PASS(12.450s), R4_INTEGRATION_VERIFIED / Python 3.12.10 / source_match=true / 22개 확인 / API·운영 DB·운영 CompanyData 접근 0으로 확인. 감사 측에 전달할 전체 실행 원문 및 새 ZIP/manifest 동일성, 깨끗한 Windows 설치 검증은 남음.
- R01~04 및 D01~09 후속 게이트 유지(D08 최초 지적 범위 VERIFIED). 실제 주문 자료 필요 단계는 요청·검증 전 구현 금지. 운영 DB 생성/연결, 기존 프로그램 통합/이전, 배포 금지.
- 이번 변경은 문서 및 재현 로그 제공만. 제품 코드/테스트 변경 없음, 운영 데이터/DB/API 접근 없음. 사용자 PC 문서 반영 미확인. 다음: F08/F09 통합 수정 → 회귀/독립 A12/A13 재실행 → Windows 검증 및 변경 범위 독립 재검증; CORE-06 선행 계약 상세 설계와 증거 확보.


## 2026-11-30 — QA-01 F08/F09 통합 수정 (FIXED_UNVERIFIED)
- 사용자 수정 승인. 감사 manifest의 제품/테스트/스크립트 Python 23개 일치한 재구성 기준에서 수정. 감사 ZIP 전체/Git/PC 동일성 미확인. F08/F09 모두 재현 및 수용; retry.py/raw_store.py/event_log.py 수정. 신규 테스트 18개, 기존 테스트 변경 없음. 최초/마지막 저장 오류와 최종 중단 사유/실제 저장 시도 수를 별도 기록하며 고정 제어 코드 공유. 스키마 1 추가 필드, 이전 work_view 호환 유지.
- Linux Python 3.13.5: 254/254 PASS, 기존 감사 34/38 PASS(후속 위험 4 FAIL), 재감사 14/14 PASS(A12/A13 포함), 신규 25개 기준 파일 및 격리 probe F08_F09_INTEGRATION_VERIFIED. 실행 원문 docs/qa/QA01_F08_F09_* 참조. 독립검증 자체를 대체하지 않음.
- 기존 F01~F07 VERIFIED, F08/F09 FIXED_UNVERIFIED; CONDITIONAL_PASS 및 QA-01 종결 보류 유지. R01~04 및 D01~09 후속 검증/실제 자료 요청 게이트 유지. 실제 Windows 적용/테스트·깨끗한 설치 및 최신 안전 ZIP·독립 재검증 대기. CORE-06 설계 가능, DB 구현은 선행 계약 승인/증거/사용자 결정 이후; 개발 측은 수정 재검증 우선. 운영 DB/API/CompanyData 접근 없음. 기존 프로그램 통합/이전 없음.

## 2026-11-30 — F08/F09 Windows 검증 완료 / 독립 재검증 대기
- 사용자 제공 Windows Python 3.12.10 결과: 254개 테스트 / 13.160s / OK, `F08_F09_INTEGRATION_VERIFIED`, source_match=true, 25개 기준 파일 해시 일치. 양 채널 raw stored/collision_blocked/retry_verified/cleanup 모두 true; 경로 163/165 UTF-16 단위. 로그 work_view/raw_reference/collision_blocked/retry_verified/sequence_verified/uncertain_append_blocked/cleanup 모두 true, 경로 143. API/운영 DB/운영 CompanyData 접근 0. 원문은 `docs/qa/QA01_F08_F09_WINDOWS_EVIDENCE.md` 참조.
- F01~F07 이전 독립 VERIFIED; F08/F09 FIXED_UNVERIFIED(개발 자체 검증 Linux 및 Windows 완료, 독립 재검증 미완료). 기존 독립 판정 CONDITIONAL_PASS 유지 및 QA-01 종결 보류. R01~R04 미해결, 기존 단계별 필수 게이트 유지.
- 최신 PC 전체 ZIP/Git 및 별도 변경은 미확인. 25개 검사 범위만 일치 확인. 새 ZIP/manifest 고정, D07 깨끗한 Windows 설치, CORE-06 선행 계약 사용자 승인 및 독립 검토가 남음. CORE-06 설계/시험 설계는 가능, 폐기 DB 구현은 선행 조건 및 사용자 결정 후에만 가능. 실제 운영 DB 생성/접근, 기존 프로그램 통합/이전/전환 및 배포 금지. 실제 데이터 의존 기능은 자료 요청/검증 선행.
- 이번 갱신은 직전 F08/F09 패치 문서에 사용자 출력만 반영. 제품 코드/테스트 수정 및 신규 테스트 실행 없음. 최신 전체 안전 ZIP을 확보하여 독립 변경 범위 재검증 요청. 감사 범위 및 최종 판정은 감사자가 독립적으로 결정. PC 문서 적용 미확인.

## 2026-11-30 — QA-01 2차 독립 재감사 및 개발 측 검토
- 감사 결과 QA01_R2_AUDIT_PACKAGE.zip 직접 확인. CONDITIONAL_PASS, F01~F09 독립 VERIFIED, F10 LOW OPEN 비차단. QA-01 정식 종결 보류.
- 감사 대상 manifest 112/112 파일 일치(재구성 기준), 대상 ZIP 자체 및 최신 PC 전체 ZIP/Git 미확인. Linux 3.13.5 재실행: 254/254 PASS, 독립 최초 34/38 PASS(유보 위험 4), R1 14/14 PASS, R2 11/13 PASS(F10 B12/B13 두 실패).
- F10 수용: 알려진 경로 오류 코드의 한국어 표시 누락. 제한 수정 우선 제안, 사용자 결정 전 미수정. D07 부분 검증: Windows 새 venv 설치/해시/전체 실행 증거 필요, 지원 Python 범위 미선언. 기존 사용자 Windows 254 PASS 및 25개 파일 확인 증거는 유지.
- CORE-06 상세/시험 설계 가능, 폐기 DB 구현은 사용자 승인된 선행 계약 및 독립 설계 검토, D07 증거 충족 이후. R01~04와 기존 D/V 게이트 유지. 운영 DB 접근/생성 및 배포 금지. 기존 프로그램 통합/이전 없음.
- 상세 docs/qa/QA01_R2_DEV_REVIEW.md 참조. 이번에는 문서 갱신과 격리 테스트 재실행만 수행, 제품/테스트 코드 변경 없음. PC 적용 미확인.

## 2026-11-30 — QA-01 F10 수정 및 D07 설치 검증 준비
- 기준: QA01_R2_AUDIT_PACKAGE.zip manifest 112/112 대조 일치(재구성 소스); 자동 생성 egg-info 4개는 새 검증 자료에서 제외. 감사 대상 전체 ZIP과 최신 PC Git 미확인. B12/B13 수정 전 재현 확인.
- 사용자 승인에 따라 F10 수용·수정. event_log.py _STORAGE_VIEW에 PATH_NOT_FOUND/PATH_WRONG_TYPE 및 기타 기존 허용 경로 오류의 고정 한국어 원인/조치 추가. 실제 저장·재시도·경로 알고리즘/스키마 변경 없음. 기존 테스트 수정 없음. 신규 6개(실제 경로 부재/유형 오류, 모의 기타 코드, 미등록 코드 차단, 기존 행 표시, 미확인 구분).
- 개발 Linux Python 3.13.5: 260/260 PASS, 기존 감사 34/38 PASS(후속 위험 R01~04 실패 유지), R1 14/14 PASS, R2 13/13 PASS(B12/B13 포함). 독립 재검증을 대체하지 않음. F01~09 VERIFIED, F10 FIXED_UNVERIFIED, CONDITIONAL_PASS 유지.
- D07: Python >=3.12,<3.14 범위 선언(개발 측 결정; Windows 대상 3.12.10, Linux 3.13.5만 구체 검증). 순수 Python wheel을 검증된 소스에서 Linux 빌드하고, 고정 manifest 및 wheel 해시 검증, 네트워크 없는 임시 venv 설치, 설치본 7개 모듈 해시/import 위치, 260개 테스트 및 합성 원본/로그 probe를 실행하는 qa01_d07_check.py 제공. 개발 Linux 새 venv 검증 PASS, 실제 Windows D07 미실시.
- 사용자 수동 제외 작업 최소화: D07 도구는 기준 파일과 검사 증거만 자동 ZIP 생성(.venv/캐시/egg-info/임의 추가 파일 제외). 기존 환경 변경 없음; 원본 ZIP에 .venv가 있다는 사실 자체로 제품 결함으로 분류하지 않음. 단 민감정보/운영자료 외부 반출 금지 및 clean-install 별도 검증은 유지. 최신 PC 별도 변경이 있다면 manifest 불일치에서 중단하고 변경 확인.
- 다음: Windows에서 단일 D07 도구 실행 및 생성 ZIP 전달 → F10/D07 관련 독립 확인 및 QA-01 종결 판단 → CORE-06 선행 계약 승인 및 독립 설계 검토 후 폐기 DB 구현. R01~04/D/V 게이트 유지. 실제 운영 DB/API/CompanyData 접근 없음, 이전·통합·전환 없음.

## 2026-11-30 — QA-01 3차 독립 재감사 PASS
- 사용자 제공 `QA01_R3_AUDIT_PACKAGE.zip`의 AUDIT_REPORT, FINDINGS, TEST_RESULT, VERDICT, CORE06_GATE 및 evidence_check를 직접 확인. 감사 대상 ZIP SHA-256(감사 보고서 기재값): `8814f2816b1f1b6e1cc0a2b6da986a9a717fa5d2a5a555798bc3482628d35043`. Git 커밋 미제공.
- 독립 판정 PASS(CORE-00~05 정의 범위). F01~F10 VERIFIED, D07 VERIFIED(정의된 설치 증거 범위), 신규 확인 제품 결함 없음. QA-01 종결 가능, 사용자 최종 결정 대기. 이 판정은 운영 안전성/배포 승인이나 전체 프로그램 검증을 의미하지 않는다.
- 감사 결과: 개발 260/260, 최초 독립 34/38(R01~04 실패 유지), R1 14/14, R2 13/13, R3 6/6, D07 차단 검증 3/3. Linux 신규 venv 직접 설치/260개 시험/모듈 7개 해시/양 채널 및 로그 probe 통과. Windows 3.12.10 제출 설치 원문(4개 명령 exit 0, 260개 시험, 7개 모듈, probe)을 감사자가 대조하여 수용; 감사자 및 개발 측의 이번 직접 Windows 실행은 아님.
- 개발 측 이번 검토: 감사 manifest 124개 중 123개는 제공된 이전 ZIP 또는 패치의 동일 경로 파일 SHA-256과 일치. `docs/qa/QA01_D07_INSTALL_EVIDENCE.txt`는 원본 미제공으로 미비교. 감사 대상 전체 ZIP 및 현재 PC/Git 동일성 미확인. 제품 코드 변경 및 테스트 재실행 없음.
- 잔존: R01~04 재현 유지/DEFERRED, D02/D03 OPEN, D01/D04~06/D09 기존 후속 게이트 유지, D08 VERIFIED. NTFS ACL/junction, 경합/전원 장애, 다중 프로세스 복구 및 실제 운영 데이터/API/DB 미검증. 실제 자료 확보 선행 조건 V01~06/V07-B 및 R/D 단계별 차단 유지.
- 다음 단계 CORE-06 상세 설계 및 독립 시험 설계 가능. 기존 `docs/qa/CORE_06_PREREQUISITE_CONTRACT_DRAFT.md`는 PROPOSED이며 승인 근거 없음. 논리 operation ID 영속성/내용 충돌/요청 시도 구분, 업무 변경·Audit Trail·반영 증거의 원자성 및 DB 고유 제약, commit 대사, 테스트 루트와 sidecar 경계, 기술 로그 실패 분리 계약을 사용자 승인 및 독립 설계 검토 후에만 폐기 DB 구현. 운영 DB 연결/생성, 실제 데이터 의존 스키마 확정, 배포 및 기존 프로그램 통합/이전/전환 금지.
- 이번 갱신은 문서만 제공. PC 반영 미확인. 이전 판정 기록은 당시 이력으로 보존하며 현재 판정은 위 PASS를 적용.


## 2026-11-30 — CORE-06 선행 계약 상세 설계
- 사용자 QA-01 종결 및 다음 단계 진행 승인. QA-01 PASS(CORE-00~05), F01~F10/D07 독립 VERIFIED 유지. R01~04 및 D02/D03 OPEN/DEFERRED 게이트 유지.
- 사용자 확정 추가 조건: `with sqlite3.connect()`만으로 연결 종료를 처리하지 않고 Cursor/Connection 명시 종료, 예외 및 Windows 실제 파일 삭제 시험 필수.
- 확인 자료: 상시 개발/환경 지침, QA01_R3_CORE06_GATE/VERDICT, 이전 CORE_06_PREREQUISITE_CONTRACT_DRAFT, DB_LAYOUT/IDENTIFIER_POLICY/VERIFICATION_DEPENDENCIES, 제공 소스 및 후속 패치. 감사 manifest 기준 제품 모듈 7개와 pyproject.toml 8/8 해시 일치. 전체 최신 PC/Git/감사 ZIP 및 이전 문서 반영은 미확인.
- 신규 상세 계약 및 테스트 계획(44개 사전 정의 시나리오), 독립 설계 검토 요청서 제공. D회차/등록·원자적 반영 증거/SQL 트랜잭션 설정/격리 경계/결과 반환 방식은 제안이며 승인·독립 검토 대기. 실제 주문 데이터 필요 없음. D02/D03 승인과 독립 선행 검토 이후 폐기 DB만 구현. 실제 신규 운영 DB 연결 게이트는 CORE-09 이후 최초 실제 DB 생성/업무 Adapter DB 연동 이전으로 명시. V01~V07-B 및 기존 자료 요청 선행 조건 유지.
- 코드/DDL 변경 없음, 신규 테스트 작성·실행 없음, 운영 DB/CompanyData/API 접근 없음. PC 적용 미확인. 다음: 사용자 상세 계약 승인 및 독립 설계 검토 → 지적 해소 → CORE-06 격리 DB 구현/자체·Windows 검증.


## 2026-11-30 — DATA-01~04 일정 확정 및 CORE-06 독립 설계 검토 요청
- 사용자 승인: CORE-06~09 및 QA-02/03 이후 DATA-01 ProductsDB 검증·읽기 전용 연결 → DATA-02 실제 네이버 자료 검증 → DATA-03 주문·배송 스키마 설계/격리 구현·검증 → DATA-04 신규 빈 운영 DB 생성·연결(별도 승인). `docs/logic/domain/DATA_DEVELOPMENT_ROADMAP.md`를 기준으로 관련 V/R/D 게이트 유지.
- QA-01 PASS는 기존 범위 유지. QA01_R3_CORE06_GATE.md 및 VERDICT, CORE-06 상세 계약/44개 검증 계획, 기존 환경·개발 지침, CORE-04 시점 검증 의존성 문서 직접 확인. 상세 기술 계약의 최종 승인 및 독립 검토 결과 반영 전 폐기 DB 구현 차단.
- 이번 작업은 문서 갱신 및 독립 설계 검토 요청서 제공만 수행. 제품 코드/DDL/테스트 변경·실행, 운영 DB/API 접근 없음. 최신 PC 전체 소스/문서 반영 및 Git 커밋 미확인. 독립 검토 결과 수신 대기.

## 2026-11-30 — CORE-06~08 착수 조건 조정 수용 및 최소 독립검토 준비
- 사용자가 전달한 감사팀 9개 조정 권고 및 개발 측 수용안에 동의. QA-01 R3 PASS 종결. 정식 구현 전 설계 감사를 핵심 안전성 계약 최소 독립검토로 대체. 필수 지적 해소 및 최종 사용자 승인 후 격리 CORE-06~08 연속 개발; 자체·회귀 시험 및 변경 이력, 단계별 완료 조건 유지. 중대한 변경/안전성 결함 재발/차단 결함만 예외 중간 검토. QA-02 통합 감사 유지.
- `CORE_06_MINIMUM_SAFETY_CONTRACT.md`, `CORE_06_08_REVIEW_PROCEDURE.md`, 갱신된 검토 요청서·상세 계약·로드맵 제공. 기존 DB01~44 시험 계획 무변경. DATA-01~04 및 R01~04/D/V 게이트 유지. SQLite Cursor/Connection 명시 종료, Windows 실제 삭제 및 반복 연결 시험 필수 유지.
- 기존 최신 상태 문서 헤더에 남아 있던 2차 재감사 CONDITIONAL_PASS 표기를 현재 PASS/종결 상태로 정정. 이전 이력 보존. 제공 ZIP/패치의 제품 모듈 7개 및 pyproject 해시 8/8을 QA-01-R3 manifest와 대조 일치. 전체 감사 ZIP/최신 PC/Git 및 문서 반영 미확인.
- 이번에는 문서만 갱신. 제품 코드·DDL·시험 변경/실행 없음. 운영 DB/API/CompanyData 접근 없음. 최소 검토 결과와 최종 사용자 승인 전 CORE-06 구현 차단 유지.

## 2026-11-30 — CORE-06~08 최소 독립검토 결과 및 착수 계약 보완
- 사용자 전달 감사팀 결과 CONDITIONAL_PASS. QA-01-R3 PASS 종결 유지. M01~M04 모두 수용하고 `docs/qa/CORE_06_MINIMUM_SAFETY_CONTRACT.md`에 구체화. 동일 의미 보완 추가 독립검토 불필요; 사용자 최종 승인 전 격리 구현 차단 유지.
- M01 신뢰 부모·권한·배타 루트 및 확인 불가 시 사전 차단. M02 등록/적용/대사 공유 예산·deadline, 단계별 누적 상한(최대 3회) 및 재진입/재시작 초기화 금지. M03 미종료/UNKNOWN 정리·삭제·교체·자동 재실행 금지, 명시적 정리 게이트. M04 CORE-08 실제 신규 백업 경로 합성 시험 별도 승인 및 완료 게이트 유지.
- DB01~44 기존 시험 유지, M01~04 추가 기대값 명시. QA-02 통합 독립감사, 단계별 자체/회귀 테스트 및 Windows 실제 종료 시험 유지. R/D/V 및 DATA-01~04 일정 불변.
- 제공 원본/후속 패치에서 재구성한 7개 제품 모듈 및 pyproject의 QA-01-R3 manifest 해시 8/8 일치(이번 대조). 전체 최신 PC/Git/감사 ZIP 및 문서 반영 미확인. 이번 문서 변경만 수행, 코드/DDL/테스트 실행 없음, 운영 DB/CompanyData/API 접근 없음. 다음: 사용자 최종 승인 → CORE-06 격리 구현 및 자체/Windows 검증 → CORE-07 → CORE-08(실제 신규 백업 경로 합성 시험 별도 승인) → QA-02.

## 2026-11-30 — CORE-06 격리 개발 승인 및 CORE-06A 구현
- 사용자가 M01~M04 반영 후 기존 일정대로 진행 승인. QA-01-R3 PASS 종결 유지; 최소 독립검토 CONDITIONAL_PASS의 계약 보완 후 사용자 승인으로 착수. 별도 추가 독립검토 불필요(예외 조건 유지). 실제 구현 검증을 완료했다는 의미가 아니다.
- 사용자 전달 기존 쿠팡 취소 장애 두 건의 교훈과 CAN-01~16을 ORDER_STATE_CHANGE_REQUIREMENTS.md 및 검증 의존성에 기록. 실제 코드/API 응답/원인 별도 검증 없음; 기존 프로그램 무변경. 상태 변경 시 최초/유효 대상 구분, 안전 영향 범위 분리, 이미 성공한 외부 작업 보존, 재개 근거 요구. 업무 스키마/상태 전이는 DATA 단계 이후.
- 기준: 제공 logistics_core_project.zip 및 R1~F10/D07 후속 패치와 M01~M04 계약 ZIP 재구성. QA01_R3 manifest의 제품 모듈 7개 + pyproject 8/8 일치. 최신 PC 전체 파일/Git 및 문서 반영 미확인.
- CORE-06A: 신규 _db_boundary.py, _db_windows_boundary.py, database.py 및 25개 테스트. 경로 경계·고정 폐기용 SQLite·명시 Cursor/Connection 종료·결과 불확실/미종료 정리 차단 기반. 기존 7개 모듈/테스트/설정 무변경. 업무 테이블 및 일반 SQL 콜백 공개 없음. 등록/작업번호/감사/대사/공유 예산 등 CORE-06 나머지는 미구현. 자동 재시도 없음. 운영 DB/API/CompanyData 접근 없음.
- Linux Python 3.13.5: 기존 260 PASS, 신규 25 PASS(일반 사용자 환경 추가 25 PASS), 전체 285 PASS(실패/오류/skip 0). 실제 연결 1000회와 rename/delete 시험 포함. Windows ACL/NTFS 실제 검증 및 잠금 해제/삭제는 미실시. Windows preflight가 경계를 확인하지 못하면 DB open 전 차단. Windows ACL native 코드는 미실행; 권한 확인 불가 시 우회 금지.
- 상세 범위·제한은 CORE_06A_RESULT.md. 다음: Windows 단일 검증 도구 실행 결과 확인 → CORE-06B 영속 등록/operation ID·원자적 Audit Trail/대사 및 M02 공유 예산 구현 → CORE-06 완료 조건 검증. CORE-07/08 및 QA-02 일정 유지. CORE-08 실제 백업 경로 별도 승인. 전체 CORE-06 및 D02/D03/R01~R04 완료 처리 금지.


## 2026-11-30 — CORE-06A Windows preflight 차단 및 ACL 진단
- 사용자 실행 결과 `CORE06A_PREFLIGHT_BLOCKED`, source_match=true, error=UNTRUSTED_WRITE_ACE. 합성 임시 루트 생성 후 보존되었다는 note가 있음. DB 연결, 신규 및 전체 회귀 시험까지 도달하지 못했다. 정확한 차단 객체 및 ACE 종류/권한은 아직 미확인. SQLite 연결 누수 증거 아님.
- 갱신 제공 `logistics_core_project.zip` SHA-256 96d27ef619c42489ef9c47ad96cf8ab7301b788c76f9d16561ad39db99908282. 내부 CORE-06A manifest 24/24 파일 일치. 최신 Git/PC의 manifest 외 파일은 미확인.
- 기존 Windows ACL 검사 정책 및 제품 코드 유지. 신규 scripts/core06a_acl_diagnose.py는 보존된 합성 루트에 대해 metadata만 읽으며 동일 검사에서 차단 객체 및 분류된 ACE 권한/flags를 표시. 실제 SID/계정명/절대경로, DB 내용 미출력. ACL 수정, 새 루트 생성, SQLite 연결, 삭제 없음. 임의 경로 입력 금지. Windows 실행 대기.
- M01/M03 유지. 차단 원인 확인 전 ACL 우회·권한 완화·관리자 실행·자동 정리 금지. CORE-06B 착수 보류. 이후 원인에 따른 최소 수정 및 전체 Windows 회귀 시험. QA-01 PASS 유지; QA-02 통합 감사 일정 유지. 운영 DB/CompanyData/API 접근 없음.

## 2026-11-30 — CORE-06A Windows ACL 원인 확인 및 수정
- 사용자 진단 출력: TEMP_ANCESTOR_0~4, TEMP_PARENT PASS; SYNTHETIC_ROOT에서 UNTRUSTED_WRITE_ACE, 소유자 CURRENT_USER. 시스템/관리자 allow 2개 및 OWNER_RIGHTS allow 1개(flags=0x03, mask=0x001F01FF). 마지막 ACE가 차단 대상. 진단은 SQLite 연결, 내용 읽기, ACL 수정 0, cleanup=false. 기존 루트는 그대로 보존한다.
- 제공 logistics_core_project.zip 및 CORE-06A 기준 manifest 24/24 일치 확인. 이전 진단 패치 적용 후 최소 변경: `_db_windows_boundary.py`의 `WindowsBoundary.check` 및 `_trusted_ace_principal`(신규), `core06a_acl_diagnose.py`의 `_acl_summary`, `core06a_check.py` 예상 수, manifest. 신규 `test_core_windows_acl.py` 8개. 기존 DB 트랜잭션/자원 정리 코드, 기존 285개 테스트 및 M01~04 계약 무변경. OWNER_RIGHTS를 객체별 검증된 소유자에 귀속하고 전역 허용하지 않음. 미신뢰 쓰기/소유권 차단 유지.
- Linux Python 3.13.5 전체 293/293 PASS(실패/오류/skip 0), 단일 검증 도구 실행 293/293 PASS, source match 25/25 및 실제 연결 1000회. ACL 신규 시험은 합성 descriptor 및 native 호출 모의로 정책 검증; 실제 Windows native ACL/SQLite 파일 잠금 해제는 아직 미검증. 결과 CORE_06A_ACL_FIX_REGRESSION.txt, CORE_06A_ACL_FIX_CHECK.txt. 실제 운영 DB/CompanyData/API 접근 없음.
- QA-01 PASS/종결 유지. 보완 계약 범위 내 구현 수정으로 QA-02 일정 유지. CORE-06B는 Windows 재실행 결과 확인 후 진행. 기존 보존 합성 폴더 자동 정리 없음. 최신 PC 전체 파일/Git/패치 반영 미확인. 전체 CORE-06 및 R/D/V 해결 처리 금지.


## 2026-11-30 — CORE-06A Windows 검증 통과
- 사용자 제출 `python scripts\core06a_check.py` 실행 결과: Python 3.12.10, 293 tests in 35.007s, OK, CORE06A_WINDOWS_VERIFIED, source_match=true, source_files_checked=25, real_connection_cycles=1000, 운영 DB/CompanyData/API 접근 0. 원문은 `CORE_06A_WINDOWS_EVIDENCE.txt` 참조(사용자 채팅 출력 전사; 전체 verbose 원문은 미제공).
- 기존 제공 ZIP과 OWNER_RIGHTS 수정 패치를 겹쳐 CORE_06A_SOURCE_SHA256.json 기준 25/25 SHA-256 일치 확인. 사용자 PC도 동일 검사 범위 일치 보고. 전체 PC 파일/Git 및 문서 반영 미확인.
- 단일 검증 도구의 preflight 및 전체 293개 시험 성공 조건 충족. 실제 연결 객체 1000개를 유지한 채 명시 종료, 재접근 실패, rename/delete 및 루트 정리 시험을 포함. 실제 Windows native ACL 검증은 이번 실행 경로 범위에서 확인; 모든 ACL 유형/경합 또는 운영 경로 안전성 검증을 의미하지 않는다.
- 앞서 보존한 실패 루트에 대한 진단 출력은 별도 과거 진단 증거이며 이번 성공한 신규 루트 시험과 구분한다. 기존 루트 삭제/재사용/ACL 변경 없음(개발 측 이번 작업). PC의 기존 보존 루트 상태는 미확인.
- CORE-06A 완료(정의된 격리 기반 검증 범위). CORE-06B 다음: 영속 작업 등록/논리 D번호/동결 계획 digest, 업무 변경·Audit Trail·APPLIED 증거 원자성, commit 불확실 대사, M02 공유 예산, 기존 retry/log 연계. 기존 293개 회귀와 명시 종료 조건 유지. DB01~44 및 M01~04 추가 계획 전체 완료는 아님. D02/D03/R/D/V 잔존, CORE-07/08 및 QA-02 일정 유지. CORE-08 실제 신규 백업 경로 별도 승인, 실제 운영 DB/API/CompanyData 접근 및 이관 금지 유지.
- 이번 갱신은 문서만 변경. 제품 코드/테스트 수정·재실행 없음. Windows 증거는 사용자 실행 보고이며 개발 측 직접 실행 아님. PC 문서 반영 미확인.

## 2026-11-30 — CORE-06B1 영속 등록 및 원자적 감사 기록 구현
- 사용자 진행 승인. CORE-06A Windows 293개/1000회 성공은 사용자 보고. 기준 소스 25개 manifest 대조 25/25 일치. 실제 전체 PC/Git 미확인.
- CORE-06B를 영속 등록/원자적 반영(B1)과 대사/공유 예산/로그 연계(B2)로 나누어 구현. 신규 operation_store.py 및 시험 25개, 검증 스크립트/manifest/결과 문서 추가. 기존 제품 모듈 및 기존 시험 무변경. 실제 업무 DDL 없음. 합성 DB 4개 테이블, stable key·D번호·동결 계획 digest, 업무 변경+Audit Trail+APPLIED 증거 동일 transaction, 오류 시 전체 rollback, 동일 작업 기존 결과/충돌 차단. 등록/적용 각 1회, 자동 재시도 미제공. 미해결 등록/UNKNOWN/close 오류 정리 차단. DB 상태와 등록/실행/정리 결과를 구분.
- Linux Python 3.13.5 전체 318/318 PASS, 실패/오류/skip 0. 신규 25/25 일반 사용자 Linux PASS. 일회 검증 스크립트 실제 preflight(적용/중복/no-op/정리), 27개 manifest 일치, 기존 1000회 실제 연결 종료 회귀 포함. 상세 `docs/logic/domain/CORE_06B1_RESULT.md`, `CORE_06B1_CHECK_LINUX.txt`, `CORE_06B1_NONROOT_TESTS.txt`. Windows 적용/실행 대기. 이전 테스트용 보존 루트는 삭제/재사용하지 않음.
- B2에서 동일 DB identity/세대·writer 종료·원자적 증거 대사, 공유 예산/DB_RETRY/공통 로그 연계 구현. CORE-06 전체 DB01~44 완료 아님; M01~M04 및 R/D/V 후속 의무 유지. 별도 실제 백업 경로 검증(M04) 승인 전 금지. 실제 운영 DB/API/CompanyData 접근 없음. QA-02까지 연속 격리 개발 원칙 유지. DATA-01~04 및 CAN-01~16 일정 유지. PC 문서 반영 미확인. 다음: Windows B1 확인 → B2.


## 2026-11-30 — CORE-06B1 Windows 검증 통과 / CORE-06B2 구현 준비
- 사용자 제공 실행 결과: Python 3.12.10, Ran 318 tests in 22.327s, OK, CORE06B1_WINDOWS_VERIFIED, source_match=true, source_files_checked=27, atomic_apply_verified/duplicate_verified/noop_verified=true, real_connection_cycles=1000, 운영 DB/CompanyData/API 접근 0. `CORE_06B1_WINDOWS_EVIDENCE.txt` 참조. Windows 직접 실행이 아니라 사용자 실행 보고 기준. 전체 verbose 로그 및 전체 최신 PC/Git 미확인.
- 개발 환경의 B1 기준 재구성본 27개 파일 SHA-256과 B1 제공 ZIP 11개 항목을 대조하여 모두 일치 확인. 이번에는 신규 테스트 실행이나 코드 변경 없음. PC 상태 문서 반영 미확인.
- B1 완료(격리 범위의 영속 등록/원자적 반영/감사 및 기존 종료 회귀). CORE-06 전체 완료 아님. 다음 B2의 구현 전 기대 결과 및 안전 경계는 CORE_06B2_EXPECTATIONS.md에 기록. DB01~44와 M01~04, R/D/V, CAN-01~16 및 DATA 일정 유지. 추가 독립감사 없이 기존 QA-02에서 통합 검증(예외 조건 유지).
- B2에서 commit 불확실과 연결/경계/증거 오류를 구분; 대사 자격을 명시적으로 제한하고, M02 공유 예산, 안전한 DB_RETRY 및 DB 전용 기술 로그 계약 구현. 운영 DB/CompanyData/API 접근 또는 기존 보존 폴더 삭제 없음. M04 별도 승인 유지.


## 2026-11-30 — CORE-06B2A 제한적 Commit 대사 구현
- B1 Windows 318/318 PASS 및 manifest 27/27 일치는 사용자 보고. 개발 측 재구성 기준 27/27 SHA-256 확인. 현재 전체 제공 ZIP 단독은 23/27 일치(ACL 판정 수정본과 ACL 시험, B1 operation_store 및 시험이 누락/이전 버전); 이전 OWNER_RIGHTS 및 B1 패치 기준으로 재구성. B1 Windows 상태 문서를 반영. 전체 PC/Git 미확인.
- B2를 B2A 대사 기반과 B2B 안전한 쓰기 재시도/로그 연계로 분리(개발 측 구현 순서 결정). database.py, operation_store.py 수정, 신규 test_core_commit_reconcile.py 25개 및 단일 검증 스크립트. 기존 318개 시험 변경 없음.
- 같은 소유 DB, 동일 동결 계획, 기존 writer 종료/rollback 오류 없음 및 커서 종료 오류 없음, COMMIT 응답 불확실만 단일 대사 허용. BEGIN IMMEDIATE 후 query_only=ON, quick_check/FK/identity/generation/registry/digest/Audit Trail 및 신규 적용의 업무 post-state 확인. 대사 결과 및 경계 재검증 성공 후만 보류 해제; 등록만 확인되거나 미반영 확인된 작업은 REGISTERED 상태 보존, 재실행 및 정리 금지. 증거 누락/불일치, close 오류, 경로 오류, lock, 대사 실패는 UNKNOWN 유지. 기존 오류 결과 보존.
- 합성 한도: 최초 submit부터 60초 monotonic deadline, 공유 local Budget 3회(등록/적용/대사 각 최대 1회), network 0. 대사/재호출 시 초기화 금지, deadline/clock 오류 차단. 실제 운영 예산은 미확정. 현재 자동 쓰기 재시도/재시작 attach/자동 대사 orchestration 없음. B2B에서 기존 DB_RETRY 3회·1/2초, 단계별 누적 횟수, 공유 예산/취소/오류 분류 및 DB 전용 로그 연계 구현.
- Linux Python 3.13.5 단일 검증 스크립트 343/343 PASS(기존 318 + 신규 25), skip 0. 신규 25개 일반 사용자 Linux PASS. 새 manifest 28/28, preflight 실제 commit 응답 유실 대사/중복·no-op/정리 및 회귀 1000회 연결 종료 포함. 결과 CORE_06B2A_RESULT.md 및 CORE_06B2A_CHECK_LINUX.txt, CORE_06B2A_NONROOT_TESTS.txt. Windows PC 적용/실행 미확인. QA-02 독립감사 미실시.
- 운영 DB/CompanyData/API/인증정보 접근 없음. 기존 보존 루트 미삭제. DB01~44/M01~04 및 R/D/V, CAN-01~16, DATA-01~04 전체 완료 아님. M04 실제 백업 경로 별도 승인 유지. 다음: B2A Windows 검증 → B2B 재시도/로그/전체 CORE-06 완료 검증 → CORE-07/08 → QA-02.


## 2026-11-30 — CORE-06B2A Windows PASS / B2B 구현 및 실용성 정책 확정
- B2A 사용자 Windows 343/343 PASS, 31.345초, Python 3.12.10, source_match=true(28개), atomic_apply/duplicate/noop/commit_reconciliation_verified=true, 1000회 연결 종료, 운영 접근/API 0. B2A Windows 증거 파일 보존. 재구성 기준 B2A manifest 28/28 일치. 최신 PC 전체/Git 미확인.
- 사용자 승인 실용성 정책 `docs/logic/policy/DEVELOPMENT_POLICY.md`, ARCHITECTURE 및 QA-02 검토 절차에 반영. 과잉 설계/세분화 지양, 안전성 계약 유지.
- B2B database.py/retry.py/operation_store.py/event_log.py 수정 및 신규 24개 시험. 기존 343개 시험 변경 없음. 등록·적용·대사 각 최대 3진입, 합계 9 및 60초 합성 공유 Budget; 기존 DB_RETRY 1·2초 정책 재사용. 숫자 SQLite 잠금 코드 + 미반영 근거 + 안전 경계 확인 후만 재시도. 대사/재호출/로그 오류로 예산 초기화 금지. DB 결과와 로그 오류 분리. 기존 단일 실행 계약 보존. B2B 추가 세분화 없음.
- Linux 단일 검증 script 367/367 PASS(실패/오류/skip 0), manifest 29/29, 1000회 연결 종료 포함. 일반 사용자 신규 24/24 PASS. 원문과 제한은 CORE_06B2B_RESULT.md 참조. Windows B2B 적용/실행 및 전체 PC/Git 미확인. QA-02 전 독립검증 결과로 표현하지 않는다.
- Windows 검증 후 CORE-06 완료 조건을 점검하고 CORE-07/08 연속 개발, QA-02 통합감사. DB01~44 및 기존 R/D/V, CAN/DATA 일정 유지. DB22/23 등 후속 실행자·복구 시험, 실제 운영 경로/DB/API/데이터 접근 및 M04 별도 승인 필요. 실제 운영 접근/변경 없음.


## 2026-11-30 — CORE-06B2B Windows 검증 및 자료 의존성 확인
- 사용자 제공 결과 `CORE06B2B_WINDOWS_VERIFIED`, Python 3.12.10, 367 tests in 33.843s / OK, source_match=true(29개), atomic_apply/duplicate/noop/commit_reconciliation/bounded_retry/db_log_verified=true, 실제 연결·종료 1000회, 운영 접근 및 API 호출 0. `CORE_06B2B_WINDOWS_EVIDENCE.txt` 참조. Windows 직접 실행이 아닌 사용자 보고, 전체 verbose 로그 미제공.
- 개발 환경의 B2B 재구성본과 제공 B2B manifest의 SHA-256 29/29 일치 및 기존 ZIP CRC 검사 확인. 최신 PC 전체/Git 및 문서 반영 미확인. 이번에는 문서만 변경, 제품 코드 및 테스트 변경·재실행 없음.
- CORE-06 격리 DB 공통 기반의 구현 및 자체 검증 완료(현재 B2B 범위). DB01~44 전체 완료나 QA-02 독립검증 PASS를 의미하지 않는다. DB22 영속 재시작/업무 번호 복원 및 DB23 다중 실행자 경쟁, R01 원본 경합/영속 키, R02~04 및 기타 R/D/V 의무는 지정 단계에서 검증. 재시작 시 자동 쓰기 금지 및 M01~04 유지. CORE-07 동시 실행 방지 다음, CORE-08 백업·복구와 실제 신규 백업 경로 합성 검증 별도 승인, 이후 QA-02.
- 실제 데이터와의 관계: CORE-00~08은 합성 데이터 및 실제 기술 환경으로 검증 가능한 공통 기반에 한정한다. 실제 업무 규칙은 이미 설계 입력이며, 실제 주문 값 없이 기술 검증 가능하다는 뜻이지 업무 독립적 정확성이 확인됐다는 뜻이 아니다. CORE-07은 업무 충돌 범위, CORE-08은 업무일·복구 범위 및 예상 데이터 규모를 고려하되 미확인 실제 스키마/자료량/운영 성능을 확정하지 않는다. CORE-09는 내부 Session/Run 수명주기·귀속·영속 번호로 한정하며 실제 주문 선정/취소/수량/이월·출고 판정은 V01~06 증거 전 구현 금지. 기존 DATA-01~04 순서 변경 없음. 필요한 자료는 의존 기능 구현 전 요청하며 조기 비민감 구조 확인은 가능하나 실제 자료 검증 완료를 대체하지 않는다. CAN-01~16 유지. 운영 원본/인증정보 전달 금지.


## 2026-11-30 — CORE-07 동시 실행 기반 구현
- CORE-06B2B 기준 해시 29/29 일치, 사용자 Windows 367 PASS 유지. CORE-07 계약/시험 사전 기대값은 CORE_07_CONTRACT.md. 계정 단위 합성 native lock/worker, cross-thread retry guard, 동일 stem 배타 claim, 원본·로그 경로 후검증 구현. 실제 운영 scope/공통 store attach 및 업무 일자/Run 복구는 후속 단계.
- Linux Python 3.13.5 단일 검증 384/384 PASS(기존 367 + 신규 17, 5.818초, 실패/오류/skip 0), 신규 일반 사용자 17/17 PASS, manifest 31/31, SQLite 연결 종료 1000회. 두 실제 연결의 내부 적용 SQL 경쟁에서 단일 반영/audit 확인. Windows 신규 코드 적용/실행 및 전체 PC/Git 미확인. 기존 시험 변경 없음.
- 최초 독립 테스트 원본 개발 측 재실행 35/38, 실패 3: R01(F06, 기존 동시 os.link barrier 전제 불일치; 신규 실제 프로세스 경쟁 PASS), R02(F16, 기존 미해결), R03(F19, 이동된 파일 생성 자체 방지 미충족, 성공 오판 차단 개선). R04(R14) PASS. R01/R03 완전 해결 아님, QA-02 및 CORE-09/운영 연결 게이트 유지. 상세 CORE_07_RESULT.md.
- 다음: Windows 단일 검증 → 결과 검토 → CORE-08 격리 백업·복구 → QA-02 통합 독립감사. M04 실제 백업 경로 검증 별도 승인. DB01~44, R/D/V, CAN, DATA 계획 유지. 운영 접근/변경 0, 기존 프로그램 변경 없음.


## 2026-11-30 — CORE-07 Windows 자체 검증 완료
- 사용자 제출 `CORE07_WINDOWS_VERIFIED`, Python 3.12.10, 384 tests in 42.988s / OK, source_match=true(31개), 기존 DB 기능 및 계정별 잠금/프로세스 종료 후 해제/스레드 재시도/원본 claim/DB 경쟁 검증 true, 실제 연결 종료 1000회, 운영 접근/API 0. CORE_07_WINDOWS_EVIDENCE.txt 참조. 개발 측 직접 Windows 실행이 아니라 사용자 제출 결과이며 전체 verbose 로그 미제공.
- 개발 측 현재 /tmp/core07 재구성본과 CORE-07 manifest SHA-256 31/31, 구현 ZIP 16/16 파일 바이트 일치 및 CRC 정상 확인. 최신 PC 전체 파일/Git 커밋과 이번 문서 반영 미확인. 이번에는 문서만 변경하고 제품 코드/테스트 변경 및 재실행 없음.
- CORE-07 격리 범위 자체 검증 완료. R01 신규 경쟁 시험 PASS이나 기존 독립 원본 시험 FAIL, R03 부분 완화·미해결, R04 개발 측 기존 독립 원본 시험 PASS이나 실제 adapter/workflow 및 독립검증 필요. R02 CORE-09 유지. DB23 독립 실행자 공통 store attach/영속 복구 미완료. QA-02 판정 및 R/D/V 의무 유지.
- 다음 CORE-08은 격리 합성 SQLite 일관 백업·복원, 무결성 확인, 복원 세대 및 기존 증거와의 충돌 방지, 연결 명시 종료와 실패 시 기존 DB/백업 보존을 중심으로 개발. 실제 신규 CompanyData 백업 경로는 M04에 따라 격리 검증 이후 대상/허용 작업/정리 조건을 특정하여 사용자 별도 승인 전 I/O 금지. 실제 주문 데이터/운영 DB/인증정보/API 불필요. QA-02 전에 실제 경로 게이트 상태를 구분하여 기록. 운영 DB 생성·복원/이관 금지 유지.

## 2026-11-30 — CORE-08 격리 백업 및 복원 후보 구현
- 사용자 CORE-07 Windows 384/384 PASS, 기준 31개 해시 일치 제출. 재구성 소스 manifest 31/31 확인 후 CORE-08 착수. S/M 안전성 계약 및 실용성 정책 유지. `CORE_08_CONTRACT.md`, `CORE_08_RESULT.md` 참조.
- `backup.py` 신규, 기존 소유 경계에 manifest 고정 파일 추가, 합성 DB generation 제약 확장. SQLite backup API로 원본·registry·감사 일관 사본을 저장하고 SHA-256·크기·내용·무결성을 검증. 복원은 새 identity와 generation+1을 갖는 별도 읽기 검증 후보 생성만 허용. 원본/백업 불변, 활성화·자동 쓰기 재개·운영 DB 교체·재시작 attach 미제공. 실제 연결과 커서는 명시 종료, 불확실/close 실패/미해결 시 정리 차단.
- Linux Python 3.13.5 전체 403/403 PASS(기존 384 불변 + 신규 19), 일반 사용자 신규 19/19 PASS, 최종 통합 33/33 기준 해시, 실제 연결 종료 1000회 및 백업/복원 후보/정리 PASS. Windows 신규 코드 반영 및 검증 미확인. 운영 DB·CompanyData·API 0. 최신 PC 전체 소스와 Git 커밋 미확인.
- 다음 Windows `python scripts\core08_check.py` 실행. M04 실제 신규 백업 경로 합성 시험은 격리 승인과 분리하여 별도 사용자 승인·실행 필요. 이번에는 실제 경로 도구 및 I/O 없음, actual_backup_path_verified=false. 대상 `backup/logistics/manual/` 아래 새 시험 폴더만 사용하는 제안은 계약 문서에 기록. CORE-08 전체 완료 미충족. QA-02는 실제 경로 게이트 결과와 격리 결과를 구분해 제출. 실제 운영 DB 생성/변경/외부 API 변경 금지 유지.
- R01/R03 잔존, R02 CORE-09, R04 실제 업무 연계, DB01~44 및 D/V 후속 의무 유지. 독립감사 재실행·통과 없음. 기존 CORE-07 개발 측 감사 재실행 35/38 및 잔존 한계를 QA-02 대상으로 유지. QA-02 이후 CORE-09, QA-03, DATA-01~04 확정 일정 유지.

## 2026-11-30 — CORE-08 Windows 격리 자체 검증 완료
- 사용자 제출 `CORE08_WINDOWS_VERIFIED`, Python 3.12.10, 403 tests in 45.460s / OK, source_match=true(33개), 기존 DB/잠금/재시도/원본 claim/경쟁 및 backup_verified/restore_candidate_verified/backup_cleanup_verified=true, 실제 연결 종료 1000회, actual_backup_path_verified=false, 운영 DB·CompanyData 접근/API 0. `CORE_08_WINDOWS_EVIDENCE.txt` 참조. 사용자 제출 결과이며 개발 측 Windows 직접 실행 및 전체 verbose 로그 확인은 하지 않았다.
- 개발 측 /tmp/core08 재구성본의 기준 SHA-256 33/33 및 구현 ZIP 15/15 파일 바이트 일치, CRC 정상 확인. 최신 PC 전체 파일/Git 커밋 및 상태 문서 반영 여부 미확인. 이번 변경은 문서뿐이며 소스/테스트 변경 및 재실행 없음.
- CORE-06~08 격리 구현 및 Windows 자체 검증 완료. CORE-08 전체 완료 게이트인 M04 실제 신규 백업 경로 합성 검증은 미실시. 별도 사용자 승인 대기: CompanyData/backup/logistics/manual 아래 신규 고유 시험 폴더 하나에 합성 DB 및 manifest만 생성·검증·정리. 기존 백업, 운영 DB, 인증정보 및 API 접근 금지. 안전성/연결 종료/정리 불확실 시 중단·보존. 승인 전 실제 경로 실행 도구 구현 및 I/O 없음.
- QA-02는 M04 증거 확보 후 요청. 독립검증 완료로 간주하지 않는다. R01~R04, D/V, DB01~44, CAN-01~16 및 DATA 일정·잔존 위험 유지. 복원본 활성화·운영 DB 생성/교체·실제 데이터 반영·기존 프로그램 이관 금지 유지. QA-02에서는 실용성, 복잡성, 성능, 유지보수성도 독립 평가.

## 2026-11-30 — M04 승인 및 시험 도구
- 사용자 승인: CompanyData/backup/logistics/manual 아래 신규 합성 시험 폴더 한 개에 한정. 기존 파일 및 운영 DB 접근, ACL 변경, API 호출 금지.
- scripts/core08_m04_check.py 제공. CORE-08 백업 API로 생성한 합성 스냅샷 및 manifest를 신규 경로에 독점 생성·동기화하고 동일 바이트/읽기 전용 SQLite 무결성 및 건수 검증, 명시적 연결 종료, 자신이 생성한 파일만 정리. 운영 경로를 제품 백업 엔진에 연결하는 작업은 아님.
- Linux 합성 경로에서 정상 복사/검증/정리, 기존 sentinel 유지, 누락 경로/심볼릭 링크 차단 확인. 개발 중 합성 작업 키 검증 오류 수정 후 통과. 실제 Windows 경로 미검증. 기준 소스 33/33 일치, 제품/기존 테스트 변경·403개 재실행 없음.
- 실행 명령: python scripts\core08_m04_check.py. M04_WINDOWS_PATH_VERIFIED 결과 대기. 실패 시 우회하지 않고 시험 증거 보존. QA-02 독립감사 미실시, 운영 백업·복원 활성화 미승인.


## 2026-11-30 — M04 Windows 검증 및 QA-02 인계
- 사용자 제공 M04_WINDOWS_PATH_VERIFIED: 33/33 source_match, backup_copy/manifest/readonly_integrity/cleanup/actual_backup_path_verified=true, operating_db_access/existing_backup_access/api_calls=0. CORE_08_M04_WINDOWS_EVIDENCE.txt 참조. 별도 승인된 신규 시험 폴더에 합성 백업 파일과 manifest를 신규 저장·읽기 검증·정리한 증거이며 제품의 운영 백업 경로 연결, 실제 운영 DB 백업/복원 또는 외부 API 승인이 아니다.
- CORE-06~08 격리 Windows 자체 검증(367/384/403), M04 사용자 Windows 경로 증거 확보. 정의된 자체 검증 인계 게이트 충족, QA-02 독립감사 판정 대기. QA-01-R3 PASS/종결 유지. DB01~44 및 R/D/V 전체 완료를 뜻하지 않는다.
- 개발 측 CORE-08 재구성본에서 기준 제품/테스트/설정 SHA-256 33/33, M04 패치 5/5 바이트 일치, 구현 ZIP의 제품/시험/스크립트 일치 및 CRC 확인. 감사 전달용 재구성본에서 Linux Python 3.13.5 `python scripts/core08_check.py` 재실행 403/403 PASS, 7.003s, 1000 연결 종료, 운영 접근/API 0. 이번에 제품 코드 및 시험 변경 없음. 실제 Windows는 사용자 제출 증거이며 개발 측 직접 실행 아님. 전체 최신 PC 파일/Git 및 문서 반영 미확인.
- QA02_AUDIT_REQUEST.md에 감사 범위·근거·잔존 위험·실용성 검토 요청 기록. 기존 R01/R02/R03 및 R04 실제 연계, DB22/23/43, 운영 경로/복원 활성화, 실제 데이터·성능, D/V 후속 검증 유지. QA-02 판정 및 사용자 결정 이후 CORE-09 진행. 실제 운영 접근/생성/교체·데이터 반영·외부 변경·이관 금지 유지.


## 2026-11-30 — QA-02 독립감사 접수 및 개발 측 재현
- QA-02 FAIL 수용: HIGH F01, MEDIUM F02, MEDIUM 설계 F03. QA-01-R3 PASS 및 종결 유지. 감사 대상 SHA-256 `2052718ffc9f62f02c6346153b700683baf83d217fefb5eb2640b174a9dfd6db`, 인계 ZIP과 동일, 감사 파일 해시 195/195.
- 개발 측 Linux Python 3.13.5(root) 재실행 기존 403/403 PASS, 독립 신규 12/18 PASS, I04/I08/I15~18 실패 재현. 시험 및 제품 코드 변경 없음. QA02_DEV_REVIEW.md와 재현 원문 참조. 최신 PC 전체/Git/문서 적용 및 새 Windows 실행 미확인.
- 수정 계획(사용자 승인 대기): F01/F02 통합 수정, F03 최소 의미 검증을 같은 수정 주기에 처리 권장. F01 독립 재검증 전 CORE-09 DB 연계 구현 차단, 상세 설계/합성 시험 설계는 가능. F03 복구 연계 및 QA-03 전 필수. 제한적 재검증, 전면 재감사 불필요.
- R/D/V/CAN 및 DATA 게이트 유지, R03 실제 경로 연결 전 필수 해결/동등 경계 근거. T01~05는 직접 결함 수정 및 지정 후속 단계에서 처리. 운영 DB/API/CompanyData 접근 없음, 실제 운영 DB 생성 및 외부 변경·배포 미승인.


## 2026-11-30 — QA-02 F01~F03 통합 수정 (사용자 승인)
- 대상 package 0.1.0, 기준 QA-02 ZIP SHA-256 `2052718ffc9f62f02c6346153b700683baf83d217fefb5eb2640b174a9dfd6db`; 감사 원본 파일 목록 195/195 재대조 완료. F01~F03 수용 및 한 번의 수정/재검증 주기로 처리. QA-01-R3 PASS/종결 유지.
- `operation_store.py`: 관리형 submit_with_retry의 각 REGISTER/APPLY/OBSERVE 결과를 진행 시점에 보존. 제어 오류는 제한된 코드로 반환, KeyboardInterrupt/SystemExit 등은 해당 호출의 새로운 last_result와 작업 ID/시도 이력 보존 후 재전파. 새 예산·쓰기·대사 권한 부여 없음. 새 불확실성에서 이전 대사 상태 초기화. `event_log.py`: 중단 원인·한국어 메시지 보완. `backup.py`: 기존 반영 증거 검사를 재사용해 합성 registry/audit/버전 이력 및 최신 값의 최소 불변조건 검증. 불일치 백업은 복구 적합 판정 및 발행 차단. 원본/실패 사본 보존. 기존 manifest 형식 유지.
- Linux Python 3.13.5 `python scripts/qa02_remediation_check.py`: 427/427 PASS(기존 403 불변 + 신규 24), 6.481초, skip/오류/실패 0, 기준 해시 34/34, 실제 연결 종료 1000회. 일반 사용자 신규 24/24 PASS. QA-02 독립 원본 개발 측 재실행 18/18 PASS, QA-01 최초 35/38(기존 R01/R02/R03 실패), 재감사 14/14·13/13·6/6 PASS. 상세 QA02_REMEDIATION_RESULT.md 및 시험 원문. 독립 재검증 결과 아님.
- 제품 모듈 3개 수정, 신규 시험 1개/검증 도구 1개. 기존 시험/스키마/재시도 한도/운영 경계 변경 없음. 검증 도구는 테스트 개수 하드코딩 대신 manifest·실행 개수·필수 시험 통과를 확인. 새 Windows 실행, 깨끗한 Windows 설치, 최신 PC 전체 파일/Git, 문서 반영 미확인. 기존 M04는 이전 기준의 사용자 경로 검증 기록으로 유지, 이번 실제 경로 재실행 없음. 운영 DB/API/CompanyData 접근 없음.
- 관리형 실행기의 정상 Python 예외 전파 경계에서의 증거 보존을 검증한 범위이다. 기존 단발 submit/reconcile 보조 경로의 동일한 인터럽트 보존 계약은 이번에 확대하지 않았다. CORE-09는 관리형 실행 결과(status/cleanup/log 별도) 중심으로 연결하며 실행 진입점 통합·영속 재시작/강제 종료 복구·예산/번호 복원은 별도 검증. R/D/V/CAN/T 및 DATA 의무 유지. 실제 운영 접근/생성/변경/이관/배포 금지.
- 다음: PC 패치 적용 후 `python scripts\qa02_remediation_check.py` → Windows 결과 기록 → 최신 감사 전달용 소스 재구성 및 제한적 독립 재검증 → QA-02 종결 판단. F01 독립 재검증 전 CORE-09 DB 연계 구현 금지. 전면 재감사 불필요, 독립검증 범위·판정은 감사 측 결정.

## 2026-11-30 — QA-02 수정본 Windows 검증 및 재검증 인계
- 사용자 제출 QA02_REMEDIATION_WINDOWS_VERIFIED, Python 3.12.10, 427 tests in 63.204s / OK, source_match=true(34개), interruption_evidence/latest_reconciliation/recovery_evidence_verified=true, 실제 연결 종료 1000회, 운영 DB·CompanyData 접근/API 0. QA02_REMEDIATION_WINDOWS_EVIDENCE.txt 참조. 개발 측 직접 Windows 실행 및 전체 verbose 원문은 미확인.
- 감사 원본 ZIP SHA-256 일치, 변경 목록 5개 전후 해시 일치, 기준 manifest 34/34 일치, 기존 시험 파일 바이트 불변. 이번에는 코드 변경 및 시험 재실행 없음. 최신 PC 전체/Git 및 문서 반영 미확인. 기존 Linux 427/427, 독립 원본 개발 재실행 18/18 기록 유지.
- QA-02 FAIL 유지, F01~F03 자체 검증 완료 및 제한적 독립 재검증 요청. CORE-09 DB 연계 구현은 F01 독립 확인 전 차단. QA-01-R3 PASS/종결 유지. R/D/V/CAN/T 및 DATA 게이트 유지. 운영 접근/생성/교체/이관/API 변경 금지.


## 2026-11-30 — QA-02 R1 독립 재검증 PASS 접수
- 감사 대상 `LOGISTICS_CORE_QA02_R2.zip` (감사 회차 R1, 제출 파일 R2), package 0.1.0, SHA-256 `7753245a7679c18b2a39ae676894bccd3a0bd8c54a74b0e6e04fc4fdb3cc74f3`. 기존 재검증 인계 ZIP 동일 해시 및 감사 파일 목록 206/206 일치, CRC 정상. F01~F03 VERIFIED, 신규 차단 결함 없음. QA-01-R3 PASS/종결 유지. QA-02 종결 및 CORE-09 격리 착수는 사용자 최종 결정 대기. 별도 정식 사전 감사 요구 없음.
- 독립 일반 사용자 Linux 427/427, QA02 18/18, J01~07 7/7, J08~10 진단 3건 재현(안전성 합격 아님), QA01 35/38 및 R1/R2/R3 14/14·13/13·6/6. Windows 사용자 제출 427개/34개 해시/1000회 종료 증거 검토, 직접 Windows 실행 및 신규 설치 아님.
- 개발 측 동일 감사 대상 소스에서 Linux 관리자 권한 전체 427/427, 원본 QA02 18/18, 신규 J01~10 10/10 재실행(7개 합격+3개 한계 재현). QA01 시험 및 Windows 신규 설치/성능/M04 재실행 없음. 실제 PC 전체/Git 및 문서 반영 미확인. 제품 코드/시험 변경 없음.
- CORE-09 필수: 관리형 submit_with_retry 업무 진입점 일원화, 영속 작업 ID/재시작/attach, R01 영속 번호·claim, R02 사건 dedup, R04 공유 guard, 확정 미반영 REGISTERED 종료/재계획, UNKNOWN 정리 금지, 역사 결과와 현재 DB 쓰기 허용/정리/로그 상태 분리(J08~10, T01/T02/T05/D03). APPLIED 재실행 금지. 예외/UNKNOWN을 미반영 증거로 간주 금지. 기존 Session/Run 및 CAN 요구를 유지하며 실제 주문 판단은 검증 자료 확보 후. 새 범용 상태 머신/프레임워크 불필요.
- R03은 실제 저장 경로 연결 전 해결 또는 동등 안전 경계 승인, D02 DATA-04/운영 전, D07 현 Windows 신규 설치 QA-03/운영 전, T03/T04 실제 규모 성능 및 비례적 단순화 후속. 기존 DB01~44, V/CAN/DATA 의무와 복원 활성화·외부 상태 대사 유지. 운영 DB 접근/생성/변경, 실제 데이터 반영, 외부 API 변경, 기존 프로그램 이관, 배포 금지.
- 다음: 사용자 종결/착수 승인 → CORE-09 상세 설계 및 격리 구현·자체 검증 → QA-03.


## 2026-11-30 — QA-02 종결 / CORE-09 상세 설계
- 사용자 진행 승인(최신 소스 갱신 및 다음 단계 진행 요청)에 따라 QA-02 종결 및 CORE-09 격리 개발 착수. 별도 정식 사전 감사 요구 없음. QA-03에서 통합 독립감사.
- 최신 제공 logistics_core_project.zip SHA-256 `46b5ff641d2d5a81180217ca9be22de17dd35cc99244bf5ab548c639e7f1f6db`, CRC 정상, QA02_REMEDIATION_SOURCE_SHA256 기준 34/34 일치. 현재 소스의 OperationStore는 합성 plan 및 process-local 상태, DisposableDatabase는 신규 격리 소유 경계, AccountGate는 전달된 scope, backup은 합성 3개 테이블 검사, EventLog는 process-local seq/단일 writer로 제한됨. 실제 업무 연결 전 필요한 확장 범위를 상세 계약에 기록.
- 신규 CORE_09_CONTRACT.md 및 CORE_09_TEST_PLAN.md: Session/Run 수명주기, 관리형 진입점, 번호, 영속 복구, 원본/로그 dedup, 최초/유효 대상 revision 및 백업 검증 범위. 기존 DB_SESSION_RUN_CORE/EXECUTION은 역사적 검토안; 신규 상세안의 기술 제안은 구현 전 검토 대상으로 구분. 기존 업무 요구, S/M 및 R/D/V/CAN/T/J 의무 유지. 35개 사전 시험 시나리오, 미실행.
- 이번 작업은 문서만 변경, 제품 코드/기존 시험 변경 및 재실행 없음. Windows 427/427 및 QA-02 PASS는 기존 사용자 제출/감사 기록. 최신 PC 이후 변경, Git 및 이번 문서 반영 미확인. 운영 DB/CompanyData/API 접근 없음.
- 다음: CORE-09 상세 기술안에 따라 격리 구현/자체·회귀 검증. 실제 업무 판정이 필요한 부분은 DATA-01~04에서 자료 검증 전까지 차단. R03/D02 운영 전, D07 QA-03/운영 전, 실제 복원 활성화 및 API 변경 별도 검증/승인.


## 2026-11-30 — CORE-09 내부 상태 전이 중간 구현
- 사용자 설계 승인. 최신 업로드 기준 34/34 해시 일치. 기존 427개 회귀 유지, 신규 15개를 포함하여 Linux 442/442 PASS. 신규 모듈 `workflow_store.py`, 신규 시험 및 1회 실행 검증 도구.
- `CORE_09_LIFECYCLE_RESULT.md`의 범위와 미완료 매핑이 현재 기준. 업무 번호/초기 조회/부분·최종마감/재개/동결 revision/명령·audit 원자성 구현. 실제 Commit 응답 유실 대사·프로세스 재접속·전날 자동 이월·R01/R02·관리형 실행기/AccountGate·백업 연계는 미완료. J08~10 해결로 간주하지 않음.
- Windows 신규 검증/PC 적용/Git 미확인. QA-03 미착수. 운영 DB/CompanyData/API 접근 없음. DATA 자료 선행 게이트 유지. 기존 CORE-09 계약과 35개 시험 계획 유지. 중간 구현은 추가 정식 개발 단계나 감사가 아니며 CORE-09 완료 조건을 완화하지 않는다.


## 2026-11-30 — CORE-09 내부 상태 전이 Windows 자체 검증
- 사용자 제출 결과: Python 3.12.10, 442/442 PASS, 58.059초, 기준 해시 36/36 일치, CORE09_LIFECYCLE_WINDOWS_VERIFIED. lifecycle/scope_revision/atomic_transition/commit_uncertainty_block_verified=true, 실제 연결 종료 1000회, 운영 DB·CompanyData·API 접근 0. `core09_complete=false`. 실행 출력은 CORE_09_LIFECYCLE_WINDOWS_EVIDENCE.txt 참조. 개발 환경에서 Windows를 직접 실행한 것은 아님.
- 이번 문서 갱신 전 기존 구현 ZIP 9/9 파일 동일성 및 로컬 기준 해시 36/36 일치 확인. 제품 코드/시험 변경 및 시험 재실행 없음. 사용자 PC 전체 파일/Git/이번 문서 적용 여부 미확인.
- 다음은 기존 CORE-09 계약의 남은 통합: 이전 OPEN의 확정 근거 기반 원자적 이월, 관리형 업무 진입점 및 재접속·대사·영속 예산, R01/R02 원본·로그 추적, AccountGate 연계, 신규 상태의 백업 적합성. J08~10/R/D/V/CAN/T 및 DATA 게이트 유지. 실제 주문 판정/운영 DB/API 변경 금지. 별도 중간 정식 감사 없음. CORE-09 전체 완료 및 QA-03 착수 조건은 아직 충족하지 않음.


## 2026-11-30 — CORE-09 이전 업무일 이월·동일 소유자 대사·백업 연계
- 기준 소스 36/36 일치 확인 후 별도 디렉터리에서 구현. `workflow_store.py`, `backup.py` 수정; 기존 442개 시험 무변경. 신규 14개 및 전체 456/456 Linux Python 3.13.5 PASS(7.771초, 실패/오류/skip 0); 새 기준 37개 해시. 실제 시험 원문 및 계약 대비 상세 범위 `CORE_09_ROLLOVER_BACKUP_RESULT.md` 참조.
- 검증된 합성 근거로 전날 OPEN 및 Run 이월 종결과 오늘 Q01 성공/Session OPEN을 원자적 반영, 이전 기록 보존; 누락/불확실 근거 시 차단. 동일 소유자 commit ACK 유실 대사 및 현재 workflow 테이블 포함 백업/복원 후보 검증. 실제 채널 판단/자동 Day Start 오케스트레이션·운영 경로 연계는 아님.
- 남은 필수 통합: 안전한 프로세스 재접속/영속 예산과 관리형 진입점(J08~J10), R01/R02 원본·로그 영속 추적/대사, R04 공유 계정 잠금, 새 추적 테이블 백업 검증. 현 단계 신규 Windows 검증 및 PC 반영/Git 미확인. CORE-09 전체 미완료, QA-03 미착수. 추가 중간 정식 감사 없이 기존 완료 조건 유지. 운영 DB·CompanyData·API 접근 없음. DATA 및 R/D/V/CAN 게이트 유지.


## 2026-11-30 — CORE-09 이월·대사·백업 연계 Windows 자체 검증
- 사용자 제출 출력: CORE09_ROLLOVER_BACKUP_WINDOWS_VERIFIED, Python 3.12.10, 456 tests in 74.250s / OK, 기준 해시 37/37, lifecycle/scope_revision/atomic_transition/commit_uncertainty_block/rollover/same_owner_commit_reconciliation/workflow_backup_verified=true, 실제 연결 종료 1000회, 운영 DB/CompanyData/API 0. 원문 CORE_09_ROLLOVER_BACKUP_WINDOWS_EVIDENCE.txt. 개발 측 직접 Windows 실행은 아님.
- 이번 문서 갱신 전 제공 구현 ZIP 8/8 파일 일치, 재구성 기준 소스 37/37 해시 일치. 코드/시험 변경 및 재실행 없음. PC 전체 파일/Git/이번 문서 반영 미확인.
- restart_recovery_verified=false, raw_log_durable_dedup_verified=false, core09_complete=false. 기존 계약 및 S09-20~30의 남은 관리형 실행기/J08~10, 안전 재접속/영속 예산, R01/R02 원본·로그 중복 방지, R04 공유 잠금, 신규 추적 기록 백업 검증 유지. QA-03 착수 전 이 항목의 구현 및 자체 검증 필요. 실제 Day Start 외부 판단은 DATA/Adapter 자료 검증 후. QA-01/02 PASS 유지; 운영 접근·생성·변경/기존 이관 금지.

## 2026-11-30 — CORE-09 격리 worker 종료 이후 증거 대사 증분
- 사용자 이전 Windows 456개 PASS 확인 후 37개 manifest 기준 전부 일치하는 별도 재구성본에서 작업. 기존 QA-01/02 PASS 유지. 이번 변경은 격리 coordinator가 생존하는 작업자 프로세스의 종료를 확인한 뒤 기존 DB를 재접속하여 역사적 증거를 읽는 범위. 전체 프로그램 재시작/영속 실행 예산/관리형 실행기 및 raw/log 영속 중복 방지는 미완료.
- `workflow_recovery.py` 신규, `database.py` 연결 초기 상태 재사용, `backup.py` 내부 역사 검증 옵션, 기존 백업 적합성 미해결 차단 유지. 새 업무 재실행/cleanup은 비정상 종료 후 차단; 실제 worker 종료 후 ACK가 유실되어도 과거 증거 확인 가능. 상세 `CORE_09_RECOVERY_RESULT.md`.
- Linux Python 3.13.5 실제 468/468 PASS(17.871초), 신규 12개 관리자 및 일반 사용자 PASS. 기존 테스트 456개 변경 없음, 기준 해시 39개. Windows 신규 검증 대기, PC 전체 파일/Git 미확인. 운영 DB/CompanyData/API 접근 없음.
- 다음: 전체 재시작 격리 소유권 및 영속 intent/예산 + 관리형 업무 진입점, 원본/로그 영속 참조와 crash gap 대사, 백업 참조 검증. CORE-09 완료 및 QA-03 착수 아직 금지. R/D/V/CAN/J/T 조건과 DATA 일정 유지.

## 2026-11-30 — CORE-09 worker 종료 증거 대사 Windows 자체 검증 완료
- 사용자 제출 CORE09_RECOVERY_EVIDENCE_WINDOWS_VERIFIED, Python 3.12.10, 468 tests in 148.368s / OK, source_match=true(39개), 기존 lifecycle/scope/atomic/rollover/backup 및 worker_exit_history/worker_exit_write_block_verified=true, 실제 연결 종료 1000회, 운영 DB/CompanyData/API 0. CORE_09_RECOVERY_WINDOWS_EVIDENCE.txt 참조. 개발 측 직접 Windows 실행은 아님.
- 이번 문서 갱신 전 구현 ZIP 12/12 바이트 일치, 재구성 기준 소스 39/39 SHA-256 일치 및 CRC 정상 확인. 코드/시험 변경 및 재실행 없음. 최신 PC 전체 파일/Git/문서 반영 미확인.
- restart_recovery_verified=false, raw_log_durable_dedup_verified=false, core09_complete=false. 전체 앱 재시작/영속 소유권·intent·예산, 관리형 실행기 통합/J08~10, R01/R02 파일/로그 중복 방지, R04 공유 잠금 연계 및 관련 백업 검증은 미완료. QA-03 착수 전 완료 조건 유지. 실용성 정책에 따라 남은 기존 요구사항에만 집중. 운영 접근/생성/변경 및 기존 프로그램 이관 금지, DATA 일정·R/D/V/CAN/T 의무 유지.

## 2026-11-30 — CORE-09 관리형 통합 구현 후보
- 기준 소스 39/39 일치 확인 후 runtime/artifacts 모듈 2개 신규 및 기존 5개 수정. 기존 468개 시험 변경 없음. 상세: `docs/logic/domain/CORE_09_INTEGRATED_RESULT.md`.
- 신뢰된 receipt 기반 실제 앱 재시작, 관리형 예약·계정 gate·과거 성공 증거, 원본/로그 durable 참조·ACK 유실 회수, 백업 참조 연계 구현. 기존 직접 API와 관리형 경로의 차이를 유지하며 QA01 직접 시험 R01/R02/R03 3건 실패 및 QA02 J08~10 진단의 기존 한계를 숨기지 않는다.
- Linux Python 3.13.5 통합 499/499 PASS, 신규 일반 사용자 31/31, SHA-256 43/43. 기존 감사 원본 재실행 QA01 35/38, R1 14/14, R2 13/13, R3 6/6, QA02 18/18, R1 10/10(진단 3건 포함). 신규 독립 판정 아님.
- M02 미해결 자동 재실행 금지, scope 단일 앱 소유권, hot journal 보존 차단. receipt 발견/운영 attach, 실제 외부 호출·동시 실행·복원 활성화는 미구현. DB 백업은 원본/로그 참조만 포함. R03 운영 연결 전 및 D07/R/D/V, DATA 자료 검증 의무 유지.
- PC 신규 반영·Windows 검증·Git·QA03 미확인. 운영 DB/CompanyData/API 접근 0. 다음: Windows `python scripts\core09_integrated_check.py` 결과 확인 → QA-03에서 CORE-09 완료 적합성 및 DATA-01 착수 판단. `core09_complete=false` 유지.


## 2026-12-01 — CORE-09 통합 Windows 결과 접수 및 채팅 인계
- 사용자 제출 CORE09_INTEGRATED_WINDOWS_VERIFIED, Python 3.12.10, 499 tests in 110.613s / OK, 43/43 source_match, 모든 통합 검증 플래그 true, 1000회 연결 종료, 운영 DB/CompanyData/API 0, candidate=true, complete=false. 사용자 제출 요약이며 Windows 직접 실행 및 전체 로그 확인 아님. 원문: docs/logic/domain/CORE_09_INTEGRATED_WINDOWS_EVIDENCE.txt.
- 이번 채팅에서 첨부 logistics_core_project.zip SHA-256 d7575a7608fced4631bac999e960a694c7cc9300aaf44aebe863c6ea101900b1, CRC 정상, CORE_09_INTEGRATED_SOURCE_SHA256.json 43/43 일치 확인. 함께 제공된 쿠팡 및 네이버 ZIP도 CRC 정상, 세 프로젝트 자체 Python 425개 AST 파싱 성공. 모든 파일의 업무 의미에 대한 전수 감사는 수행하지 않음. 쿠팡 ZIP에 PROJECT_STATUS.md 없음.
- 격리 Linux Python 3.13.5에서 첨부본의 scripts/core09_integrated_check.py 실제 재실행: 499/499 PASS, 25.531초, 43/43, 1000회 연결 종료, skip/실패/오류 없음. 검증 스크립트 보고 기준 운영 DB/CompanyData/API 0. 전체 원문 CORE_09_HANDOFF_LINUX_20261201.txt. 신규 독립감사 아님.
- CORE-09 통합 구현 후보의 Windows 자체 검증 확인. QA-03 독립감사 인계가 다음 단계. 관리형 진입점의 적합성, R01/R02/R04/D03/J08~10/T01/T02/T05, D07 및 기존 직접 호출 잔존 실패를 감사 범위에 포함. R03/D02/V/CAN/DATA 게이트 및 단일 scope 소유 앱·신뢰 receipt·격리 DB 전제 유지. 실제 채널 Adapter/운영 attach/복원 활성화 미구현. DATA-01 착수는 감사 결과 및 사용자 결정 이후.
- 이번 작업은 검토, 격리 자체 테스트 및 인계 문서 작성만 수행. 제품 소스/시험 파일 변경 없음. 운영 경로 접근·실제 API 호출·기존 DB 변경 없음. 최신 PC 전체 파일/Git 및 본 문서 적용 미확인. 기존 쿠팡 프로그램 이관·통합·변경 금지 유지.


## 2026-12-01 — QA-03 독립감사 접수 및 개발 측 재현
- 독립 판정 FAIL. F01/F02 HIGH, F03 MEDIUM 모두 수용. 독립 신규 시험 9/12 PASS, 개발 측 원본 재실행도 9/12 PASS (K07/K09/K10 실패 재현). 기존 QA-01-R3 및 QA-02-R1 종결 유지.
- 감사 소스 목록 254개는 기존 프로젝트 ZIP 및 CORE09 인계 문서 ZIP의 합성 기준선과 모두 일치. 사용자 PC Git/반영 상태 미확인.
- `docs/qa/QA03_DEVELOPMENT_REVIEW.md`에 결함 판단, 제한 수정 및 시험 계획, D07/D01/R05 관리 및 게이트 기록. 독립 감사 원본 보고서와 신규 재현 로그 별도 보존.
- 소스 수정 없음. 운영 DB/CompanyData/API 접근 없음. CORE-09 미완료, QA-03 종결 및 DATA-01 공식 착수 보류. 다음은 제한 수정과 자체 검증 후 독립 재검증.

## 2026-12-01 — QA-03 F01~F03 제한 수정 및 Linux 신규 설치 자체 검증
- 사용자 진행 승인 후 F01~F03 제품 수정 완료(후보). 변경 `workflow_store.py:cleanup`, `workflow_artifacts.py:_run/save_raw/_validate_log_request/_record_event/_log_evidence`. 기존 테스트 25개 파일 변경 없음. 스키마·업무 전이·기존 프로그램 변경 없음. 신규 경계 14개 및 감사 원본 12개 포함.
- 최종 비관리자 Linux Python 3.13.5에서 최신 wheel의 임시 신규 venv 오프라인 설치·모듈 17/17 일치, manifest 47/47. 513개 단위/통합 및 원본 독립 12개, 총 525개 PASS, 실패/오류/skip 0. 원문 `docs/qa/QA03_R1_LINUX_INSTALL_EVIDENCE.txt`. 과거 별도 독립 99개는 이번에 재실행하지 않음. `docs/qa/QA03_R1_REMEDIATION_RESULT.md` 및 `docs/qa/QA03_R1_REVALIDATION_REQUEST.md` 참조. 제품 버전 0.1.0 유지, 후보는 신규 manifest로 식별.
- QA03-D01 현행 정책 범위/enum 명확화 `CORE_09_CONTRACT.md` §9, 사용자 최종 계약 판단·독립 검증 대기. R05 및 이전 유보 조건 유지. 실제 운영 DB/CompanyData/API 접근 없음. PC 반영, Git, Windows D07 미확인. 다음: `python -X utf8 scripts\qa03_remediation_check.py` (Windows 3.12.10), Windows 증거 보존 → QA-03-R1 독립 재검증. CORE-09 미완료 및 DATA-01 공식 착수 보류.


## 2026-12-01 — QA-03-R1 Windows 신규 설치 자체 검증 결과 접수
- 사용자 제출 `QA03_R1_WINDOWS_VERIFIED`, Python 3.12.10, unit_tests=513, independent_replay_tests=12, tests=525, 마지막 독립 원본 12 tests in 17.789s / OK / EXIT_CODE 0. source_match=true(47개), installed_modules=17, clean_install_verified=true, d07_windows_verified=true, real_connection_cycles=1000. 운영 DB/CompanyData/API 접근 보고값 0.
- 제출 manifest 및 wheel SHA-256을 실제 `QA03_R1_REMEDIATION_20261201.zip` 내 파일과 직접 대조하여 2/2 일치 확인. 개발 측 Windows 직접 실행 아님. 원문 `docs/qa/QA03_R1_WINDOWS_EVIDENCE.txt`는 사용자 제출 발췌 및 최종 JSON만 보존; 513개 개별 출력, 설치 경로 probe 및 전체 로그는 미제출. 검증 스크립트의 정상 종료 조건에 따른 결과 보고로 해석. 최신 PC 전체 파일/Git/이번 문서 반영 미확인.
- F01/F02/F03 수정 후보 Linux·Windows 자체 검증 완료 및 D07 개발 검증 기준 충족. D01 계약 해석 최종 확인, 이전 독립 99개(이번 개발 수정본에서 미재실행), R05 및 기존 유보 위험 유지. `core09_complete=false`, `independent_reaudit_complete=false`. QA-03-R1 독립 재검증 인계 가능; 독립 판정 전 CORE-09 종결 및 DATA-01 공식 착수 보류. 이번 작업은 문서 및 제출 증거 보존만 수행; 제품/시험/manifest/wheel 변경 및 재실행 없음. 운영 DB/CompanyData/API 접근 없음.


## 2026-12-01 — QA-03-R1 독립 재검증 접수 및 개발 측 검토
- 독립 판정 CONDITIONAL_PASS. F01/F02/F03 VERIFIED 및 기존 QA-01/QA-02 종결 유지. 신규 F04 MEDIUM OPEN(기존 미발견, 회귀 아님), 개발 측 수용. 감사 설치 525/525, 과거 독립 96/99(기존 직접 경로 위험 3건), 신규 7/8. 개발 측 재구성본의 감사 목록 271/271 일치 및 Linux 일반 사용자 신규 독립 원본 7/8 재실행, L07 동일 실패. 감사 ZIP 자체 및 PC Git 미확인.
- `docs/qa/QA03_R1_DEVELOPMENT_REVIEW.md` 및 `QA03_R1_DEVELOPMENT_REPLAY.txt` 참조. 감사 원본은 `docs/qa/QA03_R1/` 보존. 제품/시험 수정 없음. 이번 검토에서 기존 525개/99개는 재실행하지 않음. 운영 DB/CompanyData/API 접근 없음.
- D07 Windows 자체 검증 보고는 유지, 독립 증거 INSUFFICIENT_EVIDENCE(전체 설치/513개 로그 미제출). D01 기술 적합, 사용자 확정 대기. F04는 격리 DATA-01 비차단이나 Adapter 연동 전 수정·독립 검증 필요. R05 및 기존 유보 조건 유지. CORE-09 미종결. DATA-01 공식 착수는 기존 순서대로 보류(사용자 승인 시 격리 개발 병행 가능). 실제 운영 연결 금지.
- 권고: F04 제한 수정, 최신 후보 Windows 전체 실행 로그 보존, D01 계약 확정, QA-03-R2 제한 재검증 후 종결 판단. 이번 문서의 PC 반영 미확인.

## 2026-12-01 — QA-03-R2 F04 제한 수정 및 D01 계약 확정
- 사용자 통합 수정 진행 승인. 기준 R1 manifest 47/47 일치. `workflow_recovery.py`의 `_validate_history`, `_hold_confirmed_integrity` 및 `workflow_runtime.py`의 `_ManagedStore._command`, `WorkflowRuntime.history/backup/cleanup` 제한 변경. 기존 이력 검사에서 확인된 명확한 무결성 오류만 기존 scope hold로 전달; 정상 미완료와 일시 오류 구분. 새로운 스키마/업무 규칙/정상 예약 전수 검사 추가 없음. F01~F03 기존 수정 유지.
- 신규 개발 경계 시험 8개, 기존 513개 무변경, QA-03 원본 12개 및 QA-03-R1 원본 8개. Linux Python 3.13.5 일반 사용자 nobody의 새 venv wheel 설치본 541/541 PASS, 실패/오류/skip 0. manifest 49/49 및 설치 모듈 17/17. `docs/qa/QA03_R2_LINUX_INSTALL_EVIDENCE.txt` 원문, `QA03_R2_REMEDIATION_RESULT.md` 상세 및 `QA03_R2_REVALIDATION_REQUEST.md`. 이전 별도 독립 99개 원본은 이번 제공 자료에 없어 재실행하지 못함. 기존 감사 결과 96/99 및 유보 위험 유지.
- D01: 사용자의 통합 진행 승인(“알겠어 그럼 수정가자”)을 현행 계약 확정 동의로 해석하여 `CORE_09_CONTRACT.md` §9 반영. 기존 합성 OperationStore 각 3회/합계9, 관리형 WorkflowRuntime 각 1회/60초 및 enum 의미 유지. 별도 API 재시도 계약 아님. 해당 해석은 사용자 정정 가능. §10에 F04 경계 명시.
- D07: 새 검증 runner `scripts/qa03_r2_check.py`로 Windows 전체 stdout/stderr 및 runner 종료코드 저장 절차 제공. 신규 설치 및 모든 실행의 원문 제출 대기. R1의 사용자 제출 결과는 역사 기록 유지. 실제 Windows 재실행 및 D07 독립 증거 충족 판정 미완료.
- F04 FIXED_UNVERIFIED; F01~F03 독립 VERIFIED는 R1 기준, R2 회귀는 자체 검증. 운영 DB/CompanyData/API 접근 없음. 사용자 PC 적용/Git 미확인. R05 및 기존 R/D/V/CAN/T 제한 유지. 다음: Windows 541개 전체 증거 확보 → QA-03-R2 제한 독립 재검증 → CORE-09 종결 판단 → DATA-01 공식 착수. `core09_complete=false`, `independent_reaudit_complete=false` 유지.

## 2026-12-01 — QA-03-R2 Windows 자체 검증 결과 접수
- 사용자 제출 최종 JSON 기준 Python 3.12.10, 541/541 PASS(개발 521, QA-03 12, QA-03-R1 8), source 49, installed modules 17, clean_install_verified=true, d07_windows_verified=true, 연결 종료 1000회. 마지막 8개 9.067초 OK 및 하위 EXIT_CODE 0. 운영 DB/CompanyData/API 보고값 0.
- R2 수정 ZIP 내 manifest 및 wheel SHA-256 직접 대조 2/2 일치. 개발 측 Windows 직접 실행 아님. 제출 발췌는 `docs/qa/QA03_R2_WINDOWS_SUMMARY.txt`에 별도 보존. 전체 `QA03_R2_WINDOWS_EVIDENCE.txt` 및 runner 종료코드 미확인. 기존 사용자 PC 로그를 덮어쓰지 않는다.
- D07 개발 검증 성공 보고를 기록하되 독립 증거 충분성은 미판정. 앞선 CMD 종료코드 기록 명령의 리디렉션 문제로 runner 종료코드는 사후 복원하지 않는다. 기존 전체 로그를 먼저 확인하고 필요 시 신규 실행으로 확보한다. F04 독립 재검증, D07 증거 판단 및 CORE-09 종결 대기. D01 기존 계약 해석 및 기타 유보 조건 유지. DATA-01 공식 착수 보류.
- 이번 작업은 문서 변경 및 해시 대조만 수행. 제품/테스트/manifest/wheel 변경 또는 시험 재실행 없음. 운영 데이터/API 접근 없음. PC 전체 파일/Git 및 문서 적용 미확인.

## 2026-12-01 — QA-03-R2 Windows 전체 실행 증거 확인
- 사용자 제공 `docs/qa/QA03_R2_WINDOWS_EVIDENCE.txt` 전체 원문 확인. SHA-256: `0a55b0da8a07ca1cd725643355293e044ddd3283a3faed29ceceab5aaf819a70` (사용자 제출 원문 기준).
- 최신 수정 ZIP 내부 manifest 및 wheel 해시 각각 직접 대조 일치. 소스 49개 검증, 새 Windows Python 3.12.10 venv 생성, 오프라인 wheel 설치, 격리 import 경로 및 설치 모듈 17개 일치 확인. 하위 명령 6개 EXIT_CODE 0, 개별 성공 541개; 개발 521개 172.460초, QA-03 12개 16.712초, QA-03-R1 8개 9.067초. F04 L07 및 추가 경계 8개 PASS. 실패/오류/skip 0. 최종 JSON 정상, 운영 접근 보고값 0.
- 외부 CMD RUNNER_EXIT_CODE 기록은 누락(앞선 리디렉션 명령 오류). runner 소스는 성공 JSON 출력 후 return 0이나 실제 최상위 프로세스 종료코드 직접 증거는 없다. 사후 생성 금지. 개발 측은 현 증거로 재실행 불필요 판단; D07 증거 충분성 및 최종 종결은 독립 감사자가 결정한다.
- 원문은 사용자 PC에 있는 기존 파일을 그대로 유지하고 감사 전달 전 경로 개인정보 여부 확인. 필요한 경우 일관된 가명화 및 그 사실 명시(원문 해시와 가명화본 해시는 구별). 본 패치는 원문을 복제/덮어쓰지 않는다. 제품·시험·manifest·wheel 변경/추가 테스트 없음. 실제 PC Git 및 문서 반영 미확인. F04 FIXED_UNVERIFIED, D01 기존 해석 유지, R05 및 과거 유보 위험 유지. CORE-09 미종결; DATA-01 공식 착수 보류. 다음 QA-03-R2 제한 독립 재검증.


## 2026-12-01 — QA-03-R2 최종 독립감사 PASS / CORE-09 종결 적합
- QA-03-R2 PASS: F01~F04 VERIFIED, D01/D07 충족, 누적 등록 결함 17/17 해결 확인. 신규 확인 결함 없음(제한 검증 범위). QA-01/QA-02 종결 유지. 독립 설치 541/541, 과거 독립 96/99, 신규 M01~M06 6/6, 합계 643/646. 기존 직접 경로 실패 3건 유보 유지.
- 개발 측: 감사 목록 295/295 파일 SHA-256 일치(기준 ZIP+순차 패치+Windows 증거+R1 감사 원본 재구성, R1 감사 폴더 대소문자 대응). 감사 대상 ZIP 자체 및 사용자 PC/Git 미확인. 신규 독립 M01~M06 직접 재실행 Linux 3.13.5 nobody 6/6 PASS, 종료 0. 전체 541/99개 재실행 없음. 감사 원본 `docs/qa/QA03_R2/`, 개발 검토 및 실행 원문 `docs/qa/QA03_R2_DEVELOPMENT_REVIEW.md`, `QA03_R2_DEVELOPMENT_REPLAY.txt`.
- D07 독립 증거 충분 판정 수용: Windows 최상위 runner 종료코드 누락은 그대로 유지, 재실행 불필요. D01 계약 적합 판정 수용. CORE-09 기술 및 독립 감사 종결 조건 충족; 추가 수정·반복 감사 요구 없음. 최종 종결 및 DATA-01 공식 착수는 사용자 결정 대기. 이전 실행 JSON의 core09_complete=false는 당시 기록으로 유지한다.
- R01~R05, D02/D03, T01~T05 및 V/CAN/DATA 게이트 유지. DATA-01 비민감 구조/합성 DB/읽기 전용 연결 구조 개발 가능, 실제 ProductsDB 연결은 V02/V07-B 관련 검증 및 별도 승인 후. 운영 DB/CompanyData/실제 API/배포 승인 아님. 이번 문서 패치는 제품·기존 시험·manifest·wheel 변경 없음, PC 반영 미확인.

## 2026-12-01 — CORE-09 최종 종결 및 DATA-01 착수
- 사용자 진행 동의(“그래 그러면 …”, 별도 프로젝트 대신 기존 scripts 활용 제안에 “그래”)를 CORE-09 종결 및 DATA-01 착수 동의로 해석. QA-03-R2 PASS 및 유보 위험/운영 접근 게이트 유지. 과거 검증 JSON 변경 없음. CORE-09 감사 범위 종결, 운영 가동 승인 아님.
- R2 기준 소스 manifest 49/49 일치(기존 ZIP+R1/R2 소스 패치 재구성). 기존 제품 모듈, wheel, 기존 시험 무변경. 이번 단계의 추가 도구는 제품 패키지 밖 scripts에 위치.
- DATA-01 자료 확보 도구 `scripts/generate_synthetic_db.py` 구현 후보. 고정 ProductsDB 경로, 명시적 로컬 읽기 승인 옵션, 읽기 전용/rollback-journal 전제, 구조 메타데이터 및 선택적 최대 120행 7개 컬럼 합성 투영. 실제 값/원본 DDL/기본값/매핑표 미출력. 실제 스키마의 완전한 복제나 익명성 보장 아님. 자료 검토 전 외부 공유 금지. Windows 및 실제 DB 미실행.
- Linux Python 3.13.5 격리 신규 시험 10/10 PASS(기존 시험 재실행 없음). PC 적용/Git 미확인. 운영 DB/CompanyData 실제 접근 및 API 호출 없음(시험은 임시 가상 CompanyData만).
- 다음: 사용자 PC에서 합성 도구 자체 시험, 명시 승인 후 ProductsDB 로컬 자료 확보, 구조/제약/포장·운임 관계 검토. V02/V07-B 실제 연결 게이트 및 독립 검증 유지. 스키마·관계 미확인 상태에서 Repository 확정/연결 및 DATA-01 종결 금지. DATA-02 JSON 도구는 해당 단계에서 같은 scripts 방식으로 개발.


## 2026-12-01 — DATA-01 Windows 자료 확보 및 구조 확인
- Windows 사용자 제출 10/10 PASS (2.798초), 실제 로컬 추출 성공, PARTIAL_PRODUCTS_FIXTURE. 원본 쓰기/API 0 및 Repository 미연결 보고. 전체 Windows 로그 및 원본 DB 직접 확인 없음.
- 첨부 data.zip 구조 보고서/합성 DB 직접 분석: products 13개 필드, id PK, item_code UNIQUE, FK 없음; 합성 투영 7개 필드 86행, integrity_check 정상. 세부 결과 및 제한 `docs/logic/domain/DATA_01_SCHEMA_REVIEW.md`.
- 사용자 명시: ProductsDB는 ERP에서 사용하지 않는 쇼핑몰용 DB. ERP 구조 통합 불필요. 기존 쿠팡 호환성 유지. 필드 확장 가능성은 제안으로 기록하고 실제 변경은 별도 승인.
- DATA-01 자료 확보 완료(제출 범위), 실제 전체 DDL/품질/매핑/Repository 검증 미완료. 기존 V02/V07-B 및 실제 연결 승인 유지. 최신 전체 소스는 DATA-02 추출 이후 제출 예정. 이번에는 문서만 변경, 실제 DB/API 접근 및 테스트 재실행 없음. PC 반영/Git 미확인.

## 2026-12-01 — DATA-02A/B 자료 수집·합성 반출 후보 구현
- 사용자 승인: 별도 프로젝트 없이 기존 scripts에서 쿠팡·네이버 양쪽 자료 수집, 자동 합성 변환 및 전달 ZIP 생성. 실제 자료 확인 전 매핑/Repository/DB 설계 확정 금지. DATA-01 구조 분석 결과 유지, ERP와 독립된 상품 마스터. DATA-01 Repository는 DATA-02C/D 분석 후 확정. 이전 대화에서 제공된 쿠팡 상품 Excel 2개, 네이버 CSV/Excel 2개의 구조 확인 기록 유지; 이번 턴은 해당 상품 파일 재분석하지 않음. 상품 식별관계 실증 미완료.
- `scripts/prepare_data02.py` 신규: 쿠팡 조회 13유형, 네이버 조회 7유형 및 SELF 인증; 표본 수집, 고정 경로, 원본 로컬 보존, 독립 재변환, 합성 ZIP 후보. 읽기 POST만 허용, 기존 제품 모듈 직접 import 없음. 공식 API와 기존 인증 코드 참조. 기존 조회 소스의 DB 부수효과 경로 미사용. 새 DB/스키마/업무 규칙 변경 없음. 구조/식별 관계 용도의 초기 합성 규칙만 구현; 검증되지 않은 DB/Excel 관계 및 업무 수치 제약 미구현.
- 격리 Linux Python 3.13.5 신규 모의 시험 25/25 PASS, 기존 DATA-01 10/10 PASS. CORE R2 manifest 49/49 재구성본 일치. 전체 541개는 변경 범위 외로 재실행하지 않음. 실제 네트워크/운영 DB/CompanyData 접근 없음. 실제 Windows 실행 및 bcrypt/인증·권한 확인 없음. Git 및 PC 적용 미확인. 상세 `docs/logic/domain/DATA_02_ACQUISITION_DESIGN.md`, `DATA_02_LINUX_TEST_EVIDENCE.txt`, `DATA_02_SOURCE_SHA256.json`.
- 실제 응답 전체 필드 및 스키마·enum 후보는 미검증, 원본·합성 간 구조적 재식별 위험과 Windows 경로 권한/경합 남음. 범위는 전수 수집이 아닌 표본. 미분류 키 발견 시 ZIP 차단, 로컬 전용 검토 보고서(키 자체 민감 가능) 생성. 완성 배치 재변환만 지원. 사용자 로컬 검토 및 QA-04 독립감사 전 반출 금지. CLI `LIVE_ENABLED=False`로 실제 수집/재변환 잠금, 활성화는 QA-04 및 사용자 승인 후 별도 패치. QA-04 독립감사 요청서 작성. 다음: Windows 모의 시험/계획 출력 → QA-04 독립검증 → 필요한 수정 후 승인 및 활성화 → DATA-02 실제 자료 확보 → 종합 분석. 기존 CORE-09 종결 유지; DATA-01/02 미종결. 운영 변경·API 쓰기·원본 공유 금지.

## 2026-12-01 — DATA-02 조회 범위 정정 및 26유형 후보 구현
- 사용자 확정: 물류 관련 조회만 최대한 확보, 상태 변경 API 전면 금지. 기존 20유형 대비 쿠팡 14/네이버 12유형, 쿠팡 가격·재고 전용 제외, 접수번호별 철회 POST 및 상품 partial GET 추가; 네이버 그룹상품·묶음배송 단건·판매 옵션·표준 옵션·반품 택배사 GET 추가. 네이버 묶음배송 목록은 공식 명세에 자동 생성 가능성 있어 차단. 출고/반품지 및 희망일배송은 보류. 공식 근거·범위·제한 `docs/logic/domain/DATA_02_READ_SCOPE.md`. 전체 명세 원문 다운로드 및 실제 데이터 확보 아님.
- 소스 및 시험 2개 변경, 20유형 기준 manifest 2/2 일치. 확대 호출 한도 및 커서 처리, 누락/권한 오류 구분, 신규 식별자 관계 치환 및 미분류 필드 차단 유지. 일부 공식 명세의 세부 응답 미확인. 기존 R2 기준 파일 49/49 재구성 대조 일치, CORE 541개 재실행 없음. Linux Python 3.13.5 DATA-02 39/39, DATA-01 10/10 PASS. 기존 시험은 범위 변경에 따른 fixture/기대 목록 변경만 수행, 신규 시험 14개. 제품/DB 변경 없음. 실제 API/운영 DB/실제 CompanyData 접근 없음. Windows 및 최신 PC 소스/Git 미확인.
- 이전 DATA02_SCOPE_EXPANSION 문서 범위 폐기. 최신 QA-04 요청서 기준. CLI LIVE_ENABLED=False 유지. 다음 Windows 39개 + DATA-01 회귀 10개 및 PLAN 확인 → QA-04 제한 독립감사 → 별도 활성화 승인 → 실제 수집/반출 검증. DATA-01 Repository 및 DATA-02 미종결, 실제 자료 이전 매핑·DB 설계 확정 금지.


## 2026-12-01 — DATA-02 Windows 자체 시험 및 계획 확인 / QA-04 대기
- 사용자 제공 결과: 49개 시험 6.331초 OK, `--plan` PLAN_ONLY 및 live_calls=0. 기존 후보 기준 DATA-02 39개 + DATA-01 10개 회귀에 해당하는 합계 보고이며 개별 로그는 미제출. Python 버전 및 PC 소스 해시/Git 미확인.
- 개발 측 배포 후보 ZIP의 manifest 2/2 일치 확인 및 격리 `--plan` 직접 실행(종료 0). 제출된 26개 route, 제외/보류 9개, 호출/페이지 한도 및 live_calls=0 출력과 동일. 사용자 PC 소스 전체 일치의 증거는 아님. `docs/logic/domain/DATA_02_WINDOWS_SUMMARY.txt` 기록.
- QA-04 제한 독립감사 요청 가능. 실제 API 수집 및 합성 반출 잠금 유지; 활성화는 독립감사 결과 검토, 필요한 수정/재검증 및 별도 사용자 승인 후. 실응답/인증/경로 권한 및 개인정보 보호 실환경 검증 미완료. DATA-01 Repository 및 DATA-02 미종결, 매핑 및 DB 설계 확정 금지. 기존 CORE-09 종결 유지.
- 이번 변경은 문서만, 제품/수집기/시험/manifest 무변경. 시험 재실행 없음(계획만 실행), 실제 운영 API/DB/CompanyData 접근 없음. PC 문서 적용 미확인.


## 2026-12-01 — QA-04 독립감사 FAIL / 개발 검토
- 감사 원본 `docs/qa/QA04/` 10개 파일, 개발 판단 `QA04_DEVELOPMENT_REVIEW.md`, 실행 로그 `QA04_DEVELOPMENT_REPLAY.txt`. 감사 대상 ZIP 자체/PC/Git 미확인; 현재 보유 DATA-01/02 도구 및 시험 4/4 감사 SHA 일치. 감사 신규 20개 개발 재실행 7 PASS/12 FAIL/1 ERROR 동일. DATA-01/02 기존 49/49 PASS. 실제 API/운영 DB/실제 CompanyData 접근 없음. CORE 전체 회귀 미실시.
- 신규 F01 HIGH, F02~F06 MEDIUM 모두 수용·OPEN. F05는 설계 보완 포함. D01 공식 스키마 준비도, QA04-R01 재식별 위험, 기존 R03 경로 경합 별도 관리. 실제 개인정보 유출/외부 변경/계정 차단 관측 없음.
- 독립 판정: 실제 읽기 수집 FAIL/보류, 합성 반출 FAIL/보류, DATA-02C 공개·완전합성 자료 준비만 조건부 가능. CORE-00~09 및 QA-01~03 종결 유지. 기존 V/D/CAN 승인 게이트 유지.
- 개발 제안: F02~F05/R03 수집 안전성과 F01/F06/D01/R01 반출 안전성의 승인 경계 분리. 26유형 읽기 범위 유지, 공식 미확인 route 호출 금지, 조회량 단계 확대, 채널별 중단/로컬 checkpoint/부분 회수, 경로별 승인 투영 및 최소화. 별도 프로젝트/범용 엔진/DB 불필요. 제한 자체 시험 및 QA-04-R1 재검증 후 별도 실계정 승인 및 반출 승인. 실제 스키마/관계 미확인 시 추가 검증.
- 이번에는 문서 및 감사 증거만 추가; 제품/수집기/시험/manifest 변경 없음. LIVE_ENABLED=False 유지. 사용자 PC 적용 미확인. 다음은 사용자 승인 후 제한 수정 및 회귀 시험.


## 2026-12-01 — QA-04-R1 결함 통합 수정 후보 / 자체 Linux 검증
- 사용자 승인: 보조 도구 최소화, 실제 읽기 자료 확보 우선, 범용 익명화 엔진 개발하지 않음. 원본/구조 상세는 CompanyData 로컬 전용. 기존 26 조회 유형 및 9 제외·보류 범위 유지. 수집과 반출 승인 분리(`LIVE_ENABLED=False`, `EXPORT_ENABLED=False`).
- F01~F06 수정 후보: route/path/type 및 최소 봉투 검증, 요청 intent/result/index v2, 호출 횟수와 해시 검증, 401/429 즉시 정지·연속 실패 3회 중단, 유효 비정상 JSON 원본 보존·부분 로컬 구조 검토, 네이버 변경 코드 보존. Linux 경로 no-follow/dirfd 및 Windows 부모 handle/기존 CORE ACL 검증 재사용 후보. 실제 Windows path/읽기 권한/ZIP 경계 및 실제 스키마 D01/R01/R03 미검증. F01~F06 독립 VERIFIED 아님.
- 기존 DATA-01 10 + DATA-02 39 + R1 신규 14 = 63/63 Linux Python 3.13.5 PASS. 원본 독립 20/20 개발 재실행 PASS, 합계 83/83. 종료 DEV/IND/PLAN 모두 0. 기존 fixture 2곳 정정, 기대 삭제/완화 없음. 원본 독립 파일 및 DATA-01 2개 해시 무변경. CORE 제품 소스/운영 DB 변경 없음, 541개 CORE 재실행 안 함. 실제 API/실제 CompanyData/운영 DB 접근 없음. PC/Git 및 R1 Windows 미확인.
- 상세 `docs/qa/QA04_R1_REMEDIATION_RESULT.md`, `QA04_R1_LINUX_EVIDENCE.txt`, `QA04_R1_REVALIDATION_REQUEST.md`. 변경 및 기준 해시 `docs/logic/domain/DATA_02_SOURCE_SHA256.json`.
- 현재: QA-04 최초 FAIL 유지, R1 개발 수정 후보 자체검증 단계. 다음 Windows 63개 및 PLAN 확인 → QA-04-R1 제한 독립 재검증(수집/반출 별도) → 실제 경로·권한/소량 조회 별도 승인. 수집 먼저 승인 가능 여부 독립 판단, 반출은 실제 필요한 경로/값 검토 후 별도 승인. 원본·로컬 상세 보고서 외부 전달 금지. DATA-02C/D 및 Repository/DB 매핑 미종결, CORE-09 종결 유지.

## 2026-12-01 — QA-04-R1 Windows 자체 검증 결과 접수 및 재검증 인계
- 사용자 제출 `Ran 63 tests in 24.599s / OK` 및 `--plan` 출력: 26 route, 9 제외·보류, live_calls=0, collection_enabled=false, export_enabled=false, 기존 수집 상한 유지. Windows 사용자 제출 요약이며 개발 측 직접 실행 아님. 개별 시험 로그·Python 버전·PC 소스 해시·Git 상태 미확인.
- 개발 측 이번 검토: R1 수정 ZIP과 DATA01 패치 기준 manifest 6/6 일치, R1 ZIP CRC 정상. 임시 Linux 경로에서 수정 후보 `--plan` 재실행 후 제출 JSON과 전체 값 일치. 신규 API/CompanyData/운영 DB 접근 없음. 이번 작업에서 개발 및 독립 시험 재실행 없음. 기존 Linux 63+20 PASS 기록 유지.
- F01~F06 개발 수정 및 자체 검증 완료(후보), 독립 판정 대기. QA-04 최초 FAIL 유지. 수집/반출 잠금 모두 유지. 다음 단계 QA-04-R1 제한 독립 재검증: 소량 실제 읽기 전용 로컬 수집 적합성과 외부 반출 적합성을 별도로 판정 요청. D01/R01/R03, 실제 Windows 경로·권한·스키마 및 소량 실계정 검증 미완료. 실제 API 활성화 및 외부 반출 금지 유지. CORE-09 종결 유지.
- 원문 발췌 `docs/qa/QA04_R1_WINDOWS_SUMMARY.txt`, 갱신 요청서 `docs/qa/QA04_R1_REVALIDATION_REQUEST.md`. 이번 패치는 문서만 변경하며 사용자 PC 반영 미확인.

## 2026-12-01 — QA-04-R1 독립 조건부 합격 및 개발 검토
- 독립 CONDITIONAL_PASS, 기존 F01~F06 VERIFIED, 신규 F07 MEDIUM OPEN. 수집 조건부 적합이나 현재 활성화 보류, 외부 반출 FAIL, DATA-02C 공개/독립 합성 자료 준비만 조건부 가능. CORE-09 및 QA01~03 종결 유지.
- 신규 독립 10개 개발 재실행 9 unittest ok/1 error (B03 F07 재현, B07~09 위험 진단 포함). Linux Python 3.13.5 nobody, 종료 1. DATA-02 기준 및 감사 해시 6/6, CORE 모듈 17/17 일치. --plan 26 route, 9 제외/보류, live_calls=0, 양쪽 잠금 false. 기존 63+20 시험 이번 재실행 없음. 전체 감사 대상 ZIP/사용자 PC/Git 미확인. 실제 API/운영 DB/실제 CompanyData/인증정보 접근 없음.
- F07 수용: 전송 전 거부 기록에 정상 전송 계약을 강제하여 replay 실패. 명시적 거부 계약, 호출수/원본/intent/result 검증 유지, 누락 페이지 기록을 제한 수정. R03 읽기 및 ZIP 발행 경합, R01 소수 동일 치환과 구조 재식별, D01 실제 스키마 미확인 수용. 수집 승인 조건 우선 해결, ZIP 발행 및 최소 반출 검증은 별도 단계. 범용 익명화 엔진 개발 금지.
- 다음: F07 제한 수정, 초기 소량 호출 상한(인증 포함) 강제 및 사용자 확정, Windows 읽기·쓰기/권한/기밀성/비공유·비동기화/설치 환경 안전성 검증, 제한 독립 재검증 및 별도 사용자 승인 후 실제 로컬 수집. EXPORT_ENABLED=False 유지. 원본·인증정보·요청 메타·로컬 구조 보고서 외부 반출 금지. 실제 상품 매핑/DB 확정 유보.
- 상세 docs/qa/QA04_R1_DEVELOPMENT_REVIEW.md, QA04_R1_DEVELOPMENT_REPLAY.txt, 감사 원본 docs/qa/QA04_R1/ 12개. 문서/감사 기록만 변경, 제품·수집기·시험·manifest 무변경, 사용자 PC 반영 미확인.

## 2026-12-01 — QA-04-R2 수집 차단 문제 제한 수정 후보
- 사용자 진행 동의: F07 수정, 최초 채널별 10회(인증 포함) 소량 수집 후보, Windows 비민감 사전 점검. 실제 수집 승인 아님. 기존 26개 조회 범위/9 제외·보류 유지, 최초 실행은 주문 목록 위주 표본, 전체 수집 아님.
- F07 명시적 전송 전 거부 기록 검증, 카운터/원본/intent/result/동일 거부 코드 대조 및 미완료 범위 기록. Client 호출 상한/실제 진입 10회 강제. 읽기 핸들 및 private ACL 보완, --preflight 메타·의존성 확인, 실제 활성화 시 비공유·비동기화 사용자 확인. 양쪽 실행 잠금 유지.
- Linux Python 3.13.5 nobody 자체 시험 75/75, 최초 독립 20/20, R1 독립 9 ok/1 error(B07 과거 취약 동작 기대가 차단됨), F07 B03 ok. B08/B09 잔존 위험 진단. CORE src 17/17 일치, 기준 manifest 6/6 및 원본 독립 시험 2/2 일치. CORE 541개 반복 시험 없음. 기존 개발 시험 1개 확인 인자만 변경, 신규 12개 추가. 실제 API/CompanyData/운영 DB/인증정보 접근 없음.
- 상세 QA04_R2_REMEDIATION_RESULT.md, QA04_R2_LINUX_EVIDENCE.txt, QA04_R2_REVALIDATION_REQUEST.md. Windows 75개 및 PLAN, --preflight(실제 비민감 메타데이터) 실행 필요. PC 적용/Git/실제 경로 및 native handle 미확인. 독립 제한 재검증 및 별도 승인 전 수집 비활성, 반출 FAIL 유지. R03 ZIP 발행/R01/D01은 실제 수집 후 별도 반출 단계. CORE-09 종결 유지. DATA-02 및 Repository/DB 매핑 미종결.


## 2026-12-01 — QA-04-R2 Windows 자체 시험 PASS / 사전 점검 BLOCKED
- 사용자 제출 75/75 PASS (31.812초), PLAN_ONLY 26개 조회 및 9개 제외·보류, 초기 10회/채널, live_calls=0, collection_enabled=false, export_enabled=false. --preflight PREFLIGHT_BLOCKED / DEPENDENCY_UNVERIFIED / live_calls=0. 실제 수집 활성화 조건 미충족.
- 개발 측 R2 소스 확인: 경로/ACL 검사 이후 의존성 import 및 합성 bcrypt probe 예외를 일반화하는 분기. bcrypt 미설치 유력하나 미확정; 기존 CORE pyproject.toml dependencies=[] 확인. 동일 가상환경에서 bcrypt 합성 probe 확인 후 필요 시 bcrypt만 설치하고 preflight 재실행. 권한 변경/잠금 해제 금지.
- 상세 사용자 제출 발췌 및 진단 계획 docs/qa/QA04_R2_WINDOWS_BLOCKED_SUMMARY.txt. 이번 문서 패치만 변경; 제품/수집기/시험/manifest 무변경. 시험 재실행 없음, 실제 운영 API/DB/CompanyData 접근 없음. PC 반영/전체 로그/해시/Git 미확인. F07 독립 재검증 및 수집 활성화 보류, 반출 FAIL 유지, CORE-09 종결 유지.


## 2026-12-01 — QA-04-R2 Windows 사전 점검 통과 및 독립 재검증 인계
- 사용자 제출: bcrypt 미설치 확인, 동일 venv에 bcrypt 5.0.0 설치, 합성 hash/checkpw=True, Python 3.12.10에서 PREFLIGHT_METADATA_OK. core_import=true, private_acl_check=true, operator_nonshared_nonsync_confirmation_required=true, live_calls=0, export_created=false. 기존 의존성 차단 해소. 앞선 Windows 75/75(31.812초) 및 PLAN_ONLY 결과 유지(설치 이후 시험 재실행 없음).
- 운영자 비공유·비동기화 확인, 독립 재검증, 별도 사용자 승인 및 활성화가 남음. 메타데이터 점검 성공은 실제 API 인증·모든 Windows 경합·기밀성 검증 완료 아님. PC 소스 해시/Git/전체 시험 로그 미확인.
- 다음 QA-04-R2 수집 안전성 제한 독립 재검증. F07 OPEN(개발 수정 후보), 최초 10회/채널 인증 포함, 수집/반출 잠금 유지, 반출 FAIL 및 R03 ZIP/R01/D01 위험 유지. CORE-09 종결 유지. 원본/인증/로컬 구조 보고서 반출 금지.
- 상세 docs/qa/QA04_R2_WINDOWS_SUMMARY.txt 및 갱신 QA04_R2_REVALIDATION_REQUEST.md. 문서만 변경, 제품/수집기/시험/manifest 변경 없음. 개발 측 이번 시험 재실행 및 운영 API/DB/CompanyData 접근 없음. 사용자 PC 문서 반영 미확인.


## 2026-12-01 — QA-04-R2 독립 재검증 조건부 합격 / 수집 활성화 조건 확인 대기
- 독립 CONDITIONAL_PASS, F01~F07 VERIFIED, F08 MEDIUM OPEN(로컬 구조 보고서 출력 child private ACL 검사 누락; raw 수집 비차단, 보고서 전 처리). 로컬 원본 수집 조건부 적합, 반출 FAIL, DATA-02C 조건부. CORE-09 및 QA01~03 종결 유지. 독립 전체 115 실행 113 unittest OK/1 FAIL(C09)/1 ERROR(B07 이전 취약 기대 차단), 위험 진단 정상 실행 포함.
- 개발 측 보유 패치 재구성 감사 해시 DATA 도구·시험 8/8, CORE 제품 17/17 일치. R2 독립 신규 10개 Linux 직접 재실행 9 OK/1 FAIL 동일. Windows probe Linux WINDOWS_REQUIRED 확인, 실제 Windows 미실행. 기존 75+20+10 재실행 없음. 감사 전체 대상 ZIP/PC/Git 미확인. 실제 API/DB/CompanyData/인증정보 접근 없음.
- 다음: 감사 원본 windows_boundary_probe.py로 PC 8+3 해시/native synthetic 경계 확인, 운영자 비공유·비동기화 및 신뢰 경계 확인, 별도 사용자 승인, 수집 전용 활성화 변경/hash 확인 후 단일 pilot(10회/채널, 인증 포함). F08 해결 전 --local-review 금지, --replay/반출 잠금 유지. 활성화 시 local-review 명시 차단 필요. 전체 재감사 불필요, 제한 이행 검증. 원본·인증·journal·구조 보고서 외부 전달 금지. 자동 반복/상한 확대 금지. D01/R01/R03 ZIP 반출 단계에 별도 유지.
- 이번 패치: docs/qa/QA04_R2/ 감사 원본 17개(Windows probe 포함), QA04_R2_DEVELOPMENT_REVIEW.md, QA04_R2_DEVELOPMENT_REPLAY.txt 및 본 문서. 수집기/제품/시험/manifest 변경 없음, 양쪽 잠금 유지, 실제 수집 승인 아님. PC 반영 미확인.

## 2026-12-01 — QA-04-R2 Windows native probe BLOCKED / 원인 진단
- 사용자 제출: 정확한 원본 probe 명령에서 BLOCKED / LOCAL_BOUNDARY_OR_ENVIRONMENT_UNVERIFIED / live_calls=0. Windows native 경계 및 PC 해시 검증 통과 미확인, 기존 PREFLIGHT_METADATA_OK와 Windows 75/75 기록 유지.
- 원본 감사 ZIP 및 개발 인계 ZIP의 probe 바이트 일치 확인. 원본은 광범위한 예외를 하나의 오류로 표시하여 현 출력만으로 원인 확정 불가. 진단 사본은 원래 검사 순서와 기대 조건을 유지하고 단계/고정 파일명/허용된 예외 종류·코드/정수 오류번호만 출력. 원본은 수정하지 않음.
- 수집기/CORE/시험/잠금/권한 변경 없음. 진단 사본 Linux 문법 및 비Windows 차단 확인, Windows 실행 미확인. 실제 API/운영 DB/인증정보/CompanyData 접근 없음. 수집·반출 활성화 보류, F08 및 기존 잔존 위험 유지. 다음: 진단 결과 확인 후 원인별 최소 조치, 원본 또는 감사자가 인정한 동등한 경계 검증.


## 2026-12-01 — QA-04-R2 Windows native 부모 rename 차단 실패 / WINFIX 수정 후보
- 사용자 제출 진단: BLOCKED / LOCAL_BOUNDARY_OR_ENVIRONMENT_UNVERIFIED / stage=PARENT_RENAME / RuntimeError / PARENT_RENAME_NOT_BLOCKED / live_calls=0 / export_created=false. 진단 실행 흐름상 DATA 8개·CORE 경계 3개 해시, 임시 합성 파일 쓰기/읽기 및 부모 핸들 획득 통과; 후속 파일 교체/쓰기 차단은 미실행. QA-04-R2 조건부 판정은 유지하되 실제 수집 활성화 조건 미충족.
- 원인 후보: `windows_parent_guard`가 FILE_READ_ATTRIBUTES(0x80)만 요청하여 Windows 공유 제한 적용이 보장되지 않음. FILE_LIST_DIRECTORY(0x01) 추가, share=3(READ|WRITE, DELETE 제외) 및 모든 나머지 검사·잠금 유지. 일반 Windows rename 방어 후보이며 실제 NTFS 동작 검증 필요. 권한 변경/관리자 실행 불필요. 공식 근거: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew 및 https://learn.microsoft.com/en-us/windows/win32/fileio/file-access-rights-constants .
- 변경 대상 `scripts/prepare_data02.py`의 한 함수 한 호출 인자 및 주석. 기존 해시 a1917a5421f688967f0e380d38cb33df627217afbe3bbee1828a22f7683d0374, 후보 해시 c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d. 기존 감사 manifest 8/8 사전 일치, CORE 17/17 감사 해시 일치. 신규 모의 계약 시험 3개 추가, 기존 시험/감사 원본 무변경. Linux Python 3.13.5 비특권 nobody 개발 78/78 PASS, 최초 독립 20/20, R1 9 OK/1 ERROR(B07 기존 취약 동작 기대 차단), R2 9 OK/1 FAIL(C09/F08 기존 미해결). 최초 독립 실행 시 QA04_PROJECT 미설정 및 R1 직접 실행에 unittest.main 미포함 확인 후 올바른 명령으로 재실행. CORE 전체 시험 미실시. 실제 API/운영 DB/CompanyData/인증 접근 없음.
- 신규 개발 측 `docs/qa/QA04_R2/windows_boundary_winfix_probe.py`: 원본 시험 보존, 수정 소스 해시와 기존 7개 DATA 및 3개 CORE 경계 해시 검증, 기존 native 시험 조건 유지 및 핸들 없는 rename 대조(획득 전·해제 후). Linux WINDOWS_REQUIRED 확인. Windows 검증은 미실시. 다음: Windows 78개 및 신규 probe 결과 확인 → 수정 diff/해시와 native 증거를 독립 감사자에게 제한 확인 요청(전체 감사 반복 불필요) → 저장소 조건 및 별도 승인 후 수집 전용 활성화 검토. 원본 R2 probe는 이전 해시 대상이므로 수정본에 그대로 실행하면 해시 차단됨.
- F08 및 R01/R03 ZIP/D01 보류 유지. --local-review/반출 금지, 양쪽 잠금 유지, 실제 수집 승인 아님. 사용자 PC 반영 및 Git 미확인. CORE-09 종결 유지.

## 2026-12-01 — QA-04-R2 WINFIX Windows native 검증 통과 / 제한 이행 확인 대기
- 사용자 제출 Windows 78/78 PASS(25.573초), WINDOWS_WINFIX_PROBE_OK, Python 3.12.10. 후보 소스 SHA256 c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d, baseline 8개 중 기존 7개 불변, CORE 경계 3개 일치. 임시 합성 파일 읽기·쓰기 및 부모 rename/파일 교체/쓰기 차단, 보호 전후 rename 대조 통과. live_calls=0/export_created=false. 원본 감사 도구가 아닌 수정 후보용 개발 probe의 사용자 PC 실행 증거.
- 개발 측 보유 수정 ZIP 무결성 및 후보 SHA 일치, R2→WINFIX diff 한 호출 인자와 주석만 확인. 이번 시험 재실행 없음. 독립 감사 판정 R2 CONDITIONAL_PASS 유지, F01~F07 VERIFIED 유지. WINFIX 제한 이행 확인 필요(전체 재감사 불필요). 실제 PC Git/전체 로그 및 실제 저장소 조건 미확인.
- 다음: 수정 diff·해시·Windows 증거로 독립감사자 제한 이행 확인 → 운영자 비공유·비동기화 및 신뢰된 저장 경계 확인 → 별도 사용자 승인 → 수집 전용 활성화 diff/hash 확인 → 단일 pilot 채널별 최대 10회(인증 포함), 동시/자동 재실행 금지. F08 해결 전 --local-review 금지 및 활성화 시 명시 차단. EXPORT_ENABLED=False 및 재변환/반출 잠금 유지. F08/R01/R03 ZIP/D01은 별도 처리. 원본·인증·요청 기록·구조 보고서 외부 전달 금지. CORE-09 종결 유지.
- 이번 패치 문서만 변경. 사용자 PC 문서 반영 미확인. 실제 API/운영 DB/CompanyData 접근 없음. 상세 docs/qa/QA04_R2_WINFIX_WINDOWS_SUMMARY.txt 및 QA04_R2_WINFIX_CONFIRMATION_REQUEST.md, QA04_R2_WINFIX.diff.


## 2026-12-01 — QA-04-R2 WINFIX 제한 독립 이행 확인 PASS / 최초 원본 수집 승인 대기
- 독립 WINFIX PASS, QA-04 및 로컬 수집 CONDITIONAL_PASS 유지, 외부 반출 FAIL 유지. F01~F07 VERIFIED, F08 MEDIUM OPEN(보고서 출력 전 수정), 제한 검증에서 신규 결함 없음. CORE-09 및 QA01~03 종결 유지.
- 독립 Linux 직접 실행 88/88(개발 78, WINFIX 신규 4, 기존 R2 선택 회귀 6). Windows 사용자 제출 78/78 및 native probe를 독립 감사자가 동등한 제한 증거로 인정(감사자 직접 Windows 실행 아님). 전체 기존 독립 시험 반복 실행 아님.
- 개발 측 이번 확인: 감사 패키지 CRC 정상, 보유 WINFIX 스크립트 SHA256 c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d 일치, 보유 manifest 9개 항목과 감사 해시 목록 9/9 일치(전 파일 실물 재해시 아님), 인계 PROJECT_STATUS 해시 일치. WINFIX 신규 독립 모의 시험 4/4 직접 재실행. 감사 대상 전체 ZIP/현지 Git 및 실제 운영 ACL/저장소 조건 미확인. 실제 API/DB/CompanyData/인증 접근 없음.
- 남은 조건: 운영자가 저장소/인증파일/상위 경로 신뢰 경계 및 비공유·비동기화 확인; 최초 단일 pilot 별도 승인; 개발팀 수집 전용 활성화 diff/hash 확인(전체 재감사 불필요). LIVE_ENABLED 변경 시 --local-review 명시 차단, EXPORT_ENABLED=False, --replay 금지, 26 route 및 PILOT_CALLS=10 유지. run_live preflight 필수. 쿠팡 10회/네이버 인증 포함 10회 최대, 자동 반복·동시 실행·임의 확대 금지. 최초 pilot은 26종 전체 검증이 아님. 원본 및 부분 기록 보존, 반출 없음.
- F08/R03 ZIP/R01/D01 별도 유지. 실제 원본/인증/요청 journal/구조 보고서 외부 전달 금지. 이번 패치 문서와 감사 원본만 포함, 소스/시험/manifest/잠금 변경 없음. 사용자 PC 반영 미확인. 상세 docs/qa/QA04_R2_WINFIX_FINAL_REVIEW.md 및 QA04_R2_WINFIX_CONFIRMATION/ 감사 원본 11개.


## 2026-12-01 — DATA-02 최초 단일 pilot 사용자 승인 및 수집 전용 활성화
- 2026-12-01 사용자 명시 승인: CompanyData 및 인증파일과 상위 저장 경로의 신뢰 경계, 비공유·비동기화 조건 확인(사용자 진술); 채널별 최대 10회(인증 포함) 최초 단일 읽기 전용 수집 승인. 동시/자동 반복 및 확대 승인 없음.
- 독립 WINFIX PASS, QA-04 및 수집 CONDITIONAL_PASS, 반출 FAIL 유지. F01~F07 VERIFIED; F08 OPEN. 활성화는 WINFIX 판정에 명시된 잔여 조건의 개발 측 이행이며 새로운 독립 감사 판정이 아님.
- `LIVE_ENABLED=True`; `--local-review` 명시 차단; `EXPORT_ENABLED=False`, `--replay` 차단. 26개 route, PILOT_CALLS=10, preflight, 기존 오류 중단 및 원본 저장 계약 변경 없음. CORE/DB/운영 프로그램 변경 없음.
- 단일 실행 승인은 운영자 준수 조건이다. 영속적인 1회 토큰/프로세스 간 잠금은 이번 패치에 추가하지 않았다. 재실행/동시 실행 금지. 중단 또는 일부 실패도 재실행 승인이 아니다.

### 해시 및 시험
- WINFIX 기준 source SHA256: `c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d`
- 활성화 source SHA256: `f24262e74e82b09d57eb8882d5a13aa79fed1b0c52b649f55d73979e3bff4ead`
- 기준 manifest 실제 파일 9/9 일치, CORE 제품 17/17 일치. 기존 감사 manifest는 DATA_02_WINFIX_AUDITED_SHA256.json에 그대로 보존. 현재 manifest는 DATA_02_SOURCE_SHA256.json(10개). 기존 WINFIX probe는 기준 해시에 묶여 있어 활성화 후 재실행하면 해시 불일치가 정상이다.
- 기존 잠금 상태를 검증하는 개발 시험 2개의 설정만 명시적 False mock으로 변경; 기존 기대값 유지. 신규 활성화 시험 4개. Linux 82/82 PASS(기존 78+신규 4). 별도 독립 시험 및 CORE 전체 시험 재실행 없음. Windows 활성화 버전 실행 미확인.
- diff: DATA02_PILOT_ACTIVATION.diff, 로그: DATA02_PILOT_ACTIVATION_LINUX.txt.

### PC 적용 및 실행
1. WINFIX 원본 소스 SHA256 확인 및 Git/별도 안전한 기준본 보존(PC Git 상태 미확인). patch를 development에 해제.
2. `certutil -hashfile scripts\prepare_data02.py SHA256`으로 활성화 해시 확인. `python -X utf8 -m unittest discover -s tests\unit -p "test_data0*.py" -v` 82 tests OK 확인. `python -X utf8 scripts\prepare_data02.py --plan`으로 collection_enabled=true, export_enabled=false, initial_live_calls_per_channel=10, live_calls=0 확인. `--preflight` 결과 정상 확인.
3. 위 조건 충족 및 다른 수집 프로세스 없음 확인 후 다음 명령 **한 번만** 실행.

```cmd
python -X utf8 scripts\prepare_data02.py --collect --qa04-reviewed --allow-live-read --confirm-private-storage
```

- 정상/부분 종료: LOCAL_COLLECTION_STARTED 및 LOCAL_COLLECTION_ENDED_REVIEW_REQUIRED(전체 API 성공 의미 아님). BLOCKED 또는 중단 시 원본/부분 기록 보존, 임의 재시도 금지. 터미널의 상태 출력만 전달 가능; 원본 JSON, journal/index, 인증파일, 보고서는 외부 전달 금지. F08 처리 전 구조 보고서 실행 금지. 실제 API 결과와 권한/부하, D01/R01/R03 ZIP 미검증.
- 최초 pilot은 전체 26종 수집이 아니다. 실제 실행 0회(개발 측), Windows 활성화/사용자 PC 최신 전체 소스·Git·전체 감사 대상 ZIP 직접 미확인.


## 2026-12-01 — DATA-02 최초 pilot 실행 종료 보고 / 원본 검증 대기
- 사용자 PC 실행 출력: LOCAL_COLLECTION_STARTED → LOCAL_COLLECTION_ENDED_REVIEW_REQUIRED, export_created=false. 승인된 단일 실행은 사용한 것으로 기록하고 추가 호출/동시 실행 금지. 실제 API 성공 건수, 호출 수, 저장 응답 수, 인증/권한 오류, 응답 무결성 및 커버리지는 출력만으로 확정 불가. 사용자 PC 활성화 SHA, 82개 Windows 회귀 및 활성화 직전 preflight 출력 미제출. 원본·index/journal·인증정보·구조 보고서 외부 전달 금지.
- 사용자 소스 ZIP 갱신 보고. 현재 제공된 logistics_core_project.zip CRC 정상이나 실제 scripts/prepare_data02.py SHA256은 c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d(WINFIX 기준); 활성화 패치 f24262e74e82b09d57eb8882d5a13aa79fed1b0c52b649f55d73979e3bff4ead과 다름. 최신 PC/Git 상태 및 새 업로드 여부 미확인. WINFIX 기준본 보존.
- 신규 scripts/data02_pilot_check.py는 기존 승인된 수집기의 안전 읽기/경로/무결성 검증기를 재사용한 제한적인 로컬 확인 도구. 고정된 채널·route·상태·숫자 집계 및 허용된 중단코드만 stdout 출력, 원본값/요청조건/식별값/경로/예외문자열 출력 금지. 지정 run만 검증, 실제 API/DB/인증 접근 및 보고서 파일 생성 없음. 활성화 SHA 고정, 채널별 10회 상한 검사. F08 관련 --local-review 및 반출 잠금 변경 없음. 이 도구는 구조 분석 또는 반출 승인이 아님.
- Linux 격리 합성 자료 신규 점검 4/4 PASS(빈 index, 미승인 중단코드 숨김, 상한 불일치 차단, 예상외 파일 차단). 기존 82개 재실행 및 Windows 실행 미실시. 기존 제품/수집 소스 및 독립감사 판정 변경 없음. 추가 실제 조회 승인 없음. 다음: 사용자 PC 집계 결과 확인 → 필요한 수집 범위 및 F08/반출 안전성 처리 범위 결정.


## 2026-12-01 — DATA-02 최초 pilot 결과 확인 / 후속 수집 및 반출 설계 대기
- 사용자 PC `data02_pilot_check.py` 실행 결과 PILOT_COUNTS_VERIFIED, 양 채널 INDEX_AND_RESPONSES_VERIFIED. 쿠팡 10회(인증 0), 9개 응답 저장: c_daily RECEIVED 3/EMPTY 2/FAILED 1, c_minute RECEIVED 1/EMPTY 3. 네이버 10회(인증 1), 9개 응답 저장: n_conditional RECEIVED 5, n_changed RECEIVED 4. 합계 20회(인증 포함), 데이터 조회 19회, 저장 응답 18개(비어 있지 않은 응답 13, 빈 응답 5), 실패 1. 주문 건수 아님. 양 채널 STOPPED/BUDGET_EXHAUSTED/limited=true는 수집기 초기 상한 도달; API 서버 rate-limit 오류 판정 아님. 쿠팡 실패의 구체 원인 및 실제 응답 스키마 미확인. 원본은 로컬에 보존.
- 점검 도구의 활성화 스크립트 해시 검사 및 원본/index 검증을 통과했다는 사용자 출력 증거; 독립적으로 PC 직접 확인한 것은 아님. 활성화 버전 Windows 82개 시험 및 직전 preflight 출력은 여전히 미제출. 이번 개발 측 시험 재실행, 실제 API/운영 DB/인증/CompanyData 접근 없음.
- 현재 26개 route 중 4개에서 응답 확보(쿠팡 2/14, 네이버 2/12); 나머지 22개 미호출. 4개 route도 기간/상태/페이지 전체 확보 판정 아님. 기존 단일 수집 승인 소진; 기존 --collect 재실행 금지. 현 CLI LIVE_ENABLED=True인 점 유지; 운영자 준수 필요. 구조 보고서/합성 반출 금지 유지(F08/R01/R03 ZIP/D01 미해결). CORE-09 종결 유지. DATA-02 종결 아님.
- 다음 개발 제안(미승인): 기존 수집 자료를 재사용하고 쿠팡 실패를 비민감 고정 오류코드로 확인; 나머지 조회 유형(주문 상세/이력, 클레임, 상품/옵션, 배송정책)을 우선하는 후속 수집 계획. 단순 600회 확대 및 동일 sweep 반복 금지. 실제 호출은 범위/상한 확정 및 별도 사용자 승인 후. F08 수정 및 최소 구조/업무값 반출 검증은 별도 단계. 원본/인증/요청 기록/로컬 구조 보고서 업로드 금지.
- 이번 패치는 PROJECT_STATUS.md 및 docs/logic/domain/DATA_02_PILOT_COUNTS_20261201.json만 변경. 해당 JSON은 사용자 제출 집계의 기록본이며 원본 API 응답 아님. 소스/시험/잠금/manifest 변경 없음. 사용자 PC 반영 및 Git 상태 미확인.


## 2026-12-01 — DATA-02 후속 수집 계획 제안
- 활성화 패치의 실제 수집기 소스 해시 f24262e74e82b09d57eb8882d5a13aa79fed1b0c52b649f55d73979e3bff4ead 확인. 기존 순차 수집은 주문 목록이 예산을 먼저 소진. 사용자 제출 pilot 집계 18개 원본, 4종 응답 확보 기준.
- DATA_02_FOLLOWUP_PLAN.md에 미수집 22종 우선 및 채널별 최대 60회(인증 포함) 제안, 구역별 예산과 검증 조건 기록. 승인 대기이며 실제 실행 승인 아님. 기존 WINFIX 감사 조건은 최초 10회 pilot에 한정. 변경 범위의 자체/제한 독립검증 필요.
- 문서만 변경; 소스/테스트/실행 잠금/manifest 변경 및 테스트 실행 없음. 실제 API/DB/CompanyData 접근 없음. 기존 단일 수집 승인 소진, 재실행 금지. F08 및 반출 FAIL 유지. Windows 활성화 회귀 82개 결과 및 PC/Git 최신 상태 미확인.


## 2026-12-01 — DATA-02 후속 수집 후보 구현 / 실제 호출 미승인
- 사용자 승인: 기존 18개 원본 재사용, 미수집 22종 우선, 채널별 60회(인증 포함) 및 구역별 예산, 상태 변경·DB·반출 금지. 개발 및 자체 검증만 승인, 실제 API 호출은 별도 승인.
- `scripts/data02_followup.py` 신규(sha256 93094e7c3f5cb3ee6c0dcd34ee07359d76f360fadb728273c0c4d931a6a8808c), `prepare_data02.py`는 소진된 pilot LIVE_ENABLED=False로 재잠금(sha256 e1f1845b6555298eef7ea69ef034882fa314787c53a1353e2fee68dbc31bf75b). 기존 route/transport/Collection/CORE 제품 소스 변경 없음. 신규 FOLLOWUP_ENABLED=False, EXPORT_ENABLED=False, --local-review 및 --replay 차단. 기존 활성화 역사 시험은 LIVE_ENABLED=True mock으로 기대값 유지. 신규 후속 시험 16개.
- Linux Python 3.13.5 비특권 nobody 개발 98/98 PASS(기존 82+신규 16, 2.182초), 기준 manifest 실제 10/10 일치, 현재 manifest 12개, CORE 17/17 동일(기준 및 현재 업로드 ZIP 대조). 최초 독립 시험/CORE 전체 재실행 없음. 실제 API·운영 DB·CompanyData·인증 접근 없음. 최신 사용자 PC/Git, Windows 98개 시험 및 신규 inspect 검증 미확인. 현재 전체 업로드 ZIP의 수집기 SHA는 WINFIX c79944...이며 활성화 패치 f24262... 기준으로 재구성.
- `--inspect-pilot <RUN> --confirm-private-storage`는 원본 읽기 검증/고정 오류코드 집계만 출력, 네이버 동일 계정/현재 쿠팡 vendor 검사는 별도. 기존 `data02_pilot_check.py`는 이전 SHA 고정이므로 이번 relock 이후 새 inspect로 대체. 실제 새 수집은 별도 승인 후에만. 동일 pilot 1회 marker 및 구역별 예산, 신규 run, 재호출 차단. 원본 구조 보고서/반출 금지. F08/R01/R03 ZIP/D01 및 반출 FAIL 유지.
- 다음: Windows 98개 회귀 및 plan, inspect 결과 확인 → 변경 범위 제한 독립검증 → 같은 계정·저장소 조건·운영 호출 경합 확인 및 별도 사용자 승인 → 신규 후속 수집만 활성화. 전체 22종 및 상품 상세 전수 보장 아님.
- 상세 DATA_02_FOLLOWUP_PLAN.md, docs/qa/DATA02_FOLLOWUP_AUDIT_REQUEST.md, DATA02_FOLLOWUP.diff, DATA02_FOLLOWUP_LINUX.txt. 기존 pilot 활성화 manifest 별도 보존.


## 2026-12-01 — DATA-02 후속 수집기 Windows 검증 통과 / 제한 독립검증 대기
- 사용자 제출 Windows 98/98 PASS(37.734초). FOLLOWUP_PLAN_ONLY, enabled=false, export_enabled=false, live_calls=0. 채널별 60회, 구역별 쿠팡 9/16/35, 네이버 9/40/11 및 22개 route 계획 출력 확인.
- PILOT_REUSE_VERIFIED: 쿠팡 원본 9개/요청 기록 10개/HTTP_504 1건, 네이버 원본 9개/조회 기록 9개/실패 없음. 네이버 인증은 조회 기록 집계와 별도. 원본 18개 재사용 검증 사용자 실행 확인. HTTP_504 상세 서버 원인 미확인, 실패 자동 재시도 없음. live_calls=0, export_created=false.
- 개발 측 보유 후보 및 기준 패치들의 manifest 실제 파일 해시 12/12 일치. 현재 PC 전체 소스 해시·Git·전체 로그 미확인. 실제 Windows 실행은 사용자 제출 증거이며 개발 측 직접 실행 아님. 이번 시험 재실행 없음. 신규 API 호출·운영 DB·인증정보·CompanyData 접근 없음.
- 기존 F01~F07 VERIFIED, WINFIX PASS, F08 OPEN 및 반출 FAIL 유지. DATA-02 후속 수집은 독립 판정 및 별도 실제 호출 승인 대기. pilot 재실행 금지, 후속 수집 잠금 유지. 동일 계정 및 현재 저장소 조건·다른 수집과의 경합 확인 필요. 실제 전체 응답 스키마 및 22종 성공/상품 전수 수집 미확인.
- 이번 패치는 문서 3개만 변경(본 문서, docs/qa/DATA02_FOLLOWUP_WINDOWS_SUMMARY.txt, DATA02_FOLLOWUP_AUDIT_REQUEST.md). 소스·시험·manifest·잠금 변경 없음. 사용자 PC 문서 반영 미확인. 다음: 최신 비민감 프로젝트 및 본 자료로 변경 범위 제한 독립검증.


## 2026-12-01 — DATA-02 후속 수집기 독립감사 조건부 합격 / 실제 수집 HOLD
- F09 MEDIUM P1, F10 MEDIUM P2, F11 LOW P3 신규 OPEN, 모두 개발 측 수용. F09 취소/반품 단건 혼동은 활성화 전 수정 필수. F10 적격 9+9 재사용 계약 강제 및 F11 반복 커서 부분 표시를 같은 제한 수정에 포함 제안. 신규 CRITICAL/HIGH 없음. 기존 QA01~03 종결, F01~F07 VERIFIED, WINFIX PASS 유지. F08/R03 ZIP/R01/D01 미해결 및 반출 FAIL 유지.
- 감사 원본 153 시험: 149 정상, 3 실패, 1 기지 진단 오류(B07). 개발 측 신규 독립 원본 11개 재실행 8 정상/3 실패(H02/H03/H07), 개발 시험 98/98 PASS(2.368초). 기존 기타 독립 시험/CORE 전체 재실행 없음. 감사 대상 전체 제출 ZIP 미보유; 기존 ZIP과 패치 재구성 후 manifest 및 감사 해시 12/12, CORE 모듈 17/17 일치. 과거 활성화 패치 시험 2개를 정확한 해시로 복원해 재현. PC 전체 소스/Git 미확인. 실제 API/DB/CompanyData/인증 접근 없음.
- 다음: F09~F11 제한 수정 및 자체 시험 → 제한 독립 재검증 및 현지 해시/환경/동일 계정/승인 pilot 집계 확인 → 별도 사용자 실행 승인 및 활성화 diff 확인. 채널별 60회 인증 포함, 구역 예산 유지. 기존 원본 보존, 양 수집 및 반출 잠금 유지. 구조 보고서 생성 금지.
- 상세 docs/qa/DATA02_FOLLOWUP_DEVELOPMENT_REVIEW.md, DATA02_FOLLOWUP_DEVELOPMENT_REPLAY.txt 및 DATA02_FOLLOWUP_AUDIT/ 감사 원본 16개. 이번 문서 패치에 소스·시험·manifest·잠금 변경 없음. PC 반영 미확인.


## 2026-12-01 — DATA-02 후속 수집기 R1 F09~F11 제한 수정 후보 / Windows 및 독립 재검증 대기
- 사용자 제한 수정 및 자체검증 승인. 실제 후속 호출 미승인. F09 명시적 cancelType 및 응답 receiptType 검증, 상충/미확인 ID 제외, RETURN만 단건, CANCEL/RETURN 철회 허용; F10 승인 pilot의 적격 9+9 및 조회·인증·route별 집계/504/중단 상태 검증 강제, 다른 run CLI 차단; F11 반복 커서 중복 차단 및 부분 표시, 다른 실제 중단 우선. 소스 SHA256 7c137ecf1ea3db1294398c0c79bb4bac2c757816a9dbee8d64d11ca9e4df0428. 기존 감사 기준 12/12 일치, CORE 17/17 불변. prepare_data02.py/허용 목록/예산/원본 및 저장 경계 변경 없음.
- Linux 105/105 PASS(기존98+신규7, 2.430초), 후속 감사 원본 11/11 개발 측 재실행(H02/H03/H07 포함). 기존 QA04 20/20, R1 9 정상/1 기지 B07 진단 오류, R2 10/10, WINFIX 4/4. 신규 네이버 합성 fixture 입력 오류 2건 정정 후 통과, 기존 취소/반품 정상 fixture 1개 정정(기대값 유지), 독립 원본 불변. CORE 전체 541 미재실행. Windows 신규 시험, 실제 pilot 엄격 집계, PC 반영/Git 상태 미확인. 실제 API/운영 DB/인증/CompanyData 접근 없음.
- LIVE_ENABLED=False, FOLLOWUP_ENABLED=False, EXPORT_ENABLED=False, local-review 잠금. 후속 수집 22종, 채널별 60회 인증 포함, 기존 구역 예산 유지. 실제 후속 수집 HOLD 및 반출 FAIL 유지. F08/R01/R03 ZIP/D01 별도. 이전 감사 판정은 그대로이며 신규 독립 재검증 미실시.
- 다음: Windows 105개/plan/inspect-pilot → 제한 독립 재검증 및 현지 해시/동일 계정·저장소·호출 경합 확인 → 별도 사용자 실제 호출 승인/활성화. 상세 docs/qa/DATA02_FOLLOWUP_R1_REMEDIATION_RESULT.md, DATA02_FOLLOWUP_R1_REVALIDATION_REQUEST.md, DATA02_FOLLOWUP_R1_LINUX.txt, DATA02_FOLLOWUP_R1.diff. 이전 manifest 별도 보존, 현재 13개.


## 2026-12-01 — DATA-02 후속 수집기 R1 Windows 검증 완료 / 제한 독립 재검증 대기
- 사용자 제출: 105/105 PASS(49.180초). FOLLOWUP_PLAN_ONLY, enabled=false, export_enabled=false, live_calls=0; 22종 및 채널별 60회, 쿠팡 9/16/35, 네이버 9/40/11 구역 예산 확인. PILOT_REUSE_VERIFIED: 쿠팡 적격9/조회10/HTTP_504 1건, 네이버 적격9/조회9/실패 없음; 총 18개 기존 원본 재사용 검사 성공. 인증 호출은 별도 집계. 원본값 외부 제공 없음.
- 개발 측 보유 R1 및 이전 패치에서 현재 manifest의 13개 파일에 해당하는 SHA256 일치 자료를 확인. PC 최신 전체 파일 해시와 Git 커밋, 이번 Windows 전체 시험 로그 및 Python 세부 버전은 미확인. 이번 문서 갱신 과정에서 시험을 다시 실행하지 않음. 실제 API/DB/인증/CompanyData 접근 없음.
- F09~F11 개발 측 수정 및 Linux/Windows 자체 시험 완료(Windows 사용자 제출 증거). 독립 재검증 대기. 기존 F01~F07/WINFIX 판정 유지, F08/R01/R03 ZIP/D01 미해결 및 반출 FAIL 유지. 실제 후속 수집 HOLD, 기존 pilot 재실행 금지, 구조 보고서 및 반출 잠금 유지.
- 다음: F09~F11 및 변경 영향 범위 제한 독립 재검증 → 잔여 조건(현지 소스 해시, 동일 계정, 저장소 조건 및 운영 호출 경합) 확인 → 별도 실제 실행 승인 및 활성화.
- 이번 패치는 본 문서와 docs/qa/DATA02_FOLLOWUP_R1_WINDOWS_SUMMARY.txt, DATA02_FOLLOWUP_R1_REVALIDATION_REQUEST.md만 변경. 소스·시험·manifest·실행 잠금 변경 없음. 사용자 PC 문서 반영 미확인.


## 2026-12-02 — DATA-02 후속 수집기 R1 독립 재검증 PASS / 실행 조건 확인 대기
- 독립 재검증 F09~F11 VERIFIED/PASS, 신규 회귀 없음. 실제 원본 후속 수집 CONDITIONAL_PASS; 반출 FAIL. 제출 대상 ZIP SHA256 d43d733fd2894f702bbde086a3049aad38741079deb7f3720fb945e7d2d5e335 (감사 보고서 기준, 개발 측 해당 전체 ZIP 미보유).
- 독립 시험 167개: 정상 165, 실패 1(F12), 오류 1(기존 B07 진단). Windows 105/105는 사용자 제출 증거. 개발 측 기존 ZIP 및 패치 재구성: manifest 13/13 및 감사 new_sha256 일치, CORE 17/17 감사 이전/현재 해시 일치. 신규 독립 원본 7개 비특권 Linux Python 3.13.5 실행: 6 정상, I07 실패(기대 72, 실제 71/72; 합성). 전체 105 및 기타 기존 시험은 이번 검토에서 재실행하지 않음. plan 직접 확인: 잠금 유지, 22종, 60회/채널, 구역별 예산 일치.
- F12 LOW OPEN/P3 비차단: claim_details() 255행에서 c_return 후보 생성 후 256행에서 c_withdraw cancelId 추출. 이미 철회된 번호가 c_return 대상에 남음. 추가 실패 및 표본 예산 감소 가능, 상태 변경 없음. 개발 측 수용 및 후속 처리 권장, 사용자 위험 수용 결정 대기(아직 DEFERRED 확정 아님). 실제 철회 중복/오류 다수 시 우선 수정. F08/R03 ZIP/R01/D01 별도, 보고서/반출 잠금 유지.
- 실행 게이트: 현지 감사 후보 13개 및 CORE import 경계 해시 확인, 동일 신뢰/비공유/비동기화 저장소, 승인 pilot 검사(사용자 제출 통과), 현재 쿠팡 vendor 일치(실행 시 코드 검사), 네이버 동일 계정 확인, 운영 프로그램과 API 호출 경합 방지, F12 위험 수용 결정 및 별도 단일 실행 승인. FOLLOWUP_ENABLED만 True로 바꾸는 별도 활성화 패치 diff/hash 확인 후 실행. LIVE_ENABLED=False, EXPORT_ENABLED=False, local-review 차단, 22종, 채널별 60회 인증 포함, 구역 예산 9/16/35 및 9/40/11 유지. 재실행/병렬/marker 임의 삭제 금지.
- 이번 패치에는 상태/검토 문서, 감사 원본 23개, 독립된 오프라인 해시 확인 도구와 시험 기록만 포함. 제품 및 기존 테스트/manifest/잠금 변경 없음. 도구 Linux 정상 및 변조 차단 2개 시험 통과, Windows 미실행. 실제 API/DB/CompanyData/인증 접근 없음. PC 반영 및 Git 미확인.
- 상세 docs/qa/DATA02_FOLLOWUP_R1_FINAL_REVIEW.md 및 DATA02_FOLLOWUP_R1_AUDIT/ 원본. 현지 해시 검증 명령: python -B -X utf8 docs\qa\followup_r1_hash_check.py.


## 2026-12-02 — DATA-02 후속 수집 전용 활성화 (사용자 승인 / PC 실행 대기)
- 사용자 PC `FOLLOWUP_R1_HASH_OK`: 감사 13/13, CORE 17/17, 경계 import 3/3, live_calls=0, export_created=false. 기존 Windows 105/105(49.180초) 및 PILOT_REUSE_VERIFIED(18개) 유지. 사용자 확인: 신뢰·비공유·비동기화 저장소, 최초와 동일 계정, 운영 API 경합 방지. F12 LOW 비차단 위험 수용·후속 수정 유보. 채널별 최대60회(인증 포함) 단일 읽기 전용 후속 수집 승인. 추가 실행·재시도·병렬 및 marker 삭제 금지.
- 감사 조건대로 scripts/data02_followup.py의 FOLLOWUP_ENABLED=False→True 한 줄만 변경. 기준 SHA256 7c137ecf1ea3db1294398c0c79bb4bac2c757816a9dbee8d64d11ca9e4df0428 → 활성화 f086985bd1ce7be8912b6bd7cd533da39938e3e26896d4a5ea3558834d0f98d6. 다른 감사 대상 12개, CORE 17개, 기존 시험 원본 불변. 22종·60/60 및 구역별 예산 9/16/35·9/40/11, 승인 pilot 재검증·현재 vendor 확인·일회 marker 유지. LIVE_ENABLED=False, EXPORT_ENABLED=False, local-review 차단. 기존 manifest는 감사 기준으로 보존, 활성화 manifest 별도 DATA_02_FOLLOWUP_ACTIVATION_SHA256.json.
- 개발 측 재구성 후보에서 감사 기준 해시 13/13·CORE 17/17 일치, 비특권 Linux Python 3.13.5 잠금 기준 시험 105/105(1.714초). 활성화 후 신규 오프라인 검사 정상, 한 줄 외 변조 차단 확인; 모의 dispatch 및 필수 플래그 누락·다른 pilot·기존 collect/replay/local-review 차단 확인. 기존 잠금 시험은 의도적으로 False를 전제하므로 활성화 상태에서 그대로 실행하는 것은 기준 시험과 다름. 감사 원본 시험·제품 CORE 전체 재실행 없음. 실제 PC 패치 적용/신규 검사/실행/Git 상태 미확인. 실제 API·DB·CompanyData·인증 접근 없음.
- 다음: 활성화 패치 적용 → `python -B -X utf8 docs\qa\followup_activation_check.py` (FOLLOWUP_ACTIVATION_OK 필수) → 승인된 후속 명령 단 1회. 실패 시 재실행하지 않고 비민감 상태/집계만 검토. F08/R01/R03 ZIP/D01 및 반출 FAIL 유지, 실제 자료의 원본·journal·index·구조 보고서·합성 ZIP 반출 금지. F12 후속 수정. 실제 22종 성공/전수 수집 미보장. 상세 docs/qa/DATA02_FOLLOWUP_ACTIVATION.md.


## 2026-12-02 — DATA-02 실제 후속 단일 수집 종료 / 네이버 권한 및 원본 활용 검토
- 사용자 제출 FOLLOWUP_ACTIVATION_OK: 후보 SHA256 f086985bd1ce7be8912b6bd7cd533da39938e3e26896d4a5ea3558834d0f98d6, 감사 13개 중 불변 12개, CORE 17개 및 경계 import 3개, single_switch_diff=true, approval_gates_mock_verified=true, pilot/local-review/export=false. 개발 측 보유 활성화 data02_followup.py 및 prepare_data02.py의 해시는 활성화 manifest와 일치. 사용자 PC 전체 Git 상태 및 실제 원본 직접 미확인.
- 후속 Run c034891ea3ea4404a7b8679444b07b90: FOLLOWUP_STARTED → FOLLOWUP_ENDED_REVIEW_REQUIRED, export_created=false. run_live는 새 index/journal 검증 후 요약 반환. 승인 단일 실행 소진; 재실행/marker 삭제/임의 추가 호출 금지. 스위치는 기존 활성화 상태 그대로이며 추가 승인 아님.
- 쿠팡 55회(인증0; 주문9/클레임11/상품35), 원본55개; RECEIVED49, EMPTY3, UNEXPECTED_ENVELOPE3(c_history), 채널 중단 없음, 상품 상세 유형별 LIMIT_REACHED. 네이버 6회(인증1; 주문3/상품2/정책1), 원본2개(n_order_ids,n_details), n_products/n_origin/n_carriers FAILED 및 AUTH_OR_PERMISSION_ERROR 각1; CONSECUTIVE_FAILURES. 나머지 5종 CHANNEL_STOPPED. 401 즉시 중단 및 연속 오류3회 규칙의 소스상 403으로 추론되나 개별 원본 오류코드 미제출, 상세 오류 본문 미보존.
- 누적 81회(인증2 포함), 원본75개(쿠팡64, 네이버11); 기존 최소 응답 검증 정상/빈 응답72개, 구조 불일치3개. 정상/빈 응답 확보 API 유형 17/26(쿠팡13/14, 네이버4/12), 원본 응답 자체 확보18/26. 26종 전체/전수 수집 완료 아님. 집계는 사용자 출력 기준이며 주문/상품 개수 아님.
- c_history 공식 명세는 data 배열을 명시하나 실제 응답의 구조 불일치 원인 미확인. 원본3개 보존, 재호출 또는 검증 완화 없이 로컬 확인 필요. 네이버 공식 제약 사항(https://apicenter.commerce.naver.com/docs/restriction)은 API 그룹 권한 요구. 주문 성공 및 상품·택배사 권한 오류를 근거로 현 애플리케이션의 API 그룹 권한 조회를 우선 권장. 실제 권한 설정/오류의 세부 원인 미확인. 현재는 설정 확인만 요청하며 임의 변경·새 키 발급·추가 호출 미승인.
- 다음: 현 네이버 애플리케이션의 주문/상품 및 해당 택배사 API 그룹 포함 여부 확인 → 보유 원본의 최소 구조 분석 및 반출 경계(F08/R01/R03 ZIP/D01) 해결 범위 결정 → 필요한 네이버 조회만 별도 승인 후 제한 수집. 쿠팡 일괄 재수집 불필요. 기존 F12 LOW 유보. 원본/인증정보/index/journal/보고서 업로드 금지. CORE 종결 및 기존 감사 판정 유지.
- 이번 작업은 상태 문서만 갱신. 제품/시험/manifest/잠금 변경 및 시험 재실행 없음. 실제 API/DB/CompanyData/인증 접근 없음. 사용자 PC 문서 반영 미확인.


## 2026-12-02 — 네이버 API 그룹 권한 변경 보고 / 미확보 조회만 복구 검토
- 사용자 보고: 네이버 애플리케이션에서 기존 상품 관련 API를 사용하지 않도록 설정했던 상태였으며, 이번에 문의, 상품/N배송, 판매자정보, 정산 관련 권한을 추가했다. 실제 설정/권한 적용 여부 및 개별 HTTP 상태는 독립 확인하지 않음. 기존 상품·택배사 조회 권한 오류와 일치하는 유력한 원인이나 실제 성공 여부는 미검증. 인증키 재발급이나 권한 추가 변경 요청 없음.
- 기존 원본 75개(쿠팡64, 네이버11) 보존. 쿠팡 추가 호출 및 네이버 주문 4종 재조회 불필요. 네이버 미확보 8종만 대상으로 기존 수집기 Client/검증/저장/중단 규칙 재사용 제안: n_products, n_origin, n_channel, n_group, n_bundle, n_guides, n_standard, n_carriers. 권한 변경 이후 n_products/n_origin/n_carriers의 기존 실패 요청에 한하여 별도 승인된 실행에서 재시도 가능하도록 설계 검토; 자동 재시도 없음. 선행 식별번호가 없으면 상세조회 생략 및 사유 기록. 새 토큰으로 조회, 추가 권한을 이유로 문의·N배송·정산 등 수집 범위를 확대하지 않음.
- 현행 scripts/data02_followup.py는 기존 양 채널 후속 단일 실행용이며 기존 pilot marker를 배타적으로 생성하므로 그대로 재실행하거나 marker 삭제하지 않음. 새 복구 실행 범위의 최소 변경 및 자체/위험비례 제한 검증 필요. 제안 상한: 네이버만 인증1+상품40+정책11=52회(총 상한이며 실제 필요량만 호출), 쿠팡0회. 초기 상품 목록 등에서 권한 오류 재발 시 추가 호출 확대 금지. 수집 범위/상한 및 실제 호출은 별도 승인 필요. 기존 후속 실행 승인은 소진.
- 이번 문서 갱신만 수행. 소스/잠금/시험/manifest 변경 및 시험 실행 없음. 실제 API/DB/CompanyData/인증 접근 없음. PC 반영/Git/설정 실효성 미확인. F08/F12/R01/R03 ZIP/D01 및 외부 반출 FAIL 유지. 쿠팡 c_history 원본3개는 로컬 보존 후 구조 확인, 재호출 금지.


## 2026-12-02 — 네이버 전용 복구 옵션 구현 후보 / 실제 실행 잠금
- 사용자 승인: 기존 후속 수집기 재사용, 미확보 네이버 8종, 인증1/상품40/정책11 총52회, 쿠팡0회; 실제 실행 별도 승인. 기존 상품/정책 sweep을 `naver_products_and_policy()`로 추출해 `NaverRecovery`에서 재사용. 별도 수집 스크립트 없음. 새 `--naver-recovery <FOLLOWUP_RUN>`, `--recovery-plan`, `--inspect-recovery <FOLLOWUP_RUN>` 모드 추가. 기존 두 수집 모드 재잠금, 새 RECOVERY_ENABLED=False, 보고서/반출 잠금 유지. 최초·후속 원본 75개 검증/기존 네이버 정상 11개 재사용, 새 Run 및 별도 배타적 marker. 기존 실패 3건 HTTP_403 확인 시에만 복구 계약 통과; 401/403/429 재발 즉시 중단. 실제 개별 오류코드 및 원본 미확인; Windows inspect 필요. 모든 상품 전수 및 8종 성공 미보장.
- 후보 SHA256 0e946d161f27ad194807047ff1bfccc2ce0d15993536622424da5c2e720b4546; 기존 활성화 기준 13/13 대조, 변경 외 12/12 불변, CORE17/17 일치. Linux Python3.13.5 비특권 113/113 PASS(기존105+신규8, 3.621초), 기존 시험 원본 변경 없음. 신규 합성 fixture c_history 연속 실패 순서 오류 수정 후 전체 재실행 통과. 기존 독립시험/CORE 전체 미재실행. 실제 API·DB·CompanyData·인증 접근 없음. PC 반영, Windows 시험/실제 원본 inspect, Git 미확인.
- 다음: Windows 113개 회귀/--recovery-plan/--inspect-recovery c034891ea3ea4404a7b8679444b07b90 --confirm-private-storage → 변경 범위 제한 독립검증 → 별도 실행 승인/활성화. 기존 감사 manifest 보존, 신규 DATA_02_NAVER_RECOVERY_SHA256.json. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. 원본/인증/index/journal 업로드 금지.


## 2026-12-02 — 네이버 복구 옵션 Windows 자체 검증 완료 / 제한 독립검증 대기
- 사용자 제출 Windows 113/113 PASS(73.560초); NAVER_RECOVERY_PLAN_ONLY: enabled=false, 인증1/상품40/정책11=52회, 쿠팡0회, 8종, live_calls=0, export_enabled=false. NAVER_RECOVERY_PRIOR_VERIFIED: 기존 응답 파일75개 및 네이버 적격11개 검증 통과. 현 후보 recovery_prior의 기존 권한 실패 HTTP_403 강제 조건을 통과한 것으로 판단(사용자 제출 출력 및 소스 기준, 개별 원본 미열람).
- 기존 Linux 113/113 증거 유지. 이번 문서 작업에서 naver_recovery.zip 무결성 및 동봉된 manifest 대상 2개(수집기/신규 시험) SHA256 일치 확인. 나머지 manifest 및 CORE 전체는 이번 작업에서 재대조하지 않음. 사용자 PC 전체 해시/Git/상세 시험 로그 미확인, 실제 권한 변경 이후 접근 가능 여부 미검증. 추가 시험/API/DB/CompanyData/인증 접근 없음.
- 다음: 네이버 복구 옵션 변경 범위 제한 독립검증 → 현지 후보 해시 및 잔여 조건 확인 → 별도 사용자 실제 실행 승인 및 활성화. 기존 수집 및 복구 잠금, 보고서/반출 잠금 유지. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. 원본/인증/index/journal 업로드 금지.
- 이번 패치는 상태 문서와 Windows 요약 및 감사 요청서만 포함. 제품/시험/manifest 변경 없음. PC 문서 적용 미확인.


## 2026-12-02 — 네이버 복구 옵션 독립검증 PASS / 실제 실행 조건 확인 대기
- 독립 기술검증 PASS, 실제 수집 CONDITIONAL_PASS, 신규 결함 없음, 반출 FAIL 유지. F08/F12/R01/R03 ZIP/D01 유지. 추가 필수 수정/전체 재감사 불필요.
- 감사 기준 14개 및 CORE17개 해시 일치. 신규 J 11/11 개발 측 재실행, I 6/7(F12 기존 실패 재현). 기존 개발113개 등 다른 시험 미재실행. 감사 대상 전체 ZIP 및 PC Git 미확인.
- 현지 해시 14/17/3 확인 → 동일 저장소·계정·권한·경합 방지 및 기존 inspect 결과 유지 확인 → 별도 사용자 단일 실행 승인 → RECOVERY_ENABLED 한 줄 활성화 및 diff/hash 확인. 실제 API 호출/원본/인증 접근 없음. 기존 모든 잠금 유지.
- 이번 문서/감사 원본/오프라인 해시 도구 패치. 제품·기존 시험·manifest 변경 없음. 사용자 PC 반영 및 Windows 신규 도구 실행 미확인. 상세 docs/qa/DATA02_NAVER_RECOVERY_FINAL_REVIEW.md.


## 2026-12-02 — 네이버 복구 수집 전용 활성화 / 사용자 승인 완료, PC 실행 대기
- 사용자 확인: NAVER_RECOVERY_HASH_OK, 신뢰·비공유·비동기화 저장소 유지, 동일 네이버 판매자 계정 및 추가 API 권한, 운영 API 호출 경합 방지, 기존 75개 응답 재사용 검증 조건. 네이버 52회(인증1/상품40/정책11), 쿠팡0회 단일 읽기 전용 복구 승인. 기존 승인 Run c034891ea3ea4404a7b8679444b07b90 한정. 추가 호출/자동 재시도/병렬 실행/marker 삭제 금지.
- 감사 조건에 따라 scripts/data02_followup.py의 RECOVERY_ENABLED=False→True 한 줄만 변경. 기존 기준 SHA256 0e946d161f27ad194807047ff1bfccc2ce0d15993536622424da5c2e720b4546 → 활성화 1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc. 감사 기준 14/14 및 CORE17/17 대조 일치, 변경 외 감사 파일13/13 불변; 기존 테스트 변경 없음. 감사 기준 manifest는 보존하고 활성화 manifest 별도 DATA_02_NAVER_RECOVERY_ACTIVATION_SHA256.json.
- Linux Python3.13.5 비특권 잠금 기준 시험 113/113 PASS(2.208초). 활성화 후 오프라인 검사 PASS: 한 줄 diff/hash, 실제 import 위치, CORE17/경계3, 네이버8종 및52회 제한, 필수 승인 플래그 누락 및 미승인 Run 거부, 기존 pilot/followup/local-review/export 차단, 승인된 복구 dispatch 모의 확인. 추가 소스 변조 차단 및 복원 후 재검사 PASS. 실제 API, 운영 DB, 인증정보, CompanyData 접근 없음. 기존 독립시험 및 CORE 전체는 이번 활성화에서 재실행하지 않음. 활성화 후 기존 잠금 전제 113개 시험은 반복 실행 대상 아님.
- 실제 수집 조건부 합격에 따른 제한 활성화이며 신규 독립 판정 아님. 사용자 PC 패치 반영/신규 검사/실제 실행/Git 상태 미확인. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. 권한 변경 실효성, 실제 8종 수집 및 상품 전수 미보장.
- 다음: 활성화 패치 적용 → `python -B -X utf8 docs\qa\naver_recovery_activation_check.py` (NAVER_RECOVERY_ACTIVATION_OK 필수) → 승인된 `--naver-recovery c034891ea3ea4404a7b8679444b07b90 --qa04-reviewed --allow-live-read --confirm-private-storage --confirm-same-account` 단 1회. 401/403/429 재발 시 중단. 실패/중단 시 임의 재실행 금지. 비민감 터미널 상태/집계만 전달. 원본·인증·index·journal·구조보고서·ZIP 반출 금지.


## 2026-12-02 — 네이버 복구 실제 실행 종료 / 전체 원본 확보 현황
- 사용자 제출: NAVER_RECOVERY_STARTED 및 NAVER_RECOVERY_ENDED_REVIEW_REQUIRED, Run a9eb933f4dfa499bb8f378782b1125e4. 기존 승인 단일 실행 소진; 추가 호출·재실행·marker 삭제 금지. 활성화 검사 NAVER_RECOVERY_ACTIVATION_OK 출력은 이번 제출에 없으므로 별도 실증 미확인(실제 실행 결과와 구분). PC Git/활성화 실제 파일 해시 미확인. 개발 측 보유 활성화 ZIP CRC 정상 및 data02_followup.py SHA256 1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc 일치.
- 네이버 복구 52회(인증1, 상품40, 정책11), 쿠팡0회, 저장51개. RECEIVED 46개, UNEXPECTED_ENVELOPE 5개(n_standard), 권한 오류 보고 없음. BUDGET_EXHAUSTED는 내부 상한 소진. n_bundle CHANNEL_STOPPED, 미호출. n_products 1, n_origin 16, n_channel 15, n_group 8, n_guides 5, n_carriers 1 정상. 권한 추가 이후 해당 조회의 성공 확인(사용자 출력 기준); 미호출/구조 불일치 API의 내용 및 전수 수집 여부 미확인. LIMIT_REACHED는 별도 상태 표시이며 호출/응답 수에 더하지 않는다.
- 누적: 최초20+후속61+복구52=133회(인증2 포함), 원본18+57+51=126개(쿠팡64, 네이버62), 정상/빈118개, 구조 불일치8개(c_history3, n_standard5). 정상/빈 응답 확보23/26종(쿠팡13/14, 네이버10/12), 원본 확보25/26종. 미확보 n_bundle 1종. 주문/상품 전수 또는 독립적인 원본 126개 전체 검증 완료를 뜻하지 않음. 앞선 실패(쿠팡 HTTP504 1, 네이버 HTTP403 3) 기록 보존.
- 실제 수집기는 naver_products_and_policy()에서 nproduct_details()와 npolicy()를 반복, npolicy()는 nproducts()의 deliveryBundleGroupId로 n_bundle 대상 선택. summary()는 무응답 route에 채널 중단 사유를 우선 표시하므로 CHANNEL_STOPPED만으로 선행 식별번호 부재인지 예산 차단인지 구분 불가. 원본/로컬 기록 확인 필요. n_bundle_list는 부수 효과 위험으로 계속 금지.
- 다음 권고: 추가 API 호출보다 기존 원본 126개를 재사용하는 로컬 구조·최소 합성 자료 확보 우선. F08(보고서 저장 경계), R01(재식별), R03 ZIP(발행 경합), D01(스키마 확인) 처리 범위 검토 후 별도 검증/승인. c_history3/n_standard5의 원본 구조 확인, n_bundle의 필요성 및 식별번호 확인 후 정말 필요한 경우에만 별도 제한 수집 승인. F12 LOW 유보 유지. 기존 수집 모드 실행 스위치 재잠금은 후속 코드 변경으로 관리; 이번에는 제품 소스 미변경(RECOVERY_ENABLED=True인 활성화 파일과 소진 marker 상태 구분). 반출 FAIL 및 보고서/반출 잠금 유지.
- 이번 변경: 상태 문서 및 사용자 출력 기반 집계 JSON만. 추가 테스트·실제 API·운영 DB·CompanyData·인증 접근 없음. 실제 원본 126개 직접 검사 미실시. 사용자 PC 반영 미확인. 원본·인증·index/journal·미승인 구조보고서 및 합성 ZIP 업로드 금지.

## 2026-12-02 — DATA-02 로컬 값 없는 구조 진단 후보
- 기존 실제 원본 126개를 다시 호출하지 않고 검사하는 `scripts/data02_structure_probe.py`와 합성 단위시험 5개 추가. 기존 `recovery_prior()` 및 `load_collection()` 재사용, 승인된 5개 채널별 폴더/3개 Run 고정. c_history3/n_standard5의 자료형만 출력, n_bundle 선행 식별번호의 후보 경로 존재 여부 Boolean 확인. 실제 값/동적 키/파일명/오류 상세/원본 해시 비출력. 파일 생성 및 API/DB/인증 접근 없음. 기존 F08 보고서 생성·합성 ZIP 기능은 잠금 유지. 전체 합성 반출 검증 완료 아님.
- 개발 측 재구성 활성화 manifest14/14 및 CORE17/17 일치. Linux Python3.13.5 비특권 잠금 기준 기존113+신규5=118/118 PASS(3.715초), 활성화 소스 기준 신규5/5 PASS. 잠금 기준 시험은 별도 복사본에서 기존 감사 후보를 복원하여 실행. 기존 수집기·시험 변경 없음. 실제 PC 반영/Windows/원본126개 검증 미실시. 사용자 제출 집계 유지. Git 상태 미확인.
- 실행: `python -B -X utf8 scripts\data02_structure_probe.py --confirm-private-storage`. 실제 저장소 신뢰 조건 유지 시 실행. 원본·보고서·합성 ZIP 업로드 금지. 고정 자료형/집계 출력만 확인. 기존 RECOVERY_ENABLED=True는 소진된 실행의 활성화 파일 상태이며 재실행 권한이 아님. 기존 marker 삭제 금지, 추가 호출 미승인. F08/F12/R01/R03 ZIP/D01 미해결 유지. 상세 docs/logic/domain/DATA_02_STRUCTURE_PROBE.md.


## 2026-12-02 — DATA-02C 사용자 PC 제한 구조 진단 완료
- 사용자 제출 DATA02_STRUCTURE_PROBE_OK: 원본 126개 및 수집 기록 무결성 검증 통과, 기존 검증기 기준 정상/빈 118개, UNEXPECTED_ENVELOPE 8개. live_calls=0, export_created=false, report_written=false. 개발 측이 실제 원본을 직접 열거나 독립 검증한 결과는 아님. PC 전체 Git 상태 및 전체 시험 로그 미확인.
- c_history 3개 모두 동일 관측: 최상위 object, code integer, message string, data object, data.shipmentBoxId integer, data.details array 및 요소 object. 기존 기대 배열과 상이. code 실제 값 및 details 요소의 세부 필드/값은 이번 출력으로 미확인. 공식 쿠팡 설명표 및 JSON 예시도 구조가 상이함(https://developers.coupang.com/ko/api/shipments/searching-delivery-status-change-history). 향후 Adapter 계약 검증에 반영. 기존 응답 분류/기록은 변경하지 않음.
- n_standard 5개 모두 최상위 object, 지정한 data/optionSetRequired/optionSets/standardOptions/options/errorCode/message 경로 absent. 빈 객체인지, 다른 키인지, 업무상 정상인지 아직 판단 불가. 네이버 명세 https://apicenter.commerce.naver.com/docs/commerce-api/current/get-standard-option-by-category-product 참고. 현재 물류 상품 식별·옵션 분석에서 상품 상세/주문 응답을 우선하고 표준형 옵션 전용 조회의 필수 여부는 후속 판단. 정상으로 재분류하지 않음.
- 묶음배송 그룹: n_products/n_origin/n_channel/n_group의 지정된 후보 경로 모두 양의 식별번호 관측 false. 전체 원본에 그룹 ID가 없다는 의미가 아님. 실제 업무 사용 여부 및 조회 필요성 미확정. n_bundle 미확보 유지, 부수효과 가능 n_bundle_list 금지 유지.
- 다음: 실제 물류 데이터 분석에 필요한 공개 스키마 경로와 자료형, 상품/주문 식별 관계 및 안전한 합성 예시 범위를 한 번에 정의하여 최소 자료 확보. n_standard의 빈 객체 여부 등 남은 구조 진단은 필요 시 그 범위에 포함. 기존 F08/R01/R03 ZIP/D01 및 반출 FAIL 유지, F12 유보 유지. 기존 반출 기능 무단 활성화 금지; 공유 기능은 별도 자체검증 및 제한 독립검증 후 승인. 추가 API 호출은 현재 불필요·미승인. 소진된 활성화 Run/marker 보존.
- 이번 작업은 문서만 변경. 기존 구조 진단 ZIP 및 소스 열람, 공식 문서 대조. 코드/시험/manifest 변경, 추가 테스트 실행, 실제 API·DB·CompanyData·인증 접근 없음. 사용자 PC 문서 적용 미확인. 원본·인증·index/journal 업로드 금지.


## 2026-12-02 — DATA-02C 업무 구조 진단 후보 / 실제 분석 및 제한 공유 검증 대기
- 기존 3 Run·5 폴더·126개 원본 재검증, 26 route 공개 후보 경로 643개 자료형 집계 및 로컬 식별 관계 후보 6개 비교를 수행하는 별도 읽기 전용 진단 추가. 실제 값/동적 키/건별 관계/원본 해시/파일 보고서/ZIP 출력 없음. 미확보 n_bundle 포함하여 범위를 표시. 기존 source/marker/잠금 불변. 실제 데이터 기반 합성 JSON 및 ProductsDB/Excel 값 비교 미실시.
- 공식 네이버 2.90.1 표준형 옵션의 optionSetRequired는 standardOptionCategoryGroups[] 하위로 확인. 기존 최상위 검사 부정확. 실제 저장 5개는 새 후보 경로 확인 필요; 기존 분류/원본은 변경하지 않음.
- Linux 비특권 Python 3.13.5 잠금 기준 126/126 PASS(4.621초, 기존118+신규8), 활성화 기준 신규8/8 PASS(0.604초). 활성화 기준 manifest14/14 일치, 기존 3개 경계 import 해시 검사 성공. 기존 CORE 제품 코드 변경 없음, CORE 전체 시험 미재실행. Windows 신규 시험·원본 실제 분석·Git 상태 미확인. 실제 API/DB/인증/CompanyData 접근 없음.
- 기존 F08/R01/R03 ZIP/D01 및 반출 FAIL 유지. 파일 보고서 경로를 사용하지 않아 F08 위험에 노출되지 않으나 결함 수정으로 간주하지 않는다. F12 유보. 신규 결과도 제한 독립 검증 및 사용자 검토 전 상세 공유 금지. `docs/logic/domain/DATA_02C_BUSINESS_PROBE.md`, `docs/qa/DATA02C_BUSINESS_PROBE_AUDIT_REQUEST.md` 참조. 다음: Windows 신규8개 확인 및 제한 독립검증 → 로컬 분석 결과 검토 및 승인된 범위 공유 → 합성 예시·상품 매핑 후보 검토. 사용자 PC 반영 미확인.


## 2026-12-02 — DATA-02C 업무 구조 진단 Windows 자체검증 완료 / 제한 독립검증 대기
- 사용자 제출 신규 Windows 시험 8/8 PASS(27.542초), DATA02_BUSINESS_PLAN_ONLY: 26 route, 643 후보 경로, 6 관계 후보, live_calls=0, export_created=false, report_written=false. 기존 Linux 잠금 기준 126/126 및 활성화 기준 신규8/8 증거 유지. Windows 전체 회귀 재실행 아님. 상세 시험 로그/PC 소스 해시/Git 상태 미확인.
- 개발 측 보유 후보 및 이전 ZIP에서 DATA_02C_BUSINESS_PROBE_SHA256.json의 소스·시험 5/5 해시 일치 확인. CORE 전체 및 추가 시험 이번에 미재실행. 문서만 갱신, 소스/잠금/manifest 변경 없음. 실제 원본/운영 DB/인증/API 접근 없음.
- 다음: 업무 구조 진단 및 고정 출력 공유 적합성에 한정한 독립검증 → 판정 및 사용자 검토 후 실제 로컬 분석/승인된 출력 공유. 실제 값 기반 합성 ZIP 승인과 구분. F08/F12/R01/R03 ZIP/D01 및 기존 반출 FAIL 유지. 추가 수집 미승인, 기존 소진 marker 유지. 원본/인증/인덱스/저널/미승인 상세 출력 업로드 금지. 상세 docs/qa/DATA02C_BUSINESS_PROBE_AUDIT_REQUEST.md 및 DATA02C_BUSINESS_PROBE_WINDOWS_SUMMARY.txt 참조. PC 문서 반영 미확인.


## 2026-12-02 — DATA-02C 독립감사 개발 검토 / 조건부 탐색 분석 허용
- 독립감사: CONDITIONAL_PASS, 신규 F13 MEDIUM OPEN. 검증된 index와 재조회 index의 일관성 결함. Q10에서 검증 직후 동일 route 이벤트 중복 대입 시 125개 고유 파일을 126개로 보고. 실제 Windows 경합 및 운영 데이터 손상은 관측되지 않음. 실제 값/동적 키 출력 차단은 합성 시험 범위 PASS. 로컬 분석 및 제한 stdout 공유만 조건부 허용, 실제 유래 합성 JSON/ZIP 반출 FAIL 유지.
- 개발 측: 감사 source_sha256 목록과 보유 ZIP에서 Python 파일 85개(신규 manifest 5개 및 CORE 모듈 17개 포함) 일치하는 버전을 재구성. Linux Python 3.13.5 비특권 환경에서 독립 원본 10개 재실행 9 PASS/1 FAIL(Q10 F13). 활성화 상태 개발 시험 125/126, 기존 잠금 전제 시험 1 실패; 메모리에서 RECOVERY_ENABLED=False 적용 시 126/126 PASS. 실제 파일의 스위치는 변경하지 않았음. 기존 Windows 신규 8/8은 사용자 제출 기록. 전체 CORE 시험 미재실행.
- 개발 판단: F13 수용. 현재는 모든 쓰기 작업을 중지한 신뢰·비공유·비동기화 저장소에서 탐색적으로 분석하는 것을 권고. 원본, index, journal, marker 동시 변경 금지. 불변성 조건 확보 불가 시 분석 보류하고 수정 및 제한 재검증 선행. 최종 업무 매핑/DB 설계 확정 전에 F13 해결 권고. 수정 방향은 검증된 index/rows 및 진단 원본을 동일 스냅샷에 결합, Q10 및 정상/변조/유일성 회귀. 이번에는 제품 소스 수정 없음.
- 사용자 PC 검증: `python -B -X utf8 docs\qa\data02c_hash_check.py` → DATA02C_HASH_OK, audited_files=5, core_boundary_imports=3. 해시 도구는 Linux에서 정상/변조 차단/복원 확인. Windows 미실행. 사용자 승인 및 저장소 조건 충족 시 `python -B -X utf8 scripts\data02_business_probe.py --confirm-private-storage` 실행 가능. 결과는 로컬에서 먼저 확인. 고정 상태·집계·공개 경로·자료형·후보 관계 범주만 포함한 단일 JSON인지 검토하고 사업정보 공개 범위를 승인한 경우만 공유. BLOCKED 시 고정 stage만 전달. 실제 값/동적 키/경로/원본/인증/index/journal/로그/기존 보고서/ZIP 공유 금지.
- F08/F12/R01/R03 ZIP/D01 유지, RECOVERY_ENABLED=True는 소진된 단일 수집 승인과 별개; 재실행 및 marker 삭제 금지. 추가 API/DB/반출 미승인. 이번 패치는 문서·감사 원본·오프라인 해시 검사 도구만. 사용자 PC 해시/Git/실제 분석 미확인, 감사 전체 ZIP 자체 미확보. 개발 측 실제 API/CompanyData/운영 DB/인증 접근 없음. 상세 docs/qa/DATA02C_BUSINESS_DEVELOPMENT_REVIEW.md.


## 2026-12-02 — DATA-02C 실제 업무 구조 탐색 분석 결과 접수
- 사용자 stdout DATA02_BUSINESS_PROBE_OK: 126개 검증, 정상·빈 118, 구조 불일치 8, 25/26 route 관측, 309/643 후보 경로 관측. 쿠팡 관계 2종 SOME_MATCH, 네이버 4종 ALL_OBSERVED_SOURCE_MATCH. 이는 고유 유효값 집합 비교이며 주문별·옵션별 정확성/유일성/ProductsDB 매핑 미검증.
- n_standard nonempty object 및 useStandardOption boolean 관측; 값·업무 의미 미확인. n_bundle 미관측. c_history 실제 data 객체 및 details 배열 확인. 기존 응답 분류 불변.
- 실제 API 0, report_written=false, export_created=false(사용자 출력). 제한 stdout 공유 접수. 독립 해시 도구 실행 출력 미제출, F13 불변 조건은 독립 실증하지 않음. 원본 직접 확인 없음.
- 상세 `docs/logic/domain/DATA_02C_BUSINESS_OBSERVATIONS.md`. 다음: F13 제한 수정/검증 후 최종 매핑 검증, ProductsDB·상품 Excel·API 비교 및 요구사항 협의. 추가 API 미승인, F08/F12/F13/R01/R03 ZIP/D01 및 합성 반출 FAIL 유지. 문서만 변경; 소스/시험/잠금/DB/API 변경 및 시험 실행 없음. PC 반영/Git 미확인.


## 2026-12-02 — DATA-02C F13 제한 수정 후보
- 감사 소스 85/85 일치 재구성. 검증된 index 및 eligible rows 재사용, 진단 파일 동일 digest/분류, 승인 Run 계약·유일성·전후 index digest 검증. 변경: prepare_data02.py, data02_structure_probe.py, data02_business_probe.py, 신규 test_data02_business_r1.py. 기존 3개 unpack 및 호출 정책 유지. CORE17/17 불변, 기존 82개 감사 Python 파일 불변. 출력 경로/관계 후보 수 불변.
- Linux 비특권 Python3.13.5 잠금 모의 133/133, 활성화 상태 신규+기존 business15/15, 활성화 전체132/133(기존 잠금 전제 시험 1건 실패), 독립 원본 10/10 재실행(Q10 포함). 독립 재검증/Windows/실제 원본 재분석/PC Git 상태 미확인. 기존 독립 판정을 자동 변경하지 않는다. 전체 CORE 시험 미재실행.
- 다음: 후보 해시 및 Windows business15개/structure5개 검증 → F13 제한 독립 재검증 → 승인된 범위의 실제 로컬 상품 매핑 검증. `DATA_02C_PRODUCT_MAPPING_VERIFICATION_PLAN.md`는 계획, DB/Excel 실제 값 비교 및 새 도구 구현 미실시. 실제 DB read 별도 승인. 원본 변경 중지·신뢰 저장소 조건 유지. 추가 API/DB 쓰기/반출 금지. F08/F12/R01/R03 ZIP/D01 유지. RECOVERY_ENABLED=True는 기존 소진 승인 상태, 재실행 금지. 기존 감사 hash 도구 역사적 기준 유지. 상세 docs/qa/DATA02C_F13_R1_RESULT.md 및 후보 manifest.


## 2026-12-02 — DATA-02C F13 Windows 대상 시험 완료 / 후보 해시 및 제한 재검증 대기
- 사용자 제출 Windows 결과: business 대상 15/15 PASS (155.028초), structure 대상 5/5 PASS (64.166초). 합계 20/20, 대상 시험만 실행한 결과이며 Windows 전체 133개 시험 또는 독립 재검증 통과를 의미하지 않는다. business 개별 시험 로그 및 PC Git 상태 미확인.
- 개발 측 보유 F13 후보 ZIP과 기존 business 및 recovery 활성화 ZIP의 manifest 대상 6/6 SHA256 일치 확인. 사용자 PC data02c_r1_hash_check.py 출력 미제출. PC 해시 확인 후 F13 제한 독립 재검증 진행.
- 기존 Linux 잠금 모의 133/133, 활성화 business15/15 및 독립 원본 재실행 10/10 기록 유지. 이번 작업은 문서 갱신만 수행, 추가 코드 변경 또는 시험 실행 없음. 실제 API/DB/원본/인증 접근 없음.
- F13 독립 판정 미완료. 실제 ProductsDB/Excel 매핑 검증은 미실시이며 별도 읽기 범위 승인 필요. F08/F12/R01/R03 ZIP/D01 및 기존 반출 FAIL 유지. 추가 API 미승인, 기존 marker/원본 보존, 원본 쓰기 중지 조건 유지.


## 2026-12-02 — DATA-02C F13 R1 독립 재검증 PASS / 상품 매핑 검증 준비
- F13 VERIFIED, 신규 결함/회귀 미발견. 실제 로컬 분석 CONDITIONAL_PASS. 독립 감사 잠금 모의133/133, 활성화132/133(기존 잠금 전제 실패), Q10/10, 신규 R6/6(5 수락 및 1 한계 진단). Windows 사용자 제출20/20만 인정, 독립 Windows 직접 실행 없음.
- 개발 측 감사 ZIP CRC 정상, 감사 해시 일치 Python86/86 재구성(후보6/6 및 CORE17개 포함). 비특권 Linux Python3.13.5 원본 Q+R 시험16/16 정상(4.008초), R06 한계 진단. 전체 개발/CORE 시험 이번에 재실행 없음. 감사 전체 프로젝트 ZIP/PC Git 미확인.
- 기존 원본/index/journal/marker 전체 쓰기 중지, 신뢰 저장소 및 사용자 승인 조건 유지. 사용자 PC `data02c_r1_hash_check.py`의 DATA02C_R1_HASH_OK 미제출. 확인 후 수정된 business probe 재실행 권고, 사용자 검토한 고정 출력만 공유.
- 상품 매핑 검증의 설계·합성 시험 준비 가능. 실제 ProductsDB/Excel/API 결합은 별도 읽기 승인 및 신규 도구 경계/출력 안전성 확인 후. 직접 매핑/옵션/그룹/중복/활성/Excel 버전/포장 관계 확인 전 DB·Repository 확정 금지. 기존 상품 매핑 계획 유지.
- F08/F12/R01/R03 ZIP/D01 및 합성 반출 FAIL 유지. 추가 API/DB 쓰기/마이그레이션 미승인. RECOVERY_ENABLED=True는 소진된 승인, marker 삭제 및 재실행 금지. 이번 문서·감사 자료 갱신 외 제품 소스/시험/잠금 변경 없음. 실제 운영 API/DB/인증/CompanyData 접근 없음. PC 반영 미확인. 상세 docs/qa/DATA02C_F13_R1_DEVELOPMENT_REVIEW.md.

## 2026-12-02 — DATA-02C F13 수정본 PC 해시 및 실제 분석 재확인
- 사용자 제출 DATA02C_R1_HASH_OK: candidate_files=6, core_boundary_imports=3, live_calls=0, export_created=false. 이전 Windows 업무 분석15/15 및 구조 진단5/5 기록과 F13 독립 재검증 PASS 유지. Git 및 전체 PC 소스 미확인.
- 수정본 실제 DATA02_BUSINESS_PROBE_OK 출력 접수. 이전 제출 JSON과 파싱 후 전체 객체 동등 비교 결과 일치. 원본126개 검증, 정상·빈118, 구조 불일치8, 관측25/26 route, 관측309/643 후보 경로. 쿠팡 2종 SOME_MATCH, 네이버 4종 ALL_OBSERVED_SOURCE_MATCH 유지. 실제 식별값/상품별 관계/ProductsDB 매핑의 정확성·유일성·완전성 증명 아님. live_calls=0, export_created=false, report_written=false(사용자 출력).
- 다음: 기존 DATA_02C_PRODUCT_MAPPING_VERIFICATION_PLAN.md에 따라 로컬 비교 도구 설계·합성 시험 준비. 실제 ProductsDB/Excel 읽기 별도 승인 및 안전성 검증 선행. 정확 코드 비교, 상품·옵션 문맥 연결, 활성/비활성 및 중복/누락, Excel 버전 차이·표본 부족 구분. DB 스키마 및 Repository 계약 미확정.
- 문서만 변경, 소스/시험/잠금/DB/API 변경 및 시험 실행 없음. 실제 원본·운영 DB·인증 접근 없음. 원본 쓰기 중지 및 신뢰 저장소 조건 유지. F08/F12/R01/R03 ZIP/D01 및 기존 반출 FAIL 유지. 소진 수집 재실행 및 marker 삭제 금지. PC 문서 반영 미확인.

## 2026-12-02 — DATA-02C 실제 상품 매핑 검증 도구 구현 후보 (읽기 잠금)
- 사용자 승인 범위 구현/자체검증, 실제 DB/Excel/API 원본 접근 별도 승인. F13 감사 기준 Python111/111 해시 일치 재구성; 신규 scripts/data02_mapping_probe.py 및 tests/unit/test_data02_mapping_probe.py만 추가, 기존 CORE17개/수집기/시험/스위치 불변. MAPPING_ENABLED=False. 원본126개/적격118개 승인 검증, 메모리 SQLite 조회, 고정 Excel/CSV 입력 4개 후보 및 동일 상품·옵션·그룹 문맥 비교. 등록 양식은 헤더만; 복수옵션/수식/미지원 헤더 미확인. 실제 코드/PII/개별 연결표/파일 보고서/ZIP 없음. 실제 파일 및 자료 헤더는 이번에 읽지 않음. 고정 로컬 복사본 위치는 개발 측 제안; 사용 전 확인 필요.
- Linux Python3.13.5/openpyxl3.1.5 비특권 신규18/18(0.542초), 기존133+신규18=151/151(7.258초) 메모리 잠금 모의; 실제 활성화 기준 신규18/18. plan 및 실제 읽기 차단 확인. 합성 DB/CSV/XLSX 무변경 시험. 기존 CORE 전체 및 독립시험 미재실행. PC 반영/Windows/실제 입력 구조/존재/설치 의존성/Git/독립검증 미확인. 실제 DB·자료·API·인증 접근 없음. F08/F12/R01/R03 ZIP/D01 및 기존 합성 반출 FAIL 유지. 추가 API 호출 및 기존 Run 재실행/marker 삭제 금지.
- 다음: Windows 신규18 시험 및 plan 확인 → 변경 범위 제한 독립검증 → 신뢰 저장소 및 쓰기 중지·실제 입력 위치 확인과 별도 읽기 승인 → 사용자 로컬에서 비교 및 승인된 집계 검토. DB/Repository/옵션 매핑/업무 규칙 확정은 후속 협의. 상세 DATA_02C_MAPPING_PROBE.md.


## 2026-12-02 — DATA-02C 상품 매핑 검증 도구 Windows 자체시험 완료 / 제한 독립감사 대기
- 사용자 제출 신규 Windows 시험18/18 PASS(30.958초), DATA02_MAPPING_PLAN_ONLY: enabled=false, api_responses=126, tabular_inputs=4, live_calls=0, db_writes=0, export_created=false, report_written=false. 신규 대상 시험만 실행; 전체 Windows 회귀, 실제 자료 접근 및 매핑 검증 아님. Python/openpyxl 버전, 개별 시험 로그, PC 후보 해시 및 Git commit 미제출.
- 개발 측 보유 기존 ZIP에서 DATA_02C_MAPPING_SHA256.json 후보2+의존4 SHA256 6/6 일치 확인. 기존 Linux 신규18/18 및 잠금 모의 전체151/151 증거 유지. 이번 문서 갱신에서 추가 시험/소스/manifest/잠금 변경 없음. 실제 DB/Excel/CSV/API 원본 및 인증정보 접근 없음. PC 문서 반영 미확인.
- 다음: 신규 비교 도구의 정확성·읽기 경계·출력 안전성 제한 독립감사 → 감사 검토 및 필요 시 수정/재검증 → 별도 사용자 읽기 승인 및 로컬 입력 위치 확인 → 원본 변경 중지 조건에서 실제 비교 → 승인된 집계만 검토. MAPPING_ENABLED=False 유지. 실제 자료 복사/읽기 및 공유 미승인, 추가 API/DB 쓰기/합성 반출 금지. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. F13 종결 유지(전역 동시 변경 방어 아님). 기존 소진 Run 재실행 및 marker 삭제 금지. 상세 docs/qa/DATA02C_MAPPING_AUDIT_REQUEST.md 및 DATA02C_MAPPING_WINDOWS_SUMMARY.txt.


## 2026-12-02 — DATA-02C 상품 매핑 독립감사 접수 및 개발 측 검토
- 감사 CONDITIONAL_PASS, F14/F15/F16 MEDIUM OPEN, 신규 HIGH/CRITICAL 없음. F13 VERIFIED 유지. 감사 기존 개발151/151(잠금 모의), 활성화150/151(기존 복구 잠금 시험 충돌), Q/R16/16, 신규 M12/17(6 assertion 실패). 실제 읽기 조건부, 비교 실행 보류, 집계 공유 별도 검토/승인, 합성 반출 FAIL 유지.
- 감사 ZIP CRC 정상; 감사 해시 기준 scripts/src/tests Python88/88, 후보/의존6/6 및 CORE17/17 일치 재구성. Linux Python3.13.5 신규 M 원본 재실행 12/17, 5개 실패(6 assertions), 0.933초. M04/M05(F14), M06/M07(F15), M13(F16) 재현. 환경 startup warmup 경고 있었으나 시험 모두 실행. 이번 전체 개발/CORE 및 Q/R 재실행 없음. 사용자 PC 전체/Git 및 감사 전체 프로젝트 ZIP 미확인.
- F14 수용 P1: XLSX dimension 축소와 중간 헤더 오인, 실제 실행 차단. F15 수용 P2: 미확보 상세와 확보 상세 내 대상 부재 구분. F16 수용 P2: 상품 문맥과 코드 다중 관계 집계 누락. 세 결함 단일 제한 R1 수정 권고, 최종 매핑/DB 계약은 미확정. 상세 docs/qa/DATA02C_MAPPING_DEVELOPMENT_REVIEW.md 및 DATA02C_MAPPING_AUDIT/.
- 다음: F14~16 수정 및 자체/제한 독립 재검증 → 현지 후보/의존 및 CORE 경계 해시, Windows 폐기용 합성 native 파일 경계 및 SQLite deserialize/openpyxl 확인 → 별도 읽기 승인 및 고정 로컬 입력/ACL/NTFS/no-link/no-sidecar, 신뢰 저장소와 전체 쓰기 중지 조건 확인 → 별도 활성화 → 실제 비교. MAPPING_ENABLED=False 유지. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. 추가 API/DB 쓰기/마이그레이션 금지, 소진 복구 재실행 및 marker 삭제 금지. 이번 제품/시험 소스 변경, 실제 운영 자료·API·인증 접근 없음. PC 문서 반영 미확인.


## 2026-12-02 — DATA-02C Mapping R1 제한 수정 후보 / 신규 통합 ProductsDB 구축 방향 결정
- F14~F16 일괄 수정: 실제 XLSX 좌표/선언 dimension 대조, 중간 헤더 미확인 처리; 상위 상세 관측 여부와 관측 대상 부재/불완전/코드 불일치 구분; 관계별 고유 문맥-코드 다중성 집계. 제품 변경 1파일, 기존 시험 기대값 2개 수정(의미 변경), 신규 시험 8개. 감사 Python88/88 재구성 후 86개 불변/2개 변경; CORE17/17 불변. 후보3+의존4 해시 manifest. MAPPING_ENABLED=False 유지.
- Linux 비특권 Python3.13.5/openpyxl3.1.5 활성화 상태 대상 매핑26+독립 M17=43/43 PASS(1.495초); DATA-01/02 전체159/159 PASS(6.538초, 복구 잠금 메모리 모의). plan enabled=false 정상. 기존 CORE 전체 및 Q/R 독립시험 이번 미재실행. Windows/독립 재검증 및 실제 자료 호환성/PC Git 미확인.
- 사용자 신규 결정: 통합 물류용 ProductsDB를 새로 구축하는 방향. 기존 운영 DB 보존/읽기만, 신규 DB 스키마 및 실제 이관 별도 설계·승인. 후보 ProductsDB_v2.db(미확정). 실제 비교를 먼저 수행하고 공통 물품·포장 규칙·채널 상품/옵션 연결의 최소 구조를 확정할 것. 상세 PRODUCTS_DB_REBUILD_DIRECTION.md. 이번 DB 생성/변경/이관 미실시.
- 다음: Windows 매핑26 시험 및 plan, 제한 독립 재검증 → 별도 실제 자료 읽기 승인/신뢰 저장소/쓰기 중지 → 실제 비교 → DATA-02D 요구사항 확정 → DATA-03 신규 DB 및 Repository 설계. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지, F13 전역 동시 변경 한계 유지. 추가 API/기존 소진 Run 재실행/marker 삭제 금지. 이번 실제 API/DB/Excel/CSV/인증 접근 및 외부 반출 없음. PC 반영 미확인.


## 2026-12-02 — DATA-02C Mapping R1 Windows 자체 검증 완료 / 제한 독립 재검증 대기
- 사용자 제출 Windows 매핑 시험 26/26 PASS(25.635초), DATA02_MAPPING_PLAN_ONLY: enabled=false, api_responses=126, tabular_inputs=4, live_calls=0, db_writes=0, export_created=false, report_written=false. 대상 시험만 실행; 전체 Windows 회귀 또는 실제 상품 매핑 검증 아님. 개별 시험 로그, PC Python/openpyxl 버전, 소스 해시 및 Git commit 미확인.
- 개발 측 보유 R1 ZIP CRC 정상, R1 manifest 후보3/의존4 SHA256 7/7 일치(R1, F13 수정, 네이버 복구 활성화 ZIP 대조). 보유 소스 MAPPING_ENABLED=False 확인. 기존 Linux 159/159(잠금 모의) 및 매핑26+독립 M17=43/43 기록 유지. 이번 작업에서 추가 시험 및 소스/manifest 변경 없음.
- 다음: F14~F16 및 변경 영향 범위 제한 독립 재검증. 실제 자료 읽기 및 제한 집계 공유 적합성 분리 판정. 이후 감사 검토, PC 후보 해시 및 입력 경계 확인, 사용자 별도 읽기 승인 및 신뢰 저장소/원본 쓰기 중지 조건 충족 후 실제 비교. MAPPING_ENABLED=False 유지.
- 신규 통합 ProductsDB 구축 방향 유지. 기존 운영 DB 보존, 신규 스키마/파일명/이관 미확정, 실제 생성 및 이관 미승인. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. F13 전역 동시 변경 한계 유지. 추가 API/기존 소진 Run 재실행/marker 삭제 금지. 이번 실제 자료/API/인증 접근 없음. PC 문서 반영 미확인. 상세 docs/qa/DATA02C_MAPPING_R1_REVALIDATION_REQUEST.md 및 DATA02C_MAPPING_R1_WINDOWS_SUMMARY.txt.


## 2026-12-02 — DATA-02C Mapping R1 독립 재검증 / F17 수정 권고
- 독립 재검증 F14~F16 VERIFIED, F13 유지; 종합 CONDITIONAL_PASS. 신규 F17 MEDIUM/P2 OPEN(기존 상세 echo 식별 검증 누락, 새 absence 집계에도 영향). 누적 14/17 검증 완료, F08/F12/F17 잔여. 신규 HIGH/CRITICAL 없음.
- 개발 측 감사 기준 Python 117/117 및 후보/의존 7/7 해시 일치, CORE 17개 포함. 격리 Linux 비특권 환경에서 독립 시험 41개 중 40개 통과, S08 하위 실패 2건 재현. 기존 33/33 및 신규 7/8. 전체 DATA-01·02/CORE 시험 이번 미재실행. 실제 감사 대상 전체 ZIP, Git 및 PC 해시 미확인.
- F17 수용: `ident()`가 생략과 비정상 echo를 동일 None으로 반환하고 `api_indexes()`에서 허용. n_origin/n_group 실패 재현, n_channel 공유 분기 확인. 실제 자료 비교는 감사상 조건부 가능하나 최종 정확성 확보 위해 Mapping R2 제한 수정 및 독립 재검증 우선 권고. MAPPING_ENABLED=False 유지. 실제 자료 읽기 승인 없음.
- 현지 후보/의존 및 CORE 경계 해시, Python/SQLite/openpyxl 호환 및 합성 native 경계, 고정 입력 위치/ACL/no-link/no-sidecar/비공유·비동기화, 구간 쓰기 중지, 별도 읽기 승인 필요. 집계 공유도 사용자 검토·별도 승인.
- 신규 통합 ProductsDB 구축 방향 유지, 기존 운영 DB 보존. DATA-02D 이후 DATA-03 스키마/파일명/제약/DDL/Repository 설계 및 이관 별도 검증·승인. F08/F12/R01/R03 ZIP/D01 및 기존 반출 FAIL 유지. F13 전역 동시변경 한계 유지. 추가 API/소진 marker 삭제 금지. 이번 실제 자료 접근/소스 변경/잠금 변경 없음. PC 문서 반영 미확인. 상세 docs/qa/DATA02C_MAPPING_R1_DEVELOPMENT_REVIEW.md 및 DATA02C_MAPPING_R1_DEVELOPMENT_REPLAY.txt.


## 2026-12-02 — DATA-02C Mapping R2 F17 제한 수정 후보
- 사용자 진행 승인. F17 선택적 echo의 실제 부재와 명시적으로 잘못된 값 구분: n_origin/n_channel/n_group `api_indexes()`에서 `optional_echo_matches()` 적용. 명시적 null은 API 명세 불허 확정이 아니라 신뢰 근거 제외 정책. 거부 응답은 미확인 수만 증가, positive/absence/multiplicity 근거 제외. 유효한 별도 상세는 유지. 제품 변경 1개, 기존 시험 불변, 신규 합성 시험6개. 감사 Python117/117 기준 확인, 수정 후116개 불변·1개 변경, CORE17/17 불변.
- Linux 비특권 Python3.13.5/openpyxl3.1.5: 신규 시험 수정 전 하위 실패40건 재현, 수정 후 매핑32/32, 기존 독립 원본41/41, DATA-01·02 전체165/165(복구 잠금 메모리 모의), 실제 스위치164/165(기존 test_cli_locks_and_explicit_approval 충돌1건). 전체 CORE 미재실행. --plan enabled=false. PC 반영, Windows, 독립 재검증, Git 및 실제 입력 호환 미확인. 실제 DB/Excel/CSV/API 원본·인증 접근, API 호출, DB 쓰기 및 반출 없음.
- 다음: R2 해시 도구, Windows 매핑32개 및 plan 확인 → F17 제한 독립 재검증 → 별도 실제 자료 읽기 승인 및 현지 경계·정적 입력 조건 검증 → 실제 비교. F13~F16 VERIFIED 유지(이번 독립 재검증 미실시), F17 OPEN/수정 후보. 신규 ProductsDB 구축 방향 유지, 실제 생성·이관 및 DDL 미승인. F08/F12/R01/R03 ZIP/D01 및 기존 반출 FAIL, F13 전역 동시 변경 한계 유지. 소진 Run 재실행 및 marker 삭제 금지. 상세 DATA_02C_MAPPING_R2.md, DATA02C_MAPPING_R2_REVALIDATION_REQUEST.md 및 Linux 로그.

## 2026-12-02 — DATA-02C Mapping R2 Windows 자체 검증 완료 / 제한 독립 재검증 대기
- 사용자 제출 DATA02_MAPPING_R2_HASH_OK: 후보4/4, 의존4/4, CORE17/17; 매핑32/32 PASS(28.834초); DATA02_MAPPING_PLAN_ONLY enabled=false, 원본126개, 표 입력4개, live_calls=0, db_writes=0, export_created=false, report_written=false. 전체 Windows 회귀나 실제 입력 호환 검증 아님. 전체 verbose 로그, 매핑 시험 명령행 자체, PC Git 상태 미확인.
- 보유 R2 재다운로드 ZIP CRC 정상. 보유 ZIP에서 manifest 25개 일치 소스 사본 확인(후보4/의존4/CORE17). 전체 프로젝트 ZIP 일치 검증 아님. 이번 추가 시험/실제 자료 접근/호출/DB 쓰기 없음. 문서 3개만 변경. 기존 Linux 증거(잠금 모의165/165, 실제164/165, 독립 원본41/41) 유지. F17 수정 후보/독립 재검증 대기, F13~F16 이전 VERIFIED 유지.
- 다음: F17 제한 독립 재검증 → 판정 및 사용자 별도 읽기 승인, 현지 입력·경계 검증 → 실제 상품 매핑. MAPPING_ENABLED=False 유지. 신규 ProductsDB 구축은 DATA-03 후속 설계; 생성/이관 미승인. F08/F12/R01/R03 ZIP/D01, 기존 반출 FAIL, F13 전역 동시 변경 한계 유지. 실제 원본/인증/운영 데이터 업로드 및 추가 API 호출 금지. PC 문서 반영 미확인. 상세 docs/qa/DATA02C_MAPPING_R2_WINDOWS_SUMMARY.txt.

## 2026-12-02 — DATA-02C Mapping R2 독립 재검증 / F18 수정 권고
- 독립감사 F17 VERIFIED, F13~16 유지, 종합 CONDITIONAL_PASS. F18 MEDIUM/P2 OPEN(기존 목록 부모 ID 검증 누락, R2 신규 회귀 아님). 누적 15/18 검증 완료, F08/F12/F18 잔여. 감사 전체165/165(잠금 모의), 활성164/165(기존 잠금 전제 실패), 기존 독립41/41, 신규6/7(T07 하위5 실패). 실제 읽기 조건부, 탐색 비교 위험 수용 조건부, 최종 영향 집계는 F18 수정 또는 발생조건 부재 확인 필요.
- 개발 측 감사 ZIP CRC 정상, 감사 Python123/123 및 후보4/의존4/CORE17 해시 일치 재구성. 비특권 Linux Python3.13.5/SQLite3.46.1/openpyxl3.1.5, 네트워크 차단 감사 실행기 원본으로 기존41/41 PASS(5.950초), 신규6/7(0.015초, T07 하위5 실패) 직접 재현. 시험 후 123개 해시 불변. 전체 개발/CORE 시험 이번 미실시. 감사 전체 대상 ZIP/Git/PC 전체 소스 미확인.
- F18 수용: api_indexes 첫 n_products pass에서 비정상 부모 ID가 생략과 동일 처리되어 유효하지 않은 목록 관계로 n_channel 신뢰 근거 생성 가능. 기존 optional_echo_matches 재사용 및 거부 관계 집계, 정상 근거 보존, T06/T07/F17 핵심 회귀·혼재/순서 독립 시험의 제한 R3 수정 권고. 실제 오매핑 관측 아님. 이번 소스/시험/잠금 변경 없음.
- MAPPING_ENABLED=False 유지. 별도 실제 읽기 승인 및 현지 환경/경계 검증, 고정 입력/ACL/no-link/no-sidecar/비공유·비동기화 및 전 구간 쓰기 중지, 승인 후 해당 스위치만 변경/해시 확인 필요. 실제 집계 외부 공유 별도 검토/승인. F08/F12/R01/R03 ZIP/D01/F13 전역 동시변경 한계 및 반출 FAIL 유지. 추가 API/DB 쓰기/소진 recovery 재실행/marker 삭제 금지. 신규 ProductsDB 구축 방향 유지, 실제 스키마·생성·이관 미승인. 이번 실제 자료/인증 접근 없음. 문서 및 감사 자료만 갱신, PC 반영 미확인. 상세 docs/qa/DATA02C_MAPPING_R2_DEVELOPMENT_REVIEW.md.

## 2026-12-02 — DATA-02C Mapping R3 F18 제한 수정 후보
- 사용자 진행 승인. R2 감사 기준 Python123/123 일치 재구성 및 F18 재현(T06/T07 중 T07 하위5 실패). api_indexes()의 n_products 부모 ID 검증에 기존 optional_echo_matches() 재사용; 비정상 부모/자식 관계 제외, 유효 별도 근거 유지. 고정 출력 list_context_unverified.n_products(거부된 자식 관계 관측 횟수) 추가는 개발 측 판단. 기존 detail_context_unverified 및 나머지 출력 계약 유지. 제품 소스1 변경, 기존 Python122개 불변, 신규 합성 시험5개, 기존 시험 변경 없음. 후보5/의존4/CORE17 해시 일치.
- Linux Python3.13.5/SQLite3.46.1/openpyxl3.1.5 비특권 oai, 네트워크 차단 훅: 매핑37/37(기존32+신규5, 0.577초), 독립 원본 M/S/T32/32(1.113초), plan enabled=false, 해시 정상/폐기용 변조 차단 및 복원 확인. 전체 DATA-01·02 및 CORE, Q/R 독립 시험 이번 미재실행. Windows, 독립 재검증, PC 반영/Git 및 실제 입력 호환 미확인. F13~F17 기존 VERIFIED 유지, F18 수정 후보/독립 판정 대기.
- 다음: Windows 해시/매핑37개/plan → F18 제한 독립 재검증 → 별도 실제 읽기 승인 및 현지 호환·합성 native 경계, 고정 입력/ACL/no-link/no-sidecar/비공유·비동기화/전체 쓰기 중지 검증 → 별도 활성화 → 실제 비교. MAPPING_ENABLED=False 유지. 집계 공유 별도 검토·승인. F08/F12/R01/R03 ZIP/D01/F13 전역 동시변경 한계 및 반출 FAIL 유지. 실제 API/원본/운영 DB/Excel/CSV/인증 접근 및 DB 쓰기 없음. 소진 Run 재실행/marker 삭제 금지. 신규 ProductsDB 구축 방향 유지, 스키마/생성/이관 미승인. 상세 DATA_02C_MAPPING_R3.md 및 docs/qa/DATA02C_MAPPING_R3_REVALIDATION_REQUEST.md.

## 2026-12-02 — DATA-02C Mapping R3 Windows 자체시험 및 계획 확인
- 사용자 제출: Ran 37 tests in 24.882s / OK. DATA02_MAPPING_PLAN_ONLY: enabled=false, api_responses=126, tabular_inputs=4, live_calls=0, db_writes=0, export_created=false, report_written=false. Windows 대상 시험 및 계획 PASS(사용자 보고). R3 PC 해시 결과, 전체 verbose 로그, 시험 명령행, Git commit, 실제 입력 호환 미확인.
- 개발 측 이번 확인: R3 ZIP CRC 정상. R3 manifest와 보유 패치/프로젝트 ZIP의 해당 소스 사본 SHA-256 대조 후보5/의존4/CORE17=26/26 일치. 실제 사용자 PC 전체 소스 확인 아님. 기존 Linux 매핑37/37 및 M/S/T 독립 원본 재실행32/32 증거 유지. 이번 신규 시험 실행 없음. 전체 DATA-01·02, CORE, Q/R 독립 시험 R3 미재실행 상태 유지.
- 상태 문서 상단의 오래된 R2 표시를 R3로 정정. 문서 3개만 변경; 제품·시험·해시 manifest·실행 잠금 불변. PC 문서 반영 미확인. F13~F17 VERIFIED 유지, F18 수정 후보/독립 재검증 대기.
- 다음: PC `python -B -X utf8 docs\qa\data02_mapping_r3_hash_check.py` → DATA02_MAPPING_R3_HASH_OK 확인 후 F18 제한 독립 재검증. 이후 감사 검토, 별도 실제 읽기 승인, 현지 호환/합성 native 경계, 고정 입력/ACL/no-link/no-sidecar/비공유·비동기화/전체 쓰기 중지 검증 및 별도 활성화. 집계 공유 별도 검토·승인. F08/F12/R01/R03 ZIP/D01/F13 전역 동시변경 한계 및 합성 반출 FAIL 유지. 실제 자료·인증 접근/호출/DB 쓰기 없음. 신규 ProductsDB 설계·생성·이관 미승인 상태 유지.

## 2026-12-02 — DATA-02C Mapping R3 최종 독립 재검증
- 감사 대상: logistics_core_project (10).zip, 감사 보고 SHA256 8531b00b451e9870de31c6477afccbbd0bd3b8af830083cf780f06b445c8cd3d. 해당 전체 ZIP 직접 대조 불가. 감사 패키지 CRC 정상.
- F18 VERIFIED 수용, F13~F17 유지, 신규 결함/회귀 미발견. 누적 16/18 VERIFIED. 추가 필수 제품 수정 없음. api_indexes의 optional_echo_matches 재사용과 거부 관계 집계 확인. 집계는 관측 횟수이며 0은 목록 완전성을 보장하지 않는다.
- 독립감사 개발37/37, 기존 독립48/48, 신규6/6 = 91/91. Windows37/37(사용자 보고), 사용자 이번 메시지에서 요청 해시 일치 확인(원문 미제출, PC Git 미확인).
- 개발 측: 보유 ZIP에서 감사 Python131/131 일치 재구성, 후보5/의존4/CORE17 일치. Linux Python3.13.5 SQLite3.46.1 openpyxl3.1.5, 비특권 oai, 감사 네트워크 차단 실행기로 prior 48/48(5.510초), 신규6/6(0.014초) 재실행, 종료코드 각0. 재실행 후 Python131/131 불변. 전체 개발/CORE 재실행 없음. 실제 자료/인증 접근 및 API 호출 없음. 제품 소스/시험/스위치 변경 없음.

### 후속 실행 조건
- MAPPING_ENABLED=False 유지. 실제 읽기 승인 별도 필요. Windows Python/SQLite deserialize/openpyxl 호환 및 폐기용 합성 입력의 native 읽기 경계 확인 필요(기존 Windows 자체 시험 중 DB/표 읽기는 ACL 검사를 모의함). 실제 고정 입력 경로/ACL/no-link/no-sidecar, 비공유·비동기화, 전체 입력 쓰기 중지 확인. 별도 사용자 승인 후 스위치만 True 변경 및 diff/해시 확인. 기존 recovery 재실행 및 marker 삭제 금지.
- 실제 고정 집계 공유도 출력 검토 및 별도 승인 필요. 실제 원본/값/개별 관계 반출 금지. F08/F12/R01/R03 ZIP/D01/F13 전역 동시변경 한계 및 합성 반출 FAIL 유지. 신규 ProductsDB 스키마·생성·이관은 후속 DATA-03 별도 설계 및 승인. PC 문서 반영 미확인.

## 2026-12-02 — Mapping R3 Windows 실행 준비 (합성 자료 전용)
- R3 감사 VERDICT.md/FINDINGS.md, 최종 개발 검토 상태 및 R3 제품 소스를 확인했다. 후보 5·의존 4·CORE 17 = 26개 파일을 제공 ZIP에서 감사 해시와 일치하도록 재구성했다. 기존 제품 및 테스트 파일은 변경하지 않았다.
- 신규 docs/qa/data02_mapping_windows_preflight.py: MAPPING_ENABLED=False 및 기존 pilot/export 잠금 유지, 고정 소스 해시와 실제 CORE 경계 import 검증, SQLite deserialize 및 openpyxl 3.1.5 합성 파싱 검증, Windows 기본 로컬 Temp 아래 폐기용 파일 5개에 대해 실제 private ACL 및 읽기 경계, sidecar 거부, 열린 파일의 부모 이름 변경·파일 교체·쓰기 거부(해제 후 정상 동작 대조), hardlink 거부 및 원본 불변성·정리 확인. 기존 CompanyData에는 접근하지 않고 ACL을 변경하지 않는다.
- Linux Python 3.13.5: 합성 DB/XLSX/CSV 파싱 검사 PASS, 접근 거부 분류 검사 PASS, R3 소스 해시 26/26 PASS, 비Windows 실행 차단 PASS. Windows native 분기 및 실제 자료의 ACL·파일 존재·no-sidecar·호환성은 미검증이다. 전체 회귀 및 신규 독립감사는 이번 진단 도구 제공 단계에서는 수행하지 않았다.
- 실제 입력은 기존 고정 위치 5개(ProductsDB.db 및 상품 Excel/CSV 4개)와 기존 API 원본 126개. 이후 실제 입력 메타데이터 검증과 사용자 읽기 승인, 입력 변경 중지, 비공유·비동기화 확인, MAPPING_ENABLED 한 줄 활성화 및 diff/해시 확인이 필요하다. 기존 F08/F12, 합성 반출 차단 및 잔존 위험 유지. 집계 외부 공유 별도 승인. 신규 ProductsDB 설계·생성·이관은 분석 후.
- 사용자 PC 패치 반영/Windows 실행/Git 상태 미확인. 운영 자료 접근, 운영 DB 쓰기, API 호출 없음.


## 2026-12-02 — Mapping R3 Windows native 읽기 경계 통과 / 실제 입력 준비 대기
- 사용자 제출 DATA02_MAPPING_WINDOWS_PREFLIGHT_OK: 후보5/의존4/CORE17, Python3.12.10 SQLite3.49.1 openpyxl3.1.5, synthetic_private_acl=true, synthetic_fixed_inputs=5, sidecar/parent_rename/file_replace/file_write/hardlink 차단 모두 true, synthetic_inputs_unchanged 및 synthetic_cleanup true. mapping_enabled=false, live_calls=0, operating_data_reads=0, operating_db_writes=0, export_created=false, report_written=false. Windows native 합성 경계 PASS(사용자 보고).
- 이번 개발 측 작업: R3 제공 ZIP의 제품 소스와 감사 VERDICT, preflight 상태/명세를 확인. 문서만 갱신하며 추가 시험이나 실제 자료 접근/DB 쓰기/API 호출/스위치 변경 없음. 사용자 PC 전체 Git 및 문서 적용 미확인.
- 다음: 기존 DB 유지, 고정 경로 상품 파일 4개 복사본 준비, 신뢰·비공유·비동기화 및 전 구간 입력 쓰기 중지 조건 확인, 실제 읽기 별도 승인. 이후 MAPPING_ENABLED 한 줄 활성화와 diff/해시 확인, 실제 입력 경계 검사 및 로컬 비교. 실제 입력 호환/ACL/no-link/no-sidecar 미확인. 집계 공유는 사용자 로컬 검토 및 별도 승인 후. F08/F12 및 기존 반출 FAIL/잔존 위험 유지. 신규 ProductsDB 설계 및 구축은 분석 후 별도 승인. 상세 docs/qa/DATA02C_MAPPING_WINDOWS_PREFLIGHT_RESULT.md.


## 2026-12-02 — DATA-02C Mapping R3 실제 읽기 승인 및 활성화 제공
- 사용자 확인: 고정 입력 자료 준비·저장소 조건 확인 완료, 실제 로컬 읽기 전용 매핑 승인. 추가 API 호출·DB 변경·외부 반출 금지. 이전 Windows native preflight PASS 및 R3 독립감사 PASS 기준 유지. 실제 입력의 존재/ACL/링크/sidecar/호환성은 실행 시 검증 대상이며 개발 측 직접 확인 아님. 입력 변경·자동 갱신 중단 조건 유지.
- 변경: scripts/data02_mapping_probe.py의 MAPPING_ENABLED = False를 True로 한 줄만 변경. 나머지 제품 코드 및 기존 시험 불변. 감사 기준 26/26 사본 해시 일치 확인 후 변경; 활성화본 5/4/17=26/26 해시 확인. 기존 R3 manifest/해시 도구는 잠금 기준 역사적 증거로 보존. 활성화 전용 manifest/해시 도구 및 diff 제공.
- Linux Python 3.13.5, 비특권 oai, CompanyData 없는 격리 프로젝트에서 활성화 해시 PASS, --plan enabled=true, 옵션 없음 및 정적 입력 확인 옵션 누락 시 APPROVAL BLOCKED(각 종료2). 폐기용 소스 변조 차단 및 복원 후 해시 PASS. 전체 매핑 시험·CORE 시험·독립감사 반복 없음. 사용자 Windows 반영·활성화 확인·실제 분석 미실시.
- 실행: 활성화 해시 확인 후 --confirm-private-storage --allow-products-read --confirm-inputs-static 옵션으로 기존 도구 실행. 실제 입력 접근 오류 시 BLOCKED stage만 확인하고 권한 변경/sidecar 삭제/수집 재실행 금지. 실제 결과의 고정 집계도 로컬 검토 및 별도 공유 승인 전 외부 전달 금지. 사용자 금지 조건 우선.
- F13~F18 VERIFIED, F08/F12/R01/R03 ZIP/D01 및 전역 동시 변경 한계, 기존 합성 반출 FAIL 유지. 신규 ProductsDB 설계·생성·이관 및 운영 기능 전환 미승인. 실제 매핑 확정은 결과 검토 후. 이번 개발 환경 운영 입력 접근, DB 쓰기, API 호출, 반출 없음.


## 2026-12-02 — DATA-02C Mapping R3 실제 비교 결과
- 사용자 제출 DATA02_MAPPING_ACTIVATION_HASH_OK: 후보5/의존4/CORE17. DATA02_MAPPING_PROBE_OK: 원본126 검증, 적격118, live_calls=0, db_writes=0, export_created=false, report_written=false, mapping_finalized=false. 사용자 PC 실행 완료로 기록하며 개발 환경에서 운영 자료를 다시 읽거나 직접 실행하지 않았다. Git 및 실행 후 입력 변경 여부 미확인.
- ProductsDB: 전체86, 비활성19, 코드 오류·중복·검사 대상 포장/상태 오류 및 활성 완박스/운임 충돌 그룹 각각0. 쿠팡 주문 문맥34/34, 네이버 주문 문맥26/26 ACTIVE_VALID. 이는 고유 관측 상품 문맥 표본이며 전수 주문이나 수량 및 물리적 포장 검증이 아니다.
- 쿠팡 상세 문맥 EXACT_MATCH4, DETAIL_NOT_OBSERVED30. 네이버 목록 문맥 EXACT_MATCH26, 원상품 상세 미확보26; 옵션코드 ACTIVE_VALID12, MISSING_OR_INVALID_CODE14, 옵션 문맥은 미확보12 및 누락/비정상14. 그룹 구성 및 표준 옵션 문맥 각각 EXACT_MATCH12. 그룹상품 옵션 관리코드 경로는 유효 관계0으로 별도 직접 매핑 근거 미확보.
- 카탈로그에서 비활성 및 DB 미등록 코드 관계 관측. 코드 공유(쿠팡 주문1그룹/카탈로그6그룹)는 정상적인 다대일 관계 후보로 분류하며 오류 단정 금지. 관측 관계 충돌0은 전체 판매상품 및 향후 변경 보장이 아님. API 표본 간 중복 가능성이 있으므로 합산 금지. 상세/목록 문맥 거부 집계0.
- 표 파일 비교 미완료: coupang_price PARSED104행 모두 unidentified, coupang_detail 및 naver_list HEADER_UNVERIFIED, naver_template TEMPLATE_HEADER_ONLY(설명/예시 제외 정상). 세 실상품 파일에서 유효 식별관계0. 실제 파일 헤더/셀 원문을 재열지 않았으므로 원인 세부 확정 불가. 현재 소스 header_profile/table_rows/ident/summarize 검토 결과 고정 헤더 별칭 및 양의 정수형 ID 판정이 비교 전제이며, 미확인 입력은 비교 성공으로 간주하지 않는다.
- 판단: 기존 item_code 직접 조회를 기본 후보로 제안. 쿠팡 다대일 허용, 네이버 일반/조합/그룹의 코드 우선순위 및 충돌 차단은 별도 확정. 미등록·비활성 코드 자동 추가/활성화 및 상품명 기반 추정 금지. 새 ProductsDB 구축 방향 유지, 채널별 관계표의 필요성·스키마·생성·이관은 아직 확정/승인되지 않음.
- 다음 제안: 기존 문서와 공개 헤더/형식만 사용해 실상품 표 3개의 식별 열 및 자료형을 확인하고 필요 시 고정 파서에 제한 보완. 네이버 등록 양식은 참조용 유지. 실제 값, 원본 및 개별 관계 외부 반출 금지. 추가 API 수집 불필요. 실제 재실행/코드 변경 승인 별도. 현재 활성화 스위치 true는 그대로이며 승인된 실행 완료 후 추가 실행은 하지 않는다. F08/F12 및 기존 합성 반출 FAIL·잔존 위험 유지.
- 이번 변경: PROJECT_STATUS.md 및 DATA_02C_MAPPING_OBSERVATIONS.md 문서만 갱신. 신규 시험/독립감사/소스 수정/운영 자료 접근/API 호출/DB 변경 없음. 실제 사용자 PC 문서 반영 미확인.


## 2026-12-02 — DATA-02C 입력 자료 성격 및 파싱 결과 정정
- 사용자 확인: 현재 비교 대상 상품 파일은 원본이 아닌 이전 제공 수정본이다. 개발 측은 기제공 파일 4개의 헤더 및 식별값 존재 여부와 활성화본 scripts/data02_mapping_probe.py의 HEADERS/header_profile/table_rows를 대조했다. 실제 PC 파일 바이트 동일성은 미확인.
- 쿠팡 가격·재고 파일: data 시트 3행 A열 `업체상품 ID`, C열 `옵션 ID`, F열 `업체상품코드`. 수정본의 상품/옵션 식별값이 비어 있고 A열 헤더는 HEADERS 후보에 없다. 104행 식별 실패를 실제 운영 매핑 불량으로 해석하지 않는다.
- 쿠팡 상세 파일: Template 시트 4행 `등록상품ID`, `옵션 ID` 존재, 현재 파서가 요구하는 `업체상품코드` 헤더 부재. 수정본의 주요 식별값이 비어 있다. 파일 역할을 구조/속성 참고로 구분하고 코드 없는 자료를 무리하게 매핑하지 않는다.
- 네이버 목록 CSV: CP949 탭 구분, `그룹상품번호`, `상품번호(스마트스토어)`, `판매자상품코드` 헤더 존재. 채널상품번호 헤더가 기존 후보에서 누락되어 HEADER_UNVERIFIED가 발생할 수 있다. 수정본의 식별값 결손 때문에 헤더 수정만으로 실물 매핑을 확정할 수 없다.
- 네이버 등록 양식은 TEMPLATE_HEADER_ONLY 유지. 코드 단독 비교와 동일 상품/옵션 식별 관계 비교를 구분한다. 원본 자료는 외부 전달하지 않는다. 필요한 경우 사용자 로컬의 원본 복사본만 별도 승인하에 비교한다.
- 이번 작업은 자료 성격 및 원인 정정/문서 갱신만 수행했다. 코드/테스트/잠금 변경 없음, 추가 시험/실제 운영 DB/API 접근 없음. F08/F12 및 반출 제한 유지. 최종 매핑 미확정.

## 2026-12-02 — DATA-02C Mapping R4 수정본 표 파일 호환성 보완 후보
- 사용자 확인에 따라 이전 공유 상품 파일 4개는 식별정보 일부 제거/변경 수정본으로 취급한다. 현재 PC 파일과 공유 파일의 바이트 동일성 미확인. 원본 재업로드 불필요.
- 기존 활성화 manifest의 26개 소스 SHA256 일치 확인 후 변경. 제품 변경은 scripts/data02_mapping_probe.py 한 파일, 신규 시험 test_data02_mapping_r4.py 7개. 기존 시험 및 CORE 17개 불변. MAPPING_ENABLED=False로 복원. 신규 후보6/의존4/CORE17 해시 기록. 이전 활성화 해시는 역사적 기록이며 R4에 사용하지 않는다.
- HEADERS에 쿠팡 업체상품 ID/업체상품ID, 네이버 상품번호(스마트스토어) 추가. 쿠팡 상세는 코드 헤더가 없는 지정 구조를 STRUCTURE_HEADER_ONLY로 분류하며 행 매핑 금지. 네이버 일괄수정 Excel은 안내/예시가 있는 수정 양식으로 참고 전용 유지(TEMPLATE_HEADER_ONLY); 전 행이 빈 등록 양식이라는 의미가 아니다.
- master_code_without_identity / option_code_master_without_identity는 ID 없는 행의 정확 문자열 코드 대조 집계로, 기존 master_code 및 api_context와 분리한다. --modified-tabular-inputs를 사용하면 파싱 가능한 숫자 ID까지 포함하여 표 파일의 모든 ID를 매핑 근거에서 제외한다. 출력 tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY로 확인. API 문맥 분석은 불변. 수정된 코드값의 원본 진실성이나 상품별 매핑은 증명하지 못한다. 수량/중복 제거된 품목수 아닌 행 기반 집계.
- 제공된 수정본 4개 직접 파싱: 쿠팡 가격/재고 PARSED 104행(코드 있음, 식별번호 없음), 쿠팡 상세 STRUCTURE_HEADER_ONLY, 네이버 목록 PARSED 60행(59행 ID 미확인, 1행 구문상 ID 존재하나 진실성 미확인), 네이버 Excel TEMPLATE_HEADER_ONLY. 이 결과는 파싱 검증이며 실제 ProductsDB 대조 결과가 아니다. 파일 내용/코드값은 패치에 포함하지 않는다.
- Linux Python3.13.5/openpyxl3.1.5: 기존37+신규7=44/44 PASS, 이전 독립 매핑 시험38/38 재실행 PASS. --plan enabled=false. Windows 신규 실행 및 독립 재검증 미실시. 전체 CORE/DATA-01/02 회귀 미실시. 사용자 PC Git/파일 반영 미확인. 운영 DB/API 원본/인증 접근·API 호출·운영 DB 쓰기·자료 반출 없음.
- 다음: Windows 해시 및 매핑44개/plan 확인, 변경 범위 한정 검토 후 사용자 재실행 승인. 실제 재실행은 --modified-tabular-inputs 필수 사용, 기존 고정 입력/ACL/no-link/no-sidecar/쓰기 중지 조건 유지. 추가 API 수집 및 DB 수정 금지. F08/F12 및 기존 반출 제한/전역 동시 변경 한계 유지. 수정본 표의 실제 ID 대조 불가 자체는 결함이 아니다. API 근거와 코드 대조를 바탕으로 DATA-02D 및 신규 ProductsDB 설계 진행; 전수 상품 매핑 증명은 별도 범위.


## 2026-12-02 — DATA-02C Mapping R4 Windows 결과
- Windows 매핑 44/44 PASS(43.964초), --plan enabled=false, API126/표4, 호출·DB 쓰기0, 반출·보고서 없음. R4 해시 일치 사용자 보고. 해시 원문 및 Git 상태 미확인.
- R4 패치 CRC 및 포함 후보 소스 2개 manifest 일치, 소스 잠금 false 확인. 기존 Linux44/44 및 독립시험 재실행38/38은 이전 기록. 이번 전체 시험·해시 재구성·실제 자료 접근 없음.
- 변경 범위 제한 독립검토 대기. 실제 R4 읽기 재실행 미승인. 수정본 분석은 --modified-tabular-inputs 필수. 기존 F08/F12/반출 제한 및 전역 동시 변경 한계 유지. 신규 ProductsDB 구축 방향 유지, 스키마 및 매핑 미확정.


## 2026-12-02 — DATA-02C Mapping R4 최종 독립감사 및 개발 측 검토
- 기준일: 2026-12-02. 감사 원본: DATA02C_MAPPING_R4_AUDIT_PACKAGE.zip. 감사 후보 전체 ZIP SHA256은 감사자 보고 기준이며 전체 후보 ZIP 자체는 미보유. 사용자 PC Git 미확인.
- 감사 판정 수용: R4 기술 PASS, 신규 제품 결함 없음, F13~F18 VERIFIED 유지. 기존 F08 OPEN, F12 유보 유지, 누적 16/18. 추가 제품 수정 또는 전체 재감사 불필요. 실제 재실행 및 고정 집계 공유는 CONDITIONAL_PASS(각각 별도 승인), 합성 반출 FAIL 유지.
- 개발 측 직접 확인: 감사 ZIP CRC 정상; 감사 목록의 Python 142/142 파일을 기존 제공 ZIP에서 기준 SHA256과 일치하는 바이트로 격리 재구성. 후보6/의존4/CORE17=27/27 일치. 독립 원본 시험 60/60 PASS(기존54+신규6), Linux Python3.13.5/openpyxl3.1.5, 일반 사용자 nobody, 합성 자료만 사용. 시험 후 Python142/142 해시 불변. 이번 개발 측 검토에서 개발 매핑44개 및 전체 DATA-01·02/CORE 회귀는 재실행하지 않음. 감사의 104/104 및 Windows44/44는 각 보고 근거.
- 실제 소스 검토: summarize()는 modified_tabular=True에서 표의 prod/opt를 None으로 처리하여 코드 단독 대조와 관계 대조를 분리한다. main()은 --modified-tabular-inputs를 자동 강제하지 않는다. R4-OP01은 수용하는 운영 위험으로 승인 명령/출력 검사에 반영한다. 옵션 누락 실행 결과 사용 금지. R4-L01은 ID 헤더 삭제 및 수식/줄바꿈 셀의 보수적 파싱 제한으로 유지. 코드 자체의 원본 진실성 및 전수 상품 매핑은 미확정. 최초 V02 oracle 정정은 감사자 시험 분류 오류 정정으로 기록, 제품 변경 없음.
- 실제 재실행 전: R4 PC 해시 일치/Windows44 PASS 사용자 보고 인정. 이전 Windows native 합성 경계 PASS는 역사적 증거. 동일 환경 및 고정 경로, private ACL, no links/sidecars, 비공유·비동기화, 정적 입력/쓰기 중단 조건을 재확인하고 별도 사용자 승인 후 MAPPING_ENABLED만 True로 바꾼 활성화 해시/diff 제공. R3 활성화 해시 재사용 금지. 실제 자료 읽기 전 승인 필수.
- 활성화 후 명령: python -B -X utf8 scripts\data02_mapping_probe.py --confirm-private-storage --allow-products-read --confirm-inputs-static --modified-tabular-inputs
- 결과 기준: DATA02_MAPPING_PROBE_OK, tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY, 표의 master_code/api_context/option_code_master/option_id_code_candidate 빈 집계, 표 식별 관계 0, live_calls=0, db_writes=0, export_created=false, report_written=false, mapping_finalized=false. BLOCKED 시 단계만 확인. 결과 공유는 실제 출력 및 사업정보 검토와 별도 사용자 승인 후. API 근거와 수정본 코드 대조를 분리하여 DATA-02D 설계. 신규 ProductsDB 스키마/생성/이관은 별도 범위.
- 제품 코드 변경 없음, 실행 잠금 False 유지. 실제 자료/인증/API 접근 없음. 기존 R01/R03/D01 및 F13 전역 원자적 스냅샷 한계, F08/F12, 수집/반출 잠금 유지. 사용자 PC 문서 반영은 미확인.


## 2026-12-02 — R4 실제 수정본 분석 활성화
- 사용자 승인: 지정 입력 및 기존 Windows 경계 조건 재확인, 읽기 전용 재실행 승인. --modified-tabular-inputs 필수, 추가 API 호출/DB 변경/외부 반출 금지.
- R4 독립감사 VERDICT.md의 조건 적용. 감사 manifest와 R4 기준 후보6/의존4/CORE17=27개 해시를 대조하고 기존 제공 ZIP에서 동일 바이트 확보. 제품 변경은 scripts/data02_mapping_probe.py의 MAPPING_ENABLED = False → True 한 줄뿐. 새 SHA256: 3f460b4b33fe34ccc7a186bcc5584d5753cdb7e91d80343afcadedc881928732. 기존 R3/R4 잠금 상태 해시를 활성화 검사에 사용하지 않는다.
- 격리된 소스만 이용해 활성화 해시 27/27 정상, 소스 변조 시 BLOCKED(종료2), --plan enabled=true, 필수 승인 옵션 누락 시 APPROVAL BLOCKED(종료2) 확인. 전체 매핑/CORE 시험 재실행 및 독립감사 반복 없음. 실제 운영 자료 접근/호출/DB 쓰기 없음. 사용자 PC 적용 및 실제 재실행 미확인.
- 실행(CMD): `python -B -X utf8 docs\qa\data02_mapping_r4_activation_hash_check.py && python -B -X utf8 scripts\data02_mapping_probe.py --confirm-private-storage --allow-products-read --confirm-inputs-static --modified-tabular-inputs`
- DATA02_MAPPING_R4_ACTIVATION_HASH_OK 후 DATA02_MAPPING_PROBE_OK, tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY 확인. 표 master_code/api_context/option_code_master/option_id_code_candidate는 빈 집계, 표 식별 관계 수 0, live_calls=0, db_writes=0, export_created=false, report_written=false, mapping_finalized=false. 옵션 누락 결과 사용 금지. BLOCKED 시 단계만 확인. 입력 분석 중 변경 금지.
- 수정본 코드 단독 대조는 행 기준이고 원본 진실성/상품별 관계/전수 매핑은 증명하지 않는다. 실제 출력도 외부 반출 금지 승인 범위이며 별도 승인 전 공유 금지. F08/F12 및 기존 반출 제한 유지. 다음: 실제 재실행 결과 확인 후 DATA-02D 및 신규 ProductsDB 설계(별도 승인).

## 2026-12-02 — DATA-02C Mapping R4 실제 재분석 종료 / DATA-02D 착수
- 사용자 제출 활성화 해시 27/27 및 실제 분석 성공. MODIFIED_INPUTS_CODE_ONLY, 126개 검증/118개 적격. 기존 API/DB 비교 결과 유지, 수정본 쿠팡 104행·네이버 60행 코드 단독 비교 완료. 상세 미확보, 수정본 식별 관계 미검증, 옵션코드 우선순위 미확정. 최종 매핑 확정 아님.
- `docs/logic/domain/DATA_02C_MAPPING_R4_ACTUAL_RESULT.md` 및 `DATA_02D_REVIEW_START.md` 신규. 기존 운영 프로그램/DB 보존, 신규 통합 ProductsDB 방향 유지. 문서만 변경, 실제 자료 접근·API 호출·DB 쓰기·추가 시험 없음. 실행 스위치 및 F08/F12/반출 제한 유지. PC 문서 반영/Git 미확인. 다음은 DATA-02D 업무 규칙 검토 및 합의, 이후 DATA-03 신규 스키마 설계.

## 2026-12-02 — DATA-02D 상품 구성 및 코드 선택 논의
- 사용자 확정: 현재 이종 물품 세트상품은 없으나 미래에 발생할 가능성이 매우 높음. 네이버 주문은 optionManageCode 우선, 없으면 sellerProductCode 사용.
- 설계 제안(미확정): 판매 품목코드와 물리 물품을 구분하고 판매상품 구성 관계를 1:N으로 설계. 일반상품은 구성 1행, 복합상품은 여러 행. 복합 판매와 합포장 정책은 별개. 상세 테이블명, 제약, 포장 및 복합상품 운영 범위는 후속 합의 대상.
- R4 활성화 ZIP의 scripts/data02_mapping_probe.py master_index()/db_match() 직접 확인: 코드별 DB 행 조회, 미등록 NOT_IN_MASTER, 비활성 INACTIVE_MASTER, 중복 AMBIGUOUS_MASTER_CODE, 유효 ACTIVE_VALID, 규칙 오류 INVALID_MASTER_RULE로 구분한다. 현재 집계의 MISSING_OR_INVALID_CODE는 누락과 비정상을 합산한다. 이는 기존 탐색 도구이며 신규 운영 정책 구현 완료를 의미하지 않는다.
- 예외 정책 제안(미확정): 옵션코드 필드 누락/빈 값과 비정상 자료형 및 DB 조회 실패를 구분. 유효한 비어 있지 않은 옵션코드가 있으면 해당 코드 조회. 미등록/비활성/규칙 오류일 때 상품코드 자동 대체하지 않는 방향을 사용자와 논의. 등록 여부는 로컬 신규 상품 마스터 기준이며 판매채널의 판매상태와 동일하지 않다.
- 상세 논의: docs/logic/domain/DATA_02D_PRODUCT_COMPOSITION_REVIEW.md. 제품 소스/DB/실행 스위치 변경 없음. 운영 자료 접근/API 호출/시험 없음. PC 최신 Git 및 문서 반영 미확인.


## 2026-12-02 — DATA-02D-01·02 상품 구성 및 상품관리 책임 확정
- 사용자 확정: 향후 이종 물품 복합 판매상품 발생 가능성이 높으므로 신규 ProductsDB 설계에서 이번에 구성 관계를 지원한다. 일반 판매상품은 구성 1행, 복합 판매상품은 복수 구성행으로 표현하는 방향. 이종 물품을 같은 물리 박스로 혼합 포장하는 규칙은 별도 논의이며 자동 혼합 포장을 승인한 것은 아니다.
- 사용자 확정: 네이버 optionManageCode 우선, 없으면 sellerProductCode. 선택 코드의 미등록·비활성 여부는 내부 상품 마스터 조회로 판단. 미등록/비활성의 등록·수정·활성화 권한과 책임은 입고/상품등록관리 측에 있으며 물류는 읽기 전용으로 사용한다. 비활성 상품이 작업 대상이면 업무 작동을 보류하고 사용자에게 알린다. 미등록도 유효한 물류 기준이 없으므로 보류/알림으로 처리한다.
- 상세 처리안: 선택된 옵션코드의 미등록·비활성을 상품코드로 우회하지 않는다. 해당 업무 실행 범위 전체의 포장계획 확정/발주확인/송장 출력·등록 등 신규 후속 처리를 차단하되 조회·원인 표시·기존 완료 결과 보존은 허용한다. 관련 없는 독립 계정/회차의 차단 여부 및 이미 부분 진행된 실행의 복구 절차는 상세 설계에서 확정한다. 상품관리 측에서 정정한 뒤 재검증하여 정상일 때 재개한다. 이 실행 범위 및 재개 방식은 개발 측 구체화 제안이며 사용자 발언 이상의 세부 정책을 확정하지 않는다.
- 문서: docs/logic/domain/DATA_02D_PRODUCT_COMPOSITION_REVIEW.md 갱신. 기준은 직전 DATA02D_PRODUCT_RULES_REVIEW.zip과 R4 활성화 소스 db_match(), 기존 GLOSSARY/DB_LAYOUT/ORDER_QUERY. 신규 DDL, 소스, 테스트, 실행 잠금 변경 없음. 운영 자료/API/DB 접근 및 시험 없음. 사용자 PC 문서 반영/Git 상태 미확인. 다음은 DATA-02D-03 포장물품/포장그룹 규칙과 수량 단위 확정. F08/F12 및 기존 반출 제한 유지.


## 2026-12-02 — DATA-02D 중앙 상품 마스터 및 코드 체계 방향 합의
- 사용자 동의: 신규 ProductsDB는 중앙 상품 마스터 방식으로 설계한다. 내부 고유 식별자는 업무 의미/등록 순서와 분리하고 자동 발급 후 고정한다. 기존 채널 코드와 외부 상품·옵션 식별번호를 호환 및 연결에 활용한다. 기존 운영 쿠팡 프로그램/DB는 그대로 보존한다.
- 실제 물품, 판매상품, 판매 구성, 포장 규칙, 채널 연결, 분류/표시 순서를 논리적으로 구분한다. 일반/복합 판매 구성 지원, 상품관리 책임 분리 및 미등록/비활성 보류 원칙 유지. GUI는 상품명/속성/정렬을 중심으로 표시하며 내부 ID의 등록 순서에 종속되지 않는다. 기준정보 변경 이력과 과거 확정 업무 기록을 보존하는 설계 방향.
- 구체적인 ID 형식, 별도 표시용 판매코드의 필요성, 채널 외부 식별자와 판매자 코드의 충돌/우선순위, 참조 제약 및 버전/스냅샷 계약은 미확정. 기존 네이버 optionManageCode 우선, 없으면 sellerProductCode 및 쿠팡 externalVendorSkuCode 선택 규칙을 변경하지 않는다. 외부 채널 ID 직접 매핑으로 자동 전환하지 않는다.
- 근거: 직전 DATA02D_PRODUCT_RULES_CONFIRMED.zip의 상태 및 상품구성 문서, 제공 logistics_core_project.zip의 GLOSSARY/DB_LAYOUT, logistics_v2_project (21).zip의 coupang_ingest.py/close_exports.py 확인. 현재 소스에서 packing_group별 팩 합산/완박스·잔량 및 포장수량별 운임 조회를 사용한다. 최신 PC Git/전체 소스 대조는 미실시.
- 신규 docs/logic/domain/DATA_02D_MASTER_DESIGN_DIRECTION.md 제공. 문서만 변경, 소스/DB/잠금 변경 및 실제 자료/API 접근, 시험/독립감사 없음. PC 반영 미확인. 다음: DATA-02D-03 물품·포장그룹 및 수량 단위 정의. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 포장 및 운임 규칙 중간 합의
- 사용자 확정: 현재 동일 배송 단위 내 동일 물품 합포장, 향후 이종 물품 합포장 가능성 고려. 제조사 완박스 수량과 최대 발송 포장 수량 동일(추가 박스 및 포장비 절감). 추천 포장재는 선택 기준정보.
- 사용자 확정: 물품 기본 규격과 수량별 실제 포장 규격 모두 지원(C안). 중량 제한은 존재하나 입력 필수화하지 않음. 회사 한진 운임은 세 변 합(cm)-10, S/A/B/C/D/E 상한 60/80/100/120/140/160. 포장재 종류와 운임 규칙 분리.
- 사용자 승인: 물품별·포장 수량별 MANUAL/AUTO 선택(C안), 유효한 선택 규칙이 있는 경우 불일치 자체는 출고 차단 사유 아님, 운임 결정 불가 시 보류. 기존 운임 선별 등록/이관 및 실제 DB 생성은 별도 승인.
- 신규 `docs/logic/domain/DATA_02D_PACKING_REQUIREMENTS.md`에 합의 및 잔여 논의 기록. 기존 쿠팡 prepare_order(), _read_catalog() 소스를 첨부 ZIP에서 재확인. 기존 ceiling 운임의 신규 구조 적용 및 출력용 명칭, 상세 예외/중량·경계 처리 미확정. 다음: 누락 포장 수량 운임 규칙 → 출력명 및 잔여 업무 규칙 검토. DATA-02D-03 종결 또는 DATA-03 착수 아님.
- 문서만 갱신. 코드/DB/실행 잠금 변경, 실제 운영 자료 접근/API 호출/시험/독립검증 없음. 사용자 PC 반영과 최신 Git 미확인. 기존 F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 미등록 포장 수량 운임 처리 확정
- 사용자 승인 B안: 정확한 수량의 유효한 운임 규칙 우선, 규칙 미등록 시 동일 물품의 상한 수량 운임 적용(ceiling). MANUAL/AUTO 선택 방식 유지, 적용 근거 기록, 다른 물품 운임 대체 금지, 상위 규칙 부재 시 보류. AUTO 규격 오류를 미등록으로 취급하여 우회하지 않는다. 상위 후보 오류 처리와 실행 보류 범위 등 세부 제약은 상세 설계에서 확정.
- 직전 DATA02D03_PACKING_CHECKPOINT.zip의 요구사항 및 상태 문서와 첨부 쿠팡 close_exports.py:272–319의 _read_catalog()를 확인. 기존 알고리즘은 판매상품 수량별 운임과 출력명에 종속되므로 신규 구조에서는 독립 포장·운임 규칙으로 적용한다.
- 다음 논의: 실제 포장 수량별 송장 출력명 및 별칭, 이후 잔여 예외 정책. DATA-02D-03 진행 중, DATA-03 미착수.
- 문서만 갱신. 코드/DB/잠금 변경, 운영 자료 접근/API 호출/시험/독립검증 없음. 최신 PC Git 및 문서 반영 미확인. F08/F12 및 기존 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 송장 및 체크리스트 출력명 확정
- 사용자 승인 B안: 작업자의 식별 편의를 위해 송장 출력명과 포장 체크리스트 명칭을 판매채널 상품명과 독립 관리한다. 물품별 기본 출력명에 실제 포장 수량/단위를 조합하고, 필요 시 특정 포장 수량별 별도 출력명을 등록한다. 상한 운임 참조 수량을 출력 수량으로 사용하지 않는다. 실제 명칭은 상품관리 담당자가 결정한다.
- 직전 R2 요구사항 및 상태 문서에 추가 기록. 명칭 누락·형식 등의 상세 제약, 중량·크기 초과 및 측정/반올림·예외 재개 범위는 미확정. DATA-02D-03 진행 중, DATA-03 미착수.
- 문서만 갱신. 코드/DB/잠금 변경, 운영 자료 접근/API 호출/코드 테스트/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 기존 반출 제한 유지.

## 2026-12-02 — DATA-02D-03 체크리스트 표시 순서 및 선택적 분류 확정
- 사용자 승인 B안: 표시 순서와 분류, 선택적 창고 보관 위치 및 향후 분류별 출력·동선 정렬 가능성을 설계에 고려한다. 향후 기능 사용/구현은 필요에 따라 결정하며 현재 필수화하지 않는다. 분류·위치 미등록으로 업무를 차단하지 않는 방향. 기존 종이 체크리스트 유지, 포장완료 입력·위치추적·재고관리 추가 없음. 기본 정렬 등 세부 규칙은 후속 설계에서 구체화한다.
- 직전 R3 요구사항 및 상태 문서에 추가 기록. 다음 논의: 운임 최대 크기/중량 초과 및 운임 결정 불가 예외의 처리 범위. DATA-02D-03 진행 중, DATA-03 미착수.
- 전달 ZIP은 사용자 요청에 따라 최상위 logistics_core_project/를 포함한다. 직전 R3에는 해당 접두 경로가 누락되어 이번 R4에서 수정했다.
- 문서만 갱신. 코드/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 운임 예외 처리 방향 정정 (R5)
- 사용자 확인: 다른 운임 타입으로 발송해도 식별 가능하면 사후 처리 가능하며 정확한 타입을 맞추는 목적은 비용 절감이다. 운임 불일치 자체로 출고를 차단하지 않는다. 이전 운임 결정 불가 일률 보류 방향은 재검토하며 정상 MANUAL/AUTO/ceiling 규칙은 유지한다.
- 개발 제안: 유효 타입으로 발송 가능하고 필수 물류 정보가 확정되면 예외 식별 기록과 함께 업무 계속. 포장/배송 식별자, 물품·실제 수량, 산정/적용 타입, 사유 기록 방향. 유효 타입 전무 시 대체값과 선정 방식, 양식 제약 및 실제 운송 한도 초과 처리, 공통 설정 장애/보류 범위는 미확정. 미등록·비활성 물품 보류 원칙 유지.
- R4 요구사항의 관련 문구 정정 및 R5 문서 제공. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. DATA-02D-03 진행 중, DATA-03 미착수. F08/F12 및 반출 제한 유지.

## 2026-12-02 — DATA-02D-03 운임 기본 타입 C 확정 (R6)
- 사용자 확인: 적정 운임보다 상위 타입은 비용 증가만 발생하며, 하위 타입은 택배사 물류센터에서 발견 시 정정 요청에 따라 사후 처리한다. 운임 불일치 자체는 출고 차단 사유가 아니다.
- 사용자 확정: 정상 MANUAL/AUTO/ceiling으로 유효 운임을 결정할 수 없는 개별 포장 건은 기본 C 타입을 사용하고 사유와 적용 타입을 식별 가능하게 기록한다. 다른 필수 물류 정보가 유효하며 C 적용이 가능해야 한다. 정상 산정값은 기본값으로 덮어쓰지 않는다. 앞선 중간 합의의 운임 결정 불가 일률 보류 정책 및 S 기본값 제안을 대체한다. 미등록·비활성 물품 및 필수 포장 정보 오류의 보류 원칙 유지.
- 상세 설정 저장 및 검증, 실제 운송 한도, 양식 제약, 공통 설정 장애, 기타 예외 범위 및 재개 방식은 미확정. DATA-02D-03 진행 중, DATA-03 미착수.
- R5 기준 요구사항 및 상태 문서만 갱신. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.

## 2026-12-02 — DATA-02D-03 제조사 완박스 없는 물품의 최대 포장 수량 확정 (R7)
- 사용자 승인: 제조사 완박스가 있는 물품은 기존처럼 완박스 수량을 최대 포장 수량으로 사용하고, 없는 물품은 상품관리 담당자가 최대 포장 수량을 직접 지정한다. 현재 동일 물품 포장과 최대 수량 우선·잔량 포장 알고리즘 유지. 이종 물품 합포장 구현은 미래 범위다.
- 상세 자료형·제약, 실제 운송 제한 및 필수 기준정보 오류의 보류 단위/재개는 미확정. 기본 운임 C와 정상 MANUAL/AUTO/ceiling 규칙 유지. DATA-02D-03 진행 중, DATA-03 미착수.
- R6 기준 요구사항 및 상태 문서만 갱신하고 상태 상단의 오래된 미확정 항목을 정정했다. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 개별 배송 단위 보류 확정 및 최대 수량 미등록 재검토 (R8)
- 사용자 승인 B안: 개별 필수 정보 오류는 해당 배송 단위만 보류하고 나머지 정상 배송 단위는 진행한다. 정정 후 보류 대상 재검증 방향. 전체 결과의 신뢰성을 훼손하는 공통 시스템 장애는 영향 범위 중단. 과거 DATA-02D-01·02 전체 실행 차단 제안은 개별 오류에 대해서는 대체한다. 기본 C 운임 예외 정책 유지.
- 사용자 확인: 최대 포장 수량 미등록은 큰 문제로 보지 않는다. 누락 자체를 일률 보류하는 정책은 재검토하고 구체적 대체 포장 알고리즘은 미확정으로 남긴다. R7의 등록된 제조사 완박스/관리자 최대 수량 기준은 유지. 개발 제안: 유효 실제 포장 규격으로 포장 단위를 결정할 수 있으면 계속 진행하고 누락을 기록한다. 근거 없는 자동 합산·분할의 규칙은 승인하지 않았다.
- 다음: 최대 수량 미등록 시 포장 단위 결정 방식 확정 및 잔여 상세 요구사항 검토. DATA-02D-03 진행 중, DATA-03 미착수.
- R7 기준 요구사항 및 상태 문서만 갱신. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 최대 포장 수량 미등록 대체 규칙 확정 (R9)
- 사용자 확정: R7의 제조사 완박스/관리자 지정 최대 수량을 우선한다. 모두 미등록이면 동일 물품의 유효한 실제 포장 규격 중 최대 수량을 임시 최대 수량으로 적용(C안), 그것도 없으면 동일 배송 단위의 동일 물품 전체 수량을 하나로 포장 계획(A안). 판매상품 단위별 분리 B안은 채택하지 않는다. 누락만으로 보류하지 않고 적용 근거를 기록한다. 이종 물품 합포장과 배송 단위 간 합산 금지, 실제 운송 제한 초과 및 등록 오류는 별개이며 상세 처리 미확정.
- 기본 운임 C와 포장 대체 C안은 별개의 규칙이다. 포장 계획은 실제 포장 완료/운송 가능성 검증이 아니다. 다음: 잔여 출력명 누락 등 업무 예외 정리 및 DATA-02D-03 종결 검토. DATA-03 미착수.
- R8 기준 요구사항 및 상태 문서만 갱신. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 출력용 명칭 대체 순서 확정 (R10)
- 사용자 확정: 해당 출력 용도의 수량별 별도 출력명 → 해당 용도의 기본 출력용 명칭 + 실제 포장 수량 및 단위 → 내부 물품명 + 실제 포장 수량 및 단위. 선택 명칭 누락만으로 출력이나 출고를 보류하지 않는다. 판매채널 상품명 추론 금지 및 실제 포장 수량 사용 유지. 필수 식별정보 오류는 별개다.
- 다음: 잔여 업무 예외(실제 운송 한도와 비용상 운임 구간의 구분 등) 정리 후 DATA-02D-03 종결 검토. ID·스키마·제약 등은 DATA-03 상세 설계 범위이며 아직 착수하지 않는다.
- R9 기준 요구사항 및 상태 문서만 갱신. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-02D-03 운송 한도 초과 출고 금지 확정 (R11)
- 사용자 확정: 기준 초과 포장은 발송 불가. 회사 한진 운임의 최대 구간 E 상한(차감 후 160cm, 실제 세 변 합 170cm)을 초과하는 것으로 확인된 포장은 출고 금지. 실제 중량 한도 초과도 출고 금지. 운임 타입 불일치 및 운임 정보 누락 시 기본 C 적용과 구분하며, 기본 C 또는 직접 지정 타입으로 알려진 운송 한도 초과를 우회하지 않는다. 규격·중량 미등록만으로 보류하지 않는다.
- 개발 측 구체화: 초과 포장이 포함된 배송 단위만 보류하고 다른 정상 배송 단위는 진행. 사유 식별 및 정정 후 재검증 방향. 초과 시 자동 재분할은 미확정. 중량 한도 수치, 측정/반올림, 상세 재개 계약 및 스키마 제약은 후속 설계 사항.
- DATA-02D-03 핵심 업무 규칙 합의 정리 완료. 다음: DATA-03 신규 중앙 ProductsDB 상세 설계 및 독립 설계 검토. 이번에는 DATA-03 착수·DDL 승인·구현 또는 독립검증을 하지 않는다.
- R10 ZIP의 두 문서를 직접 읽고 갱신. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 기존 반출 제한 유지.


## 2026-12-02 — DATA-03A-01 내부 식별체계 설계 착수
- 사용자 동의로 DATA-03A 상품 식별 및 매핑 설계 착수. DATA-02D-03 R11 합의 유지.
- 제안(미확정): 실제 물품과 판매상품 각각 SQLite INTEGER PRIMARY KEY AUTOINCREMENT 사용, 중앙 기준정보에서 자동 발급, 발급 후 변경/재사용 금지, 비활성화로 보존. 내부 ID는 엔티티별 독립 범위이며 표시 순서/판매자 코드/채널 ID와 분리한다. 복원·이관 시 참조 및 발급 이력 보존 필요.
- 상세 제안: docs/logic/domain/DATA_03A_IDENTITY_DESIGN.md. 다음: 내부 ID 방식 사용자 확정 후 판매자 상품코드 관리 및 채널 식별 관계 검토.
- R11 및 기존 DATA_02D_MASTER_DESIGN_DIRECTION.md, PRODUCTS_DB_REBUILD_DIRECTION.md, DATA_02D_PRODUCT_COMPOSITION_REVIEW.md 확인. 문서만 갱신. 소스/DB/잠금 변경, 실제 운영 자료 접근/API 호출/시험/독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-03A-01 내부 ID 확정 / DATA-03A-02 코드 관리 제안
- 사용자 동의: 실제 물품과 판매상품의 내부 ID는 중앙 단일 논리적 발급원 기준 SQLite INTEGER PRIMARY KEY AUTOINCREMENT, 엔티티별 독립 발급, 변경/재사용 금지 및 삭제 대신 비활성화. 수동 삽입·복원/복제 후 재사용 방지의 구체 제약과 실제 물품/구성 변경 버전 정책은 후속 설계. R11 포장 규칙 유지.
- 개발 제안(미확정): 기존 공통 코드를 유지하고 동일 공통 코드가 모든 채널에서 동일 판매 구성을 가리키는 A안 권장. 채널별 코드가 다른 경우 명시적 연결 가능성 고려. 채널/계정별 동일 코드의 상이한 구성 허용 여부는 사용자 업무 기준 확인 후 확정. R4 기존 마스터 86행 중복0 및 주문 문맥 일치/옵션 공유는 표본 근거이며 전수 관계 증명 아님. 외부 ID 직접 조회, 정규화, 충돌/코드 이력 정책은 미확정.
- 기준: DATA03A01_ID_DESIGN_R1.zip 세 문서, 제공 logistics_core_project.zip의 DATA_02D_MASTER_DESIGN_DIRECTION.md, DATA_02D_PRODUCT_COMPOSITION_REVIEW.md, PRODUCTS_DB_REBUILD_DIRECTION.md 및 DATA_02C_MAPPING_R4_ACTUAL_RESULT.md 직접 확인. DATA_03A_IDENTITY_DESIGN.md, PROJECT_STATUS.md 갱신. R11 포장 문서 바이트 보존. 소스/DB/잠금 변경, 실제 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 공통 판매자 코드 유일성 범위 사용자 확정 후 채널 상품/옵션 ID와 계정 범위 설계.


## 2026-12-02 — DATA-03A-02 공통 상품코드 확정 / DATA-03A-03 외부 ID 설계 제안
- 사용자 승인 A안: 동일 공통 판매자 상품코드는 채널에 관계없이 동일한 판매상품 구성 및 수량을 의미한다. 공통 코드 하나는 하나의 내부 판매상품에 연결한다. 채널별 동일 코드의 상이한 구성 허용 B안은 채택하지 않는다. 코드 정규화/변경/별칭/이력의 상세 계약은 미확정.
- 개발 제안(미확정): 채널 및 판매계정 문맥별 외부 상품/옵션 ID 연결을 내부 판매상품과 분리하고 다대일 관계를 허용한다. 코드 우선 조회 및 선택적 외부 ID 연결/검증 A안 권장. 외부 ID 사전 등록 강제 B안과 비교한다. 정확한 외부 ID 유일성 키, 필드별 의미/필수성, 관측 관계 등록 책임 및 충돌 처리 등은 후속 검토. 물류 읽기 전용과 R11 포장 규칙 유지.
- 기준: 직전 DATA03A02_CODE_DESIGN_R2.zip의 세 문서 및 제공 logistics_core_project.zip의 DATA_02C_MAPPING_R4_ACTUAL_RESULT.md, DATA_02D_MASTER_DESIGN_DIRECTION.md, DATA_02D_PRODUCT_COMPOSITION_REVIEW.md 직접 확인. 상태와 식별 설계 문서 갱신, R11 포장 문서 바이트 보존. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 외부 ID 사전 등록 필수 여부 결정 후 매핑/충돌 정책 논의.


## 2026-12-02 — DATA-03A-03 외부 ID 선택 등록 확정 / DATA-03A-04 매핑 충돌 정책 제안 (R4)
- 사용자 승인 A안: 유효한 선택 상품코드로 정상 매핑할 수 있다면 외부 상품/옵션 ID의 사전 등록을 요구하지 않는다. 외부 ID는 선택적인 연결/검증 정보이며 여러 채널 식별 관계를 하나의 내부 판매상품에 연결 가능하도록 설계한다. 채널/계정/식별자 종류별 정확한 유일성 키는 미확정. 기존 코드 선택 및 중앙 ProductsDB 물류 읽기 전용 원칙 유지.
- 개발 제안(미확정): 확인된 외부 옵션 연결과 유효 선택 상품코드가 서로 다른 판매상품을 가리킬 때 B안(해당 배송 단위 보류, 정상 배송 단위 계속 처리)을 권장한다. 코드 우선 A안 및 외부 ID 우선 C안과 비교한다. 신규/미확인 외부 ID와 실제 확인된 충돌을 구별하고 상위 상품 ID 단독으로 판매 구성을 확정하지 않는다. 신규 관측 관계는 업무 기록/검토 후보로 관리하고 중앙 ProductsDB 자동 변경은 하지 않는 방향. 코드 누락/미등록/비활성 등의 외부 ID 대체 정책 및 이력은 후속 합의 대상이다.
- 기준: DATA03A03_CHANNEL_ID_DESIGN_R3.zip의 세 문서를 직접 확인하고 상태 및 식별 설계 문서 갱신. R11 포장 요구사항 바이트 보존. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 확인된 매핑 충돌 처리 방식 사용자 확정 후 누락/중복 및 변경 이력 논의.


## 2026-12-02 — DATA-03A-04 매핑 충돌 B안 확정 / DATA-03A-05 코드 예외 처리 제안 (R5)
- 사용자 승인: 오배송 위험을 방지하기 위해 유효 선택 상품코드와 확인된 외부 옵션 연결이 서로 다른 내부 판매상품을 가리키면 해당 배송 단위만 보류하고 정상 배송 단위는 계속 처리한다. 상품코드 또는 외부 ID 일방 우선, 임의 매핑 및 자동 기준정보 수정은 금지한다. 충돌 원인과 대상을 알리고 상품관리 측 정정 후 재검증한다. 재개/중복 방지 상세 계약은 후속 설계. 외부 ID 미등록·미제공 자체는 유효 코드의 정상 처리를 차단하지 않는다.
- DATA-03A-05 개발 제안(미확정): A안은 선택 코드 누락·비정상·미등록·비활성·모호한 경우 외부 ID만으로 출고하지 않고 해당 배송 단위를 보류. B안은 선택 코드가 실제로 누락된 경우에만 검증된 정확한 외부 판매단위 ID의 유일한 활성 연결을 대체 조회에 허용하는 대안이며, 미등록/비활성/비정상/모호한 코드 우회는 허용하지 않는다. 오배송 방지를 위해 A안 권장. 네이버 optionManageCode가 실제로 없으면 sellerProductCode를 선택한다는 선행 확정 규칙은 두 안에서 유지한다. 비정상 자료형과 누락은 구별하며 정규화 세부 계약은 미확정. 상품명 유사도 추정 금지. 코드 중복 등 개별 식별 오류와 공통 DB 무결성 장애는 기존 영향 범위 정책에 따라 구분한다.
- 기준: DATA03A04_MAPPING_DESIGN_R4.zip 내부 상태·식별 설계·포장 요구사항 직접 확인. 상태 및 식별 설계 문서 갱신, R11 포장 요구사항 바이트 보존. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 외부 ID 단독 대체 조회 허용 여부 사용자 확정 후 정규화·중복·변경 이력 논의.


## 2026-12-02 — DATA-03A-05 코드 예외 A안 확정 / DATA-03A-06 코드 변경·이력 제안 (R6)
- 사용자 동의: 검증된 외부 옵션 ID가 존재해도 상품코드 누락이 단순 입력 누락인지 판매 구성 변경인지 확실하지 않다. A안 확정. 선택 코드 누락·비정상·미등록·비활성·모호성은 해당 배송 단위 보류 및 알림, 정상 배송 단위 계속 처리. 외부 ID만으로 대체 조회하지 않고 상품명 추정 금지. 네이버 optionManageCode 실제 누락 시 sellerProductCode 선택은 유지하며, 존재하는 미등록·비활성 옵션코드의 상품코드 우회는 금지한다. A-04 충돌 보류 및 외부 ID 선택 등록 유지.
- 개발 제안(미확정): A-06 A안은 같은 판매 구성의 코드 변경 시 내부 판매상품 ID 유지, 실제 구성 변경 시 신규 판매상품 ID와 새 코드, 과거 코드의 다른 구성 재사용 금지, 이전 코드 기본 비활성화, 필요 시 동일 구성의 명시적 활성 별칭만 허용하는 방향. B안은 과거 코드의 타 구성 재사용 및 시간별 해석 허용으로 비교한다. 변경 이력 및 과거 확정 스냅샷 보존 제안. 세부 정규화·활성 별칭·변경 및 재검증 계약은 후속 검토.
- 기준: DATA03A05_MISSING_CODE_DESIGN_R5.zip의 세 문서 직접 확인. 상태·식별 설계 문서 갱신, R11 포장 요구사항 바이트 보존. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 코드 변경 및 재사용 정책 사용자 확정, 이후 신규 등록/정규화/외부 키 설계.


## 2026-12-02 — DATA-03A-06 코드 이력 A안 확정 / DATA-03A-07 신규 등록 제안 (R7)
- 사용자 승인 A안: 과거 판매자 상품코드를 다른 판매 구성에 재사용하지 않는다. 동일 구성의 코드 변경은 판매상품 ID를 유지하고, 실제 구성 물품/수량 변경은 신규 판매상품 ID와 새 코드로 처리한다. 이전 코드 기본 비활성화, 동일 구성의 명시적 활성 별칭 및 변경 이력/과거 확정 스냅샷 보존 방향 유지. 세부 별칭 종료와 정규화/재검증은 후속 설계.
- 개발 제안(미확정): A-07 A안은 기존 물품 검색·선택, 동일한 판매 구성 재사용 및 명시적 코드 별칭 연결, 신규 물품/구성만 신규 등록하는 방식. B안은 동일 구성이라도 코드/채널별 별도 판매상품 생성을 허용하는 방식. A안 권장. 상품명 추정/자동 등록 금지, 상품관리 책임 및 물류 읽기 전용 유지. 구성 비교와 등록 원자성의 상세 계약은 후속 검토한다.
- 기준: DATA03A06_CODE_HISTORY_DESIGN_R6.zip의 세 문서 확인, 상태·식별 설계 갱신, R11 포장 문서 바이트 보존. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 신규 등록/재사용 정책 승인 후 코드 정규화와 채널별 외부 식별 키 상세화.


## 2026-12-02 — DATA-03A-07 신규 등록 A안 확정 / 입고·상품관리 책임 재확인 (R8)
- 사용자 동의: 동일 물품 및 동일 판매 구성 재사용 A안. 새로운 구성만 신규 판매상품 등록, 동일 구성의 새 코드는 명시적 연결. 상품명 유사도만으로 자동 연결하지 않는다.
- 사용자 재확인: 상품등록·관리 기능은 입고 측 책임. 신규 중앙 ProductsDB의 기준정보 등록·수정·활성 상태 관리 및 외부 ID 연결은 입고/상품관리 측에서 담당한다. 물류 프로그램은 읽기 전용 조회·매핑·포장 계산·예외 감지 및 알림·정정 후 재검증을 담당하며 상품관리 UI나 기준정보 쓰기 기능을 구현하지 않는다. 기존 DATA_02D_MASTER_DESIGN_DIRECTION.md 원칙과 일치한다.
- 공통 스키마/검증 계약 설계는 계속하되 기존 medical_order에 직접 통합할지, 실제 입고/상품관리 프로그램의 구현·배포 범위는 별도 결정한다. 다음: 코드 정규화 및 외부 식별자 키 상세 설계.
- R7 세 문서 및 원본 DATA_02D_MASTER_DESIGN_DIRECTION.md 직접 확인. 상태·식별 설계 문서만 갱신, R11 포장 문서 보존. 소스/DB/잠금 변경, 운영 자료 접근/API 호출/코드 시험/독립검증 없음. 사용자 PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지.


## 2026-12-02 — DATA-03A-08 코드 정규화 제안 (R9)
- R8의 세 문서 및 원본 scripts/data02_mapping_probe.py:50~52, DATA_02C_MAPPING_R4_ACTUAL_RESULT.md 확인. R8 상단의 A-07 검토 중 표기는 마지막 기록 및 설계 문서의 사용자 승인과 불일치하여 바로잡았다.
- 제안(미확정): 상품코드 원문 정확 일치(A안), 대소문자·선행 0·기호·공백 임의 변경 및 숫자 강제 변환 금지. 신규 코드 앞뒤 공백은 등록 시 담당자 정정 제안. 결측 표현, 허용 문자/길이 및 외부 키는 별도 확인 필요. 네이버 실제 결측 시에만 sellerProductCode 선택, 존재하는 비정상/미등록 코드는 우회 금지 유지.
- 상태 및 식별 설계 문서만 변경. R11 포장 문서 바이트 보존. 운영 DB/API/인증정보 접근, 코드·DDL 수정, 실행 시험 및 독립검증 없음. PC 적용/최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: A-08 사용자 결정 후 채널별 외부 식별 키 상세 설계.


## 2026-12-02 — DATA-03A-08 정확 일치 A안 확정 및 명시 요구 (R10)
- 사용자 결정: A안 적용 시 비교 규칙을 반드시 명시해야 한다. 원문 문자열 정확 일치 정책을 확정하고 상품관리 측 입력 안내, 물류 오류 안내, 사용자 업무 매뉴얼 및 개발·검증 명세에 동일 원칙을 명시하는 필수 요구사항으로 반영한다.
- 대소문자, 앞뒤/내부 공백, 기호, 선행 0, 유니코드 표기를 임의 변환하지 않는다. 숫자 등 비정상 자료형 강제 문자열 변환, 유사 코드 자동 연결 금지. 정확한 활성 코드 매핑 및 외부 ID 충돌 검증은 기존 확정 규칙 유지. 신규 입력의 불필요한 앞뒤 공백은 상품관리 측에서 오류 안내하고 담당자가 직접 정정하도록 한다. 기존 코드 원문 일괄 수정 금지.
- 안내 구현 기준: 상품관리 화면에서 입력 전에 정확 일치 및 자동 보정 금지를 알린다. 물류 오류 화면에서 선택 코드 필드, 받은 원문(공백 등이 식별 가능하도록 표시), 오류 사유와 정정 위치 및 해당 배송 단위 보류 상태를 안내한다. 오류 원인 미확인 시 단정하지 않고, 유사 후보를 표시하더라도 자동 연결하지 않는다. 정상 주문에 추가 확인을 요구하지 않는다. 중앙 ProductsDB는 물류 읽기 전용, 수정 책임은 입고/상품관리 측.
- 네이버 실제 옵션 관리코드 누락 시 sellerProductCode 선택 유지. 존재하는 미등록/비활성/비정상 코드를 누락으로 간주하여 우회하지 않는다. 채널별 결측 표현, 허용 문자 및 길이, 외부 ID 유일성 키는 미확정.
- 기준: DATA03A08_CODE_NORMALIZATION_DESIGN_R9.zip 내부 3개 문서 직접 확인. 상태·식별 설계 문서만 갱신, R11 포장 요구사항 바이트 보존. 소스/DDL/DB 변경, 운영 자료 접근/API 호출, 실행 테스트 및 독립검증 없음. 사용자 PC 반영/최신 Git 미확인. F08/F12 및 기존 반출 제한 유지. 다음: 채널별 외부 식별 키 및 유일성 범위 검토.


## 2026-12-02 — DATA-03A-09 외부 복합 식별키 설계 제안 (R11)
- R10의 3개 문서, 원본 R4 실제 결과와 탐색 코드 api_indexes(), option_signature() 확인. R4 표본은 외부 ID 전역 유일성을 입증하지 않는다.
- 개발 제안: 채널·계정·식별자 유형·부모 문맥 포함한 채널별 복합 키. 쿠팡 sellerProductId/vendorItemId 문맥, 네이버 일반/조합형/그룹형 분리. 표준 옵션 항목 ID와 값 구분. 한 검증된 활성 외부 판매단위 키에 한 판매상품 연결, 다대일 허용. 상품코드 기본 매핑 및 외부 ID 선택 등록·충돌 보류·단독 조회 금지 유지.
- 네이버 공식 그룹상품 조회/판매 옵션 가이드 확인. 주문 구조체 상세 페이지 접근 실패 및 쿠팡 발주서 상세 명세 미확보. 정확한 운영 키·자료형·결측·유일성 제약은 미확정; 추가 실제 API 수집 없이 후속 계약 확인 및 독립 설계 검토 필요.
- 상태 및 식별 설계 문서만 갱신. R11 포장 문서 바이트 보존. 소스/DDL/DB 변경, 운영 자료 접근, 실제 API 호출, 실행 테스트 및 독립검증 없음. PC 반영 및 최신 Git 미확인. F08/F12 및 반출 제한 유지. 다음: 복합 키 원칙 사용자 검토 및 필드 결측/유일성·관계 변경 계약 정리.


## 2026-12-02 — DATA-03A-09 복합 식별키 A안 확정 (R12)
- 사용자 승인: 채널·판매계정·식별자 종류·필요한 부모 문맥을 구분하는 채널별 복합 식별키 A안 채택. 단일 공통 외부 ID 방식 B안 미채택. 하나의 검증된 활성 외부 판매단위 키는 하나의 내부 판매상품에만 연결하며 동일 판매상품의 여러 외부 키 연결 허용. 외부 ID 선택 등록, 상품코드 정확 일치 우선, 검증된 충돌 시 해당 배송 단위 보류, 외부 ID 단독 대체 및 중앙 마스터 자동 수정 금지 유지.
- 승인 범위는 설계 원칙이다. 쿠팡 및 네이버의 개별 API 필드 계약, 주문·카탈로그 간 대응, 부모 관계 변경 가능성, 네이버 조합형/그룹형 키 완전성, ID 유일성·자료형·결측 및 실제 SQL 제약은 미검증/미확정이다. 미검증 키를 확정 연결로 쓰지 않는다.
- DATA-03A-01~09 업무 원칙 합의. 후속 제안: DATA-03B 논리 테이블 및 관계 설계, 미확정 계약 별도 관리, 구현 전 독립 설계 검증. 단계명 및 상세 스키마는 사용자 검토 대상. 기존 신규 엔진 범위 및 R11 포장 요구사항, F08/F12, 반출 제한 유지.
- 기준: DATA03A09_EXTERNAL_KEY_DESIGN_R11.zip 세 문서 및 공통 개발 지침. 문서만 변경; 포장 요구사항 바이트 보존. 소스/DDL/DB/운영 자료/API 호출/코드 시험/독립검증 없음. PC 반영 및 최신 Git 미확인.
