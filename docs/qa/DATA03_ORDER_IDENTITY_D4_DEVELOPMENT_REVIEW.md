# DATA03-ORDER-IDENTITY-DESIGN-QA-01 D4 개발 측 검토

- 대상: DATA03_ORDER_IDENTITY_D3_DESIGN_REVIEW_PACKAGE.zip (SHA-256 f6ccb8da68bf2863f783d05f766f9f442b896d44d8848dd442c99e15b856c0fc).
- 감사 결과 원본: DATA03_ORDER_IDENTITY_D3_INDEPENDENT_RESULT.zip.
- 판정: CONDITIONAL_PASS; 신규 제품 결함 0(미구현). 실제 외부 계약/최종 DDL/운영 적합성 INSUFFICIENT_EVIDENCE. C01~C04 모두 수용하되 제품 결함 종결로 해석하지 않는다.
- 감사팀 직접 시험: 기존 관련 132/132 (20.625초), 독립 경계 실험 O01~O08 8/8 정상 종료(0.320초, 반례 포함). 전체 CORE 521 재실행 없음. Linux Python 3.13.5/SQLite 3.46.1, uid 65534. D3 구현 시험이 아님.

| 조건 | 판단과 실제 소스 근거 | 차단/반영 |
|---|---|---|
| C01 HIGH | 수용. workflow_store.py:345 freeze는 TARGET_ 토큰만으로 scope 생성, :360 revise 및 :380 finish_close는 실제 배송 귀속 증거 미확인. O02/O03/O05의 반례는 현재 합성 기능의 의도된 한계. | 초기 네이버 양방향 1:1/계정·부모 불변/수량과 관측 버전 및 Run 귀속 구현 전 계약 명시 |
| C02 HIGH | 수용. workflow_runtime.py:145 _ManagedStore._command의 :152 _validate_history 호출, workflow_recovery.py:79의 _snapshot 호출, backup.py:209~224의 정확 테이블 집합 및 _validate_workflow_recovery 검증. workflow_store.py:163~196에서 명령 intent/전후/receipt와 audit_trail 저장. 단순 테이블 추가는 O04의 차단과 일치. | 관리형 기존 검증/거래 확장 필수; 불가능하면 순수 도메인 범위만 구현, 통합 완료 금지 |
| C03 MEDIUM | 수용. workflow_store.py:293 finish_query는 evidence와 observed_count 위주이며 실제 관측·coverage 반영을 담당하지 않는다. DB_ORDER_OBSERVATIONS 및 ORDER_QUERY 기준과 O08의 occurrence 충돌/rollback 반례. | Apply 및 합성 checkpoint 구현 전 안정적인 occurrence 귀속, 실패 gap 및 원자성 명시 |
| C04 HIGH | 수용. 제공 coupang_phase6.py 발췌 197~214의 대표 선택은 목록의 숫자 비교/유효성만 담당. O06과 일치. | 순수 선택과 별개로 모의 박스 매칭 전 계약 적용; 실제 등록/발행/인계 금지 |

F02 및 F04 OPEN, R3-P01 운영 성능 위험 유지. O01의 배송별 계산/오류 배송 독립, O05의 old/fresh snapshot 차이, O07의 합성 batch 상한은 기존 product_master.py:594 read_codes 및 product_packing.py:130 plan_delivery 실제 계약에 부합한다. 이 함수들을 직접 활용하고 별도 상품/포장 엔진을 만들지 않는다. `DB_ORDER_SHIPMENT.md` D4 절 및 논리 설계 §17.7에 수용조건을 통합했다. 전체 재설계 또는 전면 재감사는 불필요하다는 감사 의견을 수용한다. 코드 구현은 사용자 명시 승인 후.

개발 측 직접 확인: D3/R3 감사 대상 ZIP SHA-256이 감사 integrity.txt와 일치. D3 manifest 83/83, R3 manifest 134/134, D3 배포 문서 5/5 감사 제출본 일치, D3 소스 19/19·시험 30/30 R3와 일치, R11/R12 확정 요구사항 원본 동일. 입력 ZIP CRC 검사 정상. 이번 개발 측 실행 시험 없음; 감사팀 결과를 인용했을 뿐. 실제 운영 소스 전체 호출부, CAN-01~16 원문 및 최신 PC/Git 미확인. 제공 기존 쿠팡/네이버 발췌 근거에 한정하며 외부 키/API를 신규 확정하지 않음.

이번 패치는 문서 5개만(기존 4개 append-only + 본 검토 기록) 갱신. 기존 정책·코드·시험·DB·확정 요구사항 변경 없음. 운영 API/DB/원본 접근 없음. 사용자 PC 반영/Git 미확인. 실제 운영 관리 쓰기 및 복원, API 매핑, F02 권위 시점과 F04 운영 상한, G01~06/V01~06/V07-B, QA04 및 GOV-01 제한 유지. 합성 checkpoint 보류 범위 전진 금지 및 cohort 명시 상한은 D5 보수적 기술 후보로 제안하며 운영 정책 변경이 아니다. D5 구현 및 해당 합성 범위 사용자 승인 대기.
