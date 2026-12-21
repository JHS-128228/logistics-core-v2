# 실제 독립시험 및 재현 방법
Linux Python 3.13.5, nobody, -S. 운영 API/DB/CompanyData/실제 인증정보 없음. Python 환경의 모의 HTTP guard 및 합성 데이터만 사용.

| 시험 | 실행 | 정상 | 실패 | 오류 |
|---|---:|---:|---:|---:|
| 개발 DATA01/02 | 98 | 98 | 0 | 0 |
| QA04 원본 | 20 | 20 | 0 | 0 |
| QA04-R1 원본 | 10 | 9 | 0 | 1 |
| QA04-R2 원본 | 10 | 10 | 0 | 0 |
| WINFIX 원본 | 4 | 4 | 0 | 0 |
| 독립 신규 | 11 | 8 | 3 | 0 |
| 합계 | 153 | 149 | 3 | 1 |
기존 B07 오류는 취약 기대 시험에서 방어 성공으로 차단된 기지 상태. C09는 현재 CLI 무조건 차단에 의해 정상 종료, F08 수정 증거 아님. B08/B09 성공은 기존 취약/위험을 기대한 진단 결과. Windows 98 PASS는 제출 요약으로 독립 실행 합산 제외.

| ID | 내용 | 결과 |
|---|---|---|
| H01 | 합성 pilot 9개 +504, bytes 불변, vendor 불일치 및 hash 변조 차단 | PASS |
| H02 | 진단용 비정상 응답 포함한 9개 파일의 적격 수 확인 | FAIL F10 |
| H03 | 취소와 반품 별개 접수번호, 반품 단건 대상 | FAIL F09 |
| H04 | 최초 HTTP429 후 전 구역 차단 | PASS |
| H05 | 네이버 실제 인증 코드(합성 bcrypt 및 모의 HTTP), 60회 및 9/40/11 독립 소진 | PASS |
| H06 | HTTP504 동일 요청/배치 순서 변경 중복 및 금지 route 차단 | PASS |
| H07 | 반복 커서 중복 전송 차단과 부분 표시 | FAIL F11 |
| H08 | 실제 POSIX 동시 배타 파일 생성, 한 승자 | PASS |
| H09 | 모든 잠금 CLI 및 민감 접근 차단 | PASS |
| H10 | 공식 문맥 ID 추출과 receiver ID 제외, 0 제외 | PASS |
| H11 | 양 채널 실제 run_live 흐름(Windows 경계/인증/전송 모의), 별도 run, 원본 해시 유지, 두 번째 실행 0회 | PASS |

## 재현
비민감 후보만 별도 temp 경로에 추출. `QA04_PROJECT=/path/to/extracted`, `PYTHONPATH=/path/to/extracted/src`, `PYTHONDONTWRITEBYTECODE=1` 설정. 일반 사용자로 실행.
```
cd /path/to/extracted
python -S -m unittest discover -s tests/unit -p 'test_data0*.py' -v
python -S /path/to/audit/test_followup_independent.py -v
python -S /path/to/QA04/test_qa04_independent.py -v
python -S -m unittest discover -s /path/to/QA04_R1 -p test_qa04_r1_independent.py -v
python -S /path/to/QA04_R2/test_qa04_r2_independent.py -v
python -S /path/to/QA04_WINFIX/test_winfix_independent.py -v
```
감사 원본 시험은 동봉본 `docs/qa` 각 폴더의 동일 파일로 재현 가능. 원문 로그 및 신규 코드 함께 보존. R1 원본은 __main__ 진입점이 없어 discover로 실행했다. 초기 H02 진단에서 8개 반환 수량을 확인한 후 최종 시험은 기대 안전 차단을 명시하도록 정리했다. H11 추가 후 전체 신규 시험 재실행. 모든 실패 원문은 최종 로그에 있음.
