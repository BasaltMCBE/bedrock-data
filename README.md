# bedrock-data

Données de Minecraft Bedrock pour [Basalt](https://github.com/BasaltMCBE/basalt), mises à jour
toutes seules : chaque heure, une tâche GitHub regarde si Mojang a publié une nouvelle version
du serveur officiel (Bedrock Dedicated Server), stable ou préversion. Si oui, elle produit ses
données et les range dans `versions/<version>/`. [VERSIONS.md](VERSIONS.md) liste les versions
rangées.

## Contenu d'une version

| Fichier | D'où il vient |
|---|---|
| `block_palette.nbt` | Produit par `basalt gen-palette` à partir de la liste des blocs que Mojang publie dans [bedrock-samples](https://github.com/Mojang/bedrock-samples) (`metadata/vanilladata_modules/mojang-blocks.json`). Identifiants calculés comme le jeu (FNV-1a). |
| `packets/` | Paquets envoyés par le serveur officiel à un joueur qui entre (objets, recettes, inventaire créatif, biomes, entités…), relevés par `basalt capture` avec un joueur fabriqué. |
| `data/` | Les fichiers de `data/` de Basalt, tirés des paquets par `scripts/derive.py` : `item_palette.json` et `item_components.nbt` (liste des objets), `recipes.json` (recettes et alambic), `entity_identifiers.nbt` (entités), `biome_definitions.nbt` (biomes et étiquettes), `block_id_to_item_id_map.json` (bloc → objet), `block_properties_table.json` (dureté, résistance, lumière…). `derive.txt` : le rapport. |
| `manifest.json` | Version du serveur, canal (`stable`, `preview`), protocole, version de bedrock-samples utilisée, état de la palette et des données (`ok`, `a-verifier`), paquets (`files`) et fichiers de données (`data_files`). |
| `report.txt` | Rapport de `gen-palette` : blocs nouveaux, blocs gardés, états à vérifier. |
| `packets-check.txt` | Résultat de `basalt check-packets` : les paquets que Basalt écrit lui-même (liste des commandes, sons, téléportation) ont-ils gardé leur disposition ? `!!` : à décrire dans `versions.rs` de Basalt (voir [MISE-A-JOUR.md](https://github.com/BasaltMCBE/basalt/blob/dev/docs/MISE-A-JOUR.md)). |

`latest.txt` donne la dernière version stable rangée. `index.json` (c'est ce que lit Basalt)
donne la dernière version stable (`latest`) et la dernière préversion (`latest_preview`), et
pour chaque protocole : la version la plus récente qui a des paquets (`protocols`), celle qui a
des fichiers de données (`data`), son nom affiché (`names`) ; `previews` liste les protocoles
qui ne sont connus que par une préversion. Une version stable l'emporte sur une préversion du
même protocole.

**`data: a-verifier`** : les propriétés d'un bloc nouveau (dureté, résistance, lumière…) ne
sont pas dans les paquets : elles sont prises sur un bloc connu de la même famille (même fin de
nom : `_planks`, `_door`…), et `derive.txt` les liste. Les biomes sont retrouvés d'après la
forme de leur en-tête ; si ce n'est pas possible, le fichier de la version précédente est
gardé et le rapport le dit.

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
dernière version ; *basalt_ref* : branche de Basalt dont les outils sont compilés, `main` par
défaut).

Pour refaire les fichiers de données d'une version déjà rangée, sans le serveur officiel :

```sh
python3 scripts/derive.py versions/<v>/packets versions/<v>/block_palette.nbt versions/<v>/data --previous <data/ de Basalt> --protocol <protocole>
python3 scripts/index.py
```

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
