"""R19 original Windows x64 diagnostic: load only pinned public libsodium DLL.

Usage: python -I -S -B vendor_loader_r19.py VENDOR_ZIP SHORT_SCRATCH_PARENT
No enrollment, role images, privileges, install, production resources or effects.
"""
import ctypes as c
from ctypes import wintypes as w
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import io, json, ntpath, sys, tempfile, zipfile

ZIP="0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b"
DLL="cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9"
LIB="c7bdcb0a9185ad5108e13ab6bd2801a5baad3e1c5a4a868e5bfbb37d009ec195"
MEMBER="libsodium/x64/Release/v143/dynamic/"
SYSTEM32=0x800
DLL_LOAD_DIR=0x100
BAD=c.c_void_p(-1).value

def require(ok,stage):
    if not ok:
        raise RuntimeError(f"{stage}; win32={c.get_last_error()}")

def digest(raw):
    return sha256(raw).hexdigest()

def pe(raw):
    def read(fmt,off):
        return unpack_from("<"+fmt,raw,off)
    off,=read("I",60)
    machine,n,_,_,_,optsize,flags=read("HHIIIHH",off+4)
    opt=off+24
    require(raw[:2]==b"MZ" and raw[off:off+4]==b"PE\0\0" and
            machine==0x8664 and flags&0x2000 and read("H",opt)==(0x20b,) and
            optsize>=120+14*8 and 1<=n<=32,"exact x64 image")
    size_image,=read("I",opt+56)
    start,length=read("II",opt+120)
    require(0<size_image<16*1024*1024 and start>0 and length>=40 and
            read("II",opt+112+13*8)==(0,0),"normal imports only")
    offsets=[read("IIII",opt+optsize+40*i+8) for i in range(n)]
    def file_at(rva,take):
        candidates=[(data+rva-va,sz-(rva-va)) for _,va,sz,data in offsets
                    if 0<=rva-va<=sz-take and data+rva-va+take<=len(raw)]
        require(len(candidates)==1,"RVA mapping")
        return candidates[0]
    bound=512
    result=[]
    for pos in range(0,length-19,20):
        iat_orig,stamp,chain,name,iat=read("IIIII",file_at(start+pos,20)[0])
        if not any((iat_orig,stamp,chain,name,iat)):
            require(result,"missing import descriptors")
            return size_image,result
        require(name and iat and not stamp,"normal descriptor")
        name_off,cap=file_at(name,1)
        end=raw.find(b"\0",name_off,name_off+min(96,cap))
        require(end>name_off,"import basename")
        name=raw[name_off:end].decode("ascii").lower()
        require(ntpath.basename(name)==name and name.endswith(".dll"),"import module name")
        thunks=[]
        while bound:
            p,=read("Q",file_at((iat_orig or iat)+8*len(thunks),8)[0])
            rva=iat+8*len(thunks)
            require(rva+8<=size_image,"IAT span")
            if p==0:
                break
            thunks.append(rva)
            bound-=1
        require(thunks and bound,"import count")
        result.append((name,thunks))
    raise RuntimeError("Missing terminating import descriptor")

def main():
    require(sys.platform=="win32" and c.sizeof(c.c_void_p)==8 and len(sys.argv)==3,"win64 arguments")
    vendor,scratch=map(lambda x:Path(x).resolve(strict=True),sys.argv[1:])
    require(vendor.stat().st_size==26809465,"ZIP size")
    data=vendor.read_bytes()
    require(digest(data)==ZIP,"ZIP pin")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        dll=z.read(MEMBER+"libsodium.dll")
        lib=z.read(MEMBER+"libsodium.lib")
    require(digest(dll)==DLL and digest(lib)==LIB,"vendor member pins")
    size_image,imports=pe(dll)
    k=c.WinDLL("kernel32.dll",use_last_error=True,winmode=SYSTEM32)
    P,S,D,B=w.HANDLE,w.LPCWSTR,w.DWORD,w.BOOL
    def api(name,result,*args):
        f=getattr(k,name); f.restype=result; f.argtypes=args
        return f
    openfile=api("CreateFileW",P,S,D,D,P,D,D,P)
    close=api("CloseHandle",B,P)
    final=api("GetFinalPathNameByHandleW",D,P,w.LPWSTR,D,D)
    mapped=api("K32GetMappedFileNameW",D,P,P,w.LPWSTR,D)
    proc=api("GetCurrentProcess",P)()
    load=api("LoadLibraryExW",P,S,P,D)
    free=api("FreeLibrary",B,P)
    existing=api("GetModuleHandleW",P,S)
    export=api("GetProcAddress",P,P,c.c_char_p)
    info=api("GetFileInformationByHandleEx",B,P,c.c_int,P,D)
    bits=api("ReadFile",B,P,P,D,c.POINTER(D),P)
    system=api("GetSystemDirectoryW",w.UINT,w.LPWSTR,w.UINT)
    def name(fn,*args,tail=()):
        b=c.create_unicode_buffer(32768)
        n=fn(*args,b,len(b),*tail)
        require(0<n<len(b),"mapped/final name")
        return b.value
    def nt_dir(path):
        h=openfile(str(path),0x80,7,None,3,0x02000000,None)
        require(h not in (None,BAD),"directory metadata open")
        try:
            return name(final,h,tail=(2,)).casefold().rstrip("\\")+"\\"
        finally:
            require(close(h),"directory metadata close")
    class Standard(c.Structure):
        _fields_=[("allocation",c.c_int64),("size",c.c_int64),
                  ("links",D),("pending",w.BYTE),("directory",w.BYTE)]
    def identity(h):
        f=Standard(); fd=(c.c_ubyte*24)(); tag=(D*2)()
        require(info(h,1,c.byref(f),c.sizeof(f)) and not f.pending and
                not f.directory and f.links==1 and f.size==len(dll) and
                info(h,9,tag,c.sizeof(tag)) and not tag[0]&0x400 and
                info(h,18,fd,c.sizeof(fd)) and any(fd[8:]),"held DLL identity")
        return bytes(fd)
    def held_hash(h):
        buf=c.create_string_buffer(65536)
        sh=sha256(); total=0
        while total<=len(dll):
            n=D(); require(bits(h,buf,len(buf),c.byref(n),None),"held file read")
            if not n.value:
                break
            total+=n.value; sh.update(buf.raw[:n.value])
        require(total==len(dll) and sh.hexdigest()==DLL,"held DLL bytes")
    system_parent=nt_dir(name(system))
    interpreter_parent=nt_dir(Path(sys.executable).resolve(strict=True).parent)
    with tempfile.TemporaryDirectory(prefix="q04-vendor-r19-",dir=scratch) as tmp:
        p=(Path(tmp)/"libsodium.dll").resolve()
        with p.open("xb") as f:
            f.write(dll)
        hold=openfile(str(p),0x80000000,1,None,3,0x00200000,None)
        require(hold not in (None,BAD),"non-write/non-delete shared hold")
        try:
            prior=identity(hold); held_hash(hold)
            expected=name(final,hold,tail=(2,))
            require(not existing(p.name),"unexpected preloaded vendor")
            require(api("SetDefaultDllDirectories",B,D)(SYSTEM32),"process search boundary")
            base=load(str(p),None,DLL_LOAD_DIR|SYSTEM32)
            require(base,"exact vendor LoadLibraryExW")
            try:
                require(existing(p.name)==base and name(mapped,proc,base)==expected and
                        identity(hold)==prior,"exact mapped vendor image")
                owners={}
                for imported,rvas in imports:
                    paths=set()
                    for rva in rvas:
                        require(0<rva and rva+8<=size_image,"IAT slot")
                        addr=c.c_uint64.from_address(base+rva).value
                        actual=name(mapped,proc,addr).casefold()
                        leaf=ntpath.basename(actual)
                        if actual==system_parent+leaf:
                            classification="SYSTEM32"
                        elif (actual==interpreter_parent+leaf and
                              leaf in {"vcruntime140.dll","vcruntime140_1.dll"}):
                            classification="PREEXISTING_PYTHON_RUNTIME"
                        else:
                            raise RuntimeError("Unexpected IAT module: "+leaf)
                        paths.add(classification+":"+leaf)
                    owners.setdefault(imported,set()).update(paths)
                symbols=("sodium_init","crypto_sign_verify_detached")
                addrs=[export(base,s.encode("ascii")) for s in symbols]
                require(all(x and name(mapped,proc,x)==expected for x in addrs),"exports in held image")
                code=c.CFUNCTYPE(c.c_int)(addrs[0])()
                require(code in (0,1) and name(mapped,proc,base)==expected and
                        identity(hold)==prior,"inert sodium initialization")
            finally:
                require(free(base) and not existing(p.name),"vendor unload")
        finally:
            require(close(hold),"DLL hold close")
    require(not Path(tmp).exists(),"isolated directory cleanup")
    print(json.dumps(dict(scope="vendor_only_native_windows_x64",archive_sha256=ZIP,
        vendor_dll_sha256=DLL,import_library_sha256=LIB,exact_mapped_image=True,
        direct_IAT_module_targets={n:sorted(o) for n,o in owners.items()},
        export_names=symbols,sodium_init_result=code,unloaded=True,cleanup=True,
        role_loaded=False,nc05_started=False,authority=False,accepted=False),sort_keys=True))
if __name__=="__main__":
    main()
