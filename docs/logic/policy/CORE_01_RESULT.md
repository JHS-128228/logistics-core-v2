# CORE-01 — 구현 인계 및 자체 검증 기록

기준일 2026-11-30. 기준선: 누적 ZIP 및 CORE-01 SPEC ZIP. Git 커밋 미확인. 사용자 PC 패키지 import 성공 보고, 이번 패치 적용 및 Windows 테스트 미실시.

## 변경 범위
- 신규 errors.py: 순수 오류 분류. HTTP 오류는 `ErrorFacts(ErrorKind.HTTP, http_status=...)` 형태. 인증 만료·안전 재실행·명확한 거절은 호출자가 실제 근거를 제공한다. `ErrorDecision` 고정 코드만 결과에 포함하며 원시 예외를 기록하지 않는다.
- 신규 retry.py: `execute(operation, context, policy, budget, dependencies=None, refresh_auth=None)`; 콜백은 `(number, remaining_seconds)`를 받아 `AttemptOutcome.ok(value)` 또는 `AttemptOutcome.fail(ErrorFacts(...))` 반환. `None`이나 빈 목록도 명시적 성공 가능. OperationContext는 업무/실행/요청 참조 및 안전성. 식별번호 생성은 CORE-02 책임. `RetryResult`의 `attempts`는 본 작업, `auth_attempts`는 갱신 시도. 마지막 오류 및 시도별 원본/대상 참조 보존. `SUCCEEDED`는 작업의 성공 보고이지 전체 업무 완료가 아님.
- 고정 정책 enum으로 호출 횟수 우회 방지. 읽기 2, 인증 3, 검증 5, 로컬 3, 실제 변경 1. `Budget(deadline, network_remaining, local_remaining)`을 순차 실행에서 공유. deadline은 `Dependencies.monotonic`과 같은 시간축. 횟수 단위는 콜백 진입. 외부 HTTP 전송의 timeout은 남은 시간 이내로 Adapter가 적용해야 함. 예산은 단일 실행 스레드 소유, 변경 금지(엔진 내부 소비 제외). 실제 다중 HTTP 배치의 호출 예산은 별도 구현 대상.
- Retry-After 60초 초과는 BLOCKED. 유효한 초/HTTP-date 적용. 잘못된 값은 기본 대기 및 고정 진단 코드. 확인된 만료의 갱신은 원 요청 잔여량 및 공유 예산 확인. 중첩 실행은 동기 실행 문맥에서 차단. 다른 스레드/직접 transport 내부의 반복/새 execute 호출은 후속 책임 경계에서 차단 필요.
- `Dependencies`로 clock, sleep/wait, cancellation, jitter, 선택적 기록 콜백 주입. 즉시 대기 취소는 실행 계층에서 cancellation-aware wait(예: Event.wait)와 cancelled를 제공. 기본 sleep은 대기 종료 시 취소 확인. 의도적 중단(KeyboardInterrupt/SystemExit)은 전파. 콜백/의존성은 신뢰된 내부 코드로서 안전한 입력 및 timeout 계약을 지켜야 한다.
- 외부 변경의 자동 재전송은 단일 execute에서 0회. 다른 execute나 프로세스 재시작까지 동일 intent 중복 방지하는 durable intent/잠금은 아직 미구현. 불명확한 DB commit은 상태 확인 후 별도 판단. 기록 콜백은 영속 감사기록이 아님. 실제 외부 요청 전 intent 영속화는 후속 Workflow 책임.
- 실제 사용자 데이터, 인증정보, 네트워크, 운영 DB/경로 사용 없음. 기존 네이버/쿠팡 변경 없음. 표준 라이브러리만 사용. 패키지 0.1.0 유지(아직 개발 중).

## 자체 테스트
Linux Python 3.13.5, `PYTHONPATH=src python -m unittest discover -s tests/unit -p "test_core_*.py" -v`.
52개 통과 / 실패 0 / 오류 0 / skip 0. 실제 로그 CORE_01_TEST_RESULT.txt. 테스트는 mock 및 가짜 시계만 사용. T31~34 통합 기능은 미구현, 모의 경계만 확인했다.

## Windows 검증 명령
기존 editable install 상태에서:

```cmd
cd /d "%USERPROFILE%\development\logistics_core_project"
.venv\Scripts\activate
python --version
python -m unittest discover -s tests/unit -p "test_core_*.py" -v
```

신규 4개 Python 파일과 명세/상태 문서만 패치한다. 기존 문서를 로컬 수정했으면 비교 후 적용한다. 운영 프로그램에는 아직 연결하지 않는다. 자체 테스트와 독립검증을 구분한다. 독립검증은 CORE-01~05 통합 시점으로 이관(사용자 합의). 후속 CORE-02 식별번호 설계 및 구현.
