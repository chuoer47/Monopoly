@echo off
setlocal

set "MONOPOLY_ENV_NAME=monopoly_hosted"
set "MONOPOLY_CONDA_CMD="
set "MONOPOLY_CONDA_BASE="
set "MONOPOLY_ENV_PYTHON="

if defined MONOPOLY_PYTHON (
  if exist "%MONOPOLY_PYTHON%" (
    set "MONOPOLY_ENV_PYTHON=%MONOPOLY_PYTHON%"
    goto export_only_python
  )
)

if defined CONDA_EXE (
  if exist "%CONDA_EXE%" (
    set "MONOPOLY_CONDA_CMD=%CONDA_EXE%"
  )
)

if not defined MONOPOLY_CONDA_CMD (
  for %%N in (conda.exe conda.bat) do (
    if not defined MONOPOLY_CONDA_CMD (
      for /f "delims=" %%I in ('where %%N 2^>nul') do (
        if not defined MONOPOLY_CONDA_CMD (
          set "MONOPOLY_CONDA_CMD=%%I"
        )
      )
    )
  )
)

if not defined MONOPOLY_CONDA_CMD (
  echo [ERROR] Unable to locate conda.
  echo [ERROR] Make sure conda is in PATH, or set CONDA_EXE to your local conda executable.
  exit /b 1
)

for /f "delims=" %%I in ('call "%MONOPOLY_CONDA_CMD%" info --base 2^>nul') do (
  if not defined MONOPOLY_CONDA_BASE (
    set "MONOPOLY_CONDA_BASE=%%I"
  )
)

if not defined MONOPOLY_CONDA_BASE (
  echo [ERROR] Failed to resolve conda base from %MONOPOLY_CONDA_CMD%.
  exit /b 1
)

set "MONOPOLY_ENV_PYTHON=%MONOPOLY_CONDA_BASE%\envs\%MONOPOLY_ENV_NAME%\python.exe"

:export_only_python
endlocal & (
  set "MONOPOLY_CONDA_CMD=%MONOPOLY_CONDA_CMD%"
  set "MONOPOLY_CONDA_BASE=%MONOPOLY_CONDA_BASE%"
  set "MONOPOLY_ENV_NAME=%MONOPOLY_ENV_NAME%"
  set "MONOPOLY_ENV_PYTHON=%MONOPOLY_ENV_PYTHON%"
)
exit /b 0
