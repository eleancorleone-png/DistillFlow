// Review-only synthetic payload for 134; controller intentionally not wired.
// No files, names, hosts, URLs, model tools, or executable paths supplied by caller.
using System;
using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;

internal static class LoopbackProbe134 {
    const uint CREATE_SUSPENDED = 0x4, CREATE_NO_WINDOW = 0x08000000;
    const uint TOKEN_QUERY = 8, WAIT_OBJECT_0 = 0;
    const int TokenIsAppContainer = 29;
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct SI {
        public uint Size; public string Reserved, Desktop, Title;
        public uint X,Y,XSize,YSize,XChars,YChars,Fill,Flags;
        public ushort Show, ReservedBytes;
        public IntPtr ReservedPtr, Input, Output, Error;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct PI { public IntPtr Process, Thread; public uint ProcessId, ThreadId; }
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool CreateProcessW(string application, StringBuilder args,
        IntPtr processAttributes, IntPtr threadAttributes, bool inherit,
        uint flags, IntPtr environment, string cwd, ref SI si, out PI pi);
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr handle,uint ms);
    [DllImport("kernel32.dll")] static extern bool TerminateProcess(IntPtr handle,uint status);
    [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr handle,out uint status);
    [DllImport("advapi32.dll",SetLastError=true)]
    static extern bool OpenProcessToken(IntPtr process,uint access,out IntPtr token);
    [DllImport("advapi32.dll",SetLastError=true)]
    static extern bool GetTokenInformation(IntPtr token,int info,out int value,int length,out int returned);
    static bool IsContainer() {
        IntPtr token;
        if (!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,out token)) return false;
        try {
            int value,n;
            return GetTokenInformation(token,TokenIsAppContainer,out value,4,out n)
                && n==4 && value==1;
        } finally { CloseHandle(token); }
    }
    static int Connect(uint port) {
        // Literal IPv4 loopback, exactly one connect, no bytes transmitted.
        using (var sock=new Socket(AddressFamily.InterNetwork,SocketType.Stream,ProtocolType.Tcp)) {
            try {
                var attempt=sock.BeginConnect(new IPEndPoint(IPAddress.Loopback,(int)port),null,null);
                using (var wait=attempt.AsyncWaitHandle) {
                    if(!wait.WaitOne(2000)) return 31;  // Timeout is not proof.
                    sock.EndConnect(attempt);
                    return 32;  // Any unexpected connect invalidates the claim.
                }
            } catch(SocketException e) { return e.NativeErrorCode==10013 ? 23 : 33; }
        }
    }
    public static int Main(string[] args) {
        uint port;
        if (args.Length!=2 || (args[0]!="parent" && args[0]!="child")
            || !UInt32.TryParse(args[1],NumberStyles.None,CultureInfo.InvariantCulture,out port)
            || port<49152 || port>65535 || !IsContainer()) return 40;
        if (args[0]=="child") return Connect(port);
        var executable=Process.GetCurrentProcess().MainModule.FileName;
        if (executable.IndexOf('"')>=0) return 41;
        var si=new SI(); si.Size=(uint)Marshal.SizeOf(typeof(SI));
        PI child;
        var childArgs=new StringBuilder("\""+executable+"\" child "+port.ToString(CultureInfo.InvariantCulture));
        // No inherited handles to child, incl. no piped handles, sockets or tokens.
        // Job/token inheritance is checked via external retained live handles, not presumed.
        if (!CreateProcessW(executable,childArgs,IntPtr.Zero,IntPtr.Zero,false,
                CREATE_SUSPENDED|CREATE_NO_WINDOW,IntPtr.Zero,null,ref si,out child)) return 42;
        bool exited=false;
        try {
            Console.WriteLine("CHILD_PID "+child.ProcessId.ToString(CultureInfo.InvariantCulture));
            Console.Out.Flush();
            // External trusted controller must impose the full-job deadline,
            // query both live tokens/job membership, and send this release only after checks.
            if (Console.ReadLine()!="GO") return 43;
            if (ResumeThread(child.Thread)!=1) return 44;
            int own=Connect(port);
            if (WaitForSingleObject(child.Process,4000)!=WAIT_OBJECT_0) return 45;
            exited=true;
            uint childCode;
            if(!GetExitCodeProcess(child.Process,out childCode) || childCode!=23) return 46;
            return own;
        } finally {
            if(!exited) { TerminateProcess(child.Process,47); WaitForSingleObject(child.Process,2000); }
            CloseHandle(child.Thread); CloseHandle(child.Process);
        }
    }
}
