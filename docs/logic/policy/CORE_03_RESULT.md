# CORE-03 구현 결과

기준일: 2026-11-30. 사용자 승인: CORE-03 계속 진행. 운영 연결 승인 아님.

- 기준선: 실제 업로드 logistics_core_project.zip(CORE-01까지) + 기존 CORE-02 구현 패치 + CORE-03 명세 및 REPORT_SCOPE 문서 패치. CORE-01 네 소스/테스트 파일은 CORE-01 구현 ZIP과 바이트 동일 확인. 기존 79개 회귀 사전 실행 PASS. 최신 사용자 PC의 별도 변경 및 Git 커밋 미확인.
- 신규 코드: `src/logistics_core/paths.py` (`PathMode`, `PathError`, `PathLayout`, `company_data_root`), `tests/unit/test_core_paths.py` (31개). 기존 소스와 기존 테스트 변경 없음. `CORE_03_PATH_IMPLEMENTATION.md` §6에 상세 계약 기록.
- 명시적으로 전달한 절대 루트만 사용. 신규 공통 DB/입력/출력/로그/백업 경로 계산과 채널/계정/업무일/업무/실행별 raw 경로 계산. 파일/폴더 실제 검사 기능은 TEST 전용. LIVE는 계산만 가능. 자동 mkdir/삭제/이동/DB open/인증정보 조회/API 호출 없음.
- 자체 테스트: Linux Python 3.13.5, `PYTHONPATH=src python -m unittest discover -s tests/unit -p "test_core_*.py" -v` 전체 110개 PASS(79 회귀 + 31 신규), 실패 0, skip 0. 최초 실행에 테스트 인덱스 오류 1건 발견, 전체 기대 경로 비교로 수정하여 재실행. 실제 Windows 실행 미실시.
- 실제 자료 의존성: V07 미해소. 운영 경로 검증 및 전환 전 반드시 사용자의 안전한 로컬 경로 확인 결과를 요청한다. 원본 데이터/인증정보는 요청하지 않는다. 운영 경로 자체에는 접근하지 않았다. ProductsDB 구조, 주문/배송 관계, 포장/구분 출력 알고리즘은 후속 단계. 외부 데이터 확보 선행 규칙 유지.
- 제한: TEST 입력 루트는 호출자 신뢰 경계이며 단순 모드 자체가 운영 데이터 접근을 차단하는 OS 보안 장치는 아니다. 루트 해석 및 검사 결과는 시점 기준. 링크/경로 검사 후 open 경합, Windows junction/ACL, 경로 길이, 실제 쓰기/읽기전용 보장은 별도 검증. 최소 Python 버전 전체 확정은 후속. 독립검증 CORE-01~05 이후.
- 이번에 결정한 기술 세부사항: 모드 enum 필수, LIVE 검사 차단, 검사 성공 시 해석된 경로 반환, 안전한 코드만 오류 메시지에 노출. 신규 raw namespace는 계획 경로이며 실제 존재 확인 아님. 보고서 집계/출력 파일명은 후속 설계.
- 사용자 PC 적용: `python -m unittest discover -s tests/unit -p "test_core_*.py" -v` 기대 110개 실행, 실패 0; Windows 링크 생성 권한 제한 시 1개 skip 가능(실제 보고와 사유 확인 필요). 다음 CORE-04 원본 JSON 저장 상세 설계.
