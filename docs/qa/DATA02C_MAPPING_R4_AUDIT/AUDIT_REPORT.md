# DATA-02C Mapping R4 제한 독립감사

## 판정
PASS(변경 범위 기술검증), 실제 로컬 재실행 CONDITIONAL_PASS, 고정 집계 공유 CONDITIONAL_PASS(별도 검토/승인), 합성 JSON/ZIP 반출 FAIL 유지. 신규 확인 제품 결함 없음. F13~F18 VERIFIED 유지. F08 OPEN, F12 기존 유보 유지.

## 기준 및 변경
- 후보 logistics_core_project (11).zip SHA256 82cbee397a1e3aa05eb0f15c5223743f097aadb4030e0c11d6cf6a369cd9ecbe.
- R3 기준 ZIP 8531b00b451e9870de31c6477afccbbd0bd3b8af830083cf780f06b445c8cd3d. R3 활성화 한 줄 메모리 재구성 해시 86985956884fc94d06d722b90cf927e8a19b4c2179556de0ff323e674871cc26, 제출 R4 diff 완전 일치.
- R4 mapping probe SHA256 1057045a3e0f970c8b5bb3f4c2801c2f6b1546bfd362ae2b93b922625ca0dfad. 후보6/의존4/CORE17 모두 일치. ZIP CRC 정상. 코드·시험·문서 및 일부 루트 파일 선별 추출 687개, R3 647개 대비 변경2(제품 스크립트, PROJECT_STATUS), 추가40, 삭제0. 실행 후 원 ZIP과 687/687 동일. 기존 시험 불변.
- 기준은 사용자 확정 수정본의 ID/코드 진실성 미보장, 코드 단독 비교와 API 문맥 분리, 문서 DATA_02C_MAPPING_R4.md 및 독립 기대 결과. 원본 실제 파일 미열람. 개발 측 이전 수정본 파싱 104행/60행 및 참고 파일 분류는 제출 주장이지 독립 실물 검증 아님.

## 시험 및 코드 검토
Linux Python3.13.5 SQLite3.46.1 openpyxl3.1.5 일반사용자 nobody. 개발 매핑44/44, 기존 독립 매핑38/38 및 F13 16/16, 신규 V01~V06 6/6. 전체104/104. Windows44/44 및 현지 해시 일치는 사용자 보고로 인정, 원문/Git 미확인. 이전 Windows native 합성 경계 통과는 사용자 보고, 경계 코드 불변. 전체 DATA-01·02/CORE 반복 안 함.
- HEADERS(33~43): 쿠팡 업체상품 ID/업체상품ID, 네이버 상품번호(스마트스토어) 지원. 실제 헤더 배치 합성, CP949/UTF8 BOM, 선행0/공백 유지. 해당 alias가 실제 식별번호와 동일 의미인지 독립 확인하지 않았으며 수정본 모드에서 관계 근거로 사용하지 않음.
- parse_xlsx(372~408): 참고 전용 구조 및 수정 양식, 이름/바코드 코드 추론 없음, 0행 반환. 기존 XLSX 좌표 검증·상한 유지. 모든 파일 형식/ID 열 삭제 지원 아님.
- summarize(434~520): modified_tabular이면 prod=opt=None, 코드 단독 대조만 유지. API 비교 및 다중성 불변. 코드 단독은 행 기반, 중복 제거 상품수/정상 매핑률 아님. 옵션코드는 유효 문자열이 있는 경우 별도 집계. 독립 V01 8행 6가지 상태, V02 ID 변경 불변 및 API 집계 동일.
- main(527~554): 잠금, 세 승인 플래그 유지. --modified-tabular-inputs 미지정 시 기존 CANDIDATE_IDENTITIES 모드 실행 가능(V05). 문서상 필수 옵션이지만 자동 강제하지 않는 운영 위험. 승인 범위를 명령 및 결과 검사로 제한. 필수 옵션 누락 실행 결과 사용 금지. 현재 단계에서 제품 수정/재감사 필수로 요구하지 않음.
- V04: ID 열 자체 제거 시 HEADER_UNVERIFIED; ID 셀 수식/줄바꿈 포함 시 행 보류(집계 표시). 이는 수정본의 모든 파싱 가능 코드가 반드시 포함된다는 의미 아님. 보수적 기존 정책 유지.
- V06: 126개 합성 원본, 적격118, 합성 메모리 DB, 고정 4개 파일, 실제 CLI 흐름(경로/Windows ACL 모의)과 해시 보존 및 민감값 미출력, 금지 함수 접근 차단. 기존 F13~F18 시험 유지. 원본/DB/보고서/ZIP 쓰기 없음.

## 조건 및 한계
R4 후보 현지 해시 사용자 확인 인정. 이전 승인 및 native 증거는 R3의 역사적 기록. 이번 R4 재실행은 별도 승인, 동일 신뢰 경로·private ACL·비공유/비동기화·no links/sidecars·쓰기 중지 확인, MAPPING_ENABLED만 변경 및 활성화 해시/diff 기록, --modified-tabular-inputs 필수. 결과 tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY, 모든 표 api_context/option_id_code_candidate 및 식별 관계 집계 비어 있음/0 확인. 코드 단독 대조는 수정본에 대한 관측만이며 원본 코드 진실성/전수 매핑/실제 상품 관계 확정 불가. DATA-02D 요구사항 수립 시 API 기반 근거와 수정본 코드 대조 분리. 고정 집계 공유는 실제 출력 및 사업정보 별도 사용자 검토/승인. F08/F12/R01/R03/D01 기존 상태 유지. 추가 API/운영 DB 쓰기 금지. RECOVERY_ENABLED=True(소진 승인) 불변, 재실행/marker 삭제 금지. 실제 CompanyData, DB, API 원본, 상품 원본, 인증정보 접근 없음. Windows 직접 검증/실제 호환성/성능 미확인. 신규 시험 V02 최초 oracle의 prefix 분류 오류(naver_list_product API 항목 오인)를 수정하여 재실행; 제품 코드 미수정. 최초 실패 로그 보존.
