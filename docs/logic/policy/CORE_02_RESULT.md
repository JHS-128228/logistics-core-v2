# CORE-02 구현 결과

- 기준일 2026-11-30. 사용자 승인된 CORE-02 명세에 따른 순수 함수 구현.
- 신규 파일: src/logistics_core/identifiers.py, tests/unit/test_core_identifiers.py. 기존 CORE-01 소스/테스트 및 __init__.py, pyproject.toml 변경 없음.
- 실행: Linux Python 3.13.5, 신규 27 + 기존 52 = 79 PASS. 상세 실행 로그 별첨. Windows 및 독립검증 대기.
- 표시 방향은 업무코드와 상세 추적코드를 구분(후속 GUI/로그 설계 제안). 실제 코드에서는 문자열 계층 생성 및 파싱만 구현.

## 사용 계약

```python
from datetime import date
from logistics_core.identifiers import (
    WorkKind, make_account_code, make_session_code, make_work_code,
    make_execution_code, make_request_code, make_attempt_code, parse_identifier,
)
account = make_account_code('NV', 1)
session = make_session_code(account, date(2026, 11, 30))
work = make_work_code(session, WorkKind.P, 1)
execution = make_execution_code(work, 2)
request = make_request_code(execution, 1)
code = make_attempt_code(request, 1)
assert code == 'NV01-20261130-P01-E02-REQ001-A01'
assert parse_identifier(code).execution_no == 2
```

날짜와 회차는 반드시 호출자가 지정한다. 잘못된 타입/형식/부모 단계는 ValueError. 동일 입력은 항상 동일 출력이며 실제 번호를 할당하지 않는다. 예제의 코드는 합성값이다.

## 보류 및 한계

- DB 고유 제약, 영속 회차 배정, 충돌 검증, 계정 권한, 인증 갱신 추적 구분은 후속 단계.
- Python 정수 문자열 변환 한계 및 OS 경로 길이 등은 이 모듈이 무제한임을 보장하지 않는다.
- 외부 식별자/실제 주문/ProductsDB/운영 DB/인증정보 접근 없음. V01~V07 자료 요청·검증 선행 조건 유지.
- 사용자 PC 최신 Git 커밋/후속 로컬 변경/패치 적용 미확인.
