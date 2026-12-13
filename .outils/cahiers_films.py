"""Les films du coffre (vus et à voir), leurs titres français/originaux, et leurs meilleures pages dans les revues.

  python .outils/cahiers_films.py                 prépare les pages de tous les films (garde les résultats)
  python .outils/cahiers_films.py "Rear Window"   montre les titres équivalents connus

Titres venus de .outils/titres_films.json (voir titres_films.py), des fiches et de cahiers_tops.txt.
"""
import json
import os
import re
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_recherche import BASE, graphies, mots, plat, rechercher  # noqa: E402
from revues import REVUES  # noqa: E402

COFFRE = os.path.dirname(ICI)
FICHES = os.path.join(COFFRE, "Films")
WATCHLIST = os.path.join(COFFRE, "À voir.md")
A_LIRE = os.path.join(COFFRE, "À lire après le film.md")   # pages gardées, voir cahiers_garder.py
TITRES = os.path.join(ICI, "titres_films.json")
LISTES = os.path.join(ICI, "cahiers_tops.txt")
CACHE = os.path.join(ICI, "cahiers_pages_films.json")
VERSION = 8   # à augmenter si la façon de choisir les pages change

# noms chinois et coréens : la famille vient en premier
NOM_DEVANT = {"Wang Bing", "Tsui Hark", "Gu Xiaogang", "Jia Zhangke", "Zhang Yimou", "Chen Kaige",
              "Lou Ye", "Bi Gan", "Diao Yinan", "Zhao Liang", "Xie Jin", "Xie Tieli", "Ning Hao",
              "Wong Kar-Wai", "Bong Joon Ho"}
PARTICULES = {"van", "von", "de", "del"}
# titres de Wikidata inutilisables tels quels
PAR_REVUE = 3      # articles montrés par film dans chaque revue
TITRES_A_IGNORER = {"pilote de twin peaks", "pilot"}


# ---------- titres et noms ----------
def cle(titre):
    """Titre sans accents, ponctuation ni casse, pour comparer."""
    t = plat(titre).replace("½", " 1/2").replace("&", " and ").replace("œ", "oe").replace("æ", "ae")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def nom_court(realisateur):
    """Nom de famille du premier réalisateur (plus sûr qu'un nom complet dans un texte scanné)."""
    if not realisateur or re.match(r"(émission|série)\b", realisateur):
        return ""
    # les Cahiers impriment « Zulawski », « Kieslowski »
    noms = re.split(r" et |, ", realisateur.translate(str.maketrans("łŁøØ", "lLoO")))
    n = noms[0].split()
    if noms[0] in NOM_DEVANT or (len(n) == 2 and "-" in n[1] and len(n[0]) <= 5 and n[1].split("-")[1][:1].islower()):
        return n[0] if len(n[0]) > 2 else noms[0]       # « Bi » seul se trouve partout
    if n[-1] in ("Filho", "Jr.", "Jr") and len(n) > 2:
        return " ".join(n[-2:]) if n[-1] == "Filho" else n[-2].strip(",")
    if len(n) > 2 and plat(n[-2]) in PARTICULES:        # « Van Sant » et non « Sant » (santé…)
        return " ".join(n[-2:])
    # « Ben et Joshua Safdie » : le nom de famille est après le second prénom
    return (n if len(n) > 1 else noms[-1].split())[-1]


def valeurs(entete, champ):
    m = re.search(rf"^{champ}:[ \t]*(.*)$", entete, re.M)
    if not m:
        return []
    v = m.group(1).strip()
    return re.findall(r'"([^"]+)"', v) or ([v] if v and v != "[]" else [])


def lisible(titre):
    """Vrai si le titre est en alphabet latin (les autres ne sont jamais dans les scans)."""
    lettres = [c for c in plat(titre) if c.isalpha()]
    return bool(cle(titre)) and sum(c.isascii() or c in "œæßøłđ" for c in lettres) >= 0.8 * len(lettres)


def _uniques(titres):
    vus, out = set(), []
    for t in titres:
        t = re.sub(r"\s*\((film|série|mini-série|court)[^)]*\)$", "", (t or "").strip())
        # « La Mort d'Empédocle ou Quand le vert… », « Litan : La Cité des… » : aussi sans le sous-titre
        court = re.split(r" ou | ?: | – | - ", t)
        court = [court[0]] if len(court) > 1 and len(t) - len(court[0]) > 12 and len(cle(court[0])) > 3 else []
        for x in [t] + court:
            if x and lisible(x) and cle(x) not in vus and cle(x) not in TITRES_A_IGNORER:
                vus.add(cle(x))
                out.append(x)
    return out


def _longs(infos):
    """Variantes françaises assez longues pour être sans ambiguïté (les courtes sont souvent du bruit)."""
    return [t for t in infos.get("autres_fr", []) if len(cle(t).split()) >= 4]


def _personnes(noms):
    """Sans les doublons d'orthographe (« Wong Kar-wai » / « Wong Kar-Wai »)."""
    out = {}
    for n in noms:
        out.setdefault(cle(n).replace(" ", ""), n)
    return list(out.values())


# ---------- le coffre ----------
def _date(chemin):
    return os.path.getmtime(chemin) if os.path.exists(chemin) else 0


def _signature():
    # la date du dossier ne change pas quand une fiche est modifiée : on prend la plus récente des fiches
    fiches = [(e.name, e.stat().st_mtime) for e in os.scandir(FICHES) if e.name.endswith(".md")] if os.path.isdir(FICHES) else []
    return (len(fiches), max((m for _, m in fiches), default=0), _date(WATCHLIST), _date(A_LIRE), _date(TITRES), _date(LISTES))


def _infos_titres():
    if not os.path.exists(TITRES):
        return {}, {}
    with open(TITRES, encoding="utf-8") as f:
        d = json.load(f)
    return d["liens"], d["films"]


def pages_gardees(texte):
    """[« 39/22 »] : numéro et page des liens posés par « Garder cette page »."""
    return [f"{n}/{p}" for n, p in re.findall(r"\?lire=([\w-]+)&page=(\d+)\)", texte)]


def pages_notees(texte):
    """Pages gardées ou lues d'une fiche : numéro, page, date de lecture et mot."""
    return [{"ref": m[1], "page": int(m[2]), "lu_le": m[3] or "", "mot": (m[4] or "").strip()} for m in re.finditer(
        r"\?lire=([\w-]+)&page=(\d+)\)(?: · lu le (\d{4}-\d\d-\d\d))?[ \t]*(?:— ([^\r\n]*))?", texte)]


def _gardees_avant():
    """Pages gardées pour les films pas encore vus : {titre de section: pages}"""
    if not os.path.exists(A_LIRE):
        return {}
    with open(A_LIRE, encoding="utf-8") as f:
        blocs = re.split(r"(?m)^## ", f.read())[1:]
    return {b.split("\n", 1)[0].strip(): pages_gardees(b) for b in blocs}


def lire_coffre():
    liens, infos = _infos_titres()
    films = []
    for nom in sorted(os.listdir(FICHES)) if os.path.isdir(FICHES) else []:
        if not nom.endswith(".md"):
            continue
        with open(os.path.join(FICHES, nom), encoding="utf-8") as f:
            texte = f.read()
            m = re.match(r"\ufeff?---\r?\n(.*?)\r?\n---", texte, re.S)
        if not m:
            continue
        e = m.group(1)
        un = lambda c: (valeurs(e, c) or [""])[0]  # noqa: E731
        lien = un("letterboxd")
        s = re.search(r"/film/([^/]+)", lien)
        i = infos.get(liens.get(lien) or (s.group(1) if s else ""), {})
        films.append({
            "etat": "vu", "fiche": nom[:-3], "titre": un("titre") or nom[:-3],
            "annee": int(un("annee")) if un("annee").isdigit() else None,
            "realisateurs": _personnes([re.sub(r"[\[\]]", "", r).split("|")[0] for r in valeurs(e, "realisateur")]
                                       or i.get("realisateurs", [])),
            "note": un("note").replace("/5", ""), "coeur": un("coup_de_coeur") == "true",
            "vu_le": un("vu_le"), "lien": lien, "gardees": pages_gardees(texte), "notees": pages_notees(texte),
            "titres": _uniques([un("titre"), nom[:-3], i.get("fr"), un("titre_original"), *valeurs(e, "aliases"),
                                i.get("en"), *i.get("originaux", []), *_longs(i)])})
    avant = _gardees_avant()
    if not os.path.exists(WATCHLIST):
        return films
    with open(WATCHLIST, encoding="utf-8") as f:
        for ligne in f:
            m = re.match(r"\s*- \[ \] (.+?) \((\d{4})\)(?:.*\((https?://[^)]+)\))?", ligne)
            if not m:
                continue
            i = infos.get(liens.get(m.group(3) or "", ""), {})
            titres = _uniques([i.get("fr"), m.group(1), i.get("en"), *i.get("originaux", []), *_longs(i)])
            films.append({"etat": "avoir", "titre": titres[0] if titres else m.group(1),
                          "annee": int(m.group(2)), "realisateurs": _personnes(i.get("realisateurs", [])),
                          "lien": m.group(3) or "", "gardees":
                          next((p for t, p in avant.items() if m.group(3) and f"({m.group(3)})" in t), []), "titre_liste": m.group(1), "titres": titres or [m.group(1)]})
    return films


_memo = {"sig": None}
_verrou = threading.Lock()


def coffre():
    """Films du coffre + index des titres, relus seulement si un fichier a changé."""
    with _verrou:
        sig = _signature()
        if _memo["sig"] != sig:
            from cahiers_tops import lire_listes
            films, index = lire_coffre(), {}
            connus = [(f["titres"], f["realisateurs"]) for f in films]
            for an in lire_listes()[0]:
                for f in an["films"]:
                    if f["r"]:
                        connus.append((_uniques([f["q"], f["titre"], *f["autres"]]), [f["realisateur"]]))
            for titres, reals in connus:
                for t in titres:
                    index.setdefault(cle(t), []).append((titres, reals))
            _memo.update(sig=sig, films=films, index=index)
            _memo.pop("fins", None)
        return _memo["films"], _memo["index"]


# ---------- titres équivalents ----------
def equivalents(titre, realisateur=None):
    """Autres titres du même film.

    Renvoie {"titres": [(titre, sûr)], "noms": [noms de famille], "homonymes": [réalisateurs],
    "partage": plusieurs films connus portent ce titre}.
    sûr : assez long et propre à ce film ; sinon la page doit aussi citer le réalisateur.
    """
    _, index = coffre()
    trouves = next((x for x in (index.get(cle(g)) for g in graphies(titre)) if x), [])
    partage = len({plat(nom_court(x[1][0])) for x in trouves if x[1]}) > 1
    rien = {"titres": [], "noms": [], "homonymes": [], "partage": partage}
    if realisateur:
        r = plat(realisateur)
        trouves = [x for x in trouves if any(plat(nom_court(n)) in r or r in plat(n) for n in x[1] if n)]
    par_real = {}
    for titres, reals in trouves:
        par_real.setdefault(plat(nom_court(reals[0])) if reals else "", []).append((titres, reals))
    if not par_real:
        return rien
    if "" in par_real and len(par_real) == 2:     # réalisateur inconnu d'un côté : même film
        sans = par_real.pop("")
        next(iter(par_real.values())).extend(sans)
    if len(par_real) > 1:
        return dict(rien, homonymes=[{"nom": x[0][1][0], "r": nom_court(x[0][1][0])} for k, x in par_real.items() if k])
    groupe = next(iter(par_real.values()))
    noms = list(dict.fromkeys(nom_court(n) for _, reals in groupe for n in reals if nom_court(n)))
    k0, out = cle(titre), []
    for t in _uniques([t for titres, _ in groupe for t in titres]):
        k = cle(t)
        if f" {k0} " in f" {k} ":      # déjà trouvé par la recherche du titre tapé
            continue
        autres_films = {plat(nom_court(x[1][0])) for x in index.get(k, []) if x[1]}
        sur = len(k.split()) >= 3 and len(autres_films) <= 1
        if sur or noms:
            out.append((t, sur))
    return {"titres": out[:8], "noms": noms, "homonymes": [], "partage": partage}


def ambigue(contraction):
    """« du Paradis » : aussi la fin d'un autre titre (« Les Enfants du paradis »), donc pas fiable."""
    coffre()
    k = " " + cle(contraction)
    if "fins" not in _memo:
        _memo["fins"] = [" " + t + " " for t in _memo["index"]]
    return any(k + " " in t and not t.startswith(k) for t in _memo["fins"])


# ---------- meilleures pages de chaque film ----------
def _articles(film, du_des):
    """Numéros qui parlent du film, avec la meilleure page de chacun."""
    real = nom_court(film["realisateurs"][0]) if film["realisateurs"] else ""
    res = rechercher(film["titres"][0], real, du_des=du_des)
    docs = []
    for d in res["docs"]:
        if film["annee"] and d["annee"] and d["annee"] < film["annee"] - 1:
            continue              # numéro paru avant le film : c'est un autre titre, ou l'expression courante
        if real and not any(p["realisateur"] for p in d["pages"]):
            continue
        pages = [p for p in d["pages"] if p["type"] != "liste"]
        # le réalisateur doit être cité quelque part dans l'article : « La Parole » est un titre trop courant
        if not pages or not d["annee"] or (real and not any(p["realisateur"] for p in pages if p["type"] != "mention")
                                           and pages[0]["type"] != "mention"):
            continue
        p = pages[0]
        debut = fin = p["page"]
        if p["type"] != "mention":    # un article s'étale souvent sur plusieurs pages
            types = d["types_pages"]
            while types.get(debut - 1) == p["type"]:
                debut -= 1
            while types.get(fin + 1) == p["type"]:
                fin += 1
        epoque = bool(film["annee"]) and p["type"] == "critique" and 0 <= d["annee"] - film["annee"] <= 3
        docs.append({"doc": d["id"], "revue": d["revue"], "ref": d["ref"], "langue": d["langue"], "numero": d["numero"], "titre": d["titre"], "date": d["date"],
                     "page": debut, "fin": fin, "type": p["type"], "epoque": epoque,
                     "ecart": d["annee"] - (film["annee"] or 0),
                     "nb_pages": d["nb_pages"], "toutes_pages": d["toutes_pages"], "types_pages": d["types_pages"]})
    return docs


def _resume(film):
    """Les meilleures pages du film dans chaque revue (l'ordre des revues est celui de revues.py)."""
    # l'article paru à la sortie se choisit sur le titre exact : « du Parrain » est souvent une allusion
    tous_exacts = [d for d in _articles(film, False) if d["epoque"]]
    tous = _articles(film, True)
    pages, revues = [], []
    for code in REVUES:
        docs, exacts = ([d for d in l if d["revue"] == code] for l in (tous, tous_exacts))
        if not docs:
            continue
        sortie = next((d for d in exacts if d["ecart"] <= 2), None) or next(iter(exacts), None)
        vrais = [d for d in docs if d["type"] != "mention"]
        choix = ([sortie] if sortie else []) + [d for d in vrais if not sortie or d["doc"] != sortie["doc"]]
        for d in choix[1:] if sortie else choix:
            d["epoque"] = False
        pages += choix[:PAR_REVUE]
        revues.append({"code": code, "articles": len(vrais), "numeros": len(docs)})
    for d in pages:
        d.pop("ecart", None)
    return {"pages": pages, "revues": revues, "articles": sum(r["articles"] for r in revues),
            "numeros": sum(r["numeros"] for r in revues)}


def identifiant(film):
    return film["lien"] or f"{film['titre']}|{film['annee']}"


def _empreinte(film, base):
    return json.dumps([VERSION, base, film["titres"], film["realisateurs"], film["annee"]], ensure_ascii=False)


def _etat_base():
    return int(os.path.getsize(BASE))


_cache = {}
_travail = threading.Lock()


def _charger():
    if not _cache and os.path.exists(CACHE):
        try:
            with open(CACHE, encoding="utf-8") as f:
                _cache.update(json.load(f))
        except ValueError:
            pass      # fichier abîmé : on recalcule


def _sauver():
    with open(CACHE + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(_cache, f, ensure_ascii=False)
    os.replace(CACHE + ".tmp", CACHE)


def preparer(suivi=None):
    """Calcule les pages des films nouveaux ou modifiés. Sans effet si c'est déjà en cours."""
    if not _travail.acquire(blocking=False):
        return
    try:
        _charger()
        base, (films, _) = _etat_base(), coffre()
        reste = [f for f in films if _cache.get(identifiant(f), {}).get("empreinte") != _empreinte(f, base)]
        for n, f in enumerate(reste, 1):
            _cache[identifiant(f)] = dict(_resume(f), empreinte=_empreinte(f, base))
            if suivi:
                suivi(n, len(reste), f)
            if n % 50 == 0:
                _sauver()
        garder = {identifiant(f) for f in films}
        vieux = [k for k in _cache if k not in garder]
        for k in vieux:
            del _cache[k]
        if reste or vieux:
            _sauver()
    finally:
        _travail.release()


def mes_films():
    """Pour le site : tous les films du coffre, avec les pages déjà calculées (pages = None sinon)."""
    _charger()
    base, (films, _) = _etat_base(), coffre()
    out, manque = [], 0
    for f in films:
        c = _cache.get(identifiant(f))
        a_jour = bool(c) and c["empreinte"] == _empreinte(f, base)
        manque += not a_jour
        x = {k: f[k] for k in ("etat", "titre", "annee", "note", "coeur", "vu_le", "fiche", "lien", "gardees", "notees") if k in f}
        x["id"] = identifiant(f)
        x["realisateur"] = ", ".join(f["realisateurs"])
        x["r"] = nom_court(f["realisateurs"][0]) if f["realisateurs"] else ""
        x["autre"] = next((t for t in f["titres"][1:] if cle(t) != cle(f["titre"])), "")
        x["titres"] = f["titres"][:8]
        for k in ("pages", "revues", "articles", "numeros"):
            x[k] = c.get(k) if c and "revues" in c else None
        out.append(x)
    if manque:
        threading.Thread(target=preparer, daemon=True).start()
    return {"films": out, "en_cours": manque}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1:
        print(equivalents(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
        return
    preparer(lambda n, total, f: print(f"{n}/{total} {f['titre']}", flush=True) if n % 25 == 0 else None)
    d = mes_films()["films"]
    print(f"{len(d)} films, {sum(bool(f['pages']) for f in d)} avec au moins un article ou un entretien")


if __name__ == "__main__":
    main()
