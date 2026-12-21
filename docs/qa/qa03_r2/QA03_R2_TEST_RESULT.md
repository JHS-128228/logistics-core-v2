# QA-03-R2 독립 시험 결과

대상 SHA-256 `8e2f36f9d3e71dc1a3c5643de97b93c5dcf4aa965baa915ee59bac8d574f2f22`. Linux Python 3.13.5, SQLite 3.46.1, nobody. 설치 검증 runner는 검토 후 독립 실행하였고 제품 소스는 변경하지 않았다.

| 시험 | 전체 | 통과 | 실패 |
|---|---:|---:|---:|
| 신규 wheel 설치 단위 | 521 | 521 | 0 |
| 신규 wheel 설치 QA03 원본 | 12 | 12 | 0 |
| 신규 wheel 설치 QA03-R1 원본 | 8 | 8 | 0 |
| 과거 QA01(최초) | 38 | 35 | 3 |
| QA01-R1 | 14 | 14 | 0 |
| QA01-R2 | 13 | 13 | 0 |
| QA01-R3 | 6 | 6 | 0 |
| QA02 | 18 | 18 | 0 |
| QA02-R1 | 10 | 10 | 0 |
| 신규 독립 M01~06 | 6 | 6 | 0 |
| **합계** | **646** | **643** | **3** |

QA01의 실패는 기존 test_F06_different_suffix_concurrent, test_F16_log_duplicate_record, test_F19_directory_swap_publish. 기존 위험 유지, 새 회귀 아님. QA02-R1의 J08~J10은 기존 인터페이스 제한을 재현하는 진단 시험. 별도 R1 기준본 3개 진단 실패는 R2 합계에 미포함. Windows 541개 제출 기록은 독립 실행 합계에 미포함.

## 신규 독립 시험
| ID | 조건 | 독립 기대값 | R2 결과 | R1 비교 |
|---|---|---|---|---|
| M01 | dispatch 행 제거 후 cleanup 확인 | 다른 계정도 신규 예약 차단, DB 바이트 유지 | PASS | FAIL |
| M02 | 실제 COMMIT 후 ACK 유실; 임시 read-only history에서 감사 누락 | 원래 store hold 반영, 추가 예약 차단 | PASS | FAIL |
| M03 | 기존 command key를 다른 계정으로 충돌 요청 | 정상 충돌 처리 후 정상 저장·완료 | PASS | 미실행 |
| M04 | audit evidence_ref 변조, 기존 원본/로그와 미확정 예약 | 기존 증거 읽기/bytes 보존, 신규 raw/log 쓰기 차단 | PASS | FAIL |
| M05 | 정상 FAILED 이후 수신 bytes 보존 | 새 요청 차단, 기존 응답 저장 및 E02 재개 | PASS | 미실행 |
| M06 | 일시적인 history SQLite OperationalError | 손상 hold와 구별, 이후 정상 조회/업무 | PASS | 미실행 |

## 실행 재현
추출된 프로젝트에서 일반 사용자 권한으로 다음 실행(실제 운영 경로 사용 금지):
```
python -X utf8 scripts/qa03_r2_check.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python /path/to/test_qa03_r2_independent.py
```
과거 원본 6개는 별도 감사 자료에서 `PYTHONPATH=src`로 각각 실행. 기준본 비교는 별도 R1 추출 소스에 같은 독립 코드의 M01/M02/M04만 지정하여 실행. 실행 원문 별첨 install_suite.txt, prior_replay.txt, new_suite.txt, baseline_discrimination.txt. 제출 Windows 증거 검토 결과는 evidence_review.txt.

Windows 직접 실행 미수행. 현재 Windows 증거는 동일 wheel/manifest, 하위 6개 종료코드 0, 동일 시험명 541개, 최종 JSON 확인. 최상위 runner 종료코드는 미기록으로 유지하며 재구성하지 않는다.
