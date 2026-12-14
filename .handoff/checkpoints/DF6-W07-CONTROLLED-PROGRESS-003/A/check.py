"""python3 -B check.py ROOT  # af9539bb21f7163aafa128a0425af49edafda482
Linux harness headers apply to this offline object check only; no Windows, IPC,
real account, database or guard execution. Supply the checkout root as ROOT.
Replace the previous guard translation unit, never combine both revisions.
"""
from pathlib import Path
import hashlib, json, re, subprocess, sys, tempfile

PINS = {
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-tail-r1/harness/sqlite3.h": "02ea4ea2572705e52545cb9f4caa900f0ddb445d",
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-guard-r1/harness/windows.h": "b88f1a580bd37101a431efe7a9dba42a556ad028",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h": "c265463afc5455ac7700edde6f52cbc4d75265f5",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_at_use_r1.h": "cf66d8aead5a4b9597e08628005ee99011f273dd",
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-guard-r1/nc05_guard_ports_r1.h": "63b3c4c895c290d45a5e0f9a383012a09d52b82f",
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-guard-r1/nc05_guard_r1.c": "68cfffc1ce6efe6a5c852e87ec314becfba5229c",
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-tail-r1/nc05_tail_r1.inc": "3af80e2cacfad5ea49dd6a68bc48dc1657a13579",
    ".handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/A/q04_join_offline.c": "b04994920052d9e2a0e8aa44f506d90dd59424c2",
    ".handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/A/q04_join_offline.h": "79c2fb13ec050dcdd6fa3da53f46d400cc69052b",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_consume.py": "3e05cf3ed589b87ca78363007eacb7c93dbb4874",
    ".handoff/checkpoints/W07-Q04-BINDING-CODEC-OFFLINE-20261214/codec.c": "9b5e091d963aff5ee8c7c5cfc60b77d1292440d3"
}
HERE = Path(__file__).resolve().parent
FLAGS = ["cc","-std=c11","-pedantic","-Wall","-Wextra","-Werror","-O2","-DNC05_OFFLINE_TEST"]


def ports(source, obj, work):
    subprocess.run(FLAGS+["-I",work,"-c",source,"-o",obj],check=True)
    lines = subprocess.check_output(["nm","-g",obj],text=True).splitlines()
    return sorted(" ".join(row.split()[-2:]) for row in lines if "df_nc05_" in row)


def check(root):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for name, sha in PINS.items():
            b = (root/name).read_bytes()
            if hashlib.sha1(b"blob %d\0" % len(b)+b).hexdigest()!=sha:
                raise ValueError(name)
            (work/Path(name).name).write_bytes(b)
        old=ports(work/"nc05_guard_r1.c",work/"old.o",work)
        new=ports(HERE/"nc05_guard_projected_r1.c",work/"new.o",work)
        missing = [row[2:] for row in new if row.startswith("U df_nc05_protected_")]
        if old!=new or len(missing)!=5:
            raise ValueError("guard project symbols changed")
        print(json.dumps({"guard_object_only":"Linux x64 fixture headers", "same_project_symbols":True,
                          "unchanged_undefined_protected":missing},sort_keys=True),flush=True)
        vals = re.findall(r'^(?:PROFILE|SCHEDULE) = "([0-9a-f]{64})"$',
                          (work/"nc05_consume.py").read_text(), re.M)
        if len(vals)!=2:
            raise ValueError("pin count")
        def c_array(h):
            return "{"+",".join(str(n) for n in bytes.fromhex(h))+"}"
        (work/"test_constants.h").write_text(
            "static const BYTE fixed[2][32]={"+",".join(map(c_array,vals))+"};\n"
            "static const BYTE ref17[32]="+c_array("c9bb1cdf6136c02e0b26c6963ffcd648b13fc2aff0a725744afa99c1810bd5d4")+";\n")
        subprocess.run(FLAGS+["-I",work,HERE/"test_projection.c",HERE/"q04_join_projected.c",
                             work/"codec.c","-lcrypto","-o",work/"test"],check=True)
        subprocess.run([work/"test"],check=True)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
