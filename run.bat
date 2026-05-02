@echo off
setlocal
set "ROOT=%~dp0"
cd /d "%ROOT%"

if not exist ".venv\Scripts\python.exe" (
    echo [setup] creating virtualenv...
    python -m venv .venv || goto :fail
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip || goto :fail
    pip install -r requirements.txt || goto :fail
) else (
    call .venv\Scripts\activate.bat
)

start "" pythonw -X utf8 src\main.py
exit /b 0

:fail
echo.
echo [setup] failed. See messages above.
pause
exit /b 1
