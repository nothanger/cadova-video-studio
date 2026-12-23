@echo off
setlocal
cd /d "%~dp0"
where ffmpeg >nul 2>nul || goto ffmpeg
where ffprobe >nul 2>nul || goto ffmpeg
if exist ".venv\Scripts\python.exe" goto check
py -3.12 -V >nul 2>nul
if errorlevel 1 goto fallback
py -3.12 -m venv .venv || goto failed
goto check
:fallback
python -c "import sys;sys.exit(sys.version_info[:2]!=(3,12))" >nul 2>nul || goto python
python -m venv .venv || goto failed
:check
if not exist ".venv\installed.txt" goto install
fc /b requirements.txt .venv\installed.txt >nul || goto install
goto launch
:install
echo Installation des dependances Python au premier lancement...
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
copy /y requirements.txt .venv\installed.txt >nul
:launch
set HF_HUB_OFFLINE=1
if "%~1"=="--verify" goto verify
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto failed
exit /b 0
:verify
".venv\Scripts\python.exe" -m pytest -q
exit /b %errorlevel%
:python
set "NEED=Python.Python.3.12"
goto missing
:ffmpeg
set "NEED=Gyan.FFmpeg"
:missing
echo Prerequis absent. Commande : winget install --id %NEED% -e
if "%~1"=="--verify" exit /b 1
where winget >nul 2>nul || goto failed
choice /C ON /M "Installer %NEED% via WinGet"
if errorlevel 2 exit /b 1
winget install --id %NEED% -e --source winget || goto failed
echo Fermez cette fenetre et relancez Cadova pour terminer.
pause
exit /b 0
:failed
if not "%~1"=="--verify" pause
exit /b 1
