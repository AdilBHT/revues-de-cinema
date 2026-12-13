"""Indexe le texte de toutes les revues, page par page, dans « revues_index.db » (à côté des dossiers des revues).

Usage : python .outils/cahiers_index.py

Ne relit pas un PDF déjà indexé s'il n'a pas changé : on peut relancer le script après avoir ajouté
des numéros, ou après revues_scans.py (les pages scannées lues depuis sont ajoutées).
Le numéro et la date viennent du nom des fichiers (revues.py), sauf pour les Cahiers (cahiers_dates.py).
"""
import os
import re
import sqlite3
import sys
import time
from multiprocessing import Pool

import pymupdf

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_recherche import BASE  # noqa: E402
from revues import DOSSIER, decrire  # noqa: E402
from revues_scans import BASE_SCANS, cle_fichier  # noqa: E402


def nettoyer(texte):
    # recolle les mots coupés en fin de ligne (« ter-\nritoires » -> « territoires »)
    texte = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", texte)
    return " ".join(texte.split())


def lire_pdf(rel):
    """Texte de chaque page : celui de la reconnaissance de Windows si elle a été lue ainsi, sinon celui du PDF."""
    chemin = os.path.join(DOSSIER, rel)
    pymupdf.TOOLS.mupdf_display_errors(False)
    try:
        scans = {}
        if os.path.exists(BASE_SCANS):
            b = sqlite3.connect(BASE_SCANS, timeout=60)
            scans = dict(b.execute("SELECT page, texte FROM scans WHERE cle=?", (cle_fichier(chemin),)))
            b.close()
        doc = pymupdf.open(chemin)
        pages = []
        for i, page in enumerate(doc):
            txt = nettoyer(scans[i + 1] if i + 1 in scans else page.get_text())
            if len(txt) >= 30:
                pages.append((i + 1, txt))
        n = doc.page_count
        doc.close()
        return rel, n, pages, len(scans), None
    except Exception as e:  # PDF abîmé : on le signale et on continue
        return rel, 0, [], 0, str(e)


def preparer_base(base):
    base.executescript("""
        CREATE TABLE IF NOT EXISTS docs(
            id INTEGER PRIMARY KEY, chemin TEXT UNIQUE, titre TEXT,
            numero TEXT, nb_pages INTEGER, mtime REAL);
        CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(
            texte, doc_id UNINDEXED, page UNINDEXED,
            tokenize = "unicode61 remove_diacritics 2");
    """)
    colonnes = {r[1] for r in base.execute("PRAGMA table_info(docs)")}
    for col in ("annee INTEGER", "mois INTEGER", "date_estimee INTEGER", "revue TEXT", "ref TEXT", "langue TEXT",
                "date_txt TEXT", "scans INTEGER DEFAULT 0"):
        if col.split()[0] not in colonnes:
            base.execute(f"ALTER TABLE docs ADD COLUMN {col}")
    if not base.execute("SELECT 1 FROM sqlite_master WHERE name='rangs'").fetchone():
        # où se trouve chaque page dans l'index : y chercher par numéro de document est très lent
        base.execute("CREATE TABLE rangs(doc_id INTEGER, page INTEGER, rang INTEGER, PRIMARY KEY(doc_id, page)) WITHOUT ROWID")
        base.execute("INSERT INTO rangs SELECT doc_id, page, rowid FROM pages")
    base.commit()


def noter(base, doc_id, d):
    """Numéro, date et revue d'un document (pour les Cahiers, la date est calculée par cahiers_dates.py)."""
    champs = {k: d[k] for k in ("revue", "langue", "titre", "numero", "ref")}
    if d["revue"] != "cahiers":
        champs.update(annee=d["annee"], mois=d["mois"], date_txt=d["date_txt"], date_estimee=d["estimee"])
    base.execute(f"UPDATE docs SET {', '.join(k + '=?' for k in champs)} WHERE id=?", (*champs.values(), doc_id))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.path.isdir(DOSSIER):
        sys.exit(f"Dossier des revues introuvable : {DOSSIER}\nPour en choisir un autre : « 1 - Installer.bat »")
    if not os.path.exists(BASE) and not any(
            f.lower().endswith(".pdf") and decrire(os.path.relpath(os.path.join(d, f), DOSSIER)) for d, _, fs in os.walk(DOSSIER) for f in fs):
        sys.exit(f"Aucun PDF de revue trouvé dans : {DOSSIER}\n"
                 "Range-les dans un sous-dossier par revue (« Positif », « Cahiers du cinéma »…), puis relance.")
    base = sqlite3.connect(BASE, timeout=60)
    preparer_base(base)
    nb_scans = {}
    if os.path.exists(BASE_SCANS):
        b = sqlite3.connect(BASE_SCANS, timeout=60)
        nb_scans = dict(b.execute("SELECT cle, COUNT(*) FROM scans GROUP BY cle"))
        b.close()

    deja = {c: (i, m, s or 0) for i, c, m, s in base.execute("SELECT id, chemin, mtime, scans FROM docs")}
    presents, refs, a_faire, infos = set(), {}, [], {}
    for dossier, _, fichiers in os.walk(DOSSIER):
        for f in sorted(fichiers):
            if not f.lower().endswith(".pdf"):
                continue
            chemin = os.path.join(dossier, f)
            rel = os.path.relpath(chemin, DOSSIER)
            d = decrire(rel)
            if d is None:
                continue
            if d["ref"] and d["ref"] in refs:
                print(f"Doublon laissé de côté : {rel} (même numéro que {refs[d['ref']]})")
                continue
            refs[d["ref"]] = rel
            presents.add(rel)
            infos[rel] = d
            i, m, s = deja.get(rel, (None, None, 0))
            if m != os.path.getmtime(chemin) or nb_scans.get(cle_fichier(chemin), 0) != s:
                a_faire.append(rel)
            else:
                noter(base, i, d)
    partis = [(c, i) for c, (i, _, _) in deja.items() if c not in presents]
    for c, i in partis:
        print(f"Retiré de la recherche (fichier absent ou doublon) : {c}")
        base.execute("DELETE FROM pages WHERE rowid IN (SELECT rang FROM rangs WHERE doc_id=?)", (i,))
        base.execute("DELETE FROM rangs WHERE doc_id=?", (i,))
        base.execute("DELETE FROM docs WHERE id=?", (i,))
    base.commit()
    print(f"{len(a_faire)} PDF à indexer ({len(presents) - len(a_faire)} déjà faits)", flush=True)

    debut, erreurs = time.time(), []
    with Pool(max(1, (os.cpu_count() or 4) // 2)) as pool:
        for k, (rel, n, pages, scans, err) in enumerate(pool.imap_unordered(lire_pdf, a_faire), 1):
            if err:
                erreurs.append((rel, err))
                continue
            mtime = os.path.getmtime(os.path.join(DOSSIER, rel))
            doc_id = deja.get(rel, (None,))[0]
            if doc_id:         # même identifiant qu'avant : les liens gardés restent bons
                base.execute("DELETE FROM pages WHERE rowid IN (SELECT rang FROM rangs WHERE doc_id=?)", (doc_id,))
                base.execute("DELETE FROM rangs WHERE doc_id=?", (doc_id,))
                base.execute("UPDATE docs SET nb_pages=?, mtime=?, scans=? WHERE id=?", (n, mtime, scans, doc_id))
            else:
                doc_id = base.execute("INSERT INTO docs(chemin, nb_pages, mtime, scans) VALUES(?,?,?,?)",
                                      (rel, n, mtime, scans)).lastrowid
            noter(base, doc_id, infos[rel])
            for p, t in pages:
                rang = base.execute("INSERT INTO pages(texte, doc_id, page) VALUES(?,?,?)", (t, doc_id, p)).lastrowid
                base.execute("INSERT INTO rangs VALUES(?,?,?)", (doc_id, p, rang))
            base.commit()
            if k % 100 == 0 or k == len(a_faire):
                print(f"  {k}/{len(a_faire)}  ({time.time() - debut:.0f} s)", flush=True)

    if a_faire or partis:
        base.execute("INSERT INTO pages(pages) VALUES('optimize')")
        base.commit()
    for nom, nd, np_ in base.execute("""SELECT d.revue, COUNT(DISTINCT d.id), COUNT(r.page) FROM docs d
                                        LEFT JOIN rangs r ON r.doc_id = d.id GROUP BY d.revue"""):
        print(f"  {nom} : {nd} PDF, {np_} pages avec texte")
    for rel, err in erreurs:
        print(f"  ERREUR {rel} : {err}", flush=True)
    base.close()

    if a_faire or partis:
        import cahiers_dates
        import cahiers_types
        cahiers_dates.main()
        cahiers_types.main()


if __name__ == "__main__":
    main()
