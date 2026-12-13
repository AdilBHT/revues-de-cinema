"""Recherche dans l'index des revues (utilisé par cahiers.py et cahiers_site.py)."""
import os
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from revues import DOSSIER, MOIS, REVUES  # noqa: E402

BASE = os.path.join(DOSSIER, "revues_index.db")
MAX_PAGES = 5000      # pages lues par recherche (par revue, si un titre courant dépasse)


def connexion():
    return sqlite3.connect(BASE, timeout=30)


class _Table(dict):
    def __missing__(self, code):
        c = chr(code)
        self[code] = v = (unicodedata.normalize("NFD", c) or c)[0].lower()[0]
        return v


_TABLE = _Table()


def plat(s):
    """Minuscules sans accents, même longueur que l'original (pour les extraits)."""
    return s.translate(_TABLE)


def mots(texte):
    return "".join(c if c.isalnum() else " " for c in texte).split()


def requete_fts(texte, near=False):
    m = mots(texte)
    if near and len(m) > 1:
        return "NEAR(" + " ".join(f'"{x}"' for x in m) + f", {len(m) + 3})"
    return '"' + " ".join(m) + '"'


def motif(titres):
    """Expression régulière (sur un texte passé par plat) qui trouve n'importe lequel des titres."""
    formes = sorted({r"[\W_]+".join(map(re.escape, mots(plat(t)))) for t in titres if mots(t)},
                    key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(formes) + r")(?!\w)")


def graphies(titre):
    """Le titre et sa variante œ/oe (les scans écrivent les deux), ou « 400 » / « quatre cents »."""
    if re.search(r"(?i)\b(?:400|quatre[ -]cents) coups\b", titre):
        chiffres = re.sub(r"(?i)\bquatre[ -]cents\b", "400", titre)
        return [titre, chiffres if chiffres != titre else titre.replace("400", "Quatre Cents")]
    if re.search(r"(?i)\w drive$", titre):      # « Mulholland Dr. » dans les revues anglaises
        return [titre, titre[:-3]]
    autre = titre.replace("œ", "oe").replace("Œ", "Oe")
    if autre == titre:
        autre = re.sub(r"oe(?=u|il)", "œ", re.sub(r"Oe(?=u|il)", "Œ", titre))
    return [titre] if autre == titre else [titre, autre]


def contractions(titre):
    """« Le Parrain » → « du Parrain », « au Parrain » ; « Les 400 Coups » → « des… », « aux… »."""
    article, _, reste = " ".join(titre.split()).partition(" ")
    devant = {"le": ("du", "au"), "les": ("des", "aux")}.get(article.lower())
    if not devant or sum(map(len, mots(reste))) < 6:      # « du jour », « des ailes » : trop courant
        return []
    return [f"{x} {reste}" for x in devant]


def _contractes(texte, t, rx):
    """Mentions « du Parrain » : il faut la majuscule du titre, sinon c'est l'expression courante."""
    out = []
    for m in rx.finditer(t) if rx else ():
        article = re.match(r"\w+", m.group()).end()
        k = m.start() + article
        while not texte[k].isalnum():
            k += 1
        if (texte[k].isupper() or texte[k].isdigit()) and not texte[m.start():m.start() + 2].isupper():
            out.append(m)
    return out


def extrait(texte, trouve, largeur=160):
    a, b = trouve.span() if trouve else (0, 0)
    debut = max(0, a - largeur)
    fin = min(len(texte), b + largeur)
    return ("…" if debut else "") + texte[debut:fin] + ("…" if fin < len(texte) else "")


def num_tri(numero):
    m = re.match(r"\d+", numero or "")
    return int(m.group()) if m else 10**6


def texte_date(annee, mois, estimee=0, texte=None):
    if texte is not None:
        return texte             # autres revues : « printemps 1964 », déjà écrit
    if not annee:
        return ""
    return ("vers " if estimee else "") + f"{MOIS[mois - 1]} {annee}"


TYPES = ("critique", "entretien", "liste", "mention")
BONUS_TYPE = {"critique": 3, "entretien": 2, "liste": -2, "mention": 0}


def type_contextuel(intrinseque, n, a_real, voisins, dans_suite):
    """Type d'une page pour CE film.

    intrinseque : « entretien », « liste » ou None (précalculé par cahiers_types.py)
    voisins : une page juste avant ou après parle aussi du film
    dans_suite : la page fait partie d'au moins 3 pages d'affilée qui en parlent
    """
    if intrinseque == "liste":
        return "liste"
    if intrinseque == "entretien":
        return "entretien" if (n >= 2 or a_real or dans_suite) else "mention"
    if n >= 3 or dans_suite or (n >= 2 and (a_real or voisins)):
        return "critique"
    return "mention"


def rechercher(film, realisateur=None, tri="pertinence", type_page=None, de=None, a=None, autres_titres=True, du_des=True,
               revues=None):
    """Renvoie les PDF qui parlent de `film`.

    autres_titres : chercher aussi le titre français / original quand le film est connu
    (coffre, « À voir », tops des Cahiers).

    du_des : trouver aussi « du Parrain », « des 400 Coups ».

    tri : « pertinence » (défaut), « ancien » (plus vieux d'abord) ou « recent ».
    type_page : ne garder que les pages de ce type (critique, entretien, liste, mention).
    de, a : années de publication (incluses).
    revues : codes des revues à garder (voir revues.py) ; toutes par défaut. « revues » dans le résultat
    donne le nombre de numéros et de pages de chacune, même celles qui ne sont pas gardées.
    """
    film = (film or "").strip()
    realisateur = (realisateur or "").strip() or None
    vide = {"film": film, "realisateur": realisateur, "tri": tri, "nb_pages": 0,
            "titres": [film], "homonymes": [],
            "approx": False, "filtre": False, "docs": [], "frise": [], "revues": {}, "autres_formes": [],
            "types": {t: 0 for t in TYPES}}
    if not mots(film):
        return vide

    surs, prudents, noms, homonymes, partage = graphies(film), [], [], [], False
    if autres_titres:
        from cahiers_films import equivalents
        eq = equivalents(film, realisateur)
        noms, homonymes, partage = eq["noms"], eq["homonymes"], eq["partage"]
        for t, sur in eq["titres"]:
            (surs if sur else prudents).extend(graphies(t))
    # titre court ou partagé avec un autre film : seulement sur les pages qui citent le réalisateur
    tape = graphies(film)
    ou = lambda titres: " OR ".join(requete_fts(t) for t in titres)  # noqa: E731
    autres = [f"({ou(surs[len(tape):])})"] if len(surs) > len(tape) else []
    if prudents and noms:
        autres.append(f"(({ou(prudents)}) AND ({ou(noms)}))")
    requete = " OR ".join([f"({ou(tape)})"] + autres)
    # titre d'un seul mot (« Her », « Ran ») : sans le réalisateur, trop de bruit
    # de même si deux films connus portent ce titre (« La vie est belle »)
    a_filtrer = bool(realisateur and mots(realisateur)) and (len(mots(film)) == 1 or partage)

    base = connexion()
    sql = """SELECT d.id, d.titre, d.numero, d.nb_pages, d.annee, d.mois, d.date_estimee,
                    p.page, p.texte, t.type, d.revue, d.ref, d.langue, d.date_txt
             FROM pages p JOIN docs d ON d.id = p.doc_id
             LEFT JOIN page_types t ON t.doc_id = p.doc_id AND t.page = p.page
             WHERE pages MATCH ? LIMIT {}"""

    def chercher(requete, maxi=MAX_PAGES):
        out = base.execute(sql.format(maxi), (requete,)).fetchall()
        if len(out) == maxi:      # trop de pages : en garder autant pour chaque revue
            out = [x for code in REVUES for x in base.execute(
                sql.format(maxi).replace("MATCH ?", "MATCH ? AND d.revue = ?"), (requete, code))]
        return out
    lignes = []
    if a_filtrer:
        lignes = chercher(" OR ".join([f"(({ou(tape)}) AND {requete_fts(realisateur)}*)"] + autres))
    if not lignes:
        lignes = chercher(requete)
    # « la fin des 400 Coups », « le succès du Parrain » : cherchés à part, gardés seulement avec la majuscule
    from cahiers_films import ambigue
    contracte = lambda titres: {c: x for x in titres for c in contractions(x) if du_des and not ambigue(c)}  # noqa: E731
    c_tape, c_surs, c_prud = contracte(tape), contracte(surs), contracte(prudents) if noms else {}
    c_tous = {**c_prud, **c_surs}
    rx_c_tape, rx_c_surs, rx_c_tous = (motif(x) if x else None for x in (c_tape, c_surs, c_tous))
    base_de = {" ".join(mots(plat(k))): " ".join(mots(plat(v))) for k, v in c_tous.items()}
    if c_tous:
        deja = {(x[0], x[7]) for x in lignes}
        noms_c = plat(realisateur) if a_filtrer else None
        rx_n = motif(noms) if noms else None
        for x in chercher(ou(c_tous), 20000):
            if (x[0], x[7]) not in deja:
                t = plat(x[8])
                a_nom = bool(rx_n and rx_n.search(t))
                if _contractes(x[8], t, rx_c_tous if a_nom else rx_c_surs) and (not noms_c or noms_c in t or a_nom):
                    lignes.append(x)
    approx = False
    if not lignes and len(mots(film)) > 1:
        lignes = chercher(requete_fts(film, near=True))
        approx = bool(lignes)
    base.close()

    rx_surs = motif(surs)
    rx_tous = motif(surs + prudents) if prudents and noms else rx_surs
    rx_noms = motif(noms) if noms else None
    rx_tape = motif(tape)
    real = plat(realisateur) if realisateur else None
    trouves = {}     # titres réellement rencontrés, pour le dire à l'écran
    par_doc = {}
    for doc_id, titre, numero, nb_pages, annee, mois, estimee, page, texte, intr, revue, ref, langue, date_txt in lignes:
        t = plat(texte)
        a_nom = bool(rx_noms and rx_noms.search(t))
        mentions = list((rx_tous if a_nom else rx_surs).finditer(t))
        contractees = _contractes(texte, t, rx_c_tous if a_nom else rx_c_surs)
        if contractees:
            mentions = sorted(mentions + contractees, key=lambda m: m.start())
        for k in {base_de.get(k, k) for k in (" ".join(mots(m.group())) for m in mentions)}:
            trouves[k] = trouves.get(k, 0) + 1
        d = par_doc.setdefault(doc_id, {"id": doc_id, "titre": titre, "numero": numero,
                                        "nb_pages": nb_pages, "annee": annee, "mois": mois,
                                        "date": texte_date(annee, mois, estimee, date_txt),
                                        "revue": revue, "ref": ref or f"id{doc_id}", "langue": langue,
                                        "pages": []})
        d["pages"].append({"page": page, "mentions": max(1, len(mentions)),
                           "realisateur": bool(real and real in t) or a_nom, "intr": intr,
                           "autre_titre": bool(mentions) and not rx_tape.search(t)
                           and not _contractes(texte, t, rx_c_tape),
                           "extrait": extrait(texte, mentions[0] if mentions else None)})

    filtre = False
    if a_filtrer:
        gardes = {}
        for k, d in par_doc.items():
            pages = [p for p in d["pages"] if p["realisateur"] or p["autre_titre"]]
            if pages:
                gardes[k] = dict(d, pages=pages)
        if gardes:
            par_doc, filtre = gardes, True

    # type de chaque page, score, frise
    frise = {}
    for d in par_doc.values():
        nums = set(p["page"] for p in d["pages"])
        for p in d["pages"]:
            x = p["page"]
            voisins = (x - 1) in nums or (x + 1) in nums
            dans_suite = ({x - 2, x - 1} <= nums) or ({x - 1, x + 1} <= nums) or ({x + 1, x + 2} <= nums)
            p["type"] = type_contextuel(p.pop("intr"), p["mentions"], p["realisateur"],
                                        voisins, dans_suite)
            # plafond à 4 : une page de palmarès répète le titre sans en parler vraiment
            p["score"] = min(p["mentions"], 4) + (4 if p["realisateur"] else 0) + BONUS_TYPE[p["type"]]

    # filtres : revues, période puis type
    voulues = [r for r in revues or REVUES if r in REVUES] or list(REVUES)
    de, a = int(de or 0), int(a or 9999)
    par_revue = {r: {"numeros": 0, "pages": 0} for r in REVUES}
    docs = []
    for d in par_doc.values():
        dedans = (d["annee"] and de <= d["annee"] <= a) or (not de and a == 9999)
        nb = sum(type_page not in TYPES or p["type"] == type_page for p in d["pages"])
        if dedans and nb:
            par_revue[d["revue"]]["numeros"] += 1
            par_revue[d["revue"]]["pages"] += nb
        if d["revue"] not in voulues:
            continue
        for p in d["pages"] if d["annee"] else ():
            frise.setdefault(d["annee"], {t: 0 for t in TYPES})[p["type"]] += 1
        if dedans:
            docs.append(d)
    types = {t: 0 for t in TYPES}
    for d in docs:
        for p in d["pages"]:
            types[p["type"]] += 1
    if type_page in TYPES:
        docs = [dict(d, pages=[p for p in d["pages"] if p["type"] == type_page]) for d in docs]
        docs = [d for d in docs if d["pages"]]

    for d in docs:
        nums = sorted(p["page"] for p in d["pages"])
        suite = sum(1 for x, y in zip(nums, nums[1:]) if y - x == 1)
        # une critique s'étale sur des pages qui se suivent
        d["score"] = sum(p["score"] for p in d["pages"]) + 3 * suite
        d["toutes_pages"] = nums
        d["types_pages"] = {p["page"]: p["type"] for p in d["pages"]}
        d["pages"].sort(key=lambda p: (-p["score"], p["page"]))

    docs.sort(key=lambda d: (-d["score"], num_tri(d["numero"])))
    if tri in ("ancien", "recent"):
        sens = 1 if tri == "ancien" else -1
        dates = [d for d in docs if d["annee"]]
        dates.sort(key=lambda d: sens * (d["annee"] * 12 + d["mois"]))
        docs = dates + [d for d in docs if not d["annee"]]   # livres bonus à la fin
    titres = [film] + [t for t in surs[1:] + prudents
                       if " ".join(mots(plat(t))) in trouves and t not in tape]
    uniques = {}
    for t in titres:
        uniques.setdefault(plat(graphies(t)[0]).replace("œ", "oe"), t)
    return {"film": film, "realisateur": realisateur, "tri": tri,
            "titres": list(uniques.values()), "autres_formes": [x for t in uniques.values() for g in graphies(t)
                                                                     for x in [g, *contractions(g)] if x != t],
            "homonymes": homonymes,
            "nb_pages": sum(len(d["pages"]) for d in docs),
            "approx": approx, "filtre": filtre, "docs": docs, "types": types, "revues": par_revue,
            "frise": [dict(annee=k, **v) for k, v in sorted(frise.items())]}


def _doc(condition, valeur):
    base = connexion()
    r = base.execute("SELECT id, chemin, titre, numero, nb_pages, revue, ref, langue, annee, mois, date_estimee, date_txt "
                     f"FROM docs WHERE {condition}", (valeur,)).fetchone()
    base.close()
    if not r:
        return None
    return {"id": r[0], "chemin": os.path.join(DOSSIER, r[1]), "titre": r[2], "numero": r[3], "nb_pages": r[4],
            "revue": r[5], "ref": r[6] or f"id{r[0]}", "langue": r[7], "date": texte_date(*r[8:12])}


def doc_par_id(doc_id):
    return _doc("id=?", doc_id)


def doc_par_reference(ref):
    """« 39 » : Cahiers n°39 ; « positif-299 », « sas-1964-ete » ; « id2 » : livres, sans numéro."""
    return _doc("id=?", int(ref[2:])) if re.fullmatch(r"id\d+", ref) else _doc("ref=?", ref)


def doc_par_nom(nom):
    """Numéro des Cahiers, référence (« positif-299 »), ou morceau du titre ou du nom de fichier."""
    return doc_par_reference(nom) or _doc("titre LIKE ?", f"%{nom}%") or _doc("chemin LIKE ?", f"%{nom}%")


def stats():
    base = connexion()
    lignes = base.execute("""SELECT d.revue, COUNT(*), SUM(n.nb), MIN(d.annee), MAX(d.annee) FROM docs d
                             LEFT JOIN (SELECT doc_id, COUNT(*) nb FROM rangs GROUP BY doc_id) n ON n.doc_id = d.id
                             GROUP BY d.revue""").fetchall()
    base.close()
    par = {r[0]: r for r in lignes}
    revues = [{"code": c, "nom": x["nom"], "court": x["court"], "langue": x["langue"], "docs": par[c][1],
               "pages": par[c][2] or 0, "annee_min": par[c][3], "annee_max": par[c][4]}
              for c, x in REVUES.items() if c in par]
    return {"docs": sum(r["docs"] for r in revues), "pages": sum(r["pages"] for r in revues), "revues": revues,
            "annee_min": min(r["annee_min"] for r in revues if r["annee_min"]),
            "annee_max": max(r["annee_max"] for r in revues if r["annee_max"])}
