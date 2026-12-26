@echo off
setlocal
cd /d "%~dp0"
echo Echo Show 5 checkers - KD_INX or INX - echo-dot-assist
echo Connect only the target Echo Show by USB.
python fix.py status
if errorlevel 1 goto failed
choice /C YN /M "Apply panel-specific HFP and add to startup"
if errorlevel 2 exit /b 0
if errorlevel 1 goto install
exit /b 1
:install
python fix.py install
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Check Python 3, platform-tools, device compatibility and root ADB.
pause
exit /b 1
