# DATA-02C Mapping R3 Windows native 읽기 경계 결과

2026-12-02 — 사용자 제출 CMD 결과. 개발 환경에서 Windows 시험을 직접 재실행한 것이 아니다.

```cmd
python -B -X utf8 docs\qa\data02_mapping_windows_preflight.py
```

```json
{
  "status": "DATA02_MAPPING_WINDOWS_PREFLIGHT_OK",
  "candidate_files": 5,
  "dependency_files": 4,
  "core_modules": 17,
  "python": "3.12.10",
  "sqlite": "3.49.1",
  "openpyxl": "3.1.5",
  "mapping_enabled": false,
  "synthetic_private_acl": true,
  "synthetic_fixed_inputs": 5,
  "sidecar_blocked": true,
  "parent_rename_blocked": true,
  "file_replace_blocked": true,
  "file_write_blocked": true,
  "hardlink_blocked": true,
  "synthetic_inputs_unchanged": true,
  "synthetic_cleanup": true,
  "live_calls": 0,
  "operating_data_reads": 0,
  "operating_db_writes": 0,
  "export_created": false,
  "report_written": false
}
```

판정: Windows 합성 읽기 경계 및 의존성 선행 조건 PASS(사용자 보고). 후보5/의존4/CORE17 일치. 실제 입력 존재·ACL·no-link·no-sidecar·스키마/헤더 호환 및 전 구간 쓰기 중지 조건은 별도 확인 대상이다.

## 실제 분석 준비 (잠금 유지)
- 기존 CompanyData/database/ProductsDB.db는 이동·수정하지 않는다.
- CompanyData/data/data02_mapping_inputs/에 아래 원래 상품 파일의 복사본 4개를 준비한다(실제 판매상품 목록과 등록 양식은 구분).
  - price_inventory_261201.xlsx
  - Coupang_detailinfo_261201.xlsx
  - Product_20261201_142840.csv
  - 스마트스토어상품_20261201_142855.xlsx
- 기존 API 원본 126개 및 index/journal/marker 유지. 전체 입력 저장소는 신뢰·비공유·비동기화, 링크 없는 경로 및 private ACL 조건을 충족해야 한다. 분석 동안 DB/Excel/CSV/API 원본과 관련 기록의 쓰기 및 자동 갱신을 중단한다. SQLite sidecar가 존재하면 삭제하지 말고 차단 상태를 확인한다.
- 사용자 별도 읽기 승인 전 MAPPING_ENABLED=False 유지. 승인 후 해당 상수 한 줄만 변경하는 활성화 및 diff/해시 확인, 이후 도구의 실제 입력 검사와 비교 실행. 승인되지 않은 추가 API 호출·DB 쓰기·보고서·합성 ZIP 반출 금지. 실제 출력은 로컬 검토 후 별도 공유 승인. 관측 집계 자체도 업무 정보를 포함할 수 있다.

이번 작업: 최신 제공 R3 제품 소스와 감사 VERDICT 및 preflight 상태 문서 확인, 문서만 변경. 추가 시험, 실제 입력 읽기, ACL 변경, API 호출, DB 변경, 실행 스위치 변경 없음. 실제 PC Git/문서 적용 및 입력 호환 미확인. 기존 F08/F12/R01/R03 ZIP/D01 및 F13 전역 동시 변경 한계, 반출 FAIL 유지. 신규 ProductsDB 설계·생성·이관은 후속 단계 별도 승인.
