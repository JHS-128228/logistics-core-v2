# DATA-02 원본 구조 확인 1단계 — 값 없는 제한 진단

- 2026-12-02, 대상: 사용자가 실행한 pilot/followup/naver-recovery의 5개 채널별 저장 폴더.
- 사용자 제출 집계: 원본 126개(쿠팡64, 네이버62), 정상/빈118, 구조 불일치8. 원본 실제 검사 결과가 아님.
- 추가 API 호출 및 재수집 금지. 기존 승인 단일 실행은 소진. 수집기 스위치와 제품 소스는 이번 패치에서 변경하지 않음. 기존 marker 유지.

## 목적 및 범위

기존 `recovery_prior()`로 최초·후속 75개와 이전 실행 기록을 검증하고, recovery marker 및 51개 응답/기록을 `load_collection()`과 사용자 제출 집계로 대조한다. 실제 구조 불일치인 c_history 3개, n_standard 5개에 대해 원본 SHA256을 재확인한 후 고정 경로의 자료형만 출력한다. 네이버 n_products/n_origin/n_channel/n_group의 명시된 후보 경로에서 양의 정수형 식별번호가 하나라도 관측되는지 Boolean으로 확인한다. 후보가 없다는 결과는 해당 경로에서 발견하지 못했다는 뜻이며, 전체 원본에서 해당 필드가 존재하지 않는다는 뜻은 아니다.

자료형 어휘: object, array, string, integer, number, boolean, null, absent. absent는 경로에 일치하는 노드가 없음(빈 배열 내부 포함). 응답별 유형을 동일한 구조 요약으로 묶고 응답 파일 개수만 출력한다. 고정 경로에는 공식 명세 및 기존 코드의 필드명과 진단용 후보 경로가 포함된다. 공식 명세에 후보 경로가 모두 존재한다는 주장이 아니다.

## 보안 경계

- 실행: `python -B -X utf8 scripts\data02_structure_probe.py --confirm-private-storage`
- 고정 3개 Run만 접근하며 임의 경로를 받지 않음. 기존 Windows 경로 보호/ACL/읽기 핸들·원본 및 journal 검증 재사용. 인증파일, DB, API, 쓰기 함수, ZIP 생성 경로를 호출하지 않음. import된 경계 모듈 및 수집기 해시 확인. 신뢰된 PC/비공유·비동기화 경로 유지 전제.
- 출력은 고정된 필드 경로, JSON 자료형, 집계 및 Boolean만 사용. 실제 값, 동적 키, 파일명, 오류 상세 문자열, 경로, 실제 식별번호, 원본 해시, 인증정보, 주문/상품 레코드 개수는 출력하지 않음. 예외는 고정 stage와 BLOCKED로 처리.
- 기존 local_structure_review 및 export_run 잠금 유지. F08 보고서 저장 경계, R03 ZIP 경합, R01 재식별 위험, D01 전체 스키마 검증은 미해결. 이번 도구는 기존 보고서·합성 ZIP 생성 기능의 우회가 아니며 외부 반출 승인을 뜻하지 않음. 전체 스키마 보고서, 합성 자료, 원본/저널/인덱스 업로드 금지. 출력에 실제 값이나 미승인 정보가 보일 경우 전달하지 않음.

## 공식 명세 참고

- 쿠팡 https://developers.coupang.com/ko/api/shipments/searching-delivery-status-change-history : 응답 표에서는 code/message/data 배열을 정의하고, 응답 예시는 최상위 shipmentBoxId와 data 배열의 상태 항목을 보여 줌. 표/예시 차이는 실제 원본으로 확인해야 함.
- 네이버 https://apicenter.commerce.naver.com/docs/commerce-api/current/get-standard-option-by-category-product : 카테고리별 표준형 옵션 조회. 2.90.1 검색 결과에서 optionSetRequired boolean 필수 확인. 실제 응답 형태 미확인.
- 현재 검증기의 조건을 완화하거나 불일치 응답을 정상으로 변경하지 않음.

## 자체시험 및 다음 단계

합성 원본126개를 기존 수집·저널 기능으로 생성하여 검증. 새 시험 5개: 원본/저널 보존, 민감 키/값 비출력, null/boolean/정수/배열 구분, 원본 변조, marker 변조, 승인 누락 및 예외 문자열 차단. 잠금 기준에서 기존 113개+신규5개 =118/118 Linux 비특권 PASS. 실제 활성화 기준에서 신규5개 별도 PASS. Windows 및 실제 원본 검증 미실시. 제품 소스/기존 시험 불변. 감사/반출 판정 유지. 실제 진단 결과 확인 후 필요한 합성·구조 자료의 범위를 정하고 별도 반출 안전성 검증을 수행할 것.
