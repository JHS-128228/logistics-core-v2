# QA-04 — DATA-02 자료 수집 및 합성 반출 안전성 독립감사
## 1. 대상 및 범위
제출 logistics_core_project_QA4.zip, SHA-256 eb725ac2e26ff8d811a8f5fd795c40219ef116adef100b8bc5d7aae9eb3c3424.
ZIP 항목 1503(디렉터리 포함), 일반 파일 항목 1338. scripts/, tests/unit/, src/logistics_core/의 Python 파일 70개만 임시 경로에 추출. 제품 코드 및 원본 ZIP 수정 없음. DATA_02_SOURCE_SHA256.json 2/2 일치, QA03-R2 제품 17/17 동일, 추출 파일 70/70 바이트 일치. 사용자 PC/Git 미검증. 제출 문서 QA04_AUDIT_REQUEST, PROJECT_STATUS, DATA_02_READ_SCOPE(개정 우선), DATA_02_ACQUISITION_DESIGN(역사 기록), reference/api 2개, Windows summary 및 Linux 증거 참조. 공개 공식 문서 대조는 QA04_API_REVIEW 참조.
실제 API/운영 DB/실제 CompanyData/실제 인증정보 및 고객정보 접근 없음. 기존 CORE 전체 회귀 시험 미수행(제품 동일), DATA-01 10개와 DATA-02 39개 직접 실행 통과. 추가 독립 시험 20개 7 통과/12 실패/1 오류(정상 공개 구조 조각의 안전 차단). 실패 건수=결함 수 아님.
## 2. 최종 요약
FAIL. 6건의 확인된 구현·설계 부족(HIGH 1/MEDIUM 5), 기존 R03 및 반출 위험/공식 스키마 준비도 별도. 실제 개인정보 누출/업무 변경/계정 차단 없음. 현재 CLI 잠금 확인. 실제 수집 및 외부 반출 승인 보류, DATA-02C 공개 자료/합성 자료 준비 조건부 가능. 자세한 코드 근거·발생 조건·기대/실제·수정 방향·재시험은 QA04_FINDINGS.
## 3. 조회 안전성
ROUTES 26개(쿠팡 14/네이버 12; c_daily/c_minute는 같은 메서드·경로의 다른 조회 유형), 23 GET/3 조회 POST. n_bundle_list GET 부수 효과 공식 확인 및 제외 적절. 인증 POST는 별도. 경로 식별자, 고정 host, 제한 body, query 키 allowlist, URL encoding, HTTPS, proxy/redirect 차단, no automatic retry, call/byte limits, CLI lock 적절. 낮은 수준 함수는 직접 호출 가능; 잠금은 정상 CLI의 사용 규칙. 모든 query 값의 검증/실서버 권한·TLS·계정별 rate limit 확인은 미완료. 429 이후 20회 모의 호출(F04). 0.3초만으로 다른 앱과 공유되는 실제 quota 보장 불가. 실제 소량 승인 전 해당 채널 중단 정책 및 독립된 raw-only 수집 경로 필요.
## 4. 개인정보 및 반출 경계
raw bytes 보존(정상 봉투 및 HTTP200 업무 오류 범위), SHA 확인, 기존 파일 배타 생성, unknown/secret field 차단, ZIP in-memory 생성물만 포함, CRC 및 엔트리 검증 정상. 정적 링크 차단 정상. F01: 전역 필드명 목록만으로 문맥/타입 불일치 및 동적 키 차단 불가능. F02: 비정상 봉투 수집 성공 및 replay 허용. F06: 업무 enum 손실. D01: 정상 공식 응답도 미등록 키로 차단될 가능성 확인. 안전성을 위해 차단하는 것은 정상이나 자료 확보 후보의 준비도는 부족. R01: 원본 수치와 일치 가능성, 구조/날짜 간격/개수는 보존되며 완전 익명화 아님. 공식 API가 개인정보(통관·연락처 등)를 포함할 수 있어 raw 최소화·접근 제한 필요. 검토 보고서 key path에도 민감정보 가능, 현지에만 유지. 외부 반출은 route/path/type 기준의 제한된 구조 투영 및 독립 로컬 반출 검사 이후 사용자 승인.
## 5. 수집·증거·복구
F03: 로컬 index에 전체 요청 문맥 없음, calls=0 모순 수락. F05: 정상 JSON이어도 잘못된 top-level의 진단용 raw 미보존, 네이버 인증 실패 후 해당 index 없음. 완료 배치 replay는 API 없이 정상; 불완전 배치의 자동 재개 미지원은 문서상 제한. 자동 재호출 관측 없음. 기존 성공 원본 회수와 명시적 실패/중단 상태를 기록하는 최소 메타데이터 필요. 7일/3페이지/상품 20페이지/최대 100개 상세/600회 상한은 표본 범위; 전수 수집 요구하지 않음. 구체 누락·커서·권한 실패 사유를 분석 전 확인.
## 6. 경로 및 운영 환경
checked의 사전 검사와 실제 open 사이에 교체 가능한 경합 A17 확인(기존 R03). Windows reparse/junction/ACL 미검증, 파일 생성 모드 0700은 Windows ACL 실증을 대체하지 않음. trusted parent 및 권한 제한된 전용 로컬 루트, 원본/반출 경계 검증, 신뢰 경계 불명확하면 실패. 운영 DB, 이전 프로그램 변경 없음. 실제 정상 경로·사용자/권한·실제 Windows 실행 증거 필요. 관리자/악의적인 동일 사용자에 대한 완벽한 격리를 별도 범용 프레임워크로 강제하지 않음.
## 7. 테스트 평가 및 실용성
기존 테스트는 기본 lock, URL/body 차단, 모의 auth, HTTP/JSON 오류, 재사용, 동적 unknown, link, alias 등을 커버. test_collect_naver_mock_all_types의 fallback data list는 여러 endpoint의 실제 봉투와 일치하지 않아 route 호출 여부만 입증한다. test_collect_coupang_mock_all_types 역시 모든 route에 동일한 예시 list를 사용. 49개 통과만으로 공식 스키마와 반출 안전성을 보장 못 함. 신규 시험은 결함/설계 제한 구분(테스트 결과 파일). 단일 script, 표준 라이브러리, 소규모 모의 시험 유지. 범용 개인정보 분석 프레임워크나 별도 DB, 전면 리팩터링 불필요. collect와 export를 논리적으로 분리하고 로컬 index 및 route별 최소 스키마를 재사용하는 것이 적절.
## 8. 독립 판정 및 종결 조건
QA04_VERDICT 참조. 우선 실제 수집 안전성(F02~F05/R03)과 raw-only 수집의 명시적 사용자 승인, 다음 공개 구조+실제 로컬 스키마 확인 후 F01/F06/D01/R01 및 안전한 반출 검증. 실제 자료 없이 먼저 합성 검증; 실자료가 필요한 검토는 현지에서 수행하고 비민감 구조/집계만 승인 하에 반출. DATA-02C는 공개 명세, 독립 생성 fixture 분석 준비 허용, 실제 업무 관계는 근거 확인 후. 기존 운영 접근 및 API 변경 제한 유지.
## 9. 미검증 및 독립 판단
Windows 49개 요약 확인, 상세 실행 원문·현재 PC hash·경로 경합·권한·bcrypt 환경 미확인. 실제 인증/외부 API/실제 응답/데이터량·실제 재식별 가능성/운영 규모 성능·강제종료 후 파일 fsync 내구성/실제 ProductsDB 및 Excel join 미검증. 공식 문서 공개된 방법/경로/일부 파라미터와 응답 계약 대조; 전체 최신 스키마를 확보하거나 실응답 호환성 검증한 것은 아님. n_carriers 최신 봉투 상세 일부 미확인. 첫 subprocess에서 환경 warmup 경고가 출력되어 -S로 재실행, 정상 시험 결과 확인. 신규 시험은 명세 및 독립 안전성 기대를 적용. F01~F06에 설계 보완 포함, D/R 별도 분류. QA03-R2와 동일한 CORE 소스 재감사 생략.
