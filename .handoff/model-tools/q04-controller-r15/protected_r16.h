#ifndef DF_Q04_PROTECTED_R16_H
#define DF_Q04_PROTECTED_R16_H
#include "slot_r15.h"
/* Candidate controller-private layout; not a new public ABI, the historical
 * provider's ABI, or an enrollment API. No wire pointers or client inputs.
 * The protected owner must ALREADY satisfy the full authentication,
 * provenance and durable admission requirements of slot_r15.h and
 * nc05_guard_ports_r1.h. Read on every call under the retained guard;
 * synchronous and non-reentrant. FALSE initially means no loan. Later
 * failures do not detach a loan: the existing reject/retire paths retain
 * responsibility. No effects, writes, issuer keys or fallback.
 *
 * References belong to this owner through reject/retire, not the adapter.
 * Required: non-inheritable restricted references to the admitted controller
 * process/thread (synchronization only), a separate FILE_READ_ATTRIBUTES
 * reference to THE SAME OPEN of #17, and its independently pinned FileId.
 * Owner guarantees scope, actual rights, continuity (no numeric-handle
 * reuse), backing path/ancestry, ACL, no rollback, and no other consumers
 * or in-process hooks. A local observation cannot prove those conditions.
 * Do not sample the current process or current DB to create authority.
 */
struct df_nc05_authority_loan_r16 {
    struct r15_cut cut;
    HANDLE owner_process, owner_thread, main_reference;
    FILE_ID_INFO pinned_main;
};
/* Intentionally unresolved on builds without that independent source. */
BOOL df_nc05_authority_read_lease_r16(struct df_nc05_authority_loan_r16 *);
#endif
