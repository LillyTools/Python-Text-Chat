@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
py -3.15 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 15) else 1)" >nul 2>&1
if errorlevel 1 (
    echo [오류] Python 3.15가 설치되어 있지 않거나 Python Launcher에서 찾을 수 없습니다.
    echo Python 3.15 설치 후 'py -3.15 --version' 명령으로 확인하세요.
    pause
    exit /b 1
)
py -3.15 client\main.py %*
if errorlevel 1 pause
endlocal
