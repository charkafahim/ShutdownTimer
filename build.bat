@echo off
rem Creates a virtual environment, runs the tests and builds dist\ShutdownTimer.exe
setlocal
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv || python -m venv .venv || goto :fail
)
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt || goto :fail
.venv\Scripts\python.exe -m pytest -q || goto :fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean ShutdownTimer.spec || goto :fail

echo.
echo Built: %~dp0dist\ShutdownTimer.exe
pause
exit /b 0

:fail
echo.
echo BUILD FAILED. See the messages above.
pause
exit /b 1
