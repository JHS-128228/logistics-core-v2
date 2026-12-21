# DATA-02C Mapping R2 — 개발 측 독립감사 검토 (2026-12-02)

## 기준 및 판정
- 감사 대상: logistics_core_project (9).zip, 감사 보고서 기재 SHA256 b44268c249ae3f57d751ec5dded8e690d1646a1b34cec82cac7a2d0bebc23b6f. 전체 대상 ZIP 및 PC Git은 개발 측 미확인.
- 제출 감사 패키지 CRC 정상, SHA256 41a3ce70f81dd5458fda0f9b7dd949c741a9c2e04bf244af7c3902d636358a9c.
- F17 VERIFIED/PASS, F13~F16 유지. 종합 CONDITIONAL_PASS. F18 MEDIUM/P2 OPEN, 기존 잠재 결함이며 R2 신규 회귀 아님. 누적 15/18 VERIFIED; F08/F12/F18 잔여. 감사의 R1 재현 및 전체 시험은 감사 증거이며 이번 개발 측 직접 실행 아님.
- 감사 전체 DATA-01·02 잠금 모의165/165, 활성164/165(기존 잠금 전제 1 실패), 기존 독립41/41, 신규6/7(T07 하위5 실패). 사용자 Windows32/32, 후보4/의존4/CORE17 해시 제출 기록 유지.

## 개발 측 직접 검증
- 기존 보유 ZIP들의 Python 파일을 감사 source_sha256.txt 기준으로 격리 경로에 재구성, 123/123 일치. 후보4/의존4/CORE17 해시 모두 일치. 재실행 후 123개 해시 불변 확인. 실제 운영 입력/DB/인증 복사 및 접근 없음.
- Linux UID1000, Python3.13.5, SQLite3.46.1, openpyxl3.1.5. 감사 원본 run_audit.py(네트워크 차단 hook) 및 독립 시험 파일 그대로 실행.
- PYTHONPATH=PROJECT/src:PROJECT/scripts:PROJECT/tests/unit:AUDIT/replay_source:AUDIT, PROJECT에서 python -B AUDIT/run_audit.py prior AUDIT/replay_source: 41/41 PASS, 5.950초, exit=0.
- 동일 환경 python -B AUDIT/run_audit.py new AUDIT: 6/7 PASS, T07 하위5 실패, 0.015초, exit=1. 로그 DATA02C_MAPPING_R2_DEVELOPMENT_REPLAY.txt.
- 이번 전체 DATA-01·02 및 CORE 재시험, 실제 Windows 환경/ACL/입력 호환성 검증 없음. 소스/시험/잠금/DB 변경 없음.

## F18 수용 및 다음 수정 계획 (미구현)
- api_indexes 첫 n_products 목록 pass에서 parent=ident(obj(origin).get('originProductNo')); 조건 parent is None or parent==oid가 실제 필드 생략과 명시적 잘못된 값을 동일 취급. 자식 ID가 정상인 경우 신뢰할 수 없는 목록 관계가 n_origins/n_list 및 이후 n_channel 근거로 사용된다.
- T07 null, invalid-id, False, [], 0의 하위5 실패 직접 재현. 실제 운영 데이터에서 발생했는지는 미확인. 개인정보 노출 또는 실제 상품 오매핑 관측 아님.
- 개발 판단: 수용. 신규 통합 ProductsDB 최종 계약의 근거 오류를 줄이기 위해 탐색 실행 전 최소 수정 권고. 기존 optional_echo_matches를 부모 필드 검증에 재사용, 비정상 목록 관계만 제외, 정상 별도 목록/상세 근거 유지, 고정 집계로 거부 관계 관측 가능성 확보. 기존 식별 정규화 및 F17 상세 정책 유지. T06/T07 및 F17 핵심 회귀와 혼재·순서 독립성 시험, 위험 비례 제한 재검증. 전체 CORE/Mapping 재감사 불필요. 아직 수정하지 않음.
- 감사상 실제 읽기는 비차단(현지 조건부), 탐색 분석은 별도 위험 수용 조건부. 영향 집계의 최종 사용은 F18 처리 또는 발생조건 부재 확인 전 금지. 이번 개발 판단은 수정 우선이며 실제 읽기 승인 아님.

## 승인 및 잔존 위험
- MAPPING_ENABLED=False 유지. 별도 읽기 승인 후 해당 스위치만 변경, diff/변경 해시 검증. 현지 Python/SQLite deserialize/openpyxl 및 폐기용 합성 native 경계, 고정 입력 위치/ACL/no-link/no-sidecar/비공유·비동기화, 전체 입력 쓰기 중지 조건 필요. 집계 외부 공유도 실제 결과의 사업정보 사용자 검토 및 별도 승인 필요.
- F08/F12/R01/R03 ZIP/D01/F13 전역 동시변경 한계 및 합성 JSON·ZIP 반출 FAIL 유지. 소진 복구 재실행·marker 삭제 금지. 추가 API 호출, 운영 DB 수정, 신규 ProductsDB 스키마 확정/생성/이관 미승인. 신규 DB 구축 방향 자체는 유지.
- 상태 문서와 감사 자료만 갱신. 사용자 PC 반영 미확인.
