@echo off
setlocal
cd /d "%~dp0"
REM Requires pip install -r requirements-real.txt and Wi-Fi connection to physical RoboMaster TT.
set "PYTHONPATH=%~dp0common;%~dp0;%PYTHONPATH%"
set "TT_MODE=real"
if "%~1"=="" (
  python examples\basic_flight.py
) else (
  python %*
)
endlocal
