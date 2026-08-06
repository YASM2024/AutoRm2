@echo off
setlocal
cd /d "%~dp0"
python src\main.py -c config.ini %*
set EXITCODE=%ERRORLEVEL%
exit /b %EXITCODE%
