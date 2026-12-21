# QA-01-R3 수정 결과
기준일 2026-11-30. 감사 대상 원본 + R1/R2 패치 기준. 버전 0.1.0 개발 중, Git 미확인.

| 결함 | 판단 | 변경 및 검증 |
|---|---|---|
| F05 | 수용 | EventLog.storage 반환 사건의 error_code/warning/cleanup_error 기반 work_view 한국어 원인/조치; 게시 결과 및 기록 상태와 분리. F12 및 신규 테스트 통과. |
| F06 | 수용 | OperationContext.auth_parent_ref, execute/_run 및 record_attempt로 인증/갱신 역할 구분. 부모 요청 추적, 실제 호출 번호 영속 계약은 후속. F13 및 갱신 성공/실패/예산 검증 통과. |
| F07 | 수용 | LogError와 _emit: 최초/마지막 I/O 코드, 최종 중단 사유, 시도 횟수, 재시도 상태 및 불확실 append 보존. F14 및 신규 경계조건 검증 통과. |

기존 코드/테스트 변경 범위: retry.py, event_log.py만 수정, 신규 test_core_qa01_r3.py 15개. 기존 221개 테스트 변경 없음. 기존 제한 및 호출 예산 정책 유지. 구현 결정: 제어 중단 시 LogError.code는 최종 중단 사유, 결정적 I/O 실패 시 기존 코드. 독립 감사의 요구와 기존 스크립트 호환을 검증. 인증 갱신 역할은 내부 문맥으로 명시. 실제 Adapter 연동 검증 전 호출 번호 할당 보장하지 않음.

Linux Python 3.13.5: 전체 236/236 PASS, skip 0. 원본 독립 38 중 34 PASS, 4 FAIL, ERROR/skip 0. 독립 테스트는 무변경. 남은 F06(감사 위험 R01), F16(R02), F19(R03), R14(R04). 실패는 실제로 남아 있으며 면제하지 않음. 별도 격리 TEST CORE-05 probe 통과. 테스트 주입 범위 문제를 수정 후 전체 재실행. 실제 운영 API/DB/인증정보/CompanyData 접근 없음.

R2 Windows 221 PASS 사용자 보고. R3 Windows 미실행, PC 전체 소스/Git 미확인. 후속 R4/R5 및 CORE-06 선행 계약 검토, 독립 재검증과 사용자 결정 필요. 감사 FAIL 유지. 모든 기존 게이트 유지.
