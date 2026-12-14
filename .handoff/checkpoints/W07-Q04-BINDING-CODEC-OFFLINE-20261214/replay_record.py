"""Isolated #17 fixture only. Windows x64 MSVC; --linux-fixtures uses the old OpenSSL shim."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
HASH = HERE.parent / "W07-R2-NATIVE-COMPILE-AND-DEFENSIVE-20261214/q04"
OUTER = HERE.parent / "W07-Q04-TRANSPORT-AND-OUTER-R2-20261214/outer-r2"
ISSUER = HERE.parents[1] / "model-tools/q04-nc05-native-fixed-entry-r1"
PINS = {
    HERE / "codec.c": "7903fa59f479cee898a9a91f2a6b67fb039a38875e2a82b2c928b85d936a1c9b",
    HASH / "nc05_control_hash_r1.c": "05f7a2b3d17951625145f093c30fc12ce8023728e9c2df0c7c102e892cac99ab",
    OUTER / "admission_journal.py": "d52d18d401c189ee53ba130f8bbade04d5603df79b8052c03cf8f4dc4c12ca49",
    OUTER / "reconcile_pair.py": "c218c4963f2feae664093aec5c044b8136dae6f8f1c467326da18cd110af0947",
    ISSUER / "nc05_consume.py": "3b5f7a3d0a6b3f3ffcbb5f6a26f194b22ac589beeb4d5b1a88968113eb98ff00",
    ISSUER / "test_nc05_consume.py": "6574ecb2d249d50ed57ba0f41ac72214c5a21a55c8dd11386f3b5b4a68f51eae",
}


def check():
    """Child owns the DLL until exit. All inputs are generated, non-authoritative."""
    import ctypes as c
    import test_nc05_consume as fixture
    from reconcile_pair import SyntheticJournal, fixture_pair_reference, issuer, reconcile_pair
    root = Path.cwd()
    lib = c.CDLL(str(root / ("codec.dll" if sys.platform == "win32" else "codec.so")))
    emit = lib.nc05_binding_fixture_bytes
    emit.argtypes = [c.c_uint, c.c_void_p, c.c_size_t, c.c_uint64, c.c_uint64, c.c_uint64,
                     c.c_void_p, c.c_size_t]
    emit.restype = c.c_size_t
    digest = lib.df_nc05_control_hash_r1
    digest.argtypes = [c.c_void_p, c.c_size_t, c.c_void_p]
    digest.restype = c.c_int
    store, pins = fixture.setup(root)
    raw = b"".join(getattr(pins, k) for k in (
        "profile", "schedule", "release", "host_epoch", "attempt", "registration",
        "prearmed_observer", "protected_fixture", "identity", "issuer", "executor",
        "custodian", "observer", "grant_hash"))
    buf = c.create_string_buffer(1019)
    n = emit(1, raw, len(raw), pins.generation, pins.not_before, pins.expires, buf, len(buf))
    binding = sha256(buf.raw[:n]).digest()
    if not 0 < n <= len(buf) or binding != issuer._binding(pins):
        raise ValueError("binding")
    outer = dict(lineage=fixture.digest("lineage").hex(), request=fixture.digest("request").hex(),
                 attempt=pins.attempt.hex(), boot=pins.host_epoch.hex(),
                 registration=pins.registration.hex(), release=pins.release.hex())
    ref = fixture_pair_reference(outer, pins)
    journal = SyntheticJournal(root)
    journal.provision_fixture()
    if journal.record_prearm(outer)["reason"] != "LOCAL_MARKER_ONLY":
        raise ValueError("prearm")
    ack = fixture.use(store, pins, 12)
    if ack["record_sha256"] != "9b568c354a17f36be78a086034c44a47ebd5ba3a2293554e1bbc0bc81c8b353a":
        raise ValueError("known answer")
    for tick, reason in ((12, "LOCAL_PAIR_RECORD_MATCH_ONLY"), (11, "ISSUER_RECORD_CONFLICT")):
        msg = b"NC05.committed.v1" + binding + tick.to_bytes(8, "big")
        out = c.create_string_buffer(32)
        if digest(msg, len(msg), out) != 1 or out.raw != issuer._receipt(binding, tick):
            raise ValueError("receipt")
        row = reconcile_pair(root, outer, store, pins, ref, expected_record_sha256=out.raw.hex())
        if ((row["reason"], row["state"], row["history"], row["issuer_state"]) !=
                (reason, "HOLD", "UNKNOWN", "HOLD_CONSUMED") or
                any(row[k] is not False for k in ("retry", "authority", "dispatch", "qualification",
                                                   "permits_registration", "listener_allowed"))):
            raise ValueError("readback")


def run(report):
    win = sys.platform == "win32"
    if win:
        if sys.argv[1:] or os.environ.get("VSCMD_ARG_TGT_ARCH") != "x64" or sys.maxsize != 2**63-1:
            raise ValueError("x64 developer prompt required")
    elif sys.platform != "linux" or sys.argv[1:] != ["--linux-fixtures"]:
        raise ValueError("platform")
    env = {k:v for k,v in os.environ.items() if k.upper() not in {"CL", "_CL_", "LINK", "_LINK_"}}
    with tempfile.TemporaryDirectory(prefix="df-q04-") as tmp:
        root = Path(tmp)
        report["stage"] = "inputs"
        sources = dict(PINS)
        if not win:
            sources[HASH / "run_synthetic_linux.py"] = "472bc5884e6e2f8a8064afa32e225c58af8d3a8f89712406aaeb30d9967a1e38"
        for path, pin in sources.items():
            raw = path.read_bytes().replace(b"\r\n", b"\n")
            if sha256(raw).hexdigest() != pin:
                raise ValueError("source pin")
            (root / path.name).write_bytes(raw)
        (root / "replay_record.py").write_bytes(Path(__file__).read_bytes())
        src = ["codec.c", "nc05_control_hash_r1.c"]
        if win:
            cmd = [shutil.which("cl.exe"), "/nologo", "/std:c11", "/W4", "/WX", "/MD",
                   "/D_WIN32_WINNT=0x0A00", "/LD", *src, "/link", "/OUT:codec.dll",
                   "/EXPORT:nc05_binding_fixture_bytes", "/EXPORT:df_nc05_control_hash_r1", "bcrypt.lib"]
        else:
            shim = runpy.run_path(str(root / "run_synthetic_linux.py"))
            (root / "windows.h").write_text(shim["WIN"])
            (root / "bcrypt.h").write_text(shim["API"])
            (root / "fault.c").write_text("int nc05_fault = 0;\n")
            cmd = [shutil.which("cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                   "-shared", "-fPIC", "-I.", *src, "fault.c", "-lcrypto", "-o", "codec.so"]
        for stage, argv in (("compile", cmd), ("compare", [sys.executable, "-B", "-E", "-s", "-S",
                                                          "-c", "import replay_record; replay_record.check()"])):
            report["stage"] = stage
            subprocess.run(argv, cwd=root, env=env, capture_output=True, check=True, timeout=90,
                           stdin=subprocess.DEVNULL)
        report["stage"] = "cleanup"
    report.update(stage="complete", hash_engine="Windows_CNG" if win else "Linux_OpenSSL_shim",
                  binding_match=True, record_match=True, other_tick_rejected=True)


if __name__ == "__main__":
    report = dict(platform=sys.platform, scope="synthetic_only", stage="platform",
                  history="UNKNOWN", state="HOLD", retry=False, acceptance=False)
    try:
        run(report)
    except Exception as exc:
        report["error"] = type(exc).__name__
        if isinstance(exc, subprocess.CalledProcessError):
            report["codes"] = re.findall(r"\b(?:C|D|LNK)\d{4,5}\b",
                                         (exc.stdout + exc.stderr).decode("ascii", "ignore"))[:12]
            report["exit_code"] = exc.returncode
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(1)
    print(json.dumps(report, sort_keys=True))
