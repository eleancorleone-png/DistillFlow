// No private ABI layouts. Opaque names suffice to check the original D1
// signatures. d1_contract.inc is the pinned declaration/comparison prefix,
// not a second copy of provider.cpp or an implementation of its five ports.
#include "sqlite_same_open.hpp"
#include <cstddef>
namespace q18 {struct lease; struct enrollment;}
struct q01cc_signed_plan;
struct q01_controller;
using std::size_t;
#include "d1_contract.inc"
#include "q01_candidate_factory.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <tuple>

// Give only the isolated D2 comparison its required named fields. This
// test projection intentionally has a separate type/namespace, not the
// private global q18::enrollment or a proposed binary representation.
namespace fixture {
struct projection {
    std::array<unsigned char,16> attempt{};
    std::array<unsigned char,1> boot{},plan{},policy{},observer_image{},observer_sid{},observer_point{};
    std::array<unsigned char,32> keyset_id{};
    std::uint64_t until{};
    int mode{};
    auto fields() const noexcept {
        return std::tie(attempt,boot,plan,policy,observer_image,observer_sid,observer_point,
                        keyset_id,until,mode);
    }
};
bool exact(const projection& a, const projection& b) noexcept {return a.fields()==b.fields();}
}
namespace q01_commissioned::d2 {
namespace q18 {using enrollment=fixture::projection;}
template<class T> bool nonzero(const T& bytes) noexcept {
    return std::any_of(bytes.begin(),bytes.end(),[](unsigned char b){return b!=0;});
}
}
#include "read_window.inc"
#include "q01_terminal_candidate.hpp"
#include "q01_reader_owner.hpp"

namespace {
using namespace df::q01;
using namespace df::q01::candidate;
// Structurally exercises the source.custody relation only; these test
// objects are deliberately NOT q18::lease, q16::source or q15_protected.
struct fixture_holder {};
struct fixture_lease {struct {const fixture_holder* custody;} source;};
using factory=held_factory<fixture_lease>;
static_assert(!std::is_copy_constructible_v<factory> && !std::is_move_constructible_v<factory>);
struct statement {
    sqlite3_stmt* value=nullptr;
    ~statement(){if(value) sqlite3_finalize(value);}
    bool prepare(sqlite3* db, const char* sql){
        return sqlite3_prepare_v2(db,sql,-1,&value,nullptr)==SQLITE_OK;
    }
    bool close(){
        auto* old=value; value=nullptr;
        return sqlite3_finalize(old)==SQLITE_OK;
    }
};
}

int test_terminal(const df::q01::held_main&);
int test_factory(const df::q01::held_main& held, sqlite3* peer) {
    auto* db=held.connection;
    const auto generation=held.open_generation;
    fixture_holder first{},second{};
    fixture_lease owner{{&first}}, other{{&first}}, empty{{nullptr}};
    const d1::stamp stamp{{1},{2},{3},{4},{5},{6},7,8,100,200};
    statement query,alternate,unused_write;
    constexpr auto sql="SELECT tag FROM main.probe UNION ALL SELECT tag FROM main.probe";
    if(!query.prepare(db,sql) || !alternate.prepare(db,sql) ||
       !unused_write.prepare(db,"UPDATE main.probe SET tag=0")) return 20;
    auto* row=query.value;
    if(factory::bind(owner,held,stamp,row).status()!=phase::partial_hold ||
       factory::bind(owner,held,stamp,unused_write.value).status()!=phase::partial_hold) return 21;
    if(sqlite3_step(row)!=SQLITE_ROW || sqlite3_step(alternate.value)!=SQLITE_ROW) return 22;
    {
        auto partial=factory::bind(empty,held,stamp,row);
        empty.source.custody=&first;
        if(partial.before(empty,stamp,row,generation)!=phase::partial_hold ||
           factory::bind(owner,held,d1::stamp{},row).status()!=phase::partial_hold) return 23;
        auto wrong=held;
        wrong.connection=peer;
        if(factory::bind(owner,wrong,stamp,row).status()!=phase::partial_hold) return 24;
        auto inspect=factory::bind(owner,held,stamp,row);
        if(inspect.status()!=phase::borrowed ||
           inspect.before(owner,stamp,row,generation)!=phase::reading ||
           sqlite3_column_int(row,0)!=17 ||
           inspect.after(owner,stamp,row,generation)!=phase::observed_only) return 25;
        if(inspect.before(owner,stamp,row,generation)!=phase::unresolved) return 26;
        auto drift=factory::bind(owner,held,stamp,row);
        if(drift.before(owner,stamp,row,generation)!=phase::reading) return 27;
        owner.source.custody=&second;
        if(drift.after(owner,stamp,row,generation)!=phase::unresolved) return 28;
        owner.source.custody=&first;
        if(drift.after(owner,stamp,row,generation)!=phase::unresolved) return 29;
        auto stale=stamp;
        ++stale.fence;
        if(factory::bind(owner,held,stamp,row).before(other,stamp,row,generation)!=phase::unresolved ||
           factory::bind(owner,held,stamp,row).before(owner,stale,row,generation)!=phase::unresolved ||
           factory::bind(owner,held,stamp,row).before(owner,stamp,row,generation+1)!=phase::unresolved ||
           factory::bind(owner,held,stamp,row).before(owner,stamp,alternate.value,generation)!=phase::unresolved ||
           factory::bind(owner,held,stamp,row).after(owner,stamp,row,generation)!=phase::unresolved)
            return 30;
        auto replay=factory::bind(owner,held,stamp,row);
        if(replay.before(owner,stamp,row,generation)!=phase::reading ||
           sqlite3_reset(row)!=SQLITE_OK || sqlite3_step(row)!=SQLITE_ROW ||
           sqlite3_column_int(row,0)!=17 ||
           replay.after(owner,stamp,row,generation)!=phase::unresolved) return 31;
        auto next_row=factory::bind(owner,held,stamp,row);
        if(next_row.before(owner,stamp,row,generation)!=phase::reading ||
           sqlite3_step(row)!=SQLITE_ROW || sqlite3_column_int(row,0)!=17 ||
           next_row.after(owner,stamp,row,generation)!=phase::unresolved) return 33;
    } // all borrowed candidate views have ended; only the owner finalizes
    if(!query.close() || !alternate.close() || !unused_write.close()) return 32;
    return test_terminal(held);
}

namespace {
#include "terminal_fixture.inc"
constexpr unsigned char attempt[16]={'A'},keyset[32]={'K'},generation_be[8]={0,0,0,0,0,0,0,7};
constexpr auto sql_read="SELECT attempt,keyset,generation,terminal,ack FROM main.terminal_fixture WHERE id=1";
struct controller_token {};
struct db_lock {
    sqlite3_mutex* mutex;
    explicit db_lock(sqlite3_mutex* m) : mutex(m) {sqlite3_mutex_enter(mutex);}
    ~db_lock(){sqlite3_mutex_leave(mutex);}
};
// Each cut samples frequency, tick and counter while the test holder retains
// the lock. All ledger/principal and other identity fields remain fixtures.
bool sample_clock(d2::sample& value) noexcept {
#ifdef _WIN32
    LARGE_INTEGER rate{},counter{};
    value.tick=GetTickCount64();
    if(!QueryPerformanceFrequency(&rate) || !QueryPerformanceCounter(&counter)) return false;
    value.qpc=counter.QuadPart;
    value.held.frequency=rate.QuadPart;
#else
    using namespace std::chrono;
    const auto t=steady_clock::now().time_since_epoch();
    value.tick=static_cast<std::uint64_t>(duration_cast<milliseconds>(t).count());
    value.qpc=duration_cast<nanoseconds>(t).count();
    value.held.frequency=1000000000;
#endif
    return value.tick!=0 && value.qpc>0 && value.held.frequency>0;
}
enum class fault {none, controller_changed, floor_revoked, after_revoked, principal_changed,
                  expired, vfs_changed, statement_restart, generation_changed};
struct source_fixture {
    fixture_lease* lease;
    controller_token* controller;
    sqlite3_stmt* row;
    const d2::sample& prior;
    fault inject;
    int reads=0;
    d2::sample sample_locked() noexcept {
        auto current=prior;
        if(!sample_clock(current)) return {};
        if(++reads==2) switch(inject) {
            case fault::controller_changed: controller=nullptr; break;
            case fault::after_revoked: current.status=d2::sample::ledger_state::revoked; break;
            case fault::principal_changed: ++current.principal.attempt[0]; break;
            case fault::expired: current.tick=current.held.frozen.until_tick; break;
            case fault::vfs_changed: ++current.held.vfs_object[0]; break;
            case fault::generation_changed: ++current.held.open_generation; break;
            case fault::statement_restart:
                if(sqlite3_reset(row)!=SQLITE_OK || sqlite3_step(row)!=SQLITE_ROW) return {};
                break;
            default: break;
        }
        return current;
    }
};
} // namespace

int seed_terminal(sqlite3* db) {
    // Synthetic table only. The second row stores byte-identical ACK as
    // TEXT, exposing any accidental SQLite coercion at the native seam.
    if(sqlite3_exec(db,"CREATE TABLE terminal_fixture(id INTEGER PRIMARY KEY,attempt,keyset,"
                       "generation,terminal,ack)",nullptr,nullptr,nullptr)!=SQLITE_OK) return 1;
    statement insert;
    auto bind=[&](int n,const auto& bytes){
        return sqlite3_bind_blob(insert.value,n,bytes,static_cast<int>(sizeof bytes),SQLITE_STATIC)==SQLITE_OK;
    };
    if(!insert.prepare(db,"INSERT INTO terminal_fixture VALUES(1,?,?,?,?,?)") ||
       !bind(1,attempt) || !bind(2,keyset) || !bind(3,generation_be) ||
       !bind(4,raw_terminal) || !bind(5,raw_ack) || sqlite3_step(insert.value)!=SQLITE_DONE ||
       !insert.close()) return 1;
    return sqlite3_exec(db,
        "INSERT INTO terminal_fixture SELECT 2,attempt,keyset,generation,terminal,CAST(ack AS TEXT)"
        " FROM terminal_fixture WHERE id=1;"
        // More than one attempt, keyset and generation coexist. No
        // product table or serialized evidence is implied by this fixture.
        "CREATE TABLE picked AS SELECT attempt,keyset,generation,terminal,ack"
        " FROM terminal_fixture WHERE id=1;"
        "INSERT INTO picked SELECT zeroblob(16),keyset,generation,terminal,ack FROM terminal_fixture WHERE id=1;"
        "INSERT INTO picked SELECT attempt,zeroblob(32),generation,terminal,ack FROM terminal_fixture WHERE id=1;"
        "INSERT INTO picked SELECT attempt,keyset,x'8000000000000102',terminal,ack"
        " FROM terminal_fixture WHERE id=1;"
        "CREATE TABLE duplicate_pick AS SELECT * FROM picked UNION ALL SELECT * FROM picked;"
        "CREATE TEMP TABLE terminal_fixture AS SELECT * FROM main.terminal_fixture WHERE id=1;",
        nullptr,nullptr,nullptr)!=SQLITE_OK;
}

namespace {
bool make_floor(d2::sample& floor,std::uint64_t generation){
    if(!sample_clock(floor) || floor.held.frequency>(INT64_MAX-floor.qpc)/60 ||
       floor.tick>UINT64_MAX-60000) return false;
    floor.held={{ {1},{2},{3},{4},{5},{6},7,8,floor.tick+60000,
                   static_cast<std::uint64_t>(floor.qpc+60*floor.held.frequency)},
                {9},{10},{11},{12},{13},{14},{15},generation,floor.held.frequency};
    auto& principal=floor.principal;
    principal.mode=2;
    principal.until=floor.held.frozen.until_tick;
    principal.attempt[0]=attempt[0]; principal.keyset_id[0]=keyset[0];
    principal.boot[0]=1; principal.plan[0]=2; principal.policy[0]=3;
    principal.observer_image[0]=4; principal.observer_sid[0]=5; principal.observer_point[0]=4;
    floor.status=d2::sample::ledger_state::consumed_here;
    return true;
}
terminal_pin terminal_bytes(const char* vfs_name){
    terminal_pin originals{vfs_name,"terminal_fixture",
        {"attempt","keyset","generation","terminal","ack"},{},
        {raw_terminal,sizeof raw_terminal},{raw_ack,sizeof raw_ack}};
    std::copy(std::begin(raw_nonce),std::end(raw_nonce),originals.nonce.begin());
    return originals;
}
}
int test_terminal(const df::q01::held_main& held) {
    auto* mutex=sqlite3_db_mutex(held.connection);
    if(!mutex || !sqlite3_compileoption_used("ENABLE_COLUMN_METADATA")) return 35;
    db_lock guard(mutex); // SQLite connection lock, NOT a commissioned store lock
    d2::sample floor{};
    if(!make_floor(floor,held.open_generation)) return 36;
    auto& principal=floor.principal;
    const auto originals=terminal_bytes(held.named_vfs->zName);
    fixture_holder first{};
    fixture_lease lease{{&first}};
    controller_token controller{};
    using result=d2::result;
    const auto check=[&](const char* sql,const terminal_pin& expected, fault inject,
                         int reads,result wanted=result::hold) {
        statement query;
        if(!query.prepare(held.connection,sql) || sqlite3_step(query.value)!=SQLITE_ROW) return false;
        auto prior=floor;
        if(inject==fault::floor_revoked) prior.status=d2::sample::ledger_state::revoked;
        source_fixture source{&lease,&controller,query.value,floor,inject};
        const auto observed=compare_held_terminal(held,lease,&controller,source,
                                                  expected,floor.held,principal,prior);
        return query.close() && observed==wanted && source.reads==reads;
    };
    if(!check(sql_read,originals,fault::none,2,result::consistent_only)) return 37;
    if(!check("SELECT attempt,keyset,generation,terminal,ack FROM main.terminal_fixture WHERE id=2",
              originals,fault::none,2) ||
       !check("SELECT attempt,keyset,generation,terminal,CAST(ack AS BLOB) AS ack "
              "FROM main.terminal_fixture WHERE id=1", originals,fault::none,2) ||
       !check("SELECT attempt,keyset,generation,terminal,ack FROM temp.terminal_fixture",
              originals,fault::none,2)) return 38;
    if(!check(sql_read,originals,fault::floor_revoked,1)) return 39;
    for(auto f:{fault::after_revoked,fault::principal_changed,fault::controller_changed,
                fault::expired,fault::vfs_changed,fault::statement_restart,fault::generation_changed})
        if(!check(sql_read,originals,f,2)) return 40;
    auto wrong=originals;
    wrong.vfs_name="q01-unregistered";
    if(!check(sql_read,wrong,fault::none,0)) return 41;
    unsigned char ack[sizeof raw_ack]{};
    std::copy(std::begin(raw_ack),std::end(raw_ack),ack);
    ++ack[sizeof raw_ack-1];
    wrong=originals;
    wrong.sender_ack={ack,sizeof ack};
    if(!check(sql_read,wrong,fault::none,2)) return 42;
    wrong=originals;
    ++wrong.nonce[0];
    if(!check(sql_read,wrong,fault::none,2)) return 43;
    unsigned char altered[sizeof raw_terminal]{};
    std::copy(std::begin(raw_terminal),std::end(raw_terminal),altered);
    ++altered[sizeof raw_terminal-1];
    wrong=originals;
    wrong.terminal={altered,sizeof altered};
    if(!check(sql_read,wrong,fault::none,2)) return 44;
    // Individually valid, internally consistent D2 windows for another
    // principal/generation still cannot consume this row as a match.
    ++principal.keyset_id[0];
    if(!check(sql_read,originals,fault::none,2)) return 45;
    --principal.keyset_id[0];
    ++principal.attempt[0];
    if(!check(sql_read,originals,fault::none,2)) return 46;
    --principal.attempt[0];
    ++floor.held.frozen.generation;
    if(!check(sql_read,originals,fault::none,2)) return 47;
    return 0;
}

namespace {
enum class action {normal, outstanding, reenter, custody_swap, final_clock, final_revoked,
                   final_epoch, final_reenter, close_hook, close_slot, lost_slot,
                   throw_inspect, throw_finish, cancel_query, lost_close};
struct caller_source : source_fixture {
    reader_owner** stable;
    action mode;
    statement& outside;
    disposal nested=disposal::absent;
    sqlite3* db=nullptr;
    static int during_close(unsigned type,void* arg,void*,void*) noexcept {
        auto* src=static_cast<caller_source*>(arg);
        if(type==SQLITE_TRACE_CLOSE){
            if(src->mode==action::close_slot) *src->stable=nullptr;
            else src->controller=nullptr;
        }
        return 0;
    }
    d2::sample sample_locked() {
        if(reads==0){
            db=sqlite3_db_handle(row);
            if((mode==action::close_hook || mode==action::close_slot) &&
               sqlite3_trace_v2(db,SQLITE_TRACE_CLOSE,during_close,this)!=SQLITE_OK) return {};
            if(mode==action::reenter) nested=reader_owner::dispose(*stable);
            if(mode==action::outstanding &&
               !outside.prepare(sqlite3_db_handle(row),"SELECT tag FROM main.probe")) return {};
        }
        auto next=source_fixture::sample_locked();
        if((mode==action::lost_slot && reads==2) ||
           (mode==action::lost_close && reads==3)) *stable=nullptr;
        if((mode==action::throw_inspect && reads==2) ||
           (mode==action::throw_finish && reads==3)) throw mode;
        if(mode==action::cancel_query && reads==2) sqlite3_interrupt(db);
        if(mode==action::final_clock){
            // Cut 3 is newer than the original floor but older than cut 2.
            next.qpc=prior.qpc+(reads==3 ? 1 : reads);
        }
        if(reads==3){
            if(mode==action::final_reenter) nested=reader_owner::dispose(*stable);
            if(mode==action::final_epoch &&
                sqlite3_exec(db,"ROLLBACK; BEGIN; SELECT tag FROM main.probe",
                             nullptr,nullptr,nullptr)!=SQLITE_OK) return {};
        }
        if(mode==action::final_revoked && reads==4)
            next.status=d2::sample::ledger_state::revoked;
        return next;
    }
};
}

int test_reader_owner(){
    read_request req{};
    req.approved_path="q01-disposable/probe.db";
    req.generation=20;
    req.projection=sql_read;
#ifdef _WIN32
    req.parent=sqlite3_vfs_find("win32");
    // Closed fixture metadata only, not an independent commissioning pin.
    auto h=CreateFileW(L"q01-disposable\\probe.db",FILE_READ_ATTRIBUTES,
                       FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,
                       OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(h==INVALID_HANDLE_VALUE) return 70;
    const auto ok=GetFileInformationByHandleEx(h,FileIdInfo,&req.expected,sizeof(req.expected));
    if(!CloseHandle(h) || !ok) return 71;
#else
    req.parent=sqlite3_vfs_find("unix");
#endif
    auto* default_vfs=sqlite3_vfs_find(nullptr);
    fixture_holder first{},alternate{};
    fixture_lease lease{{&first}};
    controller_token controller{};
    reader_owner* slot=nullptr;
    const auto drain_partial=[&](read_request invalid){
        return !reader_owner::acquire(slot,invalid,lease,&controller) && slot &&
               reader_owner::dispose(slot)==disposal::local_closed_after_hold &&
               !slot && !sqlite3_vfs_find(read_vfs::label);
    };
    auto bad=req;
    bad.projection="SELECT missing FROM main.probe";
    if(!drain_partial(bad)) return 72;
    bad.projection="SELECT attempt,keyset,generation,terminal,ack FROM main.terminal_fixture WHERE id=0";
    if(!drain_partial(bad)) return 73;
#ifdef _WIN32
    bad=req;
    bad.expected.FileId.Identifier[0]^=1;
    if(!drain_partial(bad)) return 74;
#endif
    const auto originals=terminal_bytes(read_vfs::label);
    using result=d2::result;
    const auto check=[&](const char* sql,action mode,fault inject,result expected){
        ++req.generation;
        req.projection=sql;
        if(!reader_owner::acquire(slot,req,lease,&controller) || !slot || reader_owner::acquire(slot,req,lease,&controller)) return false;
        const auto* identity=slot;
        auto* vfs=sqlite3_vfs_find(read_vfs::label);
        auto* alias=slot;
        if(!vfs || reader_owner::dispose(alias)!=disposal::wrong_owner || alias!=identity) return false;
        disposal moved=disposal::absent;
        std::thread worker([&]{moved=reader_owner::dispose(slot);});
        worker.join();
        if(moved!=disposal::wrong_owner || slot!=identity) return false;
        d2::sample prior{};
        if(!make_floor(prior,req.generation)) return false;
        statement outside;
        caller_source source{{&lease,&controller,nullptr,prior,inject},&slot,mode,outside};
        const auto inspect=[&]{
            return slot->inspect(lease,&controller,source,originals,prior.held,prior.principal,prior);
        };
        if(mode==action::custody_swap) lease.source.custody=&alternate;
        const auto actual=inspect();
        lease.source.custody=&first;
        if(actual!=expected || source.row || slot!=identity ||
           inspect()!=result::hold || source.reads!=(mode==action::custody_swap ? 0 : 2)) return false;
        if(mode==action::reenter && source.nested!=disposal::reentrant) return false;
        if(mode==action::outstanding){
            // Genuine SQLITE_BUSY. The external borrower still owns this
            // statement and can step it; the original registration remains.
            if(!outside.value || reader_owner::dispose(slot)!=disposal::busy_retained ||
               slot!=identity || sqlite3_vfs_find(read_vfs::label)!=vfs ||
               sqlite3_step(outside.value)!=SQLITE_ROW || sqlite3_column_int(outside.value,0)!=17 ||
               inspect()!=result::hold || source.reads!=2 || !outside.close()) return false;
        }
        auto wanted=(expected==result::consistent_only && mode==action::normal)
                    ? disposal::local_closed : disposal::local_closed_after_hold;
        return reader_owner::dispose(slot)==wanted && !slot &&
               reader_owner::dispose(slot)==disposal::absent &&
               !sqlite3_vfs_find(read_vfs::label) && sqlite3_vfs_find(nullptr)==default_vfs;
    };
    if(!check(sql_read,action::custody_swap,fault::none,result::hold)) return 80;
    if(!check(sql_read,action::normal,fault::none,result::consistent_only)) return 75;
    if(!check(sql_read,action::outstanding,fault::none,result::consistent_only)) return 76;
    if(!check(sql_read,action::reenter,fault::none,result::hold)) return 77;
    if(!check(sql_read,action::normal,fault::after_revoked,result::hold)) return 78;
    if(!check("SELECT attempt,keyset,generation,terminal,ack FROM main.terminal_fixture WHERE id=1"
              " UNION ALL SELECT attempt,keyset,generation,terminal,ack FROM main.terminal_fixture WHERE id=1",
              action::normal,fault::none,result::hold)) return 79;
    const auto close_check=[&](action mode,int expected_reads){
        ++req.generation;
        req.projection=sql_read;
        if(!reader_owner::acquire(slot,req,lease,&controller)) return false;
        d2::sample prior{};
        if(!make_floor(prior,req.generation)) return false;
        statement outside;
        caller_source source{{&lease,&controller,nullptr,prior,fault::none},&slot,mode,outside};
        if(slot->inspect(lease,&controller,source,originals,prior.held,prior.principal,prior)
                !=result::consistent_only || source.row || source.reads!=2) return false;
        if(mode==action::custody_swap) lease.source.custody=&alternate;
        auto end=reader_owner::finish_local(slot,lease,&controller,source);
        lease.source.custody=&first;
        const auto want=mode==action::normal ? result::consistent_only : result::hold;
        if(end.through_close!=want || source.reads!=expected_reads) return false;
        if(mode==action::outstanding){
            if(end.resources!=disposal::busy_retained || !slot || !outside.value ||
               reader_owner::finish_local(slot,lease,&controller,source).resources!=disposal::drain_only ||
               source.reads!=4 || !outside.close() ||
               reader_owner::dispose(slot)!=disposal::local_closed_after_hold) return false;
        }else if(mode==action::close_hook){
            // Actual SQLite CLOSE notification, after the last clock sample.
            if(source.controller || end.resources!=disposal::local_closed) return false;
        }else{
            if(mode==action::final_reenter && source.nested!=disposal::reentrant) return false;
            if(end.resources!=(mode==action::normal ? disposal::local_closed :
                                disposal::local_closed_after_hold)) return false;
        }
        return !slot && !sqlite3_vfs_find(read_vfs::label) &&
               sqlite3_vfs_find(nullptr)==default_vfs;
    };
    if(!close_check(action::normal,4)) return 81;
    if(!close_check(action::final_clock,3)) return 82;
    if(!close_check(action::final_revoked,4)) return 83;
    if(!close_check(action::final_epoch,3)) return 84;
    if(!close_check(action::final_reenter,3)) return 85;
    if(!close_check(action::close_hook,4)) return 86;
    if(!close_check(action::custody_swap,2)) return 87;
    if(!close_check(action::outstanding,4)) return 88;
    if(!close_check(action::close_slot,4)) return 89;
    enum class sample_case {single, high, duplicate, changed_fence, changed_boot,
                            absent, mixed, wrong_generation, busy, zero_attempt, zero_keyset, mode_one};
    const auto exercise=[&](sample_case which){
        req.projection=which==sample_case::mixed ? sql_read : nullptr;
        ++req.generation;
        d2::sample prior{};
        if(!make_floor(prior,req.generation)) return false;
        auto layout=originals;
        layout.table=which==sample_case::duplicate ? "duplicate_pick" : "picked";
        if(which==sample_case::high) prior.held.frozen.generation=UINT64_C(0x8000000000000102);
        if(which==sample_case::absent) ++prior.principal.attempt[0];
        terminal_selection target{layout,prior.held,prior.principal};
        if(which==sample_case::wrong_generation) ++target.binding.open_generation;
        if(which==sample_case::zero_attempt) target.principal.attempt.fill(0);
        if(which==sample_case::zero_keyset) target.principal.keyset_id.fill(0);
        if(which==sample_case::mode_one) target.principal.mode=1;
        const bool acquired=reader_owner::acquire_selected(slot,req,lease,&controller,target);
        if(!slot) return false;
        const bool veto=which==sample_case::mixed || which==sample_case::wrong_generation ||
                        which==sample_case::zero_attempt || which==sample_case::zero_keyset ||
                        which==sample_case::mode_one;
        if(which==sample_case::absent || veto){
            return !acquired && (!veto || !sqlite3_vfs_find(read_vfs::label)) &&
                   reader_owner::dispose(slot)==disposal::local_closed_after_hold &&
                   !slot && !sqlite3_vfs_find(read_vfs::label);
        }
        // Retain the fixture's prior cut on this open. Changes made to
        // caller-owned descriptors must not rewrite any already fixed pin.
        if(!acquired || !sample_clock(prior)) return false;
        if(which==sample_case::changed_fence) ++prior.held.frozen.fence;
        if(which==sample_case::changed_boot) ++prior.principal.boot[0];
        target.binding=prior.held;
        target.principal=prior.principal;
        target.originals.table="different";
        statement outside;
        const auto mode=which==sample_case::busy ? action::outstanding : action::normal;
        caller_source source{{&lease,&controller,nullptr,prior,fault::none},&slot,mode,outside};
        const auto observed=slot->inspect_selected(lease,&controller,source,prior);
        if(slot->inspect_selected(lease,&controller,source,prior)!=result::hold ||
           source.row || slot->inspect(lease,&controller,source,layout,prior.held,prior.principal,prior)
                           !=result::hold) return false;
        if(which==sample_case::duplicate || which==sample_case::changed_fence ||
           which==sample_case::changed_boot){
            return observed==result::hold && source.reads==(which==sample_case::duplicate ? 2 : 1) &&
                   reader_owner::dispose(slot)==disposal::local_closed_after_hold && !slot;
        }
        if(observed!=result::consistent_only || source.reads!=2) return false;
        const auto end=reader_owner::finish_local(slot,lease,&controller,source);
        if(source.reads!=4) return false;
        if(which==sample_case::busy){
            return end.resources==disposal::busy_retained && end.through_close==result::hold &&
                   slot && outside.value && outside.close() &&
                   reader_owner::dispose(slot)==disposal::local_closed_after_hold && !slot;
        }
        return end.resources==disposal::local_closed && end.through_close==result::consistent_only &&
               !slot && !sqlite3_vfs_find(read_vfs::label) && sqlite3_vfs_find(nullptr)==default_vfs;
    };
    if(!exercise(sample_case::single)) return 90;
    if(!exercise(sample_case::high)) return 91;
    if(!exercise(sample_case::duplicate)) return 92;
    if(!exercise(sample_case::changed_fence)) return 93;
    if(!exercise(sample_case::changed_boot)) return 94;
    if(!exercise(sample_case::absent)) return 95;
    if(!exercise(sample_case::mixed)) return 96;
    if(!exercise(sample_case::wrong_generation)) return 97;
    if(!exercise(sample_case::busy)) return 98;
    if(!exercise(sample_case::zero_attempt)) return 99;
    if(!exercise(sample_case::zero_keyset)) return 100;
    if(!exercise(sample_case::mode_one)) return 101;
    if(!check(sql_read,action::lost_slot,fault::none,result::hold)) return 102;
    if(!check(sql_read,action::throw_inspect,fault::none,result::hold)) return 103;
    if(!close_check(action::throw_finish,3)) return 104;
    if(!check(sql_read,action::cancel_query,fault::none,result::hold)) return 105;
    // The integrated owner returns no intermediate observation. Use the
    // existing selected table, real read lock and original byte vectors.
    auto required_parent=reader_parent::platform;
    const auto call=[&](const char* table,action mode,int expected_reads,
                        disposal expected_close,fault prior_error=fault::none){
        ++req.generation;
        req.projection=nullptr;
        d2::sample prior{};
        if(!make_floor(prior,req.generation)) return false;
        auto layout=originals;
        layout.table=table;
        const terminal_selection target{layout,prior.held,prior.principal,required_parent};
        if(prior_error==fault::floor_revoked) prior.status=d2::sample::ledger_state::revoked;
        if(prior_error==fault::principal_changed) ++prior.principal.attempt[0];
        if(prior_error==fault::expired) prior.tick=prior.held.frozen.until_tick;
        statement outside;
        caller_source source{{&lease,&controller,nullptr,prior,fault::none},&slot,mode,outside};
        const auto invoke=[&]{
            return reader_owner::read_selected_local(slot,req,lease,&controller,source,target,prior);
        };
        const auto end=invoke();
        const auto wanted=expected_close==disposal::local_closed ? result::consistent_only : result::hold;
        if(end.resources!=expected_close || end.through_close!=wanted ||
           source.reads!=expected_reads || source.row) return false;
        if(expected_close==disposal::busy_retained){
            if(!slot || !outside.value || !sqlite3_vfs_find(read_vfs::label)) return false;
            auto* const identity=slot;
            const auto denied=invoke();
            if(denied.resources!=disposal::drain_only || denied.through_close!=result::hold ||
               slot!=identity || source.reads!=expected_reads || !outside.close() ||
               reader_owner::dispose(slot)!=disposal::local_closed_after_hold) return false;
        }
        return !slot && !sqlite3_vfs_find(read_vfs::label) && sqlite3_vfs_find(nullptr)==default_vfs;
    };
    constexpr auto drained=disposal::local_closed_after_hold;
    if(!call("picked",action::normal,4,disposal::local_closed)) return 106;
    if(!call("picked",action::normal,0,disposal::absent,fault::floor_revoked)) return 107;
    if(!call("picked",action::normal,0,disposal::absent,fault::principal_changed)) return 118;
    if(!call("picked",action::normal,0,disposal::absent,fault::expired)) return 119;
    if(!call("missing_table",action::normal,0,drained)) return 108;
    if(!call("duplicate_pick",action::normal,2,drained)) return 109;
    if(!call("picked",action::throw_inspect,2,drained)) return 110;
    if(!call("picked",action::throw_finish,3,drained)) return 111;
    if(!call("picked",action::outstanding,4,disposal::busy_retained)) return 112;
    if(!call("picked",action::lost_slot,2,drained)) return 113;
    if(!call("picked",action::cancel_query,2,drained)) return 114;
    if(!call("picked",action::final_epoch,3,drained)) return 115;
    if(!call("picked",action::lost_close,3,drained)) return 117;
    // Confirm a distinct fixture generation can acquire after all refusals.
    if(!call("picked",action::normal,4,disposal::local_closed)) return 116;
    // Never reinterpret a lookalike or standard parent as a G16 pin.
    // No sample may be requested when the owner's declared profile differs.
    auto* standard=req.parent;
    if(!standard || standard->mxPathname<=8) return 120;
    auto copy=*standard;
    req.parent=&copy;
    if(!call("picked",action::normal,0,drained)) return 121;
    req.parent=standard;
    const std::string too_long(static_cast<std::size_t>(standard->mxPathname), 't');
    read_vfs too_long_scope;
    if(too_long_scope.install(standard,too_long.c_str(),req.generation) ||
       sqlite3_vfs_find(read_vfs::label)) return 122;
    required_parent=reader_parent::win32_longpath;
    if(!call("picked",action::normal,0,drained)) return 123;
#ifdef _WIN32
    auto* extended=sqlite3_vfs_find("win32-longpath");
    if(!extended || extended==standard || extended->mxPathname<=standard->mxPathname) return 124;
    req.parent=extended;
    required_parent=reader_parent::platform;
    if(!call("picked",action::normal,0,drained)) return 125;
    required_parent=reader_parent::win32_longpath;
    // Exercise an actual copied DB beyond *SQLite's* ordinary byte limit,
    // not just MAX_PATH. Extended absolute paths need no policy changes.
    const auto root=std::filesystem::absolute(L"q01-disposable").wstring();
    if(root.size()<3 || root[1]!=L':') return 126;
    std::wstring directory=LR"(\\?\)"+root;
    const auto initial=directory.size();
    const auto limit=static_cast<std::size_t>(standard->mxPathname);
    while(directory.size()<=limit) {
        directory+=L"\\"+std::wstring(100,L't');
        if(!CreateDirectoryW(directory.c_str(),nullptr)) return 127;
    }
    const auto path=directory+L"\\long.db";
    const auto utf8=std::filesystem::path(path).u8string();
    if(utf8.size()<=limit || !CopyFileW(L"q01-disposable\\probe.db",path.c_str(),TRUE)) return 128;
    req.approved_path=utf8.c_str();
    // Same bytes, different file identity. A fresh generation with the old
    // object's metadata must still be refused before any D2 sample.
    if(!call("picked",action::normal,0,drained)) return 129;
    auto metadata=CreateFileW(path.c_str(),FILE_READ_ATTRIBUTES,
                    FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,
                    OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(metadata==INVALID_HANDLE_VALUE) return 130;
    const auto read_id=GetFileInformationByHandleEx(metadata,FileIdInfo,&req.expected,sizeof(req.expected));
    if(!CloseHandle(metadata) || !read_id) return 131;
    if(!call("picked",action::normal,4,disposal::local_closed) ||
       !call("picked",action::final_epoch,3,drained) ||
       !call("picked",action::outstanding,4,disposal::busy_retained)) return 132;
    if(!DeleteFileW(path.c_str())) return 133;
    while(directory.size()>initial){
        if(!RemoveDirectoryW(directory.c_str())) return 134;
        directory.resize(directory.rfind(L'\\'));
    }
    std::printf("Q01_R15_PARENT %d %d %zu\n",standard->mxPathname,extended->mxPathname,utf8.size());
#else
    std::printf("Q01_R15_PARENT %d 0 0\n",standard->mxPathname);
#endif
    return 0;
}
