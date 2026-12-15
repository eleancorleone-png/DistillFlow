/* Ordinary Windows process tests only. Trivial seeded fixture keys, NEVER
   part of the library; no protected source, registration or actual NC05. */
#ifndef Q04_ISOLATED_TEST_ONLY
#error Not a product source
#endif
#include "custody_r24.h"
#include <sodium.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#define MUST(e) do{if(!(e)){fprintf(stderr,"fixture check %u failed\n",(unsigned)__LINE__);exit(20);}}while(0)
static struct df_nc05_registration_read_lease_r1 loan;
static int scenario,called;
static BYTE original_signature[64];
const BYTE df_nc05_qualified_registrar_ed25519_root_r1[32]={0x3b,0x6a,0x27,0xbc,0xce,0xb6,0xa4,0x2d,0x62,0xa3,0xa8,0xd0,0x2a,0x6f,0x0d,0x73,0x65,0x32,0x15,0x77,0x1d,0xe2,0x43,0xa6,0x3a,0xc0,0x48,0xa1,0x8b,0x59,0xda,0x29};
const struct q04_policy_r24 df_q04_release_policy_r24={{0x8a,0x88,0xe3,0xdd,0x74,0x09,0xf1,0x95,0xfd,0x52,0xdb,0x2d,0x3c,0xba,0x5d,0x72,0xca,0x67,0x09,0xbf,0x1d,0x94,0x12,0x1b,0xf3,0x74,0x88,0x01,0xb4,0x0f,0x6f,0x5c},{33},{35},10000};
static void sign_test(int kind,const BYTE *msg,DWORD n,BYTE *sig) {
    BYTE seed[32],pk[32],sk[64];
    memset(seed,kind,32);
    MUST(crypto_sign_seed_keypair(pk,sk,seed)==0);
    MUST(!memcmp(pk,kind?df_q04_release_policy_r24.custody_public_key:
                       df_nc05_qualified_registrar_ed25519_root_r1,32));
    MUST(crypto_sign_detached(sig,NULL,msg,n,sk)==0);
    sodium_memzero(sk,64);
}
BOOL df_q04_broker_current_custody_r24(DWORD phase,const BYTE nonce[32],
  const struct df_nc05_native_identity_r1 *observed,struct q04_response_r24 *out) {
    BYTE msg[512];
    ++called;
    MUST(phase==(DWORD)called && observed->process_id==loan.pins.executor.process_id);
    if(scenario==1 || (scenario==2 && phase==2))return FALSE;
    out->lease=loan;
    if(scenario==6 && phase==2)out->lease.pins.registration_generation[31]^=1;
    if(scenario==7)out->lease.approved_wire_contract_sha256[31]^=1;
    if(scenario==8)out->lease.pins.release[31]^=1;
    if(scenario==10)out->lease.pins.executor.token_id.LowPart++;
    if(scenario==11)out->lease.pins.object.FileId.Identifier[15]^=1;
    MUST(df_q04_assertion_r24(phase,nonce,&out->lease,msg));
    MUST(!memcmp(msg,"Q04CUST24CURRENT",16) && msg[16]==(BYTE)phase && !memcmp(msg+20,nonce,32));
    MUST(msg[56]==17 && msg[100]==1 && msg[224]==33 && msg[448]==35 && msg[480]==36);
    if(scenario==4)msg[20]^=1;
    if(scenario==5)msg[16]^=3;
    sign_test(scenario==14?0:1,msg,512,out->signature);
    if(scenario==3)out->signature[63]^=1;
    if(scenario==9) {
        if(phase==1)memcpy(original_signature,out->signature,64);
        else memcpy(out->signature,original_signature,64);
    }
    return TRUE;
}
int main(int argc,char **argv) {
    static const BYTE profile[32]={0xd0,0x10,0x0c,0xed,0xfe,0x80,0x6f,0x81,0xc4,0xb5,0xf3,0xc9,0x83,0xdc,0x99,0x64,0x96,0x1f,0x65,0x5e,0x72,0x58,0x38,0x6e,0x39,0x7a,0x6b,0x05,0x2a,0xd1,0xb9,0x78},sch[32]={0x71,0x94,0xfb,0x95,0x1e,0x4f,0xf7,0x67,0x04,0xb9,0xf0,0x8d,0xa4,0x8e,0x6e,0x38,0x98,0x17,0xa7,0x3b,0xfd,0xd6,0x1d,0xba,0x22,0xbd,0x2a,0x5d,0x8e,0x88,0xfc,0x83};
    struct df_nc05_native_registration_r1 result,empty={0};
    struct df_nc05_native_identity_r1 *id=&loan.pins.executor;
    BYTE frame[480]={'N','C','0','5','R','E','G','1',1,0,0,0,1};
    DWORD wrote=0;
    BOOL ok;
    HANDLE h;
    LARGE_INTEGER zero={0},cursor;
    struct df_nc05_registration_read_lease_r1 again;
    MUST(argc==2 && sodium_init()>=0);
    scenario=atoi(argv[1]);
    loan.abi=1; id->process_id=17; id->session_id=11;id->sid_size=12;
    id->sid[0]=1; id->sid[1]=1; id->sid[7]=5; id->sid[8]=19;
    id->token_id.LowPart=20;id->authentication_id.LowPart=21;id->modified_id.LowPart=22;
    id->process_birth.dwLowDateTime=23;
    frame[16]=17;frame[20]=11;frame[24]=12;frame[28]=20;frame[36]=21;frame[44]=22;frame[52]=23;
    memcpy(frame+60,id->sid,12); memcpy(frame+128,profile,32); memcpy(frame+160,sch,32);
    loan.pins.release[0]=frame[192]=33;loan.pins.host_epoch[0]=frame[224]=37;
    loan.pins.attempt[0]=frame[256]=38;loan.pins.registration_generation[0]=frame[288]=39;
    loan.pins.prearmed_observer[0]=frame[320]=40;loan.pins.protected_fixture[0]=frame[352]=41;
    loan.pins.effective_rights[0]=frame[384]=42;
    loan.approved_wire_contract_sha256[0]=35;loan.current_custody_receipt_sha256[0]=36;
    sign_test(0,frame,416,frame+416);
    if(scenario==12)frame[479]^=1;
    MUST(crypto_hash_sha256(loan.pins.exact_signed_original,frame,sizeof frame)==0);
    h=CreateFileW(L"ordinary.test",GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    MUST(h!=INVALID_HANDLE_VALUE && WriteFile(h,frame,480,&wrote,NULL) && wrote==480 && CloseHandle(h));
    h=CreateFileW(L"ordinary.test",GENERIC_READ|(scenario==13?GENERIC_WRITE:0),0,NULL,OPEN_EXISTING,0,NULL);
    MUST(h!=INVALID_HANDLE_VALUE && GetFileInformationByHandleEx(h,FileIdInfo,&loan.pins.object,sizeof loan.pins.object));
    if(scenario==15)MUST(SetHandleInformation(h,HANDLE_FLAG_INHERIT,HANDLE_FLAG_INHERIT));
    loan.borrowed_original=h;
    memset(&result,0xcc,sizeof result);
    ok=df_nc05_native_read_registration_r1(id,&result);
    if((ok!=FALSE)!=(scenario==0))fprintf(stderr,"unexpected phase count=%d case=%d\n",called,scenario);
    MUST((ok!=FALSE)==(scenario==0));
    if(ok)MUST(result.abi==1 && !memcmp(result.registration,loan.pins.exact_signed_original,32));
    else MUST(!memcmp(&result,&empty,sizeof result));
    MUST(SetFilePointerEx(h,zero,&cursor,FILE_CURRENT));
    MUST(cursor.QuadPart==((scenario==0||scenario==2||scenario==6||scenario==9||scenario==12)?480:0));
    MUST(called==((scenario==0||scenario==2||scenario==6||scenario==9)?2:1));
    MUST(!df_nc05_native_read_registration_r1(id,&result));
    MUST(!df_nc05_custody_acquire_authenticated_registration_read_lease_r1(id,&again));
    MUST(CloseHandle(h) && DeleteFileW(L"ordinary.test"));
    puts("Q04_R24_ISOLATED_ONLY");
    return 0;
}
