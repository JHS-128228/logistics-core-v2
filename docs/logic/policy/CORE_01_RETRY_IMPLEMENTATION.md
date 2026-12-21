# CORE-01 — 오류 분류 및 재시도 상세 구현 명세

기준일: 2026-11-30 | 상태: 사용자 승인 후 구현. 독립검증은 CORE-01~05 통합 시점으로 이관. 아래는 기존 명세 및 구현 경계 기록.
기준선: 누적 ZIP LOGISTICS_NAVER_CUMULATIVE_20261130.zip의 core PROJECT_STATUS, ARCHITECTURE §8, RETRY, ERROR_HANDLING, LOGGING, IDENTIFIER_POLICY 및 pyproject.toml/초기 __init__.py. 사용자 PC import 성공 보고. 실제 Python 버전/Git/최신 PC 파일 해시 미확인.

## 1. 범위와 책임
- 기존 정책 변경 없이 독립 `src/logistics_core/errors.py`, `retry.py`, `tests/unit/test_core_errors.py`, `test_core_retry.py`를 후속 구현한다. 표준 라이브러리 사용 제안. 채널별 Adapter, HTTP 전송, DB, 파일, 로그 저장 구현, 운영 경로/인증 로드 없음.
- errors: 정규화된 오류 사실을 순수 분류. retry: 단일 논리 작업의 호출, 유한 예산, 대기, 시도 결과. Workflow: 영향 범위, 보류/통지, checkpoint, 검증 대상 축소, durable intent, 재개 판단. Adapter: 실제 HTTP 상태/토큰 만료 근거/예외 종류/Retry-After/timeout/원본 참조 제공. HTTP 메서드로 안전성을 판단하지 않는다.
- 정책 엔진은 API/DB를 직접 호출하지 않으며 성공 여부를 HTTP 200만으로 판정하지 않는다. 호출자는 의미상 유효한 성공 또는 실패를 전달한다. 주문 필드/클레임 의미 검증은 제외.

## 2. 제안 인터페이스 (구현 전 검토)
- ErrorFacts: kind, http_status(선택), token_expired_confirmed, retry_after(선택), replay_safe(확인 근거), sanitized_code, raw_ref(선택). 원시 응답/예외 문자열은 자동 출력하지 않는다. 종류와 상태 충돌/불명은 보수적으로 분류.
- ErrorDecision: error_kind, action(RETRY/REFRESH_AUTH/STOP/VERIFY_ONLY/RECONCILE_COMMIT), reason. 업무상 HOLD_ORDER/STOP_CHANNEL/STOP_WORKFLOW는 Workflow가 대상 범위에 따라 결정한다.
- RetryPolicy: READ_RETRY, DETAIL_RETRY, AUTH_RETRY, VERIFY_RETRY, FILE_RETRY, DB_RETRY, EXPORT_RETRY, NO_REPLAY. 고정 횟수는 RETRY.md 기준. 커스텀 정책으로 NO_REPLAY 제한 해제 금지.
- OperationContext: 업무번호, 실행 시도 식별자, 작업/요청/대상 참조, 정책, 작업 안전성(READ/LOCAL_REPLAY_SAFE/EXTERNAL_MUTATION 등). 번호를 파싱하여 권한을 결정하지 않는다. 정책-안전성 불일치는 호출 전 거부.
- AttemptOutcome[T]: 명시적 성공(값 T; None/빈 결과 가능), 또는 실패(ErrorFacts); 원본 참조/성공 및 미확인 대상 참조 선택. 예상치 못한 예외는 안전한 오류코드로 중단, mutation은 결과 불확실로 전환. KeyboardInterrupt/SystemExit는 삼키지 않는다. 복구 기록은 Workflow 책임.
- RetryResult[T]: status(SUCCEEDED/FAILED/BLOCKED/CANCELLED/VERIFY_REQUIRED/COMMIT_CHECK_REQUIRED), value, attempts, last_error, stop_reason, 원본 참조 및 성공/미확인 대상 참조. attempts는 실제 콜백 진입 기준. 시도별 결과를 보존하되 원시 응답/인증값을 반복 복제하지 않는다. partial 업무 결과 판정은 Workflow 책임.
- execute(operation, context, policy, budget, dependencies, refresh_auth=None): operation은 1회 수행 콜백(시도 번호와 남은 시간 전달); dependencies는 monotonic clock, UTC wall clock, sleep/cancel, jitter(0~1초), 안전한 이벤트 기록 수단. 구체 함수 이름/타입은 검토 후 확정. 엔진은 외부 호출 timeout을 강제 종료할 수 없으므로 Adapter가 남은 시간과 전송 timeout을 적용해야 함.

## 3. 분류 기준
| 오류/조건 | 처리 |
|---|---|
| READ 통신 일시 장애/timeout, HTTP 408/500/502/503/504 | RETRY |
| HTTP 429 | RETRY, Retry-After 반영 |
| 확인된 토큰 만료 401 | REFRESH_AUTH, 원 요청 잔여 예산 내 한 번만 |
| 그 외 401, 403, 400, 404, 미정의 HTTP 상태 | STOP; 404 의미 및 영향 범위는 Adapter/Workflow 판단 |
| 일시적 JSON 파싱 오류 | RETRY (읽기 작업만); 명백한 스키마 오류 STOP |
| 지정 ID 누락 | Workflow가 미확인 ID만 전달하고 기존 요청 예산 유지; 정상 상태 변화/중복은 정상 처리 |
| 식별 충돌, 매핑/운임 미등록 | STOP; Workflow 보류/통지, API 재조회 없음 |
| DB_BUSY, 일시 파일 잠금 | 안전한 rollback/재실행 확인 전제 RETRY |
| DB commit 불확실 | RECONCILE_COMMIT; DB 상태 확인 전 재실행 금지 |
| 디스크 부족, 지속 권한 오류, 무결성 오류, 미분류 오류 | STOP |
| 외부 변경 호출 후 결과 미확정 | VERIFY_ONLY; 원 요청 재전송 금지 |

NO_REPLAY는 분류 결과가 일시 오류라도 1회 한도이며, 확인되지 않은 전송 결과는 검증으로 연결한다. 명백히 거절된 요청을 정상 성공으로 표시하지 않는다. 재시도 허용 조건에 replay 안전성 및 남은 예산을 모두 요구한다. 정상 상태 변화 자체를 실패로 분류하지 않는다.

## 4. 정책 및 대기
| 정책 | 총 시도 | 실패 후 대기(초) |
|---|---:|---|
| READ_RETRY / DETAIL_RETRY(취소/반품 포함) | 2 | 1 + jitter(0~1) |
| AUTH_RETRY | 3 | 1,2 |
| VERIFY_RETRY | 5 | 1,2,4,8 |
| FILE_RETRY / DB_RETRY / EXPORT_RETRY | 3 | 1,2 |
| NO_REPLAY | 1 | 없음 |
- 429 유효 Retry-After(비음수 정수 초 또는 HTTP-date)는 기본 대기와 비교해 큰 값 사용. 과거 날짜는 0으로 처리 제안, 잘못된 값은 기본 대기 및 진단 기록 제안. 60초 초과는 보류; 60초로 잘라 재호출 금지. 실제 채널별 제한 정책은 Adapter 적용. 마지막 실패 후 대기 없음.
- monotonic 시간 기준으로 상위 deadline 및 호출 상한 확인. 시도 전 및 대기 전/후 확인; 대기 후 남은 시간이 0 이하이면 호출 없음. 전체 실행 상한 및 호출 timeout의 실제 숫자는 채널/Workflow별 미확정. CORE-01은 명시적으로 전달된 유한 예산을 적용하는 일반 기능만 구현 대상으로 하고 임의 운영 기본값을 두지 않는다. 네트워크 예산은 실제 호출, 로컬 작업은 로컬 시도와 별도 집계. 예산 단위/동시성은 실행 계층에서 검증.
- 중첩 retry 금지. 토큰 갱신은 명시적 예외이며 AUTH_RETRY 별도 최대3 + 동일 요청 복구 1회 + 상위 공유 예산. 잔여 원 요청 예산 없으면 갱신도 하지 않음. 갱신 실패/취소 시 원 요청 재실행 금지. 성공해도 원 요청 재호출은 원래 시도 예산 소비. 실제 토큰 취득/저장 없음.
- VERIFY_RETRY는 논리 검증 시도 최대5; 각 검증 호출에 READ_RETRY 중첩 금지. 미확인 대상만 다음 작업에 전달(Workflow 책임). 여러 페이지/배치의 HTTP 상한은 상위에서 별도 설정. 동일 성공 대상 반복 금지. 명백한 불일치 즉시 보류. 재개 시 새 검증 사이클 허용 기준 미확정.

## 5. 실행 순서
1. 정책/안전성/예산 유효성 검사. 취소/시간/호출 예산 검사. 실행 전 실패는 실제 시도 0.
2. 1회 작업 수행, 시도 결과 보존. 성공이면 즉시 종료. 반환이 명시적 실패면 오류 분류. 예외의 실제 안전성 미확인은 중단. NO_REPLAY 또는 commit 불확실은 재실행 없이 별도 결과 반환.
3. 잔여 시도/공유 예산 확인. 확인된 토큰 만료만 명시적 갱신 경로. 일시 오류이면 대기시간 계산. 대기 중 취소 가능; 대기 후 다시 시간/예산 확인. 같은 논리 작업만 반복.
4. 종료 원인/최종 오류/시도별 결과 반환. 자동 복구 성공도 이전 실패 기록 보존. 로그 기록 실패가 외부 변경 재전송을 유발하지 않음. 필수 감사기록 실패 시 신규 mutation 금지(Workflow 사전조건). 상세 로그 저장/복구 정책은 CORE-05에서 확정.
- API 성공 후 파일 저장 실패: RAM의 동일 자료로 FILE_RETRY만 적용. DB/백업/Excel 동일 원칙. operation 콜백 내부에 별도 retry 또는 다른 단계의 재실행 금지. CORE-01은 독립 경계를 제공하며 Adapter/Workflow 검증에서 실제 위반 여부 확인.

## 6. 구현 완료 조건 및 제외
- `unittest` 및 mock, 가짜 clock/sleep/jitter, 합성 오류 코드로 테스트. 실제 네트워크, 운영 DB, 운영 파일/인증 불필요. 테스트 기대값은 CORE_01_TEST_PLAN.md 참고. 실제 API의 필드 의미/반영 여부/업무 완료는 이 테스트로 보장되지 않음.
- 실행 명령 제안: `python -m unittest discover -s tests/unit -p "test_core_*.py" -v` (editable install 환경). 실제 Python 버전/호환 확인, 개발 테스트, 독립검증, Windows 테스트를 별도 기록한다.
- 사용자 검토 및 중요 설계 독립검증 전 구현하지 않는다. 구체 타입/운영 호출시간/검증 배치/재개 허용 규칙은 후속 결정. 이 문서는 설계이며 소스/테스트 코드 작성 또는 운영 변경을 포함하지 않는다.

## 7. 구현 시점 합의 및 세부 결정 (2026-11-30)
- 사용자 승인에 따라 이번 모듈의 구현 전 별도 독립검증을 생략하고 CORE-01~05 통합 독립검증을 수행한다. §6의 이전 검토 대기 문구는 본 절로 대체한다.
- 실제 인터페이스는 errors.py의 ErrorKind/Safety/Action/ErrorFacts/ErrorDecision/classify, retry.py의 RetryPolicy/Budget/OperationContext/AttemptOutcome/AttemptRecord/RetryResult/Dependencies/execute. 정규화된 enum과 고정 reason 코드만 사용(임의 sanitized_code 입력은 채택하지 않음). HTTP 오류는 HTTP kind + status로 전달. 명확한 외부 변경 거절은 Adapter가 입증한 definitive_rejection=True인 지정 4xx에만 적용. 그 외 변경 결과는 VERIFY_REQUIRED. DB 예기치 않은 예외/잘못된 반환은 COMMIT_CHECK_REQUIRED.
- 작업 안전성 AUTH를 별도로 구분한다. 상위 Budget에 네트워크 및 로컬 콜백 진입 잔여량과 monotonic deadline을 명시한다. 인증 갱신은 같은 예산에서 원 요청 1회분을 예약하고 최대 3회. 동일 동기 실행 문맥의 execute 중첩을 차단한다. 실제 transport 호출·멀티 페이지 및 배치·프로세스 간 제약은 후속 검증.
- record 콜백은 선택 사항이며 영속 로그는 CORE-05 및 Workflow 책임. 기록 실패 시 재호출하지 않는다. 성공 자료/원본 참조는 필요할 때 명시적으로 전달하며 원시 예외 메시지는 결과에 넣지 않는다. 기본 wait는 sleep, 즉시 취소가 필요한 실행 계층은 취소 가능한 wait와 cancelled 콜백을 함께 제공해야 한다.
- 운영 호출 상한 및 timeout 값은 지정하지 않았다. 후속 모듈의 실제 데이터 의미 및 업무 상태 판단은 보류. 구현과 테스트 결과는 CORE_01_RESULT.md 참조.
