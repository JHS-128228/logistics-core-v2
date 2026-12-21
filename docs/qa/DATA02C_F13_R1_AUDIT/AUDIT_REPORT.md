# DATA-02C F13 R1 제한 독립 재검증

## 판정
- F13 MEDIUM: FIXED_UNVERIFIED → VERIFIED. 제한 재검증 PASS. 전체 저장소의 동시 쓰기 안전성을 인정하는 판정은 아님.
- 실제 로컬 업무 분석: CONDITIONAL_PASS (신뢰 저장소, 분석 전 구간 쓰기 중지, 현지 동일성 및 사용자 승인).
- 실제 상품 매핑 검증 단계: 설계·합성 시험 착수 가능, 실제 DB/Excel/API 원본 비교는 별도 읽기 승인 및 도구의 읽기·출력 경계 확인 후 가능. 상품 매핑 완료 판정 아님.
- 기존 값 없는 고정 출력: 사용자 사업정보 검토 후 제한 공유 가능. 합성 JSON/ZIP 반출 FAIL 유지. 추가 API 미승인.
- 신규 등록 결함·변경 회귀: 미발견. 기존 F08/F12 유지. 추가 F13 수정이나 전체 재감사 불필요.

## 대상·범위
logistics_core_project (5).zip SHA256 6bf8e2d265175f5167a48944e1300fd05d850c3c318053c9b03395d9e5f9011b. 비교 (4).zip e650fb84ddd755635f19d013509516c05cf787e68bbe801b14bdcd8af6d989f2 (이전 감사 해시 일치). 두 ZIP CRC 정상. scripts/src/tests/docs 중 코드·문서 확장자 및 루트 README/pyproject만 추출; 환경·캐시·내장 패키지·운영 경로 제외. 이전 514/신규 540개, 기존 4개 변경(제품 3개 및 PROJECT_STATUS), 추가 26개, 삭제 0. CORE 17/17 동일. manifest 6/6, 제출 diff와 실제 정규화 텍스트 diff 일치, 독립 원본 Q 파일 바이트 일치, 검토 파일 540/540 검증 전후 동일. Git/현지 PC 동일성 미확인.

## 코드 및 근거
- prepare_data02.py:853–864 VerifiedCollection, 866–956 load_collection. 동일 index bytes를 파싱하고 기존 정상 응답 검증을 완료한 뒤 index/sha256을 같은 반환 객체에 결합. 기존 3개 unpack/인덱싱 유지. tuple exact-type, pickle 등 외부 소비자 미검증. 보유 소비자들은 unpack/인덱싱 사용.
- data02_business_probe.py:111–143 approved_snapshot, 146–191 verified_rows. 검증된 index를 승인 조건과 대조하고 정상/빈 응답 객체의 기존 순서 소비, 진단 응답 동일 digest와 상태 재확인, (channel,run,file) 유일성, 126개 및 3/5 불일치 수 확인. index 재읽기는 digest 비교 전용이며 파일 선택에 사용하지 않음. 모든 행 소비 전후 검사 실패 시 최종 출력 없음.
- data02_structure_probe.py:71–120 inspect. 동일 snapshot 사용, 진단 응답 동일 digest 확인, index 전후 확인.
- Q10 수정 전 실제 실패, 수정 후 통과. R01은 126개의 실제 파싱 객체를 독립적으로 읽은 index/raw와 비교(순서·내용), R02 정상 파일을 검증 직후 바꿔도 기존 검증 객체만 소비, R03 쿠팡·네이버 진단 원본에 공백을 추가해 분류가 같아도 차단, R04 일반 loader를 통과한 다른 중단 사유를 승인 계약으로 차단, R05 소비 중 index 변경 시 CLI 고정 BLOCKED만 출력, R06 이미 처리 완료된 폴더를 나중에 수정해도 기존 snapshot 출력이 유지되는 진단. R06은 전체 저장소 동시 변경 방어 성공 시험이 아니다. R02 역시 변경된 디스크의 최신 상태를 보장하지 않는다. 기존 문서의 전체 쓰기 중지 조건은 필수 유지.
- 기존 Q01~Q09 출력·관계·자료형·예외·126개 원본/금지 기능·변조 검증 모두 통과. 출력 스키마·643개 후보·6개 관계 그대로, 출력의 업무 관측 여부 및 수량은 사업정보일 수 있음. 실자료/동적 키/해시 외부 공유 금지.

## 시험
Linux Python 3.13.5, nobody, 합성 fixture, 모의 API 및 Windows 보호 호출. 실제 제출본 132/133, 기존 test_cli_locks_and_explicit_approval 1건은 RECOVERY_ENABLED=True(소진된 승인 스위치)와 테스트의 잠금 전제 충돌. 프로세스 변수만 False 설정하여 133/133. 소스 수정 없음. Q 10/10, 신규 6/6 (안전성/스냅샷 5, 한계 진단 1). 기준 Q10 0/1. Windows 제출 business 15/15 요약, structure 5/5 개별 성공 기록 요약; 직접 실행 및 전체 133개 시험 아님, 현지 후보 해시 미제출. Linux 현지 해시 도구 후보6/CORE3 성공, PLAN 26/643/6. 전체 CORE 회귀 재실행 안 함.

## 한계·결정
기존 f.load_pilot/recovery_prior의 preliminary 검증은 전체 파일시스템 원자 스냅샷이 아니며 분석 행 선정 근거로 사용하지 않는다. 원본/index/journal/marker 동시 변경 금지, 신뢰 저장소 전제 유지. 전체 전 구간 파일 잠금 추가 불필요. 실제 Windows·실자료·실제 Git·사업정보 재식별·운영 규모 및 전체 후보 경로 업무 의미 미검증. 실제 운영 API, CompanyData, DB, 인증 접근 없음. 개발 측 문서를 독립 근거로 단독 채택하지 않음.

## 상품 매핑 검증 착수
DATA_02C_PRODUCT_MAPPING_VERIFICATION_PLAN.md는 제안이며 신규 구현/실행 미완료. 직접 코드 일치와 옵션/그룹 단위 연결, 일대다/다대일 충돌, 누락/비활성, Excel 버전 및 행 구조를 별도로 검증할 것. 단순 집합 교집합을 매핑 성공으로 사용 금지. 실제 ProductsDB/Excel 접근은 별도 승인, 읽기 전용·쓰기 중지·경로/출력 검증, 원본 미반입. DATA-03 최종 설계는 결과와 업무 요구 확정 후. 기존 활성화 스위치 True는 추가 호출 승인 아님; marker 삭제 금지. 소스 재잠금 시 manifest 및 내장 해시 의존성 동기화 별도 확인. 기존 QA01~03 종결 유지.
