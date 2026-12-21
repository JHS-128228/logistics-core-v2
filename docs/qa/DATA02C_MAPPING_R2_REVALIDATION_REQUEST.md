# DATA-02C Mapping R2 — F17 제한 독립 재검증 요청

대상: R2 수정 후보(기준 R1 감사 SHA256 및 신규 DATA_02C_MAPPING_R2_SHA256.json). Git commit 및 PC 전체 소스 미확인. 사용자 PC 후보4/의존4/CORE17 해시 확인 통과. Windows 결과는 DATA02C_MAPPING_R2_WINDOWS_SUMMARY.txt 참고. 요구사항 및 변경 범위 DATA_02C_MAPPING_R2.md, diff, Linux 로그, 기존 R1 감사 원본 참고.

독립적으로 F17 수정 적합성, 정상/생략/비정상/null/불일치 echo 및 복수 상세의 영향, 원상품/채널상품/그룹상품의 식별 문맥과 positive/absence/multiplicity 집계 정확성, F13~F16 회귀, 원본 보호 및 출력 경계를 검토하라. 실제 로컬 자료 읽기/분석 착수 적합성과 집계 외부 공유 적합성은 분리하여 판정하라. 위 범위는 개발 측 인지 위험이며 추가 결함 탐색 및 시험을 제한하지 않는다.

개발 결과: 매핑32/32, 기존 독립 원본41/41, 전체 DATA-01·02 165/165(메모리 복구 잠금 모의), 실제 스위치 164/165(기존 승인 전제 충돌 1개). 기존 시험 무변경. CORE17개 불변. 사용자 PC 전체 Git 및 실제 파일 호환 미확인. Windows 매핑32/32 PASS(28.834초), --plan enabled=false 확인. 독립 재검증 미실시. MAPPING_ENABLED=False. 신규 DB 구축은 후속 설계 범위. F08/F12/R01/R03 ZIP/D01, 합성 반출 FAIL, F13 전역 동시변경 한계 유지.

실제 운영 DB, 상품 Excel/CSV, API 원본, 인증정보 및 CompanyData 접근 금지. 격리된 합성 자료만 사용. 실제 API 호출/DB 변경/반출 금지. 감사 계획, 추가 시험, 결함 심각도, 잔존 위험 및 최종 판정은 독립감사자가 결정한다.
