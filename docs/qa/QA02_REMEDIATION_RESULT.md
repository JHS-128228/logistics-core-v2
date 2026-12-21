# QA-02 F01~F03 통합 결함 수정 결과

2026-11-30 / logistics-core 0.1.0 / QA-02 R1 수정 주기. 사용자 승인. 원 감사 대상 SHA-256 `2052718ffc9f62f02c6346153b700683baf83d217fefb5eb2640b174a9dfd6db`, 감사 파일 해시 195/195 일치. 최신 PC 전체/Git 미확인. 감사 결함 3건 모두 수용; 반려/부분 수용 없음. QA-02 FAIL 판정은 독립 재검증 전 유지한다.

| ID | 심각도 | 수정 및 변경 범위 | 개발 측 확인 |
|---|---|---|---|
| QA02-F01 | HIGH | `operation_store.py` `_remember_cycle`, `submit_with_retry`, `_execute_cycle` 내부 record/run_phase/cancellation: 등록·적용·대사 결과를 각 단계에서 보존. 제어 함수 일반 예외는 `CANCEL_DEPENDENCY_ERROR`; BaseException은 새 결과·확인된 ID·시도 이력 보존 후 재전파. 기존 결과의 오류/cleanup/rollback 정보 유지. 이전 last_result 오인 및 추정 ID 금지. `event_log.py` 중단 코드/원인 매핑 보완. | I15~18 원본 통과, 신규 등록/적용/대사 fatal, SystemExit, close/rollback 오류 복합, stale 결과, 재호출 무 I/O 및 JSONL 시험 PASS. |
| QA02-F02 | MEDIUM | 같은 `_execute_cycle`에서 새 불확실성 발생 즉시 observation/reconciled 초기화. 과거 이력은 attempts 유지. 대사 미확인 시 최신 UNKNOWN과 일치, work_view의 중복 'DB 반영' 문구 제거. | I04 원본 통과, 연속 불확실성 후 취소/제어 오류/기한 소진 시험 PASS. |
| QA02-F03 | MEDIUM | `operation_store.py` `_row`의 기존 APPLIED evidence 검사 추출 `_applied_evidence` 및 `backup.py` `_validate_recovery`/`_snapshot`: 이미 읽은 registry/audit/items 행 재사용. 변경 버전 이력의 연결, 역사 버전의 no-op, 최신 데이터 및 감사 증거 일치 검사. 물리적 검증과 복구 적합성 구분; 불일치 시 `BACKUP_RECOVERY_EVIDENCE_MISMATCH`, 정상 복구 후보 발행 금지. 기존 원본/실패 후보 보존·manifest 형식·복원 비활성 정책 유지. | I08 원본 통과, 정상 역사·no-op·복원, 감사 누락/변조, digest, 최신 값, 고립 row, 역사 연결 및 no-op 값 불일치 시험 PASS. |

기존 403개 시험과 스키마, SQLite 자원 종료, 재시도 최대 3회/단계 및 9회/60초 합성 예산, 운영 접근 경계, 기존 API/실제 주문 자료와 무관한 합성 범위를 유지했다. 새 라이브러리 또는 일반 정합성 프레임워크를 추가하지 않았다. 복구 적합성을 검증할 수 없는 자료를 정상 백업으로 발행하지 않는 방식이며 진단용 사본 기능은 도입하지 않았다. 실패 후보가 남는 것은 보존 계약에 따른 것이다.

## 자체 실행 결과
Linux Python 3.13.5. 원본 QA-02 테스트는 수정하지 않았다. 기존 테스트 파일 바이트 동일. 실행 원문은 `QA02_REMEDIATION_TESTS.txt`.

| 실행 | 결과 |
|---|---|
| `python scripts/qa02_remediation_check.py` | 427/427 PASS (6.481s), 기존 403+신규 24, 실패/오류/skip 0, manifest 34/34, 1000회 실제 SQLite 연결 종료 시험 포함 |
| 일반 사용자 nobody 신규 `python -m unittest discover -s tests/unit -p 'test_core_qa02_remediation.py' -v` | 24/24 PASS (0.453s) |
| QA-02 원본 `test_qa02_independent.py` | 18/18 PASS (2.806s), I04/I08/I15~18 포함 |
| 최초 QA-01 원본 | 35/38 PASS, 기존 F06/F16/F19 (R01/R02/R03) 실패 유지 |
| QA-01 R1/R2/R3 원본 | 14/14, 13/13, 6/6 PASS |

개발 측 재실행 결과이며 독립 재검증이 아니다. Windows 수정본 시험 및 전체 PC/Git/문서 적용 미확인. Linux 전체 root, 신규 일반 사용자 실행을 구분한다. 실제 운영 DB/CompanyData/API/인증정보 접근 없음. M04 실제 경로 재시험은 수행하지 않았다. 이전 M04 Windows 사용자 증거는 이전 버전에서의 경로 시험 이력으로 유지한다. 설치본 검증(현 Windows D07)은 QA-03/운영 전 유지.

## 남은 범위와 결정
- 관리형 `submit_with_retry`에서 QA02-F01의 재현 범위를 수정했다. 기존 단발 `submit/reconcile` 보조 API의 인터럽트 시 공개 결과 보존 계약은 확대하지 않았으며 같은 보장을 주장하지 않는다. CORE-09 업무 실행은 관리형 결과를 기준으로 설계하고 T01 진입점 통합/영속 재시작 및 복구 검증에서 기존 보조 경로의 사용 범위를 재평가한다. 프로세스 강제 종료, 임의 비동기 인터럽트 시점의 영속 복구는 이번 정상 Python 예외 주입 시험과 다르다.
- M01~M04/DB01~44 유지. R01 영속 번호·claim 및 R02 사건 dedup CORE-09; R03 실제 저장 경로 연결 전 해결 또는 승인된 동등 경계; R04 실제 Run/Adapter 공유 실행 책임. D02 DATA-04/운영, D03 CORE-09, D07 QA-03/운영 전. T02 확인된 미반영 작업 종결, T03 성능, T04 경로/검증 단순화, T05 상태와 로그/cleanup 분리 소비 및 V/CAN/DATA 일정 유지. 실제 운영 DB 생성/접근/교체, 실제 운영 데이터, 외부 API 변경, 기존 프로그램 이관 금지.
- F01 독립 재검증 전 CORE-09 DB 연계 구현 차단. Windows `python scripts\qa02_remediation_check.py` 성공 결과 확보 후 재검증 대상 전체 소스 확정·전달. 전체 전면 재감사를 요구하지 않으나 독립 감사 범위/최종 판정은 감사 측에서 결정한다.

## Windows 사용자 제출 검증 — 2026-11-30
`python scripts\qa02_remediation_check.py`: 427/427 PASS, 63.204초, Python 3.12.10, 기준 소스 34/34 일치, 인터럽트 증거·최신 대사·복구 적합성 검사 PASS, 실제 연결 종료 1000회. 운영 DB·CompanyData/API 0. QA02_REMEDIATION_WINDOWS_EVIDENCE.txt 참조. 사용자 제출 결과이며 개발 측 직접 Windows 실행 아님. 기존 Windows 대기 표기는 역사적 기록. 독립 재검증 및 최신 PC 전체/Git/깨끗한 설치 검증은 미확인.
