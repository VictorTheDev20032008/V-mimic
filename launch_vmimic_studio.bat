@echo off
chcp 65001 >nul
title V-Mimic Studio v10.3
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [LOI] Khong tim thay moi truong Python tai ".venv\Scripts\python.exe"
    pause
    exit /b 1
)
".venv\Scripts\python.exe" "%~dp0tools\launch_vmimic_desktop.py"
if errorlevel 1 (
    echo.
    echo [V-Mimic Studio] Da dung voi ma loi %errorlevel%.
    pause
)
