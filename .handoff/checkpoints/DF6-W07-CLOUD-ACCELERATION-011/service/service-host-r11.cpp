// Windows R11 sandbox adapter. No writer, ETW, child commands or production route.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <winsvc.h>
#include <cstdio>
#include <cwchar>
#include <initializer_list>
#include <string>

namespace {
constexpr char health_prefix[]="W07 R11 FILE isolated proof health: ";
constexpr DWORD missing_code=0xdf11, drift_code=0xdf12;
std::string health;
bool make_health(const wchar_t* nonce,const wchar_t* digest) {
    if (std::wcslen(nonce)!=32||std::wcslen(digest)!=64) return false;
    health=health_prefix;
    for (const wchar_t* s:{nonce,digest}) {
        for (;*s;++s) {
            if (!((*s>=L'0'&&*s<=L'9')||(*s>=L'a'&&*s<=L'f'))) return false;
            health.push_back(static_cast<char>(*s));
        }
        health.push_back('\n');
    }
    return true;
}

constexpr wchar_t prefix[]=L"DFW07R11_";
SERVICE_STATUS_HANDLE status_handle{};
HANDLE stop_event{};
SRWLOCK lock=SRWLOCK_INIT;
const wchar_t* service_name{};
bool valid_name(const wchar_t* s) {
    constexpr size_t n=sizeof(prefix)/sizeof(*prefix)-1;
    if (!s||std::wcslen(s)!=n+32||std::wcsncmp(s,prefix,n)!=0) return false;
    for (size_t i=n;i<n+32;++i)
        if (!((s[i]>=L'0'&&s[i]<=L'9')||(s[i]>=L'a'&&s[i]<=L'f'))) return false;
    return true;
}
std::wstring image() {
    wchar_t p[1024]{};
    DWORD count=GetModuleFileNameW(nullptr,p,static_cast<DWORD>(sizeof(p)/sizeof(*p)));
    if (!count || count>=sizeof(p)/sizeof(*p)) return {};
    return p;
}
std::wstring fixture_path(const wchar_t* leaf) {
    auto p=image(); const auto i=p.find_last_of(L"\\");
    if (i==std::wstring::npos) return {};
    return p.substr(0,i+1)+leaf;
}
DWORD exact_dependency() {
    auto p=fixture_path(L"health-input.txt");
    if (p.empty()) return ERROR_INVALID_NAME;
    HANDLE f=CreateFileW(p.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                         FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
    if (f==INVALID_HANDLE_VALUE) return GetLastError();
    BY_HANDLE_FILE_INFORMATION info{}; char data[256]{}; DWORD read{};
    const bool ok=GetFileType(f)==FILE_TYPE_DISK && GetFileInformationByHandle(f,&info) &&
      !(info.dwFileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) &&
      ReadFile(f,data,static_cast<DWORD>(sizeof(data)),&read,nullptr) &&
      read==health.size() && std::char_traits<char>::compare(data,health.data(),health.size())==0;
    if (!CloseHandle(f)) return ERROR_INVALID_HANDLE;
    return ok ? ERROR_SUCCESS : ERROR_INVALID_DATA;
}
bool private_fixture_denied() {
    const auto p=fixture_path(L"owner-only-probe.txt");
    if (p.empty()) return false;
    HANDLE f=CreateFileW(p.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                         FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
    if (f==INVALID_HANDLE_VALUE) return GetLastError()==ERROR_ACCESS_DENIED;
    CloseHandle(f);
    return false;
}
bool actual_local_service() {
    HANDLE token{};
    if (!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return false;
    alignas(TOKEN_USER) BYTE data[512]{}; DWORD read{};
    const bool good=GetTokenInformation(token,TokenUser,data,static_cast<DWORD>(sizeof(data)),&read)
        && IsWellKnownSid(reinterpret_cast<const TOKEN_USER*>(data)->User.Sid,WinLocalServiceSid);
    return CloseHandle(token)&&good;
}
bool report(DWORD state,DWORD err=0,DWORD marker=0) {
    SERVICE_STATUS s{};
    s.dwServiceType=SERVICE_WIN32_OWN_PROCESS;
    s.dwCurrentState=state;
    s.dwControlsAccepted=state==SERVICE_RUNNING?SERVICE_ACCEPT_STOP:0;
    s.dwWin32ExitCode=err;
    s.dwServiceSpecificExitCode=marker;
    if (state==SERVICE_START_PENDING||state==SERVICE_STOP_PENDING) {
        s.dwCheckPoint=1; s.dwWaitHint=4000;
    }
    return SetServiceStatus(status_handle,&s)!=FALSE;
}
DWORD WINAPI control(DWORD code,DWORD,LPVOID,LPVOID) {
    // Manual reset signal. Actual close and terminal status belong to service main.
    if (code==SERVICE_CONTROL_INTERROGATE) return ERROR_SUCCESS;
    if (code==SERVICE_CONTROL_STOP) {
        AcquireSRWLockShared(&lock);
        const DWORD result=stop_event&&SetEvent(stop_event)?ERROR_SUCCESS:ERROR_INVALID_HANDLE;
        ReleaseSRWLockShared(&lock);
        return result;
    }
    return ERROR_CALL_NOT_IMPLEMENTED;
}
void WINAPI service(DWORD argc,LPWSTR* argv) {
    status_handle=RegisterServiceCtrlHandlerExW(service_name,control,nullptr);
    if (!status_handle) return;
    if (!report(SERVICE_START_PENDING)) return;
    stop_event=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    DWORD code=stop_event?ERROR_SUCCESS:GetLastError();
    if (!code && (argc!=1||!argv||std::wcscmp(argv[0],service_name)!=0||!actual_local_service()))
        code=ERROR_ACCESS_DENIED;
    DWORD marker=0;
    if (!code) {
        code=exact_dependency();
        if (code==ERROR_FILE_NOT_FOUND||code==ERROR_INVALID_DATA) {
            marker=code==ERROR_FILE_NOT_FOUND?missing_code:drift_code;
            code=ERROR_SERVICE_SPECIFIC_ERROR;
        }
    }
    if (!code && !private_fixture_denied()) code=ERROR_ACCESS_DENIED;
    if (!code) {
        if (!report(SERVICE_RUNNING)) code=ERROR_INVALID_STATE;
        else {
            DWORD status=WaitForSingleObject(stop_event,20000);
            code=status==WAIT_OBJECT_0?ERROR_SUCCESS:ERROR_TIMEOUT;
            if (!report(SERVICE_STOP_PENDING)) code=ERROR_INVALID_STATE;
        }
    }
    AcquireSRWLockExclusive(&lock);
    if (stop_event&&!CloseHandle(stop_event)) code=ERROR_INVALID_HANDLE;
    stop_event=nullptr;
    ReleaseSRWLockExclusive(&lock);
    report(SERVICE_STOPPED,code,marker);
}
struct Sc {
    SC_HANDLE h{};
    ~Sc(){ if(h) CloseServiceHandle(h); }
    bool close(){auto v=h;h=nullptr;return !v||CloseServiceHandle(v);}
};
bool query(SC_HANDLE h,SERVICE_STATUS_PROCESS& s) {
    DWORD n{};
    return QueryServiceStatusEx(h,SC_STATUS_PROCESS_INFO,reinterpret_cast<LPBYTE>(&s),
                static_cast<DWORD>(sizeof(s)),&n)!=FALSE;
}
bool wait_for(SC_HANDLE h,DWORD wanted,SERVICE_STATUS_PROCESS& s,DWORD max_ms,bool fail_if_stopped=false) {
    const auto start=GetTickCount64();
    while (GetTickCount64()-start < max_ms) {
        if (!query(h,s)) return false;
        if (s.dwCurrentState==wanted) return true;
        if (fail_if_stopped&&s.dwCurrentState==SERVICE_STOPPED) return false;
        Sleep(60);
    }
    return false;
}
bool same_env(const wchar_t* key,const wchar_t* expected){
    wchar_t value[128]{};
    const DWORD count=GetEnvironmentVariableW(key,value,static_cast<DWORD>(sizeof(value)/sizeof(*value)));
    return count&&count<sizeof(value)/sizeof(*value)&&!std::wcscmp(value,expected);
}
bool hosted() {
    return same_env(L"GITHUB_ACTIONS",L"true") && same_env(L"RUNNER_ENVIRONMENT",L"github-hosted")
        && same_env(L"RUNNER_ARCH",L"X64") && same_env(L"GITHUB_RUN_ATTEMPT",L"1")
        && same_env(L"GITHUB_EVENT_NAME",L"push")
        && same_env(L"GITHUB_REPOSITORY",L"eleancorleone-png/DistillFlow")
        && same_env(L"GITHUB_REF",L"refs/heads/personal/w07-r4-windows-replay");
}
// A generated name is never adopted. Delete only an object this process successfully created.
int exercise(const wchar_t* name,const wchar_t* nonce,const wchar_t* digest,DWORD expected_marker) {
    const bool expected_healthy=expected_marker==0;
    if (!hosted()||!valid_name(name)) return 2;
    const auto exe=image();
    if (exe.empty()||exe.find(L'"')!=std::wstring::npos) return 3;
    const auto binary=L"\""+exe+L"\" --service "+name+L" "+nonce+L" "+digest;
    Sc mgr{OpenSCManagerW(nullptr,nullptr,SC_MANAGER_CONNECT|SC_MANAGER_CREATE_SERVICE)};
    if(!mgr.h){std::printf("{\"scm_access\":false,\"win32_error\":%lu}\n",GetLastError());return 4;}
    Sc svc{CreateServiceW(mgr.h,name,name,SERVICE_START|SERVICE_STOP|SERVICE_QUERY_STATUS|SERVICE_INTERROGATE|DELETE,
            SERVICE_WIN32_OWN_PROCESS,SERVICE_DEMAND_START,SERVICE_ERROR_NORMAL,binary.c_str(),
            nullptr,nullptr,nullptr,L"NT AUTHORITY\\LocalService",nullptr)};
    if(!svc.h){std::printf("{\"scm_created\":false,\"win32_error\":%lu}\n",GetLastError());return 5;}
    SERVICE_STATUS_PROCESS s{};
    const bool installed_idle=query(svc.h,s)&&s.dwCurrentState==SERVICE_STOPPED;
    const bool requested=installed_idle&&StartServiceW(svc.h,0,nullptr);
    const DWORD start_error=requested?0:GetLastError();
    bool ready=false, clean=false, interrogated=false;
    if (expected_healthy) {
        ready=requested&&wait_for(svc.h,SERVICE_RUNNING,s,7000,true)&&s.dwProcessId!=0;
        SERVICE_STATUS ctl{};
        interrogated=ready&&ControlService(svc.h,SERVICE_CONTROL_INTERROGATE,&ctl)&&ctl.dwCurrentState==SERVICE_RUNNING;
        if (interrogated&&ControlService(svc.h,SERVICE_CONTROL_STOP,&ctl))
            clean=wait_for(svc.h,SERVICE_STOPPED,s,8000)&&s.dwWin32ExitCode==ERROR_SUCCESS;
    }else{
        clean=requested&&wait_for(svc.h,SERVICE_STOPPED,s,7000)&&
              s.dwWin32ExitCode==ERROR_SERVICE_SPECIFIC_ERROR&&s.dwServiceSpecificExitCode==expected_marker;
    }
    // Bounded recovery of our own created object. The test adapter auto-exits
    // at 20 s even if its probe misses a control. Never terminate by PID.
    if (query(svc.h,s)&&s.dwCurrentState==SERVICE_RUNNING) {
        SERVICE_STATUS c{}; ControlService(svc.h,SERVICE_CONTROL_STOP,&c);
    }
    const bool stopped=wait_for(svc.h,SERVICE_STOPPED,s,23000);
    const DWORD terminal=s.dwWin32ExitCode, specific=s.dwServiceSpecificExitCode;
    const bool deleted=stopped&&DeleteService(svc.h)!=FALSE;
    const bool closed=svc.close();
    bool absent=false;
    if(deleted&&closed) {
        for (unsigned i=0;i<40&&!absent;++i) {
            Sc revisit{OpenServiceW(mgr.h,name,SERVICE_QUERY_STATUS)};
            absent=!revisit.h&&GetLastError()==ERROR_SERVICE_DOES_NOT_EXIST;
            if(!absent) Sleep(60);
        }
    }
    std::printf("{\"scm_installed\":true,\"expected_healthy\":%s,\"health\":%s,"
        "\"orderly_or_rejected\":%s,\"stopped\":%s,\"uninstalled\":%s,"
        "\"interrogate_observed\":%s,\"terminal_win32\":%lu,\"terminal_service_specific\":%lu,\"start_win32\":%lu,\"accepted\":false}\n",
        expected_healthy?"true":"false",ready?"true":"false",clean?"true":"false",
        stopped?"true":"false",absent?"true":"false",interrogated?"true":"false",terminal,specific,start_error);
    return clean&&absent&&(!expected_healthy||ready)?0:6;
}
}
int wmain(int argc,wchar_t** argv) {
    if (argc==4&&!std::wcscmp(argv[1],L"--foreground")&&make_health(argv[2],argv[3]))
        return static_cast<int>(exact_dependency());
    if (argc==5&&!std::wcscmp(argv[1],L"--service")&&valid_name(argv[2])&&make_health(argv[3],argv[4])) {
        service_name=argv[2];
        SERVICE_TABLE_ENTRYW table[]={{argv[2],service},{nullptr,nullptr}};
        return StartServiceCtrlDispatcherW(table)?0:7;
    }
    if (argc==6&&!std::wcscmp(argv[1],L"--hosted-exercise")&&make_health(argv[4],argv[5])) {
        if (!std::wcscmp(argv[3],L"healthy")) return exercise(argv[2],argv[4],argv[5],0);
        if (!std::wcscmp(argv[3],L"missing")) return exercise(argv[2],argv[4],argv[5],missing_code);
        if (!std::wcscmp(argv[3],L"drift")) return exercise(argv[2],argv[4],argv[5],drift_code);
    }
    return 1;
}
