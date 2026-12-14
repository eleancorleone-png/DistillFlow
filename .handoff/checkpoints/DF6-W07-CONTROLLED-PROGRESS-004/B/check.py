"""python3 -B check.py ROOT  # 41e7dd5244344d786038b06d8e76301e87f71c85
Compile just the candidate object and link ONLY a value comparison unit test.
The C candidate replaces the old provider source in its own directory;
install the continuity header beside it. Never link both provider revisions.
"""
from pathlib import Path
from hashlib import sha1
import subprocess,sys,tempfile

PINS={
    ".handoff/model-tools/q04-nc05-native-registration-provider-r1/nc05_native_registration_provider_r1.c": "47c26eac8f8d24260f9d92d4b7a406dd98480bfb",
    ".handoff/model-tools/q04-nc05-native-registration-provider-r1/nc05_trusted_registration_read_lease_r1.h": "a66cb780e9635cca7416807b6523f3835d89729f",
    ".handoff/model-tools/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h": "f227e4b9a897115a9861cc0649e43ff39916e29d",
    ".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h": "c265463afc5455ac7700edde6f52cbc4d75265f5",
    ".handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-guard-r1/harness/windows.h": "b88f1a580bd37101a431efe7a9dba42a556ad028"
}
HERE=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    root=Path(sys.argv[1])
    work=Path(tmp)
    for path,pin in PINS.items():
        b=(root/path).read_bytes()
        if sha1(b"blob %d\0"%len(b)+b).hexdigest()!=pin:
            raise ValueError(path)
        out=work/Path(path).parent.name/Path(path).name
        out.parent.mkdir(exist_ok=True)
        out.write_bytes(b)
    # Only type declarations for the Linux compile. No I/O or provider definitions.
    with (work/"harness/windows.h").open("a") as f:
        f.write("\ntypedef void *HANDLE;\n#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)\n"
                "typedef struct { uint64_t VolumeSerialNumber; struct { BYTE Identifier[16]; } FileId; } FILE_ID_INFO;\n")
    dest=work/"q04-nc05-native-registration-provider-r1"
    flags=["cc","-std=c11","-Wall","-Wextra","-Werror","-pedantic","-O2",
           "-I",work/"harness","-I",dest]
    subprocess.run(flags+["-c",HERE/"nc05_registration_cut_r1.c","-o",work/"read.o"],check=True)
    refs={line.split()[-1] for line in subprocess.check_output(
        ["nm","-u",work/"read.o"],text=True).splitlines() if "df_nc05_" in line}
    if refs!={"df_nc05_custody_acquire_authenticated_registration_read_lease_r1",
              "df_nc05_custody_confirm_current_registration_read_lease_r1",
              "df_nc05_review_held_registration_candidate_r1"}:
        raise ValueError("static dependencies changed")
    subprocess.run(flags+[HERE/"test_cut.c","-o",work/"test"],check=True)
    subprocess.run([work/"test"],check=True)
