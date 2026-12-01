@echo off
title LinkedIn Certificate Auto-Poster with Multi-Image Support
cd /d "%~dp0"

echo ========================================================
echo        LinkedIn Certificate Auto-Poster ^& Bundler
echo ========================================================
echo.
echo Choose an option:
echo [1] Review Mode (Stage certificates one-by-one with preview)
echo [2] Bundle Mode (Post multiple certificates TOGETHER in 1 post)
echo [3] Auto Mode (Hands-free auto-posting with safe delay)
echo [4] Open Browser ^& Log In to LinkedIn
echo.
set /p mode="Enter choice [1, 2, 3, or 4]: "

if "%mode%"=="2" (
    python poster.py --bundle
) else if "%mode%"=="3" (
    python poster.py --auto
) else if "%mode%"=="4" (
    python poster.py --login
) else (
    python poster.py
)

echo.
pause
