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

// Local five-column projection already used by the terminal comparator;
// NOT a product table schema. The caller must keep all referenced names and
// preverified original byte ranges immutable and alive through disposal.
struct terminal_selection {
    terminal_pin originals;
    d2::binding binding;
    principal_type principal;
    // Local, reviewed selection only. Not a D1/D2 field or a new wire ABI.
    reader_parent required_parent=reader_parent::platform;
};

enum class disposal {
    absent, wrong_owner, reentrant, busy_retained, unresolved_retained,
    local_closed, local_closed_after_hold, drain_only
};

struct local_closure {
    disposal resources;
    d2::result through_close; // local context comparison, never a release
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
    const void* original_source=nullptr;
    d2::sample observed_end{};
    bool selected=false;
    terminal_selection selection{};
    bool installed=false, interrupted=false;
    reader_owner(reader_owner** stable,const void* lease,const void* custody,
                 const void* controller) noexcept
        : slot(stable),original_lease(lease),original_custody(custody),
          original_controller(controller) {}
    ~reader_owner()=default; // only after confirmed local disposal

    bool prepare_selected() noexcept {
        const auto& source=selection.originals;
        const auto& c=source.columns;
        if(!source.table || !*source.table ||
           !detail::named(source.vfs_name,read_vfs::label)) return false;
        for(std::size_t i=0;i<c.size();++i){
            if(!c[i] || !*c[i]) return false;
            for(std::size_t j=0;j<i;++j) if(!sqlite3_stricmp(c[i],c[j])) return false;
        }
        // SQLite %w escapes embedded identifier quotes. Only identifiers
        // come from the map. No caller SQL, substitute values or row id.
        // Keep the second row: even identical duplicate evidence is ambiguous.
        char* sql=sqlite3_mprintf(
            R"(SELECT t."%w",t."%w",t."%w",t."%w",t."%w" FROM main."%w" AS t )"
            R"(WHERE t."%w"=?1 AND t."%w"=?2 AND t."%w"=?3 LIMIT 2)",
            c[0],c[1],c[2],c[3],c[4],source.table,c[0],c[1],c[2]);
        if(!sql) return false;
        const char* tail=nullptr;
        const bool ok=sqlite3_prepare_v3(pin.connection,sql,-1,SQLITE_PREPARE_NO_VTAB,
                                         &row,&tail)==SQLITE_OK && row && tail && !*tail;
        sqlite3_free(sql);
        if(!ok || sqlite3_bind_parameter_count(row)!=3) return false;
        const auto bind=[&](int index,const auto& value){
            return sqlite3_bind_blob64(row,index,std::data(value),std::size(value),
                                       SQLITE_TRANSIENT)==SQLITE_OK;
        };
        const auto be=detail::generation_bytes(selection.binding.frozen.generation);
        return bind(1,selection.principal.attempt) &&
               bind(2,selection.principal.keyset_id) && bind(3,be);
    }

    bool start(const read_request& req,const terminal_selection* target) {
        if(target){
            // Reject incomplete selector fields before even registering the
            // reader. These vetoes never substitute for independent enrollment
            // or the full same-open D2 check during observation and closure.
            const auto has_bytes=[](const auto& bytes){
                for(auto b:bytes) if(b) return true;
                return false;
            };
            const auto& e=target->principal;
            if(req.projection || req.generation!=target->binding.open_generation ||
               !d2::matches(target->binding,target->binding) || e.mode!=2 ||
               !has_bytes(e.attempt) || !has_bytes(e.keyset_id) ||
               target->binding.frozen.until_tick>e.until) return false;
            selection=*target;
            selected=true;
        }else if(!req.projection) return false;
        if(!vfs.install(req.parent,req.approved_path,req.generation,
                        selected ? selection.required_parent : reader_parent::platform)) return false;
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
        if(sqlite3_exec(db,"BEGIN",nullptr,nullptr,nullptr)!=SQLITE_OK) return false;
        if(selected){
            if(!prepare_selected()) return false;
        }else{
            const char* tail=nullptr;
            if(sqlite3_prepare_v3(db,req.projection,-1,SQLITE_PREPARE_NO_VTAB,&row,&tail)!=SQLITE_OK ||
               !row || !tail || *tail || sqlite3_bind_parameter_count(row)!=0) return false;
        }
        if(!sqlite3_stmt_readonly(row) || sqlite3_column_count(row)!=5 ||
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
        return open_local(into,req,lease,controller,nullptr); // diagnostic SQL only
    }
    template<class Lease,class Controller>
    [[nodiscard]] static bool acquire_selected(reader_owner*& into,const read_request& req,
            Lease& lease,Controller* controller,const terminal_selection& target) noexcept {
        return open_local(into,req,lease,controller,&target);
    }
private:
    template<class Lease,class Controller>
    static bool open_local(reader_owner*& into,const read_request& req,Lease& lease,
                           Controller* controller,const terminal_selection* target) noexcept {
        if(into || !controller || !lease.source.custody) return false;
        auto* value=new(std::nothrow) reader_owner(&into,&lease,lease.source.custody,controller);
        if(!value) return false;
        into=value; // retain even partial acquisition before touching SQLite
        bool ok=false;
        try {ok=value->start(req,target);} catch(...) {ok=false;}
        ok=ok && !value->interrupted;
        value->status=ok ? stage::ready : stage::partial;
        return ok;
    }

public:
    // One observation, including on ambiguity. The caller supplies its prior
    // independently retained floor, its holder and the same controller.
    // The source borrows row for this call only. It may not finalize it.
    template<class Lease,class Controller,class Source>
    [[nodiscard]] d2::result inspect(Lease& lease,Controller* controller,Source& source,
            const terminal_pin& originals,const d2::binding& binding,
            const principal_type& principal,const d2::sample& prior) noexcept {
        if(selected) return d2::result::hold; // never switch to diagnostic SQL
        return inspect_row(lease,controller,source,originals,binding,principal,prior);
    }
    template<class Lease,class Controller,class Source>
    [[nodiscard]] d2::result inspect_selected(Lease& lease,Controller* controller,Source& source,
                                              const d2::sample& prior) noexcept {
        if(!selected) return d2::result::hold;
        return inspect_row(lease,controller,source,selection.originals,selection.binding,
                           selection.principal,prior);
    }
private:
    template<class Lease,class Controller,class Source>
    d2::result inspect_row(Lease& lease,Controller* controller,Source& source,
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
            original_source=&source;
            source.row=row;
            verdict=compare_held_terminal(pin,lease,controller,source,originals,binding,
                                          principal,prior,&observed_end);
            if(source.row==row) source.row=nullptr;
            else verdict=hold;
            // No second candidate for this projection. SQLITE_BUSY, errors,
            // or an extra (even byte-identical) row can never count as DONE.
            if(verdict!=hold && (interrupted || *slot!=this ||
               sqlite3_is_interrupted(pin.connection) || sqlite3_step(row)!=SQLITE_DONE ||
               observe_held_main(pin,pin.connection,pin.open_generation)==observation::hold))
                verdict=hold;
        }
        const int rc=sqlite3_finalize(row);
        row=nullptr; // finalize consumes the statement even on error
        sqlite3_mutex_leave(mutex);
        if(rc!=SQLITE_OK || interrupted || *slot!=this || lease.source.custody!=original_custody)
            verdict=hold;
        // A sampling failure can clear the stable caller variable, including
        // during finalize. Keep the original owner reachable for drain only;
        // never overwrite a replacement or turn a lost position into success.
        if(!*slot) *slot=this;
        status=verdict==hold ? stage::held : stage::observed;
        return verdict;
    }

public:
    // Final local consistency check. The exact holder, source and controller
    // must remain alive and serialized through return. The source supplies
    // fresh cuts with no row borrowed. The DB object/epoch can be checked
    // only before SQLite closes it, never by reopening after disposal.
    // A failed check still drains our own resources. BUSY admits only
    // explicit dispose() after the borrower drains; never repeat the read.
    template<class Lease,class Controller,class Source>
    [[nodiscard]] static local_closure finish_local(reader_owner*& from,Lease& lease,
                                                    Controller* controller,Source& source) noexcept {
        constexpr auto hold=d2::result::hold;
        auto* p=from;
        if(!p) return {disposal::absent,hold};
        if(p->thread!=std::this_thread::get_id() || p->slot!=&from)
            return {disposal::wrong_owner,hold};
        if(p->status==stage::unresolved) return {disposal::unresolved_retained,hold};
        if(p->status==stage::closing || p->status==stage::reading || p->status==stage::acquiring){
            p->interrupted=true;
            return {disposal::reentrant,hold};
        }
        if(p->status!=stage::observed) return {disposal::drain_only,hold};
        if(p->original_source!=&source || p->original_lease!=&lease ||
           p->original_controller!=controller){
            p->status=stage::held;
            return {disposal::wrong_owner,hold};
        }
        p->status=stage::closing;
        const auto* custody=p->original_custody;
        const auto same_holder=[&]{
            return !source.row && source.lease==&lease && source.controller==controller &&
                   lease.source.custody==custody;
        };
        const auto continuous=[&]{
            return from==p && !p->interrupted && same_holder() &&
                   !sqlite3_is_interrupted(p->pin.connection) &&
                   observe_held_main(p->pin,p->pin.connection,p->pin.open_generation)!=observation::hold;
        };
        auto result=hold;
        auto* mutex=sqlite3_db_mutex(p->pin.connection);
        sqlite3_mutex_enter(mutex);
        if(continuous()){
            const auto& floor=p->observed_end;
            const auto before=detail::sample_or_hold(source);
            if(continuous() && d2::compare_held_window(floor.held,floor.principal,floor,before,before)
                    ==d2::result::consistent_only){
                const auto after=detail::sample_or_hold(source);
                if(continuous())
                    result=d2::compare_held_window(floor.held,floor.principal,floor,before,after);
            }
        }
        sqlite3_mutex_leave(mutex);
        p->status=result==hold ? stage::held : stage::observed;
        if(from!=p){
            // A cleared local slot cannot strand its live transaction.
            if(!from) from=p;
            p->status=stage::held;
            return {disposal::wrong_owner,hold};
        }
        const auto outcome=dispose(from); // may delete p
        if(outcome!=disposal::local_closed || !same_holder()) result=hold;
        return {outcome,result};
    }

    // One local terminal read for an already authorized caller. No SQL
    // override, fallback query, dispatch, historical replay or release.
    // The caller owns the stable slot through return AND any BUSY drain.
    // The external consumption cut is an input, not a claim of authority.
    // Do not expose an intermediate match before the same-open close cuts.
    template<class Lease,class Controller,class Source>
    [[nodiscard]] static local_closure read_selected_local(
            reader_owner*& into,const read_request& req,Lease& lease,
            Controller* controller,Source& source,const terminal_selection& target,
            const d2::sample& prior) noexcept {
        constexpr auto hold=d2::result::hold;
        // Never drain or read an old attempt on behalf of a new request.
        if(into) return {disposal::drain_only,hold};
        if(!controller || !lease.source.custody || source.row ||
           source.controller!=controller || source.lease!=&lease || req.projection ||
           // Veto only: compare the retained cut against itself. This is
           // neither a fresh sample nor evidence of continuity across opens.
           d2::compare_held_window(target.binding,target.principal,prior,prior,prior)
               !=d2::result::consistent_only) return {disposal::absent,hold};
        const auto floor=prior;
        if(!acquire_selected(into,req,lease,controller,target))
            return {dispose(into),hold}; // includes partial registration/open
        auto* const original=into;
        const auto observed=original->inspect_selected(lease,controller,source,floor);
        if(into!=original) return {disposal::wrong_owner,hold};
        if(observed==hold) return {dispose(into),hold};
        const auto closed=finish_local(into,lease,controller,source);
        // A final cut can clear the stable slot. finish_local then restores
        // this *same* owner in held state; never dispose a replacement.
        if(closed.resources==disposal::wrong_owner && into==original &&
           original->status==stage::held) return {dispose(into),hold};
        return closed;
    }

    // Plain disposal reports ONLY resource state, never a D2 closure.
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
            if(from!=p){
                observed=false; // e.g. a CLOSE hook cleared the caller's variable
                if(!from) from=p;
            }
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
        if(from==p) from=nullptr; // never overwrite a replacement owner
        delete p;
        return observed ? disposal::local_closed : disposal::local_closed_after_hold;
    }
};
} // namespace df::q01::candidate
