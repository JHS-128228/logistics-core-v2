# 결함 등록부 — Mapping R2

## QA04-F17 MEDIUM — VERIFIED
기존 결함: 상세 echo의 생략과 명시적 비정상값이 동일 None으로 처리. R2 helper와 3 route 분기 적용. S08 원본 R1 실패/R2 통과, T01~T05 추가 통과. 근본 원인 해결. 기존 F13~F16 상태 유지.

## QA04-F18 MEDIUM — OPEN (P2)
대상 ZIP b44268c249ae3f57d751ec5dded8e690d1646a1b34cec82cac7a2d0bebc23b6f.
파일 scripts/data02_mapping_probe.py, api_indexes 201~213행. 첫 목록 pass의 parent=ident(obj(origin).get('originProductNo')); if cid and oid and (parent is None or parent==oid): n_origins/n_list 등록.
발생: n_products contents 원상품 객체에 originProductNo 필드가 명시적으로 존재하지만 null, 잘못된 문자열, boolean, 배열, 0 등. 자식 channelProducts의 원상품번호/채널번호 및 코드는 정상. 동일 채널의 상세 응답에서 정상 원상품 echo가 존재.
기대: 생략과 명시적으로 유효하지 않은 상위 식별번호 구분. 비정상 목록 행은 관계 근거 제외, 그 행만이 근거일 경우 n_channel 미확인. 유효한 별도 목록/상세 근거는 유지.
실제: 다섯 입력 모두 n_products RECEIVED, detail_context_unverified.n_channel=0, naver_order_list_context EXACT_MATCH 1, naver_order_origin_context EXACT_MATCH 1, naver_order_option_context EXACT_UNIQUE_CODE_CANDIDATE 1, naver_list_product/naver_origin_product distinct_pairs 각1. 정상 생략/일치 및 다른 유효 번호 대조 통과(T06). T07 하위5 실패 및 R1 동일 실패. 실제 업무 자료 미사용.
영향: 잘못된 목록 증거에서 파생된 채널 상세 일치 및 관계 집계; 실제 오매핑 또는 개인정보 노출 관측 아님. F17의 수정 후 신규 발생이 아니라 인접한 기존 누락. 기존 F17 VERIFIED 유지.
권고: 기존 optional_echo_matches를 목록 부모와 유효한 자식 원상품번호 비교에도 적용하고, 거부 목록 관계의 관측 가능성을 유지. 정상 생략/동일/불일치/비정상, 유효 별도 목록 혼재 및 순서 독립성 확인. 신규 엔진 불필요.
차단: 실제 읽기 비차단. 탐색적 비교 사용자 위험 수용 조건부, 영향받는 네이버 매핑 최종 해석·계약 확정 전 수정 또는 발생조건 부재 확인. 별도 API 호출 불필요.

## 누적
F01~07/F09~11/F13~17 VERIFIED(15/18). F08 MEDIUM OPEN, F12 LOW 유보, F18 MEDIUM OPEN. R01/R03 ZIP/D01 및 F13 전역 스냅샷 한계 유지. QA01~03 기존 상태 유지.
