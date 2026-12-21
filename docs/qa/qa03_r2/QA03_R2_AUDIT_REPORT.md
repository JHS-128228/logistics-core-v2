# QA-03-R2 제한 독립 재검증 종합 보고서

## 1. 판정
- 최종 QA-03: **PASS** (CORE-00~09 정의된 격리 개발 범위).
- F01~F03 VERIFIED 유지, F04 VERIFIED. 변경 영향 범위에서 추가 확인된 신규 구현 결함 없음.
- CORE-09 최종 종결 적합. DATA-01 공식 착수 가능 권고(격리 개발/비민감 구조 자료, 기존 읽기 전용 및 실제 연결 게이트 유지).
- 운영 DB/CompanyData 접근, 외부 API 호출, 운영 배포 및 기존 프로그램 이관 승인 아님. 최종 결정은 사용자에게 있다.

## 2. 버전 및 범위
대상 `logistics_core_project_QA3_R2.zip`, 0.1.0, SHA-256 `8e2f36f9d3e71dc1a3c5643de97b93c5dcf4aa965baa915ee59bac8d574f2f22`.
비교 R1 SHA-256 `cb85a8bb8f2251b80119e8a80ca7722664ad15b013db023d02a25b3ab2f0e9ad`, 직전 감사 기록과 일치. Git 및 PC 최신본 동일성 미확인. 가상환경/캐시/egg-info/build 제외한 파일 R1 271, R2 295; 변경 4, 추가 24, 삭제 0. 제품 모듈 17, 변경 2: workflow_runtime.py, workflow_recovery.py. 기존 테스트 코드 무변경, unit 8개 및 기존 QA03-R1 독립 원본 8개 추가. 상세 변경 목록 및 전체 파일별 SHA-256 별첨. manifest 49/49, wheel 및 실제 설치 모듈 17/17, QA03/QA03-R1 원본 20개 바이트 일치, 검사 전후 295/295 일치.

검토 기준: 프로젝트 상시 지침, QA03/QA03-R1 기존 감사 및 결함, R2 요청서/수정 결과/PROJECT_STATUS, CORE_09_CONTRACT §9~10, 변경 소스 및 연관 경계, 전체 설치 시험 및 Windows 증거. 요청서는 최소 범위로 취급. 변경 영향 중심, 전체 정식 재감사 아님.

## 3. 근본 원인 및 변경 영향
기존 `_validate_history`의 확정 무결성 오류가 실제 쓰기 guard까지 전달되지 않던 F04 문제는 `_hold_confirmed_integrity`를 통해 기존 scope `_integrity_hold`에 전달하여 해결했다. `_ManagedStore._command`의 읽기 검사 실패, `WorkflowRuntime.history`의 임시 store hold 전파, backup의 명시적 무결성 오류, cleanup의 dispatch 검사 실패에 연결. `_guard`, artifacts `_run(write=True)`를 재사용한다. 실제 DB 손상을 확인한 경우 scope 전체 신규 쓰기 제한, 정상 미완료/미해결/일시적 history 오류는 양성 손상과 분리. 이미 저장 확정한 원본/로그는 해당 안전한 읽기 경로에서 보존, 손상 DB의 미확정 증거 신규 기록은 제한. 정상 FAILED/PARTIAL 또는 미해결 명령의 늦은 수신 응답 보존 계약은 유지.

신규 독립 M01~M06 모두 통과. M01 cleanup의 dispatch 누락 탐지 후 타계정 신규 예약 차단, M02 실제 COMMIT ACK 유실 후 별도 read-only history의 손상 hold 전파, M04 기존 확정 증거 보존 및 신규 raw/log 쓰기 차단은 R1에도 실행했으며 3/3 실패, R2 3/3 통과. 시험이 실제 결함을 검출하는지 비교 확인. 기존 F01~F03 시험 포함 20개 재실행 모두 통과. 기존 R01~R03 직접 경로 세 가지 실패는 유지. 새로운 결함을 확인하지 못했다는 판단은 정의된 제한 범위 내이며 모든 결함 부재 증명 아님.

## 4. D01 계약
CORE_09_CONTRACT §9는 기존 OperationStore의 단계별 3회/총9/60초 정책과 관리형 WorkflowRuntime의 동일 command key 등록 1회/적용 1회/적격 대사 최대 1회, 60초 정책을 명시적으로 분리한다. _ManagedStore._command(runtime.py 145~240)에서 영속 예약 후 재실행하지 않음, time.monotonic에 따른 phase 진입 기한, 동일 소유자 대사 및 미반영 종결 기록을 확인. §4의 READY/INTERRUPTED/BLOCKED는 개념/관찰/차단 결과로, execution_attempts.state는 RUNNING/SUCCEEDED/PARTIAL/FAILED, work_executions.state에는 ROLLED_OVER 추가. §9~10과 변경 코드 일치. 이번 사용자 요청에서도 현행 정책 유지 및 문서 반영을 명시하므로 종결 조건 충족으로 판단. 별도 과거 채팅 원문 인증은 하지 못했으며 개발 측 문서의 승인 인용은 참고 기록이다. 단발 정책의 실무 편의/일시 장애 대응은 Adapter 검증 대상. 실제 외부 API 예산 계약 아님.

## 5. D07 증거 판단
Windows 증거 SHA-256 `0a55b0da8a07ca1cd725643355293e044ddd3283a3faed29ceceab5aaf819a70` 직접 대조. manifest SHA-256 `4e2fbd4f14d38ded68d9ff6aeb09067a89cc0dbcca7354d1895b817dedaa6c33`, wheel SHA-256 `1d112828eacc0fe97c40f7eca6b22843ca81a3f42d4e4ba25777855f8e5159b4` 동일. 전체 6개 COMMAND 및 EXIT_CODE 0: venv, offline pip, installed import/hash probe, 521 unit, 12 QA03, 8 QA03-R1. probe Python 3.12.10, 격리 venv, installed package 경로와 실행 interpreter 일치, 17개 검증. 모든 541개 성공 테스트명 및 순서 Linux 독립 실행과 일치, 세 OK summary, 마지막 성공 JSON. 실패/오류/skip 없음. 최상위 runner 종료코드 미기록은 그대로 남기며 0이라고 단정하지 않는다. runner는 임시 환경 context 종료 이후 최종 성공 JSON을 출력하고 return 0하는 구조이다. 이 증거는 목적(동일 후보의 Windows 신규 설치 및 전 시험 성공)을 충분히 입증하므로 D07 VERIFIED(제출 증거 검토 기준), 재실행 요구하지 않음. 실제 Windows 직접 시험/실행자 인증 아님. 독립 Linux 신규 설치 및 최상위 runner 0 직접 확인.

## 6. 유지보수성/잔존 위험
신규 모듈/외부 라이브러리/DB 스키마 변경 없이 두 모듈만 수정. 기존 guard 재사용은 적절하며 범용 상태 머신 불필요. 명시 오류코드 집합 유지보수 시 검출 경계·생산/소비 계약 회귀 시험 권고. hold 메모리 상태(재접속은 지속 손상 검증), 미관측 손상 매 요청 전수 검사 없음, 별도 증거 격리 저장소/운영 DB 복구 미구현은 명시된 범위 제한. 실제 손상 DB에 새 raw를 기록하지 못하는 정책은 정상 업무 중단(F02)과 구분; 향후 Adapter는 이미 받은 bytes의 안전한 보존/보고 절차를 정해야 한다. 현재 제품에 없는 운영 기능의 미구현을 신규 결함으로 집계하지 않음.

R01/R02 직접 호출과 원본·로그 복구, R03 실제 경로 경합, R04 다중 앱 공유 실행 제어, R05 미응답/확정 실패 종결, D02 운영 DB 경계, D03 실제 업무 영속 복구/복원, T01~T05 실행기 단순화 및 비용, V/CAN/DATA 계열 업무 데이터 검증은 기존 일정대로 유지. 데이터 연결·실제 API·운영 변경 및 배포에 대해 새로운 권한 부여 없음.

## 7. 한계 및 감사 결정
Linux 3.13.5/SQLite 3.46.1 일반 사용자 nobody. 제품 수정 없이 추출 사본/임시 DB/합성 자료, 실제 네트워크/API 미호출, 운영 DB 및 CompanyData 미접근. Windows 직접 실행/NTFS 실제 경합, 전원 차단, 실제 PC Git, 실제 운영 규모 성능, 실제 주문/외부 API, 전체 요구사항 추적 전수/변이 시험 미검증. 기존 직접 호출 실패와 진단 시험은 신규 합격 성과로 과대 해석하지 않음. 이번 신규 R2 시험은 소스 경로에서 별도 실행; R1 비교 실패 3개는 기준본 진단이고 R2 실적에 합산하지 않음. 전체 재감사 대신 제한 검증 선택, D07 증거의 종료코드 예외 수용, D01 문서 명확화 수용은 감사자 판단이다.
