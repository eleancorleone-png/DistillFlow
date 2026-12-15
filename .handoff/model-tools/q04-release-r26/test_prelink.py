"""python -I -S -B test_prelink.py [absolute-path-to-x64-cl.exe] [--details]
Data-only COFF shapes. No functional provider, key, executable or release evidence.
"""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
v = runpy.run_path(str(HERE / "prelink.py"))
check, validate, cp = v["require"], v["validate"], v["CP"]


def historical(path, pin, names, **ns):
    data = (HERE.parent / path).read_bytes().replace(b"\r\n", b"\n")
    check(sha256(data).hexdigest() == pin, path)
    tree = ast.parse(data)
    tree.body = [n for n in tree.body if
                 (isinstance(n, ast.FunctionDef) and n.name in names) or
                 (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                  and n.targets[0].id in names)]
    exec(compile(tree, path, "exec"), ns)
    return ns


def fixture(role):
    objects, bindings = {}, []
    for symbol, (owner, *users) in v["PROFILES"][role].items():
        if not owner:
            owner = f"shape{len(bindings)}.obj"
            bindings.append((symbol, owner))
        objects.setdefault(owner, (set(), set()))[0].add(symbol)
        for user in users:
            objects.setdefault(user, (set(), set()))[1].add(symbol)
    if role == "executor":
        for name in (v["EX"], v["CU"], v["EN"]):
            objects[name][1].add(v["INIT"])
    return objects, tuple(bindings)


def compile_shapes(w, cl, shapes):
    # All tracked symbols (even wmain) are data, never callable implementations.
    for i, (defs, refs) in enumerate(shapes):
        src = [f"int {s} = 1;" for s in sorted(defs)]
        src += [f"extern int {s};" for s in sorted(refs)]
        src += [f"int *shape_{i}_{j} = &{s};" for j, s in enumerate(sorted(refs))]
        (w / f"s{i}.c").write_text("\n".join(src + [f"int marker_{i} = 1;"]), encoding="ascii")
    env = dict(os.environ, TEMP=str(w), TMP=str(w))
    for key in ("CL", "_CL_", "LINK", "_LINK_"):
        env.pop(key, None)
    proc = subprocess.run([cl, "/nologo", "/c", "/TC", "/Od", "/Zl", "/W0",
                           *(f"s{i}.c" for i in range(len(shapes)))],
                          cwd=w, env=env, capture_output=True, timeout=60)
    check(proc.returncode == 0, (proc.stdout + proc.stderr).decode(errors="replace"))
    return [(w / f"s{i}.obj").read_bytes() for i in range(len(shapes))]


def test(cl):
    r15 = historical("q04-controller-r15/run.py",
        "d217aae32467faef50660e91a4ea12ddc30f0b4e2e50770085ac84949ace6221",
        {"EXEC", "PROVIDER"})
    r16 = historical("q04-controller-r15/closure_r16.py",
        "32386ddc68f628f94def005bc98c91973d2b5a428ce1f2e9d0e58d6b72b6d6f0",
        {"ROOT_LEASE", "OBS", "CONTROL", "ATTEMPT", "verify", "negatives"}, CP=cp, check=check)
    pending = historical("q04-enrollment-r25/run.py",
        "061eea6c78919830318fe80c459f6d89421910a292f78758935014da175f85ef",
        {"FRAME", "CU", "EN", "PENDING"})["PENDING"]
    vetoes = r16["negatives"]()
    with patch.object(Path, "read_bytes", return_value=b"invalid") as read:
        try:
            v["_parser"]()
        except ValueError as err:
            check(str(err) == "PARSER_PIN", err)
        else:
            raise AssertionError("parser pin bypass")
        read.assert_called_once()
    parser = Path(cp["graph"].__code__.co_filename).read_bytes()
    with patch.object(Path, "read_bytes", side_effect=[parser, b"invalid"]) as read:
        check(v["_parser"]()["ATTEMPT"] == cp["ATTEMPT"], "parser changed")
        read.assert_called_once()

    fixtures = {role: fixture(role) for role in v["PROFILES"]}
    shapes = [shape for objects, _ in fixtures.values() for shape in objects.values()]
    ex, bindings = fixtures["executor"]
    port, owner = bindings[0]
    entry, ipc, attempt = v["EX"], v["IPC"], v["ATTEMPT"]
    variants = {
        "extra_entry": (owner, {port, "main"}, set()),
        "double_entry": (owner, {port, "wmain"}, set()),
        "double_attempt": (owner, {port, attempt}, set()),
        "absent_owner": (owner, set(), set()),
        "extra_export": (owner, {port, "df_extra"}, set()),
        "unresolved": (owner, {port}, {"df_missing"}),
        "import_alias": (owner, {port}, {"__imp_df_wrong"}),
        "bad_consumer": (entry, {"wmain"}, ex[entry][1] | {port}),
        "missing_init": (entry, {"wmain"}, ex[entry][1] - {v["INIT"]}),
        "missing_edge": (entry, {"wmain"}, ex[entry][1] - {attempt}),
        "wrong_attempt": (ipc, ex[ipc][0] - {attempt}, ex[ipc][1]),
        "moved_attempt": (owner, {port, attempt}, set()),
        "swapped_entry": (entry, set(), ex[entry][1]),
        "moved_entry": (owner, {port, "wmain"}, set()),
        "stub": (owner, {port}, set()),
        "observer_entry": (v["CUT"], {"df_q04_observer_private_cut_r1", "wmain"}, set()),
    }
    shapes.extend((d, r) for _, d, r in variants.values())
    with TemporaryDirectory(dir=HERE) as tmp:
        raw = iter(compile_shapes(Path(tmp), cl, shapes))

    def test_config(role, blobs, owners):
        return role, tuple((n, sha256(b).hexdigest()) for n, b in blobs), owners

    cases, failures = {}, {}
    for role, (objects, owners) in fixtures.items():
        blobs = tuple((n, next(raw)) for n in objects)
        config = test_config(role, blobs, owners)
        cases[role] = blobs, config
        result = validate(role, blobs, approved=config)
        check(result["candidate_link_eligible"] and not any(result[k] for k in
              ("qualified", "link_verified", "production_bound", "nc05_run", "accepted")), result)
        base = {n: cp["externals"](b) for n, b in blobs if n in v["CORE"]}
        ports = result["base_ports"]
        if role == "executor":
            check(ports == pending and len(base) == 7, "R25 drift")
            for i, symbol in enumerate(r15["EXEC"][:4]):
                provider, user = (v["EN"], v["LEND"]) if i < 2 else (v["CU"], v["REG"])
                check(symbol in base[provider][0] and symbol in base[user][1], symbol)
        if role == "controller":
            provider = r15["PROVIDER"]
            roots = {s: [v["SLOT"] if i < 4 else v["LIFE"]] for i, s in enumerate(provider)}
            del roots[provider[0]]
            roots[provider[1]] = sorted([v["PROT"], v["SLOT"]])
            roots[r16["ROOT_LEASE"]] = [v["PROT"]]
            check(ports == roots, "R16 controller drift")
        r16["verify"](base, "controller16" if role == "controller" else role, ports)

    blobs, config = cases["executor"]
    role, pins, owners = config
    edits = {k: (n, next(raw)) for k, (n, _, _) in variants.items()}

    def reject(label, reason, data=blobs, policy=config, kind=role):
        res = validate(kind, data, approved=policy)
        check(not res["candidate_link_eligible"] and res["error"].split(":")[0] == reason,
              (label, res))
        failures[label] = res["error"]

    reject("absent_approval", "NO_APPROVAL", policy=None)
    reject("wrong_role", "APPROVED_ROLE", kind="controller")
    reject("unknown_role", "ROLE", kind="test")
    reject("mutable", "PIN", policy=(role, list(pins), owners))
    reject("mutable_bytes", "OBJECT", ((entry, bytearray(blobs[0][1])),) + blobs[1:])
    reject("reused_digest", "PIN_VALUE", policy=(role, ((entry, pins[1][1]),) + pins[1:], owners))
    reject("duplicate_input", "DUPLICATE_OBJECT", blobs + blobs[:1])
    reject("missing_input", "OBJECT_SET", blobs[1:])
    reject("unknown_input", "OBJECT_SET", blobs + (("other.obj", b""),))
    reject("duplicate_pin", "DUPLICATE_PIN", policy=(role, pins + pins[:1], owners))
    reject("missing_pin", "PIN_SET", policy=(role, pins[1:], owners))
    reject("unknown_pin", "PIN_SET", policy=(role, pins + (("x.obj", "0"*64),), owners))
    reject("duplicate_owner", "DUPLICATE_OWNER", policy=(role, pins, owners + owners[:1]))
    reject("five_unbound", "BINDING_SET", tuple(p for p in blobs if p[0] in v["CORE"]),
           (role, tuple(p for p in pins if p[0] in v["CORE"]), ()))
    reject("unknown_owner", "BINDING_SET", policy=(role, pins, owners + (("df_extra", owner),)))
    reject("cross_role", "BINDING_OWNER", policy=(role, pins, ((port, v["CTL"]),) + owners[1:]))
    reject("swapped_owners", "SYMBOL_OWNERS", policy=(role, pins,
           ((port, owners[1][1]), (owners[1][0], owner)) + owners[2:]))
    stub = edits["stub"][1]
    check(cp["externals"](stub) == cp["externals"](dict(blobs)[owner]), "stub shape")
    reject("renamed_stub", "DIGEST", tuple(dict(blobs + (edits["stub"],)).items()))
    for label, reason in {
        "extra_entry": "SYMBOL_OWNERS", "double_entry": "MULTIDEF", "double_attempt": "MULTIDEF",
        "absent_owner": "UNRESOLVED", "extra_export": "SYMBOL_OWNERS", "unresolved": "UNRESOLVED",
        "import_alias": "REFERENCES", "bad_consumer": "PORT_CONSUMERS", "missing_init": "REFERENCES",
        "missing_edge": "REFERENCES", "wrong_attempt": "SYMBOL_OWNERS",
        "swapped_entry": "SYMBOL_OWNERS",
        "observer_entry": "SYMBOL_OWNERS", "malformed": "HEADER",
    }.items():
        kind = "observer" if label == "observer_entry" else role
        original, (_, _, assignments) = cases[kind]
        changed = dict(original)
        changed.update([edits.get(label, (owner, b""))])
        if label == "wrong_attempt":
            changed.update([edits["moved_attempt"]])
        if label == "swapped_entry":
            changed.update([edits["moved_entry"]])
        data = tuple(changed.items())
        reject(label, reason, data, test_config(kind, data, assignments), kind)
    return dict(status="passed_synthetic_only", coff_objects=len(shapes), roles=sorted(cases),
                r16_vetoes=vetoes, r25_pending=sorted(pending), rejected=failures,
                **validate("executor", ()))


if __name__ == "__main__":
    args = sys.argv[1:]
    details = args[-1:] == ["--details"]
    if details:
        args.pop()
    check(len(args) <= 1, __doc__)
    compiler = args[0] if args else shutil.which("cl.exe")
    check(compiler and Path(compiler).is_absolute(), "supply the absolute x64 cl.exe path")
    report = test(compiler)
    if not details:
        for key in ("r16_vetoes", "r25_pending", "rejected"):
            report[key] = len(report[key])
    print(json.dumps(report, sort_keys=True))
