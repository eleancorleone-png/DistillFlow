#include <windows.h>
namespace q02 {
enum class Result { hold, metadata_only };
Result fixture_pair(HANDLE, HANDLE, const FILE_ID_INFO&) noexcept;
}
// Deliberately no file or ETW operations: this probe only exercises the ABI
// null-pair refusal if separately authorized to run. Link does not run it.
int main() {
    FILE_ID_INFO pin{};
    return q02::fixture_pair(nullptr, nullptr, pin) == q02::Result::hold ? 0 : 1;
}
