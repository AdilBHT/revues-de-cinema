"""« À écouter » : les rencontres de la Harvard Film Archive (cinéastes invités après la projection, depuis 2008), en anglais.

Pages publiques https://harvardfilmarchive.org/conversations (le site autorise leur lecture automatique). Chaque rencontre n'est
lue qu'une fois, sans se presser, et gardée dans ecoutes_harvard.json ; ensuite seule la première page de la liste est relue.
Rien n'est téléchargé : la durée est calculée avec la taille du son et son débit, lus dans les premiers octets.
"""
import json
import os
import re
import time
import urllib.request

from cahiers_films import cle
from ecoutes_chaines import AGENT, MINIMUM, _fiche, lire, propre
from revues import fichier_local

SITE = "https://harvardfilmarchive.org"
GARDE = fichier_local("ecoutes_harvard.json")
_DEBITS = {3: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320), 2: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}
_FREQUENCES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def _morceau(url, debut, taille):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Range": f"bytes={debut}-{debut + taille - 1}"})
    with urllib.request.urlopen(req, timeout=40) as r:
        total = r.headers.get("Content-Range", "").rpartition("/")[2]
        return r.read(taille), int(total or r.headers.get("Content-Length") or 0)


def duree_mp3(url):
    """En secondes, sans télécharger le son ; 0 si on ne sait pas."""
    b, total = _morceau(url, 0, 4096)
    debut = 0
    if b[:3] == b"ID3":
        debut = 10 + (b[6] << 21 | b[7] << 14 | b[8] << 7 | b[9])
        b, _ = _morceau(url, debut, 4096)
    for i in range(len(b) - 200):
        if b[i] == 0xFF and b[i + 1] & 0xE0 == 0xE0:
            version, couche, debit, freq = b[i + 1] >> 3 & 3, b[i + 1] >> 1 & 3, b[i + 2] >> 4, b[i + 2] >> 2 & 3
            if version == 1 or couche != 1 or not 0 < debit < 15 or freq == 3:
                continue
            hz = _FREQUENCES[version][freq]
            x = max(b.find(b"Xing", i, i + 200), b.find(b"Info", i, i + 200))
            if x > 0 and b[x + 7] & 1:      # nombre exact de trames
                return int.from_bytes(b[x + 8:x + 12], "big") * (1152 if version == 3 else 576) // hz
            return (total - debut) * 8 // (_DEBITS[3 if version == 3 else 2][debit] * 1000)
    return 0


def _liste(page):
    s = lire(f"{SITE}/conversations?page={page}")
    return [{"id": i, "date": d, "qui": propre(q), "texte": propre(t)} for i, d, q, t in re.findall(
        r'<a href="/conversations/(\d+)" class="event__link">.*?<time datetime="([\d-]+)".*?event__title">(.*?)</h5>.*?event__info">(.*?)</div>', s, re.S)]


def _page(x):
    s = lire(f"{SITE}/conversations/{x['id']}")
    son = re.search(r'/public/upload/audio/[^"\']+?\.mp3', s)
    s = s.split("Explore more conversations")[0]
    x["films"] = [[propre(t), re.sub(r",? (?:18|19|20)\d\d.*$", "", propre(r))] for t, r in
                  re.findall(r'event__title">([^<]+)</h5>\s*<div class="event__info">\s*Directed by ([^<]+)', s)]
    x["duree"] = duree_mp3(SITE + son[0]) if son else 0
    return x


def relever(dire=lambda *_: None):
    """Met la liste gardée à jour ; enregistre au fur et à mesure (reprend où elle en était)."""
    garde, complet = {}, False
    if os.path.exists(GARDE):
        with open(GARDE, encoding="utf-8") as f:
            garde = json.load(f)
    complet = bool(garde.pop("complet", False))
    page = 1
    while True:
        lot = _liste(page)
        nouveaux = [x for x in lot if x["id"] not in garde]
        for x in nouveaux:
            if re.search(r"(?i)discussion|conversation|lecture|q ?& ?a|masterclass", x["texte"]):
                garde[x["id"]] = _page(x)
                time.sleep(.7)
            else:
                garde[x["id"]] = dict(x, films=[], duree=0)      # simple présentation : quelques minutes
        complet = complet or not lot
        if nouveaux or not lot:
            with open(GARDE, "w", encoding="utf-8", newline="\n") as f:
                f.write("{\n" + ",\n".join(f"{json.dumps(i)}: {json.dumps(x, ensure_ascii=False)}" for i, x in [("complet", complet), *garde.items()]) + "\n}\n")
        dire(page, len(lot), len(nouveaux))
        if not lot or complet and not nouveaux or page > 40:
            return garde
        page += 1
        time.sleep(.7)


def _film(t, r=""):
    """« Happy As Lazzaro (Lazzaro felice) » : les deux titres."""
    m = re.match(r"(.+?) ?\(([^()]+)\)$", t)
    return {"titre": m[1] if m else t, "r": r.replace(" and ", ", "), "titres": [m[2]] if m else []}


def harvard():
    for x in relever().values():
        if x["duree"] < MINIMUM:
            continue
        annonce = re.split(r",? (?:screening )?(?:with )?(?:an )?(?:introductions?|post-screening|discussion|conversation|lecture|q ?& ?a)\b", x["texte"], flags=re.I)[0]
        annonce = re.sub(r"(?i)^screening of |^introduction and$|^introduction .*|^conversation with .*", "", annonce).strip(" ,.")
        deux = re.fullmatch(r"(Vagabond|Smooth Talk|Quiet City) / (.+)|(The Gleaners and I|Cléo de 5 à 7|David Holzman's Diary|Handsworth Songs|U\.S\. Go Home) and (.+)", annonce)
        films = [_film(t, r) for t, r in x["films"]] or [_film(t) for t in ([g for g in deux.groups() if g] if deux else [annonce] if annonce else [])]
        titre = (films[0]["titre"] if len(films) == 1 else annonce) or x["qui"]
        avec = "in conversation" if titre == x["qui"] else "with " + x["qui"]
        e = {"titre": f"{titre} . {x['qui']}", "lien": f"{SITE}/conversations/{x['id']}", "duree": x["duree"], "date": x["date"]}
        f = _fiche("harvard", x["id"], e, titre, films, avec, langue="en")
        f["texte"] = cle(x["qui"] + " " + x["texte"])      # sert à vérifier que la rencontre nomme bien le cinéaste
        yield f


if __name__ == "__main__":
    relever(print)
