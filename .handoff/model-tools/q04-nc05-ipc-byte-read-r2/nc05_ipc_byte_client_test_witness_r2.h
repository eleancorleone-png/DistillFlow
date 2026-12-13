#ifndef DF_NC05_IPC_BYTE_CLIENT_TEST_WITNESS_R2_H
#define DF_NC05_IPC_BYTE_CLIENT_TEST_WITNESS_R2_H
#ifndef DF_NC05_IPC_SYNTHETIC_TEST_R1
#error Test transport cannot be built into a production image
#endif

#define ipc_borrow df_nc05_ipc_witness_borrow_r1
#define ipc_attempt df_nc05_ipc_witness_attempt_r1
#define ipc_observation df_nc05_ipc_witness_observation_r1
#define ipc_tick df_nc05_ipc_witness_tick_r1
#define ipc_handle_flags df_nc05_ipc_witness_handle_flags_r1
#define ipc_pipe_info df_nc05_ipc_witness_pipe_info_r1
#define ipc_pipe_state df_nc05_ipc_witness_pipe_state_r1
#define ipc_server_pid df_nc05_ipc_witness_server_pid_r1
#define ipc_create_event df_nc05_ipc_witness_create_event_r1
#define ipc_write df_nc05_ipc_witness_write_r1
#define ipc_read df_nc05_ipc_witness_read_r1
#define ipc_result df_nc05_ipc_witness_result_r1
#define ipc_cancel df_nc05_ipc_witness_cancel_r1
#define ipc_error df_nc05_ipc_witness_error_r1
#define ipc_close df_nc05_ipc_witness_close_r1

BOOL ipc_borrow(const struct df_nc05_native_registration_r1 *,
    const struct df_nc05_native_identity_r1 *, ULONGLONG, struct df_nc05_ipc_channel_loan_r1 *);
void ipc_attempt(const struct df_nc05_native_registration_r1 *,
    const struct df_nc05_native_identity_r1 *);
enum df_nc05_ipc_client_local_observation_r1 ipc_observation(void);
ULONGLONG ipc_tick(void);
BOOL ipc_handle_flags(HANDLE, DWORD *);
BOOL ipc_pipe_info(HANDLE, DWORD *, DWORD *, DWORD *, DWORD *);
BOOL ipc_pipe_state(HANDLE, DWORD *, DWORD *, DWORD *, DWORD *, wchar_t *, DWORD);
BOOL ipc_server_pid(HANDLE, ULONG *);
HANDLE ipc_create_event(SECURITY_ATTRIBUTES *, BOOL, BOOL, const wchar_t *);
BOOL ipc_write(HANDLE, const void *, DWORD, DWORD *, OVERLAPPED *);
BOOL ipc_read(HANDLE, void *, DWORD, DWORD *, OVERLAPPED *);
BOOL ipc_result(HANDLE, OVERLAPPED *, DWORD *, DWORD, BOOL);
BOOL ipc_cancel(HANDLE, OVERLAPPED *);
DWORD ipc_error(void);
BOOL ipc_close(HANDLE);
void df_nc05_ipc_witness_reset_r1(void);
#endif
