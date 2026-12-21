# 실행 기록 및 시험 결과

Linux Python 3.13.5, UID nobody. 선별 추출된 512개 소스/시험/문서 파일 검사 전후 해시 동일. 운영 자료 미사용. 실제 HTTP 호출 없음. 전체 CORE 재실행 없음. Windows 신규 8/8은 사용자 제출 요약.

## 개발 시험
- 실제 제출 활성화 소스: 125/126, 실패 test_cli_locks_and_explicit_approval (RECOVERY_ENABLED=True, 이전 승인 활성화 상태). 신규 business 8/8, structure 5/5 모두 통과. active_suite.txt.
- 프로세스 내부에서만 RECOVERY_ENABLED=False 적용: 126/126. 기존 정책의 회귀 확인용이며 현재 파일 자체의 126개 통과를 주장하지 않음. locked_policy_suite.txt.
- --plan 및 실제 verify_code(project) 직접 성공: 26 route/643 candidate paths/6 joins, live_calls=0, export_created=false, report_written=false.

## 신규 독립 시험
| ID | 시나리오 | 결과 |
|---|---|---|
| Q01 | 643개 각 후보 경로에 synthetic sentinel 및 동적 키, 제한 출력 어휘 | PASS |
| Q02 | 7종 자료형 혼합, 빈 배열/null/미관측, 점 포함 literal key | PASS |
| Q03 | 6개 관계 × 5개 일치 범주 및 순서 독립 | PASS |
| Q04 | 잘못된 ID/leading zero/float/bool/대소문자 SKU 비정규화 | PASS |
| Q05 | 주문 경로 및 문맥 밖 식별값 배제 | PASS |
| Q06 | 실제 코드 검증, plan/no-confirm no-read | PASS |
| Q07 | 예외/KeyboardInterrupt 고정 stage 출력, stderr 미노출 | PASS |
| Q08 | 126개 합성 원본 전체 분석, 원본 해시 보존/쓰기/인증/전송/DB/반출 차단 | PASS |
| Q09 | 심볼릭 링크 및 result journal 불일치 차단 | PASS |
| Q10 | 검증 직후 index의 동일 route event 중복 대입 | FAIL (F13) |

독립 9/10. Q10의 추가 진단은 별도 기록, 집계에 중복 합산 안 함. Q01은 후보 경로 탐색 및 출력 제한의 기계적 검증이며 공식 스키마 전체의 타당성 검증 아님. Q08/Q09/Q10의 기존 합성 fixture 생성 코드는 일부 재사용. 실제 Windows guard/ACL은 모의. Linux 파일 처리와 hash/journal 검사는 실제 수행.

## 재현 명령 (감사용 추출 프로젝트 루트, 운영 환경 아님)
```
PYTHONPATH=src:scripts:tests/unit python -B -m unittest discover -s tests/unit -p 'test_data*.py' -v
PYTHONPATH=src:scripts:tests/unit python -B -c 'import data02_followup as f,unittest; f.RECOVERY_ENABLED=False; r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests/unit",pattern="test_data*.py")); raise SystemExit(not r.wasSuccessful())'
PYTHONPATH=src:scripts:tests/unit:/path/to/audit python -B -m unittest test_business_independent -v
PYTHONPATH=src:scripts:tests/unit python -B scripts/data02_business_probe.py --plan
```
실제 원본 분석 명령은 감사 환경에서 실행하지 않았다. 모든 시험 및 소스 해시 확인 기록은 패키지 내 txt 참조.
