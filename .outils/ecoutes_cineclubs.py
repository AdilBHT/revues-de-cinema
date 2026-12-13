"""« À écouter » : ciné-clubs et longues discussions en français, lus dans leurs podcasts (historique complet et durées).

CDA Cinéma (Centre des arts d'Enghien : Thoret, Bergala, Douchet, Garson, Macheret, Burdeau…), Cinéphiles de notre temps,
DVDClassik, Plan large (France Culture), FIDMarseille, Critikat. Appelé par ecoutes.py.
"""
import re

from cahiers_films import cle
from ecoutes_chaines import MINIMUM, _fiche

CDA, CDA_YOUTUBE = "https://anchor.fm/s/58eee2a8/podcast/rss", "UCzDBJkZRrKWP_XWJ5iqJDGw"
CDNT = "https://cinephilesdnt.lepodcast.fr/rss"
DVDCLASSIK = "https://feed.ausha.co/owvJjhv9Nv62"
PLAN_LARGE = "https://radiofrance-podcast.net/podcast09/podcast_1bb09925-cb91-4a96-bef8-264b10dc8a9d.xml"
FID = "https://feeds.transistor.fm/fid-festival-international-de-cinema-de-marseille"
CRITIKAT = "https://www.critikat.com/feed/podcast/critikat/"

# un nom : « Max Ophuls », « Eric von Stroheim », « F. W. Murnau », « Joel et Ethan Coen »
_MOT = r"(?:[A-ZÀ-ÖØ-Þ][\w.'’-]*)"
_NOM = rf"{_MOT}(?:(?: (?:et|&|de|De|von|van|di|da|del|della|la|le|El|ben))* {_MOT}){{0,4}}"
_AN = r"(?:18|19|20)\d\d"


def _longs(episodes, url):
    return (e for e in episodes(url) if e["duree"] >= MINIMUM)


# séances dont la présentation ne donne pas le cinéaste, ou mal
_CDA_FILMS = {"West Side Story": "Robert Wise", "À bout de souffle": "Jean-Luc Godard", "We blew it": "Jean-Baptiste Thoret", "Le Fleuve": "Jean Renoir",
              "La Règle du Jeu": "Jean Renoir", "Partie de Campagne": "Jean Renoir", "La Chienne": "Jean Renoir", "La La Land": "Damien Chazelle",
              "Coup de Cœur": "Francis Ford Coppola", "Born yesterday": "George Cukor", "Salò ou les 120 Journées de Sodome": "Pier Paolo Pasolini",
              "Victor Victoria": "Blake Edwards", "Les femmes de ses rêves": "Peter Farrelly, Bobby Farrelly", "L'impasse": "Brian De Palma", "L'Impasse": "Brian De Palma"}
_CDA_CINEASTES = {"Pier Paolo Pasolini": "Pier Paolo Pasolini", "Deux Folies de Lubitsch": "Ernst Lubitsch", "3 courts-métrages d'Andreï Tarkovski": "Andreï Tarkovski"}


def _realisateur(titre, parenthese, texte):
    """Le cinéaste d'une séance du CDA : dans la présentation (« de Max Ophuls / 1949 »), sinon dans l'intitulé."""
    if titre in _CDA_FILMS:
        return _CDA_FILMS[titre]
    texte = re.sub(r"[\s\u2060]+", " ", texte)
    t = r"[\"“«]\s*" + re.escape(titre) + r"\s*[\"”»]"
    for modele in (rf"{t} ?\((?:[^()]*, )?({_NOM}),? ?{_AN}\)", rf"(?i:{t}) (?:de |d['’])({_NOM}) ?\(", rf"(?:^| )(?:[Dd]e |[Dd]['’])({_NOM}) ?/ ?{_AN}",
                   rf"\((?:[^()]*, )?({_NOM}), {_AN}\)", rf"(?i:{t}),? (?:réalisé par |de |d['’])({_NOM})"):
        m = re.search(modele, texte)
        if m:
            return re.sub(r"^[A-ZÀ-Þ' ]+ de (?=[A-Z])", "", m[1])      # « UNE INCONNUE de Max Ophuls »
    dedans = [x.strip() for x in parenthese.split(",") if not re.fullmatch(rf"\s*{_AN}\s*", x)]
    m = re.search(r"de (.+)$", dedans[-1]) if dedans else None
    return m[1] if m else dedans[-1] if dedans and re.search(_AN, parenthese) else ""


_DEUX_TITRES = {"Le garde du corps / Yojimbo": ("Le Garde du corps", "Akira Kurosawa", ["Yojimbo"]),
                "Dressed to Kill": ("Pulsions", "Brian De Palma", ["Dressed to Kill"])}


def _seance(titre):
    """« CDA CINÉMA — "Furie" (1936) par Jean Douchet » : film, parenthèse, intervenant."""
    t = re.sub(r"^CDA CINÉMA\s*[—–-]\s*", "", titre).replace("courts-mérages", "courts-métrages")
    suite = r'\s*(?:\(([^()]*)\))?,?\s*((?:rencontre )?(?:par|avec) .+?)(?:\s*\([\d/]+\))?$'
    m = re.match(r'["“«]\s*([^"“”«»]+?)\s*["”»]' + suite, t) or re.match(r"([^(]+?)" + suite, t)
    return (m[1], m[2] or "", m[3]) if m else (t, "", "")


def cda(episodes, videos, connues):
    """Toutes les séances ; le lien mène à YouTube quand la vidéo est, ou a été, dans les 15 dernières de la chaîne."""
    ident = lambda film, qui: cle(f"{film} {qui}").replace(" ", "-")[:80]  # noqa: E731
    try:
        youtube = {ident(*_seance(v["titre"])[::2]): "https://www.youtube.com/watch?v=" + v["id"] for v in videos(CDA_YOUTUBE)}
    except Exception:  # noqa: BLE001  le podcast suffit
        youtube = {}
    vus = set()
    for e in _longs(episodes, CDA):
        film, parenthese, qui = _seance(e["titre"])
        i = ident(film, qui)
        if i in vus:      # « Elle et Lui » de 1939, puis de 1957 ; ou le même film, une autre année
            i += "-" + e["date"]
        vus.add(i)
        deja = connues.get("cda-" + i, {}).get("url", "")
        e["lien"] = youtube.get(i) or (deja if "youtube.com" in deja else e["lien"])
        films = []
        if film in _DEUX_TITRES:
            t, r, autres = _DEUX_TITRES[film]
            films = [{"titre": t, "r": r, "titres": autres}]
        elif parenthese:
            r = _realisateur(film, parenthese, e["texte"])
            autres = [x.strip() for x in parenthese.split(",") if cle(x) != cle(r) and not re.fullmatch(rf"\s*{_AN}\s*", x) and not re.search(r"\bde [A-Z]", x)]
            films = [{"titre": film, "r": r, "titres": autres}]
        x = _fiche("cda", i, e, film, films, qui)
        if film in _CDA_CINEASTES:
            x["cineastes"] = [_CDA_CINEASTES[film]]
        yield x


_CDNT_FILMS = {1: ("Masculin Féminin", "Jean-Luc Godard"), 3: ("Ténèbres", "Dario Argento"), 5: ("Phantom Thread", "Paul Thomas Anderson"),
               6: ("La Dernière Piste", "Kelly Reichardt"), 14: ("Baisers volés", "François Truffaut")}


def cinephiles(episodes):
    for e in _longs(episodes, CDNT):
        m = re.match(r"(?:Cinéphiles de notre temps|CDNT) #?(\d+) ?- ?(.+)$", e["titre"])
        if not m:
            continue
        n, titre, avec = int(m[1]), m[2], ""
        x = re.match(r"(.+?),? avec (.+)$", titre) or re.match(r"(?P<b>[^:]+?) : (?P<a>.+)$", titre)
        if x:
            titre, avec = (x["a"], x["b"]) if "a" in x.groupdict() else (x[1], x[2])
            avec = "avec " + avec
        film = _CDNT_FILMS.get(n)
        yield _fiche("cdnt", n, e, titre.replace('"', ""), [{"titre": film[0], "r": film[1]}] if film else [], avec, m[2])


def dvdclassik(episodes):
    """Dans la présentation : « ▪ Troubles (Shattered - 1991) de Wolfgang Petersen - En Blu-ray… »."""
    for e in _longs(episodes, DVDCLASSIK):
        if "Bilan" in e["titre"] or "éditeur" in e["titre"]:
            continue
        texte = re.sub(r"\s+", " ", e["texte"])
        mois = re.match(r"[\w\u00c0-\u00ff]+ \d{4} ?[/-] ?(.+)$", e["titre"])
        sujet, films, avec = mois[1] if mois else e["titre"], [], ""
        if mois:
            dit = {cle(x) for x in re.split(r" / | - |: ", sujet)}
            for t, o, r in re.findall(rf"▪ ?([^▪()]+?) ?\((?:([^()]*?) ?[-–—,] ?)?{_AN}\) ?(?:de |d['’])({_NOM})", texte):
                films.append({"titre": t.strip(), "r": r, "titres": [o.replace("VF :", "").strip()] if o.strip() else []})
            m = re.match(r"([^:/]+?) : ", sujet)
            auteur = m[1].title() if m and "PRÉ" not in m[1] else ""
            liste = [x.strip() for x in re.split(r" / | - ", sujet[len(m[0]) if m else 0:])] if " / " in sujet or " - " in sujet else []
            if any(cle(f["titre"]) in dit for f in films):
                titre = " / ".join(f["titre"] for f in films)
            elif liste:
                liste = [x.capitalize() if x.isupper() else x for x in liste]
                titre = " / ".join(liste)
                films = films or [{"titre": x, "r": auteur} for x in liste]
            else:
                titre = sujet.replace("HONK KONG", "HONG KONG")
                titre = titre.capitalize().replace("kong", "Kong") if titre.isupper() else titre
            titre = f"{auteur} : {titre}" if auteur else f"Pré-Code : {titre}" if m else titre
        else:
            m = re.match(r"[\"“]([^\"”]+)[\"”] ?-? ?(?:Entretien )?(avec .+)$", sujet)
            titre, avec = (m[1], m[2]) if m else (sujet, "")
        yield _fiche("dvdclassik", cle(e["titre"]).replace(" ", "-")[:70], e, titre, films, avec, titre)


def plan_large(episodes):
    """France Culture ne laisse dans le flux que l'année en cours ; ce qui en sort est gardé."""
    for e in _longs(episodes, PLAN_LARGE):
        m = re.match(r"(.+?),? avec ([A-ZÀ-Þ].+)$", e["titre"])
        films = [{"titre": t, "r": r} for t, r in re.findall(rf'"([^"]+)"(?:,? (?:de |d[\'’])({_NOM}))?', e["titre"])]
        yield _fiche("planlarge", cle(e["titre"]).replace(" ", "-")[:70], e, (m[1] if m else e["titre"]).replace('"', ""), films, "avec " + m[2] if m else "", e["titre"])


def fid(episodes):
    for e in _longs(episodes, FID):
        if "directrice du festival" in e["titre"] or "Dobreva" in e["titre"]:
            continue
        plateau = re.match(r"Les plateaux du FID (\d+) #\d+ - (.+)$", e["titre"])
        titre = plateau[2] if plateau else re.sub(r"^FID \d+[^|I]*[|I] ?|(?i:forum \d+ ?[-:] ?)", "", e["titre"]).strip(" «»")
        films = [{"titre": t.strip(), "r": ""} for t in plateau[2].split(" / ")] if plateau else []
        yield _fiche("fid", cle(e["titre"]).replace(" ", "-")[:70], e, titre, films, "", titre)


def critikat(episodes):
    for e in _longs(episodes, CRITIKAT):
        m = re.match(r"(?i)(l[’']ombre d[’']un doute|hatari|scanners) – (.+)$", e["titre"])
        if not m:
            continue
        texte, films = re.sub(r"\s+", " ", e["texte"]), []
        if "ombre" in m[1].lower():
            titres = m[2].split(" / ")
            for i, t in enumerate(titres):      # « débattent de Oui de Nadav Lapid et de Kontinental ’25 de Radu Jude. Disponible… »
                x = re.search(rf"{re.escape(t)} ?(?:de |d['’])(.+?)(?:\.(?= )|$)", texte)
                r = re.split(r",? et (?:de |d['’])?" + re.escape(titres[i + 1]), x[1])[0] if x and i + 1 < len(titres) else x[1] if x else ""
                films.append({"titre": t, "r": r.replace(" et ", ", ") if re.fullmatch(_NOM, r) else ""})
        yield _fiche("critikat", cle(e["titre"]).replace(" ", "-")[:70], e, m[2], films, m[1][0].upper() + m[1][1:].lower(), m[2])
