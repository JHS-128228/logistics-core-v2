# CORE-06 테스트 계획 (구현 전 기대 결과)

상태: 기존 44개 계획 유지 / CORE-06A 일부 시험 실행(상세 결과 별도). 실제 파일 기반 SQLite(폐기용 DB) 필수. 모의 객체는 commit 응답 유실 및 close 등 오류 주입에 한정하고, 실제 연결/실제 테이블 상태로 결과를 대조한다. Windows Python 3.12.10에서 실제 파일 삭제/rename 및 임시 디렉터리 정리; Linux에서도 실행. 기존 260개 회귀 보존, QA-01 독립 테스트 결과와 위험 4건은 구분 기록. 동시성 테스트는 고정 barrier/event 및 bounded timeout을 사용하고 우연한 sleep으로 통과 판단하지 않는다.

| ID | 입력·실행 | 사전 정의 기대 결과 |
|---|---|---|
| DB01 | 정상 변경+audit+증거 | 세 기록 모두 commit, 결과 APPLIED |
| DB02 | 변경 직후 예외 | 세 기록 미반영, rollback 확인 |
| DB03 | Audit insert 제약 실패 | 업무 변경 및 APPLIED 증거 미반영 |
| DB04 | 반영 증거 저장 실패 | 업무와 감사 rollback |
| DB05 | 변경 없는 정상 결과 | APPLIED 증거, 허위 변경 감사 없음 |
| DB06 | FK 위반 | rollback, 오류 보존 |
| DB07 | 정상 종료 후 기존 연결 접근 | 닫힌 연결, 파일 삭제 가능 |
| DB08 | 예외 후 기존 연결 접근 | 닫힌 연결, 파일 삭제 가능 |
| DB09 | 중간 return | 연결 종료, 정책에 맞는 상태 |
| DB10 | 설정/BEGIN 실패 | 획득 연결 종료, 변경 없음 |
| DB11 | commit 실패/rollback 정상 | 실제 증거에 맞는 미반영/확인 필요 |
| DB12 | rollback 자체 실패 | 최초 및 rollback 오류 보존, close 시도, 미반영 추정 금지 |
| DB13 | cursor.close 실패 | connection.close 시도, 원래 오류 보존 |
| DB14 | connection.close 실패 주입 | cleanup 오류 표시, 재실행/삭제 차단, 확인된 commit 보존 |
| DB15 | KeyboardInterrupt 주입 | 정상 Python unwind에서 close 시도, 성공으로 변환 금지 |
| DB16 | 실제 연결/종료 1000회 | 각 연결 종료 확인, GC 강제 실행 없이 파일 rename/delete 및 임시 루트 정리 |
| DB17 | 신규 연결로 기존 DB rw 열기(파일 없음) | 자동 생성 금지 |
| DB18 | 읽기 전용 연결에 쓰기 요청 | 실패, 변경 없음 |
| DB19 | 등록 후 동일 stable key 재요청 | 동일 ID, 중복 등록 없음 |
| DB20 | 동일 ID+같은 내용 반복 | 기존 결과, 업무/감사 중복 없음 |
| DB21 | 동일 ID/step key 다른 내용 | 충돌, 변경 없음 |
| DB22 | 실행 재시도 E 변경/다음날 복구 | D 번호 유지 |
| DB23 | 두 연결 동일 작업 동시 수행 | 실제 반영 1회; 다른 연결은 기존 결과/제한된 대기 |
| DB24 | stale snapshot 및 버전 충돌 | 최신 확인 후 차단; 임의 덮어쓰기 금지 |
| DB25 | DB 잠금 해소 | 미반영 근거와 예산 내 재시도, 최대 3회 |
| DB26 | DB 잠금 지속/예산 소진 | 추가 시도 금지, 종료 원인 기록 |
| DB27 | DB_RETRY 비확실 예외 | COMMIT_CHECK_REQUIRED, 자동 재실행 없음 |
| DB28 | 실제 commit 직후 응답 유실 주입 | 새 연결에서 APPLIED 확인, 중복 변경 없음 |
| DB29 | commit 전 오류 및 확실 rollback | 같은 등록의 미반영 대사 후 허용된 재실행 |
| DB30 | 원래 writer 생존/잠금 | 미반영 판단 금지, 제한 대기 후 UNKNOWN |
| DB31 | 대사 연결 오류/잘못된 DB identity | UNKNOWN 유지, 변경 없음 |
| DB32 | APPLIED 증거 불일치/등록 누락 | 손상/충돌 차단 |
| DB33 | 등록 commit 직후 응답 유실 | stable_step_key 대사로 기존 ID 반환 또는 차단 |
| DB34 | commit 성공 후 기술 로그 실패 | DB APPLIED 유지, 재실행 금지 |
| DB35 | 실패 시 오류 로그 자체 실패 | 최초 오류/반영 상태 보존 |
| DB36 | 임의 TEST 경로/운영 이름 합성 미끼 | DB open 전 거부, 미끼 해시 변화 없음 |
| DB37 | 경로 이탈/심볼릭 링크/junction/하드링크 | 접근 전 차단 또는 지원되지 않음을 명시하고 운영 차단 |
| DB38 | 경로 검증 뒤 교체(통제된 오류 주입) | 안전 경계 위반 차단/미검증 한계 명시, 외부 파일 변화 없음 |
| DB39 | 예상 외 sidecar 경로/파일 | 거부, 외부 파일 삭제 금지 |
| DB40 | 초기화 도중 오류 | 기존 파일 삭제 금지, 소유 파일 정리 가능 또는 안전한 보류 |
| DB41 | 실제 Windows 임시 루트 종료 | WinError 32 없이 DB 및 sidecar 정리(연결 누수 은폐용 GC/sleep 반복 금지) |
| DB42 | transaction callback의 금지된 COMMIT/ATTACH/외부 I/O 계약 위반 | 허용 경계 내에서 차단; 일반 Python 콜백이 sandbox가 아니라는 한계 명시 |
| DB43 | 동일 raw 요청, 다른 확장자 | 하나의 논리 요청 키 계약 확인; 실제 파일 경쟁은 CORE-07/09 시험 |
| DB44 | 기존 260개 자체 회귀 | 전부 통과 기대, 실제 결과 기록 |

실제 테스트 코드 작성 및 실행은 승인 후. 실제 Windows 설치/ACL/경합/강제 종료 검증과 환경 미지원 skip은 각각 보고하며 검증이 안 된 필수 게이트는 통과 처리하지 않는다. 모든 시험에서 실제 CompanyData 및 운영 DB/API 미접근. 백업 원본/사본 종료 및 삭제는 CORE-08 필수 시험. 독립 검토자는 테스트 수나 기대값에 구속되지 않고 설계 자체와 추가 시나리오를 검토한다.

## M01~M04 추가 필수 기대 결과 (DB01~DB44 유지)
| ID | 기존 시험 연계 | 추가 입력·기대 결과 |
|---|---|---|
| M01-T1 | DB36~39 | 신뢰할 수 없는 부모, 권한 검사 불가, 소유권 불일치, 부모/루트 교체: SQLite open 전 차단, 외부 파일 불변. 실제 Windows ACL/junction 검증 미지원은 PASS로 처리 금지. |
| M02-T1 | DB25~31,33 | 적용 시도 1·2·3 사이 대사/새 연결/재진입: 같은 예산·deadline·누적 순번, 4차 적용 금지. 등록/대사 상한 및 공유 예산 소진에도 재개 금지. 재시작으로 예산 미확인 시 자동 쓰기 금지. |
| M03-T1 | DB11~16,30~31,40~41 | close 실패 또는 UNKNOWN 주입 후 context/exception 종료에도 루트·DB·sidecar 보존, 자동 삭제/rename/교체/재실행 없음. 정상 종료/상태 확정 사례의 실제 파일 삭제는 기존 시험대로 유지. |
| M04-T1 | CORE-08 별도 시험 | 격리 승인만으로 실제 백업 경로 I/O 진입 요청: 접근 전 차단. 별도 승인 후 합성 DB 경로 검증, 기존 파일 불변. 실제 경로 시험 전까지 완료 게이트 미충족. |
위 추가 기대값은 구현 전 계획이며 실행하지 않았다.

## CORE-06A 부분 검증
기존 DB01~44 및 M01~M04 기대값은 삭제·완화하지 않는다. CORE-06A 신규 시험은 연결/종료 및 경계 관련 일부 검증이다. 상세 매핑과 남은 검증은 CORE_06A_RESULT.md 참조. DB01~06 원자적 업무+audit+증거, DB19~35 영속 등록/동시성/대사/재시도, DB42~43, Windows 실제 환경 및 이후 단계는 완료 처리하지 않는다.

## CORE-06B1 부분 검증
기존 DB01~44 및 M01~04 계획 유지. `CORE_06B1_EXPECTATIONS.md`의 사전 기대 결과 및 `CORE_06B1_RESULT.md`의 시험 매핑/잔여 조건 참조. Linux 318개 통과, Windows 대기. 공유 예산·대사·로그 연계 및 동시 실행 전체 검증 미완료.

## CORE-06B2A 부분 검증
기존 DB01~44 및 M01~04 유지. 신규 25개는 commit 대사, 단일 관측 예산, writer/observation close 및 실제 SQLite 잠금/읽기 전용 가드 일부 검증. Linux 343/343 PASS, Windows 대기. DB_RETRY/로그/전체 CORE-06 완료 조건은 B2B 이후 확인. CORE_06B2A_RESULT.md 참조.


## CORE-06B2B 검증
B2A Windows 사용자 보고 343/343 PASS. B2B 기존 343개 + 신규 24개 Linux 367/367 PASS, 신규 24개 일반 사용자 Linux PASS. DB25~29·33~35/M02/M03에 대한 실제 SQLite 잠금, 제한 재시도, 등록·적용 commit 응답 유실, 대사 전후 같은 예산, 제어 중단, close/rollback 실패 및 JSONL 오류 분리를 검증했다. 기존 DB01~44 삭제·완화 없음. DB22 영속 재시작/업무 실행자, DB23 독립 실행자의 동일 업무 경쟁은 CORE-07/09에서 추가 검증; R01 파일 경쟁/영속 식별 계약 및 R/D/V 게이트 유지. 실제 Windows B2B 및 CORE-06 최종 검증은 대기. CORE_06B2B_RESULT.md 참조.

## CORE-06B2B Windows 결과
사용자 보고 367/367 PASS, 33.843초, Python 3.12.10, 29개 기준 해시 일치, 실제 연결 종료 1000회와 통합 확인 성공. DB01~44 전체 검증 완료로 해석하지 않는다. DB22/23, DB43 및 R/D/V, M04는 기존 계획의 지정 시점 검증 유지. QA-02 독립감사 미실시.

## CORE-07 보완 실행
DB23 내부 실제 두 연결 동일 적용 경쟁: Linux PASS(신규 DatabaseCompetitionTests). 공개 store 다중 소유자 attach·영속 복구(DB22/23)는 CORE-09 이후. G01~06 및 R01/R03/R04 시험은 CORE_07_CONTRACT.md/RESULT.md 참조. R03 원 시험 FAIL 유지, QA-02에서 독립 판단 및 운영 연결 전 해결 근거 필요. 기존 DB01~44 기대값 변경 없음. Windows 대기.
