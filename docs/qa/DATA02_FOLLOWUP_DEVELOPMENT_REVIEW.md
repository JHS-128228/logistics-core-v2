# DATA-02 후속 수집 독립감사 개발 측 검토 (2026-12-01)

## 판정 및 검토 기준
- 독립 판정 CONDITIONAL_PASS, 실제 후속 수집 HOLD. F09 MEDIUM P1, F10 MEDIUM P2, F11 LOW P3. 기존 QA01~03 종결, F01~F07 VERIFIED, WINFIX PASS 유지. F08 OPEN, R03 ZIP/R01/D01 미해결 및 반출 FAIL 유지.
- 감사 원본 ZIP SHA256: 3ddc14391288d70599a5123d812263986a6b28174cf0a7f8609502d5c6241079; 감사 보고서의 대상 전체 ZIP SHA256 ad20511549d6fc92d5afd3137c40bf5493feea45996919f87f7541d77da4f069. 이 전체 제출 ZIP은 직접 제공받지 못했으며, 보유 WINFIX 기준 ZIP과 활성화/후속 후보/Windows 인계 패치로 대상 소스·시험을 재구성했다. 이전 활성화 패치의 시험 2개를 복원하여 현재 manifest 12/12 및 감사 목록 12/12 일치, CORE 모듈 17/17 감사 해시 일치. 사용자 PC 전체 및 Git 미확인.
- Linux 비특권 nobody, Python -S, PYTHONPATH=src, PYTHONDONTWRITEBYTECODE=1. 신규 독립 시험 원본 11개 직접 재실행: 8 정상, 3 실패(H02/H03/H07), 동일 재현. 개발 시험 98/98 PASS(2.368초). 기존 기타 독립 시험 및 CORE 전체는 재실행하지 않음. 독립 시험 파일 자체 변경 없음. 실제 API/DB/CompanyData/인증 접근 없음.

## 결함 판단
| ID | 개발 판단 | 원인 및 대응 | 우선순위 |
|---|---|---|---|
| F09 | 수용 | data02_followup.py Followup.get/coupang/claim_details: 신규 rows의 meta가 {}이고 c_returns의 CANCEL/RETURN 응답을 합쳐 c_return에 사용. H03 실제 모의 대상 101,102,103 / 기대 901. 조회 문맥 보존, RETURN으로 확인된 ID만 단건 조회. 불명·상충 유형 제외/기록. 철회 이력 POST는 취소/반품 모두 허용하는 기존 범위 유지. | 활성화 전 필수 |
| F10 | 수용 | load_pilot: load_collection이 적격 응답만 반환하지만 파일 9개만 검사. H02 원본 9개 중 적격 8개도 허용. hash 우회 아님. 양 채널 적격 9개, 조회 기록 10/9, 인증 0/1, 오류 504 1/0 및 승인된 route/상태 집계 일치 검증. 실제 승인 run 일치 여부를 실행 진입점에서 강제하는 방안 포함. 다른 pilot 자동 허용 금지. | 동일 패치 |
| F11 | 수용 | Followup.get/coupang/summary: 반복 cursor는 중복 전송 차단되지만 limited=False 및 SWEEP_FINISHED. H07 재현. 기존 limited 및 사유 기록을 활용하여 REPEATED_CURSOR와 부분 수집 표시. 전수 수집 요구 추가 아님. | 동일 패치(비차단) |

공식 공개 명세 재확인: https://developers.coupang.com/ko/api/returns/query-one-return-request (취소번호 미지원), https://developers-v1.coupangcorp.com/hc/ko/articles/360034027374 (철회 조회 취소·반품 접수번호 최대 50개). 최초 감사 URL 직접 열기는 cache miss였으나 공개 검색 결과에서 해당 공식 설명을 확인했다. 모든 실제 응답 스키마 미검증.

## 제한 수정 및 검증 계획
- 사용자 승인 후 data02_followup.py 중심으로 세 결함 통합 수정. 기존 prepare_data02.py/26종 route/transport/CORE 변경 불필요한 방향. 원본/기존 수집 기록 변경 금지. 기존 98개 개발 시험, 신규 독립 11개 원본, 추가 반품·취소·상충 문맥/재사용 적격 수·집계/커서 중단 테스트. 기존 독립 합성 자료와 실제 승인된 pilot의 집계 조건을 혼동하지 않도록 합성 테스트에서는 별도 명시적 계약으로 검증할 계획; 실제 실행 계약 완화 금지.
- Windows 후보 해시 및 import CORE 경계, 사전 점검, 실제 pilot의 9+9 적격 응답 및 집계 확인. 이전 WINFIX 네이티브 시험 전체 반복은 감사에서 요구하지 않음. 저장소 및 동일 네이버 계정 조건 확인. 쿠팡 vendor 기존 검증 유지. 기존 운영 호출과 병렬 실행 금지.
- F09 필수 제한 독립 재검증, F10/F11 동일 수정 포함 권고. 독립 판정 이후 별도 사용자 실제 실행 승인 및 활성화 diff 확인. FOLLOWUP_ENABLED만 True, LIVE/EXPORT False, local-review 차단 유지. 채널별 60(인증 포함), 구역 9/16/35 및 9/40/11, 단일 pilot 1회 및 자동 재시도 금지. 새 승인 없이 재실행/marker 삭제 금지.
- 이번에는 문서 및 감사 원본·개발 재현 로그만 제공. 소스/시험/manifest/잠금 변경 없음. 사용자 PC 적용 미확인. 후속 수집의 실제 권한/부하/모든 API 성공·상품 전수 보장 및 반출 적합성 미검증. F08 등 반출 관련 수정은 수집 이후 별도 단계.
