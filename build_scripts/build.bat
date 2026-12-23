@echo off
REM Build a standalone Windows exe (no Python needed on the user's machine).
REM Run from the project root: build_scripts\build.bat

cd /d "%~dp0\.."

pip install -r requirements.txt pyinstaller

set ICON_ARG=
if exist "assets\icon.ico" set ICON_ARG=--icon assets\icon.ico

pyinstaller --noconfirm --onefile --windowed --name TunnelSkip %ICON_ARG% --add-data "assets;assets" run.py

echo.
echo Build done: dist\TunnelSkip.exe
