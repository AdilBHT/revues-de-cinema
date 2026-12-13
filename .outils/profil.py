"""Résumé du profil cinéma, pour choisir le prochain film.

Usage : python .outils/profil.py   (depuis la racine du coffre)
Affiche : derniers films vus, coups de cœur, réalisateurs, ressentis, thèmes,
et la taille de la watchlist.
"""
import glob, os, re, sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def champ(fm, cle):
    m = re.search(r"^" + cle + r":[ \t]*(.*)$", fm, re.M)
    return m.group(1).strip() if m else ""


def liste(valeur):
    return re.findall(r'"\[?\[?([^"\]]+)\]?\]?"', valeur)


films = []
for f in glob.glob(os.path.join(ROOT, "Films", "*.md")):
    texte = open(f, encoding="utf-8").read()
    fm = texte.split("---")[1]
    note = champ(fm, "note").replace("/5", "")
    critique = re.search(r"## Ce que j.ai ressenti\n(.*?)\n## ", texte, re.S)
    films.append({
        "titre": os.path.basename(f)[:-3],
        "annee": champ(fm, "annee"),
        "vu_le": champ(fm, "vu_le") or "-",
        "note": float(note) if note else None,
        "coeur": champ(fm, "coup_de_coeur") == "true",
        "reals": liste(champ(fm, "realisateur")),
        "ressentis": liste(champ(fm, "ressentis")),
        "themes": liste(champ(fm, "themes")),
        "critique": (critique.group(1).strip() if critique else "").replace("\n", " "),
    })

films.sort(key=lambda x: x["vu_le"], reverse=True)

print(f"== {len(films)} films vus\n")
print("== 20 derniers vus (le plus récent en haut)")
for x in films[:20]:
    crit = x["critique"][:90]
    print(f"  {x['vu_le']}  {x['titre']} ({x['annee']}) — {', '.join(x['reals'])} — {x['note']}/5  {crit}")

print("\n== Coups de cœur et 5/5")
for x in films:
    if x["coeur"] or x["note"] == 5:
        print(f"  {x['titre']} ({x['annee']}) — {', '.join(x['reals'])}")

par_real = defaultdict(list)
for x in films:
    for r in x["reals"]:
        par_real[r].append(x)
print("\n== Réalisateurs vus 2 fois ou plus (moyenne, dernier vu)")
for r, fs in sorted(par_real.items(), key=lambda kv: -len(kv[1])):
    if len(fs) < 2:
        continue
    notes = [f["note"] for f in fs if f["note"] is not None]
    moy = sum(notes) / len(notes) if notes else 0
    print(f"  {r}: {len(fs)} films, {moy:.1f}/5, dernier {max(f['vu_le'] for f in fs)}")

for nom, cle in (("Ressentis", "ressentis"), ("Thèmes", "themes")):
    c = Counter(v for x in films for v in x[cle])
    print(f"\n== {nom} : " + ", ".join(f"{k} ({n})" for k, n in c.most_common()))

liste_a_voir = os.path.join(ROOT, "À voir.md")
watch = open(liste_a_voir, encoding="utf-8").read() if os.path.exists(liste_a_voir) else ""
print(f"\n== Watchlist : {watch.count('- [ ]')} films à voir ({watch.count('- [x]')} cochés)")
