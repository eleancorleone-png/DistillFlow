"""Static scope review. Does not run Windows or exercise ACL changes."""
from pathlib import Path
import struct
import subprocess

s = Path("setup.c").read_text()
v = Path("verify.c").read_text()
b = Path("DistillFlow-R51-Review-Setup.exe").read_bytes()
off = struct.unpack_from("<I", b, 0x3c)[0]
imp = subprocess.check_output(["objdump","-p","DistillFlow-R51-Review-Setup.exe"], text=True)
checks = {
    "native x64, normal UAC, no UI access": b[off:off+6] == b"PE\0\0\x64\x86" and b'requireAdministrator' in b and b'uiAccess="false"' in b,
    "fixed single account and two existing files": 'L"DFR51Review"' in s and 'R51-observer-offline-proof.json' in s and 'listener(asciileaf)' in s,
    "two known exact receipt pins": all(x in v for x in ('bd51e893b324c467b4f28029763fd6a571f51e0e3aa07f0c211429ebc939d7e6','c0c398c475b823c135eda0246e36eaf8ef61fdf77efb1db3df783697ac89c0d6')),
    "digest checked before account mutation": s.index('held_hash(o[2].h,b,offpin)') < s.index('NetUserAdd(NULL'),
    "no directory ACL grant in mutation loop": 'for(int i=2;i<4;i++){' in s and '&& !apply' not in s and '!apply(o+i,sid)' in s and 'dir?(READ_CONTROL|FILE_READ_ATTRIBUTES)' in s,
    "noninheriting read only plus same ACL verification": 'NO_INHERITANCE' in s and 'i<2?DIR_READ:FILE_GENERIC_READ' in s and 'actual_acl(o->h,o->next)' in s,
    "real token reads plus failure disabling": all(x in s for x in ('ImpersonateLoggedOnUser(j->token)','read_exact(j->first','read_exact(j->second','disabled(sid,TRUE)','UF_ACCOUNTDISABLE')),
    "no process launch, network, daemon or directory scan": not any(x in imp.lower() for x in ('createprocess','shellexecute','createservice','winhttp','wininet','ws2_32','findfirstfile','findnextfile')),
}
for name, ok in checks.items():
    print(('PASS ' if ok else 'FAIL ') + name)
assert all(checks.values())
