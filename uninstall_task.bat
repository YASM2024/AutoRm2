@echo off
setlocal
cd /d "%~dp0"
python src\task_sched.py uninstall -c config.ini %*
exit /b %ERRORLEVEL%
