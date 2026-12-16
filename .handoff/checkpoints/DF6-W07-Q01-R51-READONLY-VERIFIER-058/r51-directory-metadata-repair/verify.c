/* W07 exact-file offline comparison; no authority is created here. */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <sddl.h>
#include <shlobj.h>
#include <bcrypt.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#include <stdlib.h>

#ifndef PROFILE_R51
#error PROFILE_R51 must be 0 or 1
#endif
#if PROFILE_R51 != 0 && PROFILE_R51 != 1
#error PROFILE_R51 must be 0 or 1
#endif

#define CAP 1048576u
#define MF_CAP 2048u
static const char offpin[]="bd51e893b324c467b4f28029763fd6a571f51e0e3aa07f0c211429ebc939d7e6";
static const char listenpin[]="c0c398c475b823c135eda0246e36eaf8ef61fdf77efb1db3df783697ac89c0d6";
static const char *fmt = PROFILE_R51 ? "DF-R51-REVIEW/1" : "DF-Q01-REVIEW/1";

static int hex(char c) {return (c>='0'&&c<='9')||(c>='a'&&c<='f');}
static int hashtext(const char *s) {
    if(strlen(s)!=64)return 0;
    for(size_t i=0;i<64;i++)if(!hex(s[i]))return 0;
    return 1;
}
static int identifier(const char *s,size_t limit){
    size_t n=strlen(s);
    if(!n||n>limit||s[0]=='.'||s[n-1]=='.'||strstr(s,".."))return 0;
    for(size_t i=0;i<n;i++){
        char c=s[i];
        if(!((c>='0'&&c<='9')||(c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='-'||c=='_'||c=='.'))return 0;
    }
    return 1;
}
static int jsonname(const char *s){
    size_t n=strlen(s);
    return n>5&&identifier(s,96)&&!strcmp(s+n-5,".json");
}
static int listener(const char *s){
    if(strlen(s)!=46||strncmp(s,"listener-",9)||strcmp(s+41,".json"))return 0;
    for(size_t i=9;i<41;i++)if(!hex(s[i]))return 0;
    return 1;
}
static int profile(char *const p[8]){
    if(strcmp(p[0],fmt)||!identifier(p[2],96)||!identifier(p[3],96)||
       !jsonname(p[4])||!jsonname(p[6])||!hashtext(p[5])||!hashtext(p[7]))return 0;
    return !PROFILE_R51||(!strcmp(p[4],"R51-observer-offline-proof.json")&&!strcmp(p[5],offpin)&&
                            listener(p[6])&&!strcmp(p[7],listenpin));
}
static int widen(const char *s,wchar_t *w,size_t lim){
    size_t n=strlen(s);
    if(n>=lim)return 0;
    for(size_t i=0;i<=n;i++)w[i]=(unsigned char)s[i];
    return 1;
}
static int validpath(const wchar_t *p){
    size_t n=wcslen(p);
    if(n<4||n>=MAX_PATH-4||!((p[0]>='A'&&p[0]<='Z')||(p[0]>='a'&&p[0]<='z'))||p[1]!=':'||p[2]!='\\')return 0;
    wchar_t drive[4]={p[0],':','\\',0};
    if(GetDriveTypeW(drive)!=DRIVE_FIXED)return 0;
    const wchar_t *begin=p+3;
    for(const wchar_t *q=begin;;++q){
        wchar_t c=*q;
        if(!c||c=='\\'){
            if(q==begin||q[-1]=='.'||q[-1]==' '||*begin==' ')return 0;
            if(!c)return 1;
            begin=q+1;
        }else if(c<32||wcschr(L":/<>|\"?*",c))return 0;
    }
}
static HANDLE hold(const wchar_t *p,int dir){
    wchar_t literal[MAX_PATH],actual[MAX_PATH];
    if(swprintf(literal,MAX_PATH,L"\\\\?\\%ls",p)<0)return INVALID_HANDLE_VALUE;
    HANDLE h=CreateFileW(literal,dir?FILE_READ_ATTRIBUTES:GENERIC_READ,FILE_SHARE_READ,
              NULL,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT|(dir?FILE_FLAG_BACKUP_SEMANTICS:0),NULL);
    if(h==INVALID_HANDLE_VALUE)return h;
    BY_HANDLE_FILE_INFORMATION i;
    DWORD n=GetFinalPathNameByHandleW(h,actual,MAX_PATH,FILE_NAME_NORMALIZED|VOLUME_NAME_DOS);
    if(GetFileType(h)!=FILE_TYPE_DISK||!n||n>=MAX_PATH||CompareStringOrdinal(literal,-1,actual,-1,TRUE)!=CSTR_EQUAL||
       !GetFileInformationByHandle(h,&i)||(i.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT)||
       (!!(i.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)!=dir)||(!dir&&i.nNumberOfLinks!=1)){
        CloseHandle(h);return INVALID_HANDLE_VALUE;
    }
    return h;
}
static int read_exact(const wchar_t *p,unsigned char *b,DWORD cap,DWORD *size){
    wchar_t path[MAX_PATH]; HANDLE opened[MAX_PATH]; size_t count=0;
    DWORD want=0,got=0,extra=0; unsigned char e;
    LARGE_INTEGER a,z; int pass=0;
    if(!validpath(p))return 0;
    wcscpy(path,p);
    for(size_t i=3;path[i];i++){
        if(path[i]!='\\')continue;
        path[i]=0;
        HANDLE h=hold(path,1);
        if(h==INVALID_HANDLE_VALUE)goto done;
        opened[count++]=h;path[i]='\\';
    }
    HANDLE h=hold(path,0);
    if(h==INVALID_HANDLE_VALUE)goto done;
    opened[count++]=h;
    if(!GetFileSizeEx(h,&a)||a.QuadPart<=0||a.QuadPart>cap)goto done;
    want=(DWORD)a.QuadPart;
    if(!ReadFile(h,b,want,&got,NULL)||got!=want||
       !ReadFile(h,&e,1,&extra,NULL)||extra||
       !GetFileSizeEx(h,&z)||z.QuadPart!=a.QuadPart)goto done;
    *size=want;pass=1;
done:
    while(count)CloseHandle(opened[--count]);
    return pass;
}
static int sha(const unsigned char *b,DWORD n,char out[65]){
    BCRYPT_ALG_HANDLE a=NULL;
    UCHAR hash[32];
    if(BCryptOpenAlgorithmProvider(&a,BCRYPT_SHA256_ALGORITHM,NULL,0)<0)return 0;
    NTSTATUS rc=BCryptHash(a,NULL,0,(PUCHAR)b,n,hash,32);
    BCryptCloseAlgorithmProvider(a,0);
    if(rc<0)return 0;
    const char *alphabet="0123456789abcdef";
    for(unsigned i=0;i<32;i++){out[i*2]=alphabet[hash[i]>>4];out[i*2+1]=alphabet[hash[i]&15];}
    out[64]=0;return 1;
}
static int role(const char *sid){
    wchar_t w[128]; PSID expected=NULL; HANDLE t=NULL,thread=NULL;
    TOKEN_ELEVATION elevation; TOKEN_ELEVATION_TYPE elevtype; DWORD z;
    union { TOKEN_MANDATORY_LABEL label; unsigned char bytes[128]; } il;
    union {TOKEN_USER user; unsigned char bytes[512];} ub;
    if(OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&thread)){
        CloseHandle(thread);return 0;
    }
    if(GetLastError()!=ERROR_NO_TOKEN)return 0;
    if(!widen(sid,w,128)||!ConvertStringSidToSidW(w,&expected))return 0;
    int ok=0;
    unsigned char admin[SECURITY_MAX_SID_SIZE]; DWORD sz=sizeof(admin); BOOL member=TRUE;
    if(OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&t)&&
       GetTokenInformation(t,TokenElevation,&elevation,sizeof(elevation),&z)&&!elevation.TokenIsElevated&&
       GetTokenInformation(t,TokenElevationType,&elevtype,sizeof(elevtype),&z)&&elevtype!=TokenElevationTypeLimited&&
       GetTokenInformation(t,TokenIntegrityLevel,&il,sizeof(il),&z)&&IsValidSid(il.label.Label.Sid)&&
       *GetSidSubAuthorityCount(il.label.Label.Sid)>0&&
       *GetSidSubAuthority(il.label.Label.Sid,(DWORD)*GetSidSubAuthorityCount(il.label.Label.Sid)-1)==SECURITY_MANDATORY_MEDIUM_RID&&
       GetTokenInformation(t,TokenUser,&ub,sizeof(ub),&z)&&EqualSid(expected,ub.user.User.Sid)&&
       CreateWellKnownSid(WinBuiltinAdministratorsSid,NULL,admin,&sz)&&
       CheckTokenMembership(NULL,admin,&member)&&!member)ok=1;
    if(t)CloseHandle(t);
    LocalFree(expected);return ok;
}
static int readline(wchar_t *s,DWORD cap){
    DWORD n=0,mode=0; HANDLE h=GetStdHandle(STD_INPUT_HANDLE);
    if(!GetConsoleMode(h,&mode)||!(mode&ENABLE_LINE_INPUT)||!ReadConsoleW(h,s,cap-1,&n,NULL)||!n||s[n-1]!='\n')return 0;
    for(DWORD i=0;i+1<n;i++)if(!s[i]||s[i]=='\n'||(s[i]=='\r'&&i+2!=n))return 0;
    if(n>=2&&s[n-2]=='\r')n--;
    s[n-1]=0;return 1;
}
static int lines(unsigned char *buf,DWORD n,char *parts[8]){
    DWORD start=0; size_t k=0;
    for(DWORD i=0;i<n;i++){
        unsigned char c=buf[i];
        if(c=='\n'){
            if(k==8||i==start)return 0;
            if(buf[i-1]=='\r')buf[i-1]=0;
            buf[i]=0;parts[k++]=(char*)buf+start;start=i+1;
        }else if(c=='\r'){
            if(i+1>=n||buf[i+1]!='\n'||i==start)return 0;
        }else if(c<33||c>126)return 0;
    }
    return k==8&&start==n;
}
static int path_for(const wchar_t *pf,int which,const char *name,wchar_t out[MAX_PATH]){
    wchar_t wn[128];
    const wchar_t *root=PROFILE_R51?L"DistillFlow-R51":L"DistillFlow-Q01";
    const wchar_t *sub=PROFILE_R51||which?L"Custody":L"Authority";
    return widen(name,wn,128)&&swprintf(out,MAX_PATH,L"%ls\\%ls\\%ls\\%ls",pf,root,sub,wn)>=0;
}
static int check(void){
    unsigned char m[MF_CAP]; DWORD n=0;
    wchar_t path[MAX_PATH],pinw[68],pf[MAX_PATH];
    char pin[65],actual[65],*p[8];
    puts("Use only the manifest and its independent SHA-256 supplied by the authorized reviewer.");
    puts("Paste the full local manifest path (no surrounding quotes), then press Enter:");fflush(stdout);
    if(!readline(path,MAX_PATH))return 0;
    puts("Paste the independently supplied lowercase manifest SHA-256:");fflush(stdout);
    if(!readline(pinw,68)||wcslen(pinw)!=64)return 0;
    for(size_t i=0;i<64;i++){if(pinw[i]>127)return 0;pin[i]=(char)pinw[i];}
    pin[64]=0;
    if(!hashtext(pin)||!read_exact(path,m,MF_CAP,&n)||!sha(m,n,actual)||strcmp(pin,actual)||
       !lines(m,n,p)||!profile(p)||!role(p[1]))return 0;
    if(FAILED(SHGetFolderPathW(NULL,CSIDL_PROGRAM_FILES,NULL,SHGFP_TYPE_CURRENT,pf)))return 0;
    unsigned char *b=malloc(CAP);
    if(!b)return 0;
    int ok=path_for(pf,0,p[4],path)&&read_exact(path,b,CAP,&n)&&sha(b,n,actual)&&!strcmp(actual,p[5])&&
           path_for(pf,1,p[6],path)&&read_exact(path,b,CAP,&n)&&sha(b,n,actual)&&!strcmp(actual,p[7]);
    SecureZeroMemory(b,CAP);free(b);
    if(ok)printf("manifest=%s\nfirst=%s\nsecond=%s\n",pin,p[5],p[7]);
    return ok;
}
int main(int argc,char **argv){
    (void)argv;
    DWORD mode=0;
    if(argc!=1||!GetConsoleMode(GetStdHandle(STD_OUTPUT_HANDLE),&mode))return 2;
    printf("%s: offline read-only review; no qualification or runtime dispatch.\n",fmt);
    int ok=check();
    puts(ok?"FILES_MATCHED_REVIEW_ONLY":"HOLD_NO_QUALIFICATION");
    puts("Press Enter to close.");fflush(stdout);
    wchar_t end[8]; (void)readline(end,8);
    return ok?0:2;
}

