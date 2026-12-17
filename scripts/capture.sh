#!/usr/bin/env bash
# Capture des paquets auprès du serveur officiel, sans personne au clavier.
#   capture.sh <dossier du BDS> <programme basalt> <dossier de travail> <version du jeu>
# Le BDS est réglé pour la capture (online-mode=false ; RakNet jusqu'à la 1.26, NetherNet par
# signalisation locale ensuite), lancé avec une console dont
# ce script tape les commandes que l'outil demande ; l'outil écrit dans
# <travail>/data/<protocole>/packets/.
set -euo pipefail
BDS=$(realpath "$1"); BASALT=$(realpath "$2"); WORK=$(realpath -m "$3"); GAME="$4"
mkdir -p "$WORK/data" "$WORK/logs"
cd "$BDS"
set_prop() { if grep -q "^$1=" server.properties; then sed -i "s|^$1=.*|$1=$2|" server.properties; else echo "$1=$2" >> server.properties; fi; }
set_prop online-mode false
# (sans authentification, le serveur refuse de démarrer avec une liste blanche)
set_prop allow-list false
set_prop white-list false
# Jusqu'à la 1.26, le réglage « transport » existe et RakNet est demandé. En 1.27 il a disparu
# du fichier : NetherNet par signalisation locale (GET/POST /v1/join sur le port TCP) est le
# seul accès sans compte, et transport=raknet y coupe toute écoute.
if grep -q '^transport=' server.properties; then set_prop transport raknet; fi
set_prop server-port 19132
# La préversion 1.27.0.22 met compression-algorithm=zstd par défaut ; l'outil de capture ne lit
# que zlib (ou rien) : sans ce réglage, il s'arrête dès NetworkSettings.
set_prop compression-algorithm zlib
set_prop level-type FLAT
set_prop gamemode creative
set_prop allow-cheats true
set_prop default-player-permission-level operator
set_prop content-log-file-enabled false
rm -rf worlds
mkfifo console.in
# (la console reste ouverte tant que ce descripteur l'est)
exec 3<>console.in
LD_LIBRARY_PATH=. ./bedrock_server < console.in > bds.log 2>&1 &
BDS_PID=$!
cleanup() { echo stop >&3 2>/dev/null || true; sleep 5; kill "$BDS_PID" 2>/dev/null || true; exec 3>&-; rm -f "$BDS/console.in"; cp "$BDS/bds.log" "$WORK/logs/bds.log" 2>/dev/null || true; }
trap cleanup EXIT
for _ in $(seq 1 120); do grep -q "Server started" bds.log && break; sleep 1; done
grep -q "Server started" bds.log || { echo "Le serveur officiel n'a pas démarré" >&2; tail -n 40 bds.log >&2; exit 1; }
say() { echo "$1" >&3; echo "  BDS> $1"; sleep "${2:-3}"; }
# (1.27 et après, NetherNet : « Accepting clients on [::]:19132 ». La liaison WebRTC passe par
# l'adresse de la machine plutôt que par la boucle locale, que le serveur n'annonce pas)
HOST=127.0.0.1
if grep -q 'Accepting clients on' bds.log; then HOST=$(hostname -I 2>/dev/null | awk '{print $1}'); HOST=${HOST:-127.0.0.1}; fi
echo "Adresse du serveur officiel : $HOST"
( cd "$WORK" && "$BASALT" capture "$HOST" 19132 --synthetic "$GAME" ) &
CAP_PID=$!
# Le témoin entre (8 s), puis le joueur de capture : on lui laisse le temps d'arriver
sleep 25
say "setblock 0 -60 0 dirt"
say "setblock 0 -60 0 air destroy"
say "tp @a 5 -59 5"
say "summon cow 3 -59 3" 12
say "tp @a 400 -59 400" 8
say "execute as @a in nether run tp @s 0 80 0" 10
say "execute as @a in the_end run tp @s 0 80 0" 10
say "execute as @a in overworld run tp @s 6 -59 6" 6
say "summon boat 6 -59 6"
say "ride @a start_riding @e[type=boat,c=1]"
wait "$CAP_PID" || true
# (sans paquets, la capture a échoué : la version n'est pas rangée, nouvel essai à l'heure suivante)
if ! ls "$WORK"/data/*/packets/item_registry* >/dev/null 2>&1; then
    echo "Capture sans résultat" >&2
    # (pour comprendre : réglages réseau du serveur officiel et fin de son journal)
    echo "--- server.properties (réseau)" >&2
    grep -iE 'transport|port|online|nethernet|raknet|compression' server.properties >&2 || true
    echo "--- bds.log" >&2
    tail -n 60 bds.log >&2 || true
    exit 1
fi
