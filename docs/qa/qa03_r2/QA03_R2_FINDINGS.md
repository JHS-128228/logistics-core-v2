# QA-03-R2 결함 등록부

| ID | 심각도 | 상태 | 판단 근거 | 차단 여부 |
|---|---|---|---|---|
| QA03-F01 | HIGH | VERIFIED 유지 | K07/L01 통과, 손상 삭제 방지 및 정상 정리 유지 | 해제 유지 |
| QA03-F02 | HIGH | VERIFIED 유지 | K09/L03/L04/M05 통과, 정상 중단 뒤 기존 원본 보존 | 해제 유지 |
| QA03-F03 | MEDIUM | VERIFIED 유지 | K10/L05/L06 통과, 미등록 API 요청 및 로그 대사 차단 | 해제 유지 |
| QA03-F04 | MEDIUM | FIXED_UNVERIFIED → VERIFIED | L07, M01~M06 통과; R1 비교 M01/M02/M04 실패 | 해제 |

## F04 상세
- 위치: workflow_recovery.py 59~90 `_HISTORY_INTEGRITY_ERRORS`, `_hold_confirmed_integrity`, `_validate_history`; workflow_runtime.py `_ManagedStore._command` 173~178, `WorkflowRuntime.history` 361~387(특히 379~384), `backup` 421~432, `cleanup` 434~443; 기존 workflow_store.py 117~119 `_guard`, workflow_artifacts.py 145~157 `_run`.
- 원인: R1에서 전체 이력 불일치의 반환 결과가 신규 쓰기를 막는 공통 hold에 연결되지 않았다.
- 재현: 합성 workflow에서 감사 행 삭제/변조 또는 dispatch 누락 → history/cleanup에서 확정 불일치 반환 → 동일/다른 계정 신규 요청 예약 또는 신규 증거 기록. 별도 COMMIT ACK 유실 후 임시 read-only history에서도 검증.
- 기대: 확정 손상은 현재 소유 scope 전체 쓰기 제한; 기존 DB/파일 보존; 저장 확정 evidence 읽기 유지(안전한 해당 경로만); 정상 미완료/실패/일시적 history 오류는 손상으로 오인하지 않음.
- 실제: L07 및 M01~06 통과. R1 비교 M01 신규 타계정 예약 허용, M02 임시 store hold 미전파, M04 손상 후 미확정 원본 쓰기 허용. R2 모두 차단. M04 DB 행/원본·로그 bytes 동일, 기존 증거 회수. M03 명령 충돌 후 정상 처리, M05 정상 FAILED 후 늦은 응답 저장 및 재개, M06 일시 조회 실패 후 정상 업무 성공.
- 업무 영향: 이전에는 확인된 손상 후에도 새 업무 intent가 기록될 수 있었다. 지금 수정된 경계에서 해소. 실제 외부 변경/손실을 실행하지 않았음.
- 권고: 추가 수정 없음. 향후 신규 integrity 오류 생산 지점 변경 시 오류코드 계약 시험 유지, 운영 전 재접속/복원/실제 증거 보존 검증.

## 신규 결함 및 잔존 위험
제한적 변경 영향 시험에서 추가 확인된 신규 구현 결함 없음. 기존 직접 호출 QA01 F06/F16/F19 시험 실패 유지(R01/R02/R03). R01/R02 관리형 경로 및 Adapter 연계, R03 실제 경로 전, R04 다중 앱 공유 제어, R05 Adapter에서 미응답/확정실패 종결, D02 DATA-04 운영 전, D03 실제 업무 복원·영속 복구, T01~T05 유지보수/비용, V/CAN/DATA 기존 검증 일정. 별도 유보 위험과 구현 결함을 혼합하지 않음. D01 현행 정책 승인/기술 일치로 종결, D07 Windows 제출 증거 충분 및 Linux 직접 설치 완료. 운영 게이트 유지.
