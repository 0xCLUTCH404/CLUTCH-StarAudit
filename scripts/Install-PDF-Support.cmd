@echo off
setlocal
cd /d "%~dp0.."
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
 echo Python 3.11+ is required for direct PDF support.
 pause
 exit /b 1
)
python -m pip install -r requirements.txt
if errorlevel 1 pause
