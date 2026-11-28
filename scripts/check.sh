#!/usr/bin/env bash
# Dernière version du serveur officiel (BDS Linux), d'après l'adresse de téléchargement que
# publie Mojang. Écrit version= et url= dans $GITHUB_OUTPUT (ou les affiche), et new=true si
# ce dépôt n'a pas encore cette version (ou si FORCE=true).
set -euo pipefail
LINKS=$(curl -sSfL --proto '=https' -A "Mozilla/5.0" "https://net-secondary.web.minecraft-services.net/api/v1.0/download/links")
URL=$(printf '%s' "$LINKS" | tr '{}' '\n\n' | grep '"serverBedrockLinux"' | sed -n 's/.*"downloadUrl" *: *"\([^"]*\)".*/\1/p' | head -n 1)
case "$URL" in
    https://www.minecraft.net/* | https://minecraft.net/*) ;;
    *) echo "Adresse du serveur officiel introuvable" >&2; exit 1 ;;
esac
VERSION=$(basename "$URL" .zip | sed 's/^bedrock-server-//')
if ! printf '%s' "$VERSION" | grep -Eq '^[0-9]+(\.[0-9]+){2,3}$'; then
    echo "Version illisible : $VERSION" >&2; exit 1
fi
NEW=true
if [ -d "versions/$VERSION" ] && [ "${FORCE:-false}" != "true" ]; then NEW=false; fi
OUT=${GITHUB_OUTPUT:-/dev/stdout}
{ echo "version=$VERSION"; echo "url=$URL"; echo "new=$NEW"; } >> "$OUT"
echo "Serveur officiel : $VERSION (nouveau : $NEW)"
