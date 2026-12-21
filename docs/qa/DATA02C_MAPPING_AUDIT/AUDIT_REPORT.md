# DATA-02C 상품 매핑 검증 도구 독립 기술 감사
## 결론
CONDITIONAL_PASS. 읽기 전용 및 값 없는 집계 구조는 적절. F14(파싱 누락/열 오인), F15(확보 상세 내 대상 부재와 미확보 혼합), F16(코드 다중 관계 검증 누락) MEDIUM OPEN. 상세 근거 FINDINGS.md. 실제 읽기 적합성은 조건부, 현 단계 매핑 실행은 제한 수정 후 권고, 집계 공유는 별도 사용자 검토 후 조건부, 합성 JSON/ZIP 반출은 FAIL. 기존 F13 VERIFIED. 추가 CRITICAL/HIGH 확인 없음.

## 범위/버전
대상 logistics_core_project (7).zip, SHA256 d778ab2981182ff3919952c2be63535dd242967f575522556574b5f0e9d0cb68. 직전 (5).zip 비교: source/test/doc/config 540→564, 1개 변경(PROJECT_STATUS), 24개 추가, 삭제 0, CORE 17/17 동일, 후보 manifest 6/6, CRC 정상, 검사 후 564/564. 새 실행 스크립트 1개 및 신규 시험 18개. Git 최신본 및 현지 동일성 미확인. .venv/git/cache/CompanyData 등 제외. 운영 자료 접근 없음. 상시 VERIFICATION_INSTRUCTIONS.md 적용. 상세 integrity.txt, change_manifest.txt, source_sha256.txt.

## 검증 결과
- 기존 DATA-01/02 개발 시험 제출 상태 150/151(이전 복구 스위치 True, 잠금 전제 시험만 실패), 프로세스 내 잠금 모의 151/151. 신규 18/18 포함. Q/R 16/16, 신규 M 12/17 통과(5개 실패, 6개 assertion). Windows 18/18 제출 요약만 확인. 상세 TEST_RESULT.md 및 원문.
- ProductsDB: 고정 sibling 경로, source bytes read_safe, 파일 및 부모 ACL 검사, sidecars 전후 검사, rollback header 확인, 최대 32MiB 및 20000행. sqlite3.connect(':memory:')/deserialize, trusted_schema=OFF/temp_store=MEMORY/query_only=ON, 일반 products 테이블의 6개 고정 필드. M15로 query_only 실제 DELETE 거부, filename 없음 확인. M02 sidecar/link/schema 차단. 실제 Windows 새 파일 경계 및 현지 deserialize, 전역 스냅샷/동시 쓰기는 미검증. 파일 ACL 검증과 열기 간 경합은 신뢰 저장소 및 정지 조건 전제. 메모리 DB가 운영 DB 변경을 의미하지 않음. 실제 packing_group/운임/수량 규칙 미확정; ACTIVE_VALID는 후보 검사 통과이지 업무 사용 승인 아님.
- Excel/CSV: 정확 문자열, CP949/UTF-8 BOM 탭 CSV, 수식 및 줄바꿈 복수값 보류, 16자리 이상 Excel 숫자 ID 보류, 여러 visible 시트 미확인, 등록 양식은 헤더만. 32MiB/128MiB unzip/1000 entries/20000 rows/2M cells 계획. F14로 실제 범위·중간 헤더 검증 보완 필요. 실제 헤더/복수값 표기/파일 존재·시점은 미확인; 미지원 구조 추측하지 않기.
- 채널 관계: 쿠팡 sellerProductId+vendorItemId 동일 문맥, 네이버 productId/originalProductId, groupProductId+originProductId+옵션 서명, 원상품 내 조합코드/ID의 후보 유일성, 채널 목록 연결이 유일할 때만 상세 사용. M08/M17 정상·충돌 확인. 네이버 공식 공개 명세 관련 경로 확인: https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product (원상품/채널상품/판매자코드), https://apicenter.commerce.naver.com/docs/commerce-api/current/read-product-product (그룹, 원상품, 표준 판매옵션), https://apicenter.commerce.naver.com/docs/commerce-api/current/read-origin-product-product (원상품 상세). 현재 공식 문서 전체 스키마 전수 검증은 하지 않음. 쿠팡 공식 재검색은 해당 필드 검색 결과 미확보; 기존 QA-04/업무 구조 검토 근거 및 합성 문맥 시험으로 제한. F15,F16 개선 필요.
- 분모: 주문 수량이나 주문 건수가 아닌 고유 관측 문맥 튜플, Excel은 판독행. 실제 관측 수·기존 수집 누락 때문에 전수/동시점 비교 아님. 동일 코드 공유를 오류라고 단정하지 않고 다중 관계만 분리. ACTIVE_VALID/EXACT_MATCH/EXACT_UNIQUE_CODE_CANDIDATE는 운영 resolver 결과가 아님.
- F13: 126개 검증, 118개 적격만 소비, 8개 구조 불일치는 검증하되 비교 제외. M10 실제 객체 내용/순서 대조, 원본 파일 해시 불변. M11 loader 후 index 변경 차단. 기존 Q/R 통과. 전체 저장소의 단일 시점 원자적 스냅샷은 보장하지 않음. 모든 쓰기 중지 필수.
- 출력: 고정 enum/키·정수/boolean, 합성 민감값 및 동적 키 미출력, 실제 CLI 예외 시 고정 stage만. 파일 보고서/ZIP/인증/HTTP/DB 운영 연결 없음. `--plan` enabled=false, 세 승인 플래그에서도 잠금 BLOCKED APPROVAL. 집계 수치 자체는 사업정보이므로 별도 사용자 검토. 실제 출력 미검토.

## 결함/잔존 위험
F14/F15/F16 등록. 기존 F08/F12 및 R01/R03 ZIP/D01 유지. F01–07/F09–11/F13 VERIFIED 유지. RECOVERY_ENABLED=True 기존 소진 승인, 재실행/marker 삭제 금지. F14는 실제 비교 실행 전 수정 권고, F15/16은 같은 수정에 함께 반영 권고(최종 매핑 확정 전 필수). F14~16은 데이터 정확성 문제로 실제 유출 또는 운영 변경을 관측한 것은 아님. 전체 재감사나 범용 매핑 엔진, 새 DB, 자동 매핑/새 파싱 프레임워크 불필요.

## 후속 판단
VERDICT.md 참조. 현지 6+3 해시, Windows native/deserialize 및 실제 입력 신뢰 경로 확인, 불변 입력, 사용자 별도 승인, 변경 diff/hash 확인 후 MAPPING_ENABLED 한 줄 활성화. 합성 반출 금지. 실제 ProductsDB/Excel/CSV/CompanyData/API/인증 접근 또는 제품 수정 없음. 실제 운영 규모와 실제 데이터 관계 미검증. 독립 판단 사항: 제한 변경 중심 감사, 기존 잠금 시험 불일치 별도 처리, 신규 결함 심각도 및 기술적 읽기와 결과 사용의 차단 여부 분리. 초기 M01의 SQLite 내부 trace 오판 수정 후 최종 실행 기록 사용.
