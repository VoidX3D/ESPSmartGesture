@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 --version >nul 2>nul
if errorlevel 1 goto use_python
py -3 run.py %*
exit /b %errorlevel%
:use_python
where python >nul 2>nul
if errorlevel 1 goto no_python
python run.py %*
exit /b %errorlevel%
:no_python
echo Python 3 was not found. Install it from https://www.python.org/downloads/ and try again.
exit /b 1
