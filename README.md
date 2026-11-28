# bedrock-data

Données de Minecraft Bedrock pour [Basalt](https://github.com/BasaltMCBE/basalt), mises à jour
toutes seules : chaque heure, une tâche GitHub regarde si Mojang a publié une nouvelle version
du serveur officiel (Bedrock Dedicated Server). Si oui, elle produit ses données et les range
dans `versions/<version>/`.

## Contenu d'une version

| Fichier | D'où il vient |
|---|---|
| `block_palette.nbt` | Produit par `basalt gen-palette` à partir de la liste des blocs que Mojang publie dans [bedrock-samples](https://github.com/Mojang/bedrock-samples) (`metadata/vanilladata_modules/mojang-blocks.json`). Identifiants calculés comme le jeu (FNV-1a). |
| `packets/` | Paquets envoyés par le serveur officiel à un joueur qui entre (objets, recettes, inventaire créatif, biomes, entités…), relevés par `basalt capture` avec un joueur fabriqué. |
| `manifest.json` | Version du serveur, protocole, version de bedrock-samples utilisée, état de la palette (`ok`, `a-verifier`), nombre de paquets. |
| `report.txt` | Rapport de `gen-palette` : blocs nouveaux, blocs gardés, états à vérifier. |

`latest.txt` donne la dernière version rangée ; `index.json`, la dernière version et, pour
chaque protocole, la version la plus récente qui a des paquets (c'est ce que lit Basalt). Le
manifeste liste les fichiers de `packets/` (`files`).

**`palette: a-verifier`** : un bloc nouveau a un état dont toutes les valeurs de la liste de
Mojang ont été prises. Cette liste est parfois plus large que ce que le bloc accepte (l'âge va
de 0 à 15 pour tous, la verrue du Nether n'en a que 4) : le rapport dit lesquels vérifier.

## Ce qui n'est jamais publié ici

Aucun fichier de Mojang tel quel : ni les plans des structures, ni les règles d'apparition, ni
les textures (Basalt les fait télécharger à chacun avec le serveur officiel). Les paquets qui
portent le skin du joueur de capture (liste des joueurs, apparition d'un joueur) ne sont pas
gardés.

## Lancer la tâche à la main

Onglet **Actions** > « Données du jeu » > **Run workflow** (case *force* pour refaire la
dernière version).

Si le secret `BASALT_TOKEN` existe (jeton GitHub avec le droit d'ouvrir des tickets sur
`BasaltMCBE/basalt`), chaque nouvelle version ouvre un ticket sur Basalt avec le résumé.

GitHub suspend les tâches planifiées d'un dépôt public sans activité pendant 60 jours :
chaque nouvelle version ajoute un commit, mais si Mojang ne publie rien pendant deux mois,
il faudra réactiver la tâche dans l'onglet Actions.

## Licences

Les scripts de ce dépôt sont sous licence MIT. Les données sont tirées de Minecraft Bedrock
(Mojang), comme celles de [BedrockData](https://github.com/pmmp/BedrockData) ; Minecraft
est une marque de Mojang. En téléchargeant le serveur officiel, la tâche accepte le
[CLUF de Minecraft](https://www.minecraft.net/eula).
