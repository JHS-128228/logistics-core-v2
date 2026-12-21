# QA-03-R2 개발 측 제한 수정 결과
2026-12-01 | 0.1.0 | F04 FIXED_UNVERIFIED | CORE-09 미종결

## 기준과 변경
- QA-03-R1 CONDITIONAL_PASS, F01~F03 VERIFIED, F04 MEDIUM OPEN. R1 manifest 47/47 직접 일치 확인 후 재구성본에서 수정. 실제 PC Git 미확인.
- `workflow_recovery.py`: `_HISTORY_INTEGRITY_ERRORS`, `_hold_confirmed_integrity`, `_validate_history`. 정합성 오류의 명시적 집합만 기존 `_integrity_hold`로 전달. `workflow_runtime.py`: `_ManagedStore._command`의 검증 실패 및 `WorkflowRuntime.history`의 별도 read-only 연결 hold 전파; `backup`의 확인된 무결성 실패, `cleanup`의 dispatch 검사 실패 전파. 기존 `_guard` 및 `_run(write=True)` 재사용. 정상이 아닌 상태를 일괄 손상으로 분류하지 않음. 실제 backup의 기존 보수적 차단 정책은 유지.
- 확인된 손상 DB에서는 scope 전체의 신규 쓰기 차단. 이미 확정 저장된 증거의 읽기/보존은 안전한 기존 경로로 가능. 실제 손상 발견 뒤 RESERVED/PENDING 증거의 신규 쓰기/확정도 guard로 차단; 정상 PARTIAL/FAILED/미해결 dispatch는 F02 규칙 그대로. hold는 인스턴스 상태이며 재접속 시 지속 손상을 기존 검증으로 다시 탐지. 미관측 손상을 매 요청 전수 확인하거나 DB 수정을 통한 복구를 제공하지 않는다. 별도 read-only COMMIT 관측 경로의 hold 전파는 변경했으나 해당 경로에서 손상 주입을 별도로 재현하는 신규 시험은 없음; 기존 정상 COMMIT 관측 회귀는 실행됨.
- 테스트 신규 `tests/unit/test_core_qa03_r2.py` 8개: history 및 다중 계정, command, rollover, backup, 재접속, 원본/로그 보존·쓰기 차단, 일시 오류, 정상 미해결. QA-03-R1 원본 8개를 tests/qa03에 동일 바이트 복사. 기존 513개 및 QA-03 원본 12개 무변경.
- D01: 현행 계약 유지 권고에 대한 사용자 통합 진행 승인을 동의로 해석. 문서만 명확화; 코드의 재시도/시간/enum 변경 없음. 사용자 정정 가능.

## 실제 시험
- Linux Python 3.13.5, 일반 사용자 nobody. `python -X utf8 scripts/qa03_r2_check.py` 실행. 신규 임시 venv, 오프라인 wheel, import 경로 및 17개 모듈 해시 확인, 49개 manifest 확인. 개발 521개 9.685초, QA-03 12개 0.778초, QA-03-R1 8개 0.503초, 모두 OK, runner 종료 0, 총 541개. `QA03_R2_LINUX_INSTALL_EVIDENCE.txt` 전체 출력. 실제 DB 연결 반복 기존 시험 1000회. 운영 DB/CompanyData/API 접근 없음. 이번 개발 측 시험은 독립 감사 판정이 아님.
- manifest SHA-256: `4e2fbd4f14d38ded68d9ff6aeb09067a89cc0dbcca7354d1895b817dedaa6c33`
- wheel SHA-256: `1d112828eacc0fe97c40f7eca6b22843ca81a3f42d4e4ba25777855f8e5159b4`
- QA-01/02 이전 독립 99개 원본은 이번 제공 자료에 없어 재실행하지 못했다. 이전 판정 96/99 및 직접 호출의 유보 3건 유지. Windows 실제 실행과 감사 D07 증거 판정 대기.

## Windows 인계
프로젝트 루트의 기존 Python 3.12.10 venv 활성화 후 CMD에서 아래 두 줄을 별도 실행(종료코드 보존):
```
python -X utf8 scripts\qa03_r2_check.py > docs\qa\QA03_R2_WINDOWS_EVIDENCE.txt 2>&1
echo RUNNER_EXIT_CODE %ERRORLEVEL% >> docs\qa\QA03_R2_WINDOWS_EVIDENCE.txt
```
전체 파일을 검토한 뒤 전달한다. 사용자 계정명 등 개인 정보가 포함된 경로는 필요한 경우 동일하게 가명 처리하고 처리 사실을 명시하며 명령·시험 결과·해시·설치 probe는 보존한다. 최종 JSON만으로 D07 종결하지 않는다. 기대 status QA03_R2_WINDOWS_VERIFIED, Python 3.12.10, source 49, modules 17, unit 521, independent 20, total 541, D07=true 및 RUNNER_EXIT_CODE 0. 신규 환경에서만 pip 설치하며 기존 venv 패키지 미변경. Windows/독립 재검증 전 CORE-09 종결 및 실제 운영 접근 금지. R05와 기존 유보 제한 유지.

## Windows 결과 접수
사용자 제출 최종 JSON 541/541 PASS 및 신규 설치 성공 보고. 두 SHA-256은 R2 수정 ZIP 내부 파일과 일치. `QA03_R2_WINDOWS_SUMMARY.txt` 참조. 전체 로그 및 runner 종료코드는 아직 미확인. D07 독립 증거 판정 보류. 위 종료코드 기록 명령의 공백을 정정했다. 기존 로그 확인 전 재실행 불필요; 사후 종료코드 기록 금지.

## 2026-12-01 — QA-03-R2 Windows 전체 실행 증거 확인
- 사용자 제공 `docs/qa/QA03_R2_WINDOWS_EVIDENCE.txt` 전체 원문 확인. SHA-256: `0a55b0da8a07ca1cd725643355293e044ddd3283a3faed29ceceab5aaf819a70` (사용자 제출 원문 기준).
- 최신 수정 ZIP 내부 manifest 및 wheel 해시 각각 직접 대조 일치. 소스 49개 검증, 새 Windows Python 3.12.10 venv 생성, 오프라인 wheel 설치, 격리 import 경로 및 설치 모듈 17개 일치 확인. 하위 명령 6개 EXIT_CODE 0, 개별 성공 541개; 개발 521개 172.460초, QA-03 12개 16.712초, QA-03-R1 8개 9.067초. F04 L07 및 추가 경계 8개 PASS. 실패/오류/skip 0. 최종 JSON 정상, 운영 접근 보고값 0.
- 외부 CMD RUNNER_EXIT_CODE 기록은 누락(앞선 리디렉션 명령 오류). runner 소스는 성공 JSON 출력 후 return 0이나 실제 최상위 프로세스 종료코드 직접 증거는 없다. 사후 생성 금지. 개발 측은 현 증거로 재실행 불필요 판단; D07 증거 충분성 및 최종 종결은 독립 감사자가 결정한다.
- 원문은 사용자 PC에 있는 기존 파일을 그대로 유지하고 감사 전달 전 경로 개인정보 여부 확인. 필요한 경우 일관된 가명화 및 그 사실 명시(원문 해시와 가명화본 해시는 구별). 본 패치는 원문을 복제/덮어쓰지 않는다. 제품·시험·manifest·wheel 변경/추가 테스트 없음. 실제 PC Git 및 문서 반영 미확인. F04 FIXED_UNVERIFIED, D01 기존 해석 유지, R05 및 과거 유보 위험 유지. CORE-09 미종결; DATA-01 공식 착수 보류. 다음 QA-03-R2 제한 독립 재검증.
