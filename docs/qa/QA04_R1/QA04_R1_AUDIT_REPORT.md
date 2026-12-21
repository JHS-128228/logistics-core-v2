# QA-04-R1 제한 독립 재검증 보고서

## 1. 판정 및 감사 경계
- 종합: CONDITIONAL_PASS. 기존 F01~F06의 정의된 재현 조건과 수정 계약 충족. 신규 F07(MEDIUM) OPEN. 실제 수집 활성화는 보류(제한 수집 조건부 적합, Windows 실환경 근거 미충족). 외부 반출 FAIL. DATA-02C는 공개/독립 합성 자료 준비에 한해 CONDITIONAL_PASS.
- 대상: logistics_core_project_QA04_R1.zip, SHA-256 `b4bfecbcd273c56036e6de09db7aef48e3521790494fbc99f2ce005256fe49d9`, 후보 QA04_R1_REMEDIATION_20261201. 최초 ZIP SHA-256 `eb725ac2e26ff8d811a8f5fd795c40219ef116adef100b8bc5d7aae9eb3c3424` 일치. ZIP CRC 정상. DATA02 manifest 6/6, CORE 제품 모듈 17/17 동일. 기존 독립 시험 SHA256 `47a069cf844872774f4ac956fd21978fdf5f64245a07d4afbbee905c51b328a7` 및 첨부 감사 원본 일치.
- 가상환경, __pycache__, egg-info 제외 비교: 기존 331 → 348 파일; MOD 7, ADD 17, DEL 0. src 제품 모듈 동일; 변경 실행 도구 1개, 기존 시험 fixture 변경 및 신규 개발 시험 14개. 추출한 339개 파일의 시험 후 SHA가 ZIP과 동일. 파일별 해시는 source_sha256.txt, 변경 목록은 change_manifest.txt 참조. 실제 PC/Git 동일성은 미검증.
- 근거: 요청서, PROJECT_STATUS, 수정 결과, Windows/Linux 제출 기록, acquisition design/read scope, 최초 감사 보고서·결함·독립 시험, 도구 및 해당 시험 소스, 기존 WindowsBoundary 코드. 이전 QA04_API_REVIEW를 참조하고 신규/변경 관련 공개 명세를 선별 재대조. 전체 CORE 반복 감사와 모든 공식 스키마 전수 검증은 제외. API 경로/메서드/채널 ROUTES 정의는 최초판과 동일(23 GET, 3 읽기 POST). 묶음배송 목록 GET 제외 유지. 실제 API/CompanyData/운영 DB/실제 인증정보 접근 0, 제품 수정 0. ZIP 가상환경 미사용.

## 2. 방법 및 실제 시험
Linux Python 3.13.5, 일반 사용자 nobody, -S, bytecode 비생성, 임시 추출본/합성 경로/모의 전송. 기존 시험 63/63, 기존 독립 원본 20/20. 신규 독립 시험 10개: 안전성 합격 6, 오류 1(F07), 잔존 위험 진단 3(예상 위험 재현). 전체 93회 시험 메서드 실행(92개 unittest ok, 1 error; 위험 진단 3을 안전성 합격으로 집계하지 않음). 별도 cursor_diagnostic.txt는 B03 세부 확인이며 집계에 미포함. PLAN_ONLY, live_calls=0, 두 게이트 false 직접 확인. Windows 63개 결과는 제출 요약만 확인.

## 3. 결함 및 계약
| ID | 상태 | 근거/범위 |
|---|---|---|
| F01 HIGH | VERIFIED | path/type 기반 route별 허용 검사, 기존 A05/A16 및 B05 통과. 실제 전체 스키마 반출 승인 아님. |
| F02 MEDIUM | VERIFIED | 최소 봉투 검증 수집/재변환 공통, A07/A08, B04. 원소 필수 업무필드 전수 검증 아님. |
| F03 MEDIUM | VERIFIED | intent/result/index, 요청 조건/시도/인증 횟수/파일/해시 대조, A09/A18/B01/B02. 별도 F07 계약 충돌 확인. |
| F04 MEDIUM | VERIFIED | A10, 401/429 및 연속 오류 중단, B02 성공 후 429 시 중지. 공유 IP/실서버 한도 미검증. |
| F05 MEDIUM | VERIFIED | A12/A20, B04/B10, 유효 JSON 원본·부분 checkpoint·로컬 회수, collect/export 분리. 비정상 바이트·인증 응답·대용량 본문 미보존은 명시 정책, 강제 종료 자동 재개 미지원. |
| F06 MEDIUM | VERIFIED | A19/B06, 현재 공식 13개 lastChangedType 보존, 미등록 값 치환 및 집계. 다른 enum의 전체 문맥 미확정. |
| F07 MEDIUM | OPEN | 자체 차단 기록이 replay 검증에서 거부되어 정상 원본까지 미검증 처리. B03 error, 별도 진단. |

F07: `prepare_data02.py` validate_read_params 239~255, Collection.get 443~483, _collect.cursor_pages 502~512, load_collection 800~808, local_structure_review 915~942. 모의 쿠팡 첫 응답 nextToken='BAD\\nCURSOR' 제공. 2번 intent/result에는 FAILED, attempted=false, INVALID_READ_QUERY가 저장되고 잘못된 커서 전송은 없음. 총 모의 호출 20, 원본 20 보존, index SWEEP_FINISHED. load_collection에서 모든 event에 정상 요청 계약을 강제하여 INVALID_READ_QUERY로 전체 읽기 실패. local_review는 UNVERIFIED_PARTIAL_LOCAL_ONLY, raw 20개 회수, live_calls=0, export_created=false. 기대: 전송 전 거부를 사실대로 증명하고 다른 검증된 원본은 유지, 누락 페이지를 명시. 수정: 전송 전 거부를 별도 명시 상태/오류로 제한, 일치하는 intent/result/counter 및 raw 없음 검증; attempted=true인 요청은 기존 완전 검사 유지. 잘못된 커서를 정상 요청으로 승인하거나 검증을 통째로 생략하지 않음. 작은 범위 수정 및 B03 재검증 권고(실수집 전). 현재 외부 재호출이나 손실은 관측하지 않음. 부분 복구 가능하므로 HIGH 아님.

## 4. 잔존 위험
- 기존 R03: A17의 검사 직후 symlink 교체 쓰기 차단 통과; POSIX dirfd/O_NOFOLLOW 도입. 그러나 read_safe 187~192의 검사/사용 간극에서 다른 합성 파일을 읽는 B07, export_run 885~899의 CRC 확인 후 os.link 직전 교체로 미승인 ZIP 항목이 발행되는 B08 재현. 두 경로는 최초판과 동일하여 신규 결함 수에 중복하지 않음. 동시 교체 권한 전제, 실제 운영 경로/원본 유출 없음. Windows native handle/NTFS/ACL 직접 미검증. `verify_live_directory` 948~961 및 CORE WindowsBoundary.check 98~133은 신뢰되지 않는 쓰기 권한 검사이지 읽기 기밀성 검증이 아님. 원본 run/journal/env/로컬 리뷰/ZIP 경로의 실제 읽기 권한, 비공유·비동기화, 신뢰된 부모, junction/reparse/hardlink, 계정별 권한 확인. Linux write guard 결과를 Windows 네이티브 검증으로 대체하지 않음. 외부 반출 전 확인된 파일과 게시된 파일의 identity/내용 결합 및 신뢰된 출력 위치 확보. 읽기 경계의 안전성도 별도 확인.
- QA04-R01: 정수 동일 치환 A11 개선. B09 결정론적 RNG 주입으로 1.25 → 1.25 소수 일치 재현(`Synth.scalar` 696~705). 기존 우연 일치/구조 재식별 한계의 잔존, 새 결함 집계 아님. 원본 배열 길이, 날짜 간격, null/bool, 공개 코드, coverage 집계의 보존은 재식별/사업 규모 추정 가능. 필요한 값만 반출, 로컬 검토, 독립 익명화 보장 아님.
- QA04-D01: path/type 최소 승인 후보만 검증. 공식 네이버 묶음배송 단건 응답의 deliveryBundleGroup.id/usable/baseGroup/deliveryFeeChargeMethodType 등은 현재 _N_PRODUCT 구조에 미등록이므로 정상 구조도 차단. 이는 의도된 fail-closed, 실제 전체 응답 준비도 미충족. 먼저 실응답을 안전하게 로컬 수집 후 필요한 경로 선정. 자동 전체 allowlist 확대 금지.
- 실제 인증 호환, bcrypt 및 WindowsBoundary import/버전, 실행 계정, 실계정 API 권한/서버 응답, rate limit 공유, 운영 규모 메모리/디스크, 데이터 매핑/계산 정합성 미검증. 공식 명세 대조는 공개 문서 선택 범위이고 실제 계정 응답과 동일성 미확인.

## 5. 승인 게이트
### 로컬 수집
제한 수집 설계 CONDITIONAL_PASS. 현행 실제 활성화 보류: F07 제한 수정·재검증, R03 실제 Windows 비민감 경로·접근 메타 검증과 합성 경합 시험, 사용 환경 Python/bcrypt/CORE import 확인, 사용자 승인된 소량 호출 상한(인증 포함)을 실제 코드/설정으로 강제, 변경된 승인 후보 해시 확인. 현재 기본 600회/채널 상한만 존재하고 소량 실행 옵션은 없음. 실제 활성화 패치가 별도이므로 검증 대상에 포함되어 있지 않음. 승인 전 LIVE_ENABLED=False, EXPORT_ENABLED=False 유지. 승인 후에도 수집만 허용, 반출 잠금 유지. 단일 운영 앱 영향 확인 및 401/429 발생시 채널 중지. 이미 받은 원본 자동 재수집 금지. 전체 반복 감사 불필요.
### 외부 반출
FAIL. F01/F06 좁은 후보 계약이 정상이어도 전체 실제 스키마 및 기밀성/재식별/ZIP 발행 경계가 미충족. EXPORT_ENABLED=False 유지. 원본, 요청 metadata, journal, env/인증 정보, 원본 구조 보고서(local_review, 미분류 키에 개인정보 가능), 운영 DB 외부 전달 금지. 로컬에서 필요한 경로/자료형/업무 의미·관계 및 최소 공개 범위 확정, 합성 결과 독립 검사 및 사용자 별도 승인. 비식별 보장/사업 산술 정합성/실제 ProductsDB 조인으로 간주하지 않음.
### DATA-02C
CONDITIONAL_PASS: 공개 명세, 독립 합성 fixture, 분석 계획 및 후보 매핑 가설 가능. 실제 자료 로컬 분석은 안전한 소량 수집/로컬 검토 승인 후; 외부 분석은 반출 조건 충족 후. DATA-01 Repository/실제 상품 매핑·최종 DB 스키마 확정은 실제 근거 후. QA01~03 PASS 유지, QA04 미종결.

## 6. 공개 명세 근거(이번 선별 재검토)
- 네이버 변경 상품 주문 내역 조회: https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-get-last-changed-status-pay-order-seller (lastChangedType 13개, more/lastChangeStatuses)
- 네이버 묶음배송 그룹 단건: https://apicenter.commerce.naver.com/docs/commerce-api/current/get-delivery-bundle-group-product (deliveryBundleGroup 객체)
- 네이버 상품 목록: https://apicenter.commerce.naver.com/docs/commerce-api/current/search-product (조회 POST, contents, page/last 등)
- 네이버 그룹상품 단건: https://apicenter.commerce.naver.com/docs/commerce-api/current/read-product-product (GET, groupProduct 객체)
기존 26 route의 공식 명세 대조는 최초 감사 기록과 동일 범위로 참조. 전수 재검색 및 실제 API 호출 없음.

## 7. 절차적 판단 및 제한
기존 결함의 VERIFIED는 정의된 수정 범위의 독립 결과이며 전체 반출/실서버/운영 안전 승인과 구분. F07은 신규 일관성 결함으로 별도 등록. R03과 R01은 알려진 위험을 진단하여 중복 집계하지 않음. 전체 Windows 개별 로그, 버전, 해시, native 경계 검증 부재. 전수 성능·변이·전체 스키마/업무 의미 검증 미실시. Git 미확인. 기존 테스트 63개와 원본 20개 직접 재실행, 실제로 오류가 난 B03을 통과 처리하지 않음. 제품 수정/실제 API·운영 파일 접근 없음. 최종 활성화·반출 결정은 사용자.
