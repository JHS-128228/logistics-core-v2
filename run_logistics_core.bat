@echo off
chcp 65001 >nul
setlocal EnableExtensions
title Logistics Core Practical — 직원 운영 워크스테이션

rem =============================================================
rem  Logistics Core Practical (Option C) Windows 실행기
rem  - 기본 실행(O10 안전 기본값): 읽기 전용 모드 (외부 API 쓰기 차단)
rem  - 실운영 쓰기 허용 실행     : run_logistics_core.bat --live
rem  - 읽기 전용 명시 실행       : run_logistics_core.bat --readonly
rem  - 이미 실행 중인 서버가 있을 경우 요청 모드와 일치할 때만 브라우저 오픈
rem =============================================================

cd /d "%~dp0"

rem --- 필요 시 아래 설정만 메모장으로 수정하세요 (상대경로 기준: 프로젝트 루트) ---
set "PORT=8765"
set "ALLOW_LIVE_WRITES=0"
set "DB_PATH=..\CompanyData\database\LogisticsOperations.db"
set "MASTER_DB=..\CompanyData\database\ProductsDB.db"
set "ENV_FILE=..\CompanyData\env\allenv.env"
set "CONFIG_FILE="

rem --- 실행 인자 처리 (--live: 실운영 쓰기 허용 / --readonly: 읽기 전용 강제) ---
if /I "%~1"=="--live" set "ALLOW_LIVE_WRITES=1"
if /I "%~1"=="--readonly" set "ALLOW_LIVE_WRITES=0"

rem --- Python 실행 파일 자동 탐색 (.venv 우선) ---
set "PY_EXE="
if exist ".venv\Scripts\python.exe" set "PY_EXE=%~dp0.venv\Scripts\python.exe"
if not defined PY_EXE if exist "venv\Scripts\python.exe" set "PY_EXE=%~dp0venv\Scripts\python.exe"
if not defined PY_EXE (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [오류] Python을 찾을 수 없습니다. .venv를 생성하거나 Python을 PATH에 등록하세요.
        pause
        exit /b 1
    )
    set "PY_EXE=python"
)

rem --- 이미 같은 포트에서 실행 중인지 확인 (F-08: 기존 서버 쓰기 모드 일치 검증, 비정상 응답 시 중단) ---
"%PY_EXE%" -c "import json,socket,sys,urllib.request; p=int(sys.argv[1]); want=(sys.argv[2]=='1'); s=socket.socket(); s.settimeout(0.5); r=s.connect_ex(('127.0.0.1',p)); s.close(); sys.exit(10) if r!=0 else None; op=urllib.request.build_opener(urllib.request.ProxyHandler({})); obj=json.loads(op.open(f'http://127.0.0.1:{p}/api/overview',timeout=2).read()); sys.exit(30) if not isinstance(obj,dict) or 'live_writes_enabled' not in obj else None; cur=bool(obj['live_writes_enabled']); sys.exit(0 if cur==want else (21 if cur else 22))" %PORT% %ALLOW_LIVE_WRITES%
set "PROBE_RC=%errorlevel%"
if "%PROBE_RC%"=="0" (
    echo [안내] 요청한 모드와 일치하는 Logistics Core가 이미 실행 중입니다. 브라우저를 엽니다: http://127.0.0.1:%PORT%
    start "" "http://127.0.0.1:%PORT%"
    timeout /t 2 /nobreak >nul
    exit /b 0
)
if "%PROBE_RC%"=="21" (
    echo [경고] 이미 실행 중인 서버^(포트 %PORT%^)는 [실운영 쓰기 허용] 모드입니다.
    echo        읽기 전용으로 전환하려면 기존 서버 창을 종료한 뒤 다시 실행하세요.
    pause
    exit /b 2
)
if "%PROBE_RC%"=="22" (
    echo [경고] 이미 실행 중인 서버^(포트 %PORT%^)는 [읽기 전용] 모드입니다.
    echo        실운영 쓰기 허용^(--live^)으로 전환하려면 기존 서버 창을 종료한 뒤 다시 실행하세요.
    pause
    exit /b 2
)
if not "%PROBE_RC%"=="10" (
    echo [경고] 포트 %PORT%가 이미 사용 중이거나 기존 서버 상태를 확인할 수 없습니다 ^(코드: %PROBE_RC%^).
    echo        기존 프로세스를 확인한 뒤 다시 실행하세요.
    pause
    exit /b 3
)

rem --- 상대경로 폴더/파일 존재 여부 확인 (없으면 프로젝트 내부 기본값 fallback) ---
if not exist "..\CompanyData\database" (
    if not exist "data" mkdir "data"
    set "DB_PATH=data\LogisticsOperations.db"
)
if defined MASTER_DB if not exist "%MASTER_DB%" set "MASTER_DB="
if defined ENV_FILE if not exist "%ENV_FILE%" set "ENV_FILE="

rem --- 실행 옵션 조립 ---
set "PYTHONPATH=%~dp0src"
set "EXTRA_ARGS="
if "%ALLOW_LIVE_WRITES%"=="1" set "EXTRA_ARGS=%EXTRA_ARGS% --allow-live-writes"
if defined MASTER_DB set "EXTRA_ARGS=%EXTRA_ARGS% --master-db "%MASTER_DB%""
if defined ENV_FILE set "EXTRA_ARGS=%EXTRA_ARGS% --env-file "%ENV_FILE%""
if defined CONFIG_FILE set "EXTRA_ARGS=%EXTRA_ARGS% --config "%CONFIG_FILE%""

echo =============================================================
echo  Logistics Core Practical 서버를 시작합니다.
echo  - Python : %PY_EXE%
echo  - DB     : %DB_PATH%
if defined MASTER_DB echo  - 마스터 : %MASTER_DB% (읽기 전용)
if defined ENV_FILE echo  - ENV    : %ENV_FILE%
echo  - 주소   : http://127.0.0.1:%PORT%
if "%ALLOW_LIVE_WRITES%"=="1" (
    echo  - 모드   : 실운영 모드 - 발주확인 · 송장등록 허용
) else (
    echo  - 모드   : 읽기 전용 모드 - 외부 API 쓰기 차단 ^(실쓰기: --live^)
)
echo  - 종료   : 이 창에서 Ctrl+C 또는 창 닫기
echo =============================================================

rem --- 서버가 열리면 자동으로 기본 브라우저 오픈 (최대 15초 대기) ---
start /b "" "%PY_EXE%" -c "import socket,time,webbrowser,sys; p=int(sys.argv[1]); [webbrowser.open(f'http://127.0.0.1:{p}') for _ in [1] if any((lambda s: (s.settimeout(0.3), s.connect_ex(('127.0.0.1',p))==0, s.close())[1])(socket.socket()) or (time.sleep(0.3) and False) for _ in range(50))]" %PORT%

"%PY_EXE%" -m logistics_core.practical_core serve --db "%DB_PATH%" --port %PORT% %EXTRA_ARGS%
set "EXIT_CODE=%errorlevel%"
if not "%EXIT_CODE%"=="0" (
    echo.
    echo [오류] 서버가 비정상 종료되었습니다. 종료 코드: %EXIT_CODE%
    pause
)
exit /b %EXIT_CODE%
