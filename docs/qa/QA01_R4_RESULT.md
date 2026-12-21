# QA-01-R4 통합 검증 기록
기준일 2026-11-30. 기존 감사 원본 SHA-256 95cb5592c305bba66883ee90b8b72b9f1195c28080af616058599d45e47baf1d 및 R1/R2/R3 제공 패치 재구성. 기록된 패치 전후 해시 전부 일치. 실제 PC 전체/Git 미확인.

- 사용자 Windows R3: Ran 236 tests in 12.450s / OK. 개별 결과 및 환경은 기존 사용자 보고 범위.
- Linux Python 3.13.5: `PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_core_*.py' -v`: 236 PASS, 0 FAIL/ERROR/SKIP (0.376s).
- 감사 원본 테스트 무변경 재실행: `PYTHONPATH=src python -m unittest discover -s <감사 테스트 디렉터리> -p test_qa01_independent.py -v`: 38개, 34 PASS, 4 FAIL, 0 ERROR/SKIP (0.079s). F01~07의 기존 재현 조건 해소, 새로운 독립 판정 아님.
- 남은 실패: test_F06_different_suffix_concurrent (R01), test_F16_log_duplicate_record (R02), test_F19_directory_swap_publish (R03), test_R14_cross_thread_nested_retry (R04). 기존 후속 게이트 변경 없음.
- `python scripts/qa01_r4_check.py`: 임시 CompanyData 모형 LIVE 연결, 원본 저장 양 채널 및 공통 로그 연계 probe PASS. 22개 기존 Python 소스/테스트/스크립트 및 pyproject 해시 대조. 운영 환경 접근 없음. 신규 검사 스크립트 자체는 해시 목록에서 제외(최종 안전 ZIP 해시로 고정). 동일 명령 Windows에서 실행 필요. 이 검사는 기존 테스트를 대체하지 않으며 실제 운영 경로 재검증도 아니다.
- D08 현재 기준 문서 명확화: ARCHITECTURE, DATA_HANDLING. 과거 기록은 최신 NEW_ENGINE_SCOPE에 종속. 신규 제품 코드/기존 테스트 변경 없음.
- CORE-06 선행 계약은 별도 검토안이며 사용자 승인/독립 검토 전 확정하지 않는다. 신규 DB I/O 미구현. 깨끗한 설치 및 지원 범위 검증은 D07 대기. 실제 데이터 자료 요청 게이트 유지.
- 다음: Windows `R4_INTEGRATION_VERIFIED` 확인, 최신 안전 소스 ZIP 확보 및 SHA-256 고정, 선행 계약 승인/독립 검토, R5 독립 재검증. CORE-06 착수 차단 유지.

## 2026-11-30 — QA-01-R4 Windows 통합 검증 완료
- 사용자 제공 실행: `python scripts\qa01_r4_check.py`, Windows Python 3.12.10, `R4_INTEGRATION_VERIFIED`, `source_match=true`, `source_files_checked=22`. 검사 대상 22개만 기준 해시와 일치하며 전체 PC ZIP/Git 동일성은 아직 미확인.
- 양 채널 합성 raw: stored/collision_blocked/retry_verified/cleanup 모두 true; 경로 UTF-16 단위 naver 158, coupang 160. 로그: work_view/raw_reference/collision_blocked/retry_verified/sequence_verified/uncertain_append_blocked/cleanup 모두 true; 경로 138.
- 사용자 출력 기준 API 호출, 운영 DB 접근, 운영 CompanyData 접근 각각 0. 기존 Windows 236 PASS(12.450s)와 함께 R4 PC 통합 확인 통과. 실제 운영 데이터 및 전체 ACL/경합 검증은 아님.
- 이번 갱신은 R4 제공 문서를 기반으로 사용자 실행 결과만 추가. 제품 코드/테스트 변경 및 추가 테스트 실행 없음. PC 문서 반영 미확인.
- R5 준비: 최신 안전 ZIP 및 SHA-256 확정, 깨끗한 설치 검증(D07), CORE-06 선행 계약 사용자 검토 및 독립 검토. F01~F07 개발 측 수정 검증 완료, R01~R04 기존 재현 실패와 단계별 차단 유지. 독립감사 FAIL은 독립 재검증 판정 전까지 유지, CORE-06 구현 착수 차단.
