@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo   Model Benchmarking Platform - Complete Windows Runner
echo ========================================================
echo.
echo Backend:   http://127.0.0.1:8000
echo API Docs:  http://127.0.0.1:8000/docs
echo Frontend:  http://localhost:5173
echo.
echo Make sure PostgreSQL is running on port 5432!
echo (Database: benchmarking, User: benchmark, Password: benchmark)
echo.

cd /d "%~dp0"

REM 1. Start Backend in a new window
echo [1/2] Starting Backend Server...
start "Benchmarking Backend" cmd /k "cd /d "%~dp0backend" && run_windows.bat"

REM 2. Wait a few seconds for backend to initialize
timeout /t 3 /nobreak >nul

REM 3. Start Frontend in a new window
echo [2/2] Starting Frontend Server...
start "Benchmarking Frontend" cmd /k "cd /d "%~dp0frontend" && run_windows.bat"

echo.
echo ========================================================
echo  Both services are starting in dedicated terminal windows!
echo  Open http://localhost:5173 in your browser when ready.
echo ========================================================
echo.
pause
