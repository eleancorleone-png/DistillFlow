// R12 disposable service: reuse R11's exact SCM/status/LocalService primitives.
// No arbitrary child command, externally supplied script, capture, or writer.
#define wmain r11_retained_fixture_entry
#include "../../DF6-W07-CLOUD-ACCELERATION-011/service/service-host-r11.cpp"
#undef wmain
#include <array>
#include <initializer_list>
#include <memory>
#include <utility>

namespace r12 {
constexpr DWORD partial=0xdf22, crashed=0xdf23, cleanup=0xdf24, authority=0xdf25;
struct Own {
    HANDLE v{};
    Own()=default;
    explicit Own(HANDLE x):v(x){}
    Own(const Own&)=delete;
    Own& operator=(const Own&)=delete;
    ~Own(){if(v&&v!=INVALID_HANDLE_VALUE) CloseHandle(v);}
    bool ok() const {return v&&v!=INVALID_HANDLE_VALUE;}
    bool close() {auto x=v;v=nullptr;return !x||x==INVALID_HANDLE_VALUE||CloseHandle(x);}
};
std::wstring root, nonce, python, node, digest_pin, mode;
bool service_mode=false;

bool ascii_hex(const wchar_t* s,size_t size) {
    if(!s||std::wcslen(s)!=size)return false;
    for(;*s;++s)if(!((*s>=L'0'&&*s<=L'9')||(*s>=L'a'&&*s<=L'f')))return false;
    return true;
}
bool fixed_path(const std::wstring& p) {
    return p.size()>3&&p[1]==L':'&&p[2]==L'\\'&&
           p.find_first_of(L"\"\r\n;")==std::wstring::npos&&p.find(L"..")==std::wstring::npos;
}
std::wstring quote(const std::wstring& p){return L"\""+p+L"\"";}
bool listed(const std::wstring& p) {
    auto attr=GetFileAttributesW(p.c_str());
    return attr!=INVALID_FILE_ATTRIBUTES&&!(attr&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT));
}
std::wstring scratch(){return root+L"\\scratch\\"+nonce;}
std::string wire(const char* kind,const char* activity) {
    std::string append;
    for(auto ch:nonce) append.push_back(static_cast<char>(ch));
    return std::string("W07-R12 ")+kind+" "+activity+" "+append+"\n";
}
std::wstring state(const wchar_t* role,const wchar_t* leaf){return scratch()+L"\\"+role+leaf;}
bool put(const std::wstring& p,const std::string& data) {
    const auto draft=p+L".new";
    Own f(CreateFileW(draft.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr));
    if(!f.ok())return false;
    DWORD n{};
    const bool ok=f.ok()&&WriteFile(f.v,data.data(),static_cast<DWORD>(data.size()),&n,nullptr)
         &&n==data.size()&&FlushFileBuffers(f.v);
    const bool closed=f.close();
    if(ok&&closed&&MoveFileExW(draft.c_str(),p.c_str(),MOVEFILE_WRITE_THROUGH))return true;
    if(closed)DeleteFileW(draft.c_str());
    return false;
}
bool exact(const std::wstring& p,const std::string& data) {
    Own f(CreateFileW(p.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                     FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
    BY_HANDLE_FILE_INFORMATION i{}; DWORD n{}; char raw[192]{};
    const bool ok=f.ok()&&GetFileType(f.v)==FILE_TYPE_DISK&&GetFileInformationByHandle(f.v,&i)
      &&!(i.dwFileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))
      &&ReadFile(f.v,raw,static_cast<DWORD>(sizeof(raw)),&n,nullptr)
      &&n==data.size()&&std::char_traits<char>::compare(raw,data.data(),data.size())==0;
    return f.close()&&ok;
}
struct Role {
    const wchar_t* name;
    const char* ascii;
    Own process;
    Role(const wchar_t* n,const char* a):name(n),ascii(a){}
    bool running() const {
        return process.ok()&&WaitForSingleObject(process.v,0)==WAIT_TIMEOUT;
    }
    bool open(HANDLE job) {
        if(!listed(root+L"\\business_role_r12.py"))return false;
        auto command=quote(python)+L" -B -I -S "+quote(root+L"\\business_role_r12.py")+
                     L" "+name+L" "+nonce+L" "+mode+L" "+digest_pin+
                     (service_mode?L" service":L" foreground");
        STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
        if(!CreateProcessW(python.c_str(),command.data(),nullptr,nullptr,FALSE,
                           CREATE_NO_WINDOW|CREATE_SUSPENDED,nullptr,root.c_str(),&si,&pi))return false;
        Own thread(pi.hThread);
        process.v=pi.hProcess;
        if(AssignProcessToJobObject(job,process.v)&&ResumeThread(thread.v)!=static_cast<DWORD>(-1))
            return thread.close();
        // Never let an unassigned suspended child escape the job.
        TerminateProcess(process.v,authority);
        return false;
    }
    bool ready(DWORD wait_ms) {
        auto until=GetTickCount64()+wait_ms;
        DWORD tick=1;
        while(GetTickCount64()<until&&running()) {
            if(exact(state(name,L".ready"),wire("READY",ascii)))return running();
            if(service_mode&&status_handle) {
                SERVICE_STATUS s{};
                s.dwServiceType=SERVICE_WIN32_OWN_PROCESS;
                s.dwCurrentState=SERVICE_START_PENDING;s.dwCheckPoint=tick++;s.dwWaitHint=6000;
                if(!SetServiceStatus(status_handle,&s))return false;
            }
            Sleep(100);
        }
        return false;
    }
    bool stop() {
        if(!running())return false;
        if(!put(state(name,L".stop"),wire("STOP",ascii)))return false;
        if(WaitForSingleObject(process.v,8000)!=WAIT_OBJECT_0)return false;
        DWORD e{};
        return GetExitCodeProcess(process.v,&e)&&e==0&&
               exact(state(name,L".closed"),wire("CLOSED",ascii));
    }
    bool done() const {
        return process.ok()&&WaitForSingleObject(process.v,0)==WAIT_OBJECT_0;
    }
};
bool empty_job(HANDLE h) {
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION info{};
    const auto end=GetTickCount64()+1500;
    do {
        if(!QueryInformationJobObject(h,JobObjectBasicAccountingInformation,&info,
                                      static_cast<DWORD>(sizeof(info)),nullptr))return false;
        if(info.ActiveProcesses==0)return true;
        Sleep(40);
    } while(GetTickCount64()<end);
    return false;
}
DWORD supervisor() {
    if(!SetEnvironmentVariableW(L"PATH",(node+L";"+root).c_str())||
       !SetEnvironmentVariableW(L"TEMP",scratch().c_str())||
       !SetEnvironmentVariableW(L"TMP",scratch().c_str()))return authority;
    Own job(CreateJobObjectW(nullptr,nullptr));
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limit{};
    limit.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if(!job.ok()||!SetInformationJobObject(job.v,JobObjectExtendedLimitInformation,&limit,
                                          static_cast<DWORD>(sizeof(limit))))return authority;
    Role file(L"file","file"),rt(L"rt","rt");
    if(!file.open(job.v)||!file.ready(25000))return authority;
    if(!rt.open(job.v)||!rt.ready(25000)) {
        if(service_mode) report(SERVICE_STOP_PENDING);
        DWORD why{};
        return file.stop()&&rt.done()&&GetExitCodeProcess(rt.process.v,&why)&&why==17&&empty_job(job.v)?partial:cleanup;
    }
    if(!file.running()||!rt.running()||
       !exact(state(L"file",L".ready"),wire("READY","file"))||
       !exact(state(L"rt",L".ready"),wire("READY","rt")))return cleanup;
    if(service_mode&&!report(SERVICE_RUNNING))return cleanup;
    DWORD event=WAIT_OBJECT_0;
    if(service_mode) {
        HANDLE hs[]={stop_event,file.process.v,rt.process.v};
        const auto deadline=GetTickCount64()+45000;
        do {
            event=WaitForMultipleObjects(3,hs,FALSE,250);
            if(event==WAIT_TIMEOUT&&(!exact(state(L"file",L".ready"),wire("READY","file"))||
                                      !exact(state(L"rt",L".ready"),wire("READY","rt"))))
                return cleanup;
        } while(event==WAIT_TIMEOUT&&GetTickCount64()<deadline);
        if(!report(SERVICE_STOP_PENDING))return cleanup;
    }
    if(event==WAIT_OBJECT_0) {
        const bool rt_done=rt.stop();
        const bool file_done=file.stop();
        return rt_done&&file_done&&empty_job(job.v)?0:cleanup;
    }
    if(event==WAIT_OBJECT_0+1) {
        DWORD e{};
        return GetExitCodeProcess(file.process.v,&e)&&e==26&&rt.stop()&&empty_job(job.v)?crashed:cleanup;
    }
    if(file.running()) file.stop();
    if(rt.running()) rt.stop();
    return cleanup;
}
void WINAPI service12(DWORD argc,LPWSTR* argv) {
    status_handle=RegisterServiceCtrlHandlerExW(service_name,control,nullptr);
    if(!status_handle)return;
    if(!report(SERVICE_START_PENDING))return;
    DWORD result=authority;
    stop_event=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    if(stop_event&&argc==1&&argv&&std::wcscmp(argv[0],service_name)==0&&actual_local_service())
        result=supervisor();
    AcquireSRWLockExclusive(&lock);
    if(stop_event&&!CloseHandle(stop_event))result=cleanup;
    stop_event=nullptr;
    ReleaseSRWLockExclusive(&lock);
    report(SERVICE_STOPPED,result?ERROR_SERVICE_SPECIFIC_ERROR:ERROR_SUCCESS,result);
}
int exercise12(const wchar_t* name) {
    if(!hosted())return 2;
    const auto binary=quote(image())+L" --runtime-service "+name+L" "+nonce+L" "+quote(python)+L" "+quote(node)+L" "+digest_pin+L" "+mode;
    Sc mgr{OpenSCManagerW(nullptr,nullptr,SC_MANAGER_CONNECT|SC_MANAGER_CREATE_SERVICE)};
    if(!mgr.h)return 3;
    Sc svc{CreateServiceW(mgr.h,name,name,SERVICE_START|SERVICE_STOP|SERVICE_QUERY_STATUS|SERVICE_INTERROGATE|DELETE,
        SERVICE_WIN32_OWN_PROCESS,SERVICE_DEMAND_START,SERVICE_ERROR_NORMAL,binary.c_str(),nullptr,
        nullptr,nullptr,L"NT AUTHORITY\\LocalService",nullptr)};
    if(!svc.h)return 4;
    SERVICE_STATUS_PROCESS s{}; SERVICE_STATUS ctl{};
    const bool requested=query(svc.h,s)&&s.dwCurrentState==SERVICE_STOPPED&&StartServiceW(svc.h,0,nullptr);
    bool ready=false, signalled=false;
    DWORD wanted=0;
    if(mode==L"partial") wanted=partial;
    else {
        ready=requested&&wait_for(svc.h,SERVICE_RUNNING,s,57000,true)&&s.dwProcessId!=0&&
              ControlService(svc.h,SERVICE_CONTROL_INTERROGATE,&ctl)&&ctl.dwCurrentState==SERVICE_RUNNING;
        if(mode==L"early-exit") {
            wanted=crashed;
            signalled=ready&&put(state(L"file",L".trip"),wire("TRIP","file"));
        }else signalled=ready&&ControlService(svc.h,SERVICE_CONTROL_STOP,&ctl);
    }
    const bool observed=wait_for(svc.h,SERVICE_STOPPED,s,mode==L"partial"?57000:21000);
    const DWORD terminal=s.dwWin32ExitCode, specific=s.dwServiceSpecificExitCode;
    if(!observed&&query(svc.h,s)&&s.dwCurrentState==SERVICE_RUNNING) ControlService(svc.h,SERVICE_CONTROL_STOP,&ctl);
    const bool stopped=observed||wait_for(svc.h,SERVICE_STOPPED,s,58000);
    const bool deleted=stopped&&DeleteService(svc.h)!=FALSE;
    bool absent=false;
    if(svc.close()&&deleted) {
        for(unsigned i=0;i<40&&!absent;++i) {
            Sc again{OpenServiceW(mgr.h,name,SERVICE_QUERY_STATUS)};
            absent=!again.h&&GetLastError()==ERROR_SERVICE_DOES_NOT_EXIST;
            if(!absent) Sleep(60);
        }
    }
    const bool passed=requested&&observed&&absent&&specific==wanted&&
      (wanted?terminal==ERROR_SERVICE_SPECIFIC_ERROR:terminal==ERROR_SUCCESS)&&
      (mode==L"partial"?!ready:(ready&&signalled));
    std::printf("{\"requested\":%s,\"running\":%s,\"stop_signal\":%s,\"observed_terminal\":%s,"
                "\"removed\":%s,\"terminal\":%lu,\"specific\":%lu,\"verified\":%s,\"accepted\":false}\n",
       requested?"true":"false",ready?"true":"false",signalled?"true":"false",observed?"true":"false",
       absent?"true":"false",terminal,specific,passed?"true":"false");
    return passed?0:6;
}
}
#ifndef W07_R12_PRIMITIVES_ONLY
int wmain(int argc,wchar_t** argv) {
    if(argc!=8||!valid_name(argv[2])||!r12::ascii_hex(argv[3],32)||!r12::ascii_hex(argv[6],64))return 1;
    r12::nonce=argv[3];r12::python=argv[4];r12::node=argv[5];r12::digest_pin=argv[6];r12::mode=argv[7];
    auto exe=image();
    const auto idx=exe.find_last_of(L"\\");if(idx==std::wstring::npos)return 1;
    r12::root=exe.substr(0,idx);
    if(!r12::fixed_path(r12::root)||!r12::fixed_path(r12::python)||!r12::fixed_path(r12::node)||
       !r12::listed(r12::python)||!r12::listed(r12::node+L"\\node.exe")||
       (r12::mode!=L"healthy"&&r12::mode!=L"partial"&&r12::mode!=L"early-exit"))return 1;
    const auto leaf=r12::python.find_last_of(L"\\");
    if(leaf==std::wstring::npos||_wcsicmp(r12::python.c_str()+leaf+1,L"python.exe"))return 1;
    if(!std::wcscmp(argv[1],L"--hosted-run"))return r12::exercise12(argv[2]);
    if(!std::wcscmp(argv[1],L"--foreground-run")&&hosted()&&r12::mode==L"healthy")
        return static_cast<int>(r12::supervisor());
    if(!std::wcscmp(argv[1],L"--runtime-service")) {
        r12::service_mode=true;service_name=argv[2];
        SERVICE_TABLE_ENTRYW table[]={{argv[2],r12::service12},{nullptr,nullptr}};
        return StartServiceCtrlDispatcherW(table)?0:7;
    }
    return 1;
}
#endif
