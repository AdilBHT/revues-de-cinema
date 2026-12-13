#!/bin/bash
# Rend les PDF cherchables (Mac et Linux)
cd "$(dirname "$0")/.." || exit 1
PY=.outils/venv/bin/python
if [ ! -x "$PY" ]; then
  echo "Lance d'abord « 1 - Installer.sh »."
  exit 1
fi
[ "$(uname)" = Darwin ] && export SSL_CERT_FILE="$("$PY" -m certifi)"
echo "Lecture des PDF..."
"$PY" .outils/cahiers_index.py || exit 1
echo
echo "Le site est prêt pour tous les PDF qui contiennent déjà du texte."
echo "Les pages scannées (de simples images) doivent être lues à part."
echo "C'est long, mais tu peux arrêter avec Ctrl+C et relancer ce fichier plus tard :"
echo "il reprendra où il en était."
echo
read -r -p "Lire les pages scannées maintenant ? (o = oui, n = non) " reponse
case "$reponse" in
  [oOyY]*) "$PY" .outils/revues_scans.py && "$PY" .outils/cahiers_index.py ;;
esac
