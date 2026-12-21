# QA-04-R2 Windows native guard 수정 후보 (WINFIX)

## 관측과 범위
사용자 진단: `PARENT_RENAME_NOT_BLOCKED`. 파일 교체/쓰기 방어 미실행. 실제 운영 데이터 피해나 유출 관측 없음. 감사자의 원본 시험과 판정은 수정하지 않는다.

## 수정
`windows_parent_guard`: 0x80 → 0x80 | 0x01. 메타데이터만 요청하는 핸들은 공유 접근 차단을 보장하지 않으므로 목록 읽기 권한 추가. `FILE_SHARE_DELETE` 제외, OPEN_EXISTING 및 reparse 방어 유지. 일반 rename/delete 방어 후보이며 실제 Windows 확인이 필요하다. 부모 체인 모든 경로에 해당 권한이 없으면 실패 차단하며 ACL을 변경하지 않는다.
- 기존 소스 SHA256: `a1917a5421f688967f0e380d38cb33df627217afbe3bbee1828a22f7683d0374`
- 후보 소스 SHA256: `c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d`
- API routes/호출 상한/수집·반출 잠금/CORE 제품 소스/기존 테스트 불변.

## 시험
Linux Python 3.13.5, nobody: 기존 75 + 신규 Win32 모의 계약 3 = 78/78 PASS. 독립 원본 20/20, R1 9 OK/1 ERROR(B07), R2 9 OK/1 FAIL(C09 기존 F08). 모의 시험은 Windows 커널 동작을 검증하지 않는다. 신규 개발 probe Linux WINDOWS_REQUIRED, 실제 Windows 미실시. 전체 CORE 회귀 미실시. 원본 해시 8/8, CORE 17/17 일치. 상세 실행 로그 별첨.

## Windows 확인 명령 (프로젝트 루트 및 기존 venv)
```cmd
python -X utf8 -m unittest discover -s tests\unit -p "test_data0*.py" -v
python -X utf8 docs\qa\QA04_R2\windows_boundary_winfix_probe.py
```
목표 78 tests OK 및 WINDOWS_WINFIX_PROBE_OK, baseline_files_checked=8, unchanged_audited_files=7, core_boundary_files=3, parent_rename_blocked/file_replacement_blocked/file_write_blocked=true, live_calls=0, export_created=false. 신규 probe는 수정 후보용 개발 검증이며 독립 감사 완료 아님. 정상 출력이라도 감사자에게 이 변경 및 native 증거의 제한 이행 확인 요청. 저장소 비공유·비동기화 확인 및 사용자 승인 별도. 실패 시 stage/code만 전달. 원본 probe/진단은 구 해시 대상이며 변경하지 않음.

## 잔존 위험
F08, ZIP 발행 경합, 재식별, 실제 스키마 및 인증 미검증. 양쪽 잠금 유지. 관리자 실행 또는 권한 변경 금지. 원본 및 개인정보 외부 전달 금지.
