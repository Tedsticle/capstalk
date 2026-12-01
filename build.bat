@echo off
rem Builds the downloadable app (run setup.bat first):
rem   dist\DiscordTranslator\          the program folder
rem   dist\DiscordTranslator.zip       portable version
rem   dist\DiscordTranslatorSetup.exe  installer
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install -q pyinstaller

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --windowed --name DiscordTranslator --icon icon.ico ^
  --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime ^
  --collect-data opencc --collect-all sentencepiece --add-data "dtx\locales;dtx\locales" ^
  --exclude-module nvidia --exclude-module hf_xet --exclude-module tkinter --exclude-module pytest ^
  main.py
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -c "import shutil; shutil.make_archive(r'dist\DiscordTranslator', 'zip', 'dist', 'DiscordTranslator')"
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed --name DiscordTranslatorSetup --icon icon.ico ^
  --add-data "dist\DiscordTranslator.zip;." --distpath dist --workpath build\installer ^
  installer\setup_main.py
if errorlevel 1 exit /b 1
if exist "dist\app.zip" del "dist\app.zip"
echo Build finished.
