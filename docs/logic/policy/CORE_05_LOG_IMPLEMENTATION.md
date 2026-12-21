# CORE-05 — 공통 로그 상세 구현 명세 (검토안)
기준일 2026-11-30. CORE-04 Windows PASS 사용자 보고 기준. 신규 구현 결정은 사용자 검토 대상. CORE-01~05 통합 독립검증 일정 유지.

## 목적 및 범위
LOGGING.md, DATA_HANDLING.md, IDENTIFIER_POLICY.md, RETRY.md를 적용한다. 기존 프로그램의 이전/전환/동기화 없음. 운영 자료, 인증정보, DB 및 API 접근 없이 실행 이력 기록 모듈만 구현한다. 신규 `src/logistics_core/event_log.py`, `tests/unit/test_core_event_log.py`, `scripts/core05_check_logging.py` 제안. 기존 모듈의 공개 계약은 보존한다. 실제 채널별 필드/상태 판단, Workflow, GUI, DB 감사 테이블, 웹/Excel 수집은 이번 범위 밖이다.

## 기록 계약 (제안)
- 하나의 실행에 하나의 UTF-8 JSON Lines 파일: `data/logistics/logs/YYYYMMDD/NV01/Q01-E01.jsonl`. 업무일은 실행 식별자에서 추출, 실제 발생 시각은 timezone-aware UTC ISO 8601, 복구 E02는 별도 파일. 현재 연결된 logs leaf만 사용하고 기존 프로그램 로그 경로는 사용하지 않는다. LIVE는 PathLayout.connect_live 필요; TEST는 명시 임시 루트. 상위/하위 링크·reparse/경계/길이 검사, 승인 leaf 아래 하위 폴더만 생성. CWD 비의존.
- 종류 EXECUTION, API, RETRY, STORAGE, ERROR, AUDIT; 수준 INFO/WARNING/ERROR. 공통 필드 schema_version, event_seq, occurred_at, channel, work_code, execution_code, category, level, event_code, outcome. 내부 계정/Session/Run 식별자는 검증 가능한 경우에만 기록. 미관측 값은 null 또는 명시 UNKNOWN; 0, false, SUCCESS로 추정하지 않는다. 시간과 일련번호는 별개이며 event_seq는 파일 내 순번(영속 업무 회차가 아님).
- 사건별 명시 필드만 허용. API: request_code, attempt_no, role, 등록된 operation_code, method, http_status, api_code(안전한 코드 추출 계약 검증 후), elapsed_ms, page_no, 시도/최대 시도(정책에서 확인된 경우), 원본 참조. RETRY: policy, safety, error_kind, action, reason, delay, diagnostic. STORAGE: StoredResponse 참조, byte_count, sha256, received_at, stored_at, disposition, 저장 상태/경고. ERROR: 정해진 단계/오류코드와 안전한 내부 대상 참조. AUDIT: 사건 종류, 대상/검증 근거 참조, 상태 및 DB 반영 여부(실제 공급자가 확인한 경우). 원시 예외, 헤더, 토큰, body, 임의 payload/dict 및 자유형 메모를 그대로 직렬화하지 않는다. 실제 주문 식별자 형식은 V01 확인 후 별도 필드 계약 확정; 고객 주소/전화번호는 일반 로그에 복제하지 않는다. 실제 주문 원본의 개인정보 자동 탐지·마스킹은 개발 범위 제외. 인증 응답은 purpose에 따라 저장 제외; 오류 본문에 비밀값 포함 여부는 해당 Adapter 계약 검증, 불명확하면 원문 기록 금지. 실제 로그는 외부 전달 금지.
- 조회 수신, 원본 저장, DB 반영, 외부 변경 의도/전송/검증 결과를 서로 다른 사건으로 보존. API HTTP 200 또는 retry SUCCEEDED를 업무 전체 완료로 자동 승격하지 않는다. 미확정 외부 변경은 VERIFY_REQUIRED, 불확실 commit은 COMMIT_CHECK_REQUIRED 그대로 기록. 감사 기록 모듈만으로 실제 외부 작업의 영속적 intent, DB 반영 증명 또는 복구 완료를 보장하지 않는다.

## 기존 소스 연계 및 확인된 제한
- retry.py의 AttemptRecord에는 context, policy, number, success, decision, raw_ref, verified_refs, unresolved_refs, delay, diagnostic만 있다. HTTP status, API operation/method, page, 실제 elapsed, 발생 시각은 이 객체에 없으므로 임의 복원하지 않는다. 별도 명시적 사건 입력으로 제공한다. reason/diagnostic은 기존 모듈의 고정 코드만 허용; 외부 자유 문자열은 별도 안전 계약 전 제외. raw_ref와 target refs는 무조건 신뢰하지 않고 내부 형식/범위를 검증한다.
- 인증 갱신 _run은 부모 request_ref를 공유하고 number가 다시 1부터 시작한다. 로그에서는 role=AUTH_REFRESH와 policy=AUTH_RETRY/Safety.AUTH를 일반 요청의 role=REQUEST와 구별한다. 로그 event_seq도 독립적으로 증가. 인증 응답 원본은 생성하지 않는다. 실제 HTTP 호출별 식별자 및 다중 요청 계수는 Adapter 검증 시 확정. 기록 중복 방지를 위해 같은 AttemptRecord를 callback과 RetryResult 후처리로 동시에 기록하지 않는다.
- raw_store.StorageResult.success는 retry.status 기준, stored는 published_response. 기록 실패로 BLOCKED이면서 stored가 존재할 수 있으므로 두 값을 독립 기록. StoredResponse의 relative_path와 attempt_code를 layout 및 실행 계층과 일치 확인; sha256/byte_count/disposition은 제공된 값만 기록. 로그 목적으로 원본을 다시 읽지 않는다.
- Dependencies.record는 execute 내부에서 호출되며, execute는 중첩 재시도를 차단한다. callback 안에서 FILE_RETRY execute 재호출 금지. 콜백 방식은 단일 기록 시도; 실패하면 예외를 호출자에게 전달해 기존 ATTEMPT_RECORD_FAILED/VERIFY_REQUIRED/COMMIT_CHECK_REQUIRED 처리를 유지한다. 독립 로그 쓰기는 FILE_RETRY(최대 3회, 1/2초) 범위에서 안전한 실패만 재시도. API나 이미 완료된 작업을 다시 실행하지 않는다. 콜백 연결 시 실제 호출과 저장을 중첩 execute하지 않는 기존 제약 유지.

## 저장 및 오류 처리
- 실행별 신규 파일을 배타 생성하고 단일 writer만 사용한다. 기존 E 파일 열기/덮어쓰기/이어쓰기 금지. 새 실행 번호 배정은 CORE-09에서 영속적으로 관리; 이번에는 호출자가 제공한 번호만 검증. log event를 직렬화한 bytes(한 줄 + newline)로 쓰고 flush/fsync 후 성공 반환. 기록 실패가 업무 성공으로 둔갑하지 않도록 상태와 실패 코드 반환/예외 처리.
- 재시도는 파일에 바이트가 기록되지 않았음이 확인된 단계만 허용. append/flush/fsync 이후 결과 불명확 시 무조건 반복하지 않고 writer를 차단, 불완전한 tail을 포함한 증거를 보존. 동일 사건이 실제로 기록됐더라도 fsync 실패를 영속 성공으로 표시하지 않는다. 자동 truncate/삭제/다른 경로 fallback 금지. 로그 자체의 장애는 재귀 로그 없이 호출자에 전달하고 향후 GUI/CLI에 통지. 새 파일에서의 복구 및 기록 대사는 CORE-09, 다중 프로세스/경합은 CORE-07 및 CORE-09에서 검증.
- 조회/일반 작업의 필수 기록 실패 시 해당 실행 BLOCKED. 외부 변경 이후 기록 실패는 외부 변경 재전송 금지 및 읽기 검증 필요; DB commit 이후 기록 실패도 commit 확인 우선. 실제 intent의 DB 영속화는 CORE-06/09 및 채널 변경 Workflow 구현 전 필수; JSONL은 운영 DB의 대체물이 아니다. 전원 차단 후 모든 기록의 영속성을 보증하지 않는다.

## 완료 조건 및 후속 게이트
1. 기존 160개 회귀 및 신규 격리 단위 테스트 PASS. 기존 코드를 변경해야 할 경우 이유/범위 명시. Linux와 Windows 결과 구분.
2. Windows Python 3.12.10에서 실제 승인 logs 경로에 고유 합성 실행 코드(기존 경로 존재시 충돌 차단)로 실제 기록/읽기/순서/원본 참조/실패 주입/충돌/정리 검증. 테스트 자신이 만든 파일/빈 폴더만 정리. 원본 주문/실제 DB/인증정보/API 사용 없음. 예상 진단 LOG_STORAGE_VERIFIED. 이 조건 통과 전 CORE-05 완료 또는 QA-01 착수 금지.
3. QA-01: 사용자 PC 최신 안전 ZIP(소스/테스트/문서/패키지 설정만, .venv/.git/cache/운영 자료 제외)을 요청해 CORE-01~05와 03A 독립검증. Git commit 확인 가능 시 기록. 중요 결함 해결 및 재검증 후 CORE-06 진행.
4. CORE-07 동시 파일/실행 경합, CORE-09 영속 번호/중단·고아 기록 복구; 실제 채널 Adapter 전에 요청별 안전한 API 코드/식별자/인증 응답 분류 검증. 실제 주문 저장 및 운영 시작 전 보존 기간/ACL/용량/삭제 정책 자료 요청 및 확정. 자동삭제 이번 범위 제외. V01~06/V07-B 유지.

## 승인 및 구현 보완 (2026-11-30)
사용자 승인으로 업무 실행 기록/기술 로그/DB 감사 기록을 분리한다. 실제 구현은 event_log.py의 EventLog와 work_view(row)이다. 명시적 실행·API·오류·저장·재시도·진단 감사 사건만 허용; 자유형 payload 금지. DEBUG와 CRITICAL 추가. 기존 raw_store의 경로 검사 헬퍼를 재사용한다. log 파일 신규 생성은 1회, 독립 append에서 budget 제공 시 FILE_RETRY, append 전 일시적 open 오류만 재시도. callback 경로는 단일 쓰기. 실제 재시도가 확정되지 않은 대기값은 대기 설정으로만 표시. 인증 시도 role 분리, 로컬 저장 시도는 attempt ID 참조. DB와 다른 로컬 작업의 식별자 계약은 해당 단계에서 검증. API 코드 및 실제 주문 식별자, 소요시간 측정 공급자, 최종 RetryResult와 Workflow 전체 결과 연계는 후속 Adapter/Workflow 검증 대상. work_view는 신뢰된 EventLog 반환 사건의 순수 변환이며 파일 조회 UI나 DB 감사 기록은 아직 구현하지 않는다.

## QA01-R3 계약 보완 (2026-11-30)
- work_view: 저장 오류코드별 원인/조치, 미확인 원인과 안전한 조치 표시. 게시 불확실 및 기록 실패 시 이미 발생한 업무 재호출 금지. 권한/용량 원인을 관측 없이 단정하지 않음.
- OperationContext.auth_parent_ref는 내부 갱신에서만 설정. execute 외부 호출은 값이 없는 문맥만 허용. 기술 기록의 role=AUTH(독립 인증), AUTH_REFRESH(부모 요청 갱신), REQUEST/LOCAL 구분; 갱신 시 auth_parent_ref 기록. 동일 실행 내 기술 시도 구분은 request_ref+role+attempt_no; 실제 HTTP 호출 ID 영속 할당 및 중복 방지는 Adapter/CORE-09 계약에서 검증. 인증 원문 저장 금지 유지.
- LogError: retry_status, stop_reason, first_io_code, last_io_code, attempt_count, append_uncertain. 예산/횟수/기한/취소 등 제어 중단은 code=stop_reason; 결정적 I/O 실패는 기존 code 유지. 문자열에도 마지막 I/O 코드 보존. 자동 재기록 허용을 의미하지 않음. 독립 append의 재시도 정책 횟수 그대로. callback 경로 단일 쓰기 유지.


## QA-01 F08/F09 계약 보완 (2026-11-30)
StorageResult는 기존 error_code와 별도로 최초·마지막 실제 저장 실패 코드를 보존(미발생/미관측 null). EventLog.storage는 retry.stop_reason과 시도 기록 수를 retry_stop_reason/attempt_count에, 최초·마지막 실패를 first_storage_error_code/last_storage_error_code에 기록한다. 기존 schema_version=1 필드 의미 유지, 추가 필드만 허용. 제어 오류코드는 retry 모듈의 고정 계약을 공유하며 미등록 임의 문자열은 거부. Work Log는 중단 원인과 기존 오류를 구별하되 게시 불확실·확정 게시 후 기록 실패의 재실행 금지 원칙 유지. 실제 저장 알고리즘·재시도 횟수 변경 없음.
