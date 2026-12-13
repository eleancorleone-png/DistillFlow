"""Private offline exact-header build; no private headers exported."""
from pathlib import Path
import hashlib,io,json,platform,subprocess,sys,tempfile,zipfile
HERE=Path(__file__).resolve().parent
BASELINE="4f3b60514305a410cb7611b74fee8e375af6739c"
ARCHIVES=[
    ("ec03316fd5264b3af7d5fff48db974e0fa5dfae561654a060d71079e532e0e1e",
     "originals/constructor_wire.h","dc40a7a193847fb794439bea8d62d1353c29a0eb74f8d453354de5486d7d9542"),
    ("2485d59dc253c702a5f30f4b1c446f27a62f867f1e82cc3bdded282cdcae7960",
     "native-flat/supplement_wire.h","b155e11dfacff0a3ee2e56d683337c09af16fae86b568a326575f9c45d0fdbf0")]
STORE="a270afa073e6857ba152d6808353049099aaf97e3e0bf41cf22e04fb308441b1"
def digest(b):
    return hashlib.sha256(b).hexdigest()

def require(ok):
    if not ok: raise SystemExit("G20 HOLD: input, build or result mismatch")

def main():
    require(len(sys.argv)==4 and sys.platform=="linux")
    pins={}
    with tempfile.TemporaryDirectory(prefix="df-q01-private-wire-") as temp:
        d=Path(temp)
        for zpath,(zh,member,sha) in zip(sys.argv[1:3],ARCHIVES):
            raw=Path(zpath).read_bytes()
            require(digest(raw)==zh)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                require(z.namelist().count(member)==1)
                data=z.read(member)
            require(digest(data)==sha)
            name=Path(member).name
            pins[name]=sha
            (d/name).write_bytes(data)
        store=Path(sys.argv[3]).read_bytes()
        require(digest(store)==STORE)
        (d/"sealed_store.hpp").write_bytes(store)
        for k in ("test.cpp","bridge.hpp"):
            (d/k).write_bytes((HERE/k).read_bytes())
        obj=d/"wire.o";exe=d/"wire"
        cc=["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-O0"]
        subprocess.run(cc+["-c","test.cpp","-o","wire.o"],cwd=d,timeout=45,check=True)
        subprocess.run(["g++","wire.o","-lcrypto","-o","wire"],cwd=d,timeout=25,check=True)
        p=subprocess.run([str(exe)],cwd=d,timeout=10,check=True,capture_output=True)
        require(p.stdout==b"G20_COMPARISON_ONLY 2 851\n")
        object_sha=digest(obj.read_bytes())
        binary_sha=digest(exe.read_bytes())
    require(not d.exists())
    return dict(task_id="DF6-Q01-G20-WIRE-BRIDGE-R1",new_source=True,historical_recovery=False,
      baseline=BASELINE,actual_platform=platform.system(),sealed_store_sha256=STORE,
      inputs=pins,zip_sha256=[row[0] for row in ARCHIVES],source_sha256={k:digest((HERE/k).read_bytes())
       for k in ("bridge.hpp","test.cpp","run.py")},object_sha256=object_sha,binary_sha256=binary_sha,
      stdout=p.stdout.decode().strip(),compile=True,link=True,cleanup=True,
      byte_comparison_controls=2,denials=851,single_byte_changes=824,fixture_only=True,
      legacy_header_inputs_required_not_supplied=["fixed.inc","q15_bridge_final.h","deadline.h"],
      windows_abi=False,original_authority=False,production_integration=False,
      real_signature_verification=False,dispatch=False,acceptance=False,decision="HOLD_NO_LINK")
if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
