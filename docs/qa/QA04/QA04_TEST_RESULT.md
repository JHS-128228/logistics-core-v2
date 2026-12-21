# QA-04 독립 시험 결과
환경: Linux x86-64, Python 3.13.5, UID 1000. 실제 API 미호출. 모의 전송과 tempfile 사용. 원본 소스 수정 없음. 추출한 .py 70개 동일.
실행: `python -S -m unittest discover -s tests/unit -p test_data02_prepare.py -v` (39/39) 및 같은 명령 `test_data01_synthetic_db.py` (10/10), PYTHONPATH=추출 프로젝트/src, PYTHONDONTWRITEBYTECODE=1.
신규: `QA04_PROJECT=<extracted project> python -S test_qa04_independent.py` — 20개, 7 통과, 12 assertion failure, 1 error (예상한 정상 구조의 export가 Stop으로 차단).
원본 실행 로그를 참조. 처음 Python startup 환경의 스프레드시트 warmup 경고가 섞여 있었으므로 표준 라이브러리만 사용하는 -S로 동일 테스트를 재실행하고 최종 로그 보존. 제품/테스트 원본 수정 없음. 신규 시험 20개만 별도 작성.

| ID | 독립 기대 | 실제 | 상태/연결 |
|---|---|---|---|
| A01 | CLI 잠금 상태에서 credential/collect/replay 미진입 | 정상 | PASS |
| A02 | 상태 변경 경로 및 임의 대상/POST body 차단 | 정상 | PASS |
| A03 | 원본 bytes 불변, replay 네트워크 0, ZIP 생성물만 포함 | 정상 | PASS |
| A04 | 인증 필드 차단 | 정상 | PASS |
| A05 | 알려진 이름을 사용하는 동적 키/잘못된 타입 차단 | ZIP 생성 | FAIL F01 |
| A06 | 공개 스키마 currentClaim 조각을 안전하게 표현 | UNCLASSIFIED로 차단 | ERROR D01 |
| A07 | n_order_ids 비정상 data 객체 차단 | RECEIVED | FAIL F02 |
| A08 | replay 시 비정상 봉투 재검증 | ZIP 생성 | FAIL F02 |
| A09 | 요청 params를 로컬 증거로 확인 | 없음 | FAIL F03 |
| A10 | 429 후 채널 중지/유예 | 20회 호출 | FAIL F04 |
| A11 | 민감 수치 원문 일치 방지(감사 제안 기준) | 결정론적 난수 주입 7 그대로 | FAIL R01 |
| A12 | 유효 JSON 비정상 봉투의 로컬 진단 원본 보존 | 없음 | FAIL F05 |
| A13 | 공식 상품주문 식별 관계의 제한적 변환 | 정상 | PASS |
| A14 | 정적 symlink 차단 | 정상 | PASS |
| A15 | 업무 오류 및 HTTP 권한 오류 분리 | 정상 | PASS |
| A16 | 비주문 문맥에서 alias 적용 차단 | ZIP 생성 | FAIL F01 |
| A17 | 검사 이후 경로 교체 시 외부 쓰기 차단 | 외부 임시 폴더 파일 생성 | FAIL 기존 R03 |
| A18 | index calls=0과 응답 1건 모순 차단 | ZIP 생성 | FAIL F03 |
| A19 | 공식 lastChangedType 이벤트 유지 | TEST_... 치환 | FAIL F06 |
| A20 | 쿠팡 완료 후 네이버 인증 실패의 checkpoint 보존 | 네이버 index 없음 | FAIL F05 |

A06은 공개 스키마 조각이며 전체 공식 예시나 실제 응답이 아니다. A10, A11, A12, A20은 안전성/보존/반출을 위한 독립 기대이며 기존 설계에 적시되지 않은 요구 또는 명시적 설계 제한을 포함한다. 결과를 모두 동일한 신규 구현 결함으로 보지 않는다.
기존 CORE 제품 17개는 QA03-R2 기준과 동일; 541개 CORE 테스트 전체 재실행 없음. Windows 49개 요약은 제출 증거로 확인; 직접 실행/PC 해시/verbose/실제 ACL은 미검증.
