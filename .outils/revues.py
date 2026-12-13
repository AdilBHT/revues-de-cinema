"""Les revues du site : où elles sont rangées, et ce que disent les noms de leurs fichiers.

  python .outils/revues.py      montre chaque PDF avec le numéro et la date compris (et ceux qui sont ignorés)

Pour ajouter des numéros : poser le PDF dans le dossier de sa revue, puis lancer
  python .outils/revues_scans.py      (lit les pages scannées)
  python .outils/cahiers_index.py     (ajoute les nouveaux à la recherche)
"""
import json
import os
import re
import shutil
import sys
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
REGLAGES = os.path.join(ICI, "reglages.json")      # propre à chaque PC, écrit par installer.py


def _reglage(nom, defaut):
    """Variable d'environnement CINEMATHEQUE_…, sinon reglages.json, sinon la valeur habituelle."""
    if os.environ.get("CINEMATHEQUE_" + nom.upper()):
        return os.environ["CINEMATHEQUE_" + nom.upper()]
    if os.path.exists(REGLAGES):
        with open(REGLAGES, encoding="utf-8-sig") as f:
            return json.load(f).get(nom) or defaut
    return defaut


def fichier_local(nom):
    """Fichier que le site modifie : propre à chaque PC, il part de la copie fournie dans « depart »."""
    chemin, depart = os.path.join(ICI, nom), os.path.join(ICI, "depart", nom)
    if not os.path.exists(chemin) and os.path.exists(depart):
        shutil.copyfile(depart, chemin)
    return chemin


DOSSIER = _reglage("revues", os.path.join(os.path.expanduser("~"), "Documents", "Revues de cinéma"))
PORT = int(_reglage("port", 8790))

# l'ordre est celui de l'affichage ; « en » : revue en anglais
REVUES = {
    "cahiers": {"nom": "Cahiers du cinéma", "court": "Cahiers", "dossier": "Cahiers du cinéma", "langue": "fr"},
    "positif": {"nom": "Positif", "court": "Positif", "dossier": "Positif", "langue": "fr"},
    "presence": {"nom": "Présence du cinéma", "court": "Présence", "dossier": "Présence du cinéma", "langue": "fr"},
    "gazette": {"nom": "La Gazette du cinéma", "court": "La Gazette", "dossier": "La Gazette du cinéma", "langue": "fr"},
    "sas": {"nom": "Sight and Sound", "court": "Sight and Sound", "dossier": "Sight and Sound", "langue": "en"},
    "scope": {"nom": "Cinema Scope", "court": "Cinema Scope", "dossier": "Cinema Scope", "langue": "en"},
}
PAR_DOSSIER = {r["dossier"]: code for code, r in REVUES.items()}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
SAISONS = {"spring": ("printemps", 4), "summer": ("été", 7), "autumn": ("automne", 10), "fall": ("automne", 10),
           "winter": ("hiver", 1)}
_MOIS_ETRANGERS = {}
for liste in ("january february march april may june july august september october november december",
              "jan feb mar apr may jun jul aug sept oct nov dec", "jan feb mar apr may jun jul aug sep oct nov dec",
              "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro"):
    for n, m in enumerate(liste.split(), 1):
        _MOIS_ETRANGERS[m] = n

# dates de parution : (année, mois, texte, estimée)
DATES_PRESENCE = {      # lues sur les couvertures, sauf les deux premières (estimées d'après leur contenu)
    "1": (1959, 6, None, 1), "2-3": (1959, 10, "automne 1959", 1), "4-5": (1960, 4), "6-7": (1960, 12), "8": (1961, 3), "9": (1961, 12),
    "10": (1962, 1), "11": (1962, 2), "12": (1962, 3, "mars-avril 1962"), "13": (1962, 5), "14": (1962, 6),
    "15-16": (1962, 9, "septembre-octobre 1962"), "17": (1963, 4, "printemps 1963"), "18": (1963, 11),
    "19": (1963, 12, "décembre 1963-janvier 1964"), "20": (1964, 3, "mars-avril 1964"), "21": (1965, 3),
    "22-23": (1966, 10, "automne 1966"), "24-25": (1967, 10, "automne 1967")}
MOIS_GAZETTE = {"1": 5, "2": 6, "3": 9, "4": 10, "5": 11}      # 1950
# Cinema Scope : numéro de chaque fichier dont le nom ne le dit pas
NUMEROS_SCOPE = {
    "2021-06-01_Cinema_Scope": 87, "2021-09-01 Cinema Scope": 88, "2022-03-01CinemaScope.Net": 90, "2022-08-01CinemaScope": 92,
    "Cinema Scope - August 2019": 80, "Cinema Scope - Summer 2010": 43, "Cinema Scope - Summer 2017": 71,
    "Cinema Scope March 2021": 86, "Cinema Scope – December 2020": 85, "Cinema Scope – June 2019": 79, "Cinema_Scope_-_Winter_2024": 97}


def _d(annee, mois, texte=None, estimee=0):
    return {"annee": annee, "mois": mois, "date_txt": ("vers " if estimee else "") + (texte or (f"{MOIS[mois - 1]} {annee}" if mois else str(annee))),
            "estimee": estimee}


def a_ignorer(rel):
    """Originaux mis de côté, index annuels et doublons : pas dans la recherche."""
    parts = unicodedata.normalize("NFC", rel).replace("\\", "/").split("/")
    nom = parts[-1]
    if nom.startswith("._"):      # fichiers cachés que le Mac pose sur les disques externes
        return True
    return (parts[0] not in PAR_DOSSIER or any(p in ("Années complètes (originaux)", "Images d'origine", "Doublons") for p in parts[:-1])
            or bool(re.search(r"(?i)(^|[ .])index\.pdf$", nom)))


def _positif(nom):
    m = re.match(r"Dossier - (.+)", nom)
    if m:
        cle = re.sub(r"[^a-z0-9]+", "-", _sans_accents(m[1])).strip("-")
        return {"numero": None, "ref": "positif-dossier-" + cle, "titre": f"Positif, dossier {m[1]}", "annee": None,
                "mois": None, "date_txt": "articles de plusieurs revues", "estimee": 0}
    m = re.match(r"Positif (\d+(?:-\d+)*) - (\S+?)(?:-\S+)? (\d{4})$", nom)
    if m and m[2] in MOIS:
        texte = nom.split(" - ", 1)[1]
        return {"numero": m[1], "ref": "positif-" + m[1], "titre": f"Positif n°{m[1]}", **_d(int(m[3]), MOIS.index(m[2]) + 1, texte)}
    m = re.match(r"Positif (\d{3})(?:-(\d{3}))?", nom)
    if m:      # un numéro par mois depuis le n°214 (janvier 1979), les doubles comptant pour deux
        n = int(m[1])
        an, mois = 1979 + (n - 214) // 12, (n - 214) % 12 + 1
        if n > 262:       # 13 numéros en 1982
            an, mois = 1983 + (n - 263) // 12, (n - 263) % 12 + 1
        numero = m[1] + (f"-{m[2]}" if m[2] else "")
        texte = f"{MOIS[mois - 1]}-{MOIS[mois]} {an}" if m[2] else None
        return {"numero": numero, "ref": "positif-" + numero, "titre": f"Positif n°{numero}", **_d(an, mois, texte)}
    if nom.startswith("Positif HS"):
        return {"numero": None, "ref": "positif-hs-2007", "titre": "Positif, hors-série", **_d(2007, 5)}
    m = re.match(r"0(\d)\. (.+)", nom)
    if m:         # anthologie en anglais publiée en 2002
        partie = {"1": "présentation", "2": "années 1950", "3": "années 1960", "4": "années 1970 (1)", "5": "années 1970 (2)",
                  "6": "années 1980", "7": "années 1990", "8": "dernière page"}[m[1]]
        return {"numero": None, "ref": "positif-50ans-" + m[1], "titre": f"Positif 50 Years, anthologie en anglais : {partie}",
                **_d(2002, 12, "2002"), "langue": "en"}


def _sight(nom, dossier):
    an = re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", f"{dossier} {nom}")     # PDF posé hors d'un dossier d'année
    if not an:
        return None
    an = int(an[0])
    n = re.sub(r"(?i)\b(?:sight|sound) ?(?:&|and) ?(?:sound|sight|summer(?= (?:autumn|summer|winter)))", " ", nom).lower()
    if "godard" in n:
        return {"numero": None, "ref": "sas-godard", "titre": "Sight and Sound, hors-série Godard", **_d(an, 12, str(an))}
    m = re.search(r"(\d{4})\.?(\d\d)(?!\d)(.*)", n)
    if m and 1 <= int(m[2]) <= 12:
        return _sas(int(m[1]), int(m[2]))
    m = re.search(r"summer-autumn (\d{4})", n)
    if m:
        return _sas(int(m[1]), 7, f"été-automne {m[1]}", f"sas-{m[1]}-ete")
    m = re.search(r"(spring|summer|autumn|fall|winter) ?(\d{2,4})?(?:-(\d{2,4}))?", n)
    if m and m[2]:
        nom_s, mois = SAISONS[m[1]]
        a = an if len(m[2]) == 2 else int(m[2])
        if m[1] != "winter":
            return _sas(a, mois, f"{nom_s} {a}", f"sas-{a}-{_sans_accents(nom_s)}")
        # hiver 1964-65 paraît en janvier 1965 ; « Winter 1979 » seul : celui qui commence l'année, sauf avant 1960
        fin = (a if len(m[2]) == 2 else a + 1) if m[3] else (a + 1 if a < 1970 else a)
        return _sas(fin, 1, f"hiver {fin - 1}-{fin}", f"sas-{fin}-hiver")
    mois = [_MOIS_ETRANGERS[x] for x in re.findall(r"[a-zç]+", re.sub(r"janfeb", "jan feb", n)) if x in _MOIS_ETRANGERS]
    if mois:
        texte = "-".join(MOIS[x - 1] for x in mois[:2]) + f" {an}"
        return _sas(an, mois[0], texte)


def _sas(an, mois, texte=None, ref=None):
    d = _d(an, mois, texte)
    return {"numero": None, "ref": ref or f"sas-{an}-{mois:02}", "titre": "Sight and Sound", **d}


def _presence(nom):
    m = re.match(r"Présence du cinéma ([\d-]+) - (.+)", nom)
    if not m or m[1] not in DATES_PRESENCE:
        return None
    return {"numero": m[1], "ref": "presence-" + m[1], "titre": f"Présence du cinéma n°{m[1]}", "sujet": m[2],
            **_d(*DATES_PRESENCE[m[1]])}


def _gazette(nom):
    n = (re.search(r"(\d+)$", nom) or [None, ""])[1]
    if n not in MOIS_GAZETTE:
        return None
    return {"numero": n, "ref": "gazette-" + n, "titre": f"La Gazette du cinéma n°{n}", **_d(1950, MOIS_GAZETTE[n])}


def _scope(nom):
    m = re.search(r"(?i)(?:scope|no\.? ?|issue)[ _]?(\d\d)(?!\d)", nom)
    n = NUMEROS_SCOPE.get(nom) or (int(m[1]) if m else None)
    if not n:
        return None
    an, k = 2017 + (n - 69) // 4, (n - 69) % 4      # quatre par an, le n°69 ouvre 2017
    saison, mois = (("hiver", 1), ("printemps", 4), ("été", 7), ("automne", 10))[k]
    return {"numero": str(n), "ref": f"scope-{n}", "titre": f"Cinema Scope n°{n}", **_d(an, mois, f"{saison} {an}")}


def _sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()


def decrire(rel):
    """Revue, numéro, référence et date d'un PDF (chemin relatif à DOSSIER), ou None s'il faut l'ignorer."""
    if a_ignorer(rel):
        return None
    parts = unicodedata.normalize("NFC", rel).replace("\\", "/").split("/")
    code, nom = PAR_DOSSIER[parts[0]], os.path.splitext(parts[-1])[0]
    if code == "cahiers":
        m = re.match(r"Cahiers du Cin[ée]ma - ([\d\-]+)(?: \(\d{4}\))?$", nom)
        d = {"numero": m[1], "ref": m[1], "titre": f"Cahiers du cinéma n°{m[1]}"} if m else {"numero": None, "ref": None, "titre": nom}
        return {"revue": code, "langue": "fr", **d}
    d = {"positif": _positif, "presence": _presence, "gazette": _gazette, "scope": _scope}.get(code, lambda n: _sight(n, parts[1]))(nom)
    if d is None:      # nom incompris : on garde le PDF, avec son nom de fichier
        d = {"numero": None, "ref": f"{code}-{re.sub(r'[^a-z0-9]+', '-', _sans_accents(nom)).strip('-')}",
             "titre": f"{REVUES[code]['nom']} ({nom})", "annee": None, "mois": None, "date_txt": "", "estimee": 0, "incompris": True}
    return {"revue": code, "langue": REVUES[code]["langue"], **d}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    vus = {}
    for d, _, fs in os.walk(DOSSIER):
        for f in fs:
            if not f.lower().endswith(".pdf"):
                continue
            rel = os.path.relpath(os.path.join(d, f), DOSSIER)
            x = decrire(rel)
            if x is None:
                print("ignoré   ", rel)
            elif x["revue"] != "cahiers":
                print(f"{x['ref']:34}{str(x['annee']):6}{x['date_txt']:30}{rel}" + ("   << nom incompris" if x.get("incompris") else "")
                      + (f"   << même numéro que {vus[x['ref']]}" if x["ref"] in vus else ""))
                vus[x["ref"]] = rel


if __name__ == "__main__":
    main()
