# DATA-02 네이버 복구 옵션 제한 독립검증 보고서

## 판정
- 변경 범위 기술검증 PASS. 실제 복구 수집 CONDITIONAL_PASS. 반출 FAIL 유지.
- 신규 확인 결함 없음. F01~F07/F09~F11 VERIFIED 및 WINFIX 기존 판정 유지. F08 OPEN, F12 LOW 기존 유보, R01/R03 ZIP/D01 미해결.
- 제품 추가 수정 및 전체 반복 감사 불필요. 현지 해시, 환경, 동일 계정 및 사용자 승인, 단일 활성화 변경 확인 후 복구 실행 가능.

## 기준 및 범위
2026-12-02, logistics_core_project (3).zip SHA256 d5db89c34b10d930401fb2d95e9ff7c46cbdf5f1fca7f0aac4c0451f7be34bab. 이전 (2).zip d43d733fd2894f702bbde086a3049aad38741079deb7f3720fb945e7d2d5e335. 이전 승인 활성화 스위치 변경을 메모리에서 재현하여 f086985bd1ce7be8912b6bd7cd533da39938e3e26896d4a5ea3558834d0f98d6 일치 확인. 후보 scripts/data02_followup.py SHA256 0e946d161f27ad194807047ff1bfccc2ce0d15993536622424da5c2e720b4546. 신규 manifest 14/14, 이전 활성화 변경 외 12/12, CORE 17/17. 소스/문서/시험 추출 484개 검사 전후 동일; 이전 447개 대비 2개 변경, 37개 추가, 삭제 없음. 개발 diff 정확히 일치. Git/실제 PC 동일성 미확인. 운영 원본/DB/인증파일 및 .venv 등은 실행·검토 대상에서 제외. 이전 공식 API 검토에서 승인된 경로가 그대로여서 전수 공식 명세 재감사하지 않음.

## 핵심 소스 검토
- data02_followup.py 15~18행: 기존 followup과 recovery 각각 잠금. prepare_data02.py LIVE_ENABLED/EXPORT_ENABLED false, local-review 차단 유지.
- 108~148행: 기존 그룹별 한도, 정규화 중복키, 공통 수집기 재사용. 294~308행 상품·정책 sweep을 분리; 기존 naver()는 기존 순서 유지.
- 395~419행 NaverRecovery: 네이버만, 52회 강제, orders 제외, 401/403 즉시 중단(429 등은 기존 Collection). 인증 호출은 별도 1회 차감. 인증 실패시 index 보존. 상품40/정책11; 예산 전용 없음. 호출은 상한이며 8종 전수 성공을 보장하지 않음.
- 422~467행 recovery_prior: 승인 pilot과 후속 run, marker, format_version, 상태·정상/빈/진단/실패 집계 및 호출수, 요청키 중복, 기존 3건 HTTP_403, 원본·intent/result/index 일치 검증. 기존 자료 75개(64+11) 보존, 네이버 적격 11개만 새 ID 탐색에 사용. 쿠팡 기존 자료는 검증만 수행. 로컬 해시 일관성 검증이지 외부 신뢰기관의 서명 또는 계정 동일성 증명은 아님.
- 470~490행 run_recovery: 승인 run과 별도 잠금, 기존 원본 검사 후 네이버 인증값만 읽도록 구성, 배타 marker 신규 생성 이후 새 run 생성, 모의 실행 중단 후 marker 보존/재실행 차단 확인. preflight는 양 채널 인증파일 메타데이터도 확인하되 쿠팡 인증 내용 읽기 없음. 기존 Windows 파일 경계 유지.
- 493~523행 CLI: 별도 승인 플래그 4개, 다른 run 거부, 고정 진단 코드, 네이버 전용 계획, 반출 기능 없음. 정상 CLI 접근 경계이며 임의 Python 코드 실행을 통제하는 샌드박스는 아님.

## 실행 결과
Linux Python3.13.5 일반 사용자 nobody, -S, PYTHONDONTWRITEBYTECODE=1. 개발 시험 직접 113/113, 후속 H 11/11, R1 I 6/7(F12 기존), WINFIX W 4/4, 신규 J 11/11. 합계 145/146, 신규 실패 0. 신규 시험은 별도 모의 전송과 폐기용 임시 디렉터리만 사용. 이전 독립 pilot fixture 생성 코드를 재사용하되 새로운 응답, 기대값, 실패/동시 실행 조건을 별도로 정의. Windows 113개 요약, 계획 출력, 75개 검증/11개 적격 출력은 제출 증거 기준이며 직접 Windows/실제 원본 확인 아님. 이전 오류 개별 본문 및 실제 권한 적용/계정 일치 미검증.

## 잔여 조건
현지 manifest 14/14, CORE17/17 및 실제 import 경계 3/3 일치, 이전 WINFIX/신뢰·비공유·비동기화 저장소 유지, 동일 네이버 계정 및 변경 권한의 현지 확인, 운영 호출 경합 방지, 별도 사용자 1회 실행 승인. 승인된 run에 대해 현지 --inspect-recovery 결과 유지 확인. RECOVERY_ENABLED만 True 변경, 기존 FOLLOWUP_ENABLED/LIVE_ENABLED/EXPORT_ENABLED false, local-review 차단 유지, route 및 한도 변경 없음. diff/hash 확인 후 단일 실행, marker 임의 삭제·재실행·자동 재시도·병렬 금지. 네이버 52회(인증1/상품40/정책11), 쿠팡0, 주문 재조회 및 추가 권한 그룹 확대 없음. 실패시 자료 보존 및 비민감 집계만 검토. 실제 원본/인증/index/journal/로컬 구조보고서/합성 ZIP 외부 반출 금지. 403 재발시 해당 실행 종료; 별도 승인 없이 반복 금지.

## 한계 및 판단
Windows native 직접 실행, 실제 원본 내용, 운영 계정·권한·부하, Git 최신본, 실제 전원 차단, 전체 응답 스키마와 업무 의미 미검증. 파일·계정 신뢰 및 실행 승인 조건은 운영자 책임. 변경 위험에 비례하여 기존 CORE 전수 및 QA04 전체 독립시험 반복하지 않음. 운영 API/DB/CompanyData/인증정보 접근 또는 제품 코드 수정 없음. 기존 F12 실패는 네이버 복구에 영향 없으며 별도 수정 이관 유지. 최종 실행 결정 사용자에게 위임.
