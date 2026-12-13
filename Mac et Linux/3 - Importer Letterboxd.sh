#!/bin/bash
# Importe un export Letterboxd (Mac et Linux)
cd "$(dirname "$0")/.." || exit 1
PY=.outils/venv/bin/python
if [ ! -x "$PY" ]; then
  echo "Lance d'abord « 1 - Installer.sh »."
  exit 1
fi
[ "$(uname)" = Darwin ] && export SSL_CERT_FILE="$("$PY" -m certifi)"
"$PY" .outils/importer_letterboxd.py "$@"
