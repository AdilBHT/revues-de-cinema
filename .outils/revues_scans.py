"""Lit le texte des pages scannées (sans texte) : avec la reconnaissance de texte de Windows ; sur Mac et Linux, avec Tesseract.

  python .outils/revues_scans.py            toutes les revues (sauf les Cahiers, qui ont déjà du texte)
  python .outils/revues_scans.py Positif    un seul dossier

Le texte et la place de chaque mot vont dans « textes_scans.db », à côté des revues. Reprend où il en était :
on peut l'arrêter et le relancer. Ensuite : python .outils/cahiers_index.py
Le petit programme lecture_scans/ocr_windows.exe vient de ocr_windows.cs (compilé avec le csc.exe de Windows).
Tesseract est déjà dans PyMuPDF : il ne lui manque que ses fichiers de langue (5 Mo), pris une fois sur son site officiel.
"""
import ctypes
import hashlib
import os
import sqlite3
import struct
import subprocess
import sys
import time
import urllib.request
import zlib
from multiprocessing import Pool

import pymupdf

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from revues import DOSSIER, REVUES, a_ignorer, decrire  # noqa: E402

WINDOWS = sys.platform == "win32"

LECTEUR = os.path.join(ICI, "lecture_scans", "ocr_windows.exe")
LANGUES = os.path.join(ICI, "lecture_scans", "tessdata")
SOURCE_LANGUES = "https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/"
BASE_SCANS = os.path.join(DOSSIER, "textes_scans.db")
LOT = 12 if WINDOWS else 3     # pages par paquet de travail (Tesseract est plus lent : enregistrer plus souvent)
DOUCEMENT = 0x00004000         # priorité basse : le PC reste utilisable
_programme = None


def cle_fichier(chemin):
    """Reconnaît un PDF même s'il est renommé ou déplacé."""
    with open(chemin, "rb") as f:
        debut = f.read(1 << 18)
    return f"{os.path.getsize(chemin)}-{hashlib.md5(debut).hexdigest()}"


def ouvrir_base():
    b = sqlite3.connect(BASE_SCANS, timeout=60)
    b.execute("PRAGMA journal_mode=WAL")
    b.execute("""CREATE TABLE IF NOT EXISTS scans(cle TEXT, page INTEGER, texte TEXT, mots BLOB,
                 PRIMARY KEY(cle, page)) WITHOUT ROWID""")
    return b


def pages_a_lire(doc):
    """Toutes les pages si le PDF est un scan sans texte ; sinon seulement ses pages vides."""
    n = doc.page_count
    nus = [len(doc[i].get_text().strip()) for i in range(n)]
    if sum(nus) < 200 * n:
        return list(range(1, n + 1))
    return [i + 1 for i, x in enumerate(nus) if x < 30]


def preparer(chemin):
    pymupdf.TOOLS.mupdf_display_errors(False)
    try:
        doc = pymupdf.open(chemin)
        r = pages_a_lire(doc)
        doc.close()
        return chemin, cle_fichier(chemin), r
    except Exception as e:
        return chemin, None, str(e)


def _demander(pix):
    global _programme
    if _programme is None or _programme.poll() is not None:
        _programme = subprocess.Popen([LECTEUR], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0,
                                      creationflags=DOUCEMENT | subprocess.CREATE_NO_WINDOW)
    e, reste = _programme.stdin, memoryview(pix.samples)
    e.write(struct.pack("<ii", pix.width, pix.height))
    while len(reste):
        reste = reste[e.write(reste[:1 << 20]):]

    def recevoir(n):
        d = b""
        while len(d) < n:
            x = _programme.stdout.read(n - len(d))
            if not x:
                raise OSError("le lecteur s'est arrêté")
            d += x
        return d
    return recevoir(struct.unpack("<i", recevoir(4))[0]).decode("utf-8")


def mots_tesseract(pix, langue):
    """Lignes de mots, avec leur place en fractions de page : [[(x0, y0, x1, y1, mot)]]"""
    with pymupdf.open("pdf", pix.pdfocr_tobytes(language=langue, tessdata=LANGUES)) as d:
        l, h = d[0].rect.width, d[0].rect.height
        lignes = {}
        for x0, y0, x1, y1, mot, bloc, ligne, _ in d[0].get_text("words"):
            place = (max(0, min(1, v)) for v in (x0 / l, y0 / h, x1 / l, y1 / h))
            lignes.setdefault((bloc, ligne), []).append((*place, mot))
    return list(lignes.values())


def _sans_bavardage():
    """Tesseract écrit des avertissements sans importance à chaque trait de la page ; les vraies erreurs passent par lire_lot."""
    os.dup2(os.open(os.devnull, os.O_WRONLY), 2)


def preparer_langues():
    """Mac et Linux : télécharge les fichiers de langue de Tesseract s'ils manquent."""
    os.makedirs(LANGUES, exist_ok=True)
    for langue in ("fra", "eng"):
        chemin = os.path.join(LANGUES, langue + ".traineddata")
        if not os.path.exists(chemin):
            print(f"Téléchargement de la langue « {langue} »…", flush=True)
            with urllib.request.urlopen(SOURCE_LANGUES + langue + ".traineddata", timeout=60) as rep, open(chemin + ".tmp", "wb") as f:
                f.write(rep.read())
            os.replace(chemin + ".tmp", chemin)


def lire_lot(args):
    """Place des mots : 4 entiers de 0 à 65535 (fractions de la page), puis le mot."""
    chemin, cle, pages = args
    pymupdf.TOOLS.mupdf_display_errors(False)
    out = []
    doc = pymupdf.open(chemin)
    langue = "eng" if (decrire(os.path.relpath(chemin, DOSSIER)) or {}).get("langue") == "en" else "fra"
    for p in pages:
        try:
            page = doc[p - 1]
            r = page.rect
            z = (3800 if r.width > 1.1 * r.height else 2800) / max(r.width, r.height)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
            if not WINDOWS:
                lus = mots_tesseract(pix, langue)
                places = "\n".join("%d %d %d %d %s" % (*(int(v * 65535) for v in m[:4]), m[4]) for ligne in lus for m in ligne)
                out.append((cle, p, "\n".join(" ".join(m[4] for m in ligne) for ligne in lus), zlib.compress(places.encode("utf-8"), 6)))
                continue
            pix = pymupdf.Pixmap(pix, 1)
            l, h = pix.width, pix.height
            lignes, mots = [], []
            for ligne in _demander(pix).split("\n"):
                if not ligne:
                    continue
                textes = []
                for m in ligne.split("\x1f"):
                    place, _, mot = m.partition("\t")
                    x, y, lm, hm = map(int, place.split(","))
                    mots.append("%d %d %d %d %s" % (x * 65535 // l, y * 65535 // h, (x + lm) * 65535 // l,
                                                    (y + hm) * 65535 // h, mot))
                    textes.append(mot)
                lignes.append(" ".join(textes))
            out.append((cle, p, "\n".join(lignes), zlib.compress("\n".join(mots).encode("utf-8"), 6)))
        except Exception as e:
            out.append((cle, p, None, str(e)))
    doc.close()
    return out


def mots_places(cle, page):
    """[(x0, y0, x1, y1, mot)] en fractions de page, ou [] si la page n'a pas été lue ainsi."""
    if not os.path.exists(BASE_SCANS):
        return []
    b = sqlite3.connect(BASE_SCANS, timeout=20)
    r = b.execute("SELECT mots FROM scans WHERE cle=? AND page=?", (cle, page)).fetchone()
    b.close()
    out = []
    for x in zlib.decompress(r[0]).decode("utf-8").split("\n") if r and r[0] else []:
        if x:
            a, b_, c, d, mot = x.split(" ", 4)
            out.append((int(a) / 65535, int(b_) / 65535, int(c) / 65535, int(d) / 65535, mot))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    voulu = sys.argv[1:]
    if WINDOWS:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), DOUCEMENT)
        k.SetThreadExecutionState(0x80000001)      # pas de mise en veille pendant la lecture
    else:
        os.nice(10)
        try:
            preparer_langues()
        except OSError as e:
            sys.exit(f"Impossible de télécharger les fichiers de langue : {e}\nVérifie ta connexion internet, puis relance.")
    ordre = ["gazette", "presence", "positif", "cahiers", "scope", "sas"]
    pdfs = []
    for code in ordre:
        if voulu and REVUES[code]["dossier"] not in voulu:
            continue
        for d, _, fs in os.walk(os.path.join(DOSSIER, REVUES[code]["dossier"])):
            for f in sorted(fs):
                c = os.path.join(d, f)
                if f.lower().endswith(".pdf") and not a_ignorer(os.path.relpath(c, DOSSIER)):
                    pdfs.append(c)
    base = ouvrir_base()
    deja = set(base.execute("SELECT cle, page FROM scans"))
    with Pool(6) if WINDOWS else Pool(max(1, (os.cpu_count() or 4) // 2), _sans_bavardage) as pool:
        lots = []
        for chemin, cle, pages in pool.imap(preparer, pdfs):
            if cle is None:
                print(f"ILLISIBLE {chemin} : {pages}", flush=True)
                continue
            reste = [p for p in pages if (cle, p) not in deja]
            lots += [(chemin, cle, reste[i:i + LOT]) for i in range(0, len(reste), LOT)]
        total, fait, debut, erreurs = sum(len(x[2]) for x in lots), 0, time.time(), 0
        print(f"{len(pdfs)} PDF, {total} pages à lire ({len(deja)} déjà lues)", flush=True)
        for n, res in enumerate(pool.imap(lire_lot, lots), 1):
            bons = [x for x in res if x[2] is not None]
            erreurs += len(res) - len(bons)
            for x in res:
                if x[2] is None:
                    print("ERREUR", x[0], x[1], x[3], flush=True)
            base.executemany("INSERT OR REPLACE INTO scans VALUES(?,?,?,?)", bons)
            base.commit()
            fait += len(res)
            if n % (40 if WINDOWS else 10) == 0 or n == len(lots):
                s = time.time() - debut
                print(f"{fait}/{total} pages, {s / 60:.0f} min, encore ~{s / fait * (total - fait) / 60:.0f} min", flush=True)
    base.close()
    print(f"FINI : {fait} pages lues, {erreurs} erreurs", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nArrêté. Relance quand tu veux : ce qui est lu est gardé.")
