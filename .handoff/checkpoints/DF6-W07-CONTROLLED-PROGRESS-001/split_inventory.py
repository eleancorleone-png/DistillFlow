"""Offline x64 COFF reference graph for exactly the named Q04 build inputs.
No linker, loader, subprocess, identity, authority or enrollment operation.
A directed edge is an external reference, NOT evidence of runtime behavior.
"""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import json
import sys

P = json.loads(Path(__file__).with_name("build-pins.json").read_bytes())
ATTEMPT = "df_nc05_native_attempt_frozen_fixture_once_r1"
ENTRY = {"main", "wmain", "WinMain", "wWinMain"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path, pin):
    require(not path.is_symlink() and path.is_file(), "FILE")
    data = path.read_bytes()
    require(sha256(data).hexdigest() == pin, "DIGEST:" + path.name)
    return data


def externals(b):
    # Only plain MSVC AMD64 COFF, no libraries, LTCG, BigObj or PE.
    require(len(b) >= 20, "HEADER")
    machine, ns, _, start, count, opt, _ = unpack_from("<HHIIIHH", b)
    end = start + 18 * count
    require(machine == 0x8664 and ns and not opt and count and
            20 + 40 * ns <= start and end + 4 <= len(b), "COFF")
    size, = unpack_from("<I", b, end)
    require(4 <= size <= len(b) - end, "STRINGS")
    defs, refs = set(), set()
    i = 0
    while i < count:
        name, value, sec, _, kind, aux = unpack_from("<8sIhHBB", b, start + 18*i)
        i += 1 + aux
        require(i <= count, "AUX")
        if kind not in (2, 105):
            continue
        if name[:4] == bytes(4):
            off, = unpack_from("<I", name, 4)
            require(4 <= off < size, "OFFSET")
            stop = b.find(b"\0", end + off, end + size)
            require(stop > end + off, "NAME")
            name = b[end+off:stop]
        symbol = name.split(b"\0", 1)[0].decode("ascii")
        if not (symbol.startswith("df_") or symbol in ENTRY or symbol == "__imp_sodium_init"):
            continue
        require(kind == 2 and 0 <= sec <= ns and (sec or value == 0), "NOT_STRONG_OR_UNDEF")
        if sec:
            flags, = unpack_from("<I", b, 20 + 40*(sec-1) + 36)
            require(not flags & 0x1000 and symbol not in defs, "COMDAT_OR_DUPLICATE")
            defs.add(symbol)
        else:
            refs.add(symbol)
    return defs, refs


def graph(objects, names):
    require(len(names) == len(set(names)), "REPEATED_OBJECT")
    providers, users = {}, {}
    for name in names:
        defs, refs = objects[name]
        for s in sorted(defs):
            require(s not in providers, "MULTIDEF:" + s)
            providers[s] = name
        for s in refs:
            users.setdefault(s, []).append(name)
    edges = {name: set() for name in names}
    for s in users.keys() & providers.keys():
        for source in users[s]:
            edges[source].add(providers[s])
    entries = {s: providers[s] for s in providers.keys() & ENTRY}
    visited, pending = set(), list(entries.values())
    while pending:
        current = pending.pop()
        if current not in visited:
            visited.add(current)
            pending.extend(edges[current])
    missing = {s: sorted(users[s]) for s in users.keys() - providers.keys() if s.startswith("df_")}
    return dict(entries=entries, edges={n: sorted(to) for n, to in edges.items()},
                not_reached_from_entry=sorted(set(names)-visited),
                project_undef=missing,
                project_undef_from_entry=sorted(s for s, origins in missing.items() if visited.intersection(origins)),
                attempt_provider=providers.get(ATTEMPT), attempt_users=sorted(users.get(ATTEMPT, [])))


def inspect(paths, source_dir):
    require(set(paths) == set(P["pins"]), "INPUT_SET")
    objects = {}
    for name, path in paths.items():
        require(path.name == name, "NAME")
        objects[name] = externals(read(path, P["pins"][name]))
    for role, name in (("controller", "controller_transport_entry_r1"), ("executor", "executor_entry_r2")):
        entry = P["entries"][role]
        require(P["pins"][name+".obj"] == entry["sha256"], "PIN_CONFLICT")
        read(source_dir/(name+".c"), entry["source_sha256"])
    result = {r: graph(objects, names) for r, names in P["roles"].items()}
    for r, item in result.items():
        require(item["project_undef"] == {s: [n] for s, n in P["ports"][r].items()}, "PORT_DRIFT:"+r)
    require("__imp_sodium_init" in objects["executor_entry_r2.obj"][1], "INIT_IMPORT")
    return dict(source=P["source"], objects=len(objects), roles=result,
                scope="pinned_partial_coff_df_references_only", action="read_only",
                authority=False, run=False, qualified=False, link_verified=False)


def inputs(manifest):
    # Private local manifest only: array of explicitly supplied artifact paths.
    values = json.loads(Path(manifest).read_bytes())
    require(type(values) is list and all(type(v) is str for v in values), "MANIFEST")
    paths = {Path(v).name: Path(v) for v in values}
    require(len(paths) == len(values), "DUPLICATE_BASENAME")
    return paths


if __name__ == "__main__":
    print(json.dumps(inspect(inputs(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True))
