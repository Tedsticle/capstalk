@echo off
rem Builds the downloadable app (run setup.bat first). The name and version come from dtx\appinfo.py:
rem   dist\<AppId>\           the program folder
rem   dist\<AppId>.zip        portable version
rem   dist\<AppId>Setup.exe   installer
cd /d "%~dp0"
rem No quotes here: the path is relative (no spaces), and quotes break the "for /f" line below.
set PY=.venv\Scripts\python.exe
%PY% -m pip install -q pyinstaller==6.22.3
for /f %%i in ('%PY% -c "from dtx.appinfo import APP_ID; print(APP_ID)"') do set APP_ID=%%i
if "%APP_ID%"=="" exit /b 1

rem The key that lets "Report a glitch" create an issue is kept out of the repository:
rem put it in report_key.txt (see README). Without that file the button offers "Copy report" only.
%PY% tools\pack_report_key.py
if errorlevel 1 exit /b 1

rem Licences of everything inside the build, taken from what is installed right now.
%PY% tools\make_notices.py
if errorlevel 1 exit /b 1

rem Name, version and publisher shown in each exe's Properties (blank details look anonymous,
rem to people and to antivirus programs alike).
%PY% tools\make_version_info.py
if errorlevel 1 exit /b 1

%PY% -m PyInstaller --noconfirm --windowed --name %APP_ID% --icon icon.ico ^
  --version-file build\version_app.txt --noupx ^
  --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime ^
  --collect-data opencc --collect-data certifi --collect-all sentencepiece ^
  --add-data "dtx\locales;dtx\locales" ^
  --add-data "THIRD_PARTY_NOTICES.txt;." ^
  --hidden-import dtx._report_key ^
  --exclude-module nvidia --exclude-module hf_xet --exclude-module tkinter --exclude-module pytest ^
  --exclude-module psutil ^
  main.py
if errorlevel 1 exit /b 1
rem Without its list of certificate authorities the app would quietly fall back on Windows' own,
rem which is what made reports and the update check fail on some PCs (dtx\downloads.py).
if not exist "dist\%APP_ID%\_internal\certifi\cacert.pem" (
  echo The certificate list is missing from the build.
  exit /b 1
)
rem The licence and the notices also sit next to the program, where people can find them.
copy /y LICENSE "dist\%APP_ID%\LICENSE.txt" >nul
copy /y THIRD_PARTY_NOTICES.txt "dist\%APP_ID%\THIRD_PARTY_NOTICES.txt" >nul

rem Nothing about the PC that builds this (its user folder, this folder, its name) may be in
rem the repository's files or in the program. Checked before anything is zipped.
%PY% tools\check_private.py "dist\%APP_ID%"
if errorlevel 1 exit /b 1

%PY% -c "import shutil; shutil.make_archive(r'dist\%APP_ID%', 'zip', 'dist', '%APP_ID%')"
if errorlevel 1 exit /b 1

%PY% -m PyInstaller --noconfirm --onefile --windowed --name %APP_ID%Setup --icon icon.ico ^
  --version-file build\version_setup.txt --noupx ^
  --add-data "dist\%APP_ID%.zip;." --distpath dist --workpath build\installer --paths . ^
  installer\setup_main.py
if errorlevel 1 exit /b 1
echo Build finished.
