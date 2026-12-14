#ifndef DF_Q03_FILE_HELD_HANDOFF_R2_H
#define DF_Q03_FILE_HELD_HANDOFF_R2_H
#include "q03_file_keeper_once_r1.h"
#include <cstring>

namespace df_q03_file {
// Caller must have already admitted this exact original and retain exclusive
// ownership of the dedicated read handle across STOP. FileId equality is
// a local same-object check, not proof of session origin/control custody.
class held_file_origin_r2 {
    HANDLE handle_ = INVALID_HANDLE_VALUE;
    identity attempt_{}, generation_{};
    FILE_ID_INFO object_{};
    bool armed_ = false;
    bool used_ = false;
public:
    held_file_origin_r2() = default;
    held_file_origin_r2(const held_file_origin_r2&) = delete;
    held_file_origin_r2& operator=(const held_file_origin_r2&) = delete;

    static bool identified(const FILE_ID_INFO& object) noexcept {
        const FILE_ID_128 zero{};
        return object.VolumeSerialNumber != 0 &&
            std::memcmp(&object.FileId, &zero, sizeof(zero)) != 0;
    }
    static bool same(const FILE_ID_INFO& a, const FILE_ID_INFO& b) noexcept {
        return a.VolumeSerialNumber == b.VolumeSerialNumber &&
            std::memcmp(&a.FileId, &b.FileId, sizeof(a.FileId)) == 0;
    }
    static bool sample(HANDLE h, FILE_ID_INFO& object) noexcept {
        DWORD flags{};
        return h && h != INVALID_HANDLE_VALUE && GetFileType(h) == FILE_TYPE_DISK &&
            GetHandleInformation(h, &flags) && !(flags & HANDLE_FLAG_INHERIT) &&
            GetFileInformationByHandleEx(h, FileIdInfo, &object,
                static_cast<DWORD>(sizeof(object))) && identified(object);
    }
    [[nodiscard]] bool pin_admitted_pre_stop(HANDLE admitted,
            const identity& attempt, const identity& generation,
            const FILE_ID_INFO& expected) noexcept {
        if (armed_ || used_ || attempt == identity{} || generation == identity{} ||
            !identified(expected) || !sample(admitted, object_) || !same(expected, object_))
            return false;
        handle_ = admitted;
        attempt_ = attempt;
        generation_ = generation;
        return armed_ = true;
    }

    struct local_handoff {
        keeper_outcome keeper{};
        bool local_same_object = false;
        FILE_ID_INFO object{};
        identity attempt{}, generation{};
        LONGLONG terminal_bytes = 0;
        identity terminal_digest{};
    };

    // Called only after the controller independently binds successful STOP to
    // this attempt/generation and supplies its qualified terminal pin in r.
    // This does not authenticate the STOP record or permit execution.
    [[nodiscard]] local_handoff observe_terminal_once(HANDLE* transferred,
            const request& r, const read_lease& lease, current_authority current,
            void* authority, BYTE* scratch, DWORD capacity) noexcept {
        local_handoff out{};
        if (!armed_ || used_ || !transferred || *transferred != handle_ ||
            lease.original != handle_ || attempt_ != r.attempt ||
            generation_ != r.session_generation || !same(object_, r.expected_original.id) ||
            !current || !scratch || !capacity) return out;
        used_ = true;
        struct gate {
            HANDLE handle;
            FILE_ID_INFO pin;
            current_authority verify;
            void* source;
            unsigned samples = 0;
        } context{handle_, object_, current, authority};
        auto guarded = +[](void* opaque, const request& rr, const read_lease& ll) noexcept {
            auto& s = *static_cast<gate*>(opaque);
            if (s.samples >= 3 || ll.original != s.handle ||
                !s.verify(s.source, rr, ll)) return false;
            FILE_ID_INFO actual{};
            if (!sample(s.handle, actual) || !same(actual, s.pin)) return false;
            ++s.samples;
            return true;
        };
        out.keeper = q03_file_keeper_observe_once_r1(transferred, &r, &lease, guarded,
            &context, scratch, capacity);
        if (context.samples != 3 || !out.keeper.ownership_transferred ||
            !out.keeper.closed || out.keeper.observation != result::local_read_consistent)
            return out;
        out.local_same_object = true;
        out.object = object_;
        out.attempt = attempt_;
        out.generation = generation_;
        out.terminal_bytes = r.expected_original.bytes;
        out.terminal_digest = r.expected_original.digest;
        return out;
    }
};
} // namespace df_q03_file
#endif
