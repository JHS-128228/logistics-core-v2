# QA-03-R1 제한 수정 결과 (개발 측)
- 2026-12-01 / 패키지 0.1.0 / 기준 QA-03 감사 ZIP SHA-256 `53e7e31bc3eee8a125885d052ebbd006f35cc98903c92982e2680a7154cc7200`. 개발 기준선은 첨부 `logistics_core_project.zip` + CORE09 인계 및 QA03 개발 검토 문서. 최신 PC Git 커밋 미확인. 현재 후보의 파일 해시는 `qa03_r1/source_manifest.json` 기준. 기존 CORE_09_INTEGRATED manifest는 이전 후보의 역사적 증거로 유지한다.

## 변경 사항
| 결함 | 수정 및 영향 | 상태 |
|---|---|---|
| F01 HIGH | `workflow_store.py:WorkflowStore.cleanup`에서 기존 `_validate_history` 재사용(스키마/identity/registry/audit/projection/참조 메타데이터). 확인 실패 또는 연결 종료 불확실 시 DB 삭제 금지, 실패 시 integrity hold. 정상 미완료 업무 차단은 손상 hold로 취급하지 않음. `WorkflowRuntime.cleanup`/`WorkflowRecoveryScope.cleanup`도 기존 store 경계를 사용. `WorkflowArtifacts._run`의 쓰기도 store guard 적용. | 개발 수정·자체 검증 완료, 독립 재검증 대기 |
| F02 HIGH | `workflow_artifacts.py:WorkflowArtifacts.save_raw`의 RESERVED→PENDING에서 RUNNING/PARTIAL/FAILED 허용. DB write 내 상태 재확인, 신규 요청 예약과 분리. 이미 예약된 증거만 보존하므로 신규 요청용 `_active(new=True)`의 미해결 dispatch 차단은 이 증거 저장에 적용하지 않는다. 동일 gate, 식별자, purpose, digest, 경로, suffix, publication 및 recovery 검증 유지. PENDING에 파일이 없으면 재게시 금지, 임의 API 재호출/미응답 해소 없음. | 개발 수정·자체 검증 완료, 독립 재검증 대기 |
| F03 MEDIUM | `WorkflowArtifacts._validate_log_request` 추가, `_record_event`의 inspect/reserve 및 `_log_evidence`의 기존 JSONL 대사에서 API/RETRY REQUEST의 영속 execution/REQ/A 확인. raw_ref가 있으면 동일 attempt의 STORED ref 일치. AUTH/AUTH_REFRESH/LOCAL은 이전 의미 유지. DB-only backup에 로그 본문/새 컬럼을 추가하지 않음. | 개발 수정·자체 검증 완료, 독립 재검증 대기 |

기존 결함 3건 모두 수용. 신규 제품 모듈, DB DDL, 외부 API, 기존 쿠팡·네이버 프로젝트 변경 없음. 기존 25개 단위 시험 파일 변경 없음. 신규 `test_core_qa03_remediation.py` 14개, 독립 시험 원본 `tests/qa03/test_qa03_independent.py` 12개(원본 SHA-256 `8ea6ff04d06c6deab153d3fd4aa290c20f4f9e7c893ed3d157153efbf75055b2`).

## 실제 테스트
- 초기 수정 후 기존 499/499 (Linux Python 3.13.5, 28.060초), 독립 원본 12/12 (1.560초). 최종 후보는 아래 설치 시험으로 전체 재검증했다.
- 최종 추가 경계 테스트 14/14 (1.161초), Linux Python 3.13.5. `PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python tests/unit/test_core_qa03_remediation.py`. 원문 QA03_R1_BOUNDARY_TESTS.txt.
- 최종 비관리자 Linux(`oai`) Python 3.13.5: `python -X utf8 scripts/qa03_remediation_check.py` 신규 임시 venv, wheel 오프라인 비편집 설치, 원본 소스 위치 미포함. 설치 모듈 17/17 바이트 일치, 후보 manifest 47/47. 기존 499 + 신규 14 = 513/513 (10.010초), 독립 원본 12/12 (0.777초), 합계 525/525, 오류/실패/skip 0. 기존 1000회 실연결 종료 시험 포함. 실제 원문 QA03_R1_LINUX_INSTALL_EVIDENCE.txt, 빌드 원문 QA03_R1_WHEEL_BUILD.txt.
- 신규 manifest SHA-256 `1a90f8aa8f3e99a95dfaa0ee4f0ddea3f537db228ddfd276ee0cbfae752d597d`, wheel SHA-256 `678dce5df33ad46502e13f42b37f45c64d7aab57a6327b9abea35b64406d8701`. Windows 3.12.10 동일 스크립트 실행 결과는 아래 후속 접수 기록 참조. 과거 D07 wheel은 이전 후보 증거로 보존하며 이번 설치에는 사용 금지. 이전 CORE09 스크립트도 후보 manifest가 다르므로 신규 검증용으로 사용하지 않는다.
- 이번 최종 시험에서 기존 99개 별도 독립 감사 원본은 재실행하지 않았다. 신규 독립 원본 재실행은 개발 측 자체 시험이며 QA-03-R1 판정 아님. 운영 DB/CompanyData/API 접근 없음.

## 제한·후속 조건
- QA03-D01: 기존 합성 OperationStore와 lifecycle의 적용 범위, enum 차이를 CORE_09_CONTRACT §9에 명시. 더 보수적인 현행 정책 유지, 사용자 별도 명시 승인 없이 기존 상한 확대/삭제 없음. 계약 해석 최종 확인 및 독립 재검증 대기.
- QA03-R05 미응답/UNKNOWN 외부 요청 해소는 Adapter 계약 단계. R01/R02/R03/R04/D02/D03/J08~10/T01~05 및 V/CAN/DATA 기존 조건 유지. 이번 수정으로 운영 파일 경합, 실제 API 의미, 다중 앱, DB-only 백업에 없는 raw/log 파일 복구를 검증했다고 주장하지 않는다. 보호 대상은 격리 신뢰 scope의 증거; 임의 외부 SQL 수정/경합 방지는 기존 범위 밖.
- Windows D07: 사용자 제출 정상 결과 및 해시 일치로 개발 측 검증 기준 충족. 전체 실행 로그는 미제출이며 독립 검증자가 증거 충분성을 판단한다. QA-03-R1 독립 재검증 요청. CORE-09 완료/QA-03 종결/DATA-01 공식 착수 보류. 기존 QA-01-R3/QA-02-R1 종결 유지.


## 2026-12-01 — QA-03-R1 Windows 신규 설치 자체 검증 결과 접수
- 사용자 제출 `QA03_R1_WINDOWS_VERIFIED`, Python 3.12.10, unit_tests=513, independent_replay_tests=12, tests=525, 마지막 독립 원본 12 tests in 17.789s / OK / EXIT_CODE 0. source_match=true(47개), installed_modules=17, clean_install_verified=true, d07_windows_verified=true, real_connection_cycles=1000. 운영 DB/CompanyData/API 접근 보고값 0.
- 제출 manifest 및 wheel SHA-256을 실제 `QA03_R1_REMEDIATION_20261201.zip` 내 파일과 직접 대조하여 2/2 일치 확인. 개발 측 Windows 직접 실행 아님. 원문 `docs/qa/QA03_R1_WINDOWS_EVIDENCE.txt`는 사용자 제출 발췌 및 최종 JSON만 보존; 513개 개별 출력, 설치 경로 probe 및 전체 로그는 미제출. 검증 스크립트의 정상 종료 조건에 따른 결과 보고로 해석. 최신 PC 전체 파일/Git/이번 문서 반영 미확인.
- F01/F02/F03 수정 후보 Linux·Windows 자체 검증 완료 및 D07 개발 검증 기준 충족. D01 계약 해석 최종 확인, 이전 독립 99개(이번 개발 수정본에서 미재실행), R05 및 기존 유보 위험 유지. `core09_complete=false`, `independent_reaudit_complete=false`. QA-03-R1 독립 재검증 인계 가능; 독립 판정 전 CORE-09 종결 및 DATA-01 공식 착수 보류. 이번 작업은 문서 및 제출 증거 보존만 수행; 제품/시험/manifest/wheel 변경 및 재실행 없음. 운영 DB/CompanyData/API 접근 없음.
