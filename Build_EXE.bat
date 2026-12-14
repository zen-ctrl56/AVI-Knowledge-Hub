@echo off
REM Requires Python 3.9+ for Windows. Installs Qt (PySide6) and PyInstaller, then builds a single .exe
pip install PySide6 pyinstaller
pyinstaller --noconsole --onefile --name AVI_Knowledge_Hub --icon assets\zentrek.ico --add-data "assets;assets" avi_hub_qt.py
echo.
echo Done. Copy dist\AVI_Knowledge_Hub.exe next to your Database folder.
pause
