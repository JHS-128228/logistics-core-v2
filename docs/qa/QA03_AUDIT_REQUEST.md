# QA-03 — 공통 물류 엔진 종합 독립감사 요청서 (인계용)

- 기준일: 2026-12-01
- 대상: logistics_core_project, package 0.1.0, CORE-09 통합 구현 후보. 원본 첨부 ZIP SHA-256 `d7575a7608fced4631bac999e960a694c7cc9300aaf44aebe863c6ea101900b1`. Git 커밋 미확인. 실제 감사용 ZIP 선별 후 그 ZIP의 별도 SHA-256을 산출할 것. 본 문서 패치는 제품 코드를 변경하지 않는다.

## 목적
공통 엔진 전체의 설계·구현·회귀·복구 안전성 및 다음 DATA-01 착수 적합성을 독립적으로 판단한다. 기존 QA-01-R3/QA-02-R1 결과의 유효 범위와 CORE-09 통합 변경 영향을 검토하되, 이전 판정을 신규 구현의 합격 근거로 자동 승격하지 않는다.

## 제공 및 참조 자료
- `docs/PROJECT_STATUS.md`, `docs/ARCHITECTURE.md`, `docs/GLOSSARY.md`, `docs/logic/policy/NEW_ENGINE_SCOPE.md`, `docs/logic/domain/CORE_09_CONTRACT.md`, `CORE_09_TEST_PLAN.md`, `CORE_09_RUNTIME_PLAN.md`, `CORE_09_INTEGRATED_RESULT.md`, `CORE_09_INTEGRATED_SOURCE_SHA256.json` 및 기존 감사 기록.
- 제품 소스 17개, 단위 테스트 파일 25개, 스크립트 20개, pyproject.toml. 가상환경/캐시 및 운영 데이터·인증정보는 감사 전달 대상에서 제외하고 선별 ZIP을 만들 것.
- 변경: 신규 workflow_runtime.py, workflow_artifacts.py, 해당 테스트 2개, core09_integrated_check.py; 기존 _db_boundary.py, account_gate.py, backup.py, event_log.py, workflow_recovery.py 수정(직전 468개 기준). 전체 CORE-09 변경은 각 증분 결과 문서 참조.

## 자체 검증 결과
- 사용자 Windows Python 3.12.10: 499개 PASS, 110.613초, 기준 43/43 해시 일치, 연결 종료 1000회. 직접 Windows 실행 및 전체 로그 확인은 아님.
- 개발 측 신규 Linux Python 3.13.5: `python scripts/core09_integrated_check.py`, 499개 PASS, 25.531초, 기준 43/43, 연결 종료 1000회. 운영 DB/CompanyData/API 0(스크립트 보고). 원문 CORE_09_HANDOFF_LINUX_20261201.txt.
- 이전 감사 원본 개발 측 재실행의 QA01 35/38 및 J08~10 진단 재현은 해결 판정이 아님. 해당 증거는 CORE_09_INTEGRATED_RESULT.md 참조.

## 알려진 위험·제한 및 검토 요청
- 관리형 진입점과 기존 직접 API의 혼용 가능성, R01/R02 직접 경로의 잔존 실패, R04 공유 guard, D03 및 J08~10/T01/T02/T05의 실제 적합성.
- 중단/ACK 유실/UNKNOWN, 미반영 확정 근거, 영속 번호·예산·이력, DB·파일 간 crash gap, 백업 참조·복구 적합성. D07 현 Windows 신규 설치 확인.
- 단일 scope 앱 소유권, 신뢰 receipt, 격리 DB 전제; 실제 운영 attach, 다중 독립 앱 병렬 운영, 실제 HTTP/API/업무 데이터, 복원 활성화는 검증되지 않음. DB 백업은 raw/log 내용 자체가 아니라 참조를 포함한다. R03/D02/V/CAN/DATA의 기존 검증 일정 유지.
- 운영 DB/CompanyData 접근, API 호출, 운영 데이터/개인정보/인증정보 사용 금지. 기존 쿠팡 프로그램의 이관·변경은 범위 외.

위 목록은 감사 범위를 제한하지 않는다. 독립 감사자가 자체 계획과 추가 시나리오, 기대값, 위험 분류 및 판정을 결정하고, CORE-09 완료 적합성 및 DATA-01 착수 차단 여부를 별도로 제시해 달라. 실제 Windows 실행이 불가능하면 미검증으로 명시한다. 개발 측 후보 상태를 감사 합격으로 전제하지 않는다.
