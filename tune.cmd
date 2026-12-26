@echo off
setlocal
cd /d "%~dp0"
echo 1. Russian   2. English
choice /C 12 /M "Language"
if errorlevel 3 exit /b 1
if errorlevel 2 goto english
if not errorlevel 1 exit /b 1
python fix.py tune --ru
goto done
:english
python fix.py tune
:done
pause
