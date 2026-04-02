@echo off
setlocal
cd /d "%~dp0"

set "ENV_PYTHON=D:\software\anaconda\envs\monopoly_hosted\python.exe"
if not exist "%ENV_PYTHON%" (
  echo [ERROR] Python not found: %ENV_PYTHON%
  echo [ERROR] Run create_env.bat first.
  exit /b 1
)

echo [INFO] Launching realtime multiplayer server ...
"%ENV_PYTHON%" -m uvicorn realtime_server:app --host 0.0.0.0 --port 8601
