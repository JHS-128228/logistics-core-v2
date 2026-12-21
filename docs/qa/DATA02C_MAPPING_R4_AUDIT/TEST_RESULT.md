# 독립 시험 결과
Linux Python 3.13.5 / SQLite 3.46.1 / openpyxl 3.1.5, nobody, 폐기용 합성 자료. 직접 실행 104/104 (44 개발 + 54 기존 독립 + 6 신규). V05/V04는 운영 제약 및 보수적 파싱 한계도 확인하는 진단을 포함. Windows44/44 제출 요약 별도.

|ID|독립 시나리오|결과|
|---|---|---|
|V01|실제 헤더 배치 합성, 8행/6상태 독립 코드 대조|PASS|
|V02|수정 ID 변경 불변, API 집계 불변, 표 관계 0|PASS|
|V03|두 참고 전용 파일, 모호한 헤더 및 코드 추론 차단|PASS|
|V04|CP949/BOM, 중간 헤더, 수식·줄바꿈 및 ID 헤더 제거 한계|PASS|
|V05|잠금 및 명시 옵션 유무 대조|PASS|
|V06|126/118 합성 API 원본, DB/표4개 통합 CLI, 해시 보존, 출력 안전|PASS|

V02 최초 시험에서 API 집계 naver_list_product를 표 집계로 잘못 분류한 oracle prefix 조건을 정확한 명칭 집합으로 수정(초기 로그 보존). 제품 코드 변경 없음.

재현: 격리 추출 프로젝트 루트에서 PYTHONPATH=src:scripts:tests/unit:<독립시험폴더> PYTHONDONTWRITEBYTECODE=1 python -B -m unittest discover -s tests/unit -p 'test_data02_mapping*.py' -v; python -B -m unittest -v test_mapping_independent test_mapping_r1_independent test_mapping_r2_independent test_mapping_r3_independent test_business_independent test_f13_r1_independent; python -B -m unittest -v test_mapping_r4_independent. 독립시험폴더에는 동봉된 prior_tests 및 신규 시험을 함께 배치하거나 양쪽을 PYTHONPATH에 추가. 실제 자료 접근 금지. 해시 검사 python -B docs/qa/data02_mapping_r4_hash_check.py, 계획 PYTHONPATH=src:scripts python -B scripts/data02_mapping_probe.py --plan.
