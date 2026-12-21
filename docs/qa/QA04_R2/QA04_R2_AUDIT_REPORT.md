# QA-04-R2 제한 독립 재검증 종합 보고서

## 식별 및 범위
- 대상 `logistics_core_project_QA4_R2.zip`, QA04_R2_REMEDIATION_20261201. SHA-256 `044a72b82e7a51117a5b11276bcb48a462c5ff6c54146510f48a45290356446e`.
- R1 ZIP 해시 `b4bfecbcd273c56036e6de09db7aef48e3521790494fbc99f2ce005256fe49d9` 이전 감사와 일치. 이번 추출 기준(.venv, .git, __pycache__, pyc, egg-info 제외): R1 348, R2 368개 파일, 기존 5개 수정, 20개 추가, 삭제 0. 이전 보고서 파일 집계 기준과 동일하다고 가정하지 않음. R2 검사 전후 368/368 동일, ZIP CRC 정상, manifest 8/8, CORE 소스 17/17 동일. 기존 감사 독립 코드 2개 바이트 일치. 변경 테스트 1개는 private 확인 인자 추가로 기대 실패 유지. 실제 PC/Git 미확인.
- F07, 파일 경계, 초기 수집 제한, preflight/활성화 및 관련 회귀. R2 요청/수정결과/Windows 요약/Linux 원문/PROJECT_STATUS/manifest/설계 및 이전 독립 보고서와 실제 소스 대조. 실제 공식 API 목록은 R1과 동일(26, GET 23/POST 3; 인증 별도, 9 제외·보류). 신규 공식 스키마 전수 연구는 변경 범위 밖. 제품 CORE 541개 재실행 불필요.

## 핵심 결과
- CONDITIONAL_PASS. F01~F06 VERIFIED 유지, F07 VERIFIED. 신규 확인 기존 누락 F08 MEDIUM OPEN. 기존 R03/R01/D01 별도 유지. 세부 FINDINGS/TEST_RESULT/VERDICT 참조.
- Linux 일반 사용자 Python 3.13.5. 개발 75/75, 최초 독립 20/20, R1 독립 9 OK/1 오류(과거 B07 취약 결과 기대가 새 방어로 차단됨), 신규 9/10(F08). R2 115 실행, 113 unittest OK, 1 실패, 1 오류. B08/B09 위험 재현이므로 합격 건수와 안전성을 혼동 금지. R1 비교 C09 별도 1회 실패. 원본 테스트 변경 없음.
- F07: preflight_rejected 및 거부 원인 재검증/카운터/증거 비교. 독립 B03 및 C01~C04 통과. 기존 구형 거부 journal 자동 마이그레이션 미지원, 원본 보존.
- 호출 상한: Client._send 382~390행과 Collection.get 494~498행, collect 557~562행, run_live 1121행 PILOT_CALLS=10. 실제 진입 경로 C05에서 모의 쿠팡 10/네이버 인증 1+조회 9. 429 마지막 슬롯 C06에서 원인 보존·11번째 없음. 모의 전송·bcrypt 연산 및 Windows guard/ACL 모의; 실제 API 인증 아님. 일회 실행 한도이지 누적/다중 앱 한도가 아님. 600 일반 모의 한도를 실수집 상한으로 사용하지 않음.
- 파일 경계: read_handle/read_safe 188~245행. Linux no-follow/dirfd, fstat identity 및 link 검사. C07/C08 차단. 기존 쓰기 시 symlink 교체 A17 차단. Windows CreateFileW/부모 handle/공유 읽기만/링크수 검사 코드를 검토했으나 직접 실행 없음. preflight 1077~1098행 및 run_live 1101~1125행은 fixed NTFS/신뢰 ACL/원본과 인증파일 사적 경계 및 명시 확인 요구. 운영자 비공유·비동기화 전제 자동 증명 아님. F08 보고서 목적지 private 검사 누락은 raw 자체와 구분, 로컬 보고서 전 수정.
- Windows 제출 요약은 75/75(31.812s), Python 3.12.10, bcrypt 5.0.0 설치 후 합성 probe 성공, PREFLIGHT_METADATA_OK 및 core_import/private_acl_check true, live_calls=0, export_created=false. 설치 후 75개 미재실행/개별 로그·PC 해시 미확인. 의존성 검사 목적은 제출 범위 충족으로 인정, 전체 Windows 경합 및 현지 버전 동일성은 미검증. 신규 audit probe는 native 핸들/해시를 확인하기 위한 제한 도구(Windows 미실행). 기존 동등 증거 대체 가능. 관리자 권한으로 안전 차단 우회 금지.

## 세 가지 판정 및 다음 절차
1. 제한적 실제 원본 수집 조건부 적합. 운영자의 사적 경계 확인, 현지 소스 및 import boundary 해시/폐기용 native 경계 증거, 별도 승인과 제한적 활성화 패치 확인 이후 한 번의 pilot 허용 권고. EXPORT_ENABLED=False, 조회 외 업무 변경 금지. F08 처리 전 보고서 생성 금지. 실제 수집 결과 부족·오류·부분 완료 그대로 기록하고 사용자 승인 없는 반복 실행/확대 금지. 실제 읽기 원본 및 인증·요청 journal 로컬 전용. 최초 10회는 주문 목록 중심이며 26개 조회의 실증이 아님.
2. 합성 JSON/ZIP 외부 반출 FAIL. ZIP 발행, 구조·수치 재식별, 실제 schema 및 출력 경계 검토 후 별도 제한 감사/승인. 현재 전체 스키마를 추측해 개발할 필요 없음.
3. DATA-02C 조건부. 공개/독립 합성 분석 가능, 실제 자료 분석은 적법한 수집 및 안전한 로컬 환경/반출 조건에 따름. 실제 매핑/DB 확정 유보.

## 검증 한계 및 판단
실제 Windows/NTFS, 실 API 권한, 실제 계정 합산 호출량, 실제 개인정보 재식별, 운영 환경/DB/CompanyData/Git 미검증. 실제 API, DB, 인증정보, 운영 경로 접근 및 제품 소스 수정 없음. Windows 증거를 직접 실행으로 보고하지 않음. 제한 검증 범위, F08 MEDIUM/비차단(단 보고서 전 필수), R03을 신뢰 경계 조건부로 처리, 전체 감사 반복 불필요는 감사자 독립 판단. 최종 위험 수용 및 활성화 승인 사용자 결정.
