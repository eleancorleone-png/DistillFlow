/* Linux fixture only. These values model plain 
   metadata, not Windows handles, concurrency, CNG, ACLs or registration. */
#if !defined(DF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1) || defined(_WIN32)
#error NOT A NATIVE HEADER
#endif
#include "nc05_held_registration_review_r1.h"
#include <assert.h>
#include <string.h>
#include <openssl/sha.h>
#define crypto_sign_PUBLICKEYBYTES 32
#define crypto_sign_BYTES 64
extern int sodium_init(void);
extern int crypto_sign_verify_detached(const unsigned char *,const unsigned char *,unsigned long long,const unsigned char *);
#define HANDLE_FLAG_INHERIT 1u
#define FILE_ATTRIBUTE_DIRECTORY 16u
#define FILE_ATTRIBUTE_REPARSE_POINT 1024u
enum { FileIdInfo,FileAttributeTagInfo,FileStandardInfo,FILE_TYPE_DISK };
typedef struct {DWORD FileAttributes;} FILE_ATTRIBUTE_TAG_INFO;
typedef struct {int Directory,DeletePending,NumberOfLinks; struct {int64_t QuadPart;} EndOfFile;} FILE_STANDARD_INFO;
enum scenario { EXACT, INHERITED, DIRECTORY, REPARSE, PENDING, MULTILINK, SIZE, SHORT_READ, 
                MOVED_AFTER, WRONG_SCOPE, WRONG_ID, WRONG_SHA, BAD_SIG, HASH_FAIL, CLOSE_FAIL };
static enum scenario mode;
static BYTE fixture[DF_NC05_REG_BYTES];
static unsigned reads;
static DWORD GetFileType(HANDLE obj){assert(obj==fixture);return FILE_TYPE_DISK;}
static BOOL GetHandleInformation(HANDLE obj,DWORD *flags){
    assert(obj==fixture); *flags=mode==INHERITED?HANDLE_FLAG_INHERIT:0;return TRUE;
}
static BOOL GetFileInformationByHandleEx(HANDLE obj,DWORD kind,void *out,DWORD n){
    assert(obj==fixture);
    memset(out,0,n);
    if(kind==FileIdInfo){
        FILE_ID_INFO *id=out; assert(n==sizeof(*id));
        id->VolumeSerialNumber=1;id->FileId.Identifier[0]=(BYTE)((mode==MOVED_AFTER && reads)?9:2);
    }else if(kind==FileAttributeTagInfo){
        FILE_ATTRIBUTE_TAG_INFO *attrs=out;assert(n==sizeof(*attrs));
        attrs->FileAttributes=mode==DIRECTORY?FILE_ATTRIBUTE_DIRECTORY:mode==REPARSE?FILE_ATTRIBUTE_REPARSE_POINT:0;
    }else{
        FILE_STANDARD_INFO *s=out;assert(n==sizeof(*s)&&kind==FileStandardInfo);
        s->DeletePending=mode==PENDING;s->NumberOfLinks=mode==MULTILINK?2:1;
        s->EndOfFile.QuadPart=mode==SIZE?481:480;
    }
    return TRUE;
}
static BOOL ReadFile(HANDLE obj,BYTE *raw,DWORD count,DWORD *got,void *ov){
    assert(obj==fixture&&count==480&&ov==NULL&&reads==0);reads++;
    *got=mode==SHORT_READ?479:480;memcpy(raw,fixture,*got);return TRUE;
}
typedef void *BCRYPT_ALG_HANDLE;
#define BCRYPT_SUCCESS(code) ((code)==0)
#define BCRYPT_SHA256_ALGORITHM 1
#define MS_PRIMITIVE_PROVIDER 2
static int BCryptOpenAlgorithmProvider(BCRYPT_ALG_HANDLE *out,int alg,int provider,int flags){
    assert(alg==1&&provider==2&&!flags); *out=fixture; return 0;
}
static int BCryptHash(BCRYPT_ALG_HANDLE alg,void *key,DWORD n,BYTE *data,DWORD len,BYTE *out,DWORD size){
    assert(alg==fixture&&!key&&!n&&len==480&&size==32);return mode==HASH_FAIL||!SHA256(data,len,out);
}
static int BCryptCloseAlgorithmProvider(BCRYPT_ALG_HANDLE alg,int flags){
    assert(alg==fixture&&!flags);return mode==CLOSE_FAIL;
}
