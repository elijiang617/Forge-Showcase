@echo off
rem With the word "check" it sets everything up and does not open the game.
cd /d "%~dp0"
set "TEST=import sys, pygame; sys.exit(not getattr(pygame, 'IS_CE', False))"
if not exist ".venv\Scripts\python.exe" goto make
.venv\Scripts\python.exe -c "%TEST%" >nul 2>nul && goto play
echo The last setup was not finished. It goes on now.
goto fetch

:make
set "PY=py -3.14"
%PY% -c "" >nul 2>nul || set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul || goto python
echo First start: this makes a folder ".venv" here and downloads pygame-ce, about 10 MB, from pypi.org.
%PY% -m venv .venv || goto fault

:fetch
.venv\Scripts\python.exe -m pip --version >nul 2>nul || .venv\Scripts\python.exe -m ensurepip >nul || goto fault
.venv\Scripts\python.exe -m pip install --only-binary :all: -r requirements.txt || goto fault
.venv\Scripts\python.exe -c "%TEST%" >nul 2>nul || goto fault

:play
if "%~1"=="check" exit /b 0
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0

:python
echo Python 3.11 or newer is needed. Get it from python.org and start again.
pause
exit /b 1

:fault
echo.
echo The setup did not work. Look at your internet connection and start again. If it stays like this, delete the folder ".venv" first.
pause
exit /b 1
