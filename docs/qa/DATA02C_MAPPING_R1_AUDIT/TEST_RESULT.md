# 독립 시험 실행 결과
Linux Python 3.13.5 / SQLite 3.46.1 / openpyxl 3.1.5 / UID nobody. 추출한 소스·시험·문서·설정 파일만 사용, 실제 운영 자료 미접근. 실제 파일 읽기 및 파싱/메모리 DB는 합성 자료에서 실행, Windows ACL/native 경계는 모의. 제품 소스 변경 없음.
- 제출본 그대로 DATA-01·02 158/159, 8.354초. 실패 test_cli_locks_and_explicit_approval(기존 RECOVERY_ENABLED=True, 테스트는 False 전제).
- 잠금 변수 프로세스 메모리에서만 False 설정: 159/159, 8.183초. 제출 소스 상태와 별도 집계.
- 기존 M01~M17 17/17, 1.681초(이전 감사 원본 직접 사용, 제출 사본과 바이트 일치). F14 M04/M05, F15 M06/M07, F16 M13 및 M10/M11/출력/DB 쓰기 거부 회귀 모두 통과.
- Q01~Q10/R01~R06 16/16, 5.136초. R06 기존 전역 snapshot 한계 진단 포함.
- 신규 S01~S08 7/8, 0.033초, S08 두 subtest 실패. 별도 baseline S08도 두 subtest 실패. echo_diagnostic.txt 참조. 신규 실제 개인정보/원본 사용 없음.

| ID | 독립 시나리오 | 결과 |
|---|---|---|
| S01 | 정상 sparse sheet 및 좌표 초과/중복/역순/행 불일치 | PASS |
| S02 | 작은 상한 주입(행/셀), dimension 부재 | PASS |
| S03 | CP949 탭 자료 제목/빈 행 후 변경된 별칭 헤더, 정상 코드 보존 | PASS |
| S04 | 쿠팡 정상+불완전/충돌/코드 없음/대상 부재/미확보 및 순서 불변 | PASS |
| S05 | 그룹 구성 정상이나 옵션 서명 불완전, 원상품 옵션 불완전의 보수적 분류 | PASS |
| S06 | 독립 고유쌍 oracle, 양방향 다중성, 중복·역순 불변, 민감값 출력 없음 | PASS |
| S07 | 네이버 그룹 주문·상품/표 옵션의 관계 단위 분리 | PASS |
| S08 | 명시적으로 잘못된 상세 echo ID 거부(원상품·그룹) | FAIL F17 |

## 재현 명령
추출 후보 루트에서 PYTHONPATH=src:scripts:tests/unit:<audit-dir>:<audit-dir>/replay_source 설정. `python -B -m unittest discover -s tests/unit -p 'test_data*.py' -v`; 잠금 모의 `python -B -c 'import data02_followup as f; f.RECOVERY_ENABLED=False; import unittest; r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests/unit",pattern="test_data*.py")); raise SystemExit(not r.wasSuccessful())'`. 기존 `python -B -m unittest -v test_mapping_independent test_business_independent test_f13_r1_independent`. 신규 `python -B -m unittest -v test_mapping_r1_independent`. 이전 버전에서 S08만 비교 실행. S01~S08은 기존 독립 시험의 합성 생성 helper 일부 재사용, 새 데이터/기대값 독립 정의.

## 증거 한계
Windows 26/26 25.635초 및 plan은 사용자 제출 요약(개별 로그/명령/현지 hash/버전 없음). 직접 Windows 검증 아님. 실제 DB/Excel/CSV 구조, 현지 ACL/native 경계, 설치 버전, 성능, 실제 매핑 정확도, 현재 Git 미확인. F14 상한은 작은 설정으로 경계 시험, 운영 최대 규모 부하 시험 아님. 기존 CORE 전체 시험 생략(17/17 소스 동일). 모든 추출 파일 588/588 검사 전후 해시 동일. 실제 API/운영 DB/CompanyData/인증정보 미접근.
