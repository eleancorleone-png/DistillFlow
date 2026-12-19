@echo off
setlocal
call "%DF_VSDEV%" -no_logo -arch=x64 -host_arch=x64
if errorlevel 1 exit /b 2
midl /nologo /env amd64 /robust /Oicf winprobe.idl
if errorlevel 1 exit /b 2
cl /nologo /MT /D_WIN32_WINNT=0x0A00 /Fe:server.exe server.cpp winprobe_s.c rpcrt4.lib advapi32.lib
if errorlevel 1 exit /b 2
cl /nologo /MT /D_WIN32_WINNT=0x0A00 /Fe:client.exe client.cpp winprobe_c.c rpcrt4.lib advapi32.lib
if errorlevel 1 exit /b 2
exit /b 0
