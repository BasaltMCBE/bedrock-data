#!/usr/bin/env bash
# Range une version : versions/<version>/ avec la palette, les paquets capturés publiables et
# manifest.json ; met à jour latest.txt.
#   assemble.sh <version BDS> <dossier de travail> <code de gen-palette> <étiquette bedrock-samples>
set -euo pipefail
VERSION="$1"; WORK="$2"; PALETTE_CODE="$3"; SAMPLES="$4"
DEST="versions/$VERSION"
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
cat > "$DEST/manifest.json" <<JSON
{
  "bds": "$VERSION",
  "protocol": "${PROTOCOL}",
  "bedrock_samples": "$SAMPLES",
  "palette": "$PALETTE",
  "packets": $COUNT,
  "files": [$FILES],
  "generated": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
JSON
cp "$WORK/report.txt" "$DEST/report.txt" 2>/dev/null || true
echo "$VERSION" > latest.txt
# Index pour Basalt : la dernière version et, pour chaque protocole, sa version la plus récente
python3 - <<'PY'
import json, os
versions = {}
for v in os.listdir("versions"):
    try:
        m = json.load(open(os.path.join("versions", v, "manifest.json")))
    except Exception:
        continue
    if m.get("protocol") and m.get("packets", 0) > 0:
        versions[v] = m
key = lambda v: [int(x) for x in v.split(".")]
protocols = {}
for v in sorted(versions, key=key):
    protocols[versions[v]["protocol"]] = v
latest = max(versions, key=key) if versions else None
json.dump({"latest": latest, "protocols": protocols}, open("index.json", "w"), indent=2)
PY
echo "Version $VERSION rangée : protocole ${PROTOCOL:-?}, palette $PALETTE, $COUNT paquets"
