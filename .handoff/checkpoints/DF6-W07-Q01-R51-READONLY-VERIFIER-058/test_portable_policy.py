#!/usr/bin/env python3
"""Run exact portable manifest policy from verify.c; not a Win32 I/O/token test."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

src = Path(sys.argv[1] if len(sys.argv) > 1 else "verify.c").read_text(encoding="utf-8")
policy = src[src.index("static const char offpin"):src.index("static int widen")]
layout = src[src.index("static int lines("):src.index("static int path_for")]
harness = r'''
static int fail=0, count=0;
static void check(int yes, const char *name) {
    ++count;
    if(!yes){fprintf(stderr, "FAIL %s\n",name);++fail;}
}
static void run(const char *sep, int no_final, const char *header, const char *leaf1,
                const char *sha1, const char *leaf2, const char *sha2, int expected,
                const char *name){
    unsigned char msg[2048]; char *p[8];
    int n=snprintf((char*)msg,sizeof msg,"%s%sS-1-5-21-123%sQ017%sattempt-1%s%s%s%s%s%s%s%s%s",
        header,sep,sep,sep,sep,leaf1,sep,sha1,sep,leaf2,sep,sha2,no_final?"":sep);
    check(n>0&&n<(int)sizeof msg&&((lines(msg,(unsigned)n,p)&&profile(p))==expected),name);
}
int main(void){
    const char *first = PROFILE_R51?"R51-observer-offline-proof.json":"proof.json";
    const char *second = PROFILE_R51?"listener-0123456789abcdef0123456789abcdef.json":"custody.json";
    run("\n",0,fmt,first,offpin,second,listenpin,1,"exact");
    run("\r\n",0,fmt,first,offpin,second,listenpin,1,"CRLF");
    run("\n",1,fmt,first,offpin,second,listenpin,0,"no final newline");
    run("\n",0,PROFILE_R51?"DF-Q01-REVIEW/1":"DF-R51-REVIEW/1",first,offpin,second,listenpin,0,"wrong profile");
    run("\n",0,fmt,"../proof.json",offpin,second,listenpin,0,"traversal");
    run("\n",0,fmt,"proof.json:alt",offpin,second,listenpin,0,"ADS");
    run("\n",0,fmt,first,"bad",second,listenpin,0,"bad digest");
    run("\n",0,fmt,first,listenpin,second,offpin,!PROFILE_R51,"swapped archived digest rejected by R51 only");
    run("\n",0,fmt,first,offpin,"listener-short.json",listenpin,!PROFILE_R51,"exact listener basename in R51");
    printf("PROFILE_R51=%d: %d/%d portable policy checks pass\n",PROFILE_R51,count-fail,count);
    return fail!=0;
}
'''
with TemporaryDirectory() as folder:
    p = Path(folder)
    source = p / "policy.c"
    source.write_text("#include <stdio.h>\n#include <string.h>\n#include <stddef.h>\ntypedef unsigned int DWORD;\n"+policy+layout+harness)
    for mode in (0, 1):
        exe = p / ("test-" + str(mode))
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", f"-DPROFILE_R51={mode}", str(source), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)

