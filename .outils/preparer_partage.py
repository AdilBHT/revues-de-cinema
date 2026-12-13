"""Avant d'envoyer le site sur GitHub : met à jour la liste « À écouter » fournie au départ aux autres.

  python .outils/preparer_partage.py

Copie ecoutes.json, ecoutes_choix.json et ecoutes_harvard.json dans « depart », sans les liens ajoutés à la main
depuis le site. Chacun part de cette copie, puis sa propre liste évolue de son côté (voir fichier_local, revues.py).
"""
import json
import os
import shutil
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import ecoutes  # noqa: E402
import ecoutes_harvard  # noqa: E402
from ecoutes_ajout import texte_choix  # noqa: E402

DEPART = os.path.join(ICI, "depart")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(DEPART, exist_ok=True)
    choix, liste = ecoutes.lire_choix(), ecoutes.charger()
    ajoutes = {v["id"] for v in choix["videos"] if v.get("ajoute")}
    choix["videos"] = [v for v in choix["videos"] if v["id"] not in ajoutes]
    tout = {k: e for k, e in liste["ecoutes"].items() if k not in ajoutes and not e.get("ajoute")}
    with open(os.path.join(DEPART, "ecoutes.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"maj": liste["maj"], "ecoutes": tout}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(DEPART, "ecoutes_choix.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(texte_choix(choix))
    shutil.copyfile(ecoutes_harvard.GARDE, os.path.join(DEPART, "ecoutes_harvard.json"))
    print(f"{len(tout)} émissions dans la liste de départ ({len(ajoutes)} lien(s) à toi laissé(s) de côté)")


if __name__ == "__main__":
    main()
