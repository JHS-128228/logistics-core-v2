# DATA-01 — ProductsDB 로컬 자료 확보 도구 (후보)

2026-12-01. 제품 0.1.0 / QA-03-R2 종결 기준. 제품 코드·기존 테스트·wheel 변경 없음. Git 커밋 미확인.

## 목적 및 범위
- 기존 쿠팡 `coupang_ingest.py:ReadOnlyProducts.get/prepare_order`, `close_exports.py:_read_catalog/_item_shipping_types`에서 확인된 7개 상품 컬럼만 선택적 샘플에 사용: item_code, item_name, packing_group, full_box_packs, product_packs, shipping_type, is_active. 실제 DB 전체 스키마는 미확인.
- 독립 프로젝트 없이 DATA-01 보조 스크립트로 구현. 실제 구조 보고서가 먼저이며, 미확인 의존 설계는 확정하지 않는다.
- 스키마 보고서: 전체 main 스키마의 일반 테이블명/컬럼/표준 자료형/PK/NOT NULL/default 존재 여부/FK/인덱스·UNIQUE·부분 여부; 기타 객체는 이름/종류만. 원본 DDL·기본값·CHECK 표현식·뷰/트리거·부분 인덱스 표현식 및 비표준 타입 문자열 제외. 실제 식별자는 로컬에서 검토한 뒤에만 공유. 전체 DDL/제약 검증을 대체하지 않음.
- 합성 DB: 최대 120행, 7개 컬럼의 제한된 신규 스키마. UUID 기반 합성 상품코드/그룹/운임유형 및 그룹별 합성 상품명, 양의 무작위 증가 수량, 그룹별 완박스 일치 및 크기 순서/동일성, is_active 0/1, 운임 부재 유지. 원본 상품명 동등성, 수량 비율, 전체 분포, 원본의 추가 테이블/FK/제약은 미재현. 기존 E-1-2 특수 제외 규칙 및 실제 운임 정책 검증은 후속. 무작위 값이 원본 수량과 우연히 같을 수 있고 관계로 추론될 수 있으므로 완전 익명화 보장 아님. 샘플의 비정상 값은 무음 수정 대신 샘플 생성을 중단하고 구조 보고서만 출력.

## 원본 보호 및 실행
원본 고정 경로: 프로젝트 형제 `CompanyData/database/ProductsDB.db`. 실제 로컬 읽기는 사용자의 명시적 실행 옵션으로만. Repository 운영 연결 승인 아님. 원본 파일을 쓰는 프로그램이 없는 상태에서 수행한다. 링크/reparse/hardlink/sidecar/WAL 형식 거부, mode=ro, query_only, trusted_schema=OFF, 단일 읽기 트랜잭션 및 명시 연결 종료, 읽기 전후 파일 메타데이터 확인. 경합 공격/전원 장애에 대한 완전한 경계는 아니며 동시 원본 쓰기 금지. WAL이면 DB 설정을 변경하지 말고 결과만 전달한다. 입력 누락 시 생성/탐색/대체 금지.

```cmd
cd /d %USERPROFILE%\development\logistics_core_project
.venv\Scripts\activate
python -X utf8 -m unittest discover -s tests\unit -p "test_data01_synthetic_db.py" -v
python -X utf8 scripts\generate_synthetic_db.py --allow-products-read --sample
```
`--sample` 생략 시 구조만 추출. 출력 `data/synthetic/data01_<uuid>/ProductsDB_schema.json`, 조건 충족 시 `ProductsDB_synthetic.db`. 실제 경로/원본 값/매핑표/예외 원문 미출력. 새 디렉터리에만 생성하고 이전 파일 덮어쓰지 않음. 결과는 `DATA01_LOCAL_REVIEW_REQUIRED`이며 검증/공유 완료 아님. 미분류 컬럼 값은 읽거나 출력하지 않음. 스키마 이름과 생성 파일을 로컬 검토한 후 원본/개인·거래·비밀값 없는 합성 산출물만 전달. 원본 DB, CompanyData, 실제 로그 금지.

## 테스트 및 후속 게이트
Linux Python 3.13.5 신규 unittest 10/10 PASS (임시 가상 CompanyData, 실제 운영 DB/API 접근 없음). 원본 SHA-256 불변, 읽기 전용 쓰기 실패, 구조의 값/DDL 제외, 기본 FK, 관계 보존, 미지원/불일치 샘플 차단, sidecar/WAL 차단, 재실행 비덮어쓰기, 누락/승인 없는 접근 차단. 기존 CORE 회귀 재실행 없음(제품 불변). 실제 Windows, 실제 DB, 스키마 완전성, 운영 규모/경합 미검증.
- 자료 확보 후 V02/V07-B 검토 및 실제 DDL의 값 없는 구조/추가 제약 필요 시 국소 추출. Repository 중요 설계 및 합성 자료 적합성은 독립검증 대상. 실제 운영 연결은 별도 승인 후. DATA-01 완료 아님.
- DATA-02 JSON 도구는 별도 단계 내 scripts에 추가하며 현재 미구현.
