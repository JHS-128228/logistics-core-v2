# DATA-02 후속 수집기 제한 독립검증

## 판정
- 전체 후보: CONDITIONAL_PASS. 실제 후속 수집 활성화: 보류. F09 수정 및 제한 독립 재검증 필수; F10은 같은 수정에 포함 권고(적어도 승인된 pilot 18개/집계 일치 확인 필수). F11은 비차단이며 함께 고치는 것이 효율적이다. 별도 사용자 승인과 현지 실행 기준/저장 경계 확인 필요.
- 외부 반출: FAIL 유지. DATA-02C는 공개/독립 합성 자료 및 승인된 로컬 분석 준비에 한정. F08 해결 또는 별도 출력 경계 승인 전 로컬 구조 보고서 생성 금지.
- 기존 QA01~03 종결, QA04 F01~F07 VERIFIED 및 WINFIX PASS 유지. F08 OPEN 유지.

## 범위와 식별
- 제출 ZIP `logistics_core_project.zip`, SHA256 `ad20511549d6fc92d5afd3137c40bf5493feea45996919f87f7541d77da4f069`; 버전 0.1.0, Git/사용자 PC 최신본 미확인.
- WINFIX ZIP SHA256 `a2af0410c1ce90874a9fa1c9f6e11faa99e3e5c3a2caa128929acd61ffe0460b`. 비교 기준: docs/scripts/src/tests 및 패키지 설정/README 등 비생성 파일, .venv/.git/캐시/egg-info 및 그 밖의 비대상 항목 제외. 392→421, 변경 5, 추가 29, 삭제 0. 실제 CORE 모듈 17/17 동일. manifest 12/12 일치. 추출 대상 검사 전후 421/421 일치. ZIP CRC 정상. 기존 독립시험 4종 동봉본과 감사 원본 일치. 제출 followup diff의 신규 소스/시험 파일 내용 일치. prepare_data02.py는 이전 WINFIX 기준으로 잠금 주석과 local-review 명시 차단만 변경; 역사 활성화 시험은 mock으로 기존 활성 상태를 재현한다. 전체 CORE 재감사 생략.
- 검토: PROJECT_STATUS 마지막 DATA-02 이력, DATA_02_FOLLOWUP_PLAN, AUDIT_REQUEST, Linux/Windows 증거, 기존 audit 및 소스/시험. 공식 공개 문서 선별 대조. 실제 API/DB/CompanyData/인증정보 접근 없음. 제품 소스 수정 없음.

## 요구사항별 결과
| 요구사항 | 결과 | 근거 |
|---|---|---|
| 기존 원본/기록 | 부분 충족 | hash/journal/route/vendor 검사 및 읽기 전용 재사용 정상(H01/H11); 9개 파일과 9개 활용 가능 응답 혼동(F10) |
| 미수집 22종 우선 | 부분 충족 | GROUPS가 26종 중 기존 4종 제외. 모든 22종의 실계정 성공 보장 아님. 반품 단건 대상 선정 F09 |
| 채널/구역 제한 | PASS | 쿠팡 9/16/35, 네이버 9/40/11, 60회/채널. 개발 경계 테스트 직접 실행; 독립 H05 네이버 실제 인증 함수(합성 bcrypt 및 모의 HTTP) 포함 60회(1+59), 각 구역 정확한 제한 |
| 오류 중단 | PASS 범위 내 | 401/429, 연속 3회 실패, 예산/크기 제한 상속; H04/C06 및 개발 회귀. 네이버 인증 실패시 index 저장. 채널별 중단이지 전 채널 일괄 중단 아님 |
| 중복/재시도/실행 | PASS 범위 내 | 기존 4종 제외, request_key 배치 순서 정규화, 실패 동일 요청 재호출 차단, 실제 O_EXCL 경합 H08 및 통합 run_live 두 번째 실행 거부 H11. 같은 pilot marker 한정, 다른 pilot/전체 운영 프로그램과 전역 잠금 아님 |
| ID 추출 | 부분 충족 | 네이버 공식 order/productOrder 문맥, 상품번호 구분 정상 H10; 쿠팡 반품/취소 ID 혼동 F09 |
| 신규 원본 | PASS 범위 내 | 별도 run, journal/sha 검증, 기존 pilot bytes 불변 H11. Windows native는 이전 WINFIX 증거와 변경 없음; 새 현지 경계는 운영 조건 |
| 상태 변경 차단 | PASS 범위 내 | 기존 26 route/transport 동일, 22 route 실제 후속 허용(19 GET/3 POST), 임의 route 차단; n_bundle_list 제외. 네이버 토큰 발급 1회 별도. 정상 CLI 계약이지 임의 Python 내부 호출에 대한 보안 sandbox 아님 |
| 외부 반출 | 잠금 PASS, 적합성 FAIL | LIVE_ENABLED=False, EXPORT_ENABLED=False, FOLLOWUP_ENABLED=False, --local-review 무조건 차단. 내부 합성 기능 위험 미해결 |
| 활성화 | CONDITIONAL_PASS / 현재 보류 | F09 수정, F10 처리 및 현지 승인/범위 확인 |

## 공식 명세 확인(공개 문서만)
- 쿠팡 반품 단건 조회: https://developers-v1.coupangcorp.com/hc/ko/articles/360034562353 — 반품 접수번호 지원, 취소번호 미지원. 반품/취소 목록: https://developers.coupang.com/ko/api/returns/return-cancellation-request-list-query — cancelType=CANCEL은 결제완료 단계 취소 조회. 철회 이력 POST: https://developers.coupang.com/ko/api/returns/query-return-withdrawal-history-by-receiptid?market=KR — 취소(반품) 접수번호를 조회하는 용도, 최대 50개 숫자. 따라서 F09 수정은 c_return에 한정, 철회 이력에서 취소/반품 ID 결합 자체를 금지할 필요 없음.
- 네이버 조건형 주문 상세: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-with-conditions-pay-order-seller ; 주문 상세: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-product-orders-pay-order-seller — productId 채널상품번호, originalProductId 원상품번호, groupProductId 그룹상품번호. 상품 목록: https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product. ID 종류의 대응은 타당. 실제 모든 필드/예외 스키마와 샘플의 구조는 미검증.

## 실제 시험
Linux Python 3.13.5, 일반 사용자(nobody), Python -S, 모의 HTTP 및 임시 디렉터리. 98/98 개발시험, 최초 QA04 20/20, R1 9/10(기존 B07 취약 기대 진단 오류: 안전 차단), R2 10/10(C09는 현 CLI 전체 차단으로 통과, F08 해결을 입증하지 않음), WINFIX 4/4, 신규 H01~H11 8/11(3 실패). 총 153회, 149 정상 종료, 3 실패, 1 기존 위험 진단 오류. 기존 B08/B09는 위험 재현을 기대하는 진단으로 합격으로 해석하지 않음. H05는 실제 인증 코드 경로, bcrypt 해시/HTTP 모의; H08 POSIX 실제 동시 파일 배타 생성, H11 Windows 경계만 모의한 양 채널 통합 run_live/원본 보존. 상세 TEST_RESULT.md.

## 결함 및 위험
F09 MEDIUM OPEN P1: c_return이 취소 번호 조회, 정상 반품 표본 누락. 활성화 전 제한 수정. F10 MEDIUM OPEN P2: 파일 수만으로 기존 pilot을 검증; 같은 수정에 포함 권고. F11 LOW OPEN P3: 반복 커서 부분 상태 표시 누락, 비차단. FINDINGS.md 참조. 기존 F08 OPEN, R03 ZIP 경합, QA04-R01 재식별, D01 실제 스키마 미확정. 기존 R/D/T/V/CAN 게이트 유지.

## Windows 및 실제 자료 증거
사용자 제출 Windows 98/98, 37.734초, plan 22종/60회/잠금 정상, PILOT_REUSE_VERIFIED 9+9 usable/10+9 조회 기록, 쿠팡 HTTP_504 1건은 서로 일치하는 요약. 실제 전체 로그/PC 해시 미제출. 이전 WINFIX native 검증 코드와 CORE 경계는 동일하므로 정식 Windows 전체 반복 감사 요구하지 않음. 실제 현지 소스 manifest와 import된 CORE 경계 확인, 이전 검증과 동일한 NTFS 경계/새 pilot 및 output 부모의 private ACL/비공유·비동기화 상태 확인 필요. 동일한 네이버 계정은 사용자 확인, 쿠팡 vendor 일치는 코드 검증. 기존 18개 원본 직접 열거나 받은 것 아님; 504 실제 서버 원인은 미확인.

## 활성화 전 조건
1. F09 반품 ID 문맥 수정, F10 승인된 18개 재사용 계약 확인(가급적 코드로 9+9 강제), F11 비차단 처리 결정. H03/H02/H07 및 핵심 회귀 재검증. 전체 CORE 반복 불필요.
2. 동일 계정/신뢰 저장 경계 및 실제 PC 최신 후보 해시 확인. 승인된 pilot run 하나를 지정, inspect-pilot 결과 9+9 활용 가능, 10+9 기록, 쿠팡 HTTP_504 1건/네이버 실패 없음 대조. 원본/요청값/인증정보 외부 전달 금지.
3. 별도 사용자 승인, 최초 후속 실행 1회(쿠팡60/네이버60 인증 포함; 구역 9/16/35,9/40/11, 전체 120). 동시 실행/자동 재실행/marker 삭제 금지. 운영 프로그램 호출과 경합 방지. 활성화 diff와 해시 확인: FOLLOWUP_ENABLED만 True, 기존 LIVE/EXPORT False, local-review 차단 유지, route/예산/파일 경계 유지. 종료/부분 실패 후 새 승인 없이 재실행 금지.
4. 반출 별도 검증. F08/ZIP 경합/재식별/실제 스키마 검증 선행. 전체 22종·상품 전수·클레임 기간/페이지 전체 확보나 실제 운영 부하 안전성 보장 아님.

## 유지보수성
기존 transport/Collection/journal/Windows 경계 재사용 적절. 구역별 Counter, 한 번의 exclusive marker로 충분; 분산 잠금/복구 DB/복잡한 재시도 시스템 불필요. F09는 기존 rows/event 요청 문맥을 유지해 필터링, F10은 count 검사, F11은 기존 limited/reason 재사용으로 제한 수정 가능. 향후 모드별 정책이 어긋나지 않도록 별도 수집 계획만 관리.

## 한계 및 독립 결정
전체 CORE 시험, 실제 Windows 직접 실행, 실제 파일 ACL 및 동기화 상태, 실제 계정/응답/개인정보/부하/실제 원본, Git 최신본, 모든 26개 공식 스키마, 전원차단 미검증. 제출본의 증거와 독립시험 분리. 감사용 추출 파일만 사용, 운영 자료 접근 및 제품 코드 수정 없음. 활성화 범위와 외부 반출 별도 판정. F09는 실제 상태 변경 위험이 아니라 유효 표본 누락/오류 요청이므로 MEDIUM이지만 사전 수정 필요; F10은 불일치 pilot을 허용하나 hash 검증 자체의 우회 아님; F11은 부분 표시 누락이며 중복 전송 자체는 차단. 최종 승인 사용자가 결정.
