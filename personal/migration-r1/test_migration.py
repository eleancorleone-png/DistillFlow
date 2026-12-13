"""Run via python -ISB test_migration.py <W06 root>. Emits JSON; failures exit nonzero."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def require(test, message):
    if not test:
        raise AssertionError(message)


def install(folder, baseline):
    (folder / "distillflow").mkdir(parents=True)
    shutil.copyfile(Path(__file__).with_name("migration.py"), folder / "migration.py")
    for f in ["__init__.py", "state.py", "recovery.py", "contracts.py"]:
        shutil.copyfile(baseline / "distillflow" / f, folder / "distillflow" / f)


def run(folder, op, *args, reject=None):
    p = subprocess.run([sys.executable, "-ISB", "migration.py", ".", op,
                        "bundle.json", "--source", "p", *args],
                       cwd=folder, capture_output=True, timeout=20)
    require(p.returncode == (2 if reject else 0), (op, p.stdout, p.stderr))
    result = json.loads(p.stdout)
    if reject:
        require(result == {"status": "rejected", "reason": reject}, (op, result))
    else:
        require(result["status"] == "ok", op)
    return result


def exercise(root, baseline):
    src, dst = root / "source", root / "fresh"
    install(src, baseline)
    source = run(src, "seed")
    bundle = src / "bundle.json"
    original = bundle.read_bytes()
    pin = source["source_pin"]
    require(sha(original) == pin and source["package_bytes"] == len(original), "pin")
    run(src, "seed", reject="FileExistsError")
    require(bundle.read_bytes() == original, "export overwrite")
    install(dst, baseline)
    incoming = dst / "bundle.json"
    shutil.copyfile(bundle, incoming)
    require(incoming.read_bytes() == original, "transport")
    expected = source["category_counts"]
    require(expected == {"configuration": 1, "memory": 1, "history": 4, "user_data": 2},
            "fixture coverage")
    args = ["--pin", pin, "--dest", "q"]
    preview = run(dst, "preview", *args)
    require(preview["preview_counts"] == expected, "counts")
    require(not list(dst.glob("*.db")), "preview side effect")
    result = run(dst, "import", *args, "--target", "new")
    target = dst / "new" / "restricted.db"
    require(result["copied_counts"] == dict(expected, configuration=0, memory=0),
            "projection")
    require(result["artifact_sha256"] == [source["source_artifact_sha256"]], "blob")
    require(result["fresh_authority_reopen"] == "denied"
            and not any(result[k] for k in ["active_authority_transferred",
                                             "dispatch", "unknown_replay", "write_enabled"]),
            "authority")
    require(sha(target.read_bytes()) == result["database_sha256"], "db readback")
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity")
        require(db.execute("SELECT id FROM project").fetchall() == [("q",)], "identity")
        require(db.execute("SELECT generation FROM instance").fetchall() == [(0,)], "gen")
        require(db.execute("SELECT id,bytes FROM artifact").fetchall() ==
                [("doc", b"\x00\xff\r\n" + "个人版".encode())], "byte mismatch/local leak")
        require(db.execute("SELECT category FROM record ORDER BY category").fetchall() ==
                [("history",), ("user_data",)], "preview data was activated")
        require(db.execute("SELECT event FROM ledger ORDER BY event").fetchall() ==
                [("not_run",), ("unknown_cost",), ("unknown_effect",)], "history")
        require(db.execute("SELECT * FROM command").fetchall() == [], "commands")
    run(dst, "import", *args, "--target", "new", reject="FileExistsError")
    require(sha(target.read_bytes()) == result["database_sha256"], "overwrite")
    outcomes = {}

    def negative(label, raw, trusted, why, project="q"):
        incoming.write_bytes(raw)
        r = run(dst, "import", "--pin", trusted, "--dest", project,
                "--target", "reject", reject=why)
        require(not (dst / "reject").exists(), label)
        outcomes[label] = r["reason"]

    negative("wrong_pin", original, "0"*64, "pin_mismatch_or_size")
    negative("same_project", original, pin, "same_project", "p")
    negative("truncated", original[:-1], pin, "pin_mismatch_or_size")
    duplicate = b'{"manifest":{},' + original[1:]
    negative("duplicate_keys", duplicate, sha(duplicate), "noncanonical")
    for name in ["authority", "eligible", "missing_category", "missing_dependencies",
                 "forged_blob", "active_history", "edited_memory", "local_retention"]:
        p = json.loads(original)
        data = p["categories"]
        if name == "authority":
            p["authority"] = {"execute": True}
        elif name == "eligible":
            p["manifest"]["execution_eligible"] = True
        elif name == "missing_category":
            del data["memory"]
        elif name == "missing_dependencies":
            p["manifest"]["missing_dependencies"] = []
        elif name == "forged_blob":
            data["user_data"][0]["bytes_hex"] = "00"
        elif name == "active_history":
            data["history"][-1]["execution_eligible"] = True
        elif name == "edited_memory":
            data["memory"][0]["body"] = "changed"
        elif name == "local_retention":
            data["user_data"][0]["retention_class"] = "synthetic_local_only"
        p["manifest"]["category_hashes"] = {k: sha(canonical(v)) for k, v in data.items()}
        raw = canonical(p)
        if name == "edited_memory":
            negative(name, raw, pin, "pin_mismatch_or_size")
        else:
            negative(name, raw, sha(raw), "scope_or_dependency_mismatch"
                     if name == "missing_dependencies" else "fixture_validation_failed")
    with (dst / "distillflow" / "recovery.py").open("ab") as f:
        f.write(b"\n# drift\n")
    negative("baseline_drift", original, pin, "baseline_mismatch")
    return {"task_id": "DF-PERSONAL-MIGRATION-R1",
            "evidence": "offline_synthetic_only", "result": "pass",
            "platform": sys.platform, "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "cli_sha256": sha((dst / "migration.py").read_bytes()),
            "test_sha256": sha(Path(__file__).read_bytes()),
            "installations": 2, "source": source, "target": result,
            "source_bytes_equal_target": True, "source_target_no_overwrite": True,
            "negative_cases_rejected_before_target_creation": outcomes,
            "full_backup": False, "real_user_data": False, "host_keys_transferred": False,
            "original_machine": "not_run", "personal_acceptance": False,
            "formal_acceptance": False}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        receipt = exercise(Path(temp), Path(sys.argv[1]).resolve())
    print(json.dumps(receipt, sort_keys=True, indent=2))
