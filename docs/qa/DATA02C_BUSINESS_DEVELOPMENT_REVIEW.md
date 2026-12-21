# DATA-02C 업무 구조 분석 감사 개발 검토

## 판정 및 근거
감사 보고서, FINDINGS, VERDICT, TEST_RESULT를 확인했다. 신규 F13 MEDIUM을 수용한다. 실제 로컬 탐색적 분석 및 고정 stdout 제한 공유만 조건부 가능하며 합성 반출 FAIL은 유지한다.

`verified_rows()`는 `d.load_collection()`의 검증 결과를 버린 후 index를 다시 읽고 해당 이벤트대로 파일을 읽는다. 각 파일의 digest가 맞더라도 같은 이벤트의 중복 복제로 고유 파일 수가 달라질 수 있다. 독립 Q10을 수정 없이 실행하여 Stop 미발생 실패를 재현했다. 기존 원본 삭제나 실제 값 유출 결함으로 분류하지 않는다. 실제 운영 환경에서는 미검증이다.

## 실행 기록
- Python 3.13.5, UID nobody, 감사 해시와 일치하는 85개 Python 파일 재구성. manifest 5개와 CORE 17개 포함. 전체 감사 ZIP 미확보.
- `PYTHONPATH=src:scripts:tests/unit:/tmp/data02c_review/audit python -B -m unittest test_business_independent -v`: 9/10, Q10 FAIL.
- `PYTHONPATH=src:scripts:tests/unit python -B -m unittest discover -s tests/unit -p 'test_data*.py'`: 활성화 파일 기준 125/126, 기존 잠금 전제 실패 1건.
- 동일 시험을 프로세스 내부에서 RECOVERY_ENABLED=False로 적용: 126/126. 제품 파일은 변경하지 않았다.
- 오프라인 해시 검사: 정상/합성 변조 차단/복원 후 정상. Windows 미실행.
- 실제 원본, API, 인증정보, 운영 DB 미접근. 전체 CORE 시험 미실행.

## 후속 판단
불변 입력 조건이 충족되고 사용자 승인 시 탐색 분석을 진행할 것을 권장한다. 조건 미충족이면 F13 제한 수정 및 재검증 선행. 최종 매핑 확정 전 검증 스냅샷 일관성을 수정한다. 출력 집합 비교는 유효 값 집합 포함 여부일 뿐이며 전체 커버리지나 일대일 상품 매핑의 증거가 아니다. 사용자 PC에서 manifest 5개 및 실제 CORE 경계 import 3개 일치 확인이 필요하다. 공유 전 고정 정보만 들어 있는지 및 사업정보 노출 범위를 사용자 검토·승인한다. 기존 F08/F12/R01/R03 ZIP/D01 유지. 추가 수집 승인 없음. 기존 marker 보존.
