"""Classes on the server that the app's game data doesn't have yet.

usage: python -I new_classes.py <assets.txt> <GameData folder> <output.json>
"""
import collections
import json
import os
import re
import sys

KINDS = {
    "Creatures": re.compile(r"^.*_Character_BP.*$"),
    "Engrams": re.compile(r"^EngramEntry_.*$"),
    "Items": re.compile(r"^PrimalItem.*$"),
    "MapSpawners": re.compile(r"^DinoSpawnEntries.*$"),
    "SupplyCrates": re.compile(r"^SupplyCrate.*$"),
    "Inventories": re.compile(r"^DinoDropInventoryComponent.*$"),
}


def main():
    assets, gamedata, out = sys.argv[1:4]
    known = set()
    for name in os.listdir(gamedata):
        if name.endswith(".gamedata"):
            d = json.load(open(os.path.join(gamedata, name), encoding="utf-8-sig"))
            for kind in KINDS:
                for e in d.get(kind) or []:
                    known.add(e["ClassName"].lower())

    found = collections.defaultdict(dict)
    for line in open(assets, encoding="utf-8"):
        chunk, path = line.rstrip("\n").split("\t")
        if not path.endswith(".uasset"):
            continue
        path = path.replace("../../../", "")
        base = path.rsplit("/", 1)[1][:-len(".uasset")]
        for kind, rx in KINDS.items():
            if rx.match(base):
                cls = base + "_C"
                if cls.lower() not in known:
                    found[kind].setdefault(cls, path)
                break

    result = {k: [{"ClassName": c, "Path": p} for c, p in sorted(v.items())] for k, v in found.items()}
    json.dump(result, open(out, "w", encoding="utf-8"), indent=1)
    for kind, entries in result.items():
        folders = collections.Counter("/".join(e["Path"].split("/")[2:4]) for e in entries)
        print(kind, len(entries), dict(folders.most_common(8)))


if __name__ == "__main__":
    main()
