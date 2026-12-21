# DATA-02 후속 수집기 제한 독립검증 요청

## 목적 및 대상
- 최초 pilot의 검증된 원본 18개를 재사용하여 미수집 22종에 한정된 조회 수집기를 검증한다.
- 대상: scripts/data02_followup.py, scripts/prepare_data02.py(소진된 pilot 잠금), tests/unit/test_data02_followup.py, tests/unit/test_data02_pilot_activation.py(역사 계약의 활성화 mock), DATA_02_FOLLOWUP_PLAN.md, DATA_02_SOURCE_SHA256.json, DATA02_FOLLOWUP.diff 및 Linux 기록. 이전 감사 기준 및 pilot 활성화 기준 manifest 보존. Git commit 미확인.
- 기존 WINFIX 독립 PASS와 CORE 종결 유지; QA-04 로컬 수집 조건부 합격은 10회 pilot에 해당. 신규 60회 확대를 독립 합격으로 간주하지 않음.

## 요구사항
1. 26개 허용 route 불변, 실제 후속 허용 22개, 읽기 전용/인증만. 기존 pilot 재실행 및 구조 보고서/반출 차단. 실제 운영 DB/인증/CompanyData 접근 금지(감사 환경).
2. 채널별 60회(네이버 인증 포함), 쿠팡 9/16/35, 네이버 9/40/11, 구역별 미사용 예산 전용 금지, 실패 및 전송 전 거부의 카운트 정확성. HTTP 401/429 즉시 중단, 연속 실패 제한, 기존 크기·시간 제한 유지.
3. 기존 18개 원본/기록 무결성 재검증 및 불변, 실제 값 출력 금지, 동일 요청 및 실패의 자동 재시도 금지, 확인된 경로에서만 식별자 발견. 쿠팡 vendor 일치; 네이버 동일 계정은 사용자 확인(기존 index에는 계정 증명 없음).
4. 선행 ID 없음, 권한·응답 오류, 예산 도달, 빈 응답 및 중단 구분. 기존 안전 저장 방식 재사용, 신규 run 및 같은 pilot에서 exclusive marker. 중단 후 임의 재실행 금지.
5. 신규 FOLLOWUP_ENABLED=False. 실행 플래그와 별도 실제 사용자 승인 필요. 반출 FAIL/F08/R01/R03 ZIP/D01 미해결 유지. 전체 상품 전수, 모든 클레임 페이지/기간 확보 보장 아님.

## 자체 시험 및 알려진 제한
- Linux Python 3.13.5, 비특권 98/98(기존 82 + 신규 16), 합성 모의 22종 경로 및 구역별 최대 호출 소진 시험. 기존 독립시험 전체와 CORE 전체는 재실행하지 않음. Windows 실행, 실제 원본, 운영 API, 최신 PC/Git 미검증.
- 저장소 ACL/네이티브 경계는 기존 검증 코드 재사용하되 실제 PC의 새 경로에서 재확인 필요. exclusive marker는 같은 pilot에 한정되고 승인된 운영 프로그램 전체와의 동시 호출까지 방어하지 않는다. 부분 실패 후 원본이 있어도 자동 재수집하지 않음. 미호출 사유는 stdout 요약에 존재하며 별도 구조 보고서 파일 저장 없음. 과거 pilot 실패의 HTTP 오류 본문은 저장하지 않았으므로 코드 이상의 원인은 확인 불가할 수 있음.
- 새 후속 모드 및 60회 상한에 대한 독립 판정은 감사자가 결정한다. 범위는 위 항목으로 제한하지 않는다. 별도 실제 호출 승인 이전 잠금 유지. 실제 API/운영 DB/인증/CompanyData에 접근하지 않는다.

## Windows 사용자 제출 증거 추가 (2026-12-01)
- 개발 시험 98/98 PASS, 37.734초. FOLLOWUP_PLAN_ONLY, enabled=false, export_enabled=false, live_calls=0. 채널별/구역별 예산 및 22종 route 일치.
- PILOT_REUSE_VERIFIED: 양 채널 원본 각 9개, 쿠팡 조회기록 10개(HTTP_504 1), 네이버 조회기록 9개(실패 없음), 추가 호출 0 및 반출 파일 없음. 실제 구조 내용과 서버 오류 세부 원인 미확인. 네이버 동일 계정 확인은 별도 활성화 조건.
- 상세 사용자 제출 요약: docs/qa/DATA02_FOLLOWUP_WINDOWS_SUMMARY.txt. 위 원문 내 Windows 미검증 기술은 후보 제작 시점의 기록이며 현재 사용자 실행 증거로 갱신한다. 전체 Windows 시험 로그 및 PC 파일 해시는 미제출, 개발 측 직접 Windows 실행 아님. 개발 측 후보/기준 패치 manifest 실제 12개 해시 일치. 이번 회귀 시험 재실행 없음.
- 독립 감사자는 후속 수집 활성화 적합성을 별도로 판정하고 필요 조건, 결함 및 잔존 위험을 명시한다. 실제 원본/인증/운영 환경에 접근하지 않는다. 기존 반출 FAIL 및 F08 등 범위 외 미해결 유지.
