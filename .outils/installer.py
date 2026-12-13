"""Prépare le site sur un nouvel ordinateur (lancé par « 1 - Installer »).

  python .outils/installer.py                      demande où sont les revues, puis crée le raccourci
  python .outils/installer.py "D:/Mes revues"      sans poser la question
  python .outils/installer.py --sans-raccourci     sans créer de raccourci
"""
import json
import os
import shlex
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from revues import DOSSIER, REGLAGES, REVUES  # noqa: E402


def raccourci_mac(dossier=""):
    """Petit fichier à double-cliquer sur le bureau : il lance le site sans garder le Terminal occupé."""
    chemin = os.path.join(dossier or os.path.join(os.path.expanduser("~"), "Desktop"), "Cahiers du cinéma.command")
    try:
        import certifi
        certificats = f"export SSL_CERT_FILE={shlex.quote(certifi.where())}\n"
    except ImportError:
        certificats = ""
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"#!/bin/bash\ncd {shlex.quote(os.path.dirname(ICI))} || exit 1\n{certificats}"
                f"nohup {shlex.quote(sys.executable)} .outils/cahiers_site.py >/dev/null 2>&1 &\n"
                'echo "Le site s\'ouvre dans ton navigateur. Tu peux fermer cette fenêtre."\n')
    os.chmod(chemin, 0o755)
    return "Raccourci « Cahiers du cinéma » créé sur le bureau."


def raccourci_linux(dossier=""):
    """Entrée « Cahiers du cinéma » dans le menu des applications."""
    dossier = dossier or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share"), "applications")
    os.makedirs(dossier, exist_ok=True)

    def cite(s):      # règles des fichiers .desktop
        for c in '\\"`$':
            s = s.replace(c, "\\" + c)
        return '"' + s.replace("\\", "\\\\").replace("%", "%%") + '"'
    chemin = os.path.join(dossier, "cahiers-du-cinema.desktop")
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write("[Desktop Entry]\nType=Application\nName=Cahiers du cinéma\nComment=Chercher dans les revues de cinéma\n"
                f"Exec={cite(sys.executable)} {cite(os.path.join(ICI, 'cahiers_site.py'))}\n"
                f"Icon={os.path.join(ICI, 'cahiers_site', 'cahiers.png')}\nTerminal=false\nCategories=Education;\n")
    os.chmod(chemin, 0o755)
    return "« Cahiers du cinéma » ajouté au menu des applications."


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
        dossier = input("> ").strip()
        if sys.platform == "win32":
            dossier = dossier.strip('"')
        elif not os.path.isdir(dossier):      # dossier glissé dans le Terminal : « /Volumes/Mes\\ revues »
            try:
                dossier = " ".join(shlex.split(dossier))
            except ValueError:
                pass
        dossier = dossier or DOSSIER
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
        if sys.platform == "win32":
            print({0: "Raccourci « Cahiers du cinéma » créé sur le bureau.",
                   3: "Un raccourci « Cahiers du cinéma » est déjà sur le bureau : il n'a pas été changé."}
                  .get(raccourci(), "Le raccourci n'a pas pu être créé. Pour lancer le site : pythonw .outils/cahiers_site.py"))
        else:
            print(raccourci_mac() if sys.platform == "darwin" else raccourci_linux())
    print("\nEnsuite : range tes PDF dans ces dossiers, puis lance « 2 - Preparer les revues ».")


if __name__ == "__main__":
    main()
