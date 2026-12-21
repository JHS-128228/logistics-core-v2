# CORE-09 중간 구현 — Session·Run 내부 상태 전이

2026-11-30 | 개발 측 Linux·Windows 자체 검증 PASS | CORE-09 전체 완료 아님

## 기준 및 변경
- 사용자 갱신 `logistics_core_project.zip` (SHA-256: 46b5ff641d2d5a81180217ca9be22de17dd35cc99244bf5ab548c639e7f1f6db)의 소스/시험/설정 34개가 QA02_REMEDIATION_SOURCE_SHA256.json과 일치했다. 승인 CORE-09 설계 ZIP 3개 문서를 반영했다. 기존 제품 파일과 시험 427개는 변경하지 않았다.
- 신규 `src/logistics_core/workflow_store.py`: 고정된 합성 lifecycle 명령 `initialize`, `begin`, `finish_query`, `pause`, `resume`, `freeze`, `revise`, `finish_close`, `history`, `state`, `cleanup`. `DisposableDatabase._run`/명시적 close, 정규 식별번호를 재사용한다. 새 격리 DB 생성 시 기존 `_SCHEMA`의 operation_kind/target_kind CHECK를 한정 확장하고 기존 형식 `operation_registry`/`audit_trail`에 WORKFLOW_TRANSITION의 원자적 기록을 저장한다. 기존 OperationStore 자체 변경이나 기존 DB 마이그레이션은 없다. 별도 신규 업무 이벤트 원장은 만들지 않았다. 기술 명령의 최초 번호 할당과 상태 전이 및 audit/evidence가 한 트랜잭션에서 반영되며 등록/적용 예산이 있는 기존 관리형 실행기와의 통합은 아직 아니다.
- 합성 초기 Q 성공 전 OPEN 없음; 동일 Q 실패 후 E 재개; 계정 독립; Q/P/F 번호 분리; 0건 P/F 빈 Run 없음; 최종마감 정상 근거 전 CLOSED 금지; 대기 Run의 내부 조회는 자체 상태만 변경; 재개 시 기존 Run 유지; 최초 범위 보존, 이후 revision 및 합성 HELD/EXCLUDED/ELIGIBLE 상태; 고정 명령 키 동일 payload 재요청은 이전 결과/감사 기록 검증 후 반환, 다른 payload 차단. 교차 계정 session FK 차단. 감사/registry 삽입 실패 시 전체 rollback. Commit ACK 유실 시 UNKNOWN 및 자동 쓰기/정리 차단.
- 기존 제품과 새 WorkflowStore는 모두 합성 전용이다. 외부 API 요청/실제 출고/취소 판단을 하지 않는다. 합성 EVIDENCE 토큰은 실제 주문 또는 출고 증거가 아니다.

## 시험 결과
Linux Python 3.13.5, `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests/unit -p "test_core_*.py" -v`: 442/442 PASS (기존 427 + 신규 15), 실패/오류/skip 0. 신규 시험과 전체 회귀 실행 및 신규 검증 도구를 직접 실행했다. 전체 회귀에 기존 1000회 연결 종료 시험 포함. Windows 신규 실행/신규 설치/독립검증/전체 PC 파일 및 Git 미확인. 시험 로그 `CORE_09_LIFECYCLE_TEST_RESULT.txt`. 검증 도구는 실제 테스트 개수를 파싱하고 핵심 시험 통과를 확인한다. 기준 파일 해시 36개.

## 완료 조건 대비 진행 및 제한
- S09-01~09, 12, 14~17의 내부 상태/범위/원자성 사례는 합성 시험으로 부분 검증했다. S09-10~11 전날 자동 대사/이월: 이전 OPEN 보존 및 신규 시작 차단만 구현; 원자적 이월은 미구현. S09-13 실제 별도 프로세스 공유 잠금은 기존 시험만 유지. S09-18~25 중 ACK 유실 후 보존/차단과 기존 과거 명령 조회만 확인; 재접속·영속 예산·대사·미반영 종결·J08~10 통합 해결 미완료. S09-26~30 R01/R02 및 관리형 실행기/AccountGate 연계 미완료. S09-31~32 백업 검증 확장 미완료; 기존 create_backup은 새 WorkflowStore 타입을 거부함을 검사했다. 복구 후보 적합성에 관한 성공 주장을 하지 않는다. S09-33~34는 기존 DB 회귀 및 Linux에 한정. S09-35 실제 통합 결과 미구현.
- 추가 제약: 현 단계 상태 집합은 RUNNING/SUCCEEDED/FAILED/PARTIAL, Run IN_PROGRESS/COMPLETED뿐이다. 이전 OPEN 시 자동 시작 금지; 실제 업무 재개 정책을 변경한 것이 아니라 미구현 경로 차단이다. 알려진 과거 결과는 정상 연결에서 조회 가능하지만 현재 DB 자체가 불확실하여 차단된 경우에도 읽기 허용하는 J10은 아직 해결되지 않았다. 현 명령은 성공 커밋된 key의 중복을 방지한다. Commit ACK 유실의 실제 제품 대사/번호 할당 복구는 아직 없다. 예외 처리/경로 검증은 기존 경계를 재사용하며 전체 업무 제어/로그 연계는 후속. 명령 기록은 work 단위 snapshot을 저장하며 실제 규모/장기 감사 데이터 크기는 미측정.
- 기존 QA-01/02 PASS와 후속 검증 의무는 유지. CORE-09 전체 완료 및 QA-03 착수 금지. 운영 DB/CompanyData/API 접근 없음. DATA 일정과 CAN/V 검증 의무 변경 없음. 별도 정식 중간 감사 추가 없음.

## 적용
패치는 기존 development 아래에 해제. 선택적으로 `python scripts\core09_lifecycle_check.py` 실행. `CORE09_LIFECYCLE_WINDOWS_VERIFIED`는 이 중간 구현의 Windows 검증이며 `core09_complete:false` 유지. 다음 개발은 전날 이월·관리형 실행기·영속 복구·raw/log 및 백업 통합이며 전체 CORE-09 완료 이후 QA-03.


## Windows 검증 후속 기록 (2026-11-30)
사용자 제출 실행 결과 442/442 PASS (58.059초, Python 3.12.10), 기준 소스 해시 36/36 일치, 1000회 실제 연결 종료, 핵심 lifecycle/scope_revision/atomic_transition/commit_uncertainty_block 검증 true. 운영 DB/CompanyData/API 접근 0. `CORE09_LIFECYCLE_WINDOWS_VERIFIED`, `core09_complete=false`. 원문 별도 보존. 위 Linux 시험 당시 Windows 미실시 기록은 역사적 기록이며 현재 중간 구현의 Windows 검증은 완료됐다. 신규 Windows 설치, 프로세스 재접속, 관리형 실행기 및 백업 연계, 독립감사 등 위 미완료 조건은 그대로 유지한다. 이번 문서 갱신에서 추가 시험 실행이나 제품 코드 변경 없음.
