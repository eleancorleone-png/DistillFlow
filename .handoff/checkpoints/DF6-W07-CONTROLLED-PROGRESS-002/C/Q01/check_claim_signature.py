"""Offline Q01 header contract only. Never links, runs a target or opens storage."""
import sys, pathlib, shutil, subprocess, json, hashlib
from tempfile import TemporaryDirectory
P=pathlib.Path
def run(claim,deadline):
    src=r"""
#ifdef __cplusplus
#include <type_traits>
extern "C" {
#endif
#include "claim_sql.h"
#ifdef __cplusplus
}
#define SAME(x,t) static_assert(std::is_same<decltype(x),t>::value,#x)
#else
#define SAME(x,t) _Static_assert(_Generic((x), t:1,default:0),#x)
#endif
typedef int (*Guard)(void*,sqlite3*,enum q01_sql_edge);
typedef int (*Read)(const char*,const char*,const char*,const uint8_t*,Guard,void*,const q01_deadline*,sqlite3**);
typedef int (*Insert)(const char*,const char*,const char*,const uint8_t*,Guard,void*,const q01_deadline*,sqlite3**,int*);
typedef int (*Close)(sqlite3**);
typedef uint32_t (*Remain)(const q01_deadline*,uint32_t);
typedef int (*FinishValid)(uint64_t,uint64_t,uint64_t,int);
SAME((q01_sql_guard)0,Guard);
SAME(&q01g2_read_reserved,Read);
SAME(&q01g2_insert_original,Insert);
SAME(&q01_sql_close_retained,Close);
SAME(&q01_remaining,Remain);
SAME(&q01_finish_valid,FinishValid);
"""
    cases=[("original",src,None),
      ("wrong_guard",src.replace("sqlite3*,enum q01_sql_edge","sqlite3**,enum q01_sql_edge"),"q01_sql_guard"),
      ("lost_retention",src.replace("Close)(sqlite3**)","Close)(sqlite3*)"),"q01_sql_close_retained"),
      ("insert_not_read",src.replace("read_reserved,Read","read_reserved,Insert"),"q01g2_read_reserved"),
      ("deadline_width",src.replace("uint32_t (*Remain)","uint64_t (*Remain)"),"q01_remaining")]
    rows=[]
    with TemporaryDirectory(dir=P(__file__).resolve().parent) as d:
        root=P(d)
        for f,name in [(claim,'claim_sql.h'),(deadline,'deadline.h')]:
            (root/name).write_bytes(P(f).read_bytes())
        if hashlib.sha256((root/'claim_sql.h').read_bytes()).hexdigest()!='203e7e53095777ad62d1019dd72406ca63755009322b67ddebe78ad546da5054':
            raise ValueError('claim header not R4d')
        (root/'sqlite3.h').write_text('typedef struct sqlite3 sqlite3;\n')
        for cmd,lang,std in [('cc','c','c11'),('c++','c++','c++17')]:
            for name,code,diagnostic in cases:
                x=subprocess.run([cmd,'-fsyntax-only','-std='+std,'-Wall','-Wextra','-Werror','-I.','-x',lang,'-'],input=code,text=True,capture_output=True,cwd=d,timeout=10,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
                ok=x.returncode==0 if not diagnostic else x.returncode==1 and diagnostic in x.stderr and 'static assertion failed' in x.stderr
                rows.append(dict(language=std,case=name,rc=x.returncode,matched=ok,stderr=x.stderr))
    print(json.dumps(dict(scope='R4d claim_sql.h and previously recovered deadline.h; opaque sqlite3 declaration only; compiler syntax only',link=False,authority=False,acceptance=False,rows=rows),indent=2))
    return 0 if all(r['matched'] for r in rows) else 1
if __name__=='__main__':sys.exit(run(*sys.argv[1:]))
