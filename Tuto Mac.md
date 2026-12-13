# Tuto Mac

[← Retour à la page principale](README.md)

Les trois fichiers à lancer sont dans le dossier **`Mac et Linux`**. Ils s'ouvrent dans le Terminal, sans rien connaître aux commandes.

## 1. Installer Python

Télécharge-le sur [python.org](https://www.python.org/downloads/macos/) (version 3.11 ou plus), ouvre le fichier `.pkg` et suis les étapes. Le Python déjà présent sur certains Mac est trop ancien.

## 2. Télécharger le site

1. Sur la page principale, clique sur le bouton vert **Code**, puis **Download ZIP**.
2. Si Safari ne l'a pas déjà fait, double-clique sur le ZIP pour l'ouvrir. Mets le dossier là où tu veux le garder (par exemple dans Documents). Ne le déplace plus ensuite.

## 3. Installer le site

1. Ouvre l'application **Terminal** (Cmd + Espace, puis tape « Terminal »).
2. Tape `bash` puis **un espace**.
3. Fais glisser le fichier **`1 - Installer.sh`** depuis le Finder jusque dans la fenêtre du Terminal. Son chemin s'écrit tout seul.
4. Appuie sur **Entrée**.

Ne double-clique pas sur le fichier : macOS l'ouvrirait dans un éditeur de texte ou le bloquerait.

Si le Mac demande à laisser le Terminal accéder à tes Documents ou à ton Bureau, accepte.

Il demande ensuite où sont tes revues :

- appuie juste sur **Entrée** pour utiliser le dossier `Documents/Revues de cinéma` ;
- ou tape le chemin d'un autre dossier, par exemple sur un disque dur externe.

Il crée les dossiers qui manquent. Il crée aussi le fichier **Cahiers du cinéma** sur ton bureau : double-clique dessus pour ouvrir le site. Une petite fenêtre du Terminal s'affiche, tu peux la fermer.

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

Ensuite, lance **`2 - Preparer les revues.sh`** de la même façon que le premier fichier. Il lit tous les PDF pour que la recherche marche.

À la fin, il propose de lire aussi les **pages scannées** (des images sans texte, fréquentes dans les vieux numéros). C'est long : compte environ 2 000 pages par heure sur un ordinateur récent. Tape `n` pour le faire plus tard, ou `o` pour commencer : tu peux arrêter avec **Ctrl+C**, il reprendra où il en était. La première fois, il télécharge 5 Mo de fichiers de langue.

**C'est prêt : ouvre le site avec « Cahiers du cinéma ».**

Quand tu ajoutes des PDF, relance `2 - Preparer les revues.sh`. Il ne lit que les nouveaux.

## 5. Ajouter tes films Letterboxd (facultatif)

Cela remplit les onglets « Mes films » et « À lire » avec les films que tu as vus et ta watchlist.

1. Sur [letterboxd.com](https://letterboxd.com/settings/data/), connecte-toi, puis va dans **Settings → Data → Export your data**. Tu obtiens un fichier `letterboxd-….zip` (ou un dossier, si Safari l'a dézippé). Laisse-le dans Téléchargements.
2. Lance **`3 - Importer Letterboxd.sh`** de la même façon. Il trouve l'export tout seul. Sinon, avant d'appuyer sur Entrée, fais aussi glisser l'export dans le Terminal, à la fin de la ligne.
3. Attends la fin : il faut compter au moins une ou deux secondes par film la première fois.
4. Recharge le site.

Pour mettre tes films à jour plus tard, refais un export et relance le même fichier. Tes fiches déjà créées ne sont pas modifiées ; seule la liste `À voir.md` est refaite.

# En cas de souci

| Problème | Solution |
|---|---|
| « Il faut Python 3.11 ou plus » | Installe Python depuis python.org (étape 1), ferme le Terminal, rouvre-le et recommence. |
| « Operation not permitted » | Réglages Système → Confidentialité et sécurité → Fichiers et dossiers : autorise le Terminal. Pour un disque externe, autorise aussi « Volumes amovibles ». |
| « Il manque les revues » | Lance `2 - Preparer les revues.sh`. Si le dossier affiché n'est pas le bon, relance `1 - Installer.sh`. |
| Une revue n'apparaît pas | Vérifie que le nom de son dossier est exactement celui du tuto, accents et majuscules compris. |
| Le site ne s'ouvre pas | Le port 8790 est peut-être pris. Dans le dossier caché `.outils`, ouvre (ou crée) `reglages.json` et mets-y `"port": 8791`, par exemple : `{"port": 8791}`. |

# Mettre à jour le site

Télécharge le nouveau ZIP et copie son contenu par-dessus ton dossier, en choisissant de fusionner (pas de remplacer le dossier entier). Tes films, tes réglages et tes revues ne bougent pas.
