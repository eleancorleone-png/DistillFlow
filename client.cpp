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

int wmain(int argc, wchar_t **argv) {
    if (argc != 4) return 2;
    const bool positive = wcscmp(argv[3], L"positive") == 0;
    const bool wrongServer = wcscmp(argv[3], L"server-denial") == 0;
    if (!positive && !wrongServer && wcscmp(argv[3], L"caller-denial") != 0) return 2;
    PSID sid = nullptr;
    RPC_WSTR address = nullptr;
    RPC_BINDING_HANDLE binding = nullptr;
    RPC_SECURITY_QOS_V3_W qos{};
    unsigned long result = 0;
    RPC_STATUS status = RPC_S_INVALID_ARG;
    if (!ConvertStringSidToSidW(argv[2], &sid)) goto cleanup;
    if (RpcStringBindingComposeW(nullptr,
        reinterpret_cast<RPC_WSTR>(const_cast<wchar_t *>(L"ncalrpc")), nullptr,
        reinterpret_cast<RPC_WSTR>(argv[1]), nullptr, &address) != RPC_S_OK ||
        RpcBindingFromStringBindingW(address, &binding) != RPC_S_OK) goto cleanup;
    qos.Version = RPC_C_SECURITY_QOS_VERSION_3;
    qos.Capabilities = RPC_C_QOS_CAPABILITIES_MUTUAL_AUTH;
    qos.IdentityTracking = RPC_C_QOS_IDENTITY_STATIC;
    qos.ImpersonationType = RPC_C_IMP_LEVEL_IDENTIFY;
    qos.Sid = sid;
    if (RpcBindingSetAuthInfoExW(binding, nullptr, RPC_C_AUTHN_LEVEL_PKT_PRIVACY,
            RPC_C_AUTHN_WINNT, nullptr, RPC_C_AUTHZ_NONE,
            reinterpret_cast<RPC_SECURITY_QOS *>(&qos)) != RPC_S_OK) goto cleanup;
    RpcTryExcept {
        result = Empty(binding);
        status = RPC_S_OK;
    }
    RpcExcept(1) {
        status = RpcExceptionCode();
    }
    RpcEndExcept

cleanup:
    if (binding) RpcBindingFree(&binding);
    if (address) RpcStringFreeW(&address);
    if (sid) LocalFree(sid);
    if (positive && status == RPC_S_OK && result == kAnswer) { line("CLIENT_OK"); return 0; }
    if (wrongServer && (status == RPC_S_SEC_PKG_ERROR || status == RPC_S_ACCESS_DENIED)) {
        line("SERVER_DENIED"); return 0;
    }
    if (!positive && !wrongServer && status == RPC_S_ACCESS_DENIED) {
        line("CLIENT_DENIED"); return 0;
    }
    line("CLIENT_HOLD");
    return 2;
}
