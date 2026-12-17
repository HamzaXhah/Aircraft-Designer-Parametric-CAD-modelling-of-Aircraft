@echo off
rem ===========================================================================
rem  Aircraft Designer - build the stand-alone Windows app with PyInstaller
rem
rem    packaging\build_exe.bat      (can be started from any folder)
rem
rem  Needs Python 3.10+ and internet access on THIS (build) PC only. The result
rem  runs on any 64-bit Windows 10/11 PC without Python or any libraries:
rem
rem    dist\AircraftDesigner\AircraftDesigner.exe     the app (whole folder needed)
rem    dist\AircraftDesigner-win64.zip                the same folder, zipped
rem
rem  A separate environment (.venv-build) keeps the package small: it holds
rem  only requirements.txt and PyInstaller. build\, dist\ and .venv-build\ are
rem  created in the project root, next to src\.
rem ===========================================================================
setlocal
rem work in the project root (the folder above packaging\)
cd /d "%~dp0.."

set "VENV=%CD%\.venv-build"
set "PY=%VENV%\Scripts\python.exe"
set "PYINSTALLER_VERSION=6.22.3"

rem ---- 1. build environment --------------------------------------------------
if not exist "%PY%" (
    echo Creating the build environment in .venv-build ...
    where py >nul 2>nul && py -3 -m venv "%VENV%"
    if not exist "%PY%" python -m venv "%VENV%"
)
if not exist "%PY%" (
    echo ERROR: Python was not found. Install Python 3.10 or newer first.
    exit /b 1
)
echo Installing the packages and PyInstaller ...
"%PY%" -m pip install --disable-pip-version-check --upgrade pip >nul
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt "pyinstaller==%PYINSTALLER_VERSION%"
if errorlevel 1 (
    echo ERROR: installing the packages failed - see the messages above.
    exit /b 1
)

rem ---- 2. build ----------------------------------------------------------------
echo Building ...
"%PY%" -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging\AircraftDesigner.spec
if errorlevel 1 (
    echo ERROR: PyInstaller failed - see the messages above.
    exit /b 1
)

rem ---- 3. files next to the exe -------------------------------------------------
rem The configuration lives next to the exe, so it can be edited and saved there.
copy /y "configs\aircraft_config.json" "dist\AircraftDesigner\" >nul
copy /y "README.md" "dist\AircraftDesigner\" >nul

rem ---- 4. zip for copying to the offline PC --------------------------------------
if exist "dist\AircraftDesigner-win64.zip" del "dist\AircraftDesigner-win64.zip"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\AircraftDesigner' -DestinationPath 'dist\AircraftDesigner-win64.zip'"
if errorlevel 1 (
    echo ERROR: could not create the zip file.
    exit /b 1
)

echo.
echo Done:
echo   dist\AircraftDesigner\AircraftDesigner.exe
echo   dist\AircraftDesigner-win64.zip   (copy this to the offline PC and unzip it)
endlocal
