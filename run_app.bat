@echo off
set "APP_DIR=%~dp0"
rem Windows 10+ build runs on the standard Python 3.12 (has tkinter + customtkinter + Pillow).
set "PYTHONW_EXE=%LocalAppData%\Programs\Python\Python312\pythonw.exe"
set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python312\python.exe"

if exist "%PYTHONW_EXE%" (
    start "" "%PYTHONW_EXE%" "%APP_DIR%main.py"
    exit /b 0
)

rem Fall back to whatever py launcher / PATH python is available.
where pythonw >nul 2>nul && ( start "" pythonw "%APP_DIR%main.py" & exit /b 0 )
py -3.12 "%APP_DIR%main.py"
exit /b %errorlevel%
