# QA-03-R1 결함 등록부

대상: `logistics_core_project_QA3_R1.zip`, 0.1.0, SHA-256 `cb85a8bb8f2251b80119e8a80ca7722664ad15b013db023d02a25b3ab2f0e9ad`. 행 번호는 이 후보의 `src/logistics_core/` 기준. 합성 폐기 DB만 사용. 실제 운영 피해는 관측하지 않음.

## QA03-F01 — 불일치 DB 삭제
- HIGH, P1, OPEN → FIXED_UNVERIFIED → VERIFIED. 종전 삭제 차단 조건 해제. 이전 K07/K08 및 신규 L01/L02 통과. 개발 시험의 직접 store, 미관측 audit/projection/registry 손상, close 실패, 정상 미완료 복구도 설치본에서 직접 실행 통과.
- `workflow_store.py:WorkflowStore.cleanup` 517–533: `_validate_history`를 삭제 직전 호출하며 실패 시 `_integrity_hold=True`, 삭제 불허. `workflow_runtime.py:WorkflowRuntime.cleanup` 426–434: artifact plan 검사 → store cleanup → artifact cleanup. `workflow_artifacts.py:_run` 145–157: 쓰기 시 `_guard()` 추가.
- L01: 정상 raw 및 로그와 업무 완료 후 audit 한 행 삭제, 사전 history 없이 cleanup. 기대/실제: BoundaryError, DB와 raw/JSONL 파일 바이트 동일. L02: 정상 미완료는 삭제 거부하지만 정상 finish 후 cleanup 성공. 루트 원인은 삭제 경계에서 기존 ledger 검사 누락이었으며 해결 확인. 새 예약의 별도 경계는 F04 참조.
- 재검증: 향후 cleanup 변경 시 K07/K08/L01/L02와 close 오류, 정상·비정상 재접속 회귀. 운영 파일 삭제 허용을 뜻하지 않음.

## QA03-F02 — 중단 후 수신 증거 저장 거부
- HIGH, P1, OPEN → FIXED_UNVERIFIED → VERIFIED. K09, L03/L04 및 개발 경계 시험 통과.
- `workflow_artifacts.py:WorkflowArtifacts.save_raw` 249–283: RESERVED의 증거 저장을 RUNNING/PARTIAL/FAILED로 제한 허용, 새 요청 발급의 `_active(new=True)`와 분리. 285–302: PENDING 파일 증거 확정만 허용. 208–233: 신규 예약은 RUNNING 및 미해결 dispatch/raw 부재 요구.
- L03: pause command 예약 뒤 업무 전이 직전 KeyboardInterrupt 주입. 기존 요청 바이트 저장/해시 일치, 신규 요청·업무 완료 차단. L04: FAILED 후 새 runtime에서 동일 ID의 원본 저장 및 재사용, 다른 바이트 거부, 재개 및 cleanup 성공. 개발 시험에서 ACK gap 재게시 방지/미등록/다른 계정/인증 purpose 차단도 통과.
- 실제 외부 재전송 허용 또는 미응답 해소로 확대하지 않음. 후속 R05 유지. 신규 예약/기존 증거 보존의 계약 분리가 근본 해결.

## QA03-F03 — 미등록 요청 로그 허용
- MEDIUM, P2, OPEN → FIXED_UNVERIFIED → VERIFIED. K10, L05/L06 및 개발 경계 시험 통과.
- `workflow_artifacts.py:_validate_log_request` 304–319: API/RETRY REQUEST 역할의 실행/REQ/A 일치와 raw_ref가 있을 때 해당 STORED ref 확인. `_log_evidence` 321–347, `_record_event` 359–390: 기존 JSONL 대사와 신규 intent 양쪽에 적용.
- L05: 존재하지 않는 요청과 시도 번호의 실패 로그도 거부, log_event_refs 0건 유지; 올바른 예약의 로그/회수 정상. L06: 이미 정상 기록한 로그의 예약 삭제를 주입한 후 recover_log가 LOG_REQUEST_NOT_RESERVED 반환, 기존 기록 보존. AUTH/AUTH_REFRESH/LOCAL 역할 및 실패/취소 처리의 개발 시험도 통과.
- DB-only 백업은 파일 본문까지 포함하지 않으므로 실제 운영 복원 시 raw/log 대사 필요. 후속 Adapter의 HTTP 결과 의미 검증 별도.

## QA03-F04 — 이미 검출된 이력 불일치 상태에서 신규 요청 예약 허용
- MEDIUM / OPEN / P2 / DATA-01 격리 개발 비차단, 실제 업무 요청 Adapter 연동 전 해결 및 독립 재검증 필수. 이전 QA-03에서도 동일 재현된 기존 미발견 구현 결함, 수정 회귀 아님.
- 위치: `workflow_runtime.py:WorkflowRuntime.history` 360–383(검증 실패 반환, ledger mismatch에 대한 `_integrity_hold` 미설정), `_ManagedStore._command` 145–181(업무 전이는 history 검사), `workflow_store.py:WorkflowStore._guard` 117–119(hold 검사), `workflow_artifacts.py:WorkflowArtifacts._run` 145–157(hold와 identity 검사), `reserve_attempt` 208–233(신규 요청 intent 쓰기, ledger 전체 검증 부재).
- 조건/재현: 독립 L07. 격리 runtime에서 정상 Q01 시작 → disposable SQLite `DELETE FROM audit_trail`로 장애 주입 → history('CMD_BEGIN')가 `BACKUP_WORKFLOW_EVIDENCE_MISMATCH` 반환 → 신규 `reserve_attempt(E,'REQ_NEW','TRY_ONE')` 호출 → `SELECT count(*) FROM request_attempts` 조회. 기대 0건 또는 명시적 오류, 실제 1건. 동일한 독립 시험을 최초 ZIP에서 재실행해 동일 실패 확인(`baseline_L07.txt`).
- 원인: 이미 확인된 이력 불일치가 공통 쓰기 차단 상태로 전파되지 않음. R1의 write guard 추가는 cleanup에서 hold가 설정된 경우에만 효과. F01의 삭제 차단은 해결되어 별도 문제로 관리.
- 영향: 손상 상태가 이미 확인된 실행에 신규 요청 예약이 남아 이후 Adapter가 처리 대상을 오인할 가능성. 현재 예약 결과는 외부 요청 권한이 아니며 실제 HTTP 변경·중복 반영·삭제 없음. 업무 상태 전이는 별도 history 검증으로 차단. HIGH/CRITICAL로 과대 분류하지 않음.
- 권고: 확인된 정합성 위반을 기존 hold/신규 업무 intent 차단으로 전달하고, 진단 읽기 및 기존 수신 증거 보존 정책은 별도로 명확히 구분. 모든 정상 예약마다 전체 이력을 중복 스캔하는 방식이나 별도 상태 머신 추가 불필요. 미완료/일시 오류를 영구 corruption으로 오인하지 않도록 오류 범위 구분.
- 수정 후: L07, history/backup 등 정합성 검출 경로, 정상 미완료 L02, late evidence L03/L04, 다른 계정/재접속/기존 로그 읽기, 새 예약 차단 및 기존 증거 보존. 기존 F01을 다시 OPEN으로 변경할 근거 없음.

## 설계·증거 및 유보 항목 (결함 집계와 별도)
| ID | 판정 | 후속 |
|---|---|---|
| QA03-D01 | 기술적으로 적합, 사용자 계약 확인 대기 | CORE_09_CONTRACT §9(52–55행), 합성 실행기 각 최대 3/합계 9와 lifecycle 각 1/60초 정책 분리. 자동 재전송 증가 없음. enum 의미 명확화. 일시 장애 처리 편의는 Adapter/실제 업무 검증에서 확인. |
| D07 | Linux VERIFIED / Windows 전체 실행 증거 INSUFFICIENT_EVIDENCE | 사용자 제출 발췌/JSON의 2개 해시 일치, 현재 wheel 17/17 직접 확인. Windows 513개 실행 원문과 설치 probe/명령 원문 미제출. 해당 부분만 확보하면 됨. |
| QA03-R05 | DEFERRED | L08에서 미응답 예약 RESERVED 유지·재개 차단 확인. 확정 미응답/UNKNOWN·재시도 대사 및 외부 변경은 Adapter 계약에서 별도 구현/검증. |
| QA01-R01/R02 | 부분 해결/유보 | 관리형 원본·로그 dedup 회귀 통과. 직접 호출의 기존 실패 유지. 업무 공개 경로 단일화 및 Adapter 연동 전 검증. |
| QA01-R03 | DEFERRED/HIGH | 기존 경로 경합 재현. 실제 경로 연결 전 해결/동등 안전 경계 승인. |
| QA01-R04 | 부분 검증 | 단일 격리 runtime 경계, 다중 앱/HTTP 공유 제어는 Adapter·운영 전. |
| D02/D03 | 부분 검증 | 영속 ID/재접속 회귀, 실제 DB 경계·복원 활성화·운영 receipt 별도 DATA-04/운영 전. |
| T01/T02/T05 | 기술부채 | 단발·관리형 진입점 혼용 금지; 이전 J08~10 한계 진단 재현, 실패 종결·업무 결과/로그·cleanup 분리. |
| T03/T04 | 기술부채 | 반복 전수검사 비용 및 private API 결합, 문서/패키지 정리. 규모 실측 후 개선. |
| V/CAN/DATA | 미검증 | 실제 ProductsDB·주문/취소/배송·외부 API 및 운영 연결 전 별도 조건 유지. |
