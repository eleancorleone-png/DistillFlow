"""Apply the two C5287 assertion rewrites to the exact 003 build-input package."""
import hashlib, json, pathlib, sys, zipfile
def sha(x): return hashlib.sha256(x).hexdigest()
root=pathlib.Path(sys.argv[1])
expected_zip="d9ca8d95b39d3a040e7265240148060ccdb8b82775eb4700067df47df7a9d16a"
expected_c="6a68b8a10761ad68b578b244a655616bcca33eb2de3a24388c445dc819404db8"
assert sha(root.read_bytes())==expected_zip
with zipfile.ZipFile(root) as z:
    assert len(z.namelist())==len(set(z.namelist()))==81
    files={n:z.read(n) for n in z.namelist()}
src="src/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r2_candidate.c"
assert sha(files[src])==expected_c
old=files[src]
changes=[
(b'_Static_assert((int)NC05_WIRE_BYTES == (int)DF_NC05_REG_BYTES, "frame size");',
 b'_Static_assert(NC05_WIRE_BYTES == 480, "wire frame size");\n_Static_assert(DF_NC05_REG_BYTES == 480, "reader frame size");'),
(b'_Static_assert((int)NC05_WIRE_SIGNED_BYTES == (int)DF_NC05_REG_SIGNED, "signed frame size");',
 b'_Static_assert(NC05_WIRE_SIGNED_BYTES == 416, "wire signed frame size");\n_Static_assert(DF_NC05_REG_SIGNED == 416, "reader signed frame size");')]
for a,b in changes:
    assert old.count(a)==1
    old=old.replace(a,b,1)
plan=json.loads(files["compile-plan.json"])
assert plan["files"][src]==expected_c and "/c" in plan["argv"] and "/MD" in plan["argv"]
assert sorted(plan["files"])==sorted(set(files)-{"compile-plan.json"})
assert all(sha(files[k])==p for k,p in plan["files"].items())
files[src]=old
plan["files"][src]=sha(old)
files["compile-plan.json"]=(json.dumps(plan,indent=2,sort_keys=True)+"\n").encode()
out=pathlib.Path("Q04-Held-R2-C5287-Compile-Inputs.zip")
with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED) as z:
    for n,data in sorted(files.items()):
        ent=zipfile.ZipInfo(n,(1980,1,1,0,0,0))
        ent.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(ent,data)
with zipfile.ZipFile(out) as z:
    assert sorted(z.namelist())==sorted(files)
    assert all(z.read(n)==x for n,x in files.items())
pathlib.Path("nc05_held_registration_review_r2_c5287_candidate.c").write_bytes(old)
pathlib.Path("held-r2-c5287-result.json").write_text(json.dumps(dict(
    original_package_sha256=expected_zip,source_sha256=sha(old),byte_readback=81,
    changed_entries=[src,"compile-plan.json"],output_sha256=sha(out.read_bytes()),
    native_recompile=False,linked=False,ran=False),indent=2)+"\n")
print(pathlib.Path("held-r2-c5287-result.json").read_text(),end="")
