# DATA-02C Mapping R1 제한 독립 재검증
## 대상 및 범위
logistics_core_project (8).zip SHA256 b89f43d318a0d8c9cdcfd8836ce98fa52fdc24af57d699164e8c2061dd951d67. 직전 (7) SHA256 d778ab2981182ff3919952c2be63535dd242967f575522556574b5f0e9d0cb68. ZIP CRC 정상. R1 문서/요청/Windows 요약/Linux 기록/manifest/PROJECT_STATUS/PRODUCTS_DB_REBUILD_DIRECTION 및 실제 source/test diff 검토. 566→588 추출 파일(소스·시험·문서·설정 allowlist; 이전 보고서 집계 필터와 일부 차이), 수정 3/추가22/삭제0, CORE17/17 동일, manifest7/7, diff를 메모리에서 적용해 후보 3개 일치. 원본 M 시험 사본 동일. 588/588 해시 불변. Git commit 미확인. 실제 운영 자료와 인증정보 미접근.
## 결과
F14/F15/F16 VERIFIED, F13 유지. F17 MEDIUM OPEN: 명시적으로 비정상인 originProductNo/groupProductNo를 미반환 echo와 동일 처리. 이전 버전에도 존재, 새 coverage의 absence 판정까지 영향. S08 두 하위 실패 및 baseline 재현. 상세 FINDINGS.md. 읽기 안전성과 최종 매핑 정확성 분리. 종합 CONDITIONAL_PASS. 신규 HIGH/CRITICAL 없음.
## F14
verify_worksheet_bounds 321~352행은 선언 상한과 실제 XML row/cell 좌표 비교, 역순·중복·행 불일치 및 자원 상한 차단. parse_xlsx는 범위를 reset해 무제한 읽지 않음. table_rows 287~310행은 2개 이상 후보 헤더 종류의 후속 등장 시 기존 부분 결과 폐기. M04/M05, S01~S03 및 기존 정상 파싱 시험 통과. 지원하지 않는 구조를 차단하며 모든 실제 Excel 형식 지원 보장 아님. openpyxl 내부 _get_source 의존, 현지 호환성 확인. 사용자 입력 최대 규모 성능 및 특수 workbook 미검증.
## F15
DetailCoverage 132~143행 및 context_match 146~156행, api_indexes 217~270행과 summarize 424~446행: 미확보/관측 부재/불완전/코드 누락·불일치/충돌 분리. 불완전한 상세의 단일 일치 및 부재를 보수적으로 보류, 복수 후보 충돌 우선. M06/M07 및 S04/S05 통과. 기존 기대값 두 개의 변경은 시험 입력 및 비교 기준 그대로 상세가 확보된 그룹의 다른 원상품, 원상품 옵션 ID 8 부재를 DETAIL_NOT_OBSERVED→OBSERVED_DETAIL_TARGET_ABSENT로 변경; 적절. F17은 명시적 불량 echo 검증 경계, 원래 결함의 해결과 구분. 실제 판매 시점의 상품 삭제/불일치 단정 금지.
## F16
multiplicity 399~410행 및 summarize 450~485행: 관계별 구문상 유효 문맥-정확 코드 고유쌍, distinct pairs/contexts/codes 및 양방향 그룹 집계. S06 독립 기대값 (3 contexts,2 codes,4 pairs,2 shared groups,1 conflicting context) 일치, 역순·중복 불변, 합성 민감값 미출력. S07 관계별 단위 분리. M13 원본 통과. 공유 자체가 오류 아님, DB 유효성·정답 매핑·전수 보장 아님; 무효/누락 문맥 제외로 분모 해석 주의. 일반 네이버 주문 옵션코드 자체를 독립 옵션 ID로 가정하지 않음. 최종 업무 규칙은 실제 자료 확인 후.
## 회귀 및 출력
Q/R16/16, M17/17(메모리 SQLite 실제 query_only 쓰기 거부, 무파일 연결, sidecar/link 차단, 126 합성 원본·118 입력 객체 보존, index 교체 차단, CLI fixed error, 민감값 미출력). F13 전역 단일 시점 미보장 유지. 고정 상태/관계명/정수/Boolean만 출력. 집계는 상품 운영 규모와 충돌 등 사업정보를 포함 가능. 실제 출력 사용자 검토 후 승인 필요. Windows 요약 26/26 및 plan 일치, 직접 Windows 실행 아님.
## 실행 및 판정
제출본 158/159(이전 활성화 복구 스위치 충돌), 메모리 잠금 모의159/159, M17/17, Q/R16/16, S7/8. 기존 소스 수정 없음. baseline S08 별도. 정확한 명령·환경·증거 한계 TEST_RESULT.md. 실제 자료 읽기 및 탐색 매핑 조건부, F17 영향의 최종 매핑 확정 전 해결/검증, 공유 별도. VERDICT.md.
## 후속 범위
사용자 결정 신규 통합 ProductsDB 구축 방향 유지. 기존 DB 보존, 이번 DDL/DB 생성/이관 미검증 및 미승인. DATA-02D 업무 규칙 확정 후 DATA-03 설계 별도 검증. F08/F12/R01/R03 ZIP/D01 유지. 신규 도구 프레임워크/전역 잠금/전체 재감사 불필요. F17 수정은 기존 분기 제한 보완. 최종 위험 수용 및 승인 사용자 결정.
