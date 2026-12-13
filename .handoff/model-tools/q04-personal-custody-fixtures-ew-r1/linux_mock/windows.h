#ifndef DF_E_MOCK_WINDOWS_H
#define DF_E_MOCK_WINDOWS_H
#include <stdint.h>
#include <stddef.h>
typedef uint8_t BYTE;
typedef uint32_t DWORD;
typedef int BOOL;
typedef void *HANDLE;
#define FILE_TYPE_UNKNOWN UINT32_C(0)
#define FILE_TYPE_DISK UINT32_C(1)
#define FILE_TYPE_CHAR UINT32_C(2)
#define FILE_TYPE_PIPE UINT32_C(3)
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
#define STD_OUTPUT_HANDLE ((DWORD)-11)
HANDLE GetStdHandle(DWORD);
DWORD GetFileType(HANDLE);
BOOL WriteFile(HANDLE,const void*,DWORD,DWORD*,void*);
#endif
