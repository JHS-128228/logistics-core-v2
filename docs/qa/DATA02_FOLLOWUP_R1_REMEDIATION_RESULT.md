# DATA-02 후속 수집기 R1 — F09~F11 제한 수정 결과
2026-12-01. 대상: QA-04 후속 수집기 감사(CONDITIONAL_PASS, 실제 수집 HOLD), 원본 감사 보고서 docs/qa/DATA02_FOLLOWUP_AUDIT/. 사용자가 세 결함 제한 수정 및 자체 검증만 승인. 실제 호출 미승인. Git 커밋/PC 최신 전체 상태 미확인.

## 변경 및 근거
- F09 MEDIUM: 수용. `Followup.get`, `claim_details`, `summary`. 정상 c_returns 응답을 기존 검증된 요청 event의 cancelType과 메모리에서 연결. 명시된 요청 유형이 RETURN이고 응답 receiptType이 존재하면 일치하는 경우에만 반품 단건 대상. 누락 필드는 명시적인 요청 유형에 근거. CANCEL은 단건 제외하되 철회 대상에 포함. 미확인·상충 ID는 제외하고 CLAIM_TYPE_UNVERIFIED 집계 및 limited 표시. 서로 다른 유형에 동일 ID 등장하면 모순 처리. 나중에 확보한 목록이 상충하면 그 이후 후보에서 제외; 이미 수행한 읽기 요청을 취소하는 기능은 아님. 원본 파일/기존 저널 변경 없음. 공식 근거: https://developers.coupang.com/ko/api/returns/return-cancellation-request-list-query ; https://developers-v1.coupangcorp.com/hc/ko/articles/360034562353 ; https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-receiptid?market=KR .
- F10 MEDIUM: 수용. `load_pilot`, `read_pilots`, `main`. 실제 API 호출 기록/저장 파일/적격 응답 구분. 각 채널 9개 적격(EMPTY 포함), 쿠팡 조회 10/실패1/인증0, 네이버 조회9/실패0/인증1 강제. 현재 승인 run의 각 route별 RECEIVED/EMPTY/FAILED 집계, HTTP_504 1건, BUDGET_EXHAUSTED와 limited 상태까지 일치해야 CLI inspection/실행 가능. 다른 run은 CLI에서 접근 전에 PILOT_NOT_APPROVED. 낮은 수준 함수는 독립 합성 fixture용으로 호출 가능; Python 소스를 직접 호출/수정하는 행위까지 막는 보안 경계는 아님. 실제 승인된 집계와 로컬 무결성의 일치 검사이며 원본의 외부 전송이나 실데이터 해시 업로드 불필요. 실제 현지 재확인 필요.
- F11 LOW: 수용. `coupang`, `_collect`, `summary`. 반복 nextToken 요청을 전송하지 않고 c_products REPEATED_CURSOR, DUPLICATE_SKIPPED 및 bounded_limit_observed=true 기록. 다른 업무 영역의 계획된 조회는 계속. 이후 채널 중단 사유가 없는 경우 index STOPPED/REPEATED_CURSOR; 더 강한 실제 중단이 발생하면 해당 사유를 index에 우선 보존, 반복 커서 사유는 summary에 남김. 전수 조회 판정 아님.

## 변경 범위
- scripts/data02_followup.py, 기존 tests/unit/test_data02_followup.py, 신규 tests/unit/test_data02_followup_r1.py. 기존 합성 fixture 1개에서 취소/반품의 동일 receiptId를 서로 다른 가상 ID 및 receiptType으로 정정(정상 전 route 시험의 기대값 불변). 이전 독립 시험 원본 모두 불변. prepare_data02.py, 26종 허용 목록, 22종 후속 범위, 채널별 60회/구역 예산, 인증 포함, 상태 변경 금지, 저장 경계, 중복 실행 방지, pilot 및 반출 잠금 불변. CORE 17/17 불변. 기존 기준 manifest 12/12 감사 원본과 일치, 현재 manifest 13개. 이전 감사 manifest 별도 보존.
- 변경 전 source: 93094e7c3f5cb3ee6c0dcd34ee07359d76f360fadb728273c0c4d931a6a8808c
- 변경 후 source: 7c137ecf1ea3db1294398c0c79bb4bac2c757816a9dbee8d64d11ca9e4df0428

## 실행 결과
- Linux Python 3.13.5 비특권 nobody, 실제 개발 시험 105/105(기존98+신규7). 최초 신규 fixture 시험에서 네이버 pageSize/페이지 제한의 합성 입력 오류 2건, fixture 정정 후 전체 통과. 제품 안전 검사 완화 없음.
- 후속 독립 원본 11/11 PASS, H02/H03/H07 포함. 기존 QA04 20/20, R1 9 정상/1 기존 B07 진단 오류(기존 취약한 외부 파일 읽기를 기대하나 차단됨), R2 10/10, WINFIX 4/4. 진단 시험 정상 실행은 해당 위험 해결 의미 아님. 전체 CORE 541 시험 미재실행(제품 변경 없음). 실제 API/DB/인증/CompanyData 접근 없음. 로그 DATA02_FOLLOWUP_R1_LINUX.txt. Windows 105 시험 및 엄격한 pilot 검사 미실시, 실제 사용자 PC/Git 상태 미확인.

## 다음 단계 및 잔존 위험
Windows 105개, --plan, --inspect-pilot 재확인 후 F09~F11 및 영향 범위 제한 독립 재검증. 별도 사용자 실행 승인 전 FOLLOWUP_ENABLED=False. 현지 소스 해시·저장소 조건·동일 계정·기존 운영과 호출 경합 확인 필요. 실제 조회 자료 구조/권한 및 수집 성공률 미확인. 기존 QA01~03/QA04 F01~F07/WINFIX 판정 유지. F08, R01, R03 ZIP, D01 및 외부 반출 FAIL 유지. 원본/저널/인증정보 업로드 금지. 새로운 감사 판정 전까지 실제 후속 수집 HOLD 유지.
