# QA-04-R1 독립 시험 결과

환경: Linux Python 3.13.5, nobody, bytecode 생성 금지. 별도 임시 추출본 및 합성 경로. 실제 API/CompanyData/운영 DB/실제 인증정보 없음. 제품 수정 없음.

| 시험 | 전체 | unittest ok | error |
|---|---:|---:|---:|
| DATA-01 10 + DATA-02 39 + R1 14 | 63 | 63 | 0 |
| 기존 QA04 독립 원본 A01~20 | 20 | 20 | 0 |
| 신규 독립 B01~B10 | 10 | 9 | 1 |
| 합계 | 93 | 92 | 1 |

신규 ok 9개 중 3개는 위험 진단 B07~09이며 안전성 합격은 6개. B03은 ERROR(Stop INVALID_READ_QUERY)로 유지한다. Windows 자체 63/63은 제출 요약만 확인, 독립 집계 제외. 별도 cursor_diagnostic는 시험 수 합산 제외.

| ID | 독립 기대 및 실제 |
|---|---|
| B01 | 실제 형식2 journal로 생성된 합성 배치 replay, 네트워크 차단, 원본 동일: PASS |
| B02 | 첫 성공→429, 모의 호출 2회에서 중단, raw/커서/오류 증거 회수: PASS |
| B03 | 잘못된 커서가 전송되지 않고 유효 원본 검증 유지: ERROR; 전송 차단은 정상, replay 전체 INVALID_READ_QUERY |
| B04 | 비정상 봉투의 raw 정확 보존 및 ID discovery 배제: PASS |
| B05 | dynamic key/type/secret 필드 차단: PASS |
| B06 | 공개 변경 코드 13개 보존, 미등록 값 치환 및 집계: PASS |
| B07 | read_safe 검사 직후 합성 파일 교체로 다른 파일 읽기: 기존 R03 진단 재현 |
| B08 | ZIP 검사 이후 합성 stage 교체 시 미승인 항목 발행: 기존 R03 진단 재현 |
| B09 | 합성 1.25 → 1.25의 결정론적 난수 주입: QA04-R01 진단 재현 |
| B10 | index 없는 부분 원본의 로컬 구조 검토 및 네트워크 금지: PASS |

## 재현 명령(격리된 테스트 복사본)
```
cd /tmp/qa04r1audit
runuser -u nobody -- env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tmp/qa04r1audit/src python -S -m unittest discover -s tests/unit -p 'test_data0*.py' -v
runuser -u nobody -- env QA04_PROJECT=/tmp/qa04r1audit PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tmp/qa04r1audit/src python -S -m unittest discover -s docs/qa/QA04 -p test_qa04_independent.py -v
runuser -u nobody -- env QA04_PROJECT=/tmp/qa04r1audit PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tmp/qa04r1audit/src python -S -m unittest discover -s /mnt/data/QA04_R1 -p test_qa04_r1_independent.py -v
runuser -u nobody -- env PYTHONDONTWRITEBYTECODE=1 python -S scripts/prepare_data02.py --plan
```
경로는 감사 환경 예시이며 다른 PC에서는 격리 추출본 경로로 바꾼다. --plan만 실행하고 --collect/--replay 실제 활성화하지 않는다. 원본 로그 developer_suite.txt, prior_suite.txt, new_suite.txt, cursor_diagnostic.txt, plan.json 참조.
