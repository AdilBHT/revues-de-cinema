"""Importe un export Letterboxd dans la Cinémathèque Obsidian.

Usage : python import_letterboxd.py <dossier_export_dezippe> <meta.json> <coffre>

- Ne remplace jamais une fiche film qui existe déjà (relancer = n'ajoute que les nouveaux films).
- Les ressentis / thèmes déduits des critiques sont dans mapping.json, à côté de ce script (facultatif).
"""
import csv, json, os, re, sys
from collections import defaultdict

export, meta_path, vault = sys.argv[1:4]
here = os.path.dirname(os.path.abspath(__file__))
mapping = {"titres_fr": {}, "films": {}}
if os.path.exists(os.path.join(here, "mapping.json")):
    mapping = json.load(open(os.path.join(here, "mapping.json"), encoding="utf-8"))
FR = mapping["titres_fr"]          # "Name|Year" -> titre français
FEEL = mapping["films"]            # "Name|Year" -> {ressentis, themes, ou, avec}
meta = json.load(open(meta_path, encoding="utf-8"))

def read(name):
    p = os.path.join(export, name)
    return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []

def key(r):
    return f"{r['Name']}|{r['Year']}"

def safe(s):
    s = s.replace(":", " -").replace("?", "").replace("/", "-")
    s = re.sub(r'[\\*"<>|#^\[\]]', "", s)
    return re.sub(r"\s+", " ", s).strip().rstrip(".")

def yaml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def yaml_list(items):
    return "[" + ", ".join(yaml_str(i) for i in items) + "]"

watched = read("watched.csv")
ratings = {r["Letterboxd URI"]: r["Rating"] for r in read("ratings.csv")}
likes = {key(r) for r in read("likes/films.csv")}
diary = defaultdict(list)
for r in read("diary.csv"):
    diary[key(r)].append(r)
reviews = defaultdict(list)
for r in read("reviews.csv"):
    reviews[key(r)].append(r)

# Titres en double (ex. Aladdin 1992 / 2019) -> on ajoute l'année
names = defaultdict(int)
for r in watched:
    names[FR.get(key(r), r["Name"])] += 1

def title_of(r):
    t = FR.get(key(r), r["Name"])
    if names[t] > 1:
        t = f"{t} ({r['Year']})"
    return safe(t)

films = []
for r in watched:
    k = key(r)
    m = meta.get(r["Letterboxd URI"], {})
    entries = sorted(diary.get(k, []), key=lambda d: d["Watched Date"])
    dates = [d["Watched Date"] for d in entries if d["Watched Date"]]
    films.append({
        "k": k, "name": r["Name"], "year": r["Year"], "title": title_of(r),
        "uri": m.get("url") or r["Letterboxd URI"],
        "directors": m.get("directors", []), "genres": m.get("genres", []),
        "countries": m.get("countries", []),
        "rating": ratings.get(r["Letterboxd URI"], ""), "liked": k in likes,
        "dates": dates, "reviews": reviews.get(k, []), **FEEL.get(k, {}),
    })

by_title = {f["title"] for f in films}
os.makedirs(os.path.join(vault, "Films"), exist_ok=True)
created = 0

def links(items):
    return "\n".join(f"- [[{i}]]" for i in items) if items else "- "

for f in films:
    path = os.path.join(vault, "Films", f["title"] + ".md")
    if os.path.exists(path):
        continue
    ress, themes = f.get("ressentis", []), f.get("themes", [])
    aliases = [f["name"]] if f["name"] != f["title"] else []
    real = ", ".join(f'"[[{d}]]"' for d in f["directors"])
    rev = "\n\n".join(r["Review"].strip() for r in f["reviews"])
    rev_block = "\n".join("> " + l if l.strip() else ">" for l in rev.splitlines()) if rev else ""
    fm = [
        "---", "type: film",
        f"titre: {yaml_str(f['title'])}",
        f"titre_original: {yaml_str(f['name'])}",
        f"aliases: {yaml_list(aliases)}",
        f"realisateur: [{real}]",
        f"annee: {f['year']}",
        f"vu_le: {f['dates'][-1] if f['dates'] else ''}",
        f"visionnages: {yaml_list(f['dates'])}" if len(f["dates"]) > 1 else None,
        f"ou: {f.get('ou', '')}",
        f"avec: {f.get('avec', '')}",
        f"note: {f['rating']}/5" if f["rating"] else "note: /5",
        f"coup_de_coeur: {'true' if f['liked'] else 'false'}",
        f"genres: {yaml_list(f['genres'])}",
        f"pays: {yaml_list(f['countries'])}",
        f"ressentis: {yaml_list(ress)}",
        f"themes: {yaml_list(themes)}",
        f"letterboxd: {f['uri']}",
        "source: import Letterboxd",
        "tags: [film]", "---",
    ]
    body = f"""
# {f['title']}

## En une phrase
> Ce que je dirais à un ami en sortant de la salle :

## Ce que j'ai ressenti
{rev_block}

## Ressentis
{links(ress)}

## La scène qui m'est restée


## Ce que le film raconte vraiment (selon moi)


## Thèmes
{links(themes)}

## Ce qui m'a gêné / déçu
-

## Ça m'a rappelé
- Films :
- Moments de ma vie :

## Réplique marquante
>

## Questions ouvertes
-
"""
    open(path, "w", encoding="utf-8").write("\n".join(l for l in fm if l is not None) + "\n" + body)
    created += 1

# --- Notes regroupées (réécrites à chaque import, à partir de toutes les fiches importées) ---
def stars(f):
    return f" — {f['rating']}/5" if f["rating"] else ""

def quote(f):
    if not f["reviews"]:
        return ""
    t = f["reviews"][0]["Review"].strip().splitlines()[0]
    return f" : « {t[:120]}{'…' if len(t) > 120 else ''} »"

def write_group(folder, name, header, items, extra=""):
    os.makedirs(os.path.join(vault, folder), exist_ok=True)
    p = os.path.join(vault, folder, name + ".md")
    if os.path.exists(p):
        # Note déjà existante : on ne touche qu'à la section des films importés
        txt = open(p, encoding="utf-8").read()
        block = f"<!-- letterboxd -->\n{items}\n<!-- /letterboxd -->"
        if "<!-- letterboxd -->" in txt:
            txt = re.sub(r"<!-- letterboxd -->.*?<!-- /letterboxd -->", lambda _: block, txt, flags=re.S)
        open(p, "w", encoding="utf-8").write(txt)
        return
    open(p, "w", encoding="utf-8").write(header.format(items=f"<!-- letterboxd -->\n{items}\n<!-- /letterboxd -->") + extra)

# Ressentis
groups = defaultdict(list)
for f in films:
    for r in f.get("ressentis", []):
        groups[r].append(f)
desc = mapping.get("ressentis_desc", {})
for r, fs in groups.items():
    items = "\n".join(f"- [[{f['title']}]]{stars(f)}{quote(f)}" for f in sorted(fs, key=lambda x: x["dates"][-1] if x["dates"] else ""))
    write_group("Ressentis", r, f"""---
type: ressenti
tags: [ressenti]
---

# {r}

## C'est quoi pour moi ?
> {desc.get(r, '')}

## Les films qui me l'ont donné
{{items}}

## Ce qui le déclenche chez moi
-

## Ressentis proches ou opposés
- Proche :
- Opposé :

## Est-ce que je le recherche ?
""", items)

# Thèmes
groups = defaultdict(list)
for f in films:
    for t in f.get("themes", []):
        groups[t].append(f)
tdesc = mapping.get("themes_desc", {})
for t, fs in groups.items():
    rows = "\n".join(f"| [[{f['title']}]] | {quote(f)[3:].strip(' «»') if f['reviews'] else ''} |" for f in sorted(fs, key=lambda x: x["year"]))
    write_group("Themes", t, f"""---
type: theme
tags: [theme]
---

# {t}

## De quoi il s'agit
{tdesc.get(t, '')}

## Films qui en parlent
| Film | Ce que j'en ai dit |
|---|---|
{{items}}

## Ce que j'en pense, moi


## Thèmes liés
-
""", rows)

# Réalisateurs
groups = defaultdict(list)
countries = defaultdict(set)
for f in films:
    for d in f["directors"]:
        groups[d].append(f)
        countries[d].update(f["countries"])
for d, fs in groups.items():
    items = "\n".join(f"- [[{f['title']}]] ({f['year']}){stars(f)}" for f in sorted(fs, key=lambda x: x["year"]))
    feel = sorted({r for f in fs for r in f.get("ressentis", [])})
    write_group("Realisateurs", safe(d), f"""---
type: realisateur
pays: {', '.join(sorted(countries[d]))}
epoque:
tags: [realisateur]
---

# {d}

## En bref
Qui, d'où, quel genre de cinéma :

## Sa patte
-

## Films vus
{{items}}

## Ressentis qu'il me donne souvent
{links(feel)}

## À voir ensuite
-

## Proche de
-
""", items)

# Watchlist
wl = read("watchlist.csv")
lines = "\n".join(f"- [ ] {FR.get(key(r), r['Name'])} ({r['Year']}) — [Letterboxd]({r['Letterboxd URI']})" for r in wl)
open(os.path.join(vault, "À voir.md"), "w", encoding="utf-8").write(f"""---
type: liste
source: watchlist Letterboxd
tags: [a-voir]
---

# À voir

{len(wl)} films de ma watchlist Letterboxd. Je coche quand je l'ai vu.

{lines}
""")

missing = [f["name"] for f in films if not f["directors"]]
print(f"{created} fiches créées, {len(films)} films au total")
print("sans réalisateur :", missing)
