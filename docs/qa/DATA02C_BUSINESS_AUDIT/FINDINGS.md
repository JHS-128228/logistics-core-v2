# 결함 및 잔존 위험 등록부

대상: logistics_core_project (4).zip / e650fb84ddd755635f19d013509516c05cf787e68bbe801b14bdcd8af6d989f2.

## QA04-F13 — 원본 검증과 분석 index 스냅샷 불일치
- MEDIUM / OPEN / P2. 불변 입력 환경의 탐색적 로컬 분석은 비차단, 무조건적 PASS는 불가.
- scripts/data02_business_probe.py: verified_rows() 119–140, inspect() 144–145. 기존 load_collection() 853–940, data02_structure_probe.check_recovery() 59–68.
- Q10: 검증 반환 후 recovery index의 n_origin 이벤트 하나를 다른 동일 route 이벤트로 복제. 원본은 건드리지 않음. 51개 event 중 고유 파일 50, 누적 125이나 DATA02_BUSINESS_PROBE_OK/126 출력. 정적 재검증은 INVALID_INDEX. independent_suite.txt 및 index_interleave_diagnostic.txt.
- 기대: 실제 분석 대상이 journal 검증 대상과 동일하거나 안전 중단. 원인: 검증된 index/rows를 다시 읽은 index와 결합하지 않음, 파일 개수만 검증. Windows directory guard는 일반적으로 열려 있지 않은 자식 파일의 모든 내용 변경을 금지하는 전체 트랜잭션 잠금이 아님. 합성 장애 주입이며 실제 Windows 경합/운영 손상 관측 아님.
- 영향: 중복 처리/누락, 잘못된 타입/관계 집계. 실제 값 출력·원본 삭제 없음. 신뢰된 로컬 저장소에서 모든 쓰기 작업 중지하는 조건으로 탐색적 분석과 검토 후 공유 가능. 변경 중 데이터에 대한 최종 분석 신뢰 불가.
- 수정: 검증에 사용한 index 스냅샷 및 raw 데이터/eligible rows를 동일 분석에서 재사용; 불일치 진단 원본도 검증된 목록에 결합. 필요시 기존 검증기의 반환 계약을 제한 확장. 전체 잠금 프레임워크 불필요. Q10 및 정상/변조/유일성 회귀 시험으로 재검증.

## 기존 상태
| ID | 상태 | 처리 |
|---|---|---|
| F01~F07, F09~F11 | VERIFIED 유지 | 기존 감사 범위 |
| F08 | MEDIUM OPEN | 기존 파일 보고서 잠금 유지; 이번 stdout은 해당 경로 사용 안 함 |
| F12 | LOW 유보 | 쿠팡 반품철회번호; 이번 분석 비의존 |
| R03 | ZIP 발행 경합 잔존 | 반출 전 별도 검증 |
| R01 | 구조·수치·식별 관계 추론 위험 | 공유 내용 사용자 검토, 합성 반출 별도 |
| D01 | 미확정 | 실제 스키마/업무 의미 검증 |
| 기존 복구 스위치 True | 이전 승인 상태 그대로 | 소진 marker 보존, 추가 호출 미승인, 재잠금은 별도 패치 |

기타: 공식 후보 경로는 전수 스키마 아님. n_bundle 미확보, c_history/n_standard 진단은 기존 분류 그대로. 식별 관계 후보만으로 최종 업무 매핑 결정 금지. 출력의 고정 정보만으로도 사업정보 추론 가능; 실제 재식별 여부는 미검증.
