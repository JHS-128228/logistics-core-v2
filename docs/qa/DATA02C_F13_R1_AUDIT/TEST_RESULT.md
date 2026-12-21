# 독립 시험 결과

환경: Linux Python 3.13.5, 일반 사용자 nobody, PYTHONDONTWRITEBYTECODE=1, 격리 추출본. 운영 접근 금지. 시험의 Windows native 경계는 모의. 개발 fixture 일부 재사용, 신규 기대값·장애 주입 독립 설계.

| 시험 | 결과 | 로그 |
|---|---|---|
| 제출본 DATA-01/02 | 132/133, 기존 잠금 전제 실패 1 | active_suite.txt |
| 메모리 잠금 정책 DATA-01/02 | 133/133 | locked_suite.txt |
| 기존 독립 Q01~10 | 10/10 | prior_suite.txt |
| 신규 R01~06 | 6/6 (5 수락/1 한계 진단) | new_suite.txt |
| 이전 ZIP Q10 | 0/1, 결함 재현 | baseline_Q10.txt |
| 해시 도구 및 PLAN | 후보6/CORE3, 26/643/6 | hash_probe.txt |

재현 명령(추출된 후보 루트, Linux):
```
export PYTHONPATH=src:scripts:tests/unit:/path/to/audit
export PYTHONDONTWRITEBYTECODE=1
python -B -S -m unittest discover -s tests/unit -p 'test_data0*.py' -v
python -B -S -c 'import data02_followup as f,unittest,sys; f.RECOVERY_ENABLED=False; r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests/unit",pattern="test_data0*.py")); sys.exit(not r.wasSuccessful())'
python -B -S -m unittest -v test_business_independent
python -B -S -m unittest -v test_f13_r1_independent
python -B -S docs/qa/data02c_r1_hash_check.py
python -B -S scripts/data02_business_probe.py --plan
```
이전 (4).zip 추출 루트에서 동일 PYTHONPATH 구성 후 `python -B -S -m unittest -v test_business_independent.BusinessIndependent.test_Q10_index_changed_between_validation_and_consumption` 실행: Stop not raised (예상된 결함 재현).

R01 모든 126개 route/object 순서·내용 비교, 원본 해시 불변. R02 정상 파일 변경 후 검증 객체 사용, 새 값 미소비. R03 양 채널 진단 파일의 분류 동일한 bytes 변경 차단. R04 loader 적격이더라도 승인 중단 사유 다르면 차단. R05 늦은 index 변경 시 안전 BLOCKED, stderr 없음. R06 이미 소비한 폴더의 변경을 다시 검사하지 않음(한계 진단).

Windows 사용자 제출 업무 15/15, 구조 5/5만 확인. Windows 직접 실행/전체 회귀 미실시. 133개 전체 CORE 아님. 파일 540/540 불변, 실제 API/DB/인증정보/CompanyData 접근 없음.
