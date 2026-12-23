@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul

set "COUNT=%~1"
if not defined COUNT set "COUNT=3"

echo(%COUNT%| findstr /r "^[1-9][0-9]*$" >nul
if errorlevel 1 (
    echo 사용법: client_multi.bat [실행할 클라이언트 수]
    echo 예시: client_multi.bat 5
    echo 클라이언트 수는 1~20 사이의 정수여야 합니다.
    pause
    exit /b 1
)
if %COUNT% GTR 20 (
    echo 클라이언트 수는 최대 20개까지 실행할 수 있습니다.
    pause
    exit /b 1
)

py -3.15 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 15) else 1)" >nul 2>&1
if errorlevel 1 (
    echo [오류] Python 3.15가 설치되어 있지 않거나 Python Launcher에서 찾을 수 없습니다.
    echo Python 3.15 설치 후 'py -3.15 --version' 명령으로 확인하세요.
    pause
    exit /b 1
)

if not exist "config\client.json" (
    if not exist "config" mkdir "config"
    copy /Y "config\client.example.json" "config\client.json" >nul
    echo 기본 접속 설정을 생성했습니다. 서버 주소가 다르면 config\client.json을 수정하세요.
)

echo %COUNT%개의 테스트 클라이언트를 실행합니다.
echo 각 창은 서로 다른 ID를 사용하며 서버 설정은 config\client.json을 공유합니다.
echo 서버가 실행 중인지 확인하세요.
for /L %%I in (1,1,%COUNT%) do (
    start "Python-Text-Chat Client %%I" "%ComSpec%" /k ""%~dp0client.bat" --instance local_%%I"
)
endlocal
