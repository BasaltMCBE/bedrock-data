#!/usr/bin/env python3
"""index.json (ce que lit Basalt) et VERSIONS.md, d'après les manifest.json de versions/.

index.json :
  latest          dernière version stable
  latest_preview  dernière préversion (plus récente que la dernière version stable), sinon absent
  protocols       protocole -> version la plus récente qui a des paquets
  data            protocole -> version la plus récente qui a des fichiers de données (data/)
  names           protocole -> nom affiché (« 1.26.60 », « 1.26.70 (préversion) »)
  previews        protocoles qui ne sont encore connus que par une préversion
"""
import json
import os


def key(v):
    return [int(x) for x in v.split(".")]


def main():
    manifests = {}
    for v in os.listdir("versions"):
        try:
            m = json.load(open(os.path.join("versions", v, "manifest.json")))
        except (OSError, ValueError):
            continue
        if m.get("protocol") and m.get("packets", 0) > 0:
            manifests[v] = m
    protocols, data, names, channel = {}, {}, {}, {}
    for v in sorted(manifests, key=key):
        m = manifests[v]
        p = str(m["protocol"])
        preview = m.get("channel") == "preview"
        # (une version stable l'emporte sur une préversion du même protocole)
        if preview and channel.get(p) == "stable":
            continue
        protocols[p] = v
        channel[p] = "preview" if preview else "stable"
        game = ".".join(v.split(".")[:3])
        names[p] = game + (" (préversion)" if preview else "")
        if m.get("data") in ("ok", "a-verifier"):
            data[p] = v
    stable = [v for v in manifests if manifests[v].get("channel", "stable") == "stable"]
    latest = max(stable, key=key) if stable else None
    previews = [v for v in manifests if manifests[v].get("channel") == "preview" and (latest is None or key(v) > key(latest))]
    index = {"latest": latest}
    if previews:
        index["latest_preview"] = max(previews, key=key)
    index.update({
        "protocols": protocols,
        "data": data,
        "names": names,
        "previews": sorted(p for p, c in channel.items() if c == "preview"),
    })
    with open("index.json", "w") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
        f.write("\n")
    lines = [
        "# Versions rangées",
        "",
        "Fichier produit par la tâche (`scripts/index.py`) : ne pas le modifier à la main.",
        "",
        "| Protocole | Version du jeu | Serveur officiel | Palette | Données | Paquets |",
        "|---|---|---|---|---|---|",
    ]
    for v in sorted(manifests, key=key, reverse=True):
        m = manifests[v]
        p = str(m["protocol"])
        name = ".".join(v.split(".")[:3]) + (" (préversion)" if m.get("channel") == "preview" else "")
        lines.append("| %s | %s | [%s](versions/%s/) | %s | %s | %s |" % (p, name, v, v, m.get("palette", "?"), m.get("data", "absent"), m.get("packets", 0)))
    with open("VERSIONS.md", "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
