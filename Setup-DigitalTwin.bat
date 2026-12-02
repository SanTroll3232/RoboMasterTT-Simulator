@echo off
setlocal
cd /d "%~dp0"
set "TWIN_REF=DesktopTwin\reference"
set "TWIN_REV=a9a48e942e93641f42fdfdbd32552707fed3a68d"
if not exist "%TWIN_REF%\.git" (
    git clone --no-checkout --filter=blob:none https://github.com/tiswowo1234-max/drone-control-app.git "%TWIN_REF%"
    if errorlevel 1 goto failed
    git -C "%TWIN_REF%" remote set-url --push origin DISABLED
    if errorlevel 1 goto failed
    git -C "%TWIN_REF%" checkout --detach "%TWIN_REV%"
    if errorlevel 1 goto failed
)
git -C "%TWIN_REF%" rev-parse HEAD | findstr /x "%TWIN_REV%" >nul
if errorlevel 1 (
    echo DesktopTwin\reference must be at %TWIN_REV%.
    goto failed
)
if not exist "DesktopTwin\.venv\Scripts\python.exe" (
    python -c "import tkinter, sys; assert (3, 11) <= sys.version_info[:2] <= (3, 13), 'Use Python 3.11 through 3.13'"
    if errorlevel 1 goto failed
    python -m venv DesktopTwin\.venv
    if errorlevel 1 goto failed
)
"DesktopTwin\.venv\Scripts\python.exe" -m pip install -r DesktopTwin\requirements.txt
if errorlevel 1 goto failed
"DesktopTwin\.venv\Scripts\python.exe" -c "import av, cv2, djitellopy, pyproj, shapely, tkinter; assert hasattr(cv2, 'aruco')"
if errorlevel 1 goto failed
echo Setup complete. Open Start-DigitalTwin.bat.
pause
exit /b 0

:failed
echo Setup failed. Check the error above and retry.
pause
exit /b 1
