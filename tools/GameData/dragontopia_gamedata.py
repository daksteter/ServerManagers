"""Build GameData\\Dragontopia.gamedata and move Base's Dragontopia entries into it.

usage: python -I dragontopia_gamedata.py <assets.txt> <GameData folder> [--check]

Sources: the class names on the server (assets.txt from utoc_index.py) and the ARK wiki (wiki_cargo.py: names,
saddle engram levels/points; the dragons' code names come from the wiki's egg and saddle blueprint paths). Rules as
in the first pass (docs/PORTING-PLAN.md, M6): items and engrams only where the wiki has them, spawners / crates /
inventories named from their class names, mission variants, taming helpers and base classes left out.

The entries are written out below; to add more (e.g. once the wiki lists the potions or the dragons' name tags),
add them to the lists and run it again. It rebuilds Dragontopia.gamedata and refuses any class that isn't on the
server or is already in another game data file. --check only reports.
"""
import json
import os
import re
import sys

MOD = "Dragontopia"

# code name -> wiki name (from the wiki's egg / saddle blueprint paths)
DRAGONS = {
    "ClassicDragon_Fire": "Pyraxus",
    "ClassicDragon_Ice": "Nanuqo",
    "ClassicDragon_Grass": "Silvanor",
    "ClassicDragon_Crystal": "Vitryon",
    "DracoHydra": "Khoron",
    "DracoPorcupine": "Zuffin",
    "Qilin": "Qilin",
    "XWing": "Xeranox",
    "TitanDragon": "Drathorak",
}


def creature(cls, name, tame="False", breed="False", spawnable=True):
    return {"NameTag": "", "IsSpawnable": spawnable, "IsTameable": tame, "IsBreedingable": breed,
            "ClassName": cls, "Description": name, "Mod": MOD}


CREATURES = [
    creature("ClassicDragon_Fire_Character_BP_C", "Pyraxus", "True", "True"),
    creature("ClassicDragon_Ice_Character_BP_C", "Nanuqo", "True", "True"),
    creature("ClassicDragon_Grass_Character_BP_C", "Silvanor", "True", "True"),
    creature("ClassicDragon_Crystal_Character_BP_C", "Vitryon", "True", "True"),
    creature("DracoHydra_Character_BP_C", "Khoron", "True", "True"),
    creature("DracoPorcupine_Character_BP_C", "Zuffin", "True", "True"),
    creature("Qilin_Character_BP_C", "Qilin", "True", "True"),
    creature("XWing_Character_BP_C", "Xeranox", "True", "True"),
    # tamed after the boss fight; no egg
    creature("TitanDragon_Character_BP_C", "Drathorak", "True", "False"),
    creature("ClassicDragon_Fire_Alpha_Character_BP_C", "Alpha Pyraxus"),
    creature("ClassicDragon_Ice_Alpha_Character_BP_C", "Alpha Nanuqo"),
    creature("ClassicDragon_Grass_Alpha_Character_BP_C", "Alpha Silvanor"),
    creature("ClassicDragon_Crystal_Alpha_Character_BP_C", "Alpha Vitryon"),
    creature("Alpha_DracoHydra_Character_BP_C", "Alpha Khoron"),
    creature("Alpha_DracoPorcupine_Character_BP_C", "Alpha Zuffin"),
    creature("Alpha_Qilin_Character_BP_C", "Alpha Qilin"),
    creature("Alpha_Gargantar_Character_BP_C", "Alpha Gargantar"),
    creature("Alpha_Lumina_Character_BP_C", "Alpha Lumina"),
    creature("Alpha_Umbra_Character_BP_C", "Alpha Umbra"),
    creature("Alpha_Wyvern_Character_BP_Fire_C", "Alpha Fire Wyvern"),
    creature("Alpha_Wyvern_Character_BP_Ice_C", "Alpha Ice Wyvern"),
    creature("Alpha_Wyvern_Character_BP_Lightning_C", "Alpha Lightning Wyvern"),
    creature("Alpha_Wyvern_Character_BP_Poison_C", "Alpha Poison Wyvern"),
    creature("TitanDragonBoss_Character_BP_C", "Drathorak Boss (base class)", spawnable=False),
    creature("TitanDragonBoss_Character_BP_Gamma_C", "Drathorak Boss (Gamma)", spawnable=False),
    creature("TitanDragonBoss_Character_BP_Beta_C", "Drathorak Boss (Beta)", spawnable=False),
    creature("TitanDragonBoss_Character_BP_Alpha_C", "Drathorak Boss (Alpha)", spawnable=False),
    creature("StoneConstruct_Character_BP_Light_C", "Stone Construct (Light)"),
    creature("StoneConstruct_Character_BP_Light_Cannon_C", "Stone Construct (Light, Cannon)"),
    creature("StoneConstruct_Character_BP_Armored_C", "Stone Construct (Armored)"),
    creature("StoneConstruct_Character_BP_Armored_Flying_C", "Stone Construct (Armored, Flying)"),
    creature("StoneConstruct_Character_BP_Armored_Flying_Aureliax_C", "Stone Construct (Armored, Flying, Aureliax)"),
]


def engram(cls, name, level, points):
    return {"Level": level, "Points": points, "IsTekGram": False, "ClassName": cls, "Description": name, "Mod": MOD}


# levels and points from the wiki's Craftables table
ENGRAMS = [
    engram("EngramEntry_Dragontopia_Saddle_ClassicFire_C", "Pyraxus Saddle", 52, 16),
    engram("EngramEntry_Dragontopia_Saddle_ClassicIce_C", "Nanuqo Saddle", 52, 16),
    engram("EngramEntry_Dragontopia_Saddle_ClassicGrass_C", "Silvanor Saddle", 52, 16),
    engram("EngramEntry_Dragontopia_Saddle_ClassicCrystal_C", "Vitryon Saddle", 52, 16),
    engram("EngramEntry_Dragontopia_Saddle_Hydra_C", "Khoron Saddle", 68, 16),
    engram("EngramEntry_Saddle_Qilin_C", "Qilin Saddle", 52, 16),
    engram("EngramEntry_Saddle_XWing_C", "Xeranox Saddle", 58, 16),
    engram("EngramEntry_Dragontopia_Saddle_TitanDragon_Platform_C", "Drathorak Platform Saddle", 97, 80),
]


def item(cls, name, category):
    return {"Category": category, "IsHarvestable": False, "ClassName": cls, "Description": name, "Mod": MOD}


# names from the wiki's Items table (Lumina Egg by analogy with the Umbra and Gargantar eggs)
ITEMS = [
    item("PrimalItemConsumable_Egg_Draco_Classic_Fire_Fertilized_C", "Pyraxus Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Classic_Ice_Fertilized_C", "Nanuqo Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Classic_Grass_Fertilized_C", "Silvanor Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Classic_Crystal_Fertilized_C", "Vitryon Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Oblong_Hydra_Fertilized_C", "Khoron Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Porcupine_Fertilized_C", "Zuffin Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Fertilized_Qilin_C", "Qilin Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Oblong_Xwing_Fertilized_C", "Xeranox Egg", "Eggs"),
    item("PrimalItemConsumable_Egg_Draco_Fertilized_Lumina_C", "Lumina Egg", "Eggs"),
    item("PrimalItemArmor_ClassicDragon_FireSaddle_C", "Pyraxus Saddle", "Saddles"),
    item("PrimalItemArmor_ClassicDragon_IceSaddle_C", "Nanuqo Saddle", "Saddles"),
    item("PrimalItemArmor_ClassicDragon_GrassSaddle_C", "Silvanor Saddle", "Saddles"),
    item("PrimalItemArmor_ClassicDragon_CrystalSaddle_C", "Vitryon Saddle", "Saddles"),
    item("PrimalItemArmor_Hydra2Saddle_C", "Khoron Saddle", "Saddles"),
    item("PrimalItemArmor_QilinSaddle_C", "Qilin Saddle", "Saddles"),
    item("PrimalItemArmor_XWingSaddle_C", "Xeranox Saddle", "Saddles"),
    item("PrimalItemArmor_TitanDragonSaddle_Platform_C", "Drathorak Platform Saddle", "Saddles"),
]


def words(text):
    """'HeavyStoneArmyFly_DT' -> 'Heavy Stone Army Fly DT'"""
    text = text.replace("_", " ")
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def named(cls, name):
    return {"ClassName": cls, "Description": name, "Mod": MOD}


SPAWNERS = [named(c, words(c[len("DinoSpawnEntries_"):-2])) for c in [
    "DinoSpawnEntries_AngelFox_DT_EL_C", "DinoSpawnEntries_ClayDragons_C", "DinoSpawnEntries_HeavyStoneArmyFly_C",
    "DinoSpawnEntries_Khoron_C", "DinoSpawnEntries_Qilin_C", "DinoSpawnEntries_Xeranox_C"]] + [
    # the classic dragons' spawners (in their Dragons/Classic folder)
    named("DinoSpawnEntries_CrystalDragon_C", "Crystal Dragon (Vitryon)"),
    named("DinoSpawnEntries_Firedragon_C", "Fire Dragon (Pyraxus)"),
    named("DinoSpawnEntries_GrassDragon_C", "Grass Dragon (Silvanor)"),
    named("DinoSpawnEntries_IceDragon_C", "Ice Dragon (Nanuqo)"),
]

CRATES = [
    named("SupplyCrate_DT_Base_C", "Beacon (base class)"),
    named("SupplyCrate_DT_Lvl10_C", "Level 10 Beacon"),
    named("SupplyCrate_DT_Lvl25_C", "Level 25 Beacon"),
    named("SupplyCrate_DT_Lvl35_C", "Level 35 Beacon"),
    named("SupplyCrate_DT_Lvl50_C", "Level 50 Beacon"),
    named("SupplyCrate_DT_Lvl65_C", "Level 65 Beacon"),
    named("SupplyCrate_DT_Lvl80_C", "Level 80 Beacon"),
    named("SupplyCrate_ElementVeinReward_Base_C", "Element Vein Reward (base class)"),
    named("SupplyCrate_ElementVeinReward_Easy_C", "Element Vein Reward (Easy)"),
    named("SupplyCrate_ElementVeinReward_Medium_C", "Element Vein Reward (Medium)"),
    named("SupplyCrate_ElementVeinReward_Hard_C", "Element Vein Reward (Hard)"),
    named("SupplyCrate_OutpostBossReward_C", "Outpost Boss Reward"),
    named("SupplyCrate_TitanDragonBoss_C", "Boss Loot - Drathorak"),
    named("SupplyCrate_TitanDragonBoss_Gamma_C", "Boss Loot - Drathorak (Gamma)"),
    named("SupplyCrate_TitanDragonBoss_Beta_C", "Boss Loot - Drathorak (Beta)"),
    named("SupplyCrate_TitanDragonBoss_Alpha_C", "Boss Loot - Drathorak (Alpha)"),
]

INVENTORY_PREFIX = "DinoDropInventoryComponent_"

# Base entries that are Dragontopia content (now spawn only there): moved, with consistent saddle names
MOVE_FROM_BASE = {
    "Gargantar_Character_BP_C": None, "Lumina_Character_BP_C": None, "Umbra_Character_BP_C": None,
    "EngramEntry_DrakeClaw_C": None, "EngramEntry_Saddle_Lumina_C": None,
    "EngramEntry_Dragontopia_Saddle_Gargantar_C": "Gargantar Saddle",
    "EngramEntry_Dragontopia_Saddle_Umbra_C": "Umbra Saddle",
    "PrimalItem_WeaponDrakeClaw_C": None, "PrimalItemConsumable_Egg_Draco_Fertilized_Gargantar_C": None,
    "PrimalItemArmor_GargantarSaddle_C": None, "PrimalItemArmor_LuminaSaddle_C": None,
    "PrimalItemConsumable_Egg_Draco_Fertilized_Umbra_C": None, "PrimalItemArmor_UmbraSaddle_C": None,
    "DinoSpawnEntries_Draco_Lumina_C": None, "DinoSpawnEntries_Draco_Umbra_C": None,
    "DinoSpawnEntries_Gargantar_C": None,
}


def load(path):
    return json.loads(open(path, "rb").read().decode("utf-8-sig"))


def dump(data):
    # the files' own format: 2-space JSON, CRLF in the working tree, no BOM
    return (json.dumps(data, indent=2, ensure_ascii=False).replace("\n", "\r\n") + "\r\n").encode("utf-8")


def main():
    assets, folder = sys.argv[1], sys.argv[2]
    check = "--check" in sys.argv

    server = set()
    for line in open(assets, encoding="utf-8"):
        path = line.rstrip("\n").split("\t")[1]
        if path.endswith(".uasset"):
            server.add(path.rsplit("/", 1)[1][:-len(".uasset")].lower() + "_c")

    base_path = os.path.join(folder, "Base.gamedata")
    base_raw = open(base_path, "rb").read()
    base = load(base_path)
    if dump(base) != base_raw:
        sys.exit("Base.gamedata doesn't round-trip; not rewriting it")

    # the Dragontopia drop inventories, with the server's casing
    inv_names = []
    for line in open(assets, encoding="utf-8"):
        path = line.rstrip("\n").split("\t")[1]
        if "/Content/Dragontopia/" in path and path.endswith(".uasset"):
            base_name = path.rsplit("/", 1)[1][:-len(".uasset")]
            if base_name.startswith(INVENTORY_PREFIX):
                inv_names.append(base_name + "_C")
    inv_names = sorted(set(inv_names))
    INVENTORIES = [named(c, "Drop Inventory - " + words(c[len(INVENTORY_PREFIX):-2])) for c in inv_names]

    # The moved entries come out of Base on the first run and from the existing Dragontopia.gamedata after that,
    # so the script can be run again (e.g. with more wiki names) and rebuilds the same file.
    dragontopia_path = os.path.join(folder, "Dragontopia.gamedata")
    existing = load(dragontopia_path) if os.path.exists(dragontopia_path) else {}
    moved = {"Creatures": [], "Engrams": [], "Items": [], "MapSpawners": []}
    for kind in moved:
        keep = []
        for e in base[kind]:
            if e["ClassName"] in MOVE_FROM_BASE:
                e = dict(e)
                e["Mod"] = MOD
                if MOVE_FROM_BASE[e["ClassName"]]:
                    e["Description"] = MOVE_FROM_BASE[e["ClassName"]]
                moved[kind].append(e)
            else:
                keep.append(e)
        base[kind] = keep
        moved_here = {e["ClassName"] for e in moved[kind]}
        moved[kind] += [e for e in existing.get(kind) or []
                        if e["ClassName"] in MOVE_FROM_BASE and e["ClassName"] not in moved_here]
    if sum(len(v) for v in moved.values()) != len(MOVE_FROM_BASE):
        sys.exit("not every entry to move was found in Base.gamedata or Dragontopia.gamedata")

    sections = {
        "Creatures": moved["Creatures"] + CREATURES,
        "Engrams": moved["Engrams"] + ENGRAMS,
        "Items": moved["Items"] + ITEMS,
        "MapSpawners": moved["MapSpawners"] + SPAWNERS,
        "SupplyCrates": CRATES,
        "Inventories": INVENTORIES,
    }

    # every class must exist on the server and be new to the game data
    known = set()
    for name in os.listdir(folder):
        if name.endswith(".gamedata") and name != "Dragontopia.gamedata":
            d = base if name == "Base.gamedata" else load(os.path.join(folder, name))
            for kind in ("Creatures", "Engrams", "Items", "MapSpawners", "SupplyCrates", "Inventories"):
                known.update(e["ClassName"].lower() for e in d.get(kind) or [])
    problems = []
    for kind, entries in sections.items():
        seen = set()
        for e in entries:
            c = e["ClassName"].lower()
            if c not in server:
                problems.append(f"not on the server: {e['ClassName']}")
            if c in known:
                problems.append(f"already in the game data: {e['ClassName']}")
            if c in seen:
                problems.append(f"duplicate: {e['ClassName']}")
            seen.add(c)
    if problems:
        sys.exit("\n".join(problems))

    lost_colony = load(os.path.join(folder, "LostColony.gamedata"))
    dragontopia = {k: lost_colony[k] for k in ("Application", "Version")}
    dragontopia["Created"] = "2026-12-11T00:00:00.0000000Z"
    dragontopia.update(sections)

    for kind, entries in sections.items():
        print(kind, len(entries))
    new_dragontopia, new_base = dump(dragontopia), dump(base)
    unchanged = (os.path.exists(dragontopia_path) and open(dragontopia_path, "rb").read() == new_dragontopia
                 and new_base == base_raw)
    if check or unchanged:
        print("unchanged" if unchanged else "would change (run without --check to write)")
        return
    open(dragontopia_path, "wb").write(new_dragontopia)
    open(base_path, "wb").write(new_base)
    print("written")


if __name__ == "__main__":
    main()
