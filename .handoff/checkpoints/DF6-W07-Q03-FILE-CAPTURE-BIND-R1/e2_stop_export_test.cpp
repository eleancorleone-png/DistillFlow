#include "e2_stop_export_r1.h"
#include <cstdio>
#include <cstdlib>
using namespace df6::q03_file_e2_export;
int main() {
 pair in{},out{};
 in.stop[0]=120;in.stop[64]=1;in.stop[96]=4;
 in.header[32]=1;in.header[44]=8;in.header[276]=4;
 std::fill_n(in.header.begin()+56,16,0xfa);
 auto simulate=[&](unsigned op,unsigned code,std::size_t count) {
    return prepare(op,code,in.stop.data(),count,in.header.data(),in.header.size(),out);
 };
 unsigned count=0;
 auto check=[&](bool ok){++count;if(!ok)std::exit(1);};
 auto fail=[&](){check(simulate(1,0,120)==status::refused && out.stop[96]==0);};
 check(simulate(1,0,120)==status::prepared_not_sealed && out.stop==in.stop);
 check(std::all_of(out.header.begin()+56,out.header.begin()+72,[](byte b){return !b;}));
 check(in.header[56]==0xfa && out.header[276]==4);
 check(simulate(1,234,120)==status::refused);
 check(simulate(0,0,120)==status::refused);
 check(simulate(1,0,119)==status::refused);
 in.stop[100]=1;fail();in.stop[100]=0;
 in.stop[66]=2;fail();in.stop[66]=0;
 in.header[33]=8;fail();in.header[33]=0;
 in.header[44]=4;fail();in.header[44]=8;
 in.stop[96]=0;check(simulate(1,0,120)==status::prepared_not_sealed && out.stop[96]==0);
 std::printf("exporter_fixture_assertions=%u live_etw=false sealed=false qualified=false\n",count);
}
