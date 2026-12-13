"""Ajouter (ou retirer) une vidéo YouTube dans « À écouter », à partir de son lien.

Elle est notée dans ecoutes_choix.json avec "ajoute": la liste automatique ne l'efface jamais.
YouTube ne donne ici que le titre et le nom de la chaîne (service public oEmbed), pas la durée.
"""
import json
import os
import re
import sys
import threading
import urllib.error
from datetime import date
from urllib.parse import parse_qs, quote, urlparse

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import ecoutes  # noqa: E402
from cahiers_films import cle  # noqa: E402
from cahiers_garder import Refus  # noqa: E402
from ecoutes_chaines import lire  # noqa: E402

_verrou = threading.Lock()


def identifiant_video(lien):
    u = urlparse(lien.strip() if "://" in lien else "https://" + lien.strip())
    hote = (u.hostname or "").removeprefix("www.").removeprefix("m.").removeprefix("music.")
    if hote == "youtu.be":
        v = u.path.strip("/")
    elif hote in ("youtube.com", "youtube-nocookie.com"):
        m = re.match(r"/(?:live|embed)/([\w-]+)", u.path)
        v = m[1] if m else parse_qs(u.query).get("v", [""])[0]
    else:
        v = ""
    if not re.fullmatch(r"[\w-]{11}", v):
        raise Refus("Ce n'est pas le lien d'une vidéo YouTube.")
    return v


def _titre_chaine(v):
    try:
        d = json.loads(lire("https://www.youtube.com/oembed?format=json&url=" + quote(f"https://www.youtube.com/watch?v={v}", safe="")))
        return " ".join(d["title"].split())[:300], " ".join(d["author_name"].split())[:100]
    except urllib.error.HTTPError as x:
        if x.code in (401, 403):      # la vidéo existe, mais son auteur ne laisse pas lire son titre ailleurs
            return "", "YouTube"
        raise Refus("YouTube ne trouve pas cette vidéo. Vérifie le lien.") from None
    except (OSError, ValueError, KeyError):
        raise Refus("YouTube ne répond pas. Réessaie dans un moment.") from None


def texte_choix(choix):
    """Une vidéo par ligne, pour rester facile à relire et à corriger à la main."""
    ligne = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731
    return ('{\n  "_aide": ' + ligne(choix["_aide"]) + ',\n  "videos": [\n    ' + ",\n    ".join(map(ligne, choix["videos"])) +
             '\n  ],\n  "youtube": {\n    ' + ",\n    ".join(f"{ligne(k)}: {ligne(v)}" for k, v in choix["youtube"].items()) + "\n  }\n}\n")


def _ecrire(choix):
    with open(ecoutes.CHOIX + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(texte_choix(choix))
    os.replace(ecoutes.CHOIX + ".tmp", ecoutes.CHOIX)


def ajouter(lien, film, realisateur=""):
    """Relie la vidéo au film. Renvoie de quoi l'afficher."""
    film, realisateur = " ".join(film.split())[:200], " ".join(realisateur.split())[:200]
    v = identifiant_video(lien)
    if not cle(film):
        raise Refus("De quel film parle cette vidéo ?")
    connu = ecoutes.film_connu(film, realisateur)
    if connu:
        film, realisateur = connu["titre"], connu["r"] or realisateur
    with _verrou:
        choix = ecoutes.lire_choix()
        deja = next((x for x in choix["videos"] if x["id"] == v), None)
        ailleurs = next((e for e in ecoutes.charger()["ecoutes"].values() if v in e["url"]), None)
        films = deja.get("films", []) if deja else ailleurs["films"] if ailleurs else []
        if any(cle(t) == cle(film) for f in films for t in [f["titre"], *f.get("titres", [])]):
            raise Refus("Cette vidéo est déjà dans la liste pour ce film.")
        if deja:
            deja["films"] = [*films, {"titre": film, "r": realisateur}]
            titre, chaine = deja.get("titre", film), deja["emission"]
        elif ailleurs:
            raise Refus(f"Cette vidéo est déjà dans la liste, sous « {ailleurs['titre']} » ({ailleurs['emission']}).")
        else:
            titre, chaine = _titre_chaine(v)
            x = {"id": v, "duree": "0", "emission": chaine, "titre": titre or film, "films": [{"titre": film, "r": realisateur}],
                 "ajoute": date.today().isoformat()}
            if not re.search(r"b[ée]gaudeau", titre, re.I):
                x["chaine"] = "perso"
            choix["videos"].append(x)
        _ecrire(choix)
        ecoutes.appliquer_choix()
    return {"id": v, "film": film, "r": realisateur, "titre": titre or film, "chaine": chaine, "nouveau": not deja}


def retirer(v):
    """Annule un ajout fait depuis le site ; les vidéos choisies autrement ne sont pas touchées."""
    with _verrou:
        choix = ecoutes.lire_choix()
        reste = [x for x in choix["videos"] if not (x["id"] == v and x.get("ajoute"))]
        if len(reste) == len(choix["videos"]):
            raise Refus("Cette vidéo n'a pas été ajoutée depuis le site.")
        choix["videos"] = reste
        _ecrire(choix)
        ecoutes.appliquer_choix()
    return {"ok": True}
