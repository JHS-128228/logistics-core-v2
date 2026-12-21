# QA-03-R1 독립 시험 결과

환경: Linux, Python 3.13.5, SQLite 3.46.1. 실행 사용자 nobody(일반 사용자). 제품 파일을 변경하지 않고 별도 추출 후 합성 데이터만 사용. 신규 시험은 감사자가 작성한 기대 결과를 기준으로 판단.

| 시험 | 실행 | 통과 | 실패 | 오류/skip |
|---|---:|---:|---:|---:|
| 신규 Linux wheel 설치본 unit | 513 | 513 | 0 | 0 |
| 최초 QA-03 독립 원본, 설치본 | 12 | 12 | 0 | 0 |
| QA-01 독립 원본 | 38 | 35 | 3 | 0 |
| QA-01-R1 | 14 | 14 | 0 | 0 |
| QA-01-R2 | 13 | 13 | 0 | 0 |
| QA-01-R3 | 6 | 6 | 0 | 0 |
| QA-02 독립 원본 | 18 | 18 | 0 | 0 |
| QA-02-R1 | 10 | 10 | 0 | 0 |
| 신규 QA-03-R1 독립 | 8 | 7 | 1 | 0 |

이전 99개 중 96 통과/3 실패. QA-01 F06_different_suffix_concurrent, F16_log_duplicate_record, F19_directory_swap_publish는 직전 감사와 같은 R01/R02/R03 위험 사례(직접 호출 경로). QA-02-R1 10개 중 J08~J10은 제한 재현 진단. 성공은 제한 해결 의미 아님. baseline 비교 L07은 별도 최초 버전 1개 실패이며 후보 집계에 합산하지 않음.

설치 시험: 47개 manifest 일치, wheel 내 17개 소스 파일 일치, `-I` 신규 venv의 비편집 설치 및 설치 import 경로·17개 모듈 바이트 검증. 513개 8.858초, 독립 12개 0.739초, 종료코드 모두 0. 기존 1000회 실연결·rename/delete 시험 포함 직접 실행 통과. Windows 525는 사용자 제공 발췌/JSON, 직접 실행 아님.

## 신규 시험 (독립 기대값 및 결과)
| ID | 시나리오 / 기대 | 실제 |
|---|---|---|
| L01 | 사전 관측 없는 audit 손상, DB/raw/JSONL 전부 보존 | 통과, 바이트 동일 |
| L02 | 정상 미완료 cleanup 차단, 정상 완료 후 삭제 | 통과 |
| L03 | pause 명령 예약 후 인터럽트, 이전 요청 바이트 보존, 신규 예약/업무 완료 금지 | 통과 |
| L04 | FAILED 후 재접속·같은 바이트 재사용·다른 바이트 차단·정상 재개 | 통과 |
| L05 | 잘못된 REQ/A 실패 로그도 차단, 등록된 로그의 정상 대사 | 통과 |
| L06 | 정상 로그에 대응하는 예약을 장애 주입으로 삭제, 대사 거부 및 기존 로그 보존 | 통과 |
| L07 | 알려진 ledger 불일치 뒤 신규 요청 intent 기록 금지 | 실패: 0건 기대, 실제 1건. 최초 버전도 동일 실패 |
| L08 | 미응답 실패 로그 후 RESERVED 유지, 미반영 확정 없는 재개 금지 | 통과(안전한 보류, R05 정상 종결의 미구현은 별도) |

## 재현 명령
추출 루트 `/tmp/qa3r1`에서 다음을 수행(경로는 실행 환경에 맞춤). 보관된 wheel/manifest 및 원래 단위 시험으로 설치 검증하며 기존 ZIP의 .venv 미사용.

```sh
cd /tmp/qa3r1
runuser -u nobody -- python -X utf8 scripts/qa03_remediation_check.py
runuser -u nobody -- env PYTHONPATH=/tmp/qa3r1/src PYTHONDONTWRITEBYTECODE=1 python /mnt/data/QA03_R1/test_qa03_r1_independent.py
# 이전 독립 시험 각각 동일 환경에서 python <감사 원본 경로> 실행
# 최초 QA-03 비교용 소스는 /tmp/qa3base/src에 별도 추출
runuser -u nobody -- env PYTHONPATH=/tmp/qa3base/src PYTHONDONTWRITEBYTECODE=1 python /mnt/data/QA03_R1/test_qa03_r1_independent.py Independent.test_L07_known_corruption_must_block_new_request_intent
```

실행 원문: install_suite.txt(명령/종료코드/설치 검증 및 525개), prior_replay.txt(99개), new_suite.txt(8개), baseline_L07.txt(최초판 비교). integrity_result.txt(검사 전후 소스 271개와 manifest 47개 일치).

한계: 실제 Windows/NTFS 직접 실행, 전원 차단, 실제 운영 환경 규모, 전체 문장별 요구사항 추적/변이 테스트 미실시. 검사 대상 소스 및 문서 내용 변경 없음.
