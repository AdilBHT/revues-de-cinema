# Revues de cinéma

Un petit site, sur ton PC, pour chercher un film ou un cinéaste dans des archives de revues de cinéma : *Cahiers du cinéma*, *Positif*, *Présence du cinéma*, *La Gazette du cinéma*, *Sight and Sound*, *Cinema Scope*.

On y trouve aussi les tops annuels des Cahiers, une page par cinéaste, et une liste de conférences et de ciné-clubs à écouter.

**Les revues ne sont pas fournies.** Ce dépôt ne contient que le code : il faut avoir ses propres PDF. Tout reste sur ton PC, rien n'est envoyé en ligne.

## Installer (Windows)

1. Installe [Python](https://www.python.org/downloads/) 3.11 ou plus, en cochant « Add python.exe to PATH ».
2. Sur cette page, clique sur **Code → Download ZIP**, puis dézippe le dossier où tu veux le garder.
3. Double-clique sur `Installer.bat`. Il demande où sont tes revues et crée le raccourci « Cahiers du cinéma » sur le bureau.
4. Range tes PDF dans les sous-dossiers créés, un par revue (voir plus bas).
5. Dans le dossier du site, clique dans la barre d'adresse, tape `cmd`, valide, puis lance :

   ```
   python .outils/cahiers_index.py
   ```

   C'est ce qui rend les revues cherchables. Il faut le relancer quand tu ajoutes des numéros : seuls les nouveaux sont lus.
6. Ouvre le site avec le raccourci du bureau.

### Si tes PDF sont des scans sans texte

Lance ceci **avant** l'étape 5. Windows lit alors le texte des pages. C'est long pour une grosse collection, mais tu peux l'arrêter et le relancer : il reprend où il en était.

```
python .outils/revues_scans.py
```

## Comment nommer les PDF

Le numéro et la date sont lus dans le nom du fichier.

| Dossier | Exemple de nom |
|---|---|
| `Cahiers du cinéma` | `Cahiers du Cinéma - 550.pdf` |
| `Positif` | `Positif 400 - juin 1994.pdf` ou `Positif 736.pdf` |
| `Présence du cinéma` | `Présence du cinéma 13 - Raoul Walsh.pdf` |
| `La Gazette du cinéma` | `Gazette du cinema 3.pdf` |
| `Sight and Sound` | `2008/Sight & Sound February 2008.pdf` (un dossier par année) |
| `Cinema Scope` | `Cinema Scope 74 - Spring 2018.pdf` |

Un nom mal compris n'empêche rien : le PDF est cherchable, mais sans numéro ni date. Pour vérifier (sauf les Cahiers) : `python .outils/revues.py`.

## Ajouter tes films (facultatif)

Les onglets « Mes films » et « À lire » se remplissent avec tes films. Sans eux, la recherche, les tops et « À écouter » marchent quand même.

**Depuis Letterboxd.** Sur Letterboxd : Settings → Data → Export your data. Dézippe l'export, puis (en remplaçant `C:\mon-export` par son dossier) :

```
python .outils/fetch_meta.py "C:\mon-export"
python .outils/import_letterboxd.py "C:\mon-export" "C:\mon-export\meta.json" .
python .outils/titres_films.py
```

Cela crée une fiche par film dans `Films`, et ta watchlist dans `À voir.md`. Une fiche qui existe déjà n'est jamais remplacée, mais `À voir.md` est réécrit à chaque import.

**À la main.** Copie `Modeles/Film.md` dans `Films/<Titre du film>.md` et remplis le haut.

Le dossier s'ouvre aussi dans [Obsidian](https://obsidian.md), pour relire et compléter tes fiches.

## Mettre à jour le site

Télécharge le nouveau ZIP et copie son contenu par-dessus ton dossier. Tes fiches, tes réglages et tes revues ne sont pas dans le ZIP : ils ne bougent pas.

## En cas de souci

- **« Il manque les revues »** : l'étape 5 n'a pas été faite, ou le dossier n'est pas le bon. Relance `Installer.bat` pour en choisir un autre.
- **Le site ne s'ouvre pas** : le port 8790 est peut-être pris par un autre programme. Crée `.outils/reglages.json` avec `{"port": 8791}`, ou ajoute `"port": 8791` s'il existe déjà.
- **Un film ne sort pas** : le texte des vieux numéros est lu automatiquement, donc imparfait. Essaie le titre original, ou seulement le nom du cinéaste.
