@echo off
title LinkedIn Certificate Auto-Poster with Multi-Image Support
cd /d "%~dp0"

echo ========================================================
echo        LinkedIn Certificate Auto-Poster ^& Bundler
echo ========================================================
echo.
echo Choose an option:
echo [1] Review Mode (Stage certificates with preview)
echo [2] Bundle Mode (Post all loose certificates TOGETHER)
echo [3] Schedule Mode (Schedule 1 post per day on LinkedIn)
echo [4] Auto Mode (Hands-free auto-posting with safe delay)
echo [5] Web Dashboard (Drag-and-drop UI in browser)
echo [6] Open Browser ^& Log In to LinkedIn
echo.
set /p mode="Enter choice [1-6]: "

if "%mode%"=="2" (
    python poster.py --bundle
) else if "%mode%"=="3" (
    python poster.py --schedule
) else if "%mode%"=="4" (
    python poster.py --auto
) else if "%mode%"=="5" (
    python dashboard.py
) else if "%mode%"=="6" (
    python poster.py --login
) else (
    python poster.py
)

echo.
pause
