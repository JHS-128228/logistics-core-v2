# F13 제한 수정 결과 / 2026-12-02

대상 QA04-F13 MEDIUM, DATA02C_BUSINESS_AUDIT_PACKAGE.zip Q10. 독립감사 소스 해시 85개와 일치하는 Python 파일로 기준 재구성(전체 감사 ZIP 자체 미확보). 기준 F13은 검증된 index를 버리고 다시 읽은 index의 동일 route 중복 이벤트를 소비하던 결함. 개발 후보 수정 후 원본 Q10 포함 독립시험 10/10 재실행 PASS. 독립 재검증은 미실시.

## 변경
- prepare_data02.py: `load_collection`의 기존 3개 unpack 결과를 유지하는 tuple subclass VerifiedCollection에 검증 당시 파싱한 index와 index bytes SHA256 추가. 기존 검증/호출 정책 및 정상 rows의 계약 유지. 추가 속성은 로컬 전용, 변경 가능한 Python 객체이므로 외부 소비자에 전달하지 않음. 순수 tuple exact-type에 의존하는 외부 소비자 여부 미검증; 보유 코드의 unpack/index 사용 회귀 검증.
- data02_business_probe.py: 검증된 index에 승인된 Run/집계 조건을 결합, 정상·빈 응답은 같은 loader에서 검증한 eligible objects 재사용. 구조 불일치 원본은 검증된 파일명 및 동일 SHA256과 분류를 요구하여 재파싱. (channel, run, file) 유일성, 126개 및 3/5 불일치 강제. index bytes의 검증 전후 동일성 검사, 재조회 index를 분석 목록으로 사용하지 않음. 기존 p.inspect preliminary marker check는 보존, 실제 분석 목록의 승인 조건은 별도 확인. 출력 구조/643 후보/6 관계 비교 변경 없음.
- data02_structure_probe.py: 같은 진단 index 재조회 문제 방지, 검증된 index 사용 및 전후 digest 검사. 신규 prepare 해시 반영. business 내부의 structure 해시도 갱신.
- test_data02_business_r1.py: 신규 7개: legacy 반환 계약, 5 폴더 index 교체, 기존 구조 probe 경합, eligible 정상 원본 재조회 없음, 진단 원본 변조 차단, 소비 중 index 변경, 승인 집계 독립 검증. 기존 시험 및 독립시험 원본 변경 없음.

## 시험
Linux Python 3.13.5 비특권 실행. 잠금 정책 모의(프로세스 내 RECOVERY_ENABLED=False) 133/133. 실제 활성화 소스 상태 business 15/15, 전체 132/133(기존 test_cli_locks_and_explicit_approval 잠금 전제와 RECOVERY_ENABLED=True 충돌 1건). 독립 원본 10/10(Q10 포함). 실제 API·CompanyData·운영 DB·인증 접근 없음. CORE17/17 불변. 활성화 스위치/marker 변경 없음. 전체 CORE 541개 미재실행. 상세 LINUX.txt 참조.

## 경계 및 잔존 위험
전체 파일시스템 트랜잭션 스냅샷 아님. 분석 데이터는 각 loader가 검증한 index/rows와 동일 digest의 진단 원본. 분석 중 원본·index·journal·marker에 대한 모든 쓰기 중단 조건 유지. 신뢰되지 않은 관리자/악성 동시 조작, 전체 저장소 시점 일관성, marker 경합, 실제 Windows 검증 미실시. 기존 f.recovery_prior/load_pilot preliminary check는 별도 기존 경합 조건 유지; 분석 행 선택 근거로 사용하지 않음. F08/F12/R01/R03 ZIP/D01, 합성 반출 FAIL 유지. RECOVERY_ENABLED=True는 소진된 실행의 상태, 추가 호출 승인 아님. 기존 감사 해시 도구는 역사적 기준, 신규 후보에는 data02c_r1_hash_check.py 사용. 사용자 PC 반영/Git 미확인. 최종 상품 매핑 전 제한 독립 재검증.
