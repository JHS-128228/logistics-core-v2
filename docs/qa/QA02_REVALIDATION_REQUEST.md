# QA-02 R1 — F01~F03 독립 재검증 요청

대상: logistics-core 0.1.0 / CORE-08+M04 / QA-02 F01~F03 수정본. 원 감사 ZIP SHA-256 `2052718ffc9f62f02c6346153b700683baf83d217fefb5eb2640b174a9dfd6db`, 기존 FAIL. 수정 대상 전체 파일 목록은 `QA02_R1_PACKAGE_SHA256.json`(자기 자신 제외); `QA02_PACKAGE_SHA256.json`은 최초 감사의 역사적 목록이다. 현재 ZIP 해시는 인계 메시지에 별도 제공한다. 최신 PC 전체/Git 미확인.

## 변경 및 개발 측 검증
F01 HIGH, F02/F03 MEDIUM 모두 수용. 반려 없음. `QA02_REMEDIATION_RESULT.md`에 변경 함수, 원인, 수정 전후, 영향 범위 및 잔존 위험 기록. `QA02_REMEDIATION_CHANGE_SHA256.json`의 5개 파일 변경 전후와 기준 manifest 34개를 대조했다. 기존 테스트 파일 불변.
- F01: 관리형 submit_with_retry에서 단계별 결과 및 작업번호·시도 이력 보존, 일반 제어 오류와 Python 인터럽트 경로 검증. 단발 submit/reconcile 보조 경로의 같은 계약은 미확대.
- F02: 새로운 불확실성 시 최신 대사 표시 초기화, 과거 이력 유지.
- F03: 복사 정확성과 복구 적합성 구분, 합성 registry/audit/버전 이력 최소 정합성 검사. 실제 업무 스키마의 검증 아님.
- Linux 기존 403+신규 24=427/427 PASS, QA02 원본 개발 측 재실행 18/18 PASS, QA01 최초 35/38(R01/R02/R03), 재감사 14/14·13/13·6/6 PASS. 원문 QA02_REMEDIATION_TESTS.txt.
- Windows 사용자 제출 `QA02_REMEDIATION_WINDOWS_VERIFIED`: 427/427, 63.204s, Python 3.12.10, source_match 34/34, 세 결함 검증 및 실제 연결 종료 1000회, 운영 접근/API 0. 원문 QA02_REMEDIATION_WINDOWS_EVIDENCE.txt. Windows 직접 실행 및 전체 verbose 로그 미확인.

## 독립 재검증 요청
수정 효과, 변경 영향 범위의 회귀, 새로운 결함 가능성을 독립적으로 검토한다. 개발 테스트를 유일한 기대값으로 삼지 않는다. 기존 시험 외에 필요하다고 판단하는 독립 시험을 수행한다. QA-02 종결 및 CORE-09 착수 가능 여부, 잔존 위험의 해결 시점 및 차단 여부를 독립적으로 판단한다. 전면 재감사를 의무화하지 않으나 감사 범위와 최종 판정은 감사 측에서 결정한다. 실용성·복잡성·유지보수성 검토도 유지한다.

실행 예: `python scripts/qa02_remediation_check.py` (격리 환경). 이전 버전용 검사 스크립트 및 해시 목록은 역사적 자료. M04 실제 경로 시험은 이전 사용자 승인 범위에서 수행했으며 이번 감사에서는 실제 경로를 사용하지 않는다. 운영 DB·API·인증정보·실제 주문 자료 접근 금지. R01~R04, D/V/CAN/T 및 DB01~44 후속 검증 의무 유지. 강제 종료 후 영속 복구, 다중 실행자 연계, 운영 경로 연결/복원 활성화, 최신 깨끗한 Windows 설치는 미검증. QA-01-R3 PASS 유지, QA-02 FAIL은 독립 판정 전까지 유지.
