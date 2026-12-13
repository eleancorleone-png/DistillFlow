using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Security.Cryptography;
using Microsoft.Win32.SafeHandles;

internal static class U1ScopeProbe {
 const string Parent=@"C:\ProgramData\DistillFlow-W07-Q04-Lab-R1\Custody-RO-U1-R05";
 const string Sample=Parent+@"\Q04-U1.txt";
 const string FixtureHash="F6D25FC39734EC4B1F70E5FE5FF9A4D5ACC885B0D3FA2EA9C25700160EF8E66F";
 [DllImport("kernel32.dll", CharSet=CharSet.Unicode, ExactSpelling=true, SetLastError=true)]
 static extern SafeFileHandle CreateFileW(string name,uint access,uint share,IntPtr attrs,uint disposition,uint flags,IntPtr template);
 [DllImport("kernel32.dll", ExactSpelling=true, SetLastError=true)]
 [return: MarshalAs(UnmanagedType.Bool)]
 static extern bool GetFileInformationByHandleEx(SafeFileHandle h,int cls,[Out] byte[] bytes,uint size);
 static bool Denied(string name,uint access,uint flags,string label) {
  using(SafeFileHandle h=CreateFileW(name,access,7,IntPtr.Zero,3,flags,IntPtr.Zero)){
   int status=h.IsInvalid?Marshal.GetLastWin32Error():0;
   Console.WriteLine(label+"="+status);
   return status==5;
  }
 }
 static string Identity(SafeFileHandle h) {
  byte[] b=new byte[24];
  if(!GetFileInformationByHandleEx(h,18,b,24))return null;
  bool volume=false,file=false;
  for(int k=0;k<8;k++)volume|=b[k]!=0;
  for(int k=8;k<24;k++)file|=b[k]!=0;
  return volume&&file?BitConverter.ToString(b):null;
 }
 static bool Fixture(SafeFileHandle h) {
  byte[] b=new byte[24], t=new byte[8];
  return GetFileInformationByHandleEx(h,1,b,24)&&GetFileInformationByHandleEx(h,9,t,8)&&
    BitConverter.ToInt64(b,8)==33&&BitConverter.ToUInt32(b,16)==1&&b[20]==0&&b[21]==0&&
    (BitConverter.ToUInt32(t,0)&0x400U)==0&&BitConverter.ToUInt32(t,4)==0;
 }
 static int Main(string[] args) {
  try {
   if(!BitConverter.IsLittleEndian||IntPtr.Size!=8||args.Length!=1)return 10;
   using(WindowsIdentity id=WindowsIdentity.GetCurrent()){
    if(id.User==null||id.User.Value!=args[0]||new WindowsPrincipal(id).IsInRole(WindowsBuiltInRole.Administrator))return 11;
   }
   Console.WriteLine("READER_STANDARD_TOKEN");
   bool a=Denied(Sample,2U,0U,"FILE_WRITE_ACCESS");
   bool b=Denied(Sample,0x10000U,0U,"FILE_DELETE_ACCESS");
   bool c=Denied(Parent,0x40U,0x02000000U,"PARENT_DELETE_CHILD_ACCESS");
   if(!a||!b||!c)return 12;
   using(FileStream file=File.Open(Sample,FileMode.Open,FileAccess.Read,FileShare.Read)){
    string pre=Identity(file.SafeFileHandle);
    if(pre==null||!Fixture(file.SafeFileHandle)) return 13;
    byte[] data=new byte[33]; int n=0;
    while(n<33){int got=file.Read(data,n,33-n); if(got==0)return 14; n+=got;}
    if(file.ReadByte()!=-1)return 14;
    using(SHA256 sha=SHA256.Create()){
     if(BitConverter.ToString(sha.ComputeHash(data)).Replace("-","")!=FixtureHash)return 15;
    }
    if(Identity(file.SafeFileHandle)!=pre||!Fixture(file.SafeFileHandle))return 16;
    Console.WriteLine("SAME_HELD_SAMPLE_AND_DIGEST");
   }
   return 0;
  }catch(Exception){Console.WriteLine("OBSERVER_HOLD");return 18;}
 }
}
