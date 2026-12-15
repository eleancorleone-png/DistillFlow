// W07 disposable resident workload: preserve R12 SCM, handle, wire and workspace primitives.
#define W07_R12_PRIMITIVES_ONLY
#include "../../DF6-W07-CLOUD-ACCELERATION-012/service/business_service_r12.cpp"
#undef W07_R12_PRIMITIVES_ONLY

namespace resident {
using namespace r12;
constexpr DWORD uncertain=0xdf31, prior=0xdf32;
constexpr unsigned max_cycles=999, soak_cycles=8, fault_cut=3;
std::wstring cycle_path(const wchar_t* role,unsigned n,const wchar_t* leaf){
    const auto cycle_prefix=std::wstring(role)+L"."+std::to_wstring(n);
    return state(cycle_prefix.c_str(),leaf);
}
std::string cycle_wire(const char* verb,const char* role,unsigned n){
    std::string id;
    for(const auto ch:nonce)id.push_back(static_cast<char>(ch));
    return std::string("W07-R13 ")+verb+" "+role+" "+id+" "+std::to_string(n)+"\n";
}
bool ordinary_scratch(){
    const DWORD a=GetFileAttributesW(scratch().c_str());
    return a!=INVALID_FILE_ATTRIBUTES&&(a&FILE_ATTRIBUTE_DIRECTORY)&&!(a&FILE_ATTRIBUTE_REPARSE_POINT);
}
bool pristine(){
    if(!ordinary_scratch())return false;
    WIN32_FIND_DATAW data{};
    const HANDLE h=FindFirstFileW((scratch()+L"\\*").c_str(),&data);
    if(h==INVALID_HANDLE_VALUE)return GetLastError()==ERROR_FILE_NOT_FOUND;
    bool empty=true;
    do {
        if(std::wcscmp(data.cFileName,L".")&&std::wcscmp(data.cFileName,L"..")){
            empty=false;
            break;
        }
    } while(FindNextFileW(h,&data));
    const bool ended=empty&&GetLastError()==ERROR_NO_MORE_FILES;
    return FindClose(h)&&ended;
}
unsigned paired(){
    unsigned n=1;
    while(n<=max_cycles&&exact(cycle_path(L"both",n,L".healthy"),cycle_wire("HEALTH","both",n)))++n;
    return n-1;
}
bool initiate(Role& r,HANDLE job){
    const auto script=root+L"\\business_role_r13.py";
    if(!listed(script))return false;
    auto command=quote(python)+L" -B -I -S "+quote(script)+L" "+r.name+L" "+nonce+L" "+mode+L" "+digest_pin+
                 (service_mode?L" service":L" foreground");
    STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
    if(!CreateProcessW(python.c_str(),command.data(),nullptr,nullptr,FALSE,
                       CREATE_NO_WINDOW|CREATE_SUSPENDED,nullptr,root.c_str(),&si,&pi))return false;
    Own thread(pi.hThread);
    r.process.v=pi.hProcess;
    if(AssignProcessToJobObject(job,r.process.v)&&ResumeThread(thread.v)!=static_cast<DWORD>(-1))
        return thread.close();
    TerminateProcess(r.process.v,authority);
    return false;
}
bool healthy(const Role& file,const Role& rt,unsigned n){
    return file.running()&&rt.running()&&put(cycle_path(L"both",n,L".healthy"),cycle_wire("HEALTH","both",n));
}
DWORD event_for(const Role& file,const Role& rt,DWORD delay){
    if(service_mode){
        HANDLE handles[]={stop_event,file.process.v,rt.process.v};
        return WaitForMultipleObjects(3,handles,FALSE,delay);
    }
    HANDLE handles[]={file.process.v,rt.process.v};
    const DWORD hit=WaitForMultipleObjects(2,handles,FALSE,delay);
    if(hit==WAIT_OBJECT_0||hit==WAIT_OBJECT_0+1)return hit+1;
    return hit;
}
bool stop_pending(DWORD progress){
    if(!service_mode)return true;
    SERVICE_STATUS s{};
    s.dwServiceType=SERVICE_WIN32_OWN_PROCESS;s.dwCurrentState=SERVICE_STOP_PENDING;
    s.dwCheckPoint=progress;s.dwWaitHint=45000;
    return SetServiceStatus(status_handle,&s)!=FALSE;
}
DWORD run(){
    if(!pristine()||!put(state(L"run",L".claim"),wire("CLAIM","both")))return prior;
    if(!SetEnvironmentVariableW(L"PATH",(node+L";"+root).c_str())||
       !SetEnvironmentVariableW(L"TEMP",scratch().c_str())||
       !SetEnvironmentVariableW(L"TMP",scratch().c_str()))return authority;
    Own job(CreateJobObjectW(nullptr,nullptr));
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limit{};
    limit.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if(!job.ok()||!SetInformationJobObject(job.v,JobObjectExtendedLimitInformation,&limit,
                                          static_cast<DWORD>(sizeof(limit))))return authority;
    Role file(L"file","file"),rt(L"rt","rt");
    DWORD stop_progress=0;
    auto close=[&](DWORD rc,bool file_ok=true,bool rt_ok=true)->DWORD{
        const bool pending=stop_pending(++stop_progress);
        const bool r=rt.running()?rt.stop():rt_ok;
        const bool f=file.running()?file.stop():file_ok;
        const bool vacant=empty_job(job.v);
        if(!vacant){
            // Only terminate children in our own non-inheritable job.
            if(!TerminateJobObject(job.v,cleanup)||!empty_job(job.v))return cleanup;
        }
        if(!(pending&&r&&f&&vacant))return cleanup;
        if(rc==0&&!put(state(L"run",L".sealed"),cycle_wire("SEALED","both",paired())))return uncertain;
        return rc;
    };
    if(!initiate(file,job.v)||!file.ready(25000))return close(authority,false);
    if(!initiate(rt,job.v)||!rt.ready(25000)){
        DWORD why{};
        const bool expected=rt.done()&&GetExitCodeProcess(rt.process.v,&why)&&why==17&&mode==L"partial";
        return close(expected?partial:uncertain,true,expected);
    }
    if(!exact(state(L"file",L".ready"),wire("READY","file"))||
       !exact(state(L"rt",L".ready"),wire("READY","rt"))||!healthy(file,rt,1))return close(uncertain);
    if(service_mode&&!report(SERVICE_RUNNING))return close(cleanup);
    auto disposition=[&](DWORD evt)->DWORD{
        if(evt==WAIT_OBJECT_0)return close(0,false,false);
        DWORD e{};
        if(evt==WAIT_OBJECT_0+1&&GetExitCodeProcess(file.process.v,&e)&&e==26)return close(crashed,true,false);
        return close(uncertain);
    };
    for(unsigned n=2;n<=max_cycles;++n){
        const DWORD gate=event_for(file,rt,1500);
        if(gate!=WAIT_TIMEOUT)return disposition(gate);
        if(!put(cycle_path(L"file",n,L".go"),cycle_wire("GO","file",n))||
           !put(cycle_path(L"rt",n,L".go"),cycle_wire("GO",mode==L"disconnect"?"file":"rt",n)))return close(uncertain);
        const auto deadline=GetTickCount64()+(mode==L"timeout"?8000:25000);
        while(true){
            const DWORD evt=event_for(file,rt,80);
            // Once any work is admitted STOP prevents new cycles but does not interrupt this
            // await. The bounded running cycle either proves completion or remains HOLD.
            if(evt==WAIT_OBJECT_0){
                if(!stop_pending(++stop_progress))return close(cleanup);
                const auto end=deadline;
                while(GetTickCount64()<end&&file.running()&&rt.running()&&
                      !(exact(cycle_path(L"file",n,L".done"),cycle_wire("DONE","file",n))&&
                        exact(cycle_path(L"rt",n,L".done"),cycle_wire("DONE","rt",n))))Sleep(80);
                const bool completed=exact(cycle_path(L"file",n,L".done"),cycle_wire("DONE","file",n))&&
                                     exact(cycle_path(L"rt",n,L".done"),cycle_wire("DONE","rt",n))&&
                                     healthy(file,rt,n);
                return close(completed?0:uncertain,false,false);
            }
            if(evt!=WAIT_TIMEOUT)return disposition(evt);
            if(exact(cycle_path(L"file",n,L".done"),cycle_wire("DONE","file",n))&&
               exact(cycle_path(L"rt",n,L".done"),cycle_wire("DONE","rt",n))){
                if(!healthy(file,rt,n))return close(uncertain);
                break;
            }
            if(GetTickCount64()>=deadline)return close(uncertain);
        }
        if(!service_mode&&n==3)return close(0,false,false);
    }
    return close(uncertain);
}
void WINAPI dispatch(DWORD argc,LPWSTR* argv){
    status_handle=RegisterServiceCtrlHandlerExW(service_name,control,nullptr);
    if(!status_handle||!report(SERVICE_START_PENDING))return;
    DWORD result=authority;
    stop_event=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    if(stop_event&&argc==1&&argv&&std::wcscmp(argv[0],service_name)==0&&actual_local_service())result=run();
    AcquireSRWLockExclusive(&lock);
    if(stop_event&&!CloseHandle(stop_event))result=cleanup;
    stop_event=nullptr;
    ReleaseSRWLockExclusive(&lock);
    report(SERVICE_STOPPED,result?ERROR_SERVICE_SPECIFIC_ERROR:ERROR_SUCCESS,result);
}
int classify(){
    if(!ordinary_scratch())return 3;
    const unsigned n=paired();
    auto absent=[](const std::wstring& path){
        return GetFileAttributesW(path.c_str())==INVALID_FILE_ATTRIBUTES&&GetLastError()==ERROR_FILE_NOT_FOUND;
    };
    bool interrupted=n==0||!exact(state(L"run",L".claim"),wire("CLAIM","both"))||
      !exact(state(L"run",L".sealed"),cycle_wire("SEALED","both",n))||
      !absent(cycle_path(L"file",n+1,L".go"))||!absent(cycle_path(L"rt",n+1,L".go"))||
      !exact(state(L"file",L".closed"),wire("CLOSED","file"))||
      !exact(state(L"rt",L".closed"),wire("CLOSED","rt"));
    for(unsigned i=1;!interrupted&&i<=n;++i){
        for(const auto* role:{L"file",L"rt"}){
            const bool f=std::wcscmp(role,L"file")==0;
            const char* text=f?"file":"rt";
            interrupted=!(i==1?
               exact(state(role,L".intent"),cycle_wire("INTENT",text,i))&&
               exact(state(role,L".ready"),wire("READY",text))&&listed(state(role,L".result")):
               exact(cycle_path(role,i,L".go"),cycle_wire("GO",text,i))&&
               exact(cycle_path(role,i,L".intent"),cycle_wire("INTENT",text,i))&&
               exact(cycle_path(role,i,L".done"),cycle_wire("DONE",text,i))&&listed(cycle_path(role,i,L".result")));
            if(interrupted)break;
        }
    }
    const char* state_text=pristine()?"EMPTY":interrupted?"HOLD_UNKNOWN":"HOLD_PRIOR_RUN";
    std::printf("{\"status\":\"%s\",\"paired\":%u,\"retry_allowed\":false,\"accepted\":false}\n",state_text,n);
    return 0;
}
int exercise(const wchar_t* name){
    if(!hosted()||!pristine())return 2;
    const auto binary=quote(image())+L" --runtime-service "+name+L" "+nonce+L" "+quote(python)+L" "+quote(node)+L" "+digest_pin+L" "+mode;
    Sc mgr{OpenSCManagerW(nullptr,nullptr,SC_MANAGER_CONNECT|SC_MANAGER_CREATE_SERVICE)};
    if(!mgr.h)return 3;
    Sc svc{CreateServiceW(mgr.h,name,name,SERVICE_START|SERVICE_STOP|SERVICE_QUERY_STATUS|SERVICE_INTERROGATE|DELETE,
        SERVICE_WIN32_OWN_PROCESS,SERVICE_DEMAND_START,SERVICE_ERROR_NORMAL,binary.c_str(),nullptr,
        nullptr,nullptr,L"NT AUTHORITY\\LocalService",nullptr)};
    if(!svc.h)return 4;
    SERVICE_STATUS_PROCESS s{};SERVICE_STATUS ctl{};
    const bool requested=query(svc.h,s)&&s.dwCurrentState==SERVICE_STOPPED&&StartServiceW(svc.h,0,nullptr);
    const DWORD wanted=mode==L"partial"?partial:mode==L"early-exit"?crashed:(mode==L"timeout"||mode==L"disconnect")?uncertain:0;
    bool ready=false,signalled=false;
    unsigned observed_live_pairs=0;
    bool stable_service=true;
    if(requested&&mode!=L"partial"){
        ready=wait_for(svc.h,SERVICE_RUNNING,s,57000,true)&&s.dwProcessId!=0&&
              ControlService(svc.h,SERVICE_CONTROL_INTERROGATE,&ctl)&&ctl.dwCurrentState==SERVICE_RUNNING;
        const unsigned target=mode==L"early-exit"?fault_cut:soak_cycles;
        if(ready&&mode!=L"timeout"&&mode!=L"disconnect"){
            const DWORD original_pid=s.dwProcessId;
            const auto end=GetTickCount64()+105000;
            while(query(svc.h,s)&&s.dwCurrentState==SERVICE_RUNNING&&GetTickCount64()<end){
                const unsigned current=paired();
                stable_service=stable_service&&s.dwProcessId==original_pid&&s.dwProcessId!=0&&
                    current>=observed_live_pairs;
                if(current>observed_live_pairs){
                    stable_service=stable_service&&ControlService(svc.h,SERVICE_CONTROL_INTERROGATE,&ctl)&&
                        ctl.dwCurrentState==SERVICE_RUNNING;
                    observed_live_pairs=current;
                }
                if(!stable_service||observed_live_pairs>=target)break;
                Sleep(60);
            }
            if(stable_service&&observed_live_pairs>=target){
                signalled=mode==L"early-exit"?put(state(L"file",L".trip"),wire("TRIP","file")):
                                            ControlService(svc.h,SERVICE_CONTROL_STOP,&ctl)!=FALSE;
            }
        }
    }
    const bool observed=wait_for(svc.h,SERVICE_STOPPED,s,mode==L"partial"?57000:45000);
    const DWORD terminal=s.dwWin32ExitCode,specific=s.dwServiceSpecificExitCode;
    if(!observed&&query(svc.h,s)&&s.dwCurrentState==SERVICE_RUNNING)ControlService(svc.h,SERVICE_CONTROL_STOP,&ctl);
    const bool stopped=observed||wait_for(svc.h,SERVICE_STOPPED,s,58000);
    const bool deleted=stopped&&DeleteService(svc.h)!=FALSE;
    bool absent=false;
    if(svc.close()&&deleted){
        for(unsigned i=0;i<40&&!absent;++i){
            Sc again{OpenServiceW(mgr.h,name,SERVICE_QUERY_STATUS)};
            absent=!again.h&&GetLastError()==ERROR_SERVICE_DOES_NOT_EXIST;
            if(!absent)Sleep(60);
        }
    }
    const unsigned n=paired();
    const bool passed=requested&&observed&&absent&&specific==wanted&&
      (wanted?terminal==ERROR_SERVICE_SPECIFIC_ERROR:terminal==ERROR_SUCCESS)&&
      (mode==L"partial"?!ready:ready&&((mode==L"timeout"||mode==L"disconnect")?n==1:stable_service&&signalled&&n>=(mode==L"early-exit"?fault_cut:soak_cycles)));
    std::printf("{\"requested\":%s,\"running\":%s,\"stop_signal\":%s,\"observed_terminal\":%s,"
                "\"removed\":%s,\"terminal\":%lu,\"specific\":%lu,\"paired\":%u,\"live_pairs\":%u,\"stable_service\":%s,\"verified\":%s,\"accepted\":false}\n",
       requested?"true":"false",ready?"true":"false",signalled?"true":"false",observed?"true":"false",
       absent?"true":"false",terminal,specific,n,observed_live_pairs,(observed_live_pairs>0&&stable_service)?"true":"false",passed?"true":"false");
    return passed?0:6;
}
}
int wmain(int argc,wchar_t** argv){
    using namespace r12;
    if(argc!=8||!valid_name(argv[2])||!ascii_hex(argv[3],32)||!ascii_hex(argv[6],64))return 1;
    nonce=argv[3];python=argv[4];node=argv[5];digest_pin=argv[6];mode=argv[7];
    const auto exe=image();
    const auto idx=exe.find_last_of(L"\\");if(idx==std::wstring::npos)return 1;
    root=exe.substr(0,idx);
    if(!fixed_path(root)||!fixed_path(python)||!fixed_path(node)||!listed(python)||!listed(node+L"\\node.exe")||
       (mode!=L"healthy"&&mode!=L"partial"&&mode!=L"early-exit"&&mode!=L"timeout"&&mode!=L"disconnect"))return 1;
    const auto leaf=python.find_last_of(L"\\");
    if(leaf==std::wstring::npos||_wcsicmp(python.c_str()+leaf+1,L"python.exe"))return 1;
    if(!std::wcscmp(argv[1],L"--classify")&&hosted())return resident::classify();
    if(!std::wcscmp(argv[1],L"--hosted-run"))return resident::exercise(argv[2]);
    if(!std::wcscmp(argv[1],L"--foreground-run")&&hosted()&&mode==L"healthy")return static_cast<int>(resident::run());
    if(!std::wcscmp(argv[1],L"--runtime-service")){
        service_mode=true;service_name=argv[2];
        SERVICE_TABLE_ENTRYW table[]={{argv[2],resident::dispatch},{nullptr,nullptr}};
        return StartServiceCtrlDispatcherW(table)?0:7;
    }
    return 1;
}
