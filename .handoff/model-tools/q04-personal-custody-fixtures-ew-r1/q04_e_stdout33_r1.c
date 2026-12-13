/* Q04 custody E: diagnostic payload only; no trust or acceptance decision.
 * Contract: argc == 2, argv[1] is the single pre-bound public fixture nonce.
 * Launcher supplies one protected local synchronous stdout capture writer.
 * FILE_TYPE_PIPE rejects files and consoles, but is not endpoint provenance.
 * The launcher must independently pin source/image, scope, and stream.
 */
#include <windows.h>
#include <stddef.h>

enum { E_ARGS=10, E_STDOUT=11, E_WRITE_API=12, E_WRITE_COUNT=13 };

int wmain(int argc,wchar_t **argv) {
    BYTE payload[33];
    DWORD wrote=0;
    size_t i;
    HANDLE out;
    const wchar_t *nonce;
    if(argc!=2 || !argv || !(nonce=argv[1])) return E_ARGS;
    payload[0]='E';
    for(i=0;i<32;i++) {
        wchar_t c=nonce[i];
        if (!((c>=L'0' && c<=L'9') || (c>=L'a' && c<=L'f')))
            return E_ARGS;
        payload[i+1]=(BYTE)c;
    }
    if(nonce[32]!=L'\0') return E_ARGS;
    out=GetStdHandle(STD_OUTPUT_HANDLE);
    if(!out || out==INVALID_HANDLE_VALUE || GetFileType(out)!=FILE_TYPE_PIPE)
        return E_STDOUT;
    /* Borrowed stdout: no opening, changing, flushing, or closing a handle.
     * A partial or failed write is never retried. */
    if(!WriteFile(out,payload,(DWORD)sizeof(payload),&wrote,NULL))
        return E_WRITE_API;
    if(wrote!=(DWORD)sizeof(payload)) return E_WRITE_COUNT;
    return 0;
}
