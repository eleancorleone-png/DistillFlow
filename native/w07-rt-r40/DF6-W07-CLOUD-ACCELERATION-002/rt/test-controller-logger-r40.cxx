#include "controller-logger-binding-r40.h"
#include <algorithm>
#include <cstdlib>
#include <iostream>

using namespace df::rt;
using namespace df::rt::r15;
using namespace df::rt::r40;
namespace {
constexpr GUID sid{0x44444444,0x2222,0x2222,{1,2,3,4,5,6,7,8}};
const LoggerPin pin{{{sid,11,22},111,222,333},L"DistillFlow Test RT",444};
Block block(U mode, U rt, bool output) {
    Block b{};
    b.p.Wnode.BufferSize=sizeof(Block);
    b.p.Wnode.Guid=sid;
    b.p.LoggerNameOffset=offsetof(Block,logger);
    b.p.LogFileMode=mode;
    b.p.RealTimeBuffersLost=rt;
    if (output) std::copy(pin.session_name.begin(),pin.session_name.end(),b.logger);
    return b;
}
RawWindow fixture() {
    return {pin.route,pin.session_name,pin.trace_handle,0,
            block(realtime,0,false),block(realtime,0,true),
            {pin.trace_handle,{}},{0,pin.session_name},
            block(0,0,false),block(realtime,2,true),block(0,0,false),
            block(realtime,3,true),0,0,0,10,30,20};
}
} // namespace

int main() {
    unsigned count{};
    const auto reference=fixture();
    auto assert_result=[&](Check expected,auto edit,bool both=false) {
        auto test=reference, witness=reference;
        edit(test);
        if (both) edit(witness);
        ++count;
        const auto actual=check_readback(pin,test,witness,1,0);
        if (expected != actual) {
            std::cerr<<"R40 fixture "<<count<<" failed: "<<static_cast<int>(actual)<<'\n';
            std::exit(1);
        }
    };
    assert_result(Check::matched,[](auto&){});
    assert_result(Check::matched,[](auto& a){ a.process_return=40; },true);
    assert_result(Check::matched,[](auto& a){ a.query_target={0,pin.session_name}; },true);
    assert_result(Check::incomplete,[](auto& a){ a.start_name_arg=L"other"; });
    assert_result(Check::incomplete,[](auto& a){ a.start_handle++; });
    assert_result(Check::disagree,[](auto& a){ a.query_target.trace_handle++; });
    assert_result(Check::disagree,[](auto& a){ a.query_target.name_arg=pin.session_name; });
    assert_result(Check::disagree,[](auto& a){ a.stop_target.name_arg=L"other"; });
    assert_result(Check::incomplete,[](auto& a){ a.stop_target.name_arg=L"other"; },true);
    assert_result(Check::disagree,[](auto& a){ a.query_target={0,pin.session_name}; });
    assert_result(Check::disagree,[](auto& a){ a.stop_target={pin.trace_handle,{}}; });
    assert_result(Check::incomplete,[](auto& a){ a.start_out.p.LogFileMode=0x400100; },true);
    assert_result(Check::incomplete,[](auto& a){ a.start_out.p.LogFileNameOffset=2170; },true);
    assert_result(Check::incomplete,[](auto& a){ a.start_out.logger[0]=L'\0'; });
    assert_result(Check::incomplete,[](auto& a){ a.query_out.logger[0]=L'O'; });
    assert_result(Check::incomplete,[](auto& a){ a.stop_out.logger[0]=L'O'; },true);
    assert_result(Check::incomplete,[](auto& a){ std::fill_n(a.stop_out.logger,1025,L'x'); });
    assert_result(Check::incomplete,[](auto& a){ a.stop_out.logger[pin.session_name.size()]=L'x'; });
    assert_result(Check::incomplete,[](auto& a){ a.query_in.logger[10]=L'x'; });
    assert_result(Check::incomplete,[](auto& a){ a.stop_out.p.Wnode.BufferSize--; });
    assert_result(Check::incomplete,[](auto& a){ a.stop_out.p.LoggerNameOffset=0xfffffffcUL; });
    assert_result(Check::incomplete,[](auto& a){ a.query_out.p.Wnode.Guid.Data1++; });
    assert_result(Check::raw_mode,[](auto& a){ a.stop_out.p.LogFileMode=0x400100; },true);
    assert_result(Check::counters,[](auto& a){ a.stop_out.p.RealTimeBuffersLost=2; },true);
    assert_result(Check::incomplete,[](auto& a){ a.stop_status=ERROR_MORE_DATA; },true);
    assert_result(Check::order,[](auto& a){ a.stop_enter=a.process_return; },true);
    if (check_readback(pin,reference,reference,1,0) != Check::incomplete) return 2;
    if (check_readback(pin,reference,fixture(),1,1) != Check::order) return 3;
    std::cout<<"{\"checks\":" << count+2
        <<",\"native_windows_abi\":true,\"synthetic_only\":true,\"trace_calls\":0,"
        "\"trusted_independent_evidence\":false,\"formal_acceptance\":false}\n";
}
