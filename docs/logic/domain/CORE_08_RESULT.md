# CORE-08 격리 백업/복원 구현 결과
2026-11-30 | Linux·Windows 격리 자체 검증 및 M04 Windows 경로 검증 완료 / QA-02 판정 대기

## 기준과 변경
사용자 제출 CORE07_WINDOWS_VERIFIED, 384 tests in 42.988s OK, source_match 31, 실제 연결 종료 1000회, 운영 접근/API 0. `CORE_07_WINDOWS_EVIDENCE.txt` 참고. 개발 측 /tmp/core07 재구성본의 CORE_07_SOURCE_SHA256 31/31 일치 확인. PC 전체 파일/Git 커밋 미확인. 사전 계약 CORE_08_CONTRACT.md 기준.

| 파일 | 변경 내용 |
|---|---|
| `backup.py` | create_backup, BackupSnapshot.verify/restore/cleanup, 일관성 있는 sqlite backup API, 원본 및 사본 검증·manifest·복원 후보 identity/세대 관리, 종료 및 실패 보류 |
| `_db_boundary.py` | OwnedRoot에 선택적인 고정 manifest.json 파일 소유권/identity 검사 및 명시 정리. 기존 기본 DB/lock 모드 유지 |
| `database.py` | DisposableDatabase 내부 선택 인수 `_backup_manifest`로 위 경계 재사용. 기존 연결·트랜잭션·종료 처리 변경 없음 |
| `operation_store.py` | 신규 합성 스키마 generation CHECK(generation>0)로 복원 세대 허용. 원본 OperationStore._identity_check는 계속 원본 identity/generation=1 강제; 복원 후보에 submit/attach 미제공 |
| `test_core_backup.py` | 실제 SQLite 기반 신규 19개 시험. 오류 주입 시 보존 확인 후 테스트만 명시적으로 정리 |
| `core08_check.py` | 기준 파일 33개 검증, 기존 DB 기능 probe, 백업 및 복원 후보/정리 probe, 전체 403개 회귀. actual_backup_path_verified=false 고정(격리 시험만 수행) |

## 실행 증거
- Linux Python 3.13.5: `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests/unit -p 'test_core_*.py' -v` 403/403 PASS, 7.181s.
- Linux 일반 사용자(nobody): 신규 19/19 PASS, 0.389s, `runuser -u nobody -- env PYTHONPATH=/tmp/core08/src PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s /tmp/core08/tests/unit -p test_core_backup.py -v`.
- 최종 통합: `PYTHONDONTWRITEBYTECODE=1 python scripts/core08_check.py` 403/403 PASS, 6.382s(unittest), 실패·오류·skip 0, source_match=true 33, backup_verified/restore_candidate_verified/backup_cleanup_verified=true, 실제 SQLite 연결 종료 1000회, 운영 접근/API 0. CORE_08_CHECK_LINUX.txt 및 CORE_08_NONROOT_TESTS.txt 원문 첨부. 기존 384개 시험 파일 내용 전부 불변(기준 manifest 비교). 기존 제품/설정/시험 31개 중 명시된 기존 3개 모듈만 변경.
- 주요 기대 결과: 빈 DB·업무 변경·no-op·감사 전체 보존, 백업 이후 원본 변경에도 과거 사본 유지, 별도 reader와 일관 사본, writer lock 시 안전 중단, 손상 파일/manifest/sidecar 차단, 미해결/UNKNOWN/다른 스레드 차단, 원본/목적지 close 실패 시 보존, 목적지 open/manifest/복원 identity 변경 실패 시 사본 보존 및 원본 보호, 여러 복원 후보 identity 분리, 닫힌 실제 Connection 객체 재접근 실패 및 파일 정리.

## 제한 및 완료 게이트
- 일관 백업은 SQLite backup API와 일관 읽기 트랜잭션을 사용하며, 현재 격리 경계는 미해결 REGISTERED/UNKNOWN, writer lock, 예상 외 journal/WAL/SHM을 차단한다. 운영 중 모든 쓰기 경합에서 무중단 백업한다는 의미가 아니다. 60초는 backup progress 확인용 합성 deadline, SQL 강제 중단이나 전체 실행 시간 보장은 아님. 전체 데이터 digest는 합성 DB에서 사용, 실제 데이터 규모/성능 및 운영 보존 주기 별도 검증.
- SQLite 무결성/FK, 원본과 사본의 세 업무 테이블 내용 비교를 검사. 실제 업무 상태 및 외부 배송 일관성을 판정하지 않는다. 원본은 그대로 유지. 복원은 새 격리 후보 DB에 새 identity와 증가된 generation을 기록하며, 복원 후보의 활성화/업무 재실행/원본 교체/독립 실행자 attach는 미제공. manifest는 저장되지만 현재 신뢰된 소유 객체 없이 재시작 후 재개할 수 없다. 실제 운영 전체 DB 교체와 과거 외부 송장/출고 상태 대사, 영속 백업 카탈로그 및 스키마·보존 정책은 CORE-09/운영 연결 게이트에서 검증. 외부 작업을 DB 복원으로 취소할 수 없음. 실제 계정/업무 provenance는 운영 manifest 설계 때 추가.
- Windows는 사용자 `python scripts\core08_check.py` 검증 대기. M04 실제 신규 백업 경로 합성 시험은 별도 승인 필요(대상/범위 제안 CORE_08_CONTRACT.md). 이번 패치에는 실제 경로 접근 도구 없음. actual_backup_path_verified=false 유지. CORE-08 전체 완료 또는 QA-02 통과 아님.
- R01/R03 잔존, R02 CORE-09, R04 실제 adapter/workflow 통합, DB01~44 및 D/V 의무 유지. CORE-07 감사 재실행 결과 35/38은 과거 증거이며 이번에는 독립 시험 재실행하지 않음. QA-02는 격리 및 M04 증거를 구분하여 통합 독립감사. 과잉 설계/복잡성·업무 편의성 검토 유지. 기존 쿠팡 프로그램/운영 DB/CompanyData/인증정보/API 미접근, 이관 없음.

## 최신 Windows 검증 (2026-11-30)
사용자 제공 `CORE08_WINDOWS_VERIFIED`: Python 3.12.10, 403/403 PASS, 45.460s, source_match=true 33, 백업/복원 후보/정리 및 기존 DB·동시 실행 기능 true, 실제 연결 종료 1000회, 운영 접근/API 0. `CORE_08_WINDOWS_EVIDENCE.txt` 참조. 전체 verbose 로그 및 최신 PC 전체/Git 미확인. 개발 측 재구성본 기준 해시 33/33 및 구현 ZIP 15/15 파일 일치, CRC 정상. 이번에는 문서만 갱신, 코드/테스트 변경 및 재실행 없음.
격리 Windows 검증 완료. M04는 `actual_backup_path_verified=false`로 미실시이며 별도 사용자 승인 대기. 실제 신규 경로 시험 도구는 아직 제공되지 않았고 해당 경로 I/O 없음. QA-02 통합 독립감사 대기. 위 과거 Windows 대기 문구는 당시 기록이다. 실제 운영 DB·데이터·API 변경 금지 유지.

## M04 승인 및 개발 환경 확인
사용자 승인 완료. 합성 경로 Linux 정상 저장/무결성/정리, 기존 sentinel 유지, 누락 경로 및 링크 차단 확인. 제품/기존 테스트 변경 없음. Windows 실제 경로 검증 대기.


## M04 Windows 최종 결과 (2026-11-30)
사용자 제공 `M04_WINDOWS_PATH_VERIFIED` 및 기준 해시 33/33, 모든 복사·manifest·읽기 전용 무결성·정리 결과 true, 운영 DB/기존 백업/API 접근 0. `CORE_08_M04_WINDOWS_EVIDENCE.txt` 참조. 실제 지정 경로에서 합성 스냅샷의 복사 및 정리 검증에 한정한다. 운영 백업 엔진의 실제 경로 연동 또는 운영 복원 활성화가 아니다. 이전 대기 표기는 역사적 기록. QA-02 인계 조건 충족, 독립 판정은 미실시. 개발 측 전달용 재구성본 Linux 재검증 403/403 PASS(7.003초), `docs/qa/QA02_DEV_LINUX_REPLAY.txt` 참조.
