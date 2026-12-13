"""Importe un export Letterboxd (lancé par « 3 - Importer Letterboxd »).

  python .outils/importer_letterboxd.py                     prend le dernier export letterboxd-… des Téléchargements
  python .outils/importer_letterboxd.py "C:/…/export.zip"   ce fichier (ou le dossier déjà dézippé)

Enchaîne fetch_meta.py (réalisateurs), import_letterboxd.py (fiches) et titres_films.py (titres français).
Une fiche qui existe déjà n'est jamais remplacée ; « À voir.md » est réécrit.
"""
import glob
import os
import subprocess
import sys
import zipfile

ICI = os.path.dirname(os.path.abspath(__file__))
COFFRE = os.path.dirname(ICI)
EXPORT = os.path.join(ICI, "export_letterboxd")      # gardé : les réalisateurs déjà trouvés ne sont pas redemandés
FICHIERS = ("watched.csv", "ratings.csv", "diary.csv", "reviews.csv", "watchlist.csv", "likes/films.csv")


def dernier_export():
    """Le ZIP, ou le dossier si le navigateur l'a déjà dézippé (Safari le fait tout seul)."""
    trouves = [c for d in ("Downloads", "Téléchargements") for c in glob.glob(os.path.join(os.path.expanduser("~"), d, "letterboxd-*"))
               if c.endswith(".zip") or os.path.exists(os.path.join(c, "watched.csv"))]
    return max(trouves, key=os.path.getmtime, default=None)


def lire_export(source):
    """{nom: contenu} des seuls fichiers utiles, pris dans un ZIP ou un dossier."""
    if os.path.isdir(source):
        chemins = {n: os.path.join(source, n) for n in FICHIERS}
        return {n: open(c, "rb").read() for n, c in chemins.items() if os.path.exists(c)}
    with zipfile.ZipFile(source) as z:
        noms = z.namelist()
        racine = min((n for n in noms if n.rsplit("/", 1)[-1] == "watched.csv"), key=len, default="watched.csv")[:-len("watched.csv")]
        return {n: z.read(racine + n) for n in FICHIERS if racine + n in noms}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    source = sys.argv[1] if len(sys.argv) > 1 else dernier_export()
    if not source:
        sys.exit("Aucun fichier letterboxd-….zip dans tes Téléchargements.\n" + (
                 "Fais glisser ton export sur « 3 - Importer Letterboxd.bat »." if sys.platform == "win32" else
                 "Relance « 3 - Importer Letterboxd.sh » en ajoutant ton export à la fin de la ligne (glisse-le dans le Terminal)."))
    print(f"Export : {source}", flush=True)
    try:
        contenu = lire_export(source)
    except (OSError, zipfile.BadZipFile) as e:
        sys.exit(f"Impossible de lire ce fichier : {e}")
    if "watched.csv" not in contenu:
        sys.exit("Ce n'est pas un export Letterboxd (il manque watched.csv).")
    for n in FICHIERS:
        chemin = os.path.join(EXPORT, n)
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        if n in contenu:
            with open(chemin, "wb") as f:
                f.write(contenu[n])
        elif os.path.exists(chemin):      # reste d'un import précédent
            os.remove(chemin)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    meta = os.path.join(EXPORT, "meta.json")
    for titre, commande in (("Réalisateurs (une seconde par film)", ["fetch_meta.py", EXPORT]),
                            ("Fiches", ["import_letterboxd.py", EXPORT, meta, COFFRE]),
                            ("Titres français", ["titres_films.py"])):
        print(f"\n== {titre}", flush=True)
        if subprocess.run([sys.executable, os.path.join(ICI, commande[0]), *commande[1:]], env=env, cwd=COFFRE).returncode:
            sys.exit("\nArrêté en route. Relance ce fichier : il reprend où il en était.")
    print("\nC'est fini. Recharge le site : tes films sont dans « Mes films ».")


if __name__ == "__main__":
    main()
