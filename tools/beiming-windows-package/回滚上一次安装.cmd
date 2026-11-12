@echo off
chcp 65001 >nul
call "%~dp0rollback.cmd"
set "BEIMING_EXIT=%ERRORLEVEL%"
pause
exit /b %BEIMING_EXIT%
