"""Petit site local pour chercher dans les revues de cinéma (Cahiers, Positif, Sight and Sound…).

Lancer : pythonw .outils/cahiers_site.py      (ou double-clic sur le raccourci du bureau)
Ouvre http://127.0.0.1:8790 dans le navigateur. Si le site tourne déjà,
ouvre juste la page. Le site n'est visible que depuis ce PC.
"""
import html
import json
import os
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pymupdf

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from cahiers_films import mes_films  # noqa: E402
from cahiers_garder import Refus, annuler, doc_par_reference, garder, ranger  # noqa: E402
from cahiers_realisateurs import liste_realisateurs, page_realisateur  # noqa: E402
from cahiers_recherche import BASE, contractions, graphies, doc_par_id, mots, plat, rechercher, stats  # noqa: E402
from cahiers_lire import annuler_lu, ecarter, lectures, marquer_lu, tout_remettre  # noqa: E402
from cahiers_tops import tops  # noqa: E402
from ecoutes import corriger, pour, pour_recherche, tout as tout_ecouter  # noqa: E402
from ecoutes_ajout import ajouter, retirer  # noqa: E402
from revues import DOSSIER, PORT  # noqa: E402
from revues_scans import cle_fichier, mots_places  # noqa: E402

ADRESSE = f"http://127.0.0.1:{PORT}/"
PAGE_HTML = os.path.join(ICI, "cahiers_site", "index.html")
MAX_DOCS = 80      # numéros envoyés par revue
SANS_INDEX = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Revues de cinéma</title>
<body style="font:17px/1.6 system-ui;max-width:640px;margin:12vh auto;padding:0 20px">
<h1>Il manque les revues</h1><p>Le site cherche l’index des revues dans ce dossier :</p><p><code>%s</code></p>
<p>Range tes PDF dans ce dossier, un sous-dossier par revue, puis double-clique sur <b>2 - Preparer les revues.bat</b>
et recharge cette page. Tout est expliqué dans le fichier README.md.</p></body></html>"""


def places_scan(places, terme):
    """Où se trouve une expression sur une page scannée : un rectangle par ligne (fractions de page)."""
    voulu = mots(plat(terme))
    if not voulu:
        return []
    suite = [(m, p) for p in places for m in mots(plat(p[4]))]
    out = []
    for i in range(len(suite) - len(voulu) + 1):
        if all(suite[i + k][0] == v for k, v in enumerate(voulu)):
            for p in dict.fromkeys(p for _, p in suite[i:i + len(voulu)]):
                if out and abs(out[-1][1] - p[1]) < 0.01 and -0.01 < p[0] - out[-1][2] < 0.03:
                    out[-1] = (out[-1][0], min(out[-1][1], p[1]), p[2], max(out[-1][3], p[3]))
                else:
                    out.append(p[:4])
    return out


@lru_cache(maxsize=300)
def image_page(doc_id, page, film, realisateur, echelle):
    doc_info = doc_par_id(doc_id)
    if not doc_info:
        return None
    doc = pymupdf.open(doc_info["chemin"])
    try:
        if not 1 <= page <= doc.page_count:
            return None
        p = doc[page - 1]
        jaune, bleu = (1, 0.85, 0), (0.3, 0.75, 1)
        titres = [t for t in film.split("|")[:8] if t]
        titres += [x for t in titres for g in graphies(t) for x in [g, *contractions(g)] if x != t]   # « du Parrain »
        scan = None
        for terme, couleur in [(t, jaune) for t in titres] + [(realisateur, bleu)]:
            if terme:
                trouves = p.search_for(terme)
                if not trouves:
                    if scan is None:
                        scan = mots_places(cle_fichier(doc_info["chemin"]), page)
                    l, h = p.rect.width, p.rect.height
                    trouves = [pymupdf.Rect(a * l, b * h, c * l, d * h) * p.derotation_matrix
                               for a, b, c, d in places_scan(scan, terme)]
                for r in trouves:
                    r = pymupdf.Rect(r.x0 - 1, r.y0 - 1, r.x1 + 1, r.y1 + 1)
                    p.draw_rect(r, color=None, fill=couleur, fill_opacity=0.4, overlay=True)
        return p.get_pixmap(matrix=pymupdf.Matrix(echelle, echelle)).tobytes("png")
    finally:
        doc.close()


class Gestion(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silencieux (pythonw n'a pas de console)
        pass

    def envoyer(self, code, contenu, type_mime, entetes=None):
        self.send_response(code)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(contenu)))
        for k, v in (entetes or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(contenu)

    def json(self, obj):
        self.envoyer(200, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                     "application/json; charset=utf-8")

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if not os.path.exists(BASE) and url.path != "/favicon.ico":
                # sans ce test, SQLite créerait un index vide
                page = (SANS_INDEX % html.escape(DOSSIER)).encode("utf-8")
                self.envoyer(200 if url.path == "/" else 503, page, "text/html; charset=utf-8")
            elif url.path == "/":
                with open(PAGE_HTML, "rb") as f:
                    self.envoyer(200, f.read(), "text/html; charset=utf-8")
            elif url.path == "/favicon.ico":
                with open(os.path.join(ICI, "cahiers_site", "cahiers.ico"), "rb") as f:
                    self.envoyer(200, f.read(), "image/x-icon", {"Cache-Control": "max-age=86400"})
            elif url.path == "/api/stats":
                self.json(stats())
            elif url.path == "/api/films":
                ranger()     # pages gardées pour un film vu depuis : dans sa fiche
                self.json(mes_films())
            elif url.path == "/api/ecoutes":
                self.json(tout_ecouter())
            elif url.path == "/api/lectures":
                self.json(lectures())
            elif url.path == "/api/realisateurs":
                self.json(liste_realisateurs())
            elif url.path == "/api/realisateur":
                r = page_realisateur(q.get("nom", "")[:100])
                if "films" in r:      # le navigateur a déjà les films : leurs identifiants suffisent
                    r["films"] = [f["id"] for f in r["films"]]
                    r["ecoutes"] = pour([], [r["nom"]])["cineaste"]
                self.json(r)
            elif url.path == "/api/tops":
                self.json(tops())
            elif url.path == "/api/recherche":
                def chercher():
                    return rechercher(q.get("q", ""), q.get("r"), q.get("tri", "pertinence"),
                                      q.get("type"), q.get("de"), q.get("a"),
                                      revues=[r for r in q.get("rv", "").split(",") if r])
                tape = {"film": q.get("q", ""), "real": q.get("r", "")}
                voulu = None if "exact" in q else corriger(q.get("q", ""), q.get("r"))
                if not voulu:
                    res = chercher()
                    if "exact" not in q and (res["approx"] or not any(x["pages"] for x in res["revues"].values())):
                        voulu = corriger(q.get("q", ""), q.get("r"), rien_trouve=True)
                if voulu:
                    q.update(q=voulu["titre"], r=voulu["r"])
                    res = dict(chercher(), corrige=dict(voulu, tape=tape))
                res["nb_docs"] = len(res["docs"])
                for d in res["docs"]:
                    d["pages"] = d["pages"][:3]
                gardes, nb = [], {}
                for d in res["docs"]:
                    nb[d["revue"]] = nb.get(d["revue"], 0) + 1
                    if nb[d["revue"]] <= MAX_DOCS:
                        gardes.append(d)
                res["docs"] = gardes
                res["ecoutes"] = pour_recherche(q["q"], q.get("r")) if q.get("q", "").strip() else {"film": [], "cineaste": []}
                self.json(res)
            elif url.path == "/api/page.png":
                png = image_page(int(q["doc"]), int(q["page"]), q.get("q", ""),
                                 q.get("r", ""), float(q.get("e", "0.4")))
                if png:
                    self.envoyer(200, png, "image/png", {"Cache-Control": "max-age=86400"})
                else:
                    self.envoyer(404, b"page introuvable", "text/plain")
            elif url.path == "/api/doc":
                d = doc_par_reference(q["ref"]) if "ref" in q else doc_par_id(int(q["id"]))
                self.json({k: d[k] for k in ("id", "titre", "numero", "nb_pages", "date", "revue", "ref", "langue") if k in d} if d else {})
            elif url.path.startswith("/pdf/"):
                self.envoyer_pdf(int(url.path.split("/")[2]))
            else:
                self.envoyer(404, b"introuvable", "text/plain")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except (KeyError, ValueError):
            self.envoyer(400, b"requete invalide", "text/plain")

    def envoyer_pdf(self, doc_id):
        d = doc_par_id(doc_id)
        if not d or not os.path.exists(d["chemin"]):
            self.envoyer(404, b"PDF introuvable", "text/plain")
            return
        taille = os.path.getsize(d["chemin"])
        debut, fin = 0, taille - 1
        plage = self.headers.get("Range")
        if plage and plage.startswith("bytes="):
            a, _, b = plage[6:].partition("-")
            debut = int(a) if a else max(0, taille - int(b))
            fin = int(b) if a and b else taille - 1
        self.send_response(206 if plage else 200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - debut + 1))
        if plage:
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        self.end_headers()
        with open(d["chemin"], "rb") as f:
            f.seek(debut)
            reste = fin - debut + 1
            while reste > 0:
                bloc = f.read(min(1 << 20, reste))
                if not bloc:
                    break
                self.wfile.write(bloc)
                reste -= len(bloc)

    def demande_locale(self):
        """Refuse les demandes venues d'un autre site ouvert dans le navigateur."""
        ici = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        origine = self.headers.get("Origin")
        return self.headers.get("Host") in ici and (origine is None or origine.removeprefix("http://") in ici)

    def do_POST(self):
        chemin = urlparse(self.path).path
        if not self.demande_locale():
            self.envoyer(403, b"refuse", "text/plain")
        elif chemin in ("/api/garder", "/api/annuler", "/api/lu", "/api/lu/annuler", "/api/ecarter", "/api/ecarter/vider",
                        "/api/ecoutes/ajouter", "/api/ecoutes/retirer"):
            try:
                taille = int(self.headers.get("Content-Length", 0))
                if taille > 20000:
                    raise ValueError
                d = json.loads(self.rfile.read(taille))
                if chemin == "/api/garder":
                    self.json(garder(d["ref"], d["page"], d.get("id", ""), d.get("titre", ""), d.get("mot", "")))
                elif chemin == "/api/lu":
                    self.json(marquer_lu(d["id"], d["ref"], d["page"], d.get("mot", "")))
                elif chemin == "/api/lu/annuler":
                    self.json(annuler_lu(d["jeton"]))
                elif chemin == "/api/ecarter":
                    self.json(ecarter(d["id"], d["ref"], d["page"], bool(d.get("remettre"))))
                elif chemin == "/api/ecarter/vider":
                    self.json(tout_remettre())
                elif chemin == "/api/ecoutes/ajouter":
                    self.json(ajouter(d["lien"], d["film"], d.get("real", "")))
                elif chemin == "/api/ecoutes/retirer":
                    self.json(retirer(d["id"]))
                else:
                    self.json(annuler(d["ligne"], d.get("id", ""), d.get("titre", "")))
            except Refus as e:
                self.json({"erreur": str(e)})
            except OSError:
                self.json({"erreur": "Impossible d'écrire dans le coffre (fichier bloqué ?). Réessaie."})
            except (KeyError, ValueError, TypeError, AttributeError):
                self.envoyer(400, b"requete invalide", "text/plain")
        elif chemin == "/api/arreter":
            self.json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            self.envoyer(404, b"introuvable", "text/plain")


def deja_lance():
    try:
        with urllib.request.urlopen(ADRESSE + "api/stats", timeout=2) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        return e.code == 503      # lancé, mais sans index
    except OSError:
        return False


def main():
    ouvrir = "--sans-navigateur" not in sys.argv
    try:
        serveur = ThreadingHTTPServer(("127.0.0.1", PORT), Gestion)
    except OSError:
        if deja_lance() and ouvrir:
            webbrowser.open(ADRESSE)
        return
    if ouvrir:
        threading.Timer(0.5, webbrowser.open, (ADRESSE,)).start()
    serveur.serve_forever()


if __name__ == "__main__":
    main()
