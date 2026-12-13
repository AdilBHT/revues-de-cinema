"""Prépare le site sur un nouveau PC (lancé par « 1 - Installer.bat »).

  python .outils/installer.py                      demande où sont les revues, puis crée le raccourci du bureau
  python .outils/installer.py "D:/Mes revues"      sans poser la question
  python .outils/installer.py --sans-raccourci     ne touche pas au bureau
"""
import json
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from revues import DOSSIER, REGLAGES, REVUES  # noqa: E402


def raccourci(dossier=""):
    """Raccourci « Cahiers du cinéma » sur le bureau (ou dans un autre dossier). Un raccourci déjà là est gardé."""
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    commande = """
$ErrorActionPreference = 'Stop'
$bureau = if ($env:CINE_BUREAU) { $env:CINE_BUREAU } else { [Environment]::GetFolderPath('Desktop') }
$chemin = Join-Path $bureau $env:CINE_NOM
if (Test-Path -LiteralPath $chemin) { exit 3 }
$r = (New-Object -ComObject WScript.Shell).CreateShortcut($chemin)
$r.TargetPath = $env:CINE_PYTHON
$r.Arguments = '"' + $env:CINE_SITE + '"'
$r.WorkingDirectory = $env:CINE_DOSSIER
$r.IconLocation = $env:CINE_ICONE
$r.Save()
"""
    env = dict(os.environ, CINE_BUREAU=dossier, CINE_NOM="Cahiers du cinéma.lnk",
               CINE_PYTHON=pythonw if os.path.exists(pythonw) else sys.executable,
               CINE_SITE=os.path.join(ICI, "cahiers_site.py"), CINE_DOSSIER=os.path.dirname(ICI),
               CINE_ICONE=os.path.join(ICI, "cahiers_site", "cahiers.ico") + ",0")
    return subprocess.run(["powershell", "-NoProfile", "-Command", commande], env=env).returncode


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    noms = [a for a in sys.argv[1:] if not a.startswith("--")]
    if noms:
        dossier = noms[0]
    else:
        print(f"Où sont (ou seront) tes PDF de revues ?\nEntrée pour garder : {DOSSIER}")
        dossier = input("> ").strip().strip('"') or DOSSIER
    dossier = os.path.abspath(os.path.expanduser(dossier))
    for r in REVUES.values():
        os.makedirs(os.path.join(dossier, r["dossier"]), exist_ok=True)
    if dossier != DOSSIER:
        reglages = {}
        if os.path.exists(REGLAGES):
            with open(REGLAGES, encoding="utf-8-sig") as f:
                reglages = json.load(f)
        with open(REGLAGES, "w", encoding="utf-8") as f:
            json.dump(dict(reglages, revues=dossier), f, ensure_ascii=False, indent=1)
    print(f"\nDossier des revues : {dossier}")
    print("Il contient un sous-dossier par revue : " + ", ".join(r["dossier"] for r in REVUES.values()))
    if "--sans-raccourci" not in sys.argv:
        print({0: "Raccourci « Cahiers du cinéma » créé sur le bureau.",
               3: "Un raccourci « Cahiers du cinéma » est déjà sur le bureau : il n'a pas été changé."}
              .get(raccourci(), "Le raccourci n'a pas pu être créé. Pour lancer le site : pythonw .outils/cahiers_site.py"))
    print("\nEnsuite : range tes PDF dans ces dossiers, puis double-clique sur « 2 - Preparer les revues.bat ».")


if __name__ == "__main__":
    main()
