# QA-04-R2 WINFIX 제한 이행 확인 요청

기존 QA-04-R2 CONDITIONAL_PASS의 수집 활성화 조건 중 Windows native 경계 실패에 대한 수정 및 증거만 제한적으로 확인한다. 전체 CORE 및 DATA-02 반복 감사 요청이 아니다. 독립 감사자가 필요한 추가 시험과 판정을 결정한다.

- 대상: `scripts/prepare_data02.py`의 `windows_parent_guard`, `tests/unit/test_data02_windows_guard.py`, `docs/qa/QA04_R2/windows_boundary_winfix_probe.py`.
- R2 → WINFIX 수정 diff: `docs/qa/QA04_R2_WINFIX.diff`. 기존 감사 원본 및 CORE 제품 소스 무변경. 후보 SHA256: `c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d`.
- 개발 측 Linux 78/78 PASS, 사용자 제출 Windows 78/78 PASS (25.573초). Windows native 수정 후보 probe 정상, 세 경계 차단 true, 기존 DATA 7개/CORE 경계 3개 해시 일치 및 후보 소스 일치. 원문 요약 `QA04_R2_WINFIX_WINDOWS_SUMMARY.txt`. 원본 감사 시험의 대체 판정은 감사자가 결정한다.
- 확인 요청: 한 인자 변경의 적합성, 보호 전후 대조와 Windows 경계 증거의 충분성, 기존 수집 잠금 및 10회 제한의 유지, 남은 수집 활성화 조건. 실제 API/운영 DB/CompanyData/인증정보 접근 금지.
- 운영자 비공유·비동기화 및 신뢰된 경계 확인, 별도 사용자 승인 및 활성화 변경 해시 확인은 아직 남아 있다. F08 해결 전 --local-review 금지, EXPORT_ENABLED=False 유지. 실제 수집 승인 또는 외부 반출 승인으로 해석하지 않는다. 기존 F08 및 반출 위험 별도 관리.
