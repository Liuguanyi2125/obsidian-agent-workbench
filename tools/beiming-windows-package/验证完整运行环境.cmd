@echo off
chcp 65001 >nul
call "%~dp0verify-full.cmd"
set "BEIMING_EXIT=%ERRORLEVEL%"
pause
exit /b %BEIMING_EXIT%
