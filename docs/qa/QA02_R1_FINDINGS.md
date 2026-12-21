# 결함 상태 및 잔존 위험 등록부

대상 ZIP SHA-256 `7753245a7679c18b2a39ae676894bccd3a0bd8c54a74b0e6e04fc4fdb3cc74f3`. 원 감사 ID/심각도 유지. 상태 변경: OPEN → FIXED_UNVERIFIED(개발 주장) → VERIFIED(독립 재검증).

| ID | 심각도 | 현재 상태 | 근거 | 착수 차단 |
|---|---|---|---|---|
| QA02-F01 | HIGH | VERIFIED | I15~18, J01~03/J06~07 통과 | 해제 |
| QA02-F02 | MEDIUM | VERIFIED | I04, J02/J07 통과 | 없음 |
| QA02-F03 | MEDIUM | VERIFIED | I08, J04/J05 통과 | 해제 |

## F01 — DB 실행 중단 이후 반영 상태 및 이력 유실
`operation_store.py` 492~551, 553~609, 667~718행. `_remember_cycle`, `submit_with_retry`, `_execute_cycle`(record/run_phase/finish). 실제 commit 응답 유실 후 제어 오류, 등록 후 제어 오류, 확인 전후 인터럽트 재현 시 원래 HELD/ID None/이력 없음. 수정 후 확인된 ID와 APPLIED/UNKNOWN 및 실제 시도 이력이 보존되고 정상 Python 인터럽트 재전파. J01: 등록 대사 후 취소, D001 및 REGISTER/OBSERVE 유지, 업무 0/감사 0/등록 1. J03: 실제 commit 후 로그 SystemExit, APPLIED/D001/DB_LOG_FAILED, 업무/감사/등록 각 1. J06: 최초 clock NaN, 진입 0회. J07: 첫 대사 후 두 번째 commit 응답 유실 및 SystemExit, 최신 UNKNOWN, 이력 4. 동일 재호출 새 쓰기 금지 확인. 관리형 경로에 한정. 단발·강제종료 복구는 T01/D03 게이트 유지.

## F02 — 이전 대사 성공 표시 잔류
`operation_store.py` 573~596, 655~699행, `event_log.py` 412~431행. 새 불확실성에서 obs/reconciled 초기화, 과거 attempts 유지. I04 재현 통과. J02: 등록 및 적용 각각 ACK 유실, 둘 다 대사 성공, 최신 OBSERVE와 결과가 동일, 실제 JSONL reconciled true, 업무/감사/등록 각 1. J07: 최종 UNKNOWN, obs None 및 reconciled false. 과거 대사 표시와 현재 판정 분리 확인.

## F03 — 물리 복사와 복구 적합성 혼동
`backup.py` 41~108, 217~239행, `operation_store.py` 134~152행. _validate_recovery가 registry/audit/item의 변경 연결과 no-op 역사 및 최신 값 검사. 기존 I08에서 감사 삭제 주입, 이제 BACKUP_RECOVERY_EVIDENCE_MISMATCH로 거부. J04: 서로 다른 업무코드, 대상 2개, 변경 3개, no-op 1개, 백업 및 비활성 복원 후보의 counts=(2,4,3), 동일 내용 digest와 새 identity/generation. J05: 중간 registry와 audit을 함께 삭제해도 PRAGMA integrity_check 정상; 백업 거부, 원본 바이트 불변, 새 manifest 공백. 실제 데이터의 모든 손상이나 누락을 탐지하는 일반 감사 시스템은 아님. 복원 활성화 및 실제 업무 불변조건은 후속.

## 독립 진단(신규 수정 회귀가 아닌 기존 설계 한계)
- J08 (`operation_store.py` 290~321): 단발 submit의 확인된 commit 직후 KeyboardInterrupt, 재호출 HELD/operation_id None. 관리형 호출도 PREVIOUS_CYCLE_NOT_REPLAYED. DB는 업무/감사/등록 각 1이며 추가 쓰기 없음.
- J09 (290~321, 513~526): 정상 단발 submit 이후 관리형 호출은 기존 결과 미반환. 실제 상태는 APPLIED. 새 DB 진입 없음.
- J10 (513~526): 관리형 A 성공, B 실제 commit 후 ACK 유실 및 취소로 UNKNOWN. A 캐시 재조회 OPERATION_STORE_BLOCKED. 업무/감사/등록 각 2. 기존 A 결과 자체는 호출자에 남음. 현재 DB 사용 차단과 역사 증거 조회의 분리 필요.
세 사례 모두 최초 ZIP에서 동일 재현. 의도적인 재실행 차단 또는 수정 범위에서 명시적으로 제외된 경로로 분류; 데이터 무결성 결함의 신규 회귀가 아님. T01/T05/D03에 포함해 CORE-09에서 관리형 진입점만 사용, 영속 조회 및 상태·정리·로그 분리. 역사 결과의 열람을 허용해도 새 쓰기 권한은 부여하지 말 것. 추가로 일반 업무에서 단발 API를 호출하거나 예외를 NOT_APPLIED로 해석하지 않는지 검증 필수.

## 기존 위험 일정
| ID | 상태 및 처리 |
|---|---|
| R01 | 부분 해결: I10 실제 경쟁 시험 통과, 기존 barrier 기반 F06 실패 유지. CORE-09 영속 번호/claim 복구. |
| R02 | DEFERRED: 사건 중복 로그 재현, CORE-09 dedup. |
| R03 | DEFERRED: 경로 교체 후 파일 생성 재현. 실제 경로 연결 전 해결/동등 경계. |
| R04 | 부분 해결: 프로세스 내 guard, CORE-09/Adapter 통합 시 공유 실행 검증. |
| D02 | DATA-04/운영 전 실제 경로 물리적 격리. |
| D03 | CORE-09 영속 작업 ID 및 재시작/attach. |
| D07 | 현 Windows 신규 설치 QA-03/운영 전, 기존 QA01-R3 판정 유지. |
| T01/T05 | CORE-09 단일 업무 진입점·결과/정리/로그 분리 및 역사 조회. |
| T02 | CORE-09 미반영 REGISTERED 종료/재계획, UNKNOWN 정리 금지. |
| T03/T04 | 실제 규모 성능 및 경로·문서·검증 도구의 비례적 단순화. |

기존 DB01~44, V/CAN/DATA 게이트 및 운영 전 복원 활성화/실제 데이터 검증 유지. 신규 확인된 착수 차단 결함 없음.
