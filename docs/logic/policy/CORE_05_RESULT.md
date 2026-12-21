# CORE-05 결과 — 2026-11-30

사용자 승인: 업무 실행 기록/기술 로그/감사 기록 분리. Work Log는 한국어 표시, Technical Log는 동일 사건의 JSONL 저장, Audit Trail은 후속 DB 구현.

## 기준 및 변경
- 사용자 제공 logistics_core_project.zip의 src/tests/docs와 후속 제공 CORE-02~04, 03A, 보고 범위/독립 범위/검증 게이트, CORE-05 명세를 재구성. 실제 최신 PC Git 및 별도 변경 미확인. DEVELOPMENT_ENVIRONMENT 및 DEVELOPMENT_INSTRUCTIONS 적용.
- 신규 event_log.py, test_core_event_log.py, core05_check_logging.py. 기존 소스/테스트 수정 없음. 원본 저장 경로 헬퍼 재사용(현재 private 계약; QA에서 검토). 단일 writer, 배타 생성, fsync, 불확실 append 차단. 독립 로그 기록은 명시 budget에서 open 전 실패만 최대 3회; callback은 단일 시도. 원본 내용 재조회 없음.
- 한국어 기본 요약은 순수 함수로 제공. 원인/다음 조치는 근거가 있는 경우만 표시. 실제 DB 감사 기록은 미구현; AUDIT_NOTICE의 durable_audit=false. 기술 사건이 성공해도 업무 성공으로 간주하지 않음.

## 실제 실행
Linux Python 3.13.5, PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v. 사전 160 PASS, 최종 198 PASS (38 신규), 0 fail, 0 skip. CORE_05_TEST_RESULT.txt. 임시 CompanyData 준비된 14 leaf에서 probe 함수 실행: work_view, raw_reference, collision_blocked, retry_verified, sequence_verified, uncertain_append_blocked, cleanup 모두 true. 대표 경로 92 UTF-16 단위(임시 Linux 경로). 실제 Windows 진단은 실행하지 않음. 실제 운영 데이터/DB/인증정보/API 접근 없음.

## 게이트 및 제한
- CORE-05 종료 전 Windows 198 회귀 및 실제 신규 logs 경로 합성 probe LOG_STORAGE_VERIFIED. 경로 경합/링크의 검사-열기 경쟁, 파일의 고아/불완전 tail, 영속 번호 및 실행 복구는 CORE-07/09 검증. 단일 writer 전제. 로그 파일 신규 생성 오류는 즉시 전달하며 자동 재시도하지 않음.
- 감사 DB 기반 CORE-06, 실제 변경과 동일 트랜잭션 CORE-09/업무 구현. 기술 로그는 증명이나 durable intent 대체 불가. 실제 채널별 필드·식별자·요청 역할·안전한 API 코드와 관측 의미 검증 전 Adapter 구현 금지. GUI 파일 조회/업무 요약의 전체 구성은 GUI 단계. 실제 운영 전 ACL/보존 기간/용량 검증. 개인정보 자동 판별/마스킹 제외.
- QA-01: Windows 검증 후 최신 사용자 PC 안전 ZIP 요청, CORE-01~05+03A 통합 독립검증 및 중요 결함 해소 전 CORE-06 금지.
