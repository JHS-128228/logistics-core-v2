# QA-03 감사 대응 및 제한 수정 계획

- 기준일: 2026-12-01. 감사 대상 0.1.0, 감사 제출 ZIP SHA-256 `53e7e31bc3eee8a125885d052ebbd006f35cc98903c92982e2680a7154cc7200`.
- 감사 패키지 14개 파일 CRC 정상. 감사 파일 목록 254개 중 프로젝트 ZIP 250개 일치, 인계 문서 ZIP의 나머지 4개도 일치. 두 ZIP의 합성 기준선에서 254/254 해시 일치. PC 최신 Git/실제 적용 여부 미확인.
- 독립 판정 FAIL. 기존 QA-01-R3, QA-02-R1 종결 유지. 개발 자체 테스트 499개 PASS는 이전 기록. 이번 재실행은 독립 신규 K01~K12만 수행: 9 PASS, 3 FAIL, 1.480초. 개발 측 Linux 환경 Python 3.13.5 (실행 UID 0), `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python test_qa03_independent.py`. 독립 신규 테스트 원본 수정 없음. 합성 폐기 SQLite 및 합성 파일만 사용. 운영 DB/CompanyData/API 접근 없음. Windows 신규 설치 미실시.

## 결함 판단과 구현 범위 (수정 전 계획)

| ID | 판단 | 근본 원인 | 제한 수정 |
|---|---|---|---|
| F01 HIGH P1 | 수용, K07 재현 | workflow_runtime.py WorkflowRuntime.cleanup 및 workflow_store.py WorkflowStore.cleanup의 삭제 경계에 registry/audit/projection 검증 누락 | 기존 _validate_history 및 검증 경계 재사용, 불일치/UNKNOWN/연결 종료 불확실 시 삭제 금지. 직접 경로도 영향 평가. |
| F02 HIGH P1 | 수용, K09 재현 | workflow_artifacts.py WorkflowArtifacts.save_raw에서 기존 RESERVED 증거 저장에 신규 요청과 같은 RUNNING 조건 적용 | 기존 예약 증거 보존과 신규 요청 예약을 분리. 실행/attempt 소속, account gate, 해시/경로/파일 정합성 유지. 신규 외부 요청 및 업무 전이 권한 부여 금지. |
| F03 MEDIUM P2 | 수용, K10 재현 | workflow_artifacts.py WorkflowArtifacts._record_event에서 raw_ref 없는 REQUEST 로그와 request_attempts 교차 검증 누락 | api 및 record_attempt의 REQUEST 역할에 영속 예약 및 REQ/A 일치 요구. AUTH/AUTH_REFRESH/LOCAL 의미 유지. 기존 로그 검증 및 재생/백업 영향 평가. |

## 검증 계획
- F01: K07/K08, 사전 history 호출 없는 손상, registry/audit/projection 불일치, 정상 cleanup, close 실패/UNKNOWN 및 재접속. DB와 관련 파일 보존 확인.
- F02: K09, pause/재시작 후 기존 예약, 동일 bytes 재생, 다른 bytes 충돌, 미등록 attempt/잘못된 purpose, 기존 파일 불일치, 신규 요청 차단, 정상 resume 및 타 계정 독립. ACK gap 검증 유지.
- F03: K10, 정상 예약, 잘못된 REQ/A/계정, api/record_attempt, AUTH/REFRESH/LOCAL, raw_ref 일치, 실패/취소, dedup 및 복구/백업.
- 기존 499개와 독립 신규 12개 회귀; 과거 감사의 직접 경로 유보 위험은 별도 기록. D07 현 수정본 wheel의 Windows 신규 격리 설치, 설치 모듈 해시 및 시험 실행 원문 확보.
- QA03-D01: 기존 OperationStore 각 3회/합계 9회와 lifecycle 각 1회/60초를 구분하는 방향 제안. 기존 계약의 범위 및 enum 매핑은 사용자 확인 후 확정. 자동 재시도 확대나 계약 삭제 없음.
- QA03-R05: 응답 부재의 확정 실패와 UNKNOWN 종결, 재시도 및 외부 대사 계약은 Adapter 단계에서 정의. 이번 F02 해결을 이유로 UNKNOWN을 임의 종료하지 않는다.
- R01/R02/R03/R04/D02/D03/T01/T02/T05 등 기존 유보/검증 조건 유지. 실제 운영 경로/DB/API/기존 쿠팡 변경 금지.

## 게이트
- 세 결함을 동일 제한 수정 단위로 처리할 것을 제안. 전체 재설계 및 성능 리팩터링 제외. 제품 코드 수정 전 상태이며 수정·테스트·독립 재검증 완료 아님.
- CORE-09 완료 및 QA-03 종결 보류. DATA-01 공식 착수 보류(비민감 준비와 합성 시험 설계 가능). 실제 ProductsDB 연결은 별도 승인 및 기존 V02/V07-B 게이트 유지.
- 다음: 사용자 검토 후 제한 수정, 자체 검증 및 현 수정본 Windows D07 검증, QA-03-R1 독립 재검증 요청. 최종 판정은 독립 감사자 결정.
