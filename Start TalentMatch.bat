@echo off
rem Double-click to start TalentMatch. The work is done by scripts\start.ps1.
title TalentMatch
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1"
if errorlevel 1 (
    echo.
    pause
)
