/* No provider linked. Equality only, even for synthetic or incomplete inputs. */
#if !defined(__linux__) || defined(_WIN32)
#error isolated Linux fixture only
#endif
#include "nc05_lease_continuity_r1.h"
#include <stdio.h>
int main(void) {
    struct df_nc05_registration_read_lease_r1 a = {0}, b;
    struct df_nc05_native_identity_r1 id = {0};
    int h1=1, h2=2;
    unsigned n=0;
    id.process_id=1; id.session_id=2; id.process_birth.dwLowDateTime=3; id.sid_size=8;
    a.abi=1; a.pins.executor=id; a.borrowed_original=&h1;
    b=a;
#define CHECK(x) do { if (!(x)) {fprintf(stderr,"line %d\n",__LINE__); return 1;} ++n; } while(0)
#define SAME nc05_same_lease_cut_r1(&a,&b,&id)
#define CHANGE(x) do { b=a; b.x++; CHECK(!SAME); } while(0)
    CHECK(SAME);
    CHECK(!nc05_same_lease_cut_r1(NULL,&b,&id));
    CHECK(!nc05_same_lease_cut_r1(&a,NULL,&id));
    CHECK(!nc05_same_lease_cut_r1(&a,&b,NULL));
    b.borrowed_original=&h2; CHECK(!SAME);
    CHANGE(abi); CHANGE(pins.object.VolumeSerialNumber); CHANGE(pins.object.FileId.Identifier[15]);
    CHANGE(pins.executor.session_id); CHANGE(pins.executor.process_id);
    CHANGE(pins.executor.token_id.LowPart); CHANGE(pins.executor.token_id.HighPart);
    CHANGE(pins.executor.authentication_id.LowPart); CHANGE(pins.executor.authentication_id.HighPart);
    CHANGE(pins.executor.modified_id.LowPart); CHANGE(pins.executor.modified_id.HighPart);
    CHANGE(pins.executor.process_birth.dwLowDateTime); CHANGE(pins.executor.process_birth.dwHighDateTime);
    CHANGE(pins.executor.sid_size); CHANGE(pins.executor.sid[7]);
    CHANGE(pins.exact_signed_original[31]); CHANGE(pins.release[31]); CHANGE(pins.host_epoch[31]);
    CHANGE(pins.attempt[31]); CHANGE(pins.registration_generation[31]); CHANGE(pins.prearmed_observer[31]);
    CHANGE(pins.protected_fixture[31]); CHANGE(pins.effective_rights[31]);
    CHANGE(approved_wire_contract_sha256[31]); CHANGE(current_custody_receipt_sha256[31]);
    b=a; id.process_id++; CHECK(!SAME); id.process_id--;
    b.pins.executor.sid[8]=1; CHECK(SAME); /* inactive bytes not a new identity criterion */
    printf("{\"scope\":\"value_comparison_only\",\"checks\":%u,\"authority\":false,\"windows\":false}\n",n);
    return 0;
}
