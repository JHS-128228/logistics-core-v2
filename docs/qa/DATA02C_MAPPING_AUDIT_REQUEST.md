# DATA-02C 상품 매핑 비교 도구 제한 독립검증 요청
대상 후보: scripts/data02_mapping_probe.py, tests/unit/test_data02_mapping_probe.py, docs/logic/domain/DATA_02C_MAPPING_PROBE.md, DATA_02C_MAPPING_SHA256.json, docs/qa/DATA02C_MAPPING_LINUX.txt. 사용자 승인 범위는 구현 및 자체 검증에 한정. 실제 데이터 읽기 잠금 유지.

검증 목적: 기존 승인 126 원본의 검증된 객체 재사용 및 F13 일관성, ProductsDB 원본 파일의 읽기 경계(메모리 DB, sidecar, ACL, 고정 필드, 악성/비정상 SQLite), Excel/CSV 파일 읽기 경계(경로, 외부 링크, 수식, 동적 키, 복수 옵션, 잘못된 헤더/자료형), 동일 상품·옵션·그룹 문맥에서의 비교 정확성과 충돌/미확인 분류, 집계 출력의 민감정보 차단, 승인 누락 차단, 원본 무변경 및 기존 잠금 유지. 비교 결과가 매핑 확정으로 오해되지 않는지 검토. 해당 위험 목록은 감사 범위를 제한하지 않음.

개발 측 Linux 신규18/18 및 메모리 잠금 조건 전체151/151, 신규 합성 파일 무변경 시험 성공. Windows 실제 신규 시험 및 환경, 실제 입력 헤더/스키마/자료형/비교 결과 미검증. F08/F12/R01/R03 ZIP/D01 및 합성 반출 FAIL 유지. 기존 CORE 전체 재감사 불필요. 실제 CompanyData, 실제 DB·Excel·CSV 및 API/인증정보에는 접근하지 말고 격리 합성 자료만 사용. 추가 테스트 및 판정은 독립 감사자가 결정. 실제 자료 읽기 및 집계 공유 가능 여부와 잔여 조건을 별도로 판정한다. 실제 상품 매핑 방식은 감사 합격 자체로 확정하지 않는다.

## Windows 자체 시험 추가 증거 (2026-12-02)
- docs/qa/DATA02C_MAPPING_WINDOWS_SUMMARY.txt: 사용자 제출 신규18/18 PASS(30.958초), plan enabled=false 및 API/DB 쓰기/반출/보고서 생성 0/false. 기존 문서의 Windows 신규 시험 미검증 표시는 이 추가 증거로 갱신한다. 실제 Windows 네이티브 경계의 모든 경합 시험, 실제 입력 호환성, Python/openpyxl 실제 버전 및 전체 회귀는 미검증.
- 감사 기준 후보/의존 소스는 docs/logic/domain/DATA_02C_MAPPING_SHA256.json의 6개 SHA256. 개발 측 보유 ZIP에서 6/6 일치. PC 소스 해시 및 Git commit 미제출이므로 감사자가 전달 ZIP과 manifest를 직접 대조하고 실제 대상 버전 기록.
- 실제 읽기 승인과 집계 공유 적합성을 분리하여 판정. 분석 결과의 분모 및 미확인/누락/충돌 분류의 정확성, 표본 부족과 실제 불일치의 구분 및 일반/조합형/그룹상품 비교 의미도 검토. 시험은 합성 자료만 사용. 실제 자료 준비/읽기 및 스위치 활성화는 감사와 별도 사용자 승인 이전에 하지 않는다.
