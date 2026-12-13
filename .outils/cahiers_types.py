"""Repère les pages d'entretien et les pages de liste (palmarès, tops, index,
tableaux d'étoiles) dans l'index des revues.

Usage : python .outils/cahiers_types.py      (appelé aussi à la fin de cahiers_index.py)

Le type « critique / article » ou « simple mention » dépend du film cherché :
il est décidé au moment de la recherche (cahiers_recherche.py).
"""
import os
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cahiers_recherche import BASE  # noqa: E402

RX_QUESTION_REPONSE = re.compile(r"\?\s*[—–]\s")            # « …vous ? — Je… »
RX_DEBUT_ENTRETIEN = re.compile(r"entretien avec|propos recueillis|entretien realise")
RX_NUMERO = re.compile(r"(?<![\d,.’'])(\d{1,2})\s?[.)]?\s+(?=[A-ZÀ-ÖØ-Ý«\"“])")
RX_MOTS_LISTE = re.compile(r"top ten|top 10|palmares|dix meilleurs|conseil des dix|"
                           r"meilleurs films|liste des films|films sortis")
# revues en anglais
RX_DEBUT_INTERVIEW = re.compile(r"interview(?:s|ed)? (?:with|by)|in conversation with|talks (?:to|with|about)|an interview|interview:")
RX_LISTE_ANGLAIS = re.compile(r"top ten|top 10|ten best|best films|films of the year|index to|critics.? poll|greatest films")
RX_CRITIQUE_ANGLAIS = re.compile(r"synopsis|reviewed by|credits and synopsis")


def plat(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if not unicodedata.combining(c)).lower()


def nb_listes(texte):
    """Nombre de numérotations 1, 2, 3, 4, 5… qui se suivent dans la page."""
    listes, attendu, suite = 0, 1, 0
    for m in RX_NUMERO.finditer(texte):
        n = int(m.group(1))
        if n == attendu:
            suite, attendu = suite + 1, attendu + 1
        elif n == 1:
            suite, attendu = 1, 2
        else:
            continue
        if suite == 5:
            listes += 1
    return listes


def type_page(texte, anglais=False):
    p = plat(texte)
    if anglais and RX_CRITIQUE_ANGLAIS.search(p) and "poll" not in p[:200]:
        return None                # générique et résumé à côté d'une critique : pas une liste
    rx_liste = RX_LISTE_ANGLAIS if anglais else RX_MOTS_LISTE
    listes = nb_listes(texte)
    # filmographies, index, génériques : des parenthèses partout (acteurs, années…)
    parentheses = texte.count("(") * 1000 / max(1, len(texte))
    if (parentheses >= 8 and len(texte) >= 2000) or listes >= 6 or \
            (listes >= 1 and rx_liste.search(p)):
        return "liste"
    if len(RX_QUESTION_REPONSE.findall(texte)) >= 2:
        return "entretien"
    return None


def main():
    base = sqlite3.connect(BASE)
    base.execute("DROP TABLE IF EXISTS page_types")
    base.execute("CREATE TABLE page_types(doc_id INTEGER, page INTEGER, type TEXT, "
                 "PRIMARY KEY(doc_id, page))")
    lignes = []
    for doc_id, anglais in base.execute("SELECT id, langue='en' FROM docs").fetchall():
        pages = base.execute("SELECT r.page, p.texte FROM rangs r JOIN pages p ON p.rowid = r.rang "
                             "WHERE r.doc_id=? ORDER BY r.page", (doc_id,)).fetchall()
        types = {p: type_page(t, anglais) for p, t in pages}
        textes = dict(pages)
        # un entretien moderne s'annonce en titre (« Entretien avec… ») ou en haut
        # de page (rubrique « ENTRETIEN »)
        for p, t in pages:
            if types[p] is None:
                debut = plat(t[:400])
                if (RX_DEBUT_INTERVIEW if anglais else RX_DEBUT_ENTRETIEN).search(debut) or \
                        ("interview" if anglais else "entretien") in debut[:60]:
                    types[p] = "entretien"

        # puis il se poursuit sur les pages voisines qui enchaînent les questions
        def questions(p):
            t = textes.get(p, "")
            return t.count("?") >= 3 or bool(RX_QUESTION_REPONSE.search(t))

        for p in [p for p, t in types.items() if t == "entretien"]:
            for pas in (1, -1):
                voisin = p + pas
                while voisin in textes and abs(voisin - p) <= 8 and types[voisin] is None \
                        and questions(voisin):
                    types[voisin] = "entretien"
                    voisin += pas
        lignes += [(doc_id, p, t) for p, t in types.items() if t]
    base.executemany("INSERT INTO page_types VALUES(?,?,?)", lignes)
    base.commit()
    compte = dict(base.execute("SELECT type, COUNT(*) FROM page_types GROUP BY type").fetchall())
    total, = base.execute("SELECT COUNT(*) FROM pages").fetchone()
    print(f"Types de pages : {compte.get('entretien', 0)} entretiens, "
          f"{compte.get('liste', 0)} listes, sur {total} pages")


if __name__ == "__main__":
    main()
