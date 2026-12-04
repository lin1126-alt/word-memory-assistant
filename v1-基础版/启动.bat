@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem ---- EDIT THE NEXT LINE if your python.exe is somewhere else ----
set "PY=D:\phthon3.14.7\python.exe"
if not exist "%PY%" set "PY=python"

"%PY%" -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo.
    echo [ERROR] Python with tkinter was not found.
    echo Open this .bat file and change the PY= line to your python.exe path.
    echo.
    pause
    exit /b 1
)

"%PY%" main.py
if errorlevel 1 (
    echo.
    echo [ERROR] The program exited unexpectedly. See the message above.
    pause
)
