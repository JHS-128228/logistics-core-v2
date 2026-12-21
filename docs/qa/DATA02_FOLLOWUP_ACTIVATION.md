# DATA-02 후속 수집 전용 활성화 — 2026-12-02

## 기준 및 승인
- QA-04 R1 후속 독립 재검증 F09~F11 PASS, 실제 원본 후속 수집 CONDITIONAL_PASS. 원본 수집 외 반출 FAIL 유지.
- 사용자 제출 FOLLOWUP_R1_HASH_OK(13개 감사, 17개 CORE, 3개 경계 import) 및 Windows 105/105와 PILOT_REUSE_VERIFIED(18개) 확인. 사용자 명시 승인: 저장소 신뢰·비공유·비동기화, 동일 계정, 호출 경합 방지, F12 비차단 위험 수용 및 후속 수정 유보, 쿠팡·네이버 각각 최대 60회(인증 포함) 단일 수집.
- 감사 조건에 따른 활성화 diff는 `FOLLOWUP_ENABLED = False` → `True` 한 줄. 감사 기준 SHA-256 `7c137ecf1ea3db1294398c0c79bb4bac2c757816a9dbee8d64d11ca9e4df0428`; 활성화 SHA-256 `f086985bd1ce7be8912b6bd7cd533da39938e3e26896d4a5ea3558834d0f98d6`. 기존 감사 manifest 및 검사 원본 보존. 활성화 manifest 별도 제공.
- 기존 22종 및 채널별 60회(네이버 인증 포함), 구역별 9/16/35, 9/40/11, 승인 pilot 및 vendor 검증, exclusive marker 유지. 최초 수집 LIVE_ENABLED=False, EXPORT_ENABLED=False, local-review 차단. 운영 DB 변경과 상태 변경 API 금지.

## 검증 및 사용
- Linux Python 3.13.5, 비특권: 기준 잠금 상태 기존 105/105 PASS. 활성화 후 오프라인 신규 검사 정상, 합성 변조 차단 확인. 검사에서 실제 수집 진입점을 mock 처리하며 승인 플래그·다른 pilot·기존 수집·보고서·반출 차단 확인. 실제 API/운영 DB/CompanyData/인증정보 접근 없음. CORE 전체 및 기존 독립 시험 재실행 없음. Windows 활성화 검사 및 실제 실행 미실시.
- `docs/qa/followup_r1_hash_check.py`와 기존 단위 시험은 감사 당시 기준 잠금 상태의 증거로 보존했다. 활성화 후 이전 hash check를 재실행하면 소스 해시 불일치는 정상이다. 기존 시험 중 `test_prior_gate_and_followup_locked_before_access`도 잠금 상태 전제이므로 활성화 후 무조건 105개 PASS라고 보고하지 않는다.
- PC 패치 반영 후 `python -B -X utf8 docs\qa\followup_activation_check.py` 실행. FOLLOWUP_ACTIVATION_OK 필수. 활성화 코드의 바이트를 한 줄만 역변환한 해시와 감사 기준 해시를 비교하며 다른 12개 감사 파일 및 CORE 17개를 대조한다. 새 검사 도구는 개발 측 보조 검사이며 신규 독립감사 PASS를 의미하지 않는다.
- 검사 정상 및 승인 조건 유지 시 다음 명령 단 1회:
  `python -B -X utf8 scripts\data02_followup.py --collect-followup f16bfb45fd784a9a9cb1f57f31698c03 --qa04-reviewed --allow-live-read --confirm-private-storage --confirm-same-account`
- 실패/중단/완료 시에도 자동 또는 수동 재실행, 병렬 실행, marker 삭제 금지. 터미널의 고정 상태 및 집계만 전달. 실제 원본·journal/index·구조보고서·실제 유래 합성 ZIP·인증정보 금지. F08/R01/R03 ZIP/D01 및 F12 후속 관리. 실제 22종 성공 및 전수 수집 보장 아님.
