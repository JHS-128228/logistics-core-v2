# Mapping R3 독립 시험 결과
2026-12-02, Linux Python 3.13.5 / SQLite 3.46.1 / openpyxl 3.1.5 / UID 1000.
실제 자료 대신 폐기용 합성 입력 사용. 시험 실행기에 네트워크 연결/주소조회 차단 audit hook 적용.
- 개발 매핑 37/37 (developer_suite.txt)
- 기존 독립 M17/S8/T7 및 Q10/R6 48/48 (prior_suite.txt)
- 신규 U01~U06 6/6 (new_suite.txt)
- 합계 91/91. 이전 R2 제품 모듈만 별도 디렉터리에 놓고 우선 import한 T07 비교 시험 1개는 5개 하위 실패, 현재 T07은 통과. 합계 제외.
- Windows 37/37은 제출 요약, 직접 실행 아님.
- --plan 종료 0, 잠금 승인 플래그 모두 입력 시 종료 2 / APPROVAL, 해시 검사 종료 0. 전체 CORE와 전체 DATA-01/02 미실시.
- 기존 F13 진단 시험 R06의 정상 종료는 전역 스냅샷 한계 재현이지 해당 위험 해결이 아님.
- 일부 로그에 환경의 spreadsheet 초기화 경고가 섞여 있으나 실제 unittest 종료 상태와 CLI JSON 및 종료코드 확인.

| ID | 독립 기대 결과 | 실행 |
|---|---|---|
| U01 | 부모 14조건 × 자식 9조건, 허용 관계와 거부 관측 수 정확 일치 | PASS |
| U02 | 다중 자식과 중복 유효 관계, 거부 7회, 고유 쌍 2개, 민감값 없음 | PASS |
| U03 | 유효/거부/실제 충돌 관계 혼재, 4!+5! 순열 동일, 독립 원상품 근거 유지 | PASS |
| U04 | 거부 반복 4회, 유효 고유쌍 1개, 빈/비배열 후보 없음의 의미 구분 | PASS |
| U05 | 목록·채널 상세의 거부가 표 매핑 근거를 만들지 않음, 정상 원상품 유지 | PASS |
| U06 | 잠금 CLI에서 소스/원본/DB/표 읽기 함수 미호출 및 고정 오류 | PASS |

재현: 후보 ZIP에서 scripts/src/tests/docs의 소스와 문서만 별도 작업 경로에 추출. 감사 패키지를 별도 AUDIT 경로에 풀고 원본 시험 5개를 audit_replay 디렉터리에 복사. 후보 루트에서 아래 명령 실행(Linux).
```
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="src:scripts:tests/unit:audit_replay:$AUDIT"
python -B "$AUDIT/run_audit.py" developer
python -B "$AUDIT/run_audit.py" prior
python -B "$AUDIT/run_audit.py" named test_mapping_r3_independent
python -B docs/qa/data02_mapping_r3_hash_check.py
python -B scripts/data02_mapping_probe.py --plan
```
실제 입력이나 활성화 금지. U01~U05의 기대값은 독립 정의, 합성 fixture 일부는 이전 감사에서 재사용.
