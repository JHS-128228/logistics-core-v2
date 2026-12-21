# QA-01 F08/F09 통합 수정 결과 — 개발 측 자체 검증

## 기준 및 판정
- 감사 회차 QA-01-R1, 감사 보고서의 대상 ZIP SHA-256 `a62239467ca4c3fa80660029c87328181a932764128426a6a2cd24d45a4cfcb1`. 감사 대상 ZIP 자체는 미제공. 현재 작업은 제공된 최초 core ZIP + R1~R4 패치 + 상태 갱신 문서에서 재구성. 감사 manifest에 기재된 제품/테스트/스크립트 Python 23개 일치 확인. 실제 PC 전체/Git 미확인. 버전 0.1.0 유지, 변경 파일 및 새 소스 manifest로 수정본 식별.
- 재감사 판정 CONDITIONAL_PASS 유지. F01~F07 VERIFIED(해당 감사 범위); F08/F09 OPEN → FIXED_UNVERIFIED. 감사자 최종 판정 변경 없음.
- 개발 측 판단: F08/F09 모두 수용. 수정 전 기존 236 PASS, 재감사 14개 중 12 PASS/1 FAIL/1 ERROR 메서드(A12 두 subtest 오류). 실제 A12/A13 재현. 수용하지 않은 현재 결함 없음.

## 변경 범위 및 구현 결정
| 파일/함수 | 변경 |
|---|---|
| retry.py / _control 호출부, _remaining_time, _delay, _run | 시간/취소/대기/간격 계산 제어 오류의 고정 문자열 상수화, FILE_RETRY_STOP_REASONS 공유. 기존 공개 문자열, 횟수, 대기, 실행 결과 유지. |
| raw_store.py / StorageResult, save_response | 기존 error_code 의미 유지. 최초 및 마지막 실제 저장 실패 코드(first_storage_error_code/last_storage_error_code) 보존. 성공한 재시도에도 실패 이력 유지. 미관측 값 null. |
| event_log.py / EventLog.storage, work_view | 저장 오류 및 중단 코드 고정 allowlist 공유. retry_stop_reason/attempt_count 및 최초·마지막 저장 오류 4필드 추가. 상태/게시/정리/기록 실패 분리. 한국어 원인과 중단 사유 표시, 불확실 게시/게시 후 기록 실패에 대한 기존 재실행 금지 유지. |
| tests/unit/test_core_qa01_f08_f09.py | 신규 생산자-소비자 계약 테스트 18개. 기존 테스트 수정 없음. |
| scripts/qa01_f08_f09_check.py | 이전 R4 체크와 별도 신규 기준 소스 25개 해시 확인 및 격리 원본/로그 검증. 과거 R4 checker는 당시 기준 전용이므로 새 코드에서 실행하면 불일치가 정상이다. |

- 스키마 1에 추가 필드만 도입; 이전 JSONL의 필드/값은 변경하지 않는다. work_view는 기존 필드만 있는 행도 처리한다. 파일 읽기 GUI 및 외부 소비자 호환성은 후속 검증 대상. 고정 코드 이외의 임의 문자열/원시 예외 허용 금지. 자동 민감정보 탐지/마스킹 추가 없음.
- F08: CLOCK_DEPENDENCY_ERROR/CANCEL_DEPENDENCY_ERROR 및 제어 중단 vocabulary 불일치 해결. F09: 마지막 파일 오류와 최종 중단 사유 및 실제 저장 시도 수를 독립 필드로 기록. UNCERTAIN+ATTEMPT_RECORD_FAILED 복합 상태 유지. 이미 게시된 파일의 상태를 성공과 혼동하지 않으며 자동 재저장/API 재호출 경로 없음.
- 운영 DB·API·실제 CompanyData 접근 없음. 기존 쿠팡/네이버 변경 없음. 실제 주문 데이터 필요 없음. DB 구현 없음.

## 실행 결과 (Linux Python 3.13.5, 임시 격리 작업 디렉터리)
- `PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 254 PASS(기존 236 + 신규 18), FAIL/ERROR/SKIP 0.
- `PYTHONPATH=src python -m unittest discover -s ../audit -p test_qa01_independent.py -v`: 38개, 34 PASS/4 FAIL, ERROR/SKIP 0. R01~R04의 기존 재현(F06/F16/F19/R14) 유지.
- `PYTHONPATH=src python -m unittest discover -s ../audit -p test_qa01_r1_independent.py -v`: 14 PASS, FAIL/ERROR/SKIP 0. A12 두 subtest 및 A13 포함. 감사 원본 변경 없음. 개발 측 재실행이며 독립 재검증이 아니다.
- `PYTHONPATH=src python scripts/qa01_f08_f09_check.py`: F08_F09_INTEGRATION_VERIFIED, source_match=true, 25개, 양 채널 저장 및 로그 합성 검증 PASS, 운영 접근/호출 0. 실제 운영 경로 검사 아님.

## 후속 및 잔존 위험
- Windows 3.12.10에서 전체 254 테스트 및 신규 checker 실행 → 안전한 최신 전체 ZIP(소스/테스트/문서/스크립트/설정, .venv/.git/cache/egg-info/운영 자료 제외) 고정 → 독립 변경 범위 재검증. Windows 깨끗한 설치 및 CORE-06 선행 계약 검토/사용자 승인 게이트 유지. 실제 Windows 및 독립 재검증 미실시.
- R01~R04 재현 유지, D02/D03/R03 DB 안전 계약 선행, D07 깨끗한 Windows 설치·패키징, D01/D09 Adapter 선행 및 실제 데이터 자료 확보 게이트 유지. 실제 운영 DB/배포 금지. CORE-06 설계 가능, 폐기 DB 구현은 선행 계약/증거/사용자 결정 이후. 개발 측은 F08/F09 재검증 우선. 기존 프로그램 이전/전환/통합 금지.

## 2026-11-30 — F08/F09 Windows 검증 완료 / 독립 재검증 대기
- 사용자 제공 Windows Python 3.12.10 결과: 254개 테스트 / 13.160s / OK, `F08_F09_INTEGRATION_VERIFIED`, source_match=true, 25개 기준 파일 해시 일치. 양 채널 raw stored/collision_blocked/retry_verified/cleanup 모두 true; 경로 163/165 UTF-16 단위. 로그 work_view/raw_reference/collision_blocked/retry_verified/sequence_verified/uncertain_append_blocked/cleanup 모두 true, 경로 143. API/운영 DB/운영 CompanyData 접근 0. 원문은 `docs/qa/QA01_F08_F09_WINDOWS_EVIDENCE.md` 참조.
- F01~F07 이전 독립 VERIFIED; F08/F09 FIXED_UNVERIFIED(개발 자체 검증 Linux 및 Windows 완료, 독립 재검증 미완료). 기존 독립 판정 CONDITIONAL_PASS 유지 및 QA-01 종결 보류. R01~R04 미해결, 기존 단계별 필수 게이트 유지.
- 최신 PC 전체 ZIP/Git 및 별도 변경은 미확인. 25개 검사 범위만 일치 확인. 새 ZIP/manifest 고정, D07 깨끗한 Windows 설치, CORE-06 선행 계약 사용자 승인 및 독립 검토가 남음. CORE-06 설계/시험 설계는 가능, 폐기 DB 구현은 선행 조건 및 사용자 결정 후에만 가능. 실제 운영 DB 생성/접근, 기존 프로그램 통합/이전/전환 및 배포 금지. 실제 데이터 의존 기능은 자료 요청/검증 선행.
- 이번 갱신은 직전 F08/F09 패치 문서에 사용자 출력만 반영. 제품 코드/테스트 수정 및 신규 테스트 실행 없음. 최신 전체 안전 ZIP을 확보하여 독립 변경 범위 재검증 요청. 감사 범위 및 최종 판정은 감사자가 독립적으로 결정. PC 문서 적용 미확인.
