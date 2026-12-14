/* Native public fixture. No real registrar or lease providers. */
#define main unused_held_fixture_main
#include "win_held_fixture.c"
#undef main
#include "nc05_registration_provider_test_witness_r1.h"

static HANDLE file;
static struct df_nc05_reg_original_pins_r1 input_pins;
static BOOL confirm_ok;
static unsigned sequence;

BOOL df_nc05_synthetic_acquire_registration_lease_r1(
  const struct df_nc05_native_identity_r1 *actual,struct df_nc05_registration_read_lease_r1 *lease) {
    if(sequence!=0 || actual->process_id!=input_pins.executor.process_id)return FALSE;
    sequence=1;
    lease->abi=DF_NC05_NATIVE_ABI_R1;lease->borrowed_original=file;lease->pins=input_pins;
    lease->approved_wire_contract_sha256[0]=1;lease->current_custody_receipt_sha256[0]=2;
    return TRUE;
}
enum df_nc05_reg_review df_nc05_synthetic_review_held_registration_r1(
  HANDLE candidate,const struct df_nc05_reg_original_pins_r1 *pins,
  const struct df_nc05_native_identity_r1 *actual){
    if(sequence!=1||candidate!=file)return DF_NC05_REG_HOLD_ARGUMENT;
    sequence=2;
    return fixture_compare(candidate,pins,actual);
}
BOOL df_nc05_synthetic_confirm_registration_lease_r1(
  const struct df_nc05_registration_read_lease_r1 *lease,
  const struct df_nc05_native_identity_r1 *actual){
    if(sequence!=2||lease->borrowed_original!=file||actual->process_id!=input_pins.executor.process_id)return FALSE;
    sequence=3;
    return confirm_ok;
}
static BOOL zero_output(const struct df_nc05_native_registration_r1 *p){
    const unsigned char *b=(const unsigned char*)p;
    for(size_t i=0;i<sizeof(*p);++i) if(b[i])return FALSE;
    return TRUE;
}
static int one_join(unsigned i) {
    static const wchar_t *const names[]={L"join-denied.bin",L"join-matched.bin"};
    struct df_nc05_reg_original_pins_r1 *p=&input_pins;
    struct df_nc05_native_registration_r1 output;
    BYTE *slots[]={p->release,p->host_epoch,p->attempt,p->registration_generation,
                   p->prearmed_observer,p->protected_fixture,p->effective_rights};
    DWORD n=0;
    HANDLE w=CreateFileW(names[i],GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    if(w==INVALID_HANDLE_VALUE)return 20;
    BOOL wrote=WriteFile(w,wire,(DWORD)sizeof wire,&n,NULL)&&n==(DWORD)sizeof wire&&FlushFileBuffers(w);
    if(!CloseHandle(w)||!wrote)return 21;
    file=CreateFileW(names[i],GENERIC_READ,0,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(file==INVALID_HANDLE_VALUE)return 22;
    confirm_ok=(i==1);sequence=0;volatile LONG latch=0;
    int rc=0;
    LARGE_INTEGER z={0},before={0},after={0};
    memset(p,0,sizeof *p);
    if(!GetFileInformationByHandleEx(file,FileIdInfo,&p->object,(DWORD)sizeof p->object)) {rc=23;goto done;}
    p->executor.process_id=410;p->executor.session_id=2;p->executor.sid_size=28;
    p->executor.token_id.LowPart=41;p->executor.authentication_id.LowPart=42;
    p->executor.modified_id.LowPart=43;p->executor.process_birth.dwLowDateTime=44;
    p->executor.process_birth.dwHighDateTime=1;memcpy(p->executor.sid,wire+60,28);
    memcpy(p->exact_signed_original,frozen,32);
    for(unsigned j=0;j<7;++j) memcpy(slots[j],wire+192+j*32,32);
    memset(&output,0xff,sizeof output);
    BOOL got=df_nc05_test_read_registration_once_r1(&latch,&p->executor,&output);
    if(got!=confirm_ok||sequence!=3||!SetFilePointerEx(file,z,&before,FILE_CURRENT)||before.QuadPart!=480){rc=24;goto done;}
    if(confirm_ok) {
      if(memcmp(output.registration,frozen,32)!=0||memcmp(output.registration,p->registration_generation,32)==0){rc=25;goto done;}
    } else if(!zero_output(&output)){rc=26;goto done;}
    if(df_nc05_test_read_registration_once_r1(&latch,&p->executor,&output)||
       sequence!=3||!zero_output(&output)||!SetFilePointerEx(file,z,&after,FILE_CURRENT)||
       after.QuadPart!=before.QuadPart){rc=27;goto done;}
    printf("case=%u synthetic_confirm=%d repeated_denied=1 cursor=480 no_authority=1\n",i,(int)confirm_ok);
done:
    if(!CloseHandle(file))rc=28;
    return rc;
}
int main(void) {
    if(sodium_init()<0) return 10;
    for(unsigned i=0;i<2;i++){int r=one_join(i);if(r)return r;}
    puts("PASS joined native read on public fixture; lease and confirmation synthetic.");
    return 0;
}
