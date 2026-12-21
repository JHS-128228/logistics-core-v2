# 결함 등록부
대상 ZIP SHA256 d43d733fd2894f702bbde086a3049aad38741079deb7f3720fb945e7d2d5e335

| ID | 심각도 | 상태 | 근거 | 차단 |
|---|---|---|---|---|
| QA04-F01~F07 | 기존 HIGH/MEDIUM | VERIFIED 유지 | 이전 및 변경 영향 회귀 | 없음 |
| QA04-F08 | MEDIUM | OPEN | 로컬 구조 보고서 자체 ACL 검사 누락; 기능 차단 유지 | 보고서 생성 차단 |
| QA04-F09 | MEDIUM | VERIFIED | H03, I01, I02 | 해제 |
| QA04-F10 | MEDIUM | VERIFIED | H01/H02/H11, I03/I06, 승인 집계 시험 | 해제 |
| QA04-F11 | LOW | VERIFIED | H07, I04/I05 | 없음 |
| QA04-F12 | LOW | OPEN | I07, 이전 버전 동일 재현 | 실제 후속 수집 비차단 |

## F12
- 위치: `scripts/data02_followup.py`, `Followup.claim_details()` 242~266, 특히 254~261. 수집 완료된 c_withdraw의 cancelId를 철회 조회에만 활용하고 c_return 필터에는 반영하지 않는다.
- 공식 근거: https://developers.coupang.com/ko/api/returns/query-one-return-request (철회된 접수번호 추가 조회하지 않음), https://developers.coupang.com/ko/api/returns/query-return-return-withdrawal-history-by-date-range (cancelId).
- 재현: I07, 합성 71이 반품 목록/철회 목록에 동시 포함, 72는 정상. 예상 단건 72만; 실제 71(모의 HTTP400) 및 72. 수정 전도 동일. 조회 안전성/표본 효율 문제, 운영 상태 변경 아님. 여러 철회 번호가 중첩되면 상세 표본 예산 소진 가능.
- 권고: 확인된 철회 ID를 c_return 후보에서만 제외; c_withdraw_ids는 유지. 단순 집합 필터면 충분. 관측 영향이 추가 실패 1회, 유효 표본 정상 조회, 재시도 없음이므로 LOW/P3 비차단 판단. 시간차/불일치 전제, 실제 발생 미확인. 사용자 위험 수용 시 DEFERRED 가능; 수정한다면 I07 및 H03/I01만 집중 검증.

## 유보
R03 ZIP, R01 수치/구조, D01 실응답 스키마, F08 별도. 실제 수집 승인으로 반출 승인되지 않는다.
