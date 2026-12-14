#ifndef DF_Q03_FILE_ANCHORED_TERMINAL_READER_R3_H
#define DF_Q03_FILE_ANCHORED_TERMINAL_READER_R3_H
#include "../DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/q03_file_held_handoff_r2.h"

namespace df_q03_file {
// Serialized keeper only. The independently admitted metadata anchor is
// borrowed; caller keeps that original open until this object has settled.
// This adapter cannot establish STOP, grant validity or writer-free history.
class anchored_terminal_reader_r3 {
    HANDLE anchor_ = INVALID_HANDLE_VALUE, reader_ = INVALID_HANDLE_VALUE;
    FILE_ID_INFO pin_{};
    identity attempt_{}, generation_{};
    q03file::pin terminal_{};
    bool attempted_ = false, consumed_ = false;
    static bool regular(HANDLE h, FILE_ID_INFO& id) noexcept {
        FILE_ATTRIBUTE_TAG_INFO a{};
        return held_file_origin_r2::sample(h,id) &&
            GetFileInformationByHandleEx(h,FileAttributeTagInfo,&a,static_cast<DWORD>(sizeof(a))) &&
            !(a.FileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY));
    }
    bool matches(HANDLE h) const noexcept {
        FILE_ID_INFO id{};
        return regular(h,id) && held_file_origin_r2::same(id,pin_);
    }
    bool request_matches(const request& r) const noexcept {
        return attempt_==r.attempt && generation_==r.session_generation &&
            held_file_origin_r2::same(pin_,r.expected_original.id) &&
            r.expected_original.bytes>0 && r.expected_original.digest!=identity{};
    }
    bool close_owned() noexcept {
        if(reader_==INVALID_HANDLE_VALUE) return true;
        const HANDLE h=reader_;
        reader_=INVALID_HANDLE_VALUE; // On unknown: never retry a recycled value.
        return CloseHandle(h)!=FALSE;
    }
public:
    anchored_terminal_reader_r3() = default;
    anchored_terminal_reader_r3(const anchored_terminal_reader_r3&) = delete;
    anchored_terminal_reader_r3& operator=(const anchored_terminal_reader_r3&) = delete;
    ~anchored_terminal_reader_r3() { (void)close_owned(); }

    [[nodiscard]] bool arm(HANDLE admitted_borrowed_anchor, const request& r) noexcept {
        FILE_ID_INFO id{};
        if (anchor_!=INVALID_HANDLE_VALUE || attempted_ || r.attempt==identity{} ||
            r.session_generation==identity{} || !regular(admitted_borrowed_anchor,id) ||
            !held_file_origin_r2::same(id,r.expected_original.id)) return false;
        anchor_=admitted_borrowed_anchor;
        attempt_=r.attempt; generation_=r.session_generation; pin_=id;
        return true;
    }

    using verified_stop_port=bool(*)(void*,const request&) noexcept;
    // Success returns a BORROWED numeric handle only for the qualified lease binder.
    [[nodiscard]] HANDLE open_once_after_stop(const request& r, verified_stop_port stop,
            void* source) noexcept {
        if(anchor_==INVALID_HANDLE_VALUE || attempted_ || !stop || !request_matches(r))
            return INVALID_HANDLE_VALUE;
        attempted_=true;
        if(!stop(source,r) || !matches(anchor_)) return INVALID_HANDLE_VALUE;
        reader_=ReOpenFile(anchor_,GENERIC_READ,FILE_SHARE_READ,FILE_FLAG_OPEN_REPARSE_POINT);
        if(reader_==INVALID_HANDLE_VALUE || !reader_) {
            reader_=INVALID_HANDLE_VALUE;
            return INVALID_HANDLE_VALUE;
        }
        if(reader_==anchor_) { reader_=INVALID_HANDLE_VALUE; return INVALID_HANDLE_VALUE; }
        if(!matches(reader_) || !matches(anchor_)){
            (void)close_owned();
            return INVALID_HANDLE_VALUE;
        }
        terminal_=r.expected_original;
        return reader_;
    }

    [[nodiscard]] held_file_origin_r2::local_handoff observe_once(const request& r,
            const read_lease& lease, current_authority current, void* provider,
            BYTE* scratch, DWORD capacity) noexcept {
        held_file_origin_r2::local_handoff out{};
        if(!attempted_ || consumed_ || reader_==INVALID_HANDLE_VALUE) return out;
        consumed_=true;
        if(!current || !scratch || !capacity || lease.original!=reader_ ||
            !request_matches(r) || terminal_.bytes!=r.expected_original.bytes ||
            terminal_.digest!=r.expected_original.digest || !matches(anchor_) || !matches(reader_)){
            (void)close_owned();
            return out;
        }
        struct phase_check {
            anchored_terminal_reader_r3* self;
            HANDLE reader;
            current_authority verify;
            void* source;
            unsigned count = 0;
        } state{this,reader_,current,provider};
        auto guarded=+[](void* ctx,const request& rr,const read_lease& ll) noexcept {
            auto& phase=*static_cast<phase_check*>(ctx);
            if(phase.count>=3 || ll.original!=phase.reader ||
               !phase.verify(phase.source,rr,ll) || !phase.self->matches(phase.reader) ||
               !phase.self->matches(phase.self->anchor_)) return false;
            ++phase.count;
            return true;
        };
        out.keeper=q03_file_keeper_observe_once_r1(&reader_,&r,&lease,guarded,&state,scratch,capacity);
        if(reader_!=INVALID_HANDLE_VALUE) {
            (void)close_owned();
            return out;
        }
        if(state.count!=3 || !out.keeper.ownership_transferred || !out.keeper.closed ||
           out.keeper.observation!=result::local_read_consistent || !matches(anchor_)) return out;
        out.local_same_object=true; out.object=pin_;
        out.attempt=attempt_; out.generation=generation_;
        out.terminal_bytes=terminal_.bytes; out.terminal_digest=terminal_.digest;
        return out;
    }
};
} // namespace df_q03_file
#endif
