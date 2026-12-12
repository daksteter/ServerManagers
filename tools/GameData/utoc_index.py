"""List the asset paths in UE5 IoStore .utoc directory indexes.

usage: python -I utoc_index.py <Paks folder> <output file>
Writes one line per file: <utoc name>\t<path>.
"""
import os
import struct
import sys

MAGIC = b"-==--==--==--==-"
FLAG_ENCRYPTED, FLAG_SIGNED, FLAG_INDEXED = 2, 4, 8
NONE = 0xFFFFFFFF


def read_fstring(data, pos):
    (length,) = struct.unpack_from("<i", data, pos)
    pos += 4
    if length == 0:
        return "", pos
    if length < 0:
        size = -length * 2
        return data[pos:pos + size - 2].decode("utf-16-le"), pos + size
    return data[pos:pos + length - 1].decode("latin-1"), pos + length


def read_index(path):
    data = open(path, "rb").read()
    if data[:16] != MAGIC:
        raise ValueError("not a .utoc")
    version = data[16]
    (header_size, entry_count, block_count, block_size, method_count, method_length, _cbs, dir_index_size,
     _partitions) = struct.unpack_from("<9I", data, 20)
    flags = data[80]
    (seed_count,) = struct.unpack_from("<I", data, 84)
    (no_hash_count,) = struct.unpack_from("<I", data, 96)

    pos = header_size
    pos += entry_count * 12  # chunk ids
    pos += entry_count * 10  # offsets / lengths
    if version >= 4:
        pos += seed_count * 4
    if version >= 5:
        pos += no_hash_count * 4
    pos += block_count * block_size
    pos += method_count * method_length
    if flags & FLAG_SIGNED:
        (hash_size,) = struct.unpack_from("<i", data, pos)
        pos += 4 + hash_size * 2 + block_count * 20
    if not flags & FLAG_INDEXED or dir_index_size == 0:
        return []
    if flags & FLAG_ENCRYPTED:
        raise ValueError("encrypted directory index")

    index = data[pos:pos + dir_index_size]
    p = 0
    mount, p = read_fstring(index, p)
    (dir_count,) = struct.unpack_from("<i", index, p)
    p += 4
    dirs = [struct.unpack_from("<4I", index, p + i * 16) for i in range(dir_count)]
    p += dir_count * 16
    (file_count,) = struct.unpack_from("<i", index, p)
    p += 4
    files = [struct.unpack_from("<3I", index, p + i * 12) for i in range(file_count)]
    p += file_count * 12
    (string_count,) = struct.unpack_from("<i", index, p)
    p += 4
    strings = []
    for _ in range(string_count):
        s, p = read_fstring(index, p)
        strings.append(s)

    paths = []
    stack = [(0, mount.rstrip("/"))]
    while stack:
        d, prefix = stack.pop()
        name, first_child, _next_sibling, first_file = dirs[d]
        folder = prefix if name == NONE else f"{prefix}/{strings[name]}"
        f = first_file
        while f != NONE:
            fname, next_file, _ = files[f]
            paths.append(f"{folder}/{strings[fname]}")
            f = next_file
        c = first_child
        while c != NONE:
            stack.append((c, folder))
            c = dirs[c][2]
    return paths


def main():
    paks, out = sys.argv[1], sys.argv[2]
    total = 0
    with open(out, "w", encoding="utf-8") as w:
        for name in sorted(os.listdir(paks)):
            if not name.endswith(".utoc"):
                continue
            try:
                paths = read_index(os.path.join(paks, name))
            except Exception as ex:  # report and go on
                print(f"{name}: {ex}")
                continue
            for p in paths:
                w.write(f"{name}\t{p}\n")
            total += len(paths)
            print(f"{name}: {len(paths)}")
    print("total", total)


if __name__ == "__main__":
    main()
