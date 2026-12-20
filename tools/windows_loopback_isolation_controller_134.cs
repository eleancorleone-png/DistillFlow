// Model-free 134 controller draft; Windows hosted CI only. See isolation-witness-134.md.
using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

internal static class LoopbackIsolationController134 {
    const uint TOKEN_QUERY=8, HANDLE_FLAG_INHERIT=1, CREATE_SUSPENDED=4,
        CREATE_NO_WINDOW=0x08000000, EXTENDED_STARTUPINFO_PRESENT=0x80000,
        CREATE_UNICODE_ENVIRONMENT=0x400, WAIT_OBJECT_0=0;
    const uint JOB_KILL=0x2000, JOB_ACTIVE=8, JOB_BREAKAWAY=0x800, JOB_SILENT=0x1000;
    const uint PROCESS_QUERY_LIMITED_INFORMATION=0x1000, SYNCHRONIZE=0x100000;
    const int TokenUser=1, TokenElevation=20, TokenIntegrityLevel=25,
        TokenIsAppContainer=29,TokenCapabilities=30,TokenAppContainerSid=31;
    static readonly IntPtr HandleList=new IntPtr(0x20002), SecurityCaps=new IntPtr(0x20009);
    [StructLayout(LayoutKind.Sequential)] struct SA { public int Size; public IntPtr SD; public int Inherit; }
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] struct SI {
        public uint Size; public string Reserved,Desktop,Title; public uint X,Y,XS,YS,XC,YC,Fill,Flags;
        public ushort Show, ReservedBytes; public IntPtr Buffer,Input,Output,Error;
    }
    [StructLayout(LayoutKind.Sequential)] struct SX { public SI Startup; public IntPtr Attr; }
    [StructLayout(LayoutKind.Sequential)] struct PI { public IntPtr Process,Thread; public uint Pid,Tid; }
    [StructLayout(LayoutKind.Sequential)] struct Caps { public IntPtr Sid,List; public uint Count,Reserved; }
    [StructLayout(LayoutKind.Sequential)] struct SidAttr { public IntPtr Sid; public uint Attr; }
    [StructLayout(LayoutKind.Sequential)] struct BasicLimit {
        public long PerProcess,PerJob; public uint Flags;
        public UIntPtr Min,Max; public uint Processes; public UIntPtr Affinity; public uint Priority,Scheduling;
    }
    [StructLayout(LayoutKind.Sequential)] struct IoCounters { public ulong A,B,C,D,E,F; }
    [StructLayout(LayoutKind.Sequential)] struct ExtendedLimit {
        public BasicLimit Basic; public IoCounters IO; public UIntPtr A,B,C,D;
    }
    [StructLayout(LayoutKind.Sequential)] struct Accounting {
        public long A,B,C,D; public uint Faults, Total,Active,Terminated;
    }
    [DllImport("userenv.dll",CharSet=CharSet.Unicode)]
    static extern int CreateAppContainerProfile(string name,string display,string desc,IntPtr caps,uint count,out IntPtr sid);
    [DllImport("userenv.dll",CharSet=CharSet.Unicode)] static extern int DeleteAppContainerProfile(string name);
    [DllImport("advapi32.dll")] static extern IntPtr FreeSid(IntPtr sid);
    [DllImport("FirewallAPI.dll")] static extern uint NetworkIsolationGetAppContainerConfig(out uint count,out IntPtr entries);
    [DllImport("kernel32.dll")] static extern IntPtr GetProcessHeap();
    [DllImport("kernel32.dll")] static extern bool HeapFree(IntPtr heap,uint flags,IntPtr p);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool CreatePipe(out IntPtr r,out IntPtr w,ref SA sa,uint size);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool SetHandleInformation(IntPtr h,uint mask,uint flags);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool InitializeProcThreadAttributeList(IntPtr attr,int count,int flags,ref IntPtr bytes);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool UpdateProcThreadAttribute(IntPtr attrs,uint flags,IntPtr id,IntPtr val,IntPtr size,IntPtr prior,IntPtr returned);
    [DllImport("kernel32.dll")] static extern void DeleteProcThreadAttributeList(IntPtr attrs);
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true,ExactSpelling=true)]
    static extern bool CreateProcessW(string exe,StringBuilder args,IntPtr sa,IntPtr ta,bool inherit,uint flags,IntPtr env,string cwd,ref SX startup,out PI proc);
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr sa,string name);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool SetInformationJobObject(IntPtr job,int cls,ref ExtendedLimit l,uint size);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool QueryInformationJobObject(IntPtr job,int cls,IntPtr result,uint size,IntPtr returned);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job,IntPtr process);
    [DllImport("kernel32.dll")] static extern bool IsProcessInJob(IntPtr process,IntPtr job,out bool yes);
    [DllImport("kernel32.dll")] static extern bool TerminateJobObject(IntPtr job,uint exit);
    [DllImport("kernel32.dll")] static extern bool TerminateProcess(IntPtr process,uint exit);
    [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint rights,bool inherit,uint process);
    [DllImport("kernel32.dll")] static extern uint GetProcessId(IntPtr proc);
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool QueryFullProcessImageName(IntPtr proc,uint flags,StringBuilder s,ref uint len);
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr t);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr h,uint ms);
    [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr p,out uint code);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("advapi32.dll")] static extern bool OpenProcessToken(IntPtr p,uint access,out IntPtr token);
    [DllImport("advapi32.dll",SetLastError=true)] static extern bool GetTokenInformation(IntPtr t,int kind,IntPtr value,uint bytes,out uint needed);
    static void Need(bool ok,string code) { if(!ok) throw new InvalidOperationException(code); }
    static void Close(ref IntPtr h) { if(h!=IntPtr.Zero) { CloseHandle(h); h=IntPtr.Zero; } }
    static T QueryToken<T>(IntPtr process,int kind,Func<IntPtr,T> read) {
        IntPtr token=IntPtr.Zero, b=IntPtr.Zero;
        try {
            Need(OpenProcessToken(process,TOKEN_QUERY,out token),"TOKEN_OPEN");
            uint len; GetTokenInformation(token,kind,IntPtr.Zero,0,out len);
            Need(len>0 && len<65536,"TOKEN_BUFFER"); b=Marshal.AllocHGlobal((int)len);
            Need(GetTokenInformation(token,kind,b,len,out len),"TOKEN_READ");
            return read(b);
        } finally { if(b!=IntPtr.Zero) Marshal.FreeHGlobal(b); Close(ref token); }
    }
    static string TokenSid(IntPtr p,int kind) {
        return QueryToken(p,kind,b=>new SecurityIdentifier(Marshal.ReadIntPtr(b)).Value);
    }
    static int TokenInt(IntPtr p,int kind) { return QueryToken(p,kind,b=>Marshal.ReadInt32(b)); }
    static void TokenAndPath(IntPtr p,string exe,string expectedSid,string owner) {
        var image=new StringBuilder(32768); uint len=(uint)image.Capacity;
        Need(QueryFullProcessImageName(p,0,image,ref len)
            && String.Equals(image.ToString(),exe,StringComparison.OrdinalIgnoreCase),"PROCESS_IMAGE");
        Need(TokenInt(p,TokenIsAppContainer)==1 && TokenInt(p,TokenElevation)==0
            && TokenInt(p,TokenCapabilities)==0 && TokenSid(p,TokenAppContainerSid)==expectedSid
            && TokenSid(p,TokenUser)==owner && TokenSid(p,TokenIntegrityLevel)=="S-1-16-4096",
            "PROCESS_TOKEN_SCOPE");
    }
    static T JobRead<T>(IntPtr job,int kind,int size,Func<IntPtr,T> read) {
        IntPtr b=Marshal.AllocHGlobal(size);
        try { Need(QueryInformationJobObject(job,kind,b,(uint)size,IntPtr.Zero),"JOB_READ"); return read(b); }
        finally { Marshal.FreeHGlobal(b); }
    }
    static Accounting Account(IntPtr job) {
        return JobRead(job,1,Marshal.SizeOf(typeof(Accounting)),b=>(Accounting)Marshal.PtrToStructure(b,typeof(Accounting)));
    }
    static void JobMembers(IntPtr job,uint parent,uint child) {
        JobRead(job,3,8+(IntPtr.Size*2),b=>{
            long one=Marshal.ReadIntPtr(b,8).ToInt64(),two=Marshal.ReadIntPtr(b,8+IntPtr.Size).ToInt64();
            Need(Marshal.ReadInt32(b)==2 && Marshal.ReadInt32(b,4)==2
                && ((one==parent && two==child)||(two==parent && one==child)),"JOB_MEMBERS");return 0;
        });
    }
    static void CheckNoExemption(string sid) {
        IntPtr entries=IntPtr.Zero; uint n=0;
        try {
            Need(NetworkIsolationGetAppContainerConfig(out n,out entries)==0 && n<65536,"LOOPBACK_EXEMPTION_READ");
            for (int i=0;i<n;i++) {
                var raw=Marshal.ReadIntPtr(entries,i*Marshal.SizeOf(typeof(SidAttr)));
                Need(raw!=IntPtr.Zero && new SecurityIdentifier(raw).Value!=sid,"LOOPBACK_EXEMPTION_PRESENT");
            }
        } finally {
            if(entries!=IntPtr.Zero && n<65536) {
                bool freed=true; var heap=GetProcessHeap();
                for(int i=0;i<n;i++) {
                    var nested=Marshal.ReadIntPtr(entries,i*Marshal.SizeOf(typeof(SidAttr)));
                    if(nested!=IntPtr.Zero && !HeapFree(heap,0,nested))freed=false;
                }
                if(!HeapFree(heap,0,entries))freed=false;
                Need(freed,"LOOPBACK_FREE");
            }
        }
    }
    static void Pipe(out IntPtr r,out IntPtr w,bool childRead) {
        var sa=new SA { Size=Marshal.SizeOf(typeof(SA)), Inherit=1 };
        Need(CreatePipe(out r,out w,ref sa,0),"PIPE_CREATE");
        Need(SetHandleInformation(childRead?w:r,HANDLE_FLAG_INHERIT,0),"PIPE_CONTROLLER_NOT_INHERIT");
    }
    static void Control(TcpListener listener,int port) {
        using (var client=new Socket(AddressFamily.InterNetwork,SocketType.Stream,ProtocolType.Tcp)) {
            var task=client.BeginConnect(IPAddress.Loopback,port,null,null);
            using(var wait=task.AsyncWaitHandle) Need(wait.WaitOne(2000),"CONTROL_CONNECT_TIMEOUT");
            client.EndConnect(task); Need(listener.Pending(),"CONTROL_NO_ACCEPT");
            using(var accepted=listener.AcceptSocket()) {}
        }
    }
    static DirectorySecurity PrivateAcl(SecurityIdentifier owner,SecurityIdentifier capsule) {
        var acl=new DirectorySecurity();acl.SetOwner(owner);acl.SetAccessRuleProtection(true,false);
        var flags=InheritanceFlags.ContainerInherit|InheritanceFlags.ObjectInherit;
        acl.AddAccessRule(new FileSystemAccessRule(owner,FileSystemRights.FullControl,flags,PropagationFlags.None,AccessControlType.Allow));
        acl.AddAccessRule(new FileSystemAccessRule(capsule,FileSystemRights.ReadAndExecute,flags,PropagationFlags.None,AccessControlType.Allow));
        return acl;
    }
    static Stream StreamOf(ref IntPtr p,FileAccess mode) {
        var h=new SafeFileHandle(p,true);p=IntPtr.Zero;
        try { return new FileStream(h,mode,4096,false); } catch { h.Dispose();throw; }
    }
    static string Execute(string payload) {
        var id=Guid.NewGuid().ToString("N");
        string label="DFLocalProbe134"+id, root=Path.Combine(Path.GetTempPath(),label);
        IntPtr sid=IntPtr.Zero,job=IntPtr.Zero,list=IntPtr.Zero,caps=IntPtr.Zero,handles=IntPtr.Zero,env=IntPtr.Zero;
        IntPtr inR=IntPtr.Zero,inW=IntPtr.Zero,outR=IntPtr.Zero,outW=IntPtr.Zero,errR=IntPtr.Zero,errW=IntPtr.Zero,child=IntPtr.Zero;
        PI p=new PI(); bool initialized=false,created=false,assigned=false,clean=false,rootOwned=false;
        string status="HOLD_LAUNCH_UNVERIFIED"; TcpListener listener=null;
        try {
            var owner=WindowsIdentity.GetCurrent().User;
            Need(owner!=null && TokenInt(GetCurrentProcess(),TokenElevation)==0,"CONTROLLER_NOT_ORDINARY");
            Need(CreateAppContainerProfile(label,label,"Disposable synthetic witness",IntPtr.Zero,0,out sid)==0 && sid!=IntPtr.Zero,"PROFILE_CREATE");
            created=true; var capsule=new SecurityIdentifier(sid);
            CheckNoExemption(capsule.Value);
            Need(!Directory.Exists(root)&&!File.Exists(root),"TEMP_ALREADY_EXISTS");
            Directory.CreateDirectory(root,PrivateAcl(owner,capsule)); rootOwned=true;
            string exe=Path.Combine(root,"probe.exe"); File.Copy(payload,exe,false);
            listener=new TcpListener(IPAddress.Loopback,0);listener.Start(4);
            int port=((IPEndPoint)listener.LocalEndpoint).Port;Need(port>=49152,"CONTROL_PORT_RANGE");
            Control(listener,port);
            job=CreateJobObject(IntPtr.Zero,null);Need(job!=IntPtr.Zero,"JOB_CREATE");
            var settings=new ExtendedLimit(); settings.Basic.Flags=JOB_KILL|JOB_ACTIVE;settings.Basic.Processes=2;
            uint esize=(uint)Marshal.SizeOf(typeof(ExtendedLimit));
            Need(SetInformationJobObject(job,9,ref settings,esize),"JOB_SET");
            JobRead(job,9,(int)esize,b=>{var actual=(ExtendedLimit)Marshal.PtrToStructure(b,typeof(ExtendedLimit));
                Need((actual.Basic.Flags&(JOB_KILL|JOB_ACTIVE|JOB_BREAKAWAY|JOB_SILENT))==(JOB_KILL|JOB_ACTIVE)
                    && actual.Basic.Processes==2,"JOB_NO_BREAKAWAY"); return 0;});
            Pipe(out inR,out inW,true);Pipe(out outR,out outW,false);Pipe(out errR,out errW,false);
            var bytes=IntPtr.Zero;InitializeProcThreadAttributeList(IntPtr.Zero,2,0,ref bytes);
            Need(bytes.ToInt64()>0&&bytes.ToInt64()<65536,"ATTR_SIZE");
            list=Marshal.AllocHGlobal(bytes);Need(InitializeProcThreadAttributeList(list,2,0,ref bytes),"ATTR_INIT");initialized=true;
            caps=Marshal.AllocHGlobal(Marshal.SizeOf(typeof(Caps)));
            Marshal.StructureToPtr(new Caps { Sid=sid },caps,false);
            Need(UpdateProcThreadAttribute(list,0,SecurityCaps,caps,new IntPtr(Marshal.SizeOf(typeof(Caps))),IntPtr.Zero,IntPtr.Zero),"ATTR_APPCONTAINER");
            handles=Marshal.AllocHGlobal(3*IntPtr.Size);Marshal.WriteIntPtr(handles,0,inR);
            Marshal.WriteIntPtr(handles,IntPtr.Size,outW);Marshal.WriteIntPtr(handles,2*IntPtr.Size,errW);
            Need(UpdateProcThreadAttribute(list,0,HandleList,handles,new IntPtr(3*IntPtr.Size),IntPtr.Zero,IntPtr.Zero),"ATTR_STDIO_WHITELIST");
            string sys=Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            env=Marshal.StringToHGlobalUni("SystemRoot="+sys+"\0WINDIR="+sys+"\0\0");
            var sx=new SX { Attr=list, Startup=new SI { Size=(uint)Marshal.SizeOf(typeof(SX)),Flags=0x100,Input=inR,Output=outW,Error=errW } };
            var cmd=new StringBuilder("\""+exe+"\" parent "+port.ToString(CultureInfo.InvariantCulture));
            Need(CreateProcessW(exe,cmd,IntPtr.Zero,IntPtr.Zero,true,CREATE_SUSPENDED|CREATE_NO_WINDOW|
                CREATE_UNICODE_ENVIRONMENT|EXTENDED_STARTUPINFO_PRESENT,env,root,ref sx,out p),"PRIMARY_CREATE_SUSPENDED");
            Close(ref inR); Close(ref outW); Close(ref errW);
            Need(AssignProcessToJobObject(job,p.Process),"JOB_ASSIGN_PRIMARY");assigned=true;
            TokenAndPath(p.Process,exe,capsule.Value,owner.Value);
            Need(ResumeThread(p.Thread)==1,"PRIMARY_RESUME");
            using(var writer=new StreamWriter(StreamOf(ref inW,FileAccess.Write),Encoding.ASCII))
            using(var stdout=new StreamReader(StreamOf(ref outR,FileAccess.Read),Encoding.ASCII))
            using(var stderr=new StreamReader(StreamOf(ref errR,FileAccess.Read),Encoding.ASCII)) {
                Task<string> first=stdout.ReadLineAsync();Need(first.Wait(3000),"CHILD_PHASE_TIMEOUT");
                uint childId; var line=first.Result;
                Need(line!=null && line.StartsWith("CHILD_PID ",StringComparison.Ordinal)
                    && UInt32.TryParse(line.Substring(10),NumberStyles.None,CultureInfo.InvariantCulture,out childId),"CHILD_PID_SHAPE");
                childId=UInt32.Parse(line.Substring(10),CultureInfo.InvariantCulture);
                Need(childId!=p.Pid && childId!=0,"CHILD_PID_VALUE");
                child=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,false,childId);
                Need(child!=IntPtr.Zero && GetProcessId(child)==childId,"CHILD_HANDLE");
                TokenAndPath(child,exe,capsule.Value,owner.Value);
                bool parentIn,childIn;
                Need(IsProcessInJob(p.Process,job,out parentIn)&&parentIn&&IsProcessInJob(child,job,out childIn)&&childIn,"JOB_LIVE_IDENTITIES");
                JobMembers(job,p.Pid,childId);
                writer.WriteLine("GO");writer.Flush();writer.Close();
                uint parentCode,childCode;
                Need(WaitForSingleObject(child,5000)==WAIT_OBJECT_0 && GetExitCodeProcess(child,out childCode)
                    && childCode==23,"CHILD_POLICY_DENIAL");
                Need(WaitForSingleObject(p.Process,5000)==WAIT_OBJECT_0 && GetExitCodeProcess(p.Process,out parentCode)
                    && parentCode==23,"PARENT_POLICY_DENIAL");
                Task<string> a=stdout.ReadLineAsync(),b=stderr.ReadLineAsync();
                Need(Task.WaitAll(new Task[]{a,b},1500) && a.Result==null && b.Result==null,"STDIO_CLEAN_EOF");
            }
            var accounting=Account(job);Need(accounting.Active==0 && accounting.Total==2,"JOB_TERMINAL_DIRECT");
            Need(!listener.Pending(),"RESTRICTED_CONNECTION_OBSERVED");Control(listener,port);
            status="PASS_BOUNDED_PARENT_CHILD_LOOPBACK_DENIAL";clean=true;
        } catch(InvalidOperationException x) {
            bool trusted=x.Message.Length<=60 && System.Text.RegularExpressions.Regex.IsMatch(x.Message,@"\A[A-Z0-9_]+\z");
            status=trusted?"HOLD_"+x.Message:"HOLD_NATIVE_STATE_FAILURE";
        }
          catch(Exception) {status="HOLD_NATIVE_OR_IO_FAILURE";}
        finally {
            if(!clean && p.Process!=IntPtr.Zero) {
                if(assigned)TerminateJobObject(job,90); else TerminateProcess(p.Process,90);
                if(WaitForSingleObject(p.Process,3000)!=WAIT_OBJECT_0) status="HOLD_CLEANUP_PROCESS";
                if(child!=IntPtr.Zero && WaitForSingleObject(child,3000)!=WAIT_OBJECT_0) status="HOLD_CLEANUP_PROCESS";
                if(assigned) { try { if(Account(job).Active!=0)status="HOLD_CLEANUP_JOB"; } catch {status="HOLD_CLEANUP_JOB";} }
            }
            Close(ref child);Close(ref p.Thread);Close(ref p.Process);Close(ref job);
            Close(ref inR);Close(ref inW);Close(ref outR);Close(ref outW);Close(ref errR);Close(ref errW);
            if(listener!=null)listener.Stop();
            if(initialized)DeleteProcThreadAttributeList(list);
            foreach(IntPtr ptr in new[]{list,caps,handles,env})if(ptr!=IntPtr.Zero)Marshal.FreeHGlobal(ptr);
            if(sid!=IntPtr.Zero)FreeSid(sid);
            if(created && DeleteAppContainerProfile(label)!=0)status="HOLD_CLEANUP_PROFILE";
            if(rootOwned)try { Directory.Delete(root,true);if(Directory.Exists(root))status="HOLD_CLEANUP_TREE"; } catch {status="HOLD_CLEANUP_TREE";}
        }
        return status;
    }
    public static int Main(string[] args) {
        if(args.Length!=0 || Environment.GetEnvironmentVariable("GITHUB_ACTIONS")!="true"
            ||Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted"
            ||Environment.GetEnvironmentVariable("GITHUB_REPOSITORY")!="eleancorleone-png/DistillFlow"
            ||Environment.GetEnvironmentVariable("GITHUB_RUN_ATTEMPT")!="1"
            ||Environment.GetEnvironmentVariable("GITHUB_REF")!="refs/heads/work/w09-local-host-isolation-witness-134") {
            Console.WriteLine("HOLD_HOST_SCOPE");return 2;
        }
        string payload=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"payload134.exe");
        if(!File.Exists(payload)) {Console.WriteLine("HOLD_PAYLOAD_NOT_STAGED");return 2;}
        string expected=Environment.GetEnvironmentVariable("DF134_FIXED_PAYLOAD_SHA");
        try {
            using(var src=File.OpenRead(payload))using(var sha=System.Security.Cryptography.SHA256.Create()) {
                string actual=BitConverter.ToString(sha.ComputeHash(src)).Replace("-","").ToLowerInvariant();
                if(actual!=expected) { Console.WriteLine("HOLD_PAYLOAD_PIN");return 2; }
            }
        } catch { Console.WriteLine("HOLD_PAYLOAD_READ");return 2; }
        string result=Execute(payload);Console.WriteLine(result);
        return result=="PASS_BOUNDED_PARENT_CHILD_LOOPBACK_DENIAL"?0:2;
    }
}
