/* Export for offline COFF inventory only. No launcher or real carrier. */
#include "nc05_terminal_observer_r1.h"
enum df_q04_obs_status df_q04_terminal_inventory_probe(
    HANDLE job, const struct df_q04_obs_process_pin *pins, size_t n,
    struct df_q04_obs_terminal_cut *out)
{
    return df_q04_nc05_observe_terminal_cut(job,pins,n,out);
}
