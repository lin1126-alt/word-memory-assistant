@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem ---- run the source version; the packaged exe lives in 发布\ ----
set "PY=D:\phthon3.14.7\python.exe"
if not exist "%PY%" set "PY=python"

"%PY%" -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo.
    echo [ERROR] Python with tkinter was not found.
    echo Edit the PY= line in this file and point it to your python.exe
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
