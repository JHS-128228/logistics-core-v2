# QA-03 결함·위험 등록부

대상: logistics_core_project_QA3.zip, SHA-256 `53e7e31bc3eee8a125885d052ebbd006f35cc98903c92982e2680a7154cc7200` (0.1.0). 모두 격리 합성 DB에서 독립 확인. 운영 자료 영향은 추정이며 실제 운영 손실은 없음.

## QA03-F01 — 알려진 이력 불일치에도 cleanup이 DB를 삭제
- HIGH / OPEN / P1 / CORE-09 완료 차단.
- 위치: `workflow_runtime.py` WorkflowRuntime.history 360–383, cleanup 426–434; `workflow_store.py` WorkflowStore.cleanup 517–523; `workflow_recovery.py` _validate_history 59–68; `backup.py` _validate_workflow_recovery 101–194.
- 조건/재현: 독립 K07. 초기 조회 시작·정상 완료, 폐기 SQLite DB의 audit_trail 첫 행 삭제(합성 장애 주입), history('CMD_FIRST') 실행. BACKUP_WORKFLOW_EVIDENCE_MISMATCH 확인 후 cleanup 호출. `path.exists()` False. K08 별도 확인: 동일 계열 손상은 backup에서 거부.
- 기대: 알려진 DB 증거 불일치/UNKNOWN이면 DB와 관련 증거 삭제·교체 금지(M03, S09-33). 실제: `_validate_history`의 불일치 반환이 영속/로컬 hold로 이어지지 않고 cleanup은 `_validate_dispatches`와 파일 참조 및 work/run 상태만 검사. audit/projection 전수 검증이 누락되어 정상 종결로 오인.
- 영향: 현재 폐기 DB에서 재현; 진단/복구 증거 소실. 운영 cleanup 기능은 승인되지 않았으며 실제 운영 DB 삭제는 관측하지 않음. 기존 안전성 계약 위반이어서 HIGH. CRITICAL로 과장하지 않음.
- 수정: 삭제 경계에서 기존 `_validate_history` 또는 동등한 ledger 검증을 재사용하고 알려진 불일치나 연결 종료 불확실 시 모든 삭제 보류. 별도 프레임워크 불필요. 실패 후 read-only 대사와 정상 cleanup을 구분.
- 재검증: K07/K08, 이력 불일치를 미리 관측하지 않은 경우, registry/audit/projection 누락, 참조 불일치, 정상 종료·cleanup, close 실패, 재접속 후 동일 조건. 삭제 전 DB/파일 보존 및 정상 경로 확인.

## QA03-F02 — 중단된 실행의 기존 예약 원본 수신 증거 저장 불가
- HIGH / OPEN / P1 / CORE-09 완료 차단.
- 위치: `workflow_artifacts.py` WorkflowArtifacts._active 157–163, save_raw 247–277, recover_raw 288–296; `workflow_runtime.py` _ManagedStore._command 167–172, 183–190; `workflow_store.py` pause 314–322, resume 324–343.
- 조건/재현: K09. Q01 실행 시작, REQ001-A01 예약, pause로 PARTIAL 전환, 이미 수신한 합성 응답 bytes를 같은 attempt_code로 저장. ARTIFACT_EXECUTION_NOT_ACTIVE 발생. `probe_adapter_gap.py`에서는 별도로 no-response 상황에서 실패 로그 후 새 시도 예약 RAW_ATTEMPT_UNRESOLVED, pause 후 resume NOT_APPLIED/UNRESOLVED_RAW_REFERENCE를 재현.
- 기대: 신규 외부 요청이나 재실행 권한은 부여하지 않으면서 기존 예약에 대응하는 수신 증거를 안전하게 보존·대사할 수 있어야 한다. 실제: RESERVED→PENDING 저장에 RUNNING 요구, 이미 파일이 없는 RESERVED는 recover_raw 불가, 미해결 예약이 있으면 resume 차단. 상태 전이 자체로 증거 저장의 정상 경로가 닫힘.
- 영향: 취소·예외·수신/중단 경계에서 기존 원본 유실 가능 및 계정 업무 정지. 실제 HTTP·데이터 유실은 미검증; 합성 바이트 저장 거부를 확인. 다른 계정 진행은 K03에서 정상.
- 수정: 기존 예약 증거의 최초 저장/대사와 신규 요청 예약을 구분. 동일 실행/attempt·소유권·예정 digest·유일 경로 확인을 유지. 종료된 실행에 새 요청/업무 변경을 허용하지 않음. UNKNOWN을 추정 실패로 처리하지 않음. 응답 자체가 없는 확정 실패와 불확실 외부 요청의 종결은 Adapter 계약에서 별도 정의(아래 R05), 이와 혼동 금지.
- 재검증: K09, 중단 전/후 응답·ACK gap·재시작, 동일 bytes 재사용, 다른 bytes 충돌, 미등록 attempt·인증 응답·다른 계정 차단, 기존 파일 손상, 정상 resume, 타 계정 독립.
- 분류 근거: CORE-09 계약 6절의 증거 보존을 실제 중단 경계까지 적용한 독립 기대값. 실제 HTTP callback 구현을 지금 요구하는 것은 아님.

## QA03-F03 — 영속 예약 없는 일반 API 시도 성공 로그 허용
- MEDIUM / OPEN / P2 / 단독 DATA-01 차단 아님. F02와 함께 제한 수정 권고.
- 위치: `workflow_artifacts.py` WorkflowArtifacts.log 319–327, _record_event 329–361, validate_artifact_refs 78–117; `event_log.py` EventLog.api 277–290, record_attempt 292–315.
- 재현: K10. 합성 Q01 실행에 request_attempts 등록 없이 `log(E,'EVT_UNREGISTERED','api', E+'-REQ999',1,Operation.QUERY,Outcome.SUCCEEDED)` 호출. 예외 없이 성공 로그 기록.
- 기대: 일반 요청의 실행/REQ/A identity가 영속 예약과 일치해야 함. raw_ref가 존재하는 경우 별도 저장 증거 대사. 실제: 형식/소속 및 raw_ref가 주어진 경우의 STORED만 검사. raw_ref=None이면 미등록 요청도 성공 사건으로 기록 가능. AUTH/AUTH_REFRESH는 별도 계약.
- 영향: 업무 로그와 request_attempts의 관계가 깨져 재시작/감사 시 존재하지 않는 요청의 성공을 오인할 수 있음. 로그가 실제 DB 변경을 직접 재실행한 것은 아님.
- 수정: 일반 요청 역할의 `api` 및 `record_attempt`에 예약된 execution/REQ/A 일치 확인. 성공·실패·응답 없음·AUTH 역할의 차이를 유지. 본문 복제, 범용 event engine 불필요. 필요하면 기존 로그의 읽기 시 정합성 점검. 실제 응답 의미는 Adapter 단계.
- 재검증: K10, 올바른 예약, 잘못된 REQ/A/계정, raw_ref 교차, auth/refresh, 실패/취소, 동일 event key, ACK gap, 백업 적합성.

## 위험 및 기술부채 (확인된 구현 결함 3건과 별도)
| ID | 상태/영향 | 증거 및 후속 조건 |
|---|---|---|
| QA01-R01/R02 | DEFERRED/부분 해결 | 관리형 K04와 기존 경쟁 시험 정상, 직접 호출의 기존 실패 유지. 업무 진입점을 관리형으로 제한; Adapter/Run 통합에서 실제 예약·dedup 검증. |
| QA01-R03 | DEFERRED/HIGH | 직접 경로 경합 기존 실패 재현. 신뢰 격리 경계 한정, 실제 연결 전에 해결 또는 동등 통제. |
| QA01-R04 | 부분 검증 | 기존 guard 및 단일 앱 lease 시험 통과; 다중 독립 앱/HTTP 공유 예산 미검증. Adapter 및 운영 전. |
| D02/D03 | 부분 검증 | 격리 연결, 동일 영속 명령 및 실제 프로세스 종료 후 역사 조회 정상. 운영 DB 경계/receipt 실제 보존·복원 세대, 미해결 예약 해소 정책은 후속. |
| D07 | INSUFFICIENT_EVIDENCE (Windows 현 버전 설치) | 첨부 과거 wheel 7개 모듈 중 현 소스 동일 4개, 현 17개 중 10개 없음. 과거 QA01 D07 기록을 현 버전 배포 증거로 사용 금지. 신규 Linux 빌드/설치 17/17 해시 일치; 설치본 추가 시험 시간 제한 종료. Windows 신규 설치 및 실행 원문 확인 필요. |
| QA03-R05 | 설계/Adapter 의존 위험 | no-response 예약을 정상 실패로 종료하는 상태 없음. 진단 결과 RAW_ATTEMPT_UNRESOLVED/UNRESOLVED_RAW_REFERENCE. 개발 문서상 실제 API 실패 연결 후속이므로 현재 독립 구현 결함 추가 집계하지 않음. Adapter 착수/연동 전 확정 실패·UNKNOWN·재시도·외부 변경 대사 계약 정의. DATA-01 비차단. |
| QA03-D01 | 문서 계약 차이 | CORE_09_CONTRACT §5 각 phase 최대3/합계9 vs CORE_09_RUNTIME_PLAN, 통합 결과 및 코드 각1회, 60초. 더 보수적이므로 자동 중복 위험 증거는 없음. 정책 적용 범위(합성 OperationStore vs lifecycle) 사용자 확인 및 문서 통합. enum READY/INTERRUPTED/BLOCKED와 실제 축소 enum도 대응 명시. |
| T01/T02/T05 | 부분 검증 | J08~J10 기존 단발 경로 한계 재현, 관리형 historical read/no replay K05/K12 정상. 독립 앱의 실제 호출 경로 혼용 금지, 확인된 비반영과 복구 보류 분리. |
| T03/T04 | 기술부채 | 전체 audit projection 재생/로그 전체 재독출, private API 결합, 과거 문서·패키지 중복. 실측 후 단순화. |
| V/CAN/DATA | 미검증/후속 | 실제 ProductsDB 구조, 주문·배송·취소·수량·이월·API 및 운영 활성화는 기존 일정 유지. |
