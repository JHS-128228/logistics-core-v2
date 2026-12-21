# CORE-06A — 격리 DB 경계와 자원 관리 기반
2026-11-30 | 개발 측 Linux 자체시험 PASS / Windows preflight BLOCKED / CORE-06 전체 미완료.

## 변경 범위
| 파일 | 역할 |
|---|---|
| `_db_boundary.py` | OS 신뢰 부모, 전용 소유 루트/표지/파일 identity, O_EXCL 고정 DB 생성, 파일 종류/링크/권한/예상 외 파일 검증, 명시 정리 |
| `_db_windows_boundary.py` | Windows KnownFolder(LocalAppData)/Temp, 고정 NTFS, SID/소유권/DACL native 보수 검사. 미지원 ACE 또는 불명확 권한 차단 |
| `database.py` | 내부 트랜잭션 실행, 고정 probe 테이블만 제공, SQLite 명시 설정, Cursor/Connection 종료, 반영·오류·정리 상태 분리 |
| `tests/unit/test_core_database_a.py` | 25개 합성 DB 시험 |
| `scripts/core06a_check.py` | 대상 파일 해시 검사, 실제 격리 경계 preflight, 전체 회귀 시험 |

- 외부 경로 인자 없음. Linux는 root 소유 sticky /tmp 아래 전용 mode 0700 부모/루트 생성, 로컬 허용 filesystem 및 POSIX ACL 확인. Windows는 OS KnownFolder에서 Temp 선정, 환경변수에 의존하지 않음. SID/소유권/ACL을 검사하며 일반 allow/deny ACE만 해석; untrusted allow write rights를 보수적으로 거부(deny에 의한 상쇄로 허용하지 않음). 상위 폴더의 단순 sibling 생성 권한은 기존 경로 삭제/교체 권한과 구분. 실제 Windows 확인 전 적합성 단정 금지. 불명확하면 중단; ACL 변경이나 우회 금지.
- 연결은 SQLite URI mode=rw/ro, timeout=0, LEGACY_TRANSACTION_CONTROL + isolation_level=None, foreign_keys=ON, DELETE journal 확인. 연결 단일 소유 thread, 내부 action 전용. 공개 업무 callback, arbitrary SQL, attach 기능은 없음. 일반 Python 호출자/동일 사용자/관리자를 공격자로 한 완전 sandbox가 아님. 사전 path 검사와 SQLite pathname open 사이 경쟁을 완전히 제거했다고 주장하지 않음. CORE-07 및 운영 전 검증 필요.
- `_Sql.execute`: Cursor finally close. `_run`: 정상/예외/KeyboardInterrupt에서 Connection finally close. Commit execute 성공 확인 후 cursor/connection close 실패이면 APPLIED 상태를 유지하고 별도 cleanup error. Commit 결과 불확실/rollback 실패는 UNKNOWN, 자동 쓰기·읽기 재진입 및 정리 차단. 예외 자체를 성공으로 변환하지 않음. APPLIED는 쓰기 적용 또는 read-only transaction 정상 완료의 공통 내부 상태이며 업무 완료가 아님.
- `DisposableDatabase.cleanup`: 명시 호출, 경계 재확인 후 소유 DB/marker 및 빈 루트 삭제. UNKNOWN/close 오류는 보류, 자동 삭제·finalizer 없음. 복구 API는 이번 범위 아님. 오류 주입 테스트는 실제 차단을 확인한 뒤 명시적으로 retained real connection을 닫고 별도 읽기 연결에서 합성 상태 기대값을 대조 후 시험 fixture만 정리한다. 실제 제품 복구를 구현했다고 보지 않는다.
- 자동 재시도 없음. M02 예산·영속 등록/대사는 후속 CORE-06B. 실제 업무/감사 DDL 없음. 제품 신규 DB 작업 결과를 기존 retry/event_log에 연결하는 작업도 후속 단계. 기존 7개 모듈 및 설정·테스트 유지.

## 검증 증거와 범위
Linux Python 3.13.5, `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v` 전체 285개 PASS, 실패/오류/skip 0. 기존 260개 사전 회귀 PASS; 신규 25개 별도 일반 사용자 Linux 실행 PASS. 실제 SQLite 연결 1,000개 객체를 보존한 상태에서 명시 종료/닫힌 객체 접근 실패 검증, 파일 rename/delete 및 루트 제거. 실제 commit 전/후 오류, rollback 실패, cursor/connection close 실패는 실제 sqlite3 subclass 기반 모의 오류 주입; 실제 기록 조회로 비교.

| 원래 계획 | 현재 확인 범위 |
|---|---|
| DB07~16 | 실제 연결 종료/예외/반복/불확실 차단 기반 Linux 시험. Windows 실제 시험 대기; rollback/commit 대사 등 최종 계약은 별도 |
| DB17~18 | 누락 파일 open 전 차단, read-only 쓰기 거부 |
| DB36~40/M01 | 임의 경로 인자 없음, 부모 거부 모의, root 교체/hardlink/예상 외 sidecar 차단, 초기화 실패 시험. Windows ACL/junction 및 경합 전체 검증 아님 |
| DB41/M03 | Linux 실제 삭제 및 UNKNOWN/close 실패 정리 금지 확인. Windows 대기 |
| DB44 | 기존 260개 포함 전체 회귀 Linux PASS |
| DB01~06,19~35,42~43/M02 | 등록·감사·증거·대사·공유 예산·동시성·허용 SQL·raw key 전체 계약은 아직 구현/검증하지 않음 |
| M04 | CORE-08 별도 승인 및 실제 신규 백업 경로 검증 필요 |

## 남은 조건
- Windows 3.12.10 실제 실행, SID/DACL/NTFS 검사, 파일 rename/delete 및 반복 시험. 검증 차단 시 오류를 확인하여 안전 경계를 해결하고 우회하지 않는다. Windows 구현 미실행, ACL의 모든 특수 케이스 지원을 주장하지 않음. Linux 시험은 root 및 비관리자 UID 환경, 운영 PC와 구분.
- CORE-06 전체, D02/D03 및 R01~R04 해결 판정 금지. CORE-06B 작업 등록/내용 digest/원자적 감사 기록/결과 대사/공유 예산 등, 이후 CORE-07/08 및 QA-02 기존 일정. DB01~44 전체 유지.
- 기존 QA01 D07/R4 검사 도구와 wheel/manifest는 당시 검증 버전 증거로 유지한다. 신규 모듈 추가 후 그 도구를 현재 패치 검증에 재사용하지 않는다. 최신 전체 PC/Git 미확인. 실제 운영 DB/API/CompanyData/인증정보 접근 없음.

## Windows 사전 검사 결과 (사용자 제공, 2026-11-30)
`CORE06A_PREFLIGHT_BLOCKED`, `source_match=true`, `UNTRUSTED_WRITE_ACE`. 초기 생성 중 합성 루트 보존. 차단 객체/권한 근거 미확인. Windows SQLite 연결·종료·285개 시험은 아직 미실행.
진단 도구 `scripts/core06a_acl_diagnose.py`는 기존 보존 루트의 ACL metadata만 검사하며 원래 검사 정책을 변경하지 않는다. 기존 임시 루트 삭제 금지. 실제 Windows 진단 출력에 근거하여 최소 수정 방향 결정.

## 2026-11-30 — OWNER_RIGHTS 판정 수정
사용자 제공 진단: 상위 5개 및 TEMP_PARENT PASS, SYNTHETIC_ROOT에서 UNTRUSTED_WRITE_ACE. 소유자 CURRENT_USER, 3개 allow ACE(flags=0x03, mask=0x001F01FF): 신뢰된 시스템/관리자 2개 및 OWNER_RIGHTS 1개. 진단 SQLite 연결/내용 읽기/ACL 변경 0, cleanup=false. 기존 검사는 객체 소유자에게 적용되는 OWNER_RIGHTS(S-1-3-4)를 일반 미신뢰 principal로 오분류했다. Microsoft 정의: https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-identifiers (Owner Rights).
- `_db_windows_boundary.py`: 같은 security descriptor에서 먼저 소유자 검증, `_trusted_ace_principal`로 OWNER_RIGHTS를 해당 객체의 확인된 소유자에만 귀속. private 소유자는 현재 사용자로 제한, 조상 소유자는 기존 trusted 집합으로 제한. OWNER_RIGHTS를 전역 trusted 집합에 추가하지 않음. 기존 미신뢰 write ACE, 미지원 ACE 및 ACL 검사 실패 차단 유지. 실제 ACL 변경 없음. `_db_boundary.py`, `database.py`, 기존 테스트 및 계약 무변경.
- `core06a_acl_diagnose.py`: 동일 principal 판정 사용. `test_core_windows_acl.py`: 실제 check 정책의 합성 descriptor 시험 8개(보고된 3 ACE, inherited OWNER_RIGHTS, 미신뢰 소유자, private admin 소유자, 신뢰 조상 소유자, Everyone 쓰기, 외부 사용자 DELETE_CHILD, 미지원 ACE). native API 및 SID 해석은 모의 처리. `core06a_check.py`: 예상 테스트 수 293, manifest 25개 갱신.
- Linux Python 3.13.5: 293/293 PASS(기존 285 + 신규 8), one-command preflight 및 전체 회귀 293/293 PASS, 실연결 1000회 포함. Windows 실제 native ACL/파일 삭제 미검증. 기존 보존 루트는 새 검사에서도 삭제/재사용하지 않음. 운영 DB/API/CompanyData 접근 없음.
- M01/M03 위협 모델 및 계약 변경 없음. 독립감사 QA-02 유지; CORE-06B 착수는 Windows 결과 확인 후. D02/D03/R/D/V 후속 의무 유지. 최신 PC 전체 및 Git 미확인.


## 2026-11-30 — CORE-06A Windows 검증 통과
- 사용자 제출 `python scripts\core06a_check.py` 실행 결과: Python 3.12.10, 293 tests in 35.007s, OK, CORE06A_WINDOWS_VERIFIED, source_match=true, source_files_checked=25, real_connection_cycles=1000, 운영 DB/CompanyData/API 접근 0. 원문은 `CORE_06A_WINDOWS_EVIDENCE.txt` 참조(사용자 채팅 출력 전사; 전체 verbose 원문은 미제공).
- 기존 제공 ZIP과 OWNER_RIGHTS 수정 패치를 겹쳐 CORE_06A_SOURCE_SHA256.json 기준 25/25 SHA-256 일치 확인. 사용자 PC도 동일 검사 범위 일치 보고. 전체 PC 파일/Git 및 문서 반영 미확인.
- 단일 검증 도구의 preflight 및 전체 293개 시험 성공 조건 충족. 실제 연결 객체 1000개를 유지한 채 명시 종료, 재접근 실패, rename/delete 및 루트 정리 시험을 포함. 실제 Windows native ACL 검증은 이번 실행 경로 범위에서 확인; 모든 ACL 유형/경합 또는 운영 경로 안전성 검증을 의미하지 않는다.
- 앞서 보존한 실패 루트에 대한 진단 출력은 별도 과거 진단 증거이며 이번 성공한 신규 루트 시험과 구분한다. 기존 루트 삭제/재사용/ACL 변경 없음(개발 측 이번 작업). PC의 기존 보존 루트 상태는 미확인.
- CORE-06A 완료(정의된 격리 기반 검증 범위). CORE-06B 다음: 영속 작업 등록/논리 D번호/동결 계획 digest, 업무 변경·Audit Trail·APPLIED 증거 원자성, commit 불확실 대사, M02 공유 예산, 기존 retry/log 연계. 기존 293개 회귀와 명시 종료 조건 유지. DB01~44 및 M01~04 추가 계획 전체 완료는 아님. D02/D03/R/D/V 잔존, CORE-07/08 및 QA-02 일정 유지. CORE-08 실제 신규 백업 경로 별도 승인, 실제 운영 DB/API/CompanyData 접근 및 이관 금지 유지.
- 이번 갱신은 문서만 변경. 제품 코드/테스트 수정·재실행 없음. Windows 증거는 사용자 실행 보고이며 개발 측 직접 실행 아님. PC 문서 반영 미확인.
