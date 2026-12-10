@echo off
setlocal enabledelayedexpansion

echo ==============================================
echo  Model Benchmarking Platform - Backend (Windows)
echo ==============================================

cd /d "%~dp0"

REM Check for Python
where python >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python was not found in PATH.
    echo Please install Python 3.11 or 3.12 from python.org and ensure "Add Python to PATH" is checked.
    pause
    exit /b 1
)

REM Check or create virtual environment
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment in .venv ...
    python -m venv .venv
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

echo Activating virtual environment...
call .venv\Scripts\activate.bat

echo Upgrading pip and checking dependencies...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet

REM Create .env if not present
if not exist ".env" (
    if exist ".env.example" (
        echo Creating .env from .env.example ...
        copy .env.example .env
    )
)

echo Starting Backend API on http://127.0.0.1:8000 ...
echo API Documentation: http://127.0.0.1:8000/docs
echo.
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pause
