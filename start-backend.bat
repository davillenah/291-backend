@echo off
rem API of the platform on http://127.0.0.1:8202 (development: no sign-in, engineering team role).
rem What belongs to this computer (folders, keys) goes in local\env.bat, which git ignores.
setlocal
cd /d "%~dp0"
if exist "local\env.bat" call "local\env.bat"
if not defined EPC_ROLE set "EPC_ROLE=admin"
if not defined EPC_COORDINATOR if exist "%~dp0..\291-coordinator\harness.py" set "EPC_COORDINATOR=%~dp0..\291-coordinator"
if not defined EPC_COORDINATOR if exist "%~dp0..\coordinator-harness\harness.py" set "EPC_COORDINATOR=%~dp0..\coordinator-harness"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || exit /b 1
  .venv\Scripts\python.exe tools\dev\setup_env.py || exit /b 1
)
.venv\Scripts\python.exe tools\dev\serve.py
