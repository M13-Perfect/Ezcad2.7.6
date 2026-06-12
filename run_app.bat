@echo off
set "APP_DIR=%~dp0"
set "PYTHONW_EXE=C:\msys64\ucrt64\bin\pythonw.exe"
set "PYTHON_EXE=C:\msys64\ucrt64\bin\python.exe"

if exist "%PYTHONW_EXE%" (
    start "" "%PYTHONW_EXE%" "%APP_DIR%main.py"
    exit /b 0
)

if exist "%PYTHON_EXE%" (
    start "" "%PYTHON_EXE%" "%APP_DIR%main.py"
    exit /b 0
)

echo Cannot find Python at:
echo   %PYTHONW_EXE%
echo   %PYTHON_EXE%
pause
exit /b 1
