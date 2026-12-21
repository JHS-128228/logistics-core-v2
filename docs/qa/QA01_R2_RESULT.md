# QA-01-R2 개발 측 수정 결과 (F04)

- 기준: 감사 대상 logistics_core_project.zip 0.1.0, SHA-256 `95cb5592c305bba66883ee90b8b72b9f1195c28080af616058599d45e47baf1d`와 R1 제공 패치. Git/PC 별도 변경 미확인. R1 Windows 211개 PASS는 사용자 보고.
- F04 수용. F01~03 기존 R1 수정 유지. F05~07 미수정. 후속 R01~04 및 D01~09 기존 게이트 유지. 독립 판정 FAIL 유지, CORE-06 구현 차단.

## 변경
| 파일/함수 | 변경 전 | 변경 후 |
|---|---|---|
| raw_store.py save_response/operation, StorageResult | PUBLISH_UNCERTAIN 일반 FAILED; cleanup 오류가 최초 원인을 덮음 | PublicationState 3종, 기대 참조/해시/크기와 실제 저장 참조 구분. 정리 오류 및 남은 임시 파일 참조 분리. 정리 실패 미게시 작업 재시도 금지. |
| errors.py classify | 게시 불확실 전용 분류 없음 | PUBLISH_UNKNOWN → RECONCILE_STORAGE (로컬 작업), 외부 변경 및 DB 안전 정책 유지. |
| retry.py _run | 일반 실패 | RECONCILE_STORAGE → BLOCKED/PUBLISH_UNCERTAIN, 재실행 없음. DB_RETRY에서 해당 분류는 commit 확인 경로. |
| event_log.py record_attempt/storage | 일반 실패 또는 미게시처럼 보임 | 불확실 재시도 결과 BLOCKED; 기술 로그에서 publication_state, target_ref, expected_sha256, expected_byte_count, cleanup_error 구분. 확정 raw_ref는 미확인 후보와 분리. F05 업무용 원인/조치 개선은 R3. |
| test_core_qa01_r2.py | 없음 | 합성 파일 10개 시나리오. 기존 테스트 수정 없음. |

- NOT_PUBLISHED는 현재 호출의 게시 상태이지 기존 대상 파일이 없다는 뜻이 아니다. UNCERTAIN의 기대 해시는 실제 파일 검증 결과가 아니다. 실제 파일 대사는 후속 복구 단계에서 구현. 결과 불확실 시 자동 재게시/API 재호출 금지. 원래 OS 예외 메시지나 데이터 본문은 로그에 넣지 않는다. 기존 공개 함수 시그니처 유지, StorageResult에 필드 추가. 기술 로그 필드 추가. 임시 파일 경로는 결과 객체에만 반환(현재 기술 로그에는 정리 오류 코드만).
- 수정 전 정의한 신규 테스트는 새 enum 미존재로 import 오류(기능 계약 미구현). 수정 후 전체 통과. 감사 원본 파일은 수정하지 않음.

## 자체 검증
Linux Python 3.13.5, `PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 221/221 PASS, 실패/skip 0. 이전 기준 211개 PASS 확인.
`PYTHONPATH=src python -m unittest discover -s ../audit -p 'test_qa01_independent.py' -v`: 38개, 31 PASS/7 FAIL/0 ERROR/0 skip. F04/F20 통과, F03/F10 유지. 잔여 F12/F13/F14(F05/F06/F07), F06/F16/F19/R14(R01/R02/R03/R04). 별도 합성 임시 LIVE형 트리에서 기존 CORE-04 두 채널 및 CORE-05 probe 함수 실행 결과 통과. 실제 Windows 운영 경로를 검증한 것은 아님. 결과 파일 참조.

## 적용 및 다음 단계
Windows Python 3.12.10에서 R1 적용 상태에 R2 패치를 적용한 후 `python -m unittest discover -s tests/unit -p "test_core_*.py" -v` 예상 221개 PASS. 신규 실패 또는 skip 보고. 운영 경로 재실행 불필요(이번 결함은 폐기용 파일에서 재현). R3 F05~07 완료 후 Windows 통합 검증, CORE-06 선행 계약 확정 및 독립 재검증/사용자 결정. 개발 측 자체 테스트와 독립 재검증 구분. 실제 API/운영 DB/인증정보/실제 CompanyData 접근 없음. 원본 보존, 기존 신규 독립 사용 원칙 유지.
