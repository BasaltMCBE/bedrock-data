#!/usr/bin/env python3
"""Chemin <versions/V/chemin> de la version rangée la plus récente avant <version> qui a ce
chemin, sinon <par défaut>.
    previous.py <version> <chemin> <par défaut>"""
import os
import sys


def key(v):
    try:
        return [int(x) for x in v.split(".")]
    except ValueError:
        return None


version, path, default = sys.argv[1:4]
have = []
if os.path.isdir("versions"):
    for v in os.listdir("versions"):
        k = key(v)
        if k is not None and k < key(version) and os.path.exists(os.path.join("versions", v, path)):
            have.append(v)
print(os.path.join("versions", max(have, key=key), path) if have else default)
