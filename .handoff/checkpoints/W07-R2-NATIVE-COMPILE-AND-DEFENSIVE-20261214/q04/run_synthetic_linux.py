"""Isolated Linux synthetic harness. Not a Windows SDK/ABI/CNG test."""
from pathlib import Path
import subprocess
import sys
import tempfile

WIN = r"""
#pragma once
#include <stdint.h>
#include <stddef.h>
typedef int BOOL;
typedef unsigned char BYTE;
typedef uint32_t ULONG;
#define TRUE 1
#define FALSE 0
extern int nc05_fault;
static inline void SecureZeroMemory(void *p, size_t n) {
    volatile BYTE *b=(volatile BYTE *)p;
    while (n--) *b++=0;
}
"""
API = r"""
#include <openssl/sha.h>
#include <stdlib.h>
typedef void *BCRYPT_ALG_HANDLE;
#define MS_PRIMITIVE_PROVIDER 7
#define BCRYPT_SHA256_ALGORITHM 5
#define BCRYPT_SUCCESS(s) ((s) >= 0)
static int open_flag;
static int BCryptOpenAlgorithmProvider(void **h,int a,int provider,ULONG flags) {
    if (!h || a!=5 || provider!=7 || flags || open_flag) abort();
    if (nc05_fault==1) return -1;
    *h=&open_flag; open_flag=1; return 0;
}
static int BCryptHash(void *h,BYTE *key,ULONG k,BYTE *p,ULONG n,BYTE *out,ULONG m) {
    if (h!=&open_flag || !open_flag || key || k || !p || !out || n!=57 || m!=32) abort();
    if (nc05_fault==2) {out[0]=3; return -1;}
    if (nc05_fault==4) return 0;
    return SHA256(p,n,out) ? 0 : -1;
}
static int BCryptCloseAlgorithmProvider(void *h,ULONG flags) {
    if (h!=&open_flag || !open_flag || flags) abort();
    open_flag=0; return nc05_fault==3 ? -1 : 0;
}
"""
if __name__ == "__main__":
    if sys.platform != "linux":
        raise SystemExit("Linux synthetic runner only")
    home = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="q04-kat-") as path:
        root = Path(path)
        (root/"windows.h").write_text(WIN)
        (root/"bcrypt.h").write_text(API)
        (root/"fault.c").write_text("int nc05_fault = 0;\n")
        exe = root/"synthetic"
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-pedantic",
                        "-DNC05_KAT_LINUX_ONLY","-I",str(root),
                        str(home/"nc05_control_hash_r1.c"),str(home/"test_nc05_control_hash_r1.c"),
                        str(root/"fault.c"),"-lcrypto","-o",str(exe)],check=True,timeout=20)
        subprocess.run([str(exe)],check=True,timeout=5)
        print("PASS 4 injected synthetic API failures; Linux/OpenSSL only")
