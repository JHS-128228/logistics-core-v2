# DATA03-ORDER-IDENTITY-D6-QA-01 R2 개발 검토 및 R3 대응

- 기준: R2 감사 제출 ZIP SHA-256 `836d4a324f720e026c5be2f2c690af7fb6f2b807e6a7413a301abf587d068abc`, runner 수정 ZIP `81c4ea39925548e836bf0cb43f757e34dac40c25cfef7486343da344500df6e4` 직접 일치. R2 manifest 96/96. 신규 감사 원본 SHA-256 `bfcc1932654f9e4eb5e2cc22b62b0d6e0b7133b234220ee4de3e6d6c4975c73e`. 실제 Git 및 최신 PC 반영 미확인.
- 감사 판정 FAIL, F01 HIGH REOPENED. 제품 회귀 636/636, 독립 15/17, 종합 651/653. 두 실패는 시험 관리자가 수행한 내부 fault injection; 공개 API 입력으로 악용 가능한 증거 없음. 실제 운영 사고 아님. R1의 schema 및 cross-account 방어는 감사에서 확인.
- Windows 감사팀 검토: 636/636, 대상 53/53, 전후 70/70 동일, 선택 17/17 allowlist 일치, runner 적절. 개발 측 새 PASS Windows ZIP 직접 미수령, 감사 결과에서 인용. 과거 17개 파일의 제3자 인증은 없음; 기존 제공 logistics_core_project.zip과의 직접 비교는 17/17 일치. 원본 출처 인증과 바이트 비교 구분.

## 결함 및 판단

| ID | 판단 | 근거/처리 |
|---|---|---|
| D6-F01 HIGH | 수용 | R2-A 사유와 R2-B 계획명 변조가 APPLIED로 저장됨. 기존 `_validate_query_outcomes`가 상태/수량을 중심으로 검사하고 기대 전체 계획의 독립값이 거래 최종까지 전달되지 않음. 원본 2건 직접 재현. R3 기대 digest/coverage를 동일 거래 최종 및 역사 replay에서 검증. FIXED_UNVERIFIED/OPEN. |
| D6-R01 MEDIUM | 수용·후속 | 감사에서 1 MiB response_ref 허용 재확인. 외부 Adapter 활성화 전 byte 상한 검증. |
| D6-R02 MEDIUM | 수용·후속 | 전체 상태 ledger 및 전역 replay의 증가 비용; 신규 해시 비용 포함. 운영 예상 규모/1k·5k/잠금 검증 전 활성화 불가. |

## 변경 범위와 재사용

`order_workflow.py`: 기존 기대 배송/배정 행을 `_delivery_digest`와 frozen `_QueryEvidence`에 사용. `apply_query`에서 기존 후조건 유지, coverage detail에 digest 기록. `validate_transition`에서 해당 시점 digest 비교. `verify_query_evidence`에서 원래 coverage 및 기대 digest와 최종 DB 비교. `workflow_store.py`: 기존 `_command`의 최종 callback 및 `finish_query` 결과 전달, `workflow_runtime.py`: 관리형 override에서 callback 전달. 기존 transaction/ledger/backup/recovery/hold/상품 조회/포장/대표송장 기능 그대로. 신규 엔진 없음. `test_order_workflow.py` 4개 추가, 기존 본문 불변. R2 53개 제품·시험 중 49개 바이트 동일. R2 runner 보존, 고정 allowlist를 유지한 R3 runner와 신규 manifest. 기존 쿠팡 운영 소스 의존/변경 없음. R3 digest는 외부 서명이나 모든 증거 동시 위조 방지 보장이 아님. R2 기존 receipt 자동 이관 없음. 신규 격리 DB만 사용.

## 개발 측 자체 검증

Linux 비root Python 3.13.5 SQLite 3.46.1: 주문 47/47, 상품 72/72, CORE 521/521, 독립 원본 R2 클래스 17/17(상속 원본 7 + R2 신규 10) 합계 657/657. 중복 모듈 실행 31건 별도 수행, 합계 제외. R2 원본 2건 실패 재현 및 R3 직접 재실행 통과. 신규 시험 4건: 사유/체크리스트/송장명/운임 변경, 사유와 coverage digest 동시 변경, 전역 replay 이후 변경, 역사 snapshot 불일치/누락. 정상/부분/동결/완료/UNKNOWN 및 legacy 회귀. 기존 시험 완화 없음. 신규 runner 비교 6개 조건, 주문 47건 제한 smoke PASS; Windows 전체 실행은 미실시. 원시 로그 별도 포함.

D6 종료 불가, DATA-04 의존 통합 차단 유지. F02/F04/R3-P01 및 G01~06/V01~06/V07-B 등 기존 운영 게이트 유지. 실제 API/운영 DB/실제 출력/송장/복원/재시작/운영 성능 미검증. 제품 파일 외 공통 정책 변경 없음. 독립 재검증 및 사용자 승인 없이 완료/운영 활성화 금지.
