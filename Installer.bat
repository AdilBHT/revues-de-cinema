@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>nul || set PY=py -3
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
if errorlevel 1 (
  echo Il faut Python 3.11 ou plus : https://www.python.org/downloads/
  echo Coche "Add python.exe to PATH" pendant l'installation, puis relance ce fichier.
  pause
  exit /b 1
)
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo L'installation a rate. Verifie ta connexion internet, puis relance ce fichier.
  pause
  exit /b 1
)
%PY% .outils\installer.py %*
pause
