# DATA-02C Mapping R1 개발 측 재감사 검토
- 일자: 2026-12-02. 감사 식별: DATA02C_MAPPING_R1_AUDIT_PACKAGE.zip. 감사 대상 ZIP SHA256: b89f43d318a0d8c9cdcfd8836ce98fa52fdc24af57d699164e8c2061dd951d67 (감사 보고값, 전체 ZIP 직접 미확보). 감사 ZIP CRC 정상. 감사 manifest와 일치하는 Python 117/117(포함 CORE 17개), 후보 및 의존 7/7 확보·재실행 후 불변 확인. Git 및 PC 최신 파일 미확인.
- 독립 판정: F14~F16 VERIFIED, F13 유지. 종합 CONDITIONAL_PASS, F17 MEDIUM/P2 OPEN(기존 결함; 새 absence 분류에도 영향). 신규 HIGH/CRITICAL 없음. 누적 14/17 VERIFIED, F08/F12/F17 잔여. 실제 읽기·탐색 비교·집계 공유 각각 조건부, 합성 반출 FAIL.
- 개발 재현: Linux Python 3.13.5/SQLite 3.46.1/openpyxl 3.1.5, UID nobody, 감사 기준 Python만 격리 디렉터리에 재구성. `PYTHONPATH=src:scripts:tests/unit:audit python -B -m unittest -v test_mapping_independent test_business_independent test_f13_r1_independent test_mapping_r1_independent` 실행 41개 중 40개 통과, S08 하위 2건 실패(4.862초). 기존 33/33, 신규 7/8. 전체 DATA-01·02 및 CORE 시험 이번 재실행 없음. 감사 보고 159/159 잠금 모의, 158/159 활성화 상태, Windows 26/26 사용자 제출 증거와 구분.

## 개발 판단
- F14/F15/F16 수용 및 독립검증 완료. F15 기대값 2개 변경 타당성 독립 확인. F13 유지(전역 단일 시점 보장 없음).
- F17 수용. `ident()`(55~59)는 부재와 비정상 값을 None으로 반환. `api_indexes()` 232~265의 n_origin/n_channel 및 n_group 분기에서 echo가 None이면 불일치 검사를 건너뛴다. 명시적으로 잘못된 ID도 요청 대상의 정보로 집계된다. S08 재현; n_channel은 공유 분기 코드 확인, 신규 직접 시험 필요. 기존에도 존재한다는 것은 감사 baseline 결과이며 개발 측 별도 baseline 재실행 없음.
- 수정 권고: Mapping R2에서 optional echo 필드 실제 부재와 명시적 오류 구분. 유효한 일치/불일치, 부재, null(명세 확인 및 불확실하면 미확인), 잘못된 타입/값, 복수 응답, 세 route, positive/absence/multiplicity 오염 차단 시험. 정상 증거 유지와 잘못된 응답 배제 구분. 기존 수집기/CORE 변경 불필요. S08 원본 및 기존 매핑·F13 회귀 재실행, Windows 대상 시험, F17 제한 재검증. 실제 입력의 발생 여부 미확인. 탐색적 실행은 감사상 위험 수용 조건으로 가능하지만 개발 권고는 먼저 수정; 이번 실제 읽기 승인 없음.
- 현지 선행: 수정 후 후보/의존 및 실제 CORE 경계 import 해시, Python/SQLite deserialize/openpyxl 3.1.5 호환 및 합성 자료 native 읽기 경계, 입력 경로/ACL/no-link/no-sidecar/비공유·비동기화, 분석 구간 쓰기 중지, 별도 읽기 승인. 이후 한 줄 활성화 diff/해시 기록. 실제 집계도 사업정보 노출 가능, 공유 별도 승인.
- 신규 통합 ProductsDB 구축 사용자 방향 유지, 기존 DB 보존. 스키마/파일명/매핑 제약/DDL/Repository/생성/이관은 DATA-02D 이후 DATA-03 설계 검증 대상, 미승인. F08/F12/R01/R03 ZIP/D01, 반출 FAIL 유지. 추가 API 호출 및 소진 marker 삭제 금지. 실제 CompanyData/DB/Excel/CSV/인증/API 접근 없음. 소스·잠금 변경 없음. PC 문서 반영 미확인.
