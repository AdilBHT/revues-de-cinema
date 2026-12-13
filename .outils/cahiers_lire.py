"""Onglet « À lire » : la lecture du jour, la pile des pages gardées, ce qui est déjà lu.

  python .outils/cahiers_lire.py      la lecture du jour et la pile

Seulement des articles sur des films vus (pas de spoilers). « Lu » s'écrit dans la fiche du film,
section « Dans les revues » ; les lectures écartées sont dans .outils/cahiers_lectures.json.
"""
import datetime
import json
import math
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_films import FICHES, coffre, identifiant, mes_films  # noqa: E402
from cahiers_garder import (SECTION, Refus, _verrou, ajouter_lignes, doc_par_reference, ecrire,  # noqa: E402
                            faire_ligne, lire, ranger, retirer_ligne)

from revues import REVUES  # noqa: E402

ECARTES = os.path.join(ICI, "cahiers_lectures.json")
_annulations = {}      # jeton : (fiche, nouvelle ligne, ancienne ligne)


def _ecartes():
    try:
        with open(ECARTES, encoding="utf-8") as f:
            return json.load(f)["ecartes"]
    except (OSError, ValueError, KeyError):
        return {}


def _sauver_ecartes(d):
    with open(ECARTES + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump({"ecartes": {k: v for k, v in d.items() if v}}, f, ensure_ascii=False, indent=1)
    os.replace(ECARTES + ".tmp", ECARTES)


# ---------- choisir ----------
def _dans(refs, ref, x):
    """Une de ces pages (« 39/22 ») tombe-t-elle dans l'article ?"""
    return any(r == ref and x["page"] <= int(p) <= x["fin"] for r, p in (g.rsplit("/", 1) for g in refs))


def _envie(film, x, jour):
    """Les derniers films vus et les mieux notés d'abord, avec un peu de hasard qui change chaque jour."""
    try:
        age = (jour - datetime.date.fromisoformat(film["vu_le"])).days
    except (ValueError, TypeError, KeyError):
        age = 999
    hasard = random.Random(f"{jour}|{film['id']}").random()
    return (3 * math.exp(-max(age, 0) / 30) + 0.7 * float(film.get("note") or 2.5) + 0.5 * bool(film.get("coeur"))
            + 1.5 * x["epoque"] + 0.5 * (x["fin"] > x["page"]) - 1.5 * len(film["gardees"]) + 2.5 * hasard)


def lectures(jour=None):
    jour = jour or datetime.date.today()
    ranger()
    d, ecartes = mes_films(), _ecartes()
    propositions, pile, lues, attente = [], [], [], []
    for f in d["films"]:
        if f["etat"] != "vu":
            if f["gardees"]:
                attente.append({"titre": f["titre"], "annee": f["annee"], "nb": len(f["gardees"])})
            continue
        film = {k: f.get(k) for k in ("id", "titre", "annee", "realisateur", "r", "note", "vu_le", "fiche", "titres")}
        for x in f["notees"]:
            doc = doc_par_reference(x["ref"])
            if not doc:
                continue
            article = next((p for p in f["pages"] or [] if p["doc"] == doc["id"]), None)
            item = {"film": film, "doc": doc["id"], "ref": x["ref"], "numero": doc["numero"], "titre": doc["titre"],
                    "revue": doc["revue"], "langue": doc["langue"],
                    "date": doc["date"], "nb_pages": doc["nb_pages"], "page": x["page"], "fin": x["page"],
                    "type": {str(k): v for k, v in (article or {}).get("types_pages", {}).items()}.get(str(x["page"])), "epoque": False,
                    "toutes_pages": article["toutes_pages"] if article else [],
                    "types_pages": article["types_pages"] if article else {}, "mot": x["mot"], "lu_le": x["lu_le"]}
            (lues if x["lu_le"] else pile).append(item)
        # d'abord un article paru à la sortie ; sinon une revue au hasard, qui change chaque jour
        tirage = random.Random(f"{jour}|{f['id']}|revue")
        rangs = {r: tirage.random() for r in REVUES}
        for p in sorted(f["pages"] or [], key=lambda p: (not p["epoque"], rangs[p["revue"]])):
            ref = p["ref"]
            if not _dans(f["gardees"], ref, p) and not _dans(ecartes.get(f["id"], []), ref, p):
                propositions.append((_envie(f, p, jour), dict(p, film=film, ref=ref)))
                break          # un seul article par film ; le suivant viendra quand celui-ci sera lu
    propositions.sort(key=lambda x: -x[0])
    lues.sort(key=lambda x: x["lu_le"], reverse=True)
    pile.sort(key=lambda x: x["film"]["vu_le"] or "", reverse=True)
    return {"propositions": [x for _, x in propositions], "pile": pile, "lues": lues, "attente": attente,
            "ecartes": sum(map(len, ecartes.values())), "en_cours": d["en_cours"]}


# ---------- lu / pas intéressant ----------
def _film(id_film):
    f = next((f for f in coffre()[0] if identifiant(f) == id_film), None)
    if not f or f["etat"] != "vu":
        raise Refus("Ce film n'est plus dans tes films vus. Recharge la page.")
    return f


def marquer_lu(id_film, ref, page, mot=""):
    """Note la lecture dans la fiche : nouvelle ligne, ou « lu le … » ajouté à la page déjà gardée."""
    film, doc, page = _film(id_film), doc_par_reference(str(ref)), int(page)
    if not doc or not 1 <= page <= doc["nb_pages"]:
        raise Refus("Cette page n'existe pas.")
    mot = " ".join(str(mot).split())[:2000]
    lu = f" · lu le {datetime.date.today().isoformat()}"
    chemin = os.path.join(FICHES, film["fiche"] + ".md")
    if not os.path.exists(chemin):
        raise Refus("La fiche de ce film n'existe plus.")
    with _verrou:
        avant, nl = lire(chemin)
        marque = f"?lire={ref}&page={page})"
        ancienne = next((x for x in avant.splitlines() if marque in x), None)
        if ancienne is None:
            base, _, suite = faire_ligne(doc, page, mot).partition(marque)
            nouvelle = base + marque + lu + suite
            apres = ajouter_lignes(avant, nl, SECTION, [nouvelle])
        else:
            a, _, b = ancienne.partition(marque)
            nouvelle = a + marque + ("" if b.startswith(" · lu le ") else lu) + b.rstrip() + (f" — {mot}" if mot else "")
            lignes = avant.splitlines(keepends=True)
            n = next(i for i, x in enumerate(lignes) if marque in x)
            lignes[n] = lignes[n].replace(ancienne, nouvelle, 1)
            apres = "".join(lignes)
        if apres != avant:
            ecrire(chemin, apres)
        jeton = str(len(_annulations) + 1)
        _annulations[jeton] = (chemin, avant, apres, nouvelle, ancienne)
    return {"fiche": film["fiche"], "jeton": jeton}


def annuler_lu(jeton):
    if jeton not in _annulations:
        raise Refus("Trop tard pour annuler ici : enlève la ligne dans Obsidian.")
    chemin, avant, apres, nouvelle, ancienne = _annulations[jeton]
    with _verrou:
        texte, nl = lire(chemin)
        if texte == apres:
            rendu = avant
        elif ancienne is None:       # la fiche a changé entre-temps : on ne retire que notre ligne
            rendu = retirer_ligne(texte, nl, SECTION, nouvelle)
        else:
            rendu = texte.replace(nouvelle, ancienne, 1) if nouvelle in texte.splitlines() else None
        if rendu is None:
            raise Refus("La ligne a été modifiée entre-temps : enlève-la dans Obsidian.")
        ecrire(chemin, rendu)
        del _annulations[jeton]
    return {"ok": True}


def ecarter(id_film, ref, page, remettre=False):
    """« Pas intéressant » : ne plus proposer cet article."""
    _film(id_film)
    with _verrou:
        d, x = _ecartes(), f"{ref}/{int(page)}"
        liste = [y for y in d.get(id_film, []) if y != x]
        d[id_film] = liste if remettre else liste + [x]
        _sauver_ecartes(d)
    return {"ok": True}


def tout_remettre():
    with _verrou:
        _sauver_ecartes({})
    return {"ok": True}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = lectures()
    dire = lambda x: (f"{x['film']['titre']} : {x['titre']} ({x['date']}), p. {x['page']}"  # noqa: E731
                      + (f"-{x['fin']}" if x["fin"] > x["page"] else "") + (" — paru à la sortie" if x["epoque"] else ""))
    if d["propositions"]:
        print("Lecture du jour :", dire(d["propositions"][0]))
        print("Ensuite :", *("\n  " + dire(x) for x in d["propositions"][1:6]))
    print(f"Pile : {len(d['pile'])}", *("\n  " + dire(x) for x in d["pile"]))
    print(f"Déjà lues : {len(d['lues'])} ; films à voir avec des pages gardées : {len(d['attente'])}")


if __name__ == "__main__":
    main()
