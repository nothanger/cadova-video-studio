@echo off
setlocal
cd /d "%~dp0"
where ffmpeg >nul 2>nul || goto ffmpeg
where ffprobe >nul 2>nul || goto ffmpeg
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto python
)
if not exist ".venv\installed.txt" goto install
fc /b requirements.txt .venv\installed.txt >nul || goto install
goto launch
:install
echo Installation des dependances Python au premier lancement...
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
copy /y requirements.txt .venv\installed.txt >nul
:launch
set HF_HUB_OFFLINE=1
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto failed
exit /b 0
:python
echo Installer Python 3.12 avec le lanceur py : winget install Python.Python.3.12
goto failed
:ffmpeg
echo Installer FFmpeg puis rouvrir Cadova : winget install Gyan.FFmpeg
:failed
pause
exit /b 1
