/*
 * Dedicated Q04 controller-side transport entry candidate. Build as an
 * alternative role, never with the executor entry. A return from the existing
 * handshake is not proof of a receipt, a real effect, or a completed run.
 * The frozen server begin provider still owns all admission. This wrapper
 * has no fallback, caller-supplied path, direct pipe open, or fixture call.
 */
#include <stddef.h>
#include "nc05_server_channel_r1.h"

enum { HOLD_INVOCATION = 73, HOLD_NO_TERMINAL_EVIDENCE = 79 };

int wmain(int argc, wchar_t **argv)
{
    (void)argv;
    if (argc != 1) return HOLD_INVOCATION;
    df_nc05_server_handshake_once_r1();
    return HOLD_NO_TERMINAL_EVIDENCE;
}
