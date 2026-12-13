#ifndef DF_NC05_IPC_NATIVE_LENDER_WITNESS_R1_H
#define DF_NC05_IPC_NATIVE_LENDER_WITNESS_R1_H
#ifndef DF_NC05_IPC_LENDER_TEST_R1
#error This witness cannot be built into a release.
#endif
#define d_borrow df_nc05_lender_witness_borrow_r1
#define d_confirm df_nc05_lender_witness_confirm_r1
#define d_lend df_nc05_lender_witness_lend_r1
#define d_tick df_nc05_lender_witness_tick_r1
#define d_flags df_nc05_lender_witness_flags_r1
#define d_proc_id df_nc05_lender_witness_proc_id_r1
#define d_proc_times df_nc05_lender_witness_proc_times_r1
#define d_wait df_nc05_lender_witness_wait_r1
#define d_open_token df_nc05_lender_witness_open_token_r1
#define d_token_info df_nc05_lender_witness_token_info_r1
#define d_sid df_nc05_lender_witness_sid_r1
#define d_sid_size df_nc05_lender_witness_sid_size_r1
#define d_open df_nc05_lender_witness_open_r1
#define d_pipe_info df_nc05_lender_witness_pipe_info_r1
#define d_pipe_pid df_nc05_lender_witness_pipe_pid_r1
#define d_pipe_session df_nc05_lender_witness_pipe_session_r1
#define d_pipe_set df_nc05_lender_witness_pipe_set_r1
#define d_pipe_state df_nc05_lender_witness_pipe_state_r1
#define d_peek df_nc05_lender_witness_peek_r1
#define d_close df_nc05_lender_witness_close_r1
BOOL d_borrow(ULONGLONG, struct df_nc05_controller_enrollment_r1 *);
BOOL d_confirm(const struct df_nc05_controller_enrollment_r1 *, ULONGLONG);
BOOL d_lend(const struct df_nc05_native_registration_r1 *, const struct df_nc05_native_identity_r1 *, ULONGLONG, struct df_nc05_ipc_channel_loan_r1 *);
ULONGLONG d_tick(void);
BOOL d_flags(HANDLE, DWORD *);
DWORD d_proc_id(HANDLE);
BOOL d_proc_times(HANDLE, FILETIME *, FILETIME *, FILETIME *, FILETIME *);
DWORD d_wait(HANDLE, DWORD);
BOOL d_open_token(HANDLE, DWORD, HANDLE *);
BOOL d_token_info(HANDLE, TOKEN_INFORMATION_CLASS, void *, DWORD, DWORD *);
BOOL d_sid(PSID);
DWORD d_sid_size(PSID);
HANDLE d_open(const wchar_t *, DWORD, DWORD, SECURITY_ATTRIBUTES *, DWORD, DWORD, HANDLE);
BOOL d_pipe_info(HANDLE,DWORD *,DWORD *,DWORD *,DWORD *);
BOOL d_pipe_pid(HANDLE, ULONG *);
BOOL d_pipe_session(HANDLE, ULONG *);
BOOL d_pipe_set(HANDLE,DWORD *,DWORD *,DWORD *);
BOOL d_pipe_state(HANDLE,DWORD *,DWORD *,DWORD *,DWORD *,wchar_t *,DWORD);
BOOL d_peek(HANDLE,void *,DWORD,DWORD *,DWORD *,DWORD *);
BOOL d_close(HANDLE);
void df_nc05_lender_witness_reset_r1(void);
#endif
