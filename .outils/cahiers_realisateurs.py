"""Ce que les revues disent d'un cinéaste : entretiens, grands articles, films du coffre, tops.

  python .outils/cahiers_realisateurs.py Dumont
  python .outils/cahiers_realisateurs.py "Wong Kar-wai"

Les entretiens sont repérés à leur titre (« Entretien avec… ») ou au sommaire du numéro ;
les grands articles, aux pages qui se suivent et répètent le nom. Repérage automatique : il peut en manquer.
"""
import os
import re
import sys
from functools import lru_cache

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_films import cle, coffre, identifiant, mes_films, nom_court  # noqa: E402
from cahiers_recherche import BASE, TYPES, connexion, extrait, motif, mots, plat, requete_fts, texte_date  # noqa: E402
from cahiers_tops import tops  # noqa: E402

# « Notre entretien avec X (n°514) » renvoie à un ancien numéro : ce n'est pas un titre d'article
RENVOI = re.compile(r"(?:\b(?:l|d|un|une|cet|cette|notre|nos|son|sa|ses|leur|leurs|les|des|du|de|au|aux|"
                    r"la|ce|votre|vos|mon|mes|voir|lire|cf|dernier|premier|long|longue|grand|ces|en|par|publie|relire|"
                    r"in an|the|our|his|her|my|their|your|this|that|see|previous|recent|from an|to an|of an)\W+)$")
LIAISONS = {"de", "du", "par", "sur", "dans", "pour", "a", "son", "sa", "l", "d", "est",
            "vous", "votre", "avez", "lorsque", "quand", "comment", "pourquoi", "que", "qui"}

# frères qui signent ensemble, et noms écrits de plusieurs façons
MEMES = [("Joel et Ethan Coen", "Joel Coen", "Ethan Coen"),
         ("Joshua et Ben Safdie", "Joshua Safdie", "Josh Safdie", "Benny Safdie", "Ben Safdie"),
         ("Ramon et Silvan Zürcher", "Ramon Zürcher", "Silvan Zürcher"),
         ("Charles Chaplin", "Charlie Chaplin"), ("Sean Baker", "Sean S. Baker"),
         ("Sergueï Eisenstein", "Sergei Eisenstein"), ("Christopher Miller", "Chris Miller"),
         ("Friedrich Wilhelm Murnau", "F. W. Murnau"), ("D. W. Griffith", "David Wark Griffith")]


# ---------- qui ? ----------
def _separer(realisateur):
    """« Joel et Ethan Coen » -> Joel Coen, Ethan Coen"""
    if re.match(r"(émission|série)\b", realisateur or ""):
        return []
    noms = [n.strip() for n in re.split(r" et | & |, ", realisateur or "") if n.strip()]
    famille = noms[-1].split()[-1] if noms else ""
    return [n if " " in n or len(noms) == 1 else f"{n} {famille}" for n in noms]


def _colle(nom):
    return cle(nom).replace(" ", "")


_CANON = {_colle(x): groupe[0] for groupe in MEMES for x in groupe}


def canon(nom):
    """L'écriture retenue pour ce cinéaste."""
    return _CANON.get(_colle(nom), nom)


def _cle_nom(nom):
    return _colle(canon(nom))


def personnes():
    """{clé: nom} des cinéastes du coffre et des tops."""
    out = {}
    for f in coffre()[0]:
        for r in f["realisateurs"]:
            out.setdefault(_cle_nom(r), canon(r))
    for an in tops()["annees"]:
        for f in an["films"]:
            for r in _separer(f["realisateur"]):
                out.setdefault(_cle_nom(r), canon(r))
    return out


def trouver(nom):
    """Cinéastes connus correspondant à un nom complet ou à un nom de famille."""
    nom = canon(nom)
    k, connus = cle(nom), personnes()
    if not k:
        return []
    if _cle_nom(nom) in connus:
        return [connus[_cle_nom(nom)]]
    return sorted(n for n in connus.values() if cle(Nom(n).famille) == k)


class Nom:
    """Les façons d'écrire le nom dans un texte passé par plat()."""

    def __init__(self, nom, homonymes=()):
        famille = nom_court(nom.split(" et ")[-1]) or nom
        entier, fam = mots(plat(nom)), mots(plat(famille))
        colle = lambda m: r"[\W_]*".join(map(re.escape, m))  # noqa: E731
        self.nom, self.famille = nom, famille
        self.prenom = entier[0] if entier else ""
        self.seul = entier == fam                     # « Costa-Gavras », ou seulement le nom de famille
        if self.seul or entier[:len(fam)] == fam:     # « Wong Kar-wai » : famille devant
            self.devant, complet = False, colle(entier)
        else:
            prenoms = [mots(plat(x))[0] for x in nom.split(" et ")] + (["freres"] if " et " in nom else [])
            complet = ("(?:" + "|".join(prenoms + [x[0] for x in prenoms[:1]]) + r")[\W_]+(?:\w+[\W_]+){0,2}?"
                       + colle(fam))
            self.devant = True
        # on cherche le nom de famille (rapide), puis on regarde les mots juste avant
        self.court = re.compile(r"(?<!\w)" + colle(entier if not self.devant and not self.seul else fam) + r"(?!\w)")
        self._famille = re.compile(r"(?<!\w)" + colle(fam) + r"(?!\w)")
        self._fin = re.compile(r"(?<!\w)" + complet + "$")
        self._annonce = re.compile(
            r"(?<!\w)(?:entretiens?|interview|rencontres?|conversations?|table ronde)[\W_]+(?:(?:exclusif[\W_]+)?(?:avec|with)[\W_]+"
            r"(?P<avant>(?:\w+[\W_]+){0,5}?))?" + complet + "$")      # « avec » manque parfois : ENTRETIEN / NOM
        self.autres = [Nom(h) for h in homonymes]     # même nom de famille : il faut le prénom
        self.ambigu = bool(self.autres)

    def complets(self, t):
        """Positions (début, fin) du nom complet."""
        out = []
        for m in self.court.finditer(t):
            if not self.devant:
                out.append(m.span())
            else:
                depuis = max(0, m.start() - 45)
                x = self._fin.search(t[depuis:m.end()])
                if x:
                    out.append((depuis + x.start(), m.end()))
        return out

    def titre_entretien(self, t, texte):
        """Position de « Entretien avec X » s'il s'agit d'un titre (pas d'un renvoi), sinon None.

        texte : la page d'origine (mêmes positions que t), pour voir les majuscules et la ponctuation.
        """
        for _, fin in self.complets(t):
            depuis = max(0, fin - 150)
            m = self._annonce.search(t[depuis:fin])
            if not m:
                continue
            debut = depuis + m.start()
            if m["avant"] is None:
                # sans « avec » : seulement un titre en capitales (« RENCONTRE / BRUNO DUMONT »)
                if not texte[debut:debut + 9].isupper():
                    continue
            elif m["avant"]:
                # « avec Joel Coen et Barry Sonnenfeld », mais pas « avec Kelly Reichardt / David Lynch, the Art Life »
                entre = texte[depuis + m.start("avant"):depuis + m.end("avant")]
                if not re.search(r"\bet\b|&|,", entre) or re.search(r"\d|\.\.", entre) or LIAISONS & set(mots(m["avant"])):
                    continue
                # légende de photo collée au titre : « avec Aurore Clément / Aurore Clément et Chantal Akerman »
                if any(mots(m["avant"]).count(x) > 1 for x in mots(m["avant"]) if len(x) > 2):
                    continue
            if RENVOI.search(t[max(0, debut - 12):debut]) or "a paraitre" in t[max(0, debut - 150):fin + 250]:
                continue
            ref = re.search(r"cahiers (?:du cinema )?,? ?n\W|n[°o] ?\d\d|paru dans", t[fin:fin + 110])
            if ref and not re.search(r"(?<!\w)(?:vous|nous|entretien)(?!\w)", t[fin:fin + ref.start()]):
                continue              # note de bas de page : « Entretien avec X, Cahiers n° 314 »
            return debut
        return None


    def titre_abime(self, t, texte):
        """« Entretien avec Prénom Nom » avec une ou deux lettres fausses (à n'utiliser que si le sommaire l'annonce)."""
        fam = mots(plat(self.famille if self.devant else self.nom))
        for m in _RX_TITRE.finditer(t):
            # « de sa rencontre avec… » est une phrase ; « > Entretien avec X > » est une liste
            debut = m.start() - 3 if t[max(0, m.start() - 3):m.start()] == "un " else m.start()
            if not texte[debut].isupper() or ">" in texte[max(0, m.start() - 3):m.start()]:
                continue
            suite = mots(t[m.end():m.end() + 90])[:6]
            for j in range(0, 3):
                nom = suite[j + 1:j + 1 + len(fam)] if self.devant else suite[j:j + len(fam)]
                prenom_ok = not self.devant or _proche(suite[j] if j < len(suite) else "", self.prenom)
                if len(nom) == len(fam) and prenom_ok and all(map(_proche, nom, fam)):
                    return True
        return False


_RX_TITRE = re.compile(r"(?<!\w)(?:entretien|interview|rencontre|conversation)[\W_]+avec(?!\w)")


def _proche(mot, voulu):
    """Même mot à une faute de lecture près (deux s'il est long)."""
    mot = mot.replace("0", "o").replace("1", "l")      # « JOON-H0 »
    k = 0 if len(voulu) < 4 else 1 if len(voulu) < 8 else 2
    if mot == voulu:
        return True
    if not k or abs(len(mot) - len(voulu)) > k:
        return False
    avant = list(range(len(voulu) + 1))
    for i, x in enumerate(mot, 1):
        ligne = [i]
        for j, y in enumerate(voulu, 1):
            ligne.append(min(avant[j] + 1, ligne[-1] + 1, avant[j - 1] + (x != y)))
        avant = ligne
    return avant[-1] <= k


# ---------- archives ----------
def _archives(nom, homonymes):
    """Pages des revues qui citent le cinéaste, par numéro."""
    n = Nom(nom, homonymes)
    base = connexion()
    lignes = base.execute(
        """SELECT d.id, d.titre, d.numero, d.nb_pages, d.annee, d.mois, d.date_estimee, p.page, p.texte,
                  d.revue, d.ref, d.langue, d.date_txt
           FROM pages p JOIN docs d ON d.id = p.doc_id
           WHERE pages MATCH ?""", (requete_fts(n.famille),)).fetchall()
    types = {}
    for d, p, t in base.execute("SELECT doc_id, page, type FROM page_types"):
        types.setdefault(d, {})[p] = t
    docs = {}
    for doc_id, titre, numero, nb, annee, mois, est, page, texte, revue, ref, langue, date_txt in lignes:
        t = plat(texte)
        complets = n.complets(t)
        nb_court, complet = len(n.court.findall(t)), bool(complets)
        autre = n.ambigu and any(a.complets(t) for a in n.autres)
        if autre:
            nb_court = len(complets)
        if not nb_court:
            continue
        d = docs.setdefault(doc_id, {"id": doc_id, "titre": titre, "numero": numero, "nb_pages": nb, "annee": annee,
                                     "mois": mois, "date": texte_date(annee, mois, est, date_txt), "p": {},
                                     "revue": revue, "ref": ref or f"id{doc_id}", "langue": langue})
        d["p"][page] = {"n": nb_court, "complet": complet, "autre": autre, "t": t, "texte": texte,
                        "type": types.get(doc_id, {}).get(page)}
    out = []
    for d in docs.values():
        if n.ambigu:      # garder les pages avec le prénom, et celles qui les touchent
            sures = {p for p, x in d["p"].items() if x["complet"]}
            while True:
                plus = {p for p in d["p"] if p not in sures and not d["p"][p]["autre"] and (p - 1 in sures or p + 1 in sures)}
                if not plus:
                    break
                sures |= plus
            d["p"] = {p: x for p, x in d["p"].items() if p in sures}
        elif not n.seul and not any(x["complet"] for x in d["p"].values()):
            continue      # un autre « Dumont », jamais appelé par son prénom dans le numéro
        if d["p"]:
            d["entretiens"] = _entretiens(d, n, types.get(d["id"], {}), base)
            out.append(d)
    base.close()
    return n, out


def _texte(base, doc_id, page):
    r = base.execute("SELECT p.texte FROM rangs r JOIN pages p ON p.rowid = r.rang WHERE r.doc_id=? AND r.page=?",
                     (doc_id, page)).fetchone()
    return r[0] if r else ""


RX_ENTRETIEN = re.compile(r"(?<!\w)(?:entretien[\W_]+avec|interview[\W_]+with)[\W_]+\w")
RX_RENCONTRE = re.compile(r"(?<!\w)(?:entretien|rencontre|interview)s?[\W_]+(?:avec|with)[\W_]+\w")
RX_VOUS = re.compile(r"(?<!\w)(?:vous|votre|vos|you|your)(?!\w)")


def _entretiens(d, n, types, base):
    """[(début, fin)] des entretiens avec le cinéaste dans ce numéro."""
    textes = {p: x["t"] for p, x in d["p"].items()}
    originaux = {p: x["texte"] for p, x in d["p"].items()}

    def original(p):
        if p not in originaux:
            originaux[p] = _texte(base, d["id"], p)
        return originaux[p]

    def t(p):
        if p not in textes:
            textes[p] = plat(original(p))
        return textes[p]

    def sommaire_ou_index(p):
        x = t(p)
        return len(RX_RENCONTRE.findall(x)) >= (2 if p >= d["nb_pages"] - 4 else 3) or "sommaire" in x[:600] or "table des matieres" in x or \
            (d["langue"] == "en" and "contents" in x[:600]) or "table of contents" in x[:200] or \
            types.get(p) == "liste" or (p >= d["nb_pages"] - 2 and len(re.findall(r"(?<!\w)par \w+ \w+ ?[;.,]? ?p ?\.", x)) >= 2)

    def dialogue(p):
        """La page est faite de questions et de réponses."""
        return types.get(p) == "entretien" or (t(p).count("?") >= 4 and len(RX_VOUS.findall(t(p))) >= 4)

    def autre_titre(p):
        """Un entretien avec quelqu'un d'autre commence en haut de cette page."""
        return bool(RX_ENTRETIEN.search(t(p)[:500])) and n.titre_entretien(t(p)[:700], original(p)[:700]) is None

    def prolonger(a):
        b = a
        while b < d["nb_pages"] and b - a < 14 and dialogue(b + 1) and not autre_titre(b + 1) \
                and not sommaire_ou_index(b + 1):
            b += 1
        return b

    trouves, annonces = [], []
    for p in sorted(d["p"]):
        pos = n.titre_entretien(textes[p], d["p"][p]["texte"])
        if pos is None:
            continue
        if p <= 4 and (p <= 2 or sommaire_ou_index(p) or not dialogue(p)):
            annonces.append((p, mots(textes[p][max(0, pos - 60):pos])[-2:]))     # fin du titre de l'article
        elif sommaire_ou_index(p) or not (dialogue(p) or dialogue(p + 1)):
            continue
        elif trouves and p == trouves[-1][1] + 1:
            trouves[-1] = (trouves[-1][0], prolonger(p))
        elif not trouves or p > trouves[-1][1]:
            trouves.append((p, prolonger(p)))
    if trouves or not annonces:
        return trouves
    # annoncé au sommaire, mais titre mal lu dans le numéro (« avec Quentin larantino ») : tolérer des fautes…
    for p in range(5, d["nb_pages"] + 1):
        if n.titre_abime(t(p), original(p)) and not sommaire_ou_index(p) and "principaux textes" not in t(p) and (
                types.get(p) == "entretien" or t(p).count("?") + (t(p + 1).count("?") if p < d["nb_pages"] else 0) >= 3):
            return [(p, prolonger(p))]
    # … puis chercher le titre de l'article…
    for _, titre in annonces:
        if len("".join(titre)) < 8:
            continue
        rx = re.compile(r"(?<!\w)" + r"[\W_]+".join(map(re.escape, titre)) + r"(?!\w)")
        for p in range(5, d["nb_pages"] + 1):
            if rx.search(t(p)[:250]) and {p - 1, p, p + 1} & set(d["p"]) and not autre_titre(p) and (dialogue(p) or dialogue(p + 1)):
                return [(p, prolonger(p))]
    # … sinon, renvoyer au sommaire
    return [(annonces[0][0], 0)]


def _suites(pages, trou=0):
    """[3, 4, 5, 9] -> [(3, 5), (9, 9)]"""
    out = []
    for p in sorted(pages):
        if out and p - out[-1][1] <= 1 + trou:
            out[-1][1] = p
        else:
            out.append([p, p])
    return [tuple(x) for x in out]


# ---------- films du cinéaste ----------
def _est_de(realisateurs, nom):
    return _cle_nom(nom) in {_cle_nom(x) for r in realisateurs for x in _separer(r)}


def films_du_cineaste(nom):
    """Ses films du coffre (avec leurs pages) et ses places dans les tops."""
    notres = {identifiant(f) for f in coffre()[0] if _est_de(f["realisateurs"], nom)}
    films = sorted((f for f in mes_films()["films"] if f["id"] in notres), key=lambda f: f["annee"] or 0)
    places = []
    for an in tops()["annees"]:
        for f in an["films"]:
            if _est_de([f["realisateur"]], nom):
                places.append({"annee": an["annee"], "rang": f["rang"], "titre": f["titre"], "q": f["q"], "r": f["r"],
                               "etat": f["etat"], "note": f.get("note", ""), "lecteurs": an["type"] == "lecteurs",
                               "numero": an["numero"], "doc": an["doc"], "page": an["page"], "autres": f["autres"]})
    return films, places


def _sujets(textes, films, annee):
    """Films du cinéaste dont parle l'article."""
    t, notes = " ".join(textes), []
    for titre, an, rx in films:
        if an and annee and annee < an - 1:
            continue
        nb = len(rx.findall(t))
        if nb >= (4 if len(mots(titre)) == 1 else 2):      # « France » : un mot courant ne suffit pas
            notes.append((-nb, titre))
    return [x for _, x in sorted(notes)[:3]]


@lru_cache(maxsize=80)
def _dossier(nom, homonymes, oeuvres, taille_base):
    """Entretiens, articles et frise. Gardé en mémoire : ça ne dépend que des archives.

    oeuvres : ((titre, année, (titres…)), …), pour dire de quels films parle un article.
    """
    n, docs = _archives(nom, homonymes)
    reperes = [(titre, an, motif(titres)) for titre, an, titres in oeuvres]
    entretiens, articles, frise, par_an = [], [], {}, {}
    for d in docs:
        types_pages, dans = {}, set()
        for a, b in d["entretiens"]:
            dans |= set(range(a, b + 1))      # vide si l'entretien est seulement annoncé au sommaire (b = 0)

        # grands articles : des pages qui se suivent et répètent le nom
        longues = []
        fortes = [p for p, x in d["p"].items() if p not in dans and x["type"] != "liste" and x["n"] >= 3]
        for a, b in _suites(fortes, trou=1):
            notes = [d["p"][p]["n"] for p in range(a, b + 1) if p in fortes]
            total = sum(min(x, 12) for x in notes)
            if max(notes) >= 5 and total >= 8:
                longues.append((total, a, b))
        for p, x in d["p"].items():
            types_pages[p] = ("entretien" if p in dans else "liste" if x["type"] == "liste"
                              else "critique" if any(a <= p <= b for _, a, b in longues) else "mention")
        commun = {k: d[k] for k in ("id", "titre", "numero", "nb_pages", "date", "annee", "mois", "revue", "ref", "langue")}
        commun.update(toutes_pages=sorted(d["p"]), types_pages=types_pages)

        def fiche(a, b, cible=None):
            dedans = [p for p in range(a, b + 1) if p in d["p"]]
            x = cible if cible in dedans else max(dedans, key=lambda p: d["p"][p]["n"], default=None)
            m = n.court.search(d["p"][x]["t"]) if x else None
            return dict(commun, page=a, fin=b, films=_sujets([d["p"][p]["t"] for p in dedans], reperes, d["annee"]),
                        extrait=extrait(d["p"][x]["texte"], m, 110) if x else "")

        for a, b in d["entretiens"]:
            x = dict(fiche(a, max(a, b), a), sommaire=not b)
            entretiens.append(x if b else dict(x, films=[]))
        articles += [dict(fiche(a, b), score=s) for s, a, b in longues]
        if d["annee"]:
            f = frise.setdefault(d["annee"], {t: 0 for t in TYPES})
            for t in types_pages.values():
                f[t] += 1
        par_an.setdefault(d["annee"] or 0, []).append(commun)
    entretiens.sort(key=lambda x: (x["annee"] or 9999, x["mois"] or 0, x["page"]))
    articles.sort(key=lambda x: (-x["score"], x["annee"] or 9999))
    return {"famille": n.famille, "entretiens": entretiens, "articles": articles,
            "nb_pages": sum(len(d["p"]) for d in docs), "nb_numeros": len(docs),
            "frise": [dict(annee=k, **v) for k, v in sorted(frise.items())],
            "numeros": [d for a in sorted(par_an) for d in sorted(par_an[a], key=lambda d: d["mois"] or 0)]}


def page_realisateur(nom):
    """Tout pour la page du site."""
    choix = trouver(nom)
    if len(choix) > 1:
        return {"nom": nom, "choix": choix}
    connu = bool(choix)
    nom = choix[0] if connu else " ".join(nom.split())
    if not mots(nom):
        return {"nom": nom, "choix": [], "vide": True}
    famille = cle(Nom(nom).famille)
    homonymes = tuple(sorted(x for x in personnes().values()
                             if cle(Nom(x).famille) == famille and _cle_nom(x) != _cle_nom(nom))) if " " in nom else ()
    films, places = films_du_cineaste(nom)
    oeuvres, deja = [], set()
    for titre, an, titres in [(f["titre"], f["annee"], f["titres"]) for f in films] + \
            [(p["titre"], p["annee"], [p["q"], p["titre"], *p["autres"]]) for p in places]:
        if not {cle(x) for x in titres} & deja and any(mots(x) for x in titres):
            deja |= {cle(x) for x in titres}
            oeuvres.append((titre, an, tuple(titres)))
    return dict(_dossier(nom, homonymes, tuple(oeuvres), os.path.getsize(BASE)), nom=nom, connu=connu, homonymes=list(homonymes),
                films=films, tops=places)


def liste_realisateurs():
    """Les cinéastes du coffre et des tops, les plus vus d'abord."""
    out = {k: {"nom": n, "vus": 0, "avoir": 0, "notes": [], "tops": 0} for k, n in personnes().items()}
    for f in coffre()[0]:
        for k in {_cle_nom(r) for r in f["realisateurs"]}:
            x = out[k]
            x["vus" if f["etat"] == "vu" else "avoir"] += 1
            if f.get("note"):
                x["notes"].append(float(f["note"]))
    for an in tops()["annees"]:
        for f in an["films"]:
            for k in {_cle_nom(r) for r in _separer(f["realisateur"])}:
                out[k]["tops"] += 1
    for x in out.values():
        notes = x.pop("notes")
        x["note"] = round(sum(notes) / len(notes), 1) if notes else None
    return sorted(out.values(), key=lambda x: (-x["vus"], -(x["note"] or 0), -x["avoir"], -x["tops"], x["nom"]))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        return
    r = page_realisateur(" ".join(sys.argv[1:]))
    if r.get("choix"):
        print("Lequel ? " + ", ".join(r["choix"]))
        return
    if r.get("vide") or not r["nb_pages"]:
        print("Rien trouvé dans les revues.")
        return
    lieu = lambda x: x["titre"] + f" ({x['date']}), p. {x['page']}" \
        + (f"-{x['fin']}" if x["fin"] > x["page"] else "") + (f" — {', '.join(x['films'])}" if x["films"] else "")  # noqa: E731
    print(f"{r['nom']} : cité sur {r['nb_pages']} pages dans {r['nb_numeros']} numéros")
    print(f"\nEntretiens ({len(r['entretiens'])})")
    for x in r["entretiens"]:
        print("  " + lieu(x) + (" (seulement repéré au sommaire)" if x["sommaire"] else ""))
    print(f"\nGrands articles ({len(r['articles'])}, les principaux d'abord)")
    for x in r["articles"][:15]:
        print("  " + lieu(x))
    print("\nDans ton coffre : " + (", ".join(
        f"{f['titre']} ({f['annee']}, {'vu ' + (f.get('note') or '') if f['etat'] == 'vu' else 'à voir'})" for f in r["films"]) or "aucun film"))
    print("Dans les tops : " + (", ".join(f"{p['titre']} ({p['rang']}{'er' if p['rang'] == 1 else 'e'} en {p['annee']})" for p in r["tops"]) or "aucun"))


if __name__ == "__main__":
    main()
