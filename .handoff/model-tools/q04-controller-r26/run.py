"""Q04 R26 | MSVC x64 build only. No role execution or unverified providers.

python -I -B -S run.py sqlite.zip sodium.zip dev_checkout [fresh_local_dir]

Three separate linkable static components, NOT commissioned role images.
A checked negative link is a diagnostic, not a positive link. The observer
link is private, without a user role entry or exports. No binary is deployed or loaded.
The optional directory is usable only with a completion receipt whose
payload hashes have been independently checked. Never continue a partial
build. Source pins use canonical LF, binary pins are byte-exact.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import struct
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = "cddeebd35eace168aa3a3255d979c13ab67ef0bd"
# CP001 and the portable reader are rechecked by closure_r16 on import.
TOOLS = {
    "q04-controller-r15/run.py": "d217aae32467faef50660e91a4ea12ddc30f0b4e2e50770085ac84949ace6221",
    "q04-controller-r15/closure_r16.py": "32386ddc68f628f94def005bc98c91973d2b5a428ce1f2e9d0e58d6b72b6d6f0",
    "q04-controller-r15/inputs.json": "bff9d62a6f35c685ebe3a06b97f0eb8c0591c26b1d82d1d2f8c1bd39ea408565",
    "q04-custody-r24/run.py": "13ae5477973eb521f3fa4d97d8a00c192fd5969efb932fd1058456331c6c6b3f",
    "q04-enrollment-r25/run.py": "061eea6c78919830318fe80c459f6d89421910a292f78758935014da175f85ef",
}
INPUTS = {
    "q04-controller-r15/channel_join_r15.inc": "e8ec907aadd78b5b169f6eeb254367ffe1b7a3c71eae1074191d9d0aab48ccda",
    "q04-controller-r15/observer_r16.c": "c6575cfa5377b1379be928327a3ff6918c829249eec9cc6e40387359dfd64790",
    "q04-controller-r15/observer_r16.h": "02acb4ad93a41544e77ebb7b4ddb25796788fd45fe352de26808426caf1f6504",
    "q04-controller-r15/peer_hold_r15.inc": "20a53c80ef6948f029b5ea8c5b3de6f7904c1707c4a63484831471503633b413",
    "q04-controller-r15/protected_r16.c": "a60096492b1740617ddd6b18f0dc390caf61eabb964e0c375713d0760f97fb83",
    "q04-controller-r15/protected_r16.h": "f3c50f2ef678045ea38ecf0c40b44ef6c42044e0ae4649482712fb8160ed4b8b",
    "q04-controller-r15/slot_r15.c": "ca914029a9643b0c48e127c945b4afbc4e75eefcd79b73d0701e556a3ecace27",
    "q04-controller-r15/slot_r15.h": "37122d04586772affca950a6711b6dad3d944b56f2fc447be14aa80376f88a78",
    "q04-custody-r24/custody_r24.c": "37924cf15add7629db14f1fc0b80d5fa8135c930b5a37d690ff10bcd561a3490",
    "q04-custody-r24/custody_r24.h": "e9c5c7fbb1f0e45c412fce9d5806ba691655f783ce90cd5ce31d50fcdfb3e0db",
    "q04-enrollment-r25/enrollment_r25.c": "9484681ea8b480f9d42792e2c4040990cb409107ea00adc0250b7d54a45c2d89",
    "q04-enrollment-r25/enrollment_r25.h": "b84f5553ee090af47016450ea88c44fc8e2c1f9717fa8c200a94110f734cb85d",
}
SERVER = ["server_lifecycle.obj"]
SLOT = ["slot_r15.obj"]
CTRL = {
    "df_nc05_authority_read_lease_r16": ["protected_r16.obj"],
    "df_nc05_protected_reject_slot_r1": ["protected_r16.obj", *SLOT],
    "df_nc05_protected_nc05_only_at_use_r1": SLOT,
    "df_nc05_protected_retire_controller_r1": SLOT,
    "df_nc05_protected_server_snapshot_r1": SERVER,
    "df_nc05_protected_server_retire_r1": SERVER,
}
ABI = "providers_r26.h"
SODIUM = "libsodium/x64/Release/v143/dynamic/"
LIBS = {
    "controller": ["bcrypt.lib", "advapi32.lib", "OneCore.lib"],
    "executor": ["libsodium.lib", "bcrypt.lib", "advapi32.lib"],
    "observer": ["kernel32.lib", "msvcrt.lib", "vcruntime.lib", "ucrt.lib"],
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, pin):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    require(sha(data) == pin, path.name)
    return data


def stage(w, dev, prev, custody):
    tools = dev / ".handoff/model-tools"
    pins = json.loads(checked(tools / "q04-controller-r15/inputs.json",
                              TOOLS["q04-controller-r15/inputs.json"]))
    # R21 cursor replaces CP004's original registrar reader. Never stage the
    # synthetic windows.h, a test driver, or other alternate implementation.
    exclude = {"windows.h", "nc05_consume.py",
               "nc05_held_registration_review_r2_c5287_candidate.c",
               "libsodium-msvc-vendor-package-pin-r1.json"}
    source = {p: h for p, h in pins.items() if Path(p).name not in exclude}
    source.update({".handoff/" + p: h for p, h in custody["PINS"].items()})
    source.update({".handoff/model-tools/" + p: h for p, h in INPUTS.items()})
    headers = []
    for path, digest in source.items():
        target = Path(path).name
        if target in ("nc05_held_registration_review_r1.h",
                      "nc05_trusted_registration_read_lease_r1.h"):
            target = Path(path).parent.name + "/" + target
        data = checked(dev / path, digest)
        out = w / target
        out.parent.mkdir(exist_ok=True)
        require(not out.exists(), "duplicate source: " + target)
        out.write_bytes(data)
        if target.endswith(".h"):
            headers.append(target)
        if target == "nc05_native_fixed_port_r1.h":
            nested = Path(path).parent.name + "/" + target
            (w / nested).parent.mkdir(exist_ok=True)
            (w / nested).write_bytes(data)
            headers.append(nested)
    (w / ABI).write_bytes(checked(HERE / ABI, "4b31e275182b999cc77d4c618dbcab81314ce040ec782d1c94d2a13d1624ea7b"))
    db = Path(sys.argv[1]).read_bytes()
    require(sha(db) == prev["SQL"], "SQLite archive")
    with zipfile.ZipFile(io.BytesIO(db)) as z:
        for name in ("sqlite3.c", "sqlite3.h"):
            (w / name).write_bytes(z.read("sqlite-amalgamation-3500400/" + name))
    data = Path(sys.argv[2]).read_bytes()
    require(sha(data) == custody["PIN"], "sodium archive")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if name.startswith("libsodium/include/") and name.endswith(".h"):
                dst = w / Path(name).relative_to("libsodium/include")
                require(dst.resolve().is_relative_to(w) and not dst.exists(), "include path")
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(z.read(name))
        imp = z.read(SODIUM + "libsodium.lib")
        require(sha(imp) == custody["LIB"], "import library")
        require(sha(z.read(SODIUM + "libsodium.dll")) == custody["DLL"], "matched runtime")
        (w / "libsodium.lib").write_bytes(imp)
    return source, [*headers, ABI, "sqlite3.h"], prev["project"](w)

def archive(w, role, names, invoke):
    lib = "q04-" + role + "-r26.lib"
    invoke(w, ["lib.exe", "/nologo", "/WX", "/OUT:" + lib, *names])
    listing = invoke(w, ["lib.exe", "/nologo", "/list", lib]).decode("ascii").splitlines()
    require(sorted(map(str.strip, listing)) == sorted(names), "archive members: " + lib)
    for name in names:
        out = "check-" + name
        invoke(w, ["lib.exe", "/nologo", "/WX", "/extract:" + name, "/out:" + out, lib])
        require((w / out).read_bytes() == (w / name).read_bytes(), "member bytes: " + name)
    return lib


def negative_link(w, role, whole, ports, invoke):
    # R15 validates flat target names. Here bind every diagnostic to the
    # archive member as well, including multiple callers of a single port.
    image = "unbound_" + role + ".exe"
    data = invoke(w, ["link.exe", "/nologo", "/WX", "/incremental:no", "/opt:noref",
                      "/subsystem:console", "/out:" + image, whole, *LIBS[role]], True)
    require(not (w / image).exists(), "unexpected image " + role)
    evidence = sorted((sym, member) for sym, users in ports.items() for member in users)
    diagnostics = []
    matches = []
    counts = []
    for line in data.decode("mbcs", errors="replace").splitlines():
        if not line.strip():
            continue
        diag = re.search(r"\bLNK(\d+):", line)
        require(diag is not None, "unexpected linker output: " + line)
        diagnostics.append(line.replace(str(w), "<temp>"))
        if diag[1] in ("2001", "2019"):
            member = re.match(re.escape(whole.split(":", 1)[1]) + r"\(([\w.-]+\.obj)\)", line)
            sym = re.search(r"df_[A-Za-z0-9_]+", line[diag.end():])
            require(member and sym, "missing archive/COFF symbol: " + line)
            matches.append((sym[0], member[1]))
        else:
            count = re.search(r"LNK1120:\s*(\d+)\b", line)
            require(count is not None, "unexpected linker diagnostic: " + line)
            counts.append(int(count[1]))
    require(sorted(matches) == evidence and counts == [len(ports)], diagnostics)
    return dict(expected_unbound=sorted(ports), negative_link_confirmed=True, loaded=False,
                raw_sha256=sha(data), link_diagnostics=diagnostics)


def check_sdk(w, headers, prev, results):
    # Parse each delivered header set from a separate directory without the
    # source or vendor build trees. No definitions or fixture implementations.
    sdk = w / "consumer"
    sdk.mkdir()
    for name in headers:
        dst = sdk / name
        dst.parent.mkdir(exist_ok=True)
        dst.write_bytes((w / name).read_bytes())
    (sdk / "headers.c").write_bytes(b"/* parse the forced include only */\n")
    for item in results.values():
        prev["invoke"](sdk, [*prev["CL"], "/WX", "/Zs", *item["provider_compile_options"], "headers.c"])
        item["consumer_header_checked"] = True


def observer_link(w, whole, invoke):
    # Private link from the delivered archive. Unlike R16's /NOENTRY probe,
    # retain the default CRT startup (msvcrt.lib TLS needs initialization,
    # LNK4210); /WX stays enabled. Never load or distribute this probe.
    dll = "observer-private-only.dll"
    invoke(w, ["link.exe", "/nologo", "/WX", "/dll", "/map:observer.map", "/incremental:no",
               "/opt:noref", "/include:df_q04_observer_bind_r16",
               "/include:df_q04_observer_finish_r16", "/out:" + dll, whole, *LIBS["observer"]])
    data = (w / dll).read_bytes()
    pe = struct.unpack_from("<I", data, 60)[0]
    opt = pe + 24
    require(data[pe:pe+4] == b"PE\0\0" and struct.unpack_from("<H", data, pe+4)[0] == 0x8664
            and struct.unpack_from("<H", data, opt)[0] == 0x20b
            and struct.unpack_from("<I", data, opt+16)[0] > 0
            and not any(data[opt+112:opt+120]), "expected private PE32+")
    symbols = (w / 'observer.map').read_text(errors='replace')
    require('_DllMainCRTStartup' in symbols, 'expected CRT startup')
    raw = invoke(w, ["dumpbin.exe", "/nologo", "/imports", dll]).decode(errors="replace")
    apis = ["IsProcessInJob", "GetProcessId", "GetProcessTimes", "WaitForSingleObject",
            "GetExitCodeProcess", "QueryInformationJobObject", "GetHandleInformation"]
    require(all(re.search(r"\b" + api + r"\b", raw) for api in apis), "observer imports")
    return dict(crt_private_link=True, standalone_entry=False, exports=False,
                required_imports=apis, diagnostic_sha256=sha(data), loaded=False)


def build(w, prev, en):
    invoke = prev["invoke"]
    check = prev["CHECK"]
    roles = {
        "controller": (prev["COMMON"] + ["controller_transport_entry_r1.c",
                       "server_r15.c", "rx_r15.c", "nc05_control_hash_r1.c", "protected_r16.c"], CTRL),
        "executor": (["executor_r15.c", "nc05_ipc_client_byte_r2.c", "lender_r15.c",
                      "nc05_registration_cut_r1.c", en["FRAME"] + ".c",
                      "custody_r24.c", "enrollment_r25.c"], en["PENDING"]),
        "observer": (["observer_r16.c", "observer_private_cut_r1.c"], {}),
    }
    results = {}
    for role, (sources, ports) in roles.items():
        dirs = ["/Iq04-nc05-native-fixed-entry-r1",
                           "/Iq04-nc05-native-registration-provider-r1",
                           "/Iq04-nc05-held-registration-review-r1"]
        cl = prev['CL'] + ['/c', *dirs]
        # Produce the same static provider declarations for the original
        # consumers and future independently qualified providers. No hooks.
        surface = ["/DQ04_" + role.upper() + "_R26", "/FI" + ABI]
        if role == "executor":
            invoke(w, [*cl, *sources[:-2]])
            invoke(w, [*cl, "/W4", "/WX", *surface, *sources[-2:]])
        else:
            invoke(w, [*cl, *surface, *sources])
        names = [s[:-2] + ".obj" for s in sources]
        kind = "controller16" if role == "controller" else role
        graph = check["inventory"](w, names, kind, ports)
        if role == "executor":
            parsed = {n: check["CP"]["externals"]((w / n).read_bytes()) for n in names}
            for sym in prev["EXEC"][:4]:
                owner, user = ((en["EN"], "lender_r15.obj") if sym in prev["EXEC"][:2] else
                               (en["CU"], "nc05_registration_cut_r1.obj"))
                require(sym in parsed[owner][0] and sym in parsed[user][1], sym)
        if role == "controller":
            invoke(w, [*prev["CL"], "/c", "sqlite3.c"])
            names.append("sqlite3.obj")
        lib = archive(w, role, names, invoke)
        # Relink only the package, never the original loose objects.
        whole = "/WHOLEARCHIVE:" + lib
        if role == "observer":
            link = observer_link(w, whole, invoke)
        else:
            link = negative_link(w, role, whole, ports, invoke)
        results[role] = dict(archive=lib, membership_verified=True, coff=graph,
                             member_sha256={n: sha((w / n).read_bytes()) for n in names},
                             archive_sha256=sha((w / lib).read_bytes()), link=link,
                             system_or_vendor_libs=LIBS[role], provider_compile_options=[*dirs, *surface],
                             release_image_linked=False, deployed=False, qualified=False, accepted=False)
    return results


def main():
    require(os.name == "nt" and len(sys.argv) in (4, 5), "MSVC x64: sqlite.zip sodium.zip dev [new dir]")
    require(not any(os.getenv(n) for n in ("CL", "_CL_", "LINK", "_LINK_", "LIBPATH_OVERRIDE")),
            "unexpected compiler overrides")
    dev = Path(sys.argv[3]).resolve(strict=True)
    out = Path(sys.argv[4]).absolute() if len(sys.argv) == 5 else None
    if out is not None:
        require(out.parent.is_dir() and not out.exists(), "require new output under existing parent")
    tools = dev / ".handoff/model-tools"
    for path, pin in TOOLS.items():
        checked(tools / path, pin)
    prev, custody, en = [runpy.run_path(str(tools / p / "run.py"))
                         for p in ("q04-controller-r15", "q04-custody-r24", "q04-enrollment-r25")]
    with tempfile.TemporaryDirectory(prefix="qr26-") as t:
        w = Path(t).resolve(strict=True)
        source, headers, derived = stage(w, dev, prev, custody)
        roles = build(w, prev, en)
        check_sdk(w, headers, prev, roles)
        payload = {rel: (w / rel).read_bytes() for rel in headers}
        payload.update({v["archive"]: (w / v["archive"]).read_bytes() for v in roles.values()})
        rec = dict(status="ARCHIVES_VERIFIED_RELEASE_UNBOUND", roles=roles, nc05_run=False,
                   history="UNKNOWN/HOLD", eligible=False, production_bound=False, accepted=False,
                   base_inputs=BASE, tools=TOOLS, source=source, derived=derived,
                   builder_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
                   sqlite_zip=prev["SQL"], sodium_zip=custody["PIN"],
                   sodium_import=custody["LIB"], sodium_runtime_not_loaded=custody["DLL"],
                   payload_sha256={k: sha(v) for k, v in payload.items()},
                   toolset=os.getenv("VCToolsVersion"), sdk=os.getenv("WindowsSDKVersion"))
    require(not w.exists(), "temporary residue")
    encoded = json.dumps(rec, sort_keys=True, separators=(",", ":"))
    if out is not None:
        out.mkdir()
        for path, data in payload.items():
            dst = out / path
            dst.parent.mkdir(exist_ok=True)
            with dst.open("xb") as f:
                f.write(data)
            require(sha(dst.read_bytes()) == rec["payload_sha256"][path], path)
        with (out / "receipt.json").open("xb") as f:
            f.write((encoded + "\n").encode("ascii"))
    print(encoded)


if __name__ == "__main__":
    main()
