# QA-01-R2 독립 재감사 — 개발 측 검토

기준일 2026-11-30. 감사 대상 패키지 0.1.0, 감사 보고서 기재 대상 ZIP SHA-256 `baa26a5305b8c394585ac6f92518de7f218346f316c1c606784fcd85f6821b73`. 해당 대상 ZIP 자체는 미제공. 감사 결과 ZIP SHA-256 `29674532e564a12f472cadf6c73c74064c855433d01f29abc0ab82f3f1f82028`. CRC 정상. 기존 제공 logistics_core_project.zip과 QA-01 수정/상태 패치 9개로 재구성한 파일의 SHA-256이 감사 대상 목록 112/112 일치(생성형 메타데이터 포함). 실제 PC 최신 전체 ZIP 및 Git 동일성은 미확인.

## 개발 측 재현 (독립 재검증 아님)
Linux Python 3.13.5, 격리 임시 디렉터리, PYTHONPATH=src, PYTHONDONTWRITEBYTECODE=1. `python -m unittest discover -s tests/unit -p "test_core_*.py" -v` 254 PASS / 0 FAIL / 0 ERROR / 0 SKIP. 감사 ZIP 내 테스트를 변경 없이 `python -m unittest discover -s . -p <테스트 파일명> -v`로 각각 실행: test_qa01_independent.py 34 PASS/4 FAIL, test_qa01_r1_independent.py 14 PASS, test_qa01_r2_independent.py 11 PASS/2 FAIL. 모두 오류 및 skip 0. 실패 목록은 독립 보고서와 동일. 실제 운영 경로/DB/API/인증정보 접근 없음. Linux 별도 설치본 254 PASS는 감사 측 결과이며 이번 개발 측에서 재실행하지 않음.

## 결함별 판단
- F01~F09: 독립 VERIFIED, 감사 범위 내 해결 확인 수용. 기존 결과 유지.
- F10 LOW OPEN: 수용. paths.py `_require`의 PATH_NOT_FOUND/PATH_WRONG_TYPE 반환과 event_log.py `_STORAGE_FAILURE_CODES`/`work_view`/`_STORAGE_VIEW` 확인. 해당 코드가 허용 목록에는 있으나 한국어 표시 매핑에 없어 알려진 원인을 미확인으로 표시함. B12/B13 재현. 기존 결함이며 F08/F09 신규 회귀 아님. 감사 측 비차단 분류 수용. 데이터 손실/중복 변경 관측 없음. 개발 측은 사용자 요구 가독성 때문에 이관보다 작은 표시 매핑 수정 우선 권장. 사용자 결정 전 OPEN 유지, 수정하지 않음. 다른 알려진 경로 코드의 매핑 누락도 같은 변경 범위에서 점검 제안. 미확인 원인과 기술 코드, 안전 조치 우선순위 유지. 독립 B12/B13 및 영향 범위 검증 요청 예정, 최종 감사 범위는 감사자 결정.
- D07 MEDIUM OPEN(부분 검증): 수용. pyproject.toml에 requires-python 없음 확인. 감사 대상 ZIP의 .venv 974개, 외부 __pycache__ 20개, egg-info 4개 포함은 감사 측 관측이며 해당 ZIP 원본은 미제공. Linux 설치본 PASS, Windows 기존 개발 venv에서 254 PASS 및 checker 25개 일치는 확인된 사용자 제공 증거. 새 venv 설치 및 설치본 위치/7개 모듈 해시/전체 테스트 증거는 미확인이지 실패가 아님. Python 지원 범위 사용자 확인 후 선언, 안전 ZIP 선별, Windows 깨끗한 설치 검사 및 증거 검토를 CORE-06 구현 전 필수 게이트로 유지. F10 수정 시 최종 수정본으로 한 번에 검사할 것을 권장.
- R01~R04: 미해결, 독립 테스트 실패 재현. R01 CORE-06 고유성/CORE-07·09 실제 예약·복구, R02 CORE-09, R03 CORE-06 DB 경계/CORE-07·09 파일 경합, R04 CORE-07 및 Adapter 전. D01~D09 기존 게이트 유지(D08 VERIFIED), 특히 D02/D03 계약 미승인. 실제 주문 데이터 V01~06/V07-B 검증 선행.

## 판정 및 다음 단계
감사 판정 CONDITIONAL_PASS 유지. F01~F09 제품 수정·회귀 검증 종료 가능. QA-01 정식 종결은 F10 수정 또는 사용자 명시 이관 결정 및 D07 Windows 증거 검토 후 감사자 판단. CORE-06 상세/시험 설계는 즉시 가능; 폐기 DB 구현은 사용자 승인된 operation ID/원자적 고유성/commit 대사/동일 트랜잭션 Audit Trail/물리적 격리 계약, 독립 설계 검토 및 D07 증거 충족 이후만 가능. 운영 DB 생성/연결, 실제 API 호출, 기존 프로그램 통합/이전 및 배포 금지.

제안 순서: F10 제한 수정(사용자 승인 대기) → 안전 ZIP/지원 Python 범위 확정 및 Windows 깨끗한 설치 검증 → F10/D07 제한 재검증 및 종결 판단. CORE-06 선행 계약 설계는 병행 가능. 실제 주문 자료 불필요. 이번 작업은 문서 갱신 및 테스트 재실행만 수행. 제품 코드, 테스트 코드, 설치 설정 변경 없음. PC 반영 미확인.
