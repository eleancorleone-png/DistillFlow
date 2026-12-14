#include <windows.h>
#include <winsvc.h>
#include <cstdio>
#include <cwchar>
#pragma comment(lib, "Advapi32.lib")

namespace {
wchar_t serviceName[] = L"DistillFlowW07FileBroker";
constexpr DWORD missingPorts = 7301;
volatile LONG result = ERROR_SERVICE_NOT_ACTIVE;

DWORD WINAPI onControl(DWORD op, DWORD, LPVOID, LPVOID) noexcept {
    return op == SERVICE_CONTROL_INTERROGATE ? NO_ERROR : ERROR_CALL_NOT_IMPLEMENTED;
}

void WINAPI serviceMain(DWORD count, LPWSTR* args) noexcept {
    const auto h = RegisterServiceCtrlHandlerExW(serviceName, onControl, nullptr);
    if (!h) {
        InterlockedExchange(&result, static_cast<LONG>(GetLastError()));
        return;
    }
    SERVICE_STATUS s{};
    s.dwServiceType = SERVICE_WIN32_OWN_PROCESS;
    s.dwCurrentState = SERVICE_START_PENDING;
    s.dwCheckPoint = 1;
    s.dwWaitHint = 2000;
    DWORD err = ERROR_SERVICE_SPECIFIC_ERROR;
    if (!SetServiceStatus(h, &s)) {
        err = GetLastError();
        if (!err) err = ERROR_GEN_FAILURE;
    } else if (count != 1 || !args || !args[0] || std::wcscmp(args[0], serviceName) != 0) {
        err = ERROR_INVALID_PARAMETER;
    }
    // No provider set linked. Never signal RUNNING or invoke a controller here.
    s.dwCurrentState = SERVICE_STOPPED;
    s.dwCheckPoint = s.dwWaitHint = 0;
    s.dwWin32ExitCode = err;
    s.dwServiceSpecificExitCode = err == ERROR_SERVICE_SPECIFIC_ERROR ? missingPorts : 0;
    InterlockedExchange(&result, static_cast<LONG>(err));
    (void)SetServiceStatus(h, &s); // only terminal report; do not reuse h
}
}

int wmain(int argc, wchar_t** argv) {
    if (argc != 2) return ERROR_INVALID_PARAMETER;
    if (std::wcscmp(argv[1], L"--describe") == 0) {
        if (std::puts(R"({"service":"DistillFlowW07FileBroker","scope":"build_only","ready":false,"capture":false,"authority":"UNBOUND","custody":"UNBOUND","reader":"UNBOUND","exclusive_routing":false,"service_error":7301})") < 0 || std::fflush(stdout) != 0) return ERROR_WRITE_FAULT;
        return 0;
    }
    if (std::wcscmp(argv[1], L"--service") != 0) return ERROR_INVALID_PARAMETER;
    SERVICE_TABLE_ENTRYW table[] = {{serviceName, serviceMain}, {nullptr, nullptr}};
    if (!StartServiceCtrlDispatcherW(table)) return static_cast<int>(GetLastError());
    return static_cast<int>(InterlockedCompareExchange(&result, 0, 0));
}
