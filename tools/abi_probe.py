"""CI-only actual Windows SDK import exercise; never starts an editor or model."""
import _imp, ctypes, importlib.metadata as meta, json, os, sys
from ctypes import wintypes as w
from pathlib import Path
def need(ok):
    if not ok: raise ValueError("CP314_ABI_HOLD")
need(len(sys.argv)==3)
sdk,rt=(Path(x).resolve(strict=True) for x in sys.argv[1:])
need(os.name=="nt" and sys.implementation.name=="cpython" and sys.version_info[:3]==(3,14,11)
     and _imp.extension_suffixes()[0]==".cp314-win_amd64.pyd" and sys.flags.isolated and sys.flags.no_site
     and sys.dont_write_bytecode and Path(sys.executable).resolve(strict=True)==rt/"python.exe"
     and [Path(p) for p in sys.path]==[rt/"python314.zip",rt] and "site" not in sys.modules)
keep=os.add_dll_directory(str(sdk/"pywin32_system32"))
sys.path[:0]=[str(sdk),str(sdk/"win32"),str(sdk/"win32"/"lib")]
import mcp, mcp.types
from mcp.server import Server
from pydantic_core import _pydantic_core as core
import pywintypes,win32api
def origin(mod, file):
    need(mod.__spec__ and Path(mod.__spec__.origin).resolve(strict=True)==file)
origin(mcp,sdk/"mcp"/"__init__.py")
origin(core,sdk/"pydantic_core"/"_pydantic_core.cp314-win_amd64.pyd")
origin(win32api,sdk/"win32"/"win32api.pyd")
need(meta.version("mcp")=="1.30.0" and meta.version("pydantic-core")=="2.41.5"
     and meta.version("pywin32")=="311")
k=ctypes.WinDLL("kernel32",winmode=0x800)
get,name=k.GetModuleHandleW,k.GetModuleFileNameW
get.argtypes,get.restype=(w.LPCWSTR,),w.HMODULE
name.argtypes,name.restype=(w.HMODULE,w.LPWSTR,w.DWORD),w.DWORD
for expected in (rt/"python314.dll",sdk/"pywin32_system32"/"pywintypes314.dll"):
    h=get(expected.name);need(bool(h));buf=ctypes.create_unicode_buffer(32768)
    need(0<name(h,buf,len(buf))<len(buf) and Path(buf.value).resolve(strict=True)==expected)
need(core.SchemaValidator({"type":"int"}).validate_python(7)==7 and win32api.GetCurrentProcessId()==os.getpid()
     and bool(Server) and mcp.types.TextContent(type="text",text="synthetic").text=="synthetic"
     and "site" not in sys.modules)
print(json.dumps({"status":"CP314_MCP_NATIVE_ABI_ORIGINS_MATCH","scope":"LOCAL_IMPORT_AND_SYNTHETIC_ABI_ONLY"}))
