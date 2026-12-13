"""Récupère les titres (français, original, anglais) et le réalisateur des films du coffre.

  python .outils/titres_films.py        complète .outils/titres_films.json (ne redemande que les films manquants)

À relancer après une synchronisation Letterboxd ou quand « À voir » change beaucoup.
Pour chaque film : lien Letterboxd -> identifiant exact du film -> titres dans Wikidata.
Seuls les identifiants publics des films sont envoyés.
"""
import html
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
COFFRE = os.path.dirname(ICI)
SORTIE = os.path.join(ICI, "titres_films.json")
UA = "cinematheque-perso/1.0 (script personnel)"
try:    # le magasin de certificats de Windows contient un vieil intermédiaire expiré qui trompe Python
    import certifi
    SSL = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL = ssl.create_default_context()
UA_PAGE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


class SansSuivre(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def slug_boxd(lien):
    """https://boxd.it/xxxx -> identifiant Letterboxd, sans charger la page."""
    req = urllib.request.Request(lien, headers={"User-Agent": UA_PAGE}, method="HEAD")
    try:
        urllib.request.build_opener(SansSuivre, urllib.request.HTTPSHandler(context=SSL)).open(req, timeout=20)
    except urllib.error.HTTPError as e:
        m = re.search(r"/film/([^/]+)/", e.headers.get("Location") or "")
        if m:
            return m.group(1)
    return None


def films_du_coffre():
    """[(lien ou identifiant, titre, année)]"""
    out = []
    dossier = os.path.join(COFFRE, "Films")
    for nom in sorted(os.listdir(dossier)) if os.path.isdir(dossier) else []:
        if nom.endswith(".md"):
            with open(os.path.join(dossier, nom), encoding="utf-8") as f:
                t = f.read(4000)
            m = re.search(r"^letterboxd:\s*(\S+)", t, re.M)
            if m:
                out.append((m.group(1), nom[:-3]))
    if not os.path.exists(os.path.join(COFFRE, "À voir.md")):
        return out
    with open(os.path.join(COFFRE, "À voir.md"), encoding="utf-8") as f:
        for ligne in f:
            m = re.match(r"\s*- \[.\] (.+?) \(\d{4}\).*\((https?://[^)]+)\)", ligne)
            if m:
                out.append((m.group(2), m.group(1)))
    return out


def sparql(propriete, valeurs):
    q = """SELECT ?cle ?film ?fr ?en ?mul (GROUP_CONCAT(DISTINCT ?o;separator="|") AS ?orig)
      (GROUP_CONCAT(DISTINCT ?alt;separator="|") AS ?alts) (GROUP_CONCAT(DISTINCT ?real;separator="|") AS ?reals)
      (MIN(YEAR(?d)) AS ?an) WHERE {
      VALUES ?cle { %s } ?film wdt:%s ?cle.
      OPTIONAL { ?film rdfs:label ?fr. FILTER(lang(?fr)="fr") }
      OPTIONAL { ?film rdfs:label ?mul. FILTER(lang(?mul)="mul") }
      OPTIONAL { ?film rdfs:label ?en. FILTER(lang(?en)="en") }
      OPTIONAL { ?film wdt:P1476 ?o }
      OPTIONAL { ?film skos:altLabel ?alt. FILTER(lang(?alt)="fr") }
      OPTIONAL { ?film wdt:P57 ?r. ?r rdfs:label ?real. FILTER(lang(?real) IN ("fr","mul")) }
      OPTIONAL { ?film wdt:P577 ?d } } GROUP BY ?cle ?film ?fr ?en ?mul""" % (
        " ".join('"%s"' % v.replace('"', "") for v in valeurs), propriete)
    req = urllib.request.Request(
        "https://query.wikidata.org/sparql",
        data=urllib.parse.urlencode({"query": q}).encode(),
        headers={"Accept": "application/sparql-results+json", "User-Agent": UA})
    for essai in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90, context=SSL) as r:
                lignes = json.load(r)["results"]["bindings"]
            break
        except (urllib.error.URLError, TimeoutError):
            if essai == 3:
                raise
            time.sleep(15 * (essai + 1))
    out = {}
    for x in lignes:
        v = {k: y["value"] for k, y in x.items()}
        if v["cle"] in out:
            continue
        coupe = lambda k: [t for t in v.get(k, "").split("|") if t]  # noqa: E731
        out[v["cle"]] = {"fr": v.get("fr") or v.get("mul", ""), "en": v.get("en") or v.get("mul", ""), "originaux": coupe("orig"),
                         "autres_fr": coupe("alts"), "realisateurs": coupe("reals"),
                         "annee": int(v["an"]) if v.get("an") else None, "wikidata": v["film"].rsplit("/", 1)[-1]}
    return out


def page_letterboxd(slug):
    """Secours quand Wikidata ne connaît pas l'identifiant Letterboxd : numéro IMDb, réalisateur."""
    req = urllib.request.Request(f"https://letterboxd.com/film/{slug}/", headers={"User-Agent": UA_PAGE})
    with urllib.request.urlopen(req, timeout=20, context=SSL) as r:
        p = r.read().decode("utf-8", "replace")
    m = lambda rx: (re.search(rx, p) or [None, ""])[1]  # noqa: E731
    return {"imdb": m(r"imdb\.com/title/(tt\d+)"),
            "realisateurs": [html.unescape(x).strip() for x in
                             m(r'<meta name="twitter:data1" content="([^"]*)"').split(",") if x.strip()],
            "original": html.unescape(m(r'<h2 class="originalname[^"]*"[^>]*>([^<]*)<')).strip()}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = {"liens": {}, "films": {}}
    if os.path.exists(SORTIE):
        with open(SORTIE, encoding="utf-8") as f:
            d = json.load(f)

    def sauver():
        with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)

    films = films_du_coffre()
    for n, (lien, titre) in enumerate(films, 1):
        if lien in d["liens"]:
            continue
        m = re.search(r"letterboxd\.com/film/([^/]+)", lien)
        s = m.group(1) if m else slug_boxd(lien)
        if not m:
            time.sleep(0.4)
        if s:
            d["liens"][lien] = s
        else:
            print("lien non résolu :", titre, lien, flush=True)
        if n % 50 == 0:
            sauver()
            print(f"{n}/{len(films)} liens", flush=True)
    sauver()

    slugs = {d["liens"][lien]: titre for lien, titre in films if lien in d["liens"]}
    reste = [s for s in slugs if s not in d["films"]]
    for i in range(0, len(reste), 40):
        d["films"].update(sparql("P6127", reste[i:i + 40]))
        sauver()
        time.sleep(2)
    reste = [s for s in slugs if s not in d["films"]]
    print(len(reste), "films à chercher autrement", flush=True)
    pages = {}
    for s in reste:
        try:
            pages[s] = page_letterboxd(s)
        except OSError as e:
            print("page illisible :", s, e, flush=True)
        time.sleep(1)
    par_imdb = {p["imdb"]: s for s, p in pages.items() if p["imdb"]}
    trouves = sparql("P345", list(par_imdb)) if par_imdb else {}
    for s, p in pages.items():
        info = trouves.get(p["imdb"]) or {"fr": "", "en": slugs[s], "originaux": [], "autres_fr": [],
                                          "realisateurs": [], "annee": None, "wikidata": ""}
        if p["original"] and p["original"] not in info["originaux"]:
            info["originaux"].append(p["original"])
        info["realisateurs"] = info["realisateurs"] or p["realisateurs"]
        d["films"][s] = info
    sauver()
    sans = [slugs[s] for s in slugs if not d["films"].get(s, {}).get("fr")]
    print(f"{len(slugs)} films, {len(slugs) - len(sans)} avec un titre français. Sans : {sans}")


if __name__ == "__main__":
    main()
