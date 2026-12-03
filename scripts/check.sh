#!/usr/bin/env bash
# Dernière version du serveur officiel (BDS Linux), d'après l'adresse de téléchargement que
# publie Mojang. CHANNEL=stable (par défaut) ou preview (préversions).
# Écrit version=, url= et channel= dans $GITHUB_OUTPUT (ou les affiche), et new=true si ce
# dépôt n'a pas encore cette version (ou si FORCE=true).
set -euo pipefail
CHANNEL="${CHANNEL:-stable}"
case "$CHANNEL" in
    stable) TYPE=serverBedrockLinux ;;
    preview) TYPE=serverBedrockPreviewLinux ;;
    *) echo "CHANNEL inconnu : $CHANNEL (stable ou preview)" >&2; exit 2 ;;
esac
LINKS=$(curl -sSfL --proto '=https' -A "Mozilla/5.0" "https://net-secondary.web.minecraft-services.net/api/v1.0/download/links")
URL=$(printf '%s' "$LINKS" | tr '{}' '\n\n' | grep "\"$TYPE\"" | sed -n 's/.*"downloadUrl" *: *"\([^"]*\)".*/\1/p' | head -n 1)
OUT=${GITHUB_OUTPUT:-/dev/stdout}
case "$URL" in
    https://www.minecraft.net/* | https://minecraft.net/*) ;;
    *)
        # (pas de préversion en cours : rien à faire, ce n'est pas une erreur)
        if [ "$CHANNEL" = preview ]; then
            echo "Pas de préversion du serveur officiel en ce moment"
            { echo "new=false"; echo "channel=$CHANNEL"; } >> "$OUT"
            exit 0
        fi
        echo "Adresse du serveur officiel introuvable" >&2; exit 1 ;;
esac
VERSION=$(basename "$URL" .zip | sed 's/^bedrock-server-//')
if ! printf '%s' "$VERSION" | grep -Eq '^[0-9]+(\.[0-9]+){2,3}$'; then
    echo "Version illisible : $VERSION" >&2; exit 1
fi
NEW=true
if [ -d "versions/$VERSION" ] && [ "${FORCE:-false}" != "true" ]; then NEW=false; fi
{ echo "version=$VERSION"; echo "url=$URL"; echo "new=$NEW"; echo "channel=$CHANNEL"; } >> "$OUT"
echo "Serveur officiel ($CHANNEL) : $VERSION (nouveau : $NEW)"
