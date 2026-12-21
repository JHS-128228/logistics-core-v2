# DATA-02C Mapping R1 결함 등록부
기준 ZIP SHA256 b89f43d318a0d8c9cdcfd8836ce98fa52fdc24af57d699164e8c2061dd951d67; scripts/data02_mapping_probe.py SHA256 efe6a1bc44b33dda15850d1b7776387b0a8ee22f330987b8d11b3e7e0e190f06.

| ID | 심각도 | 상태 | 판정 근거 |
|---|---|---|---|
| F14 | MEDIUM | VERIFIED | M04/M05 원본 통과, S01~S03 통과. 실제 좌표 및 자원 제한, 다중 헤더 전체 폐기 확인 |
| F15 | MEDIUM | VERIFIED | M06/M07 원본 통과, S04/S05 정상·불완전·부재·충돌 분류 확인. F17은 상위 응답 ID의 검증 경계 별도 문제 |
| F16 | MEDIUM | VERIFIED | M13 원본 통과, S06/S07 독립 쌍 집계 및 관계 분리 확인 |
| F13 | MEDIUM | VERIFIED 유지 | Q/R 16/16 및 M10/M11; R06 전역 스냅샷 미보장 진단 포함 |

## QA04-F17 — 명시적으로 잘못된 상세 응답 ID를 생략된 ID와 동일 취급
MEDIUM / OPEN / P2. 이전에도 존재한 식별 문맥 검증 누락이며 새 상세 coverage 분류까지 영향 확대. 실제 읽기 안전성 비차단; 해당 네이버 결과의 최종 매핑 근거 사용 전 수정 및 독립 재검증 또는 해당 자료에 결함 발생 조건이 없음을 별도 로컬 검증. 탐색적 로컬 실행은 위험 수용 및 별도 승인 조건으로 가능.
- 위치: scripts/data02_mapping_probe.py api_indexes() 233~263행(특히 238~241, 253~258행), summarize() 434~446행. ident() 55~59행은 유효하지 않은 ID와 없는 값을 모두 None으로 반환. 상세 echo는 `echo is not None and echo!=oid/gid` 조건으로만 확인.
- S08 합성 응답: 요청 원상품 72, 그룹 73, 반환 객체의 대응 ID 필드를 `invalid-id`로 설정. 내부 option ID/코드 및 그룹 구성은 정상. 기존 response_state는 양쪽 RECEIVED. 명시적 비정상 echo는 유효한 문맥의 증거로 간주하지 않는 것이 기대 결과. 실제 detail_context_unverified n_origin/n_group 모두 0, 원상품/그룹 EXACT_MATCH, 조합옵션 EXACT_UNIQUE_CODE_CANDIDATE. 다른 원상품 74에 대한 그룹 비교도 R1에서 OBSERVED_DETAIL_TARGET_ABSENT로 집계. 양쪽 S08 subtest 실패. baseline S08도 실패, echo_diagnostic.txt에서 수정 전후 및 유효하지만 다른 echo(999) 정상 거부 대조.
- 근본 원인: optional echo의 필드 부재와 명시적으로 잘못된 자료형/값을 구분하지 않음. n_channel 역시 동일 분기 사용(코드 검토, S08 직접 시험은 n_origin/n_group). 공식 실제 응답에 해당 echo가 반드시 있다는 주장 아님. 필드가 없을 때 기존 요청 target 기반 검증은 유지 가능.
- 권장: 응답 계약상 선택적인 echo의 실제 부재와 존재하지만 파싱 불가능한 값을 구분. 명시적인 잘못된 echo에 대해 해당 응답을 미확인 처리하고 신뢰 가능한 positive/absence coverage 및 multiplicity에 사용하지 않음. null 허용 여부는 명세에 따라 결정. 정상적인 미반환 echo, 유효한 동일/다른 echo, 여러 상세가 섞인 경우, 조합/그룹/채널 상세, 집계 비출력 시험. 새 관리 모듈 불필요.
- 실제 자료에서 발생 여부 미검증. 원본 변경/직접 개인정보 유출/상태 변경 없음. 최종 매핑 계약의 정확성에 영향 가능. F15 원래 대상이던 유효한 상위 상세의 관측과 부재 구분은 해결됨.

## 기존 미해결
F08 MEDIUM OPEN(기존 local-review 차단), F12 LOW 유보, R01 재식별, R03 ZIP 발행 경합, D01 전체 실응답 스키마 미확정. F13 전역 단일 시점 보장 없음; 분석 전 구간 쓰기 중지. RECOVERY_ENABLED=True는 소진된 과거 승인; 추가 호출 및 marker 삭제 금지. 14/17 누적 등록 결함 VERIFIED; F08/F12/F17 잔여. F17은 수정 회귀와 구분하되 새로운 absence 집계의 영향 명시.
