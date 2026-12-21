# DATA-02C Mapping R1 — F14~F16 제한 수정

## 변경 및 완료 기준
- F14: verify_worksheet_bounds에서 openpyxl 읽기 전용 worksheet source XML의 실제 row/cell 좌표를 스트리밍 검증. 선언된 dimension보다 큰 행/열, 비정상 좌표, 중복/역순, 과도한 행/열/셀 수를 차단. 좌표 부재 또는 지원하지 않는 형식은 안전하게 차단(정상 파일을 모두 지원한다고 가정하지 않음). declared dimension을 무제한 reset하지 않음. table_rows는 이후 두 종류 이상 후보 헤더 라벨이 발견되면 전체 테이블 MULTIPLE_HEADERS_UNVERIFIED로 반환(부분 결과 폐기). 헤더 후보 충돌 시 추측하지 않음. 네이버 등록 템플릿은 계속 헤더만 확인. openpyxl 3.1.5의 내부 source stream interface 의존, Windows 및 실제 파일 호환성 미확인.
- F15: DetailCoverage가 요청 식별 관계를 확인한 상위 상품/옵션/그룹 상세 응답의 관측 여부를 별도 보존. 관측되지 않음 DETAIL_NOT_OBSERVED, 관측된 정상 상세에서 해당 대상 없음 OBSERVED_DETAIL_TARGET_ABSENT, 상세 내 식별 불완전 IDENTITY_UNVERIFIED, 코드 누락 TARGET_CODE_MISSING, 동일 문맥 코드 불일치 CODE_MISMATCH, 복수 후보 CONFLICT_OR_AMBIGUOUS. 여러 관측 상세 중 불완전한 것이 있으면 해당 문맥의 단일 일치/부재 판정 보수적으로 유보. 네이버 옵션 코드를 찾지 못했을 때도 미확보와 관측 부재 분리(독립 옵션 ID를 주문에서 확인하지 못하므로 코드 부재를 특정 옵션의 CODE_MISMATCH로 확정하지 않음). 관측 대상 부재는 저장 응답 기준이며 현재 판매상품 삭제/오류를 확정하지 않음.
- F16: relation_multiplicity에 관계별 valid_contexts, distinct_codes, distinct_pairs, shared_code_groups, conflicting_contexts 고정 집계. 구문상 유효한 ID/정확 코드의 고유 쌍 기준, DB 유효성을 뜻하지 않음. 동일 문맥의 반복 관측은 중복 제거. 서로 다른 문맥에서 동일 코드 공유는 오류로 판정하지 않음. 쿠팡 주문/상품옵션, 네이버 상품 목록/원상품/조합옵션/그룹구성/표준옵션, 식별 가능한 주문 그룹 옵션 및 표 형식 입력을 구분. 일반 네이버 주문 optionManageCode 자체를 독립 옵션 식별자로 가정하지 않음. 상품별 연결표/실제 코드/개별 ID는 출력하지 않음.
- 기존 자체시험 2개에서 F15로 바뀐 기대값만 DETAIL_NOT_OBSERVED→OBSERVED_DETAIL_TARGET_ABSENT로 수정: test_naver_option_and_group_context_conflict, test_naver_excel_option_candidate_is_contextual. 시험 삭제/건너뜀 없음. 신규 8개 시험 추가. 기존 독립시험 원본은 변경하지 않음.

## 변경 영향 및 검증
- 변경: scripts/data02_mapping_probe.py, tests/unit/test_data02_mapping_probe.py; 신규 tests/unit/test_data02_mapping_r1.py. CORE 17개 불변. 이전 감사 Python 파일 88개 해시 일치 재구성 후 기존 86개 불변/2개 변경. 후보 3+의존 4개 해시 manifest 신규, 기존 manifest 역사적 기준 유지.
- Linux Python3.13.5/openpyxl3.1.5 비특권 환경 활성화 상태 매핑 기존18+신규8 및 독립 M17 합계43/43 PASS(1.495s). DATA-01/02 잠금 모의 159/159 PASS(6.538s), 실제 소스 스위치 변경 없음. 전체 CORE 시험/기존 Q/R 독립시험 미재실행. Windows 및 독립 재검증 대기. 실제 API·DB·상품 Excel/CSV 및 인증 접근 없음. Git commit/PC 최신 전체 소스 미확인.
- MAPPING_ENABLED=False 유지. 원본 보호, API 경계, SQLite 조회 전용, 집계 출력만 허용. 실제 파일 읽기/새 DB 생성/마이그레이션/반출 미실시. F08/F12/R01/R03 ZIP/D01, 합성 반출 FAIL 및 F13 전역 단일 시점 미보장 조건 유지. 소진 수집 재실행/marker 삭제 금지.
- 사용자 신규 방향: 새 통합 ProductsDB 독립 구축. 기존 운영 DB는 변경하지 않고 분석 및 후속 로컬 이관 원천으로 보존. 실제 매핑 결과 및 설계 협의 후 DATA-03에서 별도 DB 스키마/생성/검증 도구 설계. 상세 PRODUCTS_DB_REBUILD_DIRECTION.md.
