# CORE-02 — 업무 식별번호 상세 구현 명세 (사용자 승인 및 구현 기록)

기준일: 2026-11-30. 사용자 확정: 사람이 채널·계정·업무일·작업 종류·회차를 즉시 알아볼 수 있는 번호. 기존 IDENTIFIER_POLICY.md의 기술 세부 규칙을 구체화한다. 아래 접미사/형식/API는 사용자 승인 범위이며 영속 할당·파일 생성·실제 계정 등록은 범위 밖이다.

## 1. 근거 및 범위
- 최신 제공 logistics_core_project.zip: IDENTIFIER_POLICY.md, DB_CHANNEL_ACCOUNT_MAPPING.md, DB_SESSION_RUN_EXECUTION.md, ARCHITECTURE.md, CORE-01 errors.py/retry.py 및 단위 테스트. VERIFICATION_DEPENDENCIES는 별도 최신 게이트 갱신 ZIP 기준.
- 외부 데이터 의존성 없음. 실제 판매자 ID, 주문 ID, API 응답, ProductsDB, 운영 DB 불필요. V01~V07 차단 범위 유지.
- 신규 `src/logistics_core/identifiers.py`, `tests/unit/test_core_identifiers.py`. Python 표준 라이브러리만 사용. 기존 CORE-01 소스/테스트/패키지 설정 변경 없음.

## 2. 정규 형식 제안
| 종류 | 형식 | 예시 |
|---|---|---|
| account | 채널 접두어 + 계정번호 | NV01, CP02 |
| session | account-YYYYMMDD | NV01-20261130 |
| work | session-Q/P/F회차 | NV01-20261130-P01 |
| execution | work-E회차 | NV01-20261130-P01-E02 |
| request | execution-REQ회차 | NV01-20261130-P01-E02-REQ001 |
| attempt | request-A회차 | NV01-20261130-P01-E02-REQ001-A01 |

- 접두어는 두 자리 ASCII 대문자 제안. CP/NV는 기존 합의 예시이며 신규 채널 확장을 위해 생성기가 실제 채널 목록을 하드코딩하지 않는다. 등록된 접두어/계정인지 확인하는 책임은 계정 등록 계층에 있다. 형식 통과가 등록/권한 검증은 아니다.
- 계정 및 Q/P/F/E/A 번호는 양의 정수, 최소 2자리, REQ는 최소 3자리. 99/999 이후 자리수 확장, 잘림 및 순환 없음. bool/float/문자열 번호의 자동 변환 없음. 정규 표현 외 여분 선행 0, 소문자, 공백, 유니코드 숫자, 경로 구분자는 거부한다.
- 업무일은 호출자가 지정한 KST 업무일(date 객체)이며 유효한 달력 날짜(0001~9999). datetime/현재 날짜 자동 사용 금지. 과거 복구는 기존 날짜 유지. YYYYMMDD를 지역 설정 없이 생성한다.
- Q/P/F만 논리 업무 종류. Q는 Day Start 최초 조회 및 독립 Sync; 내부 조회/페이지/재시도는 새 Q가 아니다. P/F 회차는 각각 독립. 내부 run_no와 별개. F02 허용 여부는 업무 계층에서 결정한다.

## 3. 추적 계층과 충돌 방지
- 기존 원본 예시 `...-Q02_REQ001_A01...`는 E 번호가 없어서 재개 때 요청번호가 초기화되면 이름 충돌 위험이 있다. 새 접미사 제안 `NV01-20261130-Q02-E01-REQ001-A01.json`, `...-E02-REQ001-A01.json`. 서로 다른 E면 서로 다른 파일 추적 코드. 기존 예시의 최종 파일명/구분자 규칙은 CORE-04/05에서 확정한다.
- 논리 업무 재개는 같은 Q/P/F, 새 E. 동일 실행 내 동일 요청 재시도는 같은 REQ, 새 A. 독립 요청(다른 페이지/배치 등)은 별도 REQ를 할당하는 방향. 계정·업무일·종류·회차·실행·요청 부모 범위를 보존한다. 번호 할당 및 재사용 방지 책임은 후속 DB/Workflow에 있다. 형식 생성기는 번호를 발급·예약하지 않는다.
- CORE-01 실제 retry.py는 OperationContext(work_code, execution_code, request_ref, safety)와 AttemptRecord.number를 사용한다. 인증 갱신은 원 요청 request_ref를 공유하며 Safety.AUTH 및 별도 auth_attempts로 구분한다. 원 요청과 인증 갱신에서 A01 등이 겹칠 수 있으므로 단순 request_ref+A로 양쪽을 같은 파일/로그 키로 만들면 안 된다. CORE-04/05 설계에서 별도 요청 식별 또는 인증 전용 추적 영역으로 구분하고 검증한다. 이 단계에서 인증 원본 저장/실제 인증 로깅/CORE-01 수정 없음. 토큰·시크릿 기록 금지.
- 업무번호의 형식만으로 외부 송장 재전송 허용, 주문 귀속, 계정 권한, 작업 종료 또는 실제 유일성을 판단하지 않는다. 통합 실행 상위 ID는 별도 후속 설계.

## 4. 인터페이스 제안
| 함수 | 입력 → 결과 |
|---|---|
| make_account_code | prefix:str, account_no:int → str |
| make_session_code | account_code:str, work_date:date → str |
| make_work_code | session_code:str, kind:WorkKind, number:int → str |
| make_execution_code | work_code:str, number:int → str |
| make_request_code | execution_code:str, number:int → str |
| make_attempt_code | request_code:str, number:int → str |
| parse_identifier | code:str → 불변 IdentifierParts(종류, 계정, 날짜, 업무 종류/회차, 실행/요청/시도 회차) |

WorkKind는 Q/P/F enum. 각 생성기는 부모가 정확한 단계의 정규 식별자인지 확인하고 유효하지 않은 입력을 ValueError(고정 오류 메시지)로 거절한다. parse_identifier는 여섯 단계 모두 지원하며 존재하지 않는 하위 필드는 None. 파싱 후 다시 생성하면 원문과 동일해야 한다. 임의 문자열의 자동 수정/정규화 없음. 실제 I/O, 환경 접근, 현재 날짜 사용, 상태 저장 및 카운터 없음. 세부 타입 이름은 구현 시 명세와 대조하고 변경 기록한다.

## 5. 완료 조건 및 보류
- 테스트 계획의 내부 형식/부모 검증/충돌 사례를 구현 전에 기대값으로 정의. 기존 52개 회귀 테스트와 신규 테스트 모두 실행. 독립검증은 CORE-01~05 통합 시점.
- DB unique(account_code), unique(account, work_date), 업무 종류별 회차, E/REQ/A의 영속성, 락, 번호 재사용 방지, 실패/재개 정책은 CORE-06~09 및 Workflow에서 검증. 파일 충돌 차단/경로 길이/저장 atomicity는 CORE-04, 인증 추적 및 로그는 CORE-05. 실제 데이터가 필요한 영역은 자료 요청 및 검증 전 확정 금지.
- 현재는 상세 설계 및 테스트 계획만 제공. 사용자 검토 후 코드 구현. Windows/독립검증 미실시.

## 6. 구현 결과 및 표시 범위 (2026-11-30)
사용자 명세 수락 후 구현. IdentifierParts 필드는 kind, account_code, prefix, account_no, work_date, work_kind, work_no, execution_no, request_no, attempt_no. IdentifierKind 값은 account/session/work/execution/request/attempt. WorkKind는 Q/P/F. 고정 오류 코드의 ValueError 사용. Python 표준 라이브러리만 사용. Python의 매우 큰 정수 문자열 변환 제한을 변경하지 않는다.

화면별 표시 방향(후속 GUI 설계 제안): 직원은 업무코드까지, 복구 담당자는 E까지, 상세 로그/원본 파일에는 REQ/A까지. 실제 파일명/인증 요청 충돌 구분과 파일 경로 길이 검증은 후속 단계. 현재 구현은 형식만 검증한다.

신규 27개 및 기존 52개 테스트 Linux PASS. Windows 신규 테스트 및 독립검증 미실시. 세부 결과는 CORE_02_RESULT.md 참고.
