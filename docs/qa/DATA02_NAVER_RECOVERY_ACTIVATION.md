# 네이버 복구 활성화 기록


## 2026-12-02 — 네이버 복구 수집 전용 활성화 / 사용자 승인 완료, PC 실행 대기
- 사용자 확인: NAVER_RECOVERY_HASH_OK, 신뢰·비공유·비동기화 저장소 유지, 동일 네이버 판매자 계정 및 추가 API 권한, 운영 API 호출 경합 방지, 기존 75개 응답 재사용 검증 조건. 네이버 52회(인증1/상품40/정책11), 쿠팡0회 단일 읽기 전용 복구 승인. 기존 승인 Run c034891ea3ea4404a7b8679444b07b90 한정. 추가 호출/자동 재시도/병렬 실행/marker 삭제 금지.
- 감사 조건에 따라 scripts/data02_followup.py의 RECOVERY_ENABLED=False→True 한 줄만 변경. 기존 기준 SHA256 0e946d161f27ad194807047ff1bfccc2ce0d15993536622424da5c2e720b4546 → 활성화 1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc. 감사 기준 14/14 및 CORE17/17 대조 일치, 변경 외 감사 파일13/13 불변; 기존 테스트 변경 없음. 감사 기준 manifest는 보존하고 활성화 manifest 별도 DATA_02_NAVER_RECOVERY_ACTIVATION_SHA256.json.
- Linux Python3.13.5 비특권 잠금 기준 시험 113/113 PASS(2.208초). 활성화 후 오프라인 검사 PASS: 한 줄 diff/hash, 실제 import 위치, CORE17/경계3, 네이버8종 및52회 제한, 필수 승인 플래그 누락 및 미승인 Run 거부, 기존 pilot/followup/local-review/export 차단, 승인된 복구 dispatch 모의 확인. 추가 소스 변조 차단 및 복원 후 재검사 PASS. 실제 API, 운영 DB, 인증정보, CompanyData 접근 없음. 기존 독립시험 및 CORE 전체는 이번 활성화에서 재실행하지 않음. 활성화 후 기존 잠금 전제 113개 시험은 반복 실행 대상 아님.
- 실제 수집 조건부 합격에 따른 제한 활성화이며 신규 독립 판정 아님. 사용자 PC 패치 반영/신규 검사/실제 실행/Git 상태 미확인. F08/F12/R01/R03 ZIP/D01 및 반출 FAIL 유지. 권한 변경 실효성, 실제 8종 수집 및 상품 전수 미보장.
- 다음: 활성화 패치 적용 → `python -B -X utf8 docs\qa\naver_recovery_activation_check.py` (NAVER_RECOVERY_ACTIVATION_OK 필수) → 승인된 `--naver-recovery c034891ea3ea4404a7b8679444b07b90 --qa04-reviewed --allow-live-read --confirm-private-storage --confirm-same-account` 단 1회. 401/403/429 재발 시 중단. 실패/중단 시 임의 재실행 금지. 비민감 터미널 상태/집계만 전달. 원본·인증·index·journal·구조보고서·ZIP 반출 금지.
