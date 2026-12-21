# QA-04-R2 수집 안전성 제한 독립 재검증 요청

대상 QA04_R2_REMEDIATION_20261201, 기준 QA-04-R1 CONDITIONAL_PASS, F01~F06 VERIFIED, F07 OPEN. 상세 수정·시험·제한은 QA04_R2_REMEDIATION_RESULT.md, QA04_R2_LINUX_EVIDENCE.txt 및 docs/logic/domain/DATA_02_SOURCE_SHA256.json, PROJECT_STATUS.md 참조. Windows 결과는 QA04_R2_WINDOWS_SUMMARY.txt 참조(사용자 제출 요약). 실제 PC/Git 해시 미확인.

독립 판정은 F07 및 수집 승인 조건에 집중하되 범위를 제한하지 않는다. 기존 26개 읽기 전용 경로와 9 제외/보류, 변경 API 금지, 최초 10회/채널 인증 포함, 401/429 중단, 원본 로컬 전용, 수집/반출 별도 승인 유지. 운영 API, 운영 DB, 실제 CompanyData, 인증정보 접근 금지. 제품 소스 변경 금지. 합성 파일/모의 API로 시험하고 Windows 실제 실행 여부 및 제출 증거를 구분한다.

검토 제안: F07 거부 기록 위조·정상 요청 계약·원본 보존, 호출 상한 우회·인증 카운터, 실제 진입 경로, native read/write 경합 및 권한/기밀성·상속 ACL·부모 경계, metadata-only preflight, 운영자 비공유/비동기화 확인의 한계, 잠금 유지. 기존 원본 B07은 취약 동작을 기대한 진단이라 현재 오류, 신규 방어 시험 및 독립 기대값으로 판단. B08/B09 잔존 위험, 전체 실응답 스키마 미확인으로 반출은 별도. CORE 전체 반복 감사 불필요.

판정: F07 수정 적합성; 제한 실제 로컬 수집 활성화 조건; 외부 반출 판정 및 DATA-02C 착수 조건. 필요한 추가 시험·최종 판정은 독립 감사자가 결정한다. 사용자 PC Windows 및 운영 환경 검증과 활성화 별도 승인 전 LIVE_ENABLED=False, EXPORT_ENABLED=False. 실제 운영 자료는 감사에 포함하지 않는다.

## Windows 제출 결과 (2026-12-01)
- 기존 75/75 PASS, 31.812초. PLAN_ONLY, 초기 10회/채널, 26개 조회, 9개 제외·보류, 두 잠금 false, live_calls=0.
- bcrypt 미설치로 사전 점검 차단 → 동일 venv bcrypt 5.0.0 설치 → 합성 probe True → PREFLIGHT_METADATA_OK (Python 3.12.10, core_import/private_acl_check=true, live_calls=0, export_created=false). 설치 이후 75개 시험은 재실행하지 않았다.
- 운영자 비공유·비동기화 확인은 아직 필요. 실제 경로 경합 전체 및 인증 내용, 실제 API 호출 미검증. 사용자 PC 파일 해시·Git·전체 시험 로그 미확인.
- 위 결과는 개발 측 직접 Windows 실행 또는 독립 승인으로 해석하지 않는다. 독립 검증자는 수집 활성화 적합성을 별도로 판단한다.
