/* Synthetic-only local ABI test. The two minimal query references belong
 * solely to this fixture's own process. All principals and pins in the
 * assertions are invented; this MUST NOT represent live identities.
 * No successful loan is ever passed to a client or operational endpoint.
 */
#ifndef Q04_ISOLATED_TEST_ONLY
#error Not a product source
#endif
#include "enrollment_r25.h"
#include <sodium.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#define MUST(x) do {if(!(x)){fprintf(stderr,"fixture check %u failed\n",(unsigned)__LINE__);exit(20);}}while(0)
const BYTE df_nc05_qualified_registrar_ed25519_root_r1[32]={0x3b,0x6a,0x27,0xbc,0xce,0xb6,0xa4,0x2d,0x62,0xa3,0xa8,0xd0,0x2a,0x6f,0x0d,0x73,0x65,0x32,0x15,0x77,0x1d,0xe2,0x43,0xa6,0x3a,0xc0,0x48,0xa1,0x8b,0x59,0xda,0x29};
const struct q04_policy_r24 df_q04_release_policy_r24={{0x8a,0x88,0xe3,0xdd,0x74,0x09,0xf1,0x95,0xfd,0x52,0xdb,0x2d,0x3c,0xba,0x5d,0x72,0xca,0x67,0x09,0xbf,0x1d,0x94,0x12,0x1b,0xf3,0x74,0x88,0x01,0xb4,0x0f,0x6f,0x5c},{33},{35},10000};
const BYTE df_q04_controller_enrollment_public_key_r25[32]={0x81,0x39,0x77,0x0e,0xa8,0x7d,0x17,0x5f,0x56,0xa3,0x54,0x66,0xc3,0x4c,0x7e,0xcc,0xcb,0x8d,0x8a,0x91,0xb4,0xee,0x37,0xa2,0x5d,0xf6,0x0f,0x5b,0x8f,0xc9,0xb3,0x94};
typedef struct df_nc05_controller_enrollment_byte_r2 loan_t;
static int scenario;
static DWORD calls;
static loan_t original;
static BYTE first[64];
BOOL df_q04_broker_current_enrollment_r25(DWORD phase,const BYTE nonce[32],ULONGLONG deadline,
    struct q04_current_enrollment_r25 *reply) {
    BYTE msg[Q04_MESSAGE_R25],seed[32],pub[32],sk[64];
    ++calls;
    MUST(phase==calls && phase<=2);
    if(scenario==1 || (scenario==2 && phase==2))return FALSE;
    reply->loan=original;
    reply->protected_scope[0]=17;
    if(scenario==3)reply->loan.binding.release[1]^=1;
    if(scenario==4 && phase==2)reply->loan.binding.attempt[2]^=1;
    if(scenario==5 && phase==2)reply->loan.controller_identity.modified_id.HighPart++;
    if(scenario==6 && phase==2)reply->protected_scope[5]=9;
    if(scenario==7 && phase==2)reply->loan.enrollment_original_sha256[3]=67;
    if(scenario==8 && phase==2)reply->loan.deadline_tick_ms--;
    if(scenario==9)reply->loan.controller_primary_query_token=reply->loan.controller_process;
    if(scenario==10) {reply->loan.deadline_tick_ms=deadline+1;
        MUST(!df_q04_enrollment_message_r25(phase,nonce,deadline,reply,msg)); return TRUE;}
    if(scenario==11) {reply->loan.controller_identity.sid[8]=1;
        MUST(!df_q04_enrollment_message_r25(phase,nonce,deadline,reply,msg)); return TRUE;}
    MUST(df_q04_enrollment_message_r25(phase,nonce,deadline,reply,msg));
    MUST(!memcmp(msg,"Q04ENROLL25BOUND",16) && msg[16]==phase && !memcmp(msg+20,nonce,32));
    MUST(msg[72]==1 && msg[184]==2 && msg[296+32*4]==5 && msg[616]==35);
    if(scenario==12)msg[20]^=1;
    if(scenario==13)msg[16]^=1;
    if(scenario==14)msg[52]^=1;
    memset(seed,scenario==15?1:2,32);
    MUST(crypto_sign_seed_keypair(pub,sk,seed)==0);
    if(scenario!=15)MUST(!memcmp(pub,df_q04_controller_enrollment_public_key_r25,32));
    MUST(crypto_sign_detached(reply->signature,NULL,msg,sizeof msg,sk)==0);
    sodium_memzero(sk,64);
    if(phase==1)memcpy(first,reply->signature,64);
    if(scenario==16 && phase==2)memcpy(reply->signature,first,64);
    return TRUE;
}
int main(int argc,char **argv) {
    HANDLE self=GetCurrentProcess();
    loan_t loan={0};
    struct df_nc05_native_registration_r1 *b=&original.binding;
    ULONGLONG deadline;
    BOOL got,confirmed;
    MUST(argc==2 && sodium_init()>=0);
    scenario=atoi(argv[1]);
    b->abi=DF_NC05_NATIVE_ABI_R1;
    b->expected.process_id=1;b->expected.session_id=1;b->expected.process_birth.dwLowDateTime=23;
    b->expected.sid[0]=1;b->expected.sid[1]=1;b->expected.sid[8]=1;b->expected.sid_size=12;
    original.controller_identity=b->expected;
    original.controller_identity.process_id=2;original.controller_identity.sid[8]=2;
    b->profile[0]=1;b->schedule[0]=2;b->release[0]=33;b->host_epoch[0]=4;
    b->attempt[0]=5;b->registration[0]=6;b->prearmed_observer[0]=7;b->protected_fixture[0]=8;
    original.enrollment_original_sha256[0]=9;
    MUST(DuplicateHandle(self,self,self,&original.controller_process,
         SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION,scenario==17,0));
    MUST(OpenProcessToken(self,TOKEN_QUERY,&original.controller_primary_query_token));
    deadline=GetTickCount64()+1800;
    original.deadline_tick_ms=deadline-100;
    if(scenario==18)deadline+=5000;
    got=df_nc05_trusted_borrow_controller_enrollment_byte_r2(deadline,&loan);
    MUST(got==(scenario==0 || scenario==2 || (scenario>=4 && scenario<=8) || scenario==16 ||
               scenario==19 || scenario==20));
    if(!got) {
        MUST(sodium_is_zero((const BYTE*)&loan,sizeof loan) && calls==(scenario==18?0u:1u));
    } else {
        if(scenario==19)loan.binding.registration[1]^=1;
        confirmed=df_nc05_trusted_confirm_controller_enrollment_byte_r2(
            &loan,loan.deadline_tick_ms+(scenario==20?1u:0u));
        MUST(confirmed==(scenario==0));
        MUST(calls==(scenario>=19?1u:2u));
        MUST(!df_nc05_trusted_confirm_controller_enrollment_byte_r2(&loan,loan.deadline_tick_ms));
    }
    MUST(!df_nc05_trusted_borrow_controller_enrollment_byte_r2(deadline,&loan));
    MUST(CloseHandle(original.controller_primary_query_token));
    MUST(CloseHandle(original.controller_process));
    puts("Q04_R25_ISOLATED_ONLY");
    return 0;
}
