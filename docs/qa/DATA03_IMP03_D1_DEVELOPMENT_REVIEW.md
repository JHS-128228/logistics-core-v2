# DATA03-IMP03-DESIGN-QA-01 개발 측 검토 및 D2 계약 명확화

- 기록일: 2026-12-03
- 기준: DATA-03-IMP-02 R2 독립 PASS, D1 관리 수정 설계(§16), 독립 결과 원본 `DATA03_IMP03_D1_INDEPENDENT_RESULT.zip`.
- 판정: 독립 CONDITIONAL_PASS. 신규 제품 결함 0(미구현). C01 HIGH/C02 HIGH/C03 MEDIUM은 필수 구현 계약 명확화 조건. 아래 D2는 개발 측 수용 및 설계 명문화이며 독립 구현 검증이 아니다. F03 OPEN, G03 운영 차단 유지. 사용자 명시 범위 승인 대기.

## 실제 근거 및 결함별 판단

| 조건 | 판단 | 실제 R2 소스/독립 실험 근거 | 보완 |
|---|---|---|---|
| C01 | 수용 | `product_master.py:262–287` MasterSnapshot, owner UUID, generation 1, schema 2; `_identity`(216행); E01 서로 다른 owner의 item_id=1 | 원본 관리 DTO의 기대 identity/generation/schema를 명령 필수 입력으로 대조. 신규 키도 예외 없음. 잘못된 대상 요청에는 영수증도 쓰지 않음. |
| C02 | 수용 | `database.py:_run`의 WORK rollback은 일반 NOT_APPLIED이며 반드시 _blocked를 설정하지 않음; E06. `workflow_store.py:_guard/_historical/cleanup`의 별도 integrity hold 선례; `product_master.py:_check/_write/repository/cleanup/read_codes` | Master owner 공통 guard, 양방향 증거 검증, 정상 정리 전 전체 증거 검사. DB UNKNOWN과 별개 latch. |
| C03 | 수용 | `product_master.py:298–321` 변경 시만 master_revisions 저장; E02 no-op key 미예약은 기존 범위의 동작. `operation_store.py:_canonical/_digest/_now`; E03/E04; `workflow_store.py:_historical/_command/reconcile_command` | CHANGED/NOOP/REJECTED 명시. 결정적 사전 업무 거부의 영속 기록, 기술 실패·무결성 이상 제외. 기존 register_* 반환/중복 오류 호환. |

## 재사용 판단 수정

D1 §16.1의 공통 helper 추출은 후보였으며 D2 §16.7에서 우선 직접 재사용으로 좁힌다. `DisposableDatabase._run` 및 `_accept_reconciliation`, `_canonical/_digest/_now` 직접 호출. OperationStore의 SyntheticPlan/work, WorkflowStore의 workflow snapshot·업무번호·audit SQL은 Master에 가져오지 않는다. 검증된 동일 불변식만 작은 helper를 공유할 수 있으며 이번 기준에서 기존 CORE 파일 변경을 전제로 하지 않는다. `SyntheticProductMaster._write`와 등록 콜백 및 이력 저장, Repository를 확장한다. 별도 엔진·별도 DB 금지. 실제 구현 시 구체 변경 파일/함수와 호출/회귀 결과 기록. CORE 변경이 필요하면 근거와 영향 범위 및 521 전체 회귀·관련 독립시험/Windows 검증을 적용한다. 기존 `read_codes→plan_delivery` 실제 연결 회귀 필수.

## 독립 시험 및 검증 범위

감사팀 보고: Linux Python 3.13.5 SQLite 3.46.1, nobody. 선택 기존 시험 105/105, 독립 진단 E01~E06 6/6. 진단에는 toy schema 및 R2/CORE 실제 기능의 반례 포함. IMP-03 구현 PASS 아님. CORE 전체 521 재실행 없음. 사용자 Windows 미실행(IMP03). 개발 측은 이번 문서 변경 단계에서 실행 시험 재실행 없음.

개발 측 확인: D1/R2 감사 ZIP SHA256 보고와 일치, 두 manifest 각각 67/67 및 85/85, D1 소스 19/19·시험 29/29 R2 일치, R11/R12 및 정책/범위 4/4 일치, D1 문서 배포 4/4 일치, 결과 ZIP 7개 CRC 정상. D1의 R2 기준 상태/인계 문서는 R2 감사 후 기록이 포함되어 과거 R2 감사 ZIP과 다르다는 점은 정상 이력 차이로 유지. 실제 PC 해시/문서 적용/Git/환경 미확인.

## 차단 및 후속 단계

§16.7로 C01~03 및 구현 수용 시험 계약을 보완. 원문 §16.1~6은 D1 이력으로 보존하고 충돌 시 §16.7 우선. 기술 제안 D2는 신규 업무정책 승인이나 코드 변경이 아니다. 감사 권고는 명문화 후 사용자 범위 승인과 제한 구현이며 추가 전면 설계 감사가 필수라고 판정하지 않았다. 사용자가 승인하면 schema3 새 OwnedRoot에서 관리 조회·편집·영속 receipt·기존 등록 호환·단회 관측을 하나의 증분으로 구현, 자체 및 독립 검증한다. F03 종결은 독립 구현 감사에서 판단. G03 동일 owner 합성 계약과 실제 운영 승인 분리. F01/F05 기존 범위 VERIFIED, F02/F04 OPEN, G01~06 및 QA04 F08/F12, 반출 제한, GOV01 미승인 정책 유지. 재시작/재첨부/운영 DB/이관/외부 API/복원/Workflow 연결/자동 retry/실제 출고·GUI 제외. 삭제/수량 키 이동/운임 규칙 폐기 및 계약 기간/자동선택은 미확정 제외. 운영 적합성 미입증.

이번 패치는 설계/상태/인계/검토 문서 4개만 변경. 사용자 승인 전 구현하지 않는다. 원본 감사 ZIP은 별도 보관한다.

## 원본 SHA-256

- `DATA03_IMP03_D1_DESIGN_REVIEW_PACKAGE.zip`: `18fb31bc9cf9e77bbfeea8d7d2c2e224af1090495218fb86b9b75f7e4f685450`
- `DATA03_IMP02_QA01_R2_REVERIFY_PACKAGE.zip`: `1b51d48f1f052372c115f6d6ca316cdc4bf31ca03a7032ec8266eb91befd497e`
- `DATA03_IMP03_D1_INDEPENDENT_RESULT.zip`: `dd4ef2e406a3d718f6f6d6a24a359886f75f8b73545c7bec7f715716e0d3a332`
