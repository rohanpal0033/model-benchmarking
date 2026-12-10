@echo off
setlocal enabledelayedexpansion

echo ==============================================
echo  Model Benchmarking Platform - Frontend (Windows)
echo ==============================================

cd /d "%~dp0"

REM Check for Node.js
where node >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Node.js was not found in PATH.
    echo Please install Node.js LTS from nodejs.org.
    pause
    exit /b 1
)

where npm >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] npm was not found in PATH.
    pause
    exit /b 1
)

if not exist "node_modules" (
    echo Installing frontend dependencies...
    npm install
)

echo Starting Vite Frontend on http://localhost:5173 ...
echo.
npm run dev -- --host 127.0.0.1 --port 5173
pause
