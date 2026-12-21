# QA-04-R2 독립 시험 결과

Linux Python 3.13.5, 일반 사용자 nobody, `-S`, `PYTHONDONTWRITEBYTECODE=1`, 격리 임시 프로젝트. 실제 API, 실제 DB, 실제 인증값, 실제 CompanyData 미사용. HTTP는 모의 전송. 임시 폴더의 CompanyData라는 이름은 합성 경계 시험용. 제품 코드 수정 없음.

| 시험 묶음 | 실행 | unittest OK | 실패 | 오류 | 기록 |
|---|---:|---:|---:|---:|---|
| 개발 DATA-01/02 | 75 | 75 | 0 | 0 | developer_suite.txt |
| 최초 독립 QA04 | 20 | 20 | 0 | 0 | QA04_replay.txt |
| R1 독립 원본 | 10 | 9 | 0 | 1 | QA04_R1_replay.txt |
| R2 신규 독립 | 10 | 9 | 1 | 0 | new_suite.txt |
| 합계 | 115 | 113 | 1 | 1 | 위 원문 |

R1 B07 오류는 과거 취약한 읽기를 기대한 진단이 이제 차단된 것. 신규 C07 안전성 합격 시험으로 확인. R1 B08/B09는 위험 재현 성공이지 안전성 통과 아님. R1 기준 비교 C09 1건 실패는 R2 집계에서 제외.

| ID | 시나리오 | 독립 기대 | 결과 |
|---|---|---|---|
| C01 | 전송 전 거부+10회 상한 | 10회 모의 전송, 11개 event, 원본 10개 및 부분 검증 | PASS |
| C02 | 거부 intent에 attempted=true | 불일치 차단 | PASS |
| C03 | 거부 기록에 대응 없는 원본 | 차단 | PASS |
| C04 | 실제 기록 10회, index 상한 9 | 차단 | PASS |
| C05 | run_live의 양 채널 모의 수집, 실제 authenticate 함수 | 쿠팡 10, 네이버 인증 1+조회 9, ZIP 없음 | PASS |
| C06 | 마지막 10회째 429 | 11번째 없음, 429 원인 유지 및 회수 | PASS |
| C07 | 검사 후 심볼릭 링크 교체 | 교체 파일 내용 읽기 차단 | PASS |
| C08 | 검사 후 일반 부모 디렉터리 교체 | 다른 파일 읽기 차단 | PASS |
| C09 | 구조 보고서 child의 private ACL 거부 조건 | 보고서 생성 전 차단 | FAIL: 종료 0, 보고서 생성; F08 |
| C10 | preflight ACL 실패 | credentials/Client 접근 전 중단 | PASS |

C05는 실제 인증 함수의 요청 구성 및 응답 검증 경로를 사용했으나 bcrypt 기본 연산, HTTP, Windows ACL 및 native 경로 guard는 모의. 인증 실증이나 Windows 시험으로 간주 금지. C09 Windows ACL 판정만 모의, 실제 CLI/보고서 생성 경로 실행. C07/C08 Linux 직접 실행. Windows는 제출 요약만 검토.

재현 명령(추출 프로젝트에서, $AUDIT는 감사 패키지 압축 해제 경로):
```sh
export QA04_PROJECT="$PWD" PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
python -S -m unittest discover -s tests/unit -p 'test_data0*.py' -v
python -S -m unittest discover -s docs/qa/QA04 -p test_qa04_independent.py -v
python -S -m unittest discover -s docs/qa/QA04_R1 -p test_qa04_r1_independent.py -v
python -S -m unittest discover -s "$AUDIT" -p test_qa04_r2_independent.py -v
python -S scripts/prepare_data02.py --plan
```
감사 실행 시 `runuser -u nobody -- env ...`로 일반 사용자 실행. Windows 참고용 `windows_boundary_probe.py`는 감사자가 작성한 추가 증거 수집 도구로 문법 확인 및 Linux WINDOWS_REQUIRED 분기만 실행, Windows 실행 미실시. 실제 사용 전 잠금 유지 상태에서 대상 PC 프로젝트 루트에서 실행. 원본/인증 파일 접근 없이 8개 기준 파일, 실제 import CORE 경계 모듈 3개, 폐기용 파일 읽기/쓰기, 부모 rename 차단, 파일 replace/write 차단 확인. 기존 동등한 증거가 있으면 대체 가능. 전체 75개 재실행은 필수로 요구하지 않음.
