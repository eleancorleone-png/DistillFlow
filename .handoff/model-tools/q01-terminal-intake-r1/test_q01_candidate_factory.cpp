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
    return 0;
}
