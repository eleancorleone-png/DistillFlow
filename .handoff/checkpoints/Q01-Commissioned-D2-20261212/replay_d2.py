"""D2 isolated replay. Arguments: D1 directory, R4d ZIP, R1 ZIP, R1.2 ZIP.
Reuses D1's pinned compiler and denial-only store doubles; new main only.
No native effects; no read_current implementation, signatures or grant.
"""
from pathlib import Path
from hashlib import sha256
import json,sys
TEST=r"""
int main(){
 using namespace q01_commissioned::d2;
 using state_t=sample::ledger_state;
 auto pass=result::consistent_only;
 q01_commissioned::d2::binding pin{{{1},{2},{3},{4},{5},{6},7,8,100,200},{9},{10},{11},{12},{13},{14},{15},16,1000};
 q18::enrollment e{};e.mode=2;e.until=101;e.attempt[0]=1;e.boot[0]=2;e.plan[0]=3;e.policy[0]=4;
 e.keyset_id[0]=5;e.observer_image[0]=6;e.observer_sid[0]=7;e.observer_point[0]=4;
 sample a{pin,e,80,180,state_t::consumed_here}, b{pin,e,90,190,state_t::consumed_here},
   c{pin,e,99,199,state_t::consumed_here};
 auto test=[&](){return compare_held_window(pin,e,a,b,c);};
 require(test()==pass,"consistent samples only");
 require(compare_held_window(pin,e,b,b,b)==pass,"same clock resolution");
 #define REJECT(x) {const auto aa=a,bb=b,cc=c;x;require(test()==result::hold,#x);a=aa;b=bb;c=cc;}
 REJECT(a.status=state_t::unknown)
 REJECT(b.status=state_t::reserved)
 REJECT(c.status=state_t::revoked)
 REJECT(c.status=state_t::ambiguous)
 REJECT(c.tick=100)
 REJECT(c.qpc=200)
 REJECT(b.qpc=-1)
 REJECT(b.tick=79)
 REJECT(c.qpc=189)
 REJECT(++c.held.frozen.fence)
 REJECT(++a.held.frozen.generation)
 REJECT(++b.held.open_generation)
 REJECT(++b.held.vfs_object[0])
 REJECT(++c.held.slot[0])
 REJECT(++c.held.db_path[0])
 REJECT(++c.held.frequency)
 REJECT(++b.held.enrollment_record[0])
 REJECT(++c.principal.boot[0])
 REJECT(++c.principal.attempt[0])
}
"""
def run_tests(src,d1,runner,paths):
    if sha256(d1).hexdigest()!="7cdeeb0bd368e37b4f0245666af09744c921eb5a7239dfe99a3d46dc5e91f7a5" or sha256(runner).hexdigest()!="2c1d628f2f7aac0cca7ce8da8d135a6b473af880d5df552bd1ab867610399cf7":
        raise ValueError("D1 baseline mismatch")
    ns={"__name__":"pinned_offline_replay"}
    exec(compile(runner,"D1/replay.py","exec"),ns)
    ns["TEST"]=ns["TEST"].split("int main(){")[0]+TEST
    result=ns["replay"](d1+b"\n"+src,paths)
    result["combined_source_sha256"]=result.pop("source_sha256")
    result["d2_sha256"]=sha256(src).hexdigest()
    return result
if __name__=="__main__":
    d=Path(sys.argv[1])
    print(json.dumps(run_tests(Path(__file__).with_name("read_window.inc").read_bytes(),
        (d/"commissioned_d1.inc").read_bytes(),(d/"replay.py").read_bytes(),sys.argv[2:])))
