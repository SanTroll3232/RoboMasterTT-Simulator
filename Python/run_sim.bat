@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0simulated;%~dp0common;%~dp0;%PYTHONPATH%"
set "TT_MODE=sim"
if "%~1"=="" (
  python examples\basic_flight.py
) else (
  python %*
)
endlocal
