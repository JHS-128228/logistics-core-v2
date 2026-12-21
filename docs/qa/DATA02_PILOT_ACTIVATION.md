# DATA-02 최초 단일 pilot 수집 활성화

## 승인 및 범위
- 2026-12-01 사용자 명시 승인: CompanyData 및 인증파일과 상위 저장 경로의 신뢰 경계, 비공유·비동기화 조건 확인(사용자 진술); 채널별 최대 10회(인증 포함) 최초 단일 읽기 전용 수집 승인. 동시/자동 반복 및 확대 승인 없음.
- 독립 WINFIX PASS, QA-04 및 수집 CONDITIONAL_PASS, 반출 FAIL 유지. F01~F07 VERIFIED; F08 OPEN. 활성화는 WINFIX 판정에 명시된 잔여 조건의 개발 측 이행이며 새로운 독립 감사 판정이 아님.
- `LIVE_ENABLED=True`; `--local-review` 명시 차단; `EXPORT_ENABLED=False`, `--replay` 차단. 26개 route, PILOT_CALLS=10, preflight, 기존 오류 중단 및 원본 저장 계약 변경 없음. CORE/DB/운영 프로그램 변경 없음.
- 단일 실행 승인은 운영자 준수 조건이다. 영속적인 1회 토큰/프로세스 간 잠금은 이번 패치에 추가하지 않았다. 재실행/동시 실행 금지. 중단 또는 일부 실패도 재실행 승인이 아니다.

## 해시 및 시험
- WINFIX 기준 source SHA256: `c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d`
- 활성화 source SHA256: `f24262e74e82b09d57eb8882d5a13aa79fed1b0c52b649f55d73979e3bff4ead`
- 기준 manifest 실제 파일 9/9 일치, CORE 제품 17/17 일치. 기존 감사 manifest는 DATA_02_WINFIX_AUDITED_SHA256.json에 그대로 보존. 현재 manifest는 DATA_02_SOURCE_SHA256.json(10개). 기존 WINFIX probe는 기준 해시에 묶여 있어 활성화 후 재실행하면 해시 불일치가 정상이다.
- 기존 잠금 상태를 검증하는 개발 시험 2개의 설정만 명시적 False mock으로 변경; 기존 기대값 유지. 신규 활성화 시험 4개. Linux 82/82 PASS(기존 78+신규 4). 별도 독립 시험 및 CORE 전체 시험 재실행 없음. Windows 활성화 버전 실행 미확인.
- diff: DATA02_PILOT_ACTIVATION.diff, 로그: DATA02_PILOT_ACTIVATION_LINUX.txt.

## PC 적용 및 실행
1. WINFIX 원본 소스 SHA256 확인 및 Git/별도 안전한 기준본 보존(PC Git 상태 미확인). patch를 development에 해제.
2. `certutil -hashfile scripts\prepare_data02.py SHA256`으로 활성화 해시 확인. `python -X utf8 -m unittest discover -s tests\unit -p "test_data0*.py" -v` 82 tests OK 확인. `python -X utf8 scripts\prepare_data02.py --plan`으로 collection_enabled=true, export_enabled=false, initial_live_calls_per_channel=10, live_calls=0 확인. `--preflight` 결과 정상 확인.
3. 위 조건 충족 및 다른 수집 프로세스 없음 확인 후 다음 명령 **한 번만** 실행.

```cmd
python -X utf8 scripts\prepare_data02.py --collect --qa04-reviewed --allow-live-read --confirm-private-storage
```

- 정상/부분 종료: LOCAL_COLLECTION_STARTED 및 LOCAL_COLLECTION_ENDED_REVIEW_REQUIRED(전체 API 성공 의미 아님). BLOCKED 또는 중단 시 원본/부분 기록 보존, 임의 재시도 금지. 터미널의 상태 출력만 전달 가능; 원본 JSON, journal/index, 인증파일, 보고서는 외부 전달 금지. F08 처리 전 구조 보고서 실행 금지. 실제 API 결과와 권한/부하, D01/R01/R03 ZIP 미검증.
- 최초 pilot은 전체 26종 수집이 아니다. 실제 실행 0회(개발 측), Windows 활성화/사용자 PC 최신 전체 소스·Git·전체 감사 대상 ZIP 직접 미확인.
