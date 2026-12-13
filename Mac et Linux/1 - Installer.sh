#!/bin/bash
# Installe le site (Mac et Linux). Se lance dans le Terminal : bash "1 - Installer.sh"
cd "$(dirname "$0")/.." || exit 1
PYTHON=""
for p in python3 python3.14 python3.13 python3.12 python3.11 /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    PYTHON="$p"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "Il faut Python 3.11 ou plus. Suis l'étape 1 du tuto, puis relance ce fichier."
  exit 1
fi
# les modules vont dans un dossier à part : rien n'est changé dans le Python du système
if [ ! -x .outils/venv/bin/pip ]; then
  rm -rf .outils/venv
  if ! "$PYTHON" -m venv .outils/venv; then
    rm -rf .outils/venv
    echo
    echo "Il manque un module de Python. Sur Ubuntu, Debian ou Mint, lance :"
    echo "  sudo apt install python3-venv"
    echo "puis relance ce fichier."
    exit 1
  fi
fi
if ! .outils/venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt; then
  echo "L'installation a raté. Vérifie ta connexion internet, puis relance ce fichier."
  exit 1
fi
.outils/venv/bin/python .outils/installer.py "$@"
