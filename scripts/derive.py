#!/usr/bin/env python3
"""Fichiers de données de Basalt tirés des paquets relevés auprès du serveur officiel.

    derive.py <dossier packets/> <block_palette.nbt> <sortie> [--previous <dossier>] [--protocol <n>]

Produit, dans <sortie> :
  item_palette.json            liste des objets (item_registry)
  item_components.nbt          composants des objets (item_registry)
  recipes.json                 recettes, mélanges de l'alambic (crafting_data)
  entity_identifiers.nbt       liste des entités (actor_identifiers)
  biome_definitions.nbt        biomes et leurs étiquettes (biome_definitions)
  block_id_to_item_id_map.json bloc -> objet (palette des blocs + liste des objets)
  block_properties_table.json  dureté, résistance, lumière… (table précédente ; blocs nouveaux
                               devinés d'après un bloc de la même famille)
  derive.txt                   rapport

<previous> : dossier où trouver la version précédente de ces fichiers (dernière version rangée,
ou data/ de Basalt). Sert pour les propriétés des blocs, et pour tout fichier qui ne peut pas
être produit (il est alors recopié, et le rapport le dit).

Code de sortie : 0 tout est sûr, 3 quelque chose est à vérifier (voir le rapport), 1 échec.
Bibliothèque standard seulement.
"""
import base64
import gzip
import json
import os
import re
import struct
import sys
import uuid as uuidlib

# ----------------------------------------------------------------------------- lecture


class Reader:
    def __init__(self, data, pos=0):
        self.d = data
        self.p = pos

    def take(self, n):
        if self.p + n > len(self.d):
            raise ValueError("paquet tronqué")
        s = self.d[self.p:self.p + n]
        self.p += n
        return s

    def byte(self):
        return self.take(1)[0]

    def varu(self):
        v = shift = 0
        while True:
            b = self.byte()
            v |= (b & 0x7F) << shift
            if b < 0x80:
                return v
            shift += 7
            if shift > 63:
                raise ValueError("entier trop long")

    def vari(self):
        v = self.varu()
        return (v >> 1) ^ -(v & 1)

    def string(self):
        return self.take(self.varu()).decode("utf-8")

    def le(self, fmt):
        return struct.unpack("<" + fmt, self.take(struct.calcsize(fmt)))[0]

    def done(self):
        return self.p == len(self.d)


# ----------------------------------------------------------------------------- NBT
# Un tag est (type, valeur) ; liste : (9, (type des éléments, [valeurs])) ; composé : (10, dict).

END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTES, STR, LIST, COMP, INTS, LONGS = range(13)


def nbt_network(r):
    """NBT réseau (entiers en varint, chaînes à longueur varint) : (type, valeur) de la racine."""
    t = r.byte()
    r.string()
    return (t, _net_payload(r, t))


def _net_payload(r, t):
    if t == BYTE:
        return struct.unpack("b", r.take(1))[0]
    if t == SHORT:
        return r.le("h")
    if t == INT:
        return r.vari()
    if t == LONG:
        return r.vari()
    if t == FLOAT:
        return r.le("f")
    if t == DOUBLE:
        return r.le("d")
    if t == BYTES:
        return r.take(r.vari())
    if t == STR:
        return r.string()
    if t == LIST:
        et = r.byte()
        return (et, [_net_payload(r, et) for _ in range(r.vari())])
    if t == COMP:
        out = {}
        while True:
            et = r.byte()
            if et == END:
                return out
            k = r.string()
            out[k] = (et, _net_payload(r, et))
    if t == INTS:
        return [r.vari() for _ in range(r.vari())]
    if t == LONGS:
        return [r.vari() for _ in range(r.vari())]
    raise ValueError("NBT : type %d inconnu" % t)


def nbt_file(data, order):
    """NBT de fichier (big-endian « > » ou little-endian « < ») : (type, valeur), position de fin."""
    pos = [0]

    def u(fmt):
        n = struct.calcsize(fmt)
        v = struct.unpack(order + fmt, data[pos[0]:pos[0] + n])[0]
        pos[0] += n
        return v

    def s():
        n = u("H")
        v = data[pos[0]:pos[0] + n].decode("utf-8", "replace")
        pos[0] += n
        return v

    def pl(t):
        if t == BYTE:
            return u("b")
        if t == SHORT:
            return u("h")
        if t == INT:
            return u("i")
        if t == LONG:
            return u("q")
        if t == FLOAT:
            return u("f")
        if t == DOUBLE:
            return u("d")
        if t == BYTES:
            n = u("i")
            v = data[pos[0]:pos[0] + n]
            pos[0] += n
            return v
        if t == STR:
            return s()
        if t == LIST:
            et = u("B")
            return (et, [pl(et) for _ in range(u("i"))])
        if t == COMP:
            out = {}
            while True:
                et = u("B")
                if et == END:
                    return out
                k = s()
                out[k] = (et, pl(et))
        if t == INTS:
            return [u("i") for _ in range(u("i"))]
        if t == LONGS:
            return [u("q") for _ in range(u("i"))]
        raise ValueError("NBT : type %d inconnu" % t)

    t = u("B")
    s()
    return (t, pl(t)), pos[0]


def nbt_write_be(tag):
    """NBT big-endian, comme les fichiers .nbt de data/ (avant compression)."""
    out = bytearray()

    def s(v):
        b = v.encode("utf-8")
        out.extend(struct.pack(">H", len(b)))
        out.extend(b)

    def pl(t, v):
        if t == BYTE:
            out.extend(struct.pack(">b", v))
        elif t == SHORT:
            out.extend(struct.pack(">h", v))
        elif t == INT:
            out.extend(struct.pack(">i", v))
        elif t == LONG:
            out.extend(struct.pack(">q", v))
        elif t == FLOAT:
            out.extend(struct.pack(">f", v))
        elif t == DOUBLE:
            out.extend(struct.pack(">d", v))
        elif t == BYTES:
            out.extend(struct.pack(">i", len(v)))
            out.extend(v)
        elif t == STR:
            s(v)
        elif t == LIST:
            et, items = v
            if not items:
                et = END
            out.append(et)
            out.extend(struct.pack(">i", len(items)))
            for i in items:
                pl(et, i)
        elif t == COMP:
            for k, (et, ev) in v.items():
                out.append(et)
                s(k)
                pl(et, ev)
            out.append(END)
        elif t in (INTS, LONGS):
            out.extend(struct.pack(">i", len(v)))
            for i in v:
                out.extend(struct.pack(">i" if t == INTS else ">q", i))
        else:
            raise ValueError(t)

    t, v = tag
    out.append(t)
    s("")
    pl(t, v)
    return bytes(out)


def write_gz(path, tag):
    # (mtime=0 : un même contenu donne le même fichier, et donc pas de commit inutile)
    with open(path, "wb") as f:
        f.write(gzip.compress(nbt_write_be(tag), mtime=0))


def read_gz_nbt(path):
    raw = open(path, "rb").read()
    try:
        raw = gzip.decompress(raw)
    except OSError:
        pass
    return nbt_file(raw, ">")[0]


# ----------------------------------------------------------------------------- objets


def items(packet):
    """item_registry : [(nom, id, composants?, version, composants NBT)]."""
    r = Reader(packet)
    out = []
    for _ in range(r.varu()):
        name = r.string()
        iid = r.le("h")
        based = r.byte() != 0
        version = r.vari()
        comp = nbt_network(r)
        out.append((name, iid, based, version, comp))
    if not r.done():
        raise ValueError("item_registry : %d octets en trop" % (len(r.d) - r.p))
    return out


# ----------------------------------------------------------------------------- recettes
# Disposition relevée au protocole 2225 : les recettes sont rangées par sorte (avec forme, sans
# forme, spéciales, sans forme « données d'objet », deux listes vides, forgeron, ornements),
# puis les mélanges de l'alambic.


def ingredient(r):
    t = r.byte()
    if t == 0:
        r.vari()  # variante
        r.vari()  # quantité
        return None
    kind = r.string()
    value = r.string()
    aux = r.vari()
    count = r.vari()
    if kind == "item_tag":
        return {"type": "item_tag", "count": count, "itemTag": value}
    m = re.match(r"^(.*):(\d+)$", value)
    if m and m.group(1).count(":") >= 1:
        value = m.group(1)
    return {"type": kind, "count": count, "itemId": value, "auxValue": -1 if aux == 32767 else aux}


def le_nbt_len(data):
    return nbt_file(data, "<")[1]


def output(r, names):
    iid = r.vari()
    if iid == 0:
        return None
    count = r.le("H")
    meta = r.varu()
    r.vari()  # état de bloc
    extra = r.take(r.varu())
    o = {"id": names.get(iid, "?%d" % iid), "count": count}
    if meta:
        o["damage"] = meta
    if len(extra) >= 2:
        n = struct.unpack("<h", extra[:2])[0]
        if n == -1 and len(extra) > 3:
            body = extra[3:]
            o["nbt_b64"] = base64.b64encode(body[:le_nbt_len(body)]).decode()
        elif n > 0:
            o["nbt_b64"] = base64.b64encode(extra[2:2 + n]).decode()
    return o


def unlocking(r):
    r.byte()
    context = r.vari()
    req = {"context": context, "items": []}
    if r.byte():
        req["items"] = [i for i in (ingredient(r) for _ in range(r.varu())) if i]
    return req


def uuid_of(b):
    return str(uuidlib.UUID(bytes=b[7::-1] + b[:7:-1]))


def shape_of(cells, width, height):
    """Cases -> (lignes « AB », clés -> ingrédient), comme dans recipes.json."""
    keys = {}
    rows = []
    for y in range(height):
        row = ""
        for x in range(width):
            ing = cells[y * width + x]
            if ing is None:
                row += " "
                continue
            k = json.dumps(ing, sort_keys=True)
            if k not in keys:
                keys[k] = (chr(ord("A") + len(keys)), ing)
            row += keys[k][0]
        rows.append(row)
    return rows, {letter: ing for letter, ing in keys.values()}


def recipes(packet, names):
    r = Reader(packet)
    out = []

    def shapeless(kind):
        for _ in range(r.varu()):
            rid = r.string()
            ins = [i for i in (ingredient(r) for _ in range(r.varu())) if i]
            outs = [o for o in (output(r, names) for _ in range(r.varu())) if o]
            u = uuid_of(r.take(16))
            block = r.string()
            prio = r.vari()
            req = unlocking(r)
            net = r.vari()
            e = {"id": rid, "type": kind, "input": ins, "output": outs, "block": block, "uuid": u, "netId": net, "priority": prio}
            if req["context"] != 0 or req["items"]:
                e["unlockingRequirements"] = req
            out.append(e)

    # avec forme
    for _ in range(r.varu()):
        rid = r.string()
        w = r.vari()
        h = r.vari()
        cells = [ingredient(r) for _ in range(r.varu())]
        outs = [o for o in (output(r, names) for _ in range(r.varu())) if o]
        u = uuid_of(r.take(16))
        block = r.string()
        prio = r.vari()
        r.byte()  # symétrie
        req = unlocking(r)
        net = r.vari()
        if len(cells) != w * h:
            raise ValueError("recette %s : %d cases pour %dx%d" % (rid, len(cells), w, h))
        rows, keys = shape_of(cells, w, h)
        e = {"id": rid, "type": 0, "input": keys, "output": outs, "shape": rows, "block": block, "uuid": u, "netId": net, "priority": prio, "width": w, "height": h}
        if req["context"] != 0 or req["items"]:
            e["unlockingRequirements"] = req
        out.append(e)
    shapeless(1)
    # spéciales (teinture des armures…) : seulement un numéro
    for _ in range(r.varu()):
        u = uuid_of(r.take(16))
        out.append({"type": 2, "uuid": u, "netId": r.vari()})
    shapeless(3)
    for _ in range(2):
        if r.varu() != 0:
            raise ValueError("crafting_data : liste inconnue non vide (nouvelle sorte de recette ?)")
    for _ in range(r.varu()):
        rid = r.string()
        t, b, a = ingredient(r), ingredient(r), ingredient(r)
        res = output(r, names)
        block = r.string()
        out.append({"id": rid, "type": 6, "netId": r.vari(), "base": b, "addition": a, "template": t, "result": res, "block": block})
    for _ in range(r.varu()):
        rid = r.string()
        t, b, a = ingredient(r), ingredient(r), ingredient(r)
        block = r.string()
        out.append({"id": rid, "type": 7, "netId": r.vari(), "base": b, "addition": a, "template": t, "block": block})
    potions = []
    for _ in range(r.varu()):
        i, im, g, gm, o, om = (r.vari() for _ in range(6))
        potions.append({"inputId": names.get(i), "inputMeta": im, "reagentId": names.get(g), "reagentMeta": gm, "outputId": names.get(o), "outputMeta": om})
    containers = []
    for _ in range(r.varu()):
        i, g, o = (r.vari() for _ in range(3))
        containers.append({"inputId": names.get(i), "reagentId": names.get(g), "outputId": names.get(o)})
    if r.varu() != 0:
        raise ValueError("crafting_data : réducteurs de matière présents (format inconnu)")
    r.byte()
    if not r.done():
        raise ValueError("crafting_data : %d octets en trop" % (len(r.d) - r.p))
    return {"recipes": out, "potionMixes": potions, "containerMixes": containers}


# ----------------------------------------------------------------------------- biomes


def biomes(packet):
    """Biomes et leurs étiquettes. Le paquet décrit aussi la génération de chaque biome, sous une
    forme qui change souvent : seul l'en-tête de chaque biome est lu, retrouvé d'après sa forme
    (nom, numéro, climat, couleur de l'eau, pluie, étiquettes). Renvoie (chaînes, biomes)."""
    r = Reader(packet)
    count = r.varu()
    start = r.p
    # La liste des noms est à la fin : c'est la plus longue suite de chaînes qui va jusqu'au
    # bout du paquet (une fin de liste en est une aussi, plus courte).
    best = None
    for at in range(len(packet) - 3, start, -1):
        try:
            q = Reader(packet, at)
            n = q.varu()
            if n < 16 or n > 65535 or (best and n <= best[1]):
                continue
            for _ in range(n):
                skip = q.varu()
                q.p += skip
                if q.p > len(packet):
                    raise ValueError
            if q.done():
                best = (at, n)
        except ValueError:
            continue
    if best is None:
        raise ValueError("biome_definitions : liste des noms introuvable")
    strings_at = best[0]
    q = Reader(packet, strings_at)
    strings = [q.string() for _ in range(q.varu())]
    found = []
    p = start
    while p < strings_at and len(found) < count:
        hit = _biome_header(packet, p, strings)
        if hit:
            found.append(hit[0])
            p = hit[1]
        else:
            p += 1
    if len(found) != count:
        raise ValueError("biome_definitions : %d biomes reconnus sur %d" % (len(found), count))
    return strings, found


def _biome_header(d, p, strings):
    try:
        r = Reader(d, p)
        index = r.le("h")
        if not (0 <= index < len(strings)) or ":" not in strings[index]:
            return None
        bid = r.le("H")
        temp, down, snow, depth, scale = (r.le("f") for _ in range(5))
        water = r.le("i")
        rain = r.byte()
        has_tags = r.byte()
        if rain > 1 or has_tags > 1 or not (-2 <= temp <= 3) or not (0 <= down <= 1) or not (-3 <= depth <= 3) or not (0 <= scale <= 3):
            return None
        # (relevé au protocole 2225 : aucun biome du jeu n'a de numéro, et tous ont des étiquettes ;
        # sans ces deux conditions, des morceaux de la description de la génération passent pour
        # des biomes)
        if bid != 0xFFFF or not has_tags:
            return None
        tags = []
        if has_tags:
            n = r.varu()
            if n == 0 or n > 64:
                return None
            tags = [r.le("H") for _ in range(n)]
            if any(t >= len(strings) or ":" in strings[t] for t in tags):
                return None
        entry = {"index": index, "data": {"id": -1 if bid == 0xFFFF else bid, "temperature": temp, "downfall": down, "foliageSnow": snow, "depth": depth, "scale": scale, "mapWaterColorARGB": water, "rain": rain, "tags": {"tags": tags}}}
        return entry, r.p
    except (ValueError, struct.error):
        return None


def biome_nbt(strings, found):
    def data(e):
        x = e["data"]
        return {
            "id": (SHORT, x["id"]),
            "temperature": (FLOAT, x["temperature"]),
            "downfall": (FLOAT, x["downfall"]),
            "foliageSnow": (FLOAT, x["foliageSnow"]),
            "depth": (FLOAT, x["depth"]),
            "scale": (FLOAT, x["scale"]),
            "mapWaterColorARGB": (INT, x["mapWaterColorARGB"]),
            "rain": (BYTE, x["rain"]),
            "tags": (COMP, {"tags": (LIST, (SHORT, x["tags"]["tags"]))}),
        }

    return (COMP, {
        "biomeStringList": (LIST, (STR, strings)),
        "biomeData": (LIST, (COMP, [{"index": (SHORT, e["index"]), "data": (COMP, data(e))} for e in found])),
    })


# ----------------------------------------------------------------------------- blocs


def block_names(palette_path):
    t, root = read_gz_nbt(palette_path)
    names = []
    for b in root["blocks"][1][1]:
        n = b["name"][1]
        if n not in names:
            names.append(n)
    return names


def block_to_item(blocks, item_names):
    """Bloc -> objet : « minecraft:item.<bloc> » quand cet objet existe (portes, lits,
    chaudrons…), sinon le bloc lui-même."""
    out = {}
    for b in blocks:
        short = b.split(":", 1)[1] if ":" in b else b
        alt = "minecraft:item." + short
        out[b] = alt if alt in item_names else b
    return out


def guess_properties(name, previous):
    """Propriétés d'un bloc nouveau : celles du bloc connu de la même famille (même fin de nom :
    « _planks », « _stairs », « _door »…), la plus fréquente."""
    short = name.split(":", 1)[-1]
    parts = short.split("_")
    for k in range(1, len(parts)):
        suffix = "_" + "_".join(parts[k:])
        same = [v for n, v in previous.items() if n.endswith(suffix)]
        if same:
            best = max(same, key=lambda v: sum(1 for w in same if w == v))
            return best, suffix
    return None, None


DEFAULT_PROPS = {"blastResistance": 1.0, "brightness": 0.0, "flameEncouragement": 0, "flammability": 0, "friction": 0.6000000238418579, "hardness": 1.0, "opacity": 1.0}


# ----------------------------------------------------------------------------- principal


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    previous = protocol = None
    if "--previous" in argv:
        previous = argv[argv.index("--previous") + 1]
        args.remove(previous)
    if "--protocol" in argv:
        protocol = int(argv[argv.index("--protocol") + 1])
        args.remove(str(protocol))
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 1
    packets, palette, dest = args
    os.makedirs(dest, exist_ok=True)
    report = []
    check = False

    def pkt(name):
        return open(os.path.join(packets, name + ".bin"), "rb").read()

    def keep_previous(fname, why):
        nonlocal check
        check = True
        src = previous and os.path.join(previous, fname)
        if src and os.path.exists(src):
            with open(src, "rb") as f, open(os.path.join(dest, fname), "wb") as g:
                g.write(f.read())
            report.append("%s : version précédente gardée (%s)" % (fname, why))
        else:
            report.append("%s : NON PRODUIT (%s)" % (fname, why))

    # Objets
    reg = items(pkt("item_registry"))
    names = {iid: n for n, iid, _, _, _ in reg}
    with open(os.path.join(dest, "item_palette.json"), "w") as f:
        json.dump({"items": [{"name": n, "id": i, "version": v, "component_based": b} for n, i, b, v, _ in sorted(reg)]}, f, indent=2)
    # (les objets « à composants », même vides, et tous ceux qui en ont : comme BedrockData)
    comps = {n: c for n, _, b, _, c in reg if b or c[1]}
    write_gz(os.path.join(dest, "item_components.nbt"), (COMP, comps))
    report.append("Objets : %d (dont %d avec composants)" % (len(reg), len(comps)))

    # Recettes
    try:
        rec = recipes(pkt("crafting_data"), names)
        unknown = sorted({o["id"] for x in rec["recipes"] for o in x.get("output", []) if o["id"].startswith("?")})
        if unknown:
            raise ValueError("objets inconnus dans les recettes : %s" % ", ".join(unknown[:10]))
        with open(os.path.join(dest, "recipes.json"), "w") as f:
            json.dump(dict({"version": protocol}, **rec), f, indent=2)
        report.append("Recettes : %d, mélanges de l'alambic : %d + %d" % (len(rec["recipes"]), len(rec["potionMixes"]), len(rec["containerMixes"])))
    except (ValueError, OSError, struct.error) as e:
        keep_previous("recipes.json", str(e))

    # Entités
    try:
        tag = nbt_network(Reader(pkt("actor_identifiers")))
        write_gz(os.path.join(dest, "entity_identifiers.nbt"), tag)
        report.append("Entités : %d" % len(tag[1]["idlist"][1][1]))
    except (ValueError, OSError, KeyError, struct.error) as e:
        keep_previous("entity_identifiers.nbt", str(e))

    # Biomes
    try:
        strings, found = biomes(pkt("biome_definitions"))
        write_gz(os.path.join(dest, "biome_definitions.nbt"), biome_nbt(strings, found))
        report.append("Biomes : %d (en-têtes retrouvés d'après leur forme)" % len(found))
    except (ValueError, OSError) as e:
        keep_previous("biome_definitions.nbt", str(e))

    # Blocs
    blocks = block_names(palette)
    item_names = set(names.values())
    with open(os.path.join(dest, "block_id_to_item_id_map.json"), "w") as f:
        json.dump(block_to_item(blocks, item_names), f, indent=4, sort_keys=True)
    prev_props = {}
    if previous and os.path.exists(os.path.join(previous, "block_properties_table.json")):
        prev_props = json.load(open(os.path.join(previous, "block_properties_table.json")))
    props = {}
    guessed = []
    for b in blocks:
        if b in prev_props:
            props[b] = prev_props[b]
            continue
        p, why = guess_properties(b, prev_props)
        props[b] = p or DEFAULT_PROPS
        guessed.append("%s (%s)" % (b, "comme les blocs en « %s »" % why if why else "valeurs par défaut"))
    with open(os.path.join(dest, "block_properties_table.json"), "w") as f:
        json.dump(props, f, indent=4, sort_keys=True)
    report.append("Blocs : %d, propriétés devinées pour %d" % (len(blocks), len(guessed)))
    if guessed:
        check = True
        report.append("Propriétés à vérifier (dureté, résistance, lumière…) : " + ", ".join(guessed))

    with open(os.path.join(dest, "derive.txt"), "w") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report))
    return 3 if check else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
