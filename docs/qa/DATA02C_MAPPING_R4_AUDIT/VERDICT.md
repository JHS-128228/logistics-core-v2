# 최종 판정
- R4 기술검증 PASS, F13~F18 VERIFIED 유지, 신규 제품 수정 필수 아님. 전체 재감사 불필요.
- 실제 수정본 로컬 재실행 CONDITIONAL_PASS: R4 현지 해시 보고 인정, 동일 native 경계/환경 및 고정 입력 경로·ACL·no sidecar/link·정적 입력·비공유/비동기화 재확인, 별도 사용자 승인, MAPPING_ENABLED만 True 변경 및 활성화 diff/해시 대조. 기존 수집/반출 정책 유지.
- 활성화 확인 후 실행: python -B -X utf8 scripts\data02_mapping_probe.py --confirm-private-storage --allow-products-read --confirm-inputs-static --modified-tabular-inputs
- DATA02_MAPPING_PROBE_OK, tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY, 표 문맥/식별 관계 집계 비어 있음/0, live_calls=0, db_writes=0, export_created=false, report_written=false, mapping_finalized=false 확인. 옵션 누락 결과는 사용 금지. BLOCKED 시 단계만 확인. 이전 R3 활성화 해시 재사용 금지.
- 코드 단독 대조는 수정본의 행 단위 관측; 실제 코드 진실성이나 상품별 연결, 전수 일치 증명 아님. API 문맥 근거와 분리하여 DATA-02D 진행. 신규 DB 설계/생성/이관 별도 범위.
- 고정 집계 제한 공유 CONDITIONAL_PASS(실제 출력의 사업정보 검토 및 별도 승인). 원본/개별 관계/합성 JSON·ZIP 반출 FAIL 유지. F08·F12 및 기존 위험 유지.
