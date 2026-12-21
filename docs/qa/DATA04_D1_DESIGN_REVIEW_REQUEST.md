# DATA04-D1-DESIGN-QA-01 R2 독립 설계 재검토 요청

대상: D1 R2 PROPOSED_REVERIFY / D5-B R3 독립 PASS 기준. 기존 D1 FAIL 보고서 및 D1→R2 문서 diff 첨부. 제품 및 시험 53개 원본 동일, 실행 시험 0. 실제 PC/Git 미확인.

F01~F06 지적을 수용하여 DATA_04_OPERATING_DB_DESIGN.md §8에 계약을 구체화했다. F07은 실제 ZIP 해시 자체는 맞으며 보고서 해시와 명확히 구별했다. D2의 범위는 private scratch 합성 DB에서 정상 종료·재개, 제한된 장애 진단 보류 및 strict backup/비활성 후보 검증이다. 자동 dirty 해제 및 journal 복구, 활성 복원과 실제 운영 활성화는 제외하며 별도 선행 조건이다.

첨부 실제 기준 소스, R1 감사 지적, R2 변경 내용 및 A01~A11/D1-T01~13 수용 조건을 기준으로 설계 적절성과 구현 착수 조건을 독립적으로 판단하라. 기존 공통 엔진 재사용, durable intent 및 close 증거, 안정 lease/권한, master 권위 검증, strict/diagnostic policy, descriptor publication 및 동일 Run 재개를 포함하되 검토 범위를 이 항목에 한정하지 않는다. 실제 구현이 없는 기능을 실행 통과로 보고하지 않는다. D6 VERIFIED 및 기존 운영 게이트 유지, 실제 운영 DB/기존 쿠팡/데이터/API 변경 금지. 감사 범위·추가 요구·최종 판정은 감사자 독립 결정.
