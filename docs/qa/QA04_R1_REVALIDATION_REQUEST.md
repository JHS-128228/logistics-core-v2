# QA-04-R1 제한 독립 재검증 요청서

감사 대상: QA04_R1_REMEDIATION_20261201 후보. 기준 QA-04 FAIL(등록 F01~F06, D01, R01 및 기존 R03). 이 문서는 개발 측 수정 기록으로 독립 판정을 대신하지 않는다.

## 목적
실제 조회 자료를 안전하게 로컬에 확보하는 조건과 합성 자료를 외부 반출하는 조건을 분리하여 검증한다. 별도 제품 개발이나 공통 엔진 재감사는 요구하지 않는다. 감사자는 필요 시 영향 범위 및 위험을 독립 확대한다.

## 자료 및 변경
- `scripts/prepare_data02.py`, `tests/unit/test_data02_prepare.py`, `tests/unit/test_data02_qa04_r1.py`
- `docs/qa/QA04/` 감사 원본, `QA04_DEVELOPMENT_REVIEW.md`, `QA04_R1_REMEDIATION_RESULT.md`, `QA04_R1_LINUX_EVIDENCE.txt`, `QA04_R1_WINDOWS_SUMMARY.txt`
- `docs/logic/domain/DATA_02_SOURCE_SHA256.json`, `DATA_02_READ_SCOPE.md`, `docs/PROJECT_STATUS.md`
- Linux 자체 63/63 + 원본 독립 시험 개발 재실행 20/20. Windows 사용자 제출 63/63 PASS(24.599초), 계획 JSON 일치, 두 잠금 false. `QA04_R1_WINDOWS_SUMMARY.txt` 참조. 개별 로그·Python 버전·PC 해시·Git 미확인. 실제 API/운영 DB 미접근. 기존 CORE 및 DATA-01 소스 무변경.

## 확정 제약
26종 읽기 전용 범위(쿠팡 14/네이버 12); 실제 상태 변경 API 금지. 네이버 묶음배송 목록 GET은 부수 효과로 제외. 읽기 POST만 허용, 인증은 별도. 원본/인증정보/실제 요청 메타/운영 DB 외부 반출 금지. `LIVE_ENABLED=False`, `EXPORT_ENABLED=False` 유지. 기존 CORE 종결 및 운영 게이트 유지.

## 주요 검증 제안 (범위 제한 아님)
1. F02~F05: 요청 계약, 응답 봉투, 오류/호출 중단, journal·호출수·원본 무결성, 부분 배치, 로컬 실패, 재호출 없음, 인증 기록 비보존. 기존 시험 A07~A12/A18/A20 및 독립 새 사례.
2. F01/F06/D01/R01: route/path/type, dynamic key, 상태 코드 위치, 합성 값 및 관계, 미승인 경로, ZIP 안전성. 로컬 구조 보고서 자체의 공유 금지와 실제 미확인 스키마 처리. 전체 실응답 반출 준비도와 좁은 합성 후보의 자체 시험은 구별.
3. R03: Linux/Windows 경로 경합, native handle 및 기존 CORE ACL 재사용, 읽기 권한/실제 비공유 저장소 전제, 기존 read/mkdir/ZIP 발행 경계. Windows 모의 자체 시험 제출 결과와 실제 native 경로/권한 시험의 미확인 상태를 구분. 새로운 도구가 기존 CORE 또는 운영 데이터에 부수효과를 주지 않는지 검토.
4. 양쪽 잠금 독립, 수집 실행 시 외부 ZIP 미생성, replay/구조 확인에서 인증·네트워크 미호출, 신규 route 금지.

## 독립 최종 판정
- 실제 읽기 수집 활성화 적합성(소량·로컬 전용 조건 가능 여부 포함)
- 합성 반출 적합성(실제 스키마 확인 전 보류 여부 포함)
- DATA-02C 종합 자료 분석 착수 조건

모의·격리 합성 자료만 사용. 실제 CompanyData, 운영 DB, 인증정보, 운영 API 접근 금지. 감사 코드/제품 소스 수정 금지. 필요한 검증 및 판정은 독립 감사자가 결정한다. 기존 감사 테스트 재현 결과를 유일한 정답으로 강제하지 않는다. 실제 실행하지 않은 검증을 성공으로 보고하지 않는다. 결함별 재현, 심각도, 판단, 잔존 위험 및 추가 조건을 기록한다.
