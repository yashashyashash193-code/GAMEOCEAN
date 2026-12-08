@echo off
setlocal
cd /d "%~dp0"
set PORT=8765

where python >nul 2>&1
if %errorlevel%==0 (
  set PY=python
  goto :launch
)

where py >nul 2>&1
if %errorlevel%==0 (
  set PY=py -3
  goto :launch
)

if exist "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe" (
  set "PY=C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
  goto :launch
)

echo Python was not found. Serve this folder with any static HTTP server to load the 3D GLB models.
pause
exit /b 1

:launch
start "" "http://localhost:%PORT%/index.html"
echo Serving Turtle Trash Dash at http://localhost:%PORT%/index.html (Ctrl+C to stop)
"%PY%" -m http.server %PORT%
