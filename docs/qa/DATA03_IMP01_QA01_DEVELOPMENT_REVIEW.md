# DATA03-IMP01-QA-01 개발 측 독립 구현 감사 검토

- 대상: DATA-03-IMP-01 R1. 2026-12-03.
- 감사 대상 ZIP SHA-256: `42d8def4010fbbb4ecbeb07162c7ddefcdaaf04d77e021f1b51042ecb6a36cbc`.
- 수령 결과 ZIP SHA-256: `21e9337cc76a734565e2ea5ba81edebc94b6c22d5340eaa0eb5ea3e587f37ffe`.
- 원본 근거: `AUDIT_REPORT.md`, `FINDINGS.md`, `TEST_RESULT.md`, `VERDICT.md`, 3개 실행 로그 및 종료코드, 독립 시험 소스.

## 판정 및 결함별 대응

| ID | 감사 판정 | 개발 측 판단 및 범위 |
|---|---|---|
| D03-F01 HIGH | VERIFIED | 수용. 현재 신규 등록·봉인·코드 예약 계약만 종결. 미래 편집, 이관, 복원, 운영 경계에서 회귀 시험 필요. |
| D03-F02 HIGH | OPEN | 수용 유지. 권위 시점과 G05 해결 전 실제 동결·출고·재개 차단. |
| D03-F03 MEDIUM | OPEN | 수용 유지. 기대 버전 및 G03 관리 수정 계약 해결 전 관리 수정 차단. |
| D03-F04 MEDIUM | OPEN | 수용 유지. 실제 작업량 상한 및 G06 관련 조건 해결 전 실제 대량 포장/출력 차단. |

제한 격리 구현 PASS, 신규 확인 결함 없음. 관련 감사 종결 가능. 운영 적합성 INSUFFICIENT_EVIDENCE. 반려하거나 부분 수용할 신규 결함 없음. 이번에는 수정할 결함이 없어 구현 패치 및 독립 재검증 요청을 추가하지 않는다.

## 개발 측 대조 근거

- 감사 대상 ZIP SHA-256은 감사 보고서와 일치. 제출 manifest 62/62 확인. R1 배포본과 `product_master.py`, `test_product_master.py` 바이트 동일. R6 대비 기존 CORE 소스 17/17 및 CORE 시험 파일 27/27 바이트 동일. R7 재검토 패키지 대비 R11/R12 확정 문서 2/2 동일. 감사 결과 ZIP CRC 정상.
- `product_master.py`: `_schema_statements`, `_SCHEMA`의 명시적 키 충돌 및 변경 방어, WITHOUT ROWID, 봉인 전이; `register_product`의 동일 구성 비교·봉인·코드 등록; `_write`의 `_no_unsealed` 최종 검사 및 revision 동일 거래. 독립 A01~04/A10과 일치. 임의 private SQL/DDL이나 파일 변조까지 방어하는 것이 아님.
- `SyntheticProductMaster._write`, `ProductMasterRepository.read_codes`는 기존 `DisposableDatabase._run` 직접 호출. `database.py:_run`의 기존 ro URI/query_only, 트랜잭션 및 UNKNOWN/cleanup 차단 계약과 독립 A05~07/A09/A11/A12의 검증 내용 일치. 별도 DB 엔진 또는 재시도 구현 없음. `FOUND`는 내부 상품 식별 결과일 뿐 출고 가능 판정 아님.
- 감사팀 직접 실행: 20/20 신규, 521/521 CORE, 12/12 독립 = 553/553, skip 0. 원본 로그의 건수 및 세 종료코드 0 확인. Linux Python 3.13.5 SQLite 3.46.1 nobody. Windows 20/20(4.438초) + 521/521(127.054초)는 사용자 보고이며 감사팀 직접 실행이 아니다. 이번 개발 측 검토에서는 테스트를 재실행하지 않았다.

## 잔존 위험 및 후속 범위

- G01 외부 식별키, G02 운영 DB 경계, G03 영속 요청/결과 대사 및 관리 쓰기, G04 복원 정체성, G05 실제 업무 동결/연결, G06 미확정 운임·물리 계약 유지. 각 관련 기능 구현/활성화 전 필요한 조건 해결. 기존 F08 OPEN/F12 유보/합성 반출 FAIL 및 QA01~03/GOV01 판단 변경 없음.
- 정상 거래 외 임의 SQL의 commit 방지는 현재 보장하지 않는다. 공개 등록 경로만 대상. no-op 영속 영수증과 요청 재시도 대사는 G03에서 해결한다. 실패 DbResult는 ok를 검사하며 UNKNOWN 임의 재시도 금지. 단일 소유자·스레드 및 합성 한도 256 유지(운영 한도 아님).
- 다음 후보: 포장·운임 관련 기준정보 및 순수 계산의 격리 구현. 기존 R11/R7 계약과 실제 R1 DTO/공통 거래 연결을 검토하고 사용자 범위 승인 및 관련 선행 조건 충족 후 착수. 합성 상한을 명시하고 실제 업무량 상한과 구분. 물류용 읽기 전용 원칙 유지. 기존 공통 엔진 또는 동일 계산 책임의 반복 구현 금지. 실제 출력/업무 동결/운영 연결·생성/이관·복원·API 미승인.
- 이번 변경: 본 감사 대응 기록, PROJECT_STATUS 및 DEVELOPMENT_HANDOFF만. 소스·테스트·DB·확정 요구사항·공통 정책 변경 없음. 사용자 PC 적용/현지 파일 해시/Git/환경/운영 검증 미확인.
