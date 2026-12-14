#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "file-reader-lease-adapter.h"

namespace df::file_r1 {
// Link witness only. The inspection DLL has no entry point and is not deployed.
extern "C" __declspec(dllexport) void df_file_identity_bound_completion_link_witness(
    df_q03_file::observed_only_r1& out, df_q03_file::file_composition_r1& composition,
    const df_q03_file::request& request, const df_q03_file::returned_stop_r1& stop,
    const df_q03_file::completion_ports_r1& ports, SidBytes observer, SidBytes controller,
    BYTE* scratch, DWORD capacity) noexcept {
    out=finish_after_stop_with_reader_identity(composition,request,stop,
        ports,observer,controller,scratch,capacity);
}
}
