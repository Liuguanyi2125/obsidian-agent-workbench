@echo off
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1"
set "BEIMING_EXIT=%ERRORLEVEL%"
if not "%BEIMING_EXIT%"=="0" pause
exit /b %BEIMING_EXIT%
