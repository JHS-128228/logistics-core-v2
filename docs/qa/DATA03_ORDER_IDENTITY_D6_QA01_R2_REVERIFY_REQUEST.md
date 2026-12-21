# DATA03-ORDER-IDENTITY-D6-QA-01 R2 독립 재검증 요청

R1 독립 FAIL 및 D6-F01 HIGH를 수용하여 D5-B R2에서 기존 공통 검증 경로를 보완하였다. 대상: 첨부 R2 소스/시험과 manifest, 기존 확정 요구사항 및 D4 계약, R1 원본·감사 결과·diff. Git commit과 사용자 PC 동일성은 미확인. 제품 자체 시험 43+72+521=636 PASS, R1 감사 독립 시험 원본 7건의 개발 측 재실행 PASS, 합계 643. Linux 비root. 원본 R1 probe 2건 재현. 실제 시험 로그를 제공한다. Windows R2는 사용자 실행 및 source-bound 로그/전후 SHA-256 확보 후 별도 전달 예정이다.

기존 감사 종료 조건을 포함해 추가 schema object/선행·거래 내부 검증, 동일 계정 의도와 실제 결과 대조, cross-account 변경의 동일 거래 rollback 및 무결성 보류, coverage와 배송 state/reason/quantity/plan의 역사적 대응, 기존 Q·부분 Q·freeze/revise/mock close/COMMIT ACK 관측/cleanup 및 정상 레거시 회귀를 독립적으로 검증하라. 원본 probe의 두 사례와 변형을 다시 검증하되 R1 취약 동작 assert를 R2 성공 조건으로 삼지 않는다. Windows 원시 로그 및 SHA-256이 별도 수령되면 제출 소스와 일치 여부를 검토하라. 새 공통 엔진/기존 쿠팡 의존/검증 우회 여부 및 불필요한 비용도 검토하라. D6-R01/R02 및 F02/F04/R3-P01/G01~06/V01~06 등 기존 운영 게이트 유지. 실제 API/DB/발행·등록·출력/복원/재시작은 이번 범위 아님. R2 추가 전역 이력 검증의 성능 비용은 운영 규모에서 미측정이며 운영 활성화 전 평가 예정. 현재 결함은 FIXED_UNVERIFIED로 기록한다.

이 항목들은 감사 범위를 제한하지 않는다. 추가 시험, 결함 및 위험 분류, 최종 판정, 차단 범위는 감사자가 독립적으로 결정한다. 자체 테스트 통과 및 개발 측 수정이 독립검증 완료를 의미하지 않는다.
