# 독립 시험 실행 기록
- 환경 Linux Python 3.13.5, SQLite 3.46.1, openpyxl 3.1.5, 일반 사용자 nobody. 제품/시험/문서 파일 564개 SHA256 불변. 대상 ZIP (7), 직전 (5) 비교. 실제 CompanyData/운영 DB/Excel/CSV/인증/API 미접근. ZIP의 source/test/doc/config allowlist만 추출. 자체 시험 명세 검토 및 직접 재실행. 통합 126개 응답은 기존 개발 fixture 생성 기능 일부 재사용; 신규 데이터·기대값·장애 주입 별도 작성.
- 제출된 상태에서 DATA-01/02 test_data*.py 150/151(6.594s), 실패 test_cli_locks_and_explicit_approval: 기존 RECOVERY_ENABLED=True, 시험은 False 전제. 잠금 모의(프로세스 내 변수만 False) 151/151(6.792s), 소스 변경 없음. 신규 개발 시험 18개 모두 통과.
- Q01–Q10/R01–R06 원본 16/16(4.564s, R06 한계 진단 포함). 이전 원본 시험 파일은 이전 감사 패키지에서 재사용. F13 유지.
- 신규 M01–M17: 12개 정상 종료, 5개 실패(6개 assertion 실패: M07 하위 사례 2), 오류/skip 없음. 0.972s. 최초 M01의 자체 시험 기대값에서 deserialize가 내는 SQLite 내부 ATTACH x AS 'main' trace를 외부 ATTACH로 오인했으므로 테스트 수정 후 재실행. M15에서 PRAGMA database_list 경로 없음, 실제 query_only=1, trusted_schema=0, temp_store=2 및 합성 메모리 DB DELETE 거부 확인. 제품 변경 없음. 최종 로그만 집계.

| ID | 독립 시나리오 | 결과 |
|---|---|---|
|M01|메모리 연결만, 고정 SELECT, 보안 PRAGMA|PASS|
|M02|3종 sidecar, 하드링크/심볼릭 링크, 잘못된 DB/누락 컬럼 차단|PASS|
|M03|CP949/UTF-8 BOM, 코드 보존, 줄바꿈/비정상 CSV|PASS|
|M04|축소된 XLSX dimension, 행 무음 누락 금지|FAIL F14|
|M05|중간 역순 헤더 거부|FAIL F14|
|M06|쿠팡 상세 미확보 vs 확보 상세 내 옵션 부재|FAIL F15|
|M07|네이버 그룹/서명 미확보 vs 확보 상세 내 부재|FAIL F15(2 subtests)|
|M08|다른 상품 문맥 미인정, 조합형 충돌, 그룹 옵션 순서 무관|PASS|
|M09|코드 정확 일치, 중복/비활성/포장 후보 오류|PASS|
|M10|126개 파일, 118개 객체 전체 대조, 합성 DB 및 XLSX/CSV, 실제 main 집계 및 원본 불변|PASS|
|M11|loader 후 index 변경, mapping_snapshot 차단|PASS|
|M12|잠금 및 예외 상세 미출력|PASS|
|M13|공유 코드 다중성 vs 고유 코드 관계|FAIL F16|
|M14|실제 코드 검증 및 계획만 실행|PASS|
|M15|query_only 실제 메모리 쓰기 거부, DB 파일명 없음|PASS|
|M16|수식, 정밀도, 복수 visible 시트 미확인|PASS|
|M17|네이버 채널 상세의 유일 목록 문맥 조건 및 충돌|PASS|

## 재현 명령
추출 후보 루트에서 PYTHONPATH=src:scripts:tests/unit 설정, python -B -m unittest discover -s tests/unit -p 'test_data*.py' -v. 잠금 모의: 같은 환경에서 Python 내 `import data02_followup as f; f.RECOVERY_ENABLED=False` 이후 unittest discover. 신규: PYTHONPATH=src:scripts:tests/unit:<audit-dir> python -B <audit-dir>/test_mapping_independent.py. Q/R: 이전 DATA02C_F13_R1_AUDIT의 시험 2개가 PYTHONPATH에 있을 때 `python -B -m unittest -v test_business_independent test_f13_r1_independent`.

## 증거 한계
Windows 18/18은 제출 요약, 실제 개별 원문/설치 버전/현지 파일 해시/Windows native 실제 동작 직접 확인 아님. Linux는 ACL/Windows 경계만 모의, 파일 읽기/SQLite/CSV/XLSX 파싱은 실제 합성 입력에서 실행. 실제 파일 크기·스키마·헤더·업무 관계, 데이터 품질 및 운영 성능은 미검증. 기존 공통 CORE 전체 시험은 변경 범위 밖으로 생략. 실제 제품 소스 수정 없음.
