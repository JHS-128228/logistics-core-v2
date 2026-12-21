# CORE-03A — 실제 운영 경로 연결 필수 게이트

기준일: 2026-11-30. 상태: Windows 디렉터리 준비 PASS(사용자 보고), LIVE 연결 구현 및 Linux 자체 테스트 PASS, Windows 연결 PASS(사용자 보고); CORE-03A 범위 완료. 사용자 요구에 따른 일정 변경: CORE-03 Windows PASS 이후, CORE-04 착수 이전. 기술 세부안은 아래 자료와 검증 결과로 확정한다.

## 1. 실제 연결의 범위
- 신규 공통 엔진의 명시적인 CompanyData 루트 및 신규 전용 입출력/로그/raw/백업 디렉터리만 대상으로 한다. 기존 쿠팡 및 네이버 프로그램은 유지한다. 기존 naver/output과 신규 logistics/outputs는 별개다.
- 경로 계산 성공, 실제 경로 메타데이터 검증, 권한 확인, 신규 영역 I/O 연결, 각 업무 모듈 통합, 운영 가동은 서로 다른 상태다. 현재 LIVE는 계산 전용이며 이 문서로 활성화되지 않는다.
- 운영 DB/인증 파일 생성, 수정, 삭제, 이동, API 호출, 기존 raw/로그/백업의 열람 또는 변경은 금지. ProductsDB와 신규 운영 DB의 존재/유형 확인만 허용하는 진단을 먼저 수행한다. DB 내용은 읽지 않는다.

## 2. 지금 요청할 자료 (고정 경로만, 내용 제외)
사용자 PC CMD에서 아래 읽기 전용 진단을 실행하고 결과만 공유한다. 절대경로 또는 고객/거래 식별값, 인증정보, 파일 목록/내용은 출력하지 않는다. PowerShell은 고정 후보 경로의 메타데이터만 확인한다. 누락은 자동 생성하지 않는다.

```cmd
cd /d "%USERPROFILE%\development\logistics_core_project"
.venv\Scripts\activate
python --version
powershell -NoProfile -Command "$r=Join-Path $env:USERPROFILE 'development\CompanyData'; $items=@('.','database','database\ProductsDB.db','database\LogisticsOperations.db','data','data\naver','data\naver\raw','data\naver\raw\logistics_core','data\naver\output','data\coupang','data\coupang\raw','data\coupang\raw\logistics_core','data\logistics','data\logistics\inputs','data\logistics\outputs','data\logistics\logs','backup','backup\logistics'); foreach($p in $items){try{$i=Get-Item -LiteralPath (Join-Path $r $p) -Force -ErrorAction Stop; $t=if($i.PSIsContainer){'DIR'}else{'FILE'}; $l=($i.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0; Write-Output ($p+' : '+$t+' ; reparse='+$l)}catch{Write-Output ($p+' : '+$_.CategoryInfo.Category)}}"
```

이 결과는 경로 존재·유형·reparse 플래그의 초기 점검뿐이다. 루트의 모든 상위 경로, 링크 체인, 접근 권한, 쓰기/파일명 길이는 별도 로컬 검증 대상이다. 사용자 루트가 다르면 명시적 실제 루트를 사용한다. 최신 PC 경로 코드가 제공 패치와 다르면 해당 소스만 추가 요청한다.

## 3. CORE-03A 종료 조건 (모두 충족)
1. 사용자 PC에서 명시 루트와 신규 전용 경로 확정, 기존 경로와 충돌 없음 확인. 예상 유형과 실제 유형 및 누락을 구분한다. 신규 운영 DB 미생성은 이 단계 실패 조건이 아니다.
2. 루트 및 상위/하위 링크·junction, 경계 이탈, 실제 Windows ACL/접근 가능성, 대표 파일 경로 길이를 확인하고 미해결 위험이 있으면 차단한다.
3. 신규 디렉터리 생성/검증 파일 쓰기가 필요한 경우 범위와 명령을 사전 제시하고 사용자 승인 후 수행한다. 기존 파일 변경 금지. 신규 전용 영역에만 고유한 합성 검증 파일 생성·읽기·삭제를 검증하며 기존 파일을 덮어쓰지 않는다. 실패 시 해당 경로 차단.
4. 확인된 루트 및 신규 전용 영역에 대한 명시적 LIVE 연결 구현과 Windows 테스트. TEST/운영 격리, 기존 경로 무변경, 운영 DB/인증 파일 무접근 및 오류 시 자동 대체 금지 확인. 경로 검사가 모든 I/O 경합을 보장하지 않으므로 후속 저장 계층에서도 경계 재검증한다.
5. 실제 로컬 결과 및 테스트, 사용자 승인 범위, 남은 위험을 PROJECT_STATUS.md에 기록. CORE-03A PASS 전 CORE-04 착수 금지. 날짜만 경과했다고 통과 처리하지 않는다.

## 4. 후속 단계별 실제 사용 마감점
| 단계 | 필수 검증 | 제한 |
|---|---|---|
| CORE-04 | 승인된 신규 raw 경로에서 합성 JSON 저장/충돌/길이/실패 복구 검증 | 실제 주문/API 없음 |
| CORE-05 | 승인된 신규 logs 경로에서 합성 로그 저장 및 민감정보 제외 검증 | 운영 로그 읽지 않음 |
| QA-01 | CORE-01~05 및 CORE-03A 연결 정책 통합 독립검증 | 합성 자료만 전달 |
| CORE-06 | 신규 DB 경로 계약 및 격리 SQLite 연결 검증 | 실제 신규 운영 DB 생성은 확정 스키마 및 승인 후 |
| CORE-08 | 승인된 신규 백업 경로에서 합성 DB 백업 검증 | 실제 운영 DB 백업/복원은 별도 승인 |
| 상품 매핑 착수 전 | ProductsDB DDL/제약 및 읽기 전용 연결 검증 | 실제 DB 업로드 금지, V02/V07-B 미해소 시 구현 차단 |
| 실제 API/운영 가동 전 | 인증/계정 경로, 운영 스키마, 잠금, 권한, 보존정책 및 외부 의존성 검증 | 신규 엔진 자체 가동에 대한 별도 승인 |

V07-A가 PASS여도 V07-B 또는 V01~V06 전체가 해소된 것은 아니다. 기존 프로그램 운영 전환·DB 이관·프로그램 통합은 개발 범위에서 제외한다. 신규 전용 경로 연결만 수행한다.

## 5. 초기 진단 확인 후 신규 디렉터리 준비 (2026-11-30)
사용자 제공 Python 3.12.10 및 고정 경로 메타데이터를 확인했다. 신규 디렉터리는 모두 미존재, 기존 확인 항목 reparse=False. 실제 권한/상위 경로/대표 파일 저장 및 LIVE 연결은 미검증이다. 기존 경로 설정 파일을 대조한 결과 신규 전용 경로와 직접 충돌하지 않는다.

프로젝트 루트 CMD에서 아래 명령을 실행한다. 첫 명령은 읽기 전용이며 READY가 나올 때만 두 번째 명령을 실행한다. 두 번째 명령의 --apply는 제시된 신규 폴더 및 합성 파일 I/O 작업에 대한 명시적 승인이다. 다른 신규 엔진 프로세스는 실행하지 않은 상태에서 수행한다.

```cmd
python scripts\core03a_prepare_paths.py --root "%USERPROFILE%\development\CompanyData"
python scripts\core03a_prepare_paths.py --root "%USERPROFILE%\development\CompanyData" --apply
```

PATHS_PREPARED 결과(17개 생성, 14개 I/O 검증, raw 계층 2개 검증)를 확인한 후 LIVE 경로 연결 구현을 진행한다. BLOCKED 또는 부분 생성 상태는 출력 결과 확인 전 재시도하지 않는다. 합성 파일 삭제 후 빈 신규 폴더는 유지한다. 실제 ACL 목록을 수집하지 않고 현재 사용자 권한에서 파일 생성/읽기/삭제 가능성을 확인한다. 이 검증은 미래의 모든 파일명과 경합 안전을 보장하지 않는다. 이 도구는 운영 DB 내용, 인증정보, 기존 운영 데이터 및 API에 접근하지 않는다. 이 작업만으로 CORE-03A PASS가 되지 않는다.

## 6. 신규 엔진 독립 사용 확정
`NEW_ENGINE_SCOPE.md`를 우선 적용한다. 기존 쿠팡의 CompanyData 이전 이후 정상 작동은 사용자 보고 사항이다. 기존 프로그램 또는 DB의 전환, 이관, 변환, 마이그레이션은 이 단계와 후속 일정에 포함하지 않는다. 준비 도구 실행 범위는 변경하지 않는다.


## 7. 준비 성공 및 명시적 연결 구현
사용자 Windows 결과 PATHS_PREPARED, 생성 17개, I/O 검증 14개, nested raw 2개, 대표 136 UTF-16 단위, API/DB reads/writes 0. 준비 스크립트 재실행 금지(기존 신규 디렉터리가 있으면 차단하는 도구).
`PathLayout.connect_live(root)`는 준비된 leaf 14개 및 모든 상위 경로의 메타데이터를 검증하며 해당 신규 영역만 검사 가능하게 한다. 기본 LIVE 생성은 계속 계산 전용이다. DB/인증/기존 경로 검사 및 파일 생성 금지. 현재 연결은 실제 저장 구현이 아니며, 이전 쓰기 검증은 사용자 보고로 별도 기록한다. 링크/경합/권한/길이의 I/O 시점 재검증은 해당 저장 모듈의 책임이다.

```cmd
python -m unittest discover -s tests/unit -p "test_core_*.py" -v
python scripts\core03a_check_connection.py --root "%USERPROFILE%\development\CompanyData"
```
121개 테스트 및 LIVE_PATHS_CONNECTED(14개) 기대. Windows 심볼릭 링크 권한에 의한 skip은 실제 사유 확인 후 판정. BLOCKED/실패 시 결과 확인 전 CORE-04 착수 금지. 독립검증은 CORE-01~05 후. 실제 DB 및 인증 접근 금지 유지.

## 8. Windows 종료 증거 (2026-11-30)
사용자 보고: Python 3.12.10, 121 tests / OK (0.985s); LIVE_PATHS_CONNECTED 14개, API 호출/DB 읽기/DB 쓰기/파일 생성 0. 앞선 준비 검증과 함께 신규 경로 연결 완료. 이 PASS는 현재 사용자 접근·대표 경로 및 메타데이터에 한정된다. 각 저장 모듈의 I/O·경합 검증과 실제 운영 가동 검증은 별도 완료 조건 유지. V07-B 미해소. CORE-04 설계 착수 가능.
