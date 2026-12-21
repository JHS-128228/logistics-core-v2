# DATA03-IMP01-QA-01 — ProductMaster 내부 상품 격리 구현 독립 감사 요청

- 대상: DATA-03-IMP-01 R1, 2026-12-03. Git 커밋 및 사용자 PC 상태 미확인. 첨부 SHA256SUMS와 실제 파일을 기준으로 한다. 2026-12-03 사용자 승인 범위: R7 재검토가 허용한 내부 격리 DDL/신규 등록/이력/읽기 DTO. 운영 및 기타 범위 미승인.
- 근거: R11 포장 요구사항, R12 식별 요구사항, R7 논리/물리 설계 및 §14 구현 계약, 독립 R7 결과. 이전 감사 F01~04 OPEN, G01~06 유지. F01의 실제 구현을 검증하되 감사 범위·추가 실험·판정은 감사자가 독립적으로 결정한다.
- 변경: 신규 `src/logistics_core/product_master.py` 및 `tests/unit/test_product_master.py`; 설계/상태/인계/이 요청서. 기존 CORE 17개 무변경. 구현은 기존 `DisposableDatabase._run`→`_Sql`/`OwnedRoot`에 연결. `OperationStore`의 synthetic_item 로직은 전용하지 않는다. 실제 채널 진입점 및 운영 연결은 미구현, 단독 구현과 통합 완료 구별.
- 확인 요청(제한 아님): 봉인 불변성 및 모든 INSERT/UPDATE/DELETE/REPLACE 우회, 미봉인 공개/커밋 방지(등록 거래 최종검증), 물품 의미·코드 예약, 동일 구성 중복 및 비활성 재활성 차단, 정확 문자열/타입, 오류·불완전 구성, 변경/이력 원자성, 실패 및 UNKNOWN, 실제 read-only·close, 기존 공통 엔진 실제 재사용 및 회귀, 범위/과잉 설계. 기존 제약의 신뢰 경계 및 테스트의 한계를 별도 판단. 기존 독립 결함의 종결 여부는 개발 측이 결정하지 않는다.
- 개발 자체 시험: Linux Python 3.13.5, SQLite 3.46.1, 기존 테스트 원본 유지. `PYTHONPATH=src python -m unittest discover -s tests/unit -p test_product_master.py -v` 20/20; `PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v` 521/521; 541/541, skip 0. 테스트 결과는 감사 자료에 포함. Windows 테스트, 실제 운영 경계, 외부 API, 실제 복원 및 업무 연결, 여러 프로세스가 동일 운영 마스터에 등록하는 시험은 미실시. 합성 writer lock 경쟁 및 이후 동일 구성 재사용만 검증. 기술적 상세/제한은 §14 참조.
- 기존 승인 정책 변경 없음. F02/F03/F04 및 G01~06 차단 유지. QA04 F08 OPEN/F12 유보 및 운영 반출 제한 유지. 운영 데이터/인증정보/DB/API 원본 공유 금지. 감사 자체에도 실제 운영 접근 금지.
- 요구 결과: 결함, 근거, 심각도, 영향, 개선 권고, 미검증 범위, 후속 개발 차단 여부 및 최종 독립 판정. 개발 자체 시험을 독립 검증 완료로 보지 않는다. 동일한 기대값/시험만 강제하지 않는다.
fb34120d5f6d3559df5fd7a0a198a6da662c26f942965429c78429b3265eb8c5  src/logistics_core/product_master.py
31ecfa13484c1af3055e2ea29ccc06175b21c5ddd13258632ff89092e115b037  tests/unit/test_product_master.py
