@echo off
cd /d "%~dp0"
for /d %%P in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do (
  if exist "%%~P\pythonw.exe" (
    start "" "%%~P\pythonw.exe" "Diamond Bee Macro.pyw"
    exit /b
  )
)
echo Python was not found. Install it from https://www.python.org/downloads/ and try again.
pause
