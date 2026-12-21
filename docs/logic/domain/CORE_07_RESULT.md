# CORE-07 구현 결과 — 격리 동시 실행 방지
2026-11-30 | Linux·Windows 격리 자체 검증 완료 / QA-02 독립검증 대기

## 기준 및 변경 범위
CORE-06B2B Windows 사용자 제출 367 PASS, 기준 manifest 29/29 일치. 제공 B2B 구현/상태 ZIP 및 재구성본 기반, 전체 PC/Git 미확인. 사용자 승인 실용성 정책과 S/M 계약 유지. CORE_07_CONTRACT.md 사전 기대 결과 참조.

- `account_gate.py`: AccountGate.hold/cleanup 및 신뢰된 spawn worker 간 네이티브 잠금 범위 전달. 계정 단위 독립, 동일 계정의 업무일/업무 종류/실행번호 차이에도 충돌. Linux flock, Windows msvcrt.locking. 명시적으로 생성한 합성 scope에 한정, 독립 시작 프로세스의 공유 scope 발견/attach는 미제공. 정리 전 모든 worker 종료는 coordinator 책임. 자동 정리 없음. 프로세스 종료로 lock이 풀려도 DB/API 반영이나 이전 업무 완료로 간주하지 않는다.
- `_db_boundary.py`: 기존 OwnedRoot의 고정 경로와 보안 검사 재사용, 합성 잠금 파일 모드 추가(1바이트 전용 파일; SQLite 연결 없음). 기존 DB 생성 기본값 유지.
- `retry.py`: execute의 기존 ContextVar + 프로세스 내 실행 코드 및 Budget 객체의 동시 사용 가드. 동일 E/동일 Budget의 병렬 진입 차단, 독립 E/Budget 허용. finally에서 해제. 실제 workflow의 계정 gate 및 E/Budget 전달은 CORE-09/Adapter에서 검증. 신규 범용 retry 프레임워크 없음.
- `raw_store.py`: 동일 요청 시도 stem별 배타적 claim 디렉터리, suffix 간 경쟁 차단, 게시 전후 identity 검증, 불확실/정리 실패 claim 보존. 확정 결과의 자신이 생성한 claim만 제거. 운영 경로 I/O 미실시. 영속 복구/잔존 claim 대사는 CORE-09.
- `event_log.py`: append 후 경로/파일 일치 확인, 확인 불가면 writer 차단 및 LOG_APPEND_UNCERTAIN. TARGET_EXISTS 업무 원인 표시를 원본/점유로 보완. R02 논리 사건 중복 제거는 미구현.
- `test_core_concurrency.py`: 신규 17개, 기존 367개 시험 내용 변경 없음. 두 실제 SQLite 연결의 동일 등록 작업 경쟁은 내부 SQL 알고리즘을 대상으로 검증; 공통 store public multi-owner attach 시험은 아님.
- `core07_check.py`: 기준 소스/합성 DB preflight 및 전체 회귀, 실제 worker 시험을 포함한 한 번의 실행 명령.

## 실제 시험 결과
Linux Python 3.13.5, `PYTHONDONTWRITEBYTECODE=1 python scripts/core07_check.py`: 384/384 PASS, 실패/오류/skip 0, 5.818초(전체 unittest). manifest 31/31, 기존 DB probe 및 1000회 연결 종료 포함. 신규 17개 일반 사용자(nobody) Linux 실행: 17/17 PASS, 3.692초. Windows 미실시. 상세 원문 CORE_07_CHECK_LINUX.txt 및 CORE_07_NONROOT_TESTS.txt.

기존 최초 QA-01 독립 테스트 원본을 수정 없이 개발 측 Linux에서 다시 실행: 35/38 PASS, 3 FAIL, 0 ERROR/skip, 5.108초. 독립 감사 자체를 대체하지 않는다. 상세 원문 CORE_07_QA01_REPLAY.txt.
- R01/F06: 기존 시험은 두 실행이 동시에 os.link에 진입하여 barrier를 만족할 것을 전제로 함. 새 동일 실행 guard 때문에 두 번째가 차단되고 첫 번째도 barrier 시간초과로 실패, (성공 수 0, 게시 수 0). 시험 원본 결과 FAIL 그대로 보존. 신규 실제 spawn 프로세스의 JSON/BIN/REDACTED 경쟁 시험은 단일 게시, 충돌 차단, 별도 시도 독립을 검증. 영속 번호/잔존 claim 복구 및 독립 검증 필요; 완전 해결 또는 독립 PASS로 표시 금지.
- R02/F16: 2개 기록 vs 기대 1개 FAIL, 기존 CORE-09 일정 유지.
- R03/F19: 이동된 경로에 게시 파일 존재(기대는 0개) FAIL. 새 검사는 성공 오판을 차단했으나 동일 사용자/관리자의 syscall 중 경로 이동 자체를 막지 못함. 새 시험도 이 한계를 명시적으로 검증. R03 미해결/부분 완화. 기존 DB root 교체/사전 차단 시험은 통과. 기존 안전 계약의 위협 범위(신뢰된 동일 사용자/관리자 제외)와 원 감사의 요구 차이를 QA-02에서 독립 판단할 것. 운영 raw/log ACL/junction, 실제 경로의 적정 경계와 해당 위험 처리 결론 전 운영 연결 금지. 요구 완화나 독립검증 완료로 처리하지 않는다.
- R04/R14: 기존 독립 원본 시험 PASS. 신규 같은 E 새 budget, 같은 budget 다른 E, 독립 E/budget 및 예외 후 guard 해제 PASS. 실제 workflow/adapter 통합 및 독립검증 남음.

## 완료 조건 및 다음 단계
Windows에서 `python scripts\core07_check.py` 실행, CORE07_WINDOWS_VERIFIED/384 tests/31개 일치와 실제 native lock/process termination/DB 파일 정리 검증 필요. 이 단계의 제품 코드 구현과 Linux 자체 검증 완료일 뿐 CORE-07 Windows 검증 또는 QA-02 완료 아님. R01/R03 잔존 및 DB23 public attach, R04 adapter, R02, D/V 및 DB01~44의 모든 후속 의무 유지. CORE-08 격리 백업/복구는 기존 승인 범위이며 Windows 결과 검토 후 진행. 실제 신규 백업 경로 합성 시험은 M04 별도 승인 필수. QA-02에서 설계·구현 통합 감사와 실용성/복잡성/유지보수성 검토. 운영 DB/CompanyData/API/인증정보 접근 없음. 기존 프로그램 변경 및 이관 없음.

## Windows 결과 갱신 (이전 대기 표기는 당시 기록)
- 사용자 제출 `CORE07_WINDOWS_VERIFIED`, Python 3.12.10, 384 tests in 42.988s / OK, source_match=true(31개), 기존 DB 기능 및 계정별 잠금/프로세스 종료 후 해제/스레드 재시도/원본 claim/DB 경쟁 검증 true, 실제 연결 종료 1000회, 운영 접근/API 0. CORE_07_WINDOWS_EVIDENCE.txt 참조. 개발 측 직접 Windows 실행이 아니라 사용자 제출 결과이며 전체 verbose 로그 미제공.
- 개발 측 현재 /tmp/core07 재구성본과 CORE-07 manifest SHA-256 31/31, 구현 ZIP 16/16 파일 바이트 일치 및 CRC 정상 확인. 최신 PC 전체 파일/Git 커밋과 이번 문서 반영 미확인. 이번에는 문서만 변경하고 제품 코드/테스트 변경 및 재실행 없음.
- CORE-07 격리 범위 자체 검증 완료. R01 신규 경쟁 시험 PASS이나 기존 독립 원본 시험 FAIL, R03 부분 완화·미해결, R04 개발 측 기존 독립 원본 시험 PASS이나 실제 adapter/workflow 및 독립검증 필요. R02 CORE-09 유지. DB23 독립 실행자 공통 store attach/영속 복구 미완료. QA-02 판정 및 R/D/V 의무 유지.
- 다음 CORE-08은 격리 합성 SQLite 일관 백업·복원, 무결성 확인, 복원 세대 및 기존 증거와의 충돌 방지, 연결 명시 종료와 실패 시 기존 DB/백업 보존을 중심으로 개발. 실제 신규 CompanyData 백업 경로는 M04에 따라 격리 검증 이후 대상/허용 작업/정리 조건을 특정하여 사용자 별도 승인 전 I/O 금지. 실제 주문 데이터/운영 DB/인증정보/API 불필요. QA-02 전에 실제 경로 게이트 상태를 구분하여 기록. 운영 DB 생성·복원/이관 금지 유지.
