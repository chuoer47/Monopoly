@echo off
setlocal
cd /d "%~dp0"

set "ENV_PYTHON=D:\software\anaconda\envs\monopoly_hosted\python.exe"
if not exist "%ENV_PYTHON%" (
  echo [ERROR] Python not found: %ENV_PYTHON%
  echo [ERROR] Run create_env.bat first.
  exit /b 1
)

echo [INFO] Launching hosted Monopoly web app ...
"%ENV_PYTHON%" -m streamlit run "%~dp0app.py" --server.headless true --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false
