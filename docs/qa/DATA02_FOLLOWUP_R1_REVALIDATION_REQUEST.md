# DATA-02 후속 수집기 R1 제한 독립 재검증 요청
대상: F09~F11 수정 후보. scripts/data02_followup.py SHA256 7c137ecf1ea3db1294398c0c79bb4bac2c757816a9dbee8d64d11ca9e4df0428. 기준 감사 원본 docs/qa/DATA02_FOLLOWUP_AUDIT/. 이전/현재 manifest DATA_02_FOLLOWUP_AUDITED_SHA256.json / DATA_02_SOURCE_SHA256.json. Git 커밋 미확인.

자료: PROJECT_STATUS.md, DATA_02_FOLLOWUP_PLAN.md, DATA02_FOLLOWUP_R1_REMEDIATION_RESULT.md, DATA02_FOLLOWUP_R1.diff, DATA02_FOLLOWUP_R1_LINUX.txt 및 DATA02_FOLLOWUP_R1_WINDOWS_SUMMARY.txt(Windows 사용자 제출 기록).

개발 측 결과: 105/105 Linux 개발 시험, 독립 원본 11/11 개발 측 재실행. 기존 독립 회귀 20/20, 9 정상+1 기지 B07 오류, 10/10, 4/4. Windows 개발 시험 105/105 PASS(49.180초, 사용자 제출), FOLLOWUP_PLAN_ONLY 및 PILOT_REUSE_VERIFIED 확인(쿠팡 9/10/HTTP_504 1건, 네이버 9/9/실패 없음). Windows 직접 실행 및 PC 전체 소스 해시/Git/개별 시험 로그 미확인. 수집 및 반출 잠금 유지. 변경 scope: F09 접수번호 분리 및 상충 제외, F10 적격 수/승인 run·집계 강제, F11 반복 커서 부분 표시. 기존 시험의 정상 fixture 1개만 정정; 기대값 유지. 신규 7개. 

F09~F11의 개별 판정, 회귀 및 신규 결함, 실제 후속 원본 수집 활성화 적합성과 잔여 조건을 독립 판단할 것. 특히 승인된 18개 적격 응답과 정확한 집계, 잘못된 유형/상충 ID, 반복 커서 및 실제 중단 우선순위, CLI 접근 경계, 60회 및 구역 제한, 원본 보존, 잠금 불변을 확인. 시험 및 결론은 감사자가 독립 결정. 실제 API, CompanyData, 인증정보 및 운영 DB 접근 금지. 기존 CORE 전체 감사 아님. F08/R01/R03 ZIP/D01과 외부 반출 FAIL은 미해결로 분리.
