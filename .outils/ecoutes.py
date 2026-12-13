"""« À écouter » : les émissions, ciné-clubs et conférences sur le cinéma, reliés aux films. François Bégaudeau d'abord,
puis d'autres voix (Cinémathèque, Forum des images, Microciné, Collège de France, La Fémis, CDA Cinéma et d'autres ciné-clubs, Lincoln Center, Film Comment).

  python .outils/ecoutes.py                    met la liste à jour et dit ce qui concerne le coffre
  python .outils/ecoutes.py "Elephant" [real]  ce qu'il y a sur un film

Bégaudeau : trois flux publics (RSS), relus au plus une fois par jour : le podcast La Gêne occasionnée, le podcast Microciné
(émission « Tout va bien ») et les chaînes YouTube de Microciné et du ciné-club du Théâtre Traversière.
S'y ajoutent les vidéos choisies à la main dans ecoutes_choix.json. Rien n'est téléchargé d'autre que ces listes ;
elles sont gardées dans ecoutes.json. Les épisodes sur des livres sont laissés de côté.
Les autres chaînes sont lues par ecoutes_chaines.py et ecoutes_cineclubs.py (CDA Cinéma, Cinéphiles de notre temps, DVDClassik,
Plan large, FIDMarseille, Critikat) ; en anglais, par ecoutes_anglais.py et ecoutes_harvard.py (Harvard Film Archive).
"""
import html
import json
import os
import re
import sys
import threading
import time
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from email.utils import parsedate_to_datetime
from functools import lru_cache

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_films import cle, coffre, equivalents, identifiant, nom_court  # noqa: E402
import ecoutes_chaines as chaines  # noqa: E402
import ecoutes_cineclubs as cineclubs  # noqa: E402
import ecoutes_anglais as anglais  # noqa: E402
import ecoutes_harvard  # noqa: E402
from ecoutes_chaines import octets  # noqa: E402
from revues import fichier_local  # noqa: E402

LISTE = fichier_local("ecoutes.json")
CHOIX = fichier_local("ecoutes_choix.json")
GENE = "https://feeds.soundcloud.com/users/soundcloud:users:710287063/sounds.rss"
MICROCINE = "https://feed.ausha.co/4w3O3TKLevDj"
YOUTUBE = "https://www.youtube.com/feeds/videos.xml?channel_id="
CHAINE_MICROCINE, CHAINE_CINECLUB = "UCu2OdmkYa7PE1hbe8VYnRmQ", "UCQ9occ5lmhmX8o4mQiYw35A"
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
ATOM = {"a": "http://www.w3.org/2005/Atom", "y": "http://www.youtube.com/xml/schemas/2015"}
UN_JOUR = 24 * 3600
BEGAUDEAU = r"François B[ée]gaudeau"


# ---------- lecture des flux ----------
def telecharger(url):
    return ET.fromstring(octets(url))


def secondes(texte):
    n = 0
    for x in (texte or "0").split(":"):
        n = n * 60 + int(x or 0)
    return n


def _episodes(url):
    for i in telecharger(url).iter("item"):
        texte = html.unescape(re.sub(r"<[^>]+>", "\n", i.findtext("description") or ""))
        son, lien = i.find("enclosure"), i.findtext("link") or ""
        if son is not None and not lien:      # pas de page : le son directement
            lien = son.get("url", "")
        yield {"titre": " ".join((i.findtext("title") or "").split()), "texte": texte, "lien": lien,
               "duree": secondes(i.findtext(ITUNES + "duration")),
               "date": "" if "/microcine-" in (i.findtext("link") or "") and "Feb 2026" in i.findtext("pubDate") else   # remis en ligne d'un bloc
               parsedate_to_datetime(i.findtext("pubDate")).strftime("%Y-%m-%d")}


def _videos(chaine):
    for e in telecharger(YOUTUBE + chaine).findall("a:entry", ATOM):
        yield {"id": e.findtext("y:videoId", None, ATOM), "titre": e.findtext("a:title", None, ATOM),
               "date": e.findtext("a:published", None, ATOM)[:10]}


def _la_gene():
    for e in _episodes(GENE):
        debut = e["texte"].split("\n\n")[0] if "des films" not in e["texte"][:80] else e["texte"]
        if re.match(r"\s*Critique littéraire", debut) or "de la série" in debut:
            continue
        # « du film "Heat" réalisé par Michael Mann », « "Memory" de Michel Franco »
        films = [{"titre": t.strip(" ."), "r": r.strip(" .,")} for t, r in re.findall(
            r'"([^"]+)"[\s,]*(?:réalisés? par|film[ée]+ et monté par|(?:de |d[\'’]))\s*([^\n,("]+?)(?=[.,\n("]| et "|$)', debut + "\n")]
        nom = re.sub(r"^Episode \d+ : ", "", e["titre"])
        if not films:      # « du 2ème long-métrage de Nicolas Pariser : "Alice et le maire" »
            m = re.search(r"long-métrage de ([^:\n]+?) ?:", debut)
            films = [{"titre": nom, "r": m[1] if m else ""}]
        if len(films) == 1:      # titre de l'épisode : sans les coquilles de la description
            films[0] = {"titre": nom, "r": films[0]["r"], "titres": [films[0]["titre"]]}
        n = re.match(r"Episode (\d+)", e["titre"])
        yield {"id": f"gene-{n[1] if n else cle(nom)}", "emission": "La Gêne occasionnée", "titre": nom, "films": films,
               "cineastes": [], "url": e["lien"], "duree": e["duree"], "date": e["date"]}


def _titre_tvb(titre):
    """« Tout va bien (Episode 3) - Nouvelle vague (Richard Linklater) & Chien 51 (…) » : numéro, films, cinéastes."""
    m = re.match(r"(?i)(?:tout va bien|tvb)\s*\(?(?:episode)?\s*(\d+)\)?\s*-\s*(.+)", titre)
    if not m:
        return None
    films = [{"titre": t.strip(" &,"), "r": r} for t, r in re.findall(r"([^()]+?)\s*\(([^()]+)\)", m[2])]
    noms = [] if films else [x.strip() for x in re.split(r",|&", m[2].split(" = ")[0])]
    return int(m[1]), m[2].strip(), films, noms


def _tvb(e, url):
    n, titre, films, noms = _titre_tvb(e["titre"])
    for ligne in e.get("texte", "").split("\n"):      # « 1:52:30 : L'Inconnu de la grande arche (Stéphane Demoustier) »
        m = re.match(r"\s*(\d+(?::\d\d){1,2})\s*[:–-]\s*(.+?)\s*(?:\(([^()]+)\))?\s*$", ligne)
        if m:
            f = next((f for f in films if cle(f["titre"]) == cle(m[2])), None)
            if not f:
                films.append(f := {"titre": m[2], "r": m[3] or ""})
            f["debut"] = secondes(m[1])
    return {"id": f"tvb-{n}", "emission": "Tout va bien", "titre": titre, "films": films, "cineastes": noms,
            "url": url, "duree": e.get("duree", 0), "date": e["date"]}


def _microcine():
    for e in _episodes(MICROCINE):
        if _titre_tvb(e["titre"]):
            yield _tvb(e, e["lien"])
        elif re.search(BEGAUDEAU, e["titre"]):
            sujet = re.sub(rf"(?i)^Edition \d+ - |\s*(?:avec|feat\.?|selon) {BEGAUDEAU}.*$", "", e["titre"])
            if re.match("francois begaudeau|live ", cle(sujet)):
                continue           # entretien sur ses livres, émission anniversaire
            noms = [x.strip() for x in sujet.split("&")]
            if len(cle(sujet).split()) > 4 or sujet.isupper() or sujet.startswith("La "):
                noms = []          # « MCU », « Tous les garçons et les filles… » : pas des cinéastes
            yield {"id": "microcine-" + cle(sujet).replace(" ", "-")[:40], "emission": "Microciné", "titre": sujet, "films": [],
                   "cineastes": noms, "url": e["lien"], "duree": e["duree"], "date": "", "titre_flux": e["titre"]}


def _microcine_videos():
    for v in _videos(CHAINE_MICROCINE):
        if _titre_tvb(v["titre"]):
            yield _tvb(v, "https://www.youtube.com/watch?v=" + v["id"])


def _cineclub():
    for v in _videos(CHAINE_CINECLUB):
        m = re.match(rf"(?:Le )?ciné-club de {BEGAUDEAU}\s*-\s*(.+?)\s*-\s*Théâtre Traversière", v["titre"], re.I)
        if m:
            x = re.match(r'"?(.+?)"?(?: - | de | d[\'’](?=[A-ZÉ]))([^-]*(?:-[^ ][^-]*)*)$', m[1])
            film = {"titre": x[1].strip(' "'), "r": x[2].strip()} if x else {"titre": m[1], "r": ""}
            yield {"id": v["id"], "emission": "Ciné-club", "titre": film["titre"], "films": [film], "cineastes": [],
                   "url": "https://www.youtube.com/watch?v=" + v["id"], "duree": 0, "date": v["date"]}


def _choisies(choix):
    for v in choix["videos"]:
        films = v.get("films", [])
        e = {"id": v["id"], "emission": v["emission"], "titre": v.get("titre") or films[0]["titre"], "films": films,
             "cineastes": v.get("cineastes", []), "url": "https://www.youtube.com/watch?v=" + v["id"],
             "duree": secondes(v["duree"]), "date": v.get("date", "")}
        if v.get("ajoute"):
            e["ajoute"] = v["ajoute"]
        if v.get("chaine"):      # sans Bégaudeau (« perso » : lien ajouté depuis le site)
            e.update(chaine=v["chaine"], langue=v.get("langue", "fr"), avec=v.get("avec", ""), sujet=e["titre"], texte="")
        yield e


# ---------- la liste ----------
_verrou, _ecriture, _memo = threading.Lock(), threading.Lock(), {"date": None, "liste": {"maj": 0, "ecoutes": {}}}


def charger():
    if os.path.exists(LISTE) and _memo["date"] != os.path.getmtime(LISTE):
        with open(LISTE, encoding="utf-8") as f:
            _memo["liste"] = json.load(f)
        _memo["date"] = os.path.getmtime(LISTE)
        _memo["tout"] = None
    return _memo["liste"]


def lire_choix():
    with open(CHOIX, encoding="utf-8") as f:
        return json.load(f)


def _poser(tout, e):
    avant = tout.get(e["id"], {})
    if "youtube.com" in avant.get("url", "") and "youtube.com" not in e["url"]:
        e["url"] = avant["url"]
    if avant.get("duree") and not e["duree"]:      # déjà complet : la vidéo n'apporte rien de plus
        return
    e["date"] = min(filter(None, (avant.get("date"), e["date"])), default="")
    tout[e["id"]] = e


def _enregistrer(tout, maj):
    """Écrit la liste, avec les choix à la main tels qu'ils sont maintenant (un lien a pu être ajouté entre-temps)."""
    choix = lire_choix()
    gardes = {v["id"] for v in choix["videos"]}
    tout = {k: e for k, e in tout.items() if not e.get("ajoute") or k in gardes}
    for e in _choisies(choix):
        _poser(tout, e)
    for e in tout.values():
        for debut, video in choix["youtube"].items():
            if e["id"] == debut or e.get("titre_flux", "").startswith(debut):
                e["url"] = "https://www.youtube.com/watch?v=" + video
    with open(LISTE + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump({"maj": maj, "ecoutes": tout}, f, ensure_ascii=False, indent=1)
    os.replace(LISTE + ".tmp", LISTE)


def appliquer_choix():
    """Après un ajout : tout de suite dans la liste, sans relire les flux."""
    with _ecriture:
        _enregistrer(dict(charger()["ecoutes"]), charger()["maj"])


def mettre_a_jour():
    """Relit les flux. Ce qui en est sorti (YouTube ne donne que les 15 dernières vidéos) est gardé."""
    if not _verrou.acquire(blocking=False):
        return []
    try:
        choix = lire_choix()
        utile = lambda e: e["url"].startswith("https://") and (not e["duree"] or e["duree"] > 1800)  # noqa: E731
        tout, soucis = dict(charger()["ecoutes"]), []
        # la vidéo d'abord, puis le podcast (durée, minutage), puis ce qui est choisi à la main
        for nom, source in (("ciné-club", _cineclub), ("vidéos Microciné", _microcine_videos), ("podcast Microciné", _microcine),
                            ("La Gêne occasionnée", _la_gene), ("choix", lambda: _choisies(choix)),
                            ("Cinémathèque", lambda: chaines.cinematheque(_episodes)), ("Collège de France", lambda: chaines.college(_episodes)),
                            ("CDA Cinéma", lambda: cineclubs.cda(_episodes, _videos, tout)), ("Cinéphiles de notre temps", lambda: cineclubs.cinephiles(_episodes)),
                            ("DVDClassik", lambda: cineclubs.dvdclassik(_episodes)), ("Plan large", lambda: cineclubs.plan_large(_episodes)),
                            ("FIDMarseille", lambda: cineclubs.fid(_episodes)), ("Critikat", lambda: cineclubs.critikat(_episodes)),
                            ("Microciné", lambda: chaines.microcine(_episodes, MICROCINE)), ("Lincoln Center", lambda: chaines.lincoln(_episodes)),
                            ("Film Comment", lambda: chaines.film_comment(_episodes)), ("Forum des images", lambda: chaines.forum(tout)),
                            ("Harvard Film Archive", ecoutes_harvard.harvard), *((n, lambda f=f: f(_episodes)) for n, f in anglais.SOURCES)):
            try:
                for e in filter(utile, list(source())):
                    _poser(tout, e)
            except Exception as x:  # noqa: BLE001  un flux en panne n'empêche pas les autres
                soucis.append(f"{nom} : {type(x).__name__} {x}")
        for i in [i for i in tout if re.fullmatch(r"cda-[\w-]{11}", i) and tout[i]["url"].endswith("=" + i[4:])]:
            del tout[i]      # ancienne lecture du CDA (par la chaîne YouTube) : la même séance est dans le podcast
        with _ecriture:
            _enregistrer(tout, int(time.time()))
        return soucis
    finally:
        _verrou.release()


def rafraichir():
    """En arrière-plan, si la liste a plus d'un jour."""
    if time.time() - charger()["maj"] > UN_JOUR:
        threading.Thread(target=mettre_a_jour, daemon=True).start()


# ---------- rapprochement avec les films ----------
@lru_cache(maxsize=20000)
def _cle_titre(t):
    return re.sub(r"^(?:le|la|les|l|the|un|une|a) (?=.)", "", cle(t))


@lru_cache(maxsize=50000)
def meme_personne(a, b):
    """« Hamaguchi » et « Ryūsuke Hamaguchi », « Gus Van Sant » et « Van Sant » ; a ou b peut contenir plusieurs noms."""
    for x in re.split(r", | et | & ", a):
        for y in re.split(r", | et | & ", b):
            x1, y1 = cle(nom_court(x) or x), cle(nom_court(y) or y)
            if len(cle(x).split()) > 1 < len(cle(y).split()):      # deux noms complets : John Ford n'est pas Francis Ford Coppola
                if x1 and y1 and (f" {x1} " in f" {y1} " or f" {y1} " in f" {x1} " or set(cle(x).split()) == set(cle(y).split()) or cle(x).replace(" ", "") == cle(y).replace(" ", "")):
                    return True
            elif x1 and y1 and (f" {x1} " in f" {cle(y)} " or f" {y1} " in f" {cle(x)} "):
                return True
    return False


def _nomme(nom, texte):
    """Le cinéaste est-il nommé dans ce titre ? Nom complet, ou nom de famille seul (« Sur Godard », « selon Lynch »)."""
    if f" {cle(nom)} " in f" {_cle_texte(texte)} ":
        return True
    court = nom_court(nom) or nom
    if len(court) < 4 or f" {cle(court)} " not in f" {_cle_texte(texte)} ":
        return False
    for m in re.finditer(r"(?:([\w.-]+)[  ])?(?<![\w-])" + re.escape(court) + r"(?![\w-])", texte):
        if not m[1] or m[1][0].islower() or m[1] in ("Sur", "Chez", "De", "Le", "Les", "The", "And", "With"):
            return True            # « Philippe Garnier » n'est pas « Tony Garnier »
    return False


@lru_cache(maxsize=20000)
def _cle_texte(t):
    return cle(t)


def _film_autre_chaine(e, cles, reals):
    """Le film dont parle l'épisode : titre exact, ou titre et cinéaste cités ensemble dans l'intitulé."""
    for f in e["films"]:
        if cles & {_cle_titre(t) for t in [f["titre"], *f.get("titres", [])]}:
            if f["r"]:
                if not reals or meme_personne(f["r"], reals):
                    return f
            elif not reals or e["langue"] == "fr" or len(_cle_titre(f["titre"]).split()) > 3 or any(cle(nom_court(r) or r) in e.get("texte", "").split() or
                                                         f" {cle(nom_court(r) or r)} " in f" {e.get('texte', '')} " for r in reals.split(", ")):
                return f
    sujet = f" {_cle_texte(e['sujet'])} "
    if reals and any(len(c) > 3 and f" {c} " in sujet for c in cles):
        for r in reals.split(", "):
            if f" {cle(nom_court(r) or r)} " in sujet and not any(f["r"] and not meme_personne(f["r"], reals) for f in e["films"]):
                return {"titre": ""}
    return None


def _ordre(x):
    """Bégaudeau d'abord, puis le français, puis l'anglais ; les plus longs en premier."""
    return (x["chaine"] != "begaudeau", x["langue"] != "fr", -x["duree"])


def pour(titres, realisateurs, cineastes=True):
    """Ce qu'il y a sur un film (avec la minute si on la connaît), et sur son ou ses cinéastes."""
    cles = {_cle_titre(t) for t in titres} - {""}
    reals = ", ".join(realisateurs)
    film, cineaste = [], []
    for e in charger()["ecoutes"].values():
        trouve = None
        if "chaine" in e:
            trouve = _film_autre_chaine(e, cles, reals)
        else:
            for f in e["films"]:
                qui = f["r"] or ", ".join(e["cineastes"])
                if cles & {_cle_titre(t) for t in [f["titre"], *f.get("titres", [])]} and (not reals or not qui or meme_personne(qui, reals)):
                    trouve = f
        if trouve:
            film.append(_montrer(e, trouve.get("debut")))
        elif cineastes and reals and (any(meme_personne(n, reals) for n in e["cineastes"] + [f["r"] for f in e["films"]] if n) or
                                      "chaine" in e and any(_nomme(r, e["sujet"]) for r in reals.split(", "))):
            f = next((f for f in e["films"] if f["r"] and meme_personne(f["r"], reals)), {})
            cineaste.append(dict(_montrer(e, f.get("debut")), sur=f.get("titre", "")))
    return {"film": sorted(film, key=_ordre), "cineaste": sorted(cineaste, key=_ordre)}


def _montrer(e, debut=None):
    url = e["url"]
    if debut and debut > 60:
        url += f"&t={debut}s" if "youtube.com" in url else f"#t={debut}" if "soundcloud" in url else ""
    reals = dict.fromkeys(f["r"].replace("Hong Sangsoo, Hong Sang-soo", "Hong Sang-soo") for f in e["films"] if f["r"])
    return {"id": e["id"], "chaine": e.get("chaine", "begaudeau"), "langue": e.get("langue", "fr"), "avec": e.get("avec", ""),
            "r": next(iter(reals)) if len(reals) == 1 else "", "emission": e["emission"], "titre": e["titre"], "films": [f["titre"] for f in e["films"]],
            "duree": e["duree"], "date": e["date"], "url": url, "debut": debut if debut and debut > 60 else None}


# ---------- titre tapé autrement ----------
def _connus():
    """Titres connus (coffre, tops, écoutes) : [(titre, cinéastes, clé, clé sans l'article, clé d'un seul tenant)]."""
    _, index = coffre()
    ec = charger()["ecoutes"]
    if _memo.get("connus_de") != (id(index), id(ec)):
        vus = {}
        for groupe in index.values():
            for titres, reals in groupe:
                for t in titres:
                    vus.setdefault((cle(t), cle(", ".join(reals))), (t, ", ".join(reals)))
        for e in ec.values():
            for f in e["films"]:
                for t in [f["titre"], *f.get("titres", [])]:
                    vus.setdefault((cle(t), cle(f["r"])), (t, f["r"]))
        _memo["connus"] = [(t, r, k, _cle_titre(t), k.replace(" ", "")) for (k, _), (t, r) in vus.items() if k]
        _memo["connus_de"] = (id(index), id(ec))
    return _memo["connus"]


def film_connu(film, realisateur=""):
    k = _cle_titre(film)
    for t, r, _, sans, _ in _connus():
        if sans == k and (not realisateur or meme_personne(realisateur, r)):
            return {"titre": t, "r": r}
    return None


def corriger(film, realisateur=None, rien_trouve=False):
    """Le film voulu quand le titre est tapé autrement : « lenfance nue », « l'enfance nue pialat »,
    et, si la recherche n'a rien donné, à une ou deux lettres près. None si le titre est déjà le bon."""
    k, sans = cle(film), _cle_titre(film)
    if not k or film_connu(film):
        return None
    connus = [x for x in _connus() if not realisateur or not x[1] or meme_personne(realisateur, x[1])]
    colle = k.replace(" ", "")
    for t, r, _, s, c in connus:      # apostrophe, espace ou trait d'union oubliés
        if len(colle) > 4 and colle in (c, s.replace(" ", "")):
            return {"titre": t, "r": realisateur or ""}
    trouves = []
    for t, r, _, s, _ in connus:      # titre et cinéaste dans la même case, dans un sens ou dans l'autre
        mots_, titre = sans.split(), s.split()
        n = len(mots_) - len(titre)
        if r and n > 0:
            for reste, milieu in ((mots_[len(titre):], mots_[:len(titre)]), (mots_[:n], mots_[n:])):
                while len(reste) > 1 and reste[-1] in ("de", "d", "le", "la", "les", "l") or reste[0] in ("de", "d", "par"):
                    reste = reste[:-1] if reste[0] not in ("de", "d", "par") else reste[1:]
                    if not reste:
                        break
                noms = [cle(nom_court(x) or x).split()[-1:] for x in r.split(", ")]
                if reste and milieu == titre and set(reste) <= set(cle(r).split()) and any(x and x[0] in reste for x in noms):
                    trouves.append((len(titre), {"titre": t, "r": r.split(", ")[0]}))
    if trouves:
        return max(trouves, key=lambda x: x[0])[1]
    if rien_trouve and len(colle) > 5:
        proche = max(((SequenceMatcher(None, colle, c).ratio(), t) for t, _, _, _, c in connus if abs(len(c) - len(colle)) < 4), default=(0, ""))
        if proche[0] >= 0.87:
            return {"titre": proche[1], "r": realisateur or ""}
    return None


def pour_recherche(film, realisateur=None):
    """« nom » : le cinéaste, quand c'est un nom et non un titre qui a été tapé."""
    eq, k = equivalents(film, realisateur), _cle_titre(film)
    noms = [realisateur] if realisateur else eq["noms"]
    if not noms and not eq["homonymes"]:      # film inconnu du coffre : son cinéaste d'après les écoutes
        reals = {cle(r): r for _, r, _, sans, _ in _connus() if sans == k and r}
        noms = [*reals.values()] if len(reals) == 1 else []
    titres = [film] + [t for t, _ in eq["titres"]]
    for e in charger()["ecoutes"].values():      # autres titres du même film, connus par une autre écoute (« Naked Childhood »)
        for f in e["films"]:
            tous = [f["titre"], *f.get("titres", [])]
            if len(tous) > 1 and k in map(_cle_titre, tous) and (not noms or not f["r"] or any(meme_personne(n, f["r"]) for n in noms)):
                titres += tous
    res = dict(pour(titres, noms), real=noms[0] if len(noms) == 1 else "")
    if not noms and not res["film"]:
        qui = {cle(n): n for _, r, _, _, _ in _connus() for n in r.split(", ") if cle(film) in (cle(n), cle(nom_court(n) or n))}
        if len(qui) == 1:
            res = dict(pour([], [*qui.values()]), nom=next(iter(qui.values())))
    return res


def tout():
    """Pour l'onglet « À écouter » : toutes les écoutes, avec les films du coffre dont elles parlent."""
    rafraichir()
    films, _ = coffre()
    base = charger()
    etat = hash(tuple((f["titre"], f["etat"], f.get("vu_le", "")) for f in films))
    if _memo.get("tout") and _memo["etat"] == etat:      # le calcul prend quelques secondes : gardé tant que rien ne change
        return _memo["tout"]
    liste = {e["id"]: dict(_montrer(e), coffre=[], cineastes=e["cineastes"] + [f["r"] for f in e["films"] if f["r"]])
             for e in base["ecoutes"].values()}
    for f in films:
        for x in pour(f["titres"], f["realisateurs"], False)["film"]:
            liste[x["id"]]["coffre"].append({"id": identifiant(f), "titre": f["titre"], "etat": f["etat"],
                                             "vu_le": f.get("vu_le", ""), "debut": x["debut"], "url": x["url"]})
    # les premiers « Tout va bien » n'ont pas de date sûre : ils vont de septembre 2025 à février 2026
    rang = lambda e: e["date"] or (f"2026-01-{int(e['id'][4:]):02d}" if e["id"].startswith("tvb-") else "")  # noqa: E731
    noms = {"begaudeau": "François Bégaudeau", "perso": "Mes ajouts", **chaines.NOMS}
    _memo["tout"] = {"ecoutes": sorted(liste.values(), key=rang, reverse=True), "maj": base["maj"],
                     "chaines": {c: {"nom": n, "langue": next((e["langue"] for e in liste.values() if e["chaine"] == c), "fr"),
                                     "nb": sum(e["chaine"] == c for e in liste.values())} for c, n in noms.items()}}
    _memo["etat"] = etat
    return _memo["tout"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    h = lambda s: f"{s // 3600} h {s % 3600 // 60:02d}" if s else "?"  # noqa: E731
    if len(sys.argv) > 1:
        r = pour_recherche(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
        for nom, l in (("Sur ce film", r["film"]), ("Sur son cinéaste", r["cineaste"])):
            for x in l:
                print(f"{nom} : {x['emission']} — {x['titre']}{' — ' + x['avec'] if x['avec'] else ''} ({h(x['duree'])}{', en anglais' if x['langue'] == 'en' else ''}) {x['url']}")
        return
    for s in mettre_a_jour():
        print("Souci :", s)
    l = tout()["ecoutes"]
    print(f"{len(l)} écoutes, {sum(e['duree'] for e in l) // 3600} heures")
    for etat, nom in (("vu", "Films vus"), ("avoir", "Dans « À voir »")):
        print(f"\n{nom} :")
        for e in l:
            for f in e["coffre"]:
                if f["etat"] == etat:
                    print(f"  {f['titre']} : {e['emission']}{', ' + e['avec'] if e['avec'] else ''} ({h(e['duree'])}" + (f", à partir de {h(f['debut'])}" if f["debut"] else "") + ")")


if __name__ == "__main__":
    main()
