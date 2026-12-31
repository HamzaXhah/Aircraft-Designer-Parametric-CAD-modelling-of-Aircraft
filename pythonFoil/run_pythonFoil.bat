@echo off
rem ------------------------------------------------------------------
rem  pythonFoil launcher - double-click this file to start the tool.
rem  Keep it in the pythonFoil folder (next to the "app" folder).
rem ------------------------------------------------------------------
setlocal
title pythonFoil
cd /d "%~dp0app" || (echo Could not find the "app" folder next to this file. & pause & exit /b 1)

rem ---- find Python 3 ----
set "PY="
python -c "import sys; sys.exit(sys.version_info[0] < 3)" >nul 2>&1 && set "PY=python"
if not defined PY py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY (
    echo Python 3 was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup, then run this file again.
    pause
    exit /b 1
)

rem ---- check that the tool and its packages load ----
set "ERRLOG=%TEMP%\pythonFoil_start_error.txt"
%PY% -c "import main_window" 2>"%ERRLOG%"
if not errorlevel 1 goto :launch

findstr /c:"No module named" "%ERRLOG%" >nul
if errorlevel 1 goto :failed

echo Some required Python packages are missing:
findstr /c:"No module named" "%ERRLOG%"
echo.
choice /c YN /m "Install them now from requirements.txt"
if errorlevel 2 exit /b 1
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo Package installation failed. See the messages above.
    pause
    exit /b 1
)
%PY% -c "import main_window" 2>"%ERRLOG%"
if errorlevel 1 goto :failed

:launch
rem Start with pythonw (no console window) so this window can close.
set "PYW="
for /f "usebackq delims=" %%W in (`%PY% -c "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))"`) do set "PYW=%%W"
if defined PYW if exist "%PYW%" (
    start "" "%PYW%" main.py
    exit /b 0
)
%PY% main.py
if errorlevel 1 pause
exit /b 0

:failed
echo pythonFoil could not start:
echo.
type "%ERRLOG%"
echo.
pause
exit /b 1
