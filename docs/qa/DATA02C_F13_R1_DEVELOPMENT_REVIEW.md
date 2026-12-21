# DATA-02C F13 R1 개발 측 최종 검토 (2026-12-02)

## 판정 및 근거
- 독립 감사 F13 VERIFIED / 제한 재검증 PASS 수용. 신규 등록 결함 없음. 전체 CORE 감사의 재개 불필요.
- 감사 대상 Python 소스 86/86(후보 manifest 6/6, CORE 모듈 17개 포함)을 보유 프로젝트와 패치에서 SHA256 일치 기준으로 재구성. 감사 대상 전체 ZIP 및 PC Git 상태 직접 미확인. 감사 원본 ZIP CRC 정상.
- 실제 코드 확인: prepare_data02.VerifiedCollection/load_collection은 기존 3개 반환 계약에 검증 index/digest 결합. data02_business_probe.verified_rows는 같은 검증 index/eligible rows 소비, 진단 원본 digest 및 응답 분류 확인, 중복 파일 및 전후 index digest 검사. 이전 Q10 근본 원인 해결. 이미 처리한 폴더의 이후 변경까지 감지하지 않는 한계는 기존 쓰기 중지 조건으로 관리. 전 저장소 원자적 스냅샷 보장 아님.
- Linux Python 3.13.5 일반 사용자 nobody, 격리 합성 시험: 기존 Q01~10 및 신규 R01~06 원본 수정 없이 재실행 16/16 정상(4.008초). R06은 한계 진단. 전체 133개 및 CORE 전체 시험 이번에 재실행하지 않음. 상세 DATA02C_F13_R1_DEVELOPMENT_REPLAY.txt.
- 독립 결과: 잠금 모의 133/133, 활성화 132/133(기존 소진 스위치와 잠금 시험 충돌), Q10/10, R6/6. Windows 사용자 제출 20/20; 감사자 Windows 직접 실행 없음.

## 다음 단계
- 현지 후보 6개 및 CORE 경계 import 3개 해시 검증: `python -B -X utf8 docs\qa\data02c_r1_hash_check.py` (DATA02C_R1_HASH_OK). PC 결과 미제출.
- 기존 신뢰·비공유·비동기화 저장소, 원본/index/journal/marker 전체 쓰기 중지 및 사용자 승인 조건에서 수정된 `python -B -X utf8 scripts\data02_business_probe.py --confirm-private-storage` 재실행 권고. 기존 탐색 출력과 비교; 사용자 사업정보 검토 후 고정 출력만 공유. 원본/실제 값/해시/동적 키 금지.
- 상품 매핑 검증 계획의 설계 및 합성 시험 착수 가능. 실제 ProductsDB/Excel/API 원본 결합은 별도 읽기 승인 및 신규 도구의 읽기 경계/출력 안전성 확인 후 실행. 직접 코드, 옵션/그룹 구성, 중복/누락/활성, Excel 버전 및 포장 규칙 관계 비교. 매핑/DB 설계 확정 미실시. 기존 자료 활용, 신규 API 미승인.
- F08/F12/R01/R03 ZIP/D01 및 합성 반출 FAIL 유지. 소진된 RECOVERY_ENABLED=True는 재실행 권한 아님; marker 삭제 금지. 이번 패치에서 제품/시험/스위치 수정 없음. 실제 운영 API, DB, 인증, CompanyData 접근 없음. 사용자 PC 반영 미확인.
