# DATA-02C F13 제한 독립 재검증 요청

대상: DATA02C F13 수정 후보, manifest `docs/logic/domain/DATA_02C_BUSINESS_R1_SHA256.json`. 감사 원본 Q10 재현 원인 및 변경 영향 범위, 기존 보안 경계 유지 여부를 독립 확인한다. `DATA02C_F13_R1_RESULT.md`, `DATA02C_F13_R1.diff`, `DATA02C_F13_R1_LINUX.txt` 참조. Windows 대상 시험 사용자 제출 결과: business 15/15 PASS(155.028초), structure 5/5 PASS(64.166초). 상세 DATA02C_F13_R1_WINDOWS_SUMMARY.txt 참조. PC 후보 해시 출력은 아직 미제출이며 확인 후 감사 인계. Windows 전체 회귀 및 감사자 직접 Windows 시험과 구분한다.

개발 측 인지 검증 사항: 검증된 index/eligible rows와 소비 목록 일관성, 진단 파일의 동일 digest, 파일 유일성, 승인 Run 계약, 소비 중 index 변경, 기존 load_collection 3개 unpack 계약 및 영향, 원본/API/DB/인증 및 반출 잠금, 출력 고정성. 위 항목은 범위 제한이 아니다. 독립 감사자는 재현/추가 시험과 최종 판정을 독립 결정한다. 기존 전체 CORE 반복 감사 요청이 아님. 기존 F08/F12 및 합성 반출 FAIL은 별도 유지. 운영 데이터/인증/CompanyData/실제 API/DB 접근 금지. 실제 Windows 미실행을 PASS로 표시하지 않는다. F13 해결 여부와 향후 최종 상품 매핑 검증 착수 조건을 구분한다.
