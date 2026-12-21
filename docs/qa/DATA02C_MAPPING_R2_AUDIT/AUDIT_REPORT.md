# DATA-02C Mapping R2 — 독립 재검증
기준: 2026-12-02, logistics_core_project (9).zip
ZIP SHA-256: b44268c249ae3f57d751ec5dded8e690d1646a1b34cec82cac7a2d0bebc23b6f
mapping SHA-256: 88ed2b7fff0f8792798ea16ff5c744c61ee7311eee53faaf341c784fd86dfbee
Git commit 및 PC 전체 소스 미확인.

## 판정
F17 제한 수정 PASS / VERIFIED. R2 종합 CONDITIONAL_PASS. F13~F16 VERIFIED 유지. 신규 확인 기존 결함 F18 MEDIUM OPEN (네이버 목록 부모 ID 검증 누락, 수정 전후 재현). 신규 수정 회귀 발견 없음. 실제 읽기 및 탐색 비교 조건부, 최종 영향 집계 확정 전 F18 처리 또는 발생조건 부재 확인. 외부 집계 공유 사용자 검토 후 별도 승인. 합성 JSON/ZIP FAIL 유지.

## 범위와 방법
R1 (8).zip과 R2 비교, 제출 diff 제품 부분 일치, manifest 후보4/의존4/CORE17 일치, 기존 tests/ 파일44개 불변. 비교대상 619개 중 소스/문서 등 지정 확장자 615개를 임시 디렉터리에 추출, 사후 원본 ZIP과 모두 일치. R1 대비 기존2 변경, 28 추가, 0 삭제. 기존 독립 시험 4개 파일은 이전 감사 원본과 제출 사본 바이트 단위 대조. Linux Python3.13.5, UID1000, SQLite3.46.1, openpyxl3.1.5. 네트워크 차단 audit hook을 주 실행기에 적용. 합성 자료 및 폐기용 DB만 사용. 운영 데이터·경로·인증정보·API 미접근, 제품 파일 무변경. 전체 CORE 재시험 및 공식 API 명세 전수 재검토 미실시.

## F17 검증
prepare_data02의 ID_RE(ASCII 숫자 1~20자리), mapping ident 기존 정책 불변. optional_echo_matches(62~66행) 및 api_indexes(245,258행)에서 요청 문맥 확인, 실제 필드 부재 허용, 정규화 일치만 허용. 명시 null/빈 문자열/0/음수/float/bool/객체/배열/비정상 문자열/21자리/유효 타 ID 거부. n_channel은 목록의 유일한 원상품 문맥 필요. 유효한 별도 응답 유지, 거부 응답은 detail_context_unverified만 증가; positive/absence/multiplicity/catalog 근거 제외. S08 R1 실패 2 subtests, R2 원본 재실행 통과. T01~06 통과(추가 정상/경계/거부/혼재/중복/순서/목록 문맥 시험). null 거부는 보수적인 신뢰 근거 제외 정책이지 API 계약 위반 확정이 아님. DETAIL_NOT_OBSERVED는 신뢰 가능한 상세 미관측, 실제 미수집 단정 금지.

## F18
api_indexes 201~213행 목록 첫 단계에서 parent=ident(obj(origin).get('originProductNo')); if cid and oid and (parent is None or parent==oid) 처리. 명시적 비정상 부모 번호와 실제 생략이 동일 None. valid child의 원상품번호/채널번호를 근거로 n_origins/n_list 등록, n_channel 원상품 echo가 정상이라도 상위 목록 신뢰 근거가 부적절. T07의 null/invalid-id/False/[]/0 모두 실패; R1/R2 동일. 진단 결과: n_products RECEIVED, unverified_channel=0, list/origin EXACT_MATCH 각1, option EXACT_UNIQUE_CODE_CANDIDATE 1, list/origin distinct_pairs 각1. 정상 생략/일치 대조 통과, 다른 유효 번호는 제외. 자세한 재현 및 조건은 FINDINGS.md 참조. 실제 API 반환의 계약 위반 또는 실제 상품 오매핑을 관측한 것은 아님. 동일한 증거 정책을 목록 단계에도 적용하는 최소 변경 권고.

## 기존 안전장치
기존 Q/R16+M17+S8=41/41; Q/R에는 기존 동시 변경 한계 진단도 포함. F13 검증 대상 재사용, index 변경 차단, 126개 합성 원본/118개 분석 대상, F14 범위/헤더, F15 상세 관측/부재, F16 양방향 관계 집계. 메모리 SQLite/쓰기 거부 및 읽기 경계, 고정 집계/민감 문자열 차단 등 기존 독립시험 회귀 없음. T04 민감 문자열 및 전체 출력 비교 통과. MAPPING_ENABLED=False, plan 및 전체 승인 플래그에도 APPROVAL BLOCKED 직접 확인. RECOVERY_ENABLED=True 기존 소진 승인, 실제 추가 호출/marker 삭제 금지. F08/F12, R01/R03 ZIP/D01 및 전체 입력 원자적 스냅샷 미보장 유지.

## 증거와 한계
개발 시험 직접: 제출본164/165, 메모리 복구 잠금165/165. 실패 기존 test_cli_locks_and_explicit_approval (승인 상태와 시험 전제 충돌). 독립 원본41/41. 신규 T01~07 중6/7, T07 하위5 실패. 기준 R1 T07/S08 총2시험(하위7 실패). Windows32/32 및 PC 후보4/의존4/CORE17 일치 제출 요약 확인, 직접 Windows 실행 아님. 오프라인 해시 검사 및 plan 직접 통과. 현지 Python/SQLite/openpyxl 및 실제 native ACL 검증 미확인. Windows 신규 시험은 합성 DB 역직렬화와 파일 시험을 포함하지만 ACL 판단 일부 모의됨. 폐기용 합성 파일로 해당 실제 입력 경계와 설치 버전 최소 확인. 본 실행환경의 무관한 spreadsheet startup warmup 경고가 일부 로그에 포함, unittest 완료 및 종료코드 별도 기록. 전체 운영 입력의 실제 호환성, 성능, 개인정보 재식별 가능성, 실제 mapping 오류 여부 미검증.

## 실행 조건
현지 hash 제출 증거는 변경 없는 경우 인정, 활성화 diff/변경 해시 재확인. 현지 Python/SQLite deserialize/openpyxl(3.1.5 검증 기준)/native 파일 경계, 고정 입력/ACL/비공유·비동기화/no-link/no-sidecar, 전 구간 전체 쓰기 중지 및 사용자 별도 읽기 승인. F18 수정 후 T06/T07, F17 관련 핵심 시험만 재확인 권고. 탐색 비교에 위험 수용 시 F18 영향 집계를 최종 확정 근거로 사용 금지. MAPPING_ENABLED만 승인 후 True 변경, 다른 잠금/범위 불변. 집계는 개인정보 직접값 없음에도 사업정보 포함; 실제 결과 검토 후 필요한 범위 별도 공유 승인. 신규 DB 설계/생성/이관 및 API 추가 호출 미승인. 전체 감사 반복 불필요.
