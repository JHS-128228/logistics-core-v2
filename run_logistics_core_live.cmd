@echo off
chcp 65001 >nul
setlocal EnableExtensions
title Logistics Core Practical — 실운영 모드 (외부 쓰기 허용)

echo =============================================================
echo  [주의] 실운영 쓰기 허용 모드(--live)로 실행합니다.
echo         발주확인 및 송장등록이 실제 쇼핑몰 API로 전송됩니다.
echo =============================================================
call "%~dp0run_logistics_core.bat" --live
exit /b %errorlevel%
