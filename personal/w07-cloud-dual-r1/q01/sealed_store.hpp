#pragma once
// Single-attempt, no SQL from callers. No I/O path selector, registration or dispatch.
// Supply only a pinned open DB owned by this thread and a separately retained head.
#include <array>
#include <cstdint>
#include <cstring>
#include <vector>
#include <limits>
#include <algorithm>
#include <utility>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <bcrypt.h>
#if __has_include(<winsqlite/winsqlite3.h>)
#include <winsqlite/winsqlite3.h>
#else
#include <winsqlite3.h>
#endif
#elif __has_include(<sqlite3.h>)
#include <sqlite3.h>
#else
// Linux test host: system runtime shared object installed without development headers.
extern "C" {
struct sqlite3;
struct sqlite3_stmt;
int sqlite3_open_v2(const char*,sqlite3**,int,const char*);
int sqlite3_close(sqlite3*);
int sqlite3_busy_timeout(sqlite3*,int);
int sqlite3_exec(sqlite3*,const char*,int(*)(void*,int,char**,char**),void*,char**);
int sqlite3_get_autocommit(sqlite3*);
int sqlite3_changes(sqlite3*);
int sqlite3_prepare_v2(sqlite3*,const char*,int,sqlite3_stmt**,const char**);
int sqlite3_step(sqlite3_stmt*);
int sqlite3_finalize(sqlite3_stmt*);
int sqlite3_column_type(sqlite3_stmt*,int);
int sqlite3_column_bytes(sqlite3_stmt*,int);
const void* sqlite3_column_blob(sqlite3_stmt*,int);
long long sqlite3_column_int64(sqlite3_stmt*,int);
int sqlite3_bind_int(sqlite3_stmt*,int,int);
int sqlite3_bind_blob(sqlite3_stmt*,int,const void*,int,void(*)(void*));
const char* sqlite3_libversion();
}
#endif
#ifndef _WIN32
#include <openssl/sha.h>
#endif

namespace dfq01 {
using byte=unsigned char;
using hash=std::array<byte,32>;
using nonce=std::array<byte,16>;
using bytes=std::vector<byte>;
enum class step:int { reserved=0,acquired=1,spent=2,witnessed=3,released=4,taken=5 };
struct pin {
 hash binding; // independently authenticated digest of ALL sealed release fields
 nonce attempt,challenge;
 std::uint64_t generation,fence,until_tick,until_qpc;
};
struct head { step state; hash root; };
struct evidence { hash witness{}; bytes terminal,ack; };
struct denied {};
inline void need(bool ok){if(!ok)throw denied{};}
template<class T> inline bool nonzero(const T& b){
 return std::any_of(b.begin(),b.end(),[](byte v){return v!=0;});
}
inline hash digest(const bytes& data){
 need(!data.empty() && data.size()<=(1u<<18));
 hash out{};
#ifdef _WIN32
 need(BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,const_cast<PUCHAR>(data.data()),
                 static_cast<ULONG>(data.size()),out.data(),32)==0);
#else
 need(SHA256(data.data(),data.size(),out.data())!=nullptr);
#endif
 need(nonzero(out));return out;
}
template<class T> inline void add(bytes& b,const T& v){b.insert(b.end(),v.begin(),v.end());}
inline void put(bytes& b,std::uint64_t n){
 for(int i=7;i>=0;i--)b.push_back(static_cast<byte>(n>>(i*8)));
}
inline std::uint64_t le(const bytes& x,int k,int n){
 std::uint64_t v=0;for(int i=n-1;i>=0;--i)v=(v<<8)|x[k+i];return v;
}
inline void shape(const pin& p,const bytes& t,const bytes& ack){
 need(t.size()==116 && !ack.empty() && ack.size()<=65536);
 need(!std::memcmp(t.data(),"Q01END02",8) && !std::memcmp(t.data()+8,p.challenge.data(),16));
 const auto a=le(t,24,8),e=le(t,32,8),b=le(t,72,8),n=le(t,80,4);
 need(a && a<b && b<=e && n && n<=8192);
 need(nonzero(bytes(t.begin()+40,t.begin()+72)) && nonzero(bytes(t.begin()+84,t.end())));
}
inline bool edge(step s,step n){
 return (s==step::reserved && n==step::acquired) ||
        (s==step::acquired && n==step::spent) ||
        (s==step::spent && n==step::witnessed) ||
        (s==step::witnessed && n==step::released) ||
        ((s==step::reserved || s==step::acquired || s==step::spent || s==step::witnessed)
         && n==step::taken);
}
inline head extend(const pin& p,const hash& parent,step n,const evidence& ev){
 need(nonzero(p.binding)&&nonzero(p.attempt)&&nonzero(p.challenge)&&p.generation&&p.fence
      &&p.until_tick&&p.until_qpc&&nonzero(ev.witness));
 if(n==step::witnessed)shape(p,ev.terminal,ev.ack);
 else need(ev.terminal.empty() && ev.ack.empty());
 bytes x={'Q','0','1','D','U','A','L',1};
 add(x,p.binding);add(x,p.attempt);add(x,p.challenge);put(x,p.generation);put(x,p.fence);
 put(x,p.until_tick);put(x,p.until_qpc);add(x,parent);put(x,static_cast<int>(n));add(x,ev.witness);
 put(x,ev.terminal.size());add(x,ev.terminal);put(x,ev.ack.size());add(x,ev.ack);
 return {n,digest(x)};
}
struct stmt {
 sqlite3_stmt* q{};
 stmt(sqlite3* db,const char* sql){need(sqlite3_prepare_v2(db,sql,-1,&q,nullptr)==0 && q);}
 stmt(const stmt&)=delete;
 ~stmt(){sqlite3_finalize(q);}
 bytes field(int i,int limit){
  need(sqlite3_column_type(q,i)==4); // SQLITE_BLOB
  const auto* b=static_cast<const byte*>(sqlite3_column_blob(q,i));
  int n=sqlite3_column_bytes(q,i);need(n>=0 && n<=limit && (!n || b));
  return n?bytes(b,b+n):bytes{};
 }
};
inline void sql(sqlite3* db,const char* q){need(sqlite3_exec(db,q,nullptr,nullptr,nullptr)==0);}
inline void same(const head& a,const head& b){need(a.state==b.state && a.root==b.root);}
inline head scan(sqlite3* db,const pin& p){
 stmt s(db,"SELECT ord,phase,witness,terminal,ack FROM main.q01_events ORDER BY ord LIMIT 6");
 head last{};int i=0;
 for(;;){
  int status=sqlite3_step(s.q);
  if(status==101)break; // SQLITE_DONE
  need(status==100 && i<5 && sqlite3_column_type(s.q,0)==1 && sqlite3_column_type(s.q,1)==1);
  need(sqlite3_column_int64(s.q,0)==i);
  auto phase=sqlite3_column_int64(s.q,1);need(phase>=0 && phase<=5);
  auto n=static_cast<step>(phase);
  need(i?edge(last.state,n):n==step::reserved);
  auto proof=s.field(2,32);need(proof.size()==32);
  evidence e{};std::copy(proof.begin(),proof.end(),e.witness.begin());
  e.terminal=s.field(3,116);e.ack=s.field(4,65536);
  last=extend(p,last.root,n,e);++i;
 }
 need(i>0);return last;
}
inline void append(sqlite3* db,int ord,step n,const evidence& e){
 stmt s(db,"INSERT INTO main.q01_events(ord,phase,witness,terminal,ack) VALUES(?,?,?,?,?)");
 need(!sqlite3_bind_int(s.q,1,ord) && !sqlite3_bind_int(s.q,2,static_cast<int>(n)));
 byte empty=0;
 need(!sqlite3_bind_blob(s.q,3,e.witness.data(),32,nullptr));
 for(int i=0;i<2;i++){
  const auto& b=i?e.ack:e.terminal;
  need(!sqlite3_bind_blob(s.q,4+i,b.empty()?&empty:b.data(),static_cast<int>(b.size()),nullptr));
 }
 need(sqlite3_step(s.q)==101 && sqlite3_changes(db)==1);
}
// The caller supplies a STATICALLY linked guard under the per-attempt source lock.
// before() authenticates evidence for this precise transition; after() confirms
// the external head CAS and re-checks use time. Unknown commit never retries.
template<class Guard> inline bool change(sqlite3* db,const pin& p,const head& prior,
                  step n,const evidence& e,Guard& guard,head& out) noexcept {
 bool opened=false;
 try {
  need(db && sqlite3_get_autocommit(db) && edge(prior.state,n));
  auto next=extend(p,prior.root,n,e);
  sql(db,"BEGIN IMMEDIATE");opened=true;
  same(scan(db,p),prior);
  need(guard.before(prior,next));
  append(db,static_cast<int>(prior.state)+1,n,e);
  same(scan(db,p),next);
  need(guard.recheck(prior,next));
  sql(db,"COMMIT");opened=false;
  same(scan(db,p),next);
  need(guard.after(prior,next));
  out=next;return true;
 } catch(...) {
  if(opened && !sqlite3_get_autocommit(db))sqlite3_exec(db,"ROLLBACK",nullptr,nullptr,nullptr);
  return false;
 }
}
inline bool read(sqlite3* db,const pin& p,const head& expected) noexcept {
 try {need(db && sqlite3_get_autocommit(db));same(scan(db,p),expected);return true;}
 catch(...){return false;}
}
}
