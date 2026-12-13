"""« À écouter » : longues discussions en anglais, lues dans leurs podcasts (la Harvard Film Archive est à part, ecoutes_harvard.py).

The Cinematologists (deux universitaires), DGA (un cinéaste interroge un cinéaste), Masters of Cinema Cast (films du patrimoine),
Wiseman Podcast (un film de Wiseman par épisode), Université d'Édimbourg, Cinematalk (cinémathèque de Madison), Film Forum (New York),
Team Deakins (seulement les cinéastes), Gresham College (seulement les conférences sur le cinéma). Appelé par ecoutes.py.
"""
import html
import re

from cahiers_films import cle
from ecoutes_chaines import MINIMUM, SOUNDCLOUD, _fiche

CINEMATOLOGISTS = "https://api.substack.com/feed/podcast/1792826/s/145005.rss"
DGA = "https://feed.podbean.com/thedirectorscutadgapodcast/feed.xml"
MASTERS = "https://media.rss.com/mastersofcinemacast/feed.xml"
WISEMAN = "https://feeds.captivate.fm/wiseman-podcast/"
EDIMBOURG = "http://www.kaltura.com/api_v3/getFeed.php?partnerId=2010292&feedId=1_xy3d94fs"
CINEMATALK = SOUNDCLOUD % "678539138"
FILM_FORUM = "https://rss.libsyn.com/shows/174782/destinations/1179374.xml"
DEAKINS = "https://rss.libsyn.com/shows/265448/destinations/2018942.xml"
GRESHAM = "https://rss.buzzsprout.com/1904814.rss"

# cinéastes que les intitulés ne donnent pas : « titre | autre titre = cinéaste »
_QUI = {cle(t): (r.strip(), [x.strip() for x in titres.split("|")]) for ligne in """
High Noon = Fred Zinnemann
The Friends of Eddie Coyle = Peter Yates
A Man for All Seasons = Fred Zinnemann
Coming Home = Hal Ashby
Human Desire = Fritz Lang
Three Days of the Condor = Sydney Pollack
Birdman of Alcatraz = John Frankenheimer
The Private Life of Sherlock Holmes = Billy Wilder
Silence = Martin Scorsese
Two Rode Together = John Ford
Too Late Blues = John Cassavetes
Das Cabinet Des Caligari | The Cabinet of Dr. Caligari = Robert Wiene
Man with a Movie Camera = Dziga Vertov
Pickup on South Street = Samuel Fuller
Vampyr = Carl Theodor Dreyer
Rocco and His Brothers = Luchino Visconti
The Birth of a Nation = D. W. Griffith
Day of the Outlaw = André De Toth
La signora di tutti = Max Ophuls
Metropolis = Fritz Lang
Ruggles of Red Gap = Leo McCarey
The Offence = Sidney Lumet
Ugetsu Monogatari | Ugetsu = Kenji Mizoguchi
Park Row = Samuel Fuller
Repo Man = Alex Cox
The Lost Weekend = Billy Wilder
Two for the Road = Stanley Donen
Le Silence de la mer = Jean-Pierre Melville
The Gospel According to St. Matthew = Pier Paolo Pasolini
Hands Over the City = Francesco Rosi
Le Amiche = Michelangelo Antonioni
A Time to Love and a Time to Die = Douglas Sirk
Red River = Howard Hawks
The Passion of Joan of Ark | The Passion of Joan of Arc = Carl Theodor Dreyer
Le Beau Serge = Claude Chabrol
Les Cousins = Claude Chabrol
Nosferatu = F. W. Murnau
Island of Lost Souls = Erle C. Kenton
For all Mankind = Al Reinert
Simon Killer = Antonio Campos
F for Fake = Orson Welles
Das Testament des Dr Mabuse | The Testament of Dr. Mabuse = Fritz Lang
Fear and Desire = Stanley Kubrick
Accattone = Pier Paolo Pasolini
Rumble Fish = Francis Ford Coppola
Will Success Ruin Rock Hunter = Frank Tashlin
Silent Running = Douglas Trumbull
Time Masters = René Laloux
The Murderer Lives at Number 21 = Henri-Georges Clouzot
Onibaba = Kaneto Shindo
House = Nobuhiko Obayashi
Sunrise | Sunrise: A Song of Two Humans = F. W. Murnau
Harakiri = Masaki Kobayashi
Salesman = Albert Maysles
Lifeboat = Alfred Hitchcock
Touch of Evil = Orson Welles
Floating Weeds = Yasujiro Ozu
Fantastic Planet = René Laloux
Two-Lane Blacktop = Monte Hellman
M = Fritz Lang
Mad Dectective | Mad Detective = Johnnie To
Punishment Park = Peter Watkins
Don't Look Now | Don't Look Now and Then = Nicolas Roeg
The Beast = Bertrand Bonello
Big Wednesday = John Milius
Plan 75 = Chie Hayakawa
Irma Vep = Olivier Assayas
Blood Simple = Joel Coen, Ethan Coen
Jonah who will be 25 in the Year 2000 = Alain Tanner
Cape Fear = Martin Scorsese
Radio On = Chris Petit
Western = Valeska Grisebach
Goodbye Dragon Inn | Goodbye, Dragon Inn = Tsai Ming-liang
Walkabout = Nicolas Roeg
Tokyo Story = Yasujiro Ozu
The Lobster = Yorgos Lanthimos
Speed = Jan de Bont
Sweet Country = Warwick Thornton
Children of Men = Alfonso Cuarón
Clueless = Amy Heckerling
Duck Soup = Leo McCarey
Her = Spike Jonze
A Ghost Story = David Lowery
The Piano = Jane Campion
In a Lonely Place = Nicholas Ray
Phantom Thread = Paul Thomas Anderson
La Notte = Michelangelo Antonioni
A New Leaf = Elaine May
Blade Runner 2049 = Denis Villeneuve
The Other Side of Hope = Aki Kaurismäki
Close-up = Abbas Kiarostami
Taxi Driver = Martin Scorsese
Victim = Basil Dearden
Eyes Without a Face = Georges Franju
Robocop = Paul Verhoeven
Lost in Translation = Sofia Coppola
Before Sunrise = Richard Linklater
Memento = Christopher Nolan
Broken Embraces = Pedro Almodóvar
The Last Detail = Hal Ashby
Ex_Machina | Ex Machina = Alex Garland
Mad Max = George Miller
Blue Steel = Kathryn Bigelow
Le Quai des Brumes = Marcel Carné
The Hunger = Tony Scott
The Trial = Orson Welles
In the Mood for Love = Wong Kar-wai
The Hitch-Hiker = Ida Lupino
Planes, Trains and Automobiles = John Hughes
Tony Manero = Pablo Larraín
Old Joy = Kelly Reichardt
Lost Highway = David Lynch
Aliens = James Cameron
Berberian Sound Studio = Peter Strickland
The Handmaiden = Park Chan-wook
Paris, Texas = Wim Wenders
The Dance of Reality = Alejandro Jodorowsky
Seven Samurai = Akira Kurosawa
Beau Travail = Claire Denis
Golden Eighties = Chantal Akerman
Mirror = Andrei Tarkovsky
Wanda = Barbara Loden
Kwaidan = Masaki Kobayashi
Antichrist = Lars von Trier
Excalibur = John Boorman
Hard Boiled = John Woo
Le deuxième souffle = Jean-Pierre Melville
Vanishing Point = Richard C. Sarafian
Carnal Knowledge = Mike Nichols
Little Murders = Alan Arkin
The Texas Chain Saw Massacre = Tobe Hooper
Raining in the Mountain = King Hu
The Incredible Shrinking Man = Jack Arnold
The Great Silence = Sergio Corbucci
Hill of Freedom = Hong Sang-soo
Gregory's Girl = Bill Forsyth
Ice Cold in Alex = J. Lee Thompson
Nomad = Patrick Tam
Rififi = Jules Dassin
Band of Outsiders = Jean-Luc Godard
Nashville = Robert Altman
The Runner = Amir Naderi
Chan is Missing = Wayne Wang
My Cousin Vinny = Jonathan Lynn
Chess of the Wind = Mohammad Reza Aslani
City Hall = Frederick Wiseman
American Dharma = Errol Morris
""".strip().splitlines() for titres, _, r in [ligne.partition(" = ")] for t in titres.split("|")}


def _longs(episodes, url):
    return (e for e in episodes(url) if e["duree"] >= MINIMUM)


def _film(titre, r=""):
    r2, titres = _QUI.get(cle(titre), ("", [titre]))
    return {"titre": titre, "r": r or r2, "titres": [x for x in titres if x != titre]}


def _rendre(chaine, e, titre, films, avec=""):
    f = _fiche(chaine, cle(e["titre"]).replace(" ", "-")[:60] + "-" + e["date"][2:7], e, titre, films, avec, titre if films else f"{titre} . {avec}", "en")
    f["texte"] = cle(e["titre"] + " " + e["texte"][:1500])      # sert à vérifier que l'épisode nomme bien le cinéaste
    return f


def _titre(t):
    """« BAND OF OUTSIDERS » -> « Band of Outsiders »."""
    if not t.isupper():
        return t
    t = re.sub(r"[^\W\d_][\w'’]*", lambda m: m[0][0] + m[0][1:].lower(), t)
    return re.sub(r"(?<=[\w,] )(?:Of|The|A|An|And|In|On|To|For|With|At|From|Is)\b", lambda m: m[0].lower(), t)


def cinematologists(episodes):
    vus = set()
    for e in _longs(episodes, CINEMATOLOGISTS):
        t = re.sub(r"^(?:\(?re-?post(?:ing)?\)?|\(?bonus\)?:?|ep ?\d+a?)\s*[-:]?\s*", "", e["titre"], flags=re.I)
        t = re.sub(r"^ep ?\d+a?\s*[-:]?\s*| - FilmStack.*$| \((?:in association|live from).*\)$", "", html.unescape(t), flags=re.I)
        t = t.replace("(Beyond Interpretation w/Chris Cassingham)", "(w/Chris Cassingham)")
        if re.search(r"(?i)berlinale|london film festival|film festival|cannes|filmstock|\breview\b|new release|recent|season (?:\d|finale)|\d season|episodes|long 2020|cinematic 2023|best films of|"
                     r"podcast|ask us|unsocial|summer special|apathy|academic practice|audio-viewers|big podcast news|uncertain kingdom|physical media|crossings|gagliano", t):
            continue
        m = re.match(r"(.+?)\s*\((?:w/|with |featuring |live |from |in |also |plus )\s*(.*)\)$", t, re.I) or re.match(r"(.+?) -? ?w/ ?(.+)$", t)
        titre, avec = (m[1], m[2]) if m else (t, "")
        titre = re.sub(r"^(David Lynch)'s ", "", titre)
        avec = re.sub(r"(?i)^(?:with |w/ ?)", "", avec)
        if re.search(r"(?i)association|garden|university|score|sept", avec):
            avec = ""
        if cle(titre) in vus:      # même épisode publié deux fois
            continue
        vus.add(cle(titre))
        x = re.match(r"(?:writer-)?dir(?:ector|\.) ([A-Z][\w'’-]+(?: [A-Z][\w'’-]+)+)", avec)
        noms = {"Mark Jenkin": ("Enys Men", "Bronco"), "Kim Longinotto": ("—",), "Kieran Evans": ("—",), "Finlay Pretsell": ("—",), "Jon Lefkovitz": ("—",), "Stephen Kijak": ("—",)}
        r = x[1] if x and titre.startswith(noms.get(x[1], "")) else ""      # « (w/director X) » : X a fait le film, sauf ces invités-là
        films = [_film(x, "" if cle(x) in _QUI else r) for x in re.split(r" / |/(?=I am)", titre) if len(x.split()) < 10]
        yield _rendre("cinematologists", e, titre, films, "with " + avec if avec else "")


def dga(episodes):
    """« Ad Astra with Director James Gray and Damien Chazelle (Episode 220) » : le premier nommé a fait le film."""
    for e in _longs(episodes, DGA):
        t = re.sub(r"^Episode \d+: | \(Ep(?:isode|\.)? ?\d+\)$", "", e["titre"]).strip()
        m = re.match(r"(.+?) with (?:Directors? )?(.+)$", re.sub("(?i)(I Carry You) with me", r"\1 With_Me", t), re.I)
        if not m or re.search(r"(?i)nominees|symposium|series|season|television|episode|an evening|women behind", m[1]):
            continue
        qui, film = m[2], m[1].replace("_", " ")
        if re.search(r"(?i)the craft|visual history|conversation", m[1]):
            yield _rendre("dga", e, re.sub(r" conducted by .*$", "", qui), [], film)
            continue
        noms = re.split(r", | and | & ", qui)
        r = ", ".join(noms[:-1]) if len(noms) > 1 else qui      # le dernier nommé mène l'entretien
        yield _rendre("dga", e, film, [{"titre": film, "r": r}], "with " + qui)


def masters(episodes):
    for e in episodes(MASTERS):
        t = re.sub(r"^Ep\w+(?: Episode)?(?: -)? (?:\d+|(?:(?:twenty|thirty|forty|fifty|sixty|seventy)\b ?)?(?:\w+)?) ?-? ?", "", e["titre"], flags=re.I).strip(" .-")
        if re.search(r"\b20\d\d\b|Review|Conversation", e["titre"]) or not t or 0 < e["duree"] < MINIMUM:
            continue
        yield _rendre("masters", e, t, [_film(x) for x in ([t] if cle(t) in _QUI else t.split(" and "))])


def wiseman(episodes):
    for e in _longs(episodes, WISEMAN):
        t = e["titre"]
        m = re.match(r"(.+?)(?:: First Reactions)? (?:with |w/|\+ )(.+)$", t) or re.match(r"(.+?)(?:: First Reactions)?()$", t)
        if t.startswith(("Interview", "Wiseman's")):
            f = _rendre("wiseman", e, t, [])
            f["cineastes"] = ["Frederick Wiseman"]
            yield f
        else:
            film = re.sub(r" & Wiseman's Legacy", "", m[1])
            yield _rendre("wiseman", e, film, [{"titre": film, "r": "Frederick Wiseman"}], "with " + m[2] if m[2] else "")


def edimbourg(episodes):
    for e in _longs(episodes, EDIMBOURG):
        e["lien"] = e["lien"].replace("http://", "https://")
        t = re.sub(r"^EFP \d+ ?:-? ?", "", e["titre"])
        if re.search(r"(?i)best (?:films )?of|festival|dissertations|platforms|podcast|filmhouse|lockdown|posters", t):
            continue
        m = re.match(r"(.+?) with (.+)$", t) or re.match(r"(?P<b>.+?) on (?P<a>.+)$", t)
        titre, avec = ((m["a"][0].upper() + m["a"][1:], m["b"]) if "a" in m.groupdict() else (m[1], m[2])) if m else (t, "")
        titre, avec = ("Film Phenomenologies", "Prof. Lucy Bolton and Dr David Sorfa") if titre.startswith("Film Phenom") else (titre, avec)
        x = re.match(r"(?:(.+?)['’]s? )?(.+?)(?: at \d+| \(\d{4}\))?$", titre)
        films = [_film(x[2])] if cle(x[2]) in _QUI else []
        yield _rendre("edimbourg", e, titre, films, "with " + avec if avec else "")


def cinematalk(episodes):
    for e in _longs(episodes, CINEMATALK):
        t = re.sub(r"^(?:Ep\.? ?)?\d+(?: -|\.)? ", "", e["titre"])
        if re.search(r"(?i)calendar|wisconsin film festival", t):
            continue
        t = re.sub(r"^70 Movies We Saw in the 70s: ", "", t)
        m = re.match(r"(.+?),? (?:with |w/ ?)(?:special guests?, )?(.+)$", t, re.I)
        titre, avec = (m[1], "with " + m[2]) if m else (t, "")
        titre = " & ".join(_titre(x) for x in titre.split(" & "))
        court = re.sub(r"^Hong Sang-soo's ", "", titre)
        court = _titre(court)
        yield _rendre("cinematalk", e, court, [_film(x) for x in re.split(r" & (?!J\.)", re.sub(r" & J\. Lee Thompson$", "", court))], avec)


def film_forum(episodes):
    for e in _longs(episodes, FILM_FORUM):
        if re.search(r"(?i)calendar|f\*\*k|film geek", e["titre"]):
            continue
        t = re.sub(r"(?i)^from the archive: ", "", e["titre"])
        t = {"LOBBY TALK - COPPOLA": "Lobby Talk: Coppola", "AN AFTERNOON WITH BILL FORSYTH": "An Afternoon with Bill Forsyth", "NO PICNIC Filmmaker Philip Hartman": "NO PICNIC - Philip Hartman"}.get(t, t)
        m = re.match(r"(.+?) [-–] (.+)$", t)
        titre, avec = (_titre(m[1]), "with " + m[2]) if m else (t, "")
        yield _rendre("filmforum", e, titre, [_film(x) for x in ([titre] if titre.startswith("Truman") else re.split(r" & ", titre))] if m else [], avec)


def deakins(episodes):
    for e in _longs(episodes, DEAKINS):
        m = re.match(r"(.+?) - (.*\bDirectors?\b.*)$", e["titre"])
        if not m or re.search(r"(?i)assistant|stunt|art direct|casting|of photography|turning|technical|reflections", e["titre"]):
            continue
        qui = re.sub(r"[^\W\d_][^\W\d_]*", lambda x: x[0] if x[0] in ("II", "III", "JJ", "JA") else x[0].capitalize(), m[1]) if m[1].isupper() else m[1]
        qui = qui.replace(" And ", " & ").replace("Duvernay", "DuVernay")
        qui = re.sub(r"\bMc(\w)", lambda x: "Mc" + x[1].upper(), qui)
        f = _rendre("deakins", e, qui, [], re.sub(r"^.*? - ", "", m[2]) if " - " in m[2] and "Part" not in m[2] else m[2])
        f["id"] += "-2" if "Part 2" in e["titre"] else ""
        f["cineastes"] = qui.split(" & ")
        yield f


def gresham(episodes):
    for e in _longs(episodes, GRESHAM):
        m = re.match(r"(.+?) - ([A-Z][\w.'’-]+(?: [A-Z][\w.'’-]+){1,3})$", e["titre"])
        titre, avec = (m[1], "lecture by " + m[2]) if m else (e["titre"], "lecture")
        if re.search(r"(?i)\b(cinema|films?|on screen|screen music|powell)\b|in motion", titre):
            yield _rendre("gresham", e, titre, [], avec)


SOURCES = (("The Cinematologists", cinematologists), ("DGA", dga), ("Masters of Cinema Cast", masters), ("Wiseman Podcast", wiseman), ("Édimbourg", edimbourg),
           ("Cinematalk", cinematalk), ("Film Forum", film_forum), ("Team Deakins", deakins), ("Gresham College", gresham))
