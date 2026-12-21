# DATA-02 최초 pilot 확인

사용자 제출: LOCAL_COLLECTION_STARTED, LOCAL_COLLECTION_ENDED_REVIEW_REQUIRED, export_created=false. 전체 수집 성공을 뜻하지 않는다.

실행: `python -B -X utf8 scripts\data02_pilot_check.py f16bfb45fd784a9a9cb1f57f31698c03`

기존 수집기 load_collection, read_safe, verify_live_directory, windows_parent_guard 재사용. 원본·요청 기록의 무결성을 로컬에서 검증하고 고정된 집계만 출력한다. 실패 채널은 CHANNEL_VERIFICATION_BLOCKED. API 호출/DB/인증 접근/보고서 파일 생성 없음. --local-review 및 --replay를 사용하지 않는다. 추가 호출 금지.

Linux 합성 검사 4/4 PASS: 빈 인덱스, 미승인 중단코드 마스킹, 상한 불일치, 예상외 파일. 실제 Windows 미검증. 기존 82개 미재실행. 신규 도구 독립감사 미실시. 기존 감사 판정 유지.
