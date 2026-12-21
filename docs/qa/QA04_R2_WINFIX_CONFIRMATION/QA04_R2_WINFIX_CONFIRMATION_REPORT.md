# QA-04-R2 WINFIX 제한 독립 이행 확인

## 판정
- WINFIX 수정 및 R2의 Windows native 경계 이행 조건: PASS (Windows는 사용자 제출 요약 증거 평가, 직접 실행 아님).
- QA-04 전체 및 로컬 수집: CONDITIONAL_PASS 유지. 현재 잠금 해제/실제 API 수집 승인 아님.
- 외부 반출: FAIL 유지. F08 MEDIUM OPEN, 보고서 생성 전 처리. F01~F07 VERIFIED 유지. 신규 확인 결함 없음(제한 검증 범위). QA01~03/CORE-09 기존 종결 유지.

## 대상과 범위
- ZIP logistics_core_project_QA4_R3.zip SHA256 a2af0410c1ce90874a9fa1c9f6e11faa99e3e5c3a2caa128929acd61ffe0460b. R2 ZIP 044a72b82e7a51117a5b11276bcb48a462c5ff6c54146510f48a45290356446e 일치. ZIP CRC 정상. 가상환경/캐시/egg-info 제외 395개, R2 368개; 변경 3개(스크립트 1, 문서/manifest 2), 추가 27개, 삭제 없음. CORE 17/17 동일. 실제 diff와 제출 diff 완전 일치. 소스 후보 c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d. 현 manifest 9/9, probe 8/8(기존 7+후보), CORE 3/3 일치, 원본 독립 probe/R2 독립 시험 바이트 일치. 검사 후 395/395 해시 일치. Git/현지 전체 트리 미확인.
- 기준: 기존 R2 감사 verdict, 제출 요청/summary/diff/실제 source 및 probe/테스트, Microsoft CreateFileW와 File Access Rights Constants. 전체 CORE/DATA-02 재감사 제외.

## 기술 판단
prepare_data02.py windows_parent_guard: CreateFileW desired access 0x80 -> 0x81(FILE_READ_ATTRIBUTES|FILE_LIST_DIRECTORY). share=3(READ|WRITE, DELETE 제외), OPEN_EXISTING, BACKUP_SEMANTICS|OPEN_REPARSE_POINT 불변. 목록 읽기 접근이 일반 공유 검사의 대상이 되므로 metadata-only handle의 rename 차단 실패에 직접 대응. 모든 상위 경로에 적용, 실패 시 업무 진입 금지, 핸들 역순 해제. ACL 수정/쓰기 권한 확대 없음. 목록 읽기 접근이 없는 상위 경로에서는 fail closed. 신뢰 경계 전제이며 모든 NTFS 경쟁이나 관리자 접근 방어 보증 아님.
공식 근거: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew ; https://learn.microsoft.com/en-us/windows/win32/fileio/file-access-rights-constants

## 직접 실행 증거
Linux Python 3.13.5, nobody, -S, PYTHONDONTWRITEBYTECODE=1, 임시 합성 경로, 모의 전송만.
- python -S -m unittest discover -s tests/unit -p 'test_data0*.py' -v : 78/78.
- QA04_PROJECT=<WINFIX> python -S test_winfix_independent.py : W01~W04 4/4. 모든 상위 경로의 data access+no delete share, 본문 예외 후 해제, leaf 속성 검사 실패 후 해제, 최종 경로 재검사 실패 후 해제. Win32 모의 계약이지 Windows kernel 실험 아님.
- 동일 W01 R2에서 0/1 실패(구 desired access), 수정본 1/1. R2 비교 시험은 88개 WINFIX 집계 제외.
- 기존 R2 독립 시험 C01/C05/C06/C07/C08/C10 6/6: 호출 제한+거부, 실제 진입점/인증 모의, 마지막 429, POSIX 심볼릭 링크 및 부모 교체, 사전 점검 실패 시 인증 접근 차단. F08 시험은 이전 확인 상태 유지(재시험 안 함).
- 합계 88/88 직접 시험. --plan 실행: 26 route, pilot 10/채널, LIVE_ENABLED=False, EXPORT_ENABLED=False, live_calls=0. 수정 probe Linux 실행 WINDOWS_REQUIRED(종료 2, Windows 검증 아님).

## Windows 제출 증거
QA04_R2_WINFIX_WINDOWS_SUMMARY.txt: Python 3.12.10, 78 tests OK(25.573s), WINDOWS_WINFIX_PROBE_OK, candidate hash 일치, 기준 8/기존 7/CORE3, synthetic_read_write/parent_rename_blocked/file_replacement_blocked/file_write_blocked=true, live_calls=0, export_created=false. 실제 probe 코드는 guard 전 및 해제 후 rename 성공 대조를 수행한 후 최종 JSON을 출력. 보호 중 rename 차단, 읽기 핸들 중 파일 교체 및 쓰기 차단, 최종 원본 바이트 확인 및 임시 파일 정리. OSError 종류별로 판별하지 않고, 파일 교체/쓰기 각각의 비보호 대조는 없으나 이전 요구의 제한적 경계 확인에 충분하다고 판단. 전체 실행 원문/최상위 종료코드 미제출, 실제 PC Git/운영 ACL 및 비공유/비동기화 미확인, 감사자의 Windows 직접 실행 없음. 요약을 독립 실행으로 표현하지 않음. 기존 감사 probe는 R2 hash에 묶여 있으므로 원본 수정 또는 반복 실행 요구 안 함. 새 후보 probe의 제출 결과를 동등한 제한 증거로 인정.

## 실제 수집 전 남은 조건
1. 운영자가 실제 저장소/인증파일/상위 경로의 신뢰 경계, 비공유/비동기화 확인. 현지 환경 및 버전 변경 시 해당 preflight/해시 확인만 재실행. 매번 run_live의 preflight 통과 필요. 권한 강제 확대/관리자 실행 금지.
2. 사용자 별도 승인(최초 단일 pilot; 동시/자동 반복 금지).
3. 개발팀이 수집 전용 활성화 diff/hash 제시. LIVE_ENABLED만 수집 허용으로 조정하고, 이 스위치와 공유되는 --local-review는 F08 해결/별도 출력 검증 전 명시 차단. EXPORT_ENABLED=False 및 --replay 금지, 26 route 및 PILOT_CALLS=10 유지. 활성화 버전이 미제출이므로 현재는 실행 불허. 전체 재감사 대신 diff/hash/잠금 확인.
4. 승인 후 1회, 쿠팡 최대 10회, 네이버 인증 포함 최대 10회, 합계 20회. 오류 시 현행 중단 규칙, 원본/부분 기록 보존, 자동 재실행 금지. 실제 API 권한/응답/계정 전체 부하 미검증. 반복 실행/확대 별도 판단. 첫 10회로 26종 전체 검증 아님.

## 잔존 위험과 한계
F08, R03 ZIP 발행 경합, R01 수치/구조 재식별, D01 실제 응답 스키마, 실제 Windows 운영 경계 및 API 권한/응답, 기존 운영 프로그램과 합산 호출량 유지. 외부 반출 FAIL. DATA-02C 공개/독립 합성 분석 가능, 승인된 로컬 분석은 별도 조건, 구조 보고서 생성은 F08 처리 전 금지. 원본/인증/요청/journal/구조 보고서 외부 전달 금지. 실제 운영 DB 및 CompanyData 접근, 실제 인증정보 이용, API 호출, 제품 수정 없음. 기존 F01~07을 모두 다시 실행하지 않고 변경 영향 중심의 6개 독립 회귀를 선택함. 신규 결함 미발견은 제한 범위 기준. 최종 수집 승인 사용자 결정.
