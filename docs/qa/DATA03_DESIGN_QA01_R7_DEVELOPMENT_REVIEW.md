# DATA03-DESIGN-QA-01 R7 — 개발 측 독립 재검토 대응 기록

기준일: 2026-12-03. 대상: R7 문서 보완 제안. 사용자 구현 승인 대기.
원본: DATA03_DESIGN_QA01_R7_INDEPENDENT_RESULT.zip (AUDIT_REPORT.md, VERDICT.md, integrity.txt, design_boundary_probe.py/txt, independent_changes.diff).
원본 결과 ZIP SHA-256: f7207e1beb146834e2a8c186c1675db21175da30e3bba58e28b777174c2cd05f

## 판정 및 검토
- 독립 판정: R7 방향 CONDITIONAL_PASS, 승인된 내부 격리 구현 한정. R6 원안 전체 구현 FAIL 유지. 운영 미승인/INSUFFICIENT_EVIDENCE. 신규 확인 설계 결함 없음. 전면 반복 설계 감사 및 신규 범용 CORE 불필요.
- F01 HIGH 수용·OPEN: 봉인·불변 설계 적합. 실제 DDL, 등록 거래 소유자의 commit 직전 최종 상태 검사, 조회 시 봉인/활성/구성 확인 필요. INSERT/UPDATE(OLD/NEW)/DELETE, 부모 ID 변경/삭제, 예약 코드/물품의 REPLACE 우회 방어, recursive_triggers 실제 연결 조건 검증. 동일 구성 복수 발견 임의 선택 금지, 비활성 기존 구성 자동 활성 금지. 재사용/신규 등록의 원자성과 rollback/UNKNOWN 확인.
- F02 HIGH 수용·OPEN: 권위 시점/허용 시간차/발행 전 안전 변경/이미 발행/UNKNOWN/재개 및 정상·HELD 처리 사용자 결정과 실제 WorkflowStore 거래 연결 검증 대기. 단순 revision 재조회는 무경합 보장 아님. 실제 동결/출고 차단.
- F03 MEDIUM 수용·OPEN: 기대 버전 설계 적합. 삭제/재등록 시 토큰 재사용 방지, 부모 집합 및 다행 기대 상태, DTO 토큰, no-op 영수증과 revision 구분 필요. 관리 수정 및 자동 재시도 제외. SyntheticPlan 직접 전용 금지.
- F04 MEDIUM 수용·OPEN: divmod 압축과 사전 한도 검사 적합. 입력/구성/합산/SQL 변수/메모리/박스/출력 한도는 단계별 사전 검사, 업무 단위 원자성 유지, 운영 수치 미확정. 실제 물질화/출력 제외. 제조사 완박스가 아닌 최대 수량 포장을 완박스로 표시하지 않음.
- G01~06, QA04 F08 OPEN/F12 유보, 반출 제한, GOV-01 기존 판정 유지. F01/F03 설계 적합은 구현 VERIFIED 아님. 독립 실험 4/4 정상 종료(반례 포함), 기존 162/11은 이전 감사 결과. 개발 측 실행 시험 미실시.

## 다음 착수 범위 (사용자 명시 승인 대기)
- 기존 OwnedRoot/DisposableDatabase 경계 안에서 physical_items, sales_products, sales_product_components, product_codes, master_revisions 및 필요한 기술 metadata. packing_group FK는 참조 테이블을 포함하거나 초기 범위에서 명시적으로 제외; 가짜 FK 금지.
- 합성 신규 등록의 단일 거래, 구성 봉인, 동일 구성 재사용/코드 예약, 변경 이력 원자성 및 내부 정확 코드 읽기 DTO. F01 수용조건을 구현 전 명문화하고 해당 구현의 독립검증 요청. UNKNOWN 즉시 보류, 자동 재시도/강제 정리 금지.
- 관리 수정, 실제 외부 링크 DDL 및 Adapter, 운영 DB/API/이관/실제 복원, GUI, 운임/포장 출력, 실제 Workflow 동결·출고·재개는 제외. 사용자 승인 전 구현하지 않는다.

## 개발 측 대조 및 한계
- R7 문서 패치 SHA-256 7ee09be1405aa5eaf18c628ffa9b09d69e8efb31e9a4af2a68caa6bc24295340 및 R6 감사 ZIP ed857e054d7695a0255f4c9f6d75e2cf2367bcb836b76a160b0353436b19ce7a 일치. R6 manifest 188/188, R7 문서 9/9 감사 integrity 목록 해시 일치, 결과 ZIP CRC 정상.
- 별도 R7 REVIEW_PACKAGE에는 기존 소스 17개와 테스트 46개가 존재하며 63/63 R6 감사 제출본과 동일. 감사 보고서는 9개 문서인 R7 DESIGN_PATCH를 기준으로 검사했음을 구분한다. 이는 신규 구현 소스가 존재한다는 뜻이 아니다.
- database.py, operation_store.py, _db_boundary.py, workflow_store.py, backup.py의 감사 제출본과 첨부 프로젝트 원본 5/5 일치. database.py:_run의 FK/query_only/BEGIN IMMEDIATE/UNKNOWN/cleanup 계약과 operation_store.py:_apply_action의 기대 버전/rowcount/post-state/이력 확인. 기존 연결에서 recursive_triggers를 명시 설정하지 않으므로 F01 구현의 제한적 연결 조건 검증 필요; 전역 변경 임의 적용 금지.
- 실제 PC 최신 소스/커밋/문서 적용 미확인. 소스, DB, 공통 지침 및 승인 정책 변경 없음. 이번 작업은 감사 검토 기록 및 상태/인계 갱신만 수행. 독립 감사 결과 자체를 수정하지 않음.
