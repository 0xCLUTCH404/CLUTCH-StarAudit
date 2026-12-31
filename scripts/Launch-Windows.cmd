@echo off
setlocal
cd /d "%~dp0.."
python --version >nul 2>&1
if errorlevel 1 (
 echo Python 3.10+ is required on PATH.
 pause
 exit /b 1
)
python src\app.py
if errorlevel 1 pause
