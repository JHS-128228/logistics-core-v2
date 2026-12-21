# Mapping R3 현지 읽기 경계 점검

R3 감사 판정의 실행 선행 조건 중 Windows 네이티브 읽기 경계 및 의존성 확인을 위한 진단 도구. 실제 자료의 승인/잠금 해제가 아니다.

CMD (프로젝트 루트, 기존 .venv):

```cmd
python -B -X utf8 docs\qa\data02_mapping_windows_preflight.py
```

성공: DATA02_MAPPING_WINDOWS_PREFLIGHT_OK. 실패: BLOCKED 및 고정 stage(오류 원문/경로 출력 없음). Windows가 아니면 WINDOWS_REQUIRED. Temp 또는 ACL 경계가 차단되면 권한을 완화하거나 관리자 실행으로 우회하지 말고 상태만 전달한다. Temp의 합성 파일만 생성·수정·삭제하며 CompanyData, 인증정보, 실제 데이터, 기존 운영 DB와 API는 접근하지 않는다. `operating_db_writes=0`은 운영 DB 쓰기만 뜻한다(합성 메모리 DB는 생성한다).

Linux Python 3.13.5: 합성 parser 검사, 접근 거부 분류 검사, 감사 해시 26/26, 비Windows 차단 확인. Native Windows 동작은 아직 미실행. 실제 입력 ACL/링크/sidecar 및 실제 파일 호환성은 이후 확인 대상. 기존 제품 코드와 잠금 변경 없음. 독립 재감사 미실시.
