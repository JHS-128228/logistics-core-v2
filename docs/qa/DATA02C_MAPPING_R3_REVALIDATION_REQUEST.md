# DATA-02C Mapping R3 — F18 제한 독립 재검증 요청

대상: R2 감사 해시 기준의 R3 수정 후보. Git commit 및 사용자 PC R3 해시 미확인. 사용자 제출 Windows 대상 시험·plan 결과 정상. `docs/logic/domain/DATA_02C_MAPPING_R3_SHA256.json` 및 `DATA02C_MAPPING_R3.diff` 기준 동일 후보 확인.

F18 수정: 기존 optional_echo_matches()를 n_products 부모 검증에 재사용하고, 거부된 자식 관계를 목록/상세 근거에서 제외한다. 정상 별도 근거 유지. 고정 `list_context_unverified.n_products`는 거부된 자식 관계 관측 횟수다. 기존 제품 변경 1개, 기존 시험 불변, 신규 합성 시험5개.

개발 측 Linux 결과: 감사 기준 Python123개 일치(수정 후122개 불변), 매핑37/37, 독립 M/S/T 원본32/32, 수정 전 T07 하위5 실패 재현, 후보5/의존4/CORE17 해시 일치, plan 잠금 정상. 전체 DATA-01·02 및 CORE, Q/R은 이번 미재실행. Windows 대상 시험37/37 PASS(24.882초, 사용자 제출), plan enabled=false. PC R3 해시는 결과 미제출이며 감사 전달 전 확인 필요. 이번 문서 갱신에서 추가 시험 없음. 개발 측 보유 ZIP의 후보5/의존4/CORE17 사본 해시 26/26 일치.

검증 사항: F18 부모 생략/일치/불일치/비정상, 정상·비정상 혼재 및 순서 독립성, n_channel의 신뢰 문맥과 F17 회귀, 유효 별도 n_origin 근거 보존, 추가 카운터의 의미 및 출력 안전성, 기존 읽기 잠금/원본 보호 유지, 실제 로컬 비교 및 제한 집계 공유의 적합성. 이는 개발 측 인지 위험이며 독립 검증 범위를 제한하지 않는다. 전체 CORE 반복 감사는 요청하지 않는다. 추가 시험 및 최종 판정은 감사자가 독립 결정한다.

격리 합성 자료만 사용하고 실제 CompanyData, 운영 DB, Excel/CSV, API 원본, 인증정보 및 실제 API에 접근하지 않는다. MAPPING_ENABLED=False 유지. 실제 자료 읽기·공유·신규 DB 생성/이관은 별도 승인. F08/F12/R01/R03 ZIP/D01/F13 전역 동시변경 한계 및 합성 반출 FAIL 기존 상태 유지.
