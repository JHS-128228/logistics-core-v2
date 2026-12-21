# QA-03-R1 독립 재검증 종합 보고서

## 대상 및 방법
- 2026-12-01. `logistics_core_project_QA3_R1.zip`, 0.1.0, SHA-256 `cb85a8bb8f2251b80119e8a80ca7722664ad15b013db023d02a25b3ab2f0e9ad`. 최초 QA-03 ZIP SHA-256 `53e7e31bc3eee8a125885d052ebbd006f35cc98903c92982e2680a7154cc7200` 일치.
- 이전 QA03_FINDINGS/VERDICT와 실제 이전 소스, 이번 docs/PROJECT_STATUS.md, docs/qa/QA03_R1_REVALIDATION_REQUEST.md, QA03_R1_REMEDIATION_RESULT.md, QA03_R1_WINDOWS_EVIDENCE.txt, CORE_09_CONTRACT.md §4/5/6/8/9, 변경 파일, 검증 도구와 추가 개발 시험을 확인. 개발 자료는 주장과 확인 대상이지 독립 합격 근거 아님.
- 가상환경, 캐시, egg-info 제외 집계 254→271, 변경 4, 추가 17, 삭제 0. 제품 17개 중 workflow_store.py, workflow_artifacts.py만 변경; 나머지 15개 동일. 기존 unit 파일 25개 동일, 신규 1개(14개 시험), 독립 원본 12개 바이트 동일. 문서 2개 변경, 추가 증거/스크립트/패키지 파일 포함. 기준 manifest 47/47 일치, 검사 전후 271/271 일치. Git/사용자 PC 최신본 동일성 미확인.
- 안전성 계약과 변경 규모가 제한적이므로 변경 영향 재검증 선택. 기존 QA-01/QA-02 원본 99개 재실행, 신규 Linux 설치본 525개 재실행, 신규 독립 8개 및 최초판 동일 결함 비교 1개 수행. 전체 코드의 신규 전수 재감사 아님.

## 결과
**CONDITIONAL_PASS.** F01~F03의 기존 재현 조건 및 근본 원인 해결 확인. QA-01·QA-02 PASS 유지. 추가 F04 MEDIUM은 기존 미발견 결함이며 수정 회귀 아님. 구체적 코드 행·재현·영향·후속 시험은 FINDINGS, 수치/실행 방법은 TEST_RESULT 참조. 기존 고위험 직접 호출 경로와 운영 경계 관련 위험은 사라진 것이 아님.

## D07 설치 증거 독립 평가
- `docs/qa/qa03_r1/source_manifest.json` SHA-256 `1a90f8aa8f3e99a95dfaa0ee4f0ddea3f537db228ddfd276ee0cbfae752d597d`, wheel SHA-256 `678dce5df33ad46502e13f42b37f45c64d7aab57a6327b9abea35b64406d8701`: 사용자 제출 Windows 최종 JSON과 직접 대조 일치. 후보의 wheel/manifest 일관성 확인.
- `scripts/qa03_remediation_check.py` 확인: inventory+파일 해시, wheel CRC/내용, 임시 신규 venv, `-I`, pip `--no-index --no-deps --no-cache-dir`, import 경로 및 설치 모듈 해시, 정확한 test count와 OK 및 반환코드 요구. 실제 Linux 일반 사용자로 실행해 513/513 및 12/12 확인. 운영 접근 0 등 JSON 상수는 실행 감시 측정값이 아님.
- Windows 3.12.10의 사용자 제출 발췌에는 마지막 독립 12개 OK 및 EXIT_CODE 0, 최종 JSON(513+12, 17개, 47개, 해시)이 존재. 해시·검증 도구·Linux 결과와 모순 없음. 그러나 설치 명령/PROBE 실제 출력, 513개 개별 결과와 종료코드 원문이 없어서 Windows 현 버전 전체 설치·회귀 실행을 독립적으로 확인한 것으로 기록하지 않는다. D07 Windows 증거 INSUFFICIENT_EVIDENCE, Linux VERIFIED. 이전 QA-03 종결 조건상 요구된 전체 원문만 추가 확인. 존재하는 원문을 제출하면 재실행 불필요. 없을 경우 Windows 3.12.10에서 동일 스크립트 출력 전체 저장. 실제 NTFS/junction/운영 경계 검증은 별도.

## D01 계약
CORE_09_CONTRACT.md §9(52–55행)의 구분은 실제 `workflow_runtime.py:_ManagedStore._command` 145–221행의 one-shot intent, 기한, 조건부 단일 대사와 기존 `OperationStore.submit_with_retry`의 별도 합성 정책을 일치시킨다. 최대 3회는 상한이지 모든 경우 3회 강제 요구가 아니다. 단발 정책은 중복 반영 위험을 확대하지 않지만 일시 오류 시 복구 개입 증가 가능. READY/INTERRUPTED/BLOCKED를 개념/관찰/차단 결과로 정의한 enum 축소는 데이터/실행 상태 혼동 방지 측면 적정. K05/K12/L03과 이전 I06 등 회귀를 근거로 무조건 재실행을 허용하지 않음을 확인. 새 정책 기술적 적합, 사용자 승인 필요한 업무 계약으로 기록; 자동 재시도 확대나 새로운 상태 머신 요구하지 않음. 실제 API/다중 앱 공유 예산은 후속 Adapter 계약.

## 실용성 및 유지보수
새 제품 모듈/외부 의존성/DDL 변경 없음. 기존 ledger 검증 재사용, 기존 원본 증거 보존 분리, 공통 요청 로그 검증 추가는 목적에 비례. 다만 파일 기반 `_log_evidence`의 기존 모든 로그 스캔에 행별 예약 조회가 추가됨. 누적 비용은 규모 검증 대상이며 지금 실측되지 않은 성능 결함으로 분류하지 않음. F04 개선은 이미 검출된 무결성 오류를 기존 guard에 연결하는 수준을 권고; 정상 업무마다 추가 전수 검사나 새 추상화 계층 도입 불필요. 단일 관리형 업무 진입점 유지, 직접 호출 한계·전수 검사 비용·과거 패키지 혼입은 기존 T/R/D 일정대로 관리.

## 종결 및 DATA-01
F01~F03 수정 단계는 종료 가능. CORE-09 전체 종결은 D07 Windows 원문, D01 사용자 확인, F04 수정 또는 명시적 유보 결정 이후 가능. 격리 DATA-01 읽기 전용 개발은 기술적으로 착수 가능; 공식 순서 변경은 사용자 승인 필요. 실제 ProductsDB/CompanyData/운영 DB/API 접근·변경·배포 금지 유지. 자세한 판정 VERDICT 참조.

## 한계 및 독립 결정
Windows 직접 실행, 운영 규모 성능, 전원 차단, 실제 주문/API/인증정보, 실제 복원 활성화, 전체 요구사항 문장별 추적 및 변이 시험 미실시. F04는 원래 F01 삭제 문제와 독립인 신규 확인 결함으로 분리했고 데이터 변경/외부 요청 미발생을 고려하여 MEDIUM으로 판단. 종결에 필요한 Windows 전체 원문과 기술적으로 가능한 DATA-01 준비/격리 개발을 분리. D01 기술 적정과 사용자 업무 계약 수용을 구분. 기존 가상환경 미사용. 제품 소스 수정·운영 파일/DB/API 접근 없음. 결과는 해당 ZIP 해시에 한정.
