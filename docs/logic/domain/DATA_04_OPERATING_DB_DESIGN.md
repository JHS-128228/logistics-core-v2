# DATA-04 D1 R2 — 신규 영속 DB 연결 설계 제안

기준 2026-12-04 / D5-B R3, D6 독립 PASS. 상태: PROPOSED_REVERIFY, R1 독립 설계 FAIL 후 §8 보완안 재검토 대기. 사용자 후속 개발 진행 및 PC 소스 반영 보고 확인(로컬 해시/Git 미확인). 실제 DB 생성·접근·변경, API, 운영 활성화 승인 아님. R11/R12 및 기존 승인 정책 불변.

## 1. 목적과 범위
- DATA-04는 신규 공통 엔진의 영속 수명주기(초기화, 재개방, 중단 대사, 백업 및 비활성 복원 검증)를 먼저 격리 환경에서 검증하고, 운영 경로 활성화는 별도 승인한다. 기존 쿠팡 코드/DB/설정/백업 및 기존 ProductsDB.db 수정·이관·복사 금지. 실제 채널 키/상태·외부 링크 DDL, API, GUI, 출고 및 이월은 이번 구현 후보에서 제외한다.
- 신규 기준 경로: `CompanyData/database/ProductMaster.db`(DATA-03 R7 이후) 및 `CompanyData/database/LogisticsOperations.db`(기존 확정). `PathLayout.products_db`는 기존 ProductsDB.db 경로 그대로 보존. 과거 DATA_DEVELOPMENT_ROADMAP.md의 LogisticsOperations만 생성 및 DB_LAYOUT의 기존 ProductsDB 참조는 당시 기록; 신규 master는 별도 생성 승인 필요. 이 제안이 기존 파일 변경 또는 승인 정책 변경을 의미하지 않는다.
- 최종 운영 schema 확정 아님. master schema3, order mock receipt v2의 현행 내부 업무 모델을 유지한 신규 합성 영속 후보만 설계한다. 운영에 합성 kind/모의 송장 및 가짜 계정이 섞이지 않도록 구분한다. R2/R3 폐기 DB 자동 이관 없음.

## 2. 소스 기반 책임 분리 및 구현 후보
| 책임 | 실제 기준 소스·호출부 | 재사용/확장 및 근거 |
|---|---|---|
| 경로 | `paths.PathLayout.connect_live`, `_live_leaves`, `_require`, `products_db`, `operations_db`; `test_core_live_paths`, `test_core_paths` | 신규 master 경로 속성 제안, 기존 paths 및 메타데이터 확인 재사용. 현재 LIVE leaves에 database_dir 없음. 전체 공유 DB 폴더 승인으로 변경하지 않는다. |
| 파일 경계 | `_db_boundary.OwnedRoot.validate/cleanup`, `_db_windows_boundary.WindowsBoundary`; CORE Windows ACL/DB 시험 | 기존 private root/파일 ID/ACL/reparse/부모 확인 재사용. 기존 owner에 임의 경로 전달 금지. 별도 영속 owner 수명주기 경계만 신규 필요: 공유 디렉터리 전체 소유·삭제 가정이 성립하지 않음. |
| 거래 | `database.DisposableDatabase._run` -> `_connect`, `_Sql.execute`, `_accept_reconciliation`; CORE commit/retry/DB/concurrency 시험 | 공통 거래 실행을 단일 책임으로 추출 또는 제한 확장. 합성 owner의 엄격한 검사 유지; 검증된 영속 owner만 연결 가능하도록 명시적 내부 계약. 별도 BEGIN/COMMIT/rollback/retry 엔진 금지. |
| 잠금 | `account_gate.AccountGate.hold` -> `_lock/_unlock`; `WorkflowRuntime._open` lease 및 account gate; CORE runtime/concurrency 시험 | OS 잠금 primitive 및 lease/account 구분 재사용; 같은 DB의 안정된 lock identity를 영속 descriptor에 결합. 프로세스별 새 lock 금지. |
| 상품 | `SyntheticProductMaster.initialize/_write/reconcile_request`, `ProductMasterRepository.read_codes/read_management`, `_identity`, `_receipt`, `_check_integrity`; product 72건 | schema3 생성/검증 및 관리 명령/조회 재사용. 새 owner에 대한 명시적 생성/재개방·읽기 권한 계약만 확장. 현재 kind/generation=1 및 exact owner type 검사 단순 제거 금지. |
| 업무 | `WorkflowRuntime.create/_open/execute`, `_ManagedStore._command`, `WorkflowStore._command`, `order_workflow.verify_query_evidence`, `workflow_recovery._validate_history`; order 47 및 CORE runtime/recovery/rollover | 기존 receipt/dispatch/registry/audit/계정 범위 및 R3 검증 그대로 연결. 현재 order v2는 public open/backup/rollover 차단. 별도 버전 영속 descriptor 및 검증된 attach entry로 제한 확장(버전 숫자 미정), mock 제한 시험 보존. |
| 복구 | `backup._snapshot/_copy/_create_snapshot`, `BackupSnapshot.verify/restore`, `workflow_recovery._validate_history`; CORE backup 시험 | SQLite backup, digest/manifest, semantic validator 재사용. 현재 master는 generic snapshot table set과 다르고 order snapshot은 allow_unresolved_workflow=False에서 거부됨. DB 종류별 검증 계약 확장(전체 복구 엔진 복제 금지), capture와 activation 구분. |
| 알고리즘 | `order_resolution.plan_cohort` -> `ProductMasterRepository.read_codes` -> `product_packing.plan_delivery`; `order_workflow.apply_query/freeze_orders/close_orders` | 변경하지 않는 것이 기본. 실제 영속 호출부에서 기존 계산·결과·이력 연결 확인. 수정 불가피하면 근거·diff 및 회귀 검토 후 범위 승인. 기존 쿠팡 import 없음. |

## 3. 수명주기 제안 및 실패 계약
1. CREATE와 OPEN을 명시적으로 분리. 격리 생성은 프로그램이 소유한 승인된 테스트 공간에서 O_EXCL로 새 파일만 생성. 운영 후보는 고정 파일명과 명시적 승인 descriptor 외 경로 미허용, 기존 파일/다른 종류/부분 초기화/잘못된 identity 발견 시 중단; 자동 덮어쓰기/빈 파일 자동 재초기화/경로 탐색 금지. 실제 운영 파일 생성은 이 단계 제외.
2. master와 operations는 개별 초기화 거래. 둘의 생성/등록이 하나의 원자적 거래라고 주장하지 않는다. 한쪽 실패 시 업무 시작 불가, 이미 생성된 파일 보존 및 상태 기록. 준비 완료는 두 DB의 kind/schema/identity/generation 및 구성 연결 검증 후에만 표시. 비밀정보를 descriptor에 넣지 않는다.
3. 격리 재개방은 이전 owner가 종료한 뒤 별도 프로세스에서 신뢰된 로컬 descriptor를 명시적으로 제공. master identity/generation, schema, 전체 예약/이력 및 revision 검증, operations identity/generation, runtime configuration(계정, master identity/generation, 계약, 한도), scope/dispatch/ledger 및 원본·로그 참조 검증. 잘못된 owner, 다른 master/계정, 복제/대체 파일, 이력 불일치, 실패한 close/lock 상태는 보류. lock 해제는 성공 증거가 아니다. 현재 `OrderConfig`의 repository/contract/limits 객체 자체를 직렬화하거나 외부 입력으로 역직렬화하지 않는다. 현재 master revision이 과거 주문 revision과 다르더라도 과거 snapshot을 현행 값으로 바꾸지 않는다.
4. 동일 DB에 대해 하나의 활성 writer coordinator lease와 기존 계정별 잠금. 관리 쓰기도 동일 master의 단일 활성 발급원 아래서 수행. 두 DB의 임계구역을 함께 잡아야 하는 변경은 별도 lock order/경합 시험 전 금지. SQLite 기존 delete journal, ro/rw URI, FK/query_only 및 명시 연결 close 유지. sidecar는 거래 중 예상 가능한 종류와 소유권/수명주기를 검증한다. 미확인 sidecar 삭제/자동 복구, WAL 전환, 공유 폴더 전체 삭제 금지. 고정 경로 검증은 TOCTOU 방어 자체가 아니며 Windows ACL/파일 ID/핸들/실제 연결 전후 확인과 경합 시험 필요.
5. 종료는 정리/삭제와 분리. 정상 종료 후 파일과 receipt/lock anchors 보존. 중단시 영속 dispatch/operation registry/감사·실제 행의 일치 여부를 검증. 기존 APPLIED 영수증은 재적용 없이 역사 반환. RESERVED/UNKNOWN은 자동 재실행·미적용 추정 금지. 프로세스 소멸 후 기존 메모리 ticket 재생성 금지; 영속 증거만으로 안전한 대사를 새로 설계·검증할 수 없는 경우 보류 및 진단. 정상 OPEN Session은 이어서 조회·모의 업무 가능 후보; 실제 이월/외부 재개는 제외. 새 프로세스에서의 관리 UNKNOWN은 동일-owner 기존 시험만으로 해결됐다고 간주하지 않는다.

## 4. 백업 및 복원 제안
- 각각 DB의 SQLite 온라인 backup 경로, 원본 논리 identity/generation/schema/revision 또는 operation watermark, 전체 canonical content digest, 물리 해시/byte 수, 참조 manifest 및 기록된 범위를 포함. 이전 backup._copy/_snapshot/verify 경로 확장. 상품/운영 DB 별도 검증을 통과해도 동일 시점 분산 원자성은 증명되지 않는다. 쌍 백업이 필요하면 quiescent 범위 및 상호 참조 증거를 명시하고 일치 확인. API 원본/로그 artifact 참조의 실재 및 scope 결합을 검사하되 외부 반출 금지.
- 정상 복구용 백업은 각 DB의 미해결 명령/불일치가 없는 상태에서만 후보로 인증. 중단/손상 조사용 사본은 별도 격리 증거로 취급하며 정상 복원 인증과 혼동 금지. 원본 덮어쓰기, 임의 복원 활성화, 기존 backup 파일 삭제 금지.
- 비활성 복원 후보에 새로운 identity/generation을 부여하는 기존 CORE 의미를 검토하되 현재 master/operations validator가 generation=1, runtime scope receipt 및 경로 identity에 결합되는 문제를 해소해야 한다. 단순 `UPDATE db_identity`로 영속 재개방을 허용하지 않는다. 이후 발급 ID, 영구 code 예약, 활성/매핑·revision 및 외부 효과를 포함한 권위 상태 대조 필요. 최신 권위 증거가 없거나 불일치하면 후보만 보관, 활성화 금지. 실제 복원 전환 및 이력 병합은 이번 범위 제외. ID 최대값 단독 기준 불허.

## 5. 성능 및 데이터 제한 계획
D6-R01: 필드별 UTF-8 byte/배치 전체/참조/증거 크기의 명시적 합성 상한 제안 및 경계 시험. 실제 API 계약 확인 전 운영 상한 확정 금지. 입력 거부는 명령 예약/관측·checkpoint 변경 전에 가능하도록 설계. 과대 입력·UTF-8 오류·다수 중복·전체 크기 제한 및 기존 정상값 회귀. 외부 실제 한도는 G01/V01~06 확인 후 별도 확정.
D6-R02/R3-P01: R3 변경 전 baseline을 먼저 측정. order 배치 한도 256을 유지하면서 복수 정상 QueryBatch로 누적 1k/5k 배송(동일 계정과 복수 계정 별도), 반복 조회·마감·재개방·backup/verify 시나리오; 실제 일일/누적 규모는 비민감 집계로 필요 시 사용자 확인. 상품은 합성 등록/변경/NOOP/과거 조회 누적으로 측정. wall time, p50/p95, DB/ledger bytes, peak memory, lock/hold 시간, 명령 수 및 실패 원인 기록. 현재 256 배송/box 한도는 합성 한도이며 실제 운영 한도 아님. 병목 확인 전 전체 이력 검증을 생략하거나 checksum만 신뢰하는 최적화 금지. 측정 및 업무 지연 허용 기준 합의 전 운영 적합성 판정 금지. 성능 개선이 R3 무결성 계약을 변경하면 독립 검증 필요.

## 6. 구현 전 수용 시험 계획 (미실행)
| ID | 입력/실행 | 기대 결과 |
|---|---|---|
| A01 | 새 경로/동일 경로 재생성, 기존 이름 충돌, 한 DB 초기화 실패 | 새 파일만 생성, 기존 바이트 보존, 부분 초기화 업무 차단 |
| A02 | 상대/임의 경로, 링크·reparse, hardlink, 파일 교체, 권한·sidecar, 다른 kind/schema | 접근 차단; 잘못된 파일 쓰기·삭제 없음 |
| A03 | 두 프로세스 동일 DB open/계정 실행 및 다른 계정 경합 | 동일 lease/계정 잠금 충돌, 경합 후 기존 이력 보존; 무제한 재시도 없음 |
| A04 | 합성 상품 등록·편집→Q→부분마감→정상 종료→새 프로세스 open→Q→최종 모의 마감 | ID/예약/receipt/Run/coverage/checkpoint/배송·포장 계획 그대로; 기존 실제 알고리즘 호출, 중복 없음 |
| A05 | 잘못된 master/계약/계정/한도 및 다른 descriptor, 과거 revision 정상 존재 | 잘못된 연결 차단; 정상 과거 기록 불변, 재계산으로 대체 금지 |
| A06 | 예약 직후, COMMIT 직전/후, ACK 유실, 강제 종료/락 해제 | 적극적 증거 없는 자동 replay/확정 없음; APPLIED 재조회 불변; 미확정 보존 |
| A07 | R3 변조 사례 및 계정 간 변경, receipt/계획/coverage 불일치 | 기존 검증기 동작, 거부·롤백·보류 계약 유지 |
| A08 | master/operations 개별 백업, source 후속 변경, manifest/참조 변조, unresolved source | 정확한 snapshot 및 불변 원본; 변조/미확정은 정상 인증 금지 |
| A09 | 비활성 후보/오래된 backup, 이후 ID·code 발급 또는 관리 수정, 권위 근거 누락 | 활성화 금지, 기존 원본/예약 보존; 자동 이관 없음 |
| A10 | 합성 byte/batch 상한 전후, 1k/5k 누적 성능, 정상 회귀 | 경계 동작·실측 기록; 무결성 축소 금지; 실제 한도/성능 통과 추정 금지 |
| A11 | 기존 47 order +72 product +521 CORE 및 D6 독립 시험 23건 개발 재실행 | 기존 시험 삭제/완화 없이 결과 기록; 새 mode와 이전 제한 mode 구분. Windows 소스 결합 증거 및 독립 구현 감사 별도 |

## 7. 단계/게이트
D1 중요 설계 독립 검토(현재) → 지적 수용 및 구현 범위 확인 → D2 합성 영속 초기화/재개방/잠금/중단 대사/backup·inactive candidate 연결을 한 업무 단위로 구현하고 자체·Windows·독립 검증 → D3 운영 전환 관련 경로/권한/스키마/성능/복구 권위 증거 확인 및 사용자 별도 승인. 구현 계획은 D1 검토 결과에 따라 조정. 운영 DB 활성화보다 실제 외부 계약 확인이 먼저 필요한 부분은 보류. 실제 운영 DB 생성만 승인돼도 API 쓰기/관리/출고/복원 활성화 승인 아님.
- G02/V07-B 경로·권한·OS/sidecar·연결 종료·스키마·재개방, G04 복구 권위 및 활성 발급원: OPEN. G03 기존 동일-owner 합성 관리만 VERIFIED, 영속 재시작 및 운영 쓰기 별도. G01/V01~06 외부 식별자/자료형/상태/수량/조회·송장 의미 미확정. F02/G05 실제 동결 권위·취소/외부 효과 및 F04/G06 물질화·계약·실제 한도 OPEN. D6-R01/R02, R3-P01, QA04/F08/F12/GOV-01/기존 반출 제한 유지. D6-F01 및 기존 F01/F03/F05/F06/F07 VERIFIED 범위 유지. D1 문서로 게이트 해제 없음.
- 소스 기준: R3 audit ZIP SHA-256 8301c96a70ec3ddd5b91c6aab4588ef4b51fbffb2b983aa7e1530cdf2105779d; 내부 manifest 106/106 확인. 독립 결과 ZIP `DATA03_D6_QA01_R3_INDEPENDENT_AUDIT_EVIDENCE.zip` SHA-256 97419508f2bbb2d38463c5ae0876e40b8e9d48c461ecd7e4dd7543b909c3aec0; 그 내부 `INDEPENDENT_REPORT.md` SHA-256 53aa3625314d3f5ef9bc62cc3c2dff337208bafcb4c371e7c58da35aa8a1ef72. 최신 PC 소스 전체/Git/실제 CompanyData 상태 미확인. 기존 문서에 없던 영속 owner 경계, descriptor, 수용 시험 및 성능 절차는 설계 제안이며 승인된 업무/공통 정책을 바꾸지 않는다. 이번에는 문서만 변경; 코드/DDL/DB/API/시험 실행 없음.

## 8. D1 R2 — 독립 설계 지적 수용 및 구체화 (2026-12-04)

상태: PROPOSED_REVERIFY. 본 절은 §3~7의 미확정 선택을 구체화하며 충돌 시 본 절의 계약을 우선한다. R1 FAIL 기록 및 D6 VERIFIED 범위 보존. 제품 변경/실행 없음. 사용자 승인된 R11/R12, 공통 개발 정책 및 운영 게이트 변경 없음. D2 통합 구현은 이 설계의 독립 재검토와 사용자 진행 결정 이후에만 시작한다.

### 8.1 범위와 책임 (F01~F06 공통)

D2는 새 임시 영속 **합성** DB 쌍만 지원한다. 두 파일은 실제 예정 basename을 사용할 수 있으나 kind/mode는 synthetic persistent로 명시적으로 구분하고 기존 폐기 mode 및 운영 mode와 상호 개방 불가. 기존 master schema3/Order R3 업무 테이블·알고리즘 계약을 재사용하고 수명주기 metadata 확장 시 별도 버전 명시. 기존 폐기 schema 및 공개 entrypoint의 제약 유지. D2의 초기화는 빈 권위에서만 허용; 이관, 실제 운영 경로 연결, 외부 송장/출고, 이월, 장애 자동 재전송, 복원 활성화 제외.

재사용 책임: `database._run`의 BEGIN/COMMIT/rollback/close/UNKNOWN 및 bounded retry 유지, `_db_boundary`와 `_db_windows_boundary`의 기존 파일 ID/ACL 검사 확장, `account_gate`의 native lock primitive 재사용. `SyntheticProductMaster._write`, `_receipt`, 등록/관리 평가 및 `ProductMasterRepository.read_codes`의 조회 본체 유지. `_ManagedStore._command`/`WorkflowStore._command`/R3 기대 증거·ledger·artifact validator 재사용. `backup._copy`의 SQLite backup 및 검증·manifest 공통 흐름 유지. 별도의 업무 거래 엔진, 발급 엔진, 주문 엔진, 서비스 DB를 만들지 않는다. 신규 책임은 영속 owner/고정 lease와 상태 publication, master 전체 검증, type-aware backup policy, 비활성 후보 경계에 한정한다. `OrderConfig`는 권위 read capability를 받을 수 있도록 명시적 계약 확장하되 exact synthetic 타입을 무조건 풀지 않는다. 기존 `read_codes`/`plan_cohort` 호출부를 유지하는 공통 read service로 연결한다. 신규 함수명/DDL은 D2 계획에 기록하고 재검토된 의미 계약을 지킨다.

### 8.2 F05 / F06 — 초기화 및 descriptor

- 단일 고정 pair root에 명시 CREATE/OPEN. D2에서는 승인된 private scratch root만 지원(운영 CompanyData 및 외부 경로 금지). 고정 bootstrap lock을 exclusive create, 동일 anchor를 획득하고 기존 root/파일/descriptor/임시 publication 발견 시 CREATE 거부. CREATE는 root/lock 예약 → INITIALIZING metadata durable publication → master 파일 exclusive 생성/초기화 → operations 파일 exclusive 생성/초기화 → DB·artifact/계정 lock 등록과 전체 검증 → descriptor와 두 DB binding 기록 → CLEAN fence 확인 → READY 공개 순서. 각 단계 failure injection 시험. 기존 파일 삭제·덮어쓰기·재초기화 없음. 하나만 생성됐어도 보존하고 PARTIAL_INIT 진단; READY 없으면 업무 시작 금지. 새 scratch root를 따로 만드는 것은 별도 CREATE이며 기존 scope 복구로 표시하지 않는다.
- Canonical UTF-8 JSON, fixed field set, sorted keys, version, no duplicate keys/NaN/pickle, bounded parser. descriptor 의미 필드: descriptor_version, pair_id, mode, master 및 ops 각각 logical_identity/generation/kind/schema_version, canonical relative filename 및 native file identity(Windows volume serial+file ID 또는 POSIX dev+ino), parent identity, bootstrap/owner/master/account lock anchors(native IDs 포함), artifact root identity, sorted account codes, master contract_id, PlanningLimits 세 수치, input_limit_version, lifecycle_version, creation intent id. 파일명/계정/contract/limits 등 변경은 새 명시 버전 승인; D2 hot reconfiguration 제외. 초기화 중 정한 immutable descriptor digest를 두 DB의 새 lifecycle metadata에 기록하고 READY에 동일 digest 연결; 자체 digest를 payload에 넣는 순환 금지. 현재 revision과 상태는 mutable fence 및 DB history에 두며 descriptor를 덮어써 수정하지 않는다. READY 외 INITIALIZING/부분 publication/손상/누락/중복/경로 alias 거부. 복사 descriptor만으로 다른 DB/lock에 접속 불가.
- Publication 공통 계약: 고정 root, 기존 lease 아래 exclusive staging, bounded canonical bytes, flush+fsync file, 동일 volume atomic rename/replace(최초 READY는 no-clobber), 부모 metadata flush 또는 해당 플랫폼의 검증된 write-through 수단 사용. Windows에서 요구한 native publication/flush를 보장하지 못하면 해당 환경의 D2 시험/운영 적합 판정 금지. publication ACK/flush 불확실이면 다음 업무 금지, 이전 durable DIRTY/INITIALIZING 유지 또는 상태 미확인 보류. staging은 허용된 정확한 이름/소유/단계만 진단; OPEN 중 임의 삭제/자동 승격 금지. 외부 신뢰 앵커나 전원 손실 내구성 보장 주장은 하지 않는다.

### 8.3 F01 — 영속 fence, 명령 의도, 종료와 재시작

별도 관리 DB 없이, 동일 안정 lease가 보호하는 각 DB의 bounded lifecycle record를 사용한다. DB 손상으로 새 기록이 불가능한 경우에도 선행 durable DIRTY를 유지할 수 있도록 DB 파일과 분리된 고정 metadata 파일에 위 publication 계약을 적용한다. 기존 ops dispatch/registry/audit, master receipt/revision은 업무 결과의 유일한 권위이며 fence는 승인·재실행 장부가 아니다. 파일 삭제/누락/손상/seq 역행/binding 불일치는 HOLD. D2에서는 owner 간 병렬 관리 쓰기 금지, ops 명령도 한 owner 내 직렬 실행; 기존 account gate 유지, 성능 비교에서 이 제한 명시.

| 상태 | 의미와 허용 범위 |
|---|---|
| INITIALIZING | 최초 부분 생성. 비권위 진단만 |
| CLEAN | 이전 owner가 모든 연결/검증/close 완료 후 durable clean 증거 기록. 다음 정상 owner 검증 후 업무 가능 |
| DIRTY | owner 또는 요청 수행 전 선행 표식; 해당 활성 lease와 epoch를 가진 실행자만 지정된 범위 진행. 새 owner가 발견하면 자동 업무 시작 불가 |
| HOLD | 미확정/무결성/파일·close 장애. 비권위 진단만; 새 key/다른 계정으로 공통 장애 우회 금지 |

- Record exact fields: lifecycle_version, pair/descriptor_digest, DB identity/generation/schema, monotonically increasing epoch/record_seq, state, owner_instance token(진단용 PID는 권위 아님), scope(DB 또는 account/work), reason enum, last_terminal reference/digest 또는 null, pending_intent 또는 null. CLEAN에는 pending 없음, 마지막 검증된 checkpoint/revision 및 ledger digest와 정상 close 증거 포함. DIRTY/HOLD에는 request_key/action/kind/intent canonical SHA-256 및 제한된 canonical intent, expected identity/generation/schema, prior revision/checkpoint/ledger+현재행 digest, account/work 또는 master scope, 기존 dispatch key(ops), 단계 및 known outcome 저장. 한번에 한 진행 명령만 허용; receipt가 이미 존재하면 기존 역사 경로를 검증하여 반환하고 신규 실행 예약하지 않음. 키 재사용과 다른 intent 충돌은 기존 계약 그대로. metadata는 비민감 합성 데이터만; 실제 운영 기록 형식·보존은 D3.
- ops owner: lease→CLEAN/full validation→durable DIRTY(owner epoch)→기존 execute 진입. request 선행 fence는 기존 dispatch reservation보다 먼저, master write fence는 `_write`의 DB 거래 이전에 durable하게 기록. 등록/관리/NOOP/REJECTED 모두 동일 적용. ops 예약과 master write의 본 거래는 기존 receipt와 함께 동일 거래에서 처리. 종료/close 실패나 integrity hold 발생 시 가능한 HOLD publication; 실패하더라도 DIRTY가 남는다. durable intent 실패 시 본 거래 진입 금지. artifact 생성/참조/로그 close 같은 기존 관리형 외부 artifact 행위도 선행 DIRTY 및 관련 scope 표시, close 및 검증 전 terminal 처리 금지. 단순 읽기는 clean/활성 owner 조건과 role을 검사하며 실패 시 권위 반환 금지. master는 관리 명령별 단일 lease/dirty→close/검증→CLEAN, read lease는 CLEAN 확인 후 read transaction 끝까지 유지. 실패한 읽기/검증에 대해 durable HOLD 기록 권한이 없는 ro 역할은 권위 조회를 거부하며 관리 owner 진단 대상으로 분류, rw 자동 승격 없음.
- 정상 ops 명령 성공 후 해당 명령 terminal reference 기록 및 pending 해제는 receipt/dispatch/full validator와 connection close 성공 확인 후에만. owner는 열린 동안 DIRTY 유지. 정상 종료는 새 요청 차단→진행 명령·artifact close 완료→existing validator 및 ledger/refs 확인→모든 connection 정상 종료→CLEAN publication→lease release. 정상 OPEN Session, 성공한 Q, 확정된 동결 Run 및 업무상 일시 중단은 무결성 HOLD와 구별한다. 정상 종료 계약은 backup strict와 다르며 정상적인 미완료 Run 자체는 실패로 보지 않는다. 실제 unresolved dispatch/unknown effect는 CLEAN 불가. 업무 중단에 해당하는 정상 상태는 §8.6 참조.
- 재시작: 기존 메모리 `_commit_ticket`, `_pending`, `_integrity_hold`를 재구성해서 정상으로 간주하지 않는다. 새 owner가 DIRTY/HOLD 또는 누락/불일치 record 발견 시 해당 DB 권위 쓰기 및 신규 업무 금지. 정확한 key+canonical intent+identity+generation+receipt+전체 history 및 당시에 저장된 결과가 일치할 때 APPLIED를 진단 역사로만 반환(재실행 없음); NOOP도 동일. NOT_APPLIED는 기존 동일 owner의 긍정적 rollback/비적용 terminal 증거와 prior state가 일치할 때만 진단 가능. receipt/dispatch 부재, lease 소멸, process kill, 단순 rollback journal 처리만으로 NOT_APPLIED 추정 금지. D2는 dirty owner의 자동 재개/재전송/hold 해제를 지원하지 않으며, 최신 권위 증거와 명시적인 별도 검토 없이는 전체 DB 또는 master 영향 범위 보류 유지. 명령 결과를 확인했다는 사실과 writer 재허용을 분리한다. 타 account 정상 기록은 비권위 진단으로 열람 가능하지만 공통 DB dirty restart에서 새 쓰기 금지. 개별 미등록 코드와 같은 정상 업무 HOLD는 다른 배송/계정을 막지 않는다. 장애 범위 축소 및 자동 대사는 후속 독립 검증 대상(운영 활성화 전 결정). 정상 종료·재시작에 직원의 추가 확인 버튼은 요구하지 않는다.
- 새 프로세스 시험: dirty publication 전/후, intent 직전/직후, reservation 뒤, actual COMMIT 전/후, ACK 전/후, terminal/clean publication 전/후, close failure 및 integrity hold 강제 종료. master 등록/관리/NOOP, ops query/freeze/close, 원본/로그 연동 포함. positive APPLIED 역사 불변, UNKNOWN 보존, 다른 key/계정으로 공통 장애 우회 불가, 정상 CLEAN open 가능. 동일 owner ticket 시험을 대체 증거로 인정하지 않음.

### 8.4 F02 — lease 및 SQLite crash/파일 경계

- OPEN 순서: (1) 승인된 root/bootstrap anchor native ID와 ACL 검사 후 fixed owner lease 획득, lock FD identity 재검사 (2) canonical descriptor/READY/fence, parent 및 DB native ID, ownership, ACL·reparse/hardlink·alias 확인 (3) sidecar 분류 (4) clean 전제에서 기존 `_run`의 명시적 URI `mode=ro/rw`, DELETE journal, FK, query_only, bounded busy, 연결 close 경로 이용 (5) schema/identity/binding/history/ref/full state 검증, lease/fence/file identity 재확인 (6) 역할별 authority 부여. 실패는 단계별 진단과 HOLD; 경로 탐색/다른 파일 fallback/SQLite 자동 create 금지.
- lock 파일은 DB와 동일한 보호 root에서 고정 native identity와 descriptor binding을 유지하며 close 후 삭제/재생성하지 않음. 서로 다른 descriptor, symlink/hardlink/case/8.3 alias를 이용한 동일 DB의 다른 anchor는 거부. anchor 자체가 바뀌면 새 lease 부여 금지. D2 local private filesystem만 지원; Windows NTFS 로컬/실제 ACL 확인, POSIX 로컬 private scratch 검증. 부모/상위 경로 및 DB/lock/metadata에 대한 비인가 rename/delete/create/write(Windows DELETE, DELETE_CHILD 포함) 권한 차단, native handle/file ID 확인 및 SQLite path 연결 전후 동일성 검사. 프로세스 안에서 임의 코드 실행 가능한 관리자/동일 신뢰 principal의 악의적 변조는 방어 범위 밖이며 테스트에서 탐지한 특정 변조 이상 보장하지 않는다. ACL을 통해 검증~connect 구간에 파일 교체를 막을 수 없는 환경은 미지원. 공유/network FS/동기화 경로/운영 디렉터리 전체 소유 가정 금지. `_db_boundary.OwnedRoot`의 strict disposable mode는 그대로 유지.
- D2의 단순 안전 선택: 예상된 `<db>-journal`이 **개방 전 남아 있으면 정상 crash 가능 상태도 명시적 RECOVERY_REQUIRED/HOLD**. hot 여부를 파일 이름/헤더만으로 확정하지 않는다. 원본 journal/DB 바이트 유지, SQLite rw open으로 자동 rollback 수행 금지, ro의 rw 승격 금지. WAL/SHM/다른 journal/예상 외 링크·sidecar는 별도 INVALID_BOUNDARY. 진단도 실제 read-only SQLite가 hot journal에서 실패하거나 원본에 쓰기를 요구하면 중단하고 원본 바이트/metadata 진단만 허용. 정상 명령 중 동일 lease와 신뢰된 SQLite DELETE journal이 생성·삭제하는 일시 sidecar만 정확한 파일명/ownership/parent/단계 아래 허용; 커넥션 close 후 잔존하면 CLEAN 금지. D2에서 실제 process kill로 남긴 journal을 재현해 **보류**가 수용 기대값. 이후 관리 역할의 승인된 SQLite recovery와 파일 provenance 검증 계약은 별도 D3 선행 조건; 임의 삭제 없음. 정전 자동 복구 미구현을 정상 운영 장애 복구 완료로 표시하지 않는다.
- 쓰기 연결은 `PRAGMA synchronous=FULL` 및 결과 확인, DELETE, FK ON; ro query_only ON 확인. SQLite 기본 VFS 및 로컬 FS의 flush 계약 확인, 60초 기존 명령 budget을 넘겨 무한 재시도하지 않음(동일 monotonic deadline 공유, lock 획득은 nonblocking 또는 남은 시간 이내 제한). OS/SQLite 호출 중단 불가능 구간의 강제 deadline 보장 주장은 하지 않는다. 실제 process kill 검증과 전원 손실 시험은 별개; power-loss/FS crash 내구성 미검증이면 그 범위 운영 적합 판정 금지. D2 Linux/Windows 별도 프로세스 경쟁·anchor swap·file swap·ACL·진짜 journal·가짜 sidecar·ro refusal·close failure·bounded busy 시험; 원본 쓰기/삭제 0. 실제 CompanyData 사용 금지.

### 8.5 F03 — master 권위와 역할

| 역할 | 허용 | 금지 |
|---|---|---|
| 관리 owner | 명시 CREATE/OPEN, 등록·관리·검증, 승인된 capture | 다른 master 발급, 복원 활성화, 임의 SQL |
| 물류 read capability | 고정 master의 read_codes 및 계약된 snapshot | 관리·생성·발급·복원·쓰기·owner 접근 및 임의 SQL |
| 비권위 진단/후보 | 허용된 검증 보고 및 과거 증거 열람 | 신규 계획의 권위 근거, 발급·업무 명령 |

- Python API에서 관리 owner와 물류 facade 분리; `OrderConfig`는 좁은 read capability 및 검증된 identity만 보유. 기존 owner type 검사와 packing 알고리즘 재사용; 기존 private `_owner` 참조 결합은 D2 해당 호출부에서 계약으로 제한, 관리 capability 노출 금지. 이는 신뢰된 코드의 기능 경계이지 Python introspection 공격의 sandbox가 아님. D2 ro SQLite URI 및 query_only 실제 검증; 실제 운영 프로세스 OS 권한 분리/관리용 write 권한·물류용 read 및 lock 협력 권한 검증은 D3 게이트. master read role이 lifecycle 쓰기 권한 없이 동일 master lease를 획득할 수 있도록 lock과 데이터 ACL을 구분(파일 교체 권한은 부여하지 않음).
- 새 영속 master 전체 권위 validator를 기존 `_schema_statements`, `_identity`, `_no_unsealed`, `_check_integrity`, `_receipt`, `_validate_revision_rows`, `_validate_current_rows`의 책임 확장으로 구현. 같은 transaction에서 exact schema fingerprint(테이블, 컬럼, FK, CHECK, index, trigger, view/SQL 및 승인된 metadata; 신규 임의 객체 금지), identity/kind/schema/generation/descriptor, integrity_check/foreign_key_check, 모든 봉인·정규 판매 구성, 영구 BINARY code reservation과 발급 상태 확인. 빈 초기 권위부터 revision을 정렬해 기존 canonical changes의 before/after 및 key·row version/immutable rules를 검증하고 각 변경의 최초/최종 projection을 구성, CHANGED receipt↔revision 정확히 1:1, NOOP/REJECTED는 revision 미발급 및 당시 projection 일치. 기존 `_receipt`의 검증을 모두 적용하며 마지막 revision과 현재행 전체 key set/value가 동일해야 함(현재행만 존재, history만 존재, receipt·revision 양쪽 누락으로 남은 현재행 및 예약 불일치 검출). 모든 도메인 테이블 및 components/bands/코드·할당 sequence 포함. 삭제 없는 신규 synthetic authority의 sqlite_sequence는 확인된 생성·발급 증거와 일치, 미기록 증가/감소/다른 table sequence 거부; 자동 발급 gap의 허용 여부는 기존 등록 경로 시험으로 입증된 경우만 계약화, max ID 단독 검증 불가. 별도 관리 알고리즘 복제 없이 기존 canonical 변경 검증 활용. 모든 현재행과 모든 이력을 통째로 일관되게 위조한 경우의 외부 인증은 범위 밖; descriptor/ACL은 외부 서명이 아님.
- 최초 OPEN, 관리 COMMIT 전, read_codes 권위 snapshot 반환 전, backup/candidate 검증 시 동일 전체 validator 적용. read lease 하에서 CLEAN fence와 binding을 확인하고 단일 ro transaction에서 권위 validator + 기존 code/packing 조회, identity/generation/schema/revision/contract 결과 반환; close 성공 이후에만 snapshot 권위 부여. fence가 dirty/HOLD 또는 DB 권위 불일치면 신규 조회/동결/마감 계산 차단(과거 완료 기록은 진단만). 과거 정상 snapshot을 최신 revision으로 덮어쓰지 않음. 실제 호출 시험: 관리 entry 거부, 다른 authority/DDL/trigger, orphan receipt/revision, 양쪽 이력 삭제 및 남은 row, code/sequence 변경, writer crash 후 다른 process read 거부, 정상 관리 후 새로운 snapshot/과거 history 유지. D2 전역 검증 비용을 측정하고, 근거 없이 검사를 생략하지 않는다.

### 8.6 F06 — 두 DB와 업무 재개

- 고정 descriptor의 master identity/gen/schema/contract 및 limits를 ops의 runtime scope/plan/coverage/freeze evidence에 결합. 당시 참조 revision은 master의 실제 검증된 history에 존재해야 하고 현재 revision 이하(0은 검증된 빈 초기 권위만). 당시 lookup/packing/contract evidence는 해당 revision의 projection과 대조 가능한 범위에서 검증, 완료 history/hash를 현재값으로 재생성·수정 금지. master identity/gen/schema/contract 다름, revision 후퇴, 과거 참조 부재는 권위 업무 차단. 현재 master authority 검증이 실패하면 ops 신규 권위 계산 금지. ops가 잡은 read snapshot을 ops commit과 분산 원자적으로 결합한다고 주장하지 않음. F02/G05 실제 freeze 최신성은 OPEN.
- 잠금 순서: ops coordinator lease→account gate→기존 ops transaction→필요한 master read lease/transaction, master 관리 경로에서 ops lock을 잡지 않는다. pair capture는 owner 정상 종료 후 고정 ops lease→master lease 순으로 양쪽 quiescent 상태를 유지(계정 worker 없음); 역순 금지. master 읽기 실패/timeout이면 ops 기존 rollback/dispatch 증거 처리 경로; 새로운 재시도 엔진 금지. 한 owner 내 명령 직렬화는 D2 검증 범위 선택이며 운영 동시성 적합 판정 아님.
- CLEAN restart는 existing Session/Execution/Run/scope revision/attempt/history를 재사용. 이미 SUCCEEDED/ROLLED_OVER 작업은 역사 반환, 신규 work/Run 생성으로 재수행 금지. 정상 OPEN Session은 같은 day에서 기존 query 계속; 확정된 FROZEN/IN_PROGRESS Run의 정상 무효과 중단은 해당 work/run/scope를 재사용하여 허용된 기존 revise/close 경로만 진행, 이미 발급된 모의 박스의 재발급/대표 번호 변경 금지. 기존 work가 RUNNING/PARTIAL/FAILED인지 여부만으로 정상/장애 구분하지 않고 durable clean + terminal dispatch/attempt/refs 및 R3 domain validator의 증거로 판단. 미완료 execution의 기존 attempt state와 기존 재개 entrypoint 계약을 그대로 적용하며 없는 전이는 D2에서 억지로 재개하거나 새 Run을 만들지 않고 명시적 보류. 기존 `pause`는 work/attempt를 PARTIAL 또는 FAILED로 종료하고 `resume`은 동일 work에 새 execution attempt를 추가한다. 정상 종료 전 진행 중 작업은 안전한 무효과 중단일 때만 기존 pause를 수행하거나 이미 durable하게 확정된 동결 상태/활성 attempt를 같은 execution으로 보존한다. 새 owner에서 PARTIAL/FAILED는 기존 resume 계약을 사용하며 FAILED가 외부 효과 미확정인 경우 fence가 먼저 차단한다. RUNNING을 무조건 resume 호출하지 않는다. `_validate_workflow_recovery`의 unfinished-work 허용 여부와 `_validate_dispatches`/`validate_artifact_refs`의 unresolved 허용을 분리하여 CLEAN_REOPEN은 정상 미완료 work 허용, 미확정 dispatch/raw/log 불허(기존 RESERVED+정확한 APPLIED registry는 확정), STRICT_BACKUP은 모두 strict, DIAGNOSTIC은 비권위로만 허용한다. 기존 validator의 도메인/전체 이력 의미 검사는 모든 모드에서 유지한다. 지원되는 정상 부분마감→정상 종료→재개→추가 query→final mock close E2E는 필수; 중단된 frozen Run은 동일 Run의 기존 계약에 맞는 정상 재개 사례를 추가 필수 시험. unresolved/UNKNOWN/외부 효과는 위 F01 보류. 실제 날짜 이월/외부 송장/실제 출고는 제외. 개별 배송 HOLD는 정상 domain decision; 공통 schema/identity/fence/ledger 장애와 구별.

### 8.7 F04 — 백업 인증/후보 정책

- `_snapshot`의 schema support와 unresolved policy를 독립 파라미터/명시 enum으로 분리. 기존 legacy 호출/default 동작 보존; persistent ORDER는 schema_support=ORDER_R3_PERSISTENT 및 STRICT_BACKUP(unresolved=false)에서 full R3 validator+schema/dispatch/artifact 검증. 정상 OPEN Session 자체는 기존 strict 업무 validator가 허용할 경우만 인증; 미완료 work/attempt/run 또는 unresolved raw/log/dispatch는 인증 금지. master는 §8.5 전체 validator, CLEAN 및 미확정 intent/receipt 없음. 정책 조합 불명확하면 거부. `_copy`/`_observe`/verify/candidate는 DB 종류별 같은 canonical snapshot validator를 호출; 진단용 allow_unresolved가 정상 인증으로 전파되지 않는다.
- D2 정상 backup pair는 양 owner clean shutdown 후 고정 ops→master lease 아래 모든 writer 정지, 두 DB 및 artifact를 읽기 안정 상태로 유지. 개별 백업도 동일 strict 검사; pair 인증은 두 DB의 descriptor/identity/gen 및 master 참조 검증 후에만. SQLite backup API와 기존 `_copy`의 단계 검증 재사용, original readonly/no modification, 각 DB의 전체 canonical content digest(업무·이력·예약·sequence·metadata·schema, deterministic key order 및 type), 물리 SHA-256/size와 source identity/gen/schema/revision/watermark, descriptor digest, capture id, parent evidence. artifact는 DB 참조 metadata만으로 인증 금지: 정확한 상대 경로, type/scope/account/execution, byte size/hash, DB ref와 1:1 검증, 실제 referenced bytes 복사; 비참조 파일 임의 수집 금지. artifact quiescent 및 capture 전후 digest/ref/state 동일 확인. DB/content hash는 논리 검증과 물리 보존을 각각 검사, 동일 시점 외부 API 보장 아님.
- 새 private backup destination의 staging에 파일 복사→파일 flush/close→동일 validator 및 물리 hash 재검증→canonical manifest publication→완료 marker(manifest digest) 마지막 공개. marker 없거나 manifest/파일/refs/세대/pair 혼합 불일치면 INCOMPLETE/INVALID; 정상 인증 금지. 중단 사본은 별도 diagnostic label, 기존 source/backup 삭제·덮어쓰기 없음. manifest 자체 외부 서명은 아님. 실제 운영 backup 반출 금지.
- 비활성 후보는 backup bytes를 그대로 복제하고 candidate_id 및 별도 native file/descriptor identity를 external candidate manifest에 기록; DB 내부 historical source identity/generation/receipt/descriptor digest는 바꾸지 않는다. candidate descriptor는 mode=INACTIVE, source provenance/backup digest/candidate_id/file identity, 일반 CREATE/OPEN/read authority/발급/restore activation entry에 절대 전달 불가. 후보 검증 전용 ro path가 source binding 기준 semantic 검사 및 candidate 물리 검사 수행. 기존 `_create_snapshot`의 identity rewrite 경로는 이 persistent kind에 사용하지 않으며 legacy 경로 유지. source/candidate logical authority 전환 또는 새 generation 발급은 D3 별도 승인·G04 권위 비교 계약 전 제외. 후보 보관과 실제 활성화를 분리; 이후 발급/예약/관리/외부 효과 비교 및 최신 권위 증거 없으면 무조건 활성 금지. R3 historical receipt identity 일괄 갱신 금지. 예전 후보의 유효한 보관 검증과 최신 권위가 아님을 별도 표시.
- 정상 master/ORDER, 각각 unresolved dispatch/master/raw/log, 부분 복사/marker 중단, 원본 후속 변경, refs 누락/변조, artifact bytes 바꿔치기, 세대 혼합, candidate 일반 API 거부/읽기 authority 거부/발급 거부, source 변경 후 오래된 후보 활성 금지 시험. 원본 bytes 및 논리 상태 보존 확인. 실제 restore activation/운영 장애 복구 구현 완료 주장 금지.

### 8.8 성능과 합성 입력 한도 (R01/R02/P01, 제안값)

D2 신규 persistent mode에서만: 기존 `deliveries<=256`, `boxes_per_delivery<=4096`, `boxes_per_cohort<=4096` 유지(기존 값과 실제 사용자 업무 변경 없음). QueryBatch expected/observations 각각 256 이하, 기존 exact tuple/dataclass 및 enum 검사. order/item/object/destination/code/response ref 각각 UTF-8 4096 bytes 이하, command/actor/work/target/ref 식별자 1024 bytes 이하(더 엄격한 기존 식별자 검증 우선), 고정 enum은 기존값. 수치 SQLite signed 64-bit 범위 및 기존 positive/nonnegative 계약. 문자열은 문자수 선검사 후 strict UTF-8 bytes 길이 검사, surrogate/잘못된 타입 거부; 값의 공백/대소문자/기호 보존. 개별 observation canonical JSON bytes <=32 KiB, 전체 command canonical payload(정규 config, batch, refs 포함) <=2 MiB, master 관리/등록 명령 payload도 <=2 MiB, 각 문자열 <=4096 bytes 및 bounded nested entries(관리 edits/code_changes 각각 <=256, composition <=256, freight bands <=256); mock boxes 기존 4096 및 전체 payload cap. 경계는 1 MiB R3 음성 사례도 새 mode에서 거부 가능하며 기존 R3 legacy 시험을 완화하지 않는다. 새 수치는 합성 검증을 위한 개발 제안, 실제 API/운영 계약 아님. 입력 타입/개수/문자수 선검사 → strict UTF-8/정규 serialization (기존 canonical semantics, 실제 escaped bytes 포함) → 전체 bytes 검사 → fence intent/dispatch 예약 및 업무 transaction; 실패 시 업무/coverage/checkpoint/registry 변경 0. 생성 결과/ledger의 전체 누적 byte와 memory는 별도 측정, 2 MiB 입력 cap이 이력/계산 결과 전체의 상한을 보장하지 않음. metadata/descriptor parser cap 2 MiB + 고정 필드/계정 최대 64(합성), immutable intent bytes 최대 2 MiB, envelope 4 MiB로 구분. 과대 generated state는 검증 생략 없이 명시적 자원/업무 보류; 실제 output materialization F04/G06 OPEN.

Baseline: 동일 HW/Python/SQLite/fixture/명령 순서, R3 disposable vs D2 persistent 비교. 1,000 및 5,000 unique 배송을 각각 <=256개 정상 batch(예 250씩 4/20 batch)로 누적, 동일 계정과 4계정 분산, 정상 query/부분·최종마감 및 반복 관측, master registration/edit/NOOP 누적. 각 cohort는 기존 box 제한 이내, 한 번에 모든 배송 freeze 금지. 사전 warmup 1회, 측정 3회 이상, 명령별 p50/p95(표본수와 계산법 명시), peak memory, DB/ledger bytes, lock hold/wait, timeouts/failure rate, 재개방/backup/verify 시간 기록; 기존 60초 budget 상호작용 기록. 1k/5k 또는 time budget 초과 시 실패/미완료 workload 명시, 한도 우회/검증 제거 금지. R02/P01 실측에 따라 개선 제안 별도 검토; 실제 SLA 미확정(비민감 집계/허용 지연 사용자와 합의 전 운영 적합 판정 금지). R01 실제 입력 계약/외부 검증 OPEN.

### 8.9 D2 수용 조건 및 남은 게이트

§6 A01~A11 및 감사 D1-T01~T13의 실제 증거를 D2에 요구. F01: master/ops 실제 별도 프로세스 강제 종료 및 동일 키/새 키/close/HOLD 시험, 정상이력 불변 및 신규 쓰기 차단. F02: 실제 journal+OS lock/ACL/alias/교체·ro 시험, 안전 보류 허용, 운영 자동 crash 복구 미완료. F03: 전체 권위 validator 양방향 누락/현재행/예약/sequence 및 역할 거부. F04: strict 정상 backup, unresolved 별도 거부, pair artifact bytes 및 비활성 후보. F05: 각 생성·publication 중단 및 기존 원본 보존. F06: 잘못된 authority/미래 revision, 정상 clean 동일 Session/Run 재개, R11 10→4+4+2와 R12 exact code, 개별 HOLD vs 공통 장애. 성능: T13 실측 및 byte boundary. 기존 R3 제품 640 및 감사 원본 23 개발 재실행, 새로운 합성 시험과 Linux/Windows 독립 구현 감사. 시험 기대값은 독립적으로 결정하고 기존 시험 삭제/완화 금지. D1 재검토에서 구현되지 않은 기능의 실행 PASS를 요구하지 않으며, D2/D3 책임 분리를 검토한다.

D2 종료는 위 합성 범위의 구현·검증이며 DIRTY 자동 복구/활성 복원/실제 운영 권한/성능·power-loss/외부 계약 충족이 아니다. D3에서 보수적 HOLD의 실제 업무 해소 절차·지원 범위, approved SQLite recovery, 최신 권위 및 generation 전환, 실제 ACL/환경/SLA와 미해결 운영 게이트를 검토·승인해야 한다. 정상 업무의 수동 승인/추가 직원 확인 요구 없음. D6-F01 VERIFIED 및 기존 R11/R12/게이트 모두 유지. D1-F01~06은 설계 보완 제안, 독립 재검토 전 공식 OPEN; F07은 문서 참조 명확화, 제품 변경 없음.

### 8.10 감사 수용 기록 및 기준 검증

| ID | 개발 판정 및 소스 근거 | R2 처리 |
|---|---|---|
| D1-F01 | 수용: `_local_init`, `_attach_owned`, master `_write`/`reconcile_request`의 메모리 상태, 기존 ops durable dispatch의 범위 확인 | §8.3 |
| D1-F02 | 수용: `OwnedRoot.validate`, `_run`, `AccountGate.hold` 및 LIVE path 제한; 정상 journal의 복구 경계 미정 | §8.4 |
| D1-F03 | 수용: repository exact owner type, `_guard_sql`, `_receipt`, cleanup 순회는 전체 권위 증명과 별개 | §8.5 |
| D1-F04 | 수용: `_snapshot`의 order support와 unresolved flag 결합, order backup 거부 및 master 다른 schema; artifact ref와 bytes 구별 | §8.7 |
| D1-F05 | 수용: R1 초기화 순서에 durable publication 계약 부족 | §8.2 |
| D1-F06 | 수용: R1 binding과 resume/정상 백업 세부 계약 부족. `pause/resume` 및 기존 Run 재사용 | §8.2, 8.6 |
| D1-F07 | 부분 수용: 지적한 해시 974195…는 실제 이전 감사 결과 ZIP의 SHA-256과 일치한다. 내부 보고서는 53aa36…가 맞다. 해시 값 오류가 아니라 참조 대상 표기 모호성; §7에 두 파일을 명시 | §7 정정 |

개발 직접 확인: D1 제출 ZIP SHA-256 `d2eb3e354c60a7f8ddb5e73978acc0a74e5b8781de546c5c7ed9ea1c6d208548`, manifest 77/77. 최신 업로드 `logistics_core_project.zip`의 대응 src/tests 53/53 바이트 일치. 최신 업로드의 별도 legacy unit/qa03 시험 19개는 이번 기준 비교·실행 범위 제외, 제거하지 않음. 독립 감사 원본 DATA04_D1_INDEPENDENT_DESIGN_REVIEW_EVIDENCE.zip SHA-256 `95ddf334862070533cc7fd0386e676a28cd983661ea9e65dc42db5cdf918c888`. D1 R1 독립 FAIL 및 HIGH 4/MEDIUM 2/LOW 1 기록 유지. F01~F06 설계 보완은 아직 독립 검토 전, F07 문서 명확화도 재검토 대상으로 포함. 실행 시험 0건, 제품/DDL/DB 변경 0.


## 9. D1 R2 독립 설계 재검토 종료 기록 (2026-12-04)

상태: DESIGN_VERIFIED / D2_USER_DECISION_PENDING. DATA04-D1-DESIGN-QA-01 R2 PASS. §8의 의미 계약은 변경하지 않는다. D1-F01~F07 설계 지적 종결. §8 머리말의 PROPOSED_REVERIFY는 제출 당시 상태이며 본 절이 최신 상태를 기록한다. 구현·운영 적합성 판정 아님.

감사 비차단 구현 권고를 수용한다. D2 시작 시 다음을 상세 구현계획에 기록하고 검증한다.
- 외부 fence durable publication과 DB 내부 lifecycle metadata write의 실제 함수별 순서 및 각 실패 시 상태. 기존 `database._run` 거래/close/UNKNOWN 경계를 유지하고, intent는 기존 `_ManagedStore._command` dispatch 예약 및 `SyntheticProductMaster._write` 본 거래보다 앞선다. 성공 기록은 거래와 이력 검증 및 close 증거 없이 terminal/CLEAN으로 승격하지 않는다. 구현의 구체 API와 함수명은 해당 실제 소스 계약 검토 후 정한다.
- pair backup manifest에 source CLEAN fence record_seq/digest와 immutable pair descriptor binding 명시. 기존 `_snapshot`의 order-domain 지원 여부와 unresolved 허용 정책은 독립적인 조건으로 구분하고 기존 `_copy` 및 validator를 재사용한다. backup 후보는 비권위, 활성화 금지.
- 다음 제출 패키지에서 R1 baseline manifest와 현재 manifest의 명칭/범위를 명확화한다. R1/R2 감사 원본과 기존 해시 보존.

D2 구현 수용은 §6 A01~A11 및 §8.9, 독립 보고서의 D1-T01~T13, R3 제품 640건 및 독립 원본 23건 재실행을 포함한다. Linux/Windows 시험 및 성능 측정 별도 기록. 실제 CompanyData 접근이나 운영 권한 활성화는 승인하지 않는다. 사용자 진행 결정 전 D2 코드를 변경하지 않는다. 개발 측 검토 및 전체 게이트는 PROJECT_STATUS §51 참조.

## 10. D2 구현 체크포인트 — 초기화 및 master 전역 검증 기반 (2026-12-04)

사용자 진행 승인으로 D2 착수. 상태 IMPLEMENTING / CHECKPOINT, 독립 구현 감사 미착수. §8/§9의 승인된 의미 계약 및 수용 조건 불변. 이번 증분은 제품의 영속 DB authority entrypoint를 열지 않는다.

| 책임/함수 | 기존 구현 확인 및 재사용 결정 | 이번 구현/남은 연결 |
|---|---|---|
| private scratch 초기화, 고정 bootstrap lease | `_db_boundary._stat`, `_identity`, `_posix_check`, `_linux_filesystem`, `account_gate._lock/_unlock`, `raw_store._write_temp` 재사용. `OwnedRoot` disposable 계약 변경 금지 | 신규 private `_persistent_boundary._create_bootstrap`, `_hold_bootstrap`, `_BootstrapRef`, `_BootstrapLease`. Linux 고정 `/tmp` 아래 신규 scratch 예약만, INITIALIZING 진단 전용. Windows publication 거부. DB 생성/READY/운영 접근 미구현 |
| canonical publication | 기존 raw_store fd 소유/short-write/flush/fsync 재사용, parent fsync 추가 | root 생성→parent fsync→고정 anchor exclusive create/flush→root fsync→native lease→exclusive stage/flush→no-clobber link→stage unlink→root fsync→canonical binding 검증. 기존 raw_store의 same-volume no-clobber hardlink 방식 채택은 이 중간 구현에 한정한 기술적 선택; 두 이름이 남으면 진단 보류. §8.2의 최종 atomic rename/replace 및 Windows write-through 계약의 충족 여부는 후속 연결에서 검증/필요 시 수정. publication 실패 시 기존 evidence 보존, READY 생성 없음. 기록 누락/교체/alias/초과 크기 및 예상 외 entry 거부. 현재 ref는 trusted creation receipt이며 descriptor 기반 독립 OPEN 구현 아님 |
| 상품 전체 이력 검증 | `product_master._schema_statements`, `_guard_sql`, `_receipt`, `_read_row`, `_row_keys`, `_validate_edit_row`, `_components`, 기존 canonical/digest 재사용. `order_workflow._expected_schema` 방식 참고(별도 업무 엔진 없음) | `product_master._full_authority` 및 `_expected_master_schema`: 현 schema3의 exact schema, integrity/FK, 모든 receipt/변경행, 빈 권위부터 before/after replay, 모든 도메인 key set/value 및 components, sequence 발급 증거 비교. revision+digest 불변 결과 반환. 기존 disposable 공개 entrypoint 동작 변경 없음. persistent descriptor/identity/kind 확장과 실제 관리 COMMIT/read/OPEN/backup 연결 미구현 |
| 발급 sequence | 기존 정상 등록/NOOP/거래 rollback 계약 | 현 schema3의 명시 ID 할당·삭제 없음 조건에 따라 성공한 생성 증거 순번과 sqlite_sequence 대조. 실제 등록 후 rollback 시험, NOOP/실패 후 순번 시험 통과. 전체 발급 경로 장기/독립 검증 및 persistent 세대 계약 남음 |
| 영속 intent, 주문/업무 재개, strict backup | 기존 `_run`, `_ManagedStore._command`, `_validate_history`, `backup._copy` 및 기존 actual call sites 유지 | 미구현. 외부 fence와 DB 내부 lifecycle record, dirty/clean/hold, artifact/dispatch 연결, separate unresolved policy, pair backup/candidate, input caps 및 성능 측정 미완료 |

현재 bootstrap의 `PARTIAL_INIT`은 예상되는 비권위 진단이며 DB pair의 정상 생성 또는 복구를 의미하지 않는다. 새로운 DB 파일, DDL, public persistent API는 추가하지 않았다. Linux에서도 실제 운영에 사용할 수 없음. Windows에서 새 bootstrap 권위를 부여하지 않고 즉시 미지원 오류; Windows 시험 미실행. 동일 신뢰 principal의 전면 일관 위조/전원 손실 내구성 보장 없음. 신규 전체 검증 함수는 실제 schema3 disposable DB를 대상으로 시험했으나 기존 업무에 아직 호출 연결하지 않았으므로 통합 검증 또는 D1-F03 구현 종료가 아니다.

다음 D2 구현 작업(별도 Phase/감사 착수 아님): §8.2~8.7의 영속 DB adapter와 실제 기존 `_run` 연결, fixed owner/master/account/artifact anchors 및 descriptor/READY와 lifecycle DB binding, 관리/조회 및 workflow의 fence 연결, CLEAN restart 및 strict capture/candidate. Linux/Windows native publication 및 실제 journal 보류, input cap, 1k/5k 성능, 독립 원본 23건 재실행, A01~A11/D1-T01~T13 전체 수용 시험 및 독립 구현 감사 남음. 기존 정책/업무 규칙/운영 제한 유지.

## 11. D2 실제 Linux pair 연결 중간 구현 기록 (2026-12-04)

§8 및 독립 PASS 설계 계약을 변경하지 않는다. 현재 코드와 설계의 미완성 범위를 구분한다.

| 기존 책임/호출부 | 확장 및 실제 구현 | 잔여 계약 |
|---|---|---|
| `_persistent_boundary`, `_db_boundary`, `account_gate`, `raw_store` | 기존 checked fd/lock/fsync 기반에 `_persistent_pair` fixed file inventory, `_persistent_schema` immutable binding, `_persistent_fence` bounded canonical DIRTY/CLEAN publication 및 stable identity check, `_persistent_runtime` role lease/READY를 연결 | Windows native publication 및 검증, 독립 부팅 receipt, 모든 초기화 실패 지점, hold/diagnosis 계약 |
| `database._run` | private adapter만 연결 전후 identity 검사 및 FULL synchronous, cleanup/rollback uncertainty에서 lease quarantine; legacy 계약 유지 | 모든 cleanup uncertainty 및 OS release 실패 수용 시험, 전원 손실 보장 아님 |
| `SyntheticProductMaster._write`, `_receipt`, `_full_authority`, `ProductMasterRepository.read_codes` | 같은 거래의 full authority, 선행 durable intent, post-close digest/revision 비교, ro 좁은 facade, `_read_codes_snapshot` 기존 lookup 분리/재사용 | terminal별 receipt reference/digest와 diagnostic, NOOP/edit/ACK 및 입력 경계 전체 시험 |
| `_ManagedStore._command`, `WorkflowRuntime`, `_validate_history`, `OrderConfig`, `plan_cohort` | 고정 계정 gate, 실제 기존 dispatch/command/reconcile, prior digest와 DIRTY/intent/close, persistent repo 한정 capability; legacy mode에 이 repo 전달 거부 | artifact mutation guard/terminal, 상세 미확정 진단, frozen Run 동일 scope 재개 및 모든 실패 지점 |
| 기존 R3 history 및 `plan_delivery` | `_persistent_history`에서 ledger의 과거 revision ref 수집, master 권위 replay의 해당 revision projection 및 기존 read/packing 함수 대조. in-memory projection은 비권위 비교만 | 미래/잘못된 revision, 비정상 projection, 전체 부하 시험, 실제 freeze 원자성 F02 유지 |
| `backup._snapshot`, `_observe`, `_copy` | `_snapshot`에 explicit persistent binding과 independent unresolved refs 정책 추가, legacy default 유지 | `_observe`/`_copy` 실제 strict capture, master/ops individual/pair, artifact bytes, manifest/marker 및 inactive candidate 미구현 |

구현 순서: 기존 bootstrap lease→고정 DB 및 artifact/account anchor 생성→기존 스키마 초기화→두 DB descriptor binding→전체 검증→immutable descriptor 및 초기 CLEAN→READY 마지막 공개. 정상 owner open은 trusted local receipt, fixed native IDs, binding/전체 이력 및 CLEAN 확인 후 진행. ops lease 동안 DIRTY, command prior 검증→intent→기존 dispatch reserve→기존 명령→검증/close→terminal digest→owner close CLEAN. master 명령도 기존 `_write` 전 intent, 거래 내 full authority 및 최종 검증. dirty/sidecar 발견 시 자동 재실행/삭제/승격 금지. 현 Linux 파일 공개는 최초 no-clobber link 및 stage unlink+directory fsync, 교체 os.replace+directory fsync이며 Windows 보장은 미구현. 현재 terminal record에는 전체 state digest/revision-or-count/outcome만 보존되어 §8.3의 명령별 terminal reference/진단 계약은 미충족이다. 정상 종료 및 별도 프로세스 재개 시험에서 trusted creation receipt를 spawn 인자로 전달하며, 임의 pickle/외부 descriptor로 authority를 생성하는 공개 API는 제공하지 않는다. 독립 애플리케이션 부팅 entrypoint는 미완료.

실행 시험 및 기준 비교는 PROJECT_STATUS §53 및 현재 evidence logs. 이번 구현은 합성 Linux 연결 및 재시작의 부분 범위이며 D2 전체 수용 완료/Windows/독립 구현 감사/운영 승인 아님. 모든 잔존 위험 및 공통 정책 유지.

## 12. D2 중간 구현 — strict backup 및 pending diagnosis (2026-12-04)

| 기존 책임/실제 호출 | 재사용 및 확장 | 현재 제한 |
|---|---|---|
| `backup._copy` SQLite backup, `_observe`, `_hash`, `_snapshot` | private validator keyword 추가, default 기존과 동일. `_persistent_backup._capture_pair`가 ops→master lease, CLEAN fence/전체 validator, historical master cross proof, 원본 physical/logical 비교를 수행하고 `_copy` 호출 | artifact-empty strict pair만; 개별 backup 및 actual artifact copy 미완료 |
| `_persistent_fence._publish`, `_persistent_pair._database`, `_persistent_boundary` | fresh private capture root, fixed inventory, staged canonical manifest 및 complete marker, native file identity, source fence sequence/digest, source descriptor, target hash/size 및 semantic proof | Linux scratch, trusted `_Capture` handle, 재발견/운영 권한 없음 |
| 기존 `_full_authority`, `_snapshot`, `_verify_master_history` | backup과 inactive copy에서 동일 semantic validator, `_history_config`는 검증용 descriptor projection만 반환, repository/authority 아님 | nonempty refs 거부, 운영 성능 미검증 |
| 기존 `_receipt`, `WorkflowStore._historical`, `_snapshot`, dispatch 및 master history | `_persistent_diagnosis._diagnose_pending` stable role lease 아래 정확한 intent와 positive receipt를 read-only 비교, APPLIED_HISTORY/UNKNOWN 비권위 결과. journal 존재시 기존 경계가 SQL open 전에 거부 | nonempty refs 미지원, durable terminal ref 및 NOT_APPLIED positive evidence의 전체 계약 미완료, 자동 복구/재실행 없음 |

새 backup 순서: 두 lease→descriptor/identity/CLEAN 및 strict unresolved 검사→source physical+semantic records→새 scratch와 고정 DB 파일→SQLite backup API→destination close/fsync→target semantic/cross validation 및 source 재대조→manifest durable publication→complete marker 마지막 공개→handle 검증. 후보는 검증된 backup DB bytes를 그대로 복제/flush하고 동일 validator 및 physical hash 대조, 새 capture id와 backup manifest digest, 새 destination identity만 external manifest에 기록. 기존 db_identity/receipt/descriptor 결합을 수정하지 않는다. 후보 handle은 기존 `_ReadyPair`로 인정되지 않는다. 파일 삭제/기존 source 덮어쓰기/활성 전환 없음. 실패 destination은 보존; marker 없거나 handle/manifest/file identity/내용 불일치시 거부. 신뢰된 same-user 프로세스의 전체 기록 동시 위조를 방어하는 외부 인증 아님. 실제 artifact를 생략하지 않기 위해 nonempty directory 또는 ledger가 발견되면 정상 capture/diagnosis를 명시 거부한다. 본 기술 선택은 중간 구현에 한정하며 §8.7 전체 완료를 뜻하지 않는다.

실제 Linux 프로세스 kill: master/ops COMMIT 후 terminal 기록 전 종료→정확한 receipt의 비권위 APPLIED_HISTORY, 명령 의도 기록 직후 COMMIT 전 종료→UNKNOWN, owner open 후 pending 없이 종료→UNKNOWN, 실제 DELETE journal→원본 바이트 유지/SQL open 0, intent 변조→거부. source/fence bytes 보존, 신규 권위 접근 차단. Backup tests: completed pair→inactive candidate, source 후속 변경, unresolved/active owner 거부, unreferenced artifact 거부, marker 누락, manifest/in-place DB 변조 및 same-byte file replacement, foreign path 접근 전 거부, 복사 실패 marker 미공개. Linux 54 D2 + 640 기존 product + 23 감사 재실행 =717 PASS, 초기 CORE 권한 실패 및 재실행 근거는 §54. Windows native publication, 별도 boot discovery, artifact lifecycle/capture, individual backup, full diagnostic terminal contract, 1k/5k performance 및 나머지 수용조건 OPEN. D2 전체 완료 또는 독립 감사 요청 아님.

## 13. D2 중간 구현 — explicit JSON launch 및 raw/log capture (2026-12-04)

| 책임/실제 호출 | 재사용/확장 | 남은 범위 |
|---|---|---|
| `_BootstrapRef._validate`, `_hold_bootstrap`, `_AttachedInventory._read_descriptor` | `_open_config/_load_open_config` strict canonical JSON 8 KiB, fixed basename, trusted original IDs/digests; OPEN reference 생성만 허용 | Windows, config 설치/저장 정책 |
| `WorkflowArtifacts.reserve_attempt/save_raw/log`, 기존 raw_store/EventLog | 합성 수신 완료 bytes의 compound artifact intent를 `_PersistentWorkflow`에서 기록→기존 호출→file/ref exact 검증→directory fsync→기존 전체 상태 확인→terminal; 실패 DIRTY 유지 | 실제 API 분리 호출 및 artifact pending positive 진단, 운영 입력·보존 한도 |
| `_persistent_backup._capture_pair/_inactive_candidate`, 기존 `WorkflowArtifacts` 검증 | strict ledger와 실제 원본 bytes/hash/ID, copy ID mapping, exact tree; 기존 DB source IDs 유지, manifest source/dest ID 구분, copy candidate는 read-only validator만 | individual backup, 장기 운영 규모 성능, Windows publication |

capture identity hook의 default는 기존 strict equality이며 별도 `_CaptureArtifactReader`는 쓰기를 거부하고 source ID/actual copy ID를 manifest와 비교한다. manifest 검증은 DB ref 집합 및 raw/log 내용 검증을 포함; ref 외 파일과 예상 외 directory는 거부한다. 전체 artifact bytes 집합을 한 번에 보관하지 않고 파일 단위 복사; 개별 파일 bytes 및 누적 log 읽기의 성능·메모리 한계는 운영 검증 전 해결. 이전 기준 artifact-empty 정상 backup도 유지. 원본·복원 후보의 authority 전환 없음. §8 승인 요구의 변경이 아니라 제한된 구현의 연결이며 Windows 플랫폼/전원손실 내구성은 미검증. 제품 테스트 712 및 개발 측 감사 원본 재실행23 PASS, 상세 §55. D2 종결 및 독립 구현 검증은 미완료.

## 14. D2 중간 구현 — Windows native publication 후보 (2026-12-04)

설계 §8/§9의 승인 범위 변경 없음. 사용자 Windows probe 성공 보고를 근거로 합성 private scratch 경계에 native candidate를 연결한다. `WindowsBoundary.parent/filesystem/check`의 기존 KnownFolder/NTFS/ACL 및 파일 타입/identity 검사, `account_gate._lock` 재사용. bootstrap/descriptor/fence 공통 `_move_stage`는 같은 parent, stage identity, 명시 교체시 previous identity를 검사한다. Windows는 MoveFileExW WRITE_THROUGH와 필요시 REPLACE_EXISTING만 사용하며 성공 후 stage 부재와 target identity를 확인한다. 각 기존 호출부가 directory handle ID 및 FlushFileBuffers/CloseHandle 성공을 요구하고 후속 상태를 재검증한다. Linux 기존 hardlink/unlink 또는 replace+directory fsync 계약 유지. native 실패는 기존 dirty/partial hold로 전달, 자동 재시도/권한 완화/대체 API 없음. JSON launch config의 고정 basename 및 전체 parent chain 비교 유지, capture root도 같은 고정 OS별 synthetic parent만 사용한다. 백업 대상 파일 flush는 r+b와 identity 검증으로 연결. 실제 운영 경로는 허용하지 않는다.

Linux D2 72 PASS + native 전용 10 skip, 주문47/상품72/CORE521 PASS. 실제 Windows 시험 10개(기존 공통 업무 사례 재사용 포함)는 별도 격리 후보에서 실행 필요. 파일시스템 호출 성공만으로 전원손실 내구성, 운영 권한 또는 D2 전체 수용 승인으로 보지 않는다. 변경 파일/실행 결과 및 잔여 범위는 상태 §56 참조. 독립 감사 미실시.


## 15. Windows native 실행 증거 확인 (2026-12-04)

§14의 합성 Windows 구현 후보에 대한 사용자 실행 증거를 검토했다. 실제 후보 Python 72개와 후보 manifest 및 시험 전후 해시가 모두 일치하며 10개 native 시험 202.969초, OK 및 runner PASS를 확인했다. 상세 로그와 증거 해시는 PROJECT_STATUS §57 참조. Windows native 시험 범위에서 파일 공개/정체성/실패 경계, 기존 Workflow 재개/lock/kill/journal, JSON 재개방, Artifact 백업 및 비활성 후보가 통과하였다. 이는 제품 변경이나 설계 계약 변경이 아니며 전체 D2 수용 조건 또는 전원손실 내구성의 검증 완료를 의미하지 않는다. 다음은 성능과 잔여 수용 조건의 구현·검증이다.

## 16. D2 입력 admission 및 성능 pilot 구현 기록

§8.8의 기존 합성 제한을 실제 `_persistent_runtime._validate_payload`에서 JSON 전체 할당 전에 ASCII canonical byte budget으로 검사한다. 기존 field/type/count 및 실제 normalized command guard 유지. 기존 `_MasterWriteGuard`와 `_OpsGuard`, `_PersistentWorkflow.execute` 및 artifact intent 경로를 재사용. `test_data04_limits_resume.py`에서 aggregate/Observation/identifier 초과와 기존 fence 불변, 정상 재실행 및 frozen same Run pause/reopen/resume/finish를 확인. Linux 신규 9건 PASS; 기존 712 제품 PASS 유지, Windows10 SKIP, 이전 독립 원본23 개발 재실행 PASS.
성능 pilot: 기존 R3와 D2 동일 250 cohort, 단일 계정, 1k 목표에서 외부 제한 각각 45/70초로 중단. 750개 마감 후 D2 약 87.70 MB 및 finish_close 8.662s, R3 약 87.69 MB/3.578s. 전체 history projection 반복 기록과 여러 full verifier 호출이 후보 원인, 프로파일로 비중 검증 필요. 단일 측정·미완결이며 5k/3회/4계정/master/lock 세부/운영 SLA 미검증. 이전 검증기나 ledger 계약 축소 없음. §58 상세 및 logs, benchmark_summary.json 참조. 큰 구조 변경은 별도 제안/독립 검토/사용자 승인 전 구현하지 않는다. D2/실제 운영 종결 아님.
