# QA-02 개발 측 검토 및 수정 계획

- 기준일: 2026-11-30. 감사 대상 package 0.1.0 / CORE-08 + M04.
- 감사 보고서 대상명 `LOGISTICS_CORE_QA02_R1.zip`과 개발 인계 파일 `LOGISTICS_CORE_QA02_AUDIT_SOURCE_20261130.zip`의 SHA-256은 동일: `2052718ffc9f62f02c6346153b700683baf83d217fefb5eb2640b174a9dfd6db`. 감사 source_sha256.txt 195/195 일치, 추가 파일 없음. 감사 ZIP CRC 정상.
- QA-02 FAIL 수용. QA-01-R3 PASS 및 종결 유지. 운영 피해 관측 없음. 이번 작업은 검토·재현·문서 작성뿐이며 소스와 기존 시험은 수정하지 않았다.

## 결함 수용 및 수정 계획 (구현 전 제안)
| ID | 분류/수용 | 실제 근거 | 수정 및 완료 조건 |
|---|---|---|---|
| QA02-F01 | HIGH, 수용, CORE-09 DB 연계 차단 | operation_store.py submit_with_retry 507–540, _execute_cycle 542–635: 정상 반환 후 캐시 저장, 제어 예외 또는 BaseException 시 진행 결과 누락. database.py _run 194–221: last_result 저장 후 fatal 전파. I15–18 재현. | 기존 결과 타입/제어 유틸 활용, 단계별 최신 결과·ID·시도 이력 보존, 현재 호출에서 갱신된 last_result만 사용. 일반 제어 오류는 결과로, KeyboardInterrupt 등은 증거 보존 후 재전파. 기존 예산/자동 쓰기 제한 유지. 재호출 및 종료 오류 복합 시험, 독립 재검증 필수. |
| QA02-F02 | MEDIUM, 수용, 직접 비차단 | _execute_cycle 617–645: 새 불확실성에서 prior만 reset, 지역 obs/reconciled 잔류. event_log.py db_cycle/work_view가 그대로 표시. I04 재현. | 최신 대사 상태 초기화, 이전 이력은 attempts에 유지. 한국어 중복 문구 수정. 최종 UNKNOWN은 미확인 표시, 실제 JSONL 및 반복 대사·중단·예산 시험. F01과 동일 수정 범위. |
| QA02-F03 | MEDIUM 설계 문제, 수용, 복구 연계 전 필수 | backup.py _snapshot, BackupSnapshot.verify, _create_snapshot: 물리적 일치·FK 등 검사 성공해도 감사 증거 누락 탐지 못함. operation_store.py _row는 해당 증거 불일치 검출. I08 재현. | 물리 복사 검증과 복구 적합성 판정 구분. 기존 registry/audit 검증 재사용, 정상 no-op 및 과거 이력과 최신 상태 구분. 합성 최소 불변조건만 적용, 실제 업무 의미는 DATA 전 확정 금지. 손상 사본 보존 가능하되 정상 복구 후보로 승인 금지. QA-03 전 검증. |

개발 측 제안: F01/F02 동시 수정, F03도 범위를 최소화하여 같은 수정 주기에 처리하고 한 번의 제한적 독립 재검증 요청. F03이 예상보다 큰 구조 변경을 요구하면 별도 후속 항목으로 분리하되 복구 적합성 판정 및 QA-03 이전 차단을 유지. 사용자 승인 대기. 전면 재설계·범용 상태 머신·신규 보안 프레임워크 추가 금지. 기존 403개 및 관련 독립 시험 유지. 수정 완료/독립검증 완료 아님.

## 자체 재현 (이번 실행)
- Linux Python 3.13.5, root 실행 환경. 감사팀 일반 사용자 실행과 구분. 정확히 감사 인계 ZIP을 새 임시 경로에 추출하고 별도 감사 원본 테스트 사용. 운영 DB/CompanyData/API/인증 접근 없음.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 403/403 PASS, 6.604s.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python ../QA02/test_qa02_independent.py`: 12/18 PASS, 6 FAIL (I04, I08, I15–18), 2.539s, 오류/skip 없음. 감사 결과와 일치. 원본 시험 변경 없음.
- 이번에 이전 QA01 독립 테스트 및 설치 시험, Windows, M04 실제 경로는 재실행하지 않았다. 감사 보고서의 해당 결과와 자체 재현을 구분. 최신 PC 전체/Git/문서 반영 미확인.

## 기술부채 및 검증 게이트
- T01/T05: 실행기 중복 상태 관리 축소 및 status/cleanup/log 분리 소비. F01/F02의 직접 수정에 필요한 범위만 변경, CORE-09에서 registry/Run 중심 정리.
- T02: 확인된 미반영 REGISTERED 종료/폐기/재계획은 CORE-09, UNKNOWN/미종료 정리 금지 유지. 진단 백업 정책 변경 별도 승인.
- T03: 반복 스캔/hash는 실제 규모 성능 검증 후 개선. 운영 성능 결함 확정 아님. T04: 전용 경로/공용 계정 잠금 및 자동 manifest, 문서/검증 도구 간소화. 기존 안전성 계약 무단 완화 금지.
- R01 현재 파일 경쟁 부분 해결, 영속 번호/claim 복구 CORE-09 완료 전. R02 사건 dedup CORE-09. R03 HIGH 경로 교체 후 파일 생성 자체 미해결, 실제 저장 경로 연결 전 해결 또는 승인된 동등 경계 근거. R04 프로세스 내 동일 실행 guard 확인, CORE-09/Adapter 실제 연계 필요.
- D02 운영 DB 경로 DATA-04/운영 전; D03 공통 attach/재시작 CORE-09; D07 최신 Windows 신규 설치 QA-03/운영 전. 기존 V01~06/V07-B, CAN01~16, DATA-01~04 유지.
- CORE-09 상세 설계·합성 시험 설계 가능, F01 독립 재검증 전 DB 결과 소비 통합 구현 금지. QA-02 종결 보류. 기존 프로그램 이관 금지, 운영 DB 생성/접근/변경·실제 데이터·외부 API 변경·배포 별도 검증 및 승인 전 금지.
