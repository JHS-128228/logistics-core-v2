# 시험 결과 및 재현

| 실행 | 결과 |
|---|---|
| active_suite.txt | 165개 중 164 정상, 1 기존 잠금 전제 실패 |
| locked_suite.txt | 165/165 (프로세스 내부 복구 스위치 False) |
| prior_suite.txt | 41/41 (Q/R16, M17, S8; 기존 진단 포함) |
| new_suite.txt | T01~T06 통과, T07 하위 5개 실패 |
| baseline_T07_S08.txt | R1 T07 하위5, S08 하위2 실패 |
| list_parent_R1.txt / list_parent_R2.txt | 합성 목록 비교 진단, 기존 결함 확인 |
| hash_check.txt / plan.txt / lock_check.txt | 해시25 일치, 잠금 계획, 실제 읽기 승인 차단 |

T01 3route 생략/정수/문자열/앞자리0/20자리 정규화.
T02 3route null/논리값/0/음수/소수/비정상 문자열/초과 길이/자료형/타 ID 등 18종, 거부 응답 전체 집계 영향 확인.
T03 유효 상세와 잘못된 부재 근거 혼재, 양순서.
T04 잘못된 코드와 반복 거부 상세의 집계 및 민감값 차단.
T05 목록 미관측/복수 원상품 문맥일 때 채널 echo로 대체 금지.
T06 정상 목록 부모 생략/일치/타 유효값 대조.
T07 명시적 비정상 목록 부모 하위5 실패(F18).
일부 추가 시험은 과거 독립 합성 fixture 생성 함수 재사용, 기대 상태/값/경계 조건 독립 정의. 거부 응답 전체 출력 비교는 응답 제외 대조군(기존 함수 출력)과 고정 기대 상태를 함께 사용, 개발 시험 기대값 직접 채택하지 않음.

재현: 제출 ZIP의 소스/시험/문서만 새 임시 경로 PROJECT에 추출. 실제 운영 저장소 옆에서 실행 금지. 이 패키지 AUDIT 절대 경로를 지정.
Linux shell:
```
cd "$PROJECT"
export PYTHONPATH="$PROJECT/src:$PROJECT/scripts:$PROJECT/tests/unit:$AUDIT/replay_source:$AUDIT"
python -B "$AUDIT/run_audit.py" active
python -B "$AUDIT/run_audit.py" locked
python -B "$AUDIT/run_audit.py" prior "$AUDIT/replay_source"
python -B "$AUDIT/run_audit.py" new "$AUDIT"
```
R1 같은 방식으로 격리 추출 후 PYTHONPATH 변경, 다음 원본 시험을 재현:
```
python -B -m unittest -v test_mapping_r2_independent.MappingR2Independent.test_T07_malformed_list_parent_not_valid_identity_evidence test_mapping_r1_independent.MappingR1Independent.test_S08_explicit_malformed_echo_not_equivalent_to_absence
```
Windows 실행은 제출 요약 평가만. 실제 운영 자료, API, DB 쓰기, 원본 반출 미수행.
