# CORE-06B1 구현 전 기대 결과

CORE-06A Windows 293 PASS 사용자 보고를 기준으로, DB01~06/19~24/32/42의 영속 등록 및 원자성 부분부터 구현한다. 합성 정수 레코드만 사용하며 운영 DDL/실제 주문 모델이 아니다. CORE-06B2에서 commit 대사, M02 공유 예산, 기존 retry/log 연결을 구현한다. B1은 자동 재시도 없음, 이전 REGISTERED 작업의 재실행 금지, UNKNOWN/close 실패 정리 금지. 단일 소유 객체만 사용하며 프로세스 재시작 복구 기능 없음.

- 등록은 별도 짧은 transaction으로 확정하고 적용은 등록 확인 후에만 시작한다. 첫 번호 D001, 동일 work 내 순차 할당, work 간 독립. 동일 stable key의 다른 plan은 충돌.
- plan은 버전 1의 고정 JSON(정렬 키, UTF-8, 정수/문자열만); 작업 종류, work, stable key, 합성 대상, 기대 버전, 값, 이유 및 근거를 포함한다. 실제 저장/적용은 동일 bytes를 사용한다. float/bool/임의 객체/실제 업무 값 허용하지 않음.
- 등록과 적용은 BEGIN IMMEDIATE. 업무 변경과 before/after Audit Trail 및 APPLIED 결과/해시 동시 commit. 변경 없는 성공은 evidence만 기록, 감사 행 0. Audit/증거 삽입·갱신 실패 또는 FK 실패 시 업무도 rollback. stale version은 차단.
- 이미 APPLIED + 동일 계획 + 일치한 증거는 기존 결과로 반환, 적용 재호출 없음. 등록만 남은 작업은 보류, 새로운 ID를 만들어 회피하지 않음. DB identity와 증거 불일치, 예상치 못한 등록 누락은 정리/재실행 차단.
- 오류 발생 후 등록과 적용 상태를 구분하고, 같은 key의 재호출에서 write budget을 새로 부여하지 않음. B1에서는 등록·적용 각각 최초 1회만 허용한다. 확인된 미반영이라도 재시도는 B2까지 미제공. 미해결 REGISTERED 존재 시 자동/일반 cleanup 금지. 테스트 fixture는 독립 확인 후에만 명시적 정리.
- 독립 연결 lock 경쟁에서 업무 반영 1회 이하, 잠금 중 추가 쓰기 없음; 다중 소유자 동시 성공/재시도 대사는 B2/07 시험. 기존 293 회귀, 실제 연결 1000회 종료 유지. Windows 자체 검증 필수.
