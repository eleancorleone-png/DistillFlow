#pragma once
// In-process, isolated SQLite owner. No caller-supplied sqlite3* or wire
// objects. This owns only a local read projection, NOT q15/q16 custody,
// controller lifetime, a protected release or any of the five sealed ports.
#include "q01_terminal_candidate.hpp"

namespace df::q01::candidate {
struct read_request {
    sqlite3_vfs* parent;
    const char* approved_path;
    // Fixed, already reviewed SELECT in the owner. Never accept user SQL.
    const char* projection;
    std::uint64_t generation;
#ifdef _WIN32
    FILE_ID_INFO expected; // separately pinned, never copied from this open
#endif
};

enum class disposal {
    absent, wrong_owner, reentrant, busy_retained, unresolved_retained,
    local_closed, local_closed_after_hold
};

// The owner supplies one stable local pointer variable, initially null.
// Keep this variable through explicit disposal, including failed acquisition.
// Never destroy the registered VFS or close another party's handle/statement.
// Serialized owner access only; its lock and independent records stay external.
class reader_owner final {
    enum class stage { acquiring, partial, ready, reading, observed, held, closing, unresolved };
    reader_owner** const slot;
    // Identity-only pins, never cast back to a private ABI or dereferenced.
    const void* const original_lease;
    const void* const original_custody;
    const void* const original_controller;
    const std::thread::id thread=std::this_thread::get_id();
    stage status=stage::acquiring;
    read_vfs vfs;
    held_main pin{};
    sqlite3_stmt* row=nullptr;
    bool installed=false, interrupted=false;
    reader_owner(reader_owner** stable,const void* lease,const void* custody,
                 const void* controller) noexcept
        : slot(stable),original_lease(lease),original_custody(custody),
          original_controller(controller) {}
    ~reader_owner()=default; // only after confirmed local disposal

    bool start(const read_request& req) {
        if(!req.projection || !vfs.install(req.parent,req.approved_path,req.generation)) return false;
        installed=true;
        auto*& db=pin.connection;
        pin.owner=thread;
        pin.open_generation=req.generation;
        pin.scope=&vfs;
        pin.named_vfs=sqlite3_vfs_find(read_vfs::label);
        if(!pin.named_vfs || sqlite3_open_v2(req.approved_path,&db,SQLITE_OPEN_READONLY|
                SQLITE_OPEN_FULLMUTEX|SQLITE_OPEN_PRIVATECACHE,read_vfs::label)!=SQLITE_OK ||
           !sqlite3_db_mutex(db) || sqlite3_db_readonly(db,"main")!=1) return false;
        sqlite3_file* main=nullptr;
        if(sqlite3_file_control(db,"main",SQLITE_FCNTL_FILE_POINTER,&main)!=SQLITE_OK ||
           !main) return false;
        pin.main_file=main;
#ifdef _WIN32
        pin.expected=req.expected;
        HANDLE raw=nullptr;
        const auto process=GetCurrentProcess();
        HANDLE duplicate=nullptr;
        if(sqlite3_file_control(db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&raw)!=SQLITE_OK ||
           !DuplicateHandle(process,raw,process,&duplicate,FILE_READ_ATTRIBUTES,FALSE,0))
            return false;
        pin.retained=duplicate;
        if(df_q01_same_open_win32_008(db,pin.named_vfs,duplicate,&pin.expected)!=1) return false;
#endif
        const char* tail=nullptr;
        if(sqlite3_exec(db,"BEGIN",nullptr,nullptr,nullptr)!=SQLITE_OK ||
           sqlite3_prepare_v3(db,req.projection,-1,SQLITE_PREPARE_NO_VTAB,&row,&tail)!=SQLITE_OK ||
           !row || !tail || *tail || sqlite3_bind_parameter_count(row)!=0 ||
           !sqlite3_stmt_readonly(row) || sqlite3_column_count(row)!=5 ||
           sqlite3_step(row)!=SQLITE_ROW) return false;
        pin.read_epoch=vfs.read_epoch();
        return observe_held_main(pin,db,pin.open_generation)!=observation::hold;
    }
    disposal uncertain() noexcept {
        status=stage::unresolved;
        return disposal::unresolved_retained;
    }
public:
    reader_owner(const reader_owner&)=delete;
    reader_owner& operator=(const reader_owner&)=delete;
    template<class Lease,class Controller>
    [[nodiscard]] static bool acquire(reader_owner*& into,const read_request& req,
                                      Lease& lease,Controller* controller) noexcept {
        if(into || !controller || !lease.source.custody) return false;
        auto* value=new(std::nothrow) reader_owner(&into,&lease,lease.source.custody,controller);
        if(!value) return false;
        into=value; // retain even partial acquisition before touching SQLite
        bool ok=false;
        try {ok=value->start(req);} catch(...) {ok=false;}
        ok=ok && !value->interrupted;
        value->status=ok ? stage::ready : stage::partial;
        return ok;
    }

    // One observation, including on ambiguity. The caller supplies its prior
    // independently retained floor, its holder and the same controller.
    // The source borrows row for this call only. It may not finalize it.
    template<class Lease,class Controller,class Source>
    [[nodiscard]] d2::result inspect(Lease& lease,Controller* controller,Source& source,
            const terminal_pin& originals,const d2::binding& binding,
            const principal_type& principal,const d2::sample& prior) noexcept {
        constexpr auto hold=d2::result::hold;
        if(thread!=std::this_thread::get_id() || status!=stage::ready || *slot!=this) return hold;
        status=stage::reading;
        auto* mutex=sqlite3_db_mutex(pin.connection);
        sqlite3_mutex_enter(mutex);
        auto verdict=hold;
        if(!source.row && &lease==original_lease && lease.source.custody==original_custody &&
           controller==original_controller){
            source.row=row;
            verdict=compare_held_terminal(pin,lease,controller,source,originals,binding,principal,prior);
            if(source.row==row) source.row=nullptr;
            else verdict=hold;
            // No second candidate for this projection. SQLITE_BUSY, errors,
            // or an extra (even byte-identical) row can never count as DONE.
            if(verdict!=hold && (interrupted || sqlite3_step(row)!=SQLITE_DONE ||
               observe_held_main(pin,pin.connection,pin.open_generation)==observation::hold))
                verdict=hold;
        }
        const int rc=sqlite3_finalize(row);
        row=nullptr; // finalize consumes the statement even on error
        sqlite3_mutex_leave(mutex);
        if(rc!=SQLITE_OK || interrupted || *slot!=this || lease.source.custody!=original_custody)
            verdict=hold;
        status=verdict==hold ? stage::held : stage::observed;
        return verdict;
    }

    [[nodiscard]] static disposal dispose(reader_owner*& from) noexcept {
        auto* p=from;
        if(!p) return disposal::absent;
        if(p->thread!=std::this_thread::get_id() || p->slot!=&from) return disposal::wrong_owner;
        if(p->status==stage::unresolved) return disposal::unresolved_retained;
        if(p->status==stage::closing || p->status==stage::reading || p->status==stage::acquiring){
            p->interrupted=true;
            return disposal::reentrant;
        }
        bool observed=p->status==stage::observed;
        p->status=stage::closing;
        if(p->row){
            if(sqlite3_finalize(p->row)!=SQLITE_OK) observed=false;
            p->row=nullptr;
        }
        // close() rolls back the read transaction on destruction. Never use
        // close_v2(): its zombie success can outlive this VFS and guard.
        if(p->pin.connection){
            const int rc=sqlite3_close(p->pin.connection);
            if(rc==SQLITE_BUSY){
                p->status=stage::held; // original slot, VFS and duplicate stay
                return disposal::busy_retained; // external owner must drain
            }
            if(rc!=SQLITE_OK) return p->uncertain();
            p->pin.connection=nullptr;
        }
        if(p->vfs.unresolved_close()) return p->uncertain();
#ifdef _WIN32
        if(p->pin.retained && !CloseHandle(p->pin.retained)) return p->uncertain();
        p->pin.retained=nullptr;
#endif
        if(p->installed && !p->vfs.uninstall()) return p->uncertain();
        observed=observed && !p->interrupted && p->vfs.fixture_closed();
        from=nullptr;
        delete p;
        return observed ? disposal::local_closed : disposal::local_closed_after_hold;
    }
};
} // namespace df::q01::candidate
