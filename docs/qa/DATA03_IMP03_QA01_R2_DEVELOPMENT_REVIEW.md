# DATA03-IMP03-QA-01 R2 독립 결과 검토 및 R3 F07 수정 (2026-12-03)

## 감사 접수 및 판단
- R2 제출 ZIP SHA256 `8c8ba056c65ad6d41ec773cfe0becda2a8aa2f4455675f74ae683eec2cacc8a8`, manifest 112/112 및 R2 배포 패치 8/8 일치 확인. 기존 CORE 17 소스/27 시험 원본과 44/44 동일. R2 Windows 69/69(16.856초)는 사용자 보고. R2 감사 직접 121/123(69+30+15+7, 실패 K07/K08); 독립 FAIL 및 원본 보존. F06 VERIFIED 수용, 기존 F01/F03/F05 VERIFIED 유지. F07 MEDIUM OPEN 수용. R2 감사 원문 `DATA03_IMP03_QA01_R2_INDEPENDENT_RESULT.zip` 참조. 전체 운영 적합성 미입증.
- F07 근거: R2 `_validate_revision_rows`(1142~1166)의 json_each.value에 JSON 문자열 원소가 그대로 반환되어 json_extract가 malformed JSON OperationalError를 발생시킨다. `_receipt`의 의미 오류 예외에 포함되지 않으며 기존 `_run` 정상 rollback 결과 owner hold 미설정. K07/K08을 R2 원본에서 직접 재현했다(2 failures). K08은 R1 hold 계약의 회귀. 실제 정상 API에서 손상 생성/운영 피해는 미확인. F07은 C02/G03 관련 증거 계약 종결 차단; 무관한 격리 개발 전면 중단 근거는 아님.

## 수정 범위 및 재사용
- `src/logistics_core/product_master.py`: 기존 `_validate_revision_rows`만 교체. 동일 읽기/쓰기 거래 내 해당 revision 이하 changes_json 원본 배열을 1회씩 파싱(증거 집합별). 비어있지 않은 배열, 변경 객체의 필수 구조/table/after 객체/before 객체 또는 null, 기존 `_row_keys`, `_target`, `_int`, `_text` 및 동일 revision 대상 중복 검증. 문자열 원소/after를 JSON으로 재해석하지 않는다. 대상 키는 기존 `_canonical`로 정확 비교. 마지막 변경 after와 증거의 값·버전·존재 비교; 등록만 초기 버전 1 보완, 봉인 상품 구성 검증은 기존 책임 유지. 구조 오류 ValueError 등은 기존 `_receipt` → `_fail_integrity` → owner `_check`로 전달. 일반 OperationalError는 잡지 않아 기존 DB rollback/UNKNOWN 계약 유지. 기존 `_write`, `reconcile_request`, `cleanup`에서 같은 `_receipt` 직접 사용. 공통 엔진·스키마 3·포장 계산·기존 요구사항·정책 무변경. 별도 이력 테이블/공통 엔진 없음.
- `tests/unit/test_product_management.py`: 기존 시험 삭제/완화 없이 3개 추가(유효 JSON 비정상 구조 15 하위 사례, 직접 cleanup, 역사 조회의 일시 SQL 오류 및 복구). 테스트 전용 trigger 제거/정리는 합성 DB만 대상.

## 실제 개발 검증
Linux Python 3.13.5 SQLite 3.46.1 UID 65534(nobody); PYTHONPATH=logistics_core_project/src, Python -B. R2 K07/K08 0/2(기대 실패), R3 product 72/72, replay_schema3 30/30, prior_imp03 원본 15/15, audit_r2 원본 9/9. R3 126/126 PASS, skip 0. 명령/로그는 재검증 패키지 development_test_results/R3 참조. 감사 시험 54건은 개발측 재실행이지 새로운 독립 판정 아님. 정상 역사 결과/COMMIT 관측/롤백/정리 및 F01/F03/F05/F06 회귀 포함. CORE 521은 R1 결과 및 R2 감사팀 동일성 검증과 본 R3 44/44 동일성 확인 근거로 반복 생략. Windows R3 72건 미실행. 사용자 PC 적용/해시/Git 미확인.

## 제한 및 다음 단계
R3는 기존 함수의 국소 수정이지만 과거 SQL의 대상별 검색 대신 Python으로 해당 revision 이하의 모든 이력 원문을 읽는다. `_Sql.execute`의 fetchall 특성상 history payload 전량이 메모리에 들어간다. 증거 집합별 반복 파싱과 cleanup 전수 검사 비용을 운영 규모에서 측정해야 한다. 합성 시험에서만 검증; 운영 성능 보장 및 전체 손상 검출(모든 역사 전이, 임의 관리자 조작 등) 아님. 스키마의 JSON CHECK는 여전히 사용. Windows SQLite 환경 전반/실제 운영, 다중 프로세스, 복원/재시작/자동 retry/업무 연결 미검증. F07 OPEN(개발 수정 완료), F06/F01/F03/F05 VERIFIED 기존 범위, F02/F04 OPEN, G03 합성 종결 보류, G01~06 및 기존 반출 제한 유지. Windows product 72 및 제한 독립 재검증 후 종결 판단. 감사 범위 및 최종 판정 독립 결정.
