@echo off
setlocal
cd /d "%~dp0"
set "DRY_RUN="

if /I "%~1"=="--dry-run" set "DRY_RUN=1"

call "%~dp0scripts\resolve_conda_env.bat"
if errorlevel 1 exit /b %errorlevel%

echo [INFO] Creating or updating conda environment monopoly_hosted ...
echo [INFO] Using conda: %MONOPOLY_CONDA_CMD%
call "%MONOPOLY_CONDA_CMD%" env list | findstr /R /C:"\<%MONOPOLY_ENV_NAME%\>" >nul
if errorlevel 1 (
  set "CREATE_ACTION=create"
) else (
  set "CREATE_ACTION=update"
)

if defined DRY_RUN (
  echo [DRY-RUN] Environment action: %CREATE_ACTION%
  if /I "%CREATE_ACTION%"=="create" (
    echo [DRY-RUN] call "%MONOPOLY_CONDA_CMD%" env create -f "%~dp0environment.yml"
  ) else (
    echo [DRY-RUN] call "%MONOPOLY_CONDA_CMD%" env update -f "%~dp0environment.yml" --prune
  )
  echo [DRY-RUN] Expected Python: %MONOPOLY_ENV_PYTHON%
  exit /b 0
)

if /I "%CREATE_ACTION%"=="create" (
  call "%MONOPOLY_CONDA_CMD%" env create -f "%~dp0environment.yml"
) else (
  call "%MONOPOLY_CONDA_CMD%" env update -f "%~dp0environment.yml" --prune
)

if errorlevel 1 (
  echo [ERROR] Failed to create or update environment.
  exit /b 1
)

echo [INFO] Environment ready.
echo [INFO] Python: %MONOPOLY_ENV_PYTHON%
