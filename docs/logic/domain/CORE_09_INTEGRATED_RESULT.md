# CORE-09 통합 구현 결과 (2026-11-30)

판정: 격리 환경 통합 구현 후보, Linux 자체 검증 PASS. Windows 신규 검증 및 QA-03 독립감사 대기. CORE-09 전체 완료 및 운영 사용 승인 아님.

## 기준 및 변경
- 직전 사용자 PC 결과: CORE09_RECOVERY_EVIDENCE_WINDOWS_VERIFIED, 468/468, 39/39, Python 3.12.10. 직전 제공본과 상태 패치를 병합한 개발 기준 파일 39개 SHA-256 일치 확인 후 수정. 최신 PC 전체 파일/Git 미확인.
- 신규 workflow_runtime.py, workflow_artifacts.py, test_core_workflow_runtime.py(18), test_core_workflow_artifacts.py(13), scripts/core09_integrated_check.py. 변경: _db_boundary.py, account_gate.py, backup.py, event_log.py, workflow_recovery.py. 기존 468개 시험 파일 및 pyproject 변경 없음.

## 동작 계약과 검증
| 요구 | 구현·자체 검증 | 제한 및 남은 검증 |
|---|---|---|
| 앱 전체 재시작 | 실제 앱 프로세스 종료 후 신뢰된 로컬 receipt로 동일 격리 scope 재접속. DB 식별·경로·소유권 확인 후 과거 성공 증거 회수. | 실제 GUI 시작 및 receipt 발견·보존 정책 미구현. hot journal/불명확 소유권은 보존 및 차단. |
| 관리형 실행기 | command key/plan digest를 쓰기 전 영속 예약, 동일 성공은 조회만, 신규 충돌 차단. 기존 WorkflowStore 전이 및 감사 기록 재사용. | 기존 단발 실행 API는 그대로 존재하며 업무 연결 시 통합 진입점 사용 필수. 합성 OperationStore의 최대 3회 정책과 별도인 lifecycle 단발 실행이며, 외부 Adapter 연결 및 실제 운영 재시도는 후속 검증. |
| M02 예산 | 등록·적용 각 1회, 적격 동일 소유자 대사 1회, 공유 60초 확인. 미해결 예약은 재시작 후 자동 재실행 금지. 긍정적 미반영 종결 키 재사용 금지. | 실행 중 SQL 강제 중단 기능 아님. 실제 HTTP 예산 및 외부 변경 복구 미검증. |
| M01/M03 및 R04 | scope 소유 lease와 계정별 gate 연결. 실제 연결 종료 불확실 시 native lease 유지, 살아 있는 소유자 대체 차단. | 단일 scope 소유 앱 전제, 서로 다른 독립 앱의 계정별 병렬 운영 미검증. 운영 경로 R03 경쟁 위험은 별도 gate 유지. |
| R01 | request_attempts 영속 참조, REQ/A 할당, 원본 게시 후 ACK 유실에서 해시·크기·유일 경로 확인 후 회수. 누락·중복·손상·claim은 보류. | 관리형 진입점에 한정. 기존 직접 호출의 QA01 R01 시험 실패 유지. 실제 API 요청 시작/실패/인증 응답과 연결은 Adapter에서 검증. |
| R02 | log_event_refs 영속 키·순번·payload/line hash; 완전한 JSONL 행의 ACK 유실 회수, 중복·손상·잘린 행 차단. | 관리형 진입점에 한정. 기존 직접 호출의 QA01 R02 시험 실패 유지. 실제 운영 로그 연결 및 독립검증 필요. |
| J08~J10 | 관리형 예약·이력 조회로 과거 성공과 현재 미해결 상태 구분; 프로세스 종료 시험. | 기존 단발 API 진단 세 건은 여전히 재현. QA-03에서 진입점 제한 및 해결 적합성 판단 필요. |
| 백업 | 새 scope/dispatch/request/log 참조 테이블 포함, 미해결 및 불일치 검사, 복원 후보 생성. runtime.backup은 실제 등록 파일도 검사. | DB 백업에 raw/log 파일 내용 자체를 포함하지 않음. 복원 후보 활성화 및 운영 파일의 보존/대사 미구현. |
| 업무 규칙 | 기존 최초 조회/부분마감/최종마감/이월/범위 이력 유지. | 실제 주문·취소 판단 및 채널 Adapter 미구현. S09-20~35 모든 조건을 실제 운영 연결에서 검증한 것이 아님. |

## 실행 결과
- Linux Python 3.13.5: 통합 검증 스크립트 실행 499/499 PASS, 25.811초, 실패·오류·skip 0. SHA-256 43/43. 기존 468개 + 신규 31개. 신규 일반 사용자 시험 18/18 및 13/13 PASS.
- 기존 독립 시험의 개발 측 재실행: QA01 최초 35/38(기존 R01/R02/R03 실패), QA01 R1 14/14, R2 13/13, R3 6/6, QA02 18/18, QA02 R1 10/10(7 안전성 + 기존 한계 진단 3; 진단 성공은 결함 해결 의미 아님). 원본 독립 테스트 변경 없음. 신규 독립 판정 아님.
- Windows 신규 검증: 미실시. 사용자 PC 적용 후 `python scripts\core09_integrated_check.py`. 출력의 candidate=true 및 complete=false는 격리 구현 검증과 최종 감사 완료 구분. 새 감사 전 CORE-09 완료 여부 단정 금지.
- 운영 DB/CompanyData/API 호출 0. 실제 운영 데이터·인증정보 미사용. 신규 설치 검증 D07, R03, R/D/V 및 실제 데이터 요구사항은 기존 완료 조건 유지.

## 다음
Windows 결과 확인 후 QA-03에 본 범위와 기존 직접 API의 잔존 실패 및 진단 결과를 그대로 전달한다. QA-03에서 관리형 진입점의 충분성, 잔존 한계의 차단 여부, CORE-09 완료 적합성 및 DATA-01 착수 가능성을 독립 판단하도록 한다. 신규 범용 기능 추가는 요구하지 않는다. DATA-01~04 자료 검증 순서 유지.
