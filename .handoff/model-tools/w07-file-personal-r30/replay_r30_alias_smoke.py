import hashlib, json, os, pathlib, subprocess, sys, tempfile, uuid

root = pathlib.Path(__file__).resolve().parent
entry = root / "file_personal_r30.py"
exe = [sys.executable, "-I", "-S", "-B", str(entry)]
def key(): return "p30:" + str(uuid.uuid4())
def call(*args): return subprocess.run(exe + list(map(str,args)), capture_output=True, check=False)
def parsed(r, status, code):
    assert r.returncode == code, (r.returncode, r.stdout, r.stderr)
    value = json.loads(r.stdout)
    assert value["status"] == status, value
    assert (value["measurement_qualified"],value["coverage"],value["LogBuffersLost"]) == (False,"UNKNOWN",None), value
    return value

project, task = key(), key()
data = b"R30 Windows native isolated normal delivery\0\r\n"
sha = hashlib.sha256(data).hexdigest()
folder = pathlib.Path(tempfile.mkdtemp(prefix="SmokeLong-", dir=root))
db, source = folder/"case.p30db", folder/"source.bin"
short = pathlib.Path(os.environ["TEMP"])/("r30-fix-no-residue-"+uuid.uuid4().hex+".p30db")
assert "~" in str(short.parent) and short.parent.is_dir()
assert not short.exists()
try:
    source.write_bytes(data)
    init = parsed(call("init",db,project),"CREATED",0)
    pin = init["store"]
    parsed(call("admit",db,project,pin,task,sha,len(data)),"NEW",0)
    delivery = parsed(call("deliver",db,project,pin,task,sha,len(data),source),"DELIVERED",0)
    inspected = parsed(call("inspect",db,project,pin,task),"DELIVERED",0)
    assert delivery["receipt_sha256"] == inspected["receipt_sha256"]
    assert delivery["receipt"]["actual_sha256"] == sha
    retrieved = call("retrieve",db,project,pin,task)
    assert retrieved.returncode == 0 and retrieved.stdout == data and not retrieved.stderr
    alias = parsed(call("init",short,project),"HOLD",2)
    assert alias["reason"] == "DB_ALIAS", alias
    assert not short.exists(), str(short)
    assert not any(pathlib.Path(str(short)+suffix).exists() for suffix in ("-journal","-wal","-shm"))
    print(json.dumps({"fixed_sha256":hashlib.sha256(entry.read_bytes()).hexdigest(), "normal":"init/admit/deliver/inspect/retrieve all passed; exact bytes; same checksum", "short_default_temp_parent":"DB_ALIAS; no leaf or sidecar residue", "measurement":{k:delivery[k] for k in ["measurement_qualified","coverage","LogBuffersLost"]}}))
finally:
    assert folder.parent == root and folder.name.startswith("SmokeLong-")
    for path in (source,db):
        path.unlink(missing_ok=True)
    folder.rmdir()

