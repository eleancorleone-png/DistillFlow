#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <rpc.h>
#include <sddl.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include "winprobe.h"
extern "C" void *__RPC_USER midl_user_allocate(size_t size) { return malloc(size); }
extern "C" void __RPC_USER midl_user_free(void *p) { free(p); }
static const unsigned long kAnswer = 0x51bd031c;
static void line(const char *s) { puts(s); fflush(stdout); }

#include <rpcasync.h>
static PSID allowed = nullptr;
static PSID denied = nullptr;
static long count = 0;

static RPC_STATUS RPC_ENTRY decision(RPC_IF_HANDLE, void *context) {
    RPC_AUTHZ_HANDLE principal = nullptr;
    unsigned long level = 0, service = 0, authz = 0;
    RPC_CALL_ATTRIBUTES_V2_W call{};
    call.Version = 2;
    call.Flags = RPC_QUERY_IS_CLIENT_LOCAL;
    if (RpcServerInqCallAttributesW(context, &call) != RPC_S_OK ||
        call.IsClientLocal != rcclLocal || call.NullSession || call.KernelModeCaller ||
        RpcBindingInqAuthClientW(context, &principal, nullptr, &level, &service, &authz) != RPC_S_OK ||
        !principal || level != RPC_C_AUTHN_LEVEL_PKT_PRIVACY || service != RPC_C_AUTHN_WINNT) {
        line("AUTH_CONTEXT_HOLD");
        return RPC_S_ACCESS_DENIED;
    }
    const auto caller = reinterpret_cast<const wchar_t *>(principal);
    if (!caller[0] || wcsnlen_s(caller, 256) >= 256 || !wcschr(caller, L'\\')) {
        line("AUTH_CONTEXT_HOLD");
        return RPC_S_ACCESS_DENIED;
    }
    wchar_t domain[256], machine[MAX_COMPUTERNAME_LENGTH + 1];
    alignas(void *) BYTE peer[SECURITY_MAX_SID_SIZE]{};
    DWORD size = sizeof peer, domainCount = _countof(domain), machineCount = _countof(machine);
    SID_NAME_USE kind{};
    const auto split = wcschr(caller, L'\\');
    if (!GetComputerNameW(machine, &machineCount) ||
        CompareStringOrdinal(caller, static_cast<int>(split - caller), machine, -1, TRUE) != CSTR_EQUAL ||
        !LookupAccountNameW(nullptr, caller, peer, &size, domain, &domainCount, &kind) ||
        kind != SidTypeUser || !IsValidSid(peer) ||
        CompareStringOrdinal(domain, -1, machine, -1, TRUE) != CSTR_EQUAL) {
        line("AUTH_CONTEXT_HOLD");
        return RPC_S_ACCESS_DENIED;
    }
    if (!EqualSid(peer, allowed)) {
        line(EqualSid(peer, denied) ? "CALLER_DENIED" : "AUTH_CONTEXT_HOLD");
        return RPC_S_ACCESS_DENIED;
    }
    line("CALLER_AUTHENTICATED");
    return RPC_S_OK;
}

extern "C" unsigned long Empty(handle_t) {
    if (InterlockedCompareExchange(&count, 1, 0) != 0) {
        line("REPEATED_DISPATCH_HOLD");
        RpcRaiseException(RPC_S_ACCESS_DENIED);
    }
    line("EMPTY_DISPATCH");
    return kAnswer;
}

int wmain(int argc, wchar_t **argv) {
    if (argc != 4 || !ConvertStringSidToSidW(argv[2], &allowed)
        || !ConvertStringSidToSidW(argv[3], &denied) || EqualSid(allowed, denied)) return 2;
    auto endpoint = reinterpret_cast<RPC_WSTR>(argv[1]);
    auto protocol = reinterpret_cast<RPC_WSTR>(const_cast<wchar_t *>(L"ncalrpc"));
    if (RpcServerUseProtseqEpW(protocol, 1, endpoint, nullptr) != RPC_S_OK ||
        RpcServerRegisterAuthInfoW(nullptr, RPC_C_AUTHN_WINNT, nullptr, nullptr) != RPC_S_OK ||
        RpcServerRegisterIf3(winprobe_v1_0_s_ifspec, nullptr, nullptr,
            RPC_IF_ALLOW_LOCAL_ONLY | RPC_IF_ALLOW_SECURE_ONLY | RPC_IF_SEC_NO_CACHE,
            1, 1024, decision, nullptr) != RPC_S_OK ||
        RpcServerListen(1, 1, TRUE) != RPC_S_OK) {
        line("BROKER_SETUP_HOLD");
        return 2;
    }
    line("BROKER_READY");
    return RpcMgmtWaitServerListen() == RPC_S_OK ? 0 : 2;
}
