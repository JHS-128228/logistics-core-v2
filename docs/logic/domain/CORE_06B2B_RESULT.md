# CORE-06B2B 구현 및 자체 검증 결과

2026-11-30 | 패키지 0.1.0 | Linux PASS | Windows PASS(사용자 보고) | Git 미확인

## 기준선 및 적용
B2A 사용자 Windows 343/343 PASS, 31.345초, Python 3.12.10, 28개 소스 해시 및 1,000회 연결 종료 확인. 제공 B2A 재구성 기준 28/28 SHA-256 일치 확인. 전체 최신 PC/Git은 확인하지 못했다. 사용자 승인 실용성 정책을 기록하고 기존 안전성 계약 유지. B2B는 추가 세분화 없이 구현.

## 변경 내용
- database.py: DbResult.sqlite_code 및 nonapply_confirmed 추가. 실제 SQLite 오류 숫자 코드와 rollback/BEGIN 이전 미반영 증거를 보존. commit 실패는 여전히 UNKNOWN; close/rollback 오류 시 재실행 금지.
- retry.py: DB_RETRY_DELAYS 상수 공유(기존 1,2초 정책 불변).
- operation_store.py: 기존 등록·적용 SQL을 내부 action 메서드로 추출. 기존 single-shot submit/reconcile 보존; 신규 submit_with_retry 및 CycleAttempt/CycleResult. 자동 사이클에 Budget/60초 및 합계 9진입, 등록·적용·대사 각각 최대 3회, 숫자 코드 BUSY/LOCKED 및 미반영 증거 동시 충족 시만 재실행. 기존 대사를 재사용하며 새 예산 생성 없이 동일 ID/계획 유지. 실패/대사/로그 오류 이력을 분리. 취소와 deadline, cleanup/rollback 실패 및 재진입 차단. 재호출은 캐시된 이전 결과로서 신규 대사가 아니다. 명시 inspect는 별도 읽기.
- event_log.py: DB_CYCLE 단일 요약 이벤트 및 한국어 work_view, 단계별 실제 시도 수/최초·마지막 오류/중단 사유/종료 및 rollback 오류 여부. SQLite audit trail은 별개. 로그 실패는 CycleResult.log_error에 별도 보존; DB 재실행/자동 로그 재전송 없음. 기존 EventLog TEST 컨텍스트 재사용(호출자가 이미 신뢰된 합성 로그 경로를 구성할 책임; 임의 경로에 대한 신규 보안 격리를 주장하지 않는다). CompanyData 명칭 및 LIVE 컨텍스트 거부. 운영 연계 미제공.
- tests/unit/test_core_db_retry_cycle.py 신규 24개, scripts/core06b2b_check.py 신규. 기존 343개 시험 원문 변경 없음. 검증 script는 현재 manifest 29개 대상.

## 실행 결과
`PYTHONDONTWRITEBYTECODE=1 python scripts/core06b2b_check.py`: Linux Python 3.13.5, 실제 합성 preflight(원자성, 중복/no-op, 실제 commit 응답 유실 후 대사, BUSY 주입 후 제한 재시도 및 JSONL 생성, 실제 정리)와 전체 367/367 PASS, 실패/오류/skip 0, 29개 manifest 일치, 1000회 연결 종료 시험 포함. 원문 CORE_06B2B_CHECK_LINUX.txt.
`runuser -u nobody -- env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests/unit -p test_core_db_retry_cycle.py -v`: 신규 24/24 PASS. 원문 CORE_06B2B_NONROOT_TESTS.txt.
실제 별도 연결 BEGIN IMMEDIATE 잠금 및 해제, SQL/commit/rollback/close 오류 주입, 동일 작업/동일 예산, 최대 3회, 로그 성공/실패/중단, 파일 실제 정리 및 미해결 상태 보존을 검증했다. 오류주입 이후 시험의 명시적 teardown은 제품 복구 절차가 아니다. 운영 API/DB/CompanyData 접근 없음.

## 제한 및 후속 단계
- Windows B2B 적용/실행 미확인. Windows 결과를 반영한 뒤 CORE-06 전체 완료 조건을 확인하고 CORE-07 진행. QA-02 독립감사 미실시, QA-01 PASS 유지.
- 등록 COMMIT rollback 후 기록 누락은 UNKNOWN 유지; 대사 잠금/실패에는 같은 불확실성에 대한 관측 자동 재시도가 없다. 안전한 정상 복구 일부를 보수적으로 보류하는 제약이다. 합성 예산 60초/9진입은 실제 운영 예산 확정이 아니며 SQL 실행 중 강제 중단도 제공하지 않는다.
- 재시작 attach/영속 실행 예산 및 업무 D 번호 복원, 여러 업무 실행자의 동일 작업 경쟁, thread/process 공유 실행 잠금, 백업 복구 세대, 지속적 로그 이벤트 고유성, R01 원본 논리 키의 경합/복구, 실제 업무/API 스키마 및 운영 경로 연결은 후속 게이트. DB01~44 모든 항목 완료로 표현하지 않는다.
- M04 실제 신규 백업 경로 검증 별도 승인 유지. R/D/V 및 CAN/DATA 일정 유지. 기존 보존 임시 루트는 재사용/삭제하지 않았다.

## Windows 검증 결과 (2026-11-30)
사용자 실행 결과 367/367 PASS, 33.843초, Python 3.12.10, manifest 29/29 및 원자성·중복·no-op·대사·제한 재시도·로그·연결 종료 1000회 검증 성공. 원문 전사 `CORE_06B2B_WINDOWS_EVIDENCE.txt`. 이전 Windows 대기 문구는 당시 이력이다. 개발 측 재구성본 29/29 SHA-256 일치. 이번 코드 수정/테스트 재실행 없음. CORE-06 격리 기반 자체 검증 완료; DB22/23 및 후속 R/D/V와 DB01~44 미검증 조건, QA-02 통합 독립검증 유지. 실제 운영 DB 접근/생성, 실제 데이터 반영, 외부 API 변경 금지.
