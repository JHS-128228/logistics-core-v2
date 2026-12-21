# QA-04-R2 독립 재검증 개발 측 검토

- 대상: QA04_R2_REMEDIATION_20261201. 독립 감사 대상 전체 ZIP SHA-256 044a72b82e7a51117a5b11276bcb48a462c5ff6c54146510f48a45290356446e는 감사 보고서 기재값이며 개발 측 전체 ZIP 미보유.
- 판정: CONDITIONAL_PASS, F01~F07 VERIFIED. F08 MEDIUM OPEN. 실제 raw 로컬 수집은 조건부 합격, 외부 반출 FAIL, DATA-02C 조건부. QA01~03 및 CORE-09 종결 유지.
- 개발 측 직접 확인: 보유 기준 ZIP 및 패치를 재구성하여 감사 R2 SHA-256과 DATA 도구·시험 8/8, CORE 제품 모듈 17/17 일치. 신규 독립 시험 원본 10개 Linux 재실행 9 OK/1 FAIL(C09), 감사 결과와 일치. F08 재현. 기존 개발 75, 최초 감사 20, R1 10은 이번 재실행하지 않음. Windows probe 원본 Linux 실행은 WINDOWS_REQUIRED/종료 2; 실제 native 동작 미검증. 실제 API/운영 DB/인증정보/실제 CompanyData 접근 없음.

## 결함 및 위험 판단
- F07 독립 VERIFIED 수용. 전송 전 거부의 별도 검증, 실제 호출 횟수 제한, 정상 원본 재검증 유지.
- F08 수용, OPEN: prepare_data02.py local_structure_review 1026~1027행, export_run 953~954행에서 기존 data02_private_review child의 private ACL 검사가 빠짐. main 1155~1164행에서 부모와 raw만 검사. 동적 키에는 민감정보가 포함될 수 있음. C09는 ACL 판단 모의이며 실제 Windows 유출 관측 아님. raw 수집 경로 자체는 별도 private gate 및 handle 보호가 있어 감사의 비차단 판단 수용. 보고서 생성 전 공통 저장 함수 등 제한 수정 및 검증. 그때까지 --local-review, --replay 실행 금지. 이번 문서 패치에서는 F08 수정하지 않음.
- R03 raw 경계: native Windows probe 및 운영자 신뢰 경계 확인 필요. ZIP 발행 경합, R01 재식별, D01 실제 스키마는 반출 전 별도 검증. 실제 인증/권한/계정 합산 호출량/PC Git 미확인.

## 다음 수집 활성화 절차
1. 아래 독립 감사 원본 probe를 양쪽 잠금 false 상태에서 프로젝트 루트 및 기존 venv로 실행. `python -X utf8 docs\qa\QA04_R2\windows_boundary_probe.py`. 8개 기준 해시, 실제 import CORE 경계 3개 해시, 폐기용 synthetic read/write 및 rename/replace/write 차단 확인. 실패 시 차단 원인 확인; 권한 변경/관리자 우회 금지. 실제 인증 내용이나 운영 경로를 probe에서 읽지 않음.
2. 운영자가 실제 저장소 비공유·비동기화 및 신뢰된 접근 경계 확인. 다른 수집 작업 동시 실행 금지. `--preflight` 사용자 제출 성공 기록 유지.
3. 사용자 별도 승인 후 수집 전용 활성화 패치 검토: LIVE_ENABLED만 true, EXPORT_ENABLED false 유지, --local-review는 명시적 차단 유지(F08 해결 전), --replay 금지. 활성화 diff/hash/제한 확인. 이번에는 코드 변경·활성화 없음.
4. 최초 단일 pilot(쿠팡 10, 네이버 인증 포함 10)만 허용. 자동 재시도/반복/상한 확대 금지. 오류 및 부분 자료 보존. 26종 전체 실증 아님. 원본/인증/요청 기록/로컬 구조 상세 외부 전달 금지.
5. F08 및 반출 관련 위험은 필요 시 제한 수정·검증. 실제 스키마에 기반한 최소 자료 처리, 전체 익명화 엔진 개발 금지. 최종 상품 매핑/DB 설계 확정 유보.

감사 원본 17개는 docs/qa/QA04_R2/에 그대로 보존. 사용자 PC 반영 및 native probe 실행 미확인. 이 패치는 감사 기록과 도구 전달이며 수집기, 제품, 기존 시험, manifest 무변경.
