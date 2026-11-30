@echo off
chcp 65001 >nul
title Pirate Token Farm Launcher
cd /d "%~dp0"

set "PYW="
for /f "delims=" %%D in ('dir /b /ad /o-n "%LOCALAPPDATA%\Python\pythoncore-*" 2^>nul') do (
    if not defined PYW call :TryPython "%LOCALAPPDATA%\Python\%%D\pythonw.exe"
)
if not defined PYW (
    for /f "delims=" %%D in ('dir /b /ad /o-n "%LOCALAPPDATA%\Programs\Python\Python*" 2^>nul') do (
        if not defined PYW call :TryPython "%LOCALAPPDATA%\Programs\Python\%%D\pythonw.exe"
    )
)
if not defined PYW (
    for /f "delims=" %%D in ('dir /b /ad /o-n "%ProgramFiles%\Python*" 2^>nul') do (
        if not defined PYW call :TryPython "%ProgramFiles%\Python\%%D\pythonw.exe"
    )
)
if not defined PYW (
    for /f "delims=" %%I in ('where.exe pythonw.exe 2^>nul') do (
        if not defined PYW call :TryPython "%%~fI"
    )
)

if not defined PYW (
    echo [ERROR] Python 3.10+ with tkinter, opencv-python, mss, pillow was not found.
    pause
    exit /b 1
)

:: Права администратора нужны для корректного системного SendInput и горячих клавиш поверх Fortnite
net session >nul 2>&1
if %errorLevel% neq 0 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%PYW%' -ArgumentList '\"%~dp0fortnite_farm.py\"' -WorkingDirectory '%~dp0' -Verb RunAs"
    exit /b
)

start "" "%PYW%" "%~dp0fortnite_farm.py"
exit /b 0

:TryPython
set "CAND=%~1"
if not exist "%CAND%" goto :eof
echo "%CAND%" | findstr /i /c:"\WindowsApps\" >nul && goto :eof
set "PYEXE=%~dp1python.exe"
if not exist "%PYEXE%" goto :eof
"%PYEXE%" -c "import tkinter, cv2, mss, PIL" >nul 2>&1
if errorlevel 1 goto :eof
set "PYW=%CAND%"
goto :eof
