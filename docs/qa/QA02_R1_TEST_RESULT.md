# QA-02 R1 독립 실행 결과

Linux Python 3.13.5 / SQLite 3.46.1 / UID nobody. 원본 ZIP을 별도 경로에 추출하고 PYTHONDONTWRITEBYTECODE=1, PYTHONPATH=추출본/src로 실행. 기존 시험 원본은 기존 감사 산출물에서 복사했으며 변경하지 않음. 운영 API/DB/인증정보 없음. 합성 DB 및 임시 경로만 사용.

| 시험 | 통과/전체 | 실패/오류/skip | 기록 |
|---|---:|---|---|
| 개발 전체 | 427/427 | 0/0/0 | developer_suite.txt (6.726s) |
| 최초 QA02 독립 | 18/18 | 0/0/0 | qa02_replay.txt (2.868s) |
| 최초 QA01 | 35/38 | 3/0/0 | test_qa01_independent.txt |
| QA01 R1 | 14/14 | 0/0/0 | test_qa01_r1_independent.txt |
| QA01 R2 | 13/13 | 0/0/0 | test_qa01_r2_independent.txt |
| QA01 R3 | 6/6 | 0/0/0 | test_qa01_r3_independent.txt |
| 신규 안전성 합격 시험 | 7/7 | 0/0/0 | new_suite.txt |
| 신규 진단 시험(제한 재현) | 3/3 | 0/0/0 | new_suite.txt |
| 최초 QA02 ZIP 제한 진단 재실행 | 3/3 | 0/0/0 | baseline_diagnostic.txt |

최초 QA01 실패: F06 different_suffix_concurrent (R01, 현재 I10 실제 프로세스 경쟁으로 개선 확인), F16 log_duplicate_record(R02), F19 directory_swap_publish(R03). 독립 결과를 덮어쓰지 않음. QA02 I01~18 모두 통과, 기존 6개 실패 I04/I08/I15~18 해소. 개발 시험 중 실제 연결 종료 1000회 test_1000_real_connections_and_rename_delete 통과.

## 독립 추가 시나리오와 실제 결과
| ID | 독립 기대 결과 | 실제 결과 |
|---|---|---|
| J01 | 등록 ACK 유실 대사 후 취소 시 ID 보존, 업무 변경 0 | D001, HELD, REGISTER/OBSERVE, (0,0,1); 통과 |
| J02 | 등록·적용 ACK 유실 2회 대사로 1회 반영, 최신 관측 | APPLIED, 최신 OBSERVE, 1/1/1 및 JSONL true; 통과 |
| J03 | commit 후 로그 SystemExit 재전파, APPLIED+log error, 재실행 금지 | APPLIED/D001/DB_LOG_FAILED, 1/1/1; 통과 |
| J04 | 여러 업무/대상/역사 no-op 정상 백업·복원 | (2,4,3), digest 일치, 새 identity/generation; 통과 |
| J05 | 중간 등록·감사 삭제 시 구조 정상이어도 복구 후보 미발행 | BACKUP_RECOVERY_EVIDENCE_MISMATCH, 원본 불변, manifest 공백; 통과 |
| J06 | 초기 clock NaN에서 DB 진입 및 재호출 쓰기 0 | CLOCK_DEPENDENCY_ERROR, 0/0/0; 통과 |
| J07 | 첫 대사 성공 후 두 번째 ACK 유실/인터럽트 시 UNKNOWN 및 최신 대사 미확인 | UNKNOWN, false, obs None, 4 attempts, 1/1/1; 통과 |
| J08 | 단발 경로 제한 재현, 추가 쓰기 금지 | HELD/ID None, 실제 1/1/1; 재현 |
| J09 | 단발→관리형 혼용 제한 재현, 추가 쓰기 금지 | PREVIOUS_CYCLE_NOT_REPLAYED, 실제 1/1/1; 재현 |
| J10 | 후속 작업 UNKNOWN 후 앞선 성공 조회 제한, 추가 쓰기 금지 | OPERATION_STORE_BLOCKED, 실제 2/2/2; 재현 |

J08~10은 제한을 기록하기 위한 진단이며 제한 자체를 정상 안전성으로 인정하지 않음. 최초 ZIP에도 동일. 구체적인 처리 및 일정은 FINDINGS/VERDICT.

## 재현 명령
추출된 프로젝트 루트에서 실행. 일반 OS 사용자를 사용하고 실제 운영 자료가 없는 환경으로 격리할 것. 아래 `$AUDIT`은 감사 코드 복사 디렉터리 절대 경로. 이전 QA01/QA02 테스트 원본은 해당 감사 패키지에서 복사한다.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src"
python -m unittest discover -s tests/unit -v
python "$AUDIT/test_qa02_independent.py" -v
python "$AUDIT/test_qa02_r1_independent.py" -v
python "$AUDIT/test_qa01_independent.py" -v
python "$AUDIT/test_qa01_r1_independent.py" -v
python "$AUDIT/test_qa01_r2_independent.py" -v
python "$AUDIT/test_qa01_r3_independent.py" -v
```

최초 ZIP에 대한 비교는 해당 추출본의 src를 PYTHONPATH로 설정하고 동일 신규 코드의 J08~10 테스트만 지정. 파일별 해시 old_sha256.txt/new_sha256.txt, 변경 change_manifest.txt. 실제 추출 파일과 ZIP 206/206 일치. Windows 결과는 사용자 제출 요약 427/427 및 34/34이며 독립 실행 아님. Windows 신규 설치 및 M04 실제 경로 재시험, 이번 Linux 설치본 재실행, 성능 재측정은 하지 않음.
