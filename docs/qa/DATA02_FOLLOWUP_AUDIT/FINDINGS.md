# 결함 등록부 — DATA-02 후속 수집기
대상 ZIP SHA256 ad20511549d6fc92d5afd3137c40bf5493feea45996919f87f7541d77da4f069

## QA04-F09 — 취소 접수번호를 반품 단건 조회에 사용
MEDIUM / OPEN / P1 / 실제 후속 수집 활성화 전 수정
- `scripts/data02_followup.py` `Followup.coupang()` 176~180, 200~202, `claim_details()` 204~213, `crows()` 117~118, `get()` 106~107. CANCEL과 RETURN의 응답을 한 배열로 합쳐 receiptId 추출. 첫 CANCEL 결과가 우선. 신규 rows에 요청 문맥이 보존되지 않는다.
- 공식 쿠팡 반품 단건 명세(공개): https://developers-v1.coupangcorp.com/hc/ko/articles/360034562353 : 취소 번호 지원하지 않음. 별도 철회 이력 조회(https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-receiptid?market=KR)는 취소(반품) 번호 허용.
- H03: CANCEL 목록 101~104, RETURN 목록 901, 모의 서버는 901만 단건 성공. 실제 대상 101,102,103 / 기대 901. 3회 잘못된 단건 요청, 유효한 반품 단건 원본 없음. 실제 외부 API 호출 없음. 현행 설계는 상한 내 표본 수집이지 전수는 아니나, 유효 ID가 있어도 잘못된 유형으로 cap을 소진하는 것은 결함. 취소 자료까지 철회 이력에서 제외할 이유는 없다.
- 수정: 수집 요청의 cancelType/응답 receiptType 근거로 RETURN 문맥만 c_return에 전달. 원본 변경 금지. 구분이 불가능하거나 상충하면 해당 후보 제외/상태 기록. H03 및 정상 취소/철회 ID 테스트, 22종/예산/중단 회귀.

## QA04-F10 — pilot 재사용의 적격 응답 수 미강제
MEDIUM / OPEN / P2 / 동일 수정 권고, 승인된 pilot 일치 확인 필수
- `data02_followup.py` `load_pilot()` 49~64, `read_pilots()` 286~294, `main()` inspect 분기. 파일 개수 9만 확인, `d.load_collection()`은 비정상 봉투나 업무 오류 원본을 적격 rows에서 제외한다.
- H02: 10회, HTTP_504 1, 원본 9개 중 잘못된 봉투 1개. journal/hash/상태 일관. `load_pilot()` 정상 반환, usable 8/요청 10/HTTP_504 1. 승인받은 기존 9개 적격 응답과 일치하지 않아야 한다. 이는 실제 원본 변조나 hash bypass가 아니다. `--inspect-pilot`은 실제 usable 숫자를 출력하므로 운영자가 차이를 확인 가능하지만 실행 시 자동 거부하지 않는다.
- 수정: 이번 특정 pilot 재사용 계약에 맞춰 각 채널 usable=9 및 승인된 집계/route 조건 검증; 다른 pilot을 사용할 경우 명시적 재승인. 적격과 진단용 원본 수 분리. 실제 과거 pilot의 외부 제공/해시 목록 전체 요구 금지; 현지 비민감 집계 확인으로 충분. H01/H02/H11 재검증.

## QA04-F11 — 반복 커서의 부분 조회 표시 누락
LOW / OPEN / P3 / 비차단
- `data02_followup.py` `coupang()` 185~190, `get()` 98~99, `summary()` 270~281. 반복 nextToken으로 동일 요청을 차단하지만 `limited` 플래그를 설정하지 않고 루프 종료.
- H07: 반복 LOOP, 동일 페이지 2회만 전송, 세 번째 요청 차단. index `SWEEP_FINISHED`, `bounded_limit_observed=false`; summary `EMPTY:2,DUPLICATE_SKIPPED:1`. 완료 보장 아님에도 페이지 중단 사유가 index에 남지 않는다. 중복 실제 전송은 없음.
- 수정: 중복 커서/페이지 중단 시 bounded_limit_observed 및 명확한 고정 사유(예: REPEATED_CURSOR) 기록/요약. 표본 수집에 전수 보장은 필요하지 않음. 기존 `limited` 재사용. H07.

## 기존 이력
F01~F07 VERIFIED 유지, F08 MEDIUM OPEN(로컬 보고서 ACL; 현재 CLI 명시 잠금으로 비차단, 해결 아님). R03 ZIP 발행 경합 및 R01 소수 동일 치환 진단 재현. D01 전체 실제 스키마 미확정. Windows WINFIX PASS 유지, 신규 실제 경로 현지 확인 필요. 기존 QA01~03 종결 유지. 신규 CRITICAL/HIGH 없음.
