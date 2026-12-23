@echo off
chcp 65001 >nul
title V-Mimic Studio v7.2 - Public HTTPS Launcher (30 FPS)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch_public_studio.ps1"
pause
