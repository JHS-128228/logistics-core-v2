# QA-03 공통 물류 엔진 종합 독립감사 보고서

## 1. 판정과 대상
FAIL. CORE-09 완료 부적합, QA-03 종결 보류. DATA-01 공식 착수 보류 권고, 비민감 준비·시험 설계 병행 가능. 상세 근거는 QA03_FINDINGS.md, QA03_TEST_RESULT.md, QA03_VERDICT.md.

대상 `logistics_core_project_QA3.zip`, package 0.1.0, SHA-256 `53e7e31bc3eee8a125885d052ebbd006f35cc98903c92982e2680a7154cc7200`. ZIP 파일 1257개, 가상환경/캐시 등 제외 후 감사 파일 254개, 소스 17개, 테스트 파일 25개, 기준 manifest 43/43. 원본 ZIP 및 선별 추출물의 파일 SHA-256 기준으로 고정; Git/PC 최신본 확인 불가. QA03 요청서에 언급된 d757... 값은 별도의 원본 첨부 ZIP이라는 개발 측 기록으로 실제 이번 제출 ZIP과 다름. 차이 자체가 위변조 증거는 아님. 현재 실제 해시 사용. QA02 최종 ZIP과 제품 모듈 및 테스트 파일 비교: 13→17, 20→25, 모듈 5개 수정(_db_boundary, account_gate, backup, database, event_log), 4개 추가(workflow_store, workflow_recovery, workflow_runtime, workflow_artifacts), 기존 테스트 파일 변경 없음. 소스 검사 전후 254/254 동일. 개발 채팅 변경은 요구사항 변경으로 간주하지 않고 기존 확정 계약/감사 기록과 제출본 직접 대조.

## 2. 범위 및 방법
PROJECT_STATUS, ARCHITECTURE, QA03_AUDIT_REQUEST, CORE_09_CONTRACT/TEST_PLAN/RUNTIME_PLAN/INTEGRATED_RESULT 및 이전 QA 기록, DATA_DEVELOPMENT_ROADMAP, DEVELOPMENT_POLICY, 제품 소스/테스트를 기준으로 검토. 기존 테스트 직접 재실행 및 독립 원본 재실행. 신규 상태 전이, 복합 오류, 실제 subprocess 종료, 증거 불일치, 원본/로그, 백업 검증. 합성 자료 및 폐기 SQLite만. 모든 요구사항의 문장별 추적/변이 테스트는 하지 않았음. 새 설계의 실제 외부 업무 판단은 이번 완료 범위 아님.

## 3. 독립 검증 요약
제공 499/499, 과거 독립 96/99(3개 기존 제한 진단 포함; 실패 3개 직접 호출 위험), 신규 9/12. F01/F02 HIGH 및 F03 MEDIUM 재현. 신규 시험 중 실제 프로세스 종료 후 명령 ID 회수, 초기 Session 생성, 빈 마감, 타 계정 독립, 원자적 rollback, 정상 rollover 및 backup/restore, 불확실 예약 보호 통과. 기존 QA-01/02 판정 유지. 신규 Linux wheel 설치 17/17 해시 일치; 설치본 workflow suite 미완료(시간 제한). 제출 Windows summary 499/499 및 43 파일·1000회 기록 확인, 직접 Windows 및 현 버전 신규 설치 불가. 첨부 과거 D07 wheel은 현 소스와 불일치(7개 중 4개 동일, 10개 누락); 새 버전 검증 증거 아님.

## 4. 계약·구현 평가
| 영역 | 판단 | 근거/한계 |
|---|---|---|
| 채널 독립/모듈 분리 | 대체로 적정 | 엔진에 기존 쿠팡 프로그램/채널 Adapter 의존 없음. `_CHANNEL` NV/CP 경로 mapping은 향후 확장 시 중앙화 가능. |
| Session/Run | 정의된 합성 전이 적정 | K01/02/03/11, 기존 unit; 최초 정상 조회, P/F, 계정·업무일 관계. 실제 주문 판단은 DATA/CAN. |
| 원자성/고유성 | 검증 범위 통과 | SQLite FK/고유 인덱스, registry/audit 동일 txn, K06 및 기존 QA02. |
| Commit 불확실성 | 부분 검증 | 영속 reservation, no replay, history observation; K05/12 및 QA02. UNKNOWN을 미반영으로 처리하지 않음. |
| 자동 실행 예산 | 보수적 정책이나 문서 불일치 | 기존 3/3/3 상한과 현재 lifecycle 1/1/1 구현. 승인 계약의 구체 적용 범위 확정 필요. 실제 HTTP 예산은 후속. |
| R01/R02 파일/로그 | 부분 충족 | 같은 키 replay 및 기존 파일 대사 통과; F02/F03 경계 실패. 직접 API 혼용 금지. |
| M01/S01 경로/격리 | 부분 검증 | 신뢰된 격리 scope 및 소유자 모델. 직접 R03 경합 재현, Windows ACL/junction 실제 미검증. |
| M03/S05 자원 종료/증거 보존 | FAIL | F01 cleanup이 불일치 DB 삭제. 기존 1000회 연결 종료 시험은 통과. |
| 백업·복원 | 부분 충족 | 물리/의미 검증 및 비활성 후보 통과, cleanup 안전성과 백업 검증 불일치. 참조만 포함, 파일 자체와 외부 상태 복구는 미구현. |
| 운영 제한 S06/M04 | 유지 | 감사 자체 운영 접근 없음. 기존 M04 범위 유지. |
| J08~10/T01/T02/T05/D03 | 부분 개선 | 새 관리형 history/command; 기존 진단 3건 재현. 단발 혼용·실제 앱/receipt 관리 후속. |

## 5. 설계 차이 및 과잉 설계 평가
- `CORE_09_CONTRACT` §5의 각 3회/9회/60초와 `CORE_09_RUNTIME_PLAN` 및 구현 `workflow_runtime.py` 190–236의 각 1회/60초는 다르다. 더 보수적이므로 재실행 안전성을 약화한다는 근거 없음. 그러나 잠금·일시 장애 시 자동 복구 비용, 확정 미반영의 정상 재계획 기준과 기존 합성 OperationStore 정책을 혼동하지 않도록 문서의 적용 범위를 명시하고 사용자 확인. 계약의 enum READY/INTERRUPTED/BLOCKED 등도 실제 work/attempt 상태 RUNNING/SUCCEEDED/FAILED/PARTIAL(및 ROLLED_OVER)와 차이가 있다. 기능적 안전성 관점에서 명시적 매핑을 확정하면 되며 enum 추가 자체를 의무화하지 않음.
- `ARCHITECTURE.md` 3절의 과거 탐색 도구 및 구현 상태 문구는 현재 PROJECT_STATUS 기준으로 읽어야 한다. 여러 증분 결과서, 현행/역사적 D07 wheel을 명확히 분리. 채팅 변경으로 과거 계약을 임의 삭제하지 않는다. 동일 0.1.0 버전만으로 기준 구분 곤란; manifest/commit으로 고정.
- 전체 제품 5,321줄(17모듈). SQLite·표준 라이브러리와 관리형 경로 도입은 사내 물류에 적정. WorkflowStore/WorkflowRecoveryScope/WorkflowRuntime 및 OperationStore의 병존은 테스트 호환 때문에 일부 필요하나 실제 업무 진입은 WorkflowRuntime 하나로 유지. private API(`_attach_owned`, `_db`, `_guard`, `_gate`, `_root` 등) 교차 의존과 `object.__new__` 기반 재구성은 회귀 비용 증가; 안정된 factory/내부 경계에 집중하되 당장 큰 리팩터링 금지.
- `_ManagedStore._command`와 history에서 `_validate_history`→backup._snapshot→전체 registry/audit 및 projection replay를 반복한다. 로그 append마다 `_log_evidence`가 전체 파일과 행을 읽고 검증한다. 각 건마다 전 이력을 반복하면 누적 비용이 제곱 규모로 증가할 가능성; 실제 성능 결함으로 측정한 것은 아님. 평상시 해당 작업/행 및 트랜잭션 제약 확인, 전체 검증은 열기·장애 대사·백업·삭제 경계로 집중하는 대안을 검토하되 동등 안전성 확인 후 적용. 현재 F01은 그 삭제 경계에서 재사용하면 충분. 운영 규모 측정 전 범용 프레임워크/이벤트 소싱/분산 잠금 도입 불필요.
- 실제 응답 없음과 원본 저장 실패를 모두 unresolved로 남기는 구조는 업무 재개 비용을 높일 수 있다(진단 R05). 확정 실패의 안전한 종결과 UNKNOWN의 보존을 구분. 실제 API 실패 의미/변경 대사 정책은 Adapter 단계에서 검증하며 지금 가짜 응답/허위 실패로 해소하지 않음.

## 6. 테스트 적합성
499개는 lifecycle/rollover/실제 DB 원자성·연결/owner lease/재시작/ACK gap을 포함하는 유의미한 시험이다. 테스트 개수로 합격 판단하지 않음. 결함 3건은 삭제 경계에서 의미적 이력 검증, 중단 이후 이미 수신한 원본, 로그와 영속 요청 ledger의 교차 검증 누락으로 드러남. 초기 독립 시험 도구의 연결 정리를 보완한 후 재실행해 결과 일치. QA03 신규 K04는 정상 재접속 재사용 검증이며 그 자체로 실제 ACK 유실 주입 시험은 아님. 이전 QA suite 및 제공된 ACK gap 시험 결과와 구분. Windows summary만 있어 개별 실행 전수·설치 근거 부족. 사용자 PC Git/원본 최신성, 실제 전원차단, 장기 처리량, 다중 앱, 운영 NTFS, restore 활성화, 실제 주문 및 외부 API는 미검증. 운영 코드 및 DB 변경 없음.

## 7. 권고 및 게이트
F01·F02 P1 제한 수정 및 독립 재검증; F03 P2 함께 수정 권고. D07 Windows 새 설치 및 해시·실행 원문 확인. 명확한 기존 contract/enum 적용 범위 및 후속 R/D/V/CAN/T 관리. CORE-09 완료 및 QA-03 종결 보류. 승인된 로드맵에 따라 DATA-01 공식 착수 보류; 비민감 자료 요구사항·읽기 전용 연결 검증 설계·합성 시험 준비 병행 가능. ProductsDB 실제 연결은 독립감사 권한 밖이며 사용자 별도 승인/V02/V07-B 적용. 이번 HIGH 결함이 ProductsDB 읽기와 직접 기술 의존관계가 있다고 단정하지 않음. 정식 일정 변경은 사용자 권한. 전체 재감사/전면 재설계 금지 권고. 변경 영향 및 재현 테스트 위주로 재검증.
