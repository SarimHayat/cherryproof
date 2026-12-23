@echo off
rem Double-click to start Symbolon. The work is done by scripts\start.ps1.
title Symbolon
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1"
if errorlevel 1 (
    echo.
    pause
)
