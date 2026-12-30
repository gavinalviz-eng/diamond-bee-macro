@echo off
cd /d "%~dp0"
echo This downloads the YOLO add-on for Diamond Bee from pypi.org (about 50 MB).
echo Close Diamond Bee first.
echo.
choice /m "Download and install it now"
if errorlevel 2 exit /b
for /d %%P in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do (
  if exist "%%~P\python.exe" (
    "%%~P\python.exe" -m pip install -r requirements-ai.txt
    if errorlevel 1 (echo. & echo The install did not finish. The message above says why.) else (echo. & echo Done. Start Diamond Bee and choose "YOLO model" on the Detection page.)
    pause
    exit /b
  )
)
echo Python was not found. Install it from https://www.python.org/downloads/ and try again.
pause