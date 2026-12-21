# QA-03 독립 시험 결과

## 환경 및 범위
Linux, Python 3.13.5, SQLite 3.46.1. 일반 사용자 nobody 권한, 독립 임시 합성 DB/파일. 원본 소스 읽기만, bytecode 생성 금지. 원본 ZIP에서 선별 추출한 `/tmp/qa03src`. 운영 DB/CompanyData/API 호출/인증정보 사용 없음. ZIP의 가상환경을 사용하지 않음.

| 시험 | 실행 수 | 통과 | 실패 | 비고 |
|---|---:|---:|---:|---|
| 제공 테스트 직접 실행 |499|499|0|38.871초, 1000회 연결 반복 포함|
| QA01 최초 원본 |38|35|3|R01/R02/R03 기존 직접 호출 위험|
| QA01 R1 |14|14|0||
| QA01 R2 |13|13|0||
| QA01 R3 |6|6|0||
| QA02 최초 |18|18|0||
| QA02 R1 |10|10|0|J08~10은 제한 진단 3건 포함|
| QA03 신규 |12|9|3|2.492초; 아래 K01~12|
| Adapter gap 진단 |1|해당 없음|해당 없음|제한 확인, 안전성 합격 아님|
| Linux 신규 설치본 workflow 시험 |미완료|54개 ok 출력 확인|판정 불가|도구 60초 시간 제한 종료; 전체 통과 미보고|

기존 99개 독립 시험 중 96개 통과(제한 진단 3개 포함), 3개 기존 실패. 신규 12개는 이전 시험과 별도. Windows 제공 기록 499 PASS, 110.613초, 43개 해시, 1000회 연결은 사용자 측 증거; 직접 실행하지 않음. 기존 QA01 직접 호출의 barrier 기반 R01 실패는 현 관리형 위험의 신규 결함과 동일시하지 않음. `developer_suite.txt`, `prior_replay.txt`, `independent_suite.txt` 원문 참조.

## 신규 기대값/결과
| ID | 독립 기대값 | 실제 결과 |
|---|---|---|
| K01 | 최초 실패 시 Session 없음, 동일 Q01 E02 정상 재개 | 통과 |
| K02 | P/F 빈 Run 금지; F만 CLOSED; Sync 강제 없음 | 통과 |
| K03 | NV 미해결 원본은 CP 실행/정상 종료 방해하지 않음 | 통과 |
| K04 | 동일 receipt 재접속 후 raw/log 동일 참조·행 회수, 1건 | 통과(정상 저장 후 재접속; 이 시험 자체는 실제 ACK 유실 주입이 아님) |
| K05 | 실제 child os._exit(47) after begin Commit, 동일 작업 ID/history, 재실행 없음 | 통과 |
| K06 | Audit 삽입 오류 시 작업/registry 모두 rollback 및 긍정적 미반영 | 통과 |
| K07 | 이력 불일치 확인 후 DB 보존 | 실패, DB 삭제 F01 |
| K08 | Audit 누락 DB backup 승인 금지 | 통과 |
| K09 | 이미 수신한 기존 예약 응답을 pause 후 보존 | 실패 ARTIFACT_EXECUTION_NOT_ACTIVE F02 |
| K10 | 미예약 일반 API 시도 성공 로그 차단 | 실패, 정상 append F03 |
| K11 | 전일 CLOSED/오늘 OPEN 원자 반영 및 backup/비활성 restore digest 일치 | 통과 |
| K12 | 예약 후 적용 전 인터럽트, 재접속 UNKNOWN 유지/새 명령·cleanup 차단 | 통과 |

## 재현 명령
선별 추출본(운영·가상환경 제외)을 `ROOT`, 산출물 폴더를 `AUDIT`로 둔다. 일반 사용자 권한으로 실행한다.
```sh
cd "$ROOT"
export PYTHONPATH="$ROOT/src"
export PYTHONDONTWRITEBYTECODE=1
python -m unittest discover -s tests/unit -p 'test_core_*.py' -v
python "$AUDIT/test_qa03_independent.py"
python "$AUDIT/probe_adapter_gap.py"
```
기존 독립 테스트는 각 QA 패키지의 변경 없는 원본을 동일 PYTHONPATH에서 실행. 초기 신규 시험 코드의 sqlite3 테스트용 연결에 ResourceWarning이 발생하여 검사 코드만 contextlib.closing으로 보완 후 재실행. 초기 및 최종 로그 모두 보존. 초기 3개 실패와 최종 3개 실패 일치; 제품 소스 변경 없음. 일부 의도적으로 보류된 임시 루트는 증거 보존 계약에 따라 삭제하지 않음.

## 패키지 설치
현재 소스 별도 복사본에서 `python -m pip wheel --no-index --no-deps --no-build-isolation`, `python -m pip install --no-index --no-deps --target <isolated>` 실행. 설치 17/17 모듈 해시 일치. 일반 사용자로 `test_core_workflow*.py` 추가 실행 중 도구 제한 60초에 도달하여 종료. 54개 ok 출력만 확인, 전체 성공 또는 완료로 집계하지 않음. 원문 install_linux.txt. 현재 Windows 신규 설치는 미확인.
