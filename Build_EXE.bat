@echo off
setlocal
title Sentryx AVI Knowledge Hub 7.0.0 Builder
cd /d "%~dp0"

echo ==========================================
echo     SENTRYX AVI KNOWLEDGE HUB 7.0.0
echo              EXE BUILDER
echo ==========================================
echo.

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
    goto :FAILED
)

echo Using:
%PYTHON_CMD% --version
echo.

if not exist "assets\" (
    echo ERROR: assets folder was not found.
    goto :FAILED
)
if not exist "assets\sentryx.ico" (
    echo ERROR: assets\sentryx.ico was not found.
    goto :FAILED
)
if not exist "avi_hub_qt.py" (
    echo ERROR: avi_hub_qt.py was not found.
    goto :FAILED
)
if not exist "requirements.txt" (
    echo ERROR: requirements.txt was not found.
    goto :FAILED
)

echo Installing application dependencies...
%PYTHON_CMD% -m pip install -r requirements.txt
if errorlevel 1 goto :FAILED
%PYTHON_CMD% -m pip install --upgrade pyinstaller
if errorlevel 1 goto :FAILED

echo.
echo Checking Python source...
%PYTHON_CMD% -m py_compile avi_core.py avi_extras.py avi_users.py avi_scripts.py avi_hub_qt.py
if errorlevel 1 goto :FAILED

echo.
echo Building AVI_Knowledge_Hub.exe...
%PYTHON_CMD% -m PyInstaller --noconfirm --clean --noconsole --onefile ^
    --name AVI_Knowledge_Hub ^
    --icon "assets\sentryx.ico" ^
    --add-data "assets;assets" ^
    "avi_hub_qt.py"
if errorlevel 1 goto :FAILED

if not exist "dist\AVI_Knowledge_Hub.exe" (
    echo ERROR: Expected EXE was not created.
    goto :FAILED
)

echo.
echo ==========================================
echo BUILD SUCCESSFUL - VERSION 7.0.0
echo ==========================================
echo EXE: "%~dp0dist\AVI_Knowledge_Hub.exe"
echo Copy the EXE next to your existing Database folder.
echo This build does not modify your production database.
echo.
pause
exit /b 0

:FAILED
echo.
echo BUILD FAILED. Review the error messages above.
echo No success message was issued.
echo.
pause
exit /b 1
