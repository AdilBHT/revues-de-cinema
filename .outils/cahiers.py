"""Cherche un film (ou n'importe quel texte) dans l'index des revues.

Chercher :
    python .outils/cahiers.py "Mulholland Drive"
    python .outils/cahiers.py "Mulholland Drive" -r Lynch     (réalisateur : classe mieux)
    python .outils/cahiers.py "Mulholland Drive" -n 20        (plus de numéros par revue)
    python .outils/cahiers.py "Mulholland Drive" --revue positif sas     (cahiers, positif, presence, gazette, sas, scope)
Ouvrir une page :
    python .outils/cahiers.py ouvrir 550 11                    (numéro des Cahiers, page du PDF)
    python .outils/cahiers.py ouvrir positif-299 12            (autre revue : la référence donnée par la recherche)
    python .outils/cahiers.py ouvrir "jacques tati" 40         (livre bonus)
"""
import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cahiers_recherche import doc_par_nom, num_tri, rechercher  # noqa: E402
from revues import REVUES  # noqa: E402

NOMS_TYPES = {"critique": "critique / article", "entretien": "entretien",
              "liste": "liste / palmarès", "mention": "simple mention"}
NAVIGATEURS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
]


def chercher(args):
    res = rechercher(args.film, args.realisateur, args.tri, args.type, args.de, args.a, revues=args.revue)
    docs = res["docs"]
    if not docs:
        print(f"Aucune page ne mentionne « {args.film} ».")
        return
    print(f"« {args.film} » : {res['nb_pages']} pages dans {len(docs)} PDF"
          + (f" (seulement les pages où « {args.realisateur} » est cité)" if res["filtre"] else "")
          + (" (recherche approchée : mots proches, pas l'expression exacte)" if res["approx"] else ""))
    if len(res["titres"]) > 1:
        print("Cherché aussi sous : " + ", ".join(res["titres"][1:]))
    if res["homonymes"]:
        print("Plusieurs films portent ce titre, préciser -r : " + ", ".join(h["nom"] for h in res["homonymes"]))
    print()
    for code, revue in REVUES.items():
        les = [d for d in docs if d["revue"] == code]
        if les:
            print(f"===== {revue['nom']} : {len(les)} numéro{'s' if len(les) > 1 else ''} =====")
            montrer(les, args)


def montrer(docs, args):
    for d in docs[:args.n]:
        date = f" ({d['date']})" if d["date"] else ""
        ref = "" if d["revue"] == "cahiers" else f" [{d['ref']}]"
        print(f"## {d['titre']}{date}{ref} — pages {', '.join(map(str, d['toutes_pages']))}")
        for p in d["pages"][:args.pages]:
            n = p["mentions"]
            marque = f"{NOMS_TYPES[p['type']]}, {n} mention{'s' if n > 1 else ''}" \
                + (", réalisateur cité" if p["realisateur"] else "")
            print(f"  p.{p['page']} ({marque}) : {p['extrait']}")
        print()
    reste = docs[args.n:]
    if reste:
        montres = sorted(reste[:args.autres], key=lambda d: (d["annee"] or 0, num_tri(d["numero"])))
        nom = lambda d: f"{d['numero']} {d['annee'] or ''}".strip() if d["numero"] else d["date"] or d["titre"]  # noqa: E731
        ligne = ", ".join(f"{nom(d)} (p.{','.join(map(str, d['toutes_pages']))})" for d in montres)
        plus = len(reste) - len(montres)
        print("Autres (moins pertinents) : " + ligne + (f" … et {plus} autres numéros" if plus > 0 else "") + "\n")


def ouvrir(args):
    doc = doc_par_nom(args.doc)
    if not doc:
        sys.exit(f"Pas de PDF « {args.doc} » dans l'index.")
    url = Path(doc["chemin"]).as_uri() + f"#page={args.page}"
    nav = next((n for n in NAVIGATEURS if os.path.exists(n)), None)
    if nav:
        subprocess.Popen([nav, url])
    elif sys.platform == "win32":
        os.startfile(doc["chemin"])
    else:
        webbrowser.open(url)
    print(f"Ouvert : {doc['titre']}, page {args.page}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] == "ouvrir":
        p = argparse.ArgumentParser(prog="cahiers.py ouvrir")
        p.add_argument("cmd")
        p.add_argument("doc", help="numéro des Cahiers (550), référence (positif-299, sas-1964-ete) ou titre du livre")
        p.add_argument("page", type=int, nargs="?", default=1)
        ouvrir(p.parse_args())
        return
    p = argparse.ArgumentParser(description="Recherche dans les revues de cinéma")
    p.add_argument("film")
    p.add_argument("-r", "--realisateur")
    p.add_argument("-n", type=int, default=4, help="nombre de numéros détaillés par revue")
    p.add_argument("--revue", nargs="+", choices=list(REVUES), help="seulement ces revues")
    p.add_argument("--pages", type=int, default=2, help="extraits par PDF")
    p.add_argument("--autres", type=int, default=25, help="nombre de PDF listés en plus")
    p.add_argument("--tri", choices=["pertinence", "ancien", "recent"], default="pertinence")
    p.add_argument("--type", choices=list(NOMS_TYPES), help="ne garder qu'un type de page")
    p.add_argument("--de", type=int, help="année de publication minimale")
    p.add_argument("--a", type=int, help="année de publication maximale")
    chercher(p.parse_args())


if __name__ == "__main__":
    main()
