# logistics_core_project

OB 공통 엔진의 독립 Python 프로젝트. 현재는 패키지 골격만 제공한다. 운영 기능 없음.

## 적용
압축을 개발 루트에 풀면 `logistics_core_project/`가 생성되고 `naver_api_project/docs/`의 두 문서가 갱신된다. 실제 PC 문서에 별도 변경이 있으면 비교 후 반영한다. 공통 환경 갱신본은 개발 루트에 있으며 프로젝트 상시 지침 파일도 사용자가 교체한다. 기존 프로그램의 소스, 인증정보 및 데이터는 이동하지 않는다.

Windows CMD에서 신규 프로젝트 가상환경 생성 및 편집 가능 설치(PC에서 실행 전 Python 버전과 설치 도구 확인):

```bat
cd /d "%USERPROFILE%\development\logistics_core_project"
python --version
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -c "import logistics_core; print(logistics_core.__file__)"
```

설치는 setuptools 빌드 의존성을 설치할 수 있다. 실제 PC 실행/설치는 미검증. 네이버 연동 시 네이버의 가상환경에 `pip install -e ../logistics_core_project`를 별도로 실행할 수 있지만 지금은 연결할 필요 없음. 운영 경로 설정은 프로젝트 루트를 임의로 추정하지 않고 추후 명시적으로 주입하는 방향으로 검토한다.

## 기준 문서
- docs/PROJECT_STATUS.md, ARCHITECTURE.md, GLOSSARY.md
- docs/logic/policy/ERROR_HANDLING.md, RETRY.md 등 기존 기준선
- docs/logic/domain/VERIFICATION_DEPENDENCIES.md: 외부 검증 전 임시 설계 범위

기존 문서의 과거 파일 참조는 이전 네이버 설계의 역사적 참조다. 채널별 API 문서는 해당 프로젝트에 유지한다. 실제 데이터 및 키를 복사하지 않는다. `.gitignore`는 ZIP 필터가 아니다.

## 개발 환경 및 QA-01 D07
현재 패키지의 지원 버전 범위는 Python 3.12 이상, 3.14 미만으로 선언한다. 운영 대상 Windows Python 3.12.10, 개발 검증 Linux Python 3.13.5. 버전 범위 전체의 OS별 호환성이 검증된 것은 아니다.

QA-01 F10/D07 패치 적용 후 `python scripts/qa01_d07_check.py`를 실행하면 고정 manifest와 동봉 wheel을 확인하고, 별도 임시 venv에 오프라인 설치하여 설치본 7개 모듈의 해시, 전체 260개 테스트와 양 채널 합성 원본·로그 probe를 검사한다. 현재 .venv는 변경하지 않는다. 성공하면 프로젝트 상위 경로에 검증 자료 ZIP을 자동 생성한다. ZIP에는 manifest로 고정한 자료와 설치 증거만 포함하며 가상환경, 캐시, 임의 추가 파일은 포함하지 않는다. 업로드 전 내용 확인 필수. 이후 버전 변경 시 기존 D07 manifest를 재사용하지 않고 새 기준을 생성한다.
