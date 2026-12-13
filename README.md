# Revues de cinéma

Un petit site, sur ton PC, pour chercher un film ou un cinéaste dans des archives de revues : *Cahiers du cinéma*, *Positif*, *Présence du cinéma*, *La Gazette du cinéma*, *Sight and Sound*, *Cinema Scope*.

On y trouve aussi les tops annuels des Cahiers, une page par cinéaste, des conférences et des ciné-clubs à écouter, et tes propres films si tu as un compte Letterboxd.

**Les revues ne sont pas fournies** : il faut avoir ses propres PDF. Tout reste sur ton PC.

## Quel ordinateur as-tu ?

- **Windows** : suis le tuto juste en dessous.
- **Mac** : [Tuto Mac](Tuto%20Mac.md)
- **Linux** : [Tuto Linux](Tuto%20Linux.md)

---

# Tuto Windows

Il n'y a aucune commande à taper.

## 1. Installer Python

Télécharge-le sur [python.org](https://www.python.org/downloads/) (version 3.11 ou plus).

**Important :** sur le premier écran, coche **« Add python.exe to PATH »** avant de cliquer sur Install.

## 2. Télécharger le site

1. En haut de cette page, clique sur le bouton vert **Code**, puis **Download ZIP**.
2. Fais un clic droit sur le ZIP, puis **Extraire tout**.
3. Mets le dossier là où tu veux le garder (par exemple dans Documents). Ne le déplace plus ensuite, sinon le raccourci ne marchera plus.

## 3. Installer le site

1. Ouvre le dossier et double-clique sur **`1 - Installer.bat`**.
   Si Windows affiche un avertissement bleu : « Informations complémentaires », puis « Exécuter quand même ».
2. Il demande où sont tes revues :
   - appuie juste sur **Entrée** pour utiliser `Documents\Revues de cinéma` ;
   - ou colle le chemin d'un autre dossier, par exemple `D:\Revues de cinéma` sur un disque dur externe.
3. Il crée les dossiers qui manquent, et le raccourci **Cahiers du cinéma** sur ton bureau.

## 4. Ranger les revues

Mets tes PDF dans le dossier choisi, **un sous-dossier par revue, avec exactement ces noms** :

```
Revues de cinéma
├── Cahiers du cinéma
│   ├── Cahiers du Cinéma - 550.pdf
│   └── Cahiers du Cinéma - 551.pdf
├── Positif
│   ├── Positif 400 - juin 1994.pdf
│   └── Positif 736.pdf
├── Présence du cinéma
│   └── Présence du cinéma 13 - Raoul Walsh.pdf
├── La Gazette du cinéma
│   └── Gazette du cinema 3.pdf
├── Sight and Sound
│   └── 2008
│       └── Sight & Sound February 2008.pdf
└── Cinema Scope
    └── Cinema Scope 74 - Spring 2018.pdf
```

- Tu n'as pas besoin de toutes les revues : laisse vides les dossiers de celles que tu n'as pas.
- Le site lit le numéro et la date dans le nom du fichier. Si tes PDF s'appellent autrement, ils seront quand même cherchables, mais sans numéro ni date.
- Seuls les PDF sont lus, pas les images ni les ZIP.

Ensuite, double-clique sur **`2 - Preparer les revues.bat`**. Il lit tous les PDF pour que la recherche marche.

À la fin, il propose de lire aussi les **pages scannées** (des images sans texte, fréquentes dans les vieux numéros). C'est long si tu as beaucoup de revues. Tu peux dire non et le faire plus tard, ou fermer la fenêtre en route : il reprendra où il en était.

**C'est prêt : ouvre le site avec le raccourci du bureau.**

Quand tu ajoutes des PDF, relance `2 - Preparer les revues.bat`. Il ne lit que les nouveaux.

## 5. Ajouter tes films Letterboxd (facultatif)

Cela remplit les onglets « Mes films » et « À lire » avec les films que tu as vus et ta watchlist.

1. Sur [letterboxd.com](https://letterboxd.com/settings/data/), connecte-toi, puis va dans **Settings → Data → Export your data**. Tu obtiens un fichier `letterboxd-….zip`. Laisse-le dans Téléchargements, sans le dézipper.
2. Double-clique sur **`3 - Importer Letterboxd.bat`**. Il trouve le ZIP tout seul. S'il ne le trouve pas, fais glisser le ZIP sur ce fichier.
3. Attends la fin : il faut compter au moins une ou deux secondes par film la première fois.
4. Recharge le site.

Pour mettre tes films à jour plus tard, refais un export et relance le même fichier. Tes fiches déjà créées ne sont pas modifiées ; seule la liste `À voir.md` est refaite.

Chaque film a sa fiche dans le dossier `Films`, où tu peux écrire ce que tu en as pensé, par exemple avec [Obsidian](https://obsidian.md).

---

# En cas de souci

| Problème | Solution |
|---|---|
| « Il faut Python 3.11 ou plus » | Réinstalle Python en cochant « Add python.exe to PATH ». |
| « Il manque les revues » | Lance `2 - Preparer les revues.bat`. Si le dossier affiché n'est pas le bon, relance `1 - Installer.bat`. |
| Une revue n'apparaît pas | Vérifie que le nom de son dossier est exactement celui du tuto, accents compris. |
| Un film ne sort pas | Le texte des vieux numéros est lu automatiquement, donc imparfait. Essaie le titre original, ou le nom du cinéaste. |
| Le site ne s'ouvre pas | Le port 8790 est peut-être pris. Dans le dossier `.outils`, ouvre (ou crée) `reglages.json` et mets-y `"port": 8791`, par exemple : `{"port": 8791}`. |

# Mettre à jour le site

Télécharge le nouveau ZIP et copie son contenu par-dessus ton dossier. Tes films, tes réglages et tes revues ne bougent pas.
