"""Les autres chaînes de « À écouter » : conférences, ciné-clubs et leçons de cinéma, en français et en anglais.

Appelé par ecoutes.py. Uniquement des listes publiques : flux RSS des podcasts, page « Forum Replay » du Forum des images
et API publique de Dailymotion (pour les durées). On ne garde que ce qui dure au moins 35 minutes et parle de cinéma :
ni séries, ni jeux vidéo, ni comptes rendus de festival au jour le jour.
"""
import html
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

from cahiers_films import cle

MINIMUM = 35 * 60
BEGAUDEAU = "begaudeau"      # il a déjà ses propres sources
AGENT = "cinematheque-perso/1.0 (script personnel)"
SOUNDCLOUD = "https://feeds.soundcloud.com/users/soundcloud:users:%s/sounds.rss"
FORUM = "https://www.forumdesimages.fr/videos?theme=51"
DAILYMOTION = "https://api.dailymotion.com/user/forumdesimages/videos?fields=id,title,duration,created_time&limit=100"
# coquilles et cas tordus des titres de la Cinémathèque et de Microciné
COQUILLES = {"d'anthony Mann": "d'Anthony Mann", "SUR GOGARD": "Sur Godard", "SUR GODARD": "Sur Godard", "Washigton": "Washington",
             "Au hazard": "Au hasard", "Espion(s)": "Espion(s) (Nicolas Saada)", "Sobibor, de": "Sobibor de",
             "d'Eloy de La Iglesia": "(Eloy de la Iglesia)", '"The Mackintosh Man" (Le Piège) de John Huston': "Le Piège (John Huston)",
             "Francis Ford Coppola (Mégalopolis)": "Mégalopolis (Francis Ford Coppola)", "DEWAERE": "Patrick Dewaere", "Darjeeling Ltd": "Darjeeling Limited",
             "Il Était une fois à Hollywood": "Once Upon a Time... in Hollywood"}
NOMS = {"cinematheque": "Cinémathèque", "forum": "Forum des images", "college": "Collège de France", "cda": "CDA Cinéma", "femis": "La Fémis", "microcine": "Microciné",
        "cdnt": "Cinéphiles de notre temps", "dvdclassik": "DVDClassik", "planlarge": "Plan large", "fid": "FIDMarseille", "critikat": "Critikat",
        "lincoln": "Lincoln Center", "filmcomment": "Film Comment", "harvard": "Harvard Film Archive", "cinematologists": "The Cinematologists",
        "dga": "Director’s Cut (DGA)", "deakins": "Team Deakins", "masters": "Masters of Cinema Cast", "wiseman": "Wiseman Podcast", "edimbourg": "Edinburgh Film Podcast",
        "cinematalk": "Cinematalk", "filmforum": "Film Forum", "gresham": "Gresham College"}


def octets(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.read()
    except urllib.error.URLError as x:
        if not isinstance(x.reason, ssl.SSLCertVerificationError):
            raise
    # Python connaît mal certains certificats récents : le curl du système, lui, sait les vérifier (il refuse les mauvais)
    curl = os.path.join(os.environ["SystemRoot"], "System32", "curl.exe") if sys.platform == "win32" else "curl"
    r = subprocess.run([curl, "-sSfL", "--proto", "=https", "-m", "60", "-A", AGENT, url],
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise OSError(r.stderr.decode("utf-8", "replace").strip()[:200])
    return r.stdout


def lire(url):
    return octets(url).decode("utf-8")


def propre(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


def corriger(t):
    for a, b in COQUILLES.items():
        t = t.replace(a, b)
    return t


def _fiche(chaine, ident, e, titre, films=(), avec="", sujet="", langue="fr"):
    return {"id": f"{chaine}-{ident}", "chaine": chaine, "emission": NOMS[chaine], "titre": titre, "avec": avec, "films": list(films),
            "cineastes": [], "sujet": sujet or e["titre"], "url": e["lien"], "duree": e["duree"], "date": e["date"], "langue": langue}


# « L'Ange Ivre d'Akira Kurosawa », « Le Voyeur (Michael Powell) », « du Rayon vert d'Eric Rohmer »
_NOM = r"(?:[A-ZÉÈÎÖ][\w.'’-]*|de|De|von|van|di|La|et|&|,)"
def film_de(texte):
    """Un titre et son cinéaste, ou None."""
    t = texte.strip(' "«».,')
    m = re.match(r"(.+?)\s+\(([^()]+)\)?\s*$", t)
    if m and not re.search(r"\d{3}|avec |animé", m[2]):
        return {"titre": m[1].strip(' "«»'), "r": m[2].strip()}
    m = re.match(rf"(.+)\s+(?:de |d['’]\s?)({_NOM}(?: {_NOM})+|Rossellini)(?: \(.*)?$", t)
    if m:
        return {"titre": m[1].strip(' "«»'), "r": m[2].strip()}
    return None


def _article(contraction, titre):
    """« à propos du Cercle rouge » -> « Le Cercle rouge »."""
    return {"du": "Le ", "des": "Les "}.get(contraction, "") + titre


# ---------- en français ----------
def cinematheque(episodes):
    for e in episodes(SOUNDCLOUD % "26334342"):
        t = corriger(re.sub(r"\s+", " ", e["titre"]))
        if e["duree"] < MINIMUM or re.search(r"(?i)^une page de cin|^présentation|^les ciné-clubbeurs|table ronde en hommage", t):
            continue
        films, avec, titre = [], "", t
        m = re.match(r"(?i)(le\s+cin[ée]-?club de (?:frédéric bonnaud|murielle joudet))\s*-\s*(?:s\d+ep\d+|\d+)\s*-?\s*(?:\(?s\d+ep\d+[^)-]*\)?\s*-\s*)?(.+)", t)
        if m:
            avec, reste = re.sub(r"(?i)^le\s+cin[ée]-?club", "Ciné-club", m[1]), re.sub(r" \(avec ([^)]+)\)$", "", m[2])
            avec += "".join(f" (avec {x})" for x in re.findall(r" \(avec ([^)]+)\)$", m[2]))
            films = [film_de(reste) or {"titre": reste, "r": ""}] if not re.match(r"Deux films", reste) else []
            titre = films[0]["titre"] if films else reste
        else:
            m = re.match(r"(?i)((?:parlons cinéma|discussion|dialogue|intervention|rencontre|table ronde|aujourd'hui|les indispensables|d\. labourier)\b.*?)\s+(?:à propos|sur) ?(du|des|de |d['’]|)\s*(.+)$", t) or \
                re.match(r"(?i)(parlons cinéma avec.*?)(?: - | ?: )()(.+)$", t) or re.match(r"(Dialogue .*?) (?:animé par .*? )?à propos (d')(.+)", t)
            if m and not re.search(r"(?i)\d films|série|chris marker|buster keaton", m[3]):
                avec = m[1].replace("avec...", "avec").replace("Avec...", "avec")
                avec = re.sub(r"(?i)^les indispensables du documentaire - |^aujourd'hui le cinéma\s+- ", "", avec)
                reste = re.sub(r"^son film ", "", m[3])
                f = film_de(reste)
                if f:
                    f["titre"] = _article(m[2].lower().strip(), f["titre"])
                    if cle(f["titre"]):
                        films, titre = [f], f["titre"]
                elif len(reste.split()) <= 8:
                    qui = re.sub(r"(?i)^.*? avec ", "", avec) if "son film" in m[3] else ""
                    films = [{"titre": _article(m[2].lower().strip(), reste.strip(' "')), "r": qui}]
                    titre = films[0]["titre"]
                if not films:
                    avec = ""
            m = re.match(r"(.+?) - ((?:Conférence|Dialogue|Discussion) (?:de|avec) .+)$", t) or re.match(r"(Sur Godard) - (.+)$", t)
            if m and not films:
                titre, avec = m[1], m[2]
        yield _fiche("cinematheque", cle(t).replace(" ", "-")[:70], e, titre, films, avec)


def _mots(t):
    return {m for m in cle(re.sub(r"\((VF|VO)\)", "", t)).split() if m not in
            {"de", "la", "le", "les", "l", "d", "du", "des", "par", "et", "a", "au", "en", "un", "une", "cours", "cinema", "conference", "master", "class", "masterclass", "rencontre", "exceptionnelle", "avec"}}


def forum(deja):
    """La page « Forum Replay » (tout le catalogue) croisée avec les durées de Dailymotion."""
    pages = []
    for a in re.findall(r'<article class="video-teaser.*?</article>', lire(FORUM), re.S):
        genre = propre((re.search(r"category=\d+\">(.*?)</a>", a) or ["", ""])[1])
        titre = propre(re.search(r"<h3>(.*?)</h3>", a, re.S)[1])
        texte = propre((re.search(r'field-description">(.*)$', a, re.S) or ["", ""])[1])
        lien = re.search(r'href="(/[^"?]+)"', a)[1]
        if genre in ("Cours de cinéma", "Master Class", "Conférence", "Table ronde", "Débat", "Interview", "Conversation", "Drôle de rencontre"):
            pages.append((lien.strip("/")[:90], genre, titre, texte))
    if not pages:
        raise ValueError("page Forum Replay illisible")
    vus = {i for i, *_ in pages if f"forum-{i}" in deja}
    videos, avant = {}, int(time.time())
    while True:      # la première fois : toute la chaîne ; ensuite, les 100 dernières vidéos suffisent
        n = len(videos)
        for p in range(1, 11 if not vus else 2):
            d = json.loads(lire(f"{DAILYMOTION}&page={p}&created_before={avant}"))
            videos.update((x["id"], x) for x in d["list"])
            time.sleep(.3)
            if not d["has_more"]:
                break
        if vus or len(videos) == n:
            break
        avant = min(x["created_time"] for x in videos.values())
    cat = [(x, _mots(x["title"])) for x in videos.values()]
    for ident, genre, titre, texte in pages:
        if ident in vus or re.search(r"(?i)séries? (mania|télé)|showrunner|jeux? vidéo|réalité virtuelle|\bVR\b|making.of|cadavre exquis|newimages|"
                                     r"étude de cas|paris studio|scam\b|webs[ée]rie|youtub|minute rose|géopolitique|\bIA\b|par jupiter|grand débat|bélarus|"
                                     r"manuscrit|dessin de presse|algorithme|misogynie|palmashow|film festival|financ|b[ée]gaudeau", titre + " " + texte):
            continue
        m = _mots(titre)
        note = lambda c: (round(len(m & c[1]) / max(1, len(m | c[1])), 2), "(VF)" in c[0]["title"], c[0]["duration"])  # noqa: E731
        x, mots = max(cat, key=note)
        if note((x, mots))[0] < .5 or x["duration"] < MINIMUM or re.search(r"(?i)koko le gorille", titre) or BEGAUDEAU in cle(x["title"]):
            continue
        court = re.split(r"\s*Dans le cadre d", texte)[0]
        avec = ""
        p = re.match(r"(.+?),? par ((?:[A-ZÉ]|de |d['’])[^«»]+?)\.?$", titre)
        if p and len(p[2].split()) <= 12:
            titre, avec = p[1].strip(), f"{genre} par {p[2]}"
        elif genre in ("Cours de cinéma", "Conférence"):      # l'orateur n'est nommé que dans le titre de la vidéo
            p = re.search(r"(?: - |,? par |[Cc]onférence d(?:e |['’]))([A-ZÉ][\w.'’-]+(?: [\w.'’-]+){1,3})$", re.sub(r" \(.*\)$| - V[FO]$", "", x["title"]))
            if not p or re.search(r"(?i)table|conférence|rendez", p[1]):
                p = re.search(r"(?i:cours[^.]*|conférence[^.]*) par ((?:[A-ZÉ][\w'’-]+ ?(?:de |du )?){2,4})", texte)
            if p:
                avec = f"{genre} par {p[1].strip()}"
        films = [{"titre": t.strip(), "r": r.strip(" .,")} for t, r in
                 re.findall(r"[«“]\s*([^»”]+?)\s*[»”],? (?:de |d['’])([A-ZÉ][^«»,.(]+?)(?= sorti| réalisé| \(|[.,]|$)", titre + ". " + court)]
        if "«La Vie est belle» ou les ruines" in titre:
            films = [{"titre": "La vie est belle", "r": "Frank Capra"}]
        m = re.match(r"(?:La )?(Master ?class|Rencontre)(?: exceptionnelle)? (?:de |d['’]|avec )(.+)$", titre, re.I)
        if m and not avec:
            titre, avec = m[2][0].upper() + m[2][1:], m[1]
        livre = re.search(r"(?i)\b(livre|ouvrage|article|texte|concept|critique publiée|chroniques|saison 2009-2010)\b", texte)
        e = {"titre": titre, "lien": "https://www.dailymotion.com/video/" + x["id"], "duree": x["duration"],
             "date": time.strftime("%Y-%m-%d", time.localtime(x["created_time"]))}
        sujet = titre if livre else f"{titre} . {court}"
        if not livre and films and re.match(r"«[^»]+» (?:de |d['’])[^:]+$", titre):
            titre = films[0]["titre"]
        yield _fiche("forum", ident, e, titre, [] if livre else films[:1], avec or genre, sujet)


def college(episodes):
    for e in episodes("https://podcast.college-de-france.fr/xml2/claire-denis.xml"):
        t = re.sub(r"^\d+ - ", "", e["titre"]).replace("Sortir de cette chambre à moi, chanceler, chavirer - ", "").strip(" -")
        f = _fiche("college", cle(e["titre"]).replace(" ", "-")[:70], e, t, [], "Claire Denis", "Claire Denis . " + t)
        if "Le Stalker" in t:
            f["films"] = [{"titre": "Stalker", "r": "Andreï Tarkovski"}]
        yield f


_HORS_SUJET = (r"(?i)fais croquer|\blive\b|présentation|le hobbit|comédien|m'boro|cinéma du r[ée]el|b[ée]gaudeau|edition \d|^focus|fracture|"
               r"tout va bien|^tvb|ans feat|best of|la critique de|compositeur|you ?tube|acteur\b|, cinéaste|, écrivain|agence|seddiki|tientcheu|trump|40 ans|légendes ne meurent|gimeno|benallal|ferhani|"
               r"critique de cinéma radio|autrement|\(critique de cinéma\)")


def microcine(episodes, url):
    for e in episodes(url):
        t = corriger(e["titre"])
        if e["duree"] < MINIMUM or re.search(_HORS_SUJET, t):
            continue
        avec, titre = "", re.sub(r"^#\d+ ", "", t)
        m = re.match(r"(.+?)\s*(?:feat\.?|avec)\s+(.+)$", titre)
        if m:
            titre, avec = m[1], "avec " + m[2].strip()
        m = re.match(r"(?i)(la bande des 4|on y reviendra|mauvais genre|les bonnes intentions|c'était mieux avant|cycle hong sangsoo)[\s(–-]*(?:(?:[ée]pisode|ep\.?) ?\d+\)?)?[\s)–-]*(.*)", titre)
        films = []
        if m:
            titre, avec = m[2] or m[1], " ".join(filter(None, [m[1][0].upper() + m[1][1:].lower().replace("hong sangsoo", "Hong Sangsoo"), avec]))
            if "hong" in m[1].lower():
                films = [{"titre": titre.strip(" -"), "r": "Hong Sangsoo, Hong Sang-soo"}]
            else:
                films = [{"titre": a.strip(" &,/"), "r": re.sub(r",? ?\d{4}.*", "", b)} for a, b in re.findall(r"([^()]+?)\s*\(([^()]+)\)", titre)]
                x = re.match(r"(.+), ([A-Z]\w+ [A-Z]\w+), (\d{4})$", titre)
                films = [{"titre": x[1], "r": x[2]}] if x else films
                if not films and "bande" in m[1].lower() or " / " in titre:      # une liste de films, ou de cinéastes
                    films = [{"titre": a.strip(" ()"), "r": ""} for a in re.split(r", | & | - | / ", titre)]
                    titre = titre.strip("()")
        yield _fiche("microcine", "a-" + cle(t).replace(" ", "-")[:60], e, titre.strip(" -"), films, avec, t)


# ---------- en anglais ----------
_SUITE = r"(?: \+ .*| at .*Festival.*|,? with .*)?$"


def lincoln(episodes):
    for e in episodes(SOUNDCLOUD % "4625778"):
        t = re.sub(r"^(?:#\d+\s*-?\s*|NYFF\d+ Day \d+: )+", "", e["titre"])
        if e["duree"] < MINIMUM or re.search(r"(?i)preview|programmer|festival report|emmy|awards?\b|podcast announcement", t):
            continue
        yield _anglais("lincoln", e, t)


def film_comment(episodes):
    for e in episodes("https://feeds.transistor.fm/the-film-comment-podcast"):
        t = re.sub(r"^(?:The Film Comment Podcast: |Interview: |At Home #\d+ - )", "", e["titre"])
        if e["duree"] < MINIMUM or re.search(
                r"(?i)\b(cannes|sundance|toronto|tiff|berlin(ale)?|venice|rotterdam|locarno|karlovy|true/false|nyff|sxsw|tokyo|mumbai|marrakech)\b.*(\d|day|preview|two|one|three|round)|"
                r"preview|critics academy|^cannes|^sundance|^toronto|^venice|^berlin|festival|iffr|^at home|halloween|the launch|new releases|rep report|podcast announcement", t):
            continue
        yield _anglais("filmcomment", e, t)


def _anglais(chaine, e, t):
    m = re.match(r"(.+?) on (?:the (?:making|suspense|theme)[^A-Z]*)?(.+?)" + _SUITE, t)
    films, titre, avec = [], t, ""
    conversation = re.match(r"In Conversation with\W*(.+)$", t, re.I) or re.match(r"(.+?) In Conversation(?: with)?$", t, re.I)
    if m and (m[2][0].islower() or re.match(r"(?:Screen|Film|Filmmaking)\b", m[2])):
        m = None
    elif conversation:
        titre, avec = conversation[1], "in conversation"
    elif m:
        films = [{"titre": x.strip(" “”\"'"), "r": ""} for x in re.split(r" \+ | & (?=[A-Z][^&]+ on )", m[2])]
        titre, avec = m[2], m[1]
    else:
        m = re.match(r"(.+?),? with ([A-Z].+)$", t)
        if m and "onversation" not in m[1]:
            titre, avec = m[1], "with " + m[2]
            films = [{"titre": x.strip(), "r": ""} for x in re.split(r" and | & ", m[1])]
    if len(re.findall(r" on (?=[A-Z])", t)) > 1:      # plusieurs entretiens à la suite : l'intitulé entier
        titre, avec = t, ""
    if not films:
        films = [{"titre": t.strip("'\" "), "r": ""}]
    f = _fiche(chaine, cle(e["titre"]).replace(" ", "-")[:60] + "-" + e["date"][2:7], e, titre, films, avec, t, "en")
    f["texte"] = cle(t + " " + e["texte"][:1500])      # sert à vérifier que l'épisode nomme bien le cinéaste
    return f
