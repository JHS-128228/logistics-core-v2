# DATA-02 후속 수집기 R1 제한 독립 재검증

## 판정
- F09~F11 수정 범위 PASS, 모두 VERIFIED. 신규 회귀/착수 차단 결함 미발견.
- 실제 후속 원본 수집 CONDITIONAL_PASS: 현지 해시/계정/저장 환경/경합 확인, 별도 사용자 승인, 활성화 diff 확인 전에는 잠금 유지.
- 신규 확인 F12 LOW OPEN, 기존 버전에도 존재. 비차단, 사용자 위험 수용/후속 처리 가능.
- F08 및 기존 반출 위험 유지. 외부 반출 FAIL. QA01~03, QA04 F01~F07, WINFIX 기존 판정 유지.

## 대상 및 범위
ZIP logistics_core_project (2).zip SHA256 d43d733fd2894f702bbde086a3049aad38741079deb7f3720fb945e7d2d5e335. 이전 ZIP SHA256 ad20511549d6fc92d5afd3137c40bf5493feea45996919f87f7541d77da4f069. CRC 정상. .venv/.git/캐시/egg-info 제외 파일 424→449, 5 변경/25 추가/0 삭제. 관련 소스/시험/문서만 추출 419→444, 검사 후 전부 일치. 현재 manifest 13/13, 이전 12/12 일치. CORE 17/17 동일. 실제 변경 source diff와 제출 diff 동일. 기존 QA04, R1, 후속 독립 원본 일치. `data02_followup.py` SHA256 7c137ecf1ea3db1294398c0c79bb4bac2c757816a9dbee8d64d11ca9e4df0428. Git/현지 전체 동일성 미검증.

검토: PROJECT_STATUS, R1 요청/수정 결과/Linux 및 Windows 증거/diff, FOLLOWUP_PLAN, 현행/이전 manifest, 이전 독립 감사 보고서, 변경된 실행/테스트 코드 및 상속 Collection 계약. CORE 전체 재실행 불필요(변경 없음). 공식 쿠팡 공개 문서만 별도 확인. 실제 API, 운영 DB, CompanyData, 인증정보 접근 없음. 감사 대상 소스 변경 없음.

## F09~F11
- F09: get() 129~134에서 검증된 요청의 cancelType 보존, claim_details() 242~266에서 RETURN만 단건 조회, CANCEL/RETURN 철회 조회, 명시적 모순 제외. H03 및 I01/I02 통과. 공식 receiptType RETURN/CANCEL 및 단건 취소번호 제외 규칙 일치. 나중에 관측한 충돌은 이미 완료된 요청을 소급 취소할 수 없음; 추가 대상에서는 제외됨. F12 별도 확인.
- F10: load_pilot() 55~88, read_pilots() 340~349, main() 394~407. 적격 rows=9씩, 쿠팡 조회10/인증0/실패1, 네이버 조회9/인증1/실패0. 승인 run에 route별 집계/HTTP_504/STOPPED/BUDGET_EXHAUSTED/limited=true 요구. H01/H02/H11, I03/I06 및 신규 개발 7개 통과. 잘못된 run은 CLI에서 저장소 접근 전 차단. 로컬 해시 검증 및 승인 집계 일치 검사이며 과거 실제 원본의 독립 암호학적 인증 아님. Python 내부 함수 직접 호출/수정까지 차단하는 보안 경계 아님.
- F11: coupang() 218~228, _collect() 188~195, summary() 317~337. 반복 토큰 전송 금지/limited/REPEATED_CURSOR/중복 생략 기록. H07, I04/I05 통과. 두 토큰 순환 및 이후 429에서 실제 오류 우선 보존, 다른 영역 조회 가능. 전수 수집 의미 아님.

## 신규 확인 F12
LOW / OPEN / P3 / 비차단. `claim_details()` 255~261에서 이미 수집한 기간별 철회 목록의 cancelId를 단건 조회 후보에서 제외하지 않음. I07 모의 응답에서 71은 철회 목록과 반품 목록에 동시 존재, 72는 정상 반품. 실제 단건 요청 71(400),72, 기대 72만. 수정 전 비교도 동일. 실제 API 호출 없음. 공식 단건 명세는 철회된 접수번호 추가 조회를 하지 않도록 명시. 수집 시점 차이 또는 불일치에서만 발생할 수 있고, 관측 시험은 추가 실패 1회/정상 표본은 확보됨. 여러 건 겹치면 표본 한도 소진 가능. 기존 범위/시간차 위험으로 F09와 분리. 권고: 이미 확인된 철회 cancelId는 c_return 대상에서만 제외하고 철회 이력 조회에는 유지. 새로운 모듈 불필요. 제한 수집 전 필수 수정은 요구하지 않음. 실제 자료에서 철회 중복/오류 다수 관측 시 우선 처리. 사용자 승인으로 DEFERRED 가능; 자동 해결 판정 아님.

## 시험 및 기존 안전장치
Linux Python 3.13.5, nobody, -S, PYTHONDONTWRITEBYTECODE=1. 개발 105/105, 기존 후속 11/11, QA04 20/20, QA04-R1 9 정상 1 B07 기지 오류, QA04-R2 10/10, WINFIX 4/4, 신규 6/7. 총 167, 정상 종료 165, 실패1(F12), 오류1(B07 방어 성공). 기존 위험 진단 통과는 안전성 증명 아님. 수정 전 I07 실패 1건 별도. 기존 22종/60회(네이버 인증 포함)/구역 한도, 401/429, 3회 연속 실패, 중복/marker, 원본 보존, 저장 경계와 모든 잠금 유지. `--plan` 직접 실행 일치. Windows 105개 및 엄격 pilot 18개 결과는 사용자 요약으로 확인, 직접 Windows/실제 원본 검증 아님. 이전 WINFIX 경계가 그대로이므로 전면 Windows 재시험 의무화하지 않음.

## 실행 전 조건
현지 승인 후보 13개 기준 파일 및 실제 import CORE 경계 해시 확인; 신뢰된 비공유·비동기화 저장 환경 유지; 현재 쿠팡 vendor 일치 및 네이버 동일 계정; 승인 pilot 엄격 검사 통과(현지 사용자 제출 집계 확인됨), 다른 작업/운영 프로그램과 호출 경합 방지; 최초 단일 후속 실행 사용자 승인; 승인된 소스의 FOLLOWUP_ENABLED만 True로 변경한 diff/해시 확인, LIVE_ENABLED=False/EXPORT_ENABLED=False/local-review 차단 유지. 60/60 및 영역별 상한, 자동 재실행/병렬 실행/marker 임의 삭제 금지. 실행 후 비민감 상태·집계만 검토, 추가 호출 전 별도 결정. F12는 비차단; 선택적 보완이나 위험 수용 기록. 실제 22종 성공/전수 수집 보장 아님.

## 잔존 위험
F08 MEDIUM OPEN(local-review 차단 유지); R03 ZIP 발행 경합, R01 소수 치환 및 구조 재식별, D01 실제 응답 스키마 미확정, 모두 외부 반출 전 별도 검증. 실제 API 인증/권한/응답/계정 전체 호출량, 실제 Windows ACL/환경, 사용자 PC 최신 Git 직접 미검증. 과거 실제 pilot 원본 제공 불필요. 기존 QA01~03 R/D/T/V/CAN 게이트 유지. DATA-02C 공개/독립 합성 분석 가능; 승인 후 로컬 분석, 실제 유래 합성 자료 외부 분석은 반출 승인 이후.

## 공식 명세(공개, 확인 2026-12-01)
- https://developers.coupang.com/ko/api/returns/return-cancellation-request-list-query : receiptId Number, receiptType RETURN/CANCEL.
- https://developers-v1.coupangcorp.com/hc/ko/articles/360034562353 : 취소번호 미지원 및 철회된 접수번호 추가 조회 제한.
- https://developers.coupang.com/ko/api/returns/query-one-return-request : 철회된 접수번호 재조회 제한.
- https://developers.coupang.com/ko/api/returns/query-return-return-withdrawal-history-by-date-range : cancelId 반품 접수번호.
- https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-receiptid : 취소/반품 접수번호, 최대 50개 숫자.

판정 및 범위 결정은 독립 감사자 판단. F12 LOW 비차단 분류 및 Windows 요약의 제한적 인정은 명시적 사용자 결정을 대체하지 않음. 최종 실행/위험 수용은 사용자 결정.
