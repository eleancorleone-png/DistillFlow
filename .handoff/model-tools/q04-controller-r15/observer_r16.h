#ifndef DF_Q04_OBSERVER_R16_H
#define DF_Q04_OBSERVER_R16_H
#include "observer_private_cut_r1.h"

/* Candidate, in-process only. A separately admitted owner lends three
 * stable, non-inheritable SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
 * references and JOB_OBJECT_QUERY on the same job. No alias, close/reuse,
 * concurrent mutation or role lookup. Ownership always stays outside.
 * Prearm here verifies only live membership for this retained cohort,
 * NOT formal W.arm, provenance, ancestry, rights, custody or authority.
 * deadline is the original exclusive GetTickCount64 deadline, not renewable.
 * Dedicated single-process/single-thread once; on any failure, hold. */
BOOL df_q04_observer_bind_r16(const struct df_q04_held_cut_input_r1 *, ULONGLONG deadline);
enum df_q04_cut_hold_r1 df_q04_observer_finish_r16(
    const struct df_q04_held_cut_input_r1 *, struct df_q04_private_cut_r1 *);
#endif
