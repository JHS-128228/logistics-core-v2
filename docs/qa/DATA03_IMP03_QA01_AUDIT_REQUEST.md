# DATA03-IMP03-QA-01 — R1 독립 구현 감사 요청

## 기준 및 범위
- R2 독립 PASS 및 D1 독립 CONDITIONAL_PASS + D2 C01~03 명확화/사용자 구현 승인. 신규 격리 schema3; Git/PC 최신 상태 미확인. R11/R12 및 공통 승인 정책 유지.
- 변경 파일: `src/logistics_core/product_master.py`(스키마, `_schema_statements`, `_write`, `edit`, `reconcile_request`, `_guard_sql`, `cleanup`, 등록 함수, `ProductMasterRepository.read_management` 및 기존 조회 guard, 도메인 evidence/편집 helper); `tests/unit/test_product_management.py` 신규 25; `test_product_master.py` schema/SQL 명시 및 강화된 integrity hold 기대값 수정. 기존 CORE 17개/시험27, `product_packing.py`, 포장 시험 원본 그대로. 기존 `_run`, `_accept_reconciliation`, `_canonical/_digest/_now` 직접 재사용. `OperationStore`/`WorkflowStore` 도메인에 종속된 실행 경로를 억지로 호출하지 않음. 신규 generic engine 없음.
- 완료 기준: D2 §16.7 및 §16.8. 원본 DB 정체성, 행별 기대 버전/ABA, 다중 행 원자성, 코드 예약/봉인, 참조 검증, 실제 변경과 no-op/rejected/기술 오류 분리, 양방향 receipt/revision 증거 및 owner hold, 정확한 동일 요청 역사 반환, 단회 관측과 fresh/rollback/historical 구분, 실제 조회→포장 계산 회귀. 감사 범위는 이 목록으로 제한하지 않는다.

## 자체 시험 증거 (독립검증 아님)
Linux, Python 3.13.5 / SQLite 3.46.1, 비root nobody, PYTHONPATH=src, PYTHONDONTWRITEBYTECODE=1. 대상 코드와 실제 출력 로그는 audit package에 포함.
- `python -m unittest discover -s tests/unit -p 'test_product*.py' -v`: 65/65 (1.864s), 신규 관리25 + 기존 상품·포장40.
- `python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 521/521 (29.588s). CORE 파일은 변경되지 않았고 이후 product-only 최종 변경 뒤에는 CORE 재실행하지 않았다. 변경 전후 CORE 해시 동일.
- `python -m unittest discover -s ../replay_schema3 -p 'test_*independent.py' -v`: 30/30 (3.049s). 이전 감사자의 원본 3개와 개발측 호환본, diff 분리. positional INSERT를 명시 열로 변경, schema3 row_version 및 identity hold 강화에 맞춘 기대값 조정. 새 독립 감사가 아님.
- 총 616/616. Windows 예상 실행 product 65 및 CORE521(586). 사용자 보고 전 미확인.

## 위험 및 미검증
- F03 OPEN 및 G03 운영 차단 유지. F02/F04 OPEN, F01/F05 기존 VERIFIED 범위; G01~06 유지. 실제 운영 DB/이관/복원/재시작/재첨부/다중 프로세스 권한/자동 retry/출고/GUI/외부 ID 제외. 운영 적합성 미입증.
- 행 편집은 고정 테이블 및 필드/지정 키만; 참조 ID 존재를 같은 거래에서 검사, 특정 참조 값/집합 기대 상태를 전제하는 후속 명령은 별도 계약 필요. 새 코드 미예약 상태만 코드교체 대상; 기존 예약 코드의 명시적 활성화는 기존 소유 유지한 edit. 삭제/규격키 변경/운임 폐기/계약기간·자동 선택 제외.
- 증거는 SHA-256/정규 JSON 및 DB 내 상호 대조이며 인증은 아님. 관리자 임의 DDL/SQL/파일 조작 방지 또는 모든 손상 즉시 검출은 보장하지 않음. 개별 요청 검증 시 관련 증거, 정상 cleanup 시 전체 receipt/revision 검사. 보류 전 DTO를 권위 있는 새 출고 판단으로 사용하는 것을 향후 업무 연결에서 차단해야 함.
- 실제 변경 행과 과거 결과의 비교, 등록 컨텍스트/rollback 확인, SQLite 우회/정리 경계, 보류 전파, 확장 범위 및 테스트 공백을 독립적으로 검증하라. 감사 계획·결함·심각도·최종 판정·후속 차단 여부는 감사자가 독립 결정한다. 운영 자료, API, 실제 DB에는 접근하지 않는다.
