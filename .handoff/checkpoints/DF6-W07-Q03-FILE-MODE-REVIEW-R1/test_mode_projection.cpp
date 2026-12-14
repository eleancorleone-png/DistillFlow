#include "diagnostic_mode_projection.h"
#include <cstdio>
#include <cstdlib>
using namespace df6::q03_mode_diagnostic;
int main(){
 unsigned n=0;
 auto check=[&](bool v){++n;if(!v)std::exit(1);};
 constexpr auto h=sequential|stop_on_hybrid;
 check(classify(1,0,1,0,1,1,false)==observation::exact_sequential_not_qualified);
 check(classify(1,0,h,0,h,1,false)==observation::shutdown_annotation_not_qualified);
 check(classify(1,0,h,0,1,1,false)==observation::hold);
 check(classify(1,0,h,234,h,1,false)==observation::hold);
 check(classify(1,5,h,0,h,1,false)==observation::hold);
 check(classify(1,0,h,0,h,h,false)==observation::hold);
 check(classify(1,0,h,0,h,1,true)==observation::hold);
 check(classify(1,0,h|0x100,0,h|0x100,1,false)==observation::hold);
 check(classify(1,0,0x800001,0,0x800001,1,false)==observation::hold);
 check(classify(1,0,h|2,0,h|2,1,false)==observation::hold);
 check(classify(0,0,h,0,h,1,false)==observation::hold);
 check(classify(1,0,h|0x800,0,h|0x800,1,false)==observation::hold);
 std::printf("diagnostic_projection_assertions=%u e2_modified=false etw_started=false\n",n);
}
