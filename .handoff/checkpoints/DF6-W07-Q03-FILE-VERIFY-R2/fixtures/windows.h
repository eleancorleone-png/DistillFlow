#pragma once
#include <cstdint>
using BYTE=unsigned char; using LONGLONG=long long; using DWORD=unsigned;
using HANDLE=void*; using PSID=void*;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(-1LL)
#define FILE_TYPE_DISK 1
#define HANDLE_FLAG_INHERIT 1
constexpr DWORD SECURITY_MAX_SID_SIZE=68;
struct FILE_ID_128 { BYTE Identifier[16]; };
struct FILE_ID_INFO { std::uint64_t VolumeSerialNumber; FILE_ID_128 FileId; };
enum {FileIdInfo=18};
DWORD GetFileType(HANDLE);
int GetHandleInformation(HANDLE,DWORD*);
int GetFileInformationByHandleEx(HANDLE,int,void*,DWORD);
struct FILE_ATTRIBUTE_TAG_INFO { DWORD FileAttributes; DWORD ReparseTag; };
constexpr int FileAttributeTagInfo=9;
constexpr DWORD FILE_ATTRIBUTE_REPARSE_POINT=0x400, FILE_ATTRIBUTE_DIRECTORY=0x10;
constexpr DWORD GENERIC_READ=0x80000000u, FILE_SHARE_READ=1, FILE_FLAG_OPEN_REPARSE_POINT=0x00200000;
constexpr int FALSE=0;
HANDLE ReOpenFile(HANDLE,DWORD,DWORD,DWORD);
int CloseHandle(HANDLE);
