"""Look up a map's content on the ARK wiki (ark.wiki.gg): names, blueprint paths, engram levels and points.

usage: python -I wiki_cargo.py <search term> <output folder>
e.g.:  python -I wiki_cargo.py Dragontopia wiki

Writes, for entries whose blueprint path or DLC contains the term:
  entities.json    Cargo table Entities: Name, Blueprint, VariantOf (creature names by class)
  items.json       Cargo table Items: page name, Blueprint, Category
  craftables.json  Cargo table Craftables: page name, DLC, requiredLevel, engramPoints, engramClassname
  creature_ids.txt rows of the Creature IDs page that mention the term (name, group, name tag, class, blueprint)
and prints a summary. Only the search term is sent; the wiki's API needs no account.
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

API = "https://ark.wiki.gg/api.php"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; gamedata-check)"}


def get(params):
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def cargo(table, fields, where):
    data = get({"action": "cargoquery", "tables": table, "fields": fields, "where": where, "limit": "500",
                "format": "json"})
    if "error" in data:
        raise RuntimeError(f"{table}: {data['error'].get('info')}")
    return [row["title"] for row in data["cargoquery"]]


def creature_id_rows(term):
    text = get({"action": "parse", "page": "Creature_IDs", "prop": "text", "format": "json"})["parse"]["text"]["*"]
    rows = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        line = " | ".join(cells)
        if term.lower() in line.lower():
            rows.append(line)
    return rows


def main():
    term, out = sys.argv[1], sys.argv[2]
    if not re.fullmatch(r"[A-Za-z0-9_ ]+", term):
        sys.exit("the search term may only contain letters, digits, spaces and underscores")
    os.makedirs(out, exist_ok=True)
    like = f"'%{term}%'"

    results = {
        "entities.json": cargo("Entities", "Name,Blueprint,VariantOf,IsClassPartial", f"Blueprint LIKE {like}"),
        "items.json": cargo("Items", "_pageName=Page,Blueprint,Category", f"Blueprint LIKE {like}"),
        "craftables.json": cargo("Craftables", "_pageName=Page,DLC,requiredLevel,engramPoints,engramClassname",
                                 f"DLC LIKE {like} OR engramClassname LIKE {like}"),
    }
    for name, rows in results.items():
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1, ensure_ascii=False)
        print(f"{name}: {len(rows)}")

    ids = creature_id_rows(term)
    with open(os.path.join(out, "creature_ids.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(ids) + "\n")
    print(f"creature_ids.txt: {len(ids)}")


if __name__ == "__main__":
    main()
