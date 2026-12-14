#ifndef DF_Q03_FILE_KEEPER_ONCE_R1_H
#define DF_Q03_FILE_KEEPER_ONCE_R1_H
#include "q03_file_carrier_008.h"

namespace df_q03_file {
// The configured keeper supplies a previously authenticated lease plus a
// current read-only authority query. The query must independently bind the
// same ticket, attempt, generation, original and current observer. A static
// true return, self-issued lease or local clock is not a valid binding.
using current_authority = bool (*)(
    void*, const request&, const read_lease&) noexcept;

struct keeper_outcome {
    result observation = result::invalid_input;
    bool ownership_transferred = false;
    bool read_possible = false;
    bool close_called = false;
    bool closed = false;
    DWORD close_error = 0;
};

// Synchronous one-shot ownership transfer within the already admitted
// process. The authority must have supplied a dedicated, synchronous,
// non-inherited, read-only disk handle with no foreign reader/cursor/writer
// and no alias that can close or replace it. The caller owns transferred
// before adoption; this function sets it INVALID_HANDLE_VALUE on adoption.
// It never reopens the path and never issues a ticket or terminal evidence.
// A close failure is quarantined: do not retry, reuse, or issue a success
// record. Existing out-of-process custody, durable acknowledgment, and
// original provenance still have to be established outside this function.
}
extern "C" df_q03_file::keeper_outcome q03_file_keeper_observe_once_r1(
    HANDLE* transferred, const df_q03_file::request* admitted,
    const df_q03_file::read_lease* authenticated,
    df_q03_file::current_authority is_current, void* authority_context,
    BYTE* private_scratch, DWORD capacity) noexcept;
#endif
