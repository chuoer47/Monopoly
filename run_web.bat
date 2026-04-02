@echo off
setlocal
cd /d "%~dp0"
set "DRY_RUN="

if /I "%~1"=="--dry-run" set "DRY_RUN=1"
if /I "%MONOPOLY_DRY_RUN%"=="1" set "DRY_RUN=1"

call "%~dp0scripts\resolve_conda_env.bat"
if errorlevel 1 exit /b %errorlevel%

if not exist "%MONOPOLY_ENV_PYTHON%" (
  echo [ERROR] Python not found: %MONOPOLY_ENV_PYTHON%
  echo [ERROR] Run create_env.bat first.
  exit /b 1
)

echo [INFO] Launching hosted Monopoly web app ...
if defined DRY_RUN (
  echo [DRY-RUN] "%MONOPOLY_ENV_PYTHON%" -m streamlit run "%~dp0app.py" --server.headless true --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false
  exit /b 0
)

"%MONOPOLY_ENV_PYTHON%" -m streamlit run "%~dp0app.py" --server.headless true --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false
