# QA-02 — CORE-06~08 설계·구현 통합 독립감사 요청

- 기준일 2026-11-30 / package logistics-core 0.1.0 (개발 중) / 단계 CORE-08 + M04.
- 감사 대상: 첨부 QA-02 기준 소스 ZIP. 개발 측이 기존 제공 ZIP 및 후속 패치로 재구성한 소스이며 최신 PC 전체 ZIP/Git commit은 미확인. `CORE_08_SOURCE_SHA256.json`의 제품/테스트/설정 33개가 사용자 제출 Windows 결과와 대응하고 재구성본에서도 일치한다. `QA02_PACKAGE_SHA256.json`은 이 인계본의 개별 파일 해시(자기 자신 제외). 이전 D07의 wheel은 구 버전이므로 제외; 과거 D07 Windows 설치 실행 원문은 개발 측에 미제공(감사팀 이전 검증 이력 참조). 구 버전용 검증 스크립트는 역사적 자료이며 현 버전 기준 검사에는 core08_check를 사용한다.
- QA-01-R3 PASS 및 종결, F01~F10 독립 해결 확인(당시 범위). 최소 독립 설계 검토 CONDITIONAL_PASS의 M01~04 계약 반영 및 사용자 격리 개발 승인 후 연속 개발. 별도 정식 설계 재감사 대신 이번 통합감사에서 검토. 본 요청은 감사 판정을 유도하거나 범위를 제한하지 않는다.

## 확정 범위 및 변경
- CORE-06A: database.py, _db_boundary.py, _db_windows_boundary.py: 격리 루트, SQLite 연결/커서 수명 및 오류 보존. OWNER_RIGHTS 조건부 허용 수정 포함.
- CORE-06B1/B2A/B2B: operation_store.py, database.py, retry.py, event_log.py: 영속 등록, 동결 계획 digest, 업무·audit·반영 증거 동일 txn, commit 대사, 제한적 DB_RETRY, 공유 예산, 로그/업무 결과 분리.
- CORE-07: account_gate.py 및 retry/raw_store/database/operation_store 관련 변경(정확한 파일·함수와 범위는 CORE_07_RESULT.md 참조). 계정별 잠금, 스레드/프로세스 경합, 동일 요청 원본 claim, DB 경쟁.
- CORE-08: backup.py, _db_boundary.py, database.py, operation_store.py: SQLite backup API, 무결성·manifest, 별도 비활성 복원 후보, identity/generation, 실패 보존. M04는 scripts/core08_m04_check.py만 추가한 별도 경로 기술 검증.
- 계약: docs/qa/CORE_06_MINIMUM_SAFETY_CONTRACT.md (S01~06, M01~04), docs/logic/domain/CORE_06_DB_CONTRACT.md, CORE_06_DB_TEST_PLAN.md(DB01~44), CORE_07_CONTRACT.md, CORE_08_CONTRACT.md. 상세 변경과 결과는 각 CORE_*_RESULT.md 및 PROJECT_STATUS.md. 실용성 기준은 docs/logic/policy/DEVELOPMENT_POLICY.md. 기존 쿠팡 이관/변경은 범위 밖.

## 개발 자체 검증 및 실행 환경
| 단계 | Windows 사용자 제출 PASS | 검사 파일 | 주요 내용 |
|---|---:|---:|---|
| CORE-06A | 293 | 25 | ACL/실제 연결·종료 |
| CORE-06B1 | 318 | 27 | 원자적 반영/중복/no-op |
| CORE-06B2A | 343 | 28 | commit 대사 |
| CORE-06B2B | 367 | 29 | 재시도/로그 |
| CORE-07 | 384 | 31 | 계정/프로세스/스레드/원본/DB 경쟁 |
| CORE-08 | 403 | 33 | 백업/복원 후보/정리 |
| M04 | 별도 probe 성공 | 33 | 실제 지정 경로 합성 백업 복사/검증/정리 |
Windows Python 3.12.10, 최종 403 tests 45.460s, 연결 종료 1000회. 증거는 docs/logic/domain/*WINDOWS_EVIDENCE.txt. 개발 측 재구성 인계본 Linux Python 3.13.5 `PYTHONDONTWRITEBYTECODE=1 python scripts/core08_check.py` 403/403 PASS, 7.003s, 0 실패/오류/skip, 1000회 연결 종료, 운영 접근/API 0. 독립감사 결과 아님. Linux 기본 명령 `PYTHONPATH=src python -m unittest discover -s tests/unit -p "test_core_*.py" -v`; Windows `python scripts\core08_check.py`. M04는 실제 지정 경로에 I/O하는 사용자 승인 전용 도구: 독립감사 환경에서는 실제 운영 경로 실행 금지, 합성 경로에서 검토·재현 가능. 기존 백업/운영 DB/API/인증자료 제공·접근 불필요 및 금지. Windows 직접 실행 환경이 없으면 사용자 증거 검토와 합성 검증을 구분하여 보고.

## 독립검증 요청
S/M 계약, DB01~44, CORE-07/08 사전 기대 결과를 참조하여 독립적으로 검토 및 테스트한다. 원자성, idempotency, 불확실 commit/rollback, cleanup 보류, 재시도 예산(단계별 3/총 9, 합성 60초), SQLite 자원 관리와 Windows 실제 파일 잠금, 경로/ACL/reparse/race, 실제 프로세스 동시 실행, backup/restore 검증, 로그 계약 및 회귀를 포함한다. 운영 자료 없이 합성 데이터/격리 DB를 사용한다. 개발 테스트를 유일한 정답으로 삼지 말고 독립 시나리오와 기대값을 정한다. 예외·오류 주입과 실제 OS/SQLite 검증을 적절히 조합한다.

## 알려진 잔존 및 검증 경계
- R01: 신규 프로세스 원본 경합 PASS, 기존 독립 시험 FAIL(개발 측 설명: 동시 게시 진입 전제 변경). R02 중복 사건은 CORE-09 대상. R03 경로 교체로 루트 밖 파일 게시 가능성 미해결, 성공 오판은 부분 완화. R04 기존 독립 시험 개발 재실행 PASS, 실제 adapter/workflow 연계 대기. CORE-07 최초 감사 원본 재실행 35/38(3 FAIL)로 기록, 이번 CORE-08에서 해당 독립 시험은 새로 재실행하지 않음. 독립 판단과 해결 시점 재평가 요청.
- DB22/23/43 등 전체 계획 완료 주장 없음. 독립 프로세스의 공통 DB attach 및 영속 예산/재시작 복구, 영속 번호/로그 사건 관리, 실제 업무 연결 및 복원 후보 활성화/외부 상태 대사는 후속 단계. 프로그램 자체의 운영 백업 경로 연결·카탈로그·보존/스케줄·실제 데이터 규모 성능 미검증. M04는 실제 경로 합성 복사 시험만 완료. 경로 방어의 위협 모델은 신뢰된 동일 사용자/관리자 전제, 악의적 동일 사용자 완전 격리 주장 없음.
- D/V 계열 검증 의무, CAN-01~16, 실제 네이버·쿠팡 자료 및 ProductsDB 구조 검증, DATA-01~04 로드맵 유지. 실운영 DB 생성/접근/교체, 실제 데이터 반영, 외부 API 변경, 기존 프로그램 이관 및 배포는 별도 검증·승인 전 금지.
- 실용성 평가: 사내 물류 목적에 비례한 위험 통제인지, ACL/경로 방어 및 중첩 추상화·재시도 제어·테스트/문서 복잡성·실제 처리량·유지보수 비용을 검토하고 더 단순한 대안이 있으면 제시한다. 안전성 계약을 임의 완화하지 않되 비용 대비 효과를 평가한다. 추가 직원 클릭, 불필요한 GET, 중복 승인 등 업무 부담도 검토한다. 실제 성능 미측정은 구분한다.

## 요청 결과
검증 대상 ZIP SHA-256/환경 및 독립 시험 결과, 결함별 심각도·근거·재현·업무 영향·권장 수정, 차단 여부와 단계별 후속 게이트, 유지보수/복잡성 개선 권고, QA-02 최종 판정 및 CORE-09 착수 가능 여부를 독립적으로 제시한다. 새로운 결함이나 추가 시나리오도 자유롭게 검토한다. 개발 측 자체 검증 성공은 독립검증 완료가 아니다. 실제 운영 승인이나 이후 업무 알고리즘 정확성 검증과 분리한다.
