@echo off
cd /d "%~dp0"
set "ENV=%LOCALAPPDATA%\DiamondBeeTraining"
if exist "%ENV%\ready.txt" goto train
echo Training needs PyTorch (from pytorch.org) and Ultralytics YOLO (from pypi.org, AGPL-3.0 licence).
echo That is about 3 GB to download and 7 GB on disk, in a folder of its own: %ENV%
echo.
choice /m "Download and install them now"
if errorlevel 2 exit /b
set "PY="
for /d %%P in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~P\python.exe" set "PY=%%~P\python.exe"
if not defined PY (echo Python was not found. Install it from https://www.python.org/downloads/ & pause & exit /b)
"%PY%" -m venv "%ENV%" || (pause & exit /b)
"%ENV%\Scripts\python.exe" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 || (pause & exit /b)
"%ENV%\Scripts\python.exe" -m pip install ultralytics onnx onnxslim onnxruntime || (pause & exit /b)
echo ok> "%ENV%\ready.txt"
:train
"%ENV%\Scripts\python.exe" train_yolo.py
pause
