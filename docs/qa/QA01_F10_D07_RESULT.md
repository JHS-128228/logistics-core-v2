# QA-01 F10/D07 개발 측 대응 결과 (2026-11-30)

감사 기준 QA-01-R2: 감사 보고서 기재 ZIP SHA-256 baa26a5305b8c394585ac6f92518de7f218346f316c1c606784fcd85f6821b73. 감사 대상 전체 ZIP 자체는 미제공. 재구성 112개 파일 해시 일치. F10(B12/B13) 수정 전 두 실패 재현.

| ID | 판단 | 수정 및 영향 |
|---|---|---|
| F10 LOW | 수용, FIXED_UNVERIFIED | event_log.py _STORAGE_VIEW에 이미 등록된 11개 경로 오류의 고정 한국어 원인/조치를 추가. PATH_NOT_FOUND/PATH_WRONG_TYPE 포함. 알려진 원인을 미확인으로 표시하던 결함 수정. 경로·원본 저장·retry 알고리즘 및 기술 로그 스키마 변경 없음. |
| D07 MEDIUM | 수용, 부분 검증 | pyproject.toml requires-python >=3.12,<3.14 선언. 현재 테스트 대상 Windows 3.12.10 및 Linux 3.13.5; 다른 패치 버전/OS는 미검증. 오프라인 wheel 검증 도구 및 고정 manifest 제공. |
| F01~F09 | 이전 독립 VERIFIED 유지 | 해당 코드/테스트 변경 없음(F10 표시 사전 추가만). |
| R01~R04 | 미해결, 기존 후속 게이트 유지 | 최초 독립 테스트 4개 여전히 실패. |

자체 시험: Linux Python 3.13.5, 기존 254 + 신규 6 = 260/260 PASS. 독립 최초 34/38 PASS(후속 위험 4 실패), 1차 14/14, 2차 13/13 PASS. 독립 테스트 원본 변경 없음. 별도 Linux venv에 동봉 wheel 오프라인 설치 및 installed 7 modules hash 검증, 260개 설치본 시험, 양 채널 합성 probe 통과. 이 결과는 Windows 설치 성공 또는 독립 판정이 아니다.

D07 실행 방법: 기존 가상환경에서 `python scripts/qa01_d07_check.py`. 기준 파일 및 wheel을 검증하고 임시 디렉터리에서 fresh venv 생성/설치, 설치 위치 및 해시 확인, 테스트 및 probe 실행. 실제 운영 경로/DB/API 접근 없음. manifest 밖 임의 파일과 가상환경을 제외한 감사용 ZIP은 성공할 때만 고유 이름으로 프로젝트 상위 폴더에 생성. 검사한 파일과 동일한 바이트를 ZIP으로 저장. 기존 .venv 유지. 추가 제품 Python 파일 또는 기존 기준 파일 수정은 mismatch로 중단. 실제 Windows 대상 결과와 ZIP을 사용자에게 받아 독립 확인 필요. 도구는 현재 F10 검증 버전 전용이며 향후 소스 변경 시 manifest와 wheel 재생성 필요. 외부 배포 또는 운영 권한 부여 아님.

변경 파일: event_log.py, pyproject.toml, test_core_qa01_f10.py, scripts/qa01_d07_check.py, docs/qa/d07/source_manifest.json 및 wheel, README/LOGGING/PROJECT_STATUS/QA 문서. 제품 소스 변경 범위는 표시 mapping만. 사용자가 직접 제외 작업을 하지 않도록 안전한 고정 자료 ZIP 자동화 추가(개발 결정). 감사를 무조건 통과하도록 요구하지 않는다.
