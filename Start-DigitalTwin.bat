@echo off
setlocal
cd /d "%~dp0"
if not exist "DesktopTwin\.venv\Scripts\pythonw.exe" goto setup
if not exist "DesktopTwin\reference\app\assets\map.png" goto setup
"DesktopTwin\.venv\Scripts\python.exe" -c "from importlib.util import find_spec; assert all(map(find_spec, ('PIL', 'cv2', 'fastapi', 'djitellopy', 'websockets', 'websocket', 'yaml', 'shapely', 'pyproj')))" >nul 2>&1
if errorlevel 1 goto setup
start "" "DesktopTwin\.venv\Scripts\pythonw.exe" -m DesktopTwin
exit /b 0

:setup
echo Run Setup-DigitalTwin.bat first.
pause
exit /b 1
