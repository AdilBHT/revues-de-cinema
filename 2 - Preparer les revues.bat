@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
%PY% --version >nul 2>nul || set PY=py -3
echo Lecture des PDF...
%PY% .outils\cahiers_index.py
if errorlevel 1 goto fin
echo.
echo Le site est pret pour tous les PDF qui contiennent deja du texte.
echo Les pages scannees (de simples images) doivent etre lues par Windows.
echo C'est long, mais tu peux fermer la fenetre et relancer ce fichier plus tard :
echo il reprendra ou il en etait.
echo.
choice /c ON /m "Lire les pages scannees maintenant (O = oui, N = non)"
if errorlevel 2 goto fin
%PY% .outils\revues_scans.py
%PY% .outils\cahiers_index.py
:fin
echo.
pause
