@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>nul || set PY=py -3
%PY% .outils\importer_letterboxd.py %1
echo.
pause
