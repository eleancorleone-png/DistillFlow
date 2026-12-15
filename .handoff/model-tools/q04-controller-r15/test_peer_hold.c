#if !defined(DF_R15_SYNTHETIC_ONLY) || defined(NDEBUG)
#error private isolated test only
#endif
#include <assert.h>
#include "nc05_native_fixed_port_r1.h"
#ifndef _WIN32
typedef DWORD ULONG;
#endif
#include "nc05_ipc_client_byte_r2.h"
static int sentinel, waits;
static enum df_nc05_ipc_client_local_observation_r1 status;
enum df_nc05_ipc_client_local_observation_r1 df_nc05_ipc_client_observation_r1(void)
{
    return status;
}
static DWORD d_wait(HANDLE h,DWORD ms)
{
    assert(h==&sentinel && ms==17);
    ++waits;
    return (DWORD)-1; /* a wait error cannot reopen eligibility */
}
#define d_tick() 100u
#include "peer_hold_r15.inc"
int main(void)
{
    held_controller=&sentinel;
    held_until=117;
    df_nc05_peer_hold_r15(); /* no ACK */
    status=DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1;
    held_controller=&sentinel; held_until=100;
    df_nc05_peer_hold_r15(); /* expired */
    held_controller=&sentinel; held_until=2101;
    df_nc05_peer_hold_r15(); /* bad deadline */
    assert(waits==0);
    held_controller=&sentinel; held_until=117;
    df_nc05_peer_hold_r15();
    df_nc05_peer_hold_r15();
    assert(waits==1);
    return 0;
}
