# DATA-02C Mapping R4 실제 수정본 분석 활성화
- 사용자 승인: 지정 입력 및 기존 Windows 경계 조건 재확인, 읽기 전용 재실행 승인. --modified-tabular-inputs 필수, 추가 API 호출/DB 변경/외부 반출 금지.
- R4 독립감사 VERDICT.md의 조건 적용. 감사 manifest와 R4 기준 후보6/의존4/CORE17=27개 해시를 대조하고 기존 제공 ZIP에서 동일 바이트 확보. 제품 변경은 scripts/data02_mapping_probe.py의 MAPPING_ENABLED = False → True 한 줄뿐. 새 SHA256: 3f460b4b33fe34ccc7a186bcc5584d5753cdb7e91d80343afcadedc881928732. 기존 R3/R4 잠금 상태 해시를 활성화 검사에 사용하지 않는다.
- 격리된 소스만 이용해 활성화 해시 27/27 정상, 소스 변조 시 BLOCKED(종료2), --plan enabled=true, 필수 승인 옵션 누락 시 APPROVAL BLOCKED(종료2) 확인. 전체 매핑/CORE 시험 재실행 및 독립감사 반복 없음. 실제 운영 자료 접근/호출/DB 쓰기 없음. 사용자 PC 적용 및 실제 재실행 미확인.
- 실행(CMD): `python -B -X utf8 docs\qa\data02_mapping_r4_activation_hash_check.py && python -B -X utf8 scripts\data02_mapping_probe.py --confirm-private-storage --allow-products-read --confirm-inputs-static --modified-tabular-inputs`
- DATA02_MAPPING_R4_ACTIVATION_HASH_OK 후 DATA02_MAPPING_PROBE_OK, tabular_identity_policy=MODIFIED_INPUTS_CODE_ONLY 확인. 표 master_code/api_context/option_code_master/option_id_code_candidate는 빈 집계, 표 식별 관계 수 0, live_calls=0, db_writes=0, export_created=false, report_written=false, mapping_finalized=false. 옵션 누락 결과 사용 금지. BLOCKED 시 단계만 확인. 입력 분석 중 변경 금지.
- 수정본 코드 단독 대조는 행 기준이고 원본 진실성/상품별 관계/전수 매핑은 증명하지 않는다. 실제 출력도 외부 반출 금지 승인 범위이며 별도 승인 전 공유 금지. F08/F12 및 기존 반출 제한 유지. 다음: 실제 재실행 결과 확인 후 DATA-02D 및 신규 ProductsDB 설계(별도 승인).
