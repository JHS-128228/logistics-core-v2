# DATA-02C Mapping R3 읽기 활성화

- 사용자 실제 자료 로컬 읽기 승인(2026-12-02). 추가 API 호출, DB 변경, 외부 반출 금지.
- 기존 독립 재검증 PASS 및 Windows native 합성 검증 PASS 유지. R3 잠금 기준 제품 해시: c4616bb0a3069ac0aa5b5d40528c027c482607a59c9686bd5b3e4c6bad22dbaf. 활성화 해시: 86985956884fc94d06d722b90cf927e8a19b4c2179556de0ff323e674871cc26. 한 줄 변경 외 동일.
- Linux 격리 프로젝트, Python 3.13.5: 감사 기준 26/26 일치, 활성화 기준 26/26 일치, plan enabled=true, 필수 옵션 없음/누락 시 차단. 폐기용 소스 변조 차단 및 복원 후 정상. 전체 회귀 및 독립 재검증 미재실행. 사용자 PC 적용/실제 입력 호환 미확인.

## 사용자 PC 실행

```cmd
python -B -X utf8 docs\qa\data02_mapping_activation_hash_check.py && python -B -X utf8 scripts\data02_mapping_probe.py --confirm-private-storage --allow-products-read --confirm-inputs-static
```

첫 결과 DATA02_MAPPING_ACTIVATION_HASH_OK, 다음 결과 DATA02_MAPPING_PROBE_OK가 정상 완료 기준. 해시 실패 시 && 뒤 실행되지 않는다. 입력은 정적·비공유·비동기화 상태 유지. BLOCKED 발생 시 단계만 확인하고 원본/권한/sidecar를 임의 변경하지 않는다. 실제 출력에 업무 집계가 포함될 수 있으므로 외부 반출 금지 조건을 유지하며, 별도 사용자 승인 없이 집계 결과도 공유하지 않는다. 보고서·원본·합성 ZIP 생성 없음.
