"""Compare the config keys an ASA server build reads with the ones the manager writes.

usage: python -I config_keys.py <server folder> [--baseline <file>] [--save <file>] [--wiki] [--dump <file>]
e.g.:  python -I tools\\ServerConfig\\config_keys.py "<server folder>" > $env:TEMP\\keys.txt

<server folder> is the server's install folder (the one with ShooterGame and steamapps), or the server exe itself.
Nothing is run: the exe is only read.

  Game.ini       every property of the game mode class, from the UE5 reflection tables in the exe. The config ones
                 are what the server reads from Game.ini [/Script/ShooterGame.ShooterGameMode]; it reads some of the
                 others (and MaxActiveOutposts-style config ones) from GameUserSettings.ini [ServerSettings] by name.
  GameUserSettings.ini and launch options
                 the server reads these with GConfig and FParse, so their names are UTF-16 string literals in the exe,
                 and one function's literals sit together: the strings near the keys and options the manager already
                 writes are the candidates. A key read in a new function, away from all of those, isn't seen.

Prints:
  1. what changed since the baseline (default: baseline.txt next to this script): game mode properties added,
     removed or changed, and new strings near the manager's keys,
  2. the game mode's config properties the manager doesn't write,
  3. strings near the manager's GameUserSettings keys and launch options that it doesn't write,
  4. keys the manager writes that the server doesn't seem to read.
--save writes this build's baseline (to commit with the manager's changes for it). --wiki marks each name with the
ARK wiki's "inASA" value from its Server configuration page; only the page name is sent. --dump writes every UTF-16
string with its offset. Prints names, never paths.
"""
import argparse
import json
import mmap
import os
import re
import struct
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_CS = os.path.join(HERE, "..", "..", "src", "ARKServerManager", "Lib", "ServerProfile.cs")
BASELINE = os.path.join(HERE, "baseline.txt")
SERVER_EXE = os.path.join("ShooterGame", "Binaries", "Win64", "ArkAscendedServer.exe")
APP_MANIFEST = os.path.join("steamapps", "appmanifest_2430930.acf")
WIKI_API = "https://ark.wiki.gg/api.php"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; config-keys-check)"}

# FPropertyParams: name pointer at +0, EPropertyFlags (uint64) at +16, EPropertyGenFlags (byte) at +24
GEN = {0x00: "byte", 0x01: "int8", 0x02: "int16", 0x03: "int", 0x04: "int64", 0x05: "uint16",
       0x06: "uint32", 0x07: "uint64", 0x0A: "float", 0x0B: "double", 0x0C: "bool", 0x0D: "softclass",
       0x11: "class", 0x12: "object", 0x14: "name", 0x15: "string", 0x16: "array", 0x17: "map", 0x18: "set",
       0x19: "struct", 0x1D: "text", 0x1E: "enum"}
CPF_CONFIG = 0x4000
CPF_GLOBALCONFIG = 0x40000
ANCHOR = "bDisableHexagonStore"  # a config property of the game mode, to find the class by

ASCII_IDENT = re.compile(rb"[A-Za-z_][A-Za-z0-9_]{2,127}")
KEYLIKE = re.compile(r"^-?[A-Za-z_][A-Za-z0-9_]{3,}=?$")
SAVE_WINDOW = 20  # strings kept on each side of the manager's keys in the baseline
NEAR_WINDOW = 12  # strings compared with it: fewer, so code that moved a little doesn't show as new
RUN_WINDOW = 6  # largest gap between the manager's keys in one run (section 3)


# --- the exe ------------------------------------------------------------------------------------------------------

class Exe:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        d = self.data
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        nsect = struct.unpack_from("<H", d, pe + 6)[0]
        optsize = struct.unpack_from("<H", d, pe + 20)[0]
        opt = pe + 24
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.sections = []
        for i in range(nsect):
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", d, opt + optsize + i * 40 + 8)
            self.sections.append((va, rawptr, rawsize))

    def off_to_va(self, off):
        for va, rawptr, rawsize in self.sections:
            if rawptr <= off < rawptr + rawsize:
                return self.image_base + va + (off - rawptr)
        return None

    def va_to_off(self, addr):
        rva = addr - self.image_base
        for va, rawptr, rawsize in self.sections:
            if va <= rva < va + rawsize:
                return rawptr + (rva - va)
        return None

    def qword(self, off):
        return struct.unpack_from("<Q", self.data, off)[0]

    def find_all(self, needle):
        pos = self.data.find(needle)
        while pos != -1:
            yield pos
            pos = self.data.find(needle, pos + 1)

    def has_ascii_name(self, name):
        return self.data.find(b"\0" + name.encode() + b"\0") != -1

    def cstr_at_va(self, addr):
        """The NUL-terminated identifier at a virtual address, or None."""
        off = self.va_to_off(addr)
        if off is None:
            return None
        m = ASCII_IDENT.match(self.data, off)
        if not m or self.data[m.end()] != 0:
            return None
        return m.group().decode()

    def prop_at(self, ptr):
        """(name, type, flags) of the FPropertyParams struct at a virtual address, or None."""
        off = self.va_to_off(ptr)
        if off is None or off + 32 > len(self.data):
            return None
        name = self.cstr_at_va(self.qword(off))
        if name is None:
            return None
        return name, GEN.get(self.data[off + 24] & 0x3F, hex(self.data[off + 24])), self.qword(off + 16)

    def class_properties(self, anchor):
        """(config name, [(name, type, flags)]) of the class that has the property named anchor.

        anchor's FPropertyParams struct -> the class's pointer array that holds it -> the FClassParams that points to
        the array: PropertyArray at +40, config name at +8, and (UE 5.1+) one uint32 bitfield at +56 with
        NumDependencySingletons:4, NumFunctions:11, NumProperties:11, NumImplementedInterfaces:6.
        """
        for soff in self.find_all(b"\0" + anchor.encode() + b"\0"):
            sva = self.off_to_va(soff + 1)
            for poff in self.find_all(struct.pack("<Q", sva)):
                if poff % 8:
                    continue
                for aoff in self.find_all(struct.pack("<Q", self.off_to_va(poff))):
                    if aoff % 8:
                        continue
                    start = aoff
                    while self.prop_at(self.qword(start - 8)):
                        start -= 8
                    for coff in self.find_all(struct.pack("<Q", self.off_to_va(start))):
                        cls = coff - 40
                        if cls % 8:
                            continue
                        count = (struct.unpack_from("<I", self.data, cls + 56)[0] >> 15) & 0x7FF
                        if count == 0:
                            continue
                        props = [self.prop_at(self.qword(start + 8 * i)) for i in range(count)]
                        if all(props) and any(p[2] & CPF_CONFIG for p in props):
                            return self.cstr_at_va(self.qword(cls + 8)), props
        return None, []

    def utf16_strings(self):
        """The UTF-16 string literals (printable ASCII, 3+ characters), in file order."""
        return [m.group().decode("utf-16-le")
                for m in re.finditer(rb"(?:[\x20-\x7e]\x00){3,}(?=\x00\x00)", self.data) if m.start() % 2 == 0]

    def utf16_dump(self):
        return [(m.start(), m.group().decode("utf-16-le"))
                for m in re.finditer(rb"(?:[\x20-\x7e]\x00){3,}(?=\x00\x00)", self.data) if m.start() % 2 == 0]

    def ark_version(self):
        """The "ArkVersion" value of the version resource, as the manager shows it, or "?"."""
        key = "ArkVersion".encode("utf-16-le") + b"\0\0"
        for m in re.finditer(re.escape(key) + rb"(?:\0\0)?((?:[0-9.]\0)+)", self.data):
            return m.group(1).decode("utf-16-le")
        return "?"


def server_paths(path):
    """(exe, install folder) from the install folder or the exe."""
    if os.path.isdir(path):
        return os.path.join(path, SERVER_EXE), path
    return path, os.path.abspath(os.path.join(os.path.dirname(path), "..", "..", ".."))


def build_id(install):
    try:
        with open(os.path.join(install, APP_MANIFEST), encoding="utf-8") as f:
            m = re.search(r'"buildid"\s+"(\d+)"', f.read())
            return m.group(1) if m else "?"
    except OSError:
        return "?"


# --- names ---------------------------------------------------------------------------------------------------------

def norm(name):
    """A name to compare: no case, no leading - or bool b, no trailing = (FParse::Value)."""
    name = name.strip("-=")
    if len(name) > 1 and name[0] == "b" and name[1].isupper():
        name = name[1:]
    return name.lower()


def manager_keys(path):
    """({ini file: keys}, launch / URL options) the manager writes, from ServerProfile.cs."""
    src = open(path, encoding="utf-8-sig").read()
    keys = {"Game": set(), "GameUserSettings": set(), "Engine": set()}
    attr = re.compile(r'\[IniFileEntry\(IniFiles\.(\w+),\s*IniSections\.(\w+),\s*ServerProfileCategory\.\w+'
                      r'(?:,\s*"([^"]*)")?')
    prop = re.compile(r'public\s+[\w<>\[\], ?]+?\s+(\w+)\s*\{')
    for a in attr.finditer(src):
        if a.group(2) == "Custom":
            continue
        name = a.group(3) or prop.search(src, a.end()).group(1)
        keys.setdefault(a.group(1), set()).add(name.split("[")[0])
    launch = set(re.findall(r'" -([A-Za-z][A-Za-z0-9]*)', src)) | set(re.findall(r'\?([A-Za-z]+)=', src))
    return keys, launch


def wiki_marks():
    """{norm(name): inASA} from the ARK wiki's Server configuration page."""
    url = WIKI_API + "?" + urllib.parse.urlencode(
        {"action": "parse", "page": "Server_configuration", "prop": "wikitext", "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as response:
        text = json.loads(response.read().decode("utf-8"))["parse"]["wikitext"]["*"]
    marks = {}
    for block in re.findall(r"\{\{Server config variable(.*?)\n\}\}", text, re.S):
        name = re.search(r"\|\s*name\s*=\s*([^\n|]+)", block)
        asa = re.search(r"\|\s*inASA\s*=\s*(\w+)", block)
        if name:
            # names like -ActiveEvent=<eventname>, ?AltSaveDirectoryName=<savedir_name>, ItemStatClamps[<n>]
            for n in re.split(r"[ ,/]+", name.group(1).strip()):
                n = re.split(r"[=<\[]", n.strip("?-"))[0]
                if n:
                    marks.setdefault(norm(n), asa.group(1) if asa else "?")
    return marks


def by_name(props):
    """{name: (type, config)}: one entry per name (an array's or map's own property comes after its element's, and
    a map's key is name_Key)."""
    out = {}
    for name, typ, flags in props:
        out[name] = (typ, bool(flags & (CPF_CONFIG | CPF_GLOBALCONFIG)))
    for name in [n for n in out if n.endswith("_Key") and n[:-4] in out]:
        del out[name]
    return out


def near(strings, anchors, window):
    """The key-like strings within window places of the anchors (indexes into strings)."""
    found = set()
    for i in anchors:
        for j in range(max(0, i - window), min(len(strings), i + window + 1)):
            if KEYLIKE.match(strings[j]):
                found.add(strings[j])
    return found


# --- the baseline --------------------------------------------------------------------------------------------------

def save_baseline(path, build, version, props, strings):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# ASA server build {build}, version {version}: the game mode's properties and the UTF-16 strings\n"
                f"# within {SAVE_WINDOW} of the manager's keys. Written by tools/ServerConfig/config_keys.py --save.\n")
        f.write("[GameMode]\n")
        for name in sorted(props, key=str.lower):
            typ, config = props[name]
            f.write(f"{name}\t{typ}\t{'config' if config else '-'}\n")
        f.write("[Strings]\n")
        for s in sorted(strings, key=lambda s: (s.lower(), s)):
            f.write(s + "\n")


def load_baseline(path):
    header, props, strings, section = "", {}, set(), None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("#"):
                header = header or line.lstrip("# ").split(":")[0]
            elif line in ("[GameMode]", "[Strings]"):
                section = line
            elif section == "[GameMode]":
                name, typ, config = line.split("\t")
                props[name] = (typ, config == "config")
            elif section == "[Strings]" and line:
                strings.add(line)
    return header, props, strings


# --- the report ----------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Compare an ASA server build's config keys with the manager's.")
    ap.add_argument("server", help="the server's install folder, or its exe")
    ap.add_argument("--profile-cs", default=PROFILE_CS, help="the manager's ServerProfile.cs")
    ap.add_argument("--baseline", default=BASELINE, help="the baseline to compare with (default: baseline.txt here)")
    ap.add_argument("--save", help="write this build's baseline to this file")
    ap.add_argument("--wiki", action="store_true", help="mark names with the ARK wiki's inASA value")
    ap.add_argument("--dump", help="write every UTF-16 string with its offset to this file")
    args = ap.parse_args()

    exe_path, install = server_paths(args.server)
    exe = Exe(exe_path)
    build, version = build_id(install), exe.ark_version()
    keys, launch = manager_keys(args.profile_cs)
    written = {norm(k) for ks in keys.values() for k in ks} | {norm(k) for k in launch}
    marks = wiki_marks() if args.wiki else None

    def mark(name):
        if marks is None:
            return ""
        w = marks.get(norm(name))
        return f"wiki inASA={w}" if w else "not on wiki"

    def done(name):
        return "written" if norm(name) in written else ""

    print(f"ASA server build {build}, version {version}")
    print(f"manager: {len(keys['Game'])} Game.ini keys, {len(keys['GameUserSettings'])} GameUserSettings keys, "
          f"{len(launch)} launch / URL options")

    config_name, prop_list = exe.class_properties(ANCHOR)
    if not prop_list:
        raise SystemExit(f"no class with a property {ANCHOR} found: the reflection layout may have changed")
    props = by_name(prop_list)
    prop_norm = {norm(n): (t, c) for n, (t, c) in props.items()}
    strings = exe.utf16_strings()
    if args.dump:
        with open(args.dump, "w", encoding="utf-8") as f:
            for off, s in exe.utf16_dump():
                f.write(f"{off:#x}\t{s}\n")
    anchors = [i for i, s in enumerate(strings) if norm(s) in written]
    print(f"game mode class (config '{config_name}'): {len(props)} properties, "
          f"{sum(c for _, c in props.values())} config; {len(strings)} UTF-16 strings")

    def describe(name):
        t = prop_norm.get(norm(name))
        kind = f"{t[0]}{' config' if t[1] else ''}" if t else "-"
        return f"    {name:50} {kind:14} {done(name):8} {mark(name)}".rstrip()

    # 1. changes since the baseline
    if args.baseline and os.path.exists(args.baseline):
        header, old_props, old_strings = load_baseline(args.baseline)
        print(f"\n1. Changes since the baseline ({header})")
        added = sorted((n for n in props if n not in old_props), key=str.lower)
        removed = sorted((n for n in old_props if n not in props), key=str.lower)
        changed = sorted((n for n in props if n in old_props and props[n] != old_props[n]), key=str.lower)
        print(f"  game mode properties added: {len(added)}")
        for n in added:
            print(describe(n))
        print(f"  game mode properties removed: {len(removed)}")
        for n in removed:
            print(f"    {n:50} {old_props[n][0]}{' config' if old_props[n][1] else ''} {done(n)}".rstrip())
        print(f"  game mode properties changed: {len(changed)}")
        for n in changed:
            (ot, oc), (nt, nc) = old_props[n], props[n]
            print(f"    {n:50} {ot}{' config' if oc else ''} -> {nt}{' config' if nc else ''} {done(n)}".rstrip())
        # only the anchors that were there before, so keys the manager added since don't bring their neighbours
        old_anchors = [i for i in anchors if strings[i] in old_strings]
        new_strings = sorted(near(strings, old_anchors, NEAR_WINDOW) - old_strings, key=str.lower)
        print(f"  new strings near the manager's keys: {len(new_strings)}")
        for s in new_strings:
            print(describe(s))
    else:
        print("\n1. No baseline to compare with")

    # 2. Game.ini
    missing = sorted((n for n, (t, c) in props.items() if c and norm(n) not in written), key=str.lower)
    print(f"\n2. Config properties of the game mode the manager doesn't write: {len(missing)}")
    for n in missing:
        print(describe(n))

    # 3. runs of the manager's GameUserSettings keys and launch options
    gus = {norm(k) for k in keys["GameUserSettings"]} | {norm(k) for k in launch}
    hits = [i for i, s in enumerate(strings) if norm(s) in gus]
    runs, run = [], []
    for i in hits:
        if run and i - run[-1] > RUN_WINDOW:
            runs.append(run)
            run = []
        run.append(i)
    if run:
        runs.append(run)
    runs = [r for r in runs if len(r) >= 3]
    print(f"\n3. Strings near the manager's GameUserSettings keys and launch options that it doesn't write "
          f"({len(runs)} runs of 3+ keys)")
    listed = set()
    for r in runs:
        first, last = max(0, r[0] - RUN_WINDOW), min(len(strings) - 1, r[-1] + RUN_WINDOW)
        names = []
        for j in range(first, last + 1):
            s = strings[j]
            if KEYLIKE.match(s) and norm(s) not in written and s not in listed:
                names.append(s)
                listed.add(s)
        print(f"  {len(r)} keys, {strings[r[0]]} ... {strings[r[-1]]}: {len(names)} not written")
        for s in names:
            print(describe(s))

    # 4. what the manager writes that the server doesn't seem to read
    utf16_norm = {norm(s) for s in strings}
    # (the game content, such as a map's blueprints, can read keys too; it's compressed in the paks, so not searched)
    not_in_exe = "not in the exe (a map's blueprints could still read it)"
    print("\n4. Keys the manager writes that the server doesn't seem to read")
    print("  Game.ini keys that aren't config properties of the game mode:")
    for k in sorted(keys["Game"], key=str.lower):
        t = props.get(k)
        if t and t[1]:
            continue
        how = ("UTF-16 literal (read by name)" if norm(k) in utf16_norm
               else "game mode property without the config flag" if t
               else "a property of another class" if exe.has_ascii_name(k) else not_in_exe)
        print(f"    {k:50} {how}")
    print("  GameUserSettings keys and launch options with no UTF-16 literal or game mode property:")
    for k in sorted(keys["GameUserSettings"] | keys["Engine"] | launch, key=str.lower):
        if norm(k) in utf16_norm or norm(k) in prop_norm:
            continue
        print(f"    {k:50} {'a property of another class' if exe.has_ascii_name(k) else not_in_exe}")

    if args.save:
        save_baseline(args.save, build, version, props, near(strings, anchors, SAVE_WINDOW))
        print("\nbaseline saved")


if __name__ == "__main__":
    main()
