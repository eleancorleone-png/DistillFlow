"""Offline C++17 translation-unit replay. Inert synthetic types, never a native or cryptographic test.
Arguments: R4d ZIP, Provider-Adapter-R1 ZIP, Provider-R1.2-Nested-Pins ZIP. Requires GNU g++, nm.
No broker or release binary is built. No actual key material, signed wire, SQL or protected store.
"""
from pathlib import Path
from subprocess import run
from hashlib import sha256
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
import json, sys
def check(ok):
    if not ok: raise ValueError("pin or test mismatch")
def source(path,pin):
    b=Path(path).read_bytes()
    check(sha256(b).hexdigest()==pin)
    return ZipFile(BytesIO(b))
def cmd(*args):
    return run(args,capture_output=True,text=True,timeout=30,check=True).stdout
def replay(code,paths):
    old=source(paths[0],"ec03316fd5264b3af7d5fff48db974e0fa5dfae561654a060d71079e532e0e1e")
    r1=source(paths[1],"f1f299f7bdda1fa56b25157bf06ba588e31900b5526ceaea3533264aa71ba2dc")
    r12=source(paths[2],"5afd83bdeb25a1de891e64afcd5c73e70563d6f95a5db32c77c937ed5d499b8f")
    with TemporaryDirectory() as tmp:
        t=Path(tmp)
        for n in ("broker18.hpp","q16_private.hpp","provider.cpp"):
            (t/n).write_bytes(old.read("originals/"+n))
        (t/"nested_pin.hpp").write_bytes(r12.read("nested_pin.hpp"))
        (t/"retirement.hpp").write_bytes(r1.read("package/retirement.hpp"))
        check(sha256(r1.read("package/broker20.diff")).hexdigest()=="6cdc51e06a977058713c00705b69c714ff419411045c25ea12a9457d2df904c0")
        for n in ("q15_bridge_final.h","claim_sql.h","controller_attached.h"):
            (t/n).write_bytes(b"")
        wire=old.read("originals/constructor_wire.h").decode("ascii")
        plan=wire[wire.index("typedef struct"):wire.index("typedef char q01cc_signed_plan_size")]
        shim=r1.read("package/test_types.inc").decode("ascii")
        shim=shim.replace("struct q01cc_signed_plan;",plan+"\nstatic_assert(sizeof(q01cc_signed_plan)==416);")
        shim=shim.replace("ULONGLONG until_tick;","q01cc_signed_plan warrant; ULONGLONG until_tick,until_qpc; byte reservation[32];")
        # Zero sentinels only. No production anchor header included or altered.
        (t/"q15_presign.hpp").write_text(shim+"""
        constexpr unsigned char q01_commission_xy[64]={};
        namespace q14 {constexpr byte observer_pin[32]={};}
        """)
        (t/"commissioned_d1.inc").write_bytes(code)
        (t/"unit.cpp").write_text('#include "provider.cpp"\n#include "commissioned_d1.inc"\n')
        opts=["g++","-std=c++17","-pthread","-Wall","-Wextra","-Werror","-Wpedantic","-O0"]
        obj=t/"unit.o"
        cmd(*opts,"-c",t/"unit.cpp","-o",obj)
        defs=cmd("nm","-C","--defined-only",obj)
        for f in ("borrow","verify","live","retire"):
            check(defs.count(" T q01_commissioned::"+f+"(")==1)
        needs=cmd("nm","-C","-u",obj)
        for f in ("acquire","consume","read_current","terminal","finish"):
            check("q01_commissioned::d1::sealed::"+f+"(" in needs)
        (t/"probe.cpp").write_text('#include "unit.cpp"\n'+TEST)
        cmd(*opts,t/"probe.cpp","-o",t/"probe")
        lines=cmd(t/"probe").splitlines()
        check(len(lines)==21)
        return {"source_sha256":sha256(code).hexdigest(),"compiler":cmd("g++","--version").splitlines()[0],
                "defined":4,"unresolved_store_primitives":5,"synthetic_cases":lines,
                "native":"not_run","production_link":"not_run","qualification":False}
TEST=r"""
#include <iostream>
#include <cstdlib>
ULONGLONG GetTickCount64(){return 1;}
static int acquired=0, finished=0;
namespace q01_commissioned::d1::sealed {
 bool acquire(q18::lease&,stamp&) noexcept{++acquired;return false;}
 bool consume(const stamp&,const unsigned char*,size_t,const q01cc_signed_plan&,q18::enrollment&) noexcept{return false;}
 bool read_current(const q18::enrollment&,stamp&) noexcept{return false;}
 bool terminal(const stamp&,const q18::enrollment&,q01_controller*) noexcept{return false;}
 disposition finish(int,q01_controller*&) noexcept{++finished;return disposition::unknown;}
}
void require(bool ok,const char* id){if(!ok)std::abort();std::cout<<id<<"\n";}
int main(){
 using namespace q01_commissioned::d1;
 stamp a{{1},{2},{3},{4},{5},{6},7,8,9,10};
 require(agrees(a,a),"baseline comparison only");
 require(!agrees(stamp{},stamp{}),"no empty pair");
 #define DRIFT(x) {stamp b=a;++b.x;require(!agrees(a,b),#x);}
 DRIFT(installation[0]) DRIFT(lease_id[0]) DRIFT(ledger[0]) DRIFT(observer[0])
 DRIFT(db_file[0]) DRIFT(custodian[0]) DRIFT(generation) DRIFT(fence) DRIFT(until_tick) DRIFT(until_qpc)
 auto b=a;b.observer=b.custodian;require(!valid(b),"role alias");
 q18::lease x{},y{};q18::enrollment e{};q01_controller* h=nullptr;
 require(q18_owner_current(&x,&e)==0,"live before borrow");
 require(q18_owner_take_original_mode2(&x)==-1&&acquired==0,"zero anchor no acquire");
 require(q18_owner_take_original_mode2(&y)==0,"duplicate rejected");
 require(q18_owner_verify_original_enrollment(&x,nullptr,0,nullptr,&e)==0,"no verify after refusal");
 require(q01_commissioned::retire(&y,72,&h)==0&&finished==0,"foreign lease");
 require(q18_owner_close_or_quarantine(&x,72,&h)==0&&finished==1,"unknown disposition");
 require(q18_owner_close_or_quarantine(&x,72,&h)==0&&finished==1,"no retirement retry");
 require(q18_owner_take_original_mode2(&y)==0&&acquired==0,"no redispatch");
}
"""
if __name__=="__main__":
    try:
        print(json.dumps(replay(Path(__file__).with_name("commissioned_d1.inc").read_bytes(),sys.argv[1:])))
    except Exception as ex:
        if hasattr(ex,"stderr"):print(ex.stderr[:3000],file=sys.stderr)
        raise
