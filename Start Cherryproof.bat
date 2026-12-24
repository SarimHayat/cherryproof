@echo off
rem Double-click to start Cherryproof. The work is done by scripts\start.ps1.
title Cherryproof
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1"
if errorlevel 1 (
    echo.
    pause
)
