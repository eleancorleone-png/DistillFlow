"""Verify the existing Q04 native closure rejects a no-provider link."""
import json
from pathlib import Path
import re
import subprocess
import sys

EXPECTED = {
    "df_q04_k_claim_capture_once_context_r1",
    "df_q04_k_verify_capture_origin_context_r1",
    "df_q04_ovl_claim_existing_transport_r1",
    "df_q04_read33_acquire_verified_lease_r1",
    "df_q04_read33_confirm_verified_lease_r1",
    "df_q04_read33_consume_and_read_r2",
}
INPUTS = ("q04-preclaim.obj", "q04-ovl.obj", "q04-w-effect.obj")
IMAGE = "q04-provider-gap-check.dll"


def main():
    if sys.platform!="win32" or len(sys.argv)!=2:
        raise SystemExit("Hosted Windows build only")
    root=Path(sys.argv[1]).resolve()
    if (root/IMAGE).exists() or not all((root/x).is_file() for x in INPUTS):
        raise SystemExit("Missing frozen objects or output already exists")
    p=subprocess.run(["link", "/NOLOGO", "/DLL", "/NOENTRY", "/INCREMENTAL:NO",
        "/OPT:NOREF", "/OUT:"+IMAGE, *INPUTS, "kernel32.lib", "bcrypt.lib", "libvcruntime.lib", "libucrt.lib", "Kernelbase.lib"],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45)
    lines=p.stdout.decode("ascii", "replace").splitlines()
    for line in lines:
        print(line)
    missing=set()
    other=[]
    for line in lines:
        if "LNK2019" in line or "LNK2001" in line:
            m=re.search(r"unresolved external symbol ([A-Za-z_][A-Za-z0-9_]*)",line)
            if not m:
                other.append(line)
            else:
                missing.add(m.group(1))
        elif "error LNK" in line and "LNK1120" not in line:
            other.append(line)
    if p.returncode==0 or (root/IMAGE).exists() or missing!=EXPECTED or other:
        raise SystemExit("Failed to confirm expected strict no-provider boundary")
    print(json.dumps(dict(schema="df.w07.q04.latest-joint-no-provider-link.v1",
        linked=False, link_attempted=True, images_produced=0, executable_started=False,
        compiled_objects=len(INPUTS), unresolved=sorted(missing),
        source="hosted_windows_msvc_no_stub", original_host=False, acceptance=False),
        sort_keys=True))

if __name__=="__main__":
    main()

