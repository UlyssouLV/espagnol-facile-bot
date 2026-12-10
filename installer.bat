@echo off
rem Installe tout ce quil faut pour ef-bot (Windows). Double-clic, une seule fois.
setlocal
cd /d "%~dp0"

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Il faut Python 3.10 ou plus recent : https://www.python.org/downloads/
  echo Pense a cocher "Add python.exe to PATH" pendant linstallation.
  pause
  exit /b 1
)

if not exist .venv %PY% -m venv .venv || goto :erreur
echo Installation des bibliotheques Python...
.venv\Scripts\python -m pip install --quiet --upgrade pip || goto :erreur
.venv\Scripts\python -m pip install --quiet -e ".[dev]" || goto :erreur
echo Installation de Chromium (peut prendre une minute)...
.venv\Scripts\python -m playwright install chromium || goto :erreur
echo Verification...
.venv\Scripts\python -m pytest -q || goto :erreur
echo.
echo Installation terminee. Pour lancer : double-clic sur lancer.bat
if "%~1"=="" pause
exit /b 0

:erreur
echo.
echo Linstallation a echoue : lis le message ci-dessus.
pause
exit /b 1
