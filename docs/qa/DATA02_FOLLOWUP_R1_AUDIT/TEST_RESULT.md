# 실제 시험 기록
환경 Linux Python 3.13.5, 일반 사용자 nobody, 격리 임시 디렉터리, 합성 데이터/모의 전송. 제품 코드 수정 없음. `QA04_PROJECT`는 ZIP의 관련 소스/시험/문서 추출 폴더. `PYTHONPATH=$QA04_PROJECT/src:$QA04_PROJECT/scripts`, `PYTHONDONTWRITEBYTECODE=1`, `python -S` 사용.

| 실행 | 전체 | 정상 종료 | 실패 | 오류 |
|---|---:|---:|---:|---:|
| developer_suite.txt |105|105|0|0|
| prior_suite.txt |11|11|0|0|
| QA04_replay.txt |20|20|0|0|
| QA04_R1_replay.txt |10|9|0|1|
| QA04_R2_replay.txt |10|10|0|0|
| QA04_WINFIX_replay.txt |4|4|0|0|
| new_suite.txt |7|6|1|0|
| 총계 |167|165|1|1|

B07 기존 진단은 수정된 안전 차단 동작으로 오류. B08/B09 등 기존 위험 진단 정상 종료는 안전성 합격을 뜻하지 않는다. baseline_I07.txt는 이전 ZIP 대상 1개 별도 실패로 총계 제외. Windows 105개는 제출 요약만 확인, Linux 제출 원문과 직접 실행 결과 구분.

| ID | 기대 결과 | 실제 |
|---|---|---|
| I01 | CANCEL 및 상충/None 제외, RETURN 문맥 누락은 요청 근거로 허용, 철회 배치 별도 | PASS |
| I02 | 이후 목록에서 상충 ID 관측 시 추가 상세 후보에서 제외 | PASS |
| I03 | 적격 수 동일해도 승인된 504/중단 사유 불일치 시 거부 | PASS |
| I04 | 반복 커서 후 429 발생 시 index 429, 요약 반복 사유 보존 | PASS |
| I05 | A→B→A 커서 순환 3회만 전송하고 부분 상태 | PASS |
| I06 | 승인되지 않은 CLI run은 저장소/인증 접근 전 거부 | PASS |
| I07 | 이미 철회된 71 단건 제외, 정상 72 조회 | FAIL (71,72 전송), F12 |

재현(격리된 후보 폴더에서 일반 사용자 실행):
```
export QA04_PROJECT=/path/to/isolated/project
export PYTHONPATH="$QA04_PROJECT/src:$QA04_PROJECT/scripts"
export PYTHONDONTWRITEBYTECODE=1
cd "$QA04_PROJECT"
python -S -m unittest discover -s tests/unit -p 'test_data*.py' -v
python -S /path/to/audit/prior_independent.py -v
python -S /path/to/audit/test_followup_r1_independent.py -v
python -S scripts/data02_followup.py --plan
```
기존 QA04/R1/R2/WINFIX 시험은 각 기존 독립 시험 폴더에서 해당 파일만 `python -S -m unittest discover -s <folder> -p <filename> -v`로 재실행. 원본을 수정하지 않았다. I07 이전 버전 재현은 QA04_PROJECT/PYTHONPATH만 이전 추출 폴더로 변경하여 `python -S /path/to/audit/test_followup_r1_independent.py Independent.test_I07_known_withdrawn_receipt_not_detail -v`. 실제 API/DB/CompanyData/인증 접근 없음.
