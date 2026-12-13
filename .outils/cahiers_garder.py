"""Garder une page d'une revue dans le coffre Obsidian.

Film vu        : une ligne dans la section « Dans les revues » de sa fiche.
Film pas vu    : une ligne dans « À lire après le film.md » (pour éviter les spoilers).
                 Elle passe dans la fiche dès que celle-ci existe.

  python .outils/cahiers_garder.py      range dans les fiches les pages des films vus depuis

Le reste des fiches n'est jamais touché : on ajoute des lignes dans cette section, rien d'autre.
"""
import os
import re
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_films import A_LIRE, FICHES, _infos_titres, cle, coffre, identifiant  # noqa: E402
from cahiers_recherche import doc_par_reference  # noqa: E402
from revues import PORT  # noqa: E402

SITE = f"http://127.0.0.1:{PORT}/"
SECTION = "## Dans les revues"
ENTETE = """---
type: liste
tags: [a-lire]
---

# À lire après le film

Pages de revues gardées pour des films pas encore vus. Elles passent toutes seules dans la fiche du film une fois qu'il est vu.
"""
TITRE_FILM = re.compile(r"## (?:\[(?P<t1>[^\]]+)\]\((?P<lien>[^)]+)\)|(?P<t2>.+?))(?: \((?P<annee>\d{4})\))?\s*$")
_verrou = threading.RLock()


class Refus(Exception):
    """Message à montrer tel quel à l'écran."""


# ---------- fichiers : même encodage et mêmes fins de ligne qu'avant ----------
def lire(chemin):
    with open(chemin, encoding="utf-8", newline="") as f:
        t = f.read()
    nl = "\r\n" if "\r\n" in t else "\n"
    return t, nl


def ecrire(chemin, texte):
    """Écrit à côté puis remplace : une coupure ne peut pas laisser une fiche à moitié écrite."""
    temp = os.path.join(ICI, "garder.tmp")
    with open(temp, "w", encoding="utf-8", newline="") as f:
        f.write(texte)
    os.replace(temp, chemin)


def _bornes(texte, titre):
    """(début du titre, fin de section) de la section `titre`, ou None."""
    m = re.search(r"^" + re.escape(titre) + r"[ \t]*\r?$", texte, re.M)
    if not m:
        return None
    suite = re.search(r"^#{1,2} ", texte[m.end():], re.M)
    return m.start(), (m.end() + suite.start() if suite else len(texte))


def ajouter_lignes(texte, nl, titre, lignes):
    """Ajoute les lignes à la fin de la section (créée en fin de fichier si besoin), sans répéter une ligne identique."""
    b = _bornes(texte, titre)
    if not b:
        debut = texte if not texte or texte.endswith("\n") else texte + nl
        return debut + nl + titre + nl + "".join(x + nl for x in lignes)
    avant, section, apres = texte[:b[0]], texte[b[0]:b[1]], texte[b[1]:]
    nouvelles = [x for x in lignes if x not in section.splitlines()]
    corps = section.rstrip("\r\n \t")
    blancs = section[len(corps):] or nl
    return avant + corps + nl + "".join(x + nl for x in nouvelles) + blancs.replace(nl, "", 1) + apres


def retirer_ligne(texte, nl, titre, ligne):
    """Enlève exactement cette ligne de la section ; la section aussi si elle devient vide."""
    b = _bornes(texte, titre)
    if not b or (ligne + nl) not in texte[b[0]:b[1]]:
        return None
    section = texte[b[0]:b[1]].replace(ligne + nl, "", 1)
    if section.strip() == titre:
        return (texte[:b[0]].removesuffix(nl) if b[1] == len(texte) else texte[:b[0]]) + texte[b[1]:]
    return texte[:b[0]] + section + texte[b[1]:]


# ---------- description d'une page ----------
def reference(doc):
    """« 39 » pour le n°39 des Cahiers, « positif-299 »… ; « id2 » pour les livres, qui n'ont pas de numéro."""
    return doc["ref"]


def faire_ligne(doc, page, mot):
    nom = doc["titre"]
    texte = " · ".join(x for x in (nom, doc["date"], f"p. {page}") if x).replace("[", "(").replace("]", ")")
    mot = " ".join(mot.split())[:2000]
    return f"- [{texte}]({SITE}?lire={reference(doc)}&page={page})" + (f" — {mot}" if mot else "")


# ---------- garder / annuler ----------
def _titre_liste(film):
    t = film["titre"].replace("[", "(").replace("]", ")")
    an = f" ({film['annee']})" if film.get("annee") else ""
    return f"## [{t}]({film['lien']}){an}" if film.get("lien") else f"## {t}{an}"


def _cible(id_film, titre):
    """(chemin, titre de section, nom à afficher)"""
    film = None
    if id_film:
        film = next((f for f in coffre()[0] if identifiant(f) == id_film), None)
        if not film:
            raise Refus("Ce film n'est plus dans ton coffre. Recharge la page.")
        if film["etat"] == "vu":
            return os.path.join(FICHES, film["fiche"] + ".md"), SECTION, film["fiche"]
    titre = " ".join((titre or "").split())[:200].lstrip("#").strip()
    if not film and not cle(titre):
        raise Refus("Indique d'abord le film.")
    return A_LIRE, _titre_liste(film or {"titre": titre}), None


def garder(ref, page, id_film="", titre="", mot=""):
    doc = doc_par_reference(str(ref))
    page = int(page)
    if not doc or not 1 <= page <= doc["nb_pages"]:
        raise Refus("Cette page n'existe pas.")
    with _verrou:
        chemin, section, fiche = _cible(id_film, titre)
        if os.path.exists(chemin):
            avant, nl = lire(chemin)
        elif chemin == A_LIRE:
            avant, nl = ENTETE.replace("\n", "\r\n"), "\r\n"
        else:
            raise Refus("La fiche de ce film n'existe plus.")
        ligne = faire_ligne(doc, page, mot)
        b = _bornes(avant, section)
        deja = bool(b) and f"?lire={reference(doc)}&page={page})" in avant[b[0]:b[1]]
        if not deja:
            ecrire(chemin, ajouter_lignes(avant, nl, section, [ligne]))
    return {"deja": deja, "ligne": ligne, "fiche": fiche}


def annuler(ligne, id_film="", titre=""):
    """Retire la ligne qui vient d'être ajoutée, si elle n'a pas été modifiée depuis."""
    with _verrou:
        chemin, section, _ = _cible(id_film, titre)
        if os.path.exists(chemin):
            avant, nl = lire(chemin)
            apres = retirer_ligne(avant, nl, section, ligne)
            if apres is not None:
                if chemin == A_LIRE and apres.split() == ENTETE.split():
                    os.remove(chemin)      # la liste n'avait été créée que pour cette page
                else:
                    ecrire(chemin, apres)
                return {"ok": True}
    raise Refus("La ligne a été modifiée entre-temps : enlève-la dans Obsidian.")


# ---------- films vus depuis ----------
def _fiche_de(m, vus, liens):
    """La fiche du film d'une section de la liste, s'il n'y a aucun doute."""
    lien, titre, an = m["lien"], m["t1"] or m["t2"], m["annee"]
    if lien:
        for f in vus:
            s = re.search(r"/film/([^/]+)", f["lien"])
            if f["lien"] == lien or (s and s.group(1) == liens.get(lien)):
                return f
    memes = [f for f in vus if cle(titre) in {cle(t) for t in f["titres"]}
             and (not an or not f["annee"] or abs(f["annee"] - int(an)) <= 1)]
    return memes[0] if len(memes) == 1 else None


def ranger():
    """Déplace vers les fiches les pages des films vus depuis. Renvoie les titres rangés."""
    if not os.path.exists(A_LIRE):
        return []
    faits = []
    with _verrou:
        texte, nl = lire(A_LIRE)
        morceaux = re.split(r"(?m)^(?=## )", texte)
        vus, liens = [f for f in coffre()[0] if f["etat"] == "vu"], _infos_titres()[0]
        for n, bloc in enumerate(morceaux):
            lignes = bloc.splitlines()
            m = TITRE_FILM.match(lignes[0]) if lignes and lignes[0].startswith("## ") else None
            f = _fiche_de(m, vus, liens) if m else None
            contenu = [x for x in lignes[1:] if x.strip()]
            if not f or not contenu:
                continue
            chemin = os.path.join(FICHES, f["fiche"] + ".md")
            avant, nl_fiche = lire(chemin)
            ecrire(chemin, ajouter_lignes(avant, nl_fiche, SECTION, contenu))
            morceaux[n] = None
            faits.append(f["fiche"])
        if faits:
            reste = "".join(x for x in morceaux if x is not None)
            ecrire(A_LIRE, reste.rstrip("\r\n") + nl)
    return faits


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    faits = ranger()
    print("Rangé dans les fiches : " + ", ".join(faits) if faits else "Rien à ranger.")


if __name__ == "__main__":
    main()
