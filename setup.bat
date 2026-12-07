@echo off
rem One-time setup on a new PC: creates the Python environment, installs everything,
rem and adds a Start menu shortcut.
cd /d "%~dp0"

py -3.12 --version >nul 2>&1
if errorlevel 1 (
    echo Python 3.12 was not found. Install it from https://www.python.org/downloads/ and run this again.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
rem Two packages go in without what they ask for (requirements-nodeps.txt says why).
if not errorlevel 1 ".venv\Scripts\python.exe" -m pip install --no-deps -r requirements-nodeps.txt
if errorlevel 1 (
    echo Installing the dependencies failed. See the messages above.
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:APPDATA+'\Microsoft\Windows\Start Menu\Programs\CapsTalk.lnk');$s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='main.py'; $s.WorkingDirectory='%~dp0.'; $s.IconLocation='%~dp0icon.ico'; $s.Save()"

echo.
echo Setup finished. Start it with "Start Translator.bat" or from the Start menu.
echo The first start downloads the speech model (about 3 GB for large-v3), so give it a few minutes.
pause
