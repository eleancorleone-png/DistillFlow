"""Cloud-only negative contract test. Does not install or activate a companion."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

def run(cp, clean, product):
    need(sys.platform == "linux" and os.getuid() != 0 and sys.flags.isolated
         and sys.flags.no_site and sys.dont_write_bytecode)
    sources = {
        "assets.zip": clean/"distillflow-editor-assets-0.92.0-cp314-HOLD.zip",
        "companion.zip": clean/"distillflow-native-editor-0.92.0-cp314-HOLD.zip",
        "python314.zip": cp/"vendor/python-3.14.11-embed-amd64.zip",
        "product.zip": product/"distillflow-personal-cloud-0.92.0.zip",
        "bundle_installer.py": product/"bundle_installer.py",
    }
    evidence = {n:read((clean if n == "companion.inventory.json" else cp)/n,p)
                for n,p in EXTERNAL.items()}
    raw = {n:read(sources[n],p) for n,p in PINS.items()}
    files = closure(raw, evidence)
    print("DF_PRIVATE_ARCHIVES_EXACT SDK=1177 ASSETS=1179 COMPANION=11 PYTHON=37")
    with TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        slot = Path(tmp)
        for name, b in files.items():
            dest = slot/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:
                f.write(b)
            dest.chmod(0o400)
        try:
            _witness_direct_refusal(slot, evidence, Path("/unavailable/pwsh.exe"))
            raise AssertionError("platform guard")
        except ValueError as exc:
            need(str(exc) == "DF_EXACT_SLOT_HOLD")
        def denied():
            try:
                with held_snapshot(slot, evidence):
                    raise AssertionError("unexpected admission")
            except ValueError as exc:
                need(str(exc) == "DF_EXACT_SLOT_HOLD")
        wrong = dict(evidence)
        wrong["companion.inventory.json"] += b" "
        try:
            closure(raw, wrong)
            raise AssertionError("unexpected inventory")
        except ValueError as exc:
            need(str(exc) == "DF_EXACT_SLOT_HOLD")
        target = slot/ENTRY
        moved = slot/"unexpected"
        moved.write_bytes(b"extra")
        denied()
        moved.unlink()
        try:
            with held_snapshot(slot,evidence):
                # Replace with identical bytes/new inode in the disposable copy.
                moved.write_bytes(files[ENTRY])
                moved.chmod(0o400)
                moved.replace(target)
            raise AssertionError("identity drift")
        except ValueError as exc:
            need(str(exc) == "DF_EXACT_SLOT_HOLD")
        print("DF_PRIVATE_BAD_INVENTORY_EXTRA_AND_IDENTITY_DRIFT_REFUSED")
        with held_snapshot(slot,evidence):
            r = subprocess.run([sys.executable,"-I","-B","-S",str(target)],
                               stdin=subprocess.DEVNULL,capture_output=True,cwd=slot,
                               env={},timeout=10,check=False)
            need(r.returncode == 73 and r.stdout == b"" and
                 r.stderr == b"HOLD_NO_INDEPENDENT_USER_BOOTSTRAP\n")
        print("DF_PRIVATE_PORTABLE_HELD_1232_DIRECT_ENTRY_73_STDOUT_EMPTY")
    need(not slot.exists())
    print("DF_PRIVATE_COPY_CLEANUP_OK")


if __name__ == "__main__":
    gate = Path(__file__).with_name("held_companion.py")
    ns = {"__name__":"_slot", "__file__":str(gate)}
    exec(compile(gate.read_bytes(),str(gate),"exec"), ns)
    globals().update({n:ns[n] for n in ("need","read","PINS","EXTERNAL","closure","ENTRY","held_snapshot","_witness_direct_refusal")})
    need(len(sys.argv) == 4)
    run(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
