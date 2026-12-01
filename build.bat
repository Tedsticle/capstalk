@echo off
rem Builds the downloadable app into dist\DiscordTranslator (run setup.bat first).
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install -q pyinstaller
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --windowed --name DiscordTranslator --icon icon.ico ^
  --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime ^
  --collect-data opencc --collect-all sentencepiece ^
  --exclude-module nvidia --exclude-module hf_xet --exclude-module tkinter --exclude-module pytest ^
  main.py
