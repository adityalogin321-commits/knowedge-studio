@echo off
setlocal
title knowedge Studio v31 PC Power
echo ===================================================
echo   knowedge Studio v31 - PC Power Engine v4.5.0
echo ===================================================
echo.

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
set "BACKEND_DIR=%ROOT_DIR%\backend"

echo [1/4] Clearing any old process on port 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /T /F >nul 2>&1

set "PY_CMD="
where python >nul 2>&1 && set "PY_CMD=python"
if not defined PY_CMD where py >nul 2>&1 && set "PY_CMD=py -3"
if not defined PY_CMD goto :no_python

if exist "%BACKEND_DIR%\.venv\Scripts\python.exe" goto :venv_ready
echo [2/4] Creating Python virtual environment - first run only...
%PY_CMD% -m venv "%BACKEND_DIR%\.venv"
if errorlevel 1 goto :venv_fail
:venv_ready
echo [2/4] Python virtual environment ready.

if exist "%BACKEND_DIR%\.venv\.deps_v31_ok" goto :deps_ready
echo [3/4] Installing required Python packages - first run takes 30 to 60 seconds...
"%BACKEND_DIR%\.venv\Scripts\python.exe" -m pip install -q --upgrade pip
"%BACKEND_DIR%\.venv\Scripts\python.exe" -m pip install -q -r "%BACKEND_DIR%\requirements.txt"
if errorlevel 1 goto :pip_fail
echo ok > "%BACKEND_DIR%\.venv\.deps_v31_ok"
:deps_ready
echo [3/4] Python packages ready.

echo [4/4] Starting knowedge Studio Engine on http://127.0.0.1:8000 ...
start "knowedge-studio-engine" /D "%BACKEND_DIR%" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo Waiting for engine to come online...
set /a TRIES=0
:wait_loop
set /a TRIES+=1
curl.exe -s -f --max-time 2 http://127.0.0.1:8000/api/health >nul 2>&1
if not errorlevel 1 goto :engine_ok
if %TRIES% GEQ 25 goto :engine_slow
timeout /t 1 /nobreak >nul
goto :wait_loop

:engine_ok
echo.
echo [OK] knowedge Studio is ONLINE!
echo Opening http://127.0.0.1:8000/?engine=local ...
start "" "http://127.0.0.1:8000/?engine=local"
echo.
echo Keep the knowedge-studio-engine window open while editing.
echo Double-click stop.bat anytime to close everything cleanly.
timeout /t 4 /nobreak >nul
exit /b 0

:engine_slow
echo.
echo [!] Engine is still starting. Check the knowedge-studio-engine window for any error.
start "" "http://127.0.0.1:8000/?engine=local"
pause
exit /b 0

:no_python
echo [ERROR] Python 3.10+ was not found on your PC.
echo Install Python from https://www.python.org/downloads/ and check Add Python to PATH.
pause
exit /b 1

:venv_fail
echo [ERROR] Failed to create Python virtual environment.
pause
exit /b 1

:pip_fail
echo [ERROR] Package installation failed. Check internet connection and try again.
pause
exit /b 1
