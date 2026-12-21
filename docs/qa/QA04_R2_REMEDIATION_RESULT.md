# QA-04-R2 수집 차단 결함 제한 수정 후보

2026-12-01, QA04_R1_REMEDIATION_20261201 + QA04_R1 감사 원본/검토 기준. 사용자 진행 동의에 따라 초기 실수집 후보 10회/채널(인증 포함)을 설정했다. 실제 호출 활성화 승인은 아님. 이전 감사 대상 전체 ZIP 및 사용자 PC Git/해시 미확인.

## 변경 범위
- `scripts/prepare_data02.py`: Collection.get/collect, load_collection: 명시적 preflight_rejected, 기존 route_request 계약 재실행으로 동일 거부 코드 확인, attempted=false/FAILED/원본·해시 없음, intent/result/counter 대조, bounded_limit_observed 및 PREFLIGHT_REJECTED coverage. 정상 전송 검증 유지. index v2에 call_limit 추가(기존 정상 v2 기본값 600). 기존에 발생한 구형 F07 거부 기록 자동 마이그레이션은 미지원; 원본 보존/로컬 부분 회수 유지.
- Client.__init__/_send, Collection.get/collect, run_live: 일반 모의 sweep 600회 상한 유지, 실제 CLI run_live의 Client 생성 시 PILOT_CALLS=10 강제. Naver 인증도 동일 카운터. 401/429 즉시 채널 중단 및 기존 오류 한도 유지. 10회는 각 실행 단위 상한이며 반복 실행의 누적 상한 아님. 기존 순차 순회 사용으로 최초 표본은 주문 목록 위주, 상품 및 26종 전체 검증 아님. 확대는 별도 승인.
- read_handle/read_safe: POSIX dirfd/O_NOFOLLOW 및 opened file identity/link 검증; Windows 부모 핸들 및 native CreateFileW(OPEN_REPARSE_POINT, 읽기 공유만), GetFileInformationByHandle(링크/속성) 검사 후 동일 핸들로 읽음. Windows 파일 identity에 POSIX fstat 필드를 가정하지 않음. 일반 경로 교체를 줄이지만 신뢰된 동일 계정/관리자, ACL 변경, 모든 적대적 경합을 방어한다고 주장하지 않음.
- verify_private_acl/verify_live_directory/verify_credential_file/preflight/run_live: 기존 CORE NTFS/소유자/쓰기 DACL 검사 재사용, 비신뢰 allow ACE(상속 포함)를 보수적으로 차단하는 private ACL 검사 추가. 인증 파일 내용 읽지 않는 `--preflight`, synthetic bcrypt probe 및 CORE import, 원본 폴더/인증 파일 메타 검사, JSON 결과만 출력. 파일/ACL 자동 생성·수정 없음(preflight). 실제 수집 진입 시 사용자 비공유·비동기화 확인 필요(`--confirm-private-storage`); 운영자가 확인하는 전제이지 자동 공유/동기화 검출이 아님. 실제 수집 시 부모 핸들을 잡고 폴더 생성 및 수집. 로컬 리뷰도 사적 경로 검사 강화. 잠금 둘 다 false 유지.
- `tests/unit/test_data02_qa04_r1.py`: 기존 ACL 실패 시험 호출에 명시 확인 인자만 추가, 실패 기대 유지. `test_data02_qa04_r2.py` 12개 추가. 기존 독립 원본 2개 변경 없음. CORE 제품 src 17/17 해시 일치. 26 조회 경로/메서드, 9 제외·보류, 상품 매핑/DB/제품 기능 무변경.

## 자체 시험
Linux Python 3.13.5 일반 사용자 nobody, -S, 합성 임시 폴더/모의 HTTP. 개발 기존 63+신규 12=75/75 종료 0; 최초 독립 원본 20/20 종료 0; R1 독립 원본 10회 중 9 ok/1 error 종료 1. F07 B03 ok. B07 기존 위험 진단은 교체된 외부 파일을 읽어야 ok인데, 이제 `UNSAFE_OR_UNREADABLE_FILE` 차단 오류. 오류를 그대로 기록. 신규 안전성 시험은 정규 파일 교체 차단/정상 읽기/하드링크 차단 통과. B08 ZIP 발행 경합/B09 소수값 동일 치환은 여전히 재현되는 진단 2개. 전체 시험 합계 105 실행, 104 unittest ok/1 error, 안전성 합격률로 해석 금지. 원본 로그 QA04_R2_LINUX_EVIDENCE.txt. 실제 API/실제 CompanyData/운영 DB/인증정보 접근 없음. CORE 541개 재실행 없음.

## Windows 확인 및 승인 경계
1. `python -X utf8 -m unittest discover -s tests\unit -p "test_data0*.py" -v` (75개 기대). Windows native read/write/교체 시험 실제 결과 확인, 실패/skip 시 원인 확인. 관리자 권한으로 우회 금지.
2. `python -X utf8 scripts\prepare_data02.py --plan` (두 잠금 false, initial_live_calls_per_channel=10).
3. `python -X utf8 scripts\prepare_data02.py --preflight` (실제 파일 내용 읽기/쓰기/API 없음, 메타데이터 및 의존성 검사만). PREFLIGHT_BLOCKED이면 사유 코드만 전달. 경로/ACL/공유 설정 자체 변경 금지, 인증 파일 내용 전송 금지. 성공하더라도 비공유·비동기화, 관리자/신뢰 계정 접근, 실제 ACL/경로 경합 안전성 전체 보장 아님. Windows native 미실행 및 실제 bcrypt/CORE 설치 미확인. 운영자 별도 확인 필요.
4. QA-04-R2 제한 독립 재검증 후 사용자 별도 수집 승인 및 활성화 패치. 원본 JSON/인증/로컬 구조 보고서 외부 반출 금지. R03 ZIP 발행, R01 재식별, D01 실제 전체 스키마와 최소 반출 규칙은 수집 이후 별도. EXPORT_ENABLED=False 유지. CORE-09 종결 유지.
