@echo off
setlocal
cd /d "%~dp0"
set "CONDA_EXE=D:\software\anaconda\Scripts\conda.exe"
if not exist "%CONDA_EXE%" (
  echo [ERROR] conda.exe not found: %CONDA_EXE%
  exit /b 1
)

echo [INFO] Creating or updating conda environment monopoly_hosted ...
"%CONDA_EXE%" env list | findstr /R /C:"monopoly_hosted" >nul
if errorlevel 1 (
  "%CONDA_EXE%" env create -f "%~dp0environment.yml"
) else (
  "%CONDA_EXE%" env update -f "%~dp0environment.yml" --prune
)

if errorlevel 1 (
  echo [ERROR] Failed to create or update environment.
  exit /b 1
)

echo [INFO] Environment ready.
pause
