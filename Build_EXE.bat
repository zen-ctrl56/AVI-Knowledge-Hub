@echo off
setlocal
title AVI Knowledge Hub - EXE Builder

REM Always run from the folder containing this BAT file.
cd /d "%~dp0"

echo ==========================================
echo       AVI KNOWLEDGE HUB EXE BUILDER
echo ==========================================
echo.

REM Prefer the Python launcher, then fall back to python.
set "PYTHON_CMD="
where py >nul 2>&1
if not errorlevel 1 (
    py -3.11 --version >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3.11"
)

if not defined PYTHON_CMD (
    where python >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
    echo ERROR: Python 3.11 was not found.
    echo Install Python 3.11 and make sure it is available in PATH.
    goto :FAILED
)

echo Using Python:
%PYTHON_CMD% --version
echo.

REM Install dependencies using the same Python interpreter used for the build.
echo Checking/installing required packages...
%PYTHON_CMD% -m pip install --upgrade PySide6 pyinstaller
if errorlevel 1 (
    echo.
    echo ERROR: Dependency installation failed.
    goto :FAILED
)

REM Verify the application entry point and required assets.
if not exist "avi_hub_qt.py" (
    echo.
    echo ERROR: avi_hub_qt.py was not found.
    echo Place this BAT file beside avi_hub_qt.py.
    goto :FAILED
)

if not exist "assets\sentryx.ico" (
    echo.
    echo ERROR: assets\sentryx.ico was not found.
    echo Expected path: assets\sentryx.ico
    goto :FAILED
)

if not exist "assets\" (
    echo.
    echo ERROR: The assets folder was not found.
    goto :FAILED
)

echo.
echo Building AVI_Knowledge_Hub.exe...
%PYTHON_CMD% -m PyInstaller --noconfirm --clean --noconsole --onefile ^
    --name AVI_Knowledge_Hub ^
    --icon "assets\sentryx.ico" ^
    --add-data "assets;assets" ^
    "avi_hub_qt.py"

if errorlevel 1 (
    echo.
    echo ERROR: PyInstaller build failed. See the messages above.
    goto :FAILED
)

if not exist "dist\AVI_Knowledge_Hub.exe" (
    echo.
    echo ERROR: PyInstaller finished but the expected EXE was not created.
    goto :FAILED
)

echo.
echo ==========================================
echo BUILD SUCCESSFUL
echo ==========================================
echo EXE: "%~dp0dist\AVI_Knowledge_Hub.exe"
echo.
echo Copy AVI_Knowledge_Hub.exe next to your Database folder.
echo Your existing Database folder is not modified by this build.
echo.
pause
exit /b 0

:FAILED
echo.
echo BUILD FAILED. No success message was issued.
echo Check the error messages above, then try again.
echo.
pause
exit /b 1
