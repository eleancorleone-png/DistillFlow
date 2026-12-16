"""Static audit only (Linux with binutils objdump). Usage: python3 verify_pe.py Q01.exe R51.exe"""
from pathlib import Path
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

q01, r51 = (Path(x) for x in sys.argv[1:])
pins = (b"bd51e893b324c467b4f28029763fd6a571f51e0e3aa07f0c211429ebc939d7e6",
        b"c0c398c475b823c135eda0246e36eaf8ef61fdf77efb1db3df783697ac89c0d6")
for f in (q01, r51):
    data = f.read_bytes()
    assert data[:2] == b"MZ", f
    off = struct.unpack_from("<I", data, 0x3c)[0]
    assert data[off:off+6] == b"PE\0\0\x64\x86", f
    start = data.index(b"<?xml")
    stop = data.index(b"</assembly>", start) + len(b"</assembly>")
    root = ET.fromstring(data[start:stop])
    privileges = [element.attrib for element in root.iter()
                  if element.tag.split("}")[-1] == "requestedExecutionLevel"]
    assert privileges == [{"level":"asInvoker", "uiAccess":"false"}], (f, privileges)
    listing = subprocess.check_output(["objdump", "-p", str(f)], text=True)
    libs = set(re.findall(r"DLL Name:\s*(\S+)", listing, re.I))
    assert libs, "No import list"
    assert not {lib.lower() for lib in libs}.intersection(
        {"wininet.dll", "winhttp.dll", "ws2_32.dll", "urlmon.dll", "iphlpapi.dll"})
    for api in ("CreateProcess", "ShellExecute", "WinExec", "CreateService",
                "OpenSCManager", "AdjustTokenPrivileges", "LogonUser", "SetNamedSecurityInfo",
                "SetSecurityInfo", "SetFileSecurity", "FindFirstFile", "FindNextFile"):
        assert not re.search(r"\b"+api+r"[AW]?\b", listing), (f, api)
    assert ("BCrypt" in listing), (f, "No bcrypt")
    for p in pins:
        assert ((p in data) or (p.decode().encode("utf-16le") in data)) == (f == r51), f
    print(f"{f.name}: PE64, non-elevating manifest, profile pin isolation, imports PASS")
print("Static only; no Win32 behavior or independent custody inferred.")

