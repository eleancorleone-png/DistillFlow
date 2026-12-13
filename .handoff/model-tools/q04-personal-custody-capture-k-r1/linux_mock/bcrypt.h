#ifndef DF_Q04_K_BCRYPT_MOCK_H
#define DF_Q04_K_BCRYPT_MOCK_H
#include <windows.h>
typedef void *BCRYPT_ALG_HANDLE;
typedef int NTSTATUS;
#define BCRYPT_SHA256_ALGORITHM L"SHA256"
#define BCRYPT_SUCCESS(x) ((x)>=0)
NTSTATUS BCryptOpenAlgorithmProvider(BCRYPT_ALG_HANDLE *,const wchar_t *,const wchar_t *,DWORD);
NTSTATUS BCryptHash(BCRYPT_ALG_HANDLE,BYTE *,DWORD,BYTE *,DWORD,BYTE *,DWORD);
NTSTATUS BCryptCloseAlgorithmProvider(BCRYPT_ALG_HANDLE,DWORD);
#endif
