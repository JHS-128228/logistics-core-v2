# DATA03-IMP02-QA-01 개발 검토 및 R2 수정 기록

기준일: 2026-12-03. R1 독립 감사 FAIL. D03-F05 HIGH OPEN. 수정 R2의 자체 검증만 완료, 독립 재검증 대기. 실제 운영 승인 없음.

## 기준 및 수용 결정
- R1 감사 ZIP SHA-256: 1b41c4a33a5d897255868238f457bee55af5cfcc599ccdb2d9c60b662a731a52. 제출 manifest 76/76, 구현 패치 9/9 일치, ZIP CRC 정상. 기존 CORE 소스 17/17 및 시험 27/27은 기존 원본·R1·R2 동일. 사용자 로컬 Git/파일 해시 미확인.
- 원본 감사 결과 ZIP SHA-256: f4174d9a8cccd855f2383201be0ff251187503a4d127956918b64025c13ea3a2. 감사 보고서와 FINDINGS/VERDICT 및 B04 원본 확인. R1 감사팀 직접 실행 582/583(동일 B04 하위 4건 실패), Windows 559/559 사용자 보고는 R1에 한정.
- F05 수용: `product_master._int` 기본 최소 1, `_dimensions`는 양의 정수 mm 또는 None 3변. `product_packing._limit_exceeded`의 기존 알려진 합 조건은 (1699,None,None)에서 1700mm 상한 대비 최소합 1701mm를 놓친다. R11 §7~8 위반. 실제 공개 등록→read_codes→plan_delivery 경로에서 원본 B04 실패 재현. 반려/부분 수용 항목 없음. F01 VERIFIED 유지, F02~04 OPEN, G01~06 차단, 기존 F08/F12/반출 제한 유지.

## 수정 범위 및 영향
- 기존 함수 `product_packing._limit_exceeded` 확장만 수행. 양의 정수 mm 계약에서 None마다 1을 더한 하한이 상한을 초과할 때 기존 SIZE_LIMIT_EXCEEDED를 반환한다. 하한이 같거나 작으면 크기 초과가 입증되지 않은 상태이지 운송 적합성 검증이 아니다. 실제 등록값/DTO 치수, 참조 수량의 운임, 중량 한도 및 판정 우선순위는 변경하지 않는다.
- 기존 `plan_delivery`의 호출과 HELD/빈 runs/box_count=0 반환 재사용. 별도 검사 엔진 또는 공통 DB/스키마/관리/출고 기능 없음. `product_master.py` 및 기존 CORE 변경 없음. DB schema_version 2 유지. 합성 최소 양수 1mm는 운영 측정 정밀도에 대한 승인 아님. G06 확정 시 재검토한다.
- `test_product_packing.py`에 `test_partial_dimensions_minimum_size_boundaries`, `test_partial_size_precedes_freight_and_holds_only_affected_delivery` 두 시험 추가. 기존 시험 삭제/완화 없음. 누락 0~3변, 위치 순열, 하한 max-1/max/max+1, MANUAL/AUTO/ceiling/default, 실제/참조 구분 및 별도 배송의 정상 계획 유지 검증. 누락 3변의 경계 시험은 작은 합성 한도의 순수 함수 수준이며, 운영 계약이나 실제 DB 검증으로 주장하지 않는다.

## 자체 시험 근거
Linux Python 3.13.5 / SQLite 3.46.1, 일반 사용자 nobody, 폐기용 격리 DB. `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1`, Python `-B`.
- 수정 전 감사 원본 `test_imp02_independent.py Audit.test_B04_transport_limit_precedes_every_rate_source`: 1건 실패(하위 4건), 0.223초.
- 수정 후 `-m unittest discover -s tests/unit -p 'test_product*.py' -v`: 40/40 (기존 38+신규 2), 1.067초.
- 수정 후 감사 원본 `test_imp02_independent.py`: 12/12, 0.719초. 이전 감사 원본 `-m unittest discover -s ../prior_audit -p 'test_imp01_independent.py' -v`: 12/12, 0.330초. 합계 64/64, 실패/오류/skip 0. 모두 개발 측 실행이며 독립 재검증 아님.
- CORE 521건은 R1 감사에서 직접 PASS, R2에서 재실행하지 않음(감사 VERDICT의 위험 비례 조건 및 관련 파일 44/44 원본 동일 확인). R2 Windows 미실행, 사용자 반영/최신 Git 미확인.
- 실제 운영 DB/API/Workflow/송장/관리 수정/복원/이관 미구현 및 미승인. F05는 독립 재검증 전 OPEN. 포장결과를 안전 승인된 계약으로 사용하는 통합 및 출고 연결 차단. 영향 없는 도메인 개발은 감사 판정의 범위 내에서만 가능. 다음: R2 사용자 PC 관련 시험 후 독립 재검증.
