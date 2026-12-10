#!/usr/bin/env bash
# Range une version : versions/<version>/ avec la palette, les paquets capturés publiables, les
# fichiers de données tirés de ces paquets (data/) et manifest.json ; met à jour latest.txt
# (versions stables), index.json et VERSIONS.md.
#   assemble.sh <version BDS> <dossier de travail> <code de gen-palette> <étiquette bedrock-samples> [stable|preview] [data/ de Basalt]
set -euo pipefail
VERSION="$1"; WORK="$2"; PALETTE_CODE="$3"; SAMPLES="$4"; CHANNEL="${5:-stable}"; BASALT_DATA="${6:-basalt/data}"
DEST="versions/$VERSION"
# Version précédente (la plus récente déjà rangée qui a des données), pour les propriétés des
# blocs et pour ce qui ne pourrait pas être tiré des paquets
PREVIOUS=$(python3 "$(dirname "$0")/previous.py" "$VERSION" data "$BASALT_DATA")
rm -rf "$DEST"; mkdir -p "$DEST/packets"
cp "$WORK/block_palette.nbt" "$DEST/block_palette.nbt"
PROTOCOL=""
PACKETS_DIR=$(find "$WORK/data" -mindepth 2 -maxdepth 2 -type d -name packets | head -n 1 || true)
if [ -n "$PACKETS_DIR" ]; then
    PROTOCOL=$(basename "$(dirname "$PACKETS_DIR")")
    # (la liste des joueurs et l'apparition d'un joueur portent le skin de la capture : jamais publiées)
    find "$PACKETS_DIR" -maxdepth 1 -type f ! -name 'player_list*' ! -name 'add_player*' -exec cp {} "$DEST/packets/" \;
fi
COUNT=$(find "$DEST/packets" -type f | wc -l)
FILES=$(find "$DEST/packets" -type f -printf '"%f",' | sed 's/,$//')
case "$PALETTE_CODE" in
    0) PALETTE="ok" ;;
    3) PALETTE="a-verifier" ;;
    *) PALETTE="echec" ;;
esac
# Fichiers de données (objets, recettes, entités, biomes, blocs) tirés des paquets
DATA="absent"
DATA_FILES=""
if [ -f "$DEST/packets/item_registry.bin" ]; then
    set +e
    python3 "$(dirname "$0")/derive.py" "$DEST/packets" "$DEST/block_palette.nbt" "$DEST/data" --previous "$PREVIOUS" --protocol "$PROTOCOL"
    DERIVE=$?
    set -e
    case "$DERIVE" in
        0) DATA="ok" ;;
        3) DATA="a-verifier" ;;
        *) DATA="echec"; rm -rf "$DEST/data" ;;
    esac
    if [ -d "$DEST/data" ]; then
        DATA_FILES=$(find "$DEST/data" -type f ! -name derive.txt -printf '"%f",' | sort | sed 's/,$//')
    fi
fi
cat > "$DEST/manifest.json" <<JSON
{
  "bds": "$VERSION",
  "channel": "$CHANNEL",
  "protocol": "${PROTOCOL}",
  "bedrock_samples": "$SAMPLES",
  "palette": "$PALETTE",
  "data": "$DATA",
  "packets": $COUNT,
  "files": [$FILES],
  "data_files": [$DATA_FILES],
  "generated": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
JSON
cp "$WORK/report.txt" "$DEST/report.txt" 2>/dev/null || true
cp "$WORK/packets-check.txt" "$DEST/packets-check.txt" 2>/dev/null || true
if [ "$CHANNEL" = stable ]; then echo "$VERSION" > latest.txt; fi
python3 "$(dirname "$0")/index.py"
echo "Version $VERSION ($CHANNEL) rangée : protocole ${PROTOCOL:-?}, palette $PALETTE, données $DATA, $COUNT paquets"
