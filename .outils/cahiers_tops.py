"""Tops annuels des Cahiers du cinéma, croisés avec le coffre Obsidian.

Les listes sont dans cahiers_tops.txt (recopiées des numéros, avec numéro et page).
Le croisement est refait à chaque appel : une nouvelle fiche film est donc prise en compte tout de suite.

  python .outils/cahiers_tops.py                résumé par année
  python .outils/cahiers_tops.py 1998           le top d'une année
  python .outils/cahiers_tops.py --avoir        films des tops qui sont dans « À voir »
  python .outils/cahiers_tops.py --vus          films des tops déjà vus
"""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_films import cle, coffre, nom_court  # noqa: E402
from cahiers_recherche import connexion  # noqa: E402

LISTES = os.path.join(ICI, "cahiers_tops.txt")


def titre_recherche(titre):
    t = re.sub(r"\s*\([^)]*\)", "", titre)
    return re.split(r" – ", t)[0].replace("…", "").strip(" !?")


def lire_listes():
    annees, trous, courante = [], [], None
    with open(LISTES, encoding="utf-8") as f:
        for n, ligne in enumerate(f, 1):
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#"):
                continue
            c = [x.strip() for x in ligne.lstrip("=-").split("|")]
            if ligne[0] == "=":
                courante = {"annee": int(c[0]), "numero": c[1], "page": int(c[2]), "type": c[3],
                            "note": c[4] if len(c) > 4 else "", "films": []}
                annees.append(courante)
            elif ligne[0] == "-":
                a = [int(x) for x in c[0].split("-")]
                trous.append({"de": a[0], "a": a[-1], "numero": c[1],
                              "page": int(c[2]) if c[2] else None, "note": c[3]})
            else:
                if courante is None or len(c) < 3:
                    raise ValueError(f"cahiers_tops.txt, ligne {n} illisible : {ligne}")
                autres = [x.strip() for x in c[3].split(";") if x.strip()] if len(c) > 3 else []
                courante["films"].append({
                    "rang": int(c[0]), "titre": c[1], "realisateur": c[2], "autres": autres,
                    "annee_film": int(c[4]) if len(c) > 4 and c[4] else None,
                    "q": titre_recherche(c[1]), "r": nom_court(c[2])})
    return annees, trous


def index_coffre():
    """Deux dictionnaires titre -> [(année, film)] : films vus, films à voir."""
    vus, a_voir = {}, {}
    for f in coffre()[0]:
        for t in {cle(t) for t in f["titres"]}:
            (vus if f["etat"] == "vu" else a_voir).setdefault(t, []).append((f["annee"], f))
    return vus, a_voir


def _chercher(index, film, annee_top):
    # un film sort en France l'année du top ou peu après sa production ; sinon l'année est précisée
    a = film["annee_film"]
    de, a_ = (a - 1, a + 1) if a else (annee_top - 4, annee_top + 1)
    for t in [film["titre"], film["q"], *film["autres"]]:
        for an, infos in index.get(cle(t), []):
            if an is None or de <= an <= a_:
                return infos
    return None


def tops():
    annees, trous = lire_listes()
    vus, a_voir = index_coffre()
    b = connexion()
    try:
        docs = {n: i for i, n in b.execute("select id, numero from docs where numero is not null and revue='cahiers'")}
    finally:
        b.close()
    for an in annees + trous:
        an["doc"] = docs.get(an["numero"])
    for an in annees:
        for f in an["films"]:
            vu = _chercher(vus, f, an["annee"])
            prevu = None if vu else _chercher(a_voir, f, an["annee"])
            f["etat"] = "vu" if vu else "avoir" if prevu else "non"
            if vu:
                f.update(note=vu["note"], coeur=vu["coeur"], fiche=vu["fiche"])
            elif prevu:
                f["lien"] = prevu["lien"]
    return {"annees": annees, "trous": trous}


def _afficher(f, an=None):
    marque = {"vu": f"✔ vu {f.get('note') or '(sans note)'}", "avoir": "☐ à voir", "non": ""}[f["etat"]]
    print(f"{str(an) + '  ' if an else ''}{f['rang']:>2}. {f['titre']} ({f['realisateur']})  {marque}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d, args = tops(), sys.argv[1:]
    etat = "avoir" if "--avoir" in args else "vu" if "--vus" in args else None
    if etat:
        for an in d["annees"]:
            for f in an["films"]:
                if f["etat"] == etat:
                    _afficher(f, an["annee"])
        return
    if args:
        an = next((x for x in d["annees"] if str(x["annee"]) == args[0]), None)
        if not an:
            t = next((x for x in d["trous"] if args[0].isdigit() and x["de"] <= int(args[0]) <= x["a"]), None)
            print(t["note"] if t else "Pas de top pour cette année.")
            return
        qui = "rédaction" if an["type"] == "redaction" else "lecteurs"
        print(f"Top {an['annee']} ({qui}) — n°{an['numero']}, page {an['page']}. {an['note']}")
        for f in an["films"]:
            _afficher(f)
        return
    for an in d["annees"]:
        n = {e: sum(f["etat"] == e for f in an["films"]) for e in ("vu", "avoir")}
        print(f"{an['annee']}  n°{an['numero']} p. {an['page']}  {len(an['films'])} films, "
              f"{n['vu']} vus, {n['avoir']} à voir{'  (lecteurs)' if an['type'] == 'lecteurs' else ''}")
    for t in d["trous"]:
        print(f"{t['de']}{'-' + str(t['a']) if t['a'] != t['de'] else ''}  — {t['note']}")


if __name__ == "__main__":
    main()
