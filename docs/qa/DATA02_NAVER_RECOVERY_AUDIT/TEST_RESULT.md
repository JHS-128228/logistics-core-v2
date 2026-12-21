# 독립 시험 결과 및 재현

| 시험 | 결과 |
|---|---|
| 개발 DATA-01·02 | 113/113 |
| 기존 H | 11/11 |
| 기존 I | 6/7 (F12 기존 실패) |
| WINFIX W | 4/4 |
| 신규 J | 11/11 |
| 전체 | 145/146, 신규 실패 없음 |

| ID | 독립 시나리오 | 결과 |
|---|---|---|
| J01 | 실제 인증 함수 코드 경로, 모의 bcrypt/HTTP, 52회 및 8 route | PASS |
| J02 | 1개 정상 원본 후 401/403/429, 각각 3회(인증 포함) 종료 | PASS |
| J03 | 인증 401/403/429, 조회 0, index 보존 | PASS |
| J04 | 선행 ID 부족 시 추측 조회 없음 | PASS |
| J05 | 기존 키·실패 중복 및 금지 route 차단 | PASS |
| J06 | 이전 403 대신 404, 일치하는 journal이라도 실행 전 차단 | PASS |
| J07 | 기존 쿠팡 진단 원본 해시 변조, 인증 전 차단 | PASS |
| J08 | 75개 합성 원본·11개 네이버 적격 자료 재사용, 두 스레드 경쟁 한쪽만 52회 전송, 기존 파일 해시 보존 | PASS |
| J09 | 잠금/승인 플래그/다른 run 차단, 민감 접근 없음 | PASS |
| J10 | 중간 KeyboardInterrupt, 새 원본 1개 보존, marker 유지 및 재시도 0 | PASS |
| J11 | 기존 followup marker 불일치, 인증 접근 이전 차단 | PASS |

재현: 감사 ZIP의 소스·시험·문서만 격리 복사한 프로젝트 루트에서 일반 사용자로 실행. `$AUDIT`은 본 감사 패키지 추출 경로. `$PWD`는 격리 프로젝트 루트. 실제 경로 및 인증값을 설정하지 않는다.

```sh
export PYTHONDONTWRITEBYTECODE=1
export QA04_PROJECT="$PWD"
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD/tests/unit:$AUDIT"
python -S -m unittest discover -s tests/unit -p 'test_data0*.py' -v
python -S "$AUDIT/test_recovery_independent.py" -v
```
기존 회귀는 prior_replay.txt 참고. 시험 원문 developer_suite.txt, independent_suite.txt, prior_replay.txt. 신규 시험은 이전 독립 pilot fixture helper(test_followup_r1_independent.py)를 포함해 재현 가능. Windows/실제 네이버 호출 미실행.
