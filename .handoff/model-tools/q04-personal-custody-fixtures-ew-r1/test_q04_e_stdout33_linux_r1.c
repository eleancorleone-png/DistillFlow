#if !defined(__linux__) || defined(_WIN32) || !defined(DF_ONLY_SYNTHETIC)
#error isolated Linux mock only
#endif
#include "windows.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

int wmain(int argc,wchar_t **argv);
static wchar_t fixture[]=L"0123456789abcdef0123456789abcdef";
static wchar_t entry[]=L"fixture";
static wchar_t extra[]=L"extra";
static BYTE observed[38];
static int marker, ns, nf, nw, ok;
static DWORD kind, count;
static HANDLE selected;
static unsigned cases;
HANDLE GetStdHandle(DWORD what) {
    assert(what==STD_OUTPUT_HANDLE);
    ++ns;return selected;
}
DWORD GetFileType(HANDLE h) {
    assert(h==&marker && ns==1);
    ++nf;return kind;
}
BOOL WriteFile(HANDLE h,const void *p,DWORD n,DWORD *got,void *ov) {
    DWORD copy;
    assert(h==&marker && ns==1 && nf==1 && nw==0 && n==33 && got && !ov);
    ++nw;
    *got=count;
    copy=count<n?count:n;
    memcpy(observed,p,copy);
    return ok;
}
static void reset(void) {
    ns=nf=nw=0;ok=1;kind=FILE_TYPE_PIPE;count=33;selected=&marker;
    memset(observed,0xa5,sizeof(observed));
}
static void call(int argc,wchar_t **a,int wanted,int a_ns,int a_nf,int a_nw) {
    assert(wmain(argc,a)==wanted);
    assert(ns==a_ns && nf==a_nf && nw==a_nw);
    ++cases;
}
static void bad(const wchar_t *n) {
    wchar_t *args[3]={entry,(wchar_t *)n,NULL};
    reset();call(2,args,10,0,0,0);
}
int main(void) {
    wchar_t *a[4]={entry,fixture,extra,NULL};
    reset();call(2,a,0,1,1,1);
    assert(!memcmp(observed,"E0123456789abcdef0123456789abcdef",33));
    for(size_t i=33;i<sizeof(observed);i++)assert(observed[i]==0xa5);
    reset();call(0,NULL,10,0,0,0);
    reset();call(1,a,10,0,0,0);
    reset();call(3,a,10,0,0,0);
    reset();call(2,NULL,10,0,0,0);
    bad(NULL);bad(L"");bad(L"0");
    bad(L"0123456789abcdef0123456789abcde");
    bad(L"0123456789abcdef0123456789abcdef0");
    bad(L"0123456789ABCDEF0123456789abcdef");
    bad(L"g123456789abcdef0123456789abcdef");
    bad(L"0123456789abcdef0123456789abcde ");
    bad(L"0123456789abcdef0123456789abcde\n");
    bad(L"0123456789abcdef0123456789abcde\r");
    bad(L"0123456789abcdef0123456789abcde\uFF46");
    reset();selected=NULL;call(2,a,11,1,0,0);
    reset();selected=INVALID_HANDLE_VALUE;call(2,a,11,1,0,0);
    reset();kind=FILE_TYPE_DISK;call(2,a,11,1,1,0);
    reset();kind=FILE_TYPE_CHAR;call(2,a,11,1,1,0);
    reset();kind=FILE_TYPE_UNKNOWN;call(2,a,11,1,1,0);
    reset();ok=0;count=0;call(2,a,12,1,1,1);
    reset();ok=0;count=3;call(2,a,12,1,1,1);
    reset();count=0;call(2,a,13,1,1,1);
    reset();count=32;call(2,a,13,1,1,1);
    assert(observed[31]=='e'&&observed[32]==0xa5);
    reset();count=34;call(2,a,13,1,1,1);
    assert(cases==26);
    printf("fixed E stdout C mock cases: %u/26\n",cases);
    return 0;
}
