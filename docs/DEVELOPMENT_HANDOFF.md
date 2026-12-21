# 개발 인계 및 문서 정리 안내

기준일 2026-12-04. DATA-02D-03 R11 및 DATA-03A R12 확정, R7 독립 설계 재검토 결과 수령·개발 측 검토 완료. 사용자 격리 구현 승인 및 DATA-03-IMP-01 R1 개발 자체 시험 완료. 독립 구현 감사 PASS, F01 VERIFIED(현 격리 범위).

## 최신 재개 지점 — DATA-04 D1 설계 제안
사용자 R3 소스 갱신 및 후속 개발 진행 보고. D6 독립 PASS 기준. `PROJECT_STATUS.md` §49 및 `logic/domain/DATA_04_OPERATING_DB_DESIGN.md`, `qa/DATA04_D1_DESIGN_REVIEW_REQUEST.md` 우선. 영속 초기화/재개방/잠금/중단 대사/백업·비활성 복원 통합 계약 독립 설계 검토 대기. 기존 합성 mode 및 알고리즘 재사용, 기존 쿠팡 변경 없음. 운영 DB 생성·접근/실제 API/복원 활성화 미승인. D6-R01/R02, F02/F04/R3-P01 및 이전 게이트 유지. 문서 4개만 변경, 제품 시험 미실시, PC 파일 해시/Git 미확인. 이전 안내는 역사 기록.

## 최신 적용 및 재개 (DATA-03 D6 R3 독립 PASS)
D5-B R3 / D6 독립 재검증 PASS(합성 통합 범위), D6-F01 HIGH VERIFIED, 신규 결함 0. 감사팀 직접 663/663 PASS, Windows 640/640 증거 내부 일관성 및 소스 결합 확인(감사팀 직접 실행 아님). DATA-03 합성 주문·배송 통합 감사 종결. DATA-04 선행 게이트 검토 및 격리 설계 가능, 실제 운영 DB 생성·연결 별도 승인 대기. D6-R01/R02, F02/F04/R3-P01 및 기존 운영 게이트 유지. §48 우선.
본 패치는 상태·인계·개발 검토 문서 3개만 갱신. R3 제품 변경 및 재시험 불필요. 이전 재개 안내는 당시 기록.

## 이전 적용 및 재개 (DATA-03 D5-B R3)
D5-B R2 독립 재검증 FAIL; D6-F01 HIGH REOPENED 수용, R3 국소 수정·개발 측 657/657 PASS(제품 47+72+521=640, 감사 원본 클래스 17 개발 재실행). F01 FIXED_UNVERIFIED/공식 OPEN; Windows R3 640건 source-bound 증거 확보 및 D6 독립 재검증 대기. D6-R01/R02, F02/F04/R3-P01 및 기존 운영 게이트 유지. 실제 운영 DB/API/출력·발행·등록·복원·재시작 미승인. PC 반영/Git 미확인.
R2 최신 적용본에서 로컬 변경 여부를 확인하고 R3 ZIP을 development 폴더에 압축 해제. `.venv\Scripts\python.exe -X utf8 scripts\d6_r3_test_evidence.py` 실행 후 새 R3 증거 ZIP을 검토·전달. 기존 R2 증거는 보존. 상태 §46 및 QA R2 검토/R3 재검증 요청 우선.

## 최신 적용 및 재개 (DATA-03 D5-B R2)
D5-B R1 D6 독립 FAIL(D6-F01 HIGH); R2 개발 측 수정 및 643/643 자체 검증(제품 636 + 기존 감사 7 재실행). D6-F01 FIXED_UNVERIFIED/공식 OPEN. Windows R2 원시 로그·소스 해시 수집 → D6 제한 독립 재검증. D6-R01/R02 및 F02/F04/R3-P01/기존 운영 게이트 유지. 실제 API/운영 DB/출력·발행·등록/복원·재시작 미승인. PC 반영/Git 미확인. 상세 §44 및 QA R1 개발 검토/R2 재검증 요청 우선.
R1 최신 적용본에 R2 패치를 development 폴더에서 압축 해제. 로컬 수정이 있으면 먼저 비교. Windows 증거 래퍼 실행 후 결과 ZIP을 검토하고 감사팀에 제출. 상태 §44 및 QA 문서 우선. 이전 적용·재개 안내는 당시 기록.

## 최신 적용 및 재개 (DATA-03 잔여 D1)
외부 식별자/주문·배송 D1 문서 4개 패치. `PROJECT_STATUS.md` §34, `logic/domain/DATA_03B_LOGICAL_SCHEMA.md` §17 및 `logic/domain/DB_ORDER_SHIPMENT.md` 추가 절 확인. 근거 확인과 임시 연결 설계까지만 진행. 다음은 기존 저장 원본에 대한 최소 읽기 검증 범위 승인/도구 검토. 실제 원본 열람, API 호출, 반출, 코드·DB·잠금 변경 및 시험 없음. 기존 감사 종결과 운영 차단 유지. 사용자 PC 적용/Git 미확인.

## 이전 적용 및 재개 (IMP-03 R3 독립 PASS)
R3 격리 구현 독립 감사 종결. 이번 패치는 상태·인계·감사 검토 문서 3개만 갱신한다. `PROJECT_STATUS.md` §33 및 `qa/DATA03_IMP03_QA01_R3_DEVELOPMENT_REVIEW.md` 우선. 원본 독립 결과 ZIP 별도 보관. F07 VERIFIED, R3-P01 운영 관리 쓰기 전 성능 검증 필수, F02/F04 및 운영 G01~06 유지. 후속 격리 개발은 사용자 승인 후 외부 식별자·주문/배송 근거 확인부터. 아래 이전 적용 안내는 역사 기록.

## 이전 적용 및 재개 (IMP-03 R3)
R2 적용본에 R3 F07 수정 패치를 적용한다. 로컬 추가 변경이 있으면 비교 후 적용. R2 독립 FAIL(F06 VERIFIED, F07 OPEN), R3 관련 126 PASS. Windows product 72 및 제한 독립 재검증 대기. 기존 운영/통합 차단 유지. 상태 §31 및 QA R2 개발 검토 문서 참조.

## 이전 적용 기록 (IMP-03 R2)
R1 적용본에 R2 F06 수정 패치를 적용한다. 변경한 로컬 파일이 있으면 비교 후 적용. 상품 마스터 및 관리 시험과 문서만 교체한다. R1 독립 FAIL, R2 자체 114 PASS, Windows 69/69 PASS(사용자 보고), 독립 재검증 대기. F03 VERIFIED, F06 OPEN. 운영/통합 차단 유지. 아래 이전 적용 안내는 역사 기록이다.

## 적용 방법
- 현재 배포 ZIP은 `logistics_core_project/`로 시작하는 IMP-02 코드·테스트·문서 갱신 패치다. 기존 프로젝트가 있는 `development` 폴더에 압축을 해제한다. R12 이후 로컬에서 수정한 문서가 있다면 먼저 백업하고 비교한다. 기존 CORE 소스·테스트는 그대로 유지한다. IMP-01 상품 마스터와 해당 시험 파일은 이번 확장본으로 교체한다. 이 ZIP만으로 새 프로젝트를 설치할 수 없다.
- 중간 배포본 23개는 누적본이다. 모두 동일 세 경로의 이전 버전만 담고 있다. 이 통합본 적용 후 기존 중간 ZIP은 재적용할 필요가 없다. 원본 파일은 자동 삭제하지 않는다.
- 이전 R1~R12 ZIP과 R11 원본은 필요하면 별도 보관한다. 새 채팅에는 비민감 최신 소스 및 본 정리본의 상태/요구사항 문서를 기준으로 제공한다. 공통 개발 지침/환경 문서도 함께 확인한다.

## 현재 기준 문서 (열람 순서)
1. `PROJECT_STATUS.md`: 현재 진행 지점, 확정 요약, 미확정·잔존 위험.
2. `logic/policy/DEVELOPMENT_POLICY.md`, `logic/policy/NEW_ENGINE_SCOPE.md` 및 `logic/domain/VERIFICATION_DEPENDENCIES.md`: 기존 프로젝트에 있는 공통 범위/검증 정책.
3. `logic/domain/DATA_02D_PACKING_REQUIREMENTS.md`: R11 확정 포장 요구사항 원문.
4. `logic/domain/DATA_03A_IDENTITY_DESIGN.md`: R12 식별 설계 원문 및 외부 키 검증 후보.
5. 필요 시 `logic/domain/DATA_02C_MAPPING_R4_ACTUAL_RESULT.md`, 선행 설계 문서 및 `qa/`의 감사 기록.
6. `history/PROJECT_STATUS_THROUGH_DATA03A_R12_20261202.md`: 이전 상태 문서 전문. 역사적 제안·판정은 당시 기준이며 현재 상태와 혼동하지 않는다.

`logic/domain/DATA_03B_LOGICAL_SCHEMA.md`의 R7 누적 제안 및 제10~13절을 먼저 확인한다. 신규 마스터는 `CompanyData/database/ProductMaster.db`이며 기존 `ProductsDB.db`와 기존 경로 속성은 유지한다. 논리 설계 초안 작성 완료. 물리 스키마/Repository 및 운영 연결 계약 R6 제안 작성. 독립 설계 감사 결과를 수령했다. 최신 재개 지점은 아래 감사 검토 기록을 우선한다. R6 최종 구현 명세는 미승인이다. 중요 설계 독립검토 및 외부 계약 검증 전 해당 범위 구현 금지. GOV-01 R2/R3 반려 정책 변경안은 적용하지 않는다. 최초 통합본을 기준으로 누적한 문서 패치다. 데이터베이스나 소스를 임의로 생성/수정하기 전에 업무 규칙, 미확정 계약 및 독립 검증 선행 조건을 확인한다.

## 관리 원칙
- 이후 `PROJECT_STATUS.md`에는 현재 상태, 다음 작업, 기준 버전, 사용자 PC 반영/테스트/독립검증, 미확정·차단 사항을 명시한다. 이전 전체 이력은 삭제하지 않고 history 또는 별도 결과 문서에 보존한다.
- 새 요구사항을 합의하면 해당 요구사항/설계 문서를 먼저 갱신하고 상태 문서는 요약 및 참조를 유지하는 것을 권장한다. 별도 문서 체계 확장이 필요한 경우 사용자와 합의한다.
- 기존 개발 지침 및 감사 절차 유지. 인증정보, 실제 운영 데이터, DB, API 원본, 가상환경, 실행 로그는 이번 ZIP에 포함하지 않는다.

## 파일 정리 검증
- 23개 체크포인트 ZIP CRC 확인, 경로 집합 비교: 상태 문서 23회, 포장 문서 23회, 식별 설계 문서 12회. 최신 R12에 세 경로 모두 포함.
- R11 포장 문서 SHA-256: 3b7cf03e379c48532e211f4923ec380093a11452784c0da1d988f57a05c73ec2
- 보존한 R12 상태 문서 SHA-256: 051e323903c410eb910044315037ea10895ad17a62138715a22c0f2328bc3e3e
- R12 식별 설계 문서 원본 SHA-256: 45b64b2b1b8d5dd3f0a1440be2f4ae03e1af514be3a928f549fbb3b5a08de81b
- 정리본 식별 설계 문서 SHA-256: 716c64a976d5e5bc1c56468ccebf51545622b039bc9e98f232ac0cd1f95eb882
- 식별 문서 변경은 A-09 상단 상태 표기 1건만이며, 채널별 API 키 계약은 미검증으로 유지한다. 포장 문서는 R11 당시 원문 그대로이며 말미의 DATA-03 미착수 표기는 당시 기록이다.
- 소스/DB/테스트 변경이나 실행 검증은 수행하지 않았다. 사용자 PC 및 Git은 직접 확인하지 않았다.

## 현재 재개 지점 추가 (DATA03-DESIGN-QA-01)
독립 감사 결과 수령·개발 측 검토 완료(2026-12-03). `qa/DATA03_DESIGN_QA01_DEVELOPMENT_REVIEW.md` 및 원본 감사 결과 ZIP 참조. 설계 방향 조건부 통과, R6 원안 최종 구현 FAIL. F01~04 OPEN 및 G01~06 차단 유지. 구문서 DB_LAYOUT.md, DB_CHANNEL_ACCOUNT_MAPPING.md, DB_ORDER_SHIPMENT.md의 과거 ProductsDB/packing_group 기준은 최신 R11/R12 및 ProductMaster 명칭 우선. R7 §13.7~13.8 보완안 작성 완료. R7 독립 재검토 결과 방향 조건부 통과. 다음은 사용자 명시 격리 구현 범위 승인 및 F01 수용조건 명문화. F02 권위 시점/F04 운영 상한 미확정. 승인 범위 밖 구현 및 운영 연결 금지. 기존 승인 정책 유지.

R7의 최신 설계 및 구현 제외 범위는 `logic/domain/DATA_03B_LOGICAL_SCHEMA.md` §13.7~13.8 참조. R7 독립 재검토 결과 수령·검토 완료. 사용자 PC 적용 미확인. `qa/DATA03_DESIGN_QA01_R7_DEVELOPMENT_REVIEW.md` 참조. 사용자 승인 전 구현 금지.

## 최신 재개 지점 — DATA-03-IMP-01 R1
2026-12-03 사용자 명시 승인 후 `product_master.py`와 `test_product_master.py`를 신규 작성했다. 실제 구현 범위 및 호출 계약은 논리 스키마 §14와 `qa/DATA03_IMP01_QA01_AUDIT_REQUEST.md`를 우선한다. 이전 승인 대기 표기는 당시 이력. Linux 신규 20/20 + CORE 521/521 통과. 기존 CORE 무변경. Windows 사용자 보고 신규 20/20(4.438초) 및 CORE 521/521(127.054초) 통과. 다음: DATA03-IMP01-QA-01 독립 구현 감사. 기존 감사 ZIP에 Windows 결과를 별도 전달한다. 운영/관리 수정/외부 ID/포장·운임/출고 및 복원 차단 유지. 사용자 PC 테스트 결과 보고 확인, 실제 파일 해시·실행 명령 전문·환경 버전·문서 반영 및 Git 미확인. 상태 문서 §18 참조.

## 최신 재개 지점 — DATA03-IMP01-QA-01 독립 구현 감사 PASS
2026-12-03 감사 접수·개발 측 검토 완료. `qa/DATA03_IMP01_QA01_DEVELOPMENT_REVIEW.md` 및 원본 `DATA03_IMP01_QA01_INDEPENDENT_RESULT.zip` 참조. R1 격리 내부 등록·봉인·이력·조회 계약 PASS, D03-F01 VERIFIED, 신규 결함 0. 독립 직접 실행 553/553, Windows 사용자 보고 541/541 별도. 앞선 감사 대기·F01 OPEN 표기는 당시 이력. 추가 수정/동일 감사 반복 불필요. 다음은 사용자 승인 및 관련 게이트 확인 후 포장·운임 관련 기준정보와 순수 계산의 격리 구현 범위 계획. 기존 공통 거래 및 R1 상품 조회 계약 활용, 실제 호출 관계 및 통합 시험 근거 확보. F02~04 OPEN, G01~06 차단, 기존 잔존 위험 유지. 운영 DB/쓰기·API·출고/실제 출력·복원·관리 수정 미승인. 256 합성 한도는 운영 한도가 아님. 이번 패치는 문서만 변경; 사용자 PC/Git 미확인.

## 최신 재개 지점 — DATA-03-IMP-02 R1
사용자 후속 격리 구현 승인, 상품 마스터 확장 및 순수 포장·운임 계산 완료(개발 측 자체 시험). 논리 설계 §15 및 `qa/DATA03_IMP02_QA01_AUDIT_REQUEST.md` 우선. Linux 571/571(신규 18, IMP-01 20, CORE 521, 이전 독립 시험 개발 재실행 12). 기존 CORE 무변경. 이번 ZIP 적용 전 IMP-01 R1 및 최신 문서의 로컬 추가 수정 여부 확인. 새 임시 DB schema_version=2, 기존 운영 DB/경로·자동 이관 없음. 실제 포장 물질화·출고 및 운영 연결 미구현. F02/F03/F04 OPEN, G01~G06 운영 게이트 유지. Windows IMP-02 자체 시험 사용자 보고 product 38/38(12.395초), CORE 521/521(170.254초), 합계 559/559 통과. 다음: DATA03-IMP02-QA-01 독립 구현 감사 및 결과 검토. 이전 문서의 IMP-01 다음 단계 표기는 당시 기록.

## 최신 재개 지점 — DATA-03-IMP-02 R1 Windows 자체 시험 PASS
2026-12-03 사용자 보고 결과 559/559, 182.649초. 상태 문서 §21 참조. 실제 명령 전문·환경 버전·로컬 해시·Git 미확인. 기존 감사 ZIP 및 manifest는 원본 보존하고 Windows 보고를 별도 전달한다. F01 회귀 감사 대기, F02~04 OPEN, G01~06 유지. 운영 연결·실제 출력 미승인. 이번 패치는 문서 2개만 변경하며 소스/테스트 재실행 없음. 기존 문서 적용 여부 확인 후 반영한다.

## 최신 재개 지점 — DATA-03-IMP-02 R2
R1 독립 감사 FAIL(F05 HIGH), 개발 검토 수용 및 국소 수정 완료. `PROJECT_STATUS.md` §22, `qa/DATA03_IMP02_QA01_DEVELOPMENT_REVIEW.md`, `qa/DATA03_IMP02_QA01_R2_REVERIFY_REQUEST.md` 우선. 기존 R1 대기 표기는 당시 기록. R2는 R1 적용 후 기존 포장 모듈 및 시험 파일 교체·문서 갱신. Linux 관련 64/64 자체 검증, CORE 재실행 없음(44개 원본 동일). Windows R2 40개 product 시험 대기, 독립 재검증 대기. F01 VERIFIED 유지, F02~05 OPEN, G01~06 및 기존 반출 제한 유지. 실제 운영/출고 승인 없음. 사용자 PC 적용 및 Git 미확인.

## 최신 재개 지점 — DATA-03-IMP-02 R2 Windows 자체 시험 PASS
2026-12-03 사용자 보고 product 40/40(13.718초), 실패·건너뜀 표기 없음. §23 참조. R2 CORE 재실행 없음; R1 결과와 구분한다. 다음: 기존 `DATA03_IMP02_QA01_R2_REVERIFY_PACKAGE.zip` 및 Windows 결과 별도 전달 후 독립 재검증. F05 OPEN, F02~04 OPEN, F01 VERIFIED 범위 및 G01~06 유지. 실제 운영/출고 미승인. 이번 패치는 문서 2개만 변경, 사용자 PC 문서 적용 및 로컬 파일 해시/Git 미확인.

## 최신 재개 지점 — DATA-03-IMP-02 R2 독립 재검증 PASS
2026-12-03 감사 원문 확인 및 개발 측 검토 완료. `PROJECT_STATUS.md` §24, `qa/DATA03_IMP02_QA01_R2_DEVELOPMENT_REVIEW.md` 및 원본 `DATA03_IMP02_QA01_R2_INDEPENDENT_RESULT.zip` 우선. R1 FAIL 이력 보존, R2 PASS로 현 격리 범위 IMP-02 감사 종결. F05 VERIFIED, F01 VERIFIED 유지, 신규 결함 0. 감사팀 직접 70/70, Windows R2 사용자 보고 40/40 별도. CORE 521건 R2 반복 없음. 이전 대기 표기는 당시 이력. F05 격리 계산/통합 차단만 해제; F02~04 OPEN 및 G01~06·기존 반출 제한 유지. 운영 적합성 INSUFFICIENT_EVIDENCE. 다음 권고: F03/G03 관리 수정·기대 상태·영속 요청/UNKNOWN 대사 계약을 기존 공통 기능과 대조해 설계하고 해당 범위 승인·검토 후 격리 구현. G01 실제 외부 계약 검증 전 외부 링크 제외. 실제 운영/출고/복원/이관/출력 미승인. 이번 패치 문서 3개만 변경; 코드/DB/시험/정책 변경 및 시험 재실행 없음. 사용자 PC 적용/Git 미확인.


## 최신 재개 지점 — DATA-03-IMP-03 D1
사용자 후속 개발 진행 승인. R2 기준 소스 및 감사 원문 확인, §16 관리 수정·요청 대사 설계 제안 작성. 상태 §25 전체 개발 단계 표시. `qa/DATA03_IMP03_D1_DESIGN_REVIEW_REQUEST.md` 우선. 중요 설계 독립 검토 및 관련 범위 확인 후 구현. 기존 OperationStore/WorkflowStore/DisposableDatabase 실제 호출부의 제한적 공유와 기존 `_write` 확장, 별도 엔진 없음. F03/G03 차단 유지. 외부 키/운영/복원/자동 retry/실제 출고 미승인. 이번 ZIP은 문서만 변경, 시험 미실시. 사용자 PC/Git 미확인.


## 최신 재개 지점 — DATA-03-IMP-03 D1 CONDITIONAL_PASS / D2
2026-12-03 독립 결과 접수 및 개발 측 검토. `PROJECT_STATUS.md` §26, `logic/domain/DATA_03B_LOGICAL_SCHEMA.md` §16.7, `qa/DATA03_IMP03_D1_DEVELOPMENT_REVIEW.md` 우선. D1-C01~03 모두 수용 및 명문화, 사용자 명시 구현 범위 승인 대기. 감사팀 기존 105/105 및 진단 6/6은 IMP03 제품 테스트 아님. 이전 전체 로드맵 §25 유지. 다음 승인 후 신규 schema3 격리 owner에서 기존 `_write`/등록/Repository 확장, `_run`/`_accept_reconciliation` 및 canonical/digest/time 직접 재사용, 관리 조회/편집/receipt/호환/단회 관측 통합 구현. F03 OPEN, G03 운영 차단, F01/F05 기존 VERIFIED, F02/F04 OPEN, G01~06 및 기존 반출 제한 유지. 운영 연결·복원·외부 API·재시작/재첨부/자동 retry·GUI·출고 제외. 이번 문서만 변경, 개발 실행 시험 없음, PC 반영/Git 미확인.

## 최신 재개 지점 — DATA-03-IMP-03 R1
사용자 D2 구현 승인 후 schema3 새 격리 DB 관리 기능 구현. `PROJECT_STATUS.md` §27, `logic/domain/DATA_03B_LOGICAL_SCHEMA.md` §16.8, `qa/DATA03_IMP03_QA01_AUDIT_REQUEST.md` 우선. 신규 product 시험 25+기존 40=65 PASS, CORE 521 PASS, 기존 감사 시험 schema3 호환 개발 재실행 30 PASS(합계616). 기존 감사 결과 변경을 의미하지 않음. Windows `test_product*.py` 65 및 `test_core_*.py` 521 대기; PC/Git 미확인. F03 OPEN/G03 운영 차단, F02/F04 OPEN, F01/F05 이전 VERIFIED 및 관련 회귀 확인. 독립 감사 후 결함 검토/후속 승인. 실제 운영 연결, 외부 식별자, 출고, 재시작/재첨부/자동 retry, 마이그레이션/복원, 삭제·수량키 이동·운임 폐기·계약기간/자동 선택, GUI 미구현. 본 패치는 product_master.py, test_product_master.py, 신규 test_product_management.py 및 문서 갱신. 정책/기존 CORE/포장 계산 불변.


## 최신 재개 지점 — DATA-03-IMP-03 R1 Windows 자체 시험 PASS
2026-12-03 사용자 보고 product 65/65(23.553초), CORE 521/521(157.071초), 합계 586/586(180.624초). 상태 문서 §28 우선. 앞선 Windows 대기 표기는 당시 기록. Linux 616/616은 이전 감사 시험 호환 개발 재실행 30건 포함. 다음: 기존 `DATA03_IMP03_QA01_AUDIT_PACKAGE.zip` 원본 및 Windows 사용자 보고를 별도 전달하여 독립 구현 감사 수행. F03 OPEN/G03 운영 차단, F02/F04 OPEN, F01/F05 기존 VERIFIED 범위, G01~06 및 이전 제한 유지. 실제 운영 DB/API/업무 연결/복원/재시작·자동 retry 미검증. 이번 패치는 문서 2개만 변경, 실행 재검증 없음. 로컬 파일 해시/환경 버전/실제 명령 전문/Git 및 문서 반영 미확인.


## 최신 재개 지점 — DATA-03-IMP-03 R2
상태 §29 및 논리 설계 §16.9, `qa/DATA03_IMP03_QA01_DEVELOPMENT_REVIEW.md`, `qa/DATA03_IMP03_QA01_R2_REVERIFY_REQUEST.md` 우선. R1 독립 FAIL 및 F06 수용, R2 자체 114/114 PASS. Windows product 69 및 독립 재검증 후 종결 판단. CORE 재실행 없음. F01/F03/F05 VERIFIED, F02/F04/F06 OPEN. G03 합성 종결 보류, G01~06·기존 제한 유지. PC/Git 미확인.


## 최신 재개 지점 — DATA-03-IMP-03 R2 Windows 자체 시험 PASS
2026-12-03 사용자 보고 product 69/69(16.856초), 실패·건너뜀 표기 없음. 상태 §30 우선. Linux 114/114는 이전 감사 시험의 개발 재실행 포함. CORE 521 R1 결과 유지, R2 재실행 없음. 다음: 원본 `DATA03_IMP03_QA01_R2_REVERIFY_PACKAGE.zip` 및 Windows 사용자 보고 별도 전달 후 독립 재검증. F06 OPEN, F01/F03/F05 VERIFIED, F02/F04 OPEN, G03 합성 종결 보류 및 G01~06/기존 운영 제한 유지. 본 패치 문서 2개만 변경; 사용자 PC 파일 해시/환경 버전/Git/문서 반영 미확인.


## 최신 재개 지점 — DATA-03-IMP-03 R3
상태 §31 및 논리 설계 §16.10, `qa/DATA03_IMP03_QA01_R2_DEVELOPMENT_REVIEW.md`, `qa/DATA03_IMP03_QA01_R3_REVERIFY_REQUEST.md` 우선. R2 F06 VERIFIED/F07 OPEN, R3 국소 수정, 관련 Linux 126/126 PASS. CORE 동일(44/44), R3 반복 없음. Windows product 72 대기. 독립 재검증 후 종결 판단. G03 합성 종결 보류, G01~06 유지. 이력 원문 조회 비용 운영 검증 필요. 실제 운영/출고/복원/재시작/자동 retry 미승인. PC 반영/Git 미확인.

## 최신 재개 지점 — DATA-03-IMP-03 R3 Windows 자체 시험 PASS
2026-12-03 사용자 보고 product 72/72(38.959초), 실패·건너뜀 표기 없음. 상태 §32 우선. Linux 126/126은 이전 감사 시험의 개발 재실행 54건 포함. CORE 521 R1 결과 유지, R3 반복 없음. 다음: 원본 `DATA03_IMP03_QA01_R3_REVERIFY_PACKAGE.zip`과 Windows 사용자 보고를 별도 전달하여 독립 재검증. F07 OPEN, F01/F03/F05/F06 VERIFIED(기존 범위), F02/F04 OPEN, G03 합성 종결 보류 및 G01~06/기존 제한 유지. 이력 원문 조회의 운영 규모 성능·메모리 검증 필요; Windows 시험 시간 증가 원인 미확인. 실제 운영/출고/복원/재시작/자동 retry 미승인. 본 패치 문서 2개만 변경, 개발 시험 재실행 없음. 사용자 PC 파일 해시/환경 버전/Git/문서 반영 미확인.


## 최신 재개 지점 — DATA-03-IMP-03 R3 독립 재검증 PASS
2026-12-03 감사팀 직접 132/132 PASS, 신규 기능 결함 0, F07 VERIFIED. F01/F03/F05/F06 유지; IMP-03 격리 범위 종결. R3-P01은 성능 위험(운영 관리 쓰기 승인 전 부하·메모리·거래/잠금·정리 검증 필수), 현재 즉시 R4 또는 무관한 개발 차단 없음. F02/F04 OPEN, G03 동일 owner 격리 검증 완료이나 운영 G01~06 유지. 다음 승인 후 DATA-03 잔여 외부 식별자·주문/배송 구조 및 G01 선행 조건 확인. 실제 API/운영 DB/복원/배포 미승인. 이번 문서 패치만 적용, 코드/시험 변경 및 재실행 없음. PC/Git 미확인.

## 최신 재개 지점 — DATA-03 잔여 D1 사용자 업무 확인
일반 네이버 출고는 productOrderId별 별도 포장 및 송장 등록. 같은 orderId/상품/주소로 자동 합포장 금지. packageNumber는 참고 정보이며 자동 합포장 승인 아님. 복수 물리 박스 대표 송장 방식 사용자 확인 필요. DB_ORDER_SHIPMENT.md 최신 확인 절 및 논리 설계 §17.3, PROJECT_STATUS §35 우선. D2 근거 확인 중, 외부 ID/수량/배송 예외 및 운영 게이트 유지. 문서만 변경, 코드·시험·DB 변경 및 실행 없음. PC/Git 미확인.

## 최신 재개 지점 — 네이버 다중 박스 대표 송장 사용자 확정

사용자 확정(2026-12-03): 네이버 일반 출고는 productOrderId마다 별도 포장한다. 한 상품주문에서 N개 물리 박스가 산출되면 N개 실제 송장을 발행하고 각 박스에 해당 송장을 부착한다. 마지막으로 발행된 송장 하나만 해당 productOrderId의 네이버 송장으로 등록한다. 내부에는 전체 박스·송장 관계와 대표 송장 및 등록 결과를 보존한다. 예: orderId=01, productOrderId=0001, 1팩 판매상품×10, 최대 4팩 → 4/4/2팩, 실제 송장 3개, 세 박스에 각각 부착, 세 번째 발행 송장만 네이버 등록. 다중 박스는 일반 출고이며 합포장·분리배송과 동일시하지 않는다. 다른 상품주문과 자동 합포장하지 않는다.

기존 쿠팡 대표 선택은 숫자 최댓값이며 네이버 마지막 발행 순서와 동일성 미검증. `DB_ORDER_SHIPMENT.md` 최신 절, 논리 설계 §17.4, 상태 §36 우선. 이번 확인은 사용자 업무 규칙의 확정이다. 실제 네이버 API 발송 요청/응답, 한진 발행 순서, 다중 박스 종단 시험, 합포장 예외 및 V05 전체는 검증되지 않았다. F02/F04, G01~06, V01~06 및 R3-P01의 기존 차단 유지. 운영 원본/DB/API 접근 없음. 코드·DDL·DB·테스트·공통 정책 변경 없음, 실행 시험 및 독립검증 없음. 사용자 PC 적용/Git 미확인. 다음 D2는 외부 상품 식별·코드 결측·잔여 수량의 근거 확인이며 사용자 직접 확인을 우선한다.


## 최신 재개 지점 — DATA-03 잔여 D2 사용자 확인 통합
2026-12-03 사용자 확인사항 통합. 상태 §37, 논리 설계 §17.5, DB_ORDER_SHIPMENT.md D2 절 우선. 공통 업무는 기존 쿠팡 확정 규칙 및 현재 CORE의 실제 호출부 활용, 채널별 차이만 Adapter에서 처리. 네이버 일반 productOrderId별 독립 포장·택배 전용·모든 박스 송장 보존·대표 숫자 최댓값 공통화 방향·독립/옵션 혼용·옵션 코드 우선. 마감 직전 발주확인 및 취소 재검증 유지. 사용자에게 기존 공통 업무 반복 확인 금지. 다음: 남은 실제 API 결측·식별자·수량/상태 계약과 배송/송장 증거 확인, 기존 자료로 부족할 때만 승인된 최소 검증; 이후 D3/D4 통합 설계/독립 검토. F02/F04, G01~06, V01~06, R3-P01 및 반출 제한 유지. 문서만 변경, 코드/DB/시험/정책 변경 없음, 실행 시험 및 독립검토 없음, PC/Git 미확인.


## 최신 재개 지점 — DATA-03 잔여 D3
D3 제안 작성, PROJECT_STATUS §38, DB_ORDER_SHIPMENT.md D3 및 DATA_03B_LOGICAL_SCHEMA.md §17.6, qa/DATA03_ORDER_IDENTITY_D3_REVIEW_REQUEST.md 우선. D2 미검증 조건 유지. 다음 D4 독립 검토와 사용자 승인 후 D5 합성 내부 관측→주문/배송→기존 상품·포장→Workflow 연결 범위 구현. 실제 API/외부 키 DDL/운영 DB/실제 송장/완료/복원 차단, F02/F04 및 G01~06/V01~06/R3-P01 유지. 문서만 갱신; 소스/시험/정책 변경 없음, 테스트 미실시, PC/Git 미확인.

## 최신 재개 지점 — DATA-03 D4 CONDITIONAL_PASS

2026-12-03 D3 독립 감사 결과 접수 및 개발 검토. PROJECT_STATUS §39, DB_ORDER_SHIPMENT D4, 논리 설계 §17.7, qa/DATA03_ORDER_IDENTITY_D4_DEVELOPMENT_REVIEW.md 우선. C01~C04 모두 수용/계약 보완, D5 사용자 승인 대기. 다음 승인 후 최신 실제 호출/테스트 확인, 기존 Workflow managed validator/명령 거래 확장, 합성 관측→4관계 Apply/coverage→read_codes→배송별 plan_delivery→조건부 scope 동결→합성 박스 매칭 및 대표 선택의 통합 구현. C02 실제 연결 미달이면 순수 도메인만 완료로 표기. 운영 DB/API/외부 링크 DDL/실제 발행·등록·완료·복구·원본 접근 금지. F02/F04 OPEN, R3-P01 및 G01~06/V01~06/V07-B/기존 반출 제한 유지. 관련 승인 후 합성 상한 수치/시험 명시, CORE 변경 시 521 회귀 및 관련 독립 사례·Windows 검증. 이번 문서만 변경, 실행 시험 없음, PC/Git 미확인.

## 최신 재개 지점 — DATA-03 D5-A (2026-12-03)

PROJECT_STATUS §40 및 DB_ORDER_SHIPMENT D5-A, 논리 설계 §17.8 참조. 사용자 승인으로 D5 착수. D4의 fallback 조건 적용하여 `order_resolution.py`의 실제 순수 주문 판단/기존 read_codes/plan_delivery 연결 및 대표 송장 순수 선택 구현. 신규 `test_order_resolution.py` 18/18, 기존 product 72/72 Linux 비root PASS. 기존 소스 19개·시험 30개 무변경. Windows 사용자 실행 대기. C01~C04 및 D5 전체 미종결. D5-B는 실제 관리형 Workflow `_command`/`_validate_history`/`backup._snapshot`/`_validate_workflow_recovery`를 재검토한 후 동일 거래의 주문·배송 Apply/관측/coverage/Run·박스 증거 연결, validator projection/ledger·관측/cleanup 확장 및 기존 CORE 회귀(521), 상품·신규·관련 감사 시험. 기존 순수 기능 재사용; 새 lifecycle/registry/DB/backup/retry 엔진 금지. D6는 통합 독립 감사, D5-A 증거도 포함. 실제 운영/외부 API/원본/최종 DDL·발행·등록·완료·복원 미승인. F02/F04/R3-P01 및 기존 게이트 유지. PC/Git 미확인.


## 최신 재개 지점 — DATA-03 D5-A Windows 자체 시험 PASS (2026-12-03)
사용자 보고: `test_order_resolution.py`에 해당하는 신규 시험 18/18(3.097초), 상품·포장·관리 72/72(22.561초), 총 90/90(25.658초). 실행 명령 전문·로컬 해시·환경 버전·Git 미확인. 상태 §41 우선; 이전 Windows 대기 표기는 당시 기록. D5-B에서 §40 및 D4 계약에 따라 기존 `order_resolution.py` 재사용, 기존 Workflow 관리형 명령/검증/backup/recovery 경계와 주문·배송 영속 반영, coverage, Run 동결·박스 송장·모의 마감 연결. CORE 521 및 관련 회귀는 D5-B에서 실시 예정. D6 통합 독립 감사(별도 D5-A 감사 없음). C01~C04 미종결, F02/F04 OPEN, R3-P01 및 기존 운영 게이트/반출 제한 유지. 실제 운영/API/발행·등록·복원 미승인. 이번 문서만 변경, 개발 시험 재실행 및 PC 문서 반영 확인 없음.


## 최신 재개 지점 — DATA-03 D5-B R1 (2026-12-03)
상태 §42 및 DB_ORDER_SHIPMENT D5-B, 논리 설계 §17.9 우선. D5-B 중간 연결 누락을 복구하고 최종 Linux 비root 주문 37/37(신규 19+기존18), 상품72/72, CORE521/521 총630/630 PASS. 기존 D5-A 및 상품 소스·시험 유지. 운영 API/DB/실제 발행·등록/복원/합포장/이월 없음. Windows 시험 및 D6 통합 독립 감사 다음 단계; C01~C04 미종결, F02/F04/R3-P01 및 기존 게이트 유지. 기존 쿠팡 코드는 업무 참고만, 의존 없음. 사용자 PC 반영/Git 미확인.


## 최신 재개 지점 — DATA-03 D5-B R1 Windows 자체 통합 시험 PASS (2026-12-03)
PROJECT_STATUS §43 우선. 사용자 보고 주문 37/37(34.824초), 상품·포장·관리 72/72(23.105초), CORE 521/521(191.850초), 총 630/630(249.779초). Linux 630/630 기록 유지. 명령 전문·로컬 해시·환경 버전·Git 미확인. 다음: 기존 `DATA03_ORDER_IDENTITY_D6_QA01_AUDIT_PACKAGE.zip` 원본 및 Windows 사용자 보고로 D6 통합 독립 구현 감사 요청. C01~C04 미종결, F02/F04 OPEN, R3-P01 및 기존 게이트 유지. 이전 독립 감사 시험 별도 재실행 없음. 실제 API/운영 DB/실제 출고/이월/재시작·복원 미승인. 문서 2개만 갱신, 개발 시험 재실행 및 PC 반영 확인 없음.


## 최신 재개 지점 — D5-B R2 / D6-F01
D5-B R1 D6 독립 FAIL(D6-F01 HIGH); R2 개발 측 수정 및 643/643 자체 검증(제품 636 + 기존 감사 7 재실행). D6-F01 FIXED_UNVERIFIED/공식 OPEN. Windows R2 원시 로그·소스 해시 수집 → D6 제한 독립 재검증. D6-R01/R02 및 F02/F04/R3-P01/기존 운영 게이트 유지. 실제 API/운영 DB/출력·발행·등록/복원·재시작 미승인. PC 반영/Git 미확인. 상세 §44 및 QA R1 개발 검토/R2 재검증 요청 우선.


## 최신 재개 지점 — D5-B R2 Windows 증거 수집기 보완 (2026-12-04)
PROJECT_STATUS §45 우선. 최초 Windows 증거 수집은 감사 53/53 해시 일치에도 과거 DATA-01/02 시험 17개가 존재해 실행 전 차단. 17개 원본 해시도 일치. 제품 시험 미실시. 수정 runner 패치만 적용하고 기존 명령 재실행: `.venv\Scripts\python.exe -X utf8 scripts\d6_r2_test_evidence.py`. 53개 기준 manifest 그대로; 선택적 과거 17개만 원본 해시 일치 시 허용; 전후 전체 목록 보존. Windows 43+72+521=636 대기, 이후 D6 독립 재검증. 기존 운영 게이트와 결함 상태 유지. 제품 소스/시험/DB 변경 없음. 개발 측 runner 비교/호출 검증만 수행, 제품 재실행 없음. PC/Git 미확인.


## 최신 재개 지점 — D5-B R3 (2026-12-04)
D5-B R2 독립 재검증 FAIL; D6-F01 HIGH REOPENED 수용, R3 국소 수정·개발 측 657/657 PASS(제품 47+72+521=640, 감사 원본 클래스 17 개발 재실행). F01 FIXED_UNVERIFIED/공식 OPEN; Windows R3 640건 source-bound 증거 확보 및 D6 독립 재검증 대기. D6-R01/R02, F02/F04/R3-P01 및 기존 운영 게이트 유지. 실제 운영 DB/API/출력·발행·등록·복원·재시작 미승인. PC 반영/Git 미확인.
- R2 감사 보고서: 제품 636/636, 독립 15/17, 종합 FAIL. Windows 636건 및 감사 대상 53/53, 전후 70/70 동일은 감사팀 증거 검토 결과; 개발 측 최신 PASS Windows ZIP 직접 미확인. 선택 17개 allowlist 일치, 과거 정본 출처의 독립 인증은 미완료. 개발 측 기존 업로드 원본 17/17 바이트 일치 별도 확인.
- R3: 기존 apply_query가 계산한 배송·배정 행 전체를 정규 JSON SHA-256으로 고정하고 당시 coverage에 기록한다. 불변 결과 객체를 기존 finish_query/_command를 통해 거래 최종 검증에 전달하고 기존 validate_transition이 당시 history projection과 비교. 기존 schema/DDL 및 업무 규칙 불변, 기존 R2 합성 receipt에 신규 digest를 소급 부여하지 않음. 신규 폐기용 DB만 사용.
- R2 원본 실패 2건 직접 재현, 수정 후 동일 시험 통과. 기존 정상/부분/동결/완료/대사 및 4개 신규 시험 통과. 기존 CORE 521 재실행, 감사 원본 클래스 17 재실행(중복 모듈 실행 31건은 중복이 있으므로 합계 미포함).
- 변경 제품 3파일, 기존 시험 1파일(4개 신규 시험만 추가), R3 runner/manifest 및 문서. 제품 53개 중 49개 원본 동일. R2 runner 보존, 선택 17개 허용 목록 유지. Windows R3 및 Git 미확인. 운영 성능, 재시작, 외부 API, 실제 배송 등 미검증.


## 최신 재개 지점 — D5-B R3 Windows 자체 시험 PASS (2026-12-04)

D5-B R3 Windows 자체 시험 640/640 PASS (사용자 실행 보고); D6 독립 재검증 대기. F01 FIXED_UNVERIFIED/공식 OPEN. Windows 증거 ZIP 생성 보고, ZIP 내부 해시·환경·원시 로그 직접 미확인. D6-R01/R02, F02/F04/R3-P01 및 기존 운영 게이트 유지. §47 우선.

- 사용자 실행 보고: `.venv\Scripts\python.exe -X utf8 scripts\d6_r3_test_evidence.py` 실행 후 주문·배송 47/47(45.062초), 상품·포장·관리 72/72(24.780초), CORE 521/521(151.123초), 합계 640/640(220.965초; 각 시험 실행시간 합계), 모두 OK 및 runner 최종 PASS. 실패·건너뜀 표기 없음.
- 증거 파일 `D6_R3_TEST_EVIDENCE.zip` 생성 보고. 최신 ZIP은 개발 측에 미제출이므로 내부 로그, 시험 전후 해시, runner/manifest 일치, 환경 버전 및 Git 커밋 직접 미확인. 사용자 PC 시험 성공 보고와 문서 적용 여부를 구분한다.
- Linux 자체 657/657(제품 640 + 이전 독립 감사 시험 17 개발 재실행) 기록 유지. R3 독립 재검증은 아직 미실시. D6-F01 HIGH FIXED_UNVERIFIED/공식 OPEN, R2 독립 FAIL 기록 보존, C01~C04 및 관련 종결 조건은 감사 판단 대기.
- 다음: 원본 `DATA03_ORDER_IDENTITY_D6_QA01_R3_REVERIFY_PACKAGE.zip`과 최신 Windows 증거 ZIP을 함께 독립 감사팀에 전달한다. R2 증거로 대체하지 않는다. 감사 패키지 내부 manifest 106/106 및 R3 구현 패치 공통 파일 14/14 바이트 일치 확인. 감사자가 추가 시험·판정 독립 결정.
- D6-R01/R02, F02/F04/R3-P01, G01~06/V01~06/V07-B/QA04/GOV-01 및 기존 운영·반출 제한 유지. 실제 API/운영 DB/실제 발행·등록/출력·이월/복원·재시작 미구현 또는 미검증. DATA-04 진입은 관련 선행 게이트 및 별도 승인 후 판단.
- 본 패치는 상태 문서 2개만 갱신한다. 제품 소스, 시험, runner, DB, 공통 지침 및 감사 원본 변경 없음. 개발 측 시험 재실행 없음. 사용자 PC 문서 반영 미확인.

## 최신 재개 지점 — DATA-03 D6 R3 독립 PASS (2026-12-04)

D5-B R3 / D6 독립 재검증 PASS(합성 통합 범위), D6-F01 HIGH VERIFIED, 신규 결함 0. 감사팀 직접 663/663 PASS, Windows 640/640 증거 내부 일관성 및 소스 결합 확인(감사팀 직접 실행 아님). DATA-03 합성 주문·배송 통합 감사 종결. DATA-04 선행 게이트 검토 및 격리 설계 가능, 실제 운영 DB 생성·연결 별도 승인 대기. D6-R01/R02, F02/F04/R3-P01 및 기존 운영 게이트 유지. §48 우선.
다음은 DATA-04 관련 선행 게이트와 기존 DB/path/backup/workflow/product 책임 모듈 및 호출부 확인, 격리 설계 및 검증 계획 제안. 실제 운영 DB/API/인증정보/출고/복원 금지 유지. 사용자가 승인하기 전 실제 운영 연결 없음. 개발 시험 재실행 없음, PC 문서 반영/Git 미확인.


## 최신 재개 지점 — DATA-04 D1 R2 (2026-12-04)
PROJECT_STATUS §50 및 DATA_04_OPERATING_DB_DESIGN.md §8 우선. D1 R1 독립 FAIL(HIGH 4/MEDIUM 2/LOW 1), F01~06 수용, F07 참조 표기 부분 수용. R2 설계 보완안 독립 재검토 대기. D2 구현 미착수; 새 합성 영속 mode에서 기존 거래/발급/주문/포장/Workflow/backup 재사용, durable fence/descriptor·master 전체 validator·strict backup/candidate 경계만 확장. 정상 Session/Run 재개와 dirty/HOLD 구분, dirty restart 및 잔여 journal은 명시 보류(자동 복구/재전송 없음). D3 운영 승인 전 실제 DB/API/복원·운영 권한·성능 적합성 주장 금지. D6 VERIFIED 및 모든 기존 게이트 유지. 기존 시험 변경 없음, 이번 실행 시험 0, 사용자 PC/Git 미확인.


## 최신 재개 지점 — DATA-04 D1 R2 독립 설계 PASS (2026-12-04)

PROJECT_STATUS §51, DATA_04_OPERATING_DB_DESIGN.md §8 및 §9 우선. DATA04-D1-DESIGN-QA-01 R2 PASS, D1-F01~F07 설계 VERIFIED. 개발 측 수용 및 기준 해시 확인 완료. D2 사용자 진행 결정 대기(구현 미착수). D2는 private scratch 합성 영속 pair에 한정한다. 다음 작업: 기존 책임 모듈을 확장하는 함수별 구현 순서와 실패 상태 고정, CREATE/OPEN/정상 close 및 fence, master 권위/ro, 기존 Workflow 재개, strict backup/candidate 연결, 전체 수용 시험 및 1k/5k 성능 측정. 감사 권고: source CLEAN sequence/digest 및 descriptor binding을 backup manifest에 명시, R1 baseline manifest 명명 개선. 기존 A01~A11/D1-T01~T13, R3 제품 640건/독립 원본 23건 회귀 유지. 자동 장애 해제/재전송·journal 복구·활성 복원·실제 CompanyData/API/출고·기존 쿠팡 수정 금지. 기존 위험 및 운영 게이트 불변. 이번 변경은 설계 감사 종료 기록 문서만; 실행 시험 0, 사용자 PC/Git 미확인.

## 최신 재개 지점 — DATA-04 D2 중간 구현 (2026-12-04)

PROJECT_STATUS §52, DATA_04_OPERATING_DB_DESIGN §8~10 우선. 사용자 진행 승인 확보, D2 IMPLEMENTING. `_persistent_boundary.py`의 Linux INITIALIZING bootstrap 및 `product_master._full_authority` schema3 전역 검증 기반 구현. 신규 28건 PASS, 기존 상품72/주문47 PASS, CORE521개 개별 통과(504 verbose 완료 + 미완료17 별도 PASS, 첫 실행 외부 200초 제한). 총668개 개별 자체 시험 PASS. 기존 제품/시험 53개 중 52개 동일, 기존 product_master 1개 private helper 확장, 신규 3개 Python 파일. 독립 원본23 미실행. Windows publication 미구현·차단, PC/Git 미확인. 실제 persistent DB pair 및 운영 권한 없음. 다음 작업은 D2 전체 통합을 계속하여 기존 `_run`/master/Workflow 실제 호출부, descriptor/READY/fence 및 Windows 지원, 정상 재개/장애 보류/strict backup-candidate, byte limits 및 1k/5k 성능, A01~A11/D1-T01~T13 수용 시험을 완성하고 독립 구현 감사. 새 승인 단계나 업무 엔진을 추가하지 않음. 기존 R3/D6 VERIFIED와 위험·운영 게이트 모두 유지. 체크포인트 적용 전 기존 파일 비교, 현재 사용자 PC에서 필수 실행할 시험 없음.

## 최신 재개 지점 — DATA-04 D2 실제 Linux pair 연결 (2026-12-04)

PROJECT_STATUS §53, DATA_04_OPERATING_DB_DESIGN §8~11 우선. D2 IMPLEMENTING 유지. 기존 `_persistent_boundary`와 master 전체 authority 기반을 실제 `_persistent_pair`, `_persistent_schema`, `_persistent_fence`, `_persistent_runtime`, `_persistent_history`에 연결. 기존 `_run`, `_ManagedStore`, `_receipt`, lookup/packing 및 `_snapshot` 정책 재사용. 별도 spawn 프로세스에서 부분마감→정상 종료→master revision 증가→추가 Q→최종 모의 마감 PASS, 실제 kill/journal/lock/파일 교체 차단 시험 PASS. Linux 최종 기존 640+신규37=677, 이전 독립 원본23 개발 재실행 포함700 PASS. D1 기준 53 중 46 동일/7 확장/9 신규; 기존 시험 그대로. 다음 작업은 동일 D2 안에서 terminal reference/diagnosis, 독립 부팅 receipt, frozen Run 및 실제 artifacts intent/close 연결, 기존 `_copy` 기반 strict backup/inactive candidate 및 원본/refs 검증, Windows native publication, byte cap 전수/1k·5k 부하 및 수용 시험을 마무리하고 독립 감사. 현재 trusted creation receipt를 별도 프로세스에 전달하는 합성 시험만 가능, Windows 명시 차단. 사용자 PC 필수 작업 없음. 운영 권한·자동 보류 해제·실제 journal 복구·활성 복원·API 및 기존 쿠팡 변경 금지, 모든 기존 위험/게이트 유지.

## 최신 재개 지점 — DATA-04 D2 backup/diagnosis checkpoint (2026-12-04)
PROJECT_STATUS §54 및 DATA_04_OPERATING_DB_DESIGN.md §12 우선. D2 합성 Linux pair strict backup/byte-identical INACTIVE 후보(artifact-empty 범위) 및 dirty pending read-only APPLIED_HISTORY/UNKNOWN 진단 추가. 기존 `_copy`/`_observe`/master full authority/ops history/dispatch 및 cross-master validator 재사용. Linux 최종 54+72+47+521+23=717 PASS(마지막 23은 기존 감사 원본 개발 재실행), 초기 umask 002 CORE 실패 보존 및 baseline 재현, umask 077에서 전체 통과. Windows publication 미지원, standalone boot receipt, nonempty artifact lifecycle 및 bytes capture, individual backup, terminal evidence/완전 진단, input·성능 및 나머지 수용 시험 남음. 실제 운영/자동 장애 해제/활성 복원 금지. PC/Git 미확인. 다음은 남은 D2 연결 및 검증; 별도 phase나 중간 감사로 분할하지 않음. D1 R2 설계 PASS와 D6 VERIFIED 유지, 운영 게이트 미종결.

## 최신 재개 지점 — DATA-04 D2 Artifact 영속 연결 및 JSON 재개방 (2026-12-04)
PROJECT_STATUS §55 및 DATA_04_OPERATING_DB_DESIGN §13 우선. D2 IMPLEMENTING. 이전 §54 ZIP 102/102 확인 후 trusted canonical JSON 재개방, 합성 raw/log durable intent 연결, referenced bytes pair capture/inactive copy 구현. 일반 사용자 Linux umask077 신규72+기존640+감사원본23=735/735 PASS. 제품69 Python(이전66 중63 동일/3 확장/신규시험3), 기존 시험 변경 없음. 다음 Windows capability probe 결과를 확인하고 native publication/ACL/file identity/lock 지원 구현 및 실제 Windows 시험, frozen Run/terminal/diagnosis/individual backup/1k·5k 성능/잔여 수용 조건 진행. Windows 명시 차단 유지; probe는 제품 수정 없이 기존 R3 WindowsBoundary를 활용하는 진단 전용. 운영 DB/API/활성 복원/자동 장애 해제/SQLite journal 복구 금지, 기존 게이트와 위험 유지. PC 반영/Git 미확인. 중간 누적본은 보관용, 통합 감사 미실시.

## 최신 재개 지점 — DATA-04 D2 Windows native candidate (2026-12-04)

PROJECT_STATUS §56, DATA_04_OPERATING_DB_DESIGN §14 우선. 사용자 Windows probe 모든 검사 성공 보고. 실제 제품의 native publication/dir flush/parent/config/role/backup 경계 후보 연결. 기존 5개 module 변경, 신규 native module과 시험 module 각 1개. Linux 최종 712 PASS + Windows 전용 10 SKIP, 기존 감사 원본 미재실행. 기존 프로젝트는 덮어쓰지 않고 `DATA04_D2_WINDOWS_CANDIDATE` 별도 폴더에서 기존 .venv Python으로 `scripts/data04_windows_native_evidence.py` 실행, 결과 ZIP 검토. Windows 실제 실행/내구성/성능 및 나머지 D2 조건 미완료. 기존 운영 게이트 유지. 후보만 제공, 운영 데이터 변경 없음, PC/Git 미확인.


## 최신 재개 지점 — DATA-04 D2 Windows native 증거 확인 (2026-12-04)

PROJECT_STATUS §57 및 DATA_04_OPERATING_DB_DESIGN §14~15 우선. 별도 Windows candidate 10/10 PASS(202.969초, Python 3.12.10/SQLite 3.49.1), ZIP 원본 확인 및 후보의 실제 Python 72개와 manifest/시험 전후 해시 모두 일치. Linux 712 PASS + Windows 10 PASS = 플랫폼별 722 PASS. 직접 실행 아닌 사용자 증거 확인, 제품 변경/시험 재실행 0. D2 IMPLEMENTING: 다음은 1k/5k 성능 각 3회 및 병목 분석, frozen Run/terminal/diagnosis/individual backup/input cap 및 나머지 수용 시험, 최종 독립 구현 감사. 기존 candidate를 기준으로 계속하고 원래 프로젝트 적용은 최종 누적 패치 전 보류. 운영 데이터/실제 API/활성 복원/자동 복구 금지 및 기존 게이트 유지. 전원손실 내구성, 본 프로젝트 적용, Git 미확인.

## 최신 재개 지점 — DATA-04 D2 입력 한도·frozen Run 및 성능 pilot (2026-12-04)
PROJECT_STATUS §58 및 DATA_04_OPERATING_DB_DESIGN §16 우선. D2 IMPLEMENTING. 기존 Windows 후보 manifest 87/87, Python72/72 확인; `_persistent_runtime.py`만 제품 변경, 신규 시험9/9 및 benchmark script. Linux 제품721 PASS + Windows10 SKIP, 이전 감사 원본23 개발 재실행 PASS. Windows 이전 기준10/10은 보존, 현재 변경본 미실행. 1k pilot R3 45s/D2 70s 외부 timeout124로 미완료, 250/500/750 동일 마감 시점 실측, D2 750 close 8.662초/DB87,695,360 bytes. 5k/반복/4계정/master 누적 및 SLA 미확인. 성능 원인 분리·개선 설계 검토(무결성 저하 금지, 큰 구조 변경은 승인 필요), 남은 individual backup/diagnosis/terminal, 최종 수용 시험 및 독립 검증. 기존 D1/D6/운영 게이트 유지, 실제 데이터/PC 반영/Git 없음. 중간본은 보관용.
