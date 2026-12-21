# DATA-02 네이버 복구 옵션 독립감사 개발 검토 (2026-12-02)

## 판정 및 결정
- 독립감사 변경 범위 PASS, 실제 네이버 복구 수집 CONDITIONAL_PASS, 외부 반출 FAIL 유지. 신규 확인 결함 없음. 개발 측 수용. 추가 필수 제품 수정/전체 재감사 불필요.
- 감사 대상 전체 ZIP SHA256 d5db89c34b10d930401fb2d95e9ff7c46cbdf5f1fca7f0aac4c0451f7be34bab (감사 보고서 기재; 해당 전체 ZIP 개발 측 미보유).
- 기존 보유 프로젝트와 패치에서 감사 SHA256에 일치하는 파일만 선별하여 격리 재구성. 신규 manifest 14/14 및 감사 source_sha256.txt 일치, CORE 17/17 일치. 후보 data02_followup.py SHA256 0e946d161f27ad194807047ff1bfccc2ce0d15993536622424da5c2e720b4546.
- 독립 시험 총 145/146 (개발113, H11, I6/7, W4, J11). F12 기존 I07 실패 1건; 신규 실패 없음. Windows 자체 113/113 및 원본75/네이버 적격11 검증은 사용자 제출 결과.
- 개발 측 Python 3.13.5 비특권 nobody, -S, 모의 전송으로 원본 J 시험 11/11 재실행(1.842초), 기존 I 시험 6/7 재실행(0.245초). I07에서 합성 철회번호 71이 상세조회에 포함되는 기존 F12 재현. 쿠팡 호출 금지인 이번 복구 범위에 비차단, 기존 사용자 유보 결정 유지. 기존 개발113개 등 다른 시험은 이번에 재실행하지 않음.
- F01~F07/F09~F11 및 WINFIX 기존 판정 유지. F08 OPEN MEDIUM, R01 재식별, R03 ZIP 경합, D01 실제 응답 구조/필요 필드 미확인 유지. local-review 및 외부 반출 금지.

## 실행 조건
1. 현지 `python -B -X utf8 docs\qa\naver_recovery_hash_check.py` → NAVER_RECOVERY_HASH_OK(14/17/3). 개발 측 동일 격리본에서 정상/변조 차단 확인; Windows 미실행.
2. 동일 신뢰 경계/비공유/비동기화 저장소, WINFIX 조건, 동일 네이버 판매자 계정 및 권한 추가 현지 확인, 운영 API 경합 방지. 기존 --inspect-recovery c034891ea3ea4404a7b8679444b07b90 --confirm-private-storage 정상 결과 유지. 변경/의심 시 재검사.
3. 사용자 별도 단일 실행 승인. 별도 활성화 패치에서 RECOVERY_ENABLED=False→True만 변경, diff/hash 확인. FOLLOWUP_ENABLED/LIVE_ENABLED/EXPORT_ENABLED=False 및 local-review 차단 유지.
4. 인증1/상품40/정책11 합계52회 이하, 쿠팡0, 네이버 주문 재조회 없음, 승인된 8종 이외 조회 금지. 401/403/429 즉시 종료. marker 삭제/자동 재시도/병렬/승인 없는 재실행 금지. 실패시 자료 보존, 비민감 집계만 검토.
5. 실제 원본/인증/index/journal/구조 보고서/합성 ZIP 외부 반출 금지. 8종 성공 및 전수 확보 보장 없음.

## 변경 및 미검증
이번 패치는 상태/검토 문서, 감사 원본 12개, 재실행 로그 및 기존 해시 확인 도구 기반 신규 오프라인 검사만 포함. 제품/기존 시험/manifest/잠금 변경 없음. 실제 API/DB/CompanyData/인증 접근 없음. 현지 해시 도구 실행, Git 상태, 실제 권한 적용 및 계정 동일성, Windows 직접 실행, 실제 원본 내용 미확인. 원본 감사 자료는 수정 없이 보존. 독립감사자의 판정은 첨부 AUDIT_REPORT.md/VERDICT.md 참조.
