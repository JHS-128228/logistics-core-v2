# DATA-02 네이버 복구 옵션 제한 독립검증 요청
2026-12-02. 개발 범위 승인: 기존 후속 수집 코드 재사용, 네이버 미확보 8종, 인증1/상품40/정책11 총52회, 쿠팡0회. 실제 실행 별도 승인 대기.

## 검증 대상 및 계약
- `scripts/data02_followup.py`의 `Followup.naver_products_and_policy`, `NaverRecovery`, `recovery_prior`, `run_recovery`, `main` 및 잠금 설정. 새 수집기 파일/DB/transport/route 변경 없음. 기준 활성화 소스 SHA256 f086985bd1ce7be8912b6bd7cd533da39938e3e26896d4a5ea3558834d0f98d6. 이전 감사 및 활성화 manifest 보존; 신규 manifest `docs/logic/domain/DATA_02_NAVER_RECOVERY_SHA256.json`. Git 커밋 미확인.
- 최초 및 후속 실행의 승인 소진. 기존 pilot, 양 채널 followup, local-review, export 및 새 recovery 잠금. 이전 후속 marker와 승인된 두 Run의 로컬 index/journal/hash/응답 집계 검증 후 기존 네이버 정상 응답 11개 재사용. 쿠팡 64개 포함 원본 75개 보존; 정상/빈 응답과 c_history 진단 3개 구분. 기존 권한 실패 3개는 정확한 HTTP_403이어야 재사용 승인 계약 충족; 실제 개별 상태 미확인, 불일치 시 차단. 성공 요청 중복 금지. 새 recovery marker는 기존 marker와 별도이며 배타적 생성, 실패/중단 후 임의 삭제 또는 재실행 금지.
- 신규 네이버 토큰 발급 1회, 기존 8 route만 허용, 주문/쿠팡/부수효과 있는 GET/상태변경/운영 DB/반출 금지. 상품40, 정책11, 합계52. 401/403/429 즉시 중단, 기존 연속 오류/용량/시간 제한 유지. 선행 ID 부족 시 미조회. 모든 상품 전수 보장 아님. 기존 동일 계정 및 비공유·비동기화 경로·운영 API 경합 방지 확인은 사용자 책임, 계정 자동 대조 미지원. 사전 점검은 양 채널 기존 경로 및 인증파일 메타데이터도 확인하되 쿠팡 인증 내용은 읽지 않음.
- 개발 시험 Linux 113/113(기존105+신규8, 비특권 nobody, Python3.13.5), 기존 활성화 manifest 불변12/12 및 CORE17/17 일치. 기존 제품/시험 파일은 수정하지 않음. 신규 시험 최초 fixture에서 c_history 3개 연속으로 중단하는 입력 오류를 수정(실제 성공 응답과 교차하는 순서). 이후 전 시험 PASS. 실제 API/DB/CompanyData/인증 접근 없음. Windows 및 현지 원본 확인 미실시. 기존 독립시험 전체 재실행 없음. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지.

## 요청
변경된 실행 경로 및 위험에 한해 원본 보존/재사용, 권한 재실패 중단, 예산과 route 제한, 기존 모드 및 반출 잠금, 일회성 marker/부분 실패/실행 승인 조건을 독립 확인한다. 위 항목은 범위를 제한하지 않는다. 독립 시험과 최종 판정은 감사자가 결정한다. 실제 운영 API, DB, 인증정보, CompanyData에 접근하지 않는다. 현지 결과가 제출되면 함께 검토한다. 기존 CORE 전체 재감사 요청 아님.


## Windows 결과 추가 (2026-12-02)
- 사용자 제출 113/113 PASS(73.560초), NAVER_RECOVERY_PLAN_ONLY 8종, 인증1/상품40/정책11=52회, 쿠팡0회, enabled=false, export_enabled=false, live_calls=0. NAVER_RECOVERY_PRIOR_VERIFIED 75개 검증, 네이버 적격11개, live_calls=0, export_created=false. 후보 recovery_prior의 HTTP_403 조건을 통과한 것으로 판단하되 개별 원본은 미열람. 위 본문의 Windows 미실시 상태는 이 항목으로 갱신한다.
- 증거: docs/qa/DATA02_NAVER_RECOVERY_WINDOWS_SUMMARY.txt. PC 전체 해시/Git/상세 로그 미확인. 추가 권한의 실제 조회 성공 미검증. 이번 문서 갱신에서 재시험 또는 API 호출 없음. 기존 잠금 유지. 독립 판정과 추가 실행 조건은 감사자가 결정한다.
