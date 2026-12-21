# 결함 및 잔존 위험
- F18 MEDIUM/P2: FIXED_UNVERIFIED → VERIFIED. api_indexes 203~217행의 n_products 목록에서 optional_echo_matches 재사용. 명시적 부모 오류/불일치 및 자식 ID 불완전 제외, 실제 생략 허용. 원본 T07 R2 하위5 실패, R3 PASS; U01~U05 통과. 별도 정상 근거 유지. 신규 결함 및 회귀 미발견.
- F01~07, F09~11, F13~17 VERIFIED 유지. 누적 16/18 VERIFIED.
- F08 MEDIUM OPEN: 기존 파일 보고서 기능 차단 유지. F12 LOW 기존 유보: 쿠팡 철회번호 조회 문제.
- R01 재식별 위험, R03 ZIP 발행 경합, D01 전체 응답 스키마 미확정 및 F13 전역 동시변경 한계 유지.
- list_context_unverified.n_products는 거부된 자식 관계 관측 횟수. 반복된 거부도 각각 계산. 비어 있거나 비배열인 channelProducts 등 후보 관계가 없는 구조는 세지 않음. 0은 전체 목록 완전성 보장이 아님. 유효 ID에 코드만 누락된 경우는 코드 비교 분류의 대상이며 ID 거부 횟수에는 미포함. 문서의 집계 계약과 일치, 결함 미등록.
- Windows R3 후보 PC 해시 결과 미제출; 제출 ZIP 해시 확인과 구분. 실제 입력 ACL/호환/native 읽기 경계 미검증. 실제 매핑의 업무적 완전성, 표본 대표성 및 신규 DB 스키마 타당성은 미검증.
