# DATA03-IMP03-QA-01 R3 개발 측 검토 및 종결 기록

- 기준일: 2026-12-03. 대상: IMP-03 R3, schema 3 신규 OwnedRoot/동일 owner 격리 범위.
- 원본 독립 결과: `DATA03_IMP03_QA01_R3_INDEPENDENT_RESULT.zip` (AUDIT_REPORT.md, FINDINGS.md, TEST_RESULT.md, VERDICT.md 및 시험/성능 원문).
- 감사 대상 ZIP: `DATA03_IMP03_QA01_R3_REVERIFY_PACKAGE.zip`, SHA256 `da5cb0fa81667c21f6d2dac10d8454eca9c9cc61805dba0fd7af62b198521b14`.
- 실제 R3 `product_master.py` SHA256 `c2e980bae65334a93d836ea72f225c0e0774332e27df3c69ccc83ad4fa5eda9d`.

## 1. 판정 수용 및 근거
PASS를 승인된 격리 기능 범위에 한해 수용. F07 VERIFIED, F06/F01/F03/F05 VERIFIED 유지, 신규 확인 기능 결함 0. IMP-03 격리 감사 종결 기록. R1/R2 FAIL 이력 보존. 실제 소스 1142~1192 `_validate_revision_rows`에서 원문 JSON 배열·원소·키·중복 검사를 수행하며 993~1033 `_receipt`의 기존 무결성 보류 경로로 ValueError 등을 전달한다. 일반 SQL 오류는 무조건 보류로 변환하지 않는다. 감사 K07/K08 R2 실패 재현 및 R3 통과, L01~L06 독립 시험 결과가 이를 뒷받침한다. 추가 즉시 수정/재감사 없음. 이번 개발 검토는 소스 및 증거 대조이며 실행 재시험은 아니다.

## 2. 시험과 무결성
감사팀 Linux Python 3.13.5 / SQLite 3.46.1 비root: 132/132 PASS(72 product + 30 이전 호환 + 15 J + 9 K + 6 L), skip 0. CORE 521은 R1 기록 유지, R3 미실행. 개발 Linux 126/126 및 Windows 사용자 보고 72/72(38.959초)는 별도 기록. 개발 측 이번 확인: R3 제출 ZIP SHA256 감사 원문 일치, R2 제출 ZIP SHA256 `8c8ba056c65ad6d41ec773cfe0becda2a8aa2f4455675f74ae683eec2cacc8a8` 일치, R3 manifest 134/134 및 내부 변경 manifest 7/7, 배포 패치 8/8 바이트 동일, R2 대비 CORE 소스 17/17·테스트 27/27, 포장 모듈·확정 요구사항 2개·정책 2개 원본 동일. 확인 대상 4개 ZIP CRC 정상. 사용자 PC 최신 해시/환경/Git/문서 반영 미확인.

## 3. R3-P01 성능 위험 — 수용, 운영 관리 쓰기 활성화 전 필수 확인
감사 측 동일 합성 부하 실측(두 버전 순차 실행, 운영 SLA/최대량 미확정):

| 시험 | R2 | R3 |
|---|---:|---:|
| 300개 등록 | 1.920s | 2.512s |
| 단일 재조회 | 3.025ms | 4.671ms |
| 16대상 재조회 | 19.670ms | 7.113ms |
| cleanup | 0.279s | 0.855s |
| 10k 최신 단일 helper | 0.0215ms | 80.094ms |
| 10k 오래된 단일 helper | 29.388ms | 76.732ms |
| 10k 16대상 helper | 470.952ms | 79.244ms |
| 10k 최신 단일 helper Python peak | 5,693B | 4,707,173B |

원인 확인: `_validate_revision_rows`는 evidence set마다 해당 revision 이하 `changes_json` 전부를 fetchall하고 순방향 파싱한다. `_receipt`는 CHANGED 전후 각각, NOOP/REJECTED는 한 번 호출. 작업량은 이력 수/바이트에 비례하며 전체 정리에서 prefix 검증 반복으로 누적 비용 증가(감사 예시 N²+2N, N=300이면 90,600 원문 행). 반면 다중 대상은 반복 조회 감소. 10k 실험은 최소 이력 테이블의 실제 helper 측정이며 전체 업무 응답시간이 아니다. tracemalloc은 Python 할당량으로 전체 RSS 아님. Windows 전체 시험 시간 증가 원인은 확정 불가. 실제 운영 지연이나 SLA 위반 확정 아님.

개발 판단: 현재 R3 기능 감사 종결과 무관한 후속 격리 개발을 차단하지 않는다. G02/G03 운영 관리 쓰기 승인 전 예상 최대 revision/JSON 크기/대상 수/배치 규모/목표 응답시간을 사용자와 확정하고 대표 합성 부하에서 시간·메모리·쓰기 예약 및 읽기 거래 유지 시간·cleanup을 측정한다. 필요하면 기존 함수에서 거래 내 검증된 이력 재사용 또는 제한 배치 조회를 비교한다. 구조 검증, 역사 시점, 전체 정리 검증, UNKNOWN 단회 관측 및 hold를 약화하지 않는다. 거래 밖 무효화 없는 캐시 및 새 범용 엔진 불필요. 최적화 필요 시 변경 범위에 맞춰 F06/F07/관측/cleanup 회귀 및 독립 검증. 구체 목표/최적화 방식은 미승인 제안이며 운영 승인 아님.

## 4. 잔존 및 후속 조건
F02/F04 OPEN. G03 동일 owner 격리 증거·단회 관측 범위 검증 완료, 운영 G03 및 G01~G06 유지. QA04 F08 OPEN/F12 유보·기존 반출 제한/GOV01 판정 유지. 운영 DB/API/GUI/Workflow, 복원·재시작·다중 프로세스, 운영 성능 미검증. 후속 격리 개발 CONDITIONAL_PASS(사용자 승인). 다음 권고: DATA-03 잔여 외부 식별자·주문·배송 구조의 실제 기존 호출부/확정 요구사항·기존 자료 확인 및 G01 선행 조건 분리. 외부 키 실제 계약 미확정 상태에서 SQL 고정/실 API 호출 금지. 기존 상품 마스터 및 공통 엔진 재사용. 단계 번호·범위는 다음 계획에서 확정. 이번 패치는 문서 3개만 변경, 코드/DB/정책/요구사항 변경 및 시험 재실행 없음.
