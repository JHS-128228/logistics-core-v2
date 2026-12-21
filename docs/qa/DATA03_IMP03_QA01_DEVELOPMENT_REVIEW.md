# DATA03-IMP03-QA-01 개발 측 검토 및 R2 수정

2026-12-03. R1 독립 감사 FAIL, 신규 D03-F06 MEDIUM OPEN. F03 VERIFIED(현재 격리 변경 계약), F01/F05 이전 VERIFIED 유지. C01 PASS, C02/C03 부분 FAIL, G03 합성 종결 보류. 독립 직접 시험 629/631(65+521+30+13/15); Windows 586/586은 별도 사용자 보고. 원본 DATA03_IMP03_QA01_INDEPENDENT_RESULT.zip 보존.

## 판단 및 수정 범위
F06 수용. R1 `_receipt`(993~1030)와 `_validate_current_rows`는 현재 버전 및 이력 번호 존재만 대조하고 기록 당시 대상의 존재/상태를 증명하지 못한다. 실제 R1에서 원본 J13/J14 실패 재현, J15 통과. 정상 공개 API에서 손상이 발생했다는 증거 아님. 보호 트리거 제거 후 canonical/hash 일치하는 고의 합성 손상 조건이다.

R2 `product_master.py`의 `_receipt` 끝에 `_validate_revision_rows` 호출 추가. 기존 `master_revisions.changes_json`에서 고정 테이블/PK와 해당 revision 이하의 마지막 변경을 조회하여 before/after와 canonical 비교한다. 등록 이력에서 생략된 초기 버전은 1, 판매상품의 components는 행 DTO 비교에서 분리(기존 구성 검증 유지). CHANGED는 before/after 각각, NOOP/REJECTED는 동일 revision의 before(기존 outcome 검증으로 동일 after 확인). 존재하지 않았던 대상의 역사적 부재도 비교한다. 이전보다 늦은 정상 변경은 역사 결과를 무효화하지 않는다. 모순은 기존 `_receipt` 예외 경로를 통해 owner hold, 등록/수정/기존 Repository/cleanup 차단. 새 테이블, 스키마, 엔진, retry 없음. 기존 `_write`/`reconcile_request`/cleanup의 `_receipt` 실제 호출부 재사용. SQLite JSON 조회는 관련 변경만 반환하지만 이력 탐색 비용은 누적 크기에 따라 증가 가능; 운영 성능 미검증. JSON 함수 지원 Windows 확인 필요. 모든 손상·임의 관리자 변조의 검출이나 인증 보장 아님.

## 자체 시험
Linux Python 3.13.5 SQLite 3.46.1, nobody, PYTHONPATH=src, PYTHONDONTWRITEBYTECODE=1, python -B -S. R1 원본 J13/J14 FAIL, J15 PASS(재현). R2 product 69/69, schema3 호환 이전 감사 30/30, IMP03 독립 원본 개발 재실행 15/15, 합계 114/114 PASS, skip 0. 기존 CORE 17 소스/27 시험 및 포장 소스·시험 불변(R1 및 R2 이전 감사 제출본 대조); CORE 521 R2 재실행 없음. R1의 독립 원본은 변경 없음. `test_product_management.py` 신규 4개(최초 cleanup, 등록 후 이전 버전, 역사적 부재, 등록 NOOP 코드 시점). 기존 최대 정수 시험의 강제 버전 주입은 등록 이력과 모순되므로 정상 공개 edit 성공 기대를 무결성 hold로 강화. 동일 VERSION_EXHAUSTED/NOOP 경계 판정은 기존 순수 `_evaluate_edit`에서 별도로 확인. 나머지 기존 시험 불변. Windows 69건 및 독립 재검증 대기.

## 잔존/차단
F06 OPEN(개발 수정 완료, 독립 재검증 전), F03 VERIFIED, F01/F05 VERIFIED 유지, F02/F04 OPEN. G01~G06 및 QA04 F08/F12/기존 반출 제한 유지. G03 합성 종결 및 이에 의존하는 통합 보류. 운영 DB, 이관, 복원, API, GUI, 실제 출고, 재시작 후 대사/자동 retry 제외. 정책/확정 업무 규칙 변경 없음. 사용자 PC 로컬 해시/환경/Git/적용 미확인. R1 감사 FAIL 이력 보존. R2 감사는 별도 독립 판단 필요.
