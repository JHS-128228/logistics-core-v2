# QA-04 개발 측 감사 검토 및 수정 계획
기준일: 2026-12-01. 감사 식별자 QA-04. 현재 후보: DATA02_READ_SCOPE_QA04_CANDIDATE_20261201. 감사 보고서 대상 ZIP SHA-256 eb725ac2e26ff8d811a8f5fd795c40219ef116adef100b8bc5d7aae9eb3c3424 (감사자 보고, 원 ZIP 미보유).

## 증거 확인
- QA04_AUDIT_PACKAGE.zip 무결성 검사 정상. 감사 원본 10개 파일 그대로 보관.
- 감사 source_sha256.txt와 현재 보유 DATA-01/02 도구 및 테스트 4개 SHA-256 일치. 전체 감사 ZIP/사용자 PC/Git 미확인.
- Linux Python 3.13.5, 표준 라이브러리 격리 명령 `python -S -m unittest discover -s tests/unit -p "test_data0*.py" -v`: 49/49 PASS (0.484s). `QA04_PROJECT=<candidate> python -S test_qa04_independent.py`: 20개 중 7 PASS, 12 FAIL, 1 ERROR (0.110s); 독립 결과 재현. A06은 공개 스키마 조각의 안전 차단. 실제 API, 운영 DB 및 실제 CompanyData 접근 없음. CORE 전체 회귀 미실시. 테스트 및 제품 코드 무변경. Windows 49개 사용자 보고 유지.

## 결함 판단
|ID|판단|근거|다음 조치|
|---|---|---|---|
|F01 HIGH|수용|walk_keys, Synth.convert/scalar, export_run의 전역 이름 허용; A05/A16|route/path/type/array/enum 기반의 제한된 명시적 투영; 미확인 경로는 로컬만; 별도 반출 검증|
|F02 MEDIUM|수용|Collection.get의 일반 dict/list 봉투; load_collection의 상태 신뢰; A07/A08|수집 및 replay 공통 route별 최소 응답 계약, 정상/빈/오류/미확인 구분|
|F03 MEDIUM|수용|Collection.get, collect, load_collection의 요청 문맥/카운터 검증 미비; A09/A18|로컬 전용 정규화 요청 기록, 순서/호출/인증/미호출 분리, 원본 hash 및 부분완료 정합성|
|F04 MEDIUM|수용|Client._send가 429 Stop, Collection.get이 삼키고 sweep 계속; A10|429/401 해당 채널 중단, 403 구분, 연속 오류/timeout 유한 중단; 다른 채널 보존, 자동 재호출 금지|
|F05 MEDIUM|수용(설계 보완 포함)|Collection.get 비객체 유효 JSON 미보존, collect 종료 시 index만 생성, run_live와 export_run 결합; A12/A20|크기 제한 내 유효 JSON 비정상 응답의 로컬 격리, 인증/오류 비밀 미저장, 채널별 checkpoint와 부분 회수, 수집/반출 승인 분리|
|F06 MEDIUM|수용|ENUM_KEYS에 lastChangedType 누락, Synth.scalar/summary 집계; A19|공개 enum의 위치별 정의 및 의미 유지, 미확인 값 차단/합성 및 집계|
|D01|수용(준비도)|A06 공개 조각 차단; 공식 전체 스키마/실응답 미확정|공개 문서 우선, 실제 로컬 확인 후 필요한 경로 승인; 전역 키 자동 추가 금지|
|QA04-R01|수용(잔존 위험)|A11 수치 우연 일치, 구조/날짜/빈도 재식별|최소화·독립 합성값·일자/빈도 일반화 및 로컬 검토; 익명성 보장 주장 금지|
|기존 R03|수용(기존 HIGH 위험)|checked 후 write_new 경합 A17|신뢰된 로컬 부모/전용 경로/ACL·reparse·파일 발행 경계 검증; 불명확 시 중단. Windows 실증 필요|

## 수정 계획 (미구현, 사용자 확인 및 독립검증 전 잠금 유지)
1. 수집 전용: F02~F05, 기존 R03. 허용된 26개 조회 유형 유지, 요청 값/범위 검증 및 공식 문서 확인. 채널별 중단, 최소 증거와 로컬 checkpoint, 안전한 부분회수. Windows 신뢰 경로/권한, bcrypt 및 버전 확인. 인증 외 변경 API 금지, 운영 DB 접근 금지. 공식 명세에서 효과/요청 계약 불확실한 route는 미호출로 기록. 소량 실계정 조회는 독립판정과 사용자 승인 이후에만.
2. 반출 전용: F01/F06/D01/R01 및 F02/F03 재검증. 명시적 경로별 승인 투영, 공식 공개 enum, 미승인 필드/동적 키 반출 금지, 합성 ID 관계, 민감 수치 및 구조 최소화. 로컬 검토 보고서/대응표/원본은 전달 금지. 실제 스키마에 의해 필요한 로컬 검토 및 추가 검증 분리. 사후 ZIP 검사 및 안전한 경로 검증. 전체 원문 복제보다 필요한 구조 투영 우선.
3. 코드 수정은 동일 scripts와 관련 테스트 중심. 기존 시험 및 감사 원본 보존; 새 경계 테스트 추가. 격리 Linux/Windows 자체검증, QA-04-R1 제한 재검증에서 수집 및 반출 판정 별도 요청. 실제 스키마 확인 후 반출 조건이 미충족이면 해당 부분만 추가 확인. 범용 프레임워크, 별도 DB, 기존 CORE 재감사 불필요.
4. 사용자 편의: 내부 수집과 반출은 분리하되 양쪽 승인 완료 후 단일 실행 제공 가능. 실패한 반출로 API 재호출하지 않음. 실제 데이터 로컬에만 저장. DATA-02C 공개 명세/완전 합성 자료의 준비만 가능. 실제 DB/Excel/API 관계 및 매핑·DB 확정은 근거 확보 이후. 기존 V/D/CAN 게이트 유지.

현재 판정: 신규 F01~F06 OPEN. 실수집 FAIL/보류, 외부 반출 FAIL/보류. CORE-00~09 및 QA-01~03 종결 유지. 이번 작업은 감사 검토 및 문서 갱신만 수행. LIVE_ENABLED=False 유지, 제품 및 테스트 변경 없음. 사용자 PC 반영 미확인.
