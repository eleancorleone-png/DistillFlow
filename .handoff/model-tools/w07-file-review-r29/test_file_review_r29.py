"""Test-only: run python -I -S -B test_file_review_r29.py PATH_TO_R27_WITNESS.
The standalone product artifact is file_review_r29.py ONLY (candidate, not adopted).
"""
from contextlib import closing
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

artifact = Path(__file__).with_name("file_review_r29.py").read_bytes()
artifact_hash = "32fcf4b23778618f462c862661faaaf44045766c1fb7b6bd3cfe7e0d4b11c437"
witness_hash = "ce635e4d9b5ba38fd8da9763d48f4f91133a1026067ab2d457b7abca5a93afd5"
witness = Path(sys.argv[1]).read_text("utf8")
if sha256(witness.encode()).hexdigest() != witness_hash or sha256(artifact).hexdigest() != artifact_hash:
    raise ValueError("PIN_MISMATCH")
tree = ast.parse(artifact)
imports = {name.name for n in ast.walk(tree) if isinstance(n, ast.Import) for name in n.names}
imports.update(n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom))
if imports != {"sys", "hashlib", "json"}:
    raise ValueError("unexpected dependencies")
doc = ast.get_docstring(tree, clean=False)
query = "SELECT " + doc.split("\nSELECT ")[1].split("\nNo input proves")[0]
schema, = [ast.literal_eval(n.value) for n in ast.parse(witness).body
           if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SCHEMA"]
project, ticket = b"P"*32, b"T"*32
slot = sha256(b"DistillFlow/W07/continuity/1\0" + b"slot" + bytes([1]) + project + ticket).digest()
with closing(sqlite3.connect(":memory:")) as db:
    db.executescript(schema)
    db.execute("INSERT INTO installation VALUES(1,?,?,?,?,?)",
               (b"D"*32,b"S"*32,b"K"*64,b"A"*32,b"B"*32))
    db.execute("INSERT INTO tickets VALUES(?,?,1,'NEW',NULL)", (slot,b"C"*32))
    new, = db.execute(query, (slot,)).fetchall()
    db.execute("UPDATE tickets SET phase='RESERVED', head=?", (b"R"*32,))
    reserved, = db.execute(query, (slot,)).fetchall()
    db.execute("UPDATE tickets SET phase='COMMITTED', head=?", (b"H"*32,))
    committed, = db.execute(query, (slot,)).fetchall()

def pack(before, after):
    return json.dumps({"project":project.hex(), "ticket":ticket.hex(),
                       "before":before, "after":after}).encode()

results = {}
with tempfile.TemporaryDirectory() as td:
    path = Path(td, "file_review_r29.py")
    path.write_bytes(artifact)
    legacy = Path(td, "untrusted")
    legacy.mkdir()
    for module in ("file_entry_r27","file_commission_r26","witness_r27",
                   "state_continuity_r26","sitecustomize","json","hashlib"):
        (legacy / (module+".py")).write_text("raise SystemExit(99)\n", encoding="ascii")
    env = dict(os.environ, PYTHONPATH=str(legacy), R27_MODE="COMMISSION")
    def check(case, raw, finding, code=41, command="review"):
        cmd = [sys.executable, "-I","-S","-B",str(path),command]
        if command != "review":
            # stdin writer remains open. A dispatch that reads first must time out.
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=env, cwd=legacy) as task:
                try:
                    task.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    task.kill()
                    raise
                out, err = task.communicate()
                exitcode = task.returncode
        else:
            proc = subprocess.run(cmd, input=raw, capture_output=True, timeout=5, env=env, cwd=legacy)
            exitcode, out, err = proc.returncode, proc.stdout, proc.stderr
        if exitcode != code or err or json.loads(out) != dict(decision="HOLD",state="UNKNOWN",
                                                            retry=False,effect=False,finding=finding):
            raise ValueError(case, exitcode, out, err)
        results[case] = [exitcode, finding]
    check("commission_open_stdin", None, "EFFECTS_DISABLED",77,"commission")
    check("old_legacy_name", None, "EFFECTS_DISABLED",77,"file_commission_r26")
    check("new_new",pack(new,new),"APPARENT_NEW_NOT_PROOF")
    check("commit_new",pack(committed,new),"APPARENT_REGRESSION")
    check("lost_reserve",pack(reserved,new),"APPARENT_REGRESSION")
    check("incomplete",pack(new,reserved),"UNRESOLVED_RESERVATION")
    check("terminal",pack(committed,committed),"UNTRUSTED_TERMINAL")
    check("changed_head",pack(committed,(*committed[:9],"aa"*32)),"CONFLICTING_HEAD")
    check("changed_store",pack(committed,("ab"*32,*new[1:])),"INSTALLATION_DRIFT")
    check("changed_floor",pack(committed,(*new[:7],2,*new[8:])),"SCOPE_DRIFT")
    check("missing",pack(None,new),"MISSING_OBSERVATION")
    check("different_slot",pack(new,(*new[:5],"ab"*32,*new[6:])),"INVALID_EXPORT",65)
    check("duplicate",b'{"project":null,'+pack(new,new)[1:],"INVALID_EXPORT",65)
    check("oversize",pack(new,new)+b" "*4096,"INVALID_EXPORT",65)
    check("invalid_head",pack(new,(*new[:9],"aa"*32)),"INVALID_EXPORT",65)
    if path.read_bytes() != artifact:
        raise ValueError("package changed")
print(json.dumps({"artifact":artifact_hash,"r27_witness_canonical_lf":witness_hash,
                  "runtime":sys.version.split()[0],"platform":sys.platform,
                  "scope":"isolated child CLI / synthetic projections / not qualification",
                  "findings":results},sort_keys=True))
