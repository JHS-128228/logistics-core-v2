# Windows 실행 증거 — 사용자 제공 CMD 출력

2026-11-30, Windows Python 3.12.10. 아래는 사용자가 채팅으로 전달한 출력이며 독립 감사자의 직접 실행 결과가 아니다. 회귀 테스트 실행 명령의 원문은 이번 메시지에 포함되지 않았으며, 안내된 명령은 `python -m unittest discover -s tests/unit -p "test_core_*.py" -v`이다. Git 커밋 및 전체 ZIP 해시 미확인. 사용자 PC 경로의 계정명은 제외했다.

```text
Ran 254 tests in 13.160s

OK

python scripts\qa01_f08_f09_check.py
{
  "status": "F08_F09_INTEGRATION_VERIFIED",
  "python": "3.12.10",
  "source_match": true,
  "api_calls": 0,
  "operating_db_access": 0,
  "operating_companydata_access": 0,
  "source_files_checked": 25,
  "raw": [
    {
      "channel": "naver",
      "stored": true,
      "collision_blocked": true,
      "retry_verified": true,
      "cleanup": true,
      "path_utf16_units": 163
    },
    {
      "channel": "coupang",
      "stored": true,
      "collision_blocked": true,
      "retry_verified": true,
      "cleanup": true,
      "path_utf16_units": 165
    }
  ],
  "log": {
    "work_view": true,
    "raw_reference": true,
    "collision_blocked": true,
    "retry_verified": true,
    "sequence_verified": true,
    "path_utf16_units": 143,
    "uncertain_append_blocked": true,
    "cleanup": true
  }
}
```
