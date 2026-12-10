@echo off
rem Lance ef-bot (Windows). Double-clic, ou dans un terminal : lancer.bat --dry-run
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\ef-bot.exe (
  echo Premiere utilisation : installation...
  call installer.bat auto || exit /b 1
)
.venv\Scripts\ef-bot.exe %*
pause
