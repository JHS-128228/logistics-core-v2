# QA-03-R1 독립 재검증 — 개발 측 검토

2026-12-01 / 0.1.0 / 감사 대상 ZIP SHA-256 `cb85a8bb8f2251b80119e8a80ca7722664ad15b013db023d02a25b3ab2f0e9ad` (감사 보고서 기재값; 해당 ZIP 자체는 미제공).

## 증거 확인
기존 프로젝트 ZIP + R1 수정 패치 + Windows 문서 패치의 재구성본과 감사 `source_sha256.txt` 271/271 일치. 원본 감사 ZIP의 컨테이너 해시나 사용자 PC Git은 확인하지 못함. 독립 신규 시험 원본 8개를 Linux Python 3.13.5 일반 사용자 nobody, PYTHONPATH=재구성본/src, 합성 폐기 DB 환경에서 직접 재실행: 7 PASS, L07 FAIL, 종료코드 1. `QA03_R1_DEVELOPMENT_REPLAY.txt` 참조. 기존 525개와 이전 독립 99개는 이번 개발 검토에서 재실행하지 않음; 감사자가 각각 525/525, 96/99를 실행함. 기존 실패 3건은 R01/R02/R03의 기존 직접 호출 위험. 감사 판정 CONDITIONAL_PASS, QA-01/QA-02 기존 종결 유지.

## 결함 판단
- F01 HIGH: VERIFIED 수용. cleanup 삭제 경계의 이력 검증 및 보존 확인. 재수정 불필요.
- F02 HIGH: VERIFIED 수용. PARTIAL/FAILED의 기존 예약 증거 저장과 신규 요청 예약 분리 유지.
- F03 MEDIUM: VERIFIED 수용. 신규/기존 로그와 영속 예약 관계 검증 유지.
- F04 MEDIUM/P2 OPEN: 수용. L07에서 history가 BACKUP_WORKFLOW_EVIDENCE_MISMATCH를 반환한 뒤 신규 요청 예약 1건이 기록됨(기대 0). `workflow_runtime.py:WorkflowRuntime.history` 360–383, `_ManagedStore._command` 145–181, `rollover_view`, `backup`; `workflow_recovery.py:_validate_history`; `workflow_store.py:_guard` 117–119; `workflow_artifacts.py:_run` 145–157, `reserve_attempt` 208–233. 확인된 무결성 오류가 공통 쓰기 차단으로 전달되지 않는 것이 원인. 실제 HTTP 요청·운영 피해 없음. 감사자는 최초 버전에서도 동일 실패를 재현했으므로 신규 회귀로 분류하지 않음.

## F04 수정 제안 (미구현)
기존 이력 검증 경계에서 명확히 확인된 정합성 오류를 기존 신규 쓰기 차단 정책에 전달한다. history/관리형 command/rollover/backup 등 검출 경로 및 재접속 검증을 검토한다. 일반적인 미완료, 일시 오류 및 커밋 불확실성과 확정된 이력 손상을 구분하고 진단 읽기 및 기존 예약의 수신 증거 보존 규칙을 별도로 검토한다. 기존 `_integrity_hold`의 전역 쓰기 차단을 무조건 모든 실패에 적용하지 않는다. 정상 요청마다 추가 전수 검사하거나 새 상태 머신/DDL을 추가하지 않는 방향. 실제 변경 파일과 세부 방법은 구현 단계에서 결정. L07, 기존 525개, 독립 신규 8개, 관련 과거 감사 및 추가 경계/재접속/증거 보존 회귀 시험 수행 후 제한 범위 QA-03-R2 독립 재검증 요청. F04는 격리 DATA-01 비차단이나 실제 업무 요청 Adapter 연동 전 수정·독립 검증 필수. 이관보다 현 단계 수정 권고(사용자 결정 대기).

## 종결 조건
- D07: 사용자 제출 R1 Windows 525개 자체 검증 JSON과 manifest/wheel 해시는 일치하나 513개 실행·설치 probe/명령 원문 부재로 독립 증거 부족. 실패 판정이 아님. 기존 전체 원문 존재 시 제출(재실행 불필요). F04 수정 시 최신 후보의 Windows 신규 설치 검증 전체 stdout/stderr와 종료코드를 파일로 보존하여 인계하는 방법 권고. 기존 버전 증거와 수정 후보 증거 구분.
- D01: CORE_09_CONTRACT §9 기술 적합 인정. 기존 합성 OperationStore 각 최대 3회(합계9)/60초 유지, 관리형 WorkflowRuntime 등록·적용·동일 소유자 COMMIT 대사 각 최대1회/60초, 자동 쓰기 재시도 없음. READY/INTERRUPTED/BLOCKED 별도 영속 enum 아님. 실제 API 정책과 별개. 사용자 계약 확정 필요.
- R05 및 과거 R/D/V/CAN/T 제한 유지. CORE-09 전체 종결은 D07 전체 증거, D01 사용자 확인, F04 수정·검증 또는 명시적 유보 결정 이후. DATA-01 격리·합성 읽기 전용 개발은 기술적으로 가능하나 기존 공식 순서 유지 권고. 실제 ProductsDB 및 운영 접근 별도 승인·물리적 경계 검증 필요.

이번 작업은 감사 접수/소스 대조/독립 시험 재현 및 문서 갱신에 한정. 제품 코드·기존 시험 변경 없음. 운영 DB/CompanyData/API 접근 없음. 사용자 PC 반영 및 Git 미확인. 독립 재검증 최종 판정은 감사자 결정.
