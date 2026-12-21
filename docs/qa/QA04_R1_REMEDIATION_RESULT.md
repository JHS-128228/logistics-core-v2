# QA-04-R1 제한 수정 결과
기준일 2026-12-01. 기준: DATA02_READ_SCOPE_QA04_CANDIDATE_20261201 + QA04 감사 원본 및 개발 검토. 후보 식별자 QA04_R1_REMEDIATION_20261201. 현재 PC Git/커밋 및 감사 대상 전체 ZIP 자체 미확인. 기존 관련 소스/시험 4/4 감사 SHA 일치 후 변경. 기존 CORE 제품/DB/다른 운영 프로그램 변경 없음.

## 1. 개발 판단 및 목표
사용자가 결함 수정과 보조 도구 최소화를 승인했다. 안전한 실제 조회 자료 확보가 우선이며, 전체 응답을 범용 익명화하는 엔진이나 별도 DB는 개발하지 않는다. 기존 26 조회 유형/3 읽기 POST/인증 범위와 9 제외·보류 범위 및 채널당 수집 상한 유지. HTTP 상태 변경 API 미추가. 승인 경계 두 개(`LIVE_ENABLED=False`, `EXPORT_ENABLED=False`)로 분리한다. 수집 승인만으로 ZIP이 생성되거나 반출되지 않는다. 반출 승인만으로 네트워크가 호출되지 않는다. 현재 양쪽 모두 잠금.

## 2. 결함별 변경
| 항목 | 수정 코드 및 동작 | 개발 검증/잔존 제한 |
|---|---|---|
| F01 | `EXPORT_SCHEMAS`, `path_issues`, `export_schema`, `export_run`: 전역 이름 검사 대신 route별 허용 경로·자료형·배열 계약을 먼저 적용. 기존 `Synth`는 승인된 경로의 합성 변환에 한해 사용. 미승인 키/자료형은 로컬 보고서 후 ZIP 차단. | A05/A16 PASS, 신규 타입/경로 시험 PASS. 전체 실응답의 승인 경로는 미확정(D01). 현재 투영 후보에 없는 필드는 전체 반출 차단; 범용 엔진/자동 승인 금지. |
| F02 | `response_state`, `Collection.get`, `load_collection`: 최소 봉투/배열 원소/ID 목록 검증 공통 적용, 예상 밖 JSON을 정상 discovery/반출에서 제외. 쿠팡 상세 주문/상품 객체, 반품 단건 배열 등 분리. | A07/A08 PASS. 전체 필수 업무필드와 서버별 변형까지 검증 아님. c_history 공식 응답 예시와 표의 차이 등 미확인 응답은 로컬 보존. |
| F03 | `validate_read_params`, `route_request`, `Collection.get/collect`, `load_collection`: 조회 필수 조건·값 검증, 순서/조회 조건/대상/바디/채널 로컬 기록, 요청 전 intent, 요청 후 result, 종료 index(형식2), 인증 횟수 분리, 원본 SHA·파일 목록·카운터·journal 대조. | A09/A18 및 journal 변조 시험 PASS. index/저장물의 동시 악의적 조작 방어 서명 아님. 구형 합성 fixture 직접 함수 시험만 허용; 실제 CLI replay 형식2 필수. |
| F04 | `Collection.get`: 429/401 및 크기/예산 중단, 연속 실패 3회(403/5xx/네트워크/봉투 오류 등) 채널 중단. 성공 응답 시 연속 카운터 초기화. 로컬 저장 오류는 즉시 중단. 자동 재시도 없음. | A10 및 신규 401/403/5xx/network 시험 PASS. 다른 운영 앱과 공유 제한에 대한 실증 아님; 600회는 상한, 첫 실수집은 별도 제한 승인. |
| F05 | `Collection.get/collect`, `run_live`, `local_structure_review`, `main`: 유효 HTTP200 JSON 원본을 구조 판정 전 저장. 인증 실패 및 정상 종료/중단 checkpoint, 원본을 재호출하지 않고 부분 구조 확인. 수집 CLI는 ZIP 생성 안 함. | A12/A20 및 저장 실패/부분 배치/분리 게이트 시험 PASS. 프로세스 강제종료로 journal/index가 없으면 UNVERIFIED_PARTIAL_LOCAL_ONLY. 원본은 보존·로컬 분석, 자동 복구/재조회/불완전 index 반출 미지원. |
| F06 | `CHANGE_TYPES`, `Synth.scalar`, `EXPORT_SCHEMAS`: 네이버 변경 이벤트의 공개 코드 후보를 별도 적용. 실제 반출 후보 경로는 `n_changed.data.lastChangeStatuses[].lastChangedType`. 미확인 값 치환/집계. | A19, 신규 잘못된 문맥 및 미등록 코드 시험 PASS. 다른 상태 enum의 API별 전체 의미는 후속 실제 업무 자료 확인 필요. |
| D01 | 작은 route별 초기 승인 스키마 및 `--local-review`로 전체 필드명·타입을 사용자 로컬에서 확인. | 공개 currentClaim 합성 조각 A06 PASS. 전체 공식 Markdown/실제 스키마 미확정. 미승인 필드 자동 반출 금지. 반출 활성화는 보류. |
| QA04-R01 | 비영 수치가 같은 값으로 치환되는 단순 사례 완화, A11 재현 방지. | 실제 구조/빈도/날짜 차이/공개 코드 재식별 가능. 완전 익명화 보장 아님. 실제 자료는 필요 항목만 선택·검토 후 별도 반출 승인. |
| 기존 R03 | `write_new`: Linux no-follow dirfd/배타 생성, Windows 부모 체인 native handle(삭제 공유 금지)/reparse 검사. `verify_live_directory`: Windows 실제 접근 시 기존 CORE WindowsBoundary의 NTFS/DACL 쓰기 신뢰 확인 재사용(제품 수정 없음). | Linux A17 PASS. Windows native 동작·실제 NTFS/ACL 미검증, Windows helper는 모든 읽기 권한/기밀성을 보장하지 않음. 원본 경로 비공유·비동기화 및 접근권한 확인 필요. `read_safe`, mkdir, ZIP stage/publish 등 전체 경계의 잔존 경합은 독립 확인 전 미해결. |

F01~F06에 대해 개발 수정 후보 및 재현 시험 성공; 독립 VERIFIED/QA-04 종결 아님. F01/D01 실제 반출 준비도, R01/R03 잔존 위험은 개별 판정 필요. R03 확인 전 실제 API 수집 활성화 금지.

## 3. 사용자 로컬 workflow (현재 잠금)
- `--plan`: 무 I/O 계획, 26 route, 9 제외/보류 및 두 게이트 표시. 지금 사용 가능.
- `--collect --allow-live-read --qa04-reviewed`: 별도 승인 패치 전 금지. 승인 후 CompanyData `data/{channel}/raw/data02/<run>/`에 원본 및 로컬 intent/result/index만 저장. 원본/요청 메타에 개인정보·실제 식별값 존재 가능. 인증 응답/HTTP 오류 본문 미저장. 실제 수집 종료 상태는 LOCAL_COLLECTION_ENDED_REVIEW_REQUIRED이며 전수 확보/전부 성공 아님.
- `--local-review <run> --qa04-reviewed`: 수집 승인 후 사용. 실제 API/인증 재호출 없이 원본 필드 경로와 자료형을 `CompanyData/data/data02_private_review/`에 저장. 미완성 journal/index 및 손상 JSON은 미검증으로 표시. 이 파일에는 동적 키에 민감정보가 있을 수 있으므로 **외부 전달 금지**. 구조 검토 후 필요한 경로만 공유 후보로 확정.
- `--replay <run> --qa04-reviewed`: 별도 반출 승인 전 금지. 현재 구조는 전체 허용 경로 미충족 시 차단; 자동으로 모든 원문 필드를 공유하는 기능 없음. 원본 재수집 금지. 실제 미확인 필드의 안전한 부분 투영은 자료 확보 후 필요한 범위에서만 확정.
- 사용자 Windows 환경은 아직 미검증. WindowsBoundary 기존 설치본 import/버전 및 bcrypt/실제 계정 권한, 로컬 비공유 ACL 및 native handle 동작은 실제 활성화 전 확인. 600회 확대 전 소량 read-only 검증을 별도 승인. 사용자 업무나 운영 API 변경 없음.

## 4. 검증 결과
Linux Python 3.13.5. 기존 DATA-01 10 및 DATA-02 39, 신규 R1 14 = 63/63 PASS; 원본 독립 A01~A20 무변경 재실행 20/20 PASS. 합계 83/83, 실패/오류/skip 0. 종료코드 DEV=0, IND=0, PLAN=0. 로그 `QA04_R1_LINUX_EVIDENCE.txt`. 기존 시험 두 곳은 엄격 계약을 반영하여 fixture만 정정: (1) `test_collect_naver_mock_all_types`의 n_conditional/n_changed/n_order_ids 봉투를 실제 공개 구조 방향으로 변경, (2) `test_permission_summary_and_limit_flag` 실패 이벤트 추가 시 calls+1. 기존 기대/시험 삭제 없음. 첫 중간 시험 49개 중 47 PASS/1 FAIL/1 ERROR 발생 후 fixture 수정, 최종 전부 PASS. DATA-01 소스/시험 감사 SHA 일치, 독립 A01~A20 파일 원본 무변경. 기존 CORE 541개 재실행 안 함(제품 소스 없음). 사용자 PC 적용/실제 Windows 실행/Git 미확인. 실제 운영 API·운영 DB·실제 CompanyData 접근 없음. 모의 네트워크만 사용.

## 5. 공식 명세 확인 근거 (2026-12-01 공개 조회)
- 쿠팡 반품 단건: https://developers.coupang.com/ko/api/returns/query-one-return-request — 공개 예시 배열.
- 쿠팡 배송번호/주문번호 단건: https://developers.coupang.com/ko/api/shipments/single-po-query-using-shipmentboxid , https://developers.coupang.com/ko/api/shipments/single-po-query-using-orderid — 각각 data 객체/배열.
- 쿠팡 상품 partial/요약: https://developers.coupang.com/ko/api/products/querying-product-approval-not-required , https://developers.coupang.com/ko/api/products/query-a-summary-of-product-info — 객체/배열.
- 쿠팡 교환 목록: https://developers.coupang.com/ko/api/exchanges/query-a-list-of-exchange-requests — 공개 예시 배열(표에는 Object 표기), 조회기간 최대 7일.
- 네이버 조건형: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-with-conditions-pay-order-seller — contents 객체 배열. 변경내역: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-last-changed-status-pay-order-seller , https://apicenter.commerce.naver.com/docs/commerce-api/2.90.1/seller-get-last-changed-status-pay-order-seller — lastChangeStatuses 및 공개 변경 코드. 자료 버전/계정별 차이는 미검증.
- 기존 26 route 근거는 QA04_API_REVIEW.md 유지. 이번에 전체 원문을 다운로드한 것이 아니며 공식 공개 예시를 실응답으로 간주하지 않음.

## 6. 다음 조건
Windows 모의 자체시험 및 계획 확인 → QA-04-R1 제한 독립 재검증(수집/반출 분리 판단) → 필요한 Windows 실제 경로 메타 검증 및 사용자 승인 → 소량 실계정 read-only 수집 → 로컬 자료 구조 확인 → 필요한 경로/값만 별도 반출 검증. DATA-02C/D 전 실제 매핑/DB 확정 금지. CORE 종결 유지. 지금 실제 호출 및 반출 금지.
