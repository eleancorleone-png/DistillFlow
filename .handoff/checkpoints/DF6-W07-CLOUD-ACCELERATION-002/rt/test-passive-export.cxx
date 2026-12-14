#include "passive-native-frame.h"
#include <iostream>
#include <limits>
int main() {
    using namespace df::rt;
    constexpr GuidFields p{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
    constexpr GuidFields s{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
    const auto max=(std::numeric_limits<std::uint64_t>::max)();
    const PassiveFields fields{p,s,max,1,max,1,1,1,true,false};
    const auto value=encode(fields);
    if(!value) return 1;
    auto invalid=fields;
    invalid.provider={}; if(encode(invalid)) return 2;
    invalid=fields;invalid.bound=false; if(encode(invalid)) return 3;
    invalid=fields;invalid.generation=0; if(encode(invalid)) return 4;
#ifdef _WIN32
    const df_q03_rt_passive_context_008 src{
        GUID{p.a,p.b,p.c,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}},
        GUID{s.a,s.b,s.c,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}},
        max,1,1,true,false,1,max,1
    };
    if(encode_joined_context(src)!=value) return 5;
#endif
    std::cout << *value;
}
