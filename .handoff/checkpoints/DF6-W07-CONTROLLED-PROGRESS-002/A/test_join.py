"""Usage: python3 -B test_join.py ROOT (checkout at ea7b4313f63c10da4b22c5c8ad33e543106fe675)."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

FILES = {
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-tail-r1/harness/sqlite3.h": "02ea4ea2572705e52545cb9f4caa900f0ddb445d",
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-guard-r1/harness/windows.h": "b88f1a580bd37101a431efe7a9dba42a556ad028",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h": "c265463afc5455ac7700edde6f52cbc4d75265f5",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_at_use_r1.h": "cf66d8aead5a4b9597e08628005ee99011f273dd",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_consume.py": "3e05cf3ed589b87ca78363007eacb7c93dbb4874",
    ".handoff/checkpoints/W07-Q04-BINDING-CODEC-OFFLINE-20261214/codec.c": "9b5e091d963aff5ee8c7c5cfc60b77d1292440d3"
}
HERE = Path(__file__).resolve().parent


def array(values):
    return "{" + ",".join("{" + ",".join(str(a) for a in row) + "}" for row in values) + "}"


def main(root):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for name, pin in FILES.items():
            data = (root / name).read_bytes()
            if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != pin:
                raise ValueError("source drift: "+name)
            (d / Path(name).name).write_bytes(data)
        sys.path.insert(0, str(d))
        import nc05_consume as ref
        common = [bytes.fromhex(ref.PROFILE), bytes.fromhex(ref.SCHEDULE)]
        rows = [common+[bytes([v])*32 for v in range(3,15)]]*2
        rows.append(common+[hashlib.sha256(bytes([v])).digest() for v in range(3,15)])
        times = [(1,1,2),(ref.MAX-1,ref.MAX-1,ref.MAX),(43,19,100)]
        results = [ref._binding(ref.Pins(1,*p,*t)) for p,t in zip(rows,times)]
        (d / "vectors.h").write_text(
            "static const BYTE pin_bytes[3][448]="+array([b"".join(row) for row in rows])+";\n"+
            "static const int64_t times[3][3]="+array(times)+";\n"+
            "static const BYTE expected_bytes[3][32]="+array(results)+";\n",encoding="ascii")
        subprocess.run(["cc","-std=c11","-pedantic","-Wall","-Wextra","-Werror","-O2",
                        "-DNC05_OFFLINE_TEST","-I",d,HERE/"q04_join_offline.c",
                        HERE/"test_join.c",d/"codec.c","-lcrypto","-o",d/"compare"],check=True)
        subprocess.run([d/"compare"],check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
