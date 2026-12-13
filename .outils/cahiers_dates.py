"""Retrouve la date de publication (mois, année) de chaque numéro des Cahiers (les autres revues : revues.py).

Usage : python .outils/cahiers_dates.py      (appelé aussi à la fin de cahiers_index.py)

Méthode : on compte les « mois année » écrits dans chaque numéro (bas de page
« CAHIERS DU CINÉMA / NOVEMBRE 2001 », sommaire…). Les vieux numéros citent
souvent d'autres dates : on choisit, pour l'ensemble des numéros, la suite de
dates la mieux attestée qui avance avec les numéros. Les numéros sans date
fiable reçoivent une date estimée d'après leurs voisins (date_estimee = 1).
"""
import collections
import os
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cahiers_recherche import BASE  # noqa: E402

MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet",
        "aout", "septembre", "octobre", "novembre", "decembre"]
RX = re.compile(r"\b(" + "|".join(MOIS) + r")(?:\s*[-/]\s*(?:" + "|".join(MOIS) + r"))?"
                r"\s+(19[4-9]\d|20[0-3]\d)\b")
CANDIDATS = 6      # dates candidates gardées par numéro
FENETRE = 40       # nombre de numéros précédents examinés


def plat(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if not unicodedata.combining(c)).lower()


def main():
    base = sqlite3.connect(BASE)
    colonnes = {r[1] for r in base.execute("PRAGMA table_info(docs)")}
    for col in ("annee", "mois", "date_estimee"):
        if col not in colonnes:
            base.execute(f"ALTER TABLE docs ADD COLUMN {col} INTEGER")

    numeros = []
    for doc_id, numero in base.execute("SELECT id, numero FROM docs WHERE numero IS NOT NULL AND revue='cahiers'").fetchall():
        compte = collections.Counter()
        for (texte,) in base.execute("SELECT p.texte FROM rangs r JOIN pages p ON p.rowid = r.rang WHERE r.doc_id=?", (doc_id,)):
            for m in RX.finditer(plat(texte)):
                compte[int(m.group(2)) * 12 + MOIS.index(m.group(1))] += 1
        numeros.append((int(re.match(r"\d+", numero).group()), doc_id, compte.most_common(CANDIDATS)))
    numeros.sort()

    # Suite croissante de dates la mieux attestée (programmation dynamique).
    meilleur = []   # par numéro : liste de (score, date, (i_prec, k_prec))
    for i, (n, _, cands) in enumerate(numeros):
        lignes = []
        for date, nb in cands:
            choix = (nb, None)
            for j in range(max(0, i - FENETRE), i):
                ecart_num = n - numeros[j][0]
                for k, (s, d, _) in enumerate(meilleur[j]):
                    # la date avance, d'au plus ~3 mois par numéro d'écart (+ marge)
                    if d <= date <= d + 3 * ecart_num + 3 and s + nb > choix[0]:
                        choix = (s + nb, (j, k))
            lignes.append((choix[0], date, choix[1]))
        meilleur.append(lignes)

    fin = max(((s, i, k) for i, l in enumerate(meilleur) for k, (s, _, _) in enumerate(l)),
              default=None)
    sures = {}
    if fin:
        _, i, k = fin
        while i is not None:
            s, date, prec = meilleur[i][k]
            sures[i] = date
            i, k = prec if prec else (None, None)

    # Estimation des numéros restants d'après leurs voisins datés.
    connus = sorted(sures)
    for i, (n, doc_id, _) in enumerate(numeros):
        if i in sures:
            date, estimee = sures[i], 0
        else:
            avant = [j for j in connus if j < i]
            apres = [j for j in connus if j > i]
            if avant and apres:
                a, b = avant[-1], apres[0]
                na, nb_ = numeros[a][0], numeros[b][0]
                t = (n - na) / (nb_ - na) if nb_ != na else 0
                date = round(sures[a] + t * (sures[b] - sures[a]))
            elif avant:
                date = sures[avant[-1]] + (n - numeros[avant[-1]][0])
            elif apres:
                date = sures[apres[0]] - (numeros[apres[0]][0] - n)
            else:
                continue
            estimee = 1
        base.execute("UPDATE docs SET annee=?, mois=?, date_estimee=? WHERE id=?",
                     (date // 12, date % 12 + 1, estimee, doc_id))
    base.commit()
    nb_est = sum(1 for i in range(len(numeros)) if i not in sures)
    print(f"Dates : {len(numeros)} numéros, {len(numeros) - nb_est} lues dans le texte, "
          f"{nb_est} estimées d'après les voisins")


if __name__ == "__main__":
    main()
