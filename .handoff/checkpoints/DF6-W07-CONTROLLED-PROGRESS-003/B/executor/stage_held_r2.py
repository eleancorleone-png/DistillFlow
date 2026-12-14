"""Build a compile-input capsule, not a compiler, linker, launcher or registrar."""
import hashlib, json, pathlib, re, stat, sys, zipfile
from io import BytesIO
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def need(ok, label):
    if not ok: raise ValueError(label)
SOURCES={
  "src/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h": [
    ".handoff/model-tools/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h",
    "f227e4b9a897115a9861cc0649e43ff39916e29d"
  ],
  "src/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h": [
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h",
    "c265463afc5455ac7700edde6f52cbc4d75265f5"
  ],
  "src/q04-nc05-held-registration-review-r1/registration_wire_view.h": [
    ".handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/B/registration_wire_view.h",
    "66392a621babbc3adaffa60f936a7a24021a12c1"
  ],
  "src/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r2_candidate.c": [
    ".handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/B/nc05_held_registration_review_r2_candidate.c",
    "81ee05ab2fae2f2f0e6ce78ed35f228a8ff2536b"
  ]
}
VENDOR="4d92d798b9ed6fa7a3d5d51e7b6cba430c9277a5b075e0ddeb27e9db9bd6d06f"
LICENSE_BLOB="95c22fbadfa457cd7898ebe96aaa05147589b655"
LIBS={
 "libsodium/x64/Release/v143/dynamic/libsodium.lib":"c7bdcb0a9185ad5108e13ab6bd2801a5baad3e1c5a4a868e5bfbb37d009ec195",
 "libsodium/x64/Release/v143/dynamic/libsodium.dll":"cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9"
}
HEAD="libsodium/include/sodium.h"
HEAD_SHA="69cf4a4b0aa92add50984e363ca2d9b454afd9472695d3b2462def505924f8b8"
SRC="src/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r2_candidate.c"
def inputs(read, vendor, license_bytes):
    dest={}
    for output,(rel,pin) in SOURCES.items():
        data=read(rel)
        need(blob(data)==pin, "source pin: "+rel)
        dest[output]=data
    need(blob(license_bytes)==LICENSE_BLOB,"vendor license pin")
    need(sha(vendor)==VENDOR,"vendor package pin")
    dest["vendor/LICENSE.libsodium"]=license_bytes
    with zipfile.ZipFile(BytesIO(vendor)) as z:
        seen=set()
        for info in z.infolist():
            path=info.filename
            need(path not in seen,"duplicate member")
            seen.add(path)
            need(re.fullmatch(r"libsodium/include/(?:sodium/)?[A-Za-z0-9_]+\.h",path)
                 or path in LIBS, "unexpected member")
            need(not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16), "non-file member")
            b=z.read(info)
            if path in LIBS: need(sha(b)==LIBS[path],"dynamic library pin: "+path)
            dest["vendor/"+path]=b
        need(len(seen)==75 and set(LIBS).issubset(seen),"member count")
    need(sha(dest["vendor/"+HEAD])==HEAD_SHA,"SDK vendor header pin")
    recipe=dict(scope="compile inputs only, do not execute Native NC05",
        replace_old_held_reader_object=True, old_held_reader_must_not_be_linked_together=True,
        sdk="10.0.22621.0",msvc="14.44.35207",architecture="x64",
        compiler_sha256="e87e78b3ef6580b75aebda843f8a22e874612d9f766344046551399f898eb226",
        argv=["cl.exe","/nologo","/c","/TC","/std:c11","/MD","/Od","/W4","/WX","/DWINVER=0x0A00",
              "/D_WIN32_WINNT=0x0A00","/Ivendor/libsodium/include","/Foheld_review_r2.obj",SRC],
        static_vendor_forbidden=True, required_at_later_link=["bcrypt.lib","vendor/libsodium/x64/Release/v143/dynamic/libsodium.lib"],
        registrar_public_root_supplied=False,custody_supplied=False,windows_compiled=False,
        linked=False,runtime=False,acceptance=False,
        files={name:sha(data) for name,data in sorted(dest.items())})
    return dest,recipe

def main(root,vendor,license_path,out,receipt_path):
    v=vendor.read_bytes()
    l=license_path.read_bytes()
    def rd(p): return (root/p).read_bytes()
    dest,recipe=inputs(rd,v,l)
    # Reject the stale old source before packaging any bytes.
    try: inputs(lambda p: rd(p)+(b"\n" if p==SOURCES[SRC][0] else b""),v,l)
    except ValueError as exc: need(str(exc)=="source pin: "+SOURCES[SRC][0],"wrong negative result")
    else: raise ValueError("stale replacement accepted")
    dest["compile-plan.json"]=(json.dumps(recipe,indent=2,sort_keys=True)+"\n").encode()
    with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(dest.items()):
            z.writestr(name,data)
    with zipfile.ZipFile(out) as z:
        need(sorted(z.namelist())==sorted(dest) and z.testzip() is None,"output inventory")
        need(all(z.read(n)==b for n,b in dest.items()),"output byte readback")
    result=dict(scope="private R2 Windows SDK input capsule, prior vendor bytes reused",
        project_inputs=4, vendor_inputs=75, license_inputs=1, recipe_inputs=1,
        byte_readback=len(dest),stale_source_rejected=True,sha256=sha(out.read_bytes()),
        native_compile=False,linked_image=False,registered=False,ran=False,
        accepted=False)
    with receipt_path.open("x") as f: json.dump(result,f,indent=2,sort_keys=True)
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main(*map(pathlib.Path,sys.argv[1:]))
