# QA-01-R1 개발 측 수정 결과 (F01~F03)

- 기준: logistics_core_project.zip / 0.1.0 / SHA-256 `95cb5592c305bba66883ee90b8b72b9f1195c28080af616058599d45e47baf1d` (감사 원본의 ZIP 해시 일치). Git 커밋 미제공. 사용자 PC의 감사 이후 별도 수정 미확인.
- 독립감사 판정 FAIL 유지. 이번 단계는 개발 측 수정 및 자체 검증이며 독립 재검증이 아니다. CORE-06 차단 유지.
- 범위: F01, F02, F03 수용 및 수정. F04~F07 미수정. 후속 위험 R01~04 및 D01~09는 QA01_REMEDIATION_PLAN.md의 게이트 유지. 반려 없음. 실제 운영 자료, API, CompanyData, 운영 DB 접근 없음. SQLite 테스트는 폐기용 또는 메모리 DB.

## 결함별 변경

| ID | 파일·함수 | 변경 전 | 변경 후 |
|---|---|---|---|
| F01 | retry.py `_run`, `RetryResult` | 성공 콜백 이후 record 실패 시 value 소실 | 성공 value(객체 참조 포함)를 반환하고 BLOCKED/VERIFY_REQUIRED/COMMIT_CHECK_REQUIRED를 별도로 유지; 마지막 attempt.success로 성공 None과 결과 없음 구분. 같은 API를 재실행하지 않음. value는 repr 및 기술 로그에서 제외. |
| F02 | errors.py `classify`, retry.py `_run` | DB 오류 사실 내부가 잘못된 경우 FAILED, 미반영 근거 없는 DB_BUSY도 FAILED | 오류 사실 종류 및 bool 플래그 검증; 잘못된/충돌한 사실이나 명시적으로 확인된 미반영 근거 없는 DB 실패는 COMMIT_CHECK_REQUIRED. 정상 rollback을 입증한 DB_BUSY만 기존 DB_RETRY 정책으로 반복. 외부 변경의 상충하는 확정거절 정보도 VERIFY_REQUIRED. |
| F03 | retry.py `_control`, `_remaining_time`, `_delay`, `_retry_after`, `_run` | 제어 의존성의 예외가 실행 결과 반환을 막음 | 실제 시도 이력을 먼저 확보하고 제어 콜백의 일반 Exception을 제한된 중단 코드로 변환. 시도 이전/이후, 대기 전/후, 인증 갱신 중 이력 유지. Retry-After는 한 시도당 한 번 계산하고 정상 헤더에서 UTC 의존성 오류는 잘못된 헤더로 간주하지 않음. KeyboardInterrupt/SystemExit 전파 유지. |

## 영향 및 계약

- 기존 공개 함수 시그니처와 RetryResult 필드는 유지. 호출자는 status와 attempts[-1].success를 함께 보아야 한다. BLOCKED의 value가 있더라도 업무 진행 허가가 아니다. 조회 데이터는 안전한 복구에 재사용하되 업무 단계 재개 조건 별도 확인.
- DB_RETRY에서 replay_safe=True는 실제 미반영/rollback 입증 후에만 Adapter/DB 실행기가 설정해야 한다. 엔진은 이를 독자적으로 입증할 수 없다. CORE-06 구현 전 실제 DB 계약 및 안전 경로를 설계·검증해야 한다. 잘못된 양성 증거를 주는 호출자, 강제 종료 후 영속 복구 및 다른 스레드 경합은 아직 해결하지 않음.
- 기존 테스트 `test_T21_db_unsafe` 1개는 FAILED → COMMIT_CHECK_REQUIRED로 기대 상태를 강화(호출수 1회 동일). 나머지 기존 테스트 유지. 신규 `test_core_qa01_r1.py` 13개 추가. 신규 테스트 작성 중 SQLite 컨텍스트 종료 전에 연결을 닫아 발생한 테스트 코드 오류를 수정했으며 실제 코드 결함과 구분한다.
- 기존 재시도 상한 및 대기 정책 유지. HTTP-date의 잘못된 시간 공급자 실패는 안전하게 중단. 원본/경로/로그 모듈 변경 없음. 인증정보 자동 탐지·마스킹 추가 없음.

## 실행 결과

Linux Python 3.13.5, `PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 211 PASS (기존 198 + 신규 13), 실패 0, skip 0. 원래 기준 198 PASS 재실행 확인.

감사 원본 `test_qa01_independent.py` 수정 없이 `PYTHONPATH=src python -m unittest discover -s ../audit -p 'test_qa01_independent.py' -v`: 38개 중 29 PASS, 9 FAIL, ERROR 0, skip 0. F01 R08/F18, F02 R04, F03 R09 모두 PASS. 남은 실패: F04/F20(감사 F04), F12(F05), F13(F06), F14(F07), F06(R01), F16(R02), F19(R03), R14(R04). 테스트 명칭의 F번호와 결함 ID 구별 필요. 로그 원본은 함께 제공.

## 다음 단계 / 재검증

- 사용자 PC Windows Python 3.12.10 적용 후 `python -m unittest discover -s tests/unit -p "test_core_*.py" -v` 기대 211 PASS. 실제 PC 반영 및 테스트 미실시. Windows에서 기존 symlink 시험은 권한에 따라 skip 가능, 실제 결과를 보고할 것.
- R2 F04 원본 저장 게시 불확실 및 최초 원인 보존 수정, R3 F05~F07 로그 수정, R4 누적 Windows 회귀 및 합성 환경 통합 검증, R5 동일 기준 독립 재검증 요청서/안전 ZIP 제공. 그전까지 독립 판정 FAIL 유지. 잔존 중요 결함과 후속 위험은 재검증 요청서에 제공하되 감사의 범위/판정을 유도하지 않음.
