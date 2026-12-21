# QA-01 개발 측 결함 검토 및 수정 계획

- 기준: 2026-11-30, logistics_core_project.zip, 0.1.0, SHA-256 `95cb5592c305bba66883ee90b8b72b9f1195c28080af616058599d45e47baf1d`. 감사 판정과 동일 ZIP 해시 확인. Git 및 ZIP 생성 후 PC 변경 미확인.
- 감사 원본: QA01_AUDIT_PACKAGE.zip의 QA01_VERDICT.md, QA01_FINDINGS.md, QA01_TEST_RESULT.md 및 독립 테스트. 독립 감사 판정 FAIL 유지.
- 개발 측 재현: Linux Python 3.13.5, ZIP에서 src와 tests의 Python 파일만 임시 디렉터리에 추출, 감사 테스트는 별도 qa 폴더. 기존 198 PASS (0.199초), 독립 38 중 25 PASS/12 FAIL/1 ERROR (0.079초), 감사와 동일 실패 목록. 실제 API·운영 DB·CompanyData 접근 없음. 감사 테스트 재실행은 새로운 독립 판정이 아니다.
- 상태: QA-01 수정 대기. CORE-06 구현 차단. 이번 변경은 문서만이며 수정 코드 및 수정 후 테스트 미실시.

## 1. 현재 결함: 모두 수정 권장

| ID | 심각도 | 수정 방향 및 계약 | 재현 테스트 |
|---|---|---|---|
| F01 | HIGH | retry.py: 작업 성공과 기록 성공을 분리. 결과 또는 안전한 참조를 보존하고 기록 실패면 후속 업무 중단; API 재호출 금지. 인증 비밀값 로그/표현 금지. | R08, F18, 빈 bytes/None, 저장/로그 복합 실패 |
| F02 | HIGH | retry.py/errors.py: DB 실패는 미반영/rollback 증거가 있는 경우만 재실행 가능; 잘못된 내부 ErrorFacts 등 반영 불확실이면 COMMIT_CHECK_REQUIRED. 실제 DB 트랜잭션/rollback 증거 계약은 CORE-06 설계에서 확정. | R04, R03, 잘못된/충돌 사실, commit 후 예외/기록 실패 |
| F03 | HIGH | retry.py: 실행된 시도의 증거 보존 후 제어 오류 경계를 명시하고 안전 상태 반환. 취소·시간·대기·지터·UTC·기록 함수 장애 검사. KeyboardInterrupt/SystemExit 정책 유지. | R09 및 제어 함수 장애 전후, 인증 분기 |
| F04 | HIGH | raw_store.py/errors.py/retry.py: 미게시/확인 게시/게시 불확실을 구분. 최초 원인, 대상 참조, 정리 오류를 분리; 불확실 게시의 자동 재실행 금지. | F04,F20,F03,F10 및 복합 장애 |
| F05 | MEDIUM | event_log.py: 오류 코드에서 한국어 원인과 안전한 다음 조치 표시. 확인되지 않은 원인은 미확인으로 표시. | F12 및 저장 실패 유형별 |
| F06 | MEDIUM | retry.py/event_log.py: 최초 인증과 갱신 문맥 및 부모 참조 구분. 인증/갱신 요청 식별자 충돌 방지 계약; 실제 Adapter 연동은 해당 단계 검증. | F13, 갱신 성공/실패/예산/기록 |
| F07 | MEDIUM | event_log.py: 마지막 I/O 코드와 종료 이유/횟수/안전 상태를 별도로 보존. 기존 공개 코드 호환성을 검토. | F14, 최대 횟수/기한/취소/불확실 기록 |

수정 순서 제안: QA-01-R1(F01~F03), R2(F04), R3(F05~F07). 기능별 재현과 회귀를 실행하고 단일 수정 기준 ZIP을 확정하여 Windows 및 독립 재검증. 기존 정책 횟수, 외부 변경 1회, 식별번호, 개인정보 자동 판별/마스킹 제외, 신규 엔진 독립 사용, 3종 로그 원칙 유지. 현재 실제 주문 자료 불필요. 기존 프로그램 변경·이전·통합 없음.

## 2. 후속 위험의 검증 게이트

현재 감사에서 재현된 4개 강화 테스트는 유보된 단계 책임으로 분류됐다. 현 단계에 무조건 기능을 추가하지 않는다. 아래 게이트를 충족하지 않으면 해당 기능의 운영 연동을 금지한다. 기한은 개발 단계 기준이며 날짜 추정 없음.

| ID | 내용 | 완료 및 차단 기준 |
|---|---|---|
| R01 | 동일 시도 다른 확장자 동시 게시 | CORE-06 고유성 계약, CORE-07 동시 게시 실험, CORE-09 영속 번호/중단 복구 확정; 실제 API 저장 전 해결 |
| R02 | 동일 로그 사건 중복 기록 | CORE-09 종료 전 단일 기록 소유권·사건 ID·복구 대사 검증; 운영 전 필수 |
| R03 | 디렉터리 교체 경합으로 root 밖 게시 | CORE-06 DB I/O 전에 안전 경로 계약, CORE-07 파일/로그 경합 및 Windows junction/권한 검증; CORE-09 복구 검증, 실제 운영 데이터 쓰기 전 차단 |
| R04 | 다른 스레드의 중첩 재시도 | CORE-07 종료 전 실행 토큰·공유 예산 동시성 검사, 실제 Adapter 개발/연결 전 호출 소유권 및 실제 호출수 검증 |

## 3. 설계 위험/개선의 처리 계획

| ID | 처리 |
|---|---|
| D01 | Adapter 구현 전 응답별 원본 보존·저장 실패 시 다음 호출 차단 계약/합성 테스트. 실제 응답 검증 및 자료 요청 선행. |
| D02 | CORE-06 구현 전 TEST/LIVE 물리 경계 및 DB 안전 경로 계약 확정. Windows ACL은 실제 운영 데이터 사용 전 검증. |
| D03 | CORE-06 구현 전 DB operation ID 및 Audit Trail 동일 트랜잭션 계약 확정. |
| D04 | Adapter 최초 응답 처리 성능 검증 시 실제 자료 기반 크기/메모리 측정. 근거 없이 해시 검사 삭제 금지. |
| D05 | CORE-01~05 수정 시 채널 목록 중복을 검토; 새 채널 추가 전 단일 등록 계약과 합성 테스트. |
| D06 | 수정 시 private helper 의존성 검토; 변경 범위 증가 시 CORE-07 전 소규모 공통 파일 헬퍼 검토. |
| D07 | QA-01 재검증용 ZIP에서 .venv, 캐시, egg-info 제외; Python 지원 범위 명시 및 깨끗한 설치 테스트. |
| D08 | QA-01 수정 문서에서 과거 통합/이전 및 로그 경로 문구를 최신 정책으로 정정. |
| D09 | Adapter 구현 전 timeout 및 실제 HTTP 호출 수/숨은 retry 계약 및 모의 transport 검증. |

위는 개발 측 제안이며, 감사 판정이나 요구사항을 임의 변경하지 않는다. D04~06은 실측/영향에 따라 간소하게 처리. 자료 미확보 V01~06/V07-B 및 실제 보존/ACL 게이트 유지. 후속 단계에서 요구 근거를 반드시 요청하고 검증 전 구현 금지.

## 4. 재검증 및 CORE-06 착수 조건

- 동일 기준의 기존 198개와 감사 독립 38개를 재실행하며, 변경된 계약에 필요한 추가 테스트 작성. 독립 원본 테스트는 보존한다. F14 등의 구조화 오류 필드 검사 변경은 감사 측이 근거를 검토한다. 후속 강화 테스트 4개가 남으면 실패 그대로 보고하고 명시적 게이트로 추적하며 전부 PASS라고 표현하지 않는다.
- 수정 ZIP/소스 SHA-256과 가능하면 Git 커밋 고정. Windows 3.12.10 격리 환경 회귀 및 관련 경계 테스트, 실패/스킵 기록. 운영 API/DB/CompanyData 사용 금지(합성 TEST 및 합성 LIVE 트리만).
- F01~F07 해결 확인, CORE-06 DB 결과/트랜잭션/rollback/commit 대사/Audit Trail/안전 경로/식별자 계약 확정, 독립 재검증 판정 및 사용자 결정 이후 CORE-06 구현 착수. 설계/테스트 계획만 병행 가능.
- 현재 코드 수정 없음. 개발 측 재현은 독립 재검증 아님. 실제 운영 안전성 입증 및 배포 승인 없음.

## 5. R1 진행 결과 (2026-11-30)
F01~F03 수정 및 Linux 자체 테스트 완료. 211 PASS, 감사 원본 29/38 PASS. Windows/독립 재검증 대기. F04~F07, 후속 게이트 유지. QA01_R1_RESULT.md 참조.


## 6. R2 진행 결과 (2026-11-30)
- R1 Windows 211 PASS 사용자 보고. R2 F04 수정: 불확실 게시 시 BLOCKED, 최초 오류/정리 오류 분리, 기대 대상과 확인된 원본 분리. 신규 10개, 전체 221 PASS; 감사 원본 31/38 PASS, 7 FAIL. F04/F20 PASS, F03/F10 정상 유지. F05~07 및 R01~04 미해결. 상세 QA01_R2_RESULT.md 참조. Windows R2와 독립 재검증 대기. 모든 기존 게이트 유지.

## 7. R3 진행 결과 (2026-11-30)
R2 Windows 221 PASS 사용자 보고. F05~F07 수정 수용. 전체 Linux 236 PASS; 감사 원본 34/38 PASS, 남은 4 FAIL은 R01~R04. 모든 기존 차단 및 후속 게이트 유지. QA01_R3_RESULT.md 참조. R3 Windows 및 R4/R5 대기.

## 8. R4 진행 결과
R3 Windows 236 PASS 사용자 보고. 재구성 기준 236 PASS 및 독립 원본 34 PASS/4 FAIL 재실행. 임시 원본/로그 통합 probe PASS. R4 Windows 동일성 및 통합 검사, 최신 안전 ZIP, CORE-06 선행 계약 승인 및 독립 재검증 대기. 후속 위험 R01~R04 재현 상태 유지. 상세 QA01_R4_RESULT.md 참조.

## 2026-11-30 — QA-01-R4 Windows 통합 검증 완료
- 사용자 제공 실행: `python scripts\qa01_r4_check.py`, Windows Python 3.12.10, `R4_INTEGRATION_VERIFIED`, `source_match=true`, `source_files_checked=22`. 검사 대상 22개만 기준 해시와 일치하며 전체 PC ZIP/Git 동일성은 아직 미확인.
- 양 채널 합성 raw: stored/collision_blocked/retry_verified/cleanup 모두 true; 경로 UTF-16 단위 naver 158, coupang 160. 로그: work_view/raw_reference/collision_blocked/retry_verified/sequence_verified/uncertain_append_blocked/cleanup 모두 true; 경로 138.
- 사용자 출력 기준 API 호출, 운영 DB 접근, 운영 CompanyData 접근 각각 0. 기존 Windows 236 PASS(12.450s)와 함께 R4 PC 통합 확인 통과. 실제 운영 데이터 및 전체 ACL/경합 검증은 아님.
- 이번 갱신은 R4 제공 문서를 기반으로 사용자 실행 결과만 추가. 제품 코드/테스트 변경 및 추가 테스트 실행 없음. PC 문서 반영 미확인.
- R5 준비: 최신 안전 ZIP 및 SHA-256 확정, 깨끗한 설치 검증(D07), CORE-06 선행 계약 사용자 검토 및 독립 검토. F01~F07 개발 측 수정 검증 완료, R01~R04 기존 재현 실패와 단계별 차단 유지. 독립감사 FAIL은 독립 재검증 판정 전까지 유지, CORE-06 구현 착수 차단.


## 2026-11-30 — QA-01 F08/F09 통합 수정 (FIXED_UNVERIFIED)
- 사용자 수정 승인. 감사 manifest의 제품/테스트/스크립트 Python 23개 일치한 재구성 기준에서 수정. 감사 ZIP 전체/Git/PC 동일성 미확인. F08/F09 모두 재현 및 수용; retry.py/raw_store.py/event_log.py 수정. 신규 테스트 18개, 기존 테스트 변경 없음. 최초/마지막 저장 오류와 최종 중단 사유/실제 저장 시도 수를 별도 기록하며 고정 제어 코드 공유. 스키마 1 추가 필드, 이전 work_view 호환 유지.
- Linux Python 3.13.5: 254/254 PASS, 기존 감사 34/38 PASS(후속 위험 4 FAIL), 재감사 14/14 PASS(A12/A13 포함), 신규 25개 기준 파일 및 격리 probe F08_F09_INTEGRATION_VERIFIED. 실행 원문 docs/qa/QA01_F08_F09_* 참조. 독립검증 자체를 대체하지 않음.
- 기존 F01~F07 VERIFIED, F08/F09 FIXED_UNVERIFIED; CONDITIONAL_PASS 및 QA-01 종결 보류 유지. R01~04 및 D01~09 후속 검증/실제 자료 요청 게이트 유지. 실제 Windows 적용/테스트·깨끗한 설치 및 최신 안전 ZIP·독립 재검증 대기. CORE-06 설계 가능, DB 구현은 선행 계약 승인/증거/사용자 결정 이후; 개발 측은 수정 재검증 우선. 운영 DB/API/CompanyData 접근 없음. 기존 프로그램 통합/이전 없음.

## 2026-11-30 — F08/F09 Windows 검증 완료 / 독립 재검증 대기
- 사용자 제공 Windows Python 3.12.10 결과: 254개 테스트 / 13.160s / OK, `F08_F09_INTEGRATION_VERIFIED`, source_match=true, 25개 기준 파일 해시 일치. 양 채널 raw stored/collision_blocked/retry_verified/cleanup 모두 true; 경로 163/165 UTF-16 단위. 로그 work_view/raw_reference/collision_blocked/retry_verified/sequence_verified/uncertain_append_blocked/cleanup 모두 true, 경로 143. API/운영 DB/운영 CompanyData 접근 0. 원문은 `docs/qa/QA01_F08_F09_WINDOWS_EVIDENCE.md` 참조.
- F01~F07 이전 독립 VERIFIED; F08/F09 FIXED_UNVERIFIED(개발 자체 검증 Linux 및 Windows 완료, 독립 재검증 미완료). 기존 독립 판정 CONDITIONAL_PASS 유지 및 QA-01 종결 보류. R01~R04 미해결, 기존 단계별 필수 게이트 유지.
- 최신 PC 전체 ZIP/Git 및 별도 변경은 미확인. 25개 검사 범위만 일치 확인. 새 ZIP/manifest 고정, D07 깨끗한 Windows 설치, CORE-06 선행 계약 사용자 승인 및 독립 검토가 남음. CORE-06 설계/시험 설계는 가능, 폐기 DB 구현은 선행 조건 및 사용자 결정 후에만 가능. 실제 운영 DB 생성/접근, 기존 프로그램 통합/이전/전환 및 배포 금지. 실제 데이터 의존 기능은 자료 요청/검증 선행.
- 이번 갱신은 직전 F08/F09 패치 문서에 사용자 출력만 반영. 제품 코드/테스트 수정 및 신규 테스트 실행 없음. 최신 전체 안전 ZIP을 확보하여 독립 변경 범위 재검증 요청. 감사 범위 및 최종 판정은 감사자가 독립적으로 결정. PC 문서 적용 미확인.

## 2026-11-30 — QA-01-R2 독립 재감사
- 현재 판정 CONDITIONAL_PASS. F01~F09 VERIFIED. F10 LOW OPEN 수용(비차단), 제한 수정 우선 제안. 이관은 사용자 명시 승인 필요. D07 부분 검증, 새 Windows 설치 증거 미충족. 정식 종결 보류.
- R01~04 실패 유지, 기존 단계별 게이트 그대로 적용. D02/D03 승인 및 독립 설계 검토 필요. CORE-06 상세/시험 설계 가능, 구현 보류.
- 다음: F10 사용자 결정 → 수정 시 영향 범위 검증 → 안전 ZIP/Windows 설치 증거 및 지원 범위 → 감사자 제한 검토. 전체 감사 반복을 요구하지 않음. 상세 QA01_R2_DEV_REVIEW.md.

## QA-01 2차 재감사 대응
F01~F09: 독립 VERIFIED. F10: 수용, event_log.py 표시 전용 수정, FIXED_UNVERIFIED; B12/B13 재실행 PASS. D07: 개발 Linux 새 venv 검증 통과, Windows 대상 3.12.10 증거 대기. 자동 감사 ZIP 도구로 수동 .venv 제외 절차 제거. R01~04/D01/D02/D03/D09 등 기존 게이트 유지. QA-01 CONDITIONAL_PASS 및 CORE-06 구현 선행 조건 유지; 상세 설계 가능. 독립 재검증 범위 및 최종 판단은 감사자가 결정.

## 2026-11-30 — QA-01 3차 독립 재감사 PASS
- 사용자 제공 `QA01_R3_AUDIT_PACKAGE.zip`의 AUDIT_REPORT, FINDINGS, TEST_RESULT, VERDICT, CORE06_GATE 및 evidence_check를 직접 확인. 감사 대상 ZIP SHA-256(감사 보고서 기재값): `8814f2816b1f1b6e1cc0a2b6da986a9a717fa5d2a5a555798bc3482628d35043`. Git 커밋 미제공.
- 독립 판정 PASS(CORE-00~05 정의 범위). F01~F10 VERIFIED, D07 VERIFIED(정의된 설치 증거 범위), 신규 확인 제품 결함 없음. QA-01 종결 가능, 사용자 최종 결정 대기. 이 판정은 운영 안전성/배포 승인이나 전체 프로그램 검증을 의미하지 않는다.
- 감사 결과: 개발 260/260, 최초 독립 34/38(R01~04 실패 유지), R1 14/14, R2 13/13, R3 6/6, D07 차단 검증 3/3. Linux 신규 venv 직접 설치/260개 시험/모듈 7개 해시/양 채널 및 로그 probe 통과. Windows 3.12.10 제출 설치 원문(4개 명령 exit 0, 260개 시험, 7개 모듈, probe)을 감사자가 대조하여 수용; 감사자 및 개발 측의 이번 직접 Windows 실행은 아님.
- 개발 측 이번 검토: 감사 manifest 124개 중 123개는 제공된 이전 ZIP 또는 패치의 동일 경로 파일 SHA-256과 일치. `docs/qa/QA01_D07_INSTALL_EVIDENCE.txt`는 원본 미제공으로 미비교. 감사 대상 전체 ZIP 및 현재 PC/Git 동일성 미확인. 제품 코드 변경 및 테스트 재실행 없음.
- 잔존: R01~04 재현 유지/DEFERRED, D02/D03 OPEN, D01/D04~06/D09 기존 후속 게이트 유지, D08 VERIFIED. NTFS ACL/junction, 경합/전원 장애, 다중 프로세스 복구 및 실제 운영 데이터/API/DB 미검증. 실제 자료 확보 선행 조건 V01~06/V07-B 및 R/D 단계별 차단 유지.
- 다음 단계 CORE-06 상세 설계 및 독립 시험 설계 가능. 기존 `docs/qa/CORE_06_PREREQUISITE_CONTRACT_DRAFT.md`는 PROPOSED이며 승인 근거 없음. 논리 operation ID 영속성/내용 충돌/요청 시도 구분, 업무 변경·Audit Trail·반영 증거의 원자성 및 DB 고유 제약, commit 대사, 테스트 루트와 sidecar 경계, 기술 로그 실패 분리 계약을 사용자 승인 및 독립 설계 검토 후에만 폐기 DB 구현. 운영 DB 연결/생성, 실제 데이터 의존 스키마 확정, 배포 및 기존 프로그램 통합/이전/전환 금지.
- 이번 갱신은 문서만 제공. PC 반영 미확인. 이전 판정 기록은 당시 이력으로 보존하며 현재 판정은 위 PASS를 적용.
