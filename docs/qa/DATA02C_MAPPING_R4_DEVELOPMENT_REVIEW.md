# DATA-02C Mapping R4 최종 개발 측 감사 검토

- 기준일: 2026-12-02. 감사 원본: DATA02C_MAPPING_R4_AUDIT_PACKAGE.zip. 감사 후보 전체 ZIP SHA256은 감사자 보고 기준이며 전체 후보 ZIP 자체는 미보유. 사용자 PC Git 미확인.
- 감사 판정 수용: R4 기술 PASS, 신규 제품 결함 없음, F13~F18 VERIFIED 유지. 기존 F08 OPEN, F12 유보 유지, 누적 16/18. 추가 제품 수정 또는 전체 재감사 불필요. 실제 재실행 및 고정 집계 공유는 CONDITIONAL_PASS(각각 별도 승인), 합성 반출 FAIL 유지.
- 개발 측 직접 확인: 감사 ZIP CRC 정상; 감사 목록의 Python 142/142 파일을 기존 제공 ZIP에서 기준 SHA256과 일치하는 바이트로 격리 재구성. 후보6/의존4/CORE17=27/27 일치. 독립 원본 시험 60/60 PASS(기존54+신규6), Linux Python3.13.5/openpyxl3.1.5, 일반 사용자 nobody, 합성 자료만 사용. 시험 후 Python142/142 해시 불변. 이번 개발 측 검토에서 개발 매핑44개 및 전체 DATA-01·02/CORE 회귀는 재실행하지 않음. 감사의 104/104 및 Windows44/44는 각 보고 근거.
- 실제 소스 검토: summarize()는 modified_tabular=True에서 표의 prod/opt를 None으로 처리하여 코드 단독 대조와 관계 대조를 분리한다. main()은 --modified-tabular-inputs를 자동 강제하지 않는다. R4-OP01은 수용하는 운영 위험으로 승인 명령/출력 검사에 반영한다. 옵션 누락 실행 결과 사용 금지. R4-L01은 ID 헤더 삭제 및 수식/줄바꿈 셀의 보수적 파싱 제한으로 유지. 코드 자체의 원본 진실성 및 전수 상품 매핑은 미확정. 최초 V02 oracle 정정은 감사자 시험 분류 오류 정정으로 기록, 제품 변경 없음.
- 실제 재실행 전: R4 PC 해시 일치/Windows44 PASS 사용자 보고 인정. 이전 Windows native 합성 경계 PASS는 역사적 증거. 동일 환경 및 고정 경로, private ACL, no links/sidecars, 비공유·비동기화, 정적 입력/쓰기 중단 조건을 재확인하고 별도 사용자 승인 후 MAPPING_ENABLED만 True로 바꾼 활성화 해시/diff 제공. R3 활성화 해시 재사용 금지. 실제 자료 읽기 전 승인 필수.
- 활성화 후 명령: python -B -X utf8 scripts\data02_mapping_probe.py --confirm-private-storage --allow-products-read --confirm-inputs-static --modified-tabular-inputs
- 결과 기준: DATA02_MAPPING_PROBE_OK, tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY, 표의 master_code/api_context/option_code_master/option_id_code_candidate 빈 집계, 표 식별 관계 0, live_calls=0, db_writes=0, export_created=false, report_written=false, mapping_finalized=false. BLOCKED 시 단계만 확인. 결과 공유는 실제 출력 및 사업정보 검토와 별도 사용자 승인 후. API 근거와 수정본 코드 대조를 분리하여 DATA-02D 설계. 신규 ProductsDB 스키마/생성/이관은 별도 범위.
- 제품 코드 변경 없음, 실행 잠금 False 유지. 실제 자료/인증/API 접근 없음. 기존 R01/R03/D01 및 F13 전역 원자적 스냅샷 한계, F08/F12, 수집/반출 잠금 유지. 사용자 PC 문서 반영은 미확인.
