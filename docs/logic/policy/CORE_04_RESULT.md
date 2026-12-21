# CORE-04 — 구현 및 자체 검증 결과
2026-11-30. 사용자 승인 후 구현. 기준: 실제 제공 logistics_core_project.zip(CORE-01) + CORE-02/03 구현 ZIP + CORE-03A gate/prepare/독립 범위/LIVE 연결 + CORE-04 명세 ZIP. PC의 이후 개별 변경 및 Git 커밋은 확인하지 못했다. 기존 소스·테스트 수정 없음.

## 변경 및 실행 계약
- `raw_store.py`: `save_response`는 명시적 PathLayout, 채널, 정규 ATTEMPT 코드, aware 수신 시각, bytes, ContentDisposition, Budget, 선택 Dependencies 및 필수 ResponsePurpose를 받는다. 주문 관련 응답으로 분류되고 ORIGINAL/REDACTED로 허용된 입력만 저장. 인증/미확인 purpose 및 FORBIDDEN/UNKNOWN 차단. 호출자 분류의 실제 정확성은 Adapter 검증 전 미확인; 토큰을 자동 탐지하는 기능은 아니다. API명·매체 유형 등 부가 메타데이터는 이번에 받지 않고 CORE-05 기록 계약에서 안전한 형태를 확정한다.
- 원문 bytes 유지, JSON 구문에 따른 .json/.bin 구분. 제거본은 명세의 짧은 파일명에 `.redacted` 표지를 추가해 파일 자체만 보아도 구분 가능하도록 보완. 다른 확장자 충돌 검사. 빈 bytes는 수신 응답, None은 거부. JSON 구문 확인은 업무 파싱 아님. 비 JSON 형식(향후 HTML/Excel 포함)의 바이트 보존 가능; 이번에는 수집·변환 기능 없음.
- 기존 `paths.py` 및 `identifiers.py` 이용; LIVE 연결과 승인된 leaf 검사, 상위 및 하위 링크/reparse 검사. 준비된 raw leaf 아래에만 하위 폴더 생성. Windows 호환 보수적 경로 길이 259 UTF-16 단위 및 구성 요소 255 검사. 실제 모든 길이 지원 보장 아님.
- 동일 디렉터리 exclusive 임시 파일 기록·flush·fsync·길이 및 SHA-256 재검증 → os.link로 비덮어쓰기 게시. 게시 오류의 경우 동일 파일임을 확인할 때만 성공, 불명확/미지원 차단. 기존 파일은 같은 바이트라도 덮어쓰기 금지. 소유 임시 파일만 정리. 게시 성공 후 정리 오류는 경고. 기록 콜백 실패로 전체 결과가 BLOCKED여도 이미 저장된 참조는 반환. 외부 작업 재실행 금지.
- CORE-01 FILE_RETRY, 최초 포함 최대 3회, 대기 1/2초, 일시적이고 게시 전 실패가 확인된 I/O만 재실행. 게시 불확실·영구 실패·충돌은 중단. 호출자는 API 실행과 저장을 별개 순차 작업으로 배치. 외부 API/DB 접근 자체 없음.
- `test_core_raw_store.py`: 39개 신규 테스트. `scripts/core04_check_raw_storage.py`: 실제 Windows의 신규 raw 2곳에 고유 합성 namespace를 생성, 실제 bytes/hash/비덮어쓰기 게시와 충돌 검증, fsync EBUSY 1회 주입 후 복구 검증, 본 실행의 반환 파일만 정리하고 빈 디렉터리만 삭제. 실패 시 BLOCKED 및 잔존 파일 보존. 기존 데이터 내용 미조회. 실제 시스템 잠금 오류가 아닌 모의 오류 주입.

## 실행 결과
- Linux Python 3.13.5. 사전 기존 회귀 121 PASS. `PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 160 PASS (기존 121 + 신규 39), 실패 0, skip 0. 원본 로그 CORE_04_TEST_RESULT.txt.
- Linux 임시 CompanyData 경로에 신규 14 leaf 구성 후 probe 함수 실행: naver/coupang 각각 저장, 충돌 차단, 오류 주입 후 재시도, 정리 True. 실제 Windows 명령이나 실제 운영 경로 검증으로 표현하지 않는다.

## 남은 한계 및 필수 게이트
- Windows 신규 160개 회귀 및 실제 raw 2곳 `RAW_STORAGE_VERIFIED` 필수. 둘 중 하나라도 실패 시 CORE-05 착수 보류. 링크 생성 권한 없는 Windows에서는 symlink 테스트 skip 가능(사유 확인).
- 디렉터리 검사와 I/O 사이 악의적 경합 방어, 서로 다른 확장자에 대한 동시 요청 유일성은 CORE-07/09에서 잠금/번호 할당과 함께 확인. 하드링크 게시의 Windows 지원은 이번 PC 검증 필수. 전원 차단 후 디렉터리 메타데이터 영속성, 파일·감사 기록의 원자적 결합 및 고아 파일 복구는 CORE-05/09 연계 검증. 보존 기간/ACL/삭제 정책 및 실제 API별 민감값 판정은 실제 주문 수집 전 검증 필수. 실제 고객 자료·API·DB·인증정보 사용 없음.
- 기존 프로그램/DB 이전·전환·통합 없음. 신규 엔진 내 통합·구분 출력 요구 유지. 독립검증 CORE-01~05 완료 후 실시. 사용자 PC 반영 미확인.
