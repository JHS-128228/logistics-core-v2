# QA-04-R1 결함 등록부

대상 ZIP SHA256: b4bfecbcd273c56036e6de09db7aef48e3521790494fbc99f2ce005256fe49d9

| ID | 심각도 | 상태 | 차단 범위 |
|---|---|---|---|
| QA04-F01 | HIGH | VERIFIED | 좁은 반출 후보 검증만; D01/R03 별도 |
| QA04-F02 | MEDIUM | VERIFIED | 최소 응답 봉투; 실제 스키마 별도 |
| QA04-F03 | MEDIUM | VERIFIED | 원래 provenance·counter 결함 해결, F07 별도 |
| QA04-F04 | MEDIUM | VERIFIED | 실제 공유 한도 별도 |
| QA04-F05 | MEDIUM | VERIFIED | 명시된 부분 복구 한계 유지 |
| QA04-F06 | MEDIUM | VERIFIED | lastChangedType 공개 코드 범위 |
| QA04-F07 | MEDIUM | OPEN | 소량 실수집 전 제한 수정 권고; 정상 반출 차단 |

## QA04-F07
- 파일: scripts/prepare_data02.py. validate_read_params 239~255, Collection.get 443~483, cursor_pages 502~512, load_collection 800~808, local_structure_review 915~942.
- 조건: 모의 서버가 정상 봉투에 유효하지 않은 nextToken(제어문자)을 포함. 잘못된 다음 요청은 실제 전송 전 거부.
- 재현: 신규 B03, cursor_diagnostic.txt. 총 20번 전송, 20개 raw 유지; 두번째 event FAILED, attempted=False, error INVALID_READ_QUERY, 파일 없음. index SWEEP_FINISHED. 이후 load_collection이 INVALID_READ_QUERY를 다시 발생시킴. 로컬 검토는 UNVERIFIED_PARTIAL_LOCAL_ONLY, 원본 20개 회수 및 live_calls=0.
- 기대: 자체적으로 남긴 미호출 실패 기록을 정상 전송과 구별하여 검증하고, 완료된 원본의 검증 상태 유지. 미수집 페이지는 별도 표시. 실제: 전송하지 않은 잘못된 파라미터에도 동일 정상 전송 계약을 적용하여 전체 재검증 실패.
- 영향: 이미 수집한 자료를 정상 근거로 활용하기 어려워짐. 불필요한 재수집 유인. 자동 재호출·원본 삭제·외부 상태 변경 관측 없음.
- 수정: PRECHECK_REJECTED 또는 동등 계약(전송 없음, 실패코드, 원본 없음, intent/result 일치, counter 일치)으로 제한적으로 구분. 유효 요청의 검사 완화 금지. 커서 이상/페이지 미완료 기록. B03, 유효 커서, journal·counter 변조, 429 이후 보존, local review/replay 회귀 재검증. 과도한 복구 프레임워크 불필요.

## 잔존 위험 및 의존성
- 기존 R03 HIGH: 쓰기 A17 개선; 읽기 B07 및 ZIP 발행 B08 경합 재현. 최초와 동일 경계, 신규 결함으로 중복하지 않음. 실수집 전 Windows 실제 신뢰경계/기밀성/비동기화 확인 및 읽기 안전성; 반출 전 ZIP publication 경계 검증. 제품이 보안 경계 자체를 완전히 제공한다고 간주하지 않음.
- QA04-R01 MEDIUM: B09 소수 수치 동일 치환; 구조/빈도/날짜 간격/집계의 잔존 위험. 실제 자료 반출 전 데이터 최소화/검토. 진단 성공은 안전성 통과가 아님.
- QA04-D01: 승인된 소규모 schema만 검증. 전체 공식·실제 응답 미확정. 실제 구조 확인 전 반출 잠금 유지.
- 실서버 호출 제한, 권한, Windows native 및 설치 환경, 실제 업무 의미·상품 조인 미검증.
