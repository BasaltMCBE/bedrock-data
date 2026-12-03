#!/usr/bin/env bash
# Liste des blocs de Mojang (bedrock-samples) pour une version du serveur officiel.
#   samples.sh <version BDS> <stable|preview>
# Écrit tag= et ready= dans $GITHUB_OUTPUT (ou les affiche) et mojang-blocks.json dans le
# dossier courant. ready=false : bedrock-samples n'a pas encore cette version (nouvel essai à
# l'heure suivante, plutôt qu'une palette sans les nouveaux blocs).
set -euo pipefail
BDS="$1"; CHANNEL="${2:-stable}"
OUT=${GITHUB_OUTPUT:-/dev/stdout}
if [ "$CHANNEL" = preview ]; then
    # Préversions : publiées comme « prerelease », étiquette en -preview (la plus récente d'abord)
    TAG=$(gh api "repos/Mojang/bedrock-samples/releases?per_page=30" --jq '[.[] | select(.prerelease or (.tag_name | test("preview")))][0].tag_name // empty')
else
    TAG=$(gh api repos/Mojang/bedrock-samples/releases/latest --jq .tag_name)
fi
[ -n "$TAG" ] || { echo "Aucune version de bedrock-samples ($CHANNEL)" >&2; echo "ready=false" >> "$OUT"; exit 0; }
echo "tag=$TAG" >> "$OUT"
key() { echo "$1" | sed 's/^v//; s/-.*//' | awk -F. '{ printf "%d %d %d", $1, $2, int($3 / 10) }'; }
read -r S1 S2 S3 <<< "$(key "$TAG")"; read -r B1 B2 B3 <<< "$(key "$BDS")"
if [ "$S1" -lt "$B1" ] || { [ "$S1" -eq "$B1" ] && { [ "$S2" -lt "$B2" ] || { [ "$S2" -eq "$B2" ] && [ "$S3" -lt "$B3" ]; }; }; }; then
    echo "bedrock-samples ($TAG) n'a pas encore la version $BDS : nouvel essai à l'heure suivante"
    echo "ready=false" >> "$OUT"
    exit 0
fi
FILE=metadata/vanilladata_modules/mojang-blocks.json
if ! curl -sSfL -o mojang-blocks.json "https://raw.githubusercontent.com/Mojang/bedrock-samples/$TAG/$FILE"; then
    gh release download "$TAG" -R Mojang/bedrock-samples -p '*-full.zip' -O samples.zip
    unzip -p samples.zip "$FILE" > mojang-blocks.json
    rm -f samples.zip
fi
test -s mojang-blocks.json
echo "ready=true" >> "$OUT"
