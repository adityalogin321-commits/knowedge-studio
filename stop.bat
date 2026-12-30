@echo off
title Stopping knowedge Studio
echo ===================================================
echo   Stopping knowedge Studio Engine
echo ===================================================
echo.
taskkill /FI "WINDOWTITLE eq knowedge-studio-engine*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq knowedge-backend*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq knowedge-frontend*" /T /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /T /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5173 " ^| findstr "LISTENING"') do taskkill /PID %%a /T /F >nul 2>&1
echo All knowedge Studio processes stopped cleanly!
timeout /t 2 /nobreak >nul
