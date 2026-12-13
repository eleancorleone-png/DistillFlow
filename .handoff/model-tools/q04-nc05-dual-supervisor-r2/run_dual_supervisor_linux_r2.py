"""Linux-only synthetic sequencing. Resolve siblings from a unified checkout."""
from pathlib import Path
import tempfile, subprocess, sys

def run():
    if sys.platform != "linux":
        raise SystemExit("synthetic Linux-only")
    root = Path(__file__).resolve().parent
    def sibling(n):
        p=root.parent/n
        return p if p.is_dir() else root
    original=sibling("q04-nc05-dual-principal-witness-r1")
    retained=sibling("q04-nc05-retained-inputs-r1")
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        (p/"windows.h").write_text((original/"windows_shape_only.h").read_text().replace(
                "TokenGroups=2, TokenStatistics=10",
                "TokenGroups=2, TokenType=8, TokenStatistics=10")+
            "\nBOOL ProcessIdToSessionId(DWORD,DWORD*);\n"
            "DWORD WaitForMultipleObjects(DWORD,const HANDLE*,BOOL,DWORD);\n"
            "typedef uintptr_t ULONG_PTR;\n"
            "#define ERROR_ACCESS_DENIED UINT32_C(5)\n"
            "#define WAIT_FAILED UINT32_C(0xffffffff)\n"
            "BOOL CompareObjectHandles(HANDLE,HANDLE);\n")
        (p/"aclapi.h").touch()
        (p/"sddl.h").touch()
        (p/"handleapi.h").touch()
        subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-pedantic",
            "-DDF_ONLY_SYNTHETIC","-D_WIN64",'-DDF_DUAL_OWNER_SID_W=L"synthetic-only"',
            "-I",d,"-I",str(root),"-I",str(original),"-I",str(sibling("q04-nc05-dual-inert-worker-r2")),
            "-I",str(sibling("q04-nc05-native-fixed-entry-r1")),
            "-I",str(sibling("q04-nc05-ipc-client-r1")),"-I",str(retained),
            str(root/"test_dual_supervisor_r2.c"),str(retained/"nc05_dual_primary_assoc_r1.c"),
            "-o",str(p/"test")],check=True,timeout=30)
        for i in range(28):
            subprocess.run([str(p/"test"),str(i)],check=True,timeout=2,cwd=d)
        print("Linux synthetic sequence with #32 publisher and #40 association: 28 passed")
if __name__=="__main__":
    run()
