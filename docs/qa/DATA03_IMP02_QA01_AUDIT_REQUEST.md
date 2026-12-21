# DATA03-IMP02-QA-01 — 독립 구현 감사 요청

대상: DATA-03-IMP-02 R1, 2026-12-03. 로컬 Git commit 미확인; 감사 제출 파일 SHA-256으로 대상 고정. IMP-01 R1 독립 PASS 및 F01 VERIFIED는 해당 범위에 한정한다. 이번 변경은 사용자 후속 격리 개발 승인에 따른 제품 코드와 합성 계산이다. 운영 DB 또는 실제 출고 활성화 승인이 아니다.

## 자료 및 기준
- R11 포장 확정, R12 식별 확정, 논리 설계 R7 및 §14~15, IMP-01 독립 결과와 관련 승인 정책.
- `src/logistics_core/product_master.py`(확장), `product_packing.py`(신규); `test_product_master.py`의 스키마 버전 기대값 변경 1행, `test_product_packing.py`(신규). 이전 원본 및 diff는 `baseline/`. 기존 CORE 소스 17개 및 시험 27개는 동일.
- `PROJECT_STATUS.md`, `DEVELOPMENT_HANDOFF.md`, 감사 요청과 시험 로그. 제출 manifest는 감사 ZIP 내부 모든 파일(자기 자신 제외)을 포함한다. 사용자 PC 적용/해시/Windows 실행/Git 미확인.

## 목적 및 완료 조건(개발 측 검토 후보)
- 확정된 물품·수량/운임/출력명/예외 규칙의 실제 코드 충족 및 임시 DB 신규 등록·변경 이력의 원자성, 기존 F01 구성 봉인/코드 예약의 회귀, 새로운 포장 및 계약 무결성 검증.
- 기존 `DisposableDatabase._run`과 `SyntheticProductMaster._write`, `ProductMasterRepository.read_codes` 직접 호출 및 한 읽기 거래의 identity/revision/상품·규격·운임 스냅샷. 같은 책임의 신규 엔진/상품 매핑/우회 경로 여부.
- 동일 배송의 동일 물품 합산, 다른 물품/그룹 합산 금지, 완박스/관리자/packable/전체 대체 및 수량 보존. MANUAL/AUTO, 정확/최소 상위/기본값, 잘못된 AUTO의 상위 우회 금지, 타 계약/물품 운임 격리, 실제 포장 한도 우선, 수량별 출력명 및 추천재의 독립성. 압축 결과 및 합성 상한/overflow/부분 실패 검증.
- 계약/구간 봉인·FK/트리거 및 REPLACE, 신규 등록 실패 시 부분 저장 금지. 스냅샷 read-only/실패 처리, 이전 독립 감사 시험 회귀, 비정상 입력 및 한도. 필요하면 성능·과잉설계·실제 호출 계약 및 추가 반례를 독립적으로 검증.

## 개발 자체 시험
Linux Python 3.13.5, SQLite 3.46.1, nobody. 프로젝트 루트에서 PYTHONPATH=src, PYTHONDONTWRITEBYTECODE=1.
- `python -m unittest discover -s tests/unit -p 'test_product*.py' -v` : 38/38 (신규 18 + 기존 20), 0.849초.
- `python -m unittest discover -s tests/unit -p 'test_core_*.py' -v` : 521/521, 28.154초.
- 이전 감사팀 `test_imp01_independent.py` 원본을 임시 시험 위치에 둔 후 `python -m unittest discover -s tests/unit -p 'test_imp01_independent.py' -v` : 12/12, 0.258초. 개발 측 재실행, 이번 독립 검증 아님. 감사 자료에서 이전 시험 원본은 `prior_audit/`에 보존.
- 합계 571/571, 실패 및 skip 0. 이전 독립 결과와 개발 시험을 구분한다. Windows IMP-02 미실시.

## 미확정 사항 및 차단
- G06 관련 합성 계약은 명시 ID, 정수 mm/g, 임의 반올림 없음, fixture의 is_packable 명시값, 합성 중량 상한 또는 NULL. 운영 계약 시각/기간·승계, 실제 규격 증거·측정/반올림, 중량 수치, 택배 출력 타입 계약은 미확정. G06 해제 아님. 상위 AUTO 실패 시 기본값은 상세 설계 후보; 실제 운영 계약 미승인.
- F04 압축 계획/overflow/합성 배송당 상한 구현; 실제 업무량 상한/배치 물질화/출력은 미구현·OPEN. F02/F03 OPEN, G01~G06 운영 게이트 유지. 실제 주문/외부 링크/운영 DB·LIVE·관리 수정·복원·이관·GUI·Workflow 연동 및 송장 미구현. 기존 잔존 감사 위험/반출 제한 유지. 새 schema_version 2는 매번 새 격리 DB에 생성; 운영/기존 DB 자동 업그레이드 없음.
- PLANNED는 실제 포장 완료/운송 가능/출고 승인 아님. 외부/위조 DTO 및 임의 private SQL/DDL 조작에 대한 보안 샌드박스 아님. 합성 한도 256 및 명시 max_boxes를 실제 운영 상한으로 간주하지 않는다.

감사자는 위 항목에 제한되지 않으며 독립 시험, 추가 검증, 결함 심각도, 차단 조건 및 최종 판정을 독립적으로 결정한다. 개발 측 자체 시험 결과가 독립 검증을 대체하지 않는다. 인증정보, 운영 데이터, 운영 DB 및 외부 API는 접근하거나 변경하지 않는다.
